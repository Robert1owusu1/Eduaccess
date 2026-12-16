"""Word error rate with the same text normalisation the app uses for grading."""

from __future__ import annotations

import re
from collections.abc import Sequence

import jiwer

_NON_ALNUM = re.compile(r"[^a-z0-9 ]")
_WS = re.compile(r"\s+")


def normalize(text: str) -> str:
    t = _NON_ALNUM.sub(" ", text.lower().replace("'", " "))
    return _WS.sub(" ", t).strip()


def wer(references: Sequence[str], hypotheses: Sequence[str]) -> float:
    """Corpus WER (total edits / total reference words). Empty references are skipped."""
    pairs = [(normalize(r), normalize(h)) for r, h in zip(references, hypotheses, strict=True)]
    pairs = [(r, h) for r, h in pairs if r]
    if not pairs:
        raise ValueError("no non-empty references to score")
    refs, hyps = zip(*pairs, strict=True)
    # jiwer rejects empty hypotheses in some versions; a lone space scores as all deletions.
    return float(jiwer.wer(list(refs), [h if h else " " for h in hyps]))
