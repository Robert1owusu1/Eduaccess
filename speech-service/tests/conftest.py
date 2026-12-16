from __future__ import annotations

import io
import json
import time
import wave
from pathlib import Path

import jwt
import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.matching import Option
from app.repositories import InMemoryQuestions, LocalAdapters, QuestionContext
from app.transcribers import FakeTranscriber

SECRET = "test-secret-that-is-long-enough-for-hs256"
LEARNER = "11111111-1111-1111-1111-111111111111"
OTHER_LEARNER = "22222222-2222-2222-2222-222222222222"
TEACHER = "33333333-3333-3333-3333-333333333333"
Q_MCQ = "aaaaaaaa-0000-0000-0000-000000000001"
Q_WORD = "aaaaaaaa-0000-0000-0000-000000000002"
Q_HIDDEN = "aaaaaaaa-0000-0000-0000-000000000003"


def make_token(
    sub: str, role: str = "learner", *, exp_in: int = 3600, aud: str = "authenticated", secret: str = SECRET
) -> str:
    now = int(time.time())
    claims = {
        "sub": sub,
        "aud": aud,
        "exp": now + exp_in,
        "iat": now,
        "role": "authenticated",
        "app_metadata": {"role": role},
    }
    return jwt.encode(claims, secret, algorithm="HS256")


def make_wav(seconds: float = 1.0, sr: int = 16000, channels: int = 1, amplitude: float = 0.2, width: int = 2) -> bytes:
    t = np.arange(int(seconds * sr)) / sr
    x = amplitude * np.sin(2 * np.pi * 220 * t)
    if channels > 1:
        x = np.repeat(x[:, None], channels, axis=1)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(channels)
        w.setsampwidth(width)
        w.setframerate(sr)
        if width == 2:
            w.writeframes((x * 32767).astype("<i2").tobytes())
        elif width == 1:
            w.writeframes(((x * 127) + 128).astype(np.uint8).tobytes())
        elif width == 4:
            w.writeframes((x * 2147483647).astype("<i4").tobytes())
    return buf.getvalue()


MCQ_OPTIONS = [Option("A", "Monitor"), Option("B", "Keyboard"), Option("C", "Printer"), Option("D", "Speaker")]


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        env="test",
        transcriber="fake",
        supabase_jwt_secret=SECRET,
        adapter_dir=tmp_path / "adapters",
        admin_token="admin-secret",
        rate_limit_per_minute=5,
    )


@pytest.fixture
def fake() -> FakeTranscriber:
    return FakeTranscriber()


@pytest.fixture
def questions() -> InMemoryQuestions:
    qs = {
        Q_MCQ: QuestionContext(Q_MCQ, "mcq", MCQ_OPTIONS, ["keyboard", "mouse"]),
        Q_WORD: QuestionContext(Q_WORD, "word", [], ["keyboard", "mouse", "monitor"]),
        Q_HIDDEN: QuestionContext(Q_HIDDEN, "word", [], []),
    }
    visible = {LEARNER: {Q_MCQ, Q_WORD}, OTHER_LEARNER: {Q_MCQ, Q_WORD}, TEACHER: {Q_MCQ, Q_WORD, Q_HIDDEN}}
    return InMemoryQuestions(qs, visible)


def install_local_adapter(adapter_dir: Path, learner_id: str, version: int = 3) -> None:
    d = adapter_dir / learner_id / f"v{version}"
    d.mkdir(parents=True)
    (d / "adapter_config.json").write_text("{}")
    (adapter_dir / learner_id / "active.json").write_text(json.dumps({"id": f"ad-{version}", "version": version}))


@pytest.fixture
def client(settings, fake, questions):
    app = create_app(settings, transcriber=fake, questions=questions, adapters=LocalAdapters(settings.adapter_dir))
    with TestClient(app) as c:
        yield c
