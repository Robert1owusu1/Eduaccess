"""Exercises the real Whisper + PEFT code path on a tiny randomly initialised
Whisper model, so it runs offline in CI without downloading weights."""

from pathlib import Path

import numpy as np
import pytest

torch = pytest.importorskip("torch")
transformers = pytest.importorskip("transformers")
peft = pytest.importorskip("peft")

from app.transcribers.base import AdapterRef  # noqa: E402
from app.transcribers.whisper_lora import WhisperLoraTranscriber  # noqa: E402

pytestmark = pytest.mark.ml


class StubTokenizer:
    def decode(self, ids, skip_special_tokens=True):
        return " ".join(f"t{int(i)}" for i in ids if int(i) > 2)


class StubProcessor:
    def __init__(self):
        self.feature_extractor = transformers.WhisperFeatureExtractor(feature_size=80)
        self.tokenizer = StubTokenizer()

    def get_prompt_ids(self, text, return_tensors="pt"):
        return torch.tensor([50, 51, 52])


def tiny_whisper(seed=0):
    cfg = transformers.WhisperConfig(
        vocab_size=120,
        num_mel_bins=80,
        encoder_layers=1,
        decoder_layers=1,
        encoder_attention_heads=2,
        decoder_attention_heads=2,
        d_model=32,
        encoder_ffn_dim=64,
        decoder_ffn_dim=64,
        max_source_positions=1500,
        max_target_positions=64,
        decoder_start_token_id=1,
        pad_token_id=0,
        eos_token_id=2,
        bos_token_id=1,
    )
    torch.manual_seed(seed)
    m = transformers.WhisperForConditionalGeneration(cfg).eval()
    m.generation_config = transformers.GenerationConfig(decoder_start_token_id=1, eos_token_id=2, pad_token_id=0)
    return m


def make_adapter(dir_: Path, learner: str, version: int, seed: int) -> AdapterRef:
    torch.manual_seed(seed)
    cfg = peft.LoraConfig(r=4, lora_alpha=8, target_modules=["q_proj", "v_proj"], init_lora_weights=False)
    pm = peft.get_peft_model(tiny_whisper(), cfg)
    path = dir_ / learner / f"v{version}"
    pm.save_pretrained(str(path))
    return AdapterRef(id=f"{learner}-{version}", learner_id=learner, version=version, path=path)


@pytest.fixture
def tr():
    return WhisperLoraTranscriber(
        "tiny",
        language=None,
        task=None,
        max_new_tokens=6,
        max_loaded=2,
        model=tiny_whisper(),
        processor=StubProcessor(),
    )


@pytest.fixture
def audio():
    rng = np.random.default_rng(0)
    return (rng.standard_normal(16000) * 0.1).astype(np.float32)


def test_base_model_transcribes(tr, audio):
    r = tr.transcribe(audio, prompt=None, adapter=None)
    assert isinstance(r.text, str) and 0.0 <= r.confidence <= 1.0 and r.adapter is None


def test_prompt_tokens_are_not_in_the_transcript(tr, audio):
    r = tr.transcribe(audio, prompt="Options A, B.", adapter=None)
    assert not {"t50", "t51", "t52"} & set(r.text.split()[:3])


def test_adapter_is_used_and_does_not_leak_into_base(tr, audio, tmp_path):
    before = tr.transcribe(audio, prompt=None, adapter=None)
    a = make_adapter(tmp_path, "learner-a", 1, seed=1)
    with_adapter = tr.transcribe(audio, prompt=None, adapter=a)
    after = tr.transcribe(audio, prompt=None, adapter=None)
    assert with_adapter.adapter == a
    assert tr.loaded_adapters == ["learner-a:v1"]
    assert (after.text, round(after.confidence, 6)) == (before.text, round(before.confidence, 6))


def test_new_version_replaces_old_version(tr, audio, tmp_path):
    tr.transcribe(audio, prompt=None, adapter=make_adapter(tmp_path, "learner-a", 1, seed=1))
    tr.transcribe(audio, prompt=None, adapter=make_adapter(tmp_path, "learner-a", 2, seed=2))
    assert tr.loaded_adapters == ["learner-a:v2"]


def test_lru_eviction(tr, audio, tmp_path):
    a = make_adapter(tmp_path, "a", 1, seed=1)
    b = make_adapter(tmp_path, "b", 1, seed=2)
    c = make_adapter(tmp_path, "c", 1, seed=3)
    for ref in (a, b, a, c):  # max_loaded=2 -> b is least recently used
        tr.transcribe(audio, prompt=None, adapter=ref)
    assert sorted(tr.loaded_adapters) == ["a:v1", "c:v1"]
    assert tr.transcribe(audio, prompt=None, adapter=b).adapter == b
