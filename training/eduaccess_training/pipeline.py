"""Nightly job: for each learner with enough new confirmed clips, train a new
personal adapter and promote it only if it beats the current one.

    eduaccess-train --min-new-clips 20            # all eligible learners
    eduaccess-train --learner <uuid> --dry-run    # one learner, publish nothing

Environment: SUPABASE_URL, SUPABASE_SERVICE_KEY, and optionally SPEECH_URL +
SPEECH_ADMIN_TOKEN to refresh the live service after a promotion.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import tempfile
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from pathlib import Path

import torch

from .data import load_wav, split
from .gate import Decision, GatePolicy, decide
from .metrics import wer
from .model import SpeechCodec, TrainConfig, train_lora, transcribe_all
from .store import Store, SupabaseStore

log = logging.getLogger("eduaccess.pipeline")


@dataclass
class LearnerResult:
    learner_id: str
    status: str  # promoted | rejected | skipped | error
    reason: str
    version: int | None = None
    train_clips: int = 0
    eval_clips: int = 0
    wer_baseline: float | None = None
    wer_previous: float | None = None
    wer_candidate: float | None = None
    loss_history: list[float] = field(default_factory=list)
    seconds: float = 0.0


def run_for_learner(
    learner_id: str,
    store: Store,
    load_base: Callable[[], torch.nn.Module],
    codec: SpeechCodec,
    *,
    base_model_name: str,
    workdir: Path,
    policy: GatePolicy | None = None,
    cfg: TrainConfig | None = None,
    min_train_clips: int = 16,
    dry_run: bool = False,
    generate_kwargs: dict | None = None,
) -> LearnerResult:
    from peft import PeftModel

    policy = policy or GatePolicy()
    cfg = cfg or TrainConfig()
    t0 = time.perf_counter()
    clips = store.clips(learner_id)
    train, held = split(clips)
    res = LearnerResult(learner_id, "skipped", "", train_clips=len(train), eval_clips=len(held))
    if len(train) < min_train_clips or len(held) < policy.min_eval_clips:
        res.reason = f"not enough data ({len(train)} train / {len(held)} held-out)"
        return res

    audio_dir = workdir / "audio" / learner_id
    load = lambda cs: [load_wav(store.fetch_audio(c, audio_dir)) for c in cs]  # noqa: E731
    train_audio, held_audio = load(train), load(held)
    refs = [c.label for c in held]

    # 1. Base model on the held-out clips (the "no personalisation" baseline).
    res.wer_baseline = wer(refs, transcribe_all(load_base(), codec, held_audio, generate_kwargs=generate_kwargs))

    # 2. Currently active adapter on the SAME clips.
    current = store.active_adapter(learner_id)
    if current:
        cur_dir = store.fetch_adapter(current, workdir / "adapters" / learner_id / f"v{current.version}")
        cur_model = PeftModel.from_pretrained(load_base(), str(cur_dir))
        res.wer_previous = wer(refs, transcribe_all(cur_model, codec, held_audio, generate_kwargs=generate_kwargs))
        del cur_model

    # 3. Train a candidate from the base model on all training clips so far.
    version = store.next_version(learner_id)
    out_dir = workdir / "out" / learner_id / f"v{version}"
    stats = train_lora(load_base(), codec, train_audio, [c.label for c in train], out_dir, cfg)
    res.loss_history = stats["loss_history"]
    res.wer_candidate = wer(
        refs, transcribe_all(stats["peft_model"], codec, held_audio, generate_kwargs=generate_kwargs)
    )
    res.version = version

    # 4. Gate.
    decision: Decision = decide(
        baseline_wer=res.wer_baseline,
        current_wer=res.wer_previous,
        candidate_wer=res.wer_candidate,
        eval_clips=len(held),
        policy=policy,
    )
    res.status, res.reason = ("promoted" if decision.promote else "rejected"), decision.reason
    res.seconds = round(time.perf_counter() - t0, 1)
    if dry_run:
        res.status = f"dry-run:{res.status}"
        return res

    # 5. Publish and record (rejected candidates are recorded too, for the audit trail).
    path = store.publish_adapter(learner_id, version, out_dir) if decision.promote else f"{learner_id}/v{version}"
    adapter_id = store.record_adapter(
        {
            "learner_id": learner_id,
            "version": version,
            "base_model": base_model_name,
            "storage_path": path,
            "train_clips": len(train),
            "eval_clips": len(held),
            "wer_baseline": round(res.wer_baseline, 4),
            "wer_previous": None if res.wer_previous is None else round(res.wer_previous, 4),
            "wer_candidate": round(res.wer_candidate, 4),
            "status": "candidate",
        }
    )
    if decision.promote:
        store.promote(adapter_id, decision.reason)
        store.notify_speech_service(learner_id)
    else:
        store.reject(adapter_id, decision.reason)
    return res


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--learner", help="train only this learner id")
    ap.add_argument("--min-new-clips", type=int, default=20)
    ap.add_argument("--base-model", default=os.getenv("BASE_MODEL", "openai/whisper-small"))
    ap.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
    ap.add_argument("--epochs", type=int, default=TrainConfig.epochs)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--report-dir", type=Path, default=Path("reports"))
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")

    from transformers import WhisperForConditionalGeneration, WhisperProcessor

    from .model import WhisperCodec

    store = SupabaseStore(
        os.environ["SUPABASE_URL"],
        os.environ["SUPABASE_SERVICE_KEY"],
        os.getenv("SPEECH_URL"),
        os.getenv("SPEECH_ADMIN_TOKEN"),
    )
    codec = WhisperCodec(WhisperProcessor.from_pretrained(args.base_model))

    def load_base() -> torch.nn.Module:
        return WhisperForConditionalGeneration.from_pretrained(args.base_model).to(args.device)

    learners = [args.learner] if args.learner else sorted(store.eligible_learners(args.min_new_clips))
    log.info("%d learner(s) to process", len(learners))
    results: list[LearnerResult] = []
    with tempfile.TemporaryDirectory(prefix="eduaccess-train-") as tmp:
        for lid in learners:
            try:
                r = run_for_learner(
                    lid,
                    store,
                    load_base,
                    codec,
                    base_model_name=args.base_model,
                    workdir=Path(tmp),
                    cfg=TrainConfig(epochs=args.epochs),
                    dry_run=args.dry_run,
                    generate_kwargs={"language": "en", "task": "transcribe"},
                )
            except Exception as exc:  # one learner's failure must not stop the others
                log.exception("learner %s failed", lid)
                r = LearnerResult(lid, "error", repr(exc))
            log.info("%s: %s — %s", lid, r.status, r.reason)
            results.append(r)

    args.report_dir.mkdir(parents=True, exist_ok=True)
    report = args.report_dir / f"run-{time.strftime('%Y%m%d-%H%M%S')}.json"
    report.write_text(json.dumps([asdict(r) for r in results], indent=2))
    log.info("report written to %s", report)
    return 1 if any(r.status == "error" for r in results) else 0


if __name__ == "__main__":
    raise SystemExit(main())
