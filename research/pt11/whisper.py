"""Running Whisper. Every system is decoded with the same settings."""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
import torch

from .torgo import SAMPLE_RATE


def load(name: str, revision: str, device: str):
    from transformers import WhisperForConditionalGeneration, WhisperProcessor

    processor = WhisperProcessor.from_pretrained(name, revision=revision)
    model = WhisperForConditionalGeneration.from_pretrained(name, revision=revision)
    model.to(device, dtype=torch.float16 if device == "cuda" else torch.float32).eval()
    return model, processor


@torch.inference_mode()
def transcribe(model, processor, audio: Sequence[np.ndarray], decoding: dict) -> list[tuple[str, bool]]:
    """Returns (text, hit the length limit) for each recording."""
    p = next(model.parameters())
    inputs = processor.feature_extractor(
        list(audio), sampling_rate=SAMPLE_RATE, return_tensors="pt", return_attention_mask=True
    )
    ids = model.generate(
        input_features=inputs.input_features.to(p.device, dtype=p.dtype),
        attention_mask=inputs.attention_mask.to(p.device),
        **decoding,
    )
    special = set(processor.tokenizer.all_special_ids)
    out = []
    for seq in ids.tolist():
        n_text = sum(t not in special for t in seq)
        text = processor.tokenizer.decode(seq, skip_special_tokens=True).strip()
        # The limit may or may not include Whisper's few start tokens, so allow for them.
        out.append((text, n_text >= decoding["max_new_tokens"] - 4))
    return out
