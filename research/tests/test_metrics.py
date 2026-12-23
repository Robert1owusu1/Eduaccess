import random

import jiwer
import pytest

from pt11.evaluate import predict_with_resume, results_table, score_rows
from pt11.metrics import edits, error_rate, flag, longest_repeat, score

BOOT = {"samples": 500, "seed": 1}
FLAGS = {"repeat_times": 3, "extra_words": 3}


def row(uid, ref, hyp, speaker="M01", system="A"):
    return {"system": system, "utterance_id": uid, "speaker": speaker, **score(ref, hyp)}


def test_normalisation_is_applied_to_both_sides():
    assert score("Eight", " 8.")["word_errors"] == 0
    assert score("Don't ask me", "do not ask me!")["word_errors"] == 0


def test_empty_prediction_counts_as_all_words_missed():
    s = score("the quick fox", "")
    assert (s["word_errors"], s["words"]) == (3, 3)


def test_wer_can_be_above_100_percent():
    s = score("yes", "yes yes yes yes")
    assert s["word_errors"] / s["words"] == 3


def test_agrees_with_jiwer():
    rng = random.Random(0)
    for _ in range(200):
        ref = [rng.choice("abcd") for _ in range(rng.randint(1, 8))]
        hyp = [rng.choice("abcd") for _ in range(rng.randint(1, 8))]
        assert edits(ref, hyp) / len(ref) == pytest.approx(jiwer.wer(" ".join(ref), " ".join(hyp)))
        assert edits("".join(ref), "".join(hyp)) / len(ref) == pytest.approx(jiwer.cer("".join(ref), "".join(hyp)))


def test_repeats():
    assert longest_repeat([]) == 0
    assert longest_repeat(["a", "b", "c"]) == 1
    assert longest_repeat(["go", "go", "go"]) == 3
    assert longest_repeat(["so", "i", "see", "i", "see", "i", "see"]) == 3


def test_flags():
    def f(ref, hyp, hit=False):
        return {k for k, v in flag(score(ref, hyp), hit, **FLAGS).items() if v}

    assert f("yes", "yes") == set()
    assert f("yes", "") == {"flag_empty"}
    assert f("yes", "yes yes yes yes") == {"flag_repeated", "flag_extra_words"}
    assert f("yes", "thank you for watching") == {"flag_extra_words"}
    assert f("yes", "no", hit=True) == {"flag_hit_length_limit"}


def test_speaker_wer_and_average_of_speakers():
    a = [row("1", "we went home today", "we went home today"), row("2", "hello", "yellow")]
    b = [row("3", "hello", "yellow", "M02")]
    assert error_rate({"M01": a}, **BOOT)["value"] == pytest.approx(1 / 5)
    both = error_rate({"M01": a, "M02": b}, **BOOT)
    assert both["value"] == pytest.approx((1 / 5 + 1) / 2)  # each speaker counts equally
    assert both["low"] <= both["value"] <= both["high"]


def test_bootstrap_resamples_phrases_not_clips():
    """100 clips of ONE phrase give one resample outcome, so the interval has no width."""
    rows = [row(str(i), "hello", "hello" if i % 2 else "yellow") for i in range(100)]
    r = error_rate({"M01": rows}, **BOOT)
    assert (r["low"], r["value"], r["high"]) == (0.5, 0.5, 0.5)


def test_paired_difference():
    words = [f"w{i}x" for i in range(30)]
    a = [row(w, w, "wrong", system="A") for w in words]
    c = [row(w, w, w if i < 15 else "wrong", system="C") for i, w in enumerate(words)]
    d = error_rate({"M01": c}, **BOOT, minus={"M01": a})
    assert d["value"] == pytest.approx(-0.5) and d["high"] < 0
    assert error_rate({"M01": a}, **BOOT, minus={"M01": a}) == {"value": 0, "low": 0, "high": 0}
    with pytest.raises(ValueError, match="same recordings"):
        error_rate({"M01": a}, **BOOT, minus={"M01": a[1:]})


def _todo(n=5):
    return [{"utterance_id": str(i), "speaker": f"M0{i % 3 + 1}", "transcript": "yes", "file": "f", "mic": "m"}
            for i in range(n)]  # fmt: skip


def test_interrupted_run_resumes(tmp_path):
    seen = []

    def predict(batch):
        if len(seen) == 4:
            raise KeyboardInterrupt
        seen.extend(r["utterance_id"] for r in batch)
        return [("yes", False)] * len(batch)

    ck = tmp_path / "c.json"
    with pytest.raises(KeyboardInterrupt):
        predict_with_resume(_todo(), predict, ck, {"a": 1}, 2)
    again = []
    out = predict_with_resume(
        _todo(), lambda b: again.extend(r["utterance_id"] for r in b) or [("yes", False)] * len(b), ck, {"a": 1}, 2
    )
    assert again == ["4"] and len(out) == 5
    with pytest.raises(RuntimeError, match="different settings"):
        predict_with_resume(_todo(), predict, ck, {"a": 2}, 2)


def test_results_table_has_speakers_average_and_leave_one_out():
    rows = _todo(6)
    table = results_table(score_rows(rows, {r["utterance_id"]: ("no", False) for r in rows}, "A", FLAGS), BOOT)
    assert [t["speaker"] for t in table] == [
        "M01", "M02", "M03", "average of speakers",
        "average without M01", "average without M02", "average without M03",
    ]  # fmt: skip
    assert table[0]["wer"] == 1.0
