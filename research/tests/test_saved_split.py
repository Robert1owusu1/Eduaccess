"""Checks the split files that are really used, not a made-up example."""

import csv
import json
from pathlib import Path

import pytest
import yaml

from pt11.phase1 import save_split
from pt11.splits import find_leaks, group_near_duplicates, rows_for_system
from pt11.text import normalise
from pt11.torgo import parse_name

ROOT = Path(__file__).parent.parent
SPLIT = ROOT / "splits" / "torgo_v1"
DYSARTHRIC = ["F01", "F03", "F04", "M01", "M02", "M03", "M04", "M05"]


@pytest.fixture(scope="module")
def rows():
    with open(SPLIT / "recordings.csv", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def test_saved_split_has_no_leaks(rows):
    assert find_leaks(rows) == []


def test_near_duplicate_sentences_are_on_one_side(rows):
    side = {r["phrase"]: r["side"] for r in rows}
    ratio = json.loads((SPLIT / "about.json").read_text())["config"]["split"]["near_duplicate_ratio"]
    assert all(len({side[p] for p in g}) == 1 for g in group_near_duplicates(side, ratio))


def test_saved_rows_agree_with_their_file_names(rows):
    for r in rows:
        n = parse_name(r["file"])
        assert (n.speaker, str(n.session), n.mic) == (r["speaker"], r["session"], r["mic"])
        assert r["phrase"] == normalise(r["transcript"])


@pytest.mark.parametrize("speaker", DYSARTHRIC)
def test_every_speaker_has_data_on_every_side(rows, speaker):
    use = rows_for_system(rows, "C", speaker)
    assert all(len(use[side]) >= 10 for side in ("train", "val", "test"))


def test_real_run_is_recorded():
    about = json.loads((SPLIT / "about.json").read_text())
    assert about["real_result"] is True and about["config"]["split"]["seed"]


def test_every_confirmed_diagnosis_has_a_source():
    speakers = yaml.safe_load((ROOT / "metadata" / "torgo_speakers.yaml").read_text())["speakers"]
    assert sorted(speakers) == DYSARTHRIC
    for code, s in speakers.items():
        assert s["diagnosis"] in {"cerebral palsy", "ALS", "unconfirmed"}
        assert s["diagnosis"] == "unconfirmed" or s["source"], f"{code} has no source"


def test_a_saved_split_cannot_be_changed(tmp_path):
    save_split(tmp_path, {"a.csv": "1"})
    save_split(tmp_path, {"a.csv": "1"})
    with pytest.raises(RuntimeError, match="differs"):
        save_split(tmp_path, {"a.csv": "2"})
