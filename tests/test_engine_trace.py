"""Independently runnable integration tests for the deterministic trace engine."""

import pytest

from stratium.core.contracts import ActionType
from stratium.core.errors import InvalidConfigError
from stratium.engine.trace import run_seeded_trace


def test_seeded_trace_matches_spec_net_pnl_fixture() -> None:
    receipt = run_seeded_trace(source_revision="testrev")

    # Five ordered votes summing to weight 1.0
    assert [v.index for v in receipt.factors.votes] == [1, 2, 3, 4, 5]
    assert sum(v.weight for v in receipt.factors.votes) == pytest.approx(1.0)

    # Composite = (0.82 + 0.74 + 0.91 + 0.63 - 0.20) * 0.20 = 0.58
    assert receipt.decision.composite_score == pytest.approx(0.58)
    assert receipt.decision.raw_signal == ActionType.BUY
    assert receipt.decision.risk_gate_passed is True
    assert receipt.decision.final_action == ActionType.BUY

    # SPEC.md exact example: buy 227 @ 100, sell @ 103, 0.1%/side -> 634.92 net
    assert receipt.entry_fill.quantity == 227
    assert receipt.entry_fill.price_inr == 100.0
    assert receipt.exit_fill.price_inr == 103.0
    assert receipt.gross_pnl_inr == 681.0
    assert receipt.total_costs_inr == 46.08
    assert receipt.net_pnl_inr == 634.92
    assert receipt.starting_cash_inr == 100_000.0
    assert receipt.ending_cash_inr == 100_634.92
    assert receipt.manifest.synthetic is True


def test_seeded_trace_is_reproducible_offline() -> None:
    r1 = run_seeded_trace({"seed": 42}, source_revision="fixedsha")
    r2 = run_seeded_trace({"seed": 42}, source_revision="fixedsha")
    assert r1.run_id == r2.run_id
    assert r1.receipt_id == r2.receipt_id
    assert r1.checksum == r2.checksum
    assert r1.model_dump() == r2.model_dump()


def test_seeded_trace_rejects_invalid_config_before_running() -> None:
    with pytest.raises(InvalidConfigError):
        run_seeded_trace({"scoring_mode": "invalid-mode"})


def test_higher_threshold_blocks_signal_cleanly() -> None:
    receipt = run_seeded_trace({"buy_threshold": 0.75}, source_revision="testrev")
    assert receipt.decision.raw_signal == ActionType.STAY_OUT
    assert receipt.decision.final_action == ActionType.STAY_OUT
    assert receipt.decision.approved_qty == 0
    assert receipt.entry_fill is None
    assert receipt.exit_fill is None
    assert receipt.gross_pnl_inr == 0.0
    assert receipt.total_costs_inr == 0.0
    assert receipt.net_pnl_inr == 0.0
    assert receipt.ending_cash_inr == receipt.starting_cash_inr


def test_tighter_position_cap_triggers_risk_veto() -> None:
    receipt = run_seeded_trace({"max_position_weight": 0.20}, source_revision="testrev")
    assert receipt.decision.raw_signal == ActionType.BUY
    assert receipt.decision.risk_gate_passed is False
    assert receipt.decision.final_action == ActionType.STAY_OUT
    assert receipt.decision.approved_qty == 0
    assert receipt.entry_fill is None
    assert receipt.exit_fill is None
    assert receipt.net_pnl_inr == 0.0
    assert receipt.ending_cash_inr == receipt.starting_cash_inr
