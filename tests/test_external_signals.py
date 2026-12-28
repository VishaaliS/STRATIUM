"""Integration tests for STR-019 point-in-time external signal evaluation."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from fastapi.testclient import TestClient

from stratium.api.app import create_app
from stratium.factors.s3_controls import FACTOR_KEYS
from stratium.research.external_signals import (
    ExternalReleaseRecord,
    build_external_signals_failure_fixture,
    build_external_signals_success_fixture,
    save_external_signals_report,
    select_as_of_vintages,
)


def test_as_of_adapter_blocks_restatement_and_late_release() -> None:
    records = [
        ExternalReleaseRecord(
            record_id="FUND-V1",
            source_id="nse-filing-roe-vintage",
            signal_type="fundamentals",
            symbol="INFY",
            event_date=date(2024, 3, 31),
            available_at_utc="2024-05-12T12:00:00Z",
            retrieved_at_utc="2024-05-13T00:00:00Z",
            release_lag_days=42,
            vintage_seq=1,
            value=18.2,
            license_note="Permitted",
        ),
        ExternalReleaseRecord(
            record_id="FUND-V2",
            source_id="nse-filing-roe-vintage",
            signal_type="fundamentals",
            symbol="INFY",
            event_date=date(2024, 3, 31),
            available_at_utc="2024-05-16T06:00:00Z",
            retrieved_at_utc="2024-05-16T06:30:00Z",
            release_lag_days=46,
            vintage_seq=2,
            value=7.4,
            license_note="Permitted restatement",
        ),
    ]

    # Before restatement: only V1 is visible.
    el_before, aud_before = select_as_of_vintages(
        records, cutoff_utc="2024-05-15T10:00:00Z", signal_type="fundamentals", symbol="INFY"
    )
    assert [r.record_id for r in el_before] == ["FUND-V1"]
    assert any(a.record_id == "FUND-V2" and a.status == "REJECTED_LATE_RELEASE" for a in aud_before)

    # After restatement: V2 supersedes V1.
    el_after, aud_after = select_as_of_vintages(
        records, cutoff_utc="2024-05-16T10:00:00Z", signal_type="fundamentals", symbol="INFY"
    )
    assert [r.record_id for r in el_after] == ["FUND-V2"]
    assert any(a.record_id == "FUND-V1" and a.status == "SUPERSEDED_REVISION" for a in aud_after)


def test_as_of_adapter_deduplicates_news_and_blocks_unpermitted_rights() -> None:
    records = [
        ExternalReleaseRecord(
            record_id="N1",
            source_id="news-feed",
            signal_type="sentiment",
            symbol="INFY",
            event_date=date(2024, 5, 13),
            available_at_utc="2024-05-13T05:00:00Z",
            retrieved_at_utc="2024-05-13T05:01:00Z",
            release_lag_days=0,
            value=1.0,
            canonical_dedup_key="story-abc",
            headline="Deal win",
            license_note="Permitted",
        ),
        ExternalReleaseRecord(
            record_id="N2-DUP",
            source_id="news-feed",
            signal_type="sentiment",
            symbol="INFY",
            event_date=date(2024, 5, 13),
            available_at_utc="2024-05-13T06:00:00Z",
            retrieved_at_utc="2024-05-13T06:01:00Z",
            release_lag_days=0,
            value=1.0,
            canonical_dedup_key="story-abc",
            headline="Deal win syndicated",
            license_note="Permitted",
        ),
        ExternalReleaseRecord(
            record_id="N3-UNPERM",
            source_id="restricted-feed",
            signal_type="sentiment",
            symbol="INFY",
            event_date=date(2024, 5, 13),
            available_at_utc="2024-05-13T04:00:00Z",
            retrieved_at_utc="2024-05-13T04:01:00Z",
            release_lag_days=0,
            value=-1.0,
            canonical_dedup_key="story-xyz",
            headline="Restricted note",
            permitted=False,
            license_note="No redistribution",
        ),
    ]

    el, aud = select_as_of_vintages(
        records, cutoff_utc="2024-05-13T10:00:00Z", signal_type="sentiment", symbol="INFY"
    )
    assert [r.record_id for r in el] == ["N1"]
    assert any(a.record_id == "N2-DUP" and a.status == "DEDUP_DROPPED" for a in aud)
    assert any(a.record_id == "N3-UNPERM" and a.status == "REJECTED_RIGHTS" for a in aud)


def test_success_and_failure_fixtures_enforce_five_slot_invariant_and_persist(tmp_path: Path) -> None:
    ok_rep = build_external_signals_success_fixture()
    assert ok_rep.five_slot_invariant_verified is True
    assert ok_rep.no_invented_coverage_verified is True
    assert len(ok_rep.variants) == 3
    for v in ok_rep.variants:
        assert v.active_slot_count == 5
        assert v.sixth_vote_blocked is True
        assert v.replaced_slot in FACTOR_KEYS
        assert v.status == "EVALUATED"

    fail_rep = build_external_signals_failure_fixture()
    assert fail_rep.five_slot_invariant_verified is True
    assert len(fail_rep.rejected_sources) == 3
    statuses = {v.signal_type: v.status for v in fail_rep.variants}
    assert statuses["fundamentals"] == "DISABLED_FALLBACK"
    assert statuses["macro"] == "REJECTED_SOURCE"
    assert statuses["sentiment"] == "DISABLED_FALLBACK"
    for v in fail_rep.variants:
        assert v.coverage_pct == 0.0
        assert v.fallback_count == v.total_observations

    saved = save_external_signals_report(ok_rep, out_dir=tmp_path)
    loaded = json.loads(saved.read_text())
    assert loaded["report_id"] == "fx-str-019-external-signals-success"
    assert loaded["five_slot_invariant_verified"] is True


def test_external_signals_api_fixture_endpoint(tmp_path: Path) -> None:
    app = create_app(runs_dir=tmp_path / "runs")
    client = TestClient(app)

    r_ok = client.get("/api/v1/external-signals/fixture?mode=success")
    assert r_ok.status_code == 200
    body_ok = r_ok.json()
    assert body_ok["report_id"] == "fx-str-019-external-signals-success"
    assert body_ok["five_slot_invariant_verified"] is True

    r_fail = client.get("/api/v1/external-signals/fixture?mode=failure")
    assert r_fail.status_code == 200
    body_fail = r_fail.json()
    assert body_fail["report_id"] == "fx-str-019-external-signals-failure"
    assert len(body_fail["rejected_sources"]) == 3
