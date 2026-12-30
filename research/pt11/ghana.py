"""Phase 5: loads the Ghanaian recordings from a private folder on your own computer.

    python -m pt11.ghana new ~/pt11_private      # make an empty folder with the templates
    python -m pt11.ghana check ~/pt11_private    # check everything; changes nothing
    python -m pt11.ghana split ~/pt11_private    # check, then save the phrase split inside that folder
    python -m pt11.ghana demo                    # try it with artificial beeps, not speech

Nothing here uses the internet. The loader stops if ethics approval or consent is missing, if the
folder could end up on GitHub, or if it is running on Kaggle or Colab.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import shutil
import subprocess
import tempfile
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from datetime import date
from math import gcd
from pathlib import Path

import numpy as np
import yaml

from .evaluate import write_csv
from .splits import find_leaks, group_near_duplicates, split_phrases
from .text import normalise
from .torgo import SAMPLE_RATE, Recording, find_problem

ROOT = Path(__file__).parent.parent
KAGGLE = Path("/kaggle")  # exists only on Kaggle
TEMPLATES = ROOT / "templates" / "ghana"
AUDIO = (".wav", ".flac")
# GD01 = Ghana, dysarthria. GC01 = Ghana, comparison speaker without an impairment.
_NAME = re.compile(r"(?P<code>G[DC]\d{2})_S(?P<session>\d+)_(?P<phrase>P\d{3})_T(?P<take>\d+)\.(?:wav|flac)")
CONSENTS = ("consent_recording", "consent_storage", "consent_research")
PARTICIPANT_COLUMNS = (
    "code", "group", "diagnosis", "adult_18_or_over", "consent_date", *CONSENTS, "consent_listener_test", "withdrawn",
)  # fmt: skip


class NotAllowed(RuntimeError):
    """The recordings must not be used yet, or not here."""


def parse_name(name: str) -> dict:
    """'GD01_S2_P014_T1.wav' -> participant GD01, session 2, phrase P014, take 1."""
    m = _NAME.fullmatch(name)
    if not m:
        raise ValueError(f"not a valid file name: {name!r}. Expected something like GD01_S2_P014_T1.wav")
    return {"code": m["code"], "session": int(m["session"]), "phrase": m["phrase"], "take": int(m["take"])}


def check_place(folder: Path) -> None:
    """Recordings may be opened only on your own computer, outside every git repository and synced folder."""
    folder = folder.expanduser().resolve()
    if KAGGLE.exists() or "COLAB_RELEASE_TAG" in os.environ or "KAGGLE_KERNEL_RUN_TYPE" in os.environ:
        raise NotAllowed("Ghanaian recordings must not be used on Kaggle or Colab.")
    for p in (folder, *folder.parents):
        if (p / ".git").exists():
            raise NotAllowed(f"{folder} is inside the git repository {p}. Choose a folder outside it.")
        if re.search(r"dropbox|google ?drive|onedrive|icloud", p.name, re.IGNORECASE):
            raise NotAllowed(f"{folder} looks like a folder that is copied to the internet ({p.name}).")


def _read_csv(path: Path, columns: Iterable[str]) -> list[dict]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if tuple(reader.fieldnames or ()) != tuple(columns):
            raise ValueError(f"{path.name} must have exactly these columns: {', '.join(columns)}. "
                             "Never add names, phone numbers or addresses.")  # fmt: skip
        return [{k: (v or "").strip() for k, v in row.items()} for row in reader]


def _unique(rows: list[dict], key: str, file: str) -> dict[str, dict]:
    repeated = [k for k, n in Counter(r[key] for r in rows).items() if n > 1]
    if repeated:
        raise ValueError(f"{file}: {repeated[0]} appears more than once")
    return {r[key]: r for r in rows}


def check_ethics(folder: Path) -> date:
    e = yaml.safe_load((folder / "ethics.yaml").read_text(encoding="utf-8")) or {}
    if e.get("approved") is not True or not e.get("committee") or not e.get("approval_reference"):
        raise NotAllowed("ethics.yaml does not show an approved study with a committee and reference number.")
    if not isinstance(e.get("approval_date"), date) or e["approval_date"] > date.today():
        raise NotAllowed("ethics.yaml needs the approval date, written as YYYY-MM-DD, and not in the future.")
    return e["approval_date"]


def read_participants(folder: Path, approved_on: date) -> dict[str, dict]:
    """Everyone listed here must be an adult who agreed to recording, storage and research use."""
    people = _unique(_read_csv(folder / "participants.csv", PARTICIPANT_COLUMNS), "code", "participants.csv")
    for code, p in people.items():
        if not re.fullmatch(r"G[DC]\d{2}", code):
            raise ValueError(f"participants.csv: {code!r} is not a code such as GD01 or GC01. Never use a name.")
        expected = ("dysarthria", "cerebral palsy") if code[1] == "D" else ("comparison", "none")
        if (p["group"], p["diagnosis"]) != expected:
            raise ValueError(f"{code}: group and diagnosis must be {expected[0]!r} and {expected[1]!r}")
        for column in ("adult_18_or_over", *CONSENTS, "consent_listener_test", "withdrawn"):
            if p[column] not in ("yes", "no"):
                raise ValueError(f"{code}: {column} must be yes or no")
        if p["withdrawn"] == "yes":
            continue  # their files are checked in load()
        if p["adult_18_or_over"] != "yes":
            raise NotAllowed(f"{code} is not confirmed as an adult. PT11 includes adults only.")
        if missing := [c for c in CONSENTS if p[c] != "yes"]:
            raise NotAllowed(f"{code} has not given: {', '.join(missing)}")
        try:
            agreed = date.fromisoformat(p["consent_date"])
        except ValueError:
            raise ValueError(f"{code}: consent_date must be written as YYYY-MM-DD") from None
        if not approved_on <= agreed <= date.today():
            raise NotAllowed(f"{code}: consent_date must be after the ethics approval and not in the future")
    return people


def read_phrases(folder: Path) -> dict[str, str]:
    phrases = _unique(_read_csv(folder / "phrases.csv", ("phrase_id", "text", "category")), "phrase_id", "phrases.csv")
    for pid, r in phrases.items():
        if not re.fullmatch(r"P\d{3}", pid) or not normalise(r["text"]):
            raise ValueError(f"phrases.csv: {pid!r} needs an id such as P001 and some text")
        if r["text"].startswith("EXAMPLE"):
            raise ValueError(f"phrases.csv: replace the example phrase {pid}")
    same = Counter(normalise(r["text"]) for r in phrases.values())
    if repeated := [t for t, n in same.items() if n > 1]:
        raise ValueError(f"phrases.csv: the phrase {repeated[0]!r} is listed twice")
    return {pid: r["text"] for pid, r in phrases.items()}


def load_audio_file(path: Path) -> np.ndarray:
    """Mono, 16 kHz. Phone recordings at higher rates are converted properly."""
    import soundfile as sf
    from scipy.signal import resample_poly

    x, rate = sf.read(path, dtype="float32", always_2d=True)
    if rate < SAMPLE_RATE:
        raise ValueError(f"{path.name}: recorded at {rate} Hz. Use at least {SAMPLE_RATE} Hz.")
    x = x.mean(axis=1)
    if rate != SAMPLE_RATE and len(x):
        g = gcd(rate, SAMPLE_RATE)
        x = resample_poly(x, SAMPLE_RATE // g, rate // g)
    return x.astype(np.float32)


def load(folder: Path, quality: Mapping) -> list[Recording]:
    """Every recording that may be used, one per participant, session and phrase."""
    folder = folder.expanduser().resolve()
    check_place(folder)
    people = read_participants(folder, check_ethics(folder))
    phrases = read_phrases(folder)

    takes: dict[tuple, list[tuple[int, Path]]] = defaultdict(list)
    for path in sorted((folder / "recordings").rglob("*")):
        if path.is_dir() or path.name.startswith("."):
            continue
        if path.suffix.lower() not in AUDIO:
            raise ValueError(f"{path.name}: only .wav and .flac files belong in recordings/")
        n = parse_name(path.name)
        if n["code"] not in people:
            raise NotAllowed(f"{path.name}: {n['code']} is not in participants.csv, so there is no record of consent")
        if people[n["code"]]["withdrawn"] == "yes":
            raise NotAllowed(f"{n['code']} has withdrawn. Delete all of their recordings, including backups.")
        if path.parent.name != n["code"]:
            raise ValueError(f"{path.name} is in the folder {path.parent.name}, not {n['code']}")
        if n["phrase"] not in phrases:
            raise ValueError(f"{path.name}: {n['phrase']} is not in phrases.csv")
        takes[n["code"], n["session"], n["phrase"]].append((n["take"], path))

    out = []
    for (code, session, phrase), found in sorted(takes.items()):
        _, path = max(found)  # a second take is made because the first went wrong
        x = load_audio_file(path)
        seconds, peak = len(x) / SAMPLE_RATE, float(np.abs(x).max()) if len(x) else 0.0
        out.append(
            Recording(path.name, code, session, "phone", phrase, phrases[phrase], round(seconds, 3), round(peak, 5),
                      find_problem(seconds, peak, quality))
        )  # fmt: skip
    return out


def known_from_torgo(ours: set[str], torgo: set[str], ratio: float) -> set[str]:
    """Our phrases that TORGO also has, or nearly has."""
    return {p for g in group_near_duplicates(ours | torgo, ratio) if torgo.intersection(g) for p in g} & ours


def split(recordings: list[Recording], torgo_phrases: Iterable[str], cfg: Mapping) -> dict[str, str]:
    """{phrase: side}. A phrase that TORGO also has (or nearly has) is never tested, because system B may know it."""
    ratio = cfg["near_duplicate_ratio"]
    known = known_from_torgo({normalise(r.transcript) for r in recordings}, set(torgo_phrases), ratio)
    new = [r for r in recordings if normalise(r.transcript) not in known]
    sides = split_phrases(new, cfg["fractions"], cfg["seed"], ratio) if new else {}
    return sides | dict.fromkeys(known, "train")


def check(folder: Path, cfg: Mapping, save: bool = False) -> list[dict]:
    recordings = load(folder, cfg["quality"])
    usable = [r for r in recordings if not r.problem]
    if not usable:
        raise ValueError("there are no usable recordings yet")
    with open(ROOT / cfg["torgo_phrases"], encoding="utf-8", newline="") as f:
        torgo = [r["phrase"] for r in csv.DictReader(f)]
    sides = split(usable, torgo, cfg["split"])
    rows = [
        {"utterance_id": r.utterance_id, "file": r.file, "speaker": r.speaker, "session": r.session, "mic": r.mic,
         "seconds": r.seconds, "side": sides[normalise(r.transcript)], "phrase": normalise(r.transcript),
         "transcript": r.transcript}
        for r in usable
    ]  # fmt: skip
    if leaks := find_leaks(rows):
        raise RuntimeError(f"data leakage: {leaks[:5]}")

    print("code | recordings | minutes | train | val | test")
    for code in sorted({r["speaker"] for r in rows}):
        mine = [r for r in rows if r["speaker"] == code]
        n = Counter(r["side"] for r in mine)
        minutes = sum(r["seconds"] for r in mine) / 60
        print(f"{code} | {len(mine)} | {minutes:.1f} | {n['train']} | {n['val']} | {n['test']}")
    for r in recordings:
        if r.problem:
            print(f"record again: {r.file} ({r.problem}, {r.seconds} s)")
    shared = len(known_from_torgo(set(sides), set(torgo), cfg["split"]["near_duplicate_ratio"]))
    print(f"{len(sides)} phrases; {shared} also in TORGO (or nearly), so used for training only. Leakage check: passed")
    empty = [s for s in ("train", "val", "test") if s not in sides.values()]
    if empty:
        problem = f"no phrases for: {', '.join(empty)}. Record more phrases that differ clearly from each other."
        if save:
            raise ValueError(problem)
        print("WARNING:", problem)

    if save:
        out = folder.expanduser().resolve() / "splits" / cfg["split"]["name"]
        if out.exists():
            raise RuntimeError(f"{out} already exists. A split is never changed; use a new name in the config.")
        out.mkdir(parents=True)
        write_csv(out / "recordings.csv", rows)
        write_csv(out / "phrases.csv", [{"phrase": p, "side": s} for p, s in sorted(sides.items())])
        (out / "about.json").write_text(json.dumps({"config": dict(cfg)}, indent=2) + "\n", encoding="utf-8")
        print("saved to", out)
    return rows


def make_private(folder: Path) -> None:
    """Only your own user account can open the folder and what is later put inside it."""
    if os.name != "nt":
        folder.chmod(0o700)
        return
    # Windows ignores chmod, so its own permission tool is used. It stops if any step fails.
    tools = Path(os.environ["SYSTEMROOT"]) / "System32"

    def run(tool: str, *args: str) -> str:
        done = subprocess.run([str(tools / tool), *args], capture_output=True, text=True, errors="replace")
        if done.returncode:
            raise NotAllowed(f"{folder} could not be made private: {(done.stderr or done.stdout).strip()}")
        return done.stdout

    me = run("whoami.exe", "/user", "/fo", "csv", "/nh").strip().rsplit(",", 1)[-1].strip('"')
    run("icacls.exe", str(folder), "/reset")
    run("icacls.exe", str(folder), "/inheritance:r", "/grant:r", f"*{me}:(OI)(CI)F")


def new(folder: Path) -> None:
    folder = folder.expanduser().resolve()
    check_place(folder)
    if folder.exists() and any(folder.iterdir()):
        raise FileExistsError(f"{folder} is not empty")
    folder.mkdir(parents=True, exist_ok=True)
    make_private(folder)  # before anything is put inside
    (folder / "recordings").mkdir()
    for t in TEMPLATES.iterdir():
        shutil.copy(t, folder)
    print(f"Made {folder}. Read docs/phase5.md before recording anyone.")


def make_demo(folder: Path) -> None:
    """An artificial study: beeps instead of speech, and invented codes."""
    import soundfile as sf

    today = date.today().isoformat()
    (folder / "ethics.yaml").write_text(
        f"approved: true\ncommittee: DEMO\napproval_reference: DEMO\napproval_date: {today}\n", encoding="utf-8"
    )
    texts = [
        "red cup", "open the window", "my brother is outside", "seven birds", "please call a taxi", "cold water",
        "where is the market", "turn off the radio", "yesterday it rained", "new shoes", "she reads every night",
        "close your eyes", "big yellow bus", "we will travel tomorrow", "sweet mango", "the baby is sleeping",
    ]  # fmt: skip
    write_csv(folder / "phrases.csv", [{"phrase_id": f"P{i:03d}", "text": t, "category": "demo"}
                                       for i, t in enumerate(texts, 1)])  # fmt: skip
    people = [("GD01", "dysarthria", "cerebral palsy"), ("GC01", "comparison", "none")]
    write_csv(folder / "participants.csv", [
        dict(zip(PARTICIPANT_COLUMNS, (c, g, d, "yes", today, "yes", "yes", "yes", "no", "no"), strict=True))
        for c, g, d in people
    ])  # fmt: skip
    for code, _, _ in people:
        (folder / "recordings" / code).mkdir(parents=True)
        for i in range(1, len(texts) + 1):
            t = np.arange(44_100) / 44_100
            beep = 0.3 * np.sin(2 * np.pi * (200 + 20 * i) * t)
            sf.write(folder / "recordings" / code / f"{code}_S1_P{i:03d}_T1.wav", beep, 44_100)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=["new", "check", "split", "demo"])
    ap.add_argument("folder", type=Path, nargs="?")
    ap.add_argument("--config", type=Path, default=ROOT / "configs" / "phase5.yaml")
    a = ap.parse_args()
    cfg = yaml.safe_load(a.config.read_text(encoding="utf-8"))
    if a.action == "demo":
        with tempfile.TemporaryDirectory() as tmp:
            make_demo(Path(tmp))
            print("*** DEMO WITH ARTIFICIAL BEEPS - NOT REAL DATA ***")
            check(Path(tmp), cfg)
        return
    if a.folder is None:
        ap.error("give the private folder")
    try:
        if a.action == "new":
            new(a.folder)
        else:
            check(a.folder, cfg, save=a.action == "split")
    except (NotAllowed, ValueError, FileNotFoundError, FileExistsError, RuntimeError) as e:
        raise SystemExit(f"STOPPED: {e}") from None


if __name__ == "__main__":
    main()
