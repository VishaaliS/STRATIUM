"""Independently runnable integration tests for bar quality validation."""

from datetime import date

from stratium.data.cache import validate_bars


def test_validate_bars_flags_duplicates_non_increasing_impossible_and_missing() -> None:
    bars = [
        {"session_date": "2022-01-03", "open": 100.0, "high": 105.0, "low": 99.0, "close": 104.0, "volume": 1000},
        # Duplicate date
        {"session_date": "2022-01-03", "open": 100.0, "high": 105.0, "low": 99.0, "close": 104.0, "volume": 1000},
        # Non-increasing date
        {"session_date": "2022-01-02", "open": 100.0, "high": 102.0, "low": 98.0, "close": 101.0, "volume": 500},
        # Impossible OHLC (high < low and negative volume)
        {"session_date": "2022-01-04", "open": 100.0, "high": 95.0, "low": 102.0, "close": 99.0, "volume": -10},
    ]
    benchmark_dates = {date(2022, 1, 3), date(2022, 1, 4), date(2022, 1, 5)}

    issues = validate_bars(bars, benchmark_dates=benchmark_dates)
    kinds = {i.issue_type for i in issues}
    assert "DUPLICATE_DATE" in kinds
    assert "NON_INCREASING_DATE" in kinds
    assert "IMPOSSIBLE_BAR" in kinds
    assert "MISSING_SESSION" in kinds
    assert any(i.session_date == date(2022, 1, 5) for i in issues if i.issue_type == "MISSING_SESSION")
