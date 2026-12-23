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
import copy
import json
import time
from collections.abc import Mapping, Sequence
from pathlib import Path

import numpy as np
import yaml

from . import provenance
from .evaluate import by_speaker, predict_with_resume, results_table, score_rows, write_csv
from .metrics import error_rate
from .phase1 import QUICK_LABEL, get_shards
from .phase2 import load_split
from .splits import rows_for_system
from .text import normalise
from .torgo import load_audio, parse_name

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
            row["wer_verdict"] = (
                "fewer errors" if row["wer_high"] < 0 else "more errors" if row["wer_low"] > 0 else "not clear"
            )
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


def run(config_path: Path, quick: bool = False, device: str | None = None) -> None:
    import torch

    from .train import Recipe, merge_adapters, train_adapter
    from .whisper import load, transcribe

    started = time.time()
    root = config_path.resolve().parent.parent
    cfg = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    base_cfg = yaml.safe_load((root / cfg["baseline_config"]).read_text(encoding="utf-8"))
    data = yaml.safe_load((root / base_cfg["data_config"]).read_text(encoding="utf-8"))
    device = device or ("cuda" if torch.cuda.is_available() else "cpu")
    model_cfg = base_cfg["quick_model"] if quick else base_cfg["model"]
    plan = cfg["quick"] if quick else cfg
    decoding = base_cfg["decoding"]
    out = root / data["runs_dir"] / ("phase3_quick" if quick else "phase3")

    rows = load_split(root / data["splits_dir"] / data["split"]["name"])
    test_phrases = {normalise(r["transcript"]) for r in rows if r["side"] == "test"}
    speakers = sorted({r["speaker"] for r in rows if not parse_name(r["file"]).is_control})
    if quick:
        speakers = plan["speakers"]
        use = {(y, s): quick_use(rows, y, s, speakers, plan["clips_per_speaker"]) for y in SYSTEMS for s in speakers}
    else:
        use = {(y, s): rows_for_system(rows, y, s) for y in SYSTEMS for s in speakers}
    for (system, s), u in use.items():
        check_no_leak(system, s, u, test_phrases)

    print(f"{model_cfg['name']} on {device}, speakers {', '.join(speakers)}", flush=True)
    files = {r["file"] for u in use.values() for side in u.values() for r in side}
    audio = load_audio(get_shards(data["dataset"], root, quick), files)

    # Loaded once and copied in memory, so a lost connection cannot stop a long run half-way.
    original, processor = load(model_cfg["name"], model_cfg["revision"], "cpu")

    def base(adapters: Sequence[Path] = (), half: bool = False):
        """Full precision for training; the same precision as system A for testing."""
        model = merge_adapters(copy.deepcopy(original), adapters)
        return model.to(device, dtype=torch.float16 if half and device == "cuda" else torch.float32).eval()

    processor.tokenizer.set_prefix_tokens(
        language=decoding["language"], task=decoding["task"], predict_timestamps=False
    )

    def folder(system: str, speaker: str, rate: float) -> Path:
        return out / "adapters" / f"{system}_{speaker}_lr{rate:g}"

    def train(system: str, speaker: str, start: Sequence[Path] = (), start_choice: dict | None = None) -> dict:
        found = {}
        for rate in plan["learning_rates"]:
            print(f"system {system}, speaker {speaker}, learning rate {rate:g}", flush=True)
            recipe = Recipe(
                learning_rate=rate, epochs=plan["epochs"][system], r=cfg["lora"]["r"], alpha=cfg["lora"]["alpha"],
                dropout=cfg["lora"]["dropout"], target_modules=tuple(cfg["lora"]["target_modules"]),
                batch_size=cfg["batch_size"], warmup_steps=cfg["warmup_steps"],
                max_grad_norm=cfg["max_grad_norm"], seed=cfg["seed"],
            )  # fmt: skip
            u = use[system, speaker]
            found[rate] = train_adapter(
                lambda: base(start), processor, u["train"], u["val"], audio, folder(system, speaker, rate), recipe,
                decoding, {"model": model_cfg, "system": system, "speaker": speaker, "starts_from": start_choice},
            )  # fmt: skip
        return found

    def adapter(system: str, speaker: str, c: dict) -> Path:
        return folder(system, speaker, c["learning_rate"]) / f"epoch_{c['epoch']}"

    # 1. Train. B's settings are chosen separately for each held-out speaker, using only the OTHER
    # speakers' validation recordings, so the held-out speaker has no influence on B at all.
    chosen: dict = {"B": {}}
    histories: dict = {"C": {}, "D": {}}
    for s in speakers:
        chosen["B"][s] = choose({rate: [h] for rate, h in train("B", s).items()})
        start = [adapter("B", s, chosen["B"][s])]
        for system, history in (("C", train("C", s)), ("D", train("D", s, start, chosen["B"][s]))):
            for rate, h in history.items():
                histories[system].setdefault(rate, []).append(h)

    # 2. Choose. C and D each use one setting for all speakers: one person's validation set is too small.
    for system in "CD":
        chosen[system] = choose(histories[system])
    chosen_file = out / "chosen.json"
    if chosen_file.exists() and json.loads(chosen_file.read_text(encoding="utf-8")) != chosen:
        raise RuntimeError(f"{chosen_file} differs from the new choice. The test set may already have been used.")
    chosen_file.write_text(json.dumps(chosen, indent=2) + "\n", encoding="utf-8")
    print("chosen on validation data:", json.dumps(chosen), flush=True)

    # 3. Test every system on the same recordings.
    adapters = {
        "A": lambda s: [],
        "B": lambda s: [adapter("B", s, chosen["B"][s])],
        "C": lambda s: [adapter("C", s, chosen["C"])],
        "D": lambda s: [adapter("B", s, chosen["B"][s]), adapter("D", s, chosen["D"])],
    }
    scored: dict[str, list[dict]] = {}
    for system in SYSTEMS:
        scored[system] = []
        for s in speakers:
            print(f"testing system {system}, speaker {s}", flush=True)
            loaded: list = []
            paths = adapters[system](s)

            def predict(batch, loaded=loaded, paths=paths):
                if not loaded:  # nothing is loaded when the results are already saved
                    loaded.append(base(paths, half=True))
                return transcribe(loaded[0], processor, [audio[r["file"]] for r in batch], decoding)

            settings = {"model": model_cfg, "decoding": decoding, "split": data["split"], "config": cfg,
                        "chosen": chosen, "system": system, "speaker": s}  # fmt: skip
            test = use[system, s]["test"]
            checkpoint = out / "predictions" / f"{system}_{s}.json"
            predictions = predict_with_resume(test, predict, checkpoint, settings, base_cfg["batch_size"])
            scored[system] += score_rows(test, predictions, system, base_cfg["flags"])

    prefix = "NOT_A_REAL_RESULT_" if quick else ""
    write_csv(out / f"{prefix}predictions.csv", [r for y in SYSTEMS for r in scored[y]])
    results = [r for y in SYSTEMS for r in results_table(scored[y], base_cfg["bootstrap"])]
    write_csv(out / f"{prefix}results.csv", results)
    differences = differences_table(scored, base_cfg["bootstrap"])
    write_csv(out / f"{prefix}differences.csv", differences)
    about = provenance.record(
        {"phase3": cfg, "phase2": base_cfg, "split": data["split"], "model_used": model_cfg}, quick
    )
    about |= {"chosen": chosen, "device": torch.cuda.get_device_name() if device == "cuda" else "cpu",
              "seconds_this_session": round(time.time() - started, 1)}  # fmt: skip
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
