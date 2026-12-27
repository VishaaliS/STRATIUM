"""Integration tests for STR-014 triple-barrier/hybrid labels and purged rolling folds."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from stratium.api.app import create_app
from stratium.cli import main as cli_main
from stratium.core.errors import PartitionDeniedError
from stratium.research.labels import (
    build_label_audit_failure_fixture,
    build_label_audit_success_fixture,
    guard_sealed_cutoff,
    save_label_audit_report,
)


def test_sealed_date_cutoff_blocks_post_dev() -> None:
    guard_sealed_cutoff(date(2022, 12, 31))  # allowed
    with pytest.raises(PartitionDeniedError):
        guard_sealed_cutoff(date(2023, 1, 2))  # sealed


def test_success_fixture_purges_boundary_spanning_across_all_symbols() -> None:
    report = build_label_audit_success_fixture()
    fold = report.folds[0]
    assert fold.included_train_count == 2
    assert fold.purged_count == 2
    assert fold.boundary_spanning_purged == 2
    assert fold.eval_count == 1
    assert fold.sealed_dates_blocked is True

    purged_ids = {s.sample_id for s in fold.sample_audits if s.decision == "PURGED_OVERLAP_CUTOFF"}
    assert purged_ids == {"INFY-BOUNDARY-1", "TCS-BOUNDARY-1"}

    # Hybrid labels block circular model feedback
    assert all(h.model_feedback_blocked for h in report.hybrid_labels)


def test_failure_fixture_handles_ambiguous_gap_and_censored() -> None:
    report = build_label_audit_failure_fixture()
    by_id = {t.sample_id: t for t in report.triple_barriers}

    assert by_id["INFY-AMBIG-BAR"].ambiguous_dual_touch is True
    assert by_id["INFY-AMBIG-BAR"].outcome == "LOSS_HIT"
    assert by_id["INFY-GAP-STOP"].gap_triggered is True
    assert by_id["INFY-GAP-STOP"].outcome == "GAP_STOP"
    assert by_id["INFY-CENSORED"].censored is True
    assert by_id["INFY-CENSORED"].outcome == "CENSORED"
    assert by_id["INFY-CENSORED"].net_return_pct is None

    hyb = report.hybrid_labels[0]
    assert 20 in hyb.immature_horizons
    assert hyb.ret_20d_net_pct is None


def test_save_cli_and_api_labels_endpoints(tmp_path: Path, capsys) -> None:
    report = build_label_audit_success_fixture()
    saved = save_label_audit_report(report, base_dir=tmp_path)
    assert saved.exists()

    rc = cli_main(["labels", "fixture", "--mode", "failure", "--labels-dir", str(tmp_path), "--save", "--json"])
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["report_id"] == "fx-str-014-edge-cases"

    client = TestClient(create_app())
    r_ok = client.get("/api/v1/labels/fixture?mode=success")
    assert r_ok.status_code == 200
    assert r_ok.json()["report_id"] == "fx-str-014-fold-label-audit"

    r_fail = client.get("/api/v1/labels/fixture?mode=failure")
    assert r_fail.status_code == 200
    assert r_fail.json()["report_id"] == "fx-str-014-edge-cases"
