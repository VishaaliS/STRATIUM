"""Integration tests for STR-015 out-of-fold forecasts, calibration, and fallback."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from stratium.api.app import create_app
from stratium.cli import main as cli_main
from stratium.research.forecasts import (
    build_forecast_failure_fixture,
    build_forecast_success_fixture,
    save_forecast_report,
)


def test_success_fixture_fits_both_families_and_flags_unavailable_horizon() -> None:
    report = build_forecast_success_fixture()
    assert len(report.models) == 2
    lin, gb = report.models
    assert lin.train_count == gb.train_count == 40
    assert lin.eval_count == gb.eval_count == 20
    assert lin.seed == gb.seed == 42
    assert lin.fallback_active is False
    assert gb.fallback_active is False
    assert lin.brier_score is not None and 0.0 <= lin.brier_score <= 1.0
    assert lin.q10_pinball_loss is not None and lin.q10_pinball_loss >= 0.0
    assert lin.interval_coverage_pct is not None

    hz = {h.horizon_sessions: h for h in report.horizon_coverage}
    assert hz[10].status == "OK"
    assert hz[20].status == "UNAVAILABLE"
    assert hz[20].observed_coverage_pct is None
    assert "NOT probabilities" in report.score_is_not_probability_note


def test_failure_fixture_sparse_fold_fallback_without_eval_peeking() -> None:
    report = build_forecast_failure_fixture()
    assert "SPARSE_FOLD_FALLBACK_ACTIVE" in report.failure_flags
    for m in report.models:
        assert m.fallback_active is True
        assert m.train_count == 6
        assert m.mae_pct is None
        assert "SPARSE_FOLD_INSUFFICIENT_HISTORY" in (m.fallback_reason or "")
    for s in report.samples:
        assert s.fallback_active is True
        assert s.expected_net_return_pct == 0.0
        assert s.prob_positive == 0.50


def test_save_cli_and_api_forecasts_endpoints(tmp_path: Path, capsys) -> None:
    report = build_forecast_success_fixture()
    saved = save_forecast_report(report, base_dir=tmp_path)
    assert saved.exists()

    rc = cli_main(["forecasts", "fixture", "--mode", "failure", "--forecasts-dir", str(tmp_path), "--save", "--json"])
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["report_id"] == "fx-str-015-sparse-fallback"

    client = TestClient(create_app())
    r_ok = client.get("/api/v1/forecasts/fixture?mode=success")
    assert r_ok.status_code == 200
    assert r_ok.json()["report_id"] == "fx-str-015-oof-forecasts"

    r_fail = client.get("/api/v1/forecasts/fixture?mode=failure")
    assert r_fail.status_code == 200
    assert r_fail.json()["report_id"] == "fx-str-015-sparse-fallback"
