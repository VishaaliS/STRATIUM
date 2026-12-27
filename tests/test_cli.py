"""Independently runnable integration tests for the STRATIUM CLI."""

import json
import subprocess
import sys
from pathlib import Path


def _run_cli(runs_dir: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "stratium", "--runs-dir", str(runs_dir), *args],
        capture_output=True,
        text=True,
        check=False,
    )


def test_cli_trace_list_show_and_invalid_config(tmp_path: Path) -> None:
    trace = _run_cli(tmp_path, "trace", "--json")
    assert trace.returncode == 0, trace.stderr
    receipt = json.loads(trace.stdout)
    assert receipt["net_pnl_inr"] == 634.92
    assert receipt["manifest"]["synthetic"] is True

    listing = _run_cli(tmp_path, "list", "--json")
    assert listing.returncode == 0
    runs = json.loads(listing.stdout)
    assert [r["run_id"] for r in runs] == [receipt["run_id"]]

    shown = _run_cli(tmp_path, "show", receipt["run_id"])
    assert shown.returncode == 0
    assert receipt["receipt_id"] in shown.stdout
    assert "634.92" in shown.stdout
    assert "SYNTHETIC" in shown.stdout

    missing = _run_cli(tmp_path, "show", "does-not-exist-01")
    assert missing.returncode == 2
    assert "ERROR:" in missing.stderr

    bad_cfg = _run_cli(tmp_path, "trace", "--scoring-mode", "not-registered")
    assert bad_cfg.returncode == 2
    assert "Unknown scoring_mode" in bad_cfg.stderr


def test_cli_data_commands_and_boundary_rejection(tmp_path: Path) -> None:
    exposure = _run_cli(tmp_path, "data", "exposure", "--json")
    assert exposure.returncode == 0
    exp_data = json.loads(exposure.stdout)
    assert len(exp_data["exposure_inventory"]) >= 4

    blocked = _run_cli(
        tmp_path, "data", "range", "--symbol", "INFY", "--start", "2022-01-01", "--end", "2023-01-02"
    )
    assert blocked.returncode == 2
    assert "VALIDATION" in blocked.stderr
    assert "No held-out values were loaded" in blocked.stderr

    sealed_factor = _run_cli(
        tmp_path, "factors", "score", "--symbol", "INFY", "--date", "2023-01-05"
    )
    assert sealed_factor.returncode == 2
    assert "VALIDATION" in sealed_factor.stderr

    sim_fx = _run_cli(tmp_path, "sim", "fixtures", "--json")
    assert sim_fx.returncode == 0
    assert json.loads(sim_fx.stdout)["round_trip"]["net_pnl_inr"] == 634.92

    sealed_sim = _run_cli(
        tmp_path, "sim", "replay", "--symbol", "INFY", "--start", "2017-01-01", "--end", "2023-01-05"
    )
    assert sealed_sim.returncode == 2
    assert "VALIDATION" in sealed_sim.stderr

    pf_fx = _run_cli(tmp_path, "portfolio", "fixture", "--json")
    assert pf_fx.returncode == 0
    assert json.loads(pf_fx.stdout)["allocations"][0]["symbol"] == "ALPHA"

    sealed_pf = _run_cli(tmp_path, "portfolio", "scan", "--date", "2023-01-05")
    assert sealed_pf.returncode == 2
    assert "VALIDATION" in sealed_pf.stderr

    rep_fx = _run_cli(tmp_path, "report", "fixture", "--json")
    assert rep_fx.returncode == 0
    assert json.loads(rep_fx.stdout)["drawdown_episode"]["max_drawdown"] == 0.09

    short_rep = _run_cli(
        tmp_path, "report", "e0e1", "--start", "2022-01-03", "--end", "2022-12-30"
    )
    assert short_rep.returncode == 2
    assert "2 years" in short_rep.stderr
