"""Use case: transcribe one spoken answer to one question."""

from __future__ import annotations

import time

import anyio

from .audio import decode_wav
from .auth import Principal
from .config import Settings
from .matching import build_prompt, match_option
from .repositories import AdapterRepository, QuestionRepository
from .schemas import AdapterOut, OptionMatchOut, TranscriptionOut
from .transcribers.base import Transcriber


class TranscriptionService:
    def __init__(
        self, settings: Settings, transcriber: Transcriber, questions: QuestionRepository, adapters: AdapterRepository
    ):
        self.settings = settings
        self.transcriber = transcriber
        self.questions = questions
        self.adapters = adapters

    async def transcribe(self, principal: Principal, question_id: str, wav: bytes) -> TranscriptionOut:
        t0 = time.perf_counter()
        s = self.settings
        audio = decode_wav(
            wav,
            max_bytes=s.max_upload_bytes,
            min_seconds=s.min_audio_seconds,
            max_seconds=s.max_audio_seconds,
            silence_rms=s.silence_rms_threshold,
        )
        question = await self.questions.get(principal, question_id)
        # Personal adapters only ever apply to the learner they were trained on.
        adapter = await self.adapters.active_for(principal.user_id) if principal.is_learner else None
        prompt = build_prompt(question.answer_type, question.options, question.topic_keywords)

        result = await anyio.to_thread.run_sync(
            lambda: self.transcriber.transcribe(audio.samples, prompt=prompt, adapter=adapter)
        )

        match_out = None
        readback = result.text
        confidence = result.confidence
        if question.answer_type == "mcq":
            m = match_option(
                result.text, question.options, min_score=s.mcq_min_match_score, ambiguity_margin=s.mcq_ambiguity_margin
            )
            match_out = OptionMatchOut(**m.__dict__)
            if m.key:
                readback = f"{m.key}. {m.text}"
                confidence = 0.4 * result.confidence + 0.6 * (m.score / 100.0)
                if m.ambiguous:
                    confidence *= 0.5
            else:
                confidence = min(confidence, 0.3)

        suggest_tap = question.answer_type == "mcq" and (
            confidence < s.low_confidence_threshold or match_out is None or match_out.key is None
        )
        return TranscriptionOut(
            transcript=result.text,
            readback=readback,
            asr_confidence=round(result.confidence, 4),
            confidence=round(min(max(confidence, 0.0), 1.0), 4),
            match=match_out,
            suggest_tap_fallback=suggest_tap,
            adapter=AdapterOut(id=result.adapter.id, version=result.adapter.version) if result.adapter else None,
            model=result.model,
            audio_seconds=round(audio.seconds, 2),
            latency_ms=int((time.perf_counter() - t0) * 1000),
        )
