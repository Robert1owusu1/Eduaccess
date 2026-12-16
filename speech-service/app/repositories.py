"""Data access for questions and adapters.

- Questions are read with the LEARNER'S OWN token, so Supabase row-level
  security decides what they may see (unassigned questions come back empty).
- Adapters are downloaded with the service key, because learners have no
  access to the `adapters` bucket. Files are cached on local disk by version.
"""

from __future__ import annotations

import asyncio
import json
import logging
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

import httpx

from .auth import Principal
from .errors import NotFound, Unavailable
from .matching import Option, parse_options
from .transcribers.base import AdapterRef
from .ttl_cache import TTLCache

log = logging.getLogger(__name__)

ADAPTER_FILES = ("adapter_config.json", "adapter_model.safetensors")


@dataclass(frozen=True)
class QuestionContext:
    id: str
    answer_type: str
    options: list[Option] = field(default_factory=list)
    topic_keywords: list[str] = field(default_factory=list)


class QuestionRepository(Protocol):
    async def get(self, principal: Principal, question_id: str) -> QuestionContext: ...


class AdapterRepository(Protocol):
    async def active_for(self, learner_id: str) -> AdapterRef | None: ...

    def invalidate(self, learner_id: str | None = None) -> None: ...


# --------------------------------------------------------------------- memory
class InMemoryQuestions:
    def __init__(self, questions: dict[str, QuestionContext], visible_to: dict[str, set[str]] | None = None):
        self._q = questions
        self._visible = visible_to  # user_id -> question ids; None = everyone sees everything

    async def get(self, principal: Principal, question_id: str) -> QuestionContext:
        q = self._q.get(question_id)
        if q is None or (self._visible is not None and question_id not in self._visible.get(principal.user_id, set())):
            raise NotFound("question not found or not assigned to you", code="question_not_found")
        return q


class LocalAdapters:
    """Reads `<adapter_dir>/<learner_id>/active.json` -> {"id":..., "version": N}.
    Used in development and tests, and as the on-disk cache layout in production."""

    def __init__(self, adapter_dir: Path):
        self._dir = adapter_dir

    async def active_for(self, learner_id: str) -> AdapterRef | None:
        manifest = self._dir / learner_id / "active.json"
        if not manifest.exists():
            return None
        meta = json.loads(manifest.read_text())
        path = self._dir / learner_id / f"v{meta['version']}"
        if not (path / "adapter_config.json").exists():
            log.warning("active adapter for %s missing on disk", learner_id)
            return None
        return AdapterRef(id=meta["id"], learner_id=learner_id, version=int(meta["version"]), path=path)

    def invalidate(self, learner_id: str | None = None) -> None:
        return None


# ------------------------------------------------------------------- supabase
class SupabaseQuestions:
    def __init__(self, client: httpx.AsyncClient, base_url: str, anon_key: str, ttl_s: int):
        self._http = client
        self._url = base_url
        self._anon = anon_key
        self._cache: TTLCache[tuple[str, str], QuestionContext] = TTLCache(ttl_s)

    async def get(self, principal: Principal, question_id: str) -> QuestionContext:
        key = (principal.user_id, question_id)
        if (hit := self._cache.get(key)) is not None:
            return hit
        try:
            r = await self._http.get(
                f"{self._url}/rest/v1/questions",
                params={"id": f"eq.{question_id}", "select": "id,answer_type,options,topics(keywords)"},
                headers={"apikey": self._anon, "Authorization": f"Bearer {principal.token}"},
            )
        except httpx.HTTPError as exc:
            raise Unavailable("question store unreachable", code="upstream_unavailable") from exc
        if r.status_code in (400, 404) or (r.status_code == 200 and not r.json()):
            raise NotFound("question not found or not assigned to you", code="question_not_found")
        if r.status_code != 200:
            raise Unavailable(f"question store error {r.status_code}", code="upstream_unavailable")
        row = r.json()[0]
        q = QuestionContext(
            id=row["id"],
            answer_type=row["answer_type"],
            options=parse_options(row.get("options")),
            topic_keywords=list((row.get("topics") or {}).get("keywords") or []),
        )
        self._cache.set(key, q)
        return q


class SupabaseAdapters:
    def __init__(self, client: httpx.AsyncClient, base_url: str, service_key: str, cache_dir: Path, ttl_s: int):
        self._http = client
        self._url = base_url
        self._key = service_key
        self._local = LocalAdapters(cache_dir)
        self._dir = cache_dir
        self._cache: TTLCache[str, AdapterRef | None] = TTLCache(ttl_s)
        self._locks: dict[str, asyncio.Lock] = {}

    def _headers(self) -> dict[str, str]:
        h = {"apikey": self._key}
        if self._key.startswith("eyJ"):  # legacy JWT service key
            h["Authorization"] = f"Bearer {self._key}"
        return h

    def invalidate(self, learner_id: str | None = None) -> None:
        if learner_id is None:
            self._cache.clear()
        else:
            self._cache.pop(learner_id)

    async def active_for(self, learner_id: str) -> AdapterRef | None:
        cached = self._cache.get(learner_id, default="miss")
        if cached != "miss":
            return cached
        lock = self._locks.setdefault(learner_id, asyncio.Lock())
        async with lock:
            ref = await self._fetch(learner_id)
            self._cache.set(learner_id, ref)
            return ref

    async def _fetch(self, learner_id: str) -> AdapterRef | None:
        try:
            r = await self._http.get(
                f"{self._url}/rest/v1/adapters",
                params={"learner_id": f"eq.{learner_id}", "status": "eq.active", "select": "id,version,storage_path"},
                headers=self._headers(),
            )
            r.raise_for_status()
        except httpx.HTTPError:
            # Degrade gracefully: the base model still works without the adapter.
            log.exception("adapter lookup failed for %s; using base model", learner_id)
            return None
        rows = r.json()
        if not rows:
            return None
        row = rows[0]
        target = self._dir / learner_id / f"v{row['version']}"
        if not (target / "adapter_config.json").exists():
            await self._download(row["storage_path"], target)
        (self._dir / learner_id / "active.json").write_text(json.dumps({"id": row["id"], "version": row["version"]}))
        return await self._local.active_for(learner_id)

    async def _download(self, storage_path: str, target: Path) -> None:
        tmp = target.with_suffix(".partial")
        shutil.rmtree(tmp, ignore_errors=True)
        tmp.mkdir(parents=True, exist_ok=True)
        try:
            for fname in ADAPTER_FILES:
                url = f"{self._url}/storage/v1/object/adapters/{storage_path.strip('/')}/{fname}"
                async with self._http.stream("GET", url, headers=self._headers()) as resp:
                    resp.raise_for_status()
                    with open(tmp / fname, "wb") as fh:
                        async for chunk in resp.aiter_bytes():
                            fh.write(chunk)
            shutil.rmtree(target, ignore_errors=True)
            tmp.rename(target)  # atomic: never leave a half-downloaded adapter in place
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
