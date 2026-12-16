"""LoRA training and evaluation for Whisper.

`SpeechCodec` hides the Hugging Face processor so the loop can be unit-tested
on a tiny model with a stub tokenizer. In production use `WhisperCodec`.
"""

from __future__ import annotations

import logging
import math
import random
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Protocol

import numpy as np
import torch

log = logging.getLogger(__name__)


class SpeechCodec(Protocol):
    decoder_start_token_id: int
    pad_token_id: int

    def features(self, audio: Sequence[np.ndarray]) -> torch.Tensor: ...

    def encode(self, text: str) -> list[int]: ...

    def decode(self, ids: torch.Tensor) -> str: ...


class WhisperCodec:
    def __init__(self, processor: Any, language: str = "english", task: str = "transcribe"):
        self.p = processor
        self.p.tokenizer.set_prefix_tokens(language=language, task=task, predict_timestamps=False)
        self.decoder_start_token_id = self.p.tokenizer.convert_tokens_to_ids("<|startoftranscript|>")
        self.pad_token_id = self.p.tokenizer.pad_token_id

    def features(self, audio):
        return self.p.feature_extractor(list(audio), sampling_rate=16_000, return_tensors="pt").input_features

    def encode(self, text):
        ids = self.p.tokenizer(text).input_ids
        return ids[1:] if ids and ids[0] == self.decoder_start_token_id else ids

    def decode(self, ids):
        return self.p.tokenizer.decode(ids, skip_special_tokens=True).strip()


@dataclass
class TrainConfig:
    r: int = 8
    alpha: int = 16
    dropout: float = 0.05
    target_modules: tuple[str, ...] = ("q_proj", "v_proj")
    lr: float = 1e-3
    epochs: int = 8
    batch_size: int = 8
    weight_decay: float = 0.0
    max_grad_norm: float = 1.0
    seed: int = 13


def _batches(n: int, size: int, rng: random.Random):
    idx = list(range(n))
    rng.shuffle(idx)
    for i in range(0, n, size):
        yield idx[i : i + size]


def train_lora(
    base_model: torch.nn.Module,
    codec: SpeechCodec,
    audio: Sequence[np.ndarray],
    texts: Sequence[str],
    out_dir: Path,
    cfg: TrainConfig | None = None,
    device: str = "cpu",
) -> dict:
    """Fits a fresh LoRA adapter on one learner's clips; saves it to out_dir.
    Returns training statistics for the report."""
    from peft import LoraConfig, get_peft_model

    cfg = cfg or TrainConfig()
    if len(audio) != len(texts) or not audio:
        raise ValueError("need the same, non-zero number of clips and labels")
    torch.manual_seed(cfg.seed)
    rng = random.Random(cfg.seed)

    lcfg = LoraConfig(
        r=cfg.r, lora_alpha=cfg.alpha, lora_dropout=cfg.dropout, target_modules=list(cfg.target_modules), bias="none"
    )
    model = get_peft_model(base_model, lcfg).to(device)
    trainable = sum(p.numel() for p in model.parameters() if p.requires_grad)
    total = sum(p.numel() for p in model.parameters())

    feats = codec.features(audio)
    labels = [codec.encode(t) for t in texts]
    opt = torch.optim.AdamW(
        [p for p in model.parameters() if p.requires_grad], lr=cfg.lr, weight_decay=cfg.weight_decay
    )
    steps = cfg.epochs * math.ceil(len(audio) / cfg.batch_size)
    sched = torch.optim.lr_scheduler.LambdaLR(opt, lambda s: max(0.0, 1 - s / max(1, steps)))

    history = []
    model.train()
    for epoch in range(cfg.epochs):
        losses = []
        for b in _batches(len(audio), cfg.batch_size, rng):
            longest = max(len(labels[i]) for i in b)
            lab = torch.full((len(b), longest), -100, dtype=torch.long)
            for row, i in enumerate(b):
                lab[row, : len(labels[i])] = torch.tensor(labels[i])
            x = feats[b].to(device, dtype=next(model.parameters()).dtype)
            loss = model(input_features=x, labels=lab.to(device)).loss
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), cfg.max_grad_norm)
            opt.step()
            sched.step()
            opt.zero_grad(set_to_none=True)
            losses.append(loss.item())
        history.append(float(np.mean(losses)))
        log.info("epoch %d loss %.4f", epoch + 1, history[-1])

    out_dir.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(str(out_dir))
    model.eval()
    return {
        "loss_history": history,
        "trainable_params": trainable,
        "total_params": total,
        "clips": len(audio),
        "config": asdict(cfg),
        "peft_model": model,
    }


@torch.inference_mode()
def transcribe_all(
    model: torch.nn.Module,
    codec: SpeechCodec,
    audio: Sequence[np.ndarray],
    max_new_tokens: int = 64,
    generate_kwargs: dict | None = None,
) -> list[str]:
    model.eval()
    out: list[str] = []
    param = next(model.parameters())
    kwargs = {"max_new_tokens": max_new_tokens, **(generate_kwargs or {})}
    for x in audio:
        f = codec.features([x]).to(param.device, dtype=param.dtype)
        seq = model.generate(input_features=f, **kwargs)
        out.append(codec.decode(seq[0]))
    return out
