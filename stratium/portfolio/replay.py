"""Equal-weight shared-cash allocation and multi-symbol causal portfolio replay (STR-005)."""

from __future__ import annotations

import math
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from stratium import SCHEMA_VERSION
from stratium.core.errors import InvalidConfigError
from stratium.data.cache import MarketBar
from stratium.factors.s3_controls import BUY_THRESHOLD, compute_s3_daily_score
from stratium.portfolio.scanner import ScanCandidate
from stratium.portfolio.universe import DEFAULT_FIXED_UNIVERSE_ID, SURVIVORSHIP_WARNING
from stratium.simulation.risk import RiskConfig, size_position


class AllocationDecision(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    rank: int = Field(ge=1)
    symbol: str
    decision_id: str
    signal_date: date
    composite_score: float | None = None
    target_budget_inr: float = Field(ge=0.0)
    price_inr: float | None = None
    planned_qty: int = Field(ge=0)
    estimated_cost_inr: float = Field(ge=0.0)
    estimated_notional_inr: float = Field(ge=0.0)
    remaining_cash_after_inr: float = Field(ge=0.0)
    status: Literal[
        "FUNDED",
        "PARTIAL",
        "UNFUNDED_INSUFFICIENT_CASH",
        "SKIPPED_EXISTING_POSITION",
        "SKIPPED_MISSING_HISTORY",
    ]
    reason: str


class PortfolioFill(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    fill_id: str
    symbol: str
    side: Literal["BUY", "SELL"]
    signal_date: date
    execution_date: date
    quantity: int = Field(gt=0)
    price_inr: float = Field(gt=0.0)
    cost_inr: float = Field(ge=0.0)
    net_cash_flow_inr: float
    exit_type: Literal[
        "ENTRY",
        "SIGNAL_EXIT",
        "EXPIRY",
        "STOP_LOSS",
        "GAP_THROUGH_STOP",
        "HALT_LIQUIDATION",
        "TERMINAL_CLOSE",
    ]
    reason: str


class EquityCurvePoint(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    session_date: date
    cash_inr: float
    holdings_inr: float
    equity_inr: float
    peak_equity_inr: float
    drawdown: float


class PortfolioReplayResult(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: str = SCHEMA_VERSION
    universe_id: str = DEFAULT_FIXED_UNIVERSE_ID
    survivorship_warning: str = SURVIVORSHIP_WARNING
    start_date: date
    end_date: date
    symbols_evaluated: int = Field(ge=0)
    missing_symbols: tuple[str, ...] = ()
    starting_cash_inr: float
    ending_cash_inr: float
    total_costs_inr: float
    net_pnl_inr: float
    peak_equity_inr: float
    max_drawdown: float
    halted: bool
    cash_reconciled: bool
    allocations: tuple[AllocationDecision, ...] = ()
    fills: tuple[PortfolioFill, ...] = ()
    equity_curve: tuple[EquityCurvePoint, ...] = ()


def allocate_equal_weight_buys(
    candidates: list[ScanCandidate] | tuple[ScanCandidate, ...],
    *,
    available_cash_inr: float,
    equity_inr: float,
    config: RiskConfig | None = None,
    existing_positions: dict[str, int] | None = None,
) -> tuple[list[AllocationDecision], float]:
    """Deterministically allocate shared cash across competing BUY candidates.

    Rules:
    - Order is deterministic by (rank, symbol); ties already broken alphabetically in scanner.
    - Equal-weight target budget = equity_inr / N_eligible_buy (capped by max_stock_weight * equity_inr).
    - Each funded order respects risk sizing, cash + fees, no shorts, and existing-position dedup.
    """
    cfg = config or RiskConfig()
    if available_cash_inr < 0 or not math.isfinite(available_cash_inr):
        raise InvalidConfigError("available_cash_inr must be non-negative and finite.")
    if equity_inr <= 0 or not math.isfinite(equity_inr):
        raise InvalidConfigError("equity_inr must be positive and finite.")

    positions = existing_positions or {}
    remaining = float(available_cash_inr)
    ordered = sorted(candidates, key=lambda c: (c.rank, c.symbol))

    actionable_buys = [
        c
        for c in ordered
        if c.eligible
        and c.signal == "BUY"
        and c.close_inr is not None
        and positions.get(c.symbol, c.existing_qty) == 0
    ]
    n_slots = max(1, len(actionable_buys))
    equal_target = min(equity_inr / n_slots, equity_inr * cfg.max_stock_weight)

    decisions: list[AllocationDecision] = []
    seen_symbols: set[str] = set()

    for c in ordered:
        if c.symbol in seen_symbols:
            continue
        seen_symbols.add(c.symbol)

        if not c.eligible or c.close_inr is None:
            decisions.append(
                AllocationDecision(
                    rank=c.rank,
                    symbol=c.symbol,
                    decision_id=c.decision_id,
                    signal_date=c.as_of_date,
                    composite_score=c.composite_score,
                    target_budget_inr=0.0,
                    price_inr=c.close_inr,
                    planned_qty=0,
                    estimated_cost_inr=0.0,
                    estimated_notional_inr=0.0,
                    remaining_cash_after_inr=round(remaining, 2),
                    status="SKIPPED_MISSING_HISTORY",
                    reason=c.skipped_reason or "Missing or insufficient history.",
                )
            )
            continue

        if c.signal != "BUY":
            continue

        if positions.get(c.symbol, c.existing_qty) > 0:
            decisions.append(
                AllocationDecision(
                    rank=c.rank,
                    symbol=c.symbol,
                    decision_id=c.decision_id,
                    signal_date=c.as_of_date,
                    composite_score=c.composite_score,
                    target_budget_inr=0.0,
                    price_inr=c.close_inr,
                    planned_qty=0,
                    estimated_cost_inr=0.0,
                    estimated_notional_inr=0.0,
                    remaining_cash_after_inr=round(remaining, 2),
                    status="SKIPPED_EXISTING_POSITION",
                    reason="Already held; duplicate entry blocked.",
                )
            )
            continue

        price = float(c.close_inr)
        unit_cost = price * (1.0 + cfg.fee_rate)
        stop_dist = price * cfg.stop_distance_pct

        risk_qty = size_position(
            equity_inr,
            price,
            stop_dist,
            planned_loss_pct=cfg.planned_loss_pct,
            max_stock_weight=cfg.max_stock_weight,
            fee_rate=cfg.fee_rate,
            available_cash_inr=equity_inr,
        )
        equal_qty = math.floor(equal_target / unit_cost)
        target_qty = min(risk_qty, equal_qty)
        cash_qty = math.floor(max(0.0, remaining) / unit_cost)
        exec_qty = max(0, min(target_qty, cash_qty))
        while exec_qty > 0 and exec_qty * unit_cost > remaining:
            exec_qty -= 1

        notional = exec_qty * price
        fee = notional * cfg.fee_rate
        total_out = notional + fee

        if exec_qty == 0:
            status: AllocationDecision.__annotations__["status"] = "UNFUNDED_INSUFFICIENT_CASH"
            reason = (
                f"Insufficient shared cash ₹{remaining:,.2f} for 1 share "
                f"(unit cost ₹{unit_cost:,.2f})."
            )
        elif exec_qty < target_qty:
            remaining -= total_out
            status = "PARTIAL"
            reason = (
                f"Partially funded {exec_qty}/{target_qty} shares under shared cash "
                f"cap (equal target ₹{equal_target:,.2f})."
            )
        else:
            remaining -= total_out
            status = "FUNDED"
            reason = (
                f"Funded {exec_qty} shares within equal-weight target "
                f"₹{equal_target:,.2f} and risk budget."
            )

        decisions.append(
            AllocationDecision(
                rank=c.rank,
                symbol=c.symbol,
                decision_id=c.decision_id,
                signal_date=c.as_of_date,
                composite_score=c.composite_score,
                target_budget_inr=round(equal_target, 2),
                price_inr=round(price, 4),
                planned_qty=exec_qty,
                estimated_cost_inr=round(fee, 2),
                estimated_notional_inr=round(notional, 2),
                remaining_cash_after_inr=round(max(0.0, remaining), 2),
                status=status,
                reason=reason,
            )
        )

    return decisions, round(max(0.0, remaining), 2)


def build_competing_buys_fixture() -> dict[str, object]:
    """Deterministic STR-005 fixture: 3 competing BUYs (2 tied), 1 missing history, limited cash."""
    d = date(2022, 12, 30)
    candidates = [
        ScanCandidate(
            rank=1,
            symbol="ALPHA",
            decision_id="fx-alpha",
            as_of_date=d,
            eligible=True,
            signal="BUY",
            composite_score=0.80,
            positive_votes=5,
            total_votes=5,
            close_inr=1000.0,
            existing_qty=0,
            reason="Top-ranked BUY.",
        ),
        ScanCandidate(
            rank=2,
            symbol="BETA",
            decision_id="fx-beta",
            as_of_date=d,
            eligible=True,
            signal="BUY",
            composite_score=0.70,
            positive_votes=4,
            total_votes=5,
            close_inr=1000.0,
            existing_qty=0,
            reason="Tied score with GAMMA; wins alphabetical tie-break.",
        ),
        ScanCandidate(
            rank=3,
            symbol="GAMMA",
            decision_id="fx-gamma",
            as_of_date=d,
            eligible=True,
            signal="BUY",
            composite_score=0.70,
            positive_votes=4,
            total_votes=5,
            close_inr=1000.0,
            existing_qty=0,
            reason="Tied score with BETA; placed rank 3 alphabetically.",
        ),
        ScanCandidate(
            rank=4,
            symbol="MISSINGCO",
            decision_id="fx-missing",
            as_of_date=d,
            eligible=False,
            signal="UNAVAILABLE",
            composite_score=None,
            positive_votes=0,
            total_votes=0,
            close_inr=None,
            existing_qty=0,
            skipped_reason="MISSING_HISTORY",
            reason="No cached history available.",
        ),
    ]
    cfg = RiskConfig(
        starting_equity_inr=30_000.0,
        planned_loss_pct=0.05,
        stop_distance_pct=0.05,
        max_stock_weight=0.50,
        fee_rate=0.001,
    )
    allocations, remaining_cash = allocate_equal_weight_buys(
        candidates,
        available_cash_inr=20_000.0,
        equity_inr=30_000.0,
        config=cfg,
    )
    return {
        "name": "STR-005 Competing BUYs Fixture",
        "as_of_date": d.isoformat(),
        "starting_cash_inr": 20_000.0,
        "equity_inr": 30_000.0,
        "remaining_cash_inr": remaining_cash,
        "survivorship_warning": SURVIVORSHIP_WARNING,
        "allocations": [a.model_dump(mode="json") for a in allocations],
    }


def replay_fixed_universe(
    universe_bars: dict[str, list[MarketBar]],
    benchmark_bars: list[MarketBar],
    *,
    start_date: date | str,
    end_date: date | str,
    config: RiskConfig | None = None,
    universe_id: str = DEFAULT_FIXED_UNIVERSE_ID,
    missing_symbols: tuple[str, ...] = (),
    excluded_factor: str | None = None,
    buy_threshold: float = BUY_THRESHOLD,
    tie_break: Literal["alphabetical", "one_day_score_change"] = "alphabetical",
) -> PortfolioReplayResult:
    """Replay multiple NSE equities simultaneously in one shared cash account."""
    if tie_break not in ("alphabetical", "one_day_score_change"):
        raise InvalidConfigError(f"Unsupported tie_break '{tie_break}'.")
    cfg = config or RiskConfig()
    s_date = start_date if isinstance(start_date, date) else date.fromisoformat(start_date)
    e_date = end_date if isinstance(end_date, date) else date.fromisoformat(end_date)
    if s_date > e_date:
        raise InvalidConfigError("start_date must be <= end_date.")

    ordered_by_sym: dict[str, list[MarketBar]] = {
        sym: sorted(bars, key=lambda b: b.session_date)
        for sym, bars in sorted(universe_bars.items())
    }
    bar_lookup: dict[tuple[str, date], MarketBar] = {
        (sym, b.session_date): b
        for sym, bars in ordered_by_sym.items()
        for b in bars
    }
    session_dates = sorted(
        {
            b.session_date
            for bars in ordered_by_sym.values()
            for b in bars
            if s_date <= b.session_date <= e_date
        }
    )
    if not session_dates:
        raise InvalidConfigError(f"No bars available across universe in [{s_date}, {e_date}].")

    cash = cfg.starting_equity_inr
    positions: dict[str, dict[str, float | int | date]] = {}
    pending_sells: dict[str, tuple[date, str]] = {}
    pending_buys: dict[str, tuple[date, int, str]] = {}
    last_known_close: dict[str, float] = {}
    prev_composite_scores: dict[str, float] = {}
    halted = False
    peak_equity = cfg.starting_equity_inr
    max_drawdown = 0.0
    total_costs = 0.0
    fills: list[PortfolioFill] = []
    equity_curve: list[EquityCurvePoint] = []
    last_allocations: list[AllocationDecision] = []
    fill_seq = 0

    def _record_fill(
        *,
        symbol: str,
        side: Literal["BUY", "SELL"],
        signal_date: date,
        execution_date: date,
        qty: int,
        price: float,
        exit_type: PortfolioFill.__annotations__["exit_type"],
        reason: str,
    ) -> None:
        nonlocal cash, total_costs, fill_seq
        if signal_date >= execution_date:
            raise InvalidConfigError(
                f"Same-close or backward execution rejected for {symbol}: {signal_date} >= {execution_date}."
            )
        fill_seq += 1
        gross = qty * price
        cost = gross * cfg.fee_rate
        total_costs += cost
        net_cf = -(gross + cost) if side == "BUY" else (gross - cost)
        cash += net_cf
        fills.append(
            PortfolioFill(
                fill_id=f"pf-fill-{fill_seq:04d}",
                symbol=symbol,
                side=side,
                signal_date=signal_date,
                execution_date=execution_date,
                quantity=qty,
                price_inr=round(price, 4),
                cost_inr=round(cost, 4),
                net_cash_flow_inr=round(net_cf, 4),
                exit_type=exit_type,
                reason=reason,
            )
        )

    for idx, d in enumerate(session_dates):
        exited_today: set[str] = set()

        # 1. Execute queued SELLs first at today's open (frees cash deterministically).
        for sym in sorted(list(pending_sells)):
            bar = bar_lookup.get((sym, d))
            if bar is None or sym not in positions:
                continue
            sig_date, reason = pending_sells.pop(sym)
            pos = positions.pop(sym)
            qty = int(pos["qty"])
            exit_kind: PortfolioFill.__annotations__["exit_type"] = (
                "HALT_LIQUIDATION"
                if halted
                else ("EXPIRY" if "expiry" in reason.lower() else "SIGNAL_EXIT")
            )
            _record_fill(
                symbol=sym,
                side="SELL",
                signal_date=sig_date,
                execution_date=d,
                qty=qty,
                price=bar.open,
                exit_type=exit_kind,
                reason=reason,
            )
            exited_today.add(sym)

        # 2. Overnight gap-through-stop checks.
        for sym in sorted(list(positions)):
            bar = bar_lookup.get((sym, d))
            if bar is None:
                continue
            stop_price = float(positions[sym]["stop_price"])
            if bar.open <= stop_price:
                pos = positions.pop(sym)
                _record_fill(
                    symbol=sym,
                    side="SELL",
                    signal_date=session_dates[idx - 1] if idx > 0 else date(d.year, d.month, max(1, d.day - 1)),
                    execution_date=d,
                    qty=int(pos["qty"]),
                    price=bar.open,
                    exit_type="GAP_THROUGH_STOP",
                    reason=f"Gap through stop ₹{stop_price:.2f} at open ₹{bar.open:.2f}.",
                )
                pending_sells.pop(sym, None)
                exited_today.add(sym)

        # 3. Execute queued BUYs in deterministic symbol/rank order if cash permits.
        if not halted and pending_buys:
            for sym in sorted(list(pending_buys)):
                sig_date, planned_qty, reason = pending_buys.pop(sym)
                if sym in positions or sym in exited_today:
                    continue
                bar = bar_lookup.get((sym, d))
                if bar is None:
                    continue
                unit_cost = bar.open * (1.0 + cfg.fee_rate)
                affordable = math.floor(max(0.0, cash) / unit_cost)
                qty = min(planned_qty, affordable)
                while qty > 0 and qty * unit_cost > cash:
                    qty -= 1
                if qty <= 0:
                    continue
                _record_fill(
                    symbol=sym,
                    side="BUY",
                    signal_date=sig_date,
                    execution_date=d,
                    qty=qty,
                    price=bar.open,
                    exit_type="ENTRY",
                    reason=reason,
                )
                positions[sym] = {
                    "qty": qty,
                    "entry_price": bar.open,
                    "stop_price": round(bar.open * (1.0 - cfg.stop_distance_pct), 4),
                    "hold_sessions": 0,
                }

        # 4. Intraday stop checks.
        for sym in sorted(list(positions)):
            if sym in exited_today:
                continue
            bar = bar_lookup.get((sym, d))
            if bar is None:
                continue
            stop_price = float(positions[sym]["stop_price"])
            if bar.low <= stop_price:
                pos = positions.pop(sym)
                _record_fill(
                    symbol=sym,
                    side="SELL",
                    signal_date=session_dates[idx - 1] if idx > 0 else date(d.year, d.month, max(1, d.day - 1)),
                    execution_date=d,
                    qty=int(pos["qty"]),
                    price=stop_price,
                    exit_type="STOP_LOSS",
                    reason=f"Intraday low ₹{bar.low:.2f} touched stop ₹{stop_price:.2f}.",
                )
                pending_sells.pop(sym, None)
                exited_today.add(sym)

        # 5. Mark-to-market equity & drawdown halt check.
        for sym in ordered_by_sym:
            bar = bar_lookup.get((sym, d))
            if bar is not None:
                last_known_close[sym] = bar.close

        holdings_value = sum(
            int(pos["qty"]) * last_known_close.get(sym, float(pos["entry_price"]))
            for sym, pos in positions.items()
        )
        equity_close = cash + holdings_value
        if equity_close > peak_equity:
            peak_equity = equity_close
        drawdown = (peak_equity - equity_close) / peak_equity if peak_equity > 0 else 0.0
        if drawdown > max_drawdown:
            max_drawdown = drawdown

        equity_curve.append(
            EquityCurvePoint(
                session_date=d,
                cash_inr=round(cash, 2),
                holdings_inr=round(holdings_value, 2),
                equity_inr=round(equity_close, 2),
                peak_equity_inr=round(peak_equity, 2),
                drawdown=round(drawdown, 6),
            )
        )

        if not halted and drawdown >= cfg.max_drawdown_halt:
            halted = True
            pending_buys.clear()
            for sym in sorted(positions):
                pending_sells[sym] = (d, "Queued forced liquidation after permanent drawdown halt.")
            continue

        if halted or idx == len(session_dates) - 1:
            continue

        # 6. End-of-day S3 signals for open positions and competing BUYs.
        buy_candidates: list[ScanCandidate] = []
        score_deltas: dict[str, float] = {}
        current_scores: dict[str, float] = {}
        causal_bench = [b for b in benchmark_bars if b.session_date <= d]

        for sym in sorted(ordered_by_sym):
            bar = bar_lookup.get((sym, d))
            if bar is None:
                continue
            hist = [b for b in ordered_by_sym[sym] if b.session_date <= d]
            score = compute_s3_daily_score(
                sym,
                hist,
                causal_bench,
                d,
                excluded_factor=excluded_factor,
                buy_threshold=buy_threshold,
            )
            if score.composite_score is not None:
                current_scores[sym] = score.composite_score
                prev_sc = prev_composite_scores.get(sym)
                if prev_sc is not None:
                    score_deltas[sym] = round(score.composite_score - prev_sc, 6)
            if sym in positions:
                positions[sym]["hold_sessions"] = int(positions[sym]["hold_sessions"]) + 1
                if int(positions[sym]["hold_sessions"]) >= cfg.max_hold_sessions:
                    pending_sells[sym] = (d, f"Max hold expiry ({cfg.max_hold_sessions} sessions) reached.")
                elif score.composite_score is not None and score.composite_score <= 0.0:
                    pending_sells[sym] = (d, f"Score weakened to {score.composite_score:+.4f} <= 0.00.")
            elif sym not in exited_today and score.eligible and score.signal == "BUY":
                pos_votes = sum(1 for f in score.factors if f.score is not None and f.score > 0.0)
                tot_votes = sum(1 for f in score.factors if f.score is not None)
                buy_candidates.append(
                    ScanCandidate(
                        rank=1,
                        symbol=sym,
                        decision_id=f"pf-{d.isoformat()}-{sym}",
                        as_of_date=d,
                        eligible=True,
                        signal="BUY",
                        composite_score=score.composite_score,
                        positive_votes=pos_votes,
                        total_votes=tot_votes,
                        close_inr=bar.close,
                        existing_qty=0,
                        reason=score.reason,
                    )
                )

        prev_composite_scores.update(current_scores)

        if buy_candidates:
            if tie_break == "one_day_score_change":
                buy_candidates.sort(
                    key=lambda c: (
                        -(c.composite_score or -1e9),
                        -score_deltas.get(c.symbol, 0.0),
                        c.symbol,
                    )
                )
            else:
                buy_candidates.sort(
                    key=lambda c: (-(c.composite_score or -1e9), c.symbol)
                )
            ranked = [c.model_copy(update={"rank": i + 1}) for i, c in enumerate(buy_candidates)]
            allocs, _ = allocate_equal_weight_buys(
                ranked,
                available_cash_inr=cash,
                equity_inr=equity_close,
                config=cfg,
                existing_positions={sym: int(p["qty"]) for sym, p in positions.items()},
            )
            last_allocations = allocs
            for a in allocs:
                if a.status in ("FUNDED", "PARTIAL") and a.planned_qty > 0:
                    pending_buys[a.symbol] = (d, a.planned_qty, a.reason)

    # Terminal session liquidation so ending cash reconciles cleanly.
    last_day = session_dates[-1]
    prev_day = session_dates[-2] if len(session_dates) > 1 else date(
        last_day.year, last_day.month, max(1, last_day.day - 1)
    )
    for sym in sorted(list(positions)):
        pos = positions.pop(sym)
        bar = bar_lookup.get((sym, last_day))
        close_px = bar.close if bar is not None else last_known_close.get(sym, float(pos["entry_price"]))
        _record_fill(
            symbol=sym,
            side="SELL",
            signal_date=prev_day,
            execution_date=last_day,
            qty=int(pos["qty"]),
            price=close_px,
            exit_type="TERMINAL_CLOSE",
            reason="Terminal session close at partition end.",
        )

    cash_from_fills = cfg.starting_equity_inr + sum(f.net_cash_flow_inr for f in fills)
    reconciled = abs(cash_from_fills - cash) < 0.10

    return PortfolioReplayResult(
        universe_id=universe_id,
        start_date=session_dates[0],
        end_date=session_dates[-1],
        symbols_evaluated=len(ordered_by_sym),
        missing_symbols=missing_symbols,
        starting_cash_inr=round(cfg.starting_equity_inr, 2),
        ending_cash_inr=round(cash, 2),
        total_costs_inr=round(total_costs, 2),
        net_pnl_inr=round(cash - cfg.starting_equity_inr, 2),
        peak_equity_inr=round(peak_equity, 2),
        max_drawdown=round(max_drawdown, 6),
        halted=halted,
        cash_reconciled=reconciled,
        allocations=tuple(last_allocations),
        fills=tuple(fills),
        equity_curve=tuple(equity_curve),
    )
