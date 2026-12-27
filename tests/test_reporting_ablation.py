"""Independently runnable tests for STR-007 factor ablation & offline judge demo."""

from __future__ import annotations

import json
import math
from datetime import date, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from stratium.api.app import create_app
from stratium.cli import main as cli_main
from stratium.core.errors import InvalidConfigError
from stratium.data.cache import MarketBar
from stratium.factors.s3_controls import FACTOR_KEYS, compute_s3_daily_score
from stratium.reporting.ablation import (
    build_ablation_fixture_report,
    list_ablation_trials,
    load_ablation_report,
    run_factor_ablation,
    save_ablation_report,
)
from streamlit_app import load_offline_demo_report


def _synthetic_bars(symbol: str, n_days: int = 260, drift: float = 0.002) -> list[MarketBar]:
    bars: list[MarketBar] = []
    d = date(2021, 1, 4)
    price = 100.0
    for i in range(n_days):
        while d.weekday() >= 5:
            d += timedelta(days=1)
        wave = 0.004 if i % 5 < 3 else -0.003
        price = max(10.0, price * (1.0 + drift + wave))
        bars.append(
            MarketBar(
                symbol=symbol,
                session_date=d,
                open=round(price * 0.998, 4),
                high=round(price * 1.01, 4),
                low=round(price * 0.99, 4),
                close=round(price, 4),
                volume=1_000_000.0 + (200_000.0 if i % 2 == 0 else -100_000.0),
            )
        )
        d += timedelta(days=1)
    return bars


def test_s3_renormalizes_weights_when_factor_excluded():
    stock = _synthetic_bars("TEST", n_days=220, drift=0.003)
    bench = _synthetic_bars("NIFTY50", n_days=220, drift=0.001)
    cutoff = stock[-1].session_date

    for excluded in FACTOR_KEYS:
        res = compute_s3_daily_score(
            "TEST", stock, bench, cutoff, excluded_factor=excluded, buy_threshold=0.50
        )
        weights = {f.key: f.weight for f in res.factors}
        assert weights[excluded] == 0.0
        assert all(math.isclose(w, 0.25) for k, w in weights.items() if k != excluded)
        assert math.isclose(sum(weights.values()), 1.0, rel_tol=1e-9)
        assert res.buy_threshold == 0.50


def test_s3_rejects_invalid_exclusion_or_threshold():
    stock = _synthetic_bars("TEST", n_days=210)
    bench = _synthetic_bars("NIFTY50", n_days=210)
    with pytest.raises(InvalidConfigError):
        compute_s3_daily_score("TEST", stock, bench, stock[-1].session_date, excluded_factor="bogus")
    with pytest.raises(InvalidConfigError):
        compute_s3_daily_score("TEST", stock, bench, stock[-1].session_date, buy_threshold=1.5)


def test_fixture_preserves_all_five_outcomes_including_weaker_and_failed():
    report = build_ablation_fixture_report(before_threshold=0.60, after_threshold=0.70)
    assert len(report.variants) == 5
    outcomes = {v.outcome for v in report.variants}
    assert "WEAKER" in outcomes
    assert "FAILED" in outcomes
    assert report.offline_ready is True
    assert report.requires_api_key is False
    assert report.threshold_comparison is not None
    assert report.threshold_comparison.before_threshold == 0.60
    assert report.threshold_comparison.after_threshold == 0.70
    trace_outcomes = {t.outcome for t in report.evidence_traces}
    assert "LOSING_TRADE" in trace_outcomes
    assert "SKIPPED_VETO" in trace_outcomes


def test_run_ablation_and_persist_multiple_trials(tmp_path: Path):
    uni = {
        "ALPHA": _synthetic_bars("ALPHA", n_days=250, drift=0.0025),
        "BETA": _synthetic_bars("BETA", n_days=250, drift=0.001),
    }
    bench = _synthetic_bars("NIFTY50", n_days=250, drift=0.0015)
    start = uni["ALPHA"][205].session_date
    end = uni["ALPHA"][-1].session_date

    r1 = run_factor_ablation(
        uni, bench, start_date=start, end_date=end, buy_threshold=0.40, after_threshold=0.70
    )
    assert len(r1.variants) == 5
    assert r1.threshold_comparison is not None
    assert all(math.isclose(sum(v.weights.values()), 1.0, rel_tol=1e-9) for v in r1.variants)
    p1 = save_ablation_report(r1, base_dir=tmp_path)
    assert p1.is_file()

    # Repeat on identical dates with a different threshold -> both trials retained.
    r2 = run_factor_ablation(
        uni, bench, start_date=start, end_date=end, buy_threshold=0.60, after_threshold=0.80
    )
    save_ablation_report(r2, base_dir=tmp_path)

    trials = list_ablation_trials(base_dir=tmp_path)
    assert len(trials) == 2
    latest = load_ablation_report(base_dir=tmp_path)
    assert latest.trial_id == r2.trial_id


def test_streamlit_offline_loader_works_without_api_key(tmp_path: Path):
    report, origin = load_offline_demo_report(ablations_dir=tmp_path, after_threshold=0.75)
    assert origin == "FIXTURE_FALLBACK"
    assert len(report.variants) == 5
    assert report.requires_api_key is False

    fx = build_ablation_fixture_report(after_threshold=0.65)
    save_ablation_report(fx, base_dir=tmp_path)
    cached, origin2 = load_offline_demo_report(ablations_dir=tmp_path)
    assert origin2 == "CACHED_DEV"
    assert cached.trial_id == fx.trial_id


def test_cli_ablation_fixture_and_show(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    rc = cli_main(["ablation", "fixture", "--json", "--after-threshold", "0.75"])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert len(payload["variants"]) == 5
    assert payload["threshold_comparison"]["after_threshold"] == 0.75

    fx = build_ablation_fixture_report()
    save_ablation_report(fx, base_dir=tmp_path)
    rc2 = cli_main(["ablation", "show", "--ablations-dir", str(tmp_path)])
    assert rc2 == 0
    out2 = capsys.readouterr().out
    assert "FAILED" in out2
    assert "WEAKER" in out2


def test_api_ablation_endpoints_serve_same_report(tmp_path: Path):
    fx = build_ablation_fixture_report(before_threshold=0.60, after_threshold=0.70)
    save_ablation_report(fx, base_dir=tmp_path)

    client = TestClient(create_app(runs_dir=tmp_path / "runs", ablations_dir=tmp_path))
    r_fx = client.get("/api/v1/reports/ablation/fixture?after_threshold=0.70")
    assert r_fx.status_code == 200
    assert len(r_fx.json()["variants"]) == 5

    r_cached = client.get("/api/v1/reports/ablation?threshold=0.60&after_threshold=0.70")
    assert r_cached.status_code == 200
    assert r_cached.json()["checksum"] == fx.checksum

    r_trials = client.get("/api/v1/reports/ablation/trials")
    assert r_trials.status_code == 200
    assert len(r_trials.json()) == 1

    r_missing = client.get("/api/v1/reports/ablation?trial_id=does-not-exist")
    assert r_missing.status_code == 404
