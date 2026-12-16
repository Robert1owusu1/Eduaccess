import uuid

import numpy as np
import pytest

from eduaccess_training.data import Clip, is_heldout, load_wav, split, wav_bytes
from eduaccess_training.gate import GatePolicy, decide
from eduaccess_training.metrics import normalize, wer


# ---------------------------------------------------------------- splitting --
def test_heldout_assignment_is_stable_and_about_20_percent():
    ids = [str(uuid.UUID(int=i)) for i in range(2000)]
    first = [is_heldout(i) for i in ids]
    assert first == [is_heldout(i) for i in ids]
    assert 0.17 < sum(first) / len(first) < 0.23


def test_split_never_moves_a_clip_between_sets_as_data_grows():
    clips = [Clip(str(uuid.UUID(int=i)), "l", "keyboard", "p") for i in range(300)]
    _, held_small = split(clips[:100])
    _, held_big = split(clips)
    assert {c.attempt_id for c in held_small} <= {c.attempt_id for c in held_big}


def test_wav_roundtrip(tmp_path):
    x = (0.25 * np.sin(np.linspace(0, 100, 8000))).astype(np.float32)
    p = tmp_path / "a.wav"
    p.write_bytes(wav_bytes(x))
    y = load_wav(p)
    assert len(y) == len(x) and np.allclose(x, y, atol=1e-3)


# ------------------------------------------------------------------ metrics --
def test_wer_uses_grading_normalisation():
    assert wer(["Input device."], ["input  DEVICE"]) == 0.0
    assert normalize("It's a KEY-board!") == "it s a key board"


def test_wer_counts_errors_across_corpus():
    assert wer(["the mouse", "keyboard"], ["the house", "keyboard"]) == pytest.approx(1 / 3)


def test_wer_empty_hypothesis_is_all_deletions():
    assert wer(["input device"], [""]) == 1.0


def test_wer_rejects_no_references():
    with pytest.raises(ValueError):
        wer([""], ["x"])


# --------------------------------------------------------------------- gate --
P = GatePolicy(min_eval_clips=8, min_relative_improvement=0.05, max_allowed_wer=0.8)


def test_first_adapter_must_beat_base_model():
    assert decide(baseline_wer=0.40, current_wer=None, candidate_wer=0.30, eval_clips=10, policy=P).promote
    d = decide(baseline_wer=0.40, current_wer=None, candidate_wer=0.39, eval_clips=10, policy=P)
    assert not d.promote and "5%" in d.reason


def test_new_version_must_beat_current_adapter():
    assert decide(baseline_wer=0.5, current_wer=0.30, candidate_wer=0.25, eval_clips=12, policy=P).promote
    assert not decide(baseline_wer=0.5, current_wer=0.30, candidate_wer=0.29, eval_clips=12, policy=P).promote


def test_never_promote_worse_than_base():
    d = decide(baseline_wer=0.20, current_wer=0.40, candidate_wer=0.30, eval_clips=12, policy=P)
    assert not d.promote and "worse than base" in d.reason


def test_requires_enough_heldout_clips():
    d = decide(baseline_wer=0.5, current_wer=None, candidate_wer=0.1, eval_clips=3, policy=P)
    assert not d.promote and "held-out" in d.reason


def test_wer_ceiling():
    assert not decide(baseline_wer=1.0, current_wer=None, candidate_wer=0.9, eval_clips=12, policy=P).promote


def test_perfect_reference_cannot_be_beaten():
    assert not decide(baseline_wer=0.0, current_wer=None, candidate_wer=0.0, eval_clips=12, policy=P).promote
