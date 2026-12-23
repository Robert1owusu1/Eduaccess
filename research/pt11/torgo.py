"""Reading TORGO: file names, audio checks, and one recording per utterance."""

from __future__ import annotations

import io
import re
from collections import defaultdict
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np

SAMPLE_RATE = 16_000
_NAME = re.compile(r"(?P<speaker>[FM]C?\d{2})_(?P<session>\d+)_(?P<mic>arrayMic|headMic)_(?P<utterance>\d+)\.wav")


@dataclass(frozen=True)
class FileName:
    speaker: str
    session: int
    mic: str
    utterance: str

    @property
    def is_control(self) -> bool:
        """TORGO puts a C after the gender letter for speakers without dysarthria."""
        return self.speaker[1] == "C"


def parse_name(name: str) -> FileName:
    """'M04_2_arrayMic_0137.wav' -> speaker M04, session 2, array microphone, utterance 0137."""
    m = _NAME.fullmatch(name)
    if not m:
        raise ValueError(f"not a TORGO file name: {name!r}")
    return FileName(m["speaker"], int(m["session"]), m["mic"], m["utterance"])


@dataclass(frozen=True)
class Recording:
    file: str
    speaker: str
    session: int
    mic: str
    utterance: str
    transcript: str
    seconds: float
    peak: float
    problem: str = ""  # empty = usable

    @property
    def utterance_id(self) -> str:
        """The same for both microphone copies of one spoken utterance."""
        return f"{self.speaker}_{self.session}_{self.utterance}"

    @property
    def is_control(self) -> bool:
        return self.speaker[1] == "C"


def find_problem(seconds: float, peak: float, quality: dict) -> str:
    if seconds < quality["min_seconds"]:
        return "too_short"
    if seconds > quality["max_seconds"]:
        return "too_long"
    if peak < quality["min_peak"]:
        return "silent"
    return ""


def decode(data: bytes) -> np.ndarray:
    """WAV bytes -> mono float32. Fails loudly if the audio is not 16 kHz."""
    import soundfile as sf

    x, rate = sf.read(io.BytesIO(data), dtype="float32", always_2d=True)
    if rate != SAMPLE_RATE:
        raise ValueError(f"expected {SAMPLE_RATE} Hz audio, got {rate}")
    return x.mean(axis=1)


def read_shard(path: Path, quality: dict, max_row_groups: int | None = None) -> Iterator[Recording]:
    """Decode every file in one Parquet shard, a small batch at a time to save memory."""
    import pyarrow.parquet as pq

    pf = pq.ParquetFile(path)
    groups = list(range(pf.num_row_groups))[:max_row_groups]
    for batch in pf.iter_batches(batch_size=64, row_groups=groups, columns=["audio", "transcription"]):
        for row in batch.to_pylist():
            name = row["audio"]["path"]
            n = parse_name(name)
            x = decode(row["audio"]["bytes"])
            seconds, peak = len(x) / SAMPLE_RATE, float(np.abs(x).max()) if len(x) else 0.0
            yield Recording(
                name, n.speaker, n.session, n.mic, n.utterance, row["transcription"].strip(),
                round(seconds, 3), round(peak, 5), find_problem(seconds, peak, quality),
            )  # fmt: skip


def choose_one_per_utterance(recordings: Iterable[Recording], mic_order: Sequence[str]) -> list[Recording]:
    """Keep one usable file per utterance, so two microphones never count twice.

    Quality comes first: if the preferred microphone's file is broken, the other
    copy is used. An utterance with no usable copy is dropped.
    """
    groups: dict[str, list[Recording]] = defaultdict(list)
    for r in recordings:
        groups[r.utterance_id].append(r)
    chosen = []
    for uid, copies in sorted(groups.items()):
        if len({r.mic for r in copies}) != len(copies):
            raise ValueError(f"{uid}: two files from the same microphone")
        if len({r.transcript for r in copies}) != 1:
            raise ValueError(f"{uid}: the microphone copies have different transcripts")
        usable = [r for r in copies if not r.problem]
        if usable:
            chosen.append(min(usable, key=lambda r: mic_order.index(r.mic)))
    return chosen


def load_audio(paths: Iterable[Path], files: Iterable[str]) -> dict[str, np.ndarray]:
    """Decode only the named files, skipping parts of the dataset that hold none of them."""
    import pyarrow.parquet as pq

    wanted, found = set(files), {}
    for path in paths:
        pf = pq.ParquetFile(path)
        for g in range(pf.num_row_groups):
            names = [a["path"] for a in pf.read_row_group(g, columns=["audio.path"]).column("audio").to_pylist()]
            if wanted.isdisjoint(names):
                continue
            for batch in pf.iter_batches(batch_size=64, row_groups=[g], columns=["audio"]):
                for audio in batch.column(0).to_pylist():
                    if audio["path"] in wanted:
                        found[audio["path"]] = decode(audio["bytes"])
    if missing := wanted - set(found):
        raise ValueError(f"{len(missing)} recordings not found, for example {sorted(missing)[0]}")
    return found
