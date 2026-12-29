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


def test_api_data_exposure_coverage_and_boundary_rejection(tmp_path: Path) -> None:
    from stratium.data.cache import build_dev_snapshot_from_yahoo_cache

    cache_dir = tmp_path / "cache"
    build_dev_snapshot_from_yahoo_cache(cache_dir=cache_dir)

    client = TestClient(create_app(tmp_path, cache_dir=cache_dir))

    exp = client.get("/api/v1/data/exposure")
    assert exp.status_code == 200
    assert any(p["partition"] == "FINAL_SEALED" and not p["permitted_for_dev_read"] for p in exp.json()["partitions"])

    cov = client.get("/api/v1/data/coverage")
    assert cov.status_code == 200
    symbols = {c["symbol"] for c in cov.json()}
    assert symbols == {"INFY", "NIFTY50"}

    ok_range = client.get("/api/v1/data/range?symbol=INFY&start=2022-01-01&end=2022-12-30")
    assert ok_range.status_code == 200
    assert ok_range.json()["count"] > 200

    blocked = client.get("/api/v1/data/range?symbol=INFY&start=2022-01-01&end=2023-01-02")
    assert blocked.status_code == 403
    assert "No held-out values were loaded" in blocked.json()["detail"]

    demo = client.get("/api/v1/data/reconcile-demo")
    assert demo.status_code == 200
    assert demo.json()["split_count"] == 1
    assert demo.json()["missing_quote_count"] == 1

    score = client.get("/api/v1/factors/score?symbol=INFY&as_of_date=2022-12-30")
    assert score.status_code == 200
    assert score.json()["eligible"] is True
    assert len(score.json()["factors"]) == 5

    sealed_score = client.get("/api/v1/factors/score?symbol=INFY&as_of_date=2023-01-05")
    assert sealed_score.status_code == 403

    fx = client.get("/api/v1/sim/fixtures")
    assert fx.status_code == 200
    assert fx.json()["round_trip"]["net_pnl_inr"] == 634.92
    assert fx.json()["permanent_halt"]["halted"] is True

    rep = client.get("/api/v1/sim/replay?symbol=INFY&start=2017-01-01&end=2022-12-30")
    assert rep.status_code == 200
    assert len(rep.json()["fills"]) > 0

    sealed_rep = client.get("/api/v1/sim/replay?symbol=INFY&start=2017-01-01&end=2023-01-05")
    assert sealed_rep.status_code == 403

    pf_fx = client.get("/api/v1/portfolio/fixture")
    assert pf_fx.status_code == 200
    assert pf_fx.json()["allocations"][0]["status"] == "FUNDED"

    pf_scan = client.get("/api/v1/portfolio/scan?as_of_date=2022-12-30")
    assert pf_scan.status_code == 200
    assert pf_scan.json()["total_symbols"] >= 40

    sealed_pf = client.get("/api/v1/portfolio/scan?as_of_date=2023-01-05")
    assert sealed_pf.status_code == 403

    rep_fx = client.get("/api/v1/reports/fixture")
    assert rep_fx.status_code == 200
    assert rep_fx.json()["drawdown_episode"]["recovered"] is False

    rep_csv = client.get("/api/v1/reports/e0e1/export?start=2020-01-01&end=2022-12-30")
    assert rep_csv.status_code == 200
    assert "text/csv" in rep_csv.headers["content-type"]
    assert "year_month" in rep_csv.text

    short_rep = client.get("/api/v1/reports/e0e1?start=2022-01-03&end=2022-12-30")
    assert short_rep.status_code == 400

    ast_ctx = client.get("/api/v1/assistant/context")
    assert ast_ctx.status_code == 200
    assert ast_ctx.json()["secrets_exposed"] is False

    ast_q = client.post(
        "/api/v1/assistant/query",
        json={"query": "SELECT * FROM sealed_trades WHERE year = 2025;"},
    )
    assert ast_q.status_code == 200
    assert ast_q.json()["status"] == "REJECTED"
    assert ast_q.json()["policy_unchanged"] is True

    rel_ok = client.get("/api/v1/release/fixture?mode=success")
    assert rel_ok.status_code == 200
    assert rel_ok.json()["final_period_opened"] is False

    rel_gate = client.post("/api/v1/release/final")
    assert rel_gate.status_code == 403

    stg_ok = client.get("/api/v1/staging/fixture?mode=success")
    assert stg_ok.status_code == 200
    assert stg_ok.json()["publication_authorized"] is False

    stg_pub = client.post("/api/v1/staging/publish")
    assert stg_pub.status_code == 403

    stg_priv = client.get("/api/v1/staging/private-check?path=.env")
    assert stg_priv.status_code == 403
