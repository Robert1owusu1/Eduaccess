"""Public API models. Field names are part of the contract with the mobile app."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class OptionMatchOut(BaseModel):
    key: str | None = Field(description="Option key the learner most likely said, e.g. 'B'")
    text: str | None
    score: float = Field(ge=0, le=100)
    method: Literal["letter", "text", "none"]
    ambiguous: bool = False
    runner_up: str | None = None
    spoken: str | None = Field(
        default=None, description="Words the learner said, e.g. 'option B'; store it on the attempt. Null if unclear"
    )


class AdapterOut(BaseModel):
    id: str
    version: int


class TranscriptionOut(BaseModel):
    transcript: str = Field(description="What the model heard, unedited")
    readback: str = Field(description="What the app should read back for the learner to confirm")
    asr_confidence: float = Field(ge=0, le=1)
    confidence: float = Field(ge=0, le=1, description="Overall confidence after option matching")
    match: OptionMatchOut | None = Field(description="Only for multiple-choice questions")
    suggest_tap_fallback: bool = Field(description="Offer tap-to-choose instead of asking again")
    needs_confirmation: Literal[True] = True
    adapter: AdapterOut | None = Field(description="Personal model used, if any; store it on the attempt")
    model: str
    audio_seconds: float
    latency_ms: int


class ErrorOut(BaseModel):
    code: str
    message: str
    request_id: str | None = None
