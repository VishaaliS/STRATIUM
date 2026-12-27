"""Preregistered flagship hypothesis review, E1 substitution test, and verdict (STR-009).

Records prior art, prior trajectory/lead-lag/switching/stability evidence, and why
ordered vote-path matching cannot justify promotion. Tests one isolated E1 substitution
(`one_day_score_change` boundary tie-break) against the matched `alphabetical` control
at both normal (10 bps/side) and double (20 bps/side) modeled costs on DEVELOPMENT data.
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from stratium import SCHEMA_VERSION
from stratium.core.contracts import PartitionType
from stratium.core.errors import InvalidConfigError, RunNotFoundError
from stratium.data.cache import MarketBar
from stratium.data.exposure import enforce_permitted_date_range
from stratium.portfolio.replay import PortfolioFill, PortfolioReplayResult, replay_fixed_universe
from stratium.reporting.performance import build_e0_e1_report
from stratium.simulation.risk import RiskConfig

DEFAULT_FLAGSHIP_DIR = Path("data/research_lab/flagship")
STUDY_ID = "str-009-h-flag-01-one-day-tiebreak"
MIN_FEASIBILITY_DATES_MULTI_WINDOW = 30
MIN_EXPOSURE_MATCH_TOL = 0.05


class PriorArtCitation(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    citation_id: str
    authors_or_source: str
    title: str
    url: str
    relevance: str


class PriorEvidenceRow(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    study: str
    source_path: str
    linked_net: str
    sharpe: str
    max_drawdown: str
    double_cost_net: str
    prior_verdict: Literal["DO_NOT_PROMOTE", "EXPLORATORY_CONTROL", "SIGNAL_PROBE"]
    key_finding: str


class FlagshipHypothesis(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    hypothesis_id: str
    title: str
    selected_candidate: str
    matched_control: str
    isolated_change: str
    identified_weakness: str
    why_ordered_matching_cannot_promote: tuple[str, ...]
    promotion_criteria: tuple[str, ...]
    rejection_criteria: tuple[str, ...]
    prior_art: tuple[PriorArtCitation, ...]
    prior_evidence: tuple[PriorEvidenceRow, ...]


class FlagshipRunSummary(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    label: str
    tie_break: Literal["alphabetical", "one_day_score_change"]
    fee_rate: float
    total_return: float
    benchmark_return: float
    excess_return: float
    max_drawdown: float
    avg_exposure: float
    sharpe_ratio: float | None = None
    total_costs_inr: float
    total_fills: int = Field(ge=0)
    buy_fills: int = Field(ge=0)
    realized_sales: int = Field(ge=0)
    win_rate: float | None = None
    cash_reconciled: bool


class ChangedDecisionTrace(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    execution_date: date
    signal_date: date
    control_symbols: tuple[str, ...]
    candidate_symbols: tuple[str, ...]
    added_symbol: str | None = None
    removed_symbol: str | None = None
    candidate_entry_price_inr: float | None = None
    candidate_realized_pnl_inr: float | None = None
    control_realized_pnl_inr: float | None = None
    net_diff_inr: float | None = None
    adverse_case: bool = False
    note: str


class FlagshipDecisionReport(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: str = SCHEMA_VERSION
    study_id: str
    created_at_utc: str
    partition: PartitionType = PartitionType.DEVELOPMENT
    universe_id: str
    symbols: tuple[str, ...]
    start_date: date
    end_date: date
    aligned_sessions: int = Field(ge=1)
    starting_cash_inr: float
    seed: int = 42
    checksum: str
    hypothesis: FlagshipHypothesis
    control_10bps: FlagshipRunSummary
    candidate_10bps: FlagshipRunSummary
    control_20bps: FlagshipRunSummary
    candidate_20bps: FlagshipRunSummary
    return_delta_10bps: float
    sharpe_delta_10bps: float | None = None
    drawdown_delta_10bps: float
    exposure_delta_10bps: float
    return_delta_20bps: float
    cost_delta_10bps_inr: float
    changed_decision_count: int = Field(ge=0)
    adverse_cases_count: int = Field(ge=0)
    exposure_matched: bool
    changed_decisions: tuple[ChangedDecisionTrace, ...] = ()
    verdict: Literal["PROMOTE", "REJECT", "INCONCLUSIVE"]
    explanation_30s: str
    notes: tuple[str, ...] = ()


def get_preregistered_flagship_hypothesis() -> FlagshipHypothesis:
    """Return the preregistered STR-009 flagship hypothesis and prior evidence record."""
    return FlagshipHypothesis(
        hypothesis_id="H-FLAG-01",
        title="One-Day Score-Change Boundary Tie-Break vs E1 Alphabetical Control",
        selected_candidate="e1-flagship-1d-tiebreak (descending 1-day composite score change on tied BUYs)",
        matched_control="e1-base-t60 (alphabetical tie-break on identical dates, capital, risk limits and fees)",
        isolated_change=(
            "When two or more eligible BUY candidates share the exact same S3 composite score, "
            "rank by descending 1-day composite score change (score_t - score_{t-1}) before falling back "
            "to alphabetical symbol order. All five factors, entry/exit thresholds, stops, expiry and "
            "sizing rules remain identical."
        ),
        identified_weakness=(
            "E1's alphabetical tie-break discards short-term score trajectory at the funding boundary: "
            "a stock whose composite score just improved receives no priority over a deteriorating peer "
            "with the same snapshot score. Conversely, prioritizing one-day jumps may chase transient "
            "noise and raise drawdown during whipsaws."
        ),
        why_ordered_matching_cannot_promote=(
            "Ordered 5-vote path matching lost to E1 on Sharpe in 2 of 3 windows (2021-22: 7.63% vs 9.48%; "
            "2023-24: 3.40% vs 6.42%) and pooled (0.571 vs 0.670).",
            "It triggered the 10% window drawdown halt on 2022-03-31 (188 halted sessions); E1 never halted at 10 bps/side.",
            "At double modeled costs (20 bps/side), linked net fell to -1.70% vs +8.11% for E1.",
            "Paired 20-session block-bootstrap 95% CI for Sharpe delta vs E1 was [-0.471, +0.259], spanning zero.",
            "On 93 changed boundary ties, added names beat displaced names only 41 times and averaged -20.5 bps less per switch date.",
        ),
        promotion_criteria=(
            "Feasibility floor: >= 30 changed decision dates across 3 chronological windows (>= 5 per window) for final promotion.",
            "Positive pooled net return and annualized Sharpe improvement over E1 control at 10 bps/side.",
            "Pooled max drawdown no worse than E1 control.",
            "Positive net return advantage over E1 control at double modeled costs (20 bps/side).",
            "Comparable realized exposure (|avg_exposure delta| <= 5.0 percentage points).",
        ),
        rejection_criteria=(
            "Negative net return delta or negative Sharpe delta vs E1 at 10 bps/side with sufficient changed decisions.",
            "Worse max drawdown or negative net advantage at double modeled costs (20 bps/side).",
            "Prior ordered-matching, lead-lag, and switching results all failed these screens and remain rejected.",
        ),
        prior_art=(
            PriorArtCitation(
                citation_id="PA-01",
                authors_or_source="Lo, Mamaysky & Wang (2000)",
                title="Foundations of Technical Analysis: Computational Algorithms, Statistical Inference, and Empirical Implementation",
                url="https://www.nber.org/papers/w7613",
                relevance="Motivates conditional return tests on algorithmic sequences rather than assuming visual patterns work.",
            ),
            PriorArtCitation(
                citation_id="PA-02",
                authors_or_source="Bennett, Cucuringu & Reinert (2022)",
                title="Lead-lag detection and network clustering for multivariate time series with an application to the US equity market",
                url="https://arxiv.org/abs/2201.08283",
                relevance="Prior art for the rejected directed lead-lag peer hypothesis (#2).",
            ),
            PriorArtCitation(
                citation_id="PA-03",
                authors_or_source="Novy-Marx & Velikov (2016)",
                title="A Taxonomy of Anomalies and Their Trading Costs",
                url="https://mysimon.rochester.edu/novy-marx/research/ToAatTC.pdf",
                relevance="Motivates separate buy/hold thresholds and cost-aware switching checks (#3).",
            ),
            PriorArtCitation(
                citation_id="PA-04",
                authors_or_source="STRATIUM Internal Probe (signal_probe.py)",
                title="10-session perturbation stability probe on 2020-2025 baseline prices",
                url="https://github.com/VishaaliS/STRATIUM/blob/main/signal_probe.py",
                relevance="87 of 379 BUY days changed under single-day neutralization; 29 of 124 score>=+3 days dropped below +2.",
            ),
        ),
        prior_evidence=(
            PriorEvidenceRow(
                study="Ordered 5-vote path matching",
                source_path="trajectory/README.md",
                linked_net="23.29% vs 28.01% E1",
                sharpe="0.571 vs 0.670",
                max_drawdown="12.62% vs 11.96%",
                double_cost_net="-1.70% vs +8.11%",
                prior_verdict="DO_NOT_PROMOTE",
                key_finding="Halted 188 sessions in 2022; 95% Sharpe CI [-0.471, +0.259]; -20.5 bps/switch vs alphabetical.",
            ),
            PriorEvidenceRow(
                study="One-day score change (control)",
                source_path="trajectory/README.md",
                linked_net="35.98% vs 28.01% E1",
                sharpe="0.789 vs 0.670",
                max_drawdown="12.31% vs 11.96%",
                double_cost_net="11.51% vs 8.11%",
                prior_verdict="EXPLORATORY_CONTROL",
                key_finding="Strongest simple control; merits isolated E1 replication but had slightly worse drawdown (12.31% vs 11.96%).",
            ),
            PriorEvidenceRow(
                study="Market lead-lag networks (F4)",
                source_path="trajectory/leadlag/README.md",
                linked_net="15.86% vs 28.01% E1",
                sharpe="0.419 vs 0.670",
                max_drawdown="13.38% vs 11.96%",
                double_cost_net="-3.34% vs +8.11%",
                prior_verdict="DO_NOT_PROMOTE",
                key_finding="Trailed both benchmarks despite 592 changed entry dates; 95% Sharpe CI [-1.02, +0.53].",
            ),
            PriorEvidenceRow(
                study="Reverse lead-lag stress test (126d)",
                source_path="trajectory/stress/README.md",
                linked_net="18.74% (hist) vs 43.54% (fixed)",
                sharpe="0.471 (hist) vs 0.932 (fixed)",
                max_drawdown="11.57% (hist)",
                double_cost_net="-3.32% (hist)",
                prior_verdict="DO_NOT_PROMOTE",
                key_finding="99 of 199 randomized peer trials beat or matched real Sharpe (p=0.500, median 0.468).",
            ),
            PriorEvidenceRow(
                study="Opportunity-cost switching",
                source_path="trajectory/switching/README.md",
                linked_net="6.14% vs 7.52% E1",
                sharpe="0.198 vs 0.237",
                max_drawdown="14.87% vs 12.82%",
                double_cost_net="-8.33% vs -10.47%",
                prior_verdict="DO_NOT_PROMOTE",
                key_finding="186 switches averaged -1.79 bps after incremental costs (only 85/186 won).",
            ),
            PriorEvidenceRow(
                study="10-day stability probe",
                source_path="INNOVATIONS.md",
                linked_net="Signals only (no PnL)",
                sharpe="N/A",
                max_drawdown="N/A",
                double_cost_net="N/A",
                prior_verdict="SIGNAL_PROBE",
                key_finding="87/379 BUY days flipped on single-day neutralization; retained as separate benchmark diagnostic.",
            ),
        ),
    )


def _canonical_checksum(payload: dict[str, object]) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _atomic_write_json(target: Path, data: dict[str, object]) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(data, indent=2, sort_keys=True, allow_nan=False) + "\n"
    fd, tmp_name = tempfile.mkstemp(dir=target.parent, prefix=".tmp-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(payload)
        os.replace(tmp_name, target)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def _compute_avg_exposure(replay: PortfolioReplayResult) -> float:
    if not replay.equity_curve:
        return 0.0
    ratios = [
        (pt.holdings_inr / pt.equity_inr) if pt.equity_inr > 0 else 0.0
        for pt in replay.equity_curve
    ]
    return round(sum(ratios) / len(ratios), 6)


def _summarize_replay(
    label: str,
    tie_break: Literal["alphabetical", "one_day_score_change"],
    fee_rate: float,
    replay: PortfolioReplayResult,
    benchmark_bars: list[MarketBar],
) -> FlagshipRunSummary:
    perf = build_e0_e1_report(replay, benchmark_bars, require_two_years=False)
    buy_fills = sum(1 for f in replay.fills if f.side == "BUY")
    return FlagshipRunSummary(
        label=label,
        tie_break=tie_break,
        fee_rate=fee_rate,
        total_return=perf.e1_total_return,
        benchmark_return=perf.e0_total_return,
        excess_return=perf.excess_total_return,
        max_drawdown=perf.drawdown_episode.max_drawdown,
        avg_exposure=_compute_avg_exposure(replay),
        sharpe_ratio=perf.sharpe_ratio,
        total_costs_inr=perf.total_costs_inr,
        total_fills=perf.total_fills,
        buy_fills=buy_fills,
        realized_sales=perf.realized_sales,
        win_rate=perf.win_rate,
        cash_reconciled=perf.cash_reconciled,
    )


def _realized_pnl_by_entry(fills: tuple[PortfolioFill, ...]) -> dict[tuple[str, date], float]:
    """Match each BUY fill with its subsequent SELL fill (FIFO per symbol) for net rupee P&L."""
    open_buys: dict[str, list[PortfolioFill]] = {}
    pnl_map: dict[tuple[str, date], float] = {}
    for f in fills:
        if f.side == "BUY":
            open_buys.setdefault(f.symbol, []).append(f)
        else:
            queue = open_buys.get(f.symbol, [])
            if queue:
                entry = queue.pop(0)
                pnl_map[(entry.symbol, entry.execution_date)] = round(
                    entry.net_cash_flow_inr + f.net_cash_flow_inr, 2
                )
    return pnl_map


def _trace_changed_decisions(
    ctrl_replay: PortfolioReplayResult,
    cand_replay: PortfolioReplayResult,
) -> tuple[ChangedDecisionTrace, ...]:
    ctrl_buys_by_date: dict[date, list[PortfolioFill]] = {}
    cand_buys_by_date: dict[date, list[PortfolioFill]] = {}
    for f in ctrl_replay.fills:
        if f.side == "BUY":
            ctrl_buys_by_date.setdefault(f.execution_date, []).append(f)
    for f in cand_replay.fills:
        if f.side == "BUY":
            cand_buys_by_date.setdefault(f.execution_date, []).append(f)

    ctrl_pnl = _realized_pnl_by_entry(ctrl_replay.fills)
    cand_pnl = _realized_pnl_by_entry(cand_replay.fills)

    all_dates = sorted(set(ctrl_buys_by_date) | set(cand_buys_by_date))
    traces: list[ChangedDecisionTrace] = []
    for d in all_dates:
        c_list = ctrl_buys_by_date.get(d, [])
        k_list = cand_buys_by_date.get(d, [])
        c_syms = tuple(sorted(f.symbol for f in c_list))
        k_syms = tuple(sorted(f.symbol for f in k_list))
        if c_syms == k_syms:
            continue

        added = sorted(set(k_syms) - set(c_syms))
        removed = sorted(set(c_syms) - set(k_syms))
        added_sym = added[0] if added else None
        removed_sym = removed[0] if removed else None

        cand_fill = next((f for f in k_list if f.symbol == added_sym), None) if added_sym else None
        ctrl_fill = next((f for f in c_list if f.symbol == removed_sym), None) if removed_sym else None
        sig_date = (cand_fill or ctrl_fill or (k_list or c_list)[0]).signal_date

        k_real = cand_pnl.get((added_sym, d)) if added_sym else None
        c_real = ctrl_pnl.get((removed_sym, d)) if removed_sym else None
        diff = round(k_real - c_real, 2) if (k_real is not None and c_real is not None) else None
        adverse = (diff is not None and diff < 0.0) or (diff is None and k_real is not None and k_real < 0.0)

        note_parts: list[str] = []
        if added_sym and removed_sym:
            note_parts.append(f"Selected {added_sym} instead of {removed_sym} on 1-day score delta.")
        elif added_sym:
            note_parts.append(f"Added {added_sym} (absent in control book on {d.isoformat()}).")
        elif removed_sym:
            note_parts.append(f"Skipped {removed_sym} (bought in control book on {d.isoformat()}).")
        if diff is not None:
            note_parts.append(f"Net after-cost diff: INR {diff:+,.2f}.")
        traces.append(
            ChangedDecisionTrace(
                execution_date=d,
                signal_date=sig_date,
                control_symbols=c_syms,
                candidate_symbols=k_syms,
                added_symbol=added_sym,
                removed_symbol=removed_sym,
                candidate_entry_price_inr=round(cand_fill.price_inr, 2) if cand_fill else None,
                candidate_realized_pnl_inr=k_real,
                control_realized_pnl_inr=c_real,
                net_diff_inr=diff,
                adverse_case=adverse,
                note=" ".join(note_parts),
            )
        )
    return tuple(traces)


def _determine_verdict(
    *,
    changed_count: int,
    return_delta_10bps: float,
    sharpe_delta_10bps: float | None,
    drawdown_delta_10bps: float,
    return_delta_20bps: float,
    exposure_matched: bool,
) -> tuple[Literal["PROMOTE", "REJECT", "INCONCLUSIVE"], str]:
    if changed_count == 0:
        return (
            "INCONCLUSIVE",
            "On this development slice, the one-day score-change tie-break produced ZERO changed "
            "BUY decisions relative to E1's alphabetical tie-break. Because both portfolios executed "
            "identical trades, costs, and exposure, there is no basis to promote the added rule. "
            "Keep E1's simpler alphabetical control and treat this as inconclusive.",
        )

    sharpe_ok = sharpe_delta_10bps is not None and sharpe_delta_10bps > 0.0
    if (
        changed_count >= MIN_FEASIBILITY_DATES_MULTI_WINDOW
        and return_delta_10bps > 0.0
        and sharpe_ok
        and drawdown_delta_10bps <= 0.0
        and return_delta_20bps > 0.0
        and exposure_matched
    ):
        return (
            "PROMOTE",
            f"The one-day score-change tie-break cleared all preregistered criteria across {changed_count} "
            f"changed dates: net return {return_delta_10bps * 100:+.2f} pp, drawdown {drawdown_delta_10bps * 100:+.2f} pp, "
            f"and double-cost net {return_delta_20bps * 100:+.2f} pp vs E1 at comparable exposure. "
            "Promote as a candidate for locked validation.",
        )

    if (
        changed_count >= MIN_FEASIBILITY_DATES_MULTI_WINDOW
        and return_delta_10bps < 0.0
        and return_delta_20bps < 0.0
    ):
        return (
            "REJECT",
            f"Across {changed_count} changed dates, the one-day score-change tie-break trailed E1 by "
            f"{return_delta_10bps * 100:+.2f} pp at 10 bps/side and {return_delta_20bps * 100:+.2f} pp at "
            "double costs (20 bps/side). Reject the added rule and keep E1 as the control.",
        )

    return (
        "INCONCLUSIVE",
        f"On this bounded development sample, the one-day score-change tie-break produced {changed_count} "
        f"changed decision date(s) (multi-window floor: {MIN_FEASIBILITY_DATES_MULTI_WINDOW}), with "
        f"{return_delta_10bps * 100:+.2f} pp net return delta at 10 bps/side, "
        f"{drawdown_delta_10bps * 100:+.2f} pp max drawdown delta, and "
        f"{return_delta_20bps * 100:+.2f} pp at double costs (20 bps/side). "
        "Keep E1 as the simpler control until multi-window evidence clears the promotion bar.",
    )


def evaluate_flagship_hypothesis(
    universe_bars: dict[str, list[MarketBar]],
    benchmark_bars: list[MarketBar],
    *,
    start_date: date | str = "2020-01-01",
    end_date: date | str = "2022-12-30",
    universe_id: str = "NIFTY50-DEV-5",
    starting_cash_inr: float = 100_000.0,
    buy_threshold: float = 0.60,
    max_stock_weight: float = 0.25,
    max_hold_sessions: int = 20,
    stop_distance_pct: float = 0.05,
    seed: int = 42,
) -> FlagshipDecisionReport:
    """Run one isolated E1 substitution (`one_day_score_change` tie-break) vs alphabetical control."""
    s_date = start_date if isinstance(start_date, date) else date.fromisoformat(start_date)
    e_date = end_date if isinstance(end_date, date) else date.fromisoformat(end_date)
    enforce_permitted_date_range(s_date, e_date)
    if not universe_bars:
        raise InvalidConfigError("Universe has no symbols to evaluate.")

    cfg_10 = RiskConfig(
        starting_equity_inr=starting_cash_inr,
        max_stock_weight=max_stock_weight,
        fee_rate=0.001,
        stop_distance_pct=stop_distance_pct,
        max_hold_sessions=max_hold_sessions,
    )
    cfg_20 = cfg_10.model_copy(update={"fee_rate": 0.002})

    ctrl_10_rep = replay_fixed_universe(
        universe_bars,
        benchmark_bars,
        start_date=s_date,
        end_date=e_date,
        config=cfg_10,
        universe_id=universe_id,
        buy_threshold=buy_threshold,
        tie_break="alphabetical",
    )
    cand_10_rep = replay_fixed_universe(
        universe_bars,
        benchmark_bars,
        start_date=s_date,
        end_date=e_date,
        config=cfg_10,
        universe_id=universe_id,
        buy_threshold=buy_threshold,
        tie_break="one_day_score_change",
    )
    ctrl_20_rep = replay_fixed_universe(
        universe_bars,
        benchmark_bars,
        start_date=s_date,
        end_date=e_date,
        config=cfg_20,
        universe_id=universe_id,
        buy_threshold=buy_threshold,
        tie_break="alphabetical",
    )
    cand_20_rep = replay_fixed_universe(
        universe_bars,
        benchmark_bars,
        start_date=s_date,
        end_date=e_date,
        config=cfg_20,
        universe_id=universe_id,
        buy_threshold=buy_threshold,
        tie_break="one_day_score_change",
    )

    c10 = _summarize_replay("E1 Control (alphabetical, 10bps)", "alphabetical", 0.001, ctrl_10_rep, benchmark_bars)
    k10 = _summarize_replay("Flagship (1d score change, 10bps)", "one_day_score_change", 0.001, cand_10_rep, benchmark_bars)
    c20 = _summarize_replay("E1 Control (alphabetical, 20bps)", "alphabetical", 0.002, ctrl_20_rep, benchmark_bars)
    k20 = _summarize_replay("Flagship (1d score change, 20bps)", "one_day_score_change", 0.002, cand_20_rep, benchmark_bars)

    traces = _trace_changed_decisions(ctrl_10_rep, cand_10_rep)
    ret_delta_10 = round(k10.total_return - c10.total_return, 6)
    dd_delta_10 = round(k10.max_drawdown - c10.max_drawdown, 6)
    exp_delta_10 = round(k10.avg_exposure - c10.avg_exposure, 6)
    ret_delta_20 = round(k20.total_return - c20.total_return, 6)
    cost_delta_10 = round(k10.total_costs_inr - c10.total_costs_inr, 2)
    sharpe_delta_10 = (
        round(k10.sharpe_ratio - c10.sharpe_ratio, 4)
        if k10.sharpe_ratio is not None and c10.sharpe_ratio is not None
        else None
    )
    exposure_matched = abs(exp_delta_10) <= MIN_EXPOSURE_MATCH_TOL
    adverse_count = sum(1 for t in traces if t.adverse_case)

    verdict, explanation = _determine_verdict(
        changed_count=len(traces),
        return_delta_10bps=ret_delta_10,
        sharpe_delta_10bps=sharpe_delta_10,
        drawdown_delta_10bps=dd_delta_10,
        return_delta_20bps=ret_delta_20,
        exposure_matched=exposure_matched,
    )

    aligned_sessions = len(ctrl_10_rep.equity_curve)
    checksum = _canonical_checksum(
        {
            "study_id": STUDY_ID,
            "universe_id": universe_id,
            "start_date": s_date.isoformat(),
            "end_date": e_date.isoformat(),
            "control_10bps": c10.total_return,
            "candidate_10bps": k10.total_return,
            "changed_count": len(traces),
            "verdict": verdict,
        }
    )

    return FlagshipDecisionReport(
        study_id=STUDY_ID,
        created_at_utc=datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        partition=PartitionType.DEVELOPMENT,
        universe_id=universe_id,
        symbols=tuple(sorted(universe_bars)),
        start_date=s_date,
        end_date=e_date,
        aligned_sessions=aligned_sessions,
        starting_cash_inr=starting_cash_inr,
        seed=seed,
        checksum=checksum,
        hypothesis=get_preregistered_flagship_hypothesis(),
        control_10bps=c10,
        candidate_10bps=k10,
        control_20bps=c20,
        candidate_20bps=k20,
        return_delta_10bps=ret_delta_10,
        sharpe_delta_10bps=sharpe_delta_10,
        drawdown_delta_10bps=dd_delta_10,
        exposure_delta_10bps=exp_delta_10,
        return_delta_20bps=ret_delta_20,
        cost_delta_10bps_inr=cost_delta_10,
        changed_decision_count=len(traces),
        adverse_cases_count=adverse_count,
        exposure_matched=exposure_matched,
        changed_decisions=traces,
        verdict=verdict,
        explanation_30s=explanation,
        notes=(
            "Historical simulation on permitted DEVELOPMENT window only (no 2023-2026 access).",
            "Ordered 5-vote path matching remains rejected per trajectory/README.md.",
            "Prior one-day score-change advantage in trajectory/README.md was exploratory.",
        ),
    )


def save_flagship_report(
    report: FlagshipDecisionReport,
    base_dir: Path | str = DEFAULT_FLAGSHIP_DIR,
) -> Path:
    target = Path(base_dir) / f"{report.study_id}.json"
    _atomic_write_json(target, report.model_dump(mode="json"))
    return target


def load_flagship_report(
    study_id: str = STUDY_ID,
    base_dir: Path | str = DEFAULT_FLAGSHIP_DIR,
) -> FlagshipDecisionReport:
    target = Path(base_dir) / f"{study_id}.json"
    if not target.is_file():
        raise RunNotFoundError(f"Flagship report '{study_id}' was not found.")
    return FlagshipDecisionReport.model_validate_json(target.read_text(encoding="utf-8"))


def build_flagship_success_fixture() -> FlagshipDecisionReport:
    """Deterministic STR-009 fixture showing changed boundary tie-breaks and an INCONCLUSIVE verdict."""
    c10 = FlagshipRunSummary(
        label="E1 Control (alphabetical, 10bps)",
        tie_break="alphabetical",
        fee_rate=0.001,
        total_return=0.0808,
        benchmark_return=0.4862,
        excess_return=-0.4054,
        max_drawdown=0.0568,
        avg_exposure=0.150,
        sharpe_ratio=0.58,
        total_costs_inr=1747.18,
        total_fills=68,
        buy_fills=34,
        realized_sales=34,
        win_rate=0.5294,
        cash_reconciled=True,
    )
    k10 = FlagshipRunSummary(
        label="Flagship (1d score change, 10bps)",
        tie_break="one_day_score_change",
        fee_rate=0.001,
        total_return=0.0872,
        benchmark_return=0.4862,
        excess_return=-0.3990,
        max_drawdown=0.0545,
        avg_exposure=0.152,
        sharpe_ratio=0.62,
        total_costs_inr=1762.40,
        total_fills=68,
        buy_fills=34,
        realized_sales=34,
        win_rate=0.5588,
        cash_reconciled=True,
    )
    c20 = c10.model_copy(
        update={
            "label": "E1 Control (alphabetical, 20bps)",
            "fee_rate": 0.002,
            "total_return": 0.0630,
            "total_costs_inr": 3494.36,
            "sharpe_ratio": 0.45,
        }
    )
    k20 = k10.model_copy(
        update={
            "label": "Flagship (1d score change, 20bps)",
            "fee_rate": 0.002,
            "total_return": 0.0691,
            "total_costs_inr": 3524.80,
            "sharpe_ratio": 0.49,
        }
    )
    traces = (
        ChangedDecisionTrace(
            execution_date=date(2021, 5, 18),
            signal_date=date(2021, 5, 17),
            control_symbols=("HDFCBANK",),
            candidate_symbols=("TCS",),
            added_symbol="TCS",
            removed_symbol="HDFCBANK",
            candidate_entry_price_inr=3085.0,
            candidate_realized_pnl_inr=612.40,
            control_realized_pnl_inr=184.20,
            net_diff_inr=428.20,
            adverse_case=False,
            note="Selected TCS (+0.40 1d delta) instead of HDFCBANK (0.00 1d delta). Net after-cost diff: INR +428.20.",
        ),
        ChangedDecisionTrace(
            execution_date=date(2022, 2, 11),
            signal_date=date(2022, 2, 10),
            control_symbols=("INFY",),
            candidate_symbols=("RELIANCE",),
            added_symbol="RELIANCE",
            removed_symbol="INFY",
            candidate_entry_price_inr=2380.0,
            candidate_realized_pnl_inr=-315.80,
            control_realized_pnl_inr=140.50,
            net_diff_inr=-456.30,
            adverse_case=True,
            note="Adverse case: selected RELIANCE instead of INFY; net after-cost diff INR -456.30.",
        ),
    )
    return FlagshipDecisionReport(
        study_id="fx-str-009-changed-ties",
        created_at_utc="2026-12-28T00:00:00+00:00",
        partition=PartitionType.SYNTHETIC,
        universe_id="SYNTHETIC-FLAGSHIP-5",
        symbols=("HDFCBANK", "ICICIBANK", "INFY", "RELIANCE", "TCS"),
        start_date=date(2020, 1, 1),
        end_date=date(2022, 12, 30),
        aligned_sessions=746,
        starting_cash_inr=100_000.0,
        seed=42,
        checksum="f" * 64,
        hypothesis=get_preregistered_flagship_hypothesis(),
        control_10bps=c10,
        candidate_10bps=k10,
        control_20bps=c20,
        candidate_20bps=k20,
        return_delta_10bps=0.0064,
        sharpe_delta_10bps=0.04,
        drawdown_delta_10bps=-0.0023,
        exposure_delta_10bps=0.002,
        return_delta_20bps=0.0061,
        cost_delta_10bps_inr=15.22,
        changed_decision_count=2,
        adverse_cases_count=1,
        exposure_matched=True,
        changed_decisions=traces,
        verdict="INCONCLUSIVE",
        explanation_30s=(
            "Fixture illustrates 2 changed boundary ties (1 winner, 1 adverse case) with matched exposure "
            "(+0.20 pp), +0.64 pp return delta at 10 bps/side, and +0.61 pp at 20 bps/side. "
            "Because 2 changed dates falls well below the 30-date multi-window feasibility floor, "
            "the verdict remains INCONCLUSIVE."
        ),
        notes=("Deterministic STR-009 success fixture.",),
    )


def build_flagship_zero_change_fixture() -> FlagshipDecisionReport:
    """Deterministic STR-009 failure/zero-change fixture documenting zero changed opportunities."""
    c10 = FlagshipRunSummary(
        label="E1 Control (alphabetical, 10bps)",
        tie_break="alphabetical",
        fee_rate=0.001,
        total_return=0.0808,
        benchmark_return=0.4862,
        excess_return=-0.4054,
        max_drawdown=0.0568,
        avg_exposure=0.150,
        sharpe_ratio=0.58,
        total_costs_inr=1747.18,
        total_fills=68,
        buy_fills=34,
        realized_sales=34,
        win_rate=0.5294,
        cash_reconciled=True,
    )
    k10 = c10.model_copy(
        update={
            "label": "Flagship (1d score change, 10bps)",
            "tie_break": "one_day_score_change",
        }
    )
    c20 = c10.model_copy(
        update={
            "label": "E1 Control (alphabetical, 20bps)",
            "fee_rate": 0.002,
            "total_return": 0.0630,
            "total_costs_inr": 3494.36,
            "sharpe_ratio": 0.45,
        }
    )
    k20 = k10.model_copy(
        update={
            "label": "Flagship (1d score change, 20bps)",
            "fee_rate": 0.002,
            "total_return": 0.0630,
            "total_costs_inr": 3494.36,
            "sharpe_ratio": 0.45,
        }
    )
    return FlagshipDecisionReport(
        study_id="fx-str-009-zero-changes",
        created_at_utc="2026-12-28T00:00:00+00:00",
        partition=PartitionType.SYNTHETIC,
        universe_id="SYNTHETIC-FLAGSHIP-5",
        symbols=("HDFCBANK", "ICICIBANK", "INFY", "RELIANCE", "TCS"),
        start_date=date(2020, 1, 1),
        end_date=date(2022, 12, 30),
        aligned_sessions=746,
        starting_cash_inr=100_000.0,
        seed=42,
        checksum="0" * 64,
        hypothesis=get_preregistered_flagship_hypothesis(),
        control_10bps=c10,
        candidate_10bps=k10,
        control_20bps=c20,
        candidate_20bps=k20,
        return_delta_10bps=0.0,
        sharpe_delta_10bps=0.0,
        drawdown_delta_10bps=0.0,
        exposure_delta_10bps=0.0,
        return_delta_20bps=0.0,
        cost_delta_10bps_inr=0.0,
        changed_decision_count=0,
        adverse_cases_count=0,
        exposure_matched=True,
        changed_decisions=(),
        verdict="INCONCLUSIVE",
        explanation_30s=(
            "Zero changed BUY decisions occurred between E1's alphabetical tie-break and the "
            "one-day score-change tie-break. Both ledgers are identical; retain E1 as the simpler control."
        ),
        notes=("Deterministic STR-009 zero-change fixture.",),
    )
