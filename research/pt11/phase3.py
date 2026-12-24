"""Phase 3: build systems B, C and D for every speaker and compare them with A.

    python -m pt11.phase3            # the real thing; needs a GPU
    python -m pt11.phase3 --quick    # tiny model, a few clips, NOT a real result

Order of work, so that the test set cannot influence any choice:
  1. train every candidate and score it on validation recordings;
  2. choose the settings and write them to chosen.json;
  3. only then transcribe the test recordings, once.
"""

from __future__ import annotations

import argparse
import json
import time
from collections.abc import Mapping, Sequence
from pathlib import Path

import numpy as np

from . import provenance
from .evaluate import by_speaker, results_table, write_csv
from .metrics import error_rate
from .phase1 import QUICK_LABEL
from .splits import rows_for_system
from .text import normalise

SYSTEMS = ("A", "B", "C", "D")
COMPARISONS = (("B", "A"), ("C", "A"), ("D", "A"), ("D", "B"), ("D", "C"))


def check_no_leak(system: str, speaker: str, use: Mapping[str, Sequence[Mapping]], every_test_phrase: set[str]) -> None:
    """Last check before training: stops if this system could learn something it must not."""
    learned = [*use["train"], *use["val"]]
    if bad := {normalise(r["transcript"]) for r in learned} & every_test_phrase:
        raise RuntimeError(f"{system}/{speaker}: test phrases in the training data: {sorted(bad)[:3]}")
    speakers = {r["speaker"] for r in learned}
    if system == "B" and speaker in speakers:
        raise RuntimeError(f"B/{speaker}: the test speaker is in the training data")
    if system in "CD" and speakers != {speaker}:
        raise RuntimeError(f"{system}/{speaker}: other speakers are in the personal data")


def choose(histories: Mapping[str, Sequence[Sequence[Mapping]]]) -> dict:
    """The learning rate and epoch with the lowest validation WER, averaged over the given speakers' runs.

    `histories` = {learning rate: [one history per speaker]}. Ties go to the earlier epoch.
    """
    options = []
    for rate, runs in histories.items():
        for epoch in range(1, min(map(len, runs)) + 1):
            options.append((float(np.mean([h[epoch - 1]["val_wer"] for h in runs])), epoch, rate))
    wer, epoch, rate = min(options, key=lambda o: (o[0], o[1]))
    return {"learning_rate": rate, "epoch": epoch, "validation_wer": wer}


def verdict(low: float, high: float) -> str:
    """Clear only if the whole 95% interval is on one side of zero."""
    return "fewer errors" if high < 0 else "more errors" if low > 0 else "not clear"


def differences_table(scored: Mapping[str, Sequence[Mapping]], bootstrap: dict) -> list[dict]:
    """Paired differences. Below zero = the first system makes fewer errors."""
    table = []
    for first, second in COMPARISONS:
        a, b = by_speaker(scored[first]), by_speaker(scored[second])
        groups = [(s, [s]) for s in a]
        if len(a) > 1:
            groups.append(("average of speakers", list(a)))
        if len(a) > 2:
            groups += [(f"average without {s}", [t for t in a if t != s]) for s in a]
        for name, who in groups:
            row = {"comparison": f"{first} - {second}", "speaker": name}
            for unit, label in (("word", "wer"), ("char", "cer")):
                d = error_rate({s: a[s] for s in who}, unit, **bootstrap, minus={s: b[s] for s in who})
                row |= {f"{label}_difference": round(d["value"], 4),
                        f"{label}_low": round(d["low"], 4), f"{label}_high": round(d["high"], 4)}  # fmt: skip
            row["wer_verdict"] = verdict(row["wer_low"], row["wer_high"])
            table.append(row)
    return table


def quick_use(rows: Sequence[Mapping], system: str, speaker: str, speakers: Sequence[str], n: int) -> dict:
    """A few of the shortest clips. 'test' is taken from validation so quick runs never touch the test set."""
    few = [r for r in rows if r["speaker"] in speakers]
    use = rows_for_system(few, system, speaker)
    own_val = [r for r in few if r["speaker"] == speaker and r["side"] == "val"]

    def shortest(rs, skip=0):
        return sorted(rs, key=lambda r: (float(r["seconds"]), r["utterance_id"]))[skip : skip + n]

    return {"train": shortest(use["train"]), "val": shortest(use["val"]), "test": shortest(own_val, skip=n)}


def save_choice(path: Path, chosen: dict) -> None:
    """Written before the test set is used. A different later choice is refused."""
    if path.exists() and json.loads(path.read_text(encoding="utf-8")) != chosen:
        raise RuntimeError(f"{path} differs from the new choice. The test set may already have been used.")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(chosen, indent=2) + "\n", encoding="utf-8")


def make_use(study, quick: bool) -> dict:
    """{(system, speaker): its train, validation and test recordings}, checked for leaks."""
    if quick:
        n, who = study.plan["clips_per_speaker"], study.speakers
        use = {(y, s): quick_use(study.rows, y, s, who, n) for y in SYSTEMS for s in who}
    else:
        use = {(y, s): rows_for_system(study.rows, y, s) for y in SYSTEMS for s in study.speakers}
    for (system, s), u in use.items():
        check_no_leak(system, s, u, study.test_phrases)
    return use


def run(config_path: Path, quick: bool = False, device: str | None = None) -> None:
    from .study import Study

    started = time.time()
    study = Study(config_path, quick, device)
    out, speakers, bootstrap = study.phase3_dir, study.speakers, study.base_cfg["bootstrap"]
    use = make_use(study, quick)
    study.load(r for u in use.values() for side in u.values() for r in side)

    def train(system: str, speaker: str, start: Sequence[Path] = (), start_choice: dict | None = None) -> dict:
        found = {}
        for rate in study.plan["learning_rates"]:
            print(f"system {system}, speaker {speaker}, learning rate {rate:g}", flush=True)
            folder = study.folder(system, speaker, rate)
            found[rate] = study.train(system, speaker, use[system, speaker], folder, rate, start, start_choice)
        return found

    # 1. Train. B's settings are chosen separately for each held-out speaker, using only the OTHER
    # speakers' validation recordings, so the held-out speaker has no influence on B at all.
    chosen: dict = {"B": {}}
    histories: dict = {"C": {}, "D": {}}
    for s in speakers:
        chosen["B"][s] = choose({rate: [h] for rate, h in train("B", s).items()})
        start = [study.adapter("B", s, chosen["B"][s])]
        for system, history in (("C", train("C", s)), ("D", train("D", s, start, chosen["B"][s]))):
            for rate, h in history.items():
                histories[system].setdefault(rate, []).append(h)

    # 2. Choose. C and D each use one setting for all speakers: one person's validation set is too small.
    for system in "CD":
        chosen[system] = choose(histories[system])
    save_choice(out / "chosen.json", chosen)
    print("chosen on validation data:", json.dumps(chosen), flush=True)

    # 3. Test every system on the same recordings.
    def adapters(system: str, s: str) -> list[Path]:
        b, own = study.adapter("B", s, chosen["B"][s]), chosen.get(system)
        if system in "AB":
            return [b] if system == "B" else []
        return [*([b] if system == "D" else []), study.adapter(system, s, own)]

    scored: dict[str, list[dict]] = {}
    for system in SYSTEMS:
        scored[system] = []
        for s in speakers:
            print(f"testing system {system}, speaker {s}", flush=True)
            checkpoint = out / "predictions" / f"{system}_{s}.json"
            settings = {"config": study.cfg, "chosen": chosen, "speaker": s}
            scored[system] += study.test(system, use[system, s]["test"], adapters(system, s), checkpoint, settings)

    write_csv(out / f"{study.prefix}predictions.csv", [r for y in SYSTEMS for r in scored[y]])
    results = [r for y in SYSTEMS for r in results_table(scored[y], bootstrap)]
    write_csv(out / f"{study.prefix}results.csv", results)
    differences = differences_table(scored, bootstrap)
    write_csv(out / f"{study.prefix}differences.csv", differences)
    about = provenance.record(
        {"phase3": study.cfg, "phase2": study.base_cfg, "split": study.data["split"], "model_used": study.model_cfg},
        quick,
    )
    about |= {"chosen": chosen, "device": study.device_name(), "seconds_this_session": round(time.time() - started, 1)}
    (out / "about.json").write_text(json.dumps(about, indent=2) + "\n", encoding="utf-8")

    if quick:
        print(f"*** {QUICK_LABEL} ***")
    for r in results:
        if not r["speaker"].startswith("average without"):
            print(f"{r['system']} {r['speaker']:>20}  WER {r['wer']:.1%} [{r['wer_low']:.1%}, {r['wer_high']:.1%}]")
    for r in differences:
        if not r["speaker"].startswith("average without"):
            print(f"{r['comparison']} {r['speaker']:>20}  WER {r['wer_difference']:+.1%} "
                  f"[{r['wer_low']:+.1%}, {r['wer_high']:+.1%}] {r['wer_verdict']}")  # fmt: skip
    print("saved to", out)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", type=Path, default=Path("configs/phase3.yaml"))
    ap.add_argument("--quick", action="store_true", help="tiny model, a few clips; NOT a real result")
    ap.add_argument("--device", choices=["cpu", "cuda"])
    a = ap.parse_args()
    run(a.config, a.quick, a.device)


if __name__ == "__main__":
    main()
