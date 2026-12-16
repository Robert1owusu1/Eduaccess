"""Whisper with hot-swappable per-learner LoRA adapters.

One copy of the base model stays in memory. Each learner's adapter is a few MB
and is attached on demand (LRU-evicted beyond `max_loaded`). Because PEFT's
"active adapter" is model-wide state, inference is serialised with a lock; scale
out with more replicas, not more threads.
"""

from __future__ import annotations

import logging
import math
import threading
import time
from collections import OrderedDict
from typing import Any

import numpy as np

from ..errors import Unavailable
from .base import AdapterRef, Transcription

log = logging.getLogger(__name__)


class WhisperLoraTranscriber:
    def __init__(
        self,
        base_model: str,
        *,
        device: str = "cpu",
        language: str | None = "en",
        task: str | None = "transcribe",
        max_new_tokens: int = 64,
        max_loaded: int = 8,
        model: Any = None,
        processor: Any = None,
    ):
        self.name = base_model
        self._base_model_id = base_model
        self._device = device
        self._language = language
        self._task = task
        self._max_new_tokens = max_new_tokens
        self._max_loaded = max(1, max_loaded)
        self._base = model
        self._processor = processor
        self._peft = None  # PeftModel wrapper, created on first adapter load
        self._loaded: OrderedDict[str, AdapterRef] = OrderedDict()
        self._lock = threading.Lock()

    # ------------------------------------------------------------------ setup
    def is_ready(self) -> bool:
        return self._base is not None and self._processor is not None

    def load(self) -> None:
        if self.is_ready():
            return
        import torch
        from transformers import WhisperForConditionalGeneration, WhisperProcessor

        t0 = time.perf_counter()
        dtype = torch.float16 if self._device.startswith("cuda") else torch.float32
        self._processor = WhisperProcessor.from_pretrained(self._base_model_id)
        self._base = WhisperForConditionalGeneration.from_pretrained(self._base_model_id, torch_dtype=dtype)
        self._base.to(self._device).eval()
        log.info("loaded %s on %s in %.1fs", self._base_model_id, self._device, time.perf_counter() - t0)

    # --------------------------------------------------------------- adapters
    def _ensure_adapter(self, ref: AdapterRef) -> str:
        """Attach the adapter if needed and return its PEFT adapter name."""
        name = f"l_{ref.learner_id.replace('-', '')}_v{ref.version}"
        if name in self._loaded:
            self._loaded.move_to_end(name)
            return name

        from peft import PeftModel

        if self._peft is None:
            self._peft = PeftModel.from_pretrained(self._base, str(ref.path), adapter_name=name, is_trainable=False)
            self._peft.eval()
        else:
            self._peft.load_adapter(str(ref.path), adapter_name=name, is_trainable=False)
        self._loaded[name] = ref
        log.info("attached adapter %s (%d loaded)", ref.cache_key, len(self._loaded))

        # Older versions of this learner's adapter are now stale.
        for old in [n for n, r in self._loaded.items() if r.learner_id == ref.learner_id and n != name]:
            self._evict(old, active=name)
        while len(self._loaded) > self._max_loaded:
            self._evict(next(iter(self._loaded)), active=name)
        return name

    def _evict(self, name: str, *, active: str) -> None:
        self._peft.set_adapter(active)  # never delete the active adapter
        self._peft.delete_adapter(name)
        self._loaded.pop(name, None)
        log.info("evicted adapter %s", name)

    @property
    def loaded_adapters(self) -> list[str]:
        return [r.cache_key for r in self._loaded.values()]

    # -------------------------------------------------------------- inference
    def transcribe(self, samples: np.ndarray, *, prompt: str | None, adapter: AdapterRef | None) -> Transcription:
        if not self.is_ready():
            raise Unavailable("speech model is still loading")
        import torch

        with self._lock, torch.inference_mode():
            fe = self._processor.feature_extractor
            feats = fe(samples, sampling_rate=16_000, return_tensors="pt").input_features
            param = next(self._base.parameters())
            feats = feats.to(param.device, dtype=param.dtype)

            gen_kwargs: dict[str, Any] = {
                "max_new_tokens": self._max_new_tokens,
                "return_dict_in_generate": True,
                "output_scores": True,
            }
            if self._language:
                gen_kwargs["language"] = self._language
            if self._task:
                gen_kwargs["task"] = self._task
            if prompt:
                ids = self._processor.get_prompt_ids(prompt, return_tensors="pt")
                gen_kwargs["prompt_ids"] = ids.to(param.device)

            used: AdapterRef | None = None
            if adapter is not None:
                name = self._ensure_adapter(adapter)
                self._peft.set_adapter(name)
                out = self._peft.generate(input_features=feats, **gen_kwargs)
                used = adapter
            elif self._peft is not None:
                with self._peft.disable_adapter():
                    out = self._peft.generate(input_features=feats, **gen_kwargs)
            else:
                out = self._base.generate(input_features=feats, **gen_kwargs)

            # Only the newly generated tokens have scores; this also drops any prompt tokens.
            n_new = len(out.scores)
            gen_tokens = out.sequences[0, -n_new:] if n_new else out.sequences[0, :0]
            logprobs = [
                torch.log_softmax(step[0].float(), dim=-1)[tok].item()
                for step, tok in zip(out.scores, gen_tokens, strict=True)
            ]
            text = self._processor.tokenizer.decode(gen_tokens, skip_special_tokens=True).strip()

        confidence = math.exp(sum(logprobs) / len(logprobs)) if logprobs else 0.0
        return Transcription(text=text, confidence=float(min(max(confidence, 0.0), 1.0)), model=self.name, adapter=used)
