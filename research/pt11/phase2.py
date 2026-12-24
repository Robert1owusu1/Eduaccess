"""Phase 2: test system A (general Whisper, no adaptation) on every dysarthric speaker.

python -m pt11.phase2            # the real thing; use a GPU
python -m pt11.phase2 --quick    # a few clips with a tiny model, NOT a real result
"""

from __future__ import annotations

import argparse
import csv
import json
import time
from pathlib import Path

import yaml

from . import provenance
from .evaluate import predict_with_resume, results_table, score_rows, write_csv
from .phase1 import QUICK_LABEL, get_shards
from .splits import find_leaks, rows_for_system
from .torgo import load_audio, parse_name


def load_split(folder: Path) -> list[dict]:
    with open(folder / "recordings.csv", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    if leaks := find_leaks(rows):
        raise RuntimeError(f"data leakage: {leaks[:5]}")
    return rows


def run(config_path: Path, quick: bool = False, device: str | None = None) -> list[dict]:
    import torch

    from .whisper import load, transcribe

    root = config_path.resolve().parent.parent
    cfg = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    data = yaml.safe_load((root / cfg["data_config"]).read_text(encoding="utf-8"))
    device = device or ("cuda" if torch.cuda.is_available() else "cpu")

    rows = load_split(root / data["splits_dir"] / data["split"]["name"])
    speakers = sorted({r["speaker"] for r in rows if not parse_name(r["file"]).is_control})
    test = [r for s in speakers for r in rows_for_system(rows, "A", s)["test"]]
    if quick:  # validation clips, so that quick tests never look at the test set
        pool = [r for r in rows if r["speaker"] == "F04" and r["side"] == "val"]
        test = sorted(pool, key=lambda r: float(r["seconds"]))[: cfg["quick_clips"]]
    model_cfg = cfg["quick_model"] if quick else cfg["model"]
    batch_size = 2 if quick else cfg["batch_size"]

    print(f"system A, {model_cfg['name']}, {len(test)} recordings, {device}", flush=True)
    audio = load_audio(get_shards(data["dataset"], root, quick), [r["file"] for r in test])
    model, processor = load(model_cfg["name"], model_cfg["revision"], device)

    out = root / data["runs_dir"] / ("phase2_quick" if quick else "phase2")
    settings = {"model": model_cfg, "decoding": cfg["decoding"], "split": data["split"]}
    start = time.time()
    predictions = predict_with_resume(
        test,
        lambda batch: transcribe(model, processor, [audio[r["file"]] for r in batch], cfg["decoding"]),
        out / "checkpoint_A.json",
        settings,
        batch_size,
    )
    scored = score_rows(test, predictions, "A", cfg["flags"])
    table = results_table(scored, cfg["bootstrap"])

    prefix = "NOT_A_REAL_RESULT_" if quick else ""
    write_csv(out / f"{prefix}predictions_A.csv", scored)
    write_csv(out / f"{prefix}results_A.csv", table)
    about = provenance.record({**cfg, "model_used": model_cfg, "split": data["split"]}, quick)
    about |= {"device": torch.cuda.get_device_name() if device == "cuda" else "cpu",
              "seconds_this_session": round(time.time() - start, 1)}  # fmt: skip
    (out / "about.json").write_text(json.dumps(about, indent=2) + "\n", encoding="utf-8")

    if quick:
        print(f"*** {QUICK_LABEL} ***")
    for r in table:
        print(f"{r['speaker']:>20}  clips {r['clips']:>4}  WER {r['wer']:.1%} [{r['wer_low']:.1%}, {r['wer_high']:.1%}]"
              f"  CER {r['cer']:.1%}  empty {r['flag_empty']} repeated {r['flag_repeated']}"
              f" extra {r['flag_extra_words']}")  # fmt: skip
    print("saved to", out)
    return table


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", type=Path, default=Path("configs/phase2.yaml"))
    ap.add_argument("--quick", action="store_true", help="tiny model, a few clips; NOT a real result")
    ap.add_argument("--device", choices=["cpu", "cuda"])
    a = ap.parse_args()
    run(a.config, a.quick, a.device)


if __name__ == "__main__":
    main()
