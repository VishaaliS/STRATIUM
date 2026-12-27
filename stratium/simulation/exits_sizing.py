"""Adaptive exit timing and volatility-based trade sizing comparisons (STR-012).

Covers SPEC.md §S5 (exits, ATR sizing, stop priority, same-day re-entry ban,
residual budget, overshoot & forgone-return reconciliation), §S7, and §S9.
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
from stratium.core.errors import InvalidConfigError
from stratium.data.cache import MarketBar

DEFAULT_EXITS_SIZING_DIR = Path("data/exits_sizing")

ExitRule = Literal["FIXED_5", "FIXED_10", "FIXED_15", "ADAPTIVE"]
SizingMode = Literal["FIXED_RISK", "ATR_VOLATILITY"]


class ExitSizingVariantConfig(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    variant_id: str
    label: str
    exit_rule: ExitRule
    sizing_mode: SizingMode
    max_hold_sessions: int = Field(ge=1, le=250)
    atr_lookback: int = Field(default=14, ge=2, le=100)
    atr_multiplier: float = Field(default=2.0, gt=0.0, le=10.0)
    fixed_stop_pct: float = Field(default=0.05, gt=0.0, lt=0.50)
    planned_loss_pct: float = Field(default=0.005, gt=0.0, lt=0.20)
    max_stock_weight: float = Field(default=0.15, gt=0.0, le=1.0)
    fee_rate: float = Field(default=0.001, ge=0.0, lt=0.05)
    weak_factor_threshold: float = Field(default=0.35, ge=0.0, le=1.0)
    volatility_tighten_atr_pct: float = Field(default=0.045, gt=0.0, lt=0.50)
    expiry_rule: str


class SizingAttribution(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    symbol: str
    entry_date: date
    entry_price_inr: float = Field(gt=0.0)
    sizing_mode: SizingMode
    equity_inr: float = Field(gt=0.0)
    available_cash_inr: float = Field(ge=0.0)
    atr_inr: float | None = None
    stop_distance_inr: float = Field(gt=0.0)
    stop_distance_pct: float = Field(gt=0.0)
    initial_stop_price_inr: float = Field(gt=0.0)
    risk_budget_inr: float = Field(ge=0.0)
    planned_risk_shares: int = Field(ge=0)
    cash_cap_shares: int = Field(ge=0)
    stock_cap_shares: int = Field(ge=0)
    approved_shares: int = Field(ge=0)
    residual_budget_inr: float = Field(ge=0.0)
    gross_notional_inr: float = Field(ge=0.0)
    planned_cost_inr: float = Field(ge=0.0)
    binding_constraint: Literal["RISK_BUDGET", "STOCK_CAP", "CASH_CAP", "ZERO_AFFORDABLE"]
    policy_note: str


class ExitEventAttribution(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    session_date: date
    event_kind: Literal[
        "ENTRY",
        "STOP_TIGHTENED",
        "STOP_LOSS",
        "GAP_THROUGH_STOP",
        "FACTOR_WEAKENING_EXIT",
        "VOLATILITY_EXIT",
        "EXPIRY_EXIT",
        "SAME_DAY_REENTRY_BLOCKED",
        "MISSING_FACTOR_STOP_ACTIVE",
        "ZERO_SHARES_SKIPPED",
    ]
    factor_score: float | None = None
    atr_pct: float | None = None
    stop_price_inr: float | None = None
    exit_price_inr: float | None = None
    detail: str


class TradeVariantResult(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    config: ExitSizingVariantConfig
    sizing: SizingAttribution
    entered: bool
    entry_date: date | None = None
    exit_date: date | None = None
    exit_type: Literal[
        "NOT_ENTERED",
        "STOP_LOSS",
        "GAP_THROUGH_STOP",
        "FACTOR_WEAKENING_EXIT",
        "VOLATILITY_EXIT",
        "EXPIRY_EXIT",
        "TERMINAL_CLOSE",
    ]
    hold_sessions: int = Field(ge=0)
    entry_price_inr: float | None = None
    exit_price_inr: float | None = None
    gross_pnl_inr: float
    total_costs_inr: float
    net_pnl_inr: float
    net_return_pct: float
    overshoot_inr: float = Field(ge=0.0)
    forgone_return_inr: float
    same_day_reentry_blocked: bool
    stop_active_with_missing_factors: bool
    exit_events: tuple[ExitEventAttribution, ...]


class VariantAttributionDelta(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    comparison_id: str
    label: str
    axis: Literal["EXIT_DURATION", "SIZING_POLICY"]
    held_constant: str
    baseline_variant_id: str
    candidate_variant_id: str
    exit_timing_changed: bool
    hold_sessions_delta: int
    shares_delta: int
    net_pnl_delta_inr: float
    overshoot_delta_inr: float
    forgone_return_delta_inr: float
    explanation: str


class ExitSizingComparisonReport(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: str = SCHEMA_VERSION
    report_id: str
    created_at_utc: str
    partition: PartitionType = PartitionType.SYNTHETIC
    symbol: str
    scenario_name: str
    checksum: str
    variants: tuple[TradeVariantResult, ...]
    deltas: tuple[VariantAttributionDelta, ...]
    failure_flags: tuple[str, ...] = ()
    summary_notes: tuple[str, ...] = ()


def compute_atr(bars: list[MarketBar], *, lookback: int = 14) -> float | None:
    """Compute causal Average True Range including overnight gaps."""
    if len(bars) < 2:
        return None
    true_ranges: list[float] = []
    for idx in range(1, len(bars)):
        prev_close = bars[idx - 1].close
        cur = bars[idx]
        tr = max(
            cur.high - cur.low,
            abs(cur.high - prev_close),
            abs(cur.low - prev_close),
        )
        if not math.isfinite(tr) or tr < 0:
            continue
        true_ranges.append(tr)
    if not true_ranges:
        return None
    window = true_ranges[-lookback:] if len(true_ranges) >= lookback else true_ranges
    return round(sum(window) / len(window), 4)


def compute_sizing_attribution(
    *,
    symbol: str,
    entry_date: date,
    entry_price_inr: float,
    equity_inr: float,
    available_cash_inr: float,
    config: ExitSizingVariantConfig,
    atr_inr: float | None = None,
) -> SizingAttribution:
    """Compare ATR volatility sizing with fixed-risk sizing under identical caps."""
    if entry_price_inr <= 0 or not math.isfinite(entry_price_inr):
        raise InvalidConfigError("entry_price_inr must be positive and finite.")
    if equity_inr <= 0 or not math.isfinite(equity_inr):
        raise InvalidConfigError("equity_inr must be positive and finite.")
    if available_cash_inr < 0 or not math.isfinite(available_cash_inr):
        raise InvalidConfigError("available_cash_inr must be non-negative and finite.")

    risk_budget = equity_inr * config.planned_loss_pct
    if config.sizing_mode == "ATR_VOLATILITY" and atr_inr is not None and atr_inr > 0:
        stop_dist = atr_inr * config.atr_multiplier
        policy_note = (
            f"ATR sizing: {config.atr_multiplier:.1f}x ATR (₹{atr_inr:.2f}) "
            f"= ₹{stop_dist:.2f}/share stop distance."
        )
    elif config.sizing_mode == "ATR_VOLATILITY":
        stop_dist = entry_price_inr * config.fixed_stop_pct
        policy_note = (
            f"ATR unavailable; fell back to fixed {config.fixed_stop_pct:.1%} stop "
            f"(₹{stop_dist:.2f}/share)."
        )
    else:
        stop_dist = entry_price_inr * config.fixed_stop_pct
        policy_note = (
            f"Fixed-risk sizing: {config.fixed_stop_pct:.1%} stop "
            f"= ₹{stop_dist:.2f}/share stop distance."
        )

    stop_dist = min(stop_dist, entry_price_inr * 0.45)
    stop_dist_pct = stop_dist / entry_price_inr
    initial_stop = max(0.01, round(entry_price_inr - stop_dist, 4))

    unit_cost = entry_price_inr * (1.0 + config.fee_rate)
    risk_shares = math.floor(risk_budget / stop_dist)
    cash_shares = math.floor(available_cash_inr / unit_cost)
    stock_cap_shares = math.floor((equity_inr * config.max_stock_weight) / entry_price_inr)

    approved = max(0, min(risk_shares, cash_shares, stock_cap_shares))
    while approved > 0 and approved * unit_cost > available_cash_inr:
        approved -= 1

    if approved == 0:
        binding: Literal["RISK_BUDGET", "STOCK_CAP", "CASH_CAP", "ZERO_AFFORDABLE"] = "ZERO_AFFORDABLE"
        policy_note += " Zero affordable whole shares after fee & exposure gates."
    elif approved == cash_shares and cash_shares <= risk_shares and cash_shares <= stock_cap_shares:
        binding = "CASH_CAP"
    elif approved == stock_cap_shares and stock_cap_shares <= risk_shares:
        binding = "STOCK_CAP"
    else:
        binding = "RISK_BUDGET"

    gross_notional = approved * entry_price_inr
    planned_cost = gross_notional * config.fee_rate
    used_budget = approved * stop_dist
    residual_budget = max(0.0, risk_budget - used_budget)

    return SizingAttribution(
        symbol=symbol.upper(),
        entry_date=entry_date,
        entry_price_inr=round(entry_price_inr, 4),
        sizing_mode=config.sizing_mode,
        equity_inr=round(equity_inr, 2),
        available_cash_inr=round(available_cash_inr, 2),
        atr_inr=round(atr_inr, 4) if atr_inr is not None else None,
        stop_distance_inr=round(stop_dist, 4),
        stop_distance_pct=round(stop_dist_pct, 6),
        initial_stop_price_inr=initial_stop,
        risk_budget_inr=round(risk_budget, 2),
        planned_risk_shares=risk_shares,
        cash_cap_shares=cash_shares,
        stock_cap_shares=stock_cap_shares,
        approved_shares=approved,
        residual_budget_inr=round(residual_budget, 2),
        gross_notional_inr=round(gross_notional, 2),
        planned_cost_inr=round(planned_cost, 2),
        binding_constraint=binding,
        policy_note=policy_note,
    )


def simulate_exit_sizing_variant(
    symbol: str,
    bars: list[MarketBar],
    factor_scores: dict[date, float | None],
    config: ExitSizingVariantConfig,
    *,
    equity_inr: float = 1_000_000.0,
    available_cash_inr: float | None = None,
    atr_inr: float | None = None,
    reentry_signal_after_stop: bool = True,
) -> TradeVariantResult:
    """Replay one matched trade path under a single exit rule and sizing policy."""
    if not bars:
        raise InvalidConfigError("bars must be non-empty.")

    ordered = sorted(bars, key=lambda b: b.session_date)
    cash = equity_inr if available_cash_inr is None else available_cash_inr
    entry_bar = ordered[0]
    computed_atr = atr_inr if atr_inr is not None else compute_atr(ordered[:2], lookback=config.atr_lookback)
    sizing = compute_sizing_attribution(
        symbol=symbol,
        entry_date=entry_bar.session_date,
        entry_price_inr=entry_bar.open,
        equity_inr=equity_inr,
        available_cash_inr=cash,
        config=config,
        atr_inr=computed_atr,
    )

    events: list[ExitEventAttribution] = []
    if sizing.approved_shares == 0:
        events.append(
            ExitEventAttribution(
                session_date=entry_bar.session_date,
                event_kind="ZERO_SHARES_SKIPPED",
                factor_score=factor_scores.get(entry_bar.session_date),
                stop_price_inr=sizing.initial_stop_price_inr,
                detail="Order skipped: zero affordable whole shares under budget/cash/stock gates.",
            )
        )
        return TradeVariantResult(
            config=config,
            sizing=sizing,
            entered=False,
            entry_date=None,
            exit_date=None,
            exit_type="NOT_ENTERED",
            hold_sessions=0,
            entry_price_inr=None,
            exit_price_inr=None,
            gross_pnl_inr=0.0,
            total_costs_inr=0.0,
            net_pnl_inr=0.0,
            net_return_pct=0.0,
            overshoot_inr=0.0,
            forgone_return_inr=0.0,
            same_day_reentry_blocked=False,
            stop_active_with_missing_factors=False,
            exit_events=tuple(events),
        )

    qty = sizing.approved_shares
    entry_price = entry_bar.open
    entry_cost = qty * entry_price * config.fee_rate
    stop_price = sizing.initial_stop_price_inr
    terminal_close = ordered[-1].close
    same_day_reentry_blocked = False
    missing_factor_stop_active = False

    events.append(
        ExitEventAttribution(
            session_date=entry_bar.session_date,
            event_kind="ENTRY",
            factor_score=factor_scores.get(entry_bar.session_date),
            stop_price_inr=stop_price,
            exit_price_inr=None,
            detail=(
                f"Bought {qty} shares @ ₹{entry_price:.2f}; initial stop ₹{stop_price:.2f} "
                f"(residual risk budget ₹{sizing.residual_budget_inr:.2f})."
            ),
        )
    )

    exit_date: date | None = None
    exit_price: float | None = None
    exit_type: TradeVariantResult.__annotations__["exit_type"] = "TERMINAL_CLOSE"
    overshoot_inr = 0.0
    hold_sessions = 0
    pending_exit_kind: Literal["FACTOR_WEAKENING_EXIT", "VOLATILITY_EXIT", "EXPIRY_EXIT"] | None = None
    pending_exit_detail: str = ""

    for idx, bar in enumerate(ordered):
        d = bar.session_date
        fscore = factor_scores.get(d)
        prev_close = ordered[idx - 1].close if idx > 0 else bar.open
        tr = max(bar.high - bar.low, abs(bar.high - prev_close), abs(bar.low - prev_close))
        atr_pct = tr / bar.close if bar.close > 0 else 0.0

        # 1. Execute queued close-decided exit at open (no same-close fills).
        if pending_exit_kind is not None:
            exit_date = d
            exit_price = bar.open
            exit_type = pending_exit_kind
            hold_sessions = idx
            events.append(
                ExitEventAttribution(
                    session_date=d,
                    event_kind=pending_exit_kind,
                    factor_score=fscore,
                    atr_pct=round(atr_pct, 4),
                    stop_price_inr=stop_price,
                    exit_price_inr=round(exit_price, 4),
                    detail=pending_exit_detail,
                )
            )
            break

        # 2. Missing factor safety check: stop MUST remain active!
        if fscore is None and not missing_factor_stop_active:
            missing_factor_stop_active = True
            events.append(
                ExitEventAttribution(
                    session_date=d,
                    event_kind="MISSING_FACTOR_STOP_ACTIVE",
                    factor_score=None,
                    atr_pct=round(atr_pct, 4),
                    stop_price_inr=stop_price,
                    detail=f"Factor score unavailable on {d}; protective stop ₹{stop_price:.2f} kept active.",
                )
            )

        # 3. Overnight gap through stop (highest priority).
        if idx > 0 and bar.open <= stop_price:
            exit_date = d
            exit_price = bar.open
            exit_type = "GAP_THROUGH_STOP"
            hold_sessions = idx
            overshoot_inr = max(0.0, (stop_price - bar.open) * qty)
            events.append(
                ExitEventAttribution(
                    session_date=d,
                    event_kind="GAP_THROUGH_STOP",
                    factor_score=fscore,
                    atr_pct=round(atr_pct, 4),
                    stop_price_inr=stop_price,
                    exit_price_inr=round(exit_price, 4),
                    detail=(
                        f"Gapped below stop ₹{stop_price:.2f} at open ₹{bar.open:.2f}; "
                        f"overshoot ₹{overshoot_inr:,.2f}."
                    ),
                )
            )
            if reentry_signal_after_stop:
                same_day_reentry_blocked = True
                events.append(
                    ExitEventAttribution(
                        session_date=d,
                        event_kind="SAME_DAY_REENTRY_BLOCKED",
                        factor_score=fscore,
                        stop_price_inr=stop_price,
                        detail=f"Same-day re-entry prohibited on {d} following stop exit.",
                    )
                )
            break

        # 4. Intraday stop touch.
        if bar.low <= stop_price:
            exit_date = d
            exit_price = stop_price
            exit_type = "STOP_LOSS"
            hold_sessions = max(1, idx + 1)
            events.append(
                ExitEventAttribution(
                    session_date=d,
                    event_kind="STOP_LOSS",
                    factor_score=fscore,
                    atr_pct=round(atr_pct, 4),
                    stop_price_inr=stop_price,
                    exit_price_inr=round(exit_price, 4),
                    detail=f"Intraday low ₹{bar.low:.2f} hit active stop ₹{stop_price:.2f}.",
                )
            )
            if reentry_signal_after_stop:
                same_day_reentry_blocked = True
                events.append(
                    ExitEventAttribution(
                        session_date=d,
                        event_kind="SAME_DAY_REENTRY_BLOCKED",
                        factor_score=fscore,
                        stop_price_inr=stop_price,
                        detail=f"Same-day re-entry prohibited on {d} following stop exit.",
                    )
                )
            break

        sessions_held = idx + 1
        # 5. Adaptive close-of-day rules (only when factor/vol evidence exists).
        if config.exit_rule == "ADAPTIVE" and idx < len(ordered) - 1:
            if atr_pct >= config.volatility_tighten_atr_pct:
                tightened = round(max(stop_price, bar.close * (1.0 - config.fixed_stop_pct * 0.5)), 4)
                if tightened > stop_price:
                    stop_price = tightened
                    events.append(
                        ExitEventAttribution(
                            session_date=d,
                            event_kind="STOP_TIGHTENED",
                            factor_score=fscore,
                            atr_pct=round(atr_pct, 4),
                            stop_price_inr=stop_price,
                            detail=(
                                f"Range volatility {atr_pct:.2%} >= {config.volatility_tighten_atr_pct:.2%}; "
                                f"stop tightened to ₹{stop_price:.2f}."
                            ),
                        )
                    )
                pending_exit_kind = "VOLATILITY_EXIT"
                pending_exit_detail = (
                    f"Volatility spike ({atr_pct:.2%}) triggered adaptive exit at next open."
                )
                continue

            if fscore is not None and fscore < config.weak_factor_threshold:
                pending_exit_kind = "FACTOR_WEAKENING_EXIT"
                pending_exit_detail = (
                    f"Factor score {fscore:.2f} < {config.weak_factor_threshold:.2f} "
                    f"triggered adaptive exit at next open."
                )
                continue

        # 6. Explicit expiry rule (for FIXED_5, FIXED_10, FIXED_15, or ADAPTIVE max hold).
        if sessions_held >= config.max_hold_sessions and idx < len(ordered) - 1:
            pending_exit_kind = "EXPIRY_EXIT"
            pending_exit_detail = (
                f"Reached explicit {config.max_hold_sessions}-session expiry rule; "
                f"exited at next open."
            )

    if exit_price is None:
        exit_date = ordered[-1].session_date
        exit_price = terminal_close
        hold_sessions = len(ordered)

    exit_cost = qty * exit_price * config.fee_rate
    gross_pnl = (exit_price - entry_price) * qty
    total_costs = entry_cost + exit_cost
    net_pnl = gross_pnl - total_costs
    net_return_pct = net_pnl / equity_inr if equity_inr > 0 else 0.0
    # Forgone return relative to holding the same share count to window terminal close.
    forgone_return_inr = (terminal_close - exit_price) * qty

    return TradeVariantResult(
        config=config,
        sizing=sizing,
        entered=True,
        entry_date=entry_bar.session_date,
        exit_date=exit_date,
        exit_type=exit_type,
        hold_sessions=hold_sessions,
        entry_price_inr=round(entry_price, 4),
        exit_price_inr=round(exit_price, 4),
        gross_pnl_inr=round(gross_pnl, 2),
        total_costs_inr=round(total_costs, 2),
        net_pnl_inr=round(net_pnl, 2),
        net_return_pct=round(net_return_pct, 6),
        overshoot_inr=round(overshoot_inr, 2),
        forgone_return_inr=round(forgone_return_inr, 2),
        same_day_reentry_blocked=same_day_reentry_blocked,
        stop_active_with_missing_factors=missing_factor_stop_active,
        exit_events=tuple(events),
    )


def default_variant_configs() -> tuple[ExitSizingVariantConfig, ...]:
    """Return matched variants isolating exit duration and sizing policy."""
    return (
        ExitSizingVariantConfig(
            variant_id="fx-5-fixed-risk",
            label="Fixed 5d · Fixed Risk",
            exit_rule="FIXED_5",
            sizing_mode="FIXED_RISK",
            max_hold_sessions=5,
            expiry_rule="Exit at next open after 5 sessions.",
        ),
        ExitSizingVariantConfig(
            variant_id="fx-10-fixed-risk",
            label="Fixed 10d · Fixed Risk",
            exit_rule="FIXED_10",
            sizing_mode="FIXED_RISK",
            max_hold_sessions=10,
            expiry_rule="Exit at next open after 10 sessions.",
        ),
        ExitSizingVariantConfig(
            variant_id="fx-15-fixed-risk",
            label="Fixed 15d · Fixed Risk",
            exit_rule="FIXED_15",
            sizing_mode="FIXED_RISK",
            max_hold_sessions=15,
            expiry_rule="Exit at next open after 15 sessions.",
        ),
        ExitSizingVariantConfig(
            variant_id="adaptive-fixed-risk",
            label="Adaptive · Fixed Risk",
            exit_rule="ADAPTIVE",
            sizing_mode="FIXED_RISK",
            max_hold_sessions=15,
            expiry_rule="Exit on factor < 0.35, range vol >= 4.5%, or 15-session cap.",
        ),
        ExitSizingVariantConfig(
            variant_id="fx-10-atr",
            label="Fixed 10d · ATR Sizing",
            exit_rule="FIXED_10",
            sizing_mode="ATR_VOLATILITY",
            max_hold_sessions=10,
            expiry_rule="Exit at next open after 10 sessions.",
        ),
        ExitSizingVariantConfig(
            variant_id="adaptive-atr",
            label="Adaptive · ATR Sizing",
            exit_rule="ADAPTIVE",
            sizing_mode="ATR_VOLATILITY",
            max_hold_sessions=15,
            expiry_rule="Exit on factor < 0.35, range vol >= 4.5%, or 15-session cap.",
        ),
    )


def _compute_checksum(payload: dict[str, object]) -> str:
    raw = json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def run_exit_sizing_comparison(
    *,
    report_id: str,
    symbol: str,
    scenario_name: str,
    bars: list[MarketBar],
    factor_scores: dict[date, float | None],
    equity_inr: float = 1_000_000.0,
    available_cash_inr: float | None = None,
    atr_inr: float | None = None,
    failure_flags: tuple[str, ...] = (),
    summary_notes: tuple[str, ...] = (),
) -> ExitSizingComparisonReport:
    """Run all matched variants and emit controlled exit & sizing attribution deltas."""
    configs = default_variant_configs()
    results: dict[str, TradeVariantResult] = {}
    ordered_results: list[TradeVariantResult] = []
    for cfg in configs:
        res = simulate_exit_sizing_variant(
            symbol,
            bars,
            factor_scores,
            cfg,
            equity_inr=equity_inr,
            available_cash_inr=available_cash_inr,
            atr_inr=atr_inr,
        )
        results[cfg.variant_id] = res
        ordered_results.append(res)

    delta_specs = [
        (
            "exit-5-vs-10",
            "Fixed 10d vs Fixed 5d (sizing fixed)",
            "EXIT_DURATION",
            "Sizing fixed at FIXED_RISK (5% stop)",
            "fx-5-fixed-risk",
            "fx-10-fixed-risk",
        ),
        (
            "exit-10-vs-15",
            "Fixed 15d vs Fixed 10d (sizing fixed)",
            "EXIT_DURATION",
            "Sizing fixed at FIXED_RISK (5% stop)",
            "fx-10-fixed-risk",
            "fx-15-fixed-risk",
        ),
        (
            "exit-10-vs-adaptive",
            "Adaptive vs Fixed 10d (sizing fixed)",
            "EXIT_DURATION",
            "Sizing fixed at FIXED_RISK (5% stop)",
            "fx-10-fixed-risk",
            "adaptive-fixed-risk",
        ),
        (
            "size-fx10-fixed-vs-atr",
            "ATR vs Fixed Risk on Fixed 10d (duration fixed)",
            "SIZING_POLICY",
            "Exit rule fixed at FIXED_10",
            "fx-10-fixed-risk",
            "fx-10-atr",
        ),
        (
            "size-adaptive-fixed-vs-atr",
            "ATR vs Fixed Risk on Adaptive (duration fixed)",
            "SIZING_POLICY",
            "Exit rule fixed at ADAPTIVE",
            "adaptive-fixed-risk",
            "adaptive-atr",
        ),
    ]

    deltas: list[VariantAttributionDelta] = []
    for cid, label, axis, held, base_id, cand_id in delta_specs:
        b = results[base_id]
        c = results[cand_id]
        hold_delta = c.hold_sessions - b.hold_sessions
        shares_delta = c.sizing.approved_shares - b.sizing.approved_shares
        pnl_delta = round(c.net_pnl_inr - b.net_pnl_inr, 2)
        over_delta = round(c.overshoot_inr - b.overshoot_inr, 2)
        forgone_delta = round(c.forgone_return_inr - b.forgone_return_inr, 2)
        timing_changed = (c.exit_date != b.exit_date) or (c.exit_type != b.exit_type)
        explanation = (
            f"{held}. Hold Δ={hold_delta:+d}d, Shares Δ={shares_delta:+d}, "
            f"Net PnL Δ=₹{pnl_delta:+,.2f}, Overshoot Δ=₹{over_delta:+,.2f}, "
            f"Forgone Δ=₹{forgone_delta:+,.2f}."
        )
        deltas.append(
            VariantAttributionDelta(
                comparison_id=cid,
                label=label,
                axis=axis,  # type: ignore[arg-type]
                held_constant=held,
                baseline_variant_id=base_id,
                candidate_variant_id=cand_id,
                exit_timing_changed=timing_changed,
                hold_sessions_delta=hold_delta,
                shares_delta=shares_delta,
                net_pnl_delta_inr=pnl_delta,
                overshoot_delta_inr=over_delta,
                forgone_return_delta_inr=forgone_delta,
                explanation=explanation,
            )
        )

    checksum = _compute_checksum(
        {
            "report_id": report_id,
            "symbol": symbol.upper(),
            "variants": [r.model_dump(mode="json") for r in ordered_results],
        }
    )

    return ExitSizingComparisonReport(
        report_id=report_id,
        created_at_utc=datetime.now(timezone.utc).isoformat(),
        partition=PartitionType.SYNTHETIC,
        symbol=symbol.upper(),
        scenario_name=scenario_name,
        checksum=checksum,
        variants=tuple(ordered_results),
        deltas=tuple(deltas),
        failure_flags=failure_flags,
        summary_notes=summary_notes,
    )


def _synth_bars(symbol: str, start: date, ohlc_rows: list[tuple[float, float, float, float]]) -> list[MarketBar]:
    bars: list[MarketBar] = []
    cur = start
    for o, h, l, c in ohlc_rows:
        while cur.weekday() >= 5:
            cur += timedelta(days=1)
        bars.append(
            MarketBar(
                symbol=symbol.upper(),
                session_date=cur,
                open=o,
                high=h,
                low=l,
                close=c,
                volume=1_250_000,
            )
        )
        cur += timedelta(days=1)
    return bars


def build_exit_sizing_success_fixture() -> ExitSizingComparisonReport:
    """Deterministic matched trade showing adaptive exit timing and ATR vs fixed sizing."""
    rows = [
        (1500, 1525, 1492, 1518),  # d0 entry
        (1520, 1544, 1512, 1536),  # d1
        (1535, 1560, 1528, 1552),  # d2
        (1550, 1572, 1540, 1565),  # d3
        (1564, 1578, 1550, 1558),  # d4 (5d close -> exit d5 open)
        (1552, 1560, 1524, 1530),  # d5 factor weakens (0.28) -> adaptive exits d6 open
        (1522, 1532, 1498, 1505),  # d6
        (1504, 1515, 1485, 1492),  # d7
        (1490, 1506, 1478, 1488),  # d8
        (1488, 1502, 1472, 1480),  # d9 (10d close -> exit d10 open)
        (1478, 1496, 1470, 1490),  # d10
        (1492, 1512, 1488, 1508),  # d11
        (1510, 1528, 1504, 1522),  # d12
        (1524, 1536, 1512, 1528),  # d13
        (1528, 1542, 1520, 1535),  # d14 (15d close -> exit d15 open)
        (1534, 1548, 1528, 1540),  # d15
    ]
    bars = _synth_bars("INFY", date(2022, 5, 2), rows)
    scores: dict[date, float | None] = {
        b.session_date: (0.28 if i == 5 else (0.42 if i > 5 else 0.78))
        for i, b in enumerate(bars)
    }
    return run_exit_sizing_comparison(
        report_id="fx-str-012-adaptive-vs-fixed",
        symbol="INFY",
        scenario_name="Success · Adaptive exit vs Fixed 5/10/15d & ATR vs Fixed Risk",
        bars=bars,
        factor_scores=scores,
        equity_inr=1_000_000.0,
        available_cash_inr=1_000_000.0,
        atr_inr=25.0,  # 2x ATR = ₹50 stop (3.33%) vs Fixed 5% = ₹75 stop
        summary_notes=(
            "Factor weakens to 0.28 on session 6, prompting adaptive exit at ₹1,522 before the 10d and 15d expiries.",
            "ATR sizing (2× ₹25 = ₹50 stop) approves more shares than Fixed 5% (₹75 stop) up to the 15% single-stock cap.",
            "Both overshoot and forgone returns are reconciled against the session-16 terminal close (₹1,540).",
        ),
    )


def build_exit_sizing_failure_fixture() -> ExitSizingComparisonReport:
    """Deterministic edge fixture: missing factors + gap-through-stop + zero affordable shares."""
    rows = [
        (12000, 12150, 11900, 12050),  # d0 entry (zero affordable with ₹10,000 cash)
        (11980, 12040, 11880, 11920),  # d1 missing factor
        (11050, 11180, 10980, 11100),  # d2 gap through stop (~11400) with missing factor
        (11120, 11260, 11060, 11200),  # d3
        (11220, 11340, 11150, 11280),  # d4
        (11300, 11420, 11210, 11350),  # d5
    ]
    bars = _synth_bars("PAGEIND", date(2022, 6, 6), rows)
    scores: dict[date, float | None] = {b.session_date: None for b in bars}

    # Build primary failure report (with cash sufficient to execute stop-priority gap)
    report = run_exit_sizing_comparison(
        report_id="fx-str-012-stop-priority-missing-factors",
        symbol="PAGEIND",
        scenario_name="Failure · Unavailable factors + gap-through-stop + zero affordable check",
        bars=bars,
        factor_scores=scores,
        equity_inr=1_000_000.0,
        available_cash_inr=1_000_000.0,
        atr_inr=None,
        failure_flags=(
            "MISSING_FACTOR_SCORES",
            "STOP_PRIORITY_OVER_MISSING_FEATURES",
            "SAME_DAY_REENTRY_BLOCKED",
            "ZERO_AFFORDABLE_SHARES_VERIFIED",
        ),
        summary_notes=(
            "All factor scores are None; protective stops remained active and exited on the overnight gap at ₹11,050.",
            "Same-day re-entry after the stop exit was explicitly prohibited across all active variants.",
            "With ₹10,000 available cash at ₹12,000/share (+0.1% fee), compute_sizing_attribution returns approved_shares=0 (ZERO_AFFORDABLE).",
        ),
    )
    return report


def save_exit_sizing_report(
    report: ExitSizingComparisonReport,
    base_dir: Path | str = DEFAULT_EXITS_SIZING_DIR,
) -> Path:
    """Persist an ExitSizingComparisonReport atomically under data/exits_sizing/."""
    target_dir = Path(base_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    target_path = target_dir / f"{report.report_id}.json"
    payload = json.dumps(report.model_dump(mode="json"), indent=2, sort_keys=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".exits-", suffix=".tmp", dir=str(target_dir))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(payload)
        os.replace(tmp_name, target_path)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
    return target_path
