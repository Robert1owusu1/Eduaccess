"""End-to-end training and pipeline tests on a tiny Whisper (offline, CPU)."""

import uuid
from pathlib import Path

import pytest

from eduaccess_training import pipeline
from eduaccess_training.data import Clip, wav_bytes
from eduaccess_training.gate import Decision, GatePolicy
from eduaccess_training.model import TrainConfig, train_lora, transcribe_all
from eduaccess_training.store import ActiveAdapter

from .conftest import VOCAB, tiny_whisper, tone

FAST = TrainConfig(
    r=4, alpha=8, lr=1e-2, epochs=6, batch_size=8, target_modules=("q_proj", "v_proj", "k_proj", "out_proj")
)


def test_lora_training_reduces_loss_and_saves_adapter(codec, tmp_path):
    words = VOCAB * 2
    stats = train_lora(
        tiny_whisper(), codec, [tone(w, seed=i) for i, w in enumerate(words)], words, tmp_path / "adapter", FAST
    )
    assert stats["loss_history"][-1] < stats["loss_history"][0]
    assert stats["trainable_params"] < 0.2 * stats["total_params"]
    assert (tmp_path / "adapter" / "adapter_config.json").exists()
    assert (tmp_path / "adapter" / "adapter_model.safetensors").exists()
    out = transcribe_all(stats["peft_model"], codec, [tone("mouse")], max_new_tokens=4)
    assert isinstance(out[0], str)


class FakeStore:
    def __init__(self, root: Path, n_clips: int = 60, active: ActiveAdapter | None = None):
        self.root = root
        self.audio = {}
        self._clips = []
        for i in range(n_clips):
            w = VOCAB[i % len(VOCAB)]
            cid = str(uuid.UUID(int=i + 1))
            self.audio[cid] = wav_bytes(tone(w, seed=i))
            self._clips.append(Clip(cid, "learner-1", w, f"learner-1/{cid}.wav"))
        self.active = active
        self.published, self.recorded, self.promoted, self.rejected, self.notified = [], [], [], [], []

    def eligible_learners(self, min_new_clips):
        return {"learner-1": len(self._clips)}

    def clips(self, learner_id):
        return list(self._clips)

    def fetch_audio(self, clip, dest_dir):
        dest_dir.mkdir(parents=True, exist_ok=True)
        p = dest_dir / f"{clip.attempt_id}.wav"
        p.write_bytes(self.audio[clip.attempt_id])
        return p

    def active_adapter(self, learner_id):
        return self.active

    def fetch_adapter(self, adapter, dest_dir):
        return self.root / "existing_adapter"

    def next_version(self, learner_id):
        return 2 if self.active else 1

    def publish_adapter(self, learner_id, version, local_dir):
        assert (local_dir / "adapter_model.safetensors").exists()
        self.published.append(version)
        return f"{learner_id}/v{version}"

    def record_adapter(self, row):
        self.recorded.append(row)
        return f"ad-{row['version']}"

    def promote(self, adapter_id, reason):
        self.promoted.append(adapter_id)

    def reject(self, adapter_id, reason):
        self.rejected.append((adapter_id, reason))

    def notify_speech_service(self, learner_id):
        self.notified.append(learner_id)


def _run(store, codec, tmp_path, **kw):
    return pipeline.run_for_learner(
        "learner-1",
        store,
        tiny_whisper,
        codec,
        base_model_name="tiny",
        workdir=tmp_path,
        cfg=FAST,
        min_train_clips=16,
        generate_kwargs={"max_new_tokens": 4},
        **kw,
    )


@pytest.mark.parametrize("promote", [True, False])
def test_pipeline_publishes_only_promoted_adapters(codec, tmp_path, monkeypatch, promote):
    monkeypatch.setattr(pipeline, "decide", lambda **k: Decision(promote, "forced"))
    store = FakeStore(tmp_path)
    r = _run(store, codec, tmp_path)
    assert r.status == ("promoted" if promote else "rejected")
    assert r.eval_clips >= 8 and r.train_clips + r.eval_clips == 60
    assert r.wer_baseline is not None and r.wer_candidate is not None and r.wer_previous is None
    assert len(store.recorded) == 1 and store.recorded[0]["status"] == "candidate"
    if promote:
        assert store.published == [1] and store.promoted == ["ad-1"] and store.notified == ["learner-1"]
        assert store.rejected == []
    else:
        assert store.published == [] and store.promoted == [] and store.rejected == [("ad-1", "forced")]


def test_pipeline_compares_against_current_adapter(codec, tmp_path, monkeypatch):
    # Save a real "current" adapter for the store to hand back.
    words = VOCAB * 2
    train_lora(
        tiny_whisper(),
        codec,
        [tone(w, seed=i) for i, w in enumerate(words)],
        words,
        tmp_path / "existing_adapter",
        FAST,
    )
    seen = {}

    def spy(**k):
        seen.update(k)
        return Decision(False, "spy")

    monkeypatch.setattr(pipeline, "decide", spy)
    store = FakeStore(tmp_path, active=ActiveAdapter("ad-1", 1, "learner-1/v1"))
    r = _run(store, codec, tmp_path)
    assert r.version == 2 and r.wer_previous is not None
    assert seen["current_wer"] == r.wer_previous


def test_dry_run_writes_nothing(codec, tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "decide", lambda **k: Decision(True, "forced"))
    store = FakeStore(tmp_path)
    r = _run(store, codec, tmp_path, dry_run=True)
    assert r.status == "dry-run:promoted"
    assert store.recorded == [] and store.published == [] and store.promoted == []


def test_skips_when_not_enough_data(codec, tmp_path):
    store = FakeStore(tmp_path, n_clips=10)
    r = _run(store, codec, tmp_path, policy=GatePolicy(min_eval_clips=8))
    assert r.status == "skipped" and "not enough data" in r.reason
