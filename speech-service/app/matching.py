"""Turning a raw transcript into the learner's intended answer.

Two jobs, kept deliberately separate:

1. **Vocabulary biasing** (`build_prompt`): give Whisper a short context of
   words that are likely in this answer. For multiple choice we list *all*
   options equally. For free answers we use the *topic's* keyword list, which
   includes distractors — never the correct answer alone. Biasing toward the
   right answer would turn recognition errors into marks, which is unfair.

2. **Option matching** (`match_option`): for multiple choice only, decide which
   option the learner said, whether by letter ("bee", "option B") or by the
   option's text ("keyboard"). Ambiguous results are reported as such so the
   app can ask again or offer tap-to-choose. The learner always confirms.

Grading is NOT done here; the database grades the confirmed answer.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

from rapidfuzz import fuzz

# How children commonly say option letters, plus frequent ASR spellings.
SPOKEN_LETTERS: dict[str, set[str]] = {
    "A": {"a", "ay", "eh", "ei", "hey", "aye"},
    "B": {"b", "bee", "be", "bea", "bi"},
    "C": {"c", "see", "sea", "si", "cee", "she"},
    "D": {"d", "dee", "di", "de"},
    "E": {"e", "ee", "ea", "yi"},
}
_FILLER_PREFIXES = (
    "the answer is",
    "my answer is",
    "answer is",
    "i think it is",
    "i think it s",
    "i think",
    "it is",
    "it s",
    "is it",
    "i choose",
    "i pick",
    "option",
    "letter",
    "answer",
    "number",
)
_ARTICLES = ("a ", "an ", "the ")
_WS = re.compile(r"\s+")
_NON_ALNUM = re.compile(r"[^a-z0-9 ]")


def normalize(text: str) -> str:
    t = _NON_ALNUM.sub(" ", text.lower().replace("’", "'").replace("'", " "))
    return _WS.sub(" ", t).strip()


def _strip_fillers(t: str) -> str:
    changed = True
    while changed:
        changed = False
        for p in _FILLER_PREFIXES:
            if t == p:
                return ""
            if t.startswith(p + " "):
                t = t[len(p) + 1 :].strip()
                changed = True
    return t


def _strip_article(t: str) -> str:
    for a in _ARTICLES:
        if t.startswith(a) and len(t) > len(a):
            return t[len(a) :]
    return t


@dataclass(frozen=True)
class Option:
    key: str
    text: str


@dataclass(frozen=True)
class OptionMatch:
    key: str | None
    text: str | None
    score: float  # 0..100
    method: str  # "letter" | "text" | "none"
    ambiguous: bool = False
    runner_up: str | None = None
    # The words actually said, tidied up ("option B", "Keyboard"). This is the
    # training label if the learner confirms. None when we can't tell.
    spoken: str | None = None


def parse_options(raw: Sequence[dict] | None) -> list[Option]:
    return [Option(key=str(o["key"]).upper(), text=str(o["text"])) for o in (raw or [])]


def _letter_from(t: str, keys: set[str]) -> str | None:
    tokens = t.split()
    if not tokens or len(tokens) > 2:
        return None
    # "b", "bee", or "b b" (stutter / repetition)
    candidates = {tok for tok in tokens}
    if len(candidates) != 1:
        return None
    tok = candidates.pop()
    for key, forms in SPOKEN_LETTERS.items():
        if key in keys and tok in forms:
            return key
    return None


def _is_just(said: str, option_text: str, min_score: float) -> bool:
    """True if `said` is the option and nothing else, allowing for misrecognition."""
    return fuzz.ratio(said, normalize(option_text)) >= min_score


def _spoken_form(transcript: str, t: str, answer: str) -> str:
    """`answer` with whatever the learner said before it ("I think it's") put back.

    `t` is the normalised transcript after fillers were stripped, so the lead-in
    is the first len(normalised) - len(t) words of the original."""
    skip = len(normalize(transcript).split()) - len(t.split())
    lead: list[str] = []
    for word in transcript.split():
        if skip <= 0:
            break
        skip -= len(normalize(word).split())
        lead.append(word.strip(".,!?;:"))
    return " ".join([*lead, answer])


def match_option(
    transcript: str, options: Sequence[Option], *, min_score: float = 70.0, ambiguity_margin: float = 8.0
) -> OptionMatch:
    if not options:
        return OptionMatch(None, None, 0.0, "none")
    keys = {o.key for o in options}
    t = _strip_fillers(normalize(transcript))
    if not t:
        return OptionMatch(None, None, 0.0, "none")

    letter = _letter_from(t, keys)
    if letter:
        opt = next(o for o in options if o.key == letter)
        said = " ".join([opt.key] * len(t.split()))  # "bee bee" -> "B B"
        return OptionMatch(opt.key, opt.text, 100.0, "letter", spoken=_spoken_form(transcript, t, said))

    # "B keyboard" / "option B keyboard": a letter followed by its own text.
    first, _, rest = t.partition(" ")
    lead = _letter_from(first, keys)
    if lead and rest:
        opt = next(o for o in options if o.key == lead)
        if fuzz.token_set_ratio(_strip_article(rest), normalize(opt.text)) >= min_score:
            said = f"{opt.key} {opt.text}" if _is_just(rest, opt.text, min_score) else None
            spoken = _spoken_form(transcript, t, said) if said else None
            return OptionMatch(opt.key, opt.text, 100.0, "letter", spoken=spoken)

    body = _strip_article(t)
    scored = []
    for o in options:
        target = normalize(o.text)
        if not target:
            continue
        s = max(fuzz.ratio(body, target), fuzz.token_set_ratio(body, target))
        if re.search(rf"\b{re.escape(target)}\b", body):
            s = max(s, 95.0)
        scored.append((s, o))
    if not scored:
        return OptionMatch(None, None, 0.0, "none")
    scored.sort(key=lambda p: p[0], reverse=True)
    best_score, best = scored[0]
    if best_score < min_score:
        return OptionMatch(None, None, best_score, "none")
    if len(scored) > 1 and best_score - scored[1][0] < ambiguity_margin:
        return OptionMatch(best.key, best.text, best_score, "text", ambiguous=True, runner_up=scored[1][1].key)
    spoken = None
    if _is_just(body, best.text, min_score):
        article = t[: len(t) - len(body)]
        spoken = _spoken_form(transcript, t, article + best.text)
    return OptionMatch(best.key, best.text, best_score, "text", spoken=spoken)


def build_prompt(answer_type: str, options: Sequence[Option], topic_keywords: Sequence[str]) -> str | None:
    """Short Whisper context. Must not single out the correct answer."""
    if answer_type == "mcq" and options:
        texts = ", ".join(o.text for o in options)
        letters = ", ".join(o.key for o in options)
        return f"Options {letters}. {texts}."
    kws = [k for k in dict.fromkeys(topic_keywords) if k][:30]
    return ("Computer words: " + ", ".join(kws) + ".") if kws else None
