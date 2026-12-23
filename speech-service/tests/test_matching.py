import pytest

from app.matching import Option, build_prompt, match_option, normalize

from .conftest import MCQ_OPTIONS

TWO = [Option("A", "Input"), Option("B", "Output")]


@pytest.mark.parametrize(
    "said,key",
    [
        ("B", "B"),
        ("bee", "B"),
        ("Bee.", "B"),
        ("option B", "B"),
        ("Letter be", "B"),
        ("the answer is B", "B"),
        ("see", "C"),
        ("Option sea!", "C"),
        ("dee", "D"),
        ("A", "A"),
        ("ay", "A"),
        ("b b", "B"),
        ("I think it's B", "B"),
    ],
)
def test_spoken_letters(said, key):
    m = match_option(said, MCQ_OPTIONS)
    assert (m.key, m.method, m.score) == (key, "letter", 100.0)


@pytest.mark.parametrize(
    "said,key",
    [
        ("keyboard", "B"),
        ("a keyboard", "B"),
        ("Key board", "B"),
        ("the printer", "C"),
        ("monitor", "A"),
        ("it is the speaker", "D"),
        ("key bored", "B"),
        ("option B keyboard", "B"),
    ],
)
def test_option_text(said, key):
    assert match_option(said, MCQ_OPTIONS).key == key


@pytest.mark.parametrize(
    "said,spoken",
    [
        ("bee", "B"),
        ("option bee", "option B"),
        ("I think it's bee.", "I think it's B"),
        ("b b", "B B"),
        ("key bored", "Keyboard"),
        ("the printer", "the Printer"),
        ("The answer is, key bored", "The answer is Keyboard"),
        ("option B keyboard", "option B Keyboard"),
        ("keyboard because we type on it", None),  # right option, but not all that was said
        ("I don't know", None),
    ],
)
def test_spoken_form_is_what_was_said(said, spoken):
    assert match_option(said, MCQ_OPTIONS).spoken == spoken


def test_article_a_is_not_option_a_when_followed_by_words():
    m = match_option("a printer", MCQ_OPTIONS)
    assert m.key == "C"


def test_letter_outside_options_is_not_matched():
    m = match_option("E", MCQ_OPTIONS)  # only A-D exist
    assert m.key is None


def test_unrelated_speech_returns_no_match():
    m = match_option("I don't know", MCQ_OPTIONS)
    assert m.key is None and m.method == "none"


def test_ambiguity_is_reported():
    opts = [Option("A", "Input device"), Option("B", "Output device")]
    m = match_option("put device", opts)
    assert m.ambiguous is True and m.runner_up is not None and m.spoken is None


def test_input_output():
    assert match_option("output", TWO).key == "B"
    assert match_option("in put", TWO).key == "A"


def test_empty_inputs():
    assert match_option("", MCQ_OPTIONS).key is None
    assert match_option("option", MCQ_OPTIONS).key is None
    assert match_option("keyboard", []).key is None


def test_normalize():
    assert normalize("  It’s   a KEY-board! ") == "it s a key board"


def test_prompt_lists_all_options_equally():
    p = build_prompt("mcq", MCQ_OPTIONS, ["ignored"])
    for o in MCQ_OPTIONS:
        assert o.text in p


def test_prompt_for_free_answers_uses_topic_vocabulary_only():
    p = build_prompt("word", [], ["keyboard", "mouse", "keyboard", "monitor"])
    assert p == "Computer words: keyboard, mouse, monitor."
    assert build_prompt("word", [], []) is None
