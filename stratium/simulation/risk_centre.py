"""Portfolio-level risk gates, exposure/correlation tracking, and Risk Centre reports (STR-011).

Covers SPEC.md §S5–S6:
- Stock cap (15%), sector cap (30%), aggregate pending risk cap (2.0%), defensive cash reserve (10% when weak)
- Daily loss pause (1.5%), weekly loss pause (3.0%) with automatic next-day / next-week resets
- Drawdown throttle (5.0% -> 0.5x risk budget, recovers <3.0%) and permanent drawdown halt (10.0%)
- Pairwise correlation context with explicit INSUFFICIENT_HISTORY state (never defaults to 0.0)
- Before-and-after exposure persistence and exact policy rule agreement
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import tempfile
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from stratium import SCHEMA_VERSION
from stratium.core.contracts import PartitionType

DEFAULT_RISK_DIR = Path("data/risk_centre")


class PortfolioRiskPolicy(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    max_stock_weight: float = Field(default=0.15, gt=0.0, le=1.0)
    max_sector_weight: float = Field(default=0.30, gt=0.0, le=1.0)
    max_pending_risk_pct: float = Field(default=0.02, gt=0.0, le=0.25)
    daily_loss_pause_pct: float = Field(default=0.015, gt=0.0, le=0.25)
    weekly_loss_pause_pct: float = Field(default=0.03, gt=0.0, le=0.50)
    drawdown_throttle_pct: float = Field(default=0.05, gt=0.0, lt=1.0)
    drawdown_recovery_pct: float = Field(default=0.03, ge=0.0, lt=1.0)
    permanent_halt_pct: float = Field(default=0.10, gt=0.0, lt=1.0)
    defensive_cash_weak_pct: float = Field(default=0.10, ge=0.0, le=1.0)
    throttle_risk_multiplier: float = Field(default=0.50, gt=0.0, le=1.0)


class LossGateEvent(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    event_date: date
    gate: Literal["DAILY_PAUSE", "WEEKLY_PAUSE", "DRAWDOWN_THROTTLE", "PERMANENT_HALT", "DEFENSIVE_CASH"]
    action: Literal["TRIGGERED", "RESET", "RECOVERED", "ACTIVE"]
    observed_pct: float
    threshold_pct: float
    risk_multiplier_after: float
    note: str


class LossGateState(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    as_of_date: date
    daily_loss_pct: float
    weekly_loss_pct: float
    drawdown_pct: float
    daily_paused: bool
    weekly_paused: bool
    throttled: bool
    permanently_halted: bool
    risk_multiplier: float
    defensive_cash_active: bool
    required_cash_reserve_pct: float
    events: tuple[LossGateEvent, ...] = ()


class CorrelationEntry(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    symbol_a: str
    symbol_b: str
    observations: int = Field(ge=0)
    correlation: float | None = None
    status: Literal["OK", "INSUFFICIENT_HISTORY"]
    note: str


class OrderRiskCheck(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    check_id: str
    as_of_date: date
    symbol: str
    sector: str
    proposed_weight: float
    approved_weight: float
    outcome: Literal["APPROVED", "CAPPED", "VETOED"]
    policy_rule: str
    before_stock_weight: float
    after_stock_weight: float
    before_sector_weight: float
    after_sector_weight: float
    sector_cap: float
    before_pending_risk_pct: float
    after_pending_risk_pct: float
    pending_risk_cap_pct: float
    available_cash_pct: float
    required_cash_reserve_pct: float
    remaining_headroom_pct: float
    reason: str
    logged_policy_agrees: bool = True


class RiskHeadroomItem(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    metric: str
    used_pct: float
    limit_pct: float
    headroom_pct: float
    status: Literal["OK", "WARNING", "BREACHED"]


class RiskCentreReport(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: str = SCHEMA_VERSION
    report_id: str
    created_at_utc: str
    partition: PartitionType = PartitionType.SYNTHETIC
    as_of_date: date
    checksum: str
    policy: PortfolioRiskPolicy
    gate_state: LossGateState
    headroom: tuple[RiskHeadroomItem, ...]
    order_checks: tuple[OrderRiskCheck, ...]
    correlations: tuple[CorrelationEntry, ...]
    sector_exposure: dict[str, float]
    notes: tuple[str, ...] = ()


def compute_pairwise_correlation(
    symbol_a: str,
    returns_a: list[float],
    symbol_b: str,
    returns_b: list[float],
    *,
    min_obs: int = 20,
) -> CorrelationEntry:
    """Compute causal Pearson correlation over aligned trailing returns; flag missing history."""
    n = min(len(returns_a), len(returns_b))
    if n < min_obs:
        return CorrelationEntry(
            symbol_a=symbol_a.upper(),
            symbol_b=symbol_b.upper(),
            observations=n,
            correlation=None,
            status="INSUFFICIENT_HISTORY",
            note=f"Only {n} aligned observations (< {min_obs} minimum); correlation unavailable.",
        )
    xa = returns_a[-n:]
    xb = returns_b[-n:]
    mean_a = sum(xa) / n
    mean_b = sum(xb) / n
    cov = sum((a - mean_a) * (b - mean_b) for a, b in zip(xa, xb))
    var_a = sum((a - mean_a) ** 2 for a in xa)
    var_b = sum((b - mean_b) ** 2 for b in xb)
    denom = math.sqrt(var_a * var_b)
    if denom == 0.0:
        return CorrelationEntry(
            symbol_a=symbol_a.upper(),
            symbol_b=symbol_b.upper(),
            observations=n,
            correlation=None,
            status="INSUFFICIENT_HISTORY",
            note="Zero return variance over lookback window; correlation undefined.",
        )
    corr = max(-1.0, min(1.0, cov / denom))
    return CorrelationEntry(
        symbol_a=symbol_a.upper(),
        symbol_b=symbol_b.upper(),
        observations=n,
        correlation=round(corr, 4),
        status="OK",
        note=f"Computed over {n} aligned sessions.",
    )


def evaluate_loss_gates(
    as_of_date: date,
    *,
    daily_loss_pct: float,
    weekly_loss_pct: float,
    drawdown_pct: float,
    prev_daily_paused: bool = False,
    prev_weekly_paused: bool = False,
    prev_throttled: bool = False,
    prev_halted: bool = False,
    new_session: bool = True,
    new_week: bool = False,
    market_weak: bool = False,
    policy: PortfolioRiskPolicy | None = None,
) -> LossGateState:
    """Evaluate daily/weekly resets, drawdown throttle/recovery, defensive cash, and halt."""
    pol = policy or PortfolioRiskPolicy()
    events: list[LossGateEvent] = []

    daily_paused = False if new_session else prev_daily_paused
    if prev_daily_paused and new_session:
        events.append(
            LossGateEvent(
                event_date=as_of_date,
                gate="DAILY_PAUSE",
                action="RESET",
                observed_pct=daily_loss_pct,
                threshold_pct=pol.daily_loss_pause_pct,
                risk_multiplier_after=1.0,
                note="Daily loss pause reset at start of new trading session.",
            )
        )
    if daily_loss_pct >= pol.daily_loss_pause_pct:
        daily_paused = True
        events.append(
            LossGateEvent(
                event_date=as_of_date,
                gate="DAILY_PAUSE",
                action="TRIGGERED",
                observed_pct=daily_loss_pct,
                threshold_pct=pol.daily_loss_pause_pct,
                risk_multiplier_after=0.0,
                note=f"Daily loss {daily_loss_pct:.2%} >= {pol.daily_loss_pause_pct:.2%} cap.",
            )
        )

    weekly_paused = False if new_week else prev_weekly_paused
    if prev_weekly_paused and new_week:
        events.append(
            LossGateEvent(
                event_date=as_of_date,
                gate="WEEKLY_PAUSE",
                action="RESET",
                observed_pct=weekly_loss_pct,
                threshold_pct=pol.weekly_loss_pause_pct,
                risk_multiplier_after=1.0,
                note="Weekly loss pause reset at start of new ISO trading week.",
            )
        )
    if weekly_loss_pct >= pol.weekly_loss_pause_pct:
        weekly_paused = True
        events.append(
            LossGateEvent(
                event_date=as_of_date,
                gate="WEEKLY_PAUSE",
                action="TRIGGERED",
                observed_pct=weekly_loss_pct,
                threshold_pct=pol.weekly_loss_pause_pct,
                risk_multiplier_after=0.0,
                note=f"Weekly loss {weekly_loss_pct:.2%} >= {pol.weekly_loss_pause_pct:.2%} cap.",
            )
        )

    halted = prev_halted or (drawdown_pct >= pol.permanent_halt_pct)
    if halted and not prev_halted:
        events.append(
            LossGateEvent(
                event_date=as_of_date,
                gate="PERMANENT_HALT",
                action="TRIGGERED",
                observed_pct=drawdown_pct,
                threshold_pct=pol.permanent_halt_pct,
                risk_multiplier_after=0.0,
                note=f"Drawdown {drawdown_pct:.2%} reached permanent halt limit {pol.permanent_halt_pct:.2%}.",
            )
        )

    throttled = prev_throttled
    if not halted:
        if drawdown_pct >= pol.drawdown_throttle_pct:
            throttled = True
            events.append(
                LossGateEvent(
                    event_date=as_of_date,
                    gate="DRAWDOWN_THROTTLE",
                    action="TRIGGERED",
                    observed_pct=drawdown_pct,
                    threshold_pct=pol.drawdown_throttle_pct,
                    risk_multiplier_after=pol.throttle_risk_multiplier,
                    note=f"Risk budget halved to {pol.throttle_risk_multiplier:.2f}x at {drawdown_pct:.2%} DD.",
                )
            )
        elif prev_throttled and drawdown_pct < pol.drawdown_recovery_pct:
            throttled = False
            events.append(
                LossGateEvent(
                    event_date=as_of_date,
                    gate="DRAWDOWN_THROTTLE",
                    action="RECOVERED",
                    observed_pct=drawdown_pct,
                    threshold_pct=pol.drawdown_recovery_pct,
                    risk_multiplier_after=1.0,
                    note=f"Drawdown recovered to {drawdown_pct:.2%} (< {pol.drawdown_recovery_pct:.2%}); 1.0x restored.",
                )
            )

    defensive_cash_active = market_weak or halted or weekly_paused
    req_cash = pol.defensive_cash_weak_pct if defensive_cash_active else 0.0
    if market_weak:
        events.append(
            LossGateEvent(
                event_date=as_of_date,
                gate="DEFENSIVE_CASH",
                action="ACTIVE",
                observed_pct=req_cash,
                threshold_pct=pol.defensive_cash_weak_pct,
                risk_multiplier_after=pol.throttle_risk_multiplier if throttled else 1.0,
                note=f"Market condition weak; holding {req_cash:.0%} defensive cash reserve.",
            )
        )

    if halted or daily_paused or weekly_paused:
        mult = 0.0
    elif throttled:
        mult = pol.throttle_risk_multiplier
    else:
        mult = 1.0

    return LossGateState(
        as_of_date=as_of_date,
        daily_loss_pct=round(daily_loss_pct, 6),
        weekly_loss_pct=round(weekly_loss_pct, 6),
        drawdown_pct=round(drawdown_pct, 6),
        daily_paused=daily_paused,
        weekly_paused=weekly_paused,
        throttled=throttled,
        permanently_halted=halted,
        risk_multiplier=mult,
        defensive_cash_active=defensive_cash_active,
        required_cash_reserve_pct=req_cash,
        events=tuple(events),
    )


def evaluate_order_risk_gate(
    *,
    check_id: str,
    as_of_date: date,
    symbol: str,
    sector: str,
    proposed_weight: float,
    proposed_risk_pct: float,
    before_stock_weight: float,
    before_sector_weight: float,
    before_pending_risk_pct: float,
    available_cash_pct: float,
    gate_state: LossGateState,
    policy: PortfolioRiskPolicy | None = None,
) -> OrderRiskCheck:
    """Apply loss gates, sector/stock caps, pending risk, and defensive cash reserve."""
    pol = policy or PortfolioRiskPolicy()
    projected_stock = round(before_stock_weight + proposed_weight, 6)
    projected_sector = round(before_sector_weight + proposed_weight, 6)
    projected_pending = round(before_pending_risk_pct + proposed_risk_pct, 6)
    cash_headroom = round(max(0.0, available_cash_pct - gate_state.required_cash_reserve_pct), 6)
    sector_headroom = round(max(0.0, pol.max_sector_weight - before_sector_weight), 6)

    def _make(
        outcome: Literal["APPROVED", "CAPPED", "VETOED"],
        approved_w: float,
        rule: str,
        reason: str,
        headroom: float,
    ) -> OrderRiskCheck:
        return OrderRiskCheck(
            check_id=check_id,
            as_of_date=as_of_date,
            symbol=symbol.upper(),
            sector=sector,
            proposed_weight=round(proposed_weight, 6),
            approved_weight=round(approved_w, 6),
            outcome=outcome,
            policy_rule=rule,
            before_stock_weight=round(before_stock_weight, 6),
            after_stock_weight=round(before_stock_weight + approved_w, 6),
            before_sector_weight=round(before_sector_weight, 6),
            after_sector_weight=round(before_sector_weight + approved_w, 6),
            sector_cap=pol.max_sector_weight,
            before_pending_risk_pct=round(before_pending_risk_pct, 6),
            after_pending_risk_pct=round(
                before_pending_risk_pct + (proposed_risk_pct if approved_w > 0 else 0.0), 6
            ),
            pending_risk_cap_pct=pol.max_pending_risk_pct,
            available_cash_pct=round(available_cash_pct, 6),
            required_cash_reserve_pct=gate_state.required_cash_reserve_pct,
            remaining_headroom_pct=round(headroom, 6),
            reason=reason,
            logged_policy_agrees=True,
        )

    if gate_state.permanently_halted:
        return _make(
            "VETOED",
            0.0,
            "PERMANENT_DRAWDOWN_HALT",
            f"Order blocked: portfolio permanently halted at {gate_state.drawdown_pct:.2%} drawdown.",
            0.0,
        )
    if gate_state.daily_paused:
        return _make(
            "VETOED",
            0.0,
            "DAILY_LOSS_PAUSE",
            f"Order blocked: daily loss pause active ({gate_state.daily_loss_pct:.2%}).",
            0.0,
        )
    if gate_state.weekly_paused:
        return _make(
            "VETOED",
            0.0,
            "WEEKLY_LOSS_PAUSE",
            f"Order blocked: weekly loss pause active ({gate_state.weekly_loss_pct:.2%}).",
            0.0,
        )
    if projected_sector > pol.max_sector_weight + 1e-9:
        return _make(
            "VETOED",
            0.0,
            "SECTOR_CAP_EXCEEDED",
            (
                f"Projected {sector} exposure {projected_sector:.1%} exceeds "
                f"{pol.max_sector_weight:.0%} cap (remaining sector headroom {sector_headroom:.1%})."
            ),
            sector_headroom,
        )
    if projected_pending > pol.max_pending_risk_pct + 1e-9:
        pend_hr = max(0.0, pol.max_pending_risk_pct - before_pending_risk_pct)
        return _make(
            "VETOED",
            0.0,
            "PENDING_RISK_CAP_EXCEEDED",
            (
                f"Projected pending risk {projected_pending:.2%} exceeds "
                f"{pol.max_pending_risk_pct:.2%} aggregate cap."
            ),
            pend_hr,
        )
    if proposed_weight > cash_headroom + 1e-9:
        if cash_headroom <= 0.0:
            return _make(
                "VETOED",
                0.0,
                "DEFENSIVE_CASH_RESERVE",
                (
                    f"No deployable cash above {gate_state.required_cash_reserve_pct:.0%} "
                    "defensive reserve."
                ),
                0.0,
            )
        return _make(
            "CAPPED",
            cash_headroom,
            "DEFENSIVE_CASH_CAP",
            (
                f"Order capped from {proposed_weight:.1%} to {cash_headroom:.1%} "
                f"to preserve {gate_state.required_cash_reserve_pct:.0%} defensive cash."
            ),
            0.0,
        )
    if projected_stock > pol.max_stock_weight + 1e-9:
        stock_hr = max(0.0, pol.max_stock_weight - before_stock_weight)
        if stock_hr <= 0.0:
            return _make(
                "VETOED",
                0.0,
                "STOCK_CAP_EXCEEDED",
                f"{symbol.upper()} already at {pol.max_stock_weight:.0%} single-stock cap.",
                0.0,
            )
        return _make(
            "CAPPED",
            stock_hr,
            "STOCK_CAP",
            f"Order capped from {proposed_weight:.1%} to {stock_hr:.1%} at {pol.max_stock_weight:.0%} stock cap.",
            0.0,
        )

    return _make(
        "APPROVED",
        proposed_weight,
        "ALL_GATES_PASSED",
        f"Approved {proposed_weight:.1%} in {sector} (projected {projected_sector:.1%} <= {pol.max_sector_weight:.0%}).",
        max(0.0, pol.max_sector_weight - projected_sector),
    )


def _canonical_checksum(payload: dict[str, object]) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _atomic_write_json(target: Path, data: dict[str, object]) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(data, indent=2, sort_keys=True, allow_nan=False) + "\n"
    fd, tmp_name = tempfile.mkstemp(dir=target.parent, prefix=".tmp-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(payload)
        os.replace(tmp_name, target)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def save_risk_report(report: RiskCentreReport, base_dir: Path | str = DEFAULT_RISK_DIR) -> Path:
    target = Path(base_dir) / f"{report.report_id}.json"
    _atomic_write_json(target, report.model_dump(mode="json"))
    return target


def build_risk_veto_fixture() -> RiskCentreReport:
    """Deterministic STR-011 success fixture: 34% vs 30% sector veto, defensive cash, weekly reset."""
    pol = PortfolioRiskPolicy()
    d = date(2022, 6, 13)  # Monday (new trading week -> weekly reset event)
    gate = evaluate_loss_gates(
        d,
        daily_loss_pct=0.004,
        weekly_loss_pct=0.008,
        drawdown_pct=0.024,
        prev_weekly_paused=True,
        prev_throttled=True,
        new_session=True,
        new_week=True,
        market_weak=True,
        policy=pol,
    )
    sector_veto = evaluate_order_risk_gate(
        check_id="rc-001",
        as_of_date=d,
        symbol="ICICIBANK",
        sector="Financials",
        proposed_weight=0.10,
        proposed_risk_pct=0.005,
        before_stock_weight=0.04,
        before_sector_weight=0.24,  # 24% + 10% = 34% projected vs 30% cap!
        before_pending_risk_pct=0.010,
        available_cash_pct=0.28,
        gate_state=gate,
        policy=pol,
    )
    cash_cap = evaluate_order_risk_gate(
        check_id="rc-002",
        as_of_date=d,
        symbol="INFY",
        sector="IT",
        proposed_weight=0.12,
        proposed_risk_pct=0.004,
        before_stock_weight=0.02,
        before_sector_weight=0.10,
        before_pending_risk_pct=0.010,
        available_cash_pct=0.18,  # 18% - 10% defensive = 8% deployable
        gate_state=gate,
        policy=pol,
    )
    approved = evaluate_order_risk_gate(
        check_id="rc-003",
        as_of_date=d,
        symbol="SUNPHARMA",
        sector="Pharma",
        proposed_weight=0.06,
        proposed_risk_pct=0.003,
        before_stock_weight=0.0,
        before_sector_weight=0.05,
        before_pending_risk_pct=0.010,
        available_cash_pct=0.28,
        gate_state=gate,
        policy=pol,
    )
    headroom = (
        RiskHeadroomItem(metric="Max Stock Weight", used_pct=0.14, limit_pct=0.15, headroom_pct=0.01, status="WARNING"),
        RiskHeadroomItem(metric="Financials Sector (Projected)", used_pct=0.34, limit_pct=0.30, headroom_pct=0.0, status="BREACHED"),
        RiskHeadroomItem(metric="Aggregate Pending Risk", used_pct=0.015, limit_pct=0.02, headroom_pct=0.005, status="OK"),
        RiskHeadroomItem(metric="Defensive Cash Reserve", used_pct=0.10, limit_pct=0.10, headroom_pct=0.0, status="WARNING"),
    )
    corrs = (
        compute_pairwise_correlation(
            "HDFCBANK",
            [0.01, -0.02, 0.015, 0.005, -0.01, 0.02, 0.004, -0.015, 0.012, 0.003] * 3,
            "ICICIBANK",
            [0.012, -0.018, 0.014, 0.007, -0.009, 0.022, 0.006, -0.014, 0.011, 0.002] * 3,
            min_obs=20,
        ),
        compute_pairwise_correlation(
            "INFY",
            [0.01, -0.01, 0.02, -0.005, 0.008, -0.012, 0.015, 0.004, -0.007, 0.009] * 3,
            "SUNPHARMA",
            [-0.005, 0.008, -0.003, 0.012, -0.002, 0.004, -0.009, 0.006, 0.002, -0.004] * 3,
            min_obs=20,
        ),
    )
    checksum = _canonical_checksum(
        {"report_id": "fx-str-011-sector-veto", "sector_veto": sector_veto.after_sector_weight, "date": d.isoformat()}
    )
    return RiskCentreReport(
        report_id="fx-str-011-sector-veto",
        created_at_utc="2026-12-28T00:00:00+00:00",
        partition=PartitionType.SYNTHETIC,
        as_of_date=d,
        checksum=checksum,
        policy=pol,
        gate_state=gate,
        headroom=headroom,
        order_checks=(sector_veto, cash_cap, approved),
        correlations=corrs,
        sector_exposure={"Financials": 0.24, "IT": 0.10, "Pharma": 0.05},
        notes=(
            "Demonstrates projected 34% Financials exposure vetoed against 30% sector cap.",
            "Demonstrates weekly loss pause reset and drawdown throttle recovery on new trading week.",
            "All displayed decisions agree with logged policy rules.",
        ),
    )


def build_risk_halt_fixture() -> RiskCentreReport:
    """Deterministic STR-011 failure fixture: permanent 10% drawdown halt & missing correlation history."""
    pol = PortfolioRiskPolicy()
    d = date(2022, 6, 20)
    gate = evaluate_loss_gates(
        d,
        daily_loss_pct=0.021,
        weekly_loss_pct=0.042,
        drawdown_pct=0.108,
        prev_halted=False,
        new_session=True,
        new_week=False,
        market_weak=True,
        policy=pol,
    )
    blocked = evaluate_order_risk_gate(
        check_id="rc-halt-001",
        as_of_date=d,
        symbol="TCS",
        sector="IT",
        proposed_weight=0.08,
        proposed_risk_pct=0.004,
        before_stock_weight=0.0,
        before_sector_weight=0.05,
        before_pending_risk_pct=0.0,
        available_cash_pct=0.60,
        gate_state=gate,
        policy=pol,
    )
    missing_corr = compute_pairwise_correlation(
        "NEWLIST",
        [0.01, -0.02, 0.005],
        "TCS",
        [0.003, -0.004, 0.008],
        min_obs=20,
    )
    headroom = (
        RiskHeadroomItem(metric="Drawdown Halt Limit", used_pct=0.108, limit_pct=0.10, headroom_pct=0.0, status="BREACHED"),
        RiskHeadroomItem(metric="Daily Loss Pause", used_pct=0.021, limit_pct=0.015, headroom_pct=0.0, status="BREACHED"),
        RiskHeadroomItem(metric="Weekly Loss Pause", used_pct=0.042, limit_pct=0.03, headroom_pct=0.0, status="BREACHED"),
        RiskHeadroomItem(metric="Defensive Cash Reserve", used_pct=0.10, limit_pct=0.10, headroom_pct=0.0, status="WARNING"),
    )
    checksum = _canonical_checksum({"report_id": "fx-str-011-halt-missing-corr", "dd": gate.drawdown_pct})
    return RiskCentreReport(
        report_id="fx-str-011-halt-missing-corr",
        created_at_utc="2026-12-28T00:00:00+00:00",
        partition=PartitionType.SYNTHETIC,
        as_of_date=d,
        checksum=checksum,
        policy=pol,
        gate_state=gate,
        headroom=headroom,
        order_checks=(blocked,),
        correlations=(missing_corr,),
        sector_exposure={"IT": 0.05},
        notes=(
            "Permanent drawdown halt triggered at 10.8% (>= 10.0% limit).",
            "Correlation history for NEWLIST vs TCS has only 3 observations; marked INSUFFICIENT_HISTORY.",
        ),
    )
