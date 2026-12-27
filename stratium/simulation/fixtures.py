"""Deterministic S5/S6 fixtures required by STR-004."""

from __future__ import annotations

from datetime import date

from stratium.simulation.replay import (
    PositionTimeline,
    RiskBreachEvent,
    SimulatedFill,
    TimelineEvent,
)


def build_s5_round_trip_timeline() -> PositionTimeline:
    """SPEC.md exact fixture: 227 shares @ 100 -> 103, 0.1%/side -> INR 634.92 net."""
    buy_gross = 227 * 100.0
    buy_cost = buy_gross * 0.001
    sell_gross = 227 * 103.0
    sell_cost = sell_gross * 0.001
    net_pnl = (sell_gross - sell_cost) - (buy_gross + buy_cost)
    start_cash = 100_000.0
    end_cash = start_cash + net_pnl

    return PositionTimeline(
        name="S5 Round Trip (INR 634.92 net)",
        symbol="SYNTH_INFY",
        start_date=date(2022, 1, 3),
        end_date=date(2022, 1, 10),
        starting_cash_inr=start_cash,
        ending_cash_inr=round(end_cash, 2),
        gross_pnl_inr=round(sell_gross - buy_gross, 2),
        total_costs_inr=round(buy_cost + sell_cost, 2),
        net_pnl_inr=round(net_pnl, 2),
        peak_equity_inr=round(end_cash, 2),
        max_drawdown=0.0,
        halted=False,
        fills=(
            SimulatedFill(
                fill_id="rt-fill-001",
                side="BUY",
                signal_date=date(2022, 1, 3),
                execution_date=date(2022, 1, 4),
                quantity=227,
                price_inr=100.0,
                cost_inr=round(buy_cost, 2),
                net_cash_flow_inr=round(-(buy_gross + buy_cost), 2),
                exit_type="ENTRY",
                reason="S3 BUY at close 2022-01-03 filled next open 2022-01-04.",
            ),
            SimulatedFill(
                fill_id="rt-fill-002",
                side="SELL",
                signal_date=date(2022, 1, 7),
                execution_date=date(2022, 1, 10),
                quantity=227,
                price_inr=103.0,
                cost_inr=round(sell_cost, 2),
                net_cash_flow_inr=round(sell_gross - sell_cost, 2),
                exit_type="SIGNAL_EXIT",
                reason="Signal exit at close 2022-01-07 filled next open 2022-01-10.",
            ),
        ),
        risk_events=(),
        timeline=(
            TimelineEvent(
                session_date=date(2022, 1, 4),
                signal_date=date(2022, 1, 3),
                execution_date=date(2022, 1, 4),
                action="BUY",
                qty=227,
                price_inr=100.0,
                stop_price_inr=95.0,
                cost_inr=round(buy_cost, 2),
                equity_after_inr=round(start_cash - buy_cost, 2),
                drawdown=round(buy_cost / start_cash, 6),
                halted=False,
                reason="Entry filled next open (227 shares sized for ₹5/sh stop).",
            ),
            TimelineEvent(
                session_date=date(2022, 1, 6),
                signal_date=date(2022, 1, 6),
                action="HOLD",
                qty=227,
                price_inr=102.0,
                stop_price_inr=95.0,
                equity_after_inr=round(start_cash - buy_cost + 227 * 2.0, 2),
                drawdown=0.0,
                halted=False,
                reason="Composite score remained above 0; position held.",
            ),
            TimelineEvent(
                session_date=date(2022, 1, 10),
                signal_date=date(2022, 1, 7),
                execution_date=date(2022, 1, 10),
                action="SELL",
                qty=227,
                price_inr=103.0,
                cost_inr=round(sell_cost, 2),
                equity_after_inr=round(end_cash, 2),
                drawdown=0.0,
                halted=False,
                reason="Exit filled next open; net P&L INR 634.92 after INR 46.08 costs.",
            ),
        ),
    )


def build_s5_gap_overshoot_timeline() -> PositionTimeline:
    """227 shares @ 100, stop 95, overnight gap open at 88 -> INR 1,589.00 overshoot."""
    qty = 227
    buy_gross = qty * 100.0
    buy_cost = buy_gross * 0.001
    sell_gross = qty * 88.0
    sell_cost = sell_gross * 0.001
    overshoot = (95.0 - 88.0) * qty
    net_pnl = (sell_gross - sell_cost) - (buy_gross + buy_cost)
    start_cash = 100_000.0
    end_cash = start_cash + net_pnl
    dd = (start_cash - end_cash) / start_cash

    return PositionTimeline(
        name="Gap Through Stop (Overshoot)",
        symbol="SYNTH_GAP",
        start_date=date(2022, 2, 1),
        end_date=date(2022, 2, 3),
        starting_cash_inr=start_cash,
        ending_cash_inr=round(end_cash, 2),
        gross_pnl_inr=round(sell_gross - buy_gross, 2),
        total_costs_inr=round(buy_cost + sell_cost, 2),
        net_pnl_inr=round(net_pnl, 2),
        peak_equity_inr=start_cash,
        max_drawdown=round(dd, 6),
        halted=False,
        fills=(
            SimulatedFill(
                fill_id="gap-fill-001",
                side="BUY",
                signal_date=date(2022, 2, 1),
                execution_date=date(2022, 2, 2),
                quantity=qty,
                price_inr=100.0,
                cost_inr=round(buy_cost, 2),
                net_cash_flow_inr=round(-(buy_gross + buy_cost), 2),
                exit_type="ENTRY",
                reason="Entry filled next open with stop at INR 95.00.",
            ),
            SimulatedFill(
                fill_id="gap-fill-002",
                side="SELL",
                signal_date=date(2022, 2, 2),
                execution_date=date(2022, 2, 3),
                quantity=qty,
                price_inr=88.0,
                cost_inr=round(sell_cost, 2),
                net_cash_flow_inr=round(sell_gross - sell_cost, 2),
                exit_type="GAP_THROUGH_STOP",
                overshoot_inr=round(overshoot, 2),
                reason="Opened at INR 88.00 below stop INR 95.00; actual loss exceeds planned stop.",
            ),
        ),
        risk_events=(
            RiskBreachEvent(
                session_date=date(2022, 2, 3),
                event_type="GAP_OVERSHOOT",
                peak_equity_inr=start_cash,
                observed_equity_inr=round(end_cash, 2),
                drawdown=round(dd, 6),
                overshoot_inr=round(overshoot, 2),
                detail=f"Overnight gap below stop ₹95.00 filled at ₹88.00; overshoot ₹{overshoot:,.2f}.",
            ),
        ),
        timeline=(
            TimelineEvent(
                session_date=date(2022, 2, 2),
                signal_date=date(2022, 2, 1),
                execution_date=date(2022, 2, 2),
                action="BUY",
                qty=qty,
                price_inr=100.0,
                stop_price_inr=95.0,
                cost_inr=round(buy_cost, 2),
                equity_after_inr=round(start_cash - buy_cost, 2),
                drawdown=round(buy_cost / start_cash, 6),
                halted=False,
                reason="Entered 227 shares @ ₹100.00; protective stop ₹95.00.",
            ),
            TimelineEvent(
                session_date=date(2022, 2, 3),
                signal_date=date(2022, 2, 2),
                execution_date=date(2022, 2, 3),
                action="GAP_THROUGH_STOP",
                qty=qty,
                price_inr=88.0,
                stop_price_inr=95.0,
                cost_inr=round(sell_cost, 2),
                overshoot_inr=round(overshoot, 2),
                equity_after_inr=round(end_cash, 2),
                drawdown=round(dd, 6),
                halted=False,
                reason=f"Gap overshoot ₹{overshoot:,.2f} beyond stop ₹95.00.",
            ),
        ),
    )


def build_s5_halt_timeline() -> PositionTimeline:
    """Equity peaks at ₹110,000, drops to ₹98,000 (10.91% >= 10%) -> permanent halt."""
    peak = 110_000.0
    breach = 98_000.0
    dd = (peak - breach) / peak
    return PositionTimeline(
        name="Permanent Account Halt (10% Drawdown)",
        symbol="SYNTH_HALT",
        start_date=date(2022, 3, 1),
        end_date=date(2022, 3, 4),
        starting_cash_inr=100_000.0,
        ending_cash_inr=97_902.0,
        gross_pnl_inr=-2_000.0,
        total_costs_inr=98.0,
        net_pnl_inr=-2_098.0,
        peak_equity_inr=peak,
        max_drawdown=round((peak - 97_902.0) / peak, 6),
        halted=True,
        fills=(
            SimulatedFill(
                fill_id="halt-fill-001",
                side="SELL",
                signal_date=date(2022, 3, 3),
                execution_date=date(2022, 3, 4),
                quantity=200,
                price_inr=490.0,
                cost_inr=98.0,
                net_cash_flow_inr=97_902.0,
                exit_type="HALT_LIQUIDATION",
                reason="Forced liquidation at next open after permanent 10% drawdown halt.",
            ),
        ),
        risk_events=(
            RiskBreachEvent(
                session_date=date(2022, 3, 3),
                event_type="PENDING_CANCELLED",
                peak_equity_inr=peak,
                observed_equity_inr=breach,
                drawdown=round(dd, 6),
                detail="Cancelled pending BUY order due to permanent drawdown halt.",
            ),
            RiskBreachEvent(
                session_date=date(2022, 3, 3),
                event_type="DRAWDOWN_HALT",
                peak_equity_inr=peak,
                observed_equity_inr=breach,
                drawdown=round(dd, 6),
                detail="Drawdown 10.91% >= 10% limit from peak ₹1,10,000.00; account permanently halted.",
            ),
        ),
        timeline=(
            TimelineEvent(
                session_date=date(2022, 3, 2),
                action="HOLD",
                qty=200,
                price_inr=550.0,
                equity_after_inr=peak,
                drawdown=0.0,
                halted=False,
                reason="Account high-water mark reached (₹1,10,000.00).",
            ),
            TimelineEvent(
                session_date=date(2022, 3, 3),
                signal_date=date(2022, 3, 3),
                action="HALT_TRIGGERED",
                qty=200,
                price_inr=490.0,
                equity_after_inr=breach,
                drawdown=round(dd, 6),
                halted=True,
                reason="10% drawdown breached; pending entries cancelled, liquidation queued.",
            ),
            TimelineEvent(
                session_date=date(2022, 3, 4),
                signal_date=date(2022, 3, 3),
                execution_date=date(2022, 3, 4),
                action="HALT_LIQUIDATION",
                qty=200,
                price_inr=490.0,
                cost_inr=98.0,
                equity_after_inr=97_902.0,
                drawdown=round((peak - 97_902.0) / peak, 6),
                halted=True,
                reason="Liquidated at next open; account remains permanently halted.",
            ),
        ),
    )
