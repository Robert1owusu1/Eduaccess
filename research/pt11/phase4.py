"""Phase 4 (RQ4): personalise with more and more speech, and see how the error rate changes.

    python -m pt11.phase4            # the real thing; needs a GPU and a finished Phase 3
    python -m pt11.phase4 --quick    # needs a finished Phase 3 quick test; NOT a real result

The amounts are nested: the 2-minute set contains the whole 1-minute set, and so on.
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import time
from collections.abc import Mapping, Sequence
from pathlib import Path

import numpy as np
import yaml

from . import provenance
from .evaluate import by_speaker, write_csv
from .metrics import error_rate
from .phase1 import QUICK_LABEL
from .phase3 import check_no_leak, choose, make_use, save_choice, verdict

NUMBERS = ("word_errors", "words", "char_errors", "chars")


def minutes_of(rows: Sequence[Mapping]) -> float:
    return sum(float(r["seconds"]) for r in rows) / 60


def nested_subsets(rows: Sequence[Mapping], minutes: Sequence[float], seed: str) -> dict[float, list[Mapping]]:
    """One random order; each amount is the start of that order. Amounts the speaker does not have are left out."""
    order = sorted(rows, key=lambda r: r["utterance_id"])
    random.Random(seed).shuffle(order)
    out = {}
    for m in sorted(minutes):
        if minutes_of(order) <= m:
            break  # this would be all the speech, which Phase 3 already covers
        n = 1
        while minutes_of(order[:n]) < m:
            n += 1
        out[m] = order[:n]
    return out


def passes_needed(clips: int, batch_size: int, min_updates: int) -> int:
    """How often to go through a small set in one epoch, so that it gives enough learning steps."""
    n = 1
    while -(-clips * n // batch_size) < min_updates:
        n += 1
    return n


def read_phase3(study) -> tuple[dict, dict[str, list[dict]]]:
    """Phase 3's choices and scored predictions. Refuses a run made with other settings."""
    folder = study.phase3_dir
    if not (folder / "about.json").exists():
        raise RuntimeError(f"{folder} has no finished Phase 3 run. Run Phase 3{' --quick' * study.quick} first.")
    about = json.loads((folder / "about.json").read_text(encoding="utf-8"))
    then = about["config"]
    now = {"phase3": study.cfg, "phase2": study.base_cfg, "split": study.data["split"], "model_used": study.model_cfg}
    if then != now or about["real_result"] == study.quick:
        raise RuntimeError("Phase 3 was run with different settings. Run it again before Phase 4.")
    with open(folder / f"{study.prefix}predictions.csv", encoding="utf-8", newline="") as f:
        rows = [{**r, **{k: int(r[k]) for k in NUMBERS}} for r in csv.DictReader(f)]
    return about["chosen"], {y: [r for r in rows if r["system"] == y] for y in "ABCD"}


def curve_row(
    system: str, name: str, amount: str, minutes: float, clips: float,
    rows: Mapping[str, Sequence[Mapping]], general: Mapping[str, Sequence[Mapping]], bootstrap: dict,
) -> dict:  # fmt: skip
    """One point of the curve, with its paired change from system A on the same recordings."""
    out = {"system": system, "speaker": name, "amount": amount, "minutes": round(minutes, 2), "clips": round(clips, 1)}
    # Several random orders give several predictions per recording, so A's are repeated to match.
    repeats = {s: len(rows[s]) // len(general[s]) for s in rows}
    a = {s: [r for r in general[s] for _ in range(repeats[s])] for s in rows}
    for unit, label in (("word", "wer"), ("char", "cer")):
        e = error_rate(rows, unit, **bootstrap)
        d = error_rate(rows, unit, **bootstrap, minus=a)
        out |= {label: round(e["value"], 4), f"{label}_low": round(e["low"], 4), f"{label}_high": round(e["high"], 4),
                f"{label}_change": round(d["value"], 4), f"{label}_change_low": round(d["low"], 4),
                f"{label}_change_high": round(d["high"], 4)}  # fmt: skip
    out["compared_with_general"] = verdict(out["wer_change_low"], out["wer_change_high"])
    return out


def curves(points: Mapping[tuple[str, str, str], dict], general: Mapping[str, list], bootstrap: dict) -> list[dict]:
    """Per speaker, then the average over the speakers who have every amount, so that all points of the
    average describe the same people. `points[system, speaker, amount]` = {minutes, clips, rows}."""
    table = []
    for system in "CD":
        mine = {k[1:]: v for k, v in points.items() if k[0] == system}
        speakers, amounts = list(dict.fromkeys(s for s, _ in mine)), list(dict.fromkeys(a for _, a in mine))
        order = sorted((a for a in amounts if a != "all"), key=float) + (["all"] if "all" in amounts else [])
        for s in speakers:
            for a in (a for a in order if (s, a) in mine):
                p = mine[s, a]
                table.append(curve_row(system, s, a, p["minutes"], p["clips"], {s: p["rows"]}, general, bootstrap))
        full = [s for s in speakers if all((s, a) in mine for a in order)]
        if len(full) > 1:
            for a in order:
                ps = {s: mine[s, a] for s in full}
                table.append(
                    curve_row(system, f"average of {len(full)}", a, float(np.mean([p["minutes"] for p in ps.values()])),
                              float(np.mean([p["clips"] for p in ps.values()])),
                              {s: p["rows"] for s, p in ps.items()}, general, bootstrap)
                )  # fmt: skip
    return table


def run(config_path: Path, quick: bool = False, device: str | None = None) -> None:
    from .plots import plot_curves
    from .study import Study

    started = time.time()
    cfg = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    plan = cfg["quick"] if quick else cfg
    study = Study(config_path.resolve().parent.parent / cfg["phase3_config"], quick, device)
    chosen3, scored3 = read_phase3(study)
    general = by_speaker(scored3["A"])
    use = make_use(study, quick)
    out = study.runs / ("phase4_quick" if quick else "phase4")

    jobs = []  # (system, speaker, minutes, order, recordings)
    for s in study.speakers:
        for order in range(1, plan["orders"] + 1):
            for m, rows in nested_subsets(use["C", s]["train"], plan["minutes"], f"{cfg['seed']}:{s}:{order}").items():
                for system in "CD":  # C and D learn from the same recordings
                    jobs.append((system, s, m, order, rows))
    study.load(r for s in study.speakers for side in use["C", s].values() for r in side)

    # 1. Train every amount with the learning rate that Phase 3 chose.
    def folder(system: str, s: str, m: float, order: int) -> Path:
        return out / "adapters" / f"{system}_{s}_{m:g}min_order{order}"

    def start(system: str, s: str) -> list[Path]:
        return [study.adapter("B", s, chosen3["B"][s])] if system == "D" else []

    histories: dict = {}
    for i, (system, s, m, order, rows) in enumerate(jobs, 1):
        print(f"[{i}/{len(jobs)}] system {system}, speaker {s}, {m:g} minutes, order {order}", flush=True)
        part = {"train": rows, "val": use[system, s]["val"]}
        check_no_leak(system, s, part, study.test_phrases)
        rate = chosen3[system]["learning_rate"]
        begin = chosen3["B"][s] if system == "D" else None
        passes = passes_needed(len(rows), study.cfg["batch_size"], plan["min_updates_per_epoch"])
        h = study.train(system, s, part, folder(system, s, m, order), rate, start(system, s), begin, passes)
        histories.setdefault((system, m), []).append(h)

    # 2. Choose the number of epochs for each amount, on validation recordings: less speech may need more passes.
    chosen: dict = {"C": {}, "D": {}}
    for (system, m), runs in histories.items():
        chosen[system][f"{m:g}"] = choose({chosen3[system]["learning_rate"]: runs})
    save_choice(out / "chosen.json", chosen)
    print("chosen on validation data:", json.dumps(chosen), flush=True)

    # 3. Test. No speech = A for system C and B for system D. All speech = Phase 3's C and D.
    points: dict = {}
    for s in study.speakers:
        everything = use["C", s]["train"]
        for system, zero in (("C", "A"), ("D", "B")):
            points[system, s, "0"] = {"minutes": 0.0, "clips": 0, "rows": by_speaker(scored3[zero])[s]}
            points[system, s, "all"] = {"minutes": minutes_of(everything), "clips": len(everything),
                                        "rows": by_speaker(scored3[system])[s]}  # fmt: skip
    predictions = []
    for system, s, m, order, rows in jobs:
        name, c = folder(system, s, m, order).name, chosen[system][f"{m:g}"]
        print(f"testing {name}", flush=True)
        adapters = [*start(system, s), folder(system, s, m, order) / f"epoch_{c['epoch']}"]
        settings = {"config": study.cfg, "phase4": cfg, "chosen": chosen, "phase3_chosen": chosen3, "run": name}
        got = study.test(system, use[system, s]["test"], adapters, out / "predictions" / f"{name}.json", settings)
        predictions += [{"minutes_asked": m, "order": order, **r} for r in got]
        p = points.setdefault((system, s, f"{m:g}"), {"minutes": [], "clips": [], "rows": []})
        p["minutes"].append(minutes_of(rows))
        p["clips"].append(len(rows))
        p["rows"] += got
    for p in points.values():
        p["minutes"], p["clips"] = float(np.mean(p["minutes"])), float(np.mean(p["clips"]))

    table = curves(points, general, study.base_cfg["bootstrap"])
    write_csv(out / f"{study.prefix}curves.csv", table)
    if predictions:
        write_csv(out / f"{study.prefix}predictions.csv", predictions)
    plot_curves(table, out / f"{study.prefix}wer_by_minutes.png", QUICK_LABEL if quick else None)
    about = provenance.record({"phase4": cfg, "phase3": study.cfg, "model_used": study.model_cfg}, quick)
    about |= {"chosen": chosen, "phase3_chosen": chosen3, "device": study.device_name(),
              "seconds_this_session": round(time.time() - started, 1)}  # fmt: skip
    (out / "about.json").write_text(json.dumps(about, indent=2) + "\n", encoding="utf-8")

    if quick:
        print(f"*** {QUICK_LABEL} ***")
    for r in table:
        print(f"{r['system']} {r['speaker']:>14} {r['amount']:>5} ({r['minutes']:.1f} min)  WER {r['wer']:.1%} "
              f"[{r['wer_low']:.1%}, {r['wer_high']:.1%}]  against A: {r['compared_with_general']}")  # fmt: skip
    print("saved to", out)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", type=Path, default=Path("configs/phase4.yaml"))
    ap.add_argument("--quick", action="store_true", help="tiny model, a few clips; NOT a real result")
    ap.add_argument("--device", choices=["cpu", "cuda"])
    a = ap.parse_args()
    run(a.config, a.quick, a.device)


if __name__ == "__main__":
    main()
