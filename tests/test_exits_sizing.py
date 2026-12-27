"""Integration tests for STR-012 adaptive exits and volatility-based sizing."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from fastapi.testclient import TestClient

from stratium.api.app import create_app
from stratium.cli import main as cli_main
from stratium.simulation.exits_sizing import (
    build_exit_sizing_failure_fixture,
    build_exit_sizing_success_fixture,
    compute_sizing_attribution,
    default_variant_configs,
    save_exit_sizing_report,
)


def test_success_fixture_compares_durations_and_sizing() -> None:
    report = build_exit_sizing_success_fixture()
    by_id = {v.config.variant_id: v for v in report.variants}

    assert set(by_id) == {
        "fx-5-fixed-risk",
        "fx-10-fixed-risk",
        "fx-15-fixed-risk",
        "adaptive-fixed-risk",
        "fx-10-atr",
        "adaptive-atr",
    }
    assert by_id["fx-5-fixed-risk"].hold_sessions == 5
    assert by_id["fx-10-fixed-risk"].hold_sessions == 10
    assert by_id["fx-15-fixed-risk"].hold_sessions == 15
    assert by_id["adaptive-fixed-risk"].exit_type == "FACTOR_WEAKENING_EXIT"
    assert by_id["adaptive-fixed-risk"].hold_sessions == 6

    # Sizing held fixed across exit durations
    duration_deltas = [d for d in report.deltas if d.axis == "EXIT_DURATION"]
    assert len(duration_deltas) == 3
    for d in duration_deltas:
        assert d.shares_delta == 0
        assert "FIXED_RISK" in d.held_constant

    # Duration held fixed across sizing policies
    sizing_deltas = [d for d in report.deltas if d.axis == "SIZING_POLICY"]
    assert len(sizing_deltas) == 2
    for d in sizing_deltas:
        assert d.hold_sessions_delta == 0
        assert d.shares_delta > 0

    # ATR stop distance is tighter than fixed 5%, yielding more shares up to 15% cap
    assert by_id["fx-10-atr"].sizing.stop_distance_inr < by_id["fx-10-fixed-risk"].sizing.stop_distance_inr
    assert by_id["fx-10-atr"].sizing.approved_shares > by_id["fx-10-fixed-risk"].sizing.approved_shares
    assert by_id["fx-10-atr"].sizing.binding_constraint == "STOCK_CAP"
    assert by_id["fx-10-fixed-risk"].sizing.residual_budget_inr >= 0.0


def test_failure_fixture_stop_priority_missing_factors_and_reentry_ban() -> None:
    report = build_exit_sizing_failure_fixture()
    assert "MISSING_FACTOR_SCORES" in report.failure_flags
    assert "SAME_DAY_REENTRY_BLOCKED" in report.failure_flags
    for v in report.variants:
        assert v.stop_active_with_missing_factors is True
        assert v.same_day_reentry_blocked is True
        assert v.exit_type == "GAP_THROUGH_STOP"
        assert v.overshoot_inr > 0.0
        event_kinds = {e.event_kind for e in v.exit_events}
        assert "MISSING_FACTOR_STOP_ACTIVE" in event_kinds
        assert "SAME_DAY_REENTRY_BLOCKED" in event_kinds


def test_zero_affordable_shares_boundary() -> None:
    cfg = default_variant_configs()[1]  # FIXED_10 · FIXED_RISK
    sizing = compute_sizing_attribution(
        symbol="PAGEIND",
        entry_date=date(2022, 6, 6),
        entry_price_inr=12000.0,
        equity_inr=1_000_000.0,
        available_cash_inr=10_000.0,
        config=cfg,
        atr_inr=None,
    )
    assert sizing.approved_shares == 0
    assert sizing.binding_constraint == "ZERO_AFFORDABLE"
    assert sizing.residual_budget_inr == sizing.risk_budget_inr


def test_save_and_cli_exits_fixture(tmp_path: Path, capsys) -> None:
    report = build_exit_sizing_success_fixture()
    saved = save_exit_sizing_report(report, base_dir=tmp_path)
    assert saved.exists()
    loaded = json.loads(saved.read_text(encoding="utf-8"))
    assert loaded["report_id"] == report.report_id

    rc = cli_main(["exits", "fixture", "--mode", "failure", "--exits-dir", str(tmp_path), "--save", "--json"])
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["report_id"] == "fx-str-012-stop-priority-missing-factors"
    assert (tmp_path / "fx-str-012-stop-priority-missing-factors.json").exists()


def test_api_exits_sizing_endpoints() -> None:
    client = TestClient(create_app())
    res_ok = client.get("/api/v1/exits-sizing/fixture?mode=success")
    assert res_ok.status_code == 200
    assert res_ok.json()["report_id"] == "fx-str-012-adaptive-vs-fixed"
    assert len(res_ok.json()["variants"]) == 6

    res_fail = client.get("/api/v1/exits-sizing/fixture?mode=failure")
    assert res_fail.status_code == 200
    assert res_fail.json()["report_id"] == "fx-str-012-stop-priority-missing-factors"

    res_zero = client.get("/api/v1/exits-sizing/zero-shares-demo")
    assert res_zero.status_code == 200
    assert res_zero.json()["approved_shares"] == 0
    assert res_zero.json()["binding_constraint"] == "ZERO_AFFORDABLE"
