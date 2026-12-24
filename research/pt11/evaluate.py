"""Transcribes a test set, saves every prediction and resumes after an interruption."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import os
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

from .metrics import error_rate, flag, score

FLAGS = ("flag_empty", "flag_repeated", "flag_extra_words", "flag_hit_length_limit")


def write_csv(path: Path, rows: Sequence[Mapping]) -> None:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(buf.getvalue(), encoding="utf-8")
    os.replace(tmp, path)


def predict_with_resume(
    rows: Sequence[Mapping], predict: Callable[[list[Mapping]], list[tuple[str, bool]]],
    checkpoint: Path, settings: dict, batch_size: int,
) -> dict[str, tuple[str, bool]]:  # fmt: skip
    """Saves after every batch. A checkpoint made with other settings is refused."""
    key = hashlib.sha256(json.dumps(settings, sort_keys=True).encode()).hexdigest()
    done: dict[str, tuple[str, bool]] = {}
    if checkpoint.exists():
        saved = json.loads(checkpoint.read_text(encoding="utf-8"))
        if saved["settings"] != key:
            raise RuntimeError(f"{checkpoint} was made with different settings. Use a new run folder.")
        done = {k: (t, bool(h)) for k, (t, h) in saved["predictions"].items()}
    todo = [r for r in rows if r["utterance_id"] not in done]
    print(f"{len(rows) - len(todo)} already done, {len(todo)} to transcribe", flush=True)
    checkpoint.parent.mkdir(parents=True, exist_ok=True)
    for i in range(0, len(todo), batch_size):
        batch = todo[i : i + batch_size]
        for r, p in zip(batch, predict(batch), strict=True):
            done[r["utterance_id"]] = p
        tmp = checkpoint.with_suffix(".tmp")
        tmp.write_text(json.dumps({"settings": key, "predictions": done}), encoding="utf-8")
        os.replace(tmp, checkpoint)
        print(f"  {min(i + batch_size, len(todo))}/{len(todo)}", flush=True)
    return {r["utterance_id"]: done[r["utterance_id"]] for r in rows}


def score_rows(rows: Sequence[Mapping], predictions: Mapping, system: str, flags: dict) -> list[dict]:
    out = []
    for r in rows:
        text, hit = predictions[r["utterance_id"]]
        s = score(r["transcript"], text)
        out.append(
            {"system": system, "speaker": r["speaker"], "utterance_id": r["utterance_id"], "file": r["file"],
             "mic": r["mic"], "reference": r["transcript"], "prediction": text, **s, **flag(s, hit, **flags)}
        )  # fmt: skip
    return out


def by_speaker(rows: Sequence[Mapping]) -> dict[str, list[Mapping]]:
    return {s: [r for r in rows if r["speaker"] == s] for s in sorted({r["speaker"] for r in rows})}


def results_table(scored: Sequence[Mapping], bootstrap: dict) -> list[dict]:
    """One row per speaker, then the average, then the average leaving each speaker out in turn."""
    by = by_speaker(scored)
    groups = [(s, {s: v}) for s, v in by.items()]
    if len(by) > 1:
        groups.append(("average of speakers", by))
    if len(by) > 2:
        groups += [(f"average without {s}", {k: v for k, v in by.items() if k != s}) for s in by]
    table = []
    for name, group in groups:
        rows = [r for v in group.values() for r in v]
        w, c = error_rate(group, "word", **bootstrap), error_rate(group, "char", **bootstrap)
        table.append(
            {"system": rows[0]["system"], "speaker": name, "clips": len(rows), "words": sum(r["words"] for r in rows),
             **{f"wer{k}": round(w[v], 4) for k, v in (("", "value"), ("_low", "low"), ("_high", "high"))},
             **{f"cer{k}": round(c[v], 4) for k, v in (("", "value"), ("_low", "low"), ("_high", "high"))},
             **{f: sum(r[f] for r in rows) for f in FLAGS}}
        )  # fmt: skip
    return table
