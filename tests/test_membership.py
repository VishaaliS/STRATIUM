"""Integration and unit tests for STR-010 dated membership and sensitivity comparison."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from stratium.api.app import create_app
from stratium.cli import main as cli_main
from stratium.core.errors import PartitionDeniedError
from stratium.data.cache import MarketBar
from stratium.portfolio import (
    build_membership_failure_fixture,
    build_membership_intervals,
    build_membership_success_fixture,
    compare_membership_sensitivity,
    evaluate_removal_outcome,
    get_verified_dev_events,
    is_member_on_date,
    persist_membership_intervals,
    resolve_stable_id,
)


def test_symbol_rename_resolves_to_same_stable_id() -> None:
    assert resolve_stable_id("TATAMOTORS") == resolve_stable_id("TMPV")
    assert resolve_stable_id("INFRATEL") == resolve_stable_id("INDUSTOWER")
    assert resolve_stable_id("IBULHSGFIN") == resolve_stable_id("SAMMAANCAP")


def test_membership_intervals_and_point_in_time_lookup() -> None:
    events = get_verified_dev_events()
    intervals = build_membership_intervals(("HINDPETRO", "BRITANNIA", "UNKNOWNCO"), events, unsupported_symbols=("UNKNOWNCO",))
    assert is_member_on_date("HINDPETRO", date(2019, 3, 28), intervals) is True
    assert is_member_on_date("HINDPETRO", date(2019, 4, 1), intervals) is False
    assert is_member_on_date("BRITANNIA", date(2019, 3, 28), intervals) is False
    assert is_member_on_date("BRITANNIA", date(2019, 4, 1), intervals) is True
    assert is_member_on_date("UNKNOWNCO", date(2020, 1, 2), intervals) is False


def test_removal_outcome_handles_exit_suspension_and_missing_price() -> None:
    bar_before = MarketBar(
        symbol="YESBANK",
        session_date=date(2020, 3, 10),
        open=100.0,
        high=102.0,
        low=99.0,
        close=101.0,
        volume=1000,
    )
    bar_after = MarketBar(
        symbol="YESBANK",
        session_date=date(2020, 3, 20),
        open=95.0,
        high=96.0,
        low=90.0,
        close=92.0,
        volume=1000,
    )
    ok = evaluate_removal_outcome("YESBANK", date(2020, 3, 19), [bar_before, bar_after])
    assert ok.exit_status == "EXIT_AT_OPEN"
    assert ok.exit_price_inr == 95.0

    susp = evaluate_removal_outcome("HALTEDCO", date(2020, 3, 19), [bar_before])
    assert susp.exit_status == "SUSPENDED_LAST_CLOSE_ESTIMATE"
    assert susp.exit_price_inr == 101.0

    miss = evaluate_removal_outcome("MISSINGCO", date(2020, 3, 19), [])
    assert miss.exit_status == "MISSING_EXIT_PRICE_UNSUPPORTED"
    assert miss.exit_price_inr is None


def test_fixtures_success_and_incomplete_failure() -> None:
    ok = build_membership_success_fixture()
    assert ok.incomplete_evidence is False
    assert ok.fixed_summary.cash_reconciled is True
    assert ok.historical_summary.removals_processed == 2

    fail = build_membership_failure_fixture()
    assert fail.incomplete_evidence is True
    assert fail.historical_summary.total_return is None
    assert len(fail.unsupported_notes) >= 2
    assert any(r.exit_status == "MISSING_EXIT_PRICE_UNSUPPORTED" for r in fail.removal_outcomes)


def test_persist_intervals_and_block_validation_dates(tmp_path: Path) -> None:
    intervals = build_membership_intervals(("INFY", "HINDPETRO"))
    path = persist_membership_intervals(intervals, base_dir=tmp_path)
    assert path.is_file()
    with pytest.raises(PartitionDeniedError):
        compare_membership_sensitivity(start_date="2023-01-01", end_date="2024-12-31")


def test_live_membership_sensitivity_comparison() -> None:
    report = compare_membership_sensitivity(start_date="2019-03-29", end_date="2022-12-30")
    assert report.fixed_summary.cash_reconciled is True
    assert report.historical_summary.cash_reconciled is True
    assert report.historical_summary.removals_processed >= 8
    assert len(report.rebalance_traces) == 8
    assert "exact" in report.bias_disclaimer.lower()


def test_membership_api_and_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    app = create_app(lab_dir=tmp_path)
    client = TestClient(app)

    r_iv = client.get("/api/v1/membership/intervals")
    assert r_iv.status_code == 200
    assert len(r_iv.json()["events"]) == 8

    r_ok = client.get("/api/v1/membership/fixture?mode=success")
    assert r_ok.status_code == 200
    assert r_ok.json()["incomplete_evidence"] is False

    r_fail = client.get("/api/v1/membership/fixture?mode=failure")
    assert r_fail.status_code == 200
    assert r_fail.json()["incomplete_evidence"] is True

    r_blocked = client.get("/api/v1/membership/compare?start=2023-01-01&end=2024-12-31")
    assert r_blocked.status_code == 403

    assert cli_main(["membership", "intervals", "--membership-dir", str(tmp_path)]) == 0
    assert (tmp_path / "intervals.json").is_file()
    assert cli_main(["membership", "compare", "--failure-fixture"]) == 0
    out = capsys.readouterr().out
    assert "incomplete=True" in out
