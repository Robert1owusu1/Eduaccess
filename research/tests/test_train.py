"""Real LoRA training on a tiny random Whisper: offline, on CPU. Says nothing about real accuracy."""

import json
from types import SimpleNamespace

import numpy as np
import pytest
import torch
import transformers

from pt11 import train as train_module
from pt11.train import Recipe, make_labels, merge_adapters, personal_copy, train_adapter

VOCAB = ["keyboard", "mouse", "monitor", "printer"]
IDS = {w: 10 + i for i, w in enumerate(VOCAB)}
DECODING = {"max_new_tokens": 4, "do_sample": False}


class Tokenizer:
    all_special_ids = [0, 1, 2]

    def convert_tokens_to_ids(self, token):
        return 1

    def __call__(self, text):
        return SimpleNamespace(input_ids=[1, *(IDS[w] for w in text.split()), 2])

    def decode(self, ids, skip_special_tokens=True):
        return " ".join(w for i in ids for w, n in IDS.items() if n == i)


PROCESSOR = SimpleNamespace(feature_extractor=transformers.WhisperFeatureExtractor(), tokenizer=Tokenizer())


def tiny():
    cfg = transformers.WhisperConfig(
        vocab_size=64, encoder_layers=1, decoder_layers=1, encoder_attention_heads=2, decoder_attention_heads=2,
        d_model=32, encoder_ffn_dim=32, decoder_ffn_dim=32, max_target_positions=64,
        decoder_start_token_id=1, bos_token_id=1, eos_token_id=2, pad_token_id=0,
    )  # fmt: skip
    torch.manual_seed(0)
    m = transformers.WhisperForConditionalGeneration(cfg)
    m.generation_config = transformers.GenerationConfig(decoder_start_token_id=1, eos_token_id=2, pad_token_id=0)
    return m.eval()


def clips(n, start=0):
    rows = [{"utterance_id": f"u{i}", "speaker": "M01", "file": f"f{i}", "transcript": VOCAB[i % 4]}
            for i in range(start, start + n)]  # fmt: skip
    t = np.arange(8000) / 16_000
    audio = {r["file"]: (0.3 * np.sin(2 * np.pi * (300 + 200 * IDS[r["transcript"]]) * t)).astype(np.float32)
             for r in rows}  # fmt: skip
    return rows, audio


def recipe(epochs=3, **kw):
    base = dict(learning_rate=1e-2, r=4, alpha=8, dropout=0.1, target_modules=("q_proj", "v_proj"), batch_size=4,
                warmup_steps=2, max_grad_norm=1.0, seed=1)  # fmt: skip
    return Recipe(epochs=epochs, **{**base, **kw})


TRAIN, AUDIO = clips(8)
VAL, MORE = clips(2, start=8)
AUDIO = AUDIO | MORE


def go(out, r=None, load_base=tiny, train=TRAIN):
    return train_adapter(load_base, PROCESSOR, train, VAL, AUDIO, out, r or recipe(), DECODING, {"system": "C"})


def weights(folder):
    from safetensors.torch import load_file

    return load_file(folder / "adapter_model.safetensors")


def test_labels_have_no_start_token_and_ignore_padding():
    assert make_labels(PROCESSOR, ["mouse", "mouse printer"]).tolist() == [[11, 2, -100], [11, 13, 2]]


def test_training_learns_and_saves_every_epoch(tmp_path):
    h = go(tmp_path / "a")
    assert h[-1]["train_loss"] < h[0]["train_loss"]
    assert [e["epoch"] for e in h] == [1, 2, 3] and all("val_wer" in e for e in h)
    assert all((tmp_path / "a" / f"epoch_{i}" / "adapter_model.safetensors").exists() for i in (1, 2, 3))
    assert not (tmp_path / "a" / "state.pt").exists()


def test_interrupted_training_gives_the_same_adapter(tmp_path, monkeypatch):
    whole = go(tmp_path / "whole")
    real, calls = train_module.validation_score, []

    def stop_in_epoch_2(*a, **k):
        calls.append(1)
        if len(calls) == 2:
            raise KeyboardInterrupt
        return real(*a, **k)

    monkeypatch.setattr(train_module, "validation_score", stop_in_epoch_2)
    with pytest.raises(KeyboardInterrupt):
        go(tmp_path / "cut")
    monkeypatch.setattr(train_module, "validation_score", real)
    resumed = go(tmp_path / "cut")
    assert [e["train_loss"] for e in resumed] == pytest.approx([e["train_loss"] for e in whole])
    a, b = weights(tmp_path / "whole" / "epoch_3"), weights(tmp_path / "cut" / "epoch_3")
    assert all(torch.allclose(a[k], b[k]) for k in a)


def test_finished_run_is_not_trained_again_and_other_data_is_refused(tmp_path):
    first = go(tmp_path / "a", recipe(1))
    assert go(tmp_path / "a", recipe(1), load_base=lambda: pytest.fail("trained again")) == first
    with pytest.raises(RuntimeError, match="different data or settings"):
        go(tmp_path / "a", recipe(1), train=TRAIN[:-1])


def test_second_adapter_starts_from_the_first(tmp_path):
    """System D: B is merged into the model, then a new personal adapter is added on top."""
    go(tmp_path / "B", recipe(1))
    b = [tmp_path / "B" / "epoch_1"]
    start, plain = merge_adapters(tiny(), b).state_dict(), tiny().state_dict()
    assert start.keys() == plain.keys()
    assert any(not torch.equal(start[k], plain[k]) for k in plain)
    go(tmp_path / "D", recipe(1), load_base=lambda: merge_adapters(tiny(), b))
    both = merge_adapters(tiny(), [*b, tmp_path / "D" / "epoch_1"]).state_dict()
    assert any(not torch.equal(both[k], start[k]) for k in start)


def test_history_records_exactly_which_recordings_were_used(tmp_path):
    go(tmp_path / "a", recipe(1))
    about = json.loads((tmp_path / "a" / "history.json").read_text())["about"]
    assert about["train"] == sorted(r["utterance_id"] for r in TRAIN)


def test_tested_model_is_the_trained_model(tmp_path):
    """Merging the adapter must give the trained model's output, and fit the training clips better than A."""
    from peft import PeftModel

    go(tmp_path / "a")
    adapter = tmp_path / "a" / "epoch_3"

    def run(model):
        x = PROCESSOR.feature_extractor(
            [AUDIO[r["file"]] for r in TRAIN], sampling_rate=16_000, return_tensors="pt"
        ).input_features
        with torch.no_grad():
            out = model.eval()(input_features=x, labels=make_labels(PROCESSOR, [r["transcript"] for r in TRAIN]))
        return out.loss.item(), out.logits

    plain_loss, plain = run(tiny())
    _, trained = run(PeftModel.from_pretrained(tiny(), str(adapter)))
    merged_loss, merged = run(merge_adapters(tiny(), [adapter]))
    assert torch.allclose(merged, trained, atol=1e-4)
    assert not torch.allclose(merged, plain, atol=1e-2)
    assert merged_loss < plain_loss

    # The copy that shares memory is the same model, and leaves the general model as it was.
    general = tiny()
    shared = personal_copy(general, [adapter], recipe().target_modules)
    assert torch.equal(run(shared)[1], merged)
    assert torch.equal(run(general)[1], plain)
    ours, theirs = dict(general.named_parameters()), dict(shared.named_parameters())
    assert {n.split(".")[-2] for n in ours if ours[n] is not theirs[n]} == {"q_proj", "v_proj"}


def test_passes_repeat_every_clip_equally(tmp_path, monkeypatch):
    seen, real = [], train_module.make_labels
    monkeypatch.setattr(train_module, "make_labels", lambda p, texts: seen.extend(texts) or real(p, texts))
    train_adapter(tiny, PROCESSOR, TRAIN, VAL, AUDIO, tmp_path / "a", recipe(1), DECODING, {}, passes=3)
    assert sorted(seen) == sorted([r["transcript"] for r in TRAIN] * 3)
