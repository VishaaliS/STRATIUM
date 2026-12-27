"""Independently runnable integration tests for exposure inventory and date locks."""

from datetime import date

import pytest

from stratium.core.errors import InvalidConfigError, PartitionDeniedError
from stratium.data.exposure import (
    DEVELOPMENT_END,
    enforce_permitted_date_range,
    get_exposure_inventory,
    get_partition_policy,
)


def test_partition_policy_marks_validation_and_final_sealed() -> None:
    policy = {p.partition: p for p in get_partition_policy()}
    assert policy["WARMUP"].permitted_for_dev_read is True
    assert policy["DEVELOPMENT"].permitted_for_dev_read is True
    assert policy["VALIDATION"].permitted_for_dev_read is False
    assert policy["FINAL_SEALED"].permitted_for_dev_read is False
    assert policy["DEVELOPMENT"].end_date == DEVELOPMENT_END


def test_exposure_inventory_records_prior_studies() -> None:
    ids = {r.record_id for r in get_exposure_inventory()}
    assert "exp-trajectory-stocks-2016-2024" in ids
    assert "exp-trajectory-index-2026" in ids
    assert "exp-signal-probe-niftybees-2020-2025" in ids
    assert "exp-public-results-2025-2026" in ids


def test_allows_warmup_and_development_range() -> None:
    start, end = enforce_permitted_date_range("2016-01-01", "2022-12-31")
    assert start == date(2016, 1, 1)
    assert end == date(2022, 12, 31)


def test_rejects_range_straddling_validation_or_final_without_leaking() -> None:
    with pytest.raises(PartitionDeniedError, match="VALIDATION") as exc_val:
        enforce_permitted_date_range("2022-01-01", "2023-01-02")
    assert "No held-out values were loaded" in str(exc_val.value)

    with pytest.raises(PartitionDeniedError, match="FINAL_SEALED"):
        enforce_permitted_date_range("2022-06-01", "2025-02-01")


def test_rejects_reversed_or_malformed_dates() -> None:
    with pytest.raises(InvalidConfigError):
        enforce_permitted_date_range("2022-12-31", "2022-01-01")
    with pytest.raises(InvalidConfigError):
        enforce_permitted_date_range("not-a-date", "2022-01-01")
