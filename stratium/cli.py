"""CLI entry point for STRATIUM (STR-001)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from stratium.core.contracts import TradeReceipt
from stratium.core.errors import StratiumError
from stratium.data import (
    DEFAULT_CACHE_DIR,
    DEFAULT_RAW_DIR,
    WARMUP_START,
    build_dev_snapshot_from_yahoo_cache,
    get_exposure_inventory,
    get_partition_policy,
    load_cached_series,
    query_permitted_bars,
)
from stratium.data.reconcile import build_reconciliation_demo
from stratium.engine.trace import run_seeded_trace
from stratium.factors import compute_s3_daily_score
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

    data_p = sub.add_parser("data", help="Inspect exposure policy and offline NSE cache.")
    data_sub = data_p.add_subparsers(dest="data_command", required=True)

    snap_p = data_sub.add_parser("snapshot", help="Build offline dev snapshot from local Yahoo cache.")
    snap_p.add_argument("--symbol", default="INFY")
    snap_p.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW_DIR)
    snap_p.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE_DIR)
    snap_p.add_argument("--json", action="store_true", dest="as_json")

    cov_p = data_sub.add_parser("coverage", help="Show offline coverage report for a cached symbol.")
    cov_p.add_argument("--symbol", default="INFY")
    cov_p.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE_DIR)
    cov_p.add_argument("--json", action="store_true", dest="as_json")

    exp_p = data_sub.add_parser("exposure", help="Show partition boundaries and prior-exposure audit.")
    exp_p.add_argument("--json", action="store_true", dest="as_json")

    rng_p = data_sub.add_parser("range", help="Query permitted bars for a date window (enforces seal).")
    rng_p.add_argument("--symbol", default="INFY")
    rng_p.add_argument("--start", required=True)
    rng_p.add_argument("--end", required=True)
    rng_p.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE_DIR)
    rng_p.add_argument("--json", action="store_true", dest="as_json")

    data_sub.add_parser("reconcile-demo", help="Show raw vs corrected split/dividend/session demo.")

    fac_p = sub.add_parser("factors", help="Compute and explain daily S3 five-factor scores.")
    fac_sub = fac_p.add_subparsers(dest="factors_command", required=True)
    score_p = fac_sub.add_parser("score", help="Explain the S3 five-factor score for a permitted date.")
    score_p.add_argument("--symbol", default="INFY")
    score_p.add_argument("--date", required=True, dest="as_of_date")
    score_p.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE_DIR)
    score_p.add_argument("--json", action="store_true", dest="as_json")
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

        if args.command == "data":
            if args.data_command == "snapshot":
                reports = build_dev_snapshot_from_yahoo_cache(
                    raw_dir=args.raw_dir,
                    cache_dir=args.cache_dir,
                    symbol=args.symbol,
                )
                if args.as_json:
                    print(
                        json.dumps(
                            {k: v.model_dump(mode="json") for k, v in reports.items()},
                            indent=2,
                            sort_keys=True,
                        )
                    )
                else:
                    for sym, rep in reports.items():
                        print(
                            f"{sym} ({rep.vendor_symbol}): {rep.first_date} -> {rep.last_date} | "
                            f"warmup={rep.warmup_bars} dev={rep.development_bars} | "
                            f"dups={rep.duplicate_count} impossible={rep.impossible_count} "
                            f"missing={rep.missing_vs_benchmark_count} | sha256={rep.checksum[:12]}"
                        )
                return 0

            if args.data_command == "coverage":
                series = load_cached_series(args.symbol, cache_dir=args.cache_dir)
                rep = series.coverage
                if args.as_json:
                    print(json.dumps(rep.model_dump(mode="json"), indent=2, sort_keys=True))
                else:
                    print(f"Symbol       : {rep.symbol} ({rep.vendor_symbol})")
                    print(f"Range        : {rep.first_date} -> {rep.last_date}")
                    print(f"Bars         : {rep.total_bars} (warmup={rep.warmup_bars}, dev={rep.development_bars})")
                    print(
                        f"Quality      : dups={rep.duplicate_count}, impossible={rep.impossible_count}, "
                        f"missing_vs_benchmark={rep.missing_vs_benchmark_count}"
                    )
                    print(f"Checksum     : {rep.checksum}")
                    print(f"Source       : {rep.source}")
                    print(f"Terms        : {rep.redistribution_terms}")
                return 0

            if args.data_command == "exposure":
                payload = {
                    "partitions": [p.model_dump(mode="json") for p in get_partition_policy()],
                    "exposure_inventory": [e.model_dump(mode="json") for e in get_exposure_inventory()],
                }
                if args.as_json:
                    print(json.dumps(payload, indent=2, sort_keys=True))
                else:
                    print("PARTITION POLICY")
                    for p in get_partition_policy():
                        flag = "PERMITTED" if p.permitted_for_dev_read else "SEALED"
                        print(f"  {p.name:<15} {p.start_date} -> {p.end_date}  [{flag}]  {p.permitted_actions}")
                    print("EXPOSURE INVENTORY")
                    for e in get_exposure_inventory():
                        print(f"  {e.record_id}: {e.date_range} | {e.exposure_type} | {e.source}")
                return 0

            if args.data_command == "range":
                bars = query_permitted_bars(
                    args.symbol,
                    args.start,
                    args.end,
                    cache_dir=args.cache_dir,
                )
                if args.as_json:
                    print(
                        json.dumps(
                            {
                                "symbol": args.symbol.upper(),
                                "start": args.start,
                                "end": args.end,
                                "count": len(bars),
                                "first_date": bars[0].session_date.isoformat() if bars else None,
                                "last_date": bars[-1].session_date.isoformat() if bars else None,
                            },
                            indent=2,
                            sort_keys=True,
                        )
                    )
                else:
                    print(
                        f"{args.symbol.upper()} [{args.start} -> {args.end}]: "
                        f"{len(bars)} permitted bars returned."
                    )
                return 0

            if args.data_command == "reconcile-demo":
                rep = build_reconciliation_demo()
                print(json.dumps(rep.model_dump(mode="json"), indent=2, sort_keys=True))
                return 0

        if args.command == "factors" and args.factors_command == "score":
            stock_bars = query_permitted_bars(
                args.symbol, WARMUP_START, args.as_of_date, cache_dir=args.cache_dir
            )
            bench_bars = query_permitted_bars(
                "NIFTY50", WARMUP_START, args.as_of_date, cache_dir=args.cache_dir
            )
            explanation = compute_s3_daily_score(
                args.symbol, stock_bars, bench_bars, args.as_of_date
            )
            if args.as_json:
                print(json.dumps(explanation.model_dump(mode="json"), indent=2, sort_keys=True))
            else:
                print(
                    f"S3 FIVE-FACTOR SCORE · {explanation.symbol} vs {explanation.benchmark_symbol} "
                    f"as of {explanation.as_of_date}  [{explanation.signal}]"
                )
                print(f"Reason: {explanation.reason}")
                if explanation.composite_score is not None:
                    print(f"Composite: {explanation.composite_score:+.4f} (threshold {explanation.buy_threshold:+.2f})")
                for f in explanation.factors:
                    sc = f"{f.score:+.4f}" if f.score is not None else "   N/A"
                    ct = f"{f.contribution:+.4f}" if f.contribution is not None else "   N/A"
                    print(f"  F{f.index} {f.label:<21} score {sc}  wt {f.weight:.2f}  contrib {ct} | {f.evidence}")
            return 0

    except StratiumError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
