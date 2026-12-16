"""The promotion gate: a new personal model goes live only if it is measurably
better on clips it never trained on. A learner must never get a worse model."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class GatePolicy:
    min_eval_clips: int = 8
    min_relative_improvement: float = 0.05  # candidate must cut WER by >= 5 % of the comparison WER
    max_allowed_wer: float = 0.80  # above this the adapter is not useful, whatever the improvement


@dataclass(frozen=True)
class Decision:
    promote: bool
    reason: str


def decide(
    *,
    baseline_wer: float,
    current_wer: float | None,
    candidate_wer: float,
    eval_clips: int,
    policy: GatePolicy = GatePolicy(),
) -> Decision:
    if eval_clips < policy.min_eval_clips:
        return Decision(False, f"only {eval_clips} held-out clips; need {policy.min_eval_clips}")
    if candidate_wer > policy.max_allowed_wer:
        return Decision(False, f"candidate WER {candidate_wer:.3f} above ceiling {policy.max_allowed_wer:.2f}")
    if candidate_wer > baseline_wer:
        return Decision(False, f"candidate WER {candidate_wer:.3f} worse than base model {baseline_wer:.3f}")

    reference, label = (baseline_wer, "base model") if current_wer is None else (current_wer, "current adapter")
    needed = reference * (1 - policy.min_relative_improvement)
    if reference == 0:
        return Decision(False, f"{label} is already perfect on held-out clips")
    if candidate_wer > needed:
        return Decision(
            False,
            f"candidate WER {candidate_wer:.3f} does not beat {label} {reference:.3f} "
            f"by {policy.min_relative_improvement:.0%} (needs <= {needed:.3f})",
        )
    return Decision(
        True,
        f"WER {reference:.3f} -> {candidate_wer:.3f} vs {label} "
        f"(base {baseline_wer:.3f}) on {eval_clips} held-out clips",
    )
