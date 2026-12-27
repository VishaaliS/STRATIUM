"""Independently runnable tests for STR-008 Research Lab & simple controls."""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from stratium.api.app import create_app
from stratium.cli import main as cli_main
from stratium.core.errors import InvalidConfigError, PartitionDeniedError
from stratium.data.cache import MarketBar
from stratium.research.lab import (
    MAX_LAB_SYMBOLS,
    assert_control_executable,
    build_lab_comparison_fixture,
    compare_experiment_runs,
    list_allowed_configs,
    list_cached_comparisons,
    load_cached_comparison,
    run_controlled_comparison,
    save_comparison_report,
)


def _synthetic_bars(symbol: str, n_days: int = 250, drift: float = 0.002) -> list[MarketBar]:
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
                volume=1_000_000.0 + (150_000.0 if i % 2 == 0 else -50_000.0),
            )
        )
        d += timedelta(days=1)
    return bars


def test_allowlist_and_retrospective_control_guard():
    cfgs = list_allowed_configs()
    assert len(cfgs) >= 5
    fx = build_lab_comparison_fixture()
    retro = [c for c in fx.controls if c.retrospective]
    assert len(retro) == 1
    assert retro[0].executable is False
    with pytest.raises(InvalidConfigError, match="retrospective"):
        assert_control_executable(retro[0])


def test_rejects_arbitrary_config_sealed_dates_and_excessive_symbols():
    uni = {"ALPHA": _synthetic_bars("ALPHA", n_days=230)}
    bench = _synthetic_bars("NIFTY50", n_days=230)

    with pytest.raises(InvalidConfigError, match="not allowlisted"):
        run_controlled_comparison("arbitrary-cfg", "e1-base-t60", uni, bench)

    with pytest.raises(PartitionDeniedError):
        run_controlled_comparison(
            "e1-base-t60",
            "e1-strict-t70",
            uni,
            bench,
            start_date="2022-01-01",
            end_date="2024-06-01",
        )

    huge_uni = {f"SYM{i}": _synthetic_bars(f"SYM{i}", n_days=210) for i in range(MAX_LAB_SYMBOLS + 1)}
    with pytest.raises(InvalidConfigError, match="exceeds bounded"):
        run_controlled_comparison(
            "e1-base-t60",
            "e1-strict-t70",
            huge_uni,
            bench,
            start_date="2021-10-01",
            end_date="2021-12-01",
        )


def test_rejects_incompatible_pair_comparisons():
    fx = build_lab_comparison_fixture()
    bad_universe = fx.run_b.model_copy(update={"universe_id": "DIFFERENT-UNIVERSE"})
    with pytest.raises(InvalidConfigError, match="universe"):
        compare_experiment_runs(fx.run_a, bad_universe)

    bad_dates = fx.run_b.model_copy(update={"start_date": date(2021, 1, 1)})
    with pytest.raises(InvalidConfigError, match="date window"):
        compare_experiment_runs(fx.run_a, bad_dates)


def test_run_compare_reproduces_and_persists(tmp_path: Path):
    uni = {
        "ALPHA": _synthetic_bars("ALPHA", n_days=250, drift=0.0025),
        "BETA": _synthetic_bars("BETA", n_days=250, drift=0.0012),
    }
    bench = _synthetic_bars("NIFTY50", n_days=250, drift=0.0015)
    start = uni["ALPHA"][205].session_date
    end = uni["ALPHA"][-1].session_date

    r1 = run_controlled_comparison(
        "e1-base-t60", "e1-strict-t70", uni, bench, start_date=start, end_date=end
    )
    r2 = run_controlled_comparison(
        "e1-base-t60", "e1-strict-t70", uni, bench, start_date=start, end_date=end
    )
    assert r1.checksum == r2.checksum
    assert len(r1.controls) == 4
    assert any(d.field == "buy_threshold" for d in r1.config_diff)

    save_comparison_report(r1, base_dir=tmp_path)
    loaded = load_cached_comparison(r1.pair_id, base_dir=tmp_path)
    assert loaded.checksum == r1.checksum
    assert len(list_cached_comparisons(base_dir=tmp_path)) == 1


def test_cli_lab_configs_and_fixture(capsys: pytest.CaptureFixture[str]):
    assert cli_main(["lab", "configs", "--json"]) == 0
    cfgs = json.loads(capsys.readouterr().out)
    assert any(c["config_id"] == "e1-base-t60" for c in cfgs)

    assert cli_main(["lab", "fixture", "--json"]) == 0
    fx = json.loads(capsys.readouterr().out)
    assert len(fx["controls"]) == 4
    assert any(c["retrospective"] for c in fx["controls"])


def test_api_lab_endpoints_and_guards(tmp_path: Path):
    fx = build_lab_comparison_fixture()
    save_comparison_report(fx, base_dir=tmp_path)
    client = TestClient(create_app(runs_dir=tmp_path / "runs", lab_dir=tmp_path))

    assert client.get("/api/v1/lab/configs").status_code == 200
    assert client.get("/api/v1/lab/fixture").status_code == 200
    r_list = client.get("/api/v1/lab/comparisons")
    assert r_list.status_code == 200
    assert len(r_list.json()) == 1

    assert client.get("/api/v1/lab/compare?config_a=hacked&config_b=e1-base-t60").status_code == 400
    assert (
        client.get("/api/v1/lab/compare?config_a=e1-base-t60&config_b=e1-strict-t70&start=2022-01-01&end=2024-12-31").status_code
        == 403
    )
    assert client.get("/api/v1/lab/compare?pair_id=missing-pair").status_code == 404
