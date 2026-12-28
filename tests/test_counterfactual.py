"""Integration tests for STR-024 counterfactual replay and model attribution."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from stratium.api.app import create_app
from stratium.cli import main as cli_main
from stratium.research import (
    build_challenge_decision_report,
    evaluate_counterfactual_rerun,
    save_counterfactual_report,
)


def test_counterfactual_modes_preserve_immutable_receipt() -> None:
    report_relaxed = build_challenge_decision_report("success", sector_cap_pct=35.0)
    orig = report_relaxed.original_receipt
    checksum_before = orig.receipt_checksum

    assert orig.current_sector_exposure_pct == 26.0
    assert orig.proposed_addition_pct == 8.0
    assert orig.projected_sector_exposure_pct == 34.0
    assert orig.sector_cap_pct == 30.0
    assert orig.final_action == "STAY_OUT"
    assert orig.ledger_mutated is False

    # Relaxed to 35%: hypothetical full BUY, original untouched.
    assert report_relaxed.counterfactual.hypothetical_action == "BUY"
    assert report_relaxed.counterfactual.approved_qty == 12
    assert report_relaxed.original_receipt.receipt_checksum == checksum_before

    # PARTIAL_CAP at 30%: 4 pp headroom out of 8 pp -> 6 of 12 shares.
    partial = evaluate_counterfactual_rerun(
        orig, sector_cap_pct=30.0, policy_mode="PARTIAL_CAP"
    )
    assert partial.hypothetical_action == "PARTIAL_BUY"
    assert partial.approved_qty == 6
    assert partial.binding_rule_id == "R-SECTOR-CAP"

    # Relaxed sector cap MUST NOT bypass separate cash veto.
    blocked_other = evaluate_counterfactual_rerun(
        orig, sector_cap_pct=40.0, policy_mode="ALL_OR_NOTHING", other_veto_active=True
    )
    assert blocked_other.hypothetical_action == "STAY_OUT"
    assert blocked_other.outcome_label == "BLOCKED_BY_OTHER_VETO"
    assert blocked_other.binding_rule_id == "R-CASH-SETTLED"

    # Sector cap <= current exposure (26%): infeasible.
    infeasible = evaluate_counterfactual_rerun(
        orig, sector_cap_pct=25.0, policy_mode="PARTIAL_CAP"
    )
    assert infeasible.hypothetical_action == "INFEASIBLE"
    assert infeasible.feasible is False
    assert infeasible.approved_qty == 0


def test_attribution_additive_in_declared_space_and_failure_unavailable() -> None:
    ok = build_challenge_decision_report("success")
    attr = ok.attribution
    assert attr.attribution_available is True
    assert attr.output_space == "log_odds"
    assert attr.additive_reconciled is True
    assert attr.baseline_value is not None
    assert attr.attribution_sum is not None
    assert attr.model_output_value is not None
    assert abs((attr.baseline_value + attr.attribution_sum) - attr.model_output_value) < 1e-4
    assert ok.model_output_separate_from_risk_veto is True

    fail = build_challenge_decision_report("failure")
    assert fail.attribution.attribution_available is False
    assert fail.attribution.attributions == ()
    assert fail.attribution.unavailable_reason is not None
    assert fail.original_receipt_immutable is True


def test_save_and_cli_counterfactual_fixture(tmp_path: Path, capsys) -> None:
    report = build_challenge_decision_report("success")
    saved = save_counterfactual_report(report, directory=tmp_path)
    assert saved.exists()

    rc = cli_main(
        [
            "counterfactual",
            "fixture",
            "--mode",
            "success",
            "--sector-cap-pct",
            "30",
            "--policy-mode",
            "PARTIAL_CAP",
            "--save",
            "--json",
            "--counterfactual-dir",
            str(tmp_path),
        ]
    )
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["counterfactual"]["hypothetical_action"] == "PARTIAL_BUY"
    assert payload["counterfactual"]["approved_qty"] == 6


def test_api_counterfactual_endpoint(tmp_path: Path) -> None:
    client = TestClient(create_app(runs_dir=tmp_path))

    res = client.get(
        "/api/v1/counterfactual/fixture?mode=success&sector_cap_pct=40&other_veto_active=true"
    )
    assert res.status_code == 200
    data = res.json()
    assert data["counterfactual"]["outcome_label"] == "BLOCKED_BY_OTHER_VETO"
    assert data["original_receipt_immutable"] is True

    res_fail = client.get("/api/v1/counterfactual/fixture?mode=failure")
    assert res_fail.status_code == 200
    assert res_fail.json()["attribution"]["attribution_available"] is False

    res_bad = client.get("/api/v1/counterfactual/fixture?mode=invalid")
    assert res_bad.status_code == 400
    res_bad_policy = client.get("/api/v1/counterfactual/fixture?policy_mode=INVALID")
    assert res_bad_policy.status_code == 400
