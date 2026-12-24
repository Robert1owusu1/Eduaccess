"""Phase 1: check TORGO, count speech per speaker and save the phrase splits.

python -m pt11.phase1 --config configs/phase1.yaml            # the real thing
python -m pt11.phase1 --config configs/phase1.yaml --quick    # small sample, NOT a real result
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter
from collections.abc import Iterable
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import yaml

from . import provenance
from .splits import SIDES, find_leaks, split_phrases
from .text import normalise
from .torgo import Recording, choose_one_per_utterance, read_shard

QUICK_LABEL = "QUICK TEST - NOT A REAL RESULT"


def _read(args: tuple) -> list[Recording]:
    path, quality, max_groups = args
    return list(read_shard(path, quality, max_groups))


def check_file(path: Path, sha256: str) -> None:
    with open(path, "rb") as f:
        found = _digest(f)
    if found != sha256:
        raise RuntimeError(f"{path} is incomplete or changed (checksum differs). Delete it and download again.")


def _digest(f) -> str:
    h = hashlib.sha256()
    while block := f.read(1 << 20):
        h.update(block)
    return h.hexdigest()


def get_shards(ds: dict, root: Path, quick: bool) -> list[Path]:
    """Uses local files if present, otherwise downloads the pinned version. Always checks them."""
    names = sorted(ds["sha256"])
    names = names[-1:] if quick else names  # the last shard holds dysarthric speakers
    paths = []
    for name in names:
        p = root / ds["local_dir"] / name
        if not p.exists():
            from huggingface_hub import hf_hub_download

            p = Path(hf_hub_download(ds["repo_id"], f"data/{name}", repo_type="dataset", revision=ds["revision"]))
        check_file(p, ds["sha256"][name])
        paths.append(p)
    return paths


def split_rows(chosen: Iterable[Recording], side_of: dict[str, str]) -> list[dict]:
    return [
        {
            "utterance_id": r.utterance_id,
            "file": r.file,
            "speaker": r.speaker,
            "session": r.session,
            "mic": r.mic,
            "seconds": r.seconds,
            "side": side_of[normalise(r.transcript)],
            "phrase": normalise(r.transcript),
            "transcript": r.transcript,
        }
        for r in chosen
    ]


def summarise(rows: list[dict], recordings: list[Recording], speakers: dict) -> list[dict]:
    out = []
    for s in sorted({r.speaker for r in recordings}):
        mine = [r for r in rows if r["speaker"] == s]
        info = speakers.get(s, {})
        row = {
            "speaker": s,
            "group": "control" if s[1] == "C" else "dysarthric",
            "diagnosis": "none (control)" if s[1] == "C" else info.get("diagnosis", "unconfirmed"),
            "severity": info.get("severity", ""),
            "files": sum(r.speaker == s for r in recordings),
            "unusable_files": sum(r.speaker == s and bool(r.problem) for r in recordings),
            "utterances": len(mine),
            "minutes": round(sum(r["seconds"] for r in mine) / 60, 1),
            "sentences": sum(" " in r["phrase"] for r in mine),
            "head_mic_utterances": sum(r["mic"] == "headMic" for r in mine),
        }
        for side in SIDES:
            part = [r for r in mine if r["side"] == side]
            row[f"{side}_clips"] = len(part)
            row[f"{side}_minutes"] = round(sum(r["seconds"] for r in part) / 60, 1)
        row["test_words"] = sum(len(r["phrase"].split()) for r in mine if r["side"] == "test")
        out.append(row)
    return out


def _csv_text(rows: list[dict]) -> str:
    import io

    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(rows[0]) if rows else ["none"], lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def save_split(folder: Path, files: dict[str, str]) -> None:
    """The split is frozen: once saved, a different one is refused, not written over it."""
    for name, text in files.items():
        p = folder / name
        if p.exists() and p.read_text(encoding="utf-8") != text:
            raise RuntimeError(f"{p} already exists and differs. Use a new split name instead of changing it.")
    folder.mkdir(parents=True, exist_ok=True)
    for name, text in files.items():
        (folder / name).write_text(text, encoding="utf-8")


def run(config_path: Path, quick: bool = False, workers: int = 2) -> list[dict]:
    root = config_path.resolve().parent.parent
    cfg = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    speakers = yaml.safe_load((root / cfg["speakers_file"]).read_text(encoding="utf-8"))["speakers"]
    jobs = [(p, cfg["quality"], 1 if quick else None) for p in get_shards(cfg["dataset"], root, quick)]
    if len(jobs) == 1:
        recordings = _read(jobs[0])
    else:
        with ProcessPoolExecutor(workers) as pool:
            recordings = [r for part in pool.map(_read, jobs) for r in part]

    chosen = choose_one_per_utterance(recordings, cfg["microphone_order"])
    sp = cfg["split"]
    side_of = split_phrases(chosen, sp["fractions"], sp["seed"], sp["near_duplicate_ratio"])
    rows = split_rows(chosen, side_of)
    leaks = find_leaks(rows)
    if leaks:
        raise RuntimeError("data leakage:\n" + "\n".join(leaks[:20]))

    kept = {r.utterance_id for r in chosen}
    unusable = [
        {"file": r.file, "problem": r.problem, "seconds": r.seconds, "peak": r.peak,
         "other_microphone_used": r.utterance_id in kept, "transcript": r.transcript}
        for r in sorted(recordings, key=lambda r: r.file) if r.problem
    ]  # fmt: skip
    summary = summarise(rows, recordings, speakers)
    files = {
        "recordings.csv": _csv_text(rows),
        "phrases.csv": _csv_text([{"phrase": p, "side": s} for p, s in sorted(side_of.items())]),
        "unusable_files.csv": _csv_text(unusable),
        "summary.csv": _csv_text(summary),
    }
    about = provenance.record(cfg, quick)
    about["sha256"] = {n: hashlib.sha256(t.encode()).hexdigest() for n, t in files.items()}

    if quick:
        out = root / cfg["runs_dir"] / "phase1_quick"
        out.mkdir(parents=True, exist_ok=True)
        for n, t in files.items():
            (out / f"NOT_A_REAL_RESULT_{n}").write_text(t, encoding="utf-8")
    else:
        out = root / cfg["splits_dir"] / sp["name"]
        save_split(out, files)
    if quick or not (out / "about.json").exists():
        (out / "about.json").write_text(json.dumps(about, indent=2) + "\n", encoding="utf-8")

    if quick:
        print(f"*** {QUICK_LABEL} ***")
    print(f"{len(recordings)} files, {len(chosen)} utterances kept, {len(side_of)} phrases")
    print("unusable files:", dict(Counter(u["problem"] for u in unusable)))
    print("leakage check: passed")
    cols = ("speaker", "diagnosis", "severity", "utterances", "minutes", "train_clips", "train_minutes",
            "val_clips", "test_clips", "test_words")  # fmt: skip
    print(" | ".join(cols))
    for s in summary:
        print(" | ".join(str(s[c]) for c in cols))
    print("saved to", out)
    return summary


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", type=Path, default=Path("configs/phase1.yaml"))
    ap.add_argument("--quick", action="store_true", help="small sample on CPU; NOT a real result")
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args()
    run(a.config, a.quick, a.workers)


if __name__ == "__main__":
    main()
