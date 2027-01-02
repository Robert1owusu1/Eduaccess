"""Profiles and consent for people who use the system. The speech engine (pt11.server) uses this.

    python -m pt11.people reset TEST01    # a new PIN for someone who forgot theirs

There is no name, age or diagnosis in a profile: only a code, a scrambled PIN, and every answer with its date.
Each person has one folder, outside this repository, that only your own user account can open.

PRACTICE ONLY until two things are true: ethics.yaml in the people folder shows an approval, and the wording in
assets/consent.json is marked as approved. Practice profiles are called TEST01, TEST02, ... and can never record.
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import re
import secrets
import threading
import time
from collections.abc import Callable, Mapping
from datetime import datetime, timezone
from pathlib import Path

import yaml

from .ghana import NotAllowed, check_ethics, check_place, make_private

FOLDER = Path.home() / "pt11_people"
WORDING = Path(__file__).parent / "assets" / "consent.json"
IDLE = 30 * 60  # seconds without use before someone is signed out
TRIES, PAUSE = 5, 60  # wrong PINs in a row, then seconds to wait
_CODE = re.compile(r"(?:TEST|U)\d{2,4}")


class Refused(Exception):
    """A message that can be shown to the user as it is."""


class SignedOut(Refused):
    pass


def scramble(pin: str, salt: bytes) -> str:
    return hashlib.scrypt(pin.encode(), salt=salt, n=2**14, r=8, p=1).hex()


def check_pin(pin) -> str:
    if not isinstance(pin, str) or not re.fullmatch(r"[0-9]{6,12}", pin):
        raise Refused("Use 6 to 12 numbers for the PIN.")
    steps = {int(b) - int(a) for a, b in zip(pin, pin[1:], strict=False)}
    if steps in ({0}, {1}, {-1}):  # 111111, 123456, 654321
        raise Refused("That PIN is too easy to guess. Use another one.")
    return pin


class People:
    def __init__(self, folder: Path = FOLDER, wording: Path = WORDING, now: Callable[[], float] = time.time):
        self.folder, self.now, self.lock = folder.expanduser().resolve(), now, threading.Lock()
        raw = wording.read_text(encoding="utf-8")
        self.wording = json.loads(raw)
        if self.wording["approved"] is True and "[TO FILL IN" in raw:
            raise NotAllowed("consent.json is marked as approved, but parts of it are not filled in.")
        # Names the exact words someone agreed to. Any change gives a new version, and everyone is asked again.
        words = {k: v for k, v in self.wording.items() if k != "approved"}
        self.version = hashlib.sha256(json.dumps(words, sort_keys=True).encode()).hexdigest()[:12]
        self.needed = {q["id"]: q["needed"] for q in self.wording["questions"]}
        self.sessions: dict[str, tuple[str, float]] = {}
        self.wrong: dict[str, tuple[int, float]] = {}

    # What the page needs

    def practice(self) -> bool:
        """True unless the study and the wording are both approved. Anything unclear counts as not approved."""
        if self.wording["approved"] is not True:
            return True
        try:
            check_ethics(self.folder)
        except (NotAllowed, OSError, ValueError, AttributeError, yaml.YAMLError):
            return True
        return False

    def consent(self) -> dict:
        return {**self.wording, "version": self.version, "practice": self.practice()}

    def handle(self, action: str, data: Mapping) -> dict:
        does = {"create": self.create, "sign-in": self.sign_in, "me": self.me, "answer": self.answer,
                "sign-out": self.sign_out}.get(action)  # fmt: skip
        if does is None:
            raise Refused("Not found")
        with self.lock:
            return does(data)

    def create(self, data: Mapping) -> dict:
        practice = self.practice()
        if data.get("practice") is not practice:
            raise Refused("The rules have changed since this page was opened. Load the page again.")
        if data.get("adult") is not True:
            raise Refused("Only adults aged 18 or older can take part.")
        answers, pin = self._answers(data), check_pin(data.get("pin"))
        if refused := [i for i, needed in self.needed.items() if needed and not answers[i]]:
            raise Refused(f"A profile needs a yes to: {', '.join(refused)}. Nothing was saved.")
        check_place(self.folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        make_private(self.folder)  # every time: it may have been made by hand, or locking may have failed before
        prefix = "TEST" if practice else "U"
        used = [int(p.name[len(prefix) :]) for p in self.folder.glob(f"{prefix}[0-9]*") if _CODE.fullmatch(p.name)]
        code, salt = f"{prefix}{max(used, default=0) + 1:02d}", secrets.token_bytes(16)
        (self.folder / code).mkdir()
        self._save({"code": code, "practice": practice, "adult_18_or_over": True, "salt": salt.hex(),
                    "pin": scramble(pin, salt), "consent": [self._record(answers)]})  # fmt: skip
        return self._start(code)

    def sign_in(self, data: Mapping) -> dict:
        code = str(data.get("code", "")).strip().upper()
        count, since = self.wrong.get(code, (0, 0.0))
        if count >= TRIES:
            if self.now() - since < PAUSE:
                raise Refused("Too many wrong tries. Wait one minute, then try again.")
            count = 0
        try:
            p = self._load(code)
            right = hmac.compare_digest(scramble(str(data.get("pin", "")), bytes.fromhex(p["salt"])), p["pin"])
        except FileNotFoundError:
            right = False
        if not right:
            if _CODE.fullmatch(code):  # other text cannot be a profile, and must not fill the memory
                self.wrong[code] = (count + 1, self.now())
            raise Refused("The code or the PIN is not right.")
        self.wrong.pop(code, None)
        return self._start(code)

    def me(self, data: Mapping) -> dict:
        return self._view(self._load(self._who(data)))

    def answer(self, data: Mapping) -> dict:
        """New answers are added to the earlier ones, so it stays clear what was agreed and when."""
        p = self._load(self._who(data))
        p["consent"].append(self._record(self._answers(data)))
        self._save(p)
        return self._view(p)

    def sign_out(self, data: Mapping) -> dict:
        self.sessions.pop(str(data.get("session")), None)
        return {}

    # The gate. Every later step that records, keeps or uses a voice must ask here first.

    def why_not_record(self, code: str) -> str:
        """Empty if this person may be recorded now. Otherwise the reason why not."""
        return self._why_not(self._load(code))

    def _why_not(self, p: Mapping) -> str:
        last = p["consent"][-1]
        if not all(last["answers"].get(i) is True for i, needed in self.needed.items() if needed):
            return "You have not agreed to be recorded, so nothing can be recorded."
        if p["practice"]:
            return "This is a practice profile, so nothing can be recorded."
        if self.practice():
            return "The study is not approved, so nothing can be recorded."
        if last["version"] != self.version:
            return "The explanation has changed. Read it and answer again first."
        return "" if p["adult_18_or_over"] is True else "Only adults aged 18 or older can take part."

    def reset_pin(self, code: str) -> str:
        p, salt = self._load(code), secrets.token_bytes(16)
        while True:
            pin = f"{secrets.randbelow(10**6):06d}"
            try:
                check_pin(pin)
                break
            except Refused:
                continue
        self._save({**p, "salt": salt.hex(), "pin": scramble(pin, salt)})
        return pin

    # Inside

    def _answers(self, data: Mapping) -> dict[str, bool]:
        answers = data.get("answers")
        if not isinstance(answers, dict) or set(answers) != set(self.needed):
            raise Refused("Answer every question with yes or no.")
        if not all(isinstance(a, bool) for a in answers.values()):
            raise Refused("Answer every question with yes or no.")
        # Only a yes depends on the exact words. Saying no must work from any page, however old.
        if any(answers.values()) and data.get("version") != self.version:
            raise Refused("The explanation has changed since this page was opened. Load the page again.")
        return answers

    def _record(self, answers: Mapping) -> dict:
        when = datetime.fromtimestamp(self.now(), timezone.utc).isoformat(timespec="seconds")
        return {"when": when, "version": self.version, "answers": dict(answers)}

    def _start(self, code: str) -> dict:
        session = secrets.token_urlsafe(32)
        self.sessions = {k: v for k, v in self.sessions.items() if v[1] > self.now()}
        self.sessions[session] = (code, self.now() + IDLE)
        return {"session": session, **self._view(self._load(code))}

    def _who(self, data: Mapping) -> str:
        session = str(data.get("session"))
        code, until = self.sessions.get(session, ("", 0.0))
        if until <= self.now():
            self.sessions.pop(session, None)
            raise SignedOut("You were signed out. Sign in again.")
        self.sessions[session] = (code, self.now() + IDLE)
        return code

    def _view(self, p: Mapping) -> dict:
        last = p["consent"][-1]
        return {"code": p["code"], "practice": p["practice"], "answers": last["answers"], "when": last["when"],
                "outdated": last["version"] != self.version, "why_not_record": self._why_not(p)}  # fmt: skip

    def _path(self, code: str) -> Path:
        if not _CODE.fullmatch(code):  # also keeps ../ out
            raise FileNotFoundError(code)
        return self.folder / code / "profile.json"

    def _load(self, code: str) -> dict:
        return json.loads(self._path(code).read_text(encoding="utf-8"))

    def _save(self, p: Mapping) -> None:
        path = self._path(p["code"])
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(p, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, path)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=["reset"])
    ap.add_argument("code")
    a = ap.parse_args()
    try:
        print(f"New PIN for {a.code}: {People().reset_pin(a.code)}")
    except FileNotFoundError:
        raise SystemExit(f"There is no profile {a.code}.") from None


if __name__ == "__main__":
    main()
