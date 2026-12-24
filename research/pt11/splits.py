"""Splitting by phrase, not by recording.

A phrase gets ONE side (train, val or test) for every speaker and every system.
"""

from __future__ import annotations

import difflib
import random
from collections import defaultdict
from collections.abc import Iterable, Mapping

from .text import normalise
from .torgo import Recording

SIDES = ("train", "val", "test")


def _contains(a: str, b: str) -> bool:
    short, long = sorted((a, b), key=len)
    return len(short.split()) >= 3 and f" {short} " in f" {long} "


def group_near_duplicates(phrases: Iterable[str], ratio: float) -> list[list[str]]:
    """Put sentences that are almost the same into one group.

    This covers small wording changes, and cut-off readings: a part of three or
    more words that also appears inside a longer sentence.

    Only phrases of two or more words are compared: single words such as
    "beat" and "feet" look alike but are meant to be different.
    """
    phrases = sorted(set(phrases))
    parent = {p: p for p in phrases}

    def root(p: str) -> str:
        while parent[p] != p:
            p = parent[p]
        return p

    sentences = [p for p in phrases if " " in p]
    for i, a in enumerate(sentences):
        m = difflib.SequenceMatcher(None, "", a, autojunk=False)
        for b in sentences[i + 1 :]:
            m.set_seq1(b)
            if _contains(a, b) or m.real_quick_ratio() >= ratio and m.quick_ratio() >= ratio and m.ratio() >= ratio:
                parent[root(b)] = root(a)
    groups = defaultdict(list)
    for p in phrases:
        groups[root(p)].append(p)
    return [sorted(g) for g in groups.values()]


def _stratum(group: list[str], speakers_of: Mapping[str, set[str]]) -> tuple[str, str]:
    """Kind of phrase x how many dysarthric speakers read it, so each side gets a fair mix."""
    n = len(set().union(*(speakers_of[p] for p in group)))
    kind = "sentence" if any(" " in p for p in group) else "word"
    return kind, "none" if n == 0 else "few" if n <= 2 else "some" if n <= 5 else "most"


def split_phrases(
    recordings: Iterable[Recording], fractions: Mapping[str, float], seed: int, near_duplicate_ratio: float
) -> dict[str, str]:
    """Returns {normalised phrase: side}."""
    if set(fractions) != set(SIDES) or abs(sum(fractions.values()) - 1) > 1e-9:
        raise ValueError(f"fractions must cover {SIDES} and add up to 1")
    speakers_of: dict[str, set[str]] = defaultdict(set)
    for r in recordings:
        phrase = normalise(r.transcript)
        if not phrase:
            raise ValueError(f"{r.file}: transcript {r.transcript!r} is empty after normalisation")
        speakers_of[phrase].update(() if r.is_control else (r.speaker,))

    strata = defaultdict(list)
    for g in group_near_duplicates(speakers_of, near_duplicate_ratio):
        strata[_stratum(g, speakers_of)].append(g)

    side_of: dict[str, str] = {}
    for key in sorted(strata):
        groups = sorted(strata[key])
        random.Random(f"{seed}:{key}").shuffle(groups)
        n = len(groups)
        n_test, n_val = round(n * fractions["test"]), round(n * fractions["val"])
        for i, g in enumerate(groups):
            side = "test" if i < n_test else "val" if i < n_test + n_val else "train"
            side_of.update(dict.fromkeys(g, side))
    return side_of


def find_leaks(rows: Iterable[Mapping[str, str]]) -> list[str]:
    """Checks a finished split. An empty list means no leakage was found.

    Each row needs: utterance_id, speaker, transcript, side.
    """
    leaks = []
    sides_of_phrase, seen = defaultdict(set), set()
    for r in rows:
        if r["side"] not in SIDES:
            leaks.append(f"unknown side {r['side']!r} for {r['utterance_id']}")
        if r["utterance_id"] in seen:
            leaks.append(f"utterance {r['utterance_id']} appears twice")
        seen.add(r["utterance_id"])
        sides_of_phrase[normalise(r["transcript"])].add(r["side"])
    leaks += [f"phrase {p!r} is in {sorted(s)}" for p, s in sorted(sides_of_phrase.items()) if len(s) > 1]
    return leaks


def rows_for_system(rows: Iterable[Mapping[str, str]], system: str, speaker: str) -> dict[str, list]:
    """The recordings each system may learn from (train), be tuned on (val) and be tested on (test).

    A learns nothing. B learns from the OTHER dysarthric speakers. C and D's
    personal step learn from the test speaker. The test set is always the same.
    """
    if system not in ("A", "B", "C", "D"):
        raise ValueError(f"unknown system {system!r}")
    dys = [r for r in rows if r["speaker"][1] != "C"]
    if speaker not in {r["speaker"] for r in dys}:
        raise ValueError(f"{speaker!r} is not a dysarthric speaker in this split")
    own = [r for r in dys if r["speaker"] == speaker]
    learn = {"A": [], "B": [r for r in dys if r["speaker"] != speaker], "C": own, "D": own}[system]
    return {
        "train": [r for r in learn if r["side"] == "train"],
        "val": [r for r in learn if r["side"] == "val"],
        "test": [r for r in own if r["side"] == "test"],
    }
