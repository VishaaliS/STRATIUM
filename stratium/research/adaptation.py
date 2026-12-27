"""Replay model adaptation, E2/E3 hybrid fusion, drift alerts, and fallback (STR-016).

Covers SPEC.md §S3 (engine progression V1->V3, valid nonnegative weights summing to 1,
unconditional protective exits), §S4 (matured-evidence adaptive updates, scheduled vs
drift-triggered refresh, cooldown, recovery, deterministic fallback), §S7, and §S8
(Q11, Q12, Q13). Uses pure Python stdlib math for zero-dependency deterministic replay.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from stratium import SCHEMA_VERSION
from stratium.core.contracts import PartitionType

DEFAULT_ADAPTATION_DIR = Path("data/adaptation")

FACTOR_NAMES: tuple[str, ...] = (
    "direction",
    "strength",
    "participation",
    "relative_performance",
    "conditions",
)
FIXED_WEIGHTS: dict[str, float] = {name: 0.2 for name in FACTOR_NAMES}

FusionTreatmentId = Literal[
    "E1_FIXED_NO_GATE",
    "E2_ADAPTIVE_NO_GATE",
    "E3_FIXED_WITH_GATE",
    "E3_ADAPTIVE_WITH_GATE",
]
DriftModeId = Literal[
    "ROLLING_BASELINE",
    "SCHEDULED_ONLY",
    "SCHEDULED_PLUS_DRIFT",
]
ActionType = Literal["BUY", "HOLD", "STAY_OUT", "SELL"]
DriftStateType = Literal["NORMAL", "ALERT", "COOLDOWN", "RECOVERED"]


class AdaptationSessionInput(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    session_idx: int = Field(ge=0)
    session_date: date
    symbol: str
    factors: dict[str, float | None]
    matured_return_pct: float | None = None
    matured_date: date | None = None
    future_return_pct: float | None = None
    model_prob_positive: float | None = Field(default=None, ge=0.0, le=1.0)
    model_expected_return_pct: float | None = None
    model_confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    eligible: bool = True
    prior_position: Literal["FLAT", "LONG"] = "FLAT"
    protective_exit_triggered: bool = False
    protective_exit_reason: str | None = None


class DriftPolicyConfig(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    drift_threshold: float = Field(default=0.35, gt=0.0)
    min_samples: int = Field(default=12, ge=1)
    cooldown_sessions: int = Field(default=5, ge=1)
    recovery_sessions: int = Field(default=3, ge=1)
    scheduled_interval_sessions: int = Field(default=6, ge=1)
    model_cutoff_prob: float = Field(default=0.55, ge=0.0, le=1.0)
    confidence_gate: float = Field(default=0.60, ge=0.0, le=1.0)
    buy_threshold: float = Field(default=0.60, ge=0.0, le=1.0)
    weight_tolerance: float = Field(default=1e-9, gt=0.0)


class WeightVersionRecord(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    weight_version_id: str
    effective_date: date
    matured_cutoff_date: date
    matured_sample_count: int = Field(ge=0)
    weights: dict[str, float]
    previous_weights: dict[str, float]
    update_reason: str
    fallback_active: bool = False
    fallback_reason: str | None = None
    evidence_note: str


class DecisionTimelineRow(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    decision_id: str
    session_date: date
    symbol: str
    treatment_id: FusionTreatmentId
    drift_mode: DriftModeId
    weight_version_id: str
    model_version_id: str
    model_cutoff_prob: float
    confidence_gate: float
    fusion_rule: str
    eligible: bool
    prior_position: Literal["FLAT", "LONG"]
    raw_factor_score: float | None = None
    model_prob_positive: float | None = None
    model_confidence: float | None = None
    fused_score: float | None = None
    final_action: ActionType
    reason_codes: tuple[str, ...]
    update_reason: str | None = None
    drift_score: float | None = None
    drift_state: DriftStateType = "NORMAL"
    fallback_active: bool = False
    fallback_reason: str | None = None
    protective_exit_override: bool = False


class TreatmentSummary(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    treatment_id: FusionTreatmentId
    uses_adaptive_weights: bool
    uses_model_gate: bool
    total_decisions: int = Field(ge=0)
    buy_count: int = Field(ge=0)
    hold_count: int = Field(ge=0)
    stay_out_count: int = Field(ge=0)
    sell_count: int = Field(ge=0)
    protective_exits: int = Field(ge=0)
    fallback_count: int = Field(ge=0)
    avg_fused_score: float | None = None
    weight_changes: int = Field(ge=0)


class DriftReplaySummary(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    drift_mode: DriftModeId
    refresh_count: int = Field(ge=0)
    alert_count: int = Field(ge=0)
    cooldown_sessions_total: int = Field(ge=0)
    recovery_count: int = Field(ge=0)
    fallback_sessions: int = Field(ge=0)
    protective_exits: int = Field(ge=0)
    drift_threshold: float
    min_samples: int
    cooldown_sessions: int
    recovery_sessions: int
    verdict_note: str


class AdaptationReplayReport(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: str = SCHEMA_VERSION
    report_id: str
    created_at_utc: str
    partition: PartitionType = PartitionType.SYNTHETIC
    scenario_name: str
    checksum: str
    seed: int
    policy: DriftPolicyConfig
    weight_versions: tuple[WeightVersionRecord, ...]
    treatments: tuple[TreatmentSummary, ...]
    drift_replays: tuple[DriftReplaySummary, ...]
    decision_timeline: tuple[DecisionTimelineRow, ...]
    causal_invariance_verified: bool
    causal_invariance_note: str
    protective_exit_verified: bool
    fallback_triggered_count: int = Field(ge=0)
    failure_flags: tuple[str, ...] = ()
    summary_notes: tuple[str, ...] = ()


def validate_weights(
    weights: dict[str, float],
    *,
    tolerance: float = 1e-9,
) -> dict[str, float]:
    """Enforce exact five factor slots, finite nonnegative values, and sum == 1.0."""
    keys = set(weights.keys())
    expected = set(FACTOR_NAMES)
    if keys != expected:
        raise ValueError(
            f"Weights must contain exactly {FACTOR_NAMES}; got {sorted(keys)}."
        )
    cleaned: dict[str, float] = {}
    total = 0.0
    for name in FACTOR_NAMES:
        val = float(weights[name])
        if not math.isfinite(val):
            raise ValueError(f"Weight for {name!r} must be finite; got {val!r}.")
        if val < 0.0:
            raise ValueError(f"Weight for {name!r} must be nonnegative; got {val!r}.")
        cleaned[name] = val
        total += val
    if abs(total - 1.0) > tolerance:
        raise ValueError(f"Weights must sum to 1.0 within {tolerance}; got {total:.12f}.")
    return cleaned


def _compute_checksum(payload: dict[str, object]) -> str:
    canonical = json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def _factor_score(
    factors: dict[str, float | None],
    weights: dict[str, float],
) -> tuple[float | None, bool, str | None]:
    """Compute weighted five-factor score, or report missing evidence for fallback."""
    score = 0.0
    for name in FACTOR_NAMES:
        val = factors.get(name)
        if val is None or not math.isfinite(val):
            return None, True, f"MISSING_FACTOR:{name}"
        score += weights[name] * float(val)
    return round(score, 6), False, None


def _compute_drift_score(
    current_factors: dict[str, float | None],
    reference_means: dict[str, float],
) -> float | None:
    """Mean absolute deviation across available factor inputs vs reference mean."""
    diffs: list[float] = []
    for name in FACTOR_NAMES:
        val = current_factors.get(name)
        if val is None or not math.isfinite(val):
            continue
        diffs.append(abs(float(val) - reference_means[name]))
    if not diffs:
        return None
    return round(sum(diffs) / len(diffs), 4)


def _reference_means(rows: list[AdaptationSessionInput]) -> dict[str, float]:
    means: dict[str, float] = {}
    for name in FACTOR_NAMES:
        vals = [
            float(r.factors[name])
            for r in rows
            if r.factors.get(name) is not None and math.isfinite(float(r.factors[name]))
        ]
        means[name] = (sum(vals) / len(vals)) if vals else 0.0
    return means


def compute_adaptive_weights(
    matured_rows: list[AdaptationSessionInput],
    *,
    min_samples: int,
    previous_weights: dict[str, float],
    weight_tolerance: float = 1e-9,
) -> tuple[dict[str, float], bool, str | None, str]:
    """Update five-factor weights strictly from matured evidence rows.

    Returns (weights, fallback_active, fallback_reason, evidence_note).
    """
    valid_rows = [
        r
        for r in matured_rows
        if r.matured_return_pct is not None
        and math.isfinite(r.matured_return_pct)
        and all(
            r.factors.get(name) is not None and math.isfinite(float(r.factors[name]))
            for name in FACTOR_NAMES
        )
    ]
    if len(valid_rows) < min_samples:
        return (
            dict(FIXED_WEIGHTS),
            True,
            f"INSUFFICIENT_MATURED_SAMPLES:{len(valid_rows)}<{min_samples}",
            f"Only {len(valid_rows)} matured rows available (< {min_samples}); reverted to fixed equal weights.",
        )

    # Positive correlation-inspired alignment score blended with shrinkage toward 0.2.
    raw_scores: dict[str, float] = {}
    for name in FACTOR_NAMES:
        aligned = sum(float(r.factors[name]) * float(r.matured_return_pct) for r in valid_rows)
        avg_align = aligned / len(valid_rows)
        raw_scores[name] = max(0.05, 0.20 + 6.0 * avg_align)

    denom = sum(raw_scores.values())
    if denom <= 0.0 or not math.isfinite(denom):
        return (
            dict(FIXED_WEIGHTS),
            True,
            "DEGENERATE_EVIDENCE_SUM",
            "Degenerate adaptive score sum; reverted to fixed equal weights.",
        )

    rounded: dict[str, float] = {}
    running = 0.0
    for name in FACTOR_NAMES[:-1]:
        w = round(raw_scores[name] / denom, 6)
        rounded[name] = w
        running += w
    rounded[FACTOR_NAMES[-1]] = round(1.0 - running, 6)
    validated = validate_weights(rounded, tolerance=weight_tolerance)

    deltas = ", ".join(
        f"{name}:{previous_weights[name]:.3f}->{validated[name]:.3f}"
        for name in FACTOR_NAMES
        if abs(validated[name] - previous_weights[name]) >= 0.005
    )
    note = (
        f"Updated from {len(valid_rows)} matured rows ({deltas or 'minor rebalance'})."
    )
    return validated, False, None, note


def _decide_action(
    *,
    session: AdaptationSessionInput,
    raw_score: float | None,
    raw_missing: bool,
    raw_missing_reason: str | None,
    uses_model_gate: bool,
    policy: DriftPolicyConfig,
    drift_fallback_active: bool,
    drift_fallback_reason: str | None,
) -> tuple[ActionType, float | None, str, tuple[str, ...], bool, str | None, bool]:
    """Apply E1/E2/E3 decision rules with deterministic fallback and unconditional exits."""
    reasons: list[str] = []
    fallback_active = drift_fallback_active
    fallback_reason = drift_fallback_reason

    if uses_model_gate:
        fusion_rule = (
            f"0.7*factor_score + 0.3*(2*prob_pos-1); gate prob>={policy.model_cutoff_prob:.2f} "
            f"& conf>={policy.confidence_gate:.2f}"
        )
    else:
        fusion_rule = f"factor_score >= {policy.buy_threshold:.2f} (no model gate)"

    # 1. Unconditional protective exit ALWAYS outranks missing features, drift, or model gates.
    if session.prior_position == "LONG" and session.protective_exit_triggered:
        reasons.append(session.protective_exit_reason or "PROTECTIVE_EXIT_TRIGGERED")
        if raw_missing and raw_missing_reason:
            reasons.append(raw_missing_reason)
            fallback_active = True
            fallback_reason = raw_missing_reason
        if drift_fallback_active:
            reasons.append("DRIFT_FALLBACK_ACTIVE")
        return ("SELL", None, fusion_rule, tuple(reasons), fallback_active, fallback_reason, True)

    # 2. Missing evidence -> deterministic fallback.
    if raw_missing or raw_score is None:
        fallback_active = True
        fallback_reason = raw_missing_reason or "MISSING_FACTOR_EVIDENCE"
        reasons.append(fallback_reason)
        if session.prior_position == "LONG":
            reasons.append("HOLD_ON_MISSING_FEATURES")
            return ("HOLD", None, fusion_rule, tuple(reasons), True, fallback_reason, False)
        reasons.append("STAY_OUT_MISSING_FEATURES")
        return ("STAY_OUT", None, fusion_rule, tuple(reasons), True, fallback_reason, False)

    # 3. Eligibility check.
    if not session.eligible:
        reasons.append("INELIGIBLE")
        if session.prior_position == "LONG":
            reasons.append("EXIT_INELIGIBLE")
            return ("SELL", raw_score, fusion_rule, tuple(reasons), fallback_active, fallback_reason, False)
        return ("STAY_OUT", raw_score, fusion_rule, tuple(reasons), fallback_active, fallback_reason, False)

    # 4. Compute fused score & model gate checks.
    fused_score = raw_score
    gate_passed = True
    if uses_model_gate:
        prob = session.model_prob_positive
        conf = session.model_confidence
        if prob is None or conf is None or not math.isfinite(prob) or not math.isfinite(conf):
            fallback_active = True
            fallback_reason = "MISSING_MODEL_OUTPUT_FALLBACK_TO_FACTOR_SCORE"
            reasons.append(fallback_reason)
            fused_score = raw_score
        else:
            fused_score = round(0.7 * raw_score + 0.3 * (2.0 * prob - 1.0), 6)
            if prob < policy.model_cutoff_prob:
                gate_passed = False
                reasons.append(f"MODEL_PROB_BELOW_CUTOFF:{prob:.2f}<{policy.model_cutoff_prob:.2f}")
            if conf < policy.confidence_gate:
                gate_passed = False
                reasons.append(f"MODEL_CONF_BELOW_GATE:{conf:.2f}<{policy.confidence_gate:.2f}")

    if drift_fallback_active:
        reasons.append("DRIFT_FALLBACK_FIXED_WEIGHTS")

    # 5. Position-aware decision.
    if session.prior_position == "LONG":
        if fused_score <= 0.0:
            reasons.append("SCORE_NONPOSITIVE_EXIT")
            return ("SELL", fused_score, fusion_rule, tuple(reasons), fallback_active, fallback_reason, False)
        reasons.append("HOLD_POSITION")
        return ("HOLD", fused_score, fusion_rule, tuple(reasons), fallback_active, fallback_reason, False)

    if drift_fallback_active:
        # During active drift fallback, do not open new risk from adaptive/ML path.
        reasons.append("STAY_OUT_DRIFT_FALLBACK")
        return ("STAY_OUT", fused_score, fusion_rule, tuple(reasons), True, fallback_reason, False)

    if fused_score >= policy.buy_threshold and gate_passed:
        reasons.append("SIGNAL_APPROVED_BUY")
        return ("BUY", fused_score, fusion_rule, tuple(reasons), fallback_active, fallback_reason, False)

    if not gate_passed:
        reasons.append("MODEL_GATE_BLOCKED_ENTRY")
    else:
        reasons.append(f"SCORE_BELOW_THRESHOLD:{fused_score:.2f}<{policy.buy_threshold:.2f}")
    return ("STAY_OUT", fused_score, fusion_rule, tuple(reasons), fallback_active, fallback_reason, False)


def _run_drift_mode(
    sessions: list[AdaptationSessionInput],
    *,
    drift_mode: DriftModeId,
    policy: DriftPolicyConfig,
    treatment_id: FusionTreatmentId,
    uses_adaptive_weights: bool,
    uses_model_gate: bool,
) -> tuple[list[WeightVersionRecord], list[DecisionTimelineRow], DriftReplaySummary]:
    """Replay one treatment under a specific drift/refresh control mode."""
    current_weights = dict(FIXED_WEIGHTS)
    weight_version_idx = 0
    model_version_idx = 0
    first_date = sessions[0].session_date if sessions else date(2024, 1, 1)

    weight_versions: list[WeightVersionRecord] = [
        WeightVersionRecord(
            weight_version_id=f"w-v{weight_version_idx:02d}",
            effective_date=first_date,
            matured_cutoff_date=first_date,
            matured_sample_count=0,
            weights=dict(FIXED_WEIGHTS),
            previous_weights=dict(FIXED_WEIGHTS),
            update_reason="INITIAL_FIXED_BASELINE",
            fallback_active=False,
            fallback_reason=None,
            evidence_note="Starting equal weights (0.20 each) prior to matured evidence.",
        )
    ]

    reference_rows = sessions[: min(len(sessions), max(5, policy.min_samples // 2))]
    ref_means = _reference_means(reference_rows)

    cooldown_remaining = 0
    calm_streak = 0
    in_fallback = False
    fallback_reason: str | None = None
    refresh_count = 0
    alert_count = 0
    cooldown_sessions_total = 0
    recovery_count = 0
    fallback_sessions = 0
    protective_exits = 0

    timeline: list[DecisionTimelineRow] = []

    for idx, sess in enumerate(sessions):
        # Strictly causal: only matured rows whose matured_date <= sess.session_date!
        matured_available = [
            r
            for r in sessions[: idx + 1]
            if r.matured_return_pct is not None
            and r.matured_date is not None
            and r.matured_date <= sess.session_date
        ]

        drift_score = _compute_drift_score(sess.factors, ref_means)
        drift_state: DriftStateType = "NORMAL"
        update_reason: str | None = None

        # Drift / cooldown / recovery state machine (only active in SCHEDULED_PLUS_DRIFT)
        if drift_mode == "SCHEDULED_PLUS_DRIFT":
            if cooldown_remaining > 0:
                cooldown_remaining -= 1
                cooldown_sessions_total += 1
                drift_state = "COOLDOWN"
                in_fallback = True
                fallback_reason = "DRIFT_COOLDOWN_ACTIVE"
            elif in_fallback:
                if drift_score is not None and drift_score < policy.drift_threshold * 0.7:
                    calm_streak += 1
                    if calm_streak >= policy.recovery_sessions:
                        in_fallback = False
                        fallback_reason = None
                        calm_streak = 0
                        recovery_count += 1
                        drift_state = "RECOVERED"
                        update_reason = "DRIFT_RECOVERED_RESUMED_ADAPTIVE"
                    else:
                        drift_state = "COOLDOWN"
                        cooldown_sessions_total += 1
                else:
                    calm_streak = 0
                    drift_state = "ALERT"
                    alert_count += 1
                    cooldown_remaining = max(0, policy.cooldown_sessions - 1)
                    fallback_reason = f"DRIFT_PERSISTED:{drift_score}"
            elif drift_score is not None and drift_score >= policy.drift_threshold:
                alert_count += 1
                in_fallback = True
                fallback_reason = f"DRIFT_ALERT:{drift_score:.3f}>={policy.drift_threshold:.2f}"
                cooldown_remaining = max(0, policy.cooldown_sessions - 1)
                calm_streak = 0
                drift_state = "ALERT"
                update_reason = fallback_reason
                model_version_idx += 1

        # Scheduled or rolling refresh check (never touches future rows)
        should_refresh = False
        refresh_trigger = ""
        if uses_adaptive_weights and not in_fallback:
            if drift_mode == "ROLLING_BASELINE" and idx > 0 and idx % 4 == 0:
                should_refresh = True
                refresh_trigger = "ROLLING_REFRESH"
            elif (
                drift_mode in ("SCHEDULED_ONLY", "SCHEDULED_PLUS_DRIFT")
                and idx > 0
                and idx % policy.scheduled_interval_sessions == 0
            ):
                should_refresh = True
                refresh_trigger = "SCHEDULED_REFRESH"

        if should_refresh:
            new_w, w_fb, w_fb_reason, ev_note = compute_adaptive_weights(
                matured_available,
                min_samples=policy.min_samples,
                previous_weights=current_weights,
                weight_tolerance=policy.weight_tolerance,
            )
            prev_w = dict(current_weights)
            current_weights = new_w
            weight_version_idx += 1
            model_version_idx += 1
            refresh_count += 1
            update_reason = refresh_trigger if not w_fb else f"{refresh_trigger}_FALLBACK"
            weight_versions.append(
                WeightVersionRecord(
                    weight_version_id=f"w-v{weight_version_idx:02d}",
                    effective_date=sess.session_date,
                    matured_cutoff_date=sess.session_date,
                    matured_sample_count=len(matured_available),
                    weights=dict(new_w),
                    previous_weights=prev_w,
                    update_reason=update_reason,
                    fallback_active=w_fb,
                    fallback_reason=w_fb_reason,
                    evidence_note=ev_note,
                )
            )
            if w_fb:
                in_fallback = True
                fallback_reason = w_fb_reason

        active_weights = FIXED_WEIGHTS if (not uses_adaptive_weights or in_fallback) else current_weights
        raw_score, raw_missing, raw_missing_reason = _factor_score(sess.factors, active_weights)

        action, fused_score, fusion_rule, reasons, fb_active, fb_reason, prot_exit = _decide_action(
            session=sess,
            raw_score=raw_score,
            raw_missing=raw_missing,
            raw_missing_reason=raw_missing_reason,
            uses_model_gate=uses_model_gate,
            policy=policy,
            drift_fallback_active=in_fallback,
            drift_fallback_reason=fallback_reason,
        )
        if fb_active:
            fallback_sessions += 1
        if prot_exit:
            protective_exits += 1

        timeline.append(
            DecisionTimelineRow(
                decision_id=f"{treatment_id}-{drift_mode}-s{sess.session_idx:02d}",
                session_date=sess.session_date,
                symbol=sess.symbol,
                treatment_id=treatment_id,
                drift_mode=drift_mode,
                weight_version_id=f"w-v{weight_version_idx:02d}",
                model_version_id=f"m-v{model_version_idx:02d}",
                model_cutoff_prob=policy.model_cutoff_prob,
                confidence_gate=policy.confidence_gate,
                fusion_rule=fusion_rule,
                eligible=sess.eligible,
                prior_position=sess.prior_position,
                raw_factor_score=raw_score,
                model_prob_positive=sess.model_prob_positive,
                model_confidence=sess.model_confidence,
                fused_score=fused_score,
                final_action=action,
                reason_codes=reasons,
                update_reason=update_reason,
                drift_score=drift_score,
                drift_state=drift_state,
                fallback_active=fb_active,
                fallback_reason=fb_reason,
                protective_exit_override=prot_exit,
            )
        )

    if drift_mode == "ROLLING_BASELINE":
        verdict = f"Rolling control refreshed {refresh_count}x without drift gating ({fallback_sessions} fallback sessions)."
    elif drift_mode == "SCHEDULED_ONLY":
        verdict = f"Scheduled-only control refreshed {refresh_count}x ignoring drift spikes ({fallback_sessions} fallback sessions)."
    else:
        verdict = (
            f"Scheduled+Drift logged {alert_count} alert(s), {cooldown_sessions_total} cooldown session(s), "
            f"{recovery_count} recovery event(s), and {protective_exits} unconditional protective exit(s)."
        )

    summary = DriftReplaySummary(
        drift_mode=drift_mode,
        refresh_count=refresh_count,
        alert_count=alert_count,
        cooldown_sessions_total=cooldown_sessions_total,
        recovery_count=recovery_count,
        fallback_sessions=fallback_sessions,
        protective_exits=protective_exits,
        drift_threshold=policy.drift_threshold,
        min_samples=policy.min_samples,
        cooldown_sessions=policy.cooldown_sessions,
        recovery_sessions=policy.recovery_sessions,
        verdict_note=verdict,
    )
    return weight_versions, timeline, summary


def replay_adaptation(
    sessions: list[AdaptationSessionInput],
    *,
    policy: DriftPolicyConfig | None = None,
    report_id: str = "fx-str-016-adaptation",
    scenario_name: str = "Adaptation & Drift Replay",
    seed: int = 42,
    failure_flags: tuple[str, ...] = (),
) -> AdaptationReplayReport:
    """Run all 4 E1/E2/E3 treatments and 3 drift controls, verifying causal invariance."""
    pol = policy or DriftPolicyConfig()
    treatments_spec: tuple[tuple[FusionTreatmentId, bool, bool], ...] = (
        ("E1_FIXED_NO_GATE", False, False),
        ("E2_ADAPTIVE_NO_GATE", True, False),
        ("E3_FIXED_WITH_GATE", False, True),
        ("E3_ADAPTIVE_WITH_GATE", True, True),
    )

    treatment_summaries: list[TreatmentSummary] = []
    primary_timeline: list[DecisionTimelineRow] = []
    primary_weights: list[WeightVersionRecord] = []

    for treatment_id, use_adapt, use_gate in treatments_spec:
        w_versions, rows, _ = _run_drift_mode(
            sessions,
            drift_mode="SCHEDULED_PLUS_DRIFT",
            policy=pol,
            treatment_id=treatment_id,
            uses_adaptive_weights=use_adapt,
            uses_model_gate=use_gate,
        )
        if treatment_id == "E2_ADAPTIVE_NO_GATE":
            # Keep the scheduled-only trace for clean 5-weight-change E2 inspection
            e2_w, _, _ = _run_drift_mode(
                sessions,
                drift_mode="SCHEDULED_ONLY",
                policy=pol,
                treatment_id=treatment_id,
                uses_adaptive_weights=True,
                uses_model_gate=False,
            )
            primary_weights = e2_w
        if treatment_id == "E3_ADAPTIVE_WITH_GATE":
            primary_timeline = rows

        scored = [r.fused_score for r in rows if r.fused_score is not None]
        treatment_summaries.append(
            TreatmentSummary(
                treatment_id=treatment_id,
                uses_adaptive_weights=use_adapt,
                uses_model_gate=use_gate,
                total_decisions=len(rows),
                buy_count=sum(1 for r in rows if r.final_action == "BUY"),
                hold_count=sum(1 for r in rows if r.final_action == "HOLD"),
                stay_out_count=sum(1 for r in rows if r.final_action == "STAY_OUT"),
                sell_count=sum(1 for r in rows if r.final_action == "SELL"),
                protective_exits=sum(1 for r in rows if r.protective_exit_override),
                fallback_count=sum(1 for r in rows if r.fallback_active),
                avg_fused_score=round(sum(scored) / len(scored), 4) if scored else None,
                weight_changes=max(0, len(w_versions) - 1),
            )
        )

    # Compare all three drift controls under E3_ADAPTIVE_WITH_GATE.
    drift_summaries: list[DriftReplaySummary] = []
    for dmode in ("ROLLING_BASELINE", "SCHEDULED_ONLY", "SCHEDULED_PLUS_DRIFT"):
        _, _, dsum = _run_drift_mode(
            sessions,
            drift_mode=dmode,
            policy=pol,
            treatment_id="E3_ADAPTIVE_WITH_GATE",
            uses_adaptive_weights=True,
            uses_model_gate=True,
        )
        drift_summaries.append(dsum)

    # Prove causal invariance: mutating future_return_pct MUST leave every decision identical.
    mutated_sessions = [
        s.model_copy(update={"future_return_pct": (s.future_return_pct or 0.0) * -5.0 + 0.99})
        for s in sessions
    ]
    _, mutated_rows, _ = _run_drift_mode(
        mutated_sessions,
        drift_mode="SCHEDULED_PLUS_DRIFT",
        policy=pol,
        treatment_id="E3_ADAPTIVE_WITH_GATE",
        uses_adaptive_weights=True,
        uses_model_gate=True,
    )
    causal_ok = [
        (r.decision_id, r.final_action, r.weight_version_id, r.fused_score)
        for r in primary_timeline
    ] == [
        (r.decision_id, r.final_action, r.weight_version_id, r.fused_score)
        for r in mutated_rows
    ]
    causal_note = (
        "Mutating all future_return_pct values left every historical decision, weight version, and fused score identical."
        if causal_ok
        else "CAUSAL VIOLATION: mutating future returns changed historical decisions."
    )

    protective_ok = all(
        r.final_action == "SELL" and r.protective_exit_override
        for r in primary_timeline
        if any(
            s.session_date == r.session_date
            and s.prior_position == "LONG"
            and s.protective_exit_triggered
            for s in sessions
        )
    )
    fallback_count = sum(1 for r in primary_timeline if r.fallback_active)

    payload_for_hash = {
        "report_id": report_id,
        "seed": seed,
        "policy": pol.model_dump(mode="json"),
        "weight_versions": [w.model_dump(mode="json") for w in primary_weights],
        "treatments": [t.model_dump(mode="json") for t in treatment_summaries],
        "drift_replays": [d.model_dump(mode="json") for d in drift_summaries],
        "causal_invariance_verified": causal_ok,
        "protective_exit_verified": protective_ok,
    }
    return AdaptationReplayReport(
        report_id=report_id,
        created_at_utc=datetime.now(timezone.utc).isoformat(),
        partition=PartitionType.SYNTHETIC,
        scenario_name=scenario_name,
        checksum=_compute_checksum(payload_for_hash),
        seed=seed,
        policy=pol,
        weight_versions=tuple(primary_weights),
        treatments=tuple(treatment_summaries),
        drift_replays=tuple(drift_summaries),
        decision_timeline=tuple(primary_timeline),
        causal_invariance_verified=causal_ok,
        causal_invariance_note=causal_note,
        protective_exit_verified=protective_ok,
        fallback_triggered_count=fallback_count,
        failure_flags=failure_flags,
        summary_notes=(
            f"Traced {max(0, len(primary_weights) - 1)} E2 adaptive weight change(s) from strictly matured evidence.",
            f"Compared all 4 E1/E2/E3 toggle combinations and 3 drift controls ({len(primary_timeline)} timeline rows).",
            "Weights validated as finite, nonnegative, and summing to 1.0 within 1e-9.",
        ),
    )


def _generate_synthetic_sessions(
    *,
    n_sessions: int = 36,
    inject_shift: bool = True,
    sparse_matured: bool = False,
    missing_model_during_shift: bool = False,
) -> list[AdaptationSessionInput]:
    base_date = date(2024, 1, 2)
    sessions: list[AdaptationSessionInput] = []
    for i in range(n_sessions):
        d = base_date + timedelta(days=i)
        # Simulated regime shift between sessions 18..22
        is_shift = inject_shift and (18 <= i <= 21)
        if is_shift:
            factors: dict[str, float | None] = {
                "direction": -0.90,
                "strength": -0.80,
                "participation": -0.75,
                "relative_performance": -0.60,
                "conditions": -0.85,
            }
            prob = None if missing_model_during_shift else 0.32
            conf = None if missing_model_during_shift else 0.45
        else:
            wave = 0.15 * math.sin(i * 0.4)
            factors = {
                "direction": round(min(1.0, max(-1.0, 0.72 + wave)), 3),
                "strength": round(min(1.0, max(-1.0, 0.64 - 0.1 * math.cos(i * 0.3))), 3),
                "participation": round(min(1.0, max(-1.0, 0.55 + 0.2 * math.sin(i * 0.5))), 3),
                "relative_performance": round(min(1.0, max(-1.0, 0.60 + 0.12 * math.cos(i * 0.4))), 3),
                "conditions": round(min(1.0, max(-1.0, 0.68 - 0.08 * wave)), 3),
            }
            prob = round(min(0.95, max(0.05, 0.64 + 0.10 * math.sin(i * 0.35))), 3)
            conf = round(min(0.95, max(0.30, 0.72 + 0.10 * math.cos(i * 0.25))), 3)

        # Protective exit triggered during shift while holding LONG (even if a feature is missing!)
        prot_exit = i == 20
        if i == 20 and missing_model_during_shift:
            factors["participation"] = None

        prior_pos: Literal["FLAT", "LONG"] = "LONG" if i in (10, 11, 20, 29) else "FLAT"
        matured_ret: float | None = None
        matured_dt: date | None = None
        if not sparse_matured or i < 5:
            matured_ret = round(0.012 * (1.0 + 0.4 * math.sin(i * 0.5)), 4)
            if is_shift:
                matured_ret = -0.025
            matured_dt = d  # already matured by session d

        sessions.append(
            AdaptationSessionInput(
                session_idx=i,
                session_date=d,
                symbol="INFY",
                factors=factors,
                matured_return_pct=matured_ret,
                matured_date=matured_dt,
                future_return_pct=round(0.008 * math.cos(i * 0.4), 4),
                model_prob_positive=prob,
                model_expected_return_pct=round((prob - 0.5) * 0.05, 4) if prob is not None else None,
                model_confidence=conf,
                eligible=True,
                prior_position=prior_pos,
                protective_exit_triggered=prot_exit,
                protective_exit_reason="STOP_LOSS_BREACHED" if prot_exit else None,
            )
        )
    return sessions


def build_adaptation_success_fixture() -> AdaptationReplayReport:
    """Deterministic STR-016 success fixture: 5 E2 weight updates, shift, cooldown & recovery."""
    sessions = _generate_synthetic_sessions(n_sessions=36, inject_shift=True, sparse_matured=False)
    policy = DriftPolicyConfig(
        drift_threshold=0.35,
        min_samples=5,
        cooldown_sessions=4,
        recovery_sessions=3,
        scheduled_interval_sessions=6,
    )
    return replay_adaptation(
        sessions,
        policy=policy,
        report_id="fx-str-016-adaptation",
        scenario_name="Success · 5 E2 Weight Changes, E3 Hybrid Gate & Drift Recovery",
        seed=42,
    )


def build_adaptation_failure_fixture() -> AdaptationReplayReport:
    """Deterministic STR-016 failure/fallback fixture: sparse evidence + missing model during shift."""
    sessions = _generate_synthetic_sessions(
        n_sessions=28,
        inject_shift=True,
        sparse_matured=True,
        missing_model_during_shift=True,
    )
    policy = DriftPolicyConfig(
        drift_threshold=0.30,
        min_samples=12,
        cooldown_sessions=5,
        recovery_sessions=3,
        scheduled_interval_sessions=6,
    )
    return replay_adaptation(
        sessions,
        policy=policy,
        report_id="fx-str-016-sparse-drift-fallback",
        scenario_name="Failure · Sparse Evidence & Missing Model Fallback (Protective Exit Active)",
        seed=42,
        failure_flags=("SPARSE_MATURED_EVIDENCE_FALLBACK", "MISSING_MODEL_OUTPUT_DURING_SHIFT"),
    )


def save_adaptation_report(
    report: AdaptationReplayReport,
    out_dir: Path = DEFAULT_ADAPTATION_DIR,
) -> Path:
    """Atomically persist an AdaptationReplayReport JSON artifact."""
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / f"{report.report_id}.json"
    fd, tmp_name = tempfile.mkstemp(dir=out_dir, prefix=f".{report.report_id}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(report.model_dump(mode="json"), fh, indent=2, sort_keys=True)
        os.replace(tmp_name, target)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise
    return target
