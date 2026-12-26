import csv
from pathlib import Path

import pytest

from pt11.metrics import score
from pt11.phase4 import curves, minutes_of, nested_subsets, passes_needed
from pt11.plots import plot_curves
from pt11.splits import rows_for_system
from pt11.text import normalise

SPLIT = Path(__file__).parent.parent / "splits" / "torgo_v1" / "recordings.csv"
AMOUNTS = [1, 2, 5, 10]
BOOT = {"samples": 100, "seed": 1}


@pytest.fixture(scope="module")
def rows():
    with open(SPLIT, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


@pytest.mark.parametrize("speaker", ["F01", "F03", "F04", "M01", "M02", "M03", "M04", "M05"])
def test_real_amounts_are_nested_right_size_and_free_of_test_phrases(rows, speaker):
    train = rows_for_system(rows, "C", speaker)["train"]
    held_out = {normalise(r["transcript"]) for r in rows if r["side"] == "test"}
    sets = nested_subsets(train, AMOUNTS, "seed")
    assert list(sets) == ([1, 2] if speaker == "F01" else AMOUNTS)  # F01 has 2.7 minutes
    smaller: set = set()
    for m, part in sets.items():
        ids = {r["utterance_id"] for r in part}
        assert smaller < ids  # everything in the smaller amount, plus more
        assert m <= minutes_of(part) < m + 0.5
        assert not held_out & {normalise(r["transcript"]) for r in part}
        smaller = ids


def test_same_seed_same_clips_and_other_order_other_clips(rows):
    train = rows_for_system(rows, "C", "M01")["train"]
    first = nested_subsets(train, [2], "a")
    assert first == nested_subsets(train[::-1], [2], "a")
    assert first != nested_subsets(train, [2], "b")


def test_small_sets_are_repeated_to_get_enough_learning_steps():
    assert passes_needed(15, 8, 10) == 5  # 75 clips = 10 batches
    assert passes_needed(80, 8, 10) == passes_needed(230, 8, 10) == 1


def _rows(speaker, wrong, repeats=1):
    words = [f"w{i}x" for i in range(10)]
    return [{"speaker": speaker, "utterance_id": w, **score(w, "no" if i < wrong else w)}
            for _ in range(repeats) for i, w in enumerate(words)]  # fmt: skip


def _points():
    points = {}
    for system in "CD":
        for s in ("M01", "M02", "F01"):
            points[system, s, "0"] = {"minutes": 0.0, "clips": 0, "rows": _rows(s, 10)}
            points[system, s, "all"] = {"minutes": 12.0, "clips": 9, "rows": _rows(s, 2)}
            if s != "F01":
                points[system, s, "2"] = {"minutes": 2.0, "clips": 2, "rows": _rows(s, 5, repeats=3)}
    return points


def test_curves_and_average_use_the_same_people_at_every_point():
    general = {s: _rows(s, 10) for s in ("M01", "M02", "F01")}
    table = [r for r in curves(_points(), general, BOOT) if r["system"] == "C"]
    one = [(r["amount"], r["wer"]) for r in table if r["speaker"] == "M01"]
    assert one == [("0", 1.0), ("2", 0.5), ("all", 0.2)]
    assert [r["amount"] for r in table if r["speaker"] == "F01"] == ["0", "all"]
    average = [r for r in table if r["speaker"] == "average of 2"]  # F01 has no 2-minute point
    assert [r["amount"] for r in average] == ["0", "2", "all"]
    assert average[0]["compared_with_general"] == "not clear" and average[1]["wer_change"] == -0.5
    assert average[1]["compared_with_general"] == "fewer errors"


def test_plot_is_written(tmp_path):
    general = {s: _rows(s, 10) for s in ("M01", "M02", "F01")}
    plot_curves(curves(_points(), general, BOOT), tmp_path / "p.png", "made-up numbers")
    assert (tmp_path / "p.png").stat().st_size > 10_000


def test_plot_with_a_cut_scale_is_written(tmp_path):
    table = curves(_points(), {s: _rows(s, 10) for s in ("M01", "M02", "F01")}, BOOT)
    plot_curves(table, tmp_path / "p.png", "made-up numbers", top=0.01)
    assert (tmp_path / "p.png").stat().st_size > 10_000
