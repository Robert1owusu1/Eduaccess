"""Transcriber contract. The API depends on this, never on Whisper directly,
so the model can be swapped (or faked in tests) without touching the API."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import numpy as np


@dataclass(frozen=True)
class AdapterRef:
    """A per-learner LoRA adapter version available on local disk."""

    id: str
    learner_id: str
    version: int
    path: Path

    @property
    def cache_key(self) -> str:
        return f"{self.learner_id}:v{self.version}"


@dataclass(frozen=True)
class Transcription:
    text: str
    confidence: float  # 0..1, geometric mean of token probabilities
    model: str
    adapter: AdapterRef | None = None


class Transcriber(Protocol):
    name: str

    def is_ready(self) -> bool: ...

    def load(self) -> None: ...

    def transcribe(self, samples: np.ndarray, *, prompt: str | None, adapter: AdapterRef | None) -> Transcription:
        """Blocking call; the API runs it in a worker thread."""
        ...
