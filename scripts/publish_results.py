"""Copies the finished Phase 3 and 4 scores (numbers only) into the website: web/lib/results.json.

    python scripts/publish_results.py path/to/research/runs

It refuses practice runs. No audio, transcripts or models are copied.
"""

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent


def table(path: Path) -> list[dict]:
    with open(path, encoding="utf-8", newline="") as f:
        return [r for r in csv.DictReader(f) if not r["speaker"].startswith("average without")]


def keep(rows: list[dict], *names: str) -> list[dict]:
    return [{n: r[n] if n in ("system", "speaker", "amount", "verdict") else float(r[n]) for n in names} for r in rows]


def main() -> None:
    runs = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "research" / "runs"
    for phase in ("phase3", "phase4"):
        if json.loads((runs / phase / "about.json").read_text(encoding="utf-8")).get("real_result") is not True:
            sys.exit(f"{phase} is not a real result, so it was not published.")
    verdicts = [r | {"verdict": r["wer_verdict"]} for r in table(runs / "phase3/differences.csv") if r["comparison"] == "C - A"]
    minutes = [r | {"verdict": r["compared_with_general"]} for r in table(runs / "phase4/curves.csv") if r["system"] == "C"]
    out = {
        "systems": keep(table(runs / "phase3/results.csv"), "system", "speaker", "wer", "wer_low", "wer_high"),
        "changes": keep(verdicts, "speaker", "verdict"),
        "minutes": keep(minutes, "speaker", "amount", "minutes", "wer", "verdict"),
    }
    lines = ",\n".join(f'"{k}": [\n' + ",\n".join(json.dumps(r) for r in v) + "\n]" for k, v in out.items())
    (ROOT / "web/lib/results.json").write_text("{\n" + lines + "\n}\n", encoding="utf-8")


if __name__ == "__main__":
    main()
