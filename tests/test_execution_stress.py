"""Integration tests for STR-013 execution cost audit, constrained fills, and stress matrix."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from fastapi.testclient import TestClient

from stratium.api.app import create_app
from stratium.cli import main as cli_main
from stratium.simulation.execution_stress import (
    CostSchedule,
    build_execution_stress_failure_fixture,
    build_execution_stress_success_fixture,
    compute_fill_cost_breakdown,
    save_execution_stress_report,
)


def test_hand_invoice_buy_and_sell_rounding_no_duplicates() -> None:
    sch = CostSchedule()
    buy = compute_fill_cost_breakdown(
        fill_id="inv-buy-1",
        symbol="INFY",
        side="BUY",
        session_date=date(2022, 7, 4),
        quantity=100,
        raw_price_inr=2000.0,
        slippage_bps=0.0,
        schedule=sch,
    )
    # Notional = ₹200,000.00
    # Brokerage = min(20, 60) = 20.00
    # STT (BUY 0.10%) = 200.00
    # Exchange txn (0.00345%) = 6.90
    # SEBI (0.0001%) = 0.20
    # Stamp duty (BUY 0.015%) = 30.00
    # GST = 18% of (20.00 + 6.90 + 0.20 = 27.10) = 4.88
    # Total fees = 20.00 + 200.00 + 6.90 + 0.20 + 30.00 + 4.88 = 261.98
    assert buy.gross_notional_inr == 200000.00
    assert buy.brokerage_inr == 20.00
    assert buy.stt_inr == 200.00
    assert buy.exchange_txn_inr == 6.90
    assert buy.sebi_fee_inr == 0.20
    assert buy.stamp_duty_inr == 30.00
    assert buy.gst_inr == 4.88
    assert buy.total_fees_inr == 261.98
    assert buy.total_friction_inr == 261.98

    sell = compute_fill_cost_breakdown(
        fill_id="inv-sell-1",
        symbol="INFY",
        side="SELL",
        session_date=date(2022, 7, 18),
        quantity=100,
        raw_price_inr=2000.0,
        slippage_bps=0.0,
        schedule=sch,
    )
    # SELL: stamp duty MUST be 0.00!
    assert sell.stamp_duty_inr == 0.00
    assert sell.total_fees_inr == 231.98


def test_success_stress_matrix_isolation_and_lagged_partial_fill() -> None:
    report = build_execution_stress_success_fixture()
    assert report.isolation_verified is True
    assert report.hand_invoice_verified is True
    assert len(report.scenarios) == 6
    by_id = {s.scenario_id: s for s in report.scenarios}

    assert by_id["STANDARD"].filled_qty == 100
    assert by_id["STANDARD"].unfilled_qty == 0
    assert by_id["LOW_PARTICIPATION"].filled_qty == 30
    assert by_id["LOW_PARTICIPATION"].unfilled_qty == 70
    assert by_id["LOW_PARTICIPATION"].fills[0].status == "PARTIAL"
    assert by_id["DELAYED_ORDER"].fills[0].status == "DELAYED"
    assert by_id["VOLATILE_PERIOD"].fills[1].barrier_resolution == "ADVERSE_STOP_FIRST"
    assert by_id["DOUBLE_FEES"].total_fees_inr > by_id["STANDARD"].total_fees_inr
    assert by_id["TRIPLE_SLIPPAGE"].total_slippage_inr > by_id["STANDARD"].total_slippage_inr
    assert by_id["VOLATILE_PERIOD"].net_pnl_inr < by_id["STANDARD"].net_pnl_inr


def test_failure_fixture_cancelled_fill_and_dual_touch_ambiguity() -> None:
    report = build_execution_stress_failure_fixture()
    assert report.isolation_verified is True
    assert "LOW_LIQUIDITY_CANCELLED_RESIDUAL" in report.failure_flags
    assert "DUAL_TOUCH_ADVERSE_STOP_FIRST" in report.failure_flags
    by_id = {s.scenario_id: s for s in report.scenarios}

    assert by_id["LOW_PARTICIPATION"].filled_qty == 0
    assert by_id["LOW_PARTICIPATION"].unfilled_qty == 200
    assert by_id["LOW_PARTICIPATION"].fills[0].status == "CANCELLED"
    assert by_id["STANDARD"].fills[1].dual_touch_ambiguous is True
    assert by_id["STANDARD"].fills[1].barrier_resolution == "ADVERSE_STOP_FIRST"


def test_save_cli_and_api_stress_endpoints(tmp_path: Path, capsys) -> None:
    report = build_execution_stress_success_fixture()
    saved = save_execution_stress_report(report, base_dir=tmp_path)
    assert saved.exists()
    loaded = json.loads(saved.read_text(encoding="utf-8"))
    assert loaded["report_id"] == report.report_id

    rc = cli_main(["stress", "fixture", "--mode", "failure", "--stress-dir", str(tmp_path), "--save", "--json"])
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["report_id"] == "fx-str-013-adverse-fills"

    client = TestClient(create_app())
    r_ok = client.get("/api/v1/stress/fixture?mode=success")
    assert r_ok.status_code == 200
    assert r_ok.json()["report_id"] == "fx-str-013-stress-matrix"
    assert len(r_ok.json()["scenarios"]) == 6

    r_fail = client.get("/api/v1/stress/fixture?mode=failure")
    assert r_fail.status_code == 200
    assert r_fail.json()["report_id"] == "fx-str-013-adverse-fills"
