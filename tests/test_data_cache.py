"""Independently runnable integration tests for offline NSE cache and checksums."""

import json
import shutil
from datetime import date
from pathlib import Path

import pytest

from stratium.core.errors import InvalidConfigError, PartitionDeniedError
from stratium.data.cache import (
    DEFAULT_RAW_DIR,
    build_dev_snapshot_from_yahoo_cache,
    load_cached_series,
    query_permitted_bars,
)
from stratium.data.exposure import DEVELOPMENT_END


def test_snapshot_excludes_sealed_dates_and_reopens_offline(tmp_path: Path) -> None:
    raw_copy = tmp_path / "raw"
    raw_copy.mkdir()
    shutil.copy(DEFAULT_RAW_DIR / "INFY.json", raw_copy / "INFY.json")
    shutil.copy(DEFAULT_RAW_DIR / "INDEX.json", raw_copy / "INDEX.json")

    cache_dir = tmp_path / "cache"
    reports = build_dev_snapshot_from_yahoo_cache(raw_dir=raw_copy, cache_dir=cache_dir)
    assert set(reports.keys()) == {"INFY", "NIFTY50"}
    assert reports["INFY"].last_date <= DEVELOPMENT_END
    assert reports["NIFTY50"].last_date <= DEVELOPMENT_END

    # Disconnect provider / delete raw source directory completely.
    shutil.rmtree(raw_copy)
    assert not raw_copy.exists()

    reopened = load_cached_series("INFY", cache_dir=cache_dir)
    assert reopened.coverage.checksum == reports["INFY"].checksum
    assert all(b.session_date <= DEVELOPMENT_END for b in reopened.bars)

    bars = query_permitted_bars("INFY", "2022-01-01", "2022-12-30", cache_dir=cache_dir)
    assert len(bars) > 200
    assert bars[0].session_date >= date(2022, 1, 1)

    with pytest.raises(PartitionDeniedError):
        query_permitted_bars("INFY", "2022-01-01", "2023-01-05", cache_dir=cache_dir)


def test_load_cached_series_detects_checksum_tampering(tmp_path: Path) -> None:
    cache_dir = tmp_path / "cache"
    build_dev_snapshot_from_yahoo_cache(raw_dir=DEFAULT_RAW_DIR, cache_dir=cache_dir)
    path = cache_dir / "INFY.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["bars"][0]["close"] = 99999.0
    path.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(InvalidConfigError, match="Checksum mismatch"):
        load_cached_series("INFY", cache_dir=cache_dir)
