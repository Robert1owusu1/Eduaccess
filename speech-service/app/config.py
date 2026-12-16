"""Runtime configuration, read from environment variables prefixed EDUACCESS_."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="EDUACCESS_", env_file=".env", extra="ignore")

    env: Literal["dev", "test", "prod"] = "dev"

    # --- model -------------------------------------------------------------
    transcriber: Literal["whisper", "fake"] = "whisper"
    base_model: str = "openai/whisper-small"
    device: str = "cpu"  # "cuda" on a GPU host
    language: str | None = "en"
    max_new_tokens: int = 64
    adapter_dir: Path = Path("/var/lib/eduaccess/adapters")
    max_loaded_adapters: int = 8
    adapter_cache_ttl_s: int = 120

    # --- Supabase ----------------------------------------------------------
    supabase_url: str | None = None
    supabase_anon_key: SecretStr | None = None  # publishable key; used with the learner's JWT
    supabase_service_key: SecretStr | None = None  # only for downloading adapters
    supabase_jwt_secret: SecretStr | None = None  # legacy HS256 projects; JWKS used otherwise
    jwt_audience: str = "authenticated"
    question_cache_ttl_s: int = 300

    # --- admin -------------------------------------------------------------
    admin_token: SecretStr | None = None  # used by the training pipeline to refresh adapters

    # --- audio & policy ----------------------------------------------------
    max_upload_bytes: int = 2_000_000
    min_audio_seconds: float = 0.3
    max_audio_seconds: float = 30.0
    silence_rms_threshold: float = 0.003
    low_confidence_threshold: float = 0.55
    mcq_min_match_score: float = 70.0
    mcq_ambiguity_margin: float = 8.0
    rate_limit_per_minute: int = 30

    cors_origins: list[str] = []

    @field_validator("supabase_url")
    @classmethod
    def _strip_slash(cls, v: str | None) -> str | None:
        return v.rstrip("/") if v else v

    @property
    def jwks_url(self) -> str | None:
        return f"{self.supabase_url}/auth/v1/.well-known/jwks.json" if self.supabase_url else None


@lru_cache
def get_settings() -> Settings:
    return Settings()
