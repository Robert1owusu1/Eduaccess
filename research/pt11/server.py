"""The speech engine behind the front-end in web/. It runs on this computer only.

    python -m pt11.server            # Whisper small, with the finished Phase 3 models if there are any
    python -m pt11.server --quick    # tiny model and quick-test files; NOT real results

It answers only this computer. Recordings are kept in memory while they are being read, then forgotten.
"""

from __future__ import annotations

import argparse
import contextlib
import csv
import io
import json
import os
import threading
from collections.abc import Mapping, Sequence
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import numpy as np

from .ghana import NotAllowed
from .metrics import score
from .people import People, Refused, SignedOut
from .text import normalise
from .torgo import SAMPLE_RATE, decode, find_problem

PORT = 8017
ORIGINS = {f"http://{host}:{port}" for host in ("localhost", "127.0.0.1") for port in (3000, 3217)}
MAX_BYTES = 2_000_000  # 30 seconds of 16 kHz speech is under 1 MB
QUALITY = {"min_seconds": 0.4, "max_seconds": 30.0, "min_peak": 0.01}
PROBLEMS = {
    "too_short": "The recording is too short. Hold on a little longer and try again.",
    "too_long": "The recording is longer than 30 seconds. Use a shorter phrase.",
    "silent": "No sound was heard. Check the microphone and try again.",
}


def mark_words(reference: str, text: str) -> list[dict]:
    """Each written word, and whether it matches what was said (smallest number of edits)."""
    said, shown = [normalise(w) for w in reference.split()], text.split()
    wrote = [normalise(w) for w in shown]
    d = np.zeros((len(said) + 1, len(wrote) + 1), dtype=int)
    d[:, 0], d[0, :] = np.arange(len(said) + 1), np.arange(len(wrote) + 1)
    for i in range(1, len(said) + 1):
        for j in range(1, len(wrote) + 1):
            d[i, j] = min(d[i - 1, j] + 1, d[i, j - 1] + 1, d[i - 1, j - 1] + (said[i - 1] != wrote[j - 1]))
    right, i, j = [False] * len(wrote), len(said), len(wrote)
    while i and j:
        if d[i, j] == d[i - 1, j - 1] + (said[i - 1] != wrote[j - 1]):
            right[j - 1] = said[i - 1] == wrote[j - 1]
            i, j = i - 1, j - 1
        elif d[i, j] == d[i - 1, j] + 1:
            i -= 1
        else:
            j -= 1
    return [{"word": w, "right": r} for w, r in zip(shown, right, strict=True)]


def describe(text: str, reference: str = "") -> dict:
    if not normalise(reference):
        return {"words": [{"word": w, "right": None} for w in text.split()], "wrong": None, "total": None}
    s = score(reference, text)
    return {"words": mark_words(reference, text), "wrong": s["word_errors"], "total": s["words"]}


def _table(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


class Engine:
    """Models and saved results. One recording is read at a time.

    The model is loaded for the first recording that must be read, so the saved results can be
    shown without the memory it needs."""

    def __init__(self, study):
        from .check import load_choices
        from .phase4 import read_phase3

        self.study, self.lock, self.cached = study, threading.Lock(), (None, None)
        self.loaded = False
        self.chosen, self.recordings, self.choices = None, {}, {}
        study.audio = {}
        try:
            self.chosen, scored = read_phase3(study)
        except RuntimeError as e:
            print(f"General system only: {e}", flush=True)
            return
        self.choices = load_choices(study, self.chosen)
        for system, rows in scored.items():
            for r in rows:
                item = self.recordings.setdefault(
                    r["utterance_id"],
                    {"id": r["utterance_id"], "speaker": r["speaker"], "file": r["file"],
                     "reference": r["reference"], "systems": {}},
                )  # fmt: skip
                item["systems"][system] = describe(r["prediction"], r["reference"])
        study.load_audio(self.recordings.values())

    def status(self) -> dict:
        return {
            "model": self.study.model_cfg["name"],
            "practice": self.study.quick,
            "speakers": sorted({r["speaker"] for r in self.recordings.values()}),
            "choices": self.choices,  # from pt11.check; a speaker who is not in it was not checked
        }

    def results(self) -> dict:
        s = self.study
        phase4 = s.runs / ("phase4_quick" if s.quick else "phase4")
        found = bool(self.chosen)
        return {
            "practice": s.quick,
            "systems": _table(s.phase3_dir / f"{s.prefix}results.csv") if found else [],
            "differences": _table(s.phase3_dir / f"{s.prefix}differences.csv") if found else [],
            "minutes": _table(phase4 / f"{s.prefix}curves.csv") if (phase4 / "about.json").exists() else [],
        }

    def wav(self, utterance: str) -> bytes:
        import soundfile as sf

        out = io.BytesIO()
        sf.write(out, self.study.audio[self.recordings[utterance]["file"]], SAMPLE_RATE, format="WAV", subtype="PCM_16")
        return out.getvalue()

    def _personal(self, speaker: str):
        """The last personalised model is kept. It shares most of its memory with the general one."""
        if self.cached[0] != speaker:
            self.cached = (None, None)
            self.cached = (speaker, self.study.personal(speaker, self.chosen["C"]))
        return self.cached[1]

    def transcribe(self, audio: np.ndarray, speaker: str, said: str) -> dict:
        from .whisper import transcribe

        def read(model) -> dict:
            return describe(transcribe(model, self.study.processor, [audio], self.study.decoding)[0][0], said)

        with self.lock:
            if not self.loaded:
                self.study.load_model()
                self.loaded = True
            general = read(self.study.general())
            return {"general": general, "personalised": read(self._personal(speaker)) if speaker else None}


def handler(engine, people: People | None = None) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def reply(self, code: int, body: bytes | dict | Sequence, kind: str = "application/json") -> None:
            data = body if isinstance(body, bytes) else json.dumps(body).encode()
            self.send_response(code)
            origin = self.headers.get("Origin")
            if origin in ORIGINS:
                self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def allowed(self) -> bool:
            """Only this computer, and only our own page: other websites must not reach the recordings."""
            host = (self.headers.get("Host") or "").rsplit(":", 1)[0]
            origin = self.headers.get("Origin")
            ok = host in ("localhost", "127.0.0.1") and (origin is None or origin in ORIGINS)
            if not ok:
                self.reply(403, {"error": "This engine answers only the PT11 page on this computer."})
            return ok

        def do_GET(self) -> None:
            if not self.allowed():
                return
            url = urlparse(self.path)
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            if url.path == "/status":
                self.reply(200, engine.status())
            elif url.path == "/results":
                self.reply(200, engine.results())
            elif url.path == "/consent" and people:
                self.reply(200, people.consent())
            elif url.path == "/recordings":
                mine = [r for r in engine.recordings.values() if r["speaker"] == q.get("speaker")]
                self.reply(200, [{k: v for k, v in r.items() if k != "file"} for r in mine])
            elif url.path == "/audio" and q.get("id") in engine.recordings:
                self.reply(200, engine.wav(q["id"]), "audio/wav")
            else:
                self.reply(404, {"error": "Not found"})

        def do_POST(self) -> None:
            if not self.allowed():
                return
            url = urlparse(self.path)
            q: Mapping = {k: v[0] for k, v in parse_qs(url.query).items()}
            size = int(self.headers.get("Content-Length") or 0)
            if url.path.startswith("/people/") and people and 0 < size <= 10_000:
                self.person(url.path.removeprefix("/people/"), self.rfile.read(size))
                return
            if url.path != "/transcribe" or not 0 < size <= MAX_BYTES:
                # Take in the rest first, or the browser loses the connection and never sees the message.
                left = min(max(size, 0), 50 * MAX_BYTES)
                while left and (part := self.rfile.read(min(left, 65_536))):
                    left -= len(part)
                self.close_connection = True
                self.reply(413 if size > MAX_BYTES else 404, {"error": "Send one recording of up to 30 seconds."})
                return
            body, speaker = self.rfile.read(size), q.get("speaker", "")
            if speaker and speaker not in engine.status()["speakers"]:
                self.reply(400, {"error": "There is no trained model for that voice."})
                return
            try:
                audio = decode(body)
            except Exception:
                self.reply(400, {"error": "This sound file could not be read."})
                return
            peak = float(np.abs(audio).max()) if len(audio) else 0.0
            if problem := find_problem(len(audio) / SAMPLE_RATE, peak, QUALITY):
                self.reply(400, {"error": PROBLEMS.get(problem, "This recording cannot be used.")})
                return
            self.reply(200, engine.transcribe(audio, speaker, q.get("said", "")[:300]))

        def person(self, action: str, body: bytes) -> None:
            try:
                data = json.loads(body)
                self.reply(200, people.handle(action, data if isinstance(data, dict) else {}))
            except (Refused, NotAllowed) as e:
                self.reply(401 if isinstance(e, SignedOut) else 400, {"error": str(e)})
            except ValueError:
                self.reply(400, {"error": "This request could not be read."})

        def log_message(self, *args) -> None:
            pass  # addresses can contain what someone said, so nothing is logged

    return Handler


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--quick", action="store_true", help="tiny model and quick-test files; NOT real results")
    a = ap.parse_args()
    models = Path(__file__).parent.parent / "data" / "models"
    if not a.quick and models.exists():  # a copy beside the project; read before transformers is imported
        os.environ.setdefault("HF_HUB_CACHE", str(models))
    from .study import Study

    engine = Engine(Study(Path(__file__).parent.parent / "configs" / "phase3.yaml", a.quick, None))
    server = ThreadingHTTPServer(("127.0.0.1", PORT), handler(engine, People()))
    print(f"Speech engine ready on http://127.0.0.1:{PORT}. Press Ctrl+C to stop.", flush=True)
    with contextlib.suppress(KeyboardInterrupt):
        server.serve_forever()


if __name__ == "__main__":
    main()
