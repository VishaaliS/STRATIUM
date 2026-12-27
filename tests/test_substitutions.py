"""Tests for STR-018 five independent single-slot factor substitutions."""

from __future__ import annotations

from fastapi.testclient import TestClient

from stratium.api.app import create_app
from stratium.factors.s3_controls import FACTOR_KEYS
from stratium.research.substitutions import (
    build_substitutions_failure_fixture,
    build_substitutions_success_fixture,
)


def test_single_slot_invariant_and_all_five_slots_present() -> None:
    report = build_substitutions_success_fixture()
    assert report.single_slot_invariant_verified is True
    assert report.no_new_providers_verified is True
    assert report.weak_or_redundant_preserved is True
    assert tuple(row.slot_key for row in report.matrix) == FACTOR_KEYS

    for row in report.matrix:
        assert row.replaced_slots == (row.slot_key,)
        assert 0.0 <= row.vote_overlap_pct <= 1.0
        assert 0.0 <= row.cash_exposure_baseline_pct <= 1.0
        assert 0.0 <= row.cash_exposure_challenger_pct <= 1.0
        assert row.total_observations > 0

    # At least one changed vote should be sampled with full provenance.
    assert len(report.changed_vote_samples) >= 1


def test_failure_fixture_handles_missing_volume_sparse_sector_and_missing_regime() -> None:
    fail = build_substitutions_failure_fixture()
    assert fail.single_slot_invariant_verified is True
    by_slot = {row.slot_key: row for row in fail.matrix}

    # Missing volume -> all fallback for F3.
    assert by_slot["participation"].verdict == "UNAVAILABLE_FALLBACK"
    assert by_slot["participation"].missing_or_fallback_count == by_slot["participation"].total_observations

    # Sparse / missing dated sector -> fallback to index-relative for F4.
    assert by_slot["relative_performance"].missing_or_fallback_count == by_slot["relative_performance"].total_observations

    # Missing benchmark regime history -> all fallback for F5.
    assert by_slot["conditions"].verdict == "UNAVAILABLE_FALLBACK"
    assert by_slot["conditions"].missing_or_fallback_count == by_slot["conditions"].total_observations


def test_substitutions_api_endpoint() -> None:
    client = TestClient(create_app())
    r_ok = client.get("/api/v1/substitutions/fixture?mode=success")
    assert r_ok.status_code == 200
    body_ok = r_ok.json()
    assert body_ok["report_id"] == "fx-str-018-substitutions-success"
    assert len(body_ok["matrix"]) == 5

    r_fail = client.get("/api/v1/substitutions/fixture?mode=failure")
    assert r_fail.status_code == 200
    body_fail = r_fail.json()
    assert body_fail["report_id"] == "fx-str-018-substitutions-failure"
