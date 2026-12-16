from __future__ import annotations

import numpy as np
import pytest
import torch
import transformers

from eduaccess_training.data import SR

VOCAB = ["keyboard", "mouse", "monitor", "printer", "speaker", "input", "output", "device"]
WORD2ID = {w: 10 + i for i, w in enumerate(VOCAB)}
ID2WORD = {i: w for w, i in WORD2ID.items()}


class StubCodec:
    """Word-level tokenizer over a tiny vocabulary; real feature extraction."""

    decoder_start_token_id = 1
    pad_token_id = 0

    def __init__(self):
        self.fe = transformers.WhisperFeatureExtractor(feature_size=80)

    def features(self, audio):
        return self.fe(list(audio), sampling_rate=SR, return_tensors="pt").input_features

    def encode(self, text):
        return [WORD2ID[w] for w in text.lower().split() if w in WORD2ID] + [2]

    def decode(self, ids):
        return " ".join(ID2WORD[int(i)] for i in ids if int(i) in ID2WORD)


def tiny_whisper(seed: int = 0) -> torch.nn.Module:
    cfg = transformers.WhisperConfig(
        vocab_size=64,
        num_mel_bins=80,
        encoder_layers=1,
        decoder_layers=1,
        encoder_attention_heads=2,
        decoder_attention_heads=2,
        d_model=32,
        encoder_ffn_dim=64,
        decoder_ffn_dim=64,
        max_source_positions=1500,
        max_target_positions=128,
        decoder_start_token_id=1,
        pad_token_id=0,
        eos_token_id=2,
        bos_token_id=1,
    )
    torch.manual_seed(seed)
    m = transformers.WhisperForConditionalGeneration(cfg)
    m.generation_config = transformers.GenerationConfig(decoder_start_token_id=1, eos_token_id=2, pad_token_id=0)
    return m


def tone(word: str, seconds: float = 0.6, seed: int = 0) -> np.ndarray:
    """A distinct tone per word, so a model can in principle learn the mapping."""
    rng = np.random.default_rng(seed)
    f = 200 + 120 * VOCAB.index(word)
    t = np.arange(int(seconds * SR)) / SR
    return (0.3 * np.sin(2 * np.pi * f * t) + 0.01 * rng.standard_normal(len(t))).astype(np.float32)


@pytest.fixture
def codec():
    return StubCodec()
