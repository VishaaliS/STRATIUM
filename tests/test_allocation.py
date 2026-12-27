"""Tests for STR-017 portfolio allocation comparison, E4 optimizer, and E5 isolation."""

from __future__ import annotations

from datetime import date

from fastapi.testclient import TestClient

from stratium.api.app import create_app
from stratium.portfolio.allocation import (
    AllocationCandidateInput,
    AllocationPolicyConfig,
    build_allocation_failure_fixture,
    build_allocation_success_fixture,
    compare_allocations,
)


def _orthogonal_series(scale: float) -> tuple[float, ...]:
    # Deterministic zero-mean sequence; second asset uses sign-alternated pairing for ~0 correlation.
    base = [1.0, -1.0, 1.0, -1.0, 1.0, -1.0, 1.0, -1.0, 1.0, -1.0, 1.0, -1.0] * 2
    return tuple(round(scale * x, 6) for x in base)


def test_two_stock_risk_parity_and_variance_contributions() -> None:
    s1 = _orthogonal_series(0.01)
    # Orthogonal pattern over pairs so sample covariance is exactly 0.
    s2_raw = [1.0, 1.0, -1.0, -1.0] * 6
    s2 = tuple(round(0.02 * x, 6) for x in s2_raw)

    candidates = [
        AllocationCandidateInput(
            symbol="LOWVOL",
            sector="S1",
            price_inr=100.0,
            current_shares=0,
            expected_return_gross=0.015,
            uncertainty=0.005,
            stop_distance_inr=10.0,
            daily_returns=s1,
        ),
        AllocationCandidateInput(
            symbol="HIGHVOL",
            sector="S2",
            price_inr=100.0,
            current_shares=0,
            expected_return_gross=0.015,
            uncertainty=0.010,
            stop_distance_inr=20.0,
            daily_returns=s2,
        ),
    ]
    policy = AllocationPolicyConfig(
        equity_inr=100_000.0,
        horizon_sessions=1,
        min_history_sessions=10,
        stock_cap_pct=0.80,
        sector_cap_pct=0.80,
        max_invested_pct=0.90,
        one_way_cost_bps=10.0,
    )
    report = compare_allocations(
        candidates, policy, report_id="t-two-stock", as_of_date=date(2024, 6, 14)
    )
    rp = next(m for m in report.methods if m.method == "RISK_PARITY")
    assert rp.solver_status == "OPTIMAL"
    assert rp.constraints_verified_after_rounding is True
    assert abs(rp.weight_plus_cash_sum - 1.0) <= 1e-6

    by_sym = {a.symbol: a for a in rp.assets}
    # LOWVOL has half the vol of HIGHVOL -> ~2x weight under risk parity.
    assert by_sym["LOWVOL"].achieved_weight > by_sym["HIGHVOL"].achieved_weight * 1.8
    # Variance contribution shares should be nearly equal (~50% / ~50%).
    assert abs(by_sym["LOWVOL"].variance_contrib_share - 0.5) < 0.03
    assert abs(by_sym["HIGHVOL"].variance_contrib_share - 0.5) < 0.03


def test_insufficient_history_and_singular_covariance_fallbacks() -> None:
    short = (0.01, -0.01, 0.005)
    candidates = [
        AllocationCandidateInput(
            symbol="A",
            sector="S1",
            price_inr=100.0,
            expected_return_gross=0.01,
            uncertainty=0.01,
            stop_distance_inr=10.0,
            daily_returns=short,
        ),
        AllocationCandidateInput(
            symbol="B",
            sector="S2",
            price_inr=100.0,
            expected_return_gross=0.01,
            uncertainty=0.01,
            stop_distance_inr=10.0,
            daily_returns=short,
        ),
    ]
    policy = AllocationPolicyConfig(
        equity_inr=100_000.0, min_history_sessions=20, stock_cap_pct=0.50, sector_cap_pct=0.50
    )
    report = compare_allocations(
        candidates, policy, report_id="t-insuff", as_of_date=date(2024, 6, 14)
    )
    rp = next(m for m in report.methods if m.method == "RISK_PARITY")
    assert rp.insufficient_history is True
    assert rp.solver_status == "INSUFFICIENT_HISTORY_FALLBACK"
    assert rp.constraints_verified_after_rounding is True

    fail = build_allocation_failure_fixture()
    fail_rp = next(m for m in fail.methods if m.method == "RISK_PARITY")
    fail_e4 = next(m for m in fail.methods if m.method == "E4_CONSTRAINED")
    assert fail_rp.covariance_singular is True
    assert fail_rp.solver_status == "REGULARIZED_FALLBACK"
    assert fail_e4.solver_status == "INFEASIBLE_FALLBACK"
    assert fail_e4.invested_weight_achieved == 0.0
    assert fail_e4.cash_weight_achieved == 1.0


def test_e5_isolation_and_no_duplicate_fees() -> None:
    report = build_allocation_success_fixture()
    assert report.e5_isolation.duplicate_fee_check_ok is True
    assert report.e5_isolation.protective_exit_count == 1
    assert report.e5_isolation.blocked_trade_count >= 1
    assert report.e5_isolation.turnover_reduction_inr >= 0.0
    assert all(m.double_charge_check_ok for m in report.methods)
    assert all(m.constraints_verified_after_rounding for m in report.methods)
    assert all(abs(m.weight_plus_cash_sum - 1.0) <= 1e-6 for m in report.methods)
    assert all(m.cash_balance_inr >= -1e-6 for m in report.methods)

    # Confirm returns_are_net_of_cost=True does NOT double-charge turnover cost in objective.
    p_net = report.policy.model_copy(update={"returns_are_net_of_cost": True})
    cands = [
        AllocationCandidateInput(
            symbol="X",
            sector="IT",
            price_inr=1000.0,
            current_shares=0,
            expected_return_gross=0.02,
            uncertainty=0.01,
            stop_distance_inr=30.0,
            daily_returns=_orthogonal_series(0.01),
        )
    ]
    net_rep = compare_allocations(cands, p_net, report_id="t-net", as_of_date=date(2024, 6, 14))
    e4_net = next(m for m in net_rep.methods if m.method == "E4_CONSTRAINED")
    assert e4_net.double_charge_check_ok is True


def test_allocation_api_endpoint() -> None:
    client = TestClient(create_app())
    r_ok = client.get("/api/v1/allocation/fixture?mode=success")
    assert r_ok.status_code == 200
    body_ok = r_ok.json()
    assert body_ok["report_id"] == "fx-str-017-allocation-success"
    assert len(body_ok["methods"]) == 3

    r_fail = client.get("/api/v1/allocation/fixture?mode=failure")
    assert r_fail.status_code == 200
    body_fail = r_fail.json()
    assert body_fail["report_id"] == "fx-str-017-allocation-infeasible"
    e4_fail = next(m for m in body_fail["methods"] if m["method"] == "E4_CONSTRAINED")
    assert e4_fail["solver_status"] == "INFEASIBLE_FALLBACK"
