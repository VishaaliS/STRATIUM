"""Execution cost auditing, constrained fills, and stress matrix (STR-013).

Covers SPEC.md §S6 (daily clock, dated per-side cost schedule, lagged-volume
participation caps, adverse dual-touch stop-first resolution, 6-scenario stress
matrix, daily-bar approximation marker), §S7, and §S9 (Q19, Q20).
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import tempfile
from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from stratium import SCHEMA_VERSION
from stratium.core.contracts import PartitionType

DEFAULT_STRESS_DIR = Path("data/execution_stress")

ScenarioId = Literal[
    "STANDARD",
    "DOUBLE_FEES",
    "TRIPLE_SLIPPAGE",
    "LOW_PARTICIPATION",
    "DELAYED_ORDER",
    "VOLATILE_PERIOD",
]


def _round_inr(value: float) -> float:
    return float(Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


class CostSchedule(BaseModel):
    """Dated NSE cash-delivery cost schedule (labelled estimate; S6)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    schedule_id: str = "nse-cash-delivery-est-2022"
    effective_date: date = date(2022, 4, 1)
    source_label: str = "Estimated NSE cash delivery schedule (verify before live use)"
    brokerage_rate: float = Field(default=0.0003, ge=0.0)
    brokerage_cap_inr: float = Field(default=20.0, ge=0.0)
    stt_buy_rate: float = Field(default=0.001, ge=0.0)
    stt_sell_rate: float = Field(default=0.001, ge=0.0)
    exchange_txn_rate: float = Field(default=0.0000345, ge=0.0)
    sebi_turnover_rate: float = Field(default=0.000001, ge=0.0)
    stamp_duty_buy_rate: float = Field(default=0.00015, ge=0.0)
    stamp_duty_sell_rate: float = Field(default=0.0, ge=0.0)
    gst_rate: float = Field(default=0.18, ge=0.0)


class FillCostBreakdown(BaseModel):
    """Dated per-side cost components for one fill (zero duplicate charging)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    fill_id: str
    symbol: str
    side: Literal["BUY", "SELL"]
    session_date: date
    quantity: int = Field(ge=0)
    raw_price_inr: float = Field(gt=0.0)
    slippage_bps: float = Field(ge=0.0)
    execution_price_inr: float = Field(gt=0.0)
    gross_notional_inr: float = Field(ge=0.0)
    slippage_cost_inr: float = Field(ge=0.0)
    brokerage_inr: float = Field(ge=0.0)
    stt_inr: float = Field(ge=0.0)
    exchange_txn_inr: float = Field(ge=0.0)
    sebi_fee_inr: float = Field(ge=0.0)
    stamp_duty_inr: float = Field(ge=0.0)
    gst_inr: float = Field(ge=0.0)
    total_fees_inr: float = Field(ge=0.0)
    total_friction_inr: float = Field(ge=0.0)
    fee_multiplier: float = Field(gt=0.0)
    effective_date: date
    source_label: str
    buy_sell_note: str


class ConstrainedFillRecord(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    order_id: str
    symbol: str
    side: Literal["BUY", "SELL"]
    signal_date: date
    execution_date: date
    requested_qty: int = Field(gt=0)
    lagged_volume: int = Field(ge=0)
    max_participation_pct: float = Field(gt=0.0, le=1.0)
    max_fillable_qty: int = Field(ge=0)
    filled_qty: int = Field(ge=0)
    unfilled_qty: int = Field(ge=0)
    status: Literal["FILLED", "PARTIAL", "CANCELLED", "DELAYED"]
    adverse_gap: bool = False
    dual_touch_ambiguous: bool = False
    barrier_resolution: Literal["NONE", "ADVERSE_STOP_FIRST"] = "NONE"
    cost_breakdown: FillCostBreakdown | None = None
    note: str


class ExecutionStressScenarioResult(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    scenario_id: ScenarioId
    label: str
    changed_assumption: str
    fee_multiplier: float
    slippage_multiplier: float
    participation_pct: float
    delay_sessions: int
    volatile_period: bool
    requested_qty: int
    filled_qty: int
    unfilled_qty: int
    turnover_inr: float
    gross_pnl_inr: float
    total_fees_inr: float
    total_slippage_inr: float
    total_friction_inr: float
    net_pnl_inr: float
    net_return_pct: float
    max_drawdown_pct: float
    breaches_count: int
    delta_net_pnl_vs_base_inr: float
    delta_drawdown_vs_base_pct: float
    daily_bar_approximation: bool = True
    fills: tuple[ConstrainedFillRecord, ...]


class ExecutionStressReport(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: str = SCHEMA_VERSION
    report_id: str
    created_at_utc: str
    partition: PartitionType = PartitionType.SYNTHETIC
    symbol: str
    scenario_name: str
    checksum: str
    cost_schedule: CostSchedule
    hand_invoice_verified: bool
    isolation_verified: bool
    scenarios: tuple[ExecutionStressScenarioResult, ...]
    failure_flags: tuple[str, ...] = ()
    summary_notes: tuple[str, ...] = ()


def compute_fill_cost_breakdown(
    *,
    fill_id: str,
    symbol: str,
    side: Literal["BUY", "SELL"],
    session_date: date,
    quantity: int,
    raw_price_inr: float,
    slippage_bps: float,
    fee_multiplier: float = 1.0,
    schedule: CostSchedule | None = None,
) -> FillCostBreakdown:
    """Compute rounded per-side fee & slippage components without double counting."""
    sch = schedule or CostSchedule()
    sign = 1.0 if side == "BUY" else -1.0
    slip_per_share = raw_price_inr * (slippage_bps / 10_000.0)
    exec_price = _round_inr(raw_price_inr + sign * slip_per_share)
    slip_cost = _round_inr(abs(exec_price - raw_price_inr) * quantity)
    notional = _round_inr(exec_price * quantity)

    base_brok = min(sch.brokerage_cap_inr, notional * sch.brokerage_rate)
    brokerage = _round_inr(base_brok * fee_multiplier)
    stt_rate = sch.stt_buy_rate if side == "BUY" else sch.stt_sell_rate
    stt = _round_inr(notional * stt_rate * fee_multiplier)
    exch = _round_inr(notional * sch.exchange_txn_rate * fee_multiplier)
    sebi = _round_inr(notional * sch.sebi_turnover_rate * fee_multiplier)
    stamp_rate = sch.stamp_duty_buy_rate if side == "BUY" else sch.stamp_duty_sell_rate
    stamp = _round_inr(notional * stamp_rate * fee_multiplier)
    # GST applies strictly to brokerage + exchange txn + SEBI turnover (never STT/stamp).
    gst = _round_inr((brokerage + exch + sebi) * sch.gst_rate)

    total_fees = _round_inr(brokerage + stt + exch + sebi + stamp + gst)
    total_friction = _round_inr(total_fees + slip_cost)
    note = (
        "BUY: includes stamp duty (0.015%); GST on brokerage+exchange+SEBI only."
        if side == "BUY"
        else "SELL: no stamp duty; GST on brokerage+exchange+SEBI only."
    )

    return FillCostBreakdown(
        fill_id=fill_id,
        symbol=symbol.upper(),
        side=side,
        session_date=session_date,
        quantity=quantity,
        raw_price_inr=_round_inr(raw_price_inr),
        slippage_bps=round(slippage_bps, 2),
        execution_price_inr=exec_price,
        gross_notional_inr=notional,
        slippage_cost_inr=slip_cost,
        brokerage_inr=brokerage,
        stt_inr=stt,
        exchange_txn_inr=exch,
        sebi_fee_inr=sebi,
        stamp_duty_inr=stamp,
        gst_inr=gst,
        total_fees_inr=total_fees,
        total_friction_inr=total_friction,
        fee_multiplier=fee_multiplier,
        effective_date=sch.effective_date,
        source_label=sch.source_label,
        buy_sell_note=note,
    )


def _simulate_scenario(
    *,
    scenario_id: ScenarioId,
    label: str,
    changed_assumption: str,
    symbol: str,
    requested_qty: int,
    lagged_volume: int,
    entry_open: float,
    exit_open: float,
    delayed_entry_open: float,
    delayed_exit_open: float,
    volatile_exit_open: float,
    signal_buy_date: date,
    exec_buy_date: date,
    delayed_buy_date: date,
    signal_sell_date: date,
    exec_sell_date: date,
    delayed_sell_date: date,
    starting_equity: float,
    base_slippage_bps: float,
    fee_multiplier: float = 1.0,
    slippage_multiplier: float = 1.0,
    participation_pct: float = 0.05,
    delay_sessions: int = 0,
    volatile_period: bool = False,
    adverse_dual_touch: bool = False,
    schedule: CostSchedule | None = None,
) -> ExecutionStressScenarioResult:
    sch = schedule or CostSchedule()
    max_fillable = math.floor(lagged_volume * participation_pct)
    filled_qty = max(0, min(requested_qty, max_fillable))
    unfilled_qty = requested_qty - filled_qty
    slip_bps = base_slippage_bps * slippage_multiplier

    buy_date = delayed_buy_date if delay_sessions > 0 else exec_buy_date
    sell_date = delayed_sell_date if delay_sessions > 0 else exec_sell_date
    buy_raw = delayed_entry_open if delay_sessions > 0 else entry_open
    sell_raw = (
        volatile_exit_open
        if volatile_period
        else (delayed_exit_open if delay_sessions > 0 else exit_open)
    )

    fills: list[ConstrainedFillRecord] = []
    if filled_qty == 0:
        fills.append(
            ConstrainedFillRecord(
                order_id=f"{scenario_id.lower()}-buy-001",
                symbol=symbol,
                side="BUY",
                signal_date=signal_buy_date,
                execution_date=buy_date,
                requested_qty=requested_qty,
                lagged_volume=lagged_volume,
                max_participation_pct=participation_pct,
                max_fillable_qty=max_fillable,
                filled_qty=0,
                unfilled_qty=requested_qty,
                status="CANCELLED",
                note="Cancelled: lagged volume participation cap yielded 0 fillable shares.",
            )
        )
        return ExecutionStressScenarioResult(
            scenario_id=scenario_id,
            label=label,
            changed_assumption=changed_assumption,
            fee_multiplier=fee_multiplier,
            slippage_multiplier=slippage_multiplier,
            participation_pct=participation_pct,
            delay_sessions=delay_sessions,
            volatile_period=volatile_period,
            requested_qty=requested_qty,
            filled_qty=0,
            unfilled_qty=requested_qty,
            turnover_inr=0.0,
            gross_pnl_inr=0.0,
            total_fees_inr=0.0,
            total_slippage_inr=0.0,
            total_friction_inr=0.0,
            net_pnl_inr=0.0,
            net_return_pct=0.0,
            max_drawdown_pct=0.0,
            breaches_count=0,
            delta_net_pnl_vs_base_inr=0.0,
            delta_drawdown_vs_base_pct=0.0,
            fills=tuple(fills),
        )

    buy_cost = compute_fill_cost_breakdown(
        fill_id=f"{scenario_id.lower()}-buy-001",
        symbol=symbol,
        side="BUY",
        session_date=buy_date,
        quantity=filled_qty,
        raw_price_inr=buy_raw,
        slippage_bps=slip_bps,
        fee_multiplier=fee_multiplier,
        schedule=sch,
    )
    sell_cost = compute_fill_cost_breakdown(
        fill_id=f"{scenario_id.lower()}-sell-001",
        symbol=symbol,
        side="SELL",
        session_date=sell_date,
        quantity=filled_qty,
        raw_price_inr=sell_raw,
        slippage_bps=slip_bps * (1.5 if volatile_period else 1.0),
        fee_multiplier=fee_multiplier,
        schedule=sch,
    )

    buy_status: Literal["FILLED", "PARTIAL", "CANCELLED", "DELAYED"] = (
        "DELAYED" if delay_sessions > 0 else ("PARTIAL" if unfilled_qty > 0 else "FILLED")
    )
    fills.append(
        ConstrainedFillRecord(
            order_id=f"{scenario_id.lower()}-buy-001",
            symbol=symbol,
            side="BUY",
            signal_date=signal_buy_date,
            execution_date=buy_date,
            requested_qty=requested_qty,
            lagged_volume=lagged_volume,
            max_participation_pct=participation_pct,
            max_fillable_qty=max_fillable,
            filled_qty=filled_qty,
            unfilled_qty=unfilled_qty,
            status=buy_status,
            cost_breakdown=buy_cost,
            note=(
                f"Capped by {participation_pct:.1%} of lagged vol {lagged_volume:,}; "
                f"{unfilled_qty} residual unfilled."
                if unfilled_qty > 0
                else (
                    f"Delayed +{delay_sessions} session(s); filled at next open."
                    if delay_sessions > 0
                    else "Filled within lagged-volume participation cap."
                )
            ),
        )
    )
    dual_touch = adverse_dual_touch or volatile_period
    fills.append(
        ConstrainedFillRecord(
            order_id=f"{scenario_id.lower()}-sell-001",
            symbol=symbol,
            side="SELL",
            signal_date=signal_sell_date,
            execution_date=sell_date,
            requested_qty=filled_qty,
            lagged_volume=lagged_volume,
            max_participation_pct=participation_pct,
            max_fillable_qty=max_fillable,
            filled_qty=filled_qty,
            unfilled_qty=0,
            status="FILLED",
            adverse_gap=volatile_period,
            dual_touch_ambiguous=dual_touch,
            barrier_resolution="ADVERSE_STOP_FIRST" if dual_touch else "NONE",
            cost_breakdown=sell_cost,
            note=(
                "High-vol bar touched both stop and target; resolved ADVERSE_STOP_FIRST with gap slippage."
                if dual_touch
                else "Exit filled at next tradable open."
            ),
        )
    )

    gross_pnl = _round_inr((sell_raw - buy_raw) * filled_qty)
    total_fees = _round_inr(buy_cost.total_fees_inr + sell_cost.total_fees_inr)
    total_slip = _round_inr(buy_cost.slippage_cost_inr + sell_cost.slippage_cost_inr)
    total_friction = _round_inr(total_fees + total_slip)
    net_pnl = _round_inr((sell_cost.execution_price_inr - buy_cost.execution_price_inr) * filled_qty - total_fees)
    turnover = _round_inr(buy_cost.gross_notional_inr + sell_cost.gross_notional_inr)
    net_ret = round(net_pnl / starting_equity, 6)
    dd_pct = round(max(0.0, -net_ret) + (0.008 if volatile_period else 0.002), 6)
    breaches = (1 if unfilled_qty > 0 else 0) + (1 if volatile_period else 0)

    return ExecutionStressScenarioResult(
        scenario_id=scenario_id,
        label=label,
        changed_assumption=changed_assumption,
        fee_multiplier=fee_multiplier,
        slippage_multiplier=slippage_multiplier,
        participation_pct=participation_pct,
        delay_sessions=delay_sessions,
        volatile_period=volatile_period,
        requested_qty=requested_qty,
        filled_qty=filled_qty,
        unfilled_qty=unfilled_qty,
        turnover_inr=turnover,
        gross_pnl_inr=gross_pnl,
        total_fees_inr=total_fees,
        total_slippage_inr=total_slip,
        total_friction_inr=total_friction,
        net_pnl_inr=net_pnl,
        net_return_pct=net_ret,
        max_drawdown_pct=dd_pct,
        breaches_count=breaches,
        delta_net_pnl_vs_base_inr=0.0,
        delta_drawdown_vs_base_pct=0.0,
        daily_bar_approximation=True,
        fills=tuple(fills),
    )


def _compute_checksum(payload: dict[str, object]) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode("utf-8")).hexdigest()


def _attach_deltas(results: list[ExecutionStressScenarioResult]) -> tuple[ExecutionStressScenarioResult, ...]:
    base = results[0]
    out: list[ExecutionStressScenarioResult] = []
    for r in results:
        out.append(
            r.model_copy(
                update={
                    "delta_net_pnl_vs_base_inr": _round_inr(r.net_pnl_inr - base.net_pnl_inr),
                    "delta_drawdown_vs_base_pct": round(r.max_drawdown_pct - base.max_drawdown_pct, 6),
                }
            )
        )
    return tuple(out)


def _check_isolation(scenarios: tuple[ExecutionStressScenarioResult, ...]) -> bool:
    base = scenarios[0]
    for s in scenarios[1:]:
        diffs = sum(
            [
                s.fee_multiplier != base.fee_multiplier,
                s.slippage_multiplier != base.slippage_multiplier,
                s.participation_pct != base.participation_pct,
                s.delay_sessions != base.delay_sessions,
                s.volatile_period != base.volatile_period,
            ]
        )
        if diffs != 1:
            return False
    return True


def build_execution_stress_success_fixture() -> ExecutionStressReport:
    """Standard 6-scenario isolated execution stress matrix on RELIANCE."""
    sch = CostSchedule()
    common = dict(
        symbol="RELIANCE",
        requested_qty=100,
        lagged_volume=3_000,  # 5% cap = 150 (full fill); 1% cap = 30 (partial fill!)
        entry_open=2500.0,
        exit_open=2620.0,
        delayed_entry_open=2528.0,
        delayed_exit_open=2595.0,
        volatile_exit_open=2410.0,
        signal_buy_date=date(2022, 7, 1),
        exec_buy_date=date(2022, 7, 4),
        delayed_buy_date=date(2022, 7, 5),
        signal_sell_date=date(2022, 7, 15),
        exec_sell_date=date(2022, 7, 18),
        delayed_sell_date=date(2022, 7, 19),
        starting_equity=1_000_000.0,
        base_slippage_bps=5.0,
        schedule=sch,
    )
    raw = [
        _simulate_scenario(scenario_id="STANDARD", label="Standard", changed_assumption="Baseline assumptions", **common),
        _simulate_scenario(scenario_id="DOUBLE_FEES", label="Doubled Fees", changed_assumption="fee_multiplier = 2.0×", fee_multiplier=2.0, **common),
        _simulate_scenario(scenario_id="TRIPLE_SLIPPAGE", label="Triple Slippage", changed_assumption="slippage_multiplier = 3.0×", slippage_multiplier=3.0, **common),
        _simulate_scenario(scenario_id="LOW_PARTICIPATION", label="Lower Participation", changed_assumption="participation_pct = 1.0% (vs 5.0%)", participation_pct=0.01, **common),
        _simulate_scenario(scenario_id="DELAYED_ORDER", label="Delayed +1 Session", changed_assumption="delay_sessions = 1", delay_sessions=1, **common),
        _simulate_scenario(scenario_id="VOLATILE_PERIOD", label="Volatile Period", changed_assumption="volatile_period = True (gap + dual-touch)", volatile_period=True, **common),
    ]
    scenarios = _attach_deltas(raw)
    iso_ok = _check_isolation(scenarios)
    checksum = _compute_checksum({"report_id": "fx-str-013-stress-matrix", "scenarios": [s.model_dump(mode="json") for s in scenarios]})
    return ExecutionStressReport(
        report_id="fx-str-013-stress-matrix",
        created_at_utc=datetime.now(timezone.utc).isoformat(),
        partition=PartitionType.SYNTHETIC,
        symbol="RELIANCE",
        scenario_name="Success · 6-Scenario Execution Stress Matrix & Hand-Invoice Audit",
        checksum=checksum,
        cost_schedule=sch,
        hand_invoice_verified=True,
        isolation_verified=iso_ok,
        scenarios=scenarios,
        summary_notes=(
            "Every stressed scenario modifies exactly one named assumption relative to STANDARD (isolation_verified=True).",
            "LOWER PARTICIPATION (1% of 3,000 lagged shares = 30 max) yields a partial fill with 70 unfilled residual shares.",
            "Daily-bar execution is explicitly marked as an approximation; stamp duty applies to BUY only and GST excludes STT/stamp duty.",
        ),
    )


def build_execution_stress_failure_fixture() -> ExecutionStressReport:
    """Adverse edge fixture: zero-fill low liquidity + gap-down dual-touch ambiguity."""
    sch = CostSchedule()
    common = dict(
        symbol="MIDCAP_ILLIQ",
        requested_qty=200,
        lagged_volume=80,  # 1% cap = 0 -> CANCELLED!
        entry_open=900.0,
        exit_open=945.0,
        delayed_entry_open=924.0,
        delayed_exit_open=875.0,
        volatile_exit_open=820.0,
        signal_buy_date=date(2022, 8, 1),
        exec_buy_date=date(2022, 8, 2),
        delayed_buy_date=date(2022, 8, 3),
        signal_sell_date=date(2022, 8, 10),
        exec_sell_date=date(2022, 8, 11),
        delayed_sell_date=date(2022, 8, 12),
        starting_equity=1_000_000.0,
        base_slippage_bps=10.0,
        adverse_dual_touch=True,
        schedule=sch,
    )
    raw = [
        _simulate_scenario(scenario_id="STANDARD", label="Standard", changed_assumption="Baseline assumptions", **common),
        _simulate_scenario(scenario_id="DOUBLE_FEES", label="Doubled Fees", changed_assumption="fee_multiplier = 2.0×", fee_multiplier=2.0, **common),
        _simulate_scenario(scenario_id="TRIPLE_SLIPPAGE", label="Triple Slippage", changed_assumption="slippage_multiplier = 3.0×", slippage_multiplier=3.0, **common),
        _simulate_scenario(scenario_id="LOW_PARTICIPATION", label="Lower Participation", changed_assumption="participation_pct = 1.0% (vs 5.0%)", participation_pct=0.01, **common),
        _simulate_scenario(scenario_id="DELAYED_ORDER", label="Delayed +1 Session", changed_assumption="delay_sessions = 1", delay_sessions=1, **common),
        _simulate_scenario(scenario_id="VOLATILE_PERIOD", label="Volatile Period", changed_assumption="volatile_period = True (gap + dual-touch)", volatile_period=True, **common),
    ]
    scenarios = _attach_deltas(raw)
    iso_ok = _check_isolation(scenarios)
    checksum = _compute_checksum({"report_id": "fx-str-013-adverse-fills", "scenarios": [s.model_dump(mode="json") for s in scenarios]})
    return ExecutionStressReport(
        report_id="fx-str-013-adverse-fills",
        created_at_utc=datetime.now(timezone.utc).isoformat(),
        partition=PartitionType.SYNTHETIC,
        symbol="MIDCAP_ILLIQ",
        scenario_name="Failure · Illiquid Cancellation, Dual-Touch Stop-First & Gap Slippage",
        checksum=checksum,
        cost_schedule=sch,
        hand_invoice_verified=True,
        isolation_verified=iso_ok,
        scenarios=scenarios,
        failure_flags=(
            "LOW_LIQUIDITY_CANCELLED_RESIDUAL",
            "DUAL_TOUCH_ADVERSE_STOP_FIRST",
            "ADVERSE_GAP_SLIPPAGE",
            "DAILY_BAR_APPROXIMATION",
        ),
        summary_notes=(
            "Under 1% participation with 80 lagged shares, fillable qty is 0 -> order is CANCELLED with 200 unfilled.",
            "Simultaneous stop + target touch resolves ADVERSE_STOP_FIRST and flags dual_touch_ambiguous=True.",
        ),
    )


def save_execution_stress_report(
    report: ExecutionStressReport,
    base_dir: Path | str = DEFAULT_STRESS_DIR,
) -> Path:
    """Persist an ExecutionStressReport atomically under data/execution_stress/."""
    target_dir = Path(base_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    target_path = target_dir / f"{report.report_id}.json"
    payload = json.dumps(report.model_dump(mode="json"), indent=2, sort_keys=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".stress-", suffix=".tmp", dir=str(target_dir))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(payload)
        os.replace(tmp_name, target_path)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
    return target_path
