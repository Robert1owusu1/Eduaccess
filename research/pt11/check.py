"""Check and choose: which system should each person get, the general or the personalised one?

    python -m pt11.server     # in another terminal; it does the reading
    python -m pt11.check      # run it again to continue after a stop

The rule was fixed before any score was seen. A person gets the personalised system only if it is clearly better on
their own validation recordings: the whole 95% interval of the difference in WER is below zero. In every other case,
also when nothing was checked, they get the general system. The test recordings have no part in the choice. They are
used once afterwards, to see whether the choices were good ones.
"""

from __future__ import annotations

import argparse
import io
import json
import os
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from . import provenance
from .evaluate import by_speaker, write_csv
from .metrics import error_rate, score
from .phase1 import QUICK_LABEL
from .phase3 import make_use, verdict
from .phase4 import read_phase3

GENERAL, PERSONALISED = "A", "C"
Heard = Mapping[str, Mapping[str, str]]  # {utterance: {system: what it wrote}}


def decide(general: Sequence[Mapping], personalised: Sequence[Mapping], bootstrap: Mapping) -> dict:
    """The choice for one person, from both systems' scores on the same recordings."""
    d = error_rate({"": personalised}, **bootstrap, minus={"": general})
    found = verdict(d["low"], d["high"])
    return {
        "system": PERSONALISED if found == "fewer errors" else GENERAL,
        "clips": len(general),
        "words": sum(r["words"] for r in general),
        "general_errors": sum(r["word_errors"] for r in general),
        "personalised_errors": sum(r["word_errors"] for r in personalised),
        "difference": round(d["value"], 4),
        "low": round(d["low"], 4),
        "high": round(d["high"], 4),
        "verdict": found,
    }


def hear(rows: Sequence[Mapping], read: Callable[[Mapping], dict], path: Path, settings: Mapping) -> dict:
    """Reads every recording with both systems, and saves after each one."""
    path.parent.mkdir(parents=True, exist_ok=True)
    first = json.dumps(settings, sort_keys=True)
    done: dict[str, dict] = {}
    if path.exists():
        # A line without its end was cut off by a stop, so that recording is read again.
        lines = [x for x in path.read_text(encoding="utf-8").splitlines(keepends=True) if x.endswith("\n")]
        if not lines or lines[0].strip() != first:
            raise RuntimeError(f"{path} was made with different settings. Move it away to start again.")
        done = {x["id"]: x["wrote"] for x in map(json.loads, lines[1:])}
        path.write_text("".join(lines), encoding="utf-8")
    else:
        path.write_text(first + "\n", encoding="utf-8")
    todo = [r for r in rows if r["utterance_id"] not in done]
    print(f"{len(rows) - len(todo)} already done, {len(todo)} to read", flush=True)
    with open(path, "a", encoding="utf-8") as f:
        for n, r in enumerate(todo, 1):
            done[r["utterance_id"]] = wrote = read(r)
            f.write(json.dumps({"id": r["utterance_id"], "wrote": wrote}) + "\n")
            f.flush()
            if n % 10 == 0 or n == len(todo):
                print(f"  {n}/{len(todo)}  {r['speaker']}", flush=True)
    return done


def score_heard(rows: Sequence[Mapping], heard: Heard, system: str) -> list[dict]:
    return [
        {"system": system, "speaker": r["speaker"], "utterance_id": r["utterance_id"], "reference": r["transcript"],
         "prediction": heard[r["utterance_id"]][system], **score(r["transcript"], heard[r["utterance_id"]][system])}
        for r in rows
    ]  # fmt: skip


def on_test(choices: Mapping[str, Mapping], scored: Mapping[str, Sequence[Mapping]], bootstrap: Mapping) -> dict:
    """The average test WER of each system, and of giving each person the system chosen for them."""
    a, c = by_speaker(scored[GENERAL]), by_speaker(scored[PERSONALISED])
    mixed = {s: (c if x["system"] == PERSONALISED else a)[s] for s, x in choices.items()}
    groups = {"general": a, "personalised": c, "chosen": mixed}
    return {k: {m: round(v, 4) for m, v in error_rate(g, **bootstrap).items()} for k, g in groups.items()}


def usable(rows: Sequence[Mapping], audio: Mapping) -> tuple[list[Mapping], dict[str, str]]:
    """Recordings the engine accepts, and why the others are refused. In Talk, the person is asked to try again."""
    from .server import QUALITY
    from .torgo import SAMPLE_RATE, find_problem

    why = {
        r["utterance_id"]: find_problem(len(a) / SAMPLE_RATE, float(abs(a).max()) if len(a) else 0.0, QUALITY)
        for r in rows
        for a in [audio[r["file"]]]
    }
    return [r for r in rows if not why[r["utterance_id"]]], {k: v for k, v in why.items() if v}


def folder(study) -> Path:
    return study.runs / ("check_quick" if study.quick else "check")


def load_choices(study, chosen: Mapping) -> dict[str, dict]:
    """Saved choices, for the speech engine. Choices made for other models do not count."""
    path = folder(study) / "check.json"
    if not path.exists():
        return {}
    saved = json.loads(path.read_text(encoding="utf-8"))
    same = saved["model"] == study.model_cfg and saved["personalised"] == chosen[PERSONALISED]
    return saved["choices"] if same and saved["real_result"] != study.quick else {}


def run(study, read_sound: Callable[[bytes, str], dict]) -> dict:
    import soundfile as sf

    from .torgo import SAMPLE_RATE

    chosen, scored = read_phase3(study)
    use = make_use(study, study.quick)  # also stops if a test phrase is among the validation recordings
    rows = [r for s in study.speakers for r in use[PERSONALISED, s]["val"]]
    study.load_audio(rows)
    rows, left_out = usable(rows, study.audio)
    if left_out:
        print(f"left out for both systems, because the engine refuses them: {left_out}", flush=True)

    def read(r: Mapping) -> dict:
        out = io.BytesIO()
        sf.write(out, study.audio[r["file"]], SAMPLE_RATE, format="WAV", subtype="PCM_16")
        return read_sound(out.getvalue(), r["speaker"])

    out, bootstrap = folder(study), study.base_cfg["bootstrap"]
    same = {"model": study.model_cfg, "personalised": chosen[PERSONALISED], "decoding": study.decoding,
            "split": study.data["split"]}  # fmt: skip
    heard = hear(rows, read, out / "heard.jsonl", same)
    val = {y: score_heard(rows, heard, y) for y in (GENERAL, PERSONALISED)}
    a, c = by_speaker(val[GENERAL]), by_speaker(val[PERSONALISED])
    choices = {s: decide(a[s], c[s], bootstrap) for s in a}
    about = provenance.record({"rule": "whole 95% interval below zero", "bootstrap": bootstrap}, study.quick)
    about |= {**same, "left_out": left_out, "choices": choices, "test": on_test(choices, scored, bootstrap)}
    write_csv(out / f"{study.prefix}choices.csv", [{"speaker": s, **x} for s, x in choices.items()])
    write_csv(out / f"{study.prefix}predictions.csv", [*val[GENERAL], *val[PERSONALISED]])
    tmp = out / "check.tmp"
    tmp.write_text(json.dumps(about, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, out / "check.json")  # last: the engine uses this file
    return about


def ask_engine(sound: bytes, speaker: str) -> dict:
    from .server import PORT

    with urlopen(Request(f"http://127.0.0.1:{PORT}/transcribe?{urlencode({'speaker': speaker})}", sound)) as r:
        answer = json.load(r)
    both = ((GENERAL, "general"), (PERSONALISED, "personalised"))
    return {y: " ".join(w["word"] for w in answer[name]["words"]) for y, name in both}


def main() -> None:
    argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter).parse_args()
    from .server import PORT
    from .study import Study

    try:
        with urlopen(f"http://127.0.0.1:{PORT}/status", timeout=10) as r:
            status = json.load(r)
    except OSError:
        raise SystemExit("The speech engine is not running. Start it first: python -m pt11.server") from None
    study = Study(Path(__file__).parent.parent / "configs" / "phase3.yaml", status["practice"], "cpu")
    about = run(study, ask_engine)
    if study.quick:
        print(f"*** {QUICK_LABEL} ***")
    for s, x in about["choices"].items():
        print(f"{s}  general {x['general_errors']:>3}, personalised {x['personalised_errors']:>3} errors in "
              f"{x['words']} words  {x['difference']:+.1%} [{x['low']:+.1%}, {x['high']:+.1%}]  {x['verdict']}: "
              f"use {'personalised' if x['system'] == PERSONALISED else 'general'}")  # fmt: skip
    for k, v in about["test"].items():
        print(f"test recordings, {k:>12}: WER {v['value']:.1%} [{v['low']:.1%}, {v['high']:.1%}]")
    print("saved to", folder(study))


if __name__ == "__main__":
    main()
