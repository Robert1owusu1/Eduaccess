"""Supabase access for the pipeline (service key; runs only on trusted machines)."""

from __future__ import annotations

import logging
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import httpx

from .data import Clip

log = logging.getLogger(__name__)
ADAPTER_FILES = ("adapter_config.json", "adapter_model.safetensors")


@dataclass(frozen=True)
class ActiveAdapter:
    id: str
    version: int
    storage_path: str


class Store(Protocol):
    def eligible_learners(self, min_new_clips: int) -> dict[str, int]: ...
    def clips(self, learner_id: str) -> list[Clip]: ...
    def fetch_audio(self, clip: Clip, dest_dir: Path) -> Path: ...
    def active_adapter(self, learner_id: str) -> ActiveAdapter | None: ...
    def fetch_adapter(self, adapter: ActiveAdapter, dest_dir: Path) -> Path: ...
    def next_version(self, learner_id: str) -> int: ...
    def publish_adapter(self, learner_id: str, version: int, local_dir: Path) -> str: ...
    def record_adapter(self, row: dict) -> str: ...
    def promote(self, adapter_id: str, reason: str) -> None: ...
    def reject(self, adapter_id: str, reason: str) -> None: ...
    def notify_speech_service(self, learner_id: str) -> None: ...


class SupabaseStore:
    def __init__(
        self,
        url: str,
        service_key: str,
        speech_url: str | None = None,
        admin_token: str | None = None,
        timeout: float = 60.0,
    ):
        self.url = url.rstrip("/")
        headers = {"apikey": service_key}
        if service_key.startswith("eyJ"):
            headers["Authorization"] = f"Bearer {service_key}"
        self.http = httpx.Client(headers=headers, timeout=timeout)
        self.speech_url = speech_url.rstrip("/") if speech_url else None
        self.admin_token = admin_token

    # --- reads --------------------------------------------------------------
    def _get(self, path: str, **params) -> list[dict]:
        r = self.http.get(f"{self.url}/rest/v1/{path}", params=params)
        r.raise_for_status()
        return r.json()

    def eligible_learners(self, min_new_clips: int) -> dict[str, int]:
        clips = self._get("training_clips", select="learner_id,created_at")
        last = {}
        for row in self._get("adapters", select="learner_id,created_at", order="created_at.asc"):
            last[row["learner_id"]] = row["created_at"]
        new: dict[str, int] = defaultdict(int)
        for c in clips:
            if c["created_at"] > last.get(c["learner_id"], ""):
                new[c["learner_id"]] += 1
        return {lid: n for lid, n in new.items() if n >= min_new_clips}

    def clips(self, learner_id: str) -> list[Clip]:
        rows = self._get(
            "training_clips",
            learner_id=f"eq.{learner_id}",
            select="attempt_id,learner_id,label,audio_path",
            order="created_at.asc",
        )
        return [Clip(r["attempt_id"], r["learner_id"], r["label"], r["audio_path"]) for r in rows]

    def fetch_audio(self, clip: Clip, dest_dir: Path) -> Path:
        dest = dest_dir / f"{clip.attempt_id}.wav"
        if not dest.exists():
            r = self.http.get(f"{self.url}/storage/v1/object/recordings/{clip.audio_path}")
            r.raise_for_status()
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(r.content)
        return dest

    def active_adapter(self, learner_id: str) -> ActiveAdapter | None:
        rows = self._get(
            "adapters", learner_id=f"eq.{learner_id}", status="eq.active", select="id,version,storage_path"
        )
        return ActiveAdapter(rows[0]["id"], rows[0]["version"], rows[0]["storage_path"]) if rows else None

    def fetch_adapter(self, adapter: ActiveAdapter, dest_dir: Path) -> Path:
        dest_dir.mkdir(parents=True, exist_ok=True)
        for f in ADAPTER_FILES:
            r = self.http.get(f"{self.url}/storage/v1/object/adapters/{adapter.storage_path}/{f}")
            r.raise_for_status()
            (dest_dir / f).write_bytes(r.content)
        return dest_dir

    def next_version(self, learner_id: str) -> int:
        rows = self._get("adapters", learner_id=f"eq.{learner_id}", select="version", order="version.desc", limit=1)
        return (rows[0]["version"] + 1) if rows else 1

    # --- writes -------------------------------------------------------------
    def publish_adapter(self, learner_id: str, version: int, local_dir: Path) -> str:
        prefix = f"{learner_id}/v{version}"
        for f in ADAPTER_FILES:
            r = self.http.post(
                f"{self.url}/storage/v1/object/adapters/{prefix}/{f}",
                content=(local_dir / f).read_bytes(),
                headers={"content-type": "application/octet-stream", "x-upsert": "true"},
            )
            r.raise_for_status()
        return prefix

    def record_adapter(self, row: dict) -> str:
        r = self.http.post(f"{self.url}/rest/v1/adapters", json=row, headers={"Prefer": "return=representation"})
        r.raise_for_status()
        return r.json()[0]["id"]

    def promote(self, adapter_id: str, reason: str) -> None:
        r = self.http.post(
            f"{self.url}/rest/v1/rpc/promote_adapter", json={"p_adapter_id": adapter_id, "p_reason": reason}
        )
        r.raise_for_status()

    def reject(self, adapter_id: str, reason: str) -> None:
        r = self.http.patch(
            f"{self.url}/rest/v1/adapters",
            params={"id": f"eq.{adapter_id}"},
            json={"status": "rejected", "decision_reason": reason},
        )
        r.raise_for_status()

    def notify_speech_service(self, learner_id: str) -> None:
        if not (self.speech_url and self.admin_token):
            return
        try:
            httpx.post(
                f"{self.speech_url}/v1/admin/adapters/refresh",
                params={"learner_id": learner_id},
                headers={"Authorization": f"Bearer {self.admin_token}"},
                timeout=10,
            ).raise_for_status()
        except httpx.HTTPError:
            # Not fatal: the service's adapter cache expires on its own within minutes.
            log.warning("could not notify speech service for %s", learner_id)
