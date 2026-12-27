"""Independently runnable integration tests for STR-005 portfolio scanner and replay."""

from datetime import date

import pytest

from stratium.core.errors import PartitionDeniedError
from stratium.data.exposure import WARMUP_START
from stratium.portfolio import (
    build_competing_buys_fixture,
    load_fixed_universe_bars,
    replay_fixed_universe,
    scan_session,
)
from stratium.simulation.risk import RiskConfig


def test_competing_buys_fixture_is_deterministic_and_excludes_missing() -> None:
    fx = build_competing_buys_fixture()
    allocs = {a["symbol"]: a for a in fx["allocations"]}  # type: ignore[union-attr]
    # Exact tie between BETA and GAMMA breaks alphabetically; BETA is funded before GAMMA.
    assert allocs["ALPHA"]["rank"] == 1
    assert allocs["BETA"]["rank"] == 2
    assert allocs["GAMMA"]["rank"] == 3
    assert allocs["ALPHA"]["status"] == "FUNDED"
    assert allocs["ALPHA"]["planned_qty"] == 9
    assert allocs["BETA"]["status"] == "FUNDED"
    assert allocs["BETA"]["planned_qty"] == 9
    assert allocs["GAMMA"]["status"] == "PARTIAL"
    assert allocs["GAMMA"]["planned_qty"] == 1
    assert allocs["MISSINGCO"]["status"] == "SKIPPED_MISSING_HISTORY"
    assert fx["remaining_cash_inr"] == pytest.approx(981.0)


def test_sealed_date_rejected_before_loading_fixed_universe() -> None:
    with pytest.raises(PartitionDeniedError, match="No held-out values were loaded"):
        load_fixed_universe_bars(WARMUP_START, "2023-01-05")


def test_scan_session_has_no_future_rank_leak() -> None:
    target = date(2022, 6, 30)
    syms = ["INFY", "TCS", "RELIANCE", "HDFCBANK", "ICICIBANK"]
    snap_cut, bars_cut, bench_cut = load_fixed_universe_bars(WARMUP_START, target, symbols=syms)
    snap_full, bars_full, bench_full = load_fixed_universe_bars(
        WARMUP_START, date(2022, 12, 30), symbols=syms
    )

    scan_cut = scan_session(
        target, bars_cut, bench_cut, universe_id=snap_cut.universe_id
    )
    scan_full = scan_session(
        target, bars_full, bench_full, universe_id=snap_full.universe_id
    )
    assert [(c.rank, c.symbol, c.signal, c.composite_score) for c in scan_cut.candidates] == [
        (c.rank, c.symbol, c.signal, c.composite_score) for c in scan_full.candidates
    ]


def test_fixed_universe_replay_reconciles_cash_and_enforces_next_open() -> None:
    syms = ["INFY", "TCS", "RELIANCE", "HDFCBANK", "ICICIBANK"]
    snap, uni_bars, bench_bars = load_fixed_universe_bars(
        WARMUP_START, date(2022, 12, 30), symbols=syms
    )
    res = replay_fixed_universe(
        uni_bars,
        bench_bars,
        start_date=date(2022, 1, 3),
        end_date=date(2022, 12, 30),
        config=RiskConfig(),
        universe_id=snap.universe_id,
        missing_symbols=snap.missing_symbols,
    )
    assert res.cash_reconciled is True
    assert all(f.signal_date < f.execution_date for f in res.fills)
    cash_from_fills = res.starting_cash_inr + sum(f.net_cash_flow_inr for f in res.fills)
    assert cash_from_fills == pytest.approx(res.ending_cash_inr, abs=0.10)
    # No duplicate same-session fills for the same symbol+side.
    keys = [(f.symbol, f.side, f.execution_date) for f in res.fills]
    assert len(keys) == len(set(keys))
