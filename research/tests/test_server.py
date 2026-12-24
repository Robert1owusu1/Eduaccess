import io
import json
import threading
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer

import numpy as np
import pytest
import soundfile as sf

from pt11.server import describe, handler, mark_words

PAGE = "http://localhost:3217"


class FakeEngine:
    recordings = {"u1": {"id": "u1", "speaker": "F01", "file": "secret.wav", "reference": "yes", "systems": {}}}
    heard: list = []

    def status(self):
        return {"model": "fake", "practice": True, "speakers": ["F01"]}

    def wav(self, utterance):
        return b"RIFF"

    def transcribe(self, audio, speaker, said):
        self.heard.append((len(audio), speaker, said))
        return {"general": describe("hello", said), "personalised": None}


@pytest.fixture
def ask():
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler(FakeEngine()))
    threading.Thread(target=server.serve_forever, daemon=True).start()

    def send(method, path, body=None, **headers):
        c = HTTPConnection("127.0.0.1", server.server_port, timeout=5)
        c.request(method, path, body, {"Origin": PAGE, **headers})
        r = c.getresponse()
        return r.status, r.read(), r.headers

    yield send
    server.shutdown()


def wav(seconds, level=0.3):
    out = io.BytesIO()
    sf.write(out, level * np.sin(np.arange(int(16_000 * seconds)) / 9), 16_000, format="WAV")
    return out.getvalue()


def test_wrong_words_are_marked():
    assert [w["right"] for w in mark_words("I need water", "I knee daughter.")] == [True, False, False]
    assert [w["right"] for w in mark_words("I need water", "Please, I need water!")] == [False, True, True, True]
    assert mark_words("I need water", "") == []
    d = describe("I need", "I need water")
    assert (d["wrong"], d["total"]) == (1, 3)  # the missing word is counted
    assert describe("hello")["wrong"] is None  # nothing is called wrong if we do not know what was said


def test_only_our_own_page_on_this_computer_is_answered(ask):
    status, _, headers = ask("GET", "/status")
    assert status == 200 and headers["Access-Control-Allow-Origin"] == PAGE
    for bad in ({"Origin": "https://evil.example"}, {"Host": "evil.example"}):
        status, body, headers = ask("GET", "/audio?id=u1", **bad)
        assert status == 403 and b"RIFF" not in body
        assert headers["Access-Control-Allow-Origin"] != "https://evil.example"


def test_recordings_do_not_show_file_names(ask):
    assert b"secret" not in ask("GET", "/recordings?speaker=F01")[1]
    assert ask("GET", "/audio?id=../../etc/passwd")[0] == 404


def test_a_recording_is_read(ask):
    status, body, _ = ask("POST", "/transcribe?speaker=F01&said=hello", wav(1))
    assert status == 200 and json.loads(body)["general"]["wrong"] == 0
    assert FakeEngine.heard[-1] == (16_000, "F01", "hello")


@pytest.mark.parametrize(
    "path, body, message",
    [
        ("/transcribe", wav(0.1), "too short"),
        ("/transcribe", wav(1, 0), "No sound"),
        ("/transcribe", b"not sound", "could not be read"),
        ("/transcribe?speaker=M99", wav(1), "no trained model"),
        ("/transcribe", b"x" * 2_000_001, "up to 30 seconds"),
    ],
)
def test_unusable_recordings_get_a_clear_message(ask, path, body, message):
    status, reply, _ = ask("POST", path, body)
    assert status >= 400 and message in json.loads(reply)["error"]
