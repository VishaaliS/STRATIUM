"""Integration and unit tests for STR-009 flagship hypothesis evaluation."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from stratium.api.app import create_app
from stratium.cli import main as cli_main
from stratium.core.errors import InvalidConfigError, PartitionDeniedError
from stratium.data.exposure import WARMUP_START
from stratium.portfolio import load_fixed_universe_bars, replay_fixed_universe
from stratium.research import (
    STUDY_ID,
    build_flagship_success_fixture,
    build_flagship_zero_change_fixture,
    evaluate_flagship_hypothesis,
    get_preregistered_flagship_hypothesis,
    load_flagship_report,
    save_flagship_report,
)


def test_preregistered_hypothesis_records_prior_art_and_ordered_rejection() -> None:
    h = get_preregistered_flagship_hypothesis()
    assert h.hypothesis_id == "H-FLAG-01"
    assert len(h.prior_art) >= 3
    assert len(h.prior_evidence) >= 5
    assert any("DO_NOT_PROMOTE" == ev.prior_verdict for ev in h.prior_evidence)
    assert any("ordered" in ev.study.lower() for ev in h.prior_evidence)
    assert len(h.why_ordered_matching_cannot_promote) >= 4
    assert len(h.promotion_criteria) >= 4
    assert len(h.rejection_criteria) >= 2


def test_flagship_fixtures_success_and_zero_change() -> None:
    fx_ok = build_flagship_success_fixture()
    assert fx_ok.changed_decision_count == 2
    assert fx_ok.adverse_cases_count == 1
    assert fx_ok.exposure_matched is True
    assert fx_ok.verdict == "INCONCLUSIVE"
    assert "30-date" in fx_ok.explanation_30s or "30" in fx_ok.explanation_30s

    fx_zero = build_flagship_zero_change_fixture()
    assert fx_zero.changed_decision_count == 0
    assert fx_zero.changed_decisions == ()
    assert fx_zero.return_delta_10bps == 0.0
    assert fx_zero.verdict == "INCONCLUSIVE"
    assert "zero" in fx_zero.explanation_30s.lower()


def test_flagship_save_and_load_roundtrip(tmp_path: Path) -> None:
    fx = build_flagship_success_fixture()
    path = save_flagship_report(fx, base_dir=tmp_path)
    assert path.is_file()
    loaded = load_flagship_report(study_id=fx.study_id, base_dir=tmp_path)
    assert loaded.checksum == fx.checksum
    assert loaded.changed_decision_count == fx.changed_decision_count


def test_flagship_blocks_validation_partition_dates() -> None:
    _, uni_bars, bench_bars = load_fixed_universe_bars(
        WARMUP_START, "2022-12-30", symbols=["INFY", "TCS"]
    )
    with pytest.raises(PartitionDeniedError):
        evaluate_flagship_hypothesis(
            uni_bars,
            bench_bars,
            start_date="2023-01-01",
            end_date="2024-12-31",
            universe_id="TEST",
        )


def test_replay_rejects_invalid_tie_break() -> None:
    _, uni_bars, bench_bars = load_fixed_universe_bars(
        WARMUP_START, "2022-12-30", symbols=["INFY", "TCS"]
    )
    with pytest.raises(InvalidConfigError):
        replay_fixed_universe(
            uni_bars,
            bench_bars,
            start_date="2022-01-03",
            end_date="2022-03-31",
            tie_break="unknown_mode",  # type: ignore[arg-type]
        )


def test_flagship_live_development_run() -> None:
    snapshot, uni_bars, bench_bars = load_fixed_universe_bars(
        WARMUP_START,
        "2022-12-30",
        symbols=["INFY", "TCS", "RELIANCE", "HDFCBANK", "ICICIBANK"],
    )
    report = evaluate_flagship_hypothesis(
        uni_bars,
        bench_bars,
        start_date="2020-01-01",
        end_date="2022-12-30",
        universe_id=snapshot.universe_id,
    )
    assert report.study_id == STUDY_ID
    assert report.control_10bps.cash_reconciled is True
    assert report.candidate_10bps.cash_reconciled is True
    assert report.control_20bps.cash_reconciled is True
    assert report.candidate_20bps.cash_reconciled is True
    assert report.verdict in ("PROMOTE", "REJECT", "INCONCLUSIVE")
    assert report.changed_decision_count == len(report.changed_decisions)
    assert len(report.explanation_30s) > 40


def test_flagship_api_and_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    app = create_app(lab_dir=tmp_path)
    client = TestClient(app)

    r_ok = client.get("/api/v1/lab/flagship/fixture?mode=changed")
    assert r_ok.status_code == 200
    assert r_ok.json()["changed_decision_count"] == 2

    r_zero = client.get("/api/v1/lab/flagship/fixture?mode=zero_change")
    assert r_zero.status_code == 200
    assert r_zero.json()["changed_decision_count"] == 0

    r_blocked = client.get("/api/v1/lab/flagship?start=2023-01-01&end=2024-12-31")
    assert r_blocked.status_code == 403

    code = cli_main(["lab", "flagship", "--fixture", "--json"])
    assert code == 0
    out = capsys.readouterr().out
    assert "fx-str-009-changed-ties" in out

    code2 = cli_main(["lab", "flagship", "--zero-change"])
    assert code2 == 0
    out2 = capsys.readouterr().out
    assert "changed=0" in out2
