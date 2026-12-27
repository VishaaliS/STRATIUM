"""Integration and unit tests for STR-011 portfolio risk vetoes and Risk Centre."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from stratium.api.app import create_app
from stratium.cli import main as cli_main
from stratium.simulation import (
    build_risk_halt_fixture,
    build_risk_veto_fixture,
    compute_pairwise_correlation,
    evaluate_loss_gates,
    evaluate_order_risk_gate,
    save_risk_report,
)


def test_sector_veto_34_against_30_cap() -> None:
    d = date(2022, 6, 13)
    gate = evaluate_loss_gates(d, daily_loss_pct=0.0, weekly_loss_pct=0.0, drawdown_pct=0.0)
    chk = evaluate_order_risk_gate(
        check_id="t-sec",
        as_of_date=d,
        symbol="ICICIBANK",
        sector="Financials",
        proposed_weight=0.10,
        proposed_risk_pct=0.005,
        before_stock_weight=0.04,
        before_sector_weight=0.24,
        before_pending_risk_pct=0.005,
        available_cash_pct=0.50,
        gate_state=gate,
    )
    assert chk.outcome == "VETOED"
    assert chk.policy_rule == "SECTOR_CAP_EXCEEDED"
    assert chk.remaining_headroom_pct == pytest.approx(0.06)
    assert chk.after_sector_weight == pytest.approx(0.24)
    assert chk.logged_policy_agrees is True


def test_daily_weekly_resets_throttle_recovery_and_permanent_halt() -> None:
    d1 = date(2022, 6, 13)
    # Weekly pause resets on new week; throttle recovers when DD < 3%
    gs = evaluate_loss_gates(
        d1,
        daily_loss_pct=0.002,
        weekly_loss_pct=0.005,
        drawdown_pct=0.025,
        prev_daily_paused=True,
        prev_weekly_paused=True,
        prev_throttled=True,
        new_session=True,
        new_week=True,
        market_weak=True,
    )
    assert gs.daily_paused is False
    assert gs.weekly_paused is False
    assert gs.throttled is False
    assert gs.risk_multiplier == 1.0
    assert gs.required_cash_reserve_pct == 0.10
    actions = {(e.gate, e.action) for e in gs.events}
    assert ("WEEKLY_PAUSE", "RESET") in actions
    assert ("DRAWDOWN_THROTTLE", "RECOVERED") in actions
    assert ("DEFENSIVE_CASH", "ACTIVE") in actions

    # Permanent halt at >= 10% cannot be reset
    halted = evaluate_loss_gates(
        date(2022, 6, 20),
        daily_loss_pct=0.0,
        weekly_loss_pct=0.0,
        drawdown_pct=0.02,
        prev_halted=True,
        new_session=True,
        new_week=True,
    )
    assert halted.permanently_halted is True
    assert halted.risk_multiplier == 0.0


def test_missing_correlation_history_is_explicit() -> None:
    entry = compute_pairwise_correlation("NEWCO", [0.01, -0.01], "TCS", [0.02, -0.02], min_obs=20)
    assert entry.status == "INSUFFICIENT_HISTORY"
    assert entry.correlation is None
    assert entry.observations == 2


def test_fixtures_persistence_api_and_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    veto_fx = build_risk_veto_fixture()
    assert veto_fx.order_checks[0].outcome == "VETOED"
    assert veto_fx.order_checks[0].policy_rule == "SECTOR_CAP_EXCEEDED"
    assert veto_fx.order_checks[1].outcome == "CAPPED"
    assert veto_fx.order_checks[2].outcome == "APPROVED"

    halt_fx = build_risk_halt_fixture()
    assert halt_fx.gate_state.permanently_halted is True
    assert halt_fx.correlations[0].status == "INSUFFICIENT_HISTORY"

    saved = save_risk_report(veto_fx, base_dir=tmp_path)
    assert saved.is_file()

    client = TestClient(create_app(lab_dir=tmp_path))
    r_pol = client.get("/api/v1/risk/policy")
    assert r_pol.status_code == 200
    assert r_pol.json()["max_sector_weight"] == 0.30

    r_veto = client.get("/api/v1/risk/fixture?mode=veto")
    assert r_veto.status_code == 200
    assert r_veto.json()["order_checks"][0]["policy_rule"] == "SECTOR_CAP_EXCEEDED"

    r_halt = client.get("/api/v1/risk/fixture?mode=halt")
    assert r_halt.status_code == 200
    assert r_halt.json()["gate_state"]["permanently_halted"] is True

    assert cli_main(["risk", "fixture", "--mode", "veto", "--risk-dir", str(tmp_path), "--save"]) == 0
    out = capsys.readouterr().out
    assert "SECTOR_CAP_EXCEEDED" in out
    assert cli_main(["risk", "fixture", "--mode", "halt", "--json"]) == 0
    out_h = capsys.readouterr().out
    assert "INSUFFICIENT_HISTORY" in out_h
