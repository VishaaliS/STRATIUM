"""Independently runnable integration tests for the FastAPI read service."""

from pathlib import Path

from fastapi.testclient import TestClient

from stratium.api.app import create_app
from stratium.core.contracts import PartitionType
from stratium.engine.trace import run_seeded_trace
from stratium.storage.store import RunStore


def test_api_serves_permitted_run_and_rejects_invalid_requests(tmp_path: Path) -> None:
    store = RunStore(tmp_path)
    receipt = run_seeded_trace(source_revision="testrev")
    store.save_receipt(receipt)

    # Add a sealed run that must never be served.
    sealed_id = "sealed-api-001"
    sealed_manifest = receipt.manifest.model_copy(
        update={
            "run_id": sealed_id,
            "partition": PartitionType.FINAL_SEALED,
            "permitted_for_read": False,
        }
    )
    sealed_receipt = receipt.model_copy(
        update={
            "run_id": sealed_id,
            "manifest": sealed_manifest,
            "factors": receipt.factors.model_copy(update={"run_id": sealed_id}),
            "decision": receipt.decision.model_copy(update={"run_id": sealed_id}),
        }
    )
    store.save_receipt(sealed_receipt)

    client = TestClient(create_app(tmp_path))

    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    runs = client.get("/api/v1/runs")
    assert runs.status_code == 200
    assert [r["run_id"] for r in runs.json()] == [receipt.run_id]

    detail = client.get(f"/api/v1/runs/{receipt.run_id}")
    assert detail.status_code == 200
    assert detail.json()["checksum"] == receipt.checksum

    rcpt = client.get(f"/api/v1/runs/{receipt.run_id}/receipt")
    assert rcpt.status_code == 200
    assert rcpt.json()["receipt_id"] == receipt.receipt_id
    assert rcpt.json()["net_pnl_inr"] == 634.92

    not_found = client.get("/api/v1/runs/unknown-run-99/receipt")
    assert not_found.status_code == 404
    assert "not found" in not_found.json()["detail"].lower()

    bad_id = client.get("/api/v1/runs/BAD!ID/receipt")
    assert bad_id.status_code == 400

    denied = client.get(f"/api/v1/runs/{sealed_id}/receipt")
    assert denied.status_code == 403
