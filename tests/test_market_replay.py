"""Integration tests for STR-023 Market Replay engine, fixtures, CLI, and API."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from stratium.api.app import create_app
from stratium.cli import main as cli_main
from stratium.simulation import (
    build_market_replay_failure_fixture,
    build_market_replay_success_fixture,
    save_market_replay_report,
)


def test_success_fixture_causality_and_reconciliation() -> None:
    report = build_market_replay_success_fixture()
    assert report.is_synthetic is True
    assert report.data_available is True
    assert report.causality_verified is True
    assert report.all_claims_reconciled is True
    assert report.total_frames == len(report.frames) == 10

    for frame in report.frames:
        # No future fill or event may ever leak into an earlier frame.
        assert all(f.execution_date <= frame.session_date for f in frame.visible_fills)
        assert all(ev.session_date <= frame.session_date for ev in frame.visible_events)
        assert frame.cash_reconciled is True
        assert frame.holdings_value_inr is not None
        assert frame.equity_inr is not None
        assert abs((frame.cash_inr + frame.holdings_value_inr) - frame.equity_inr) < 0.05

        for dec in frame.decisions:
            assert dec.template_reconciled is True
            assert len(dec.factors) == 5
            factor_sum = sum(
                f.weighted_contribution for f in dec.factors if f.weighted_contribution is not None
            )
            assert dec.composite_score is not None
            assert abs(factor_sum - dec.composite_score) < 1e-3

    # Verify early frame (2022-12-01) has zero visible fills.
    assert len(report.frames[0].visible_fills) == 0

    # Verify partial allocation trace on 2022-12-02 for RELIANCE.
    day1_rel = next(d for d in report.frames[1].decisions if d.symbol == "RELIANCE")
    assert day1_rel.allocation_status == "PARTIAL"
    assert day1_rel.requested_qty == 100
    assert day1_rel.fill_qty == 60
    assert day1_rel.fill_id == "mr-fill-0002"
    assert "ENTRY_PARTIAL_CASH_CAP" in day1_rel.reason_ids

    # Verify S8 sector veto trace on 2022-12-05 for TCS (26% + 8% = 34% > 30%).
    day2_tcs = next(d for d in report.frames[2].decisions if d.symbol == "TCS")
    assert day2_tcs.raw_signal == "BUY"
    assert day2_tcs.final_action == "STAY_OUT"
    assert day2_tcs.allocation_status == "VETOED_RISK"
    assert day2_tcs.fill_id is None
    assert "RISK_SECTOR_CAP_30PCT" in day2_tcs.reason_ids
    assert any(not rc.passed and rc.binding for rc in day2_tcs.risk_checks)


def test_failure_fixture_is_honest_about_missing_bars() -> None:
    report = build_market_replay_failure_fixture()
    assert report.mode == "failure"
    assert report.is_synthetic is True
    assert report.data_available is False
    assert report.ending_equity_inr is None
    assert report.causality_verified is True
    assert report.all_claims_reconciled is True

    # Frame 1 has missing bars -> no fabricated fills or equity.
    gap_frame = report.frames[1]
    assert gap_frame.equity_inr is None
    assert gap_frame.frame_warning is not None
    assert len(gap_frame.visible_fills) == 0
    rel = next(d for d in gap_frame.decisions if d.symbol == "RELIANCE")
    assert rel.data_status == "MISSING_BAR"
    assert rel.raw_signal == "UNAVAILABLE"
    assert rel.final_action == "STAY_OUT"
    assert rel.fill_id is None
    assert "DATA_MISSING_OPEN_BAR" in rel.reason_ids


def test_save_and_cli_market_replay_fixture(tmp_path: Path, capsys) -> None:
    report = build_market_replay_success_fixture()
    saved = save_market_replay_report(report, directory=tmp_path)
    assert saved.exists()
    payload = json.loads(saved.read_text(encoding="utf-8"))
    assert payload["report_id"] == "fx-str-023-replay-success"

    rc = cli_main(
        [
            "market-replay",
            "fixture",
            "--mode",
            "failure",
            "--save",
            "--json",
            "--market-replay-dir",
            str(tmp_path),
        ]
    )
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["report_id"] == "fx-str-023-replay-failure"
    assert out["data_available"] is False


def test_api_market_replay_fixture_endpoint(tmp_path: Path) -> None:
    client = TestClient(create_app(runs_dir=tmp_path))

    res_ok = client.get("/api/v1/market-replay/fixture?mode=success")
    assert res_ok.status_code == 200
    data_ok = res_ok.json()
    assert data_ok["causality_verified"] is True
    assert data_ok["total_frames"] == 10

    res_fail = client.get("/api/v1/market-replay/fixture?mode=failure")
    assert res_fail.status_code == 200
    data_fail = res_fail.json()
    assert data_fail["data_available"] is False
    assert data_fail["ending_equity_inr"] is None

    res_bad = client.get("/api/v1/market-replay/fixture?mode=unknown")
    assert res_bad.status_code == 400
