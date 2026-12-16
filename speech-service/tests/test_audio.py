import pytest

from app.audio import TARGET_SR, decode_wav
from app.errors import InvalidAudio, PayloadTooLarge

from .conftest import make_wav

LIMITS = dict(max_bytes=2_000_000, min_seconds=0.3, max_seconds=30.0, silence_rms=0.003)


@pytest.mark.parametrize("sr,channels,width", [(16000, 1, 2), (44100, 2, 2), (8000, 1, 1), (48000, 1, 4)])
def test_decodes_common_formats_to_16k_mono(sr, channels, width):
    audio = decode_wav(make_wav(1.0, sr=sr, channels=channels, width=width), **LIMITS)
    assert abs(len(audio.samples) - TARGET_SR) <= 1
    assert audio.samples.ndim == 1
    assert 0.1 < audio.rms < 0.2  # 0.2 amplitude sine -> rms ~0.141


def test_rejects_non_wav():
    with pytest.raises(InvalidAudio) as e:
        decode_wav(b"ID3" + b"\0" * 100, **LIMITS)
    assert e.value.code == "unsupported_format"


def test_rejects_too_short():
    with pytest.raises(InvalidAudio) as e:
        decode_wav(make_wav(0.1), **LIMITS)
    assert e.value.code == "audio_too_short"


def test_rejects_too_long():
    with pytest.raises(InvalidAudio) as e:
        decode_wav(make_wav(31.0, sr=8000), **LIMITS)
    assert e.value.code == "audio_too_long"


def test_rejects_silence():
    with pytest.raises(InvalidAudio) as e:
        decode_wav(make_wav(1.0, amplitude=0.0001), **LIMITS)
    assert e.value.code == "no_speech"


def test_rejects_oversized_payload():
    with pytest.raises(PayloadTooLarge):
        decode_wav(make_wav(2.0), **{**LIMITS, "max_bytes": 1000})
