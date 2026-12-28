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
from stratium.portfolio import (
    DEFAULT_ALLOCATION_DIR,
    DEFAULT_MEMBERSHIP_DIR,
    DEFAULT_TARGET_ALLOCATION_DIR,
    build_allocation_failure_fixture,
    build_allocation_success_fixture,
    build_competing_buys_fixture,
    build_membership_failure_fixture,
    build_membership_intervals,
    build_membership_success_fixture,
    build_target_allocation_report,
    compare_membership_sensitivity,
    get_symbol_aliases,
    get_verified_dev_events,
    load_fixed_universe_bars,
    persist_membership_intervals,
    replay_fixed_universe,
    save_allocation_report,
    save_target_allocation_report,
    scan_session,
)
from stratium.reporting import (
    DEFAULT_ABLATIONS_DIR,
    DEFAULT_NET_WORTH_DIR,
    build_ablation_fixture_report,
    build_e0_e1_report,
    build_net_worth_report,
    build_performance_fixture_report,
    export_report_csv,
    list_ablation_trials,
    load_ablation_report,
    run_factor_ablation,
    save_ablation_report,
    save_net_worth_report,
)
from stratium.research import (
    DEFAULT_ADAPTATION_DIR,
    DEFAULT_COUNTERFACTUAL_DIR,
    DEFAULT_FLAGSHIP_DIR,
    DEFAULT_FORECASTS_DIR,
    DEFAULT_LAB_DIR,
    DEFAULT_LABELS_DIR,
    DEFAULT_EXTERNAL_SIGNALS_DIR,
    DEFAULT_SUBSTITUTIONS_DIR,
    DEFAULT_VALIDATION_DIR,
    build_adaptation_failure_fixture,
    build_adaptation_success_fixture,
    build_challenge_decision_report,
    build_external_signals_failure_fixture,
    build_external_signals_success_fixture,
    build_flagship_success_fixture,
    build_flagship_zero_change_fixture,
    build_forecast_failure_fixture,
    build_forecast_success_fixture,
    build_lab_comparison_fixture,
    build_label_audit_failure_fixture,
    build_label_audit_success_fixture,
    build_substitutions_failure_fixture,
    build_substitutions_success_fixture,
    build_validation_failure_fixture,
    build_validation_success_fixture,
    evaluate_flagship_hypothesis,
    list_allowed_configs,
    list_cached_comparisons,
    run_controlled_comparison,
    save_adaptation_report,
    save_comparison_report,
    save_counterfactual_report,
    save_external_signals_report,
    save_flagship_report,
    save_substitutions_report,
    save_validation_report,
    save_forecast_report,
    save_label_audit_report,
)
from stratium.simulation import (
    DEFAULT_EXITS_SIZING_DIR,
    DEFAULT_MARKET_REPLAY_DIR,
    DEFAULT_RISK_DIR,
    DEFAULT_STRESS_DIR,
    build_execution_stress_failure_fixture,
    build_execution_stress_success_fixture,
    build_exit_sizing_failure_fixture,
    build_exit_sizing_success_fixture,
    build_market_replay_report,
    build_risk_halt_fixture,
    save_execution_stress_report,
    save_exit_sizing_report,
    save_market_replay_report,
    build_risk_veto_fixture,
    build_s5_gap_overshoot_timeline,
    build_s5_halt_timeline,
    build_s5_round_trip_timeline,
    replay_single_stock,
    save_risk_report,
)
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

    sim_p = sub.add_parser("sim", help="Replay protected positions and S5 fixtures.")
    sim_sub = sim_p.add_subparsers(dest="sim_command", required=True)
    sim_fix = sim_sub.add_parser("fixtures", help="Show S5 round-trip, gap-overshoot and halt fixtures.")
    sim_fix.add_argument("--json", action="store_true", dest="as_json")

    sim_rep = sim_sub.add_parser("replay", help="Replay one cached NSE stock over permitted dates.")
    sim_rep.add_argument("--symbol", default="INFY")
    sim_rep.add_argument("--start", default="2017-01-01")
    sim_rep.add_argument("--end", default="2022-12-30")
    sim_rep.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE_DIR)
    sim_rep.add_argument("--json", action="store_true", dest="as_json")

    pf_p = sub.add_parser("portfolio", help="Scan and replay the fixed NIFTY50 portfolio.")
    pf_sub = pf_p.add_subparsers(dest="portfolio_command", required=True)
    pf_fx = pf_sub.add_parser("fixture", help="Show the STR-005 competing-BUYs allocation fixture.")
    pf_fx.add_argument("--json", action="store_true", dest="as_json")

    pf_scan = pf_sub.add_parser("scan", help="Scan and rank fixed-universe stocks on a permitted date.")
    pf_scan.add_argument("--date", default="2022-12-30", dest="as_of_date")
    pf_scan.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW_DIR)
    pf_scan.add_argument("--json", action="store_true", dest="as_json")

    pf_rep = pf_sub.add_parser("replay", help="Replay the fixed universe with shared cash.")
    pf_rep.add_argument("--start", default="2022-01-03")
    pf_rep.add_argument("--end", default="2022-12-30")
    pf_rep.add_argument("--symbols", default="", help="Comma-separated subset of symbols (optional).")
    pf_rep.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW_DIR)
    pf_rep.add_argument("--json", action="store_true", dest="as_json")

    rep_p = sub.add_parser("report", help="Compare E1 portfolio against E0 NIFTY50.")
    rep_sub = rep_p.add_subparsers(dest="report_command", required=True)
    rep_fx = rep_sub.add_parser("fixture", help="Show the STR-006 complete/no-trade/9pct-DD fixture.")
    rep_fx.add_argument("--json", action="store_true", dest="as_json")
    rep_fx.add_argument("--csv", action="store_true", dest="as_csv")

    rep_cmp = rep_sub.add_parser("e0e1", help="Compare E1 portfolio against E0 NIFTY50 (>= 2 years).")
    rep_cmp.add_argument("--start", default="2020-01-01")
    rep_cmp.add_argument("--end", default="2022-12-30")
    rep_cmp.add_argument("--symbols", default="INFY,TCS,RELIANCE,HDFCBANK,ICICIBANK")
    rep_cmp.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW_DIR)
    rep_cmp.add_argument("--json", action="store_true", dest="as_json")
    rep_cmp.add_argument("--csv", action="store_true", dest="as_csv")

    abl_p = sub.add_parser("ablation", help="Run or inspect five-factor leave-one-out ablation reports.")
    abl_sub = abl_p.add_subparsers(dest="ablation_command", required=True)

    abl_fx = abl_sub.add_parser("fixture", help="Show the STR-007 deterministic ablation fixture.")
    abl_fx.add_argument("--after-threshold", type=float, default=0.70)
    abl_fx.add_argument("--json", action="store_true", dest="as_json")

    abl_run = abl_sub.add_parser("run", help="Run all 5 renormalized removals offline and persist trial.")
    abl_run.add_argument("--start", default="2020-01-01")
    abl_run.add_argument("--end", default="2022-12-30")
    abl_run.add_argument("--symbols", default="INFY,TCS,RELIANCE,HDFCBANK,ICICIBANK")
    abl_run.add_argument("--threshold", type=float, default=0.60)
    abl_run.add_argument("--after-threshold", type=float, default=0.70)
    abl_run.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW_DIR)
    abl_run.add_argument("--ablations-dir", type=Path, default=DEFAULT_ABLATIONS_DIR)
    abl_run.add_argument("--json", action="store_true", dest="as_json")

    abl_show = abl_sub.add_parser("show", help="Show a persisted offline ablation report.")
    abl_show.add_argument("--trial-id", default=None)
    abl_show.add_argument("--ablations-dir", type=Path, default=DEFAULT_ABLATIONS_DIR)
    abl_show.add_argument("--json", action="store_true", dest="as_json")

    abl_list = abl_sub.add_parser("list", help="List every retained ablation trial.")
    abl_list.add_argument("--ablations-dir", type=Path, default=DEFAULT_ABLATIONS_DIR)
    abl_list.add_argument("--json", action="store_true", dest="as_json")

    lab_p = sub.add_parser("lab", help="Compare controlled allowlisted runs in the Research Lab.")
    lab_sub = lab_p.add_subparsers(dest="lab_command", required=True)
    lab_cfgs = lab_sub.add_parser("configs", help="List allowlisted Research Lab configurations.")
    lab_cfgs.add_argument("--json", action="store_true", dest="as_json")

    lab_fx = lab_sub.add_parser("fixture", help="Show deterministic STR-008 paired comparison fixture.")
    lab_fx.add_argument("--json", action="store_true", dest="as_json")

    lab_cmp = lab_sub.add_parser("compare", help="Compare two allowlisted configs against simple controls.")
    lab_cmp.add_argument("--a", default="e1-base-t60", dest="config_a")
    lab_cmp.add_argument("--b", default="e1-strict-t70", dest="config_b")
    lab_cmp.add_argument("--start", default="2020-01-01")
    lab_cmp.add_argument("--end", default="2022-12-30")
    lab_cmp.add_argument("--symbols", default="INFY,TCS,RELIANCE,HDFCBANK,ICICIBANK")
    lab_cmp.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW_DIR)
    lab_cmp.add_argument("--lab-dir", type=Path, default=DEFAULT_LAB_DIR)
    lab_cmp.add_argument("--json", action="store_true", dest="as_json")

    lab_list = lab_sub.add_parser("list", help="List cached Research Lab comparisons.")
    lab_list.add_argument("--lab-dir", type=Path, default=DEFAULT_LAB_DIR)
    lab_list.add_argument("--json", action="store_true", dest="as_json")

    lab_flag = lab_sub.add_parser("flagship", help="Evaluate preregistered STR-009 flagship hypothesis vs E1.")
    lab_flag.add_argument("--fixture", action="store_true", help="Show deterministic STR-009 success fixture.")
    lab_flag.add_argument("--zero-change", action="store_true", help="Show deterministic zero-change fixture.")
    lab_flag.add_argument("--start", default="2020-01-01")
    lab_flag.add_argument("--end", default="2022-12-30")
    lab_flag.add_argument("--symbols", default="INFY,TCS,RELIANCE,HDFCBANK,ICICIBANK")
    lab_flag.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW_DIR)
    lab_flag.add_argument("--flagship-dir", type=Path, default=DEFAULT_FLAGSHIP_DIR)
    lab_flag.add_argument("--json", action="store_true", dest="as_json")

    mem_p = sub.add_parser("membership", help="Historical membership intervals and fixed-vs-historical sensitivity (STR-010).")
    mem_sub = mem_p.add_subparsers(dest="membership_command", required=True)
    mem_iv = mem_sub.add_parser("intervals", help="Build and persist verified DEV membership intervals.")
    mem_iv.add_argument("--membership-dir", type=Path, default=DEFAULT_MEMBERSHIP_DIR)
    mem_iv.add_argument("--json", action="store_true", dest="as_json")

    mem_cmp = mem_sub.add_parser("compare", help="Compare fixed and historical membership sensitivity.")
    mem_cmp.add_argument("--fixture", action="store_true")
    mem_cmp.add_argument("--failure-fixture", action="store_true")
    mem_cmp.add_argument("--start", default="2019-03-29")
    mem_cmp.add_argument("--end", default="2022-12-30")
    mem_cmp.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW_DIR)
    mem_cmp.add_argument("--json", action="store_true", dest="as_json")

    risk_p = sub.add_parser("risk", help="Portfolio Risk Centre veto, halt, and headroom checks (STR-011).")
    risk_sub = risk_p.add_subparsers(dest="risk_command", required=True)
    risk_fx = risk_sub.add_parser("fixture", help="Show and persist STR-011 Risk Centre fixture.")
    risk_fx.add_argument("--mode", choices=("veto", "halt"), default="veto")
    risk_fx.add_argument("--risk-dir", type=Path, default=DEFAULT_RISK_DIR)
    risk_fx.add_argument("--save", action="store_true")
    risk_fx.add_argument("--json", action="store_true", dest="as_json")

    exits_p = sub.add_parser("exits", help="Compare adaptive exits and volatility-based risk sizing (STR-012).")
    exits_sub = exits_p.add_subparsers(dest="exits_command", required=True)
    exits_fx = exits_sub.add_parser("fixture", help="Show and persist STR-012 exit/sizing comparison fixture.")
    exits_fx.add_argument("--mode", choices=("success", "failure"), default="success")
    exits_fx.add_argument("--exits-dir", type=Path, default=DEFAULT_EXITS_SIZING_DIR)
    exits_fx.add_argument("--save", action="store_true")
    exits_fx.add_argument("--json", action="store_true", dest="as_json")

    stress_p = sub.add_parser("stress", help="Audit execution costs, constrained fills, and stress matrix (STR-013).")
    stress_sub = stress_p.add_subparsers(dest="stress_command", required=True)
    stress_fx = stress_sub.add_parser("fixture", help="Show and persist STR-013 execution stress fixture.")
    stress_fx.add_argument("--mode", choices=("success", "failure"), default="success")
    stress_fx.add_argument("--stress-dir", type=Path, default=DEFAULT_STRESS_DIR)
    stress_fx.add_argument("--save", action="store_true")
    stress_fx.add_argument("--json", action="store_true", dest="as_json")

    lbl_p = sub.add_parser("labels", help="Audit triple-barrier/hybrid labels and purged rolling folds (STR-014).")
    lbl_sub = lbl_p.add_subparsers(dest="labels_command", required=True)
    lbl_fx = lbl_sub.add_parser("fixture", help="Show and persist STR-014 label audit fixture.")
    lbl_fx.add_argument("--mode", choices=("success", "failure"), default="success")
    lbl_fx.add_argument("--labels-dir", type=Path, default=DEFAULT_LABELS_DIR)
    lbl_fx.add_argument("--save", action="store_true")
    lbl_fx.add_argument("--json", action="store_true", dest="as_json")

    fc_p = sub.add_parser("forecasts", help="Compare out-of-fold forecasts with observed outcomes (STR-015).")
    fc_sub = fc_p.add_subparsers(dest="forecasts_command", required=True)
    fc_fx = fc_sub.add_parser("fixture", help="Show and persist STR-015 forecast comparison fixture.")
    fc_fx.add_argument("--mode", choices=("success", "failure"), default="success")
    fc_fx.add_argument("--forecasts-dir", type=Path, default=DEFAULT_FORECASTS_DIR)
    fc_fx.add_argument("--save", action="store_true")
    fc_fx.add_argument("--json", action="store_true", dest="as_json")

    ad_p = sub.add_parser("adaptation", help="Replay model adaptation, E2/E3 fusion, drift & fallback (STR-016).")
    ad_sub = ad_p.add_subparsers(dest="adaptation_command", required=True)
    ad_fx = ad_sub.add_parser("fixture", help="Show and persist STR-016 adaptation replay fixture.")
    ad_fx.add_argument("--mode", choices=("success", "failure"), default="success")
    ad_fx.add_argument("--adaptation-dir", type=Path, default=DEFAULT_ADAPTATION_DIR)
    ad_fx.add_argument("--save", action="store_true")
    ad_fx.add_argument("--json", action="store_true", dest="as_json")

    al_p = sub.add_parser("allocation", help="Compare Equal Weight, Risk Parity, E4 optimizer & E5 risk isolation (STR-017).")
    al_sub = al_p.add_subparsers(dest="allocation_command", required=True)
    al_fx = al_sub.add_parser("fixture", help="Show and persist STR-017 allocation comparison fixture.")
    al_fx.add_argument("--mode", choices=("success", "failure"), default="success")
    al_fx.add_argument("--allocation-dir", type=Path, default=DEFAULT_ALLOCATION_DIR)
    al_fx.add_argument("--save", action="store_true")
    al_fx.add_argument("--json", action="store_true", dest="as_json")

    sub_p = sub.add_parser("substitutions", help="Test five independent single-slot factor substitutions (STR-018).")
    sub_sub = sub_p.add_subparsers(dest="substitutions_command", required=True)
    sub_fx = sub_sub.add_parser("fixture", help="Show and persist STR-018 factor substitutions fixture.")
    sub_fx.add_argument("--mode", choices=("success", "failure"), default="success")
    sub_fx.add_argument("--substitutions-dir", type=Path, default=DEFAULT_SUBSTITUTIONS_DIR)
    sub_fx.add_argument("--save", action="store_true")
    sub_fx.add_argument("--json", action="store_true", dest="as_json")

    ext_p = sub.add_parser("external-signals", help="Evaluate point-in-time external signals (STR-019).")
    ext_sub = ext_p.add_subparsers(dest="external_signals_command", required=True)
    ext_fx = ext_sub.add_parser("fixture", help="Show and persist STR-019 external signals fixture.")
    ext_fx.add_argument("--mode", choices=("success", "failure"), default="success")
    ext_fx.add_argument("--external-signals-dir", type=Path, default=DEFAULT_EXTERNAL_SIGNALS_DIR)
    ext_fx.add_argument("--save", action="store_true")
    ext_fx.add_argument("--json", action="store_true", dest="as_json")

    val_p = sub.add_parser("validation", help="Review integrated evidence and uncertainty (STR-020).")
    val_sub = val_p.add_subparsers(dest="validation_command", required=True)
    val_fx = val_sub.add_parser("fixture", help="Show and persist STR-020 Validation Centre fixture.")
    val_fx.add_argument("--mode", choices=("success", "failure"), default="success")
    val_fx.add_argument("--validation-dir", type=Path, default=DEFAULT_VALIDATION_DIR)

    nw_p = sub.add_parser("networth", help="Explore net worth, flow Sankey and dividend income (STR-021).")
    nw_sub = nw_p.add_subparsers(dest="networth_command", required=True)
    nw_fx = nw_sub.add_parser("fixture", help="Build or save deterministic net worth and income fixtures.")
    nw_fx.add_argument("--mode", choices=["success", "failure"], default="success")
    nw_fx.add_argument("--start", dest="start_date", default=None, help="Optional YYYY-MM-DD start date.")
    nw_fx.add_argument("--as-of", dest="as_of_date", default=None, help="Optional YYYY-MM-DD as-of date.")
    nw_fx.add_argument("--save", action="store_true")
    nw_fx.add_argument("--json", dest="as_json", action="store_true")
    nw_fx.add_argument("--net-worth-dir", type=Path, default=DEFAULT_NET_WORTH_DIR)

    av_p = sub.add_parser("allocation-view", help="Compare holdings to target allocation (STR-022).")
    av_sub = av_p.add_subparsers(dest="allocation_view_command", required=True)
    av_fx = av_sub.add_parser("fixture", help="Build or save deterministic target allocation fixtures.")
    av_fx.add_argument("--mode", choices=["success", "failure"], default="success")
    av_fx.add_argument("--save", action="store_true")
    av_fx.add_argument("--json", dest="as_json", action="store_true")
    av_fx.add_argument("--target-allocation-dir", type=Path, default=DEFAULT_TARGET_ALLOCATION_DIR)

    mr_p = sub.add_parser("market-replay", help="Replay market decisions through time (STR-023).")
    mr_sub = mr_p.add_subparsers(dest="market_replay_command", required=True)
    mr_fx = mr_sub.add_parser("fixture", help="Build or save deterministic market replay fixtures.")
    mr_fx.add_argument("--mode", choices=["success", "failure"], default="success")
    mr_fx.add_argument("--save", action="store_true")
    mr_fx.add_argument("--json", dest="as_json", action="store_true")
    mr_fx.add_argument("--market-replay-dir", type=Path, default=DEFAULT_MARKET_REPLAY_DIR)

    cf_p = sub.add_parser("counterfactual", help="Challenge an explained decision (STR-024).")
    cf_sub = cf_p.add_subparsers(dest="counterfactual_command", required=True)
    cf_fx = cf_sub.add_parser("fixture", help="Build or save deterministic counterfactual fixtures.")
    cf_fx.add_argument("--mode", choices=["success", "failure"], default="success")
    cf_fx.add_argument("--sector-cap-pct", type=float, default=35.0)
    cf_fx.add_argument("--policy-mode", choices=["ALL_OR_NOTHING", "PARTIAL_CAP"], default="ALL_OR_NOTHING")
    cf_fx.add_argument("--buy-threshold", type=float, default=0.60)
    cf_fx.add_argument("--other-veto-active", action="store_true")
    cf_fx.add_argument("--save", action="store_true")
    cf_fx.add_argument("--json", dest="as_json", action="store_true")
    cf_fx.add_argument("--counterfactual-dir", type=Path, default=DEFAULT_COUNTERFACTUAL_DIR)
    val_fx.add_argument("--save", action="store_true")
    val_fx.add_argument("--json", action="store_true", dest="as_json")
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

        if args.command == "sim":
            if args.sim_command == "fixtures":
                fixtures = {
                    "round_trip": build_s5_round_trip_timeline().model_dump(mode="json"),
                    "gap_overshoot": build_s5_gap_overshoot_timeline().model_dump(mode="json"),
                    "permanent_halt": build_s5_halt_timeline().model_dump(mode="json"),
                }
                if args.as_json:
                    print(json.dumps(fixtures, indent=2, sort_keys=True))
                else:
                    for key, f in fixtures.items():
                        print(
                            f"{key}: net_pnl=INR {f['net_pnl_inr']:,.2f} | "
                            f"costs=INR {f['total_costs_inr']:,.2f} | "
                            f"max_dd={f['max_drawdown']:.2%} | halted={f['halted']}"
                        )
                return 0

            if args.sim_command == "replay":
                stock_bars = query_permitted_bars(
                    args.symbol, WARMUP_START, args.end, cache_dir=args.cache_dir
                )
                bench_bars = query_permitted_bars(
                    "NIFTY50", WARMUP_START, args.end, cache_dir=args.cache_dir
                )
                tl = replay_single_stock(
                    args.symbol,
                    stock_bars,
                    bench_bars,
                    start_date=args.start,
                    end_date=args.end,
                    name=f"{args.symbol.upper()} S3 Replay ({args.start} → {args.end})",
                )
                if args.as_json:
                    print(json.dumps(tl.model_dump(mode="json"), indent=2, sort_keys=True))
                else:
                    print(
                        f"{tl.name} | fills={len(tl.fills)} | net=INR {tl.net_pnl_inr:,.2f} | "
                        f"costs=INR {tl.total_costs_inr:,.2f} | max_dd={tl.max_drawdown:.2%} | halted={tl.halted}"
                    )
                return 0

        if args.command == "portfolio":
            if args.portfolio_command == "fixture":
                fx = build_competing_buys_fixture()
                if args.as_json:
                    print(json.dumps(fx, indent=2, sort_keys=True))
                else:
                    print(
                        f"{fx['name']} | cash=INR {fx['starting_cash_inr']:,.2f} -> "
                        f"remaining=INR {fx['remaining_cash_inr']:,.2f}"
                    )
                    for a in fx["allocations"]:  # type: ignore[union-attr]
                        print(f"  #{a['rank']} {a['symbol']:<10} {a['status']:<26} qty={a['planned_qty']}")
                return 0

            if args.portfolio_command == "scan":
                snapshot, uni_bars, bench_bars = load_fixed_universe_bars(
                    WARMUP_START, args.as_of_date, raw_dir=args.raw_dir
                )
                result = scan_session(
                    args.as_of_date,
                    uni_bars,
                    bench_bars,
                    universe_id=snapshot.universe_id,
                    missing_symbols=snapshot.missing_symbols,
                )
                if args.as_json:
                    print(json.dumps(result.model_dump(mode="json"), indent=2, sort_keys=True))
                else:
                    print(
                        f"SCAN {result.universe_id} @ {result.as_of_date} | "
                        f"total={result.total_symbols} eligible={result.eligible_count} "
                        f"buys={result.buy_candidate_count} skipped={result.skipped_count}"
                    )
                    for c in result.candidates[:10]:
                        sc = f"{c.composite_score:+.4f}" if c.composite_score is not None else "   N/A"
                        print(f"  #{c.rank:<2} {c.symbol:<12} {c.signal:<11} score={sc} votes={c.positive_votes}/{c.total_votes}")
                return 0

            if args.portfolio_command == "replay":
                sym_list = [s.strip().upper() for s in args.symbols.split(",") if s.strip()] or None
                snapshot, uni_bars, bench_bars = load_fixed_universe_bars(
                    WARMUP_START, args.end, raw_dir=args.raw_dir, symbols=sym_list
                )
                res = replay_fixed_universe(
                    uni_bars,
                    bench_bars,
                    start_date=args.start,
                    end_date=args.end,
                    universe_id=snapshot.universe_id,
                    missing_symbols=snapshot.missing_symbols,
                )
                if args.as_json:
                    print(json.dumps(res.model_dump(mode="json"), indent=2, sort_keys=True))
                else:
                    print(
                        f"PORTFOLIO {res.universe_id} ({res.start_date} -> {res.end_date}) | "
                        f"syms={res.symbols_evaluated} fills={len(res.fills)} "
                        f"net=INR {res.net_pnl_inr:,.2f} costs=INR {res.total_costs_inr:,.2f} "
                        f"max_dd={res.max_drawdown:.2%} reconciled={res.cash_reconciled}"
                    )
                return 0

        if args.command == "report":
            if args.report_command == "fixture":
                report = build_performance_fixture_report()
            else:
                sym_list = [s.strip().upper() for s in args.symbols.split(",") if s.strip()] or None
                snapshot, uni_bars, bench_bars = load_fixed_universe_bars(
                    WARMUP_START, args.end, raw_dir=args.raw_dir, symbols=sym_list
                )
                replay = replay_fixed_universe(
                    uni_bars,
                    bench_bars,
                    start_date=args.start,
                    end_date=args.end,
                    universe_id=snapshot.universe_id,
                    missing_symbols=snapshot.missing_symbols,
                )
                report = build_e0_e1_report(
                    replay, bench_bars, require_two_years=True
                )

            if args.as_csv:
                print(export_report_csv(report), end="")
            elif args.as_json:
                print(json.dumps(report.model_dump(mode="json"), indent=2, sort_keys=True))
            else:
                dd = report.drawdown_episode
                print(
                    f"REPORT {report.report_name} ({report.start_date} -> {report.end_date}) | "
                    f"E1={report.e1_total_return:+.2%} E0={report.e0_total_return:+.2%} "
                    f"excess={report.excess_total_return:+.2%} max_dd={dd.max_drawdown:.2%} "
                    f"recovered={dd.recovered} costs=INR {report.total_costs_inr:,.2f}"
                )
            return 0

        if args.command == "ablation":
            if args.ablation_command == "fixture":
                report = build_ablation_fixture_report(after_threshold=args.after_threshold)
            elif args.ablation_command == "run":
                sym_list = [s.strip().upper() for s in args.symbols.split(",") if s.strip()] or None
                snapshot, uni_bars, bench_bars = load_fixed_universe_bars(
                    WARMUP_START, args.end, raw_dir=args.raw_dir, symbols=sym_list
                )
                report = run_factor_ablation(
                    uni_bars,
                    bench_bars,
                    start_date=args.start,
                    end_date=args.end,
                    universe_id=snapshot.universe_id,
                    buy_threshold=args.threshold,
                    after_threshold=args.after_threshold,
                )
                save_ablation_report(report, base_dir=args.ablations_dir)
            elif args.ablation_command == "show":
                report = load_ablation_report(
                    trial_id=args.trial_id, base_dir=args.ablations_dir
                )
            else:
                trials = list_ablation_trials(base_dir=args.ablations_dir)
                if args.as_json:
                    print(json.dumps(trials, indent=2, sort_keys=True))
                elif not trials:
                    print("No retained ablation trials found. Run `stratium ablation run` first.")
                else:
                    for t in trials:
                        print(
                            f"{t['trial_id']}\t{t['start_date']}->{t['end_date']}\t"
                            f"thr={t['buy_threshold']:.2f}\tret={t['baseline_return']:+.2%}\t"
                            f"sha={t['checksum']}"
                        )
                return 0

            if args.as_json:
                print(json.dumps(report.model_dump(mode="json"), indent=2, sort_keys=True))
            else:
                b = report.baseline
                print(
                    f"ABLATION {report.trial_id} ({report.start_date} -> {report.end_date}) | "
                    f"baseline={b.total_return:+.2%} fills={b.total_fills} "
                    f"max_dd={b.max_drawdown:.2%} offline={report.offline_ready}"
                )
                for v in report.variants:
                    ret_s = f"{v.total_return:+.2%}" if v.total_return is not None else "FAILED"
                    print(
                        f"  [{v.outcome:<9}] {v.label:<34} ret={ret_s:<8} fills={v.total_fills:<4} "
                        f"delta_fills={v.delta_fills_vs_baseline:+d}"
                    )
                if report.threshold_comparison:
                    tc = report.threshold_comparison
                    print(
                        f"  THRESHOLD {tc.before_threshold:.2f} -> {tc.after_threshold:.2f}: "
                        f"ret {tc.before_return:+.2%} -> {tc.after_return:+.2%} | "
                        f"fills {tc.before_fills} -> {tc.after_fills}"
                    )
            return 0

        if args.command == "lab":
            if args.lab_command == "configs":
                cfgs = list_allowed_configs()
                if args.as_json:
                    print(json.dumps([c.model_dump(mode="json") for c in cfgs], indent=2, sort_keys=True))
                else:
                    for c in cfgs:
                        print(f"{c.config_id:<16} {c.label} | {c.description}")
                return 0
            if args.lab_command == "list":
                rows = list_cached_comparisons(base_dir=args.lab_dir)
                if args.as_json:
                    print(json.dumps(rows, indent=2, sort_keys=True))
                elif not rows:
                    print("No cached Research Lab comparisons found.")
                else:
                    for r in rows:
                        print(
                            f"{r['pair_id']}\t{r['config_a']} vs {r['config_b']}\t"
                            f"{r['return_a']:+.2%} vs {r['return_b']:+.2%}\tsha={r['checksum']}"
                        )
                return 0
            if args.lab_command == "flagship":
                if args.zero_change:
                    f_report = build_flagship_zero_change_fixture()
                elif args.fixture:
                    f_report = build_flagship_success_fixture()
                else:
                    sym_list = [s.strip().upper() for s in args.symbols.split(",") if s.strip()] or None
                    snapshot, uni_bars, bench_bars = load_fixed_universe_bars(
                        WARMUP_START, args.end, raw_dir=args.raw_dir, symbols=sym_list
                    )
                    f_report = evaluate_flagship_hypothesis(
                        uni_bars,
                        bench_bars,
                        start_date=args.start,
                        end_date=args.end,
                        universe_id=snapshot.universe_id,
                    )
                    save_flagship_report(f_report, base_dir=args.flagship_dir)
                if args.as_json:
                    print(json.dumps(f_report.model_dump(mode="json"), indent=2, sort_keys=True))
                else:
                    print(
                        f"FLAGSHIP {f_report.study_id} | verdict={f_report.verdict} | "
                        f"changed={f_report.changed_decision_count} adverse={f_report.adverse_cases_count} | "
                        f"10bps={f_report.return_delta_10bps:+.2%} | 20bps={f_report.return_delta_20bps:+.2%} | "
                        f"exp_delta={f_report.exposure_delta_10bps:+.2%}"
                    )
                    print(f"  30s: {f_report.explanation_30s}")
                return 0
            if args.lab_command == "fixture":
                report = build_lab_comparison_fixture()
            else:
                sym_list = [s.strip().upper() for s in args.symbols.split(",") if s.strip()] or None
                snapshot, uni_bars, bench_bars = load_fixed_universe_bars(
                    WARMUP_START, args.end, raw_dir=args.raw_dir, symbols=sym_list
                )
                report = run_controlled_comparison(
                    args.config_a,
                    args.config_b,
                    uni_bars,
                    bench_bars,
                    start_date=args.start,
                    end_date=args.end,
                    universe_id=snapshot.universe_id,
                )
                save_comparison_report(report, base_dir=args.lab_dir)

            if args.as_json:
                print(json.dumps(report.model_dump(mode="json"), indent=2, sort_keys=True))
            else:
                print(
                    f"LAB {report.pair_id} ({report.start_date} -> {report.end_date}) | "
                    f"A={report.run_a.config.config_id} ({report.run_a.total_return:+.2%}, "
                    f"dd={report.run_a.max_drawdown:.2%}, exp={report.run_a.avg_exposure:.1%}, "
                    f"cost=INR {report.run_a.total_costs_inr:,.2f}) vs "
                    f"B={report.run_b.config.config_id} ({report.run_b.total_return:+.2%}, "
                    f"dd={report.run_b.max_drawdown:.2%}, exp={report.run_b.avg_exposure:.1%}, "
                    f"cost=INR {report.run_b.total_costs_inr:,.2f})"
                )
                for ctrl in report.controls:
                    tag = "RETRO/NON-EXEC" if ctrl.retrospective else "EXEC"
                    print(f"  [{tag:<14}] {ctrl.label:<42} ret={ctrl.total_return:+.2%} dd={ctrl.max_drawdown:.2%}")
            return 0

        if args.command == "membership":
            if args.membership_command == "intervals":
                events = get_verified_dev_events()
                syms = sorted({s for ev in events for s in (*ev.removed_symbols, *ev.added_symbols)} | {"TATAMOTORS"})
                intervals = build_membership_intervals(syms, events)
                path = persist_membership_intervals(intervals, base_dir=args.membership_dir)
                if args.as_json:
                    print(
                        json.dumps(
                            {
                                "path": str(path),
                                "intervals": [iv.model_dump(mode="json") for iv in intervals],
                                "aliases": [a.model_dump(mode="json") for a in get_symbol_aliases()],
                            },
                            indent=2,
                            sort_keys=True,
                        )
                    )
                else:
                    print(f"Persisted {len(intervals)} verified DEV membership intervals -> {path}")
                return 0
            if args.failure_fixture:
                m_report = build_membership_failure_fixture()
            elif args.fixture:
                m_report = build_membership_success_fixture()
            else:
                m_report = compare_membership_sensitivity(
                    start_date=args.start,
                    end_date=args.end,
                    raw_dir=args.raw_dir,
                )
            if args.as_json:
                print(json.dumps(m_report.model_dump(mode="json"), indent=2, sort_keys=True))
            else:
                fs = m_report.fixed_summary
                hs = m_report.historical_summary
                f_ret = f"{fs.total_return:+.2%}" if fs.total_return is not None else "N/A"
                h_ret = f"{hs.total_return:+.2%}" if hs.total_return is not None else "N/A"
                print(
                    f"MEMBERSHIP {m_report.report_id} ({m_report.start_date} -> {m_report.end_date}) | "
                    f"FIXED={f_ret} (cov {fs.coverage_pct:.1f}%) | "
                    f"HIST={h_ret} (cov {hs.coverage_pct:.1f}%, removals={hs.removals_processed}) | "
                    f"incomplete={m_report.incomplete_evidence}"
                )
            return 0

        if args.command == "risk" and args.risk_command == "fixture":
            r_report = build_risk_halt_fixture() if args.mode == "halt" else build_risk_veto_fixture()
            if args.save:
                save_risk_report(r_report, base_dir=args.risk_dir)
            if args.as_json:
                print(json.dumps(r_report.model_dump(mode="json"), indent=2, sort_keys=True))
            else:
                gs = r_report.gate_state
                print(
                    f"RISK {r_report.report_id} @ {r_report.as_of_date} | "
                    f"halted={gs.permanently_halted} throttled={gs.throttled} "
                    f"defensive_cash={gs.required_cash_reserve_pct:.0%} "
                    f"checks={len(r_report.order_checks)} corrs={len(r_report.correlations)}"
                )
                for chk in r_report.order_checks:
                    print(
                        f"  [{chk.outcome:<8}] {chk.symbol:<10} {chk.policy_rule:<24} "
                        f"sector {chk.before_sector_weight:.0%}->{chk.after_sector_weight:.0%} "
                        f"(cap {chk.sector_cap:.0%})"
                    )
            return 0

        if args.command == "exits" and args.exits_command == "fixture":
            es_report = (
                build_exit_sizing_failure_fixture()
                if args.mode == "failure"
                else build_exit_sizing_success_fixture()
            )
            if args.save:
                save_exit_sizing_report(es_report, base_dir=args.exits_dir)
            if args.as_json:
                print(json.dumps(es_report.model_dump(mode="json"), indent=2, sort_keys=True))
            else:
                print(
                    f"EXITS-SIZING {es_report.report_id} | {es_report.symbol} | "
                    f"variants={len(es_report.variants)} deltas={len(es_report.deltas)}"
                )
                for v in es_report.variants:
                    print(
                        f"  [{v.config.variant_id:<20}] {v.exit_type:<22} "
                        f"hold={v.hold_sessions:>2}d qty={v.sizing.approved_shares:>3} "
                        f"stop=₹{v.sizing.stop_distance_inr:>6.2f} net=₹{v.net_pnl_inr:>9,.2f} "
                        f"over=₹{v.overshoot_inr:>8,.2f} forgone=₹{v.forgone_return_inr:>9,.2f}"
                    )
            return 0

        if args.command == "stress" and args.stress_command == "fixture":
            st_report = (
                build_execution_stress_failure_fixture()
                if args.mode == "failure"
                else build_execution_stress_success_fixture()
            )
            if args.save:
                save_execution_stress_report(st_report, base_dir=args.stress_dir)
            if args.as_json:
                print(json.dumps(st_report.model_dump(mode="json"), indent=2, sort_keys=True))
            else:
                print(
                    f"STRESS {st_report.report_id} | {st_report.symbol} | "
                    f"isolated={st_report.isolation_verified} scenarios={len(st_report.scenarios)}"
                )
                for s in st_report.scenarios:
                    print(
                        f"  [{s.scenario_id:<18}] fill={s.filled_qty:>3}/{s.requested_qty:<3} "
                        f"unfilled={s.unfilled_qty:>3} fees=₹{s.total_fees_inr:>7,.2f} "
                        f"slip=₹{s.total_slippage_inr:>7,.2f} net=₹{s.net_pnl_inr:>10,.2f} "
                        f"dd={s.max_drawdown_pct:.2%}"
                    )
            return 0

        if args.command == "labels" and args.labels_command == "fixture":
            lb_report = (
                build_label_audit_failure_fixture()
                if args.mode == "failure"
                else build_label_audit_success_fixture()
            )
            if args.save:
                save_label_audit_report(lb_report, base_dir=args.labels_dir)
            if args.as_json:
                print(json.dumps(lb_report.model_dump(mode="json"), indent=2, sort_keys=True))
            else:
                f0 = lb_report.folds[0]
                print(
                    f"LABELS {lb_report.report_id} | fold={f0.fold_id} "
                    f"train={f0.included_train_count} purged={f0.purged_count} "
                    f"embargo={f0.embargo_count} censored={f0.censored_count} eval={f0.eval_count}"
                )
            return 0

        if args.command == "forecasts" and args.forecasts_command == "fixture":
            fc_report = (
                build_forecast_failure_fixture()
                if args.mode == "failure"
                else build_forecast_success_fixture()
            )
            if args.save:
                save_forecast_report(fc_report, base_dir=args.forecasts_dir)
            if args.as_json:
                print(json.dumps(fc_report.model_dump(mode="json"), indent=2, sort_keys=True))
            else:
                print(f"FORECASTS {fc_report.report_id} | models={len(fc_report.models)} seed={fc_report.seed}")
                for m in fc_report.models:
                    if m.fallback_active:
                        print(f"  [{m.model_id:<20}] FALLBACK ({m.fallback_reason})")
                    else:
                        print(
                            f"  [{m.model_id:<20}] MAE={m.mae_pct:.4f} Brier={m.brier_score:.4f} "
                            f"rho={m.spearman_rank_corr:.3f} cov={m.interval_coverage_pct:.1%}"
                        )
            return 0

        if args.command == "adaptation" and args.adaptation_command == "fixture":
            ad_report = (
                build_adaptation_failure_fixture()
                if args.mode == "failure"
                else build_adaptation_success_fixture()
            )
            if args.save:
                save_adaptation_report(ad_report, out_dir=args.adaptation_dir)
            if args.as_json:
                print(json.dumps(ad_report.model_dump(mode="json"), indent=2, sort_keys=True))
            else:
                print(
                    f"ADAPTATION {ad_report.report_id} | "
                    f"weight_updates={max(0, len(ad_report.weight_versions) - 1)} | "
                    f"causal_ok={ad_report.causal_invariance_verified} | "
                    f"protective_ok={ad_report.protective_exit_verified} | "
                    f"fallbacks={ad_report.fallback_triggered_count}"
                )
                for t in ad_report.treatments:
                    print(
                        f"  [{t.treatment_id:<22}] BUY={t.buy_count:>2} HOLD={t.hold_count:>2} "
                        f"OUT={t.stay_out_count:>2} SELL={t.sell_count:>2} "
                        f"prot={t.protective_exits} fb={t.fallback_count}"
                    )
                for d in ad_report.drift_replays:
                    print(
                        f"  ({d.drift_mode:<20}) refresh={d.refresh_count} alerts={d.alert_count} "
                        f"cooldown={d.cooldown_sessions_total} recover={d.recovery_count} fb={d.fallback_sessions}"
                    )
            return 0

        if args.command == "allocation" and args.allocation_command == "fixture":
            al_report = (
                build_allocation_failure_fixture()
                if args.mode == "failure"
                else build_allocation_success_fixture()
            )
            if args.save:
                save_allocation_report(al_report, out_dir=args.allocation_dir)
            if args.as_json:
                print(json.dumps(al_report.model_dump(mode="json"), indent=2, sort_keys=True))
            else:
                e5 = al_report.e5_isolation
                print(
                    f"ALLOCATION {al_report.report_id} | mode={al_report.mode} | "
                    f"dup_fee_ok={e5.duplicate_fee_check_ok} | "
                    f"blocked={e5.blocked_trade_count} resized={e5.resized_trade_count} "
                    f"prot_exits={e5.protective_exit_count}"
                )
                for m in al_report.methods:
                    print(
                        f"  [{m.method:<14}] status={m.solver_status:<28} "
                        f"inv={m.invested_weight_achieved:.2%} cash={m.cash_weight_achieved:.2%} "
                        f"vol={m.portfolio_vol:.4f} fee=₹{m.turnover_cost_inr:.2f} "
                        f"rounded_ok={m.constraints_verified_after_rounding}"
                    )
                print(
                    f"  E5 ISOLATION: turn_delta=₹{e5.turnover_reduction_inr:.2f} "
                    f"dd_imp={e5.drawdown_improvement_pct:.2%} missed_gains=₹{e5.missed_gains_inr:.2f}"
                )
            return 0

        if args.command == "substitutions" and args.substitutions_command == "fixture":
            sb_report = (
                build_substitutions_failure_fixture()
                if args.mode == "failure"
                else build_substitutions_success_fixture()
            )
            if args.save:
                save_substitutions_report(sb_report, out_dir=args.substitutions_dir)
            if args.as_json:
                print(json.dumps(sb_report.model_dump(mode="json"), indent=2, sort_keys=True))
            else:
                print(
                    f"SUBSTITUTIONS {sb_report.report_id} | mode={sb_report.mode} | "
                    f"single_slot_ok={sb_report.single_slot_invariant_verified}"
                )
                for row in sb_report.matrix:
                    print(
                        f"  [F{row.slot_index} {row.slot_key:<20}] chg={row.changed_votes_count:>2}/{row.total_observations:<2} "
                        f"overlap={row.vote_overlap_pct:.1%} dRet={row.delta_net_return_pct:+.2%} "
                        f"fb={row.missing_or_fallback_count} verdict={row.verdict}"
                    )
            return 0

        if args.command == "external-signals" and args.external_signals_command == "fixture":
            es_report = (
                build_external_signals_failure_fixture()
                if args.mode == "failure"
                else build_external_signals_success_fixture()
            )
            if args.save:
                save_external_signals_report(es_report, out_dir=args.external_signals_dir)
            if args.as_json:
                print(json.dumps(es_report.model_dump(mode="json"), indent=2, sort_keys=True))
            else:
                print(
                    f"EXTERNAL-SIGNALS {es_report.report_id} | mode={es_report.mode} | "
                    f"five_slot_ok={es_report.five_slot_invariant_verified} | "
                    f"rejected_sources={len(es_report.rejected_sources)}"
                )
                for v in es_report.variants:
                    print(
                        f"  [{v.signal_type:<12} -> {v.replaced_slot:<20}] cov={v.coverage_pct:.1%} "
                        f"fb={v.fallback_count} late={v.late_releases_blocked} rev={v.revisions_superseded} "
                        f"dup={v.duplicates_dropped} rights_rej={v.rights_rejected} status={v.status}"
                    )
            return 0

        if args.command == "validation" and args.validation_command == "fixture":
            vc_report = (
                build_validation_failure_fixture()
                if args.mode == "failure"
                else build_validation_success_fixture()
            )
            if args.save:
                save_validation_report(vc_report, out_dir=args.validation_dir)
            if args.as_json:
                print(json.dumps(vc_report.model_dump(mode="json"), indent=2, sort_keys=True))
            else:
                pu = vc_report.paired_uncertainty
                print(
                    f"VALIDATION {vc_report.report_id} | mode={vc_report.mode} | "
                    f"recommended={vc_report.recommended_engine} | verdict={vc_report.selection_verdict} | "
                    f"sealed_blocked={vc_report.sealed_access_blocked}"
                )
                print(
                    f"  BOOTSTRAP n={pu.n_shared_dates} dropped={pu.n_dropped_unaligned} "
                    f"small_sample={pu.small_sample_warning} suppressed={pu.conclusion_suppressed}"
                )
                for ci in pu.intervals_by_block_length:
                    print(
                        f"    block={ci.block_length:<2} mean_diff={ci.mean_diff_bps:+.2f}bps "
                        f"CI95=[{ci.ci95_low_bps:+.2f}, {ci.ci95_high_bps:+.2f}] spans_zero={ci.spans_zero}"
                    )
                avail = sum(1 for e in vc_report.evidence_registry if e.status == "AVAILABLE")
                unavail = sum(1 for e in vc_report.evidence_registry if e.status == "UNAVAILABLE")
                locked = sum(1 for e in vc_report.evidence_registry if e.status == "LOCKED_SEALED")
                print(f"  REGISTRY available={avail} unavailable={unavail} locked_sealed={locked}")
            return 0

        if args.command == "networth" and args.networth_command == "fixture":
            from datetime import date as _date

            parsed_start = _date.fromisoformat(args.start_date) if args.start_date else None
            parsed_as_of = _date.fromisoformat(args.as_of_date) if args.as_of_date else None
            nw_report = build_net_worth_report(
                args.mode,
                start_date=parsed_start,
                as_of_date=parsed_as_of,
            )
            if args.save:
                save_net_worth_report(nw_report, directory=args.net_worth_dir)
            if args.as_json:
                print(json.dumps(nw_report.model_dump(mode="json"), indent=2, sort_keys=True))
            else:
                div_label = (
                    "UNAVAILABLE"
                    if nw_report.income.total_dividends_inr is None
                    else f"INR {nw_report.income.total_dividends_inr:,.2f}"
                )
                print(
                    f"NETWORTH {nw_report.report_id} | mode={nw_report.mode} | "
                    f"range={nw_report.start_date}->{nw_report.as_of_date} | "
                    f"sessions={len(nw_report.series)} holdings={len(nw_report.selected_holdings)}"
                )
                print(
                    f"  EQUITY INR {nw_report.current_equity_inr:,.2f} "
                    f"(cash={nw_report.current_cash_inr:,.2f}, invested={nw_report.current_invested_inr:,.2f}) | "
                    f"flow_reconciled={nw_report.flow.reconciled} diff={nw_report.flow.reconciliation_diff_inr:.2f}"
                )
                print(
                    f"  INCOME status={nw_report.income.availability_status} dividends={div_label} | "
                    f"realized_gains_separate=INR {nw_report.income.total_realized_gains_inr:,.2f} | "
                    f"reconciled={nw_report.income.reconciled_to_source_rows}"
                )
            return 0

        if args.command == "allocation-view" and args.allocation_view_command == "fixture":
            av_report = build_target_allocation_report(args.mode)
            if args.save:
                save_target_allocation_report(av_report, directory=args.target_allocation_dir)
            if args.as_json:
                print(json.dumps(av_report.model_dump(mode="json"), indent=2, sort_keys=True))
            else:
                print(
                    f"ALLOCATION-VIEW {av_report.report_id} | mode={av_report.mode} | "
                    f"policy={av_report.allocator_policy} | targets_available={av_report.targets_available}"
                )
                print(
                    f"  VALUE INR {av_report.portfolio_value_inr:,.2f} "
                    f"(cash={av_report.cash_balance_inr:,.2f}, invested={av_report.invested_value_inr:,.2f}, "
                    f"cost={av_report.book_cost_inr:,.2f}, unrl_pnl={av_report.unrealized_pnl_inr:+,.2f}) | "
                    f"gauges={len(av_report.gauges)} area_total={av_report.area_total_weight:.4f} "
                    f"cash_ok={av_report.cash_reconciled}"
                )
            return 0

        if args.command == "market-replay" and args.market_replay_command == "fixture":
            mr_report = build_market_replay_report(args.mode)
            if args.save:
                save_market_replay_report(mr_report, directory=args.market_replay_dir)
            if args.as_json:
                print(json.dumps(mr_report.model_dump(mode="json"), indent=2, sort_keys=True))
            else:
                ending = (
                    "UNAVAILABLE"
                    if mr_report.ending_equity_inr is None
                    else f"INR {mr_report.ending_equity_inr:,.2f}"
                )
                print(
                    f"MARKET-REPLAY {mr_report.report_id} | mode={mr_report.mode} | "
                    f"frames={mr_report.total_frames} symbols={len(mr_report.symbols)} | "
                    f"data_available={mr_report.data_available}"
                )
                print(
                    f"  START INR {mr_report.starting_cash_inr:,.2f} -> END {ending} | "
                    f"causality={mr_report.causality_verified} claims_ok={mr_report.all_claims_reconciled}"
                )
            return 0

        if args.command == "counterfactual" and args.counterfactual_command == "fixture":
            cf_report = build_challenge_decision_report(
                args.mode,
                sector_cap_pct=args.sector_cap_pct,
                policy_mode=args.policy_mode,
                buy_threshold=args.buy_threshold,
                other_veto_active=args.other_veto_active,
            )
            if args.save:
                save_counterfactual_report(cf_report, directory=args.counterfactual_dir)
            if args.as_json:
                print(json.dumps(cf_report.model_dump(mode="json"), indent=2, sort_keys=True))
            else:
                print(
                    f"COUNTERFACTUAL {cf_report.report_id} | mode={cf_report.mode} | "
                    f"orig={cf_report.original_receipt.final_action} -> "
                    f"hyp={cf_report.counterfactual.hypothetical_action} ({cf_report.counterfactual.outcome_label})"
                )
                print(
                    f"  IMMUTABLE={cf_report.original_receipt_immutable} | "
                    f"ATTR_AVAIL={cf_report.attribution.attribution_available} | "
                    f"ADDITIVE_OK={cf_report.attribution.additive_reconciled} "
                    f"SPACE={cf_report.attribution.output_space}"
                )
            return 0

    except StratiumError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
