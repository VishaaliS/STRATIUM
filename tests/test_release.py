"""Integration tests for STR-026 frozen evaluation rehearsal, tamper detection, and owner gate."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from stratium.api.app import create_app
from stratium.core.errors import InvalidConfigError, PartitionDeniedError
from stratium.research import (
    assert_manifest_untampered,
    attempt_final_evaluation_release,
    build_frozen_manifest,
    build_release_rehearsal_report,
    save_release_report,
    verify_manifest_integrity,
)


def test_frozen_manifest_integrity_and_tamper_rejection() -> None:
    manifest = build_frozen_manifest(owner_approval_status="PENDING")
    assert manifest.backtest_years >= 2.0
    assert manifest.sealed_period_locked is True

    ok, detail = verify_manifest_integrity(manifest)
    assert ok is True
    assert detail is None
    assert_manifest_untampered(manifest)

    tampered = manifest.model_copy(update={"cost_model_bps": 0.0})
    bad_ok, bad_detail = verify_manifest_integrity(tampered)
    assert bad_ok is False
    assert bad_detail is not None and "mismatch" in bad_detail.lower()
    with pytest.raises(InvalidConfigError):
        assert_manifest_untampered(tampered)


def test_owner_approval_and_exposure_gates_block_final_run() -> None:
    manifest = build_frozen_manifest(owner_approval_status="PENDING")

    with pytest.raises(PartitionDeniedError, match="pending"):
        attempt_final_evaluation_release(manifest, owner_approved=False)

    with pytest.raises(PartitionDeniedError, match="Exposure audit"):
        attempt_final_evaluation_release(
            manifest,
            owner_approved=True,
            exposure_audit_complete=False,
        )

    short_manifest = manifest.model_copy(update={"backtest_years": 1.0})
    # Re-seal checksum to specifically test the >=2y backtest guard.
    from stratium.research import compute_manifest_checksum

    short_manifest = short_manifest.model_copy(
        update={"manifest_checksum": compute_manifest_checksum(short_manifest)}
    )
    with pytest.raises(InvalidConfigError, match="2.0 years"):
        attempt_final_evaluation_release(short_manifest, owner_approved=True)


def test_rehearsal_fixtures_persistence_and_api_routes(tmp_path: Path) -> None:
    success = build_release_rehearsal_report("success")
    assert success.checksum_verified is True
    assert success.tamper_detected is False
    assert success.reproduction_verified is True
    assert success.stopped_at_rehearsal is True
    assert success.final_period_opened is False
    assert success.total_judging_points == 100
    assert save_release_report(success, base_dir=tmp_path).exists()

    failure = build_release_rehearsal_report("failure")
    assert failure.checksum_verified is False
    assert failure.tamper_detected is True
    assert failure.reproduction_verified is False
    assert failure.owner_gate_status == "DENIED_UNAUTHORIZED"
    assert len(failure.logged_failures) >= 2
    assert save_release_report(failure, base_dir=tmp_path).exists()

    client = TestClient(create_app())
    ok_resp = client.get("/api/v1/release/fixture?mode=success")
    assert ok_resp.status_code == 200
    assert ok_resp.json()["manifest"]["owner_approval_status"] == "PENDING"
    assert ok_resp.json()["final_period_opened"] is False

    fail_resp = client.get("/api/v1/release/fixture?mode=failure")
    assert fail_resp.status_code == 200
    assert fail_resp.json()["tamper_detected"] is True

    bad_mode = client.get("/api/v1/release/fixture?mode=invalid")
    assert bad_mode.status_code == 400

    gate_resp = client.post("/api/v1/release/final")
    assert gate_resp.status_code == 403
    assert "pending" in gate_resp.json()["detail"].lower()
