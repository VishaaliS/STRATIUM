"""Counterfactual decision replay and additive model attribution in declared units (STR-024)."""

from __future__ import annotations

import hashlib
import json
import math
from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from stratium import SCHEMA_VERSION
from stratium.core.errors import InvalidConfigError

DEFAULT_COUNTERFACTUAL_DIR = Path("data/counterfactual")

CounterfactualMode = Literal["success", "failure"]
PolicyMode = Literal["ALL_OR_NOTHING", "PARTIAL_CAP"]
OutputSpace = Literal["log_odds", "expected_return_pct"]


class ImmutableReceiptSummary(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    decision_id: str
    symbol: str
    session_date: date
    sector: str
    current_sector_exposure_pct: float
    proposed_addition_pct: float
    projected_sector_exposure_pct: float
    sector_cap_pct: float
    headroom_pct: float
    requested_qty: int = Field(ge=0)
    price_inr: float = Field(gt=0.0)
    composite_score: float
    buy_threshold: float
    raw_signal: Literal["BUY", "STAY_OUT"]
    final_action: Literal["BUY", "STAY_OUT"]
    fill_qty: int = Field(ge=0)
    reason_id: str
    receipt_checksum: str
    ledger_mutated: bool = False


class CounterfactualRiskGate(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    rule_id: str
    label: str
    observed: str
    limit: str
    passed: bool
    binding: bool
    detail: str


class CounterfactualRerunResult(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    changed_parameter: str
    original_value: str
    hypothetical_value: str
    policy_mode: PolicyMode
    other_veto_active: bool
    hypothetical_action: Literal["BUY", "PARTIAL_BUY", "STAY_OUT", "INFEASIBLE"]
    approved_qty: int = Field(ge=0)
    requested_qty: int = Field(ge=0)
    estimated_notional_inr: float = Field(ge=0.0)
    outcome_label: str
    explanation: str
    feasible: bool
    binding_rule_id: str | None = None
    risk_checks: tuple[CounterfactualRiskGate, ...] = ()
    original_ledger_untouched: bool = True


class FeatureAttribution(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    feature_id: str
    label: str
    feature_value: str
    contribution: float
    direction: Literal["positive", "negative", "neutral"]
    unit: str


class ModelAttributionExplanation(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    model_id: str
    forecast_horizon_sessions: int = Field(ge=1)
    attribution_available: bool
    unavailable_reason: str | None = None
    output_space: OutputSpace
    output_unit: str
    baseline_value: float | None = None
    attribution_sum: float | None = None
    model_output_value: float | None = None
    implied_probability: float | None = None
    additive_reconciled: bool
    reconciliation_diff: float | None = None
    space_integrity_note: str
    separate_from_risk_veto_note: str
    attributions: tuple[FeatureAttribution, ...] = ()


class ChallengeDecisionReport(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: str = SCHEMA_VERSION
    report_id: str
    mode: CounterfactualMode
    is_synthetic: bool = True
    title: str
    original_receipt: ImmutableReceiptSummary
    counterfactual: CounterfactualRerunResult
    infeasible_alternative_note: str
    attribution: ModelAttributionExplanation
    original_receipt_immutable: bool = True
    model_output_separate_from_risk_veto: bool = True
    warnings: tuple[str, ...] = ()


def _checksum_receipt(payload: dict[str, object]) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _build_original_receipt() -> ImmutableReceiptSummary:
    base = {
        "decision_id": "mr-2022-12-05-TCS",
        "symbol": "TCS",
        "session_date": "2022-12-05",
        "sector": "IT",
        "current_sector_exposure_pct": 26.0,
        "proposed_addition_pct": 8.0,
        "projected_sector_exposure_pct": 34.0,
        "sector_cap_pct": 30.0,
        "headroom_pct": 4.0,
        "requested_qty": 12,
        "price_inr": 3370.0,
        "composite_score": 0.72,
        "buy_threshold": 0.60,
        "raw_signal": "BUY",
        "final_action": "STAY_OUT",
        "fill_qty": 0,
        "reason_id": "RISK_SECTOR_CAP_30PCT",
    }
    return ImmutableReceiptSummary(
        decision_id=str(base["decision_id"]),
        symbol=str(base["symbol"]),
        session_date=date(2022, 12, 5),
        sector=str(base["sector"]),
        current_sector_exposure_pct=26.0,
        proposed_addition_pct=8.0,
        projected_sector_exposure_pct=34.0,
        sector_cap_pct=30.0,
        headroom_pct=4.0,
        requested_qty=12,
        price_inr=3370.0,
        composite_score=0.72,
        buy_threshold=0.60,
        raw_signal="BUY",
        final_action="STAY_OUT",
        fill_qty=0,
        reason_id="RISK_SECTOR_CAP_30PCT",
        receipt_checksum=_checksum_receipt(base),
        ledger_mutated=False,
    )


def _sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


def _build_model_attribution(available: bool = True) -> ModelAttributionExplanation:
    if not available:
        return ModelAttributionExplanation(
            model_id="v3-logistic-h5d-fallback",
            forecast_horizon_sessions=5,
            attribution_available=False,
            unavailable_reason=(
                "SHAP / linear attribution unavailable because the model fell back to "
                "rule-only mode (missing calibrated covariance / feature matrix)."
            ),
            output_space="log_odds",
            output_unit="log-odds",
            baseline_value=None,
            attribution_sum=None,
            model_output_value=None,
            implied_probability=None,
            additive_reconciled=True,
            reconciliation_diff=None,
            space_integrity_note=(
                "No attribution values are fabricated when the explainer is unavailable. "
                "Log-odds and probabilities are never summed."
            ),
            separate_from_risk_veto_note=(
                "Even without model attribution, the IT sector cap veto (34.0% > 30.0%) "
                "remains an independent risk gate."
            ),
            attributions=(),
        )

    baseline = 0.08
    items = (
        FeatureAttribution(
            feature_id="F1",
            label="Direction (SMA50 vs SMA200)",
            feature_value="+1.00",
            contribution=0.28,
            direction="positive",
            unit="log-odds",
        ),
        FeatureAttribution(
            feature_id="F2",
            label="Strength (20d persistence)",
            feature_value="+0.80",
            contribution=0.22,
            direction="positive",
            unit="log-odds",
        ),
        FeatureAttribution(
            feature_id="F3",
            label="Participation (volume confirm)",
            feature_value="+0.80",
            contribution=0.14,
            direction="positive",
            unit="log-odds",
        ),
        FeatureAttribution(
            feature_id="F4",
            label="Relative perf (vs NIFTY)",
            feature_value="+0.60",
            contribution=0.10,
            direction="positive",
            unit="log-odds",
        ),
        FeatureAttribution(
            feature_id="F5",
            label="Conditions (index regime)",
            feature_value="+0.40",
            contribution=-0.06,
            direction="negative",
            unit="log-odds",
        ),
    )
    attr_sum = round(sum(i.contribution for i in items), 6)
    output_val = round(baseline + attr_sum, 6)
    diff = round(abs((baseline + attr_sum) - output_val), 8)
    prob = round(_sigmoid(output_val), 4)
    return ModelAttributionExplanation(
        model_id="v3-logistic-h5d",
        forecast_horizon_sessions=5,
        attribution_available=True,
        unavailable_reason=None,
        output_space="log_odds",
        output_unit="log-odds",
        baseline_value=baseline,
        attribution_sum=attr_sum,
        model_output_value=output_val,
        implied_probability=prob,
        additive_reconciled=diff < 1e-4,
        reconciliation_diff=diff,
        space_integrity_note=(
            f"Additive check in log-odds space: {baseline:+.2f} + ({attr_sum:+.2f}) = "
            f"{output_val:+.2f} log-odds → sigmoid = {prob * 100:.2f}% probability. "
            "Log-odds are never added to probabilities."
        ),
        separate_from_risk_veto_note=(
            "Model attribution explains only the forecast score (+0.76 log-odds). "
            "The STAY_OUT decision came from the separate IT sector exposure gate (34.0% > 30.0%)."
        ),
        attributions=items,
    )


def evaluate_counterfactual_rerun(
    original: ImmutableReceiptSummary,
    *,
    sector_cap_pct: float = 30.0,
    policy_mode: PolicyMode = "ALL_OR_NOTHING",
    buy_threshold: float = 0.60,
    other_veto_active: bool = False,
) -> CounterfactualRerunResult:
    """Rerun a single policy threshold against immutable receipt without bypassing other gates."""
    if not (10.0 <= sector_cap_pct <= 50.0):
        raise InvalidConfigError("sector_cap_pct must be between 10.0 and 50.0.")
    if not (0.0 <= buy_threshold <= 1.0):
        raise InvalidConfigError("buy_threshold must be between 0.0 and 1.0.")
    if policy_mode not in ("ALL_OR_NOTHING", "PARTIAL_CAP"):
        raise InvalidConfigError(f"Unsupported policy_mode: {policy_mode!r}")

    signal_passes = original.composite_score >= buy_threshold
    headroom_pct = max(0.0, sector_cap_pct - original.current_sector_exposure_pct)
    projected_pct = original.projected_sector_exposure_pct
    sector_passes = projected_pct <= sector_cap_pct + 1e-9

    # Independent risk gates: relaxing sector cap must NOT bypass cash / liquidity / halt gates.
    cash_gate_passed = not other_veto_active
    cash_gate = CounterfactualRiskGate(
        rule_id="R-CASH-SETTLED",
        label="Settled cash / liquidity gate",
        observed="₹40,480 needed" if not other_veto_active else "₹40,480 needed (₹0 settled)",
        limit="₹1,88,689 available" if not other_veto_active else "₹25,000 settled cap",
        passed=cash_gate_passed,
        binding=not cash_gate_passed,
        detail=(
            "Sufficient settled cash available."
            if cash_gate_passed
            else "Separate settled-cash veto remains active even if sector cap is relaxed."
        ),
    )
    signal_gate = CounterfactualRiskGate(
        rule_id="R-SIGNAL-THRESHOLD",
        label="Composite score threshold",
        observed=f"{original.composite_score:+.2f}",
        limit=f"≥ +{buy_threshold:.2f}",
        passed=signal_passes,
        binding=not signal_passes,
        detail=(
            "Composite score passes BUY threshold."
            if signal_passes
            else "Score below counterfactual BUY threshold; no entry allowed."
        ),
    )
    sector_gate = CounterfactualRiskGate(
        rule_id="R-SECTOR-CAP",
        label="Sector exposure cap (IT)",
        observed=f"{projected_pct:.1f}% ({original.current_sector_exposure_pct:.1f}% + {original.proposed_addition_pct:.1f}%)",
        limit=f"{sector_cap_pct:.1f}% (headroom {headroom_pct:.1f} pp)",
        passed=sector_passes,
        binding=not sector_passes,
        detail=(
            "Projected IT exposure fits inside counterfactual cap."
            if sector_passes
            else f"Projected exposure exceeds {sector_cap_pct:.1f}% cap by {projected_pct - sector_cap_pct:.1f} pp."
        ),
    )

    risk_checks = (signal_gate, sector_gate, cash_gate)
    changed_param = (
        f"sector_cap_pct ({policy_mode})"
        if abs(sector_cap_pct - original.sector_cap_pct) > 1e-6 or policy_mode != "ALL_OR_NOTHING"
        else "buy_threshold"
    )
    orig_val = (
        f"{original.sector_cap_pct:.1f}% (ALL_OR_NOTHING)"
        if changed_param.startswith("sector_cap_pct")
        else f"{original.buy_threshold:.2f}"
    )
    hyp_val = (
        f"{sector_cap_pct:.1f}% ({policy_mode})"
        if changed_param.startswith("sector_cap_pct")
        else f"{buy_threshold:.2f}"
    )

    if not signal_passes:
        return CounterfactualRerunResult(
            changed_parameter=changed_param,
            original_value=orig_val,
            hypothetical_value=hyp_val,
            policy_mode=policy_mode,
            other_veto_active=other_veto_active,
            hypothetical_action="STAY_OUT",
            approved_qty=0,
            requested_qty=original.requested_qty,
            estimated_notional_inr=0.0,
            outcome_label="STAY_OUT (Signal gate)",
            explanation=(
                f"Raising buy threshold to {buy_threshold:.2f} blocks score "
                f"{original.composite_score:.2f} before risk sizing."
            ),
            feasible=True,
            binding_rule_id="R-SIGNAL-THRESHOLD",
            risk_checks=risk_checks,
            original_ledger_untouched=True,
        )

    if not cash_gate_passed:
        return CounterfactualRerunResult(
            changed_parameter=changed_param,
            original_value=orig_val,
            hypothetical_value=hyp_val,
            policy_mode=policy_mode,
            other_veto_active=other_veto_active,
            hypothetical_action="STAY_OUT",
            approved_qty=0,
            requested_qty=original.requested_qty,
            estimated_notional_inr=0.0,
            outcome_label="BLOCKED_BY_OTHER_VETO",
            explanation=(
                f"Even with sector cap {sector_cap_pct:.1f}%, the separate settled-cash "
                "veto (R-CASH-SETTLED) still blocks execution. Relaxing one limit cannot bypass others."
            ),
            feasible=True,
            binding_rule_id="R-CASH-SETTLED",
            risk_checks=risk_checks,
            original_ledger_untouched=True,
        )

    if sector_passes:
        return CounterfactualRerunResult(
            changed_parameter=changed_param,
            original_value=orig_val,
            hypothetical_value=hyp_val,
            policy_mode=policy_mode,
            other_veto_active=other_veto_active,
            hypothetical_action="BUY",
            approved_qty=original.requested_qty,
            requested_qty=original.requested_qty,
            estimated_notional_inr=round(original.requested_qty * original.price_inr, 2),
            outcome_label="HYPOTHETICAL_FULL_BUY",
            explanation=(
                f"At {sector_cap_pct:.1f}% sector cap, projected IT exposure "
                f"{projected_pct:.1f}% passes all gates for {original.requested_qty} shares. "
                "Original receipt remains STAY_OUT and immutable."
            ),
            feasible=True,
            binding_rule_id=None,
            risk_checks=risk_checks,
            original_ledger_untouched=True,
        )

    if policy_mode == "PARTIAL_CAP" and headroom_pct > 0.0:
        cap_ratio = headroom_pct / original.proposed_addition_pct
        partial_qty = max(1, math.floor(original.requested_qty * cap_ratio))
        return CounterfactualRerunResult(
            changed_parameter=changed_param,
            original_value=orig_val,
            hypothetical_value=hyp_val,
            policy_mode=policy_mode,
            other_veto_active=other_veto_active,
            hypothetical_action="PARTIAL_BUY",
            approved_qty=partial_qty,
            requested_qty=original.requested_qty,
            estimated_notional_inr=round(partial_qty * original.price_inr, 2),
            outcome_label=f"HYPOTHETICAL_PARTIAL ({partial_qty}/{original.requested_qty})",
            explanation=(
                f"Under PARTIAL_CAP at {sector_cap_pct:.1f}%, {headroom_pct:.1f} pp of headroom "
                f"allows {partial_qty} of {original.requested_qty} requested shares without exceeding the cap."
            ),
            feasible=True,
            binding_rule_id="R-SECTOR-CAP",
            risk_checks=risk_checks,
            original_ledger_untouched=True,
        )

    return CounterfactualRerunResult(
        changed_parameter=changed_param,
        original_value=orig_val,
        hypothetical_value=hyp_val,
        policy_mode=policy_mode,
        other_veto_active=other_veto_active,
        hypothetical_action="INFEASIBLE" if headroom_pct <= 0.0 else "STAY_OUT",
        approved_qty=0,
        requested_qty=original.requested_qty,
        estimated_notional_inr=0.0,
        outcome_label="INFEASIBLE_NO_HEADROOM" if headroom_pct <= 0.0 else "STAY_OUT (Sector veto)",
        explanation=(
            f"Projected IT exposure {projected_pct:.1f}% exceeds {sector_cap_pct:.1f}% cap "
            f"(headroom {headroom_pct:.1f} pp). Under {policy_mode}, order remains STAY_OUT."
        ),
        feasible=headroom_pct > 0.0,
        binding_rule_id="R-SECTOR-CAP",
        risk_checks=risk_checks,
        original_ledger_untouched=True,
    )


def build_challenge_decision_report(
    mode: CounterfactualMode = "success",
    *,
    sector_cap_pct: float = 35.0,
    policy_mode: PolicyMode = "ALL_OR_NOTHING",
    buy_threshold: float = 0.60,
    other_veto_active: bool = False,
) -> ChallengeDecisionReport:
    if mode not in ("success", "failure"):
        raise InvalidConfigError(f"Unsupported counterfactual mode: {mode!r}")

    original = _build_original_receipt()
    if mode == "failure":
        # Failure fixture: attribution unavailable + tight cap (infeasible) + original immutable.
        cf = evaluate_counterfactual_rerun(
            original,
            sector_cap_pct=25.0,
            policy_mode=policy_mode,
            buy_threshold=buy_threshold,
            other_veto_active=True,
        )
        return ChallengeDecisionReport(
            report_id="fx-str-024-counterfactual-failure",
            mode="failure",
            title="STR-024 Challenge Decision · Unavailable Attribution & Blocked What-If",
            original_receipt=original,
            counterfactual=cf,
            infeasible_alternative_note=(
                "No feasible threshold adjustment inside [10%, 26%] can admit TCS while "
                "IT exposure is already 26.0% and R-CASH-SETTLED is active."
            ),
            attribution=_build_model_attribution(available=False),
            original_receipt_immutable=True,
            model_output_separate_from_risk_veto=True,
            warnings=(
                "Failure fixture: model attribution is unavailable and no synthetic values are fabricated.",
            ),
        )

    cf = evaluate_counterfactual_rerun(
        original,
        sector_cap_pct=sector_cap_pct,
        policy_mode=policy_mode,
        buy_threshold=buy_threshold,
        other_veto_active=other_veto_active,
    )
    return ChallengeDecisionReport(
        report_id="fx-str-024-counterfactual-success",
        mode="success",
        title="STR-024 Challenge Decision · TCS Sector Veto Counterfactual & Attribution",
        original_receipt=original,
        counterfactual=cf,
        infeasible_alternative_note=(
            "Sector cap ≤ 26.0% leaves 0.0 pp headroom (infeasible even under PARTIAL_CAP). "
            "Original receipt remains unchanged regardless of hypothetical rerun."
        ),
        attribution=_build_model_attribution(available=True),
        original_receipt_immutable=True,
        model_output_separate_from_risk_veto=True,
        warnings=(
            "SYNTHETIC counterfactual simulation only; the historical ledger and receipt checksum are immutable.",
        ),
    )


def save_counterfactual_report(
    report: ChallengeDecisionReport,
    directory: Path | str = DEFAULT_COUNTERFACTUAL_DIR,
) -> Path:
    out_dir = Path(directory)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{report.report_id}.json"
    path.write_text(
        json.dumps(report.model_dump(mode="json"), indent=2, sort_keys=True),
        encoding="utf-8",
    )
    return path
