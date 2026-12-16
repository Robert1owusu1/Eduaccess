"""Clips, deterministic splitting, and audio loading."""

from __future__ import annotations

import hashlib
import io
import wave
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np

SR = 16_000


@dataclass(frozen=True)
class Clip:
    attempt_id: str
    learner_id: str
    label: str  # confirmed (or teacher-corrected) text
    audio_path: str  # path in the recordings bucket
    local_path: Path | None = None


def is_heldout(attempt_id: str, heldout_pct: int = 20) -> bool:
    """Stable assignment: a clip is held out forever, whatever version is trained.

    Hashing the attempt id (rather than random sampling per run) means every
    adapter version for a learner is scored on clips it has never trained on,
    and the held-out set only grows over time. This keeps comparisons honest.
    """
    h = int.from_bytes(hashlib.sha256(attempt_id.encode()).digest()[:4], "big")
    return h % 100 < heldout_pct


def split(clips: Sequence[Clip], heldout_pct: int = 20) -> tuple[list[Clip], list[Clip]]:
    train, held = [], []
    for c in clips:
        (held if is_heldout(c.attempt_id, heldout_pct) else train).append(c)
    return train, held


def load_wav(path: Path) -> np.ndarray:
    """16 kHz mono float32 (mirrors the speech service's decoder)."""
    with wave.open(str(path), "rb") as w:
        ch, width, sr, n = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
        raw = w.readframes(n)
    if width != 2:
        raise ValueError(f"{path}: expected 16-bit PCM, got {width * 8}-bit")
    x = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    if ch > 1:
        x = x[: len(x) - len(x) % ch].reshape(-1, ch).mean(axis=1)
    if sr != SR:
        n_out = int(round(len(x) * SR / sr))
        x = np.interp(np.arange(n_out) / SR, np.arange(len(x)) / sr, x).astype(np.float32)
    return x


def wav_bytes(samples: np.ndarray, sr: int = SR) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes())
    return buf.getvalue()
