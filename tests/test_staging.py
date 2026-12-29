"""Integration tests for STR-027 public judge staging, private path guard, and publication gate."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from stratium.api.app import create_app
from stratium.core.errors import PartitionDeniedError
from stratium.research import (
    assert_public_path_permitted,
    attempt_public_publish,
    build_public_staging_report,
    save_staging_report,
)


@pytest.mark.parametrize(
    "restricted_path",
    [
        ".env",
        "raw/vendor_bars.parquet",
        "final_sealed/2025.json",
        "validation_sealed/2023.json",
        "../secrets.txt",
        "/admin/config",
        "/orders/live",
    ],
)
def test_private_and_sealed_paths_blocked(restricted_path: str) -> None:
    with pytest.raises(PartitionDeniedError):
        assert_public_path_permitted(restricted_path)


def test_publication_gate_and_staging_fixtures(tmp_path: Path) -> None:
    with pytest.raises(PartitionDeniedError, match="publication authorization"):
        attempt_public_publish(authorized=False)

    ok = build_public_staging_report("success")
    assert ok.deployment_status == "STAGED_PENDING_AUTHORIZATION"
    assert ok.publication_authorized is False
    assert ok.anonymous_access_ok is True
    assert ok.write_orders_enabled is False
    assert ok.secrets_exposed is False
    assert ok.cors_wildcard_allowed is False
    assert ok.data_rights_ok is True
    assert ok.trace_decision_id == "mr-2022-12-05-TCS"
    assert all(c.passed for c in ok.checks)
    assert save_staging_report(ok, base_dir=tmp_path).exists()

    fail = build_public_staging_report("failure")
    assert fail.deployment_status == "BLOCKED_BY_CHECKS"
    assert any(not c.passed for c in fail.checks)
    assert save_staging_report(fail, base_dir=tmp_path).exists()


def test_staging_api_routes() -> None:
    client = TestClient(create_app())

    ok_resp = client.get("/api/v1/staging/fixture?mode=success")
    assert ok_resp.status_code == 200
    assert ok_resp.json()["deployment_status"] == "STAGED_PENDING_AUTHORIZATION"
    assert ok_resp.json()["publication_authorized"] is False

    fail_resp = client.get("/api/v1/staging/fixture?mode=failure")
    assert fail_resp.status_code == 200
    assert fail_resp.json()["deployment_status"] == "BLOCKED_BY_CHECKS"

    bad_mode = client.get("/api/v1/staging/fixture?mode=bogus")
    assert bad_mode.status_code == 400

    pub_resp = client.post("/api/v1/staging/publish")
    assert pub_resp.status_code == 403
    assert "authorization" in pub_resp.json()["detail"].lower()

    priv_resp = client.get("/api/v1/staging/private-check?path=final_sealed/2025.json")
    assert priv_resp.status_code == 403

    safe_resp = client.get("/api/v1/staging/private-check?path=api/v1/runs")
    assert safe_resp.status_code == 200
    assert safe_resp.json()["permitted"] is True
