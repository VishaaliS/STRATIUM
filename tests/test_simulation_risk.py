"""Independently runnable integration tests for S5 position sizing."""

import pytest

from stratium.core.errors import InvalidConfigError
from stratium.simulation.risk import size_position


def test_s5_fixture_sizes_exactly_227_shares() -> None:
    # SPEC.md §S5: equity 1,000,000, 0.5% risk budget (5,000), loss/sh 22 -> 227 shares
    qty = size_position(
        equity_inr=1_000_000.0,
        entry_price_inr=100.0,
        planned_loss_per_share_inr=22.0,
        planned_loss_pct=0.005,
        max_stock_weight=0.15,
        fee_rate=0.001,
    )
    assert qty == 227


def test_size_position_respects_cash_including_fees_and_rejects_bad_distance() -> None:
    # Only enough cash for 9 shares with 0.1% fee (10 * 100.1 = 1001 > 1000)
    qty = size_position(
        equity_inr=1_000_000.0,
        entry_price_inr=100.0,
        planned_loss_per_share_inr=1.0,
        available_cash_inr=1_000.0,
        fee_rate=0.001,
    )
    assert qty == 9

    with pytest.raises(InvalidConfigError):
        size_position(1_000_000.0, 100.0, 0.0)
