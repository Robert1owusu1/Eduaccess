"""What Phases 3 and 4 share: the settings, the split, the model, training and testing."""

from __future__ import annotations

import copy
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path

import torch
import yaml

from .evaluate import predict_with_resume, score_rows
from .phase1 import get_shards
from .phase2 import load_split
from .text import normalise
from .torgo import load_audio, parse_name
from .train import Recipe, merge_adapters, personal_copy, train_adapter
from .whisper import load, transcribe


class Study:
    def __init__(self, phase3_config: Path, quick: bool, device: str | None):
        self.root = phase3_config.resolve().parent.parent
        self.quick = quick
        self.cfg = yaml.safe_load(phase3_config.read_text(encoding="utf-8"))
        self.base_cfg = yaml.safe_load((self.root / self.cfg["baseline_config"]).read_text(encoding="utf-8"))
        self.data = yaml.safe_load((self.root / self.base_cfg["data_config"]).read_text(encoding="utf-8"))
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.model_cfg = self.base_cfg["quick_model"] if quick else self.base_cfg["model"]
        self.plan = self.cfg["quick"] if quick else self.cfg
        self.decoding = self.base_cfg["decoding"]
        self.runs = self.root / self.data["runs_dir"]
        self.phase3_dir = self.runs / ("phase3_quick" if quick else "phase3")
        self.prefix = "NOT_A_REAL_RESULT_" if quick else ""

        self.rows = load_split(self.root / self.data["splits_dir"] / self.data["split"]["name"])
        self.test_phrases = {normalise(r["transcript"]) for r in self.rows if r["side"] == "test"}
        everyone = sorted({r["speaker"] for r in self.rows if not parse_name(r["file"]).is_control})
        self.speakers = self.plan["speakers"] if quick else everyone

    def load(self, rows: Iterable[Mapping]) -> None:
        """Loads the audio and the model once. Copies are made in memory, so a lost connection
        cannot stop a long run half-way."""
        print(f"{self.model_cfg['name']} on {self.device}, speakers {', '.join(self.speakers)}", flush=True)
        self.load_audio(rows)
        self.load_model()

    def load_audio(self, rows: Iterable[Mapping]) -> None:
        shards = get_shards(self.data["dataset"], self.root, self.quick)
        self.audio = load_audio(shards, {r["file"] for r in rows})

    def load_model(self) -> None:
        self._original, self.processor = load(self.model_cfg["name"], self.model_cfg["revision"], "cpu")
        self.processor.tokenizer.set_prefix_tokens(
            language=self.decoding["language"], task=self.decoding["task"], predict_timestamps=False
        )

    def general(self):
        """System A itself, without a copy. For reading only: never train this one."""
        return self._original.to(self.device, dtype=torch.float16 if self.device == "cuda" else torch.float32).eval()

    def model(self, adapters: Sequence[Path] = (), half: bool = False):
        """Full precision for training; the same precision as system A for testing."""
        m = merge_adapters(copy.deepcopy(self._original), adapters)
        return m.to(self.device, dtype=torch.float16 if half and self.device == "cuda" else torch.float32).eval()

    def personal(self, speaker: str, choice: Mapping):
        """System C for reading only. It shares most weights with system A, to save memory."""
        return personal_copy(self.general(), [self.adapter("C", speaker, choice)], self.cfg["lora"]["target_modules"])

    def folder(self, system: str, speaker: str, rate: float) -> Path:
        return self.phase3_dir / "adapters" / f"{system}_{speaker}_lr{rate:g}"

    def adapter(self, system: str, speaker: str, choice: Mapping) -> Path:
        return self.folder(system, speaker, choice["learning_rate"]) / f"epoch_{choice['epoch']}"

    def train(
        self, system: str, speaker: str, use: Mapping, out: Path, rate: float,
        start: Sequence[Path] = (), start_choice: Mapping | None = None, passes: int = 1,
    ) -> list[dict]:  # fmt: skip
        c, lora = self.cfg, self.cfg["lora"]
        recipe = Recipe(
            learning_rate=rate, epochs=self.plan["epochs"][system], r=lora["r"], alpha=lora["alpha"],
            dropout=lora["dropout"], target_modules=tuple(lora["target_modules"]), batch_size=c["batch_size"],
            warmup_steps=c["warmup_steps"], max_grad_norm=c["max_grad_norm"], seed=c["seed"],
        )  # fmt: skip
        identity = {"model": self.model_cfg, "system": system, "speaker": speaker, "starts_from": start_choice}
        return train_adapter(
            lambda: self.model(start), self.processor, use["train"], use["val"], self.audio, out, recipe,
            self.decoding, identity, passes,
        )  # fmt: skip

    def test(
        self, system: str, rows: Sequence[Mapping], adapters: Sequence[Path], checkpoint: Path, settings: Mapping
    ) -> list[dict]:
        loaded: list = []

        def predict(batch):
            if not loaded:  # nothing is loaded when the results are already saved
                loaded.append(self.model(adapters, half=True))
            return transcribe(loaded[0], self.processor, [self.audio[r["file"]] for r in batch], self.decoding)

        same = {"model": self.model_cfg, "decoding": self.decoding, "split": self.data["split"], "system": system}
        predictions = predict_with_resume(rows, predict, checkpoint, {**same, **settings}, self.base_cfg["batch_size"])
        return score_rows(rows, predictions, system, self.base_cfg["flags"])

    def device_name(self) -> str:
        return torch.cuda.get_device_name() if self.device == "cuda" else "cpu"
