"""WER, CER, confidence intervals and output flags. The same functions score every system."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

import numpy as np

from .text import normalise


def edits(ref: Sequence, hyp: Sequence) -> int:
    """Fewest substitutions + deletions + insertions that turn hyp into ref."""
    prev = list(range(len(hyp) + 1))
    for i, r in enumerate(ref, 1):
        cur = [i]
        for j, h in enumerate(hyp, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (r != h)))
        prev = cur
    return prev[-1]


def score(reference: str, prediction: str) -> dict:
    """Error counts for one recording, after normalising both texts."""
    ref, hyp = normalise(reference), normalise(prediction)
    if not ref:
        raise ValueError(f"reference {reference!r} is empty after normalisation")
    r, h = ref.split(), hyp.split()
    return {
        "reference_normalised": ref,
        "prediction_normalised": hyp,
        "word_errors": edits(r, h),
        "words": len(r),
        "char_errors": edits(ref, hyp),
        "chars": len(ref),
    }


def longest_repeat(words: Sequence[str]) -> int:
    """How many times in a row the same word or group of words is said. 'go go go' -> 3."""
    best = min(1, len(words))
    for size in range(1, len(words) // 2 + 1):
        for start in range(len(words) - size):
            unit, n = words[start : start + size], 1
            while words[start + n * size : start + (n + 1) * size] == unit:
                n += 1
            best = max(best, n)
    return best


def flag(row: Mapping, hit_limit: bool, repeat_times: int, extra_words: int) -> dict:
    """Marks suspicious output. Flagged predictions still count in every score."""
    ref, hyp = row["reference_normalised"].split(), row["prediction_normalised"].split()
    return {
        "flag_empty": not hyp,
        "flag_repeated": longest_repeat(hyp) >= max(repeat_times, longest_repeat(ref) + 1),
        "flag_extra_words": len(hyp) - len(ref) >= extra_words,
        "flag_hit_length_limit": hit_limit,
    }


def _by_phrase(rows: Sequence[Mapping], unit: str, phrases: Sequence[str]) -> tuple[np.ndarray, np.ndarray]:
    at = {p: i for i, p in enumerate(phrases)}
    err, total = np.zeros(len(phrases)), np.zeros(len(phrases))
    for r in rows:
        i = at[r["reference_normalised"]]
        err[i] += r[f"{unit}_errors"]
        total[i] += r[f"{unit}s"]
    return err, total


def _draws(n_phrases: int, samples: int, seed: int) -> np.ndarray:
    """How often each phrase is picked in each resample. Phrases, not clips: repeats of a phrase are related."""
    rng = np.random.default_rng(seed)
    return rng.multinomial(n_phrases, np.full(n_phrases, 1 / n_phrases), size=samples).astype(np.float32)


def error_rate(
    rows_by_speaker: Mapping[str, Sequence[Mapping]],
    unit: str = "word",
    samples: int = 10_000,
    seed: int = 0,
    minus: Mapping[str, Sequence[Mapping]] | None = None,
) -> dict:
    """Error rate per speaker, then averaged over speakers, with a 95% bootstrap interval.

    One speaker: total errors / total words. With `minus`, returns the paired
    difference (this system - other system) on the same recordings.
    """
    if minus is not None:
        for s, rows in rows_by_speaker.items():
            if sorted(r["utterance_id"] for r in rows) != sorted(r["utterance_id"] for r in minus[s]):
                raise ValueError(f"{s}: the two systems were not tested on the same recordings")
    phrases = sorted({r["reference_normalised"] for rows in rows_by_speaker.values() for r in rows})
    draws = _draws(len(phrases), samples, seed)
    values, resampled = [], []
    for s, rows in rows_by_speaker.items():
        err, total = _by_phrase(rows, unit, phrases)
        if minus is not None:
            err = err - _by_phrase(minus[s], unit, phrases)[0]
        values.append(err.sum() / total.sum())
        den = draws @ total
        with np.errstate(invalid="ignore", divide="ignore"):
            resampled.append(np.where(den > 0, (draws @ err) / den, np.nan))
    low, high = np.nanpercentile(np.mean(resampled, axis=0), [2.5, 97.5])
    return {"value": float(np.mean(values)), "low": float(low), "high": float(high)}
