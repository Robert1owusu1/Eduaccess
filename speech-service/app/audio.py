"""Audio decoding and validation.

Accepts PCM WAV (8/16/24/32-bit, any sample rate, mono or stereo) — the format
the Flutter `record` package produces — and returns 16 kHz mono float32, which
is what Whisper expects. Kept dependency-free (stdlib `wave` + numpy).
"""

from __future__ import annotations

import io
import wave
from dataclasses import dataclass

import numpy as np

from .errors import InvalidAudio, PayloadTooLarge

TARGET_SR = 16_000


@dataclass(frozen=True)
class Audio:
    samples: np.ndarray  # float32, mono, 16 kHz, range [-1, 1]

    @property
    def seconds(self) -> float:
        return len(self.samples) / TARGET_SR

    @property
    def rms(self) -> float:
        return float(np.sqrt(np.mean(np.square(self.samples)))) if len(self.samples) else 0.0


def _pcm_to_float(raw: bytes, sample_width: int) -> np.ndarray:
    if sample_width == 1:  # unsigned 8-bit
        return (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
    if sample_width == 2:
        return np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    if sample_width == 3:
        b = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 3)
        ints = b[:, 0].astype(np.int32) | (b[:, 1].astype(np.int32) << 8) | (b[:, 2].astype(np.int32) << 16)
        ints = np.where(ints & 0x800000, ints - 0x1000000, ints)
        return ints.astype(np.float32) / 8388608.0
    if sample_width == 4:
        return np.frombuffer(raw, dtype="<i4").astype(np.float32) / 2147483648.0
    raise InvalidAudio(f"unsupported sample width: {sample_width * 8}-bit")


def _resample(x: np.ndarray, sr: int) -> np.ndarray:
    if sr == TARGET_SR or len(x) == 0:
        return x
    n_out = int(round(len(x) * TARGET_SR / sr))
    t_in = np.arange(len(x), dtype=np.float64) / sr
    t_out = np.arange(n_out, dtype=np.float64) / TARGET_SR
    return np.interp(t_out, t_in, x).astype(np.float32)


def decode_wav(
    data: bytes,
    *,
    max_bytes: int,
    min_seconds: float,
    max_seconds: float,
    silence_rms: float,
) -> Audio:
    if len(data) > max_bytes:
        raise PayloadTooLarge(f"audio is larger than {max_bytes} bytes")
    if len(data) < 44 or data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        raise InvalidAudio("audio must be a PCM WAV file", code="unsupported_format")
    try:
        with wave.open(io.BytesIO(data), "rb") as w:
            channels, width, sr, frames = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
            if sr < 8000 or sr > 96000:
                raise InvalidAudio(f"unsupported sample rate: {sr}")
            if frames / sr > max_seconds + 0.5:
                raise InvalidAudio(f"recording is longer than {max_seconds:.0f} seconds", code="audio_too_long")
            raw = w.readframes(frames)
    except (wave.Error, EOFError) as exc:
        raise InvalidAudio(f"could not read WAV: {exc}", code="unsupported_format") from exc

    x = _pcm_to_float(raw, width)
    if channels > 1:
        x = x[: len(x) - len(x) % channels].reshape(-1, channels).mean(axis=1)
    audio = Audio(np.clip(_resample(x, sr), -1.0, 1.0).astype(np.float32))

    if audio.seconds < min_seconds:
        raise InvalidAudio("recording is too short", code="audio_too_short")
    if audio.rms < silence_rms:
        raise InvalidAudio("no speech was heard", code="no_speech")
    return audio
