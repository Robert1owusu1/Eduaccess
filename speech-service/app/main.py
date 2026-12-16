"""HTTP API. Run: uvicorn --factory app.main:create_app --host 0.0.0.0 --port 8000

(`from __future__ import annotations` is deliberately absent: FastAPI must
resolve the `Annotated[..., Depends(...)]` hints on the nested route functions.)
"""

import json
import logging
import time
import uuid
from contextlib import asynccontextmanager
from typing import Annotated

import anyio
import httpx
from fastapi import Depends, FastAPI, File, Form, Header, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from . import __version__
from .auth import Principal, TokenVerifier, require_admin
from .config import Settings, get_settings
from .errors import PayloadTooLarge, ServiceError
from .rate_limit import RateLimiter
from .repositories import (
    AdapterRepository,
    LocalAdapters,
    QuestionRepository,
    SupabaseAdapters,
    SupabaseQuestions,
)
from .schemas import ErrorOut, TranscriptionOut
from .service import TranscriptionService
from .transcribers import FakeTranscriber, Transcriber


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "t": round(record.created, 3),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        payload.update(getattr(record, "extra_fields", {}))
        return json.dumps(payload)


def _configure_logging() -> None:
    root = logging.getLogger()
    if not any(isinstance(h.formatter, JsonFormatter) for h in root.handlers):
        h = logging.StreamHandler()
        h.setFormatter(JsonFormatter())
        root.handlers = [h]
        root.setLevel(logging.INFO)


log = logging.getLogger("eduaccess.api")


def _build_transcriber(settings: Settings) -> Transcriber:
    if settings.transcriber == "fake":
        return FakeTranscriber()
    from .transcribers.whisper_lora import WhisperLoraTranscriber

    return WhisperLoraTranscriber(
        settings.base_model,
        device=settings.device,
        language=settings.language,
        max_new_tokens=settings.max_new_tokens,
        max_loaded=settings.max_loaded_adapters,
    )


def create_app(
    settings: Settings | None = None,
    *,
    transcriber: Transcriber | None = None,
    questions: QuestionRepository | None = None,
    adapters: AdapterRepository | None = None,
    verifier: TokenVerifier | None = None,
) -> FastAPI:
    settings = settings or get_settings()
    _configure_logging()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        http = httpx.AsyncClient(timeout=httpx.Timeout(10.0, connect=5.0))
        tr = transcriber or _build_transcriber(settings)
        qs = questions
        ad = adapters
        if qs is None:
            if not (settings.supabase_url and settings.supabase_anon_key):
                raise RuntimeError("EDUACCESS_SUPABASE_URL and EDUACCESS_SUPABASE_ANON_KEY are required")
            qs = SupabaseQuestions(
                http,
                settings.supabase_url,
                settings.supabase_anon_key.get_secret_value(),
                settings.question_cache_ttl_s,
            )
        if ad is None:
            settings.adapter_dir.mkdir(parents=True, exist_ok=True)
            if settings.supabase_url and settings.supabase_service_key:
                ad = SupabaseAdapters(
                    http,
                    settings.supabase_url,
                    settings.supabase_service_key.get_secret_value(),
                    settings.adapter_dir,
                    settings.adapter_cache_ttl_s,
                )
            else:
                ad = LocalAdapters(settings.adapter_dir)
        app.state.service = TranscriptionService(settings, tr, qs, ad)
        app.state.verifier = verifier or TokenVerifier(settings)
        app.state.limiter = RateLimiter(settings.rate_limit_per_minute)

        def _load_model() -> None:
            try:
                tr.load()
            except Exception:  # stay up; /readyz reports 503 so the orchestrator can restart us
                log.exception("model failed to load")

        # Load the model off the event loop so /healthz answers during start-up.
        async with anyio.create_task_group() as tg:
            tg.start_soon(anyio.to_thread.run_sync, _load_model)
            yield
        await http.aclose()

    app = FastAPI(
        title="EduAccess Speech Service",
        version=__version__,
        description="Speaker-adaptive transcription of learners' spoken answers. "
        "Every result must be read back and confirmed by the learner before it is submitted.",
        lifespan=lifespan,
        responses={
            401: {"model": ErrorOut},
            404: {"model": ErrorOut},
            422: {"model": ErrorOut},
            429: {"model": ErrorOut},
            503: {"model": ErrorOut},
        },
    )
    if settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_methods=["GET", "POST"],
            allow_headers=["Authorization", "Content-Type"],
        )

    @app.middleware("http")
    async def request_context(request: Request, call_next):
        rid = request.headers.get("x-request-id") or uuid.uuid4().hex[:16]
        request.state.request_id = rid
        t0 = time.perf_counter()
        response = await call_next(request)
        response.headers["x-request-id"] = rid
        # Privacy: never log transcripts, tokens or audio. Only operational metadata.
        log.info(
            "request",
            extra={
                "extra_fields": {
                    "rid": rid,
                    "method": request.method,
                    "path": request.url.path,
                    "status": response.status_code,
                    "ms": int((time.perf_counter() - t0) * 1000),
                }
            },
        )
        return response

    @app.exception_handler(ServiceError)
    async def service_error(request: Request, exc: ServiceError):
        body = ErrorOut(code=exc.code, message=exc.message, request_id=getattr(request.state, "request_id", None))
        return JSONResponse(status_code=exc.status_code, content=body.model_dump())

    def principal(request: Request, authorization: Annotated[str | None, Header()] = None) -> Principal:
        p = request.app.state.verifier.verify(authorization)
        request.app.state.limiter.check(p.user_id)
        return p

    @app.get("/healthz", tags=["ops"])
    async def healthz():
        return {"status": "ok", "version": __version__}

    @app.get("/readyz", tags=["ops"])
    async def readyz(request: Request):
        ready = request.app.state.service.transcriber.is_ready()
        return JSONResponse(
            status_code=200 if ready else 503,
            content={"ready": ready, "model": request.app.state.service.transcriber.name},
        )

    @app.post(
        "/v1/transcriptions",
        response_model=TranscriptionOut,
        tags=["speech"],
        summary="Transcribe a spoken answer to a question",
    )
    async def transcribe(
        request: Request,
        who: Annotated[Principal, Depends(principal)],
        audio: Annotated[UploadFile, File(description="PCM WAV, ideally 16 kHz mono, max 30 s")],
        question_id: Annotated[str, Form(pattern=r"^[0-9a-fA-F-]{36}$")],
    ) -> TranscriptionOut:
        limit = request.app.state.service.settings.max_upload_bytes
        data = await audio.read(limit + 1)
        if len(data) > limit:
            raise PayloadTooLarge(f"audio is larger than {limit} bytes")
        return await request.app.state.service.transcribe(who, question_id, data)

    @app.post(
        "/v1/admin/adapters/refresh",
        tags=["admin"],
        status_code=204,
        summary="Drop cached adapter lookups after the pipeline promotes a new version",
    )
    async def refresh_adapters(
        request: Request, authorization: Annotated[str | None, Header()] = None, learner_id: str | None = None
    ):
        require_admin(request.app.state.service.settings, authorization)
        request.app.state.service.adapters.invalidate(learner_id)

    return app


def __getattr__(name: str):  # lazy so importing app.main in tests doesn't read env
    if name == "app":
        return create_app()
    raise AttributeError(name)
