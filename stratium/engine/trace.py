"""Offline deterministic five-vote trace runner for STR-001."""

from __future__ import annotations

import hashlib
import json
import subprocess
from typing import Any

from stratium import SCHEMA_VERSION
from stratium.core.config import StratiumConfig, validate_config
from stratium.core.contracts import (
    ActionType,
    Decision,
    ExecutionFill,
    FactorSnapshot,
    PartitionType,
    RunManifest,
    TradeReceipt,
)
from stratium.engine.fixture import load_seeded_five_vote_fixture


def _source_revision() -> str:
    """Return current git short SHA if available, else deterministic fallback."""
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            check=True,
            capture_output=True,
            text=True,
            timeout=2,
        )
        sha = result.stdout.strip()
        if sha:
            return sha
    except Exception:
        pass
    return "offline-local"


def _compute_checksum(payload: dict[str, Any]) -> str:
    canonical = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), allow_nan=False
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def run_seeded_trace(
    raw_config: StratiumConfig | dict[str, Any] | None = None,
    *,
    source_revision: str | None = None,
) -> TradeReceipt:
    """Run the seeded synthetic five-vote fixture and return a typed TradeReceipt.

    Offline, deterministic, and strictly synthetic until STR-002 introduces
    permitted NSE historical data.
    """
    cfg = validate_config(raw_config)
    fixture = load_seeded_five_vote_fixture()

    digest = cfg.canonical_digest()
    run_id = f"syn-v1-s{cfg.seed}-{digest[:8]}"
    receipt_id = f"rcpt-{run_id}-001"
    decision_id = f"dec-{run_id}-001"
    entry_fill_id = f"fill-{run_id}-buy-001"
    exit_fill_id = f"fill-{run_id}-sell-001"

    composite_score = round(sum(v.score * v.weight for v in fixture.votes), 6)
    positive_votes = sum(1 for v in fixture.votes if v.vote > 0)
    raw_signal = ActionType.BUY if composite_score >= cfg.buy_threshold else ActionType.STAY_OUT

    proposed_qty = fixture.quantity
    proposed_gross = proposed_qty * fixture.entry_price_inr
    proposed_weight = proposed_gross / cfg.starting_cash_inr
    risk_gate_passed = proposed_weight <= cfg.max_position_weight and proposed_gross <= cfg.starting_cash_inr

    if raw_signal == ActionType.BUY and risk_gate_passed:
        final_action = ActionType.BUY
        approved_qty = proposed_qty
        risk_gate_note = (
            f"Passed: position weight {proposed_weight:.1%} <= cap {cfg.max_position_weight:.0%} "
            f"and gross INR {proposed_gross:,.2f} <= cash INR {cfg.starting_cash_inr:,.2f}."
        )
        reason = (
            f"Five-factor composite score {composite_score:+.2f} >= buy threshold "
            f"{cfg.buy_threshold:+.2f} ({positive_votes}/5 positive votes); risk gate passed."
        )
    elif raw_signal == ActionType.BUY and not risk_gate_passed:
        final_action = ActionType.STAY_OUT
        approved_qty = 0
        risk_gate_note = (
            f"Blocked: position weight {proposed_weight:.1%} exceeds cap "
            f"{cfg.max_position_weight:.0%} or available cash."
        )
        reason = (
            f"Signal was BUY (composite {composite_score:+.2f} >= {cfg.buy_threshold:+.2f}), "
            f"but risk gate blocked entry."
        )
    else:
        final_action = ActionType.STAY_OUT
        approved_qty = 0
        risk_gate_note = "Not triggered: raw signal did not request an entry."
        reason = (
            f"Five-factor composite score {composite_score:+.2f} < buy threshold "
            f"{cfg.buy_threshold:+.2f}; remained flat."
        )

    factors = FactorSnapshot(
        schema_version=SCHEMA_VERSION,
        run_id=run_id,
        instrument=fixture.instrument,
        cutoff=fixture.as_of_date,
        votes=fixture.votes,
        normalization="fixed-equal-weight-v1",
    )

    decision = Decision(
        schema_version=SCHEMA_VERSION,
        decision_id=decision_id,
        run_id=run_id,
        instrument=fixture.instrument,
        as_of_date=fixture.as_of_date,
        prior_position_qty=0,
        composite_score=composite_score,
        buy_threshold=cfg.buy_threshold,
        raw_signal=raw_signal,
        risk_gate_passed=risk_gate_passed,
        risk_gate_note=risk_gate_note,
        final_action=final_action,
        proposed_qty=proposed_qty,
        approved_qty=approved_qty,
        reason=reason,
    )

    # Exact unrounded arithmetic; end-only rounding for reported INR totals.
    # A rejected / STAY_OUT decision must never emit filled trades or P&L.
    if final_action == ActionType.BUY and approved_qty > 0:
        exec_qty = approved_qty
        buy_gross = exec_qty * fixture.entry_price_inr
        buy_cost = buy_gross * cfg.fee_rate
        buy_outflow = buy_gross + buy_cost

        sell_gross = exec_qty * fixture.exit_price_inr
        sell_cost = sell_gross * cfg.fee_rate
        sell_inflow = sell_gross - sell_cost

        gross_pnl_exact = sell_gross - buy_gross
        total_costs_exact = buy_cost + sell_cost
        net_pnl_exact = sell_inflow - buy_outflow

        gross_pnl_inr = round(gross_pnl_exact, 2)
        total_costs_inr = round(total_costs_exact, 2)
        net_pnl_inr = round(net_pnl_exact, 2)
        ending_cash_inr = round(cfg.starting_cash_inr + net_pnl_exact, 2)
        deployed_return = round(net_pnl_exact / buy_outflow, 6)
        portfolio_return = round(net_pnl_exact / cfg.starting_cash_inr, 6)

        entry_fill: ExecutionFill | None = ExecutionFill(
            fill_id=entry_fill_id,
            decision_id=decision_id,
            side="BUY",
            instrument=fixture.instrument,
            quantity=exec_qty,
            trade_date=fixture.entry_date,
            execution_timing="NEXT_OPEN",
            price_inr=fixture.entry_price_inr,
            fee_rate=cfg.fee_rate,
            gross_amount_inr=round(buy_gross, 2),
            cost_inr=round(buy_cost, 2),
            net_cash_flow_inr=round(-buy_outflow, 2),
        )

        exit_fill: ExecutionFill | None = ExecutionFill(
            fill_id=exit_fill_id,
            decision_id=decision_id,
            side="SELL",
            instrument=fixture.instrument,
            quantity=exec_qty,
            trade_date=fixture.exit_date,
            execution_timing="NEXT_OPEN",
            price_inr=fixture.exit_price_inr,
            fee_rate=cfg.fee_rate,
            gross_amount_inr=round(sell_gross, 2),
            cost_inr=round(sell_cost, 2),
            net_cash_flow_inr=round(sell_inflow, 2),
        )
        summary = (
            f"SYNTHETIC TRACE · {fixture.instrument} · {final_action.value} {exec_qty} @ "
            f"INR {fixture.entry_price_inr:.2f} -> exit INR {fixture.exit_price_inr:.2f} · "
            f"net INR {net_pnl_inr:,.2f} after INR {total_costs_inr:,.2f} costs."
        )
    else:
        entry_fill = None
        exit_fill = None
        gross_pnl_inr = 0.0
        total_costs_inr = 0.0
        net_pnl_inr = 0.0
        ending_cash_inr = round(cfg.starting_cash_inr, 2)
        deployed_return = 0.0
        portfolio_return = 0.0
        summary = (
            f"SYNTHETIC TRACE · {fixture.instrument} · {final_action.value} · "
            f"no order executed (raw signal {raw_signal.value}); cash unchanged at "
            f"INR {ending_cash_inr:,.2f}."
        )

    rev = source_revision or _source_revision()
    checksum_payload = {
        "schema_version": SCHEMA_VERSION,
        "run_id": run_id,
        "receipt_id": receipt_id,
        "partition": cfg.partition.value,
        "mode": cfg.mode.value,
        "config": cfg.model_dump(mode="json"),
        "fixture_version": fixture.fixture_version,
        "factors": factors.model_dump(mode="json"),
        "decision": decision.model_dump(mode="json"),
        "entry_fill": entry_fill.model_dump(mode="json") if entry_fill else None,
        "exit_fill": exit_fill.model_dump(mode="json") if exit_fill else None,
        "net_pnl_inr": net_pnl_inr,
        "ending_cash_inr": ending_cash_inr,
    }
    checksum = _compute_checksum(checksum_payload)

    manifest = RunManifest(
        schema_version=SCHEMA_VERSION,
        run_id=run_id,
        parent_run_id=None,
        partition=cfg.partition,
        mode=cfg.mode,
        data_source=fixture.data_source,
        synthetic=(cfg.partition == PartitionType.SYNTHETIC),
        universe=cfg.universe,
        start_date=fixture.start_date,
        end_date=fixture.end_date,
        as_of_date=fixture.as_of_date,
        seed=cfg.seed,
        config_version=cfg.config_version,
        scoring_mode=cfg.scoring_mode,
        allocation_mode=cfg.allocation_mode,
        risk_mode=cfg.risk_mode,
        execution_mode=cfg.execution_mode,
        source_revision=rev,
        checksum=checksum,
        currency="INR",
        permitted_for_read=True,
    )
    provenance_note = (
        "Synthetic seeded fixture (STR-001). Not real NSE market data. "
        "Reproducible offline from the same config and seed."
    )
    warnings = (
        "SYNTHETIC_DATA: This run uses a seeded fixture for vertical-slice verification only.",
    )

    return TradeReceipt(
        schema_version=SCHEMA_VERSION,
        receipt_id=receipt_id,
        run_id=run_id,
        checksum=checksum,
        manifest=manifest,
        factors=factors,
        decision=decision,
        entry_fill=entry_fill,
        exit_fill=exit_fill,
        starting_cash_inr=round(cfg.starting_cash_inr, 2),
        ending_cash_inr=ending_cash_inr,
        gross_pnl_inr=gross_pnl_inr,
        total_costs_inr=total_costs_inr,
        net_pnl_inr=net_pnl_inr,
        deployed_return=deployed_return,
        portfolio_return=portfolio_return,
        summary=summary,
        provenance_note=provenance_note,
        warnings=warnings,
    )
