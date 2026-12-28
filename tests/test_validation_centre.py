"""Integration tests for STR-020 paired block bootstrap, E6/E7 interactions, and Validation Centre."""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from stratium.api.app import create_app
from stratium.core.errors import PartitionDeniedError
from stratium.research.validation_centre import (
    assert_sealed_report_locked,
    build_validation_failure_fixture,
    build_validation_success_fixture,
    paired_block_bootstrap,
    save_validation_report,
)


def test_paired_block_bootstrap_synchronizes_dates_and_reproduces() -> None:
    d0 = date(2023, 1, 2)
    a = {d0 + timedelta(days=i): 0.001 * ((i % 5) - 2) for i in range(60)}
    b = {d0 + timedelta(days=i): a[d0 + timedelta(days=i)] + 0.0002 for i in range(60)}
    # Unaligned extra date on series B must be dropped.
    b[date(2022, 12, 30)] = 0.5

    r1 = paired_block_bootstrap(
        a, b, comparison_label="A vs B", series_a_id="A", series_b_id="B", seed=42
    )
    r2 = paired_block_bootstrap(
        a, b, comparison_label="A vs B", series_a_id="A", series_b_id="B", seed=42
    )
    assert r1.n_shared_dates == 60
    assert r1.n_dropped_unaligned == 1
    assert r1.synchronized_resampling_verified is True
    assert r1.small_sample_warning is False
    assert r1 == r2
    assert [i.block_length for i in r1.intervals_by_block_length] == [5, 10, 20]


def test_small_sample_suppresses_conclusions_and_sealed_gate_blocks() -> None:
    fail_rep = build_validation_failure_fixture()
    assert fail_rep.paired_uncertainty.small_sample_warning is True
    assert fail_rep.paired_uncertainty.conclusion_suppressed is True
    assert fail_rep.selection_verdict == "INCONCLUSIVE_SMALL_SAMPLE"
    assert fail_rep.sealed_access_blocked is True
    assert any(e.status == "UNAVAILABLE" for e in fail_rep.evidence_registry)
    assert any(e.status == "LOCKED_SEALED" for e in fail_rep.evidence_registry)

    with pytest.raises(PartitionDeniedError):
        assert_sealed_report_locked(owner_released=False)


def test_success_fixture_retains_simpler_e1_and_persists(tmp_path: Path) -> None:
    ok_rep = build_validation_success_fixture()
    assert ok_rep.recommended_engine == "E1"
    assert ok_rep.selection_verdict == "RETAIN_SIMPLER_E1"
    assert ok_rep.sealed_access_blocked is True
    assert len(ok_rep.engine_comparison) >= 5
    assert len(ok_rep.interaction_matrix) >= 3

    saved = save_validation_report(ok_rep, out_dir=tmp_path)
    loaded = json.loads(saved.read_text())
    assert loaded["report_id"] == "fx-str-020-validation-success"
    assert loaded["recommended_engine"] == "E1"


def test_validation_api_fixture_and_sealed_403(tmp_path: Path) -> None:
    app = create_app(runs_dir=tmp_path / "runs")
    client = TestClient(app)

    r_ok = client.get("/api/v1/validation/fixture?mode=success")
    assert r_ok.status_code == 200
    assert r_ok.json()["report_id"] == "fx-str-020-validation-success"

    r_fail = client.get("/api/v1/validation/fixture?mode=failure")
    assert r_fail.status_code == 200
    assert r_fail.json()["paired_uncertainty"]["small_sample_warning"] is True

    r_sealed = client.get("/api/v1/validation/sealed")
    assert r_sealed.status_code == 403
