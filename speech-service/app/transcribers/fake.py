"""Deterministic transcriber for tests and for running the app stack without a
model (EDUACCESS_TRANSCRIBER=fake). Never used in production."""

from __future__ import annotations

from collections import deque

import numpy as np

from .base import AdapterRef, Transcription


class FakeTranscriber:
    name = "fake"

    def __init__(self, default_text: str = "keyboard", confidence: float = 0.9):
        self.default_text = default_text
        self.confidence = confidence
        self.queue: deque[str] = deque()
        self.calls: list[dict] = []

    def is_ready(self) -> bool:
        return True

    def load(self) -> None:
        return None

    def transcribe(self, samples: np.ndarray, *, prompt: str | None, adapter: AdapterRef | None) -> Transcription:
        self.calls.append({"n_samples": len(samples), "prompt": prompt, "adapter": adapter})
        text = self.queue.popleft() if self.queue else self.default_text
        return Transcription(text=text, confidence=self.confidence, model=self.name, adapter=adapter)
