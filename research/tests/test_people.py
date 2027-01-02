import json
import threading
from datetime import date
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer

import pytest

from pt11.ghana import NotAllowed
from pt11.people import IDLE, PAUSE, TRIES, WORDING, People, Refused, SignedOut
from pt11.server import handler

YES = {"recording": True, "storage": True, "research": False}
PIN = "204816"


class Clock:
    t = 1_800_000_000.0

    def __call__(self):
        return self.t


@pytest.fixture
def people(tmp_path):
    return People(tmp_path / "people", now=Clock())


def form(p, **changes):
    return {"practice": p.practice(), "adult": True, "version": p.version, "answers": YES, "pin": PIN, **changes}


def approve(tmp_path, wording="approved.json"):
    """An invented approval, to test what would happen after a real one."""
    words = json.loads(WORDING.read_text(encoding="utf-8").replace("[TO FILL IN", "[test"))
    (tmp_path / wording).write_text(json.dumps({**words, "approved": True}), encoding="utf-8")
    (tmp_path / "people").mkdir(exist_ok=True)
    (tmp_path / "people" / "ethics.yaml").write_text(
        f"approved: true\ncommittee: TEST\napproval_reference: TEST\napproval_date: {date.today()}\n", encoding="utf-8"
    )
    return People(tmp_path / "people", tmp_path / wording, Clock())


def test_the_wording_in_git_is_still_a_draft(people):
    assert people.practice() and people.wording["approved"] is False


def test_without_approval_only_practice_profiles_that_cannot_record(people):
    me = people.handle("create", form(people))
    assert me["code"] == "TEST01" and me["practice"] and "practice" in me["why_not_record"]
    assert people.handle("create", form(people))["code"] == "TEST02"


def test_both_approvals_are_needed(tmp_path):
    p = approve(tmp_path)
    assert not p.practice()
    assert People(tmp_path / "people").practice()  # the study is approved, the wording is not
    for bad in ("approved: false", "approved: true", "::: [", ""):
        (tmp_path / "people" / "ethics.yaml").write_text(bad)
        assert p.practice(), bad
    (tmp_path / "people" / "ethics.yaml").unlink()
    assert p.practice()


def test_wording_with_gaps_cannot_be_approved(tmp_path):
    words = json.loads(WORDING.read_text(encoding="utf-8"))
    (tmp_path / "w.json").write_text(json.dumps({**words, "approved": True}))
    with pytest.raises(NotAllowed, match="not filled in"):
        People(tmp_path / "people", tmp_path / "w.json")


def test_a_practice_profile_stays_a_practice_profile_after_approval(tmp_path):
    old = People(tmp_path / "people", now=Clock())
    code = old.handle("create", form(old))["code"]
    assert approve(tmp_path).why_not_record(code)


def test_recording_is_allowed_only_while_everything_is_in_order(tmp_path):
    p = approve(tmp_path)
    me = p.handle("create", form(p))
    assert me["code"] == "U01" and me["why_not_record"] == "" == p.why_not_record("U01")
    for change in ("recording", "storage"):
        no = p.handle("answer", {"session": me["session"], "version": p.version, "answers": {**YES, change: False}})
        assert "not agreed" in no["why_not_record"]
        p.handle("answer", {"session": me["session"], "version": p.version, "answers": YES})
    assert p.why_not_record("U01") == ""
    words = json.loads((tmp_path / "approved.json").read_text(encoding="utf-8"))
    words["adult"] += " "  # any change in the words
    (tmp_path / "new.json").write_text(json.dumps(words))
    assert "changed" in People(tmp_path / "people", tmp_path / "new.json").why_not_record("U01")
    (tmp_path / "people" / "ethics.yaml").unlink()
    assert "not approved" in p.why_not_record("U01")


@pytest.mark.parametrize(
    "change, message",
    [
        ({"adult": False}, "adults"),
        ({"adult": "yes"}, "adults"),
        ({"answers": {**YES, "recording": False}}, "Nothing was saved"),
        ({"answers": {**YES, "storage": False}}, "Nothing was saved"),
        ({"answers": {"recording": True, "storage": True}}, "every question"),
        ({"answers": {**YES, "research": None}}, "every question"),
        ({"answers": None}, "every question"),
        ({"version": "old"}, "changed"),
        ({"practice": False}, "changed"),
        ({"pin": "12345"}, "6 to 12"),
        ({"pin": "123456"}, "easy"),
        ({"pin": "000000"}, "easy"),
        ({"pin": 204816}, "6 to 12"),
    ],
)
def test_a_refusal_saves_nothing(people, change, message):
    with pytest.raises(Refused, match=message):
        people.handle("create", form(people, **change))
    assert not people.folder.exists()


def test_the_file_has_no_pin_and_keeps_every_answer(people):
    me = people.handle("create", form(people))
    people.handle("answer", {"session": me["session"], "version": people.version, "answers": dict.fromkeys(YES, False)})
    raw = (people.folder / "TEST01" / "profile.json").read_text(encoding="utf-8")
    saved = json.loads(raw)
    assert PIN not in raw and PIN not in json.dumps(me) and saved["pin"] not in json.dumps(me)
    assert [c["answers"]["recording"] for c in saved["consent"]] == [True, False]
    assert set(saved) == {"code", "practice", "adult_18_or_over", "salt", "pin", "consent"}  # nothing personal


def test_saying_no_works_even_from_an_old_page(people):
    me = people.handle("create", form(people))
    old = {"session": me["session"], "version": "old"}
    with pytest.raises(Refused, match="changed"):
        people.handle("answer", {**old, "answers": YES})
    no = people.handle("answer", {**old, "answers": dict.fromkeys(YES, False)})
    assert not any(no["answers"].values())


def test_sign_in_and_out(people):
    people.handle("create", form(people))
    me = people.handle("sign-in", {"code": " test01 ", "pin": PIN})
    assert people.handle("me", {"session": me["session"]})["code"] == "TEST01"
    people.handle("sign-out", {"session": me["session"]})
    for session in (me["session"], "", None):
        with pytest.raises(SignedOut):
            people.handle("me", {"session": session})


def test_someone_who_walks_away_is_signed_out(people):
    me = people.handle("create", form(people))
    for _ in range(3):
        people.now.t += IDLE - 1
        people.handle("me", {"session": me["session"]})  # using it keeps it open
    people.now.t += IDLE
    with pytest.raises(SignedOut):
        people.handle("me", {"session": me["session"]})


def test_guessing_a_pin_is_slowed_down(people):
    people.handle("create", form(people))
    for _ in range(TRIES):
        with pytest.raises(Refused, match="not right"):
            people.handle("sign-in", {"code": "TEST01", "pin": "999000"})
    with pytest.raises(Refused, match="Too many"):
        people.handle("sign-in", {"code": "TEST01", "pin": PIN})
    people.now.t += PAUSE
    assert people.handle("sign-in", {"code": "TEST01", "pin": PIN})["code"] == "TEST01"


def test_a_code_cannot_lead_to_another_folder(people):
    people.handle("create", form(people))
    for code in ("../people/TEST01", "TEST01/../TEST01", "", "TEST99", "TEST01\n"):
        if code.strip() != "TEST01":
            with pytest.raises(Refused, match="not right"):
                people.handle("sign-in", {"code": code, "pin": PIN})
    with pytest.raises(FileNotFoundError):
        people.why_not_record("../people/TEST01")


def test_a_forgotten_pin_can_be_replaced(people):
    people.handle("create", form(people))
    new = people.reset_pin("TEST01")
    with pytest.raises(Refused):
        people.handle("sign-in", {"code": "TEST01", "pin": PIN})
    assert people.handle("sign-in", {"code": "TEST01", "pin": new})


def test_profiles_are_refused_inside_a_git_repository(tmp_path):
    (tmp_path / ".git").mkdir()
    p = People(tmp_path / "people")
    with pytest.raises(NotAllowed, match="git"):
        p.handle("create", form(p))


def test_nothing_is_saved_if_the_folder_cannot_be_locked(people, monkeypatch):
    def fail(folder):
        raise NotAllowed("could not be made private")

    monkeypatch.setattr("pt11.people.make_private", fail)
    for _ in range(2):  # the folder exists the second time
        with pytest.raises(NotAllowed):
            people.handle("create", form(people))
    assert not list(people.folder.iterdir())


def test_over_the_wire(people):
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler(None, people))
    threading.Thread(target=server.serve_forever, daemon=True).start()

    def send(method, path, body=None, origin="http://localhost:3217"):
        c = HTTPConnection("127.0.0.1", server.server_port, timeout=10)
        c.request(method, path, body, {"Origin": origin})
        r = c.getresponse()
        return r.status, json.loads(r.read())

    try:
        assert send("GET", "/consent")[1]["practice"] is True
        assert send("GET", "/consent", origin="https://evil.example")[0] == 403
        assert send("POST", "/people/create", json.dumps(form(people)), "https://evil.example")[0] == 403
        status, me = send("POST", "/people/create", json.dumps(form(people)))
        assert status == 200 and me["code"] == "TEST01"
        assert send("POST", "/people/me", json.dumps({"session": "guess"}))[0] == 401
        for path, body in (("/people/create", "{"), ("/people/me", "[1]"), ("/people/_load", "{}")):
            assert send("POST", path, body)[0] in (400, 401)
    finally:
        server.shutdown()
