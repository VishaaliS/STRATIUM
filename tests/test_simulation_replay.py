"""Independently runnable integration tests for S5/S6 causal replay and fixtures."""

from datetime import date

import pytest

from stratium.data import WARMUP_START, query_permitted_bars
from stratium.simulation import (
    RiskConfig,
    build_s5_gap_overshoot_timeline,
    build_s5_halt_timeline,
    build_s5_round_trip_timeline,
    replay_single_stock,
)


def test_s5_round_trip_fixture_matches_hand_ledger() -> None:
    tl = build_s5_round_trip_timeline()
    assert tl.fills[0].quantity == 227
    assert tl.net_pnl_inr == pytest.approx(634.92)
    assert tl.total_costs_inr == pytest.approx(46.08)
    assert tl.ending_cash_inr == pytest.approx(100_634.92)
    # Distinct signal and fill dates (no same-close execution)
    for f in tl.fills:
        assert f.signal_date < f.execution_date


def test_s5_gap_overshoot_records_loss_beyond_stop() -> None:
    tl = build_s5_gap_overshoot_timeline()
    assert any(ev.event_type == "GAP_OVERSHOOT" and ev.overshoot_inr == 1589.0 for ev in tl.risk_events)
    assert tl.fills[1].exit_type == "GAP_THROUGH_STOP"
    assert tl.fills[1].price_inr == 88.0


def test_s5_permanent_halt_cancels_pending_and_liquidates() -> None:
    tl = build_s5_halt_timeline()
    assert tl.halted is True
    event_types = {ev.event_type for ev in tl.risk_events}
    assert "PENDING_CANCELLED" in event_types
    assert "DRAWDOWN_HALT" in event_types
    assert tl.fills[-1].exit_type == "HALT_LIQUIDATION"


def test_real_infy_replay_enforces_next_open_fills_and_reconciles_cash() -> None:
    stock = query_permitted_bars("INFY", WARMUP_START, "2022-12-30")
    bench = query_permitted_bars("NIFTY50", WARMUP_START, "2022-12-30")
    tl = replay_single_stock(
        "INFY",
        stock,
        bench,
        start_date=date(2017, 1, 1),
        end_date=date(2022, 12, 30),
        config=RiskConfig(),
    )
    assert len(tl.fills) > 0
    # Every single fill strictly satisfies signal_date < execution_date
    assert all(f.signal_date < f.execution_date for f in tl.fills)
    # Cash reconciliation from fill ledger equals reported ending cash
    cash_from_fills = tl.starting_cash_inr + sum(f.net_cash_flow_inr for f in tl.fills)
    assert cash_from_fills == pytest.approx(tl.ending_cash_inr, abs=0.05)
