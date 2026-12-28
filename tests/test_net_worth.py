"""Integration and invariant tests for STR-021 net worth, flow Sankey and dividend income."""

from __future__ import annotations

from datetime import date

import pytest
from fastapi.testclient import TestClient

from stratium.api.app import create_app
from stratium.core.errors import InvalidConfigError
from stratium.reporting.net_worth import (
    build_net_worth_failure_fixture,
    build_net_worth_report,
    build_net_worth_success_fixture,
)


def test_success_fixture_reconciles_equity_flow_and_dividends() -> None:
    report = build_net_worth_success_fixture()

    assert report.mode == "success"
    assert report.partition == "SYNTHETIC"
    assert len(report.series) >= 80
    assert report.velocity_supported is True
    assert report.momentum_supported is True
    assert report.flow.reconciled is True
    assert report.flow.total_liabilities_inr == 0.0
    assert report.flow.total_assets_inr == report.flow.net_worth_inr
    assert report.flow.reconciliation_diff_inr <= 0.01

    # Every single session balances cash + holdings == equity
    for pt in report.series:
        assert abs((pt.cash_inr + pt.holdings_inr) - pt.equity_inr) <= 0.01
        assert abs(sum(h.market_value_inr for h in pt.holdings) - pt.holdings_inr) <= 0.01

    # Flow ribbons and sectors sum to net worth
    ribbon_sum = round(sum(r.amount_inr for r in report.flow.ribbons), 2)
    sector_sum = round(sum(s.amount_inr for s in report.flow.sector_totals), 2)
    assert abs(ribbon_sum - report.flow.net_worth_inr) <= 0.01
    assert abs(sector_sum - report.flow.net_worth_inr) <= 0.01

    # Dividend income reconciles to source rows and is strictly separate from realized gains
    assert report.income.availability_status == "AVAILABLE"
    assert report.income.reconciled_to_source_rows is True
    assert report.income.double_count_prevented is True
    source_sum = round(sum(r.net_amount_inr for r in report.income.source_rows), 2)
    assert report.income.total_dividends_inr == source_sum
    assert report.income.total_realized_gains_inr != report.income.total_dividends_inr

    # Confirmed zero month exists distinctly from unavailable
    zero_months = [m for m in report.income.by_month if m.status == "ZERO_CONFIRMED"]
    assert len(zero_months) >= 1
    assert zero_months[0].dividend_net_inr == 0.0


def test_as_of_slicing_never_exposes_later_holdings_or_dividends() -> None:
    report = build_net_worth_success_fixture(as_of_date=date(2022, 10, 14))

    holding_symbols = {h.symbol for h in report.selected_holdings}
    assert "RELIANCE" not in holding_symbols
    assert all(pt.session_date <= date(2022, 10, 14) for pt in report.series)
    assert all(
        "RELIANCE" not in {h.symbol for h in pt.holdings} for pt in report.series
    )
    assert all(r.session_date <= date(2022, 10, 14) for r in report.income.source_rows)
    assert "RELIANCE" not in {r.symbol for r in report.flow.ribbons}
    # Only the 2022-09-15 INFY dividend should be visible by 2022-10-14
    assert [r.symbol for r in report.income.source_rows] == ["INFY"]


def test_failure_fixture_marks_income_unavailable_not_zero() -> None:
    report = build_net_worth_failure_fixture()

    assert report.mode == "failure"
    assert report.flow.reconciled is True
    assert report.prior_comparison.supported is False
    assert report.momentum_supported is False
    assert report.income.availability_status == "UNAVAILABLE"
    assert report.income.total_dividends_inr is None
    assert report.income.unavailable_reason is not None
    assert all(m.status == "UNAVAILABLE" and m.dividend_net_inr is None for m in report.income.by_month)
    assert report.income.total_realized_gains_inr == -240.0


def test_invalid_date_ranges_and_mode_raise() -> None:
    with pytest.raises(InvalidConfigError):
        build_net_worth_report("unknown")  # type: ignore[arg-type]

    with pytest.raises(InvalidConfigError):
        build_net_worth_success_fixture(
            start_date=date(2022, 12, 1), as_of_date=date(2022, 11, 1)
        )

    with pytest.raises(InvalidConfigError):
        build_net_worth_success_fixture(as_of_date=date(2023, 1, 15))


def test_api_net_worth_fixture_routes() -> None:
    client = TestClient(create_app())

    ok = client.get("/api/v1/net-worth/fixture?mode=success&as_of_date=2022-10-14")
    assert ok.status_code == 200
    body = ok.json()
    assert body["flow"]["reconciled"] is True
    assert all(h["symbol"] != "RELIANCE" for h in body["selected_holdings"])

    fail = client.get("/api/v1/net-worth/fixture?mode=failure")
    assert fail.status_code == 200
    fail_body = fail.json()
    assert fail_body["income"]["availability_status"] == "UNAVAILABLE"
    assert fail_body["income"]["total_dividends_inr"] is None

    bad_mode = client.get("/api/v1/net-worth/fixture?mode=bogus")
    assert bad_mode.status_code == 400

    bad_dates = client.get(
        "/api/v1/net-worth/fixture?mode=success&start_date=2022-12-20&as_of_date=2022-11-01"
    )
    assert bad_dates.status_code == 400
