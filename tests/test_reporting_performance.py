"""Independently runnable integration tests for STR-006 E0 vs E1 performance reporting."""

from datetime import date

import pytest

from stratium.core.errors import InvalidConfigError
from stratium.data.exposure import WARMUP_START
from stratium.portfolio import load_fixed_universe_bars, replay_fixed_universe
from stratium.reporting import (
    build_e0_e1_report,
    build_performance_fixture_report,
    export_report_csv,
)


def test_fixture_reconciles_complete_no_trade_and_unrecovered_9pct_drawdown() -> None:
    report = build_performance_fixture_report()
    months = {m.year_month: m for m in report.monthly_rows}

    assert months["2022-01"].is_complete_month is True
    assert months["2022-02"].realized_sales == 0
    assert months["2022-02"].buy_fills == 0
    assert months["2022-03"].is_complete_month is False

    # SPEC minimum acceptance suite: fall from ₹110,000 to ₹100,100 = 9.00% drawdown
    assert report.drawdown_episode.peak_equity_inr == 110_000.0
    assert report.drawdown_episode.trough_equity_inr == 100_100.0
    assert report.drawdown_episode.max_drawdown == pytest.approx(0.09, abs=1e-6)
    assert report.drawdown_episode.recovered is False
    assert report.drawdown_episode.recovery_date is None

    # Zero closed trades -> win_rate and profit_factor safely undefined (None)
    assert report.win_rate is None
    assert report.profit_factor is None

    csv_text = export_report_csv(report)
    assert "2022-01" in csv_text
    assert "2022-02" in csv_text
    assert "2022-03" in csv_text


def test_e0_e1_report_enforces_two_year_minimum_and_aligns_benchmark() -> None:
    syms = ["INFY", "TCS", "RELIANCE", "HDFCBANK", "ICICIBANK"]
    snap, uni_bars, bench_bars = load_fixed_universe_bars(
        WARMUP_START, date(2022, 12, 30), symbols=syms
    )

    short_replay = replay_fixed_universe(
        uni_bars,
        bench_bars,
        start_date=date(2022, 1, 3),
        end_date=date(2022, 12, 30),
        universe_id=snap.universe_id,
    )
    with pytest.raises(InvalidConfigError, match="2 years"):
        build_e0_e1_report(short_replay, bench_bars, require_two_years=True)

    full_replay = replay_fixed_universe(
        uni_bars,
        bench_bars,
        start_date=date(2020, 1, 1),
        end_date=date(2022, 12, 30),
        universe_id=snap.universe_id,
    )
    report = build_e0_e1_report(full_replay, bench_bars, require_two_years=True)
    assert report.meets_two_year_minimum is True
    assert report.aligned_sessions == len(report.equity_curve)
    assert report.aligned_sessions > 700
    assert report.cash_reconciled is True
    assert len(report.annual_rows) == 3
    assert report.realized_sales == sum(m.realized_sales for m in report.monthly_rows)
