"""Integration and invariant tests for STR-022 target allocation view."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from stratium.api.app import create_app
from stratium.core.errors import InvalidConfigError
from stratium.portfolio.target_allocation import (
    build_target_allocation_failure_fixture,
    build_target_allocation_report,
    build_target_allocation_success_fixture,
)


def test_success_fixture_reconciles_summary_gauges_area_and_targets() -> None:
    report = build_target_allocation_success_fixture()

    assert report.mode == "success"
    assert report.targets_available is True
    assert report.allocator_policy == "EQUAL_WEIGHT"
    assert report.cash_reconciled is True
    assert report.area_reconciled is True
    assert report.reconciliation_diff_inr <= 0.01

    # Summary strip math
    assert abs((report.invested_value_inr + report.cash_balance_inr) - report.portfolio_value_inr) <= 0.01
    assert abs((report.invested_value_inr - report.book_cost_inr) - report.unrealized_pnl_inr) <= 0.01

    # Exactly 4 gauges with genuine NSE groupings and sum-to-total weights
    assert len(report.gauges) == 4
    assert [g.gauge_id for g in report.gauges] == ["holdings", "equity_cash", "risk_bands", "sectors"]
    assert report.gauges[0].single_account_fallback is True
    assert report.gauges[2].single_account_fallback is True
    for g in report.gauges:
        assert abs(g.total_amount_inr - report.portfolio_value_inr) <= 0.05
        assert abs(g.total_weight - 1.0) <= 0.002

    # Signed gaps and rupee deviations sum to zero when cash is included
    gap_sum = sum(h.weight_gap_pp or 0.0 for h in report.holdings) + (report.cash_gap_pp or 0.0)
    dev_sum = sum(h.deviation_inr or 0.0 for h in report.holdings) + (report.cash_deviation_inr or 0.0)
    assert abs(gap_sum) <= 0.05
    assert abs(dev_sum) <= 5.0
    assert report.target_weight_sum is not None
    assert abs(report.target_weight_sum - 1.0) <= 0.001


def test_failure_fixture_suppresses_unavailable_targets_without_zeroing() -> None:
    report = build_target_allocation_failure_fixture()

    assert report.mode == "failure"
    assert report.targets_available is False
    assert report.allocator_policy == "UNAVAILABLE"
    assert report.unavailable_targets_reason is not None
    assert report.target_weight_sum is None
    assert report.cash_target_weight is None
    assert report.cash_gap_pp is None
    assert report.cash_deviation_inr is None
    assert all(
        h.target_weight is None and h.weight_gap_pp is None and h.deviation_inr is None
        for h in report.holdings
    )
    # Actual weights, summary strip, and gauges remain valid
    assert report.cash_reconciled is True
    assert report.area_reconciled is True
    assert len(report.gauges) == 4


def test_invalid_mode_raises() -> None:
    with pytest.raises(InvalidConfigError):
        build_target_allocation_report("bogus")  # type: ignore[arg-type]


def test_api_allocation_view_routes() -> None:
    client = TestClient(create_app())

    ok = client.get("/api/v1/allocation-view/fixture?mode=success")
    assert ok.status_code == 200
    body = ok.json()
    assert len(body["gauges"]) == 4
    assert body["cash_reconciled"] is True
    assert body["area_reconciled"] is True

    fail = client.get("/api/v1/allocation-view/fixture?mode=failure")
    assert fail.status_code == 200
    fail_body = fail.json()
    assert fail_body["targets_available"] is False
    assert fail_body["cash_target_weight"] is None

    bad = client.get("/api/v1/allocation-view/fixture?mode=invalid")
    assert bad.status_code == 400
