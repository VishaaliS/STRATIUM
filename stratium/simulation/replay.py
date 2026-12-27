"""Causal daily single-stock execution and protective-exit replay (SPEC.md §S5–S6).

Hard invariants:
- No same-close execution: a signal decided at close t executes no earlier than open t+1.
- No duplicate exits: mandatory/stop/expiry exits are deduplicated per session.
- Permanent account halt: once peak-to-trough drawdown >= max_drawdown_halt, pending
  entries are cancelled, any open position is queued for next executable liquidation,
  and no new entries are permitted for the rest of the run.
"""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from stratium import SCHEMA_VERSION
from stratium.core.errors import InvalidConfigError
from stratium.data.cache import MarketBar
from stratium.factors.s3_controls import compute_s3_daily_score
from stratium.simulation.risk import RiskConfig, size_position


class PendingOrder(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    order_id: str
    side: Literal["BUY", "SELL"]
    signal_date: date
    planned_qty: int = Field(gt=0)
    reason: str


class SimulatedFill(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    fill_id: str
    side: Literal["BUY", "SELL"]
    signal_date: date
    execution_date: date
    quantity: int = Field(gt=0)
    price_inr: float = Field(gt=0.0)
    cost_inr: float = Field(ge=0.0)
    net_cash_flow_inr: float
    exit_type: Literal["ENTRY", "SIGNAL_EXIT", "EXPIRY", "STOP_LOSS", "GAP_THROUGH_STOP", "HALT_LIQUIDATION", "TERMINAL_CLOSE"]
    overshoot_inr: float = 0.0
    reason: str


class RiskBreachEvent(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    session_date: date
    event_type: Literal["STOP_BREACH", "GAP_OVERSHOOT", "DRAWDOWN_HALT", "PENDING_CANCELLED"]
    peak_equity_inr: float
    observed_equity_inr: float
    drawdown: float
    overshoot_inr: float = 0.0
    detail: str


class TimelineEvent(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    session_date: date
    signal_date: date | None = None
    execution_date: date | None = None
    action: Literal[
        "BUY",
        "HOLD",
        "SELL",
        "STAY_OUT",
        "STOP_LOSS",
        "GAP_THROUGH_STOP",
        "HALT_TRIGGERED",
        "HALT_LIQUIDATION",
        "TERMINAL_CLOSE",
    ]
    qty: int = 0
    price_inr: float | None = None
    stop_price_inr: float | None = None
    cost_inr: float = 0.0
    overshoot_inr: float = 0.0
    equity_after_inr: float
    drawdown: float
    halted: bool
    reason: str


class PositionTimeline(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: str = SCHEMA_VERSION
    name: str
    symbol: str
    start_date: date
    end_date: date
    starting_cash_inr: float
    ending_cash_inr: float
    gross_pnl_inr: float
    total_costs_inr: float
    net_pnl_inr: float
    peak_equity_inr: float
    max_drawdown: float
    halted: bool
    fills: tuple[SimulatedFill, ...]
    risk_events: tuple[RiskBreachEvent, ...]
    timeline: tuple[TimelineEvent, ...]


def replay_single_stock(
    symbol: str,
    stock_bars: list[MarketBar],
    benchmark_bars: list[MarketBar],
    *,
    start_date: date | str,
    end_date: date | str,
    config: RiskConfig | None = None,
    name: str = "Single-stock S3 replay",
) -> PositionTimeline:
    """Run the S6 causal daily replay loop across [start_date, end_date]."""
    cfg = config or RiskConfig()
    s_date = start_date if isinstance(start_date, date) else date.fromisoformat(start_date)
    e_date = end_date if isinstance(end_date, date) else date.fromisoformat(end_date)
    if s_date > e_date:
        raise InvalidConfigError("start_date must be <= end_date.")

    ordered_stock = sorted(stock_bars, key=lambda b: b.session_date)
    eval_bars = [b for b in ordered_stock if s_date <= b.session_date <= e_date]
    if not eval_bars:
        raise InvalidConfigError(f"No {symbol.upper()} bars available in [{s_date}, {e_date}].")

    cash = cfg.starting_equity_inr
    qty = 0
    entry_price = 0.0
    stop_price: float | None = None
    hold_sessions = 0
    pending: PendingOrder | None = None
    halted = False
    peak_equity = cfg.starting_equity_inr
    max_drawdown = 0.0
    gross_pnl_total = 0.0
    total_costs = 0.0
    fills: list[SimulatedFill] = []
    risk_events: list[RiskBreachEvent] = []
    timeline: list[TimelineEvent] = []
    fill_seq = 0

    def _record_fill(
        *,
        side: Literal["BUY", "SELL"],
        signal_date: date,
        execution_date: date,
        fill_qty: int,
        price: float,
        exit_type: SimulatedFill.__annotations__["exit_type"],
        reason: str,
        overshoot_inr: float = 0.0,
    ) -> SimulatedFill:
        nonlocal cash, total_costs, gross_pnl_total, fill_seq
        if signal_date >= execution_date:
            raise InvalidConfigError(
                f"Same-close or backward execution rejected: signal_date={signal_date}, execution_date={execution_date}."
            )
        fill_seq += 1
        gross = fill_qty * price
        cost = gross * cfg.fee_rate
        total_costs += cost
        if side == "BUY":
            net_cf = -(gross + cost)
            cash += net_cf
        else:
            net_cf = gross - cost
            cash += net_cf
            gross_pnl_total += (price - entry_price) * fill_qty
        fill = SimulatedFill(
            fill_id=f"sim-fill-{fill_seq:03d}",
            side=side,
            signal_date=signal_date,
            execution_date=execution_date,
            quantity=fill_qty,
            price_inr=round(price, 4),
            cost_inr=round(cost, 4),
            net_cash_flow_inr=round(net_cf, 4),
            exit_type=exit_type,
            overshoot_inr=round(overshoot_inr, 4),
            reason=reason,
        )
        fills.append(fill)
        return fill

    for idx, bar in enumerate(eval_bars):
        d = bar.session_date
        exited_today = False

        # Step 2: Mandatory / queued SELL exits first (deduplicated).
        if pending is not None and pending.side == "SELL" and qty > 0:
            p = pending
            pending = None
            exit_kind: SimulatedFill.__annotations__["exit_type"] = (
                "HALT_LIQUIDATION"
                if halted
                else ("EXPIRY" if "expiry" in p.reason.lower() else "SIGNAL_EXIT")
            )
            fill = _record_fill(
                side="SELL",
                signal_date=p.signal_date,
                execution_date=d,
                fill_qty=qty,
                price=bar.open,
                exit_type=exit_kind,
                reason=p.reason,
            )
            sold_qty = qty
            qty = 0
            stop_price = None
            hold_sessions = 0
            exited_today = True
            eq = cash
            dd = max(0.0, (peak_equity - eq) / peak_equity) if peak_equity > 0 else 0.0
            timeline.append(
                TimelineEvent(
                    session_date=d,
                    signal_date=p.signal_date,
                    execution_date=d,
                    action="HALT_LIQUIDATION" if halted else "SELL",
                    qty=sold_qty,
                    price_inr=round(bar.open, 4),
                    cost_inr=round(fill.cost_inr, 2),
                    equity_after_inr=round(eq, 2),
                    drawdown=round(dd, 6),
                    halted=halted,
                    reason=p.reason,
                )
            )
        elif qty > 0 and stop_price is not None and bar.open <= stop_price:
            # Overnight gap through stop: fill at open with overshoot recorded.
            overshoot = max(0.0, (stop_price - bar.open) * qty)
            fill = _record_fill(
                side="SELL",
                signal_date=d if idx == 0 else eval_bars[idx - 1].session_date,
                execution_date=d,
                fill_qty=qty,
                price=bar.open,
                exit_type="GAP_THROUGH_STOP",
                reason=f"Gap through stop ₹{stop_price:.2f} at open ₹{bar.open:.2f}.",
                overshoot_inr=overshoot,
            )
            sold_qty = qty
            old_stop = stop_price
            qty = 0
            stop_price = None
            hold_sessions = 0
            exited_today = True
            eq = cash
            dd = max(0.0, (peak_equity - eq) / peak_equity) if peak_equity > 0 else 0.0
            risk_events.append(
                RiskBreachEvent(
                    session_date=d,
                    event_type="GAP_OVERSHOOT",
                    peak_equity_inr=round(peak_equity, 2),
                    observed_equity_inr=round(eq, 2),
                    drawdown=round(dd, 6),
                    overshoot_inr=round(overshoot, 2),
                    detail=f"Opened ₹{bar.open:.2f} below stop ₹{old_stop:.2f}; overshoot ₹{overshoot:,.2f}.",
                )
            )
            timeline.append(
                TimelineEvent(
                    session_date=d,
                    signal_date=eval_bars[idx - 1].session_date if idx > 0 else None,
                    execution_date=d,
                    action="GAP_THROUGH_STOP",
                    qty=sold_qty,
                    price_inr=round(bar.open, 4),
                    stop_price_inr=round(old_stop, 4),
                    cost_inr=round(fill.cost_inr, 2),
                    overshoot_inr=round(overshoot, 2),
                    equity_after_inr=round(eq, 2),
                    drawdown=round(dd, 6),
                    halted=halted,
                    reason=fill.reason,
                )
            )

        # Step 3: Execute queued BUY no earlier than next tradable open.
        if not halted and not exited_today and pending is not None and pending.side == "BUY" and qty == 0:
            p = pending
            pending = None
            stop_dist = bar.open * cfg.stop_distance_pct
            affordable = size_position(
                cash,
                bar.open,
                stop_dist,
                planned_loss_pct=cfg.planned_loss_pct,
                max_stock_weight=cfg.max_stock_weight,
                fee_rate=cfg.fee_rate,
                available_cash_inr=cash,
            )
            exec_qty = min(p.planned_qty, affordable)
            if exec_qty > 0:
                fill = _record_fill(
                    side="BUY",
                    signal_date=p.signal_date,
                    execution_date=d,
                    fill_qty=exec_qty,
                    price=bar.open,
                    exit_type="ENTRY",
                    reason=p.reason,
                )
                qty = exec_qty
                entry_price = bar.open
                stop_price = round(bar.open * (1.0 - cfg.stop_distance_pct), 4)
                hold_sessions = 0
                eq = cash + qty * bar.open
                dd = max(0.0, (peak_equity - eq) / peak_equity) if peak_equity > 0 else 0.0
                timeline.append(
                    TimelineEvent(
                        session_date=d,
                        signal_date=p.signal_date,
                        execution_date=d,
                        action="BUY",
                        qty=qty,
                        price_inr=round(bar.open, 4),
                        stop_price_inr=stop_price,
                        cost_inr=round(fill.cost_inr, 2),
                        equity_after_inr=round(eq, 2),
                        drawdown=round(dd, 6),
                        halted=halted,
                        reason=p.reason,
                    )
                )

        # Step 4: Intraday stop check (including entry day).
        if not exited_today and qty > 0 and stop_price is not None and bar.low <= stop_price:
            fill = _record_fill(
                side="SELL",
                signal_date=eval_bars[idx - 1].session_date if idx > 0 else d,
                execution_date=d,
                fill_qty=qty,
                price=stop_price,
                exit_type="STOP_LOSS",
                reason=f"Intraday low ₹{bar.low:.2f} touched stop ₹{stop_price:.2f}.",
            )
            sold_qty = qty
            old_stop = stop_price
            qty = 0
            stop_price = None
            hold_sessions = 0
            exited_today = True
            eq = cash
            dd = max(0.0, (peak_equity - eq) / peak_equity) if peak_equity > 0 else 0.0
            risk_events.append(
                RiskBreachEvent(
                    session_date=d,
                    event_type="STOP_BREACH",
                    peak_equity_inr=round(peak_equity, 2),
                    observed_equity_inr=round(eq, 2),
                    drawdown=round(dd, 6),
                    detail=f"Intraday low ₹{bar.low:.2f} hit stop ₹{old_stop:.2f}.",
                )
            )
            timeline.append(
                TimelineEvent(
                    session_date=d,
                    signal_date=eval_bars[idx - 1].session_date if idx > 0 else None,
                    execution_date=d,
                    action="STOP_LOSS",
                    qty=sold_qty,
                    price_inr=round(old_stop, 4),
                    stop_price_inr=round(old_stop, 4),
                    cost_inr=round(fill.cost_inr, 2),
                    equity_after_inr=round(eq, 2),
                    drawdown=round(dd, 6),
                    halted=halted,
                    reason=fill.reason,
                )
            )

        # Step 5: Mark equity at close and check permanent drawdown halt.
        equity_close = cash + qty * bar.close
        if equity_close > peak_equity:
            peak_equity = equity_close
        drawdown = (peak_equity - equity_close) / peak_equity if peak_equity > 0 else 0.0
        if drawdown > max_drawdown:
            max_drawdown = drawdown

        if not halted and drawdown >= cfg.max_drawdown_halt:
            halted = True
            if pending is not None and pending.side == "BUY":
                risk_events.append(
                    RiskBreachEvent(
                        session_date=d,
                        event_type="PENDING_CANCELLED",
                        peak_equity_inr=round(peak_equity, 2),
                        observed_equity_inr=round(equity_close, 2),
                        drawdown=round(drawdown, 6),
                        detail=f"Cancelled pending BUY {pending.order_id} due to drawdown halt.",
                    )
                )
                pending = None
            risk_events.append(
                RiskBreachEvent(
                    session_date=d,
                    event_type="DRAWDOWN_HALT",
                    peak_equity_inr=round(peak_equity, 2),
                    observed_equity_inr=round(equity_close, 2),
                    drawdown=round(drawdown, 6),
                    detail=(
                        f"Permanent halt triggered: drawdown {drawdown:.2%} >= "
                        f"limit {cfg.max_drawdown_halt:.0%} from peak ₹{peak_equity:,.2f}."
                    ),
                )
            )
            if qty > 0:
                pending = PendingOrder(
                    order_id=f"halt-liq-{d.isoformat()}",
                    side="SELL",
                    signal_date=d,
                    planned_qty=qty,
                    reason="Queued forced liquidation after permanent drawdown halt.",
                )
            timeline.append(
                TimelineEvent(
                    session_date=d,
                    signal_date=d,
                    action="HALT_TRIGGERED",
                    qty=qty,
                    equity_after_inr=round(equity_close, 2),
                    drawdown=round(drawdown, 6),
                    halted=True,
                    reason=f"Drawdown {drawdown:.2%} reached {cfg.max_drawdown_halt:.0%} halt threshold.",
                )
            )
            continue

        # Step 6: Evaluate close signal for future session (never same-close fill).
        if halted or idx == len(eval_bars) - 1:
            continue

        score = compute_s3_daily_score(symbol, ordered_stock, benchmark_bars, d)
        if qty > 0:
            hold_sessions += 1
            if hold_sessions >= cfg.max_hold_sessions:
                pending = PendingOrder(
                    order_id=f"exp-{d.isoformat()}",
                    side="SELL",
                    signal_date=d,
                    planned_qty=qty,
                    reason=f"Max hold expiry ({cfg.max_hold_sessions} sessions) reached.",
                )
            elif score.composite_score is not None and score.composite_score <= 0.0:
                pending = PendingOrder(
                    order_id=f"sell-{d.isoformat()}",
                    side="SELL",
                    signal_date=d,
                    planned_qty=qty,
                    reason=f"Score weakened to {score.composite_score:+.4f} <= 0.00.",
                )
            else:
                timeline.append(
                    TimelineEvent(
                        session_date=d,
                        signal_date=d,
                        action="HOLD",
                        qty=qty,
                        price_inr=round(bar.close, 4),
                        stop_price_inr=stop_price,
                        equity_after_inr=round(equity_close, 2),
                        drawdown=round(drawdown, 6),
                        halted=halted,
                        reason=f"Position held (score {score.composite_score:+.4f} > 0).",
                    )
                ) if score.composite_score is not None else None
        elif not exited_today and score.signal == "BUY" and pending is None:
            stop_dist = bar.close * cfg.stop_distance_pct
            planned = size_position(
                equity_close,
                bar.close,
                stop_dist,
                planned_loss_pct=cfg.planned_loss_pct,
                max_stock_weight=cfg.max_stock_weight,
                fee_rate=cfg.fee_rate,
                available_cash_inr=cash,
            )
            if planned > 0:
                pending = PendingOrder(
                    order_id=f"buy-{d.isoformat()}",
                    side="BUY",
                    signal_date=d,
                    planned_qty=planned,
                    reason=f"S3 composite score {score.composite_score:+.4f} >= 0.60; queued for next open.",
                )

    # Terminal session close: liquidate open position cleanly so cash reconciles.
    if qty > 0:
        last_bar = eval_bars[-1]
        prev_date = eval_bars[-2].session_date if len(eval_bars) > 1 else date(
            last_bar.session_date.year, last_bar.session_date.month, max(1, last_bar.session_date.day - 1)
        )
        fill = _record_fill(
            side="SELL",
            signal_date=prev_date,
            execution_date=last_bar.session_date,
            fill_qty=qty,
            price=last_bar.close,
            exit_type="TERMINAL_CLOSE",
            reason="Terminal session close at partition end.",
        )
        sold_qty = qty
        qty = 0
        dd = max(0.0, (peak_equity - cash) / peak_equity) if peak_equity > 0 else 0.0
        timeline.append(
            TimelineEvent(
                session_date=last_bar.session_date,
                execution_date=last_bar.session_date,
                action="TERMINAL_CLOSE",
                qty=sold_qty,
                price_inr=round(last_bar.close, 4),
                cost_inr=round(fill.cost_inr, 2),
                equity_after_inr=round(cash, 2),
                drawdown=round(dd, 6),
                halted=halted,
                reason="Terminal session close at partition end.",
            )
        )

    net_pnl = cash - cfg.starting_equity_inr
    return PositionTimeline(
        name=name,
        symbol=symbol.upper(),
        start_date=eval_bars[0].session_date,
        end_date=eval_bars[-1].session_date,
        starting_cash_inr=round(cfg.starting_equity_inr, 2),
        ending_cash_inr=round(cash, 2),
        gross_pnl_inr=round(gross_pnl_total, 2),
        total_costs_inr=round(total_costs, 2),
        net_pnl_inr=round(net_pnl, 2),
        peak_equity_inr=round(peak_equity, 2),
        max_drawdown=round(max_drawdown, 6),
        halted=halted,
        fills=tuple(fills),
        risk_events=tuple(risk_events),
        timeline=tuple(timeline),
    )
