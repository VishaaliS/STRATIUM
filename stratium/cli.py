"""CLI entry point for STRATIUM (STR-001)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from stratium.core.contracts import TradeReceipt
from stratium.core.errors import StratiumError
from stratium.engine.trace import run_seeded_trace
from stratium.storage.store import DEFAULT_RUNS_DIR, RunStore


def format_receipt(receipt: TradeReceipt) -> str:
    """Render a concise, human-readable decision receipt matching the web view."""
    m = receipt.manifest
    d = receipt.decision
    lines = [
        "=" * 68,
        f"STRATIUM DECISION RECEIPT  [{m.partition.value}]",
        "=" * 68,
        f"Receipt ID   : {receipt.receipt_id}",
        f"Run ID       : {receipt.run_id}",
        f"Checksum     : {receipt.checksum}",
        f"Schema       : {receipt.schema_version}",
        f"As-of Date   : {m.as_of_date}  (window {m.start_date} -> {m.end_date})",
        f"Data Source  : {m.data_source}",
        f"Universe     : {m.universe}  |  Seed: {m.seed}  |  Rev: {m.source_revision}",
        "-" * 68,
        f"FIVE FACTORS ({receipt.factors.normalization})",
    ]
    for v in receipt.factors.votes:
        lines.append(
            f"  {v.index}. {v.label:<18} score {v.score:+.2f}  vote {v.vote:+d}  wt {v.weight:.2f}  | {v.evidence}"
        )
    lines.extend(
        [
            "-" * 68,
            f"Decision ID  : {d.decision_id}",
            f"Composite    : {d.composite_score:+.4f}  (threshold {d.buy_threshold:+.2f})",
            f"Signal       : {d.raw_signal.value}  ->  Final Action: {d.final_action.value}",
            f"Risk Gate    : {'PASS' if d.risk_gate_passed else 'BLOCK'} — {d.risk_gate_note}",
            f"Reason       : {d.reason}",
            "-" * 68,
            "EXECUTION & LEDGER (INR, end-only rounding)",
        ]
    )
    if receipt.entry_fill and receipt.exit_fill:
        lines.extend(
            [
                (
                    f"  Entry ({receipt.entry_fill.fill_id}): BUY {receipt.entry_fill.quantity} "
                    f"{receipt.entry_fill.instrument} on {receipt.entry_fill.trade_date} "
                    f"@ {receipt.entry_fill.price_inr:,.2f} (cost {receipt.entry_fill.cost_inr:,.2f})"
                ),
                (
                    f"  Exit  ({receipt.exit_fill.fill_id}): SELL {receipt.exit_fill.quantity} "
                    f"{receipt.exit_fill.instrument} on {receipt.exit_fill.trade_date} "
                    f"@ {receipt.exit_fill.price_inr:,.2f} (cost {receipt.exit_fill.cost_inr:,.2f})"
                ),
            ]
        )
    else:
        lines.append("  No trade executed (signal stayed out or was blocked by risk gate).")
    lines.extend(
        [
            f"  Starting Cash : INR {receipt.starting_cash_inr:,.2f}",
            f"  Gross P&L     : INR {receipt.gross_pnl_inr:,.2f}",
            f"  Total Costs   : INR {receipt.total_costs_inr:,.2f}",
            f"  Net P&L       : INR {receipt.net_pnl_inr:,.2f}",
            f"  Ending Cash   : INR {receipt.ending_cash_inr:,.2f}",
            f"  Deployed Ret  : {receipt.deployed_return:+.4%}",
            f"  Portfolio Ret : {receipt.portfolio_return:+.4%}",
            "-" * 68,
            f"Provenance   : {receipt.provenance_note}",
            "=" * 68,
        ]
    )
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="stratium", description="STRATIUM research CLI")
    parser.add_argument(
        "--runs-dir",
        type=Path,
        default=DEFAULT_RUNS_DIR,
        help="Directory holding persisted run artifacts (default: data/runs).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    trace_p = sub.add_parser("trace", help="Run the seeded synthetic five-vote trace.")
    trace_p.add_argument("--seed", type=int, default=42)
    trace_p.add_argument("--buy-threshold", type=float, default=0.50)
    trace_p.add_argument("--max-position-weight", type=float, default=0.30)
    trace_p.add_argument("--scoring-mode", default="fixed-five-vote-v1")
    trace_p.add_argument("--json", action="store_true", dest="as_json")

    show_p = sub.add_parser("show", help="Show a persisted run receipt.")
    show_p.add_argument("run_id")
    show_p.add_argument("--json", action="store_true", dest="as_json")

    list_p = sub.add_parser("list", help="List permitted persisted runs.")
    list_p.add_argument("--json", action="store_true", dest="as_json")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    store = RunStore(args.runs_dir)

    try:
        if args.command == "trace":
            receipt = run_seeded_trace(
                {
                    "seed": args.seed,
                    "buy_threshold": args.buy_threshold,
                    "max_position_weight": args.max_position_weight,
                    "scoring_mode": args.scoring_mode,
                }
            )
            store.save_receipt(receipt)
            if args.as_json:
                print(json.dumps(receipt.model_dump(mode="json"), indent=2, sort_keys=True))
            else:
                print(format_receipt(receipt))
            return 0

        if args.command == "show":
            receipt = store.load_receipt(args.run_id)
            if args.as_json:
                print(json.dumps(receipt.model_dump(mode="json"), indent=2, sort_keys=True))
            else:
                print(format_receipt(receipt))
            return 0

        if args.command == "list":
            manifests = store.list_runs()
            if args.as_json:
                print(
                    json.dumps(
                        [m.model_dump(mode="json") for m in manifests],
                        indent=2,
                        sort_keys=True,
                    )
                )
            elif not manifests:
                print("No permitted runs found. Run `python -m stratium trace` first.")
            else:
                for m in manifests:
                    print(f"{m.run_id}\t{m.partition.value}\t{m.as_of_date}\t{m.data_source}")
            return 0

    except StratiumError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
