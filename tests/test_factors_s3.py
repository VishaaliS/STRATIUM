"""Independently runnable integration tests for S3 five-factor daily controls."""

from datetime import date, timedelta

import pytest

from stratium.data.cache import MarketBar
from stratium.factors.s3_controls import compute_s3_daily_score


def _make_rising_series(symbol: str, n: int, *, start_price: float = 100.0, step: float = 1.0) -> list[MarketBar]:
    bars: list[MarketBar] = []
    d = date(2020, 1, 1)
    for i in range(n):
        c = start_price + i * step
        bars.append(
            MarketBar(
                symbol=symbol,
                session_date=d,
                open=c - 0.5,
                high=c + 1.0,
                low=c - 1.0,
                close=c,
                volume=1000.0 + i,
            )
        )
        d += timedelta(days=1)
    return bars


def test_s3_hand_checked_exact_buy_and_future_invariance() -> None:
    stock = _make_rising_series("TEST", 220, start_price=100.0, step=2.0)
    bench = _make_rising_series("NIFTY50", 220, start_price=100.0, step=0.5)
    cutoff = stock[209].session_date

    base = compute_s3_daily_score("TEST", stock, bench, cutoff)
    assert base.eligible is True
    assert base.signal == "BUY"
    # F1=+1, F2=+1, F3=+1 (increasing volume & C>O), F4=+1 (stock R20 > bench R20), F5=+1 -> +1.0
    assert [f.score for f in base.factors] == [1.0, 1.0, 1.0, 1.0, 1.0]
    assert base.composite_score == pytest.approx(1.0)
    assert sum(f.contribution or 0.0 for f in base.factors) == pytest.approx(1.0)

    # Mutate all future prices after cutoff — earlier votes MUST be identical.
    mutated_stock = [
        b.model_copy(update={"close": 1.0, "open": 1.0, "low": 1.0, "high": 1.0})
        if b.session_date > cutoff
        else b
        for b in stock
    ]
    after = compute_s3_daily_score("TEST", mutated_stock, bench, cutoff)
    assert after == base


def test_s3_exact_tie_at_0_60_triggers_buy() -> None:
    # F1=+1, F2=+1, F3=0 (flat volume), F4=0 (same R20), F5=+1 -> (1+1+0+0+1)*0.2 = 0.60
    stock = _make_rising_series("TEST", 210, start_price=100.0, step=1.0)
    bench = _make_rising_series("NIFTY50", 210, start_price=100.0, step=1.0)
    # Set last bar volume <= 20d avg to force F3 = 0
    last = stock[-1]
    stock[-1] = last.model_copy(update={"volume": 10.0})

    res = compute_s3_daily_score("TEST", stock, bench, last.session_date)
    assert res.eligible is True
    assert [f.score for f in res.factors] == [1.0, 1.0, 0.0, 0.0, 1.0]
    assert res.composite_score == pytest.approx(0.60)
    assert res.signal == "BUY"


def test_s3_blocks_incomplete_warmup_and_missing_benchmark() -> None:
    stock = _make_rising_series("TEST", 120)
    bench = _make_rising_series("NIFTY50", 120)
    blocked = compute_s3_daily_score("TEST", stock, bench, stock[-1].session_date)
    assert blocked.eligible is False
    assert blocked.signal == "BLOCKED"
    assert "warm-up" in (blocked.blocked_reason or "").lower()

    stock_full = _make_rising_series("TEST", 210)
    missing_bench = compute_s3_daily_score("TEST", stock_full, [], stock_full[-1].session_date)
    assert missing_bench.eligible is False
    assert missing_bench.signal == "BLOCKED"
    assert "benchmark" in (missing_bench.blocked_reason or "").lower()
