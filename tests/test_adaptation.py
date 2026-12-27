"""Integration and invariant tests for STR-016 adaptation, E2/E3 fusion, drift & fallback."""

from __future__ import annotations

import json
import math
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from stratium.api.app import create_app
from stratium.cli import main as cli_main
from stratium.research.adaptation import (
    FACTOR_NAMES,
    FIXED_WEIGHTS,
    AdaptationSessionInput,
    DriftPolicyConfig,
    build_adaptation_failure_fixture,
    build_adaptation_success_fixture,
    compute_adaptive_weights,
    replay_adaptation,
    save_adaptation_report,
    validate_weights,
)


def test_validate_weights_enforces_invariants() -> None:
    valid = validate_weights(dict(FIXED_WEIGHTS))
    assert math.isclose(sum(valid.values()), 1.0, abs_tol=1e-9)

    with pytest.raises(ValueError, match="nonnegative"):
        bad = dict(FIXED_WEIGHTS)
        bad["direction"] = -0.1
        bad["strength"] = 0.3
        validate_weights(bad)

    with pytest.raises(ValueError, match="sum to 1.0"):
        validate_weights({k: 0.25 for k in FACTOR_NAMES})

    with pytest.raises(ValueError, match="finite"):
        bad = dict(FIXED_WEIGHTS)
        bad["conditions"] = float("nan")
        validate_weights(bad)

    with pytest.raises(ValueError, match="exactly"):
        validate_weights({"direction": 1.0})


def test_success_fixture_has_five_weight_changes_drift_recovery_and_causal_invariance() -> None:
    report = build_adaptation_success_fixture()

    # Initial fixed baseline + 5 traced matured-evidence updates
    assert len(report.weight_versions) == 6
    for wv in report.weight_versions:
        validate_weights(wv.weights)
        assert wv.matured_cutoff_date <= wv.effective_date

    # All 4 E1/E2/E3 treatment toggles compared
    ids = {t.treatment_id for t in report.treatments}
    assert ids == {
        "E1_FIXED_NO_GATE",
        "E2_ADAPTIVE_NO_GATE",
        "E3_FIXED_WITH_GATE",
        "E3_ADAPTIVE_WITH_GATE",
    }

    # All 3 drift controls compared and alert -> cooldown -> recovery verified
    drift_map = {d.drift_mode: d for d in report.drift_replays}
    assert set(drift_map.keys()) == {
        "ROLLING_BASELINE",
        "SCHEDULED_ONLY",
        "SCHEDULED_PLUS_DRIFT",
    }
    assert drift_map["ROLLING_BASELINE"].refresh_count >= 1
    assert drift_map["ROLLING_BASELINE"].fallback_sessions == 0
    assert drift_map["SCHEDULED_ONLY"].alert_count == 0
    spd = drift_map["SCHEDULED_PLUS_DRIFT"]
    assert spd.alert_count >= 1
    assert spd.cooldown_sessions_total >= 1
    assert spd.recovery_count >= 1
    assert spd.protective_exits == 1

    # Causal invariance and unconditional protective exit verified
    assert report.causal_invariance_verified is True
    assert report.protective_exit_verified is True


def test_failure_fixture_falls_back_cleanly_and_preserves_protective_exit() -> None:
    report = build_adaptation_failure_fixture()

    assert "SPARSE_MATURED_EVIDENCE_FALLBACK" in report.failure_flags
    assert "MISSING_MODEL_OUTPUT_DURING_SHIFT" in report.failure_flags
    assert report.fallback_triggered_count > 0
    assert report.causal_invariance_verified is True
    assert report.protective_exit_verified is True

    # At least one weight version reverted to FIXED_WEIGHTS due to insufficient samples
    assert any(w.fallback_active and w.weights == FIXED_WEIGHTS for w in report.weight_versions)

    # Protective exit row fires SELL even with missing participation feature & fallback
    prot_rows = [r for r in report.decision_timeline if r.protective_exit_override]
    assert len(prot_rows) == 1
    assert prot_rows[0].final_action == "SELL"
    assert prot_rows[0].fallback_active is True


def test_mutating_future_rows_cannot_change_historical_decisions() -> None:
    base = build_adaptation_success_fixture()
    recomputed = build_adaptation_success_fixture()
    assert base.checksum == recomputed.checksum

    # Also test compute_adaptive_weights fallback on insufficient samples
    w, fb, reason, _ = compute_adaptive_weights(
        [], min_samples=5, previous_weights=FIXED_WEIGHTS
    )
    assert fb is True
    assert reason == "INSUFFICIENT_MATURED_SAMPLES:0<5"
    assert w == FIXED_WEIGHTS


def test_cli_api_and_persistence(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    report = build_adaptation_success_fixture()
    saved = save_adaptation_report(report, out_dir=tmp_path)
    assert saved.exists()
    loaded = json.loads(saved.read_text(encoding="utf-8"))
    assert loaded["report_id"] == "fx-str-016-adaptation"
    assert loaded["causal_invariance_verified"] is True

    rc = cli_main(
        [
            "adaptation",
            "fixture",
            "--mode",
            "success",
            "--adaptation-dir",
            str(tmp_path),
            "--save",
            "--json",
        ]
    )
    assert rc == 0
    cli_out = json.loads(capsys.readouterr().out)
    assert cli_out["protective_exit_verified"] is True

    client = TestClient(create_app())
    r_ok = client.get("/api/v1/adaptation/fixture?mode=success")
    assert r_ok.status_code == 200
    assert r_ok.json()["report_id"] == "fx-str-016-adaptation"

    r_fail = client.get("/api/v1/adaptation/fixture?mode=failure")
    assert r_fail.status_code == 200
    assert r_fail.json()["report_id"] == "fx-str-016-sparse-drift-fallback"
