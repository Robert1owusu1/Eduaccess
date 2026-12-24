import pytest

from pt11.splits import find_leaks, group_near_duplicates, rows_for_system, split_phrases
from pt11.text import normalise
from pt11.torgo import Recording

FRACTIONS = {"train": 0.6, "val": 0.2, "test": 0.2}
WORDS = [f"{a}{b}{c}" for a in "bdfgk" for b in "aeiou" for c in "lmnpt"]


def recordings(speakers=("F01", "M01", "M02", "MC01")):
    texts = WORDS + [f"{w} went home with {v}" for w, v in zip(WORDS, reversed(WORDS), strict=True)]
    return [
        Recording(f"{s}_1_arrayMic_{i:04d}.wav", s, 1, "arrayMic", f"{i:04d}", t, 1.0, 0.5)
        for s in speakers
        for i, t in enumerate(texts)
    ]


def make_rows(recs, side_of):
    return [
        {"utterance_id": r.utterance_id, "speaker": r.speaker, "transcript": r.transcript,
         "side": side_of[normalise(r.transcript)]}
        for r in recs
    ]  # fmt: skip


@pytest.fixture
def rows():
    recs = recordings()
    return make_rows(recs, split_phrases(recs, FRACTIONS, 1, 1.0))


def test_normaliser_treats_equal_phrases_as_one():
    assert normalise("Eight") == normalise("8.")
    assert normalise("Don't  ask me") == normalise("don't ask me!")


def test_same_seed_same_split_and_order_does_not_matter():
    recs = recordings()
    first = split_phrases(recs, FRACTIONS, 1, 0.85)
    assert first == split_phrases(recs[::-1], FRACTIONS, 1, 0.85)
    assert first != split_phrases(recs, FRACTIONS, 2, 0.85)


def test_sizes_are_close_to_the_fractions(rows):
    share = sum(r["side"] == "test" for r in rows) / len(rows)
    assert 0.17 < share < 0.23


def test_no_test_phrase_in_training_for_any_speaker_or_system(rows):
    assert find_leaks(rows) == []
    test_phrases = {normalise(r["transcript"]) for r in rows if r["side"] == "test"}
    for speaker in ("F01", "M01", "M02"):
        for system in "ABCD":
            use = rows_for_system(rows, system, speaker)
            learned = {normalise(r["transcript"]) for r in use["train"] + use["val"]}
            assert not learned & test_phrases


def test_all_systems_share_the_same_test_recordings(rows):
    tests = [[r["utterance_id"] for r in rows_for_system(rows, s, "M01")["test"]] for s in "ABCD"]
    assert tests[0] and all(t == tests[0] for t in tests)


def test_who_each_system_learns_from(rows):
    def who(system, side):
        return {r["speaker"] for r in rows_for_system(rows, system, "M01")[side]}

    assert who("A", "train") == set()
    assert who("B", "train") == who("B", "val") == {"F01", "M02"}  # never the test speaker, never controls
    assert who("C", "train") == who("D", "train") == {"M01"}


def test_leaks_are_caught(rows):
    leaky = {**next(r for r in rows if r["side"] == "test"), "utterance_id": "new", "side": "train"}
    assert any("phrase" in x for x in find_leaks([*rows, leaky]))
    assert any("twice" in x for x in find_leaks([*rows, rows[0]]))


def test_leak_hidden_by_spelling_is_caught():
    a = {"utterance_id": "1", "speaker": "F01", "transcript": "eight", "side": "train"}
    b = {"utterance_id": "2", "speaker": "M01", "transcript": "8", "side": "test"}
    assert len(find_leaks([a, b])) == 1


def test_near_duplicate_sentences_stay_together_but_words_do_not():
    groups = group_near_duplicates(["he is coming home now", "he is coming home", "beat", "feet"], 0.85)
    assert sorted(map(len, groups)) == [1, 1, 2]


def test_controls_cannot_be_test_speakers(rows):
    with pytest.raises(ValueError):
        rows_for_system(rows, "C", "MC01")


def test_cut_off_sentences_stay_with_the_full_sentence():
    full, part = "last year is gas shortage caused steep price increases", "last year is gas shortage caused steep"
    assert len(group_near_duplicates([full, part], 0.85)) == 1
    assert len(group_near_duplicates(["the bad", "the bad old man went home again today"], 0.85)) == 2
