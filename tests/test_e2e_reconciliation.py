"""End-to-end reconciliation test: CLI receipt == API receipt == offline rerun."""

import json
import subprocess
import sys
from pathlib import Path

from fastapi.testclient import TestClient

from stratium.api.app import create_app


def test_cli_api_and_offline_rerun_reconcile(tmp_path: Path) -> None:
    first = subprocess.run(
        [sys.executable, "-m", "stratium", "--runs-dir", str(tmp_path), "trace", "--json"],
        capture_output=True,
        text=True,
        check=True,
    )
    second = subprocess.run(
        [sys.executable, "-m", "stratium", "--runs-dir", str(tmp_path), "trace", "--json"],
        capture_output=True,
        text=True,
        check=True,
    )
    r1 = json.loads(first.stdout)
    r2 = json.loads(second.stdout)
    assert r1 == r2

    client = TestClient(create_app(tmp_path))
    api_resp = client.get(f"/api/v1/runs/{r1['run_id']}/receipt")
    assert api_resp.status_code == 200
    api_receipt = api_resp.json()

    assert api_receipt["run_id"] == r1["run_id"]
    assert api_receipt["receipt_id"] == r1["receipt_id"]
    assert api_receipt["checksum"] == r1["checksum"]
    assert api_receipt["net_pnl_inr"] == r1["net_pnl_inr"] == 634.92
    assert api_receipt["ending_cash_inr"] == r1["ending_cash_inr"] == 100_634.92
    assert api_receipt["decision"]["reason"] == r1["decision"]["reason"]
    assert api_receipt["factors"]["votes"] == r1["factors"]["votes"]
