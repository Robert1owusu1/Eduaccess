import csv
from pathlib import Path

import pytest

from pt11.metrics import score
from pt11.phase3 import SYSTEMS, check_no_leak, choose, differences_table, quick_use
from pt11.splits import rows_for_system
from pt11.text import normalise

SPLIT = Path(__file__).parent.parent / "splits" / "torgo_v1" / "recordings.csv"
SPEAKERS = ["F01", "F03", "F04", "M01", "M02", "M03", "M04", "M05"]


@pytest.fixture(scope="module")
def rows():
    with open(SPLIT, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


@pytest.fixture(scope="module")
def held_out(rows):
    return {normalise(r["transcript"]) for r in rows if r["side"] == "test"}


def test_real_split_passes_for_every_system_and_speaker(rows, held_out):
    for system in SYSTEMS:
        for s in SPEAKERS:
            check_no_leak(system, s, rows_for_system(rows, system, s), held_out)


def test_leaks_stop_the_run(rows, held_out):
    b, c = rows_for_system(rows, "B", "M01"), rows_for_system(rows, "C", "M01")
    with pytest.raises(RuntimeError, match="test phrases"):
        check_no_leak("C", "M01", {**c, "train": [*c["train"], c["test"][0]]}, held_out)
    with pytest.raises(RuntimeError, match="test speaker"):
        check_no_leak("B", "M01", {**b, "val": [*b["val"], c["val"][0]]}, held_out)
    with pytest.raises(RuntimeError, match="other speakers"):
        check_no_leak("D", "M01", {**c, "train": [*c["train"], b["train"][0]]}, held_out)


def test_quick_mode_never_uses_the_test_set(rows):
    for system in SYSTEMS:
        use = quick_use(rows, system, "F04", ["F01", "F04"], 2)
        assert all(r["side"] != "test" for side in use.values() for r in side)
        assert len(use["test"]) == 2 and {r["speaker"] for r in use["test"]} == {"F04"}


def test_choose_uses_the_average_over_speakers():
    def h(*wers):
        return [{"val_wer": w} for w in wers]

    c = choose({0.1: [h(0.5, 0.2), h(0.5, 0.9)], 0.01: [h(0.6, 0.4), h(0.6, 0.4)]})
    assert (c["learning_rate"], c["epoch"]) == (0.01, 2)
    assert choose({0.1: [h(0.3, 0.3)]})["epoch"] == 1  # a tie goes to the shorter training


def _scored(good):
    words = [f"w{i}x" for i in range(30)]
    return [{"speaker": s, "utterance_id": f"{s}{w}", **score(w, w if s in good else "wrong")}
            for s in ("M01", "M02") for w in words]  # fmt: skip


def test_differences_show_who_improves_and_who_does_not():
    table = differences_table({"A": _scored([]), "B": _scored([]), "C": _scored(["M01"]), "D": _scored([])},
                              {"samples": 200, "seed": 1})  # fmt: skip
    got = {(r["comparison"], r["speaker"]): (r["wer_difference"], r["wer_verdict"]) for r in table}
    assert got["C - A", "M01"] == (-1.0, "fewer errors")
    assert got["C - A", "M02"] == (0.0, "not clear")
    assert got["C - A", "average of speakers"] == (-0.5, "fewer errors")
    assert got["D - C", "M01"] == (1.0, "more errors")
