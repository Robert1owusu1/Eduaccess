"""LoRA adaptation: teaches Whisper with a small add-on instead of changing the whole model.

Based on the loop in training/, with three additions: a validation score after
every epoch, resuming after an interruption, and starting from an adapted model.
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
import random
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
import torch

from .evaluate import by_speaker
from .metrics import score
from .torgo import SAMPLE_RATE
from .whisper import transcribe


@dataclass(frozen=True)
class Recipe:
    learning_rate: float
    epochs: int
    r: int
    alpha: int
    dropout: float
    target_modules: tuple[str, ...]
    batch_size: int
    warmup_steps: int
    max_grad_norm: float
    seed: int


def merge_adapters(model, adapters: Sequence[Path]):
    """Adds finished adapters to the model for good, in order. Used for testing and to start D from B."""
    from peft import PeftModel

    for a in adapters:
        model = PeftModel.from_pretrained(model, str(a)).merge_and_unload()
    return model


def personal_copy(model, adapters: Sequence[Path], targets: Sequence[str]):
    """The model with finished adapters added, sharing every weight that adapters do not change.

    Needs far less memory than a full copy. For reading only: training it would change `model` too."""
    same = {id(p): p for name, p in model.named_parameters() if name.split(".")[-2] not in targets}
    return merge_adapters(copy.deepcopy(model, same), adapters).eval()


def make_labels(processor, texts: Sequence[str]) -> torch.Tensor:
    """Text -> token numbers. The model adds the start token itself; -100 marks padding to ignore."""
    start = processor.tokenizer.convert_tokens_to_ids("<|startoftranscript|>")
    ids = [processor.tokenizer(t).input_ids for t in texts]
    ids = [i[1:] if i[0] == start else i for i in ids]
    out = torch.full((len(ids), max(map(len, ids))), -100, dtype=torch.long)
    for row, i in enumerate(ids):
        out[row, : len(i)] = torch.tensor(i)
    return out


def validation_score(model, processor, rows, audio, decoding: dict, batch_size: int) -> dict:
    """WER and CER per speaker, then averaged, so a speaker with more clips does not dominate."""
    scored = []
    for i in range(0, len(rows), batch_size):
        batch = rows[i : i + batch_size]
        texts = transcribe(model, processor, [audio[r["file"]] for r in batch], decoding)
        scored += [
            {"speaker": r["speaker"], **score(r["transcript"], t)} for r, (t, _) in zip(batch, texts, strict=True)
        ]

    def average(unit: str) -> float:
        each = [
            sum(r[f"{unit}_errors"] for r in v) / sum(r[f"{unit}s"] for r in v) for v in by_speaker(scored).values()
        ]
        return float(np.mean(each))

    return {"val_wer": average("word"), "val_cer": average("char")}


def _save_atomic(path: Path, write: Callable[[Path], None]) -> None:
    tmp = path.with_suffix(".tmp")
    write(tmp)
    os.replace(tmp, path)


def train_adapter(
    load_base: Callable[[], torch.nn.Module],
    processor,
    train_rows: Sequence[Mapping],
    val_rows: Sequence[Mapping],
    audio: Mapping[str, np.ndarray],
    out: Path,
    recipe: Recipe,
    decoding: dict,
    identity: Mapping,
    passes: int = 1,
) -> list[dict]:
    """Trains one adapter and returns its history. Safe to call again: it resumes or returns at once.

    `out/epoch_N/` holds the adapter after epoch N. `out/history.json` holds the
    validation scores. The recordings used are part of the run's identity, so a
    checkpoint can never be continued with other data or settings.

    `passes` = how often each epoch goes through the recordings. More than one is used in
    Phase 4, where a very small set would otherwise give too few learning steps.
    """
    from peft import LoraConfig, get_peft_model

    if not train_rows or not val_rows:
        raise ValueError("training and validation recordings are both needed")
    who = {
        "recipe": asdict(recipe),
        "decoding": decoding,
        **identity,
        "train": sorted(r["utterance_id"] for r in train_rows),
        "val": sorted(r["utterance_id"] for r in val_rows),
    }
    if passes != 1:
        who["passes"] = passes
    key = hashlib.sha256(json.dumps(who, sort_keys=True).encode()).hexdigest()
    history_file, state_file = out / "history.json", out / "state.pt"
    history: list[dict] = []
    if history_file.exists():
        saved = json.loads(history_file.read_text(encoding="utf-8"))
        if saved["key"] != key:
            raise RuntimeError(f"{out} was trained with different data or settings. Use a new run folder.")
        history = saved["epochs"]
        if len(history) == recipe.epochs:
            return history

    torch.manual_seed(recipe.seed)
    model = get_peft_model(
        load_base(),
        LoraConfig(
            r=recipe.r, lora_alpha=recipe.alpha, lora_dropout=recipe.dropout,
            target_modules=list(recipe.target_modules), bias="none",
        ),
    )  # fmt: skip
    device = next(model.parameters()).device
    on_gpu = device.type == "cuda"
    params = {n: p for n, p in model.named_parameters() if p.requires_grad}
    optimiser = torch.optim.AdamW(params.values(), lr=recipe.learning_rate, weight_decay=0.0)
    warmup = torch.optim.lr_scheduler.LambdaLR(optimiser, lambda s: min(1.0, (s + 1) / max(1, recipe.warmup_steps)))
    scaler = torch.amp.GradScaler("cuda", enabled=on_gpu)

    if history:
        state = torch.load(state_file, map_location="cpu", weights_only=True)
        if state["epoch"] < len(history):
            raise RuntimeError(f"{state_file} is older than {history_file}. Delete {out} and train again.")
        history = state["history"]
        with torch.no_grad():
            for n, p in params.items():
                p.copy_(state["params"][n].to(device))
        optimiser.load_state_dict(state["optimiser"])
        warmup.load_state_dict(state["warmup"])
        scaler.load_state_dict(state["scaler"])
        torch.set_rng_state(state["rng"])
        if on_gpu and state["cuda_rng"] is not None:
            torch.cuda.set_rng_state(state["cuda_rng"])
        print(f"  resuming after epoch {len(history)}", flush=True)

    out.mkdir(parents=True, exist_ok=True)
    for epoch in range(len(history) + 1, recipe.epochs + 1):
        started, losses = time.time(), []
        shuffler, order = random.Random(f"{recipe.seed}:{epoch}"), []
        for _ in range(passes):
            one = sorted(train_rows, key=lambda r: r["utterance_id"])
            shuffler.shuffle(one)
            order += one
        model.train()
        for i in range(0, len(order), recipe.batch_size):
            batch = order[i : i + recipe.batch_size]
            x = processor.feature_extractor(
                [audio[r["file"]] for r in batch], sampling_rate=SAMPLE_RATE, return_tensors="pt"
            ).input_features.to(device)
            labels = make_labels(processor, [r["transcript"] for r in batch]).to(device)
            with torch.autocast("cuda", dtype=torch.float16, enabled=on_gpu):
                loss = model(input_features=x, labels=labels).loss
            scaler.scale(loss).backward()
            scaler.unscale_(optimiser)
            torch.nn.utils.clip_grad_norm_(params.values(), recipe.max_grad_norm)
            scaler.step(optimiser)
            scaler.update()
            warmup.step()
            optimiser.zero_grad(set_to_none=True)
            losses.append(loss.item())

        model.eval()
        with torch.autocast("cuda", dtype=torch.float16, enabled=on_gpu):
            val = validation_score(model, processor, val_rows, audio, decoding, recipe.batch_size)
        history.append({"epoch": epoch, "train_loss": float(np.mean(losses)), **val,
                        "seconds": round(time.time() - started, 1)})  # fmt: skip
        print(f"  epoch {epoch}: loss {history[-1]['train_loss']:.3f}, validation WER {val['val_wer']:.1%}", flush=True)

        model.save_pretrained(str(out / f"epoch_{epoch}"))
        state = {
            "epoch": epoch,
            "history": history,
            "params": {n: p.detach().cpu() for n, p in params.items()},
            "optimiser": optimiser.state_dict(),
            "warmup": warmup.state_dict(),
            "scaler": scaler.state_dict(),
            "rng": torch.get_rng_state(),
            "cuda_rng": torch.cuda.get_rng_state() if on_gpu else None,
        }
        # The state goes first: if we stop between the two files, the state is newer and still valid.
        _save_atomic(state_file, lambda p, s=state: torch.save(s, p))
        text = json.dumps({"key": key, "epochs": history, "about": who}, indent=1)
        _save_atomic(history_file, lambda p, t=text: p.write_text(t, encoding="utf-8"))
    state_file.unlink()
    return history
