"""One text normaliser for everything: splitting phrases and scoring systems.

Whisper writes "8" where TORGO's transcript says "eight". Its own English
normaliser makes such pairs equal, so we use it for every system.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

SPELLINGS = Path(__file__).parent / "assets" / "whisper_normalizer.json"  # from openai/whisper-small (Apache-2.0)


@lru_cache(maxsize=1)
def _normaliser():
    from transformers.models.whisper.english_normalizer import EnglishTextNormalizer

    return EnglishTextNormalizer(json.loads(SPELLINGS.read_text(encoding="utf-8")))


@lru_cache(maxsize=100_000)
def normalise(text: str) -> str:
    return " ".join(_normaliser()(text).split())
