"""Five-factor leave-one-out ablation & offline judge demo reports (STR-007).

Single source of truth served identically to CLI, FastAPI, React UI, and Streamlit
fallback (`streamlit_app.py`). Runs 100% offline with zero API keys required.

Guarantees:
- Removes each of the 5 S3 factors one at a time and renormalizes remaining 4
  factors to 0.25 each (sum = 1.0).
- Preserves ALL five removal outcomes, including weaker and failed variants.
- Retains every trial under `data/ablations/trials/<trial_id>.json` and updates
  `data/ablations/latest.json` atomically.
- Captures before/after threshold comparisons on identical dates and fixed settings.
- Includes evidence traces linking recorded votes to fills, losing trades, or vetoes.
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from collections import defaultdict
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from stratium import SCHEMA_VERSION
from stratium.core.errors import InvalidConfigError, RunNotFoundError
from stratium.data.cache import MarketBar
from stratium.factors.s3_controls import (
    BUY_THRESHOLD,
    FACTOR_KEYS,
    FACTOR_RATIONALE,
    compute_s3_daily_score,
)
from stratium.portfolio.replay import PortfolioFill, replay_fixed_universe
from stratium.reporting.performance import build_e0_e1_report

DEFAULT_ABLATIONS_DIR = Path("data/ablations")
FACTOR_LABELS: dict[str, str] = {
    "direction": "Direction (F1)",
    "strength": "Strength (F2)",
    "participation": "Participation (F3)",
    "relative_performance": "Relative performance (F4)",
    "conditions": "Conditions (F5)",
}


def _weights_for(excluded_factor: str | None) -> dict[str, float]:
    if excluded_factor is None:
        return {k: 0.20 for k in FACTOR_KEYS}
    return {k: (0.0 if k == excluded_factor else 0.25) for k in FACTOR_KEYS}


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


def _canonical_checksum(payload: dict[str, object]) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


class FactorAblationVariant(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    variant_id: str
    label: str
    excluded_factor: str | None = None
    rationale: str
    weights: dict[str, float]
    buy_threshold: float
    total_return: float | None = None
    benchmark_return: float | None = None
    excess_return: float | None = None
    delta_return_vs_baseline: float | None = None
    max_drawdown: float | None = None
    delta_drawdown_vs_baseline: float | None = None
    total_fills: int = Field(default=0, ge=0)
    realized_sales: int = Field(default=0, ge=0)
    delta_fills_vs_baseline: int = 0
    total_costs_inr: float = Field(default=0.0, ge=0.0)
    win_rate: float | None = None
    profit_factor: float | None = None
    sharpe_ratio: float | None = None
    cash_reconciled: bool = True
    outcome: Literal["BASELINE", "STRONGER", "WEAKER", "UNCHANGED", "FAILED"]
    error_detail: str | None = None
    explanation: str


class ThresholdComparison(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    before_threshold: float
    after_threshold: float
    before_return: float
    after_return: float
    delta_return: float
    before_fills: int = Field(ge=0)
    after_fills: int = Field(ge=0)
    delta_fills: int
    before_max_drawdown: float
    after_max_drawdown: float
    before_costs_inr: float = Field(ge=0.0)
    after_costs_inr: float = Field(ge=0.0)
    explanation: str


class EvidenceTraceItem(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    trace_id: str
    symbol: str
    signal_date: date
    execution_date: date | None = None
    outcome: Literal["LOSING_TRADE", "WINNING_TRADE", "SKIPPED_VETO"]
    composite_score: float | None = None
    buy_threshold: float
    pnl_inr: float | None = None
    evidence_summary: str
    vote_breakdown: dict[str, float]


class AblationReport(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: str = SCHEMA_VERSION
    trial_id: str
    created_at_utc: str
    report_name: str
    universe_id: str
    start_date: date
    end_date: date
    aligned_sessions: int = Field(ge=1)
    buy_threshold: float
    offline_ready: bool = True
    requires_api_key: bool = False
    checksum: str
    baseline: FactorAblationVariant
    variants: tuple[FactorAblationVariant, ...]
    threshold_comparison: ThresholdComparison | None = None
    evidence_traces: tuple[EvidenceTraceItem, ...] = ()
    notes: tuple[str, ...] = ()


def _extract_trade_evidence_traces(
    fills: tuple[PortfolioFill, ...],
    universe_bars: dict[str, list[MarketBar]],
    benchmark_bars: list[MarketBar],
    *,
    buy_threshold: float,
    start_date: date,
    end_date: date,
) -> tuple[EvidenceTraceItem, ...]:
    """Trace recorded S3 evidence to at least one losing trade, winning trade, and skipped veto."""
    lots: dict[str, list[tuple[int, float, date]]] = defaultdict(list)
    losing: EvidenceTraceItem | None = None
    winning: EvidenceTraceItem | None = None

    for f in sorted(fills, key=lambda x: (x.execution_date, x.fill_id)):
        if f.side == "BUY":
            unit_cost = f.price_inr + (f.cost_inr / f.quantity)
            lots[f.symbol].append((f.quantity, unit_cost, f.signal_date))
        else:
            rem = f.quantity
            sell_net = f.price_inr - (f.cost_inr / f.quantity)
            trade_pnl = 0.0
            entry_sig = f.signal_date
            while rem > 0 and lots[f.symbol]:
                l_qty, l_cost, l_sig = lots[f.symbol][0]
                take = min(rem, l_qty)
                trade_pnl += (sell_net - l_cost) * take
                entry_sig = l_sig
                if take == l_qty:
                    lots[f.symbol].pop(0)
                else:
                    lots[f.symbol][0] = (l_qty - take, l_cost, l_sig)
                rem -= take

            if (trade_pnl < 0 and losing is None) or (trade_pnl > 0 and winning is None):
                sym_bars = [b for b in universe_bars.get(f.symbol, []) if b.session_date <= entry_sig]
                b_bars = [b for b in benchmark_bars if b.session_date <= entry_sig]
                score = compute_s3_daily_score(
                    f.symbol, sym_bars, b_bars, entry_sig, buy_threshold=buy_threshold
                )
                votes = {fc.key: float(fc.score or 0.0) for fc in score.factors}
                item = EvidenceTraceItem(
                    trace_id=f"trace-{f.symbol.lower()}-{f.execution_date.isoformat()}",
                    symbol=f.symbol,
                    signal_date=entry_sig,
                    execution_date=f.execution_date,
                    outcome="LOSING_TRADE" if trade_pnl < 0 else "WINNING_TRADE",
                    composite_score=score.composite_score,
                    buy_threshold=buy_threshold,
                    pnl_inr=round(trade_pnl, 2),
                    evidence_summary=(
                        f"{f.symbol} entered on {entry_sig} signal "
                        f"(score {score.composite_score if score.composite_score is not None else 'N/A'}) "
                        f"and exited {f.execution_date} ({f.exit_type}) for net INR {trade_pnl:,.2f}."
                    ),
                    vote_breakdown=votes,
                )
                if trade_pnl < 0 and losing is None:
                    losing = item
                elif trade_pnl > 0 and winning is None:
                    winning = item
            if losing is not None and winning is not None:
                break

    # Find one near-threshold skipped veto (STAY_OUT with positive composite score)
    skipped: EvidenceTraceItem | None = None
    for sym in sorted(universe_bars):
        bars_in_win = [
            b for b in sorted(universe_bars[sym], key=lambda x: x.session_date)
            if start_date <= b.session_date <= end_date
        ]
        # Sample evenly for speed while remaining deterministic
        step = max(1, len(bars_in_win) // 15)
        for b in bars_in_win[::step]:
            hist = [x for x in universe_bars[sym] if x.session_date <= b.session_date]
            b_hist = [x for x in benchmark_bars if x.session_date <= b.session_date]
            score = compute_s3_daily_score(
                sym, hist, b_hist, b.session_date, buy_threshold=buy_threshold
            )
            if (
                score.eligible
                and score.signal == "STAY_OUT"
                and score.composite_score is not None
                and score.composite_score >= (buy_threshold - 0.25)
            ):
                skipped = EvidenceTraceItem(
                    trace_id=f"veto-{sym.lower()}-{b.session_date.isoformat()}",
                    symbol=sym,
                    signal_date=b.session_date,
                    execution_date=None,
                    outcome="SKIPPED_VETO",
                    composite_score=score.composite_score,
                    buy_threshold=buy_threshold,
                    pnl_inr=None,
                    evidence_summary=(
                        f"{sym} on {b.session_date} vetoed (STAY_OUT): composite "
                        f"{score.composite_score:+.4f} < threshold {buy_threshold:+.2f}."
                    ),
                    vote_breakdown={fc.key: float(fc.score or 0.0) for fc in score.factors},
                )
                break
        if skipped is not None:
            break

    items: list[EvidenceTraceItem] = []
    if losing is not None:
        items.append(losing)
    if skipped is not None:
        items.append(skipped)
    if winning is not None:
        items.append(winning)
    return tuple(items)


def _classify_outcome(delta_return: float) -> Literal["STRONGER", "WEAKER", "UNCHANGED"]:
    if delta_return > 1e-6:
        return "STRONGER"
    if delta_return < -1e-6:
        return "WEAKER"
    return "UNCHANGED"


def run_factor_ablation(
    universe_bars: dict[str, list[MarketBar]],
    benchmark_bars: list[MarketBar],
    *,
    start_date: date | str = "2020-01-01",
    end_date: date | str = "2022-12-30",
    universe_id: str = "NIFTY50-DEV-5",
    buy_threshold: float = BUY_THRESHOLD,
    after_threshold: float | None = None,
    trial_id: str | None = None,
    report_name: str = "Five-Factor Leave-One-Out Ablation (Offline)",
) -> AblationReport:
    """Run baseline + all 5 renormalized single-factor removals on identical dates."""
    s_date = start_date if isinstance(start_date, date) else date.fromisoformat(start_date)
    e_date = end_date if isinstance(end_date, date) else date.fromisoformat(end_date)
    if s_date > e_date:
        raise InvalidConfigError("start_date must be <= end_date.")

    base_replay = replay_fixed_universe(
        universe_bars,
        benchmark_bars,
        start_date=s_date,
        end_date=e_date,
        universe_id=universe_id,
        buy_threshold=buy_threshold,
    )
    base_perf = build_e0_e1_report(base_replay, benchmark_bars, require_two_years=False)
    baseline = FactorAblationVariant(
        variant_id="baseline",
        label="All 5 factors (baseline)",
        excluded_factor=None,
        rationale="Equal-weight (0.20 each) five-factor baseline ensemble requiring composite >= buy threshold.",
        weights=_weights_for(None),
        buy_threshold=buy_threshold,
        total_return=base_perf.e1_total_return,
        benchmark_return=base_perf.e0_total_return,
        excess_return=base_perf.excess_total_return,
        delta_return_vs_baseline=0.0,
        max_drawdown=base_perf.drawdown_episode.max_drawdown,
        delta_drawdown_vs_baseline=0.0,
        total_fills=base_perf.total_fills,
        realized_sales=base_perf.realized_sales,
        delta_fills_vs_baseline=0,
        total_costs_inr=base_perf.total_costs_inr,
        win_rate=base_perf.win_rate,
        profit_factor=base_perf.profit_factor,
        sharpe_ratio=base_perf.sharpe_ratio,
        cash_reconciled=base_perf.cash_reconciled,
        outcome="BASELINE",
        explanation=(
            f"Baseline produced {base_perf.e1_total_return:+.2%} net return across "
            f"{base_perf.total_fills} fills (max DD {base_perf.drawdown_episode.max_drawdown:.2%})."
        ),
    )

    variants: list[FactorAblationVariant] = []
    for key in FACTOR_KEYS:
        label = FACTOR_LABELS[key]
        try:
            v_replay = replay_fixed_universe(
                universe_bars,
                benchmark_bars,
                start_date=s_date,
                end_date=e_date,
                universe_id=universe_id,
                excluded_factor=key,
                buy_threshold=buy_threshold,
            )
            v_perf = build_e0_e1_report(v_replay, benchmark_bars, require_two_years=False)
            d_ret = round(v_perf.e1_total_return - base_perf.e1_total_return, 6)
            d_dd = round(
                v_perf.drawdown_episode.max_drawdown - base_perf.drawdown_episode.max_drawdown, 6
            )
            d_fills = v_perf.total_fills - base_perf.total_fills
            outcome = _classify_outcome(d_ret)
            explanation = (
                f"Removing {label} (remaining 4 renormalized to 0.25 each) changed return by "
                f"{d_ret:+.2%}, max DD by {d_dd:+.2%}, and fills by {d_fills:+d} "
                f"({v_perf.total_fills} total). Outcome: {outcome}."
            )
            variants.append(
                FactorAblationVariant(
                    variant_id=f"drop-{key}",
                    label=f"Without {label}",
                    excluded_factor=key,
                    rationale=FACTOR_RATIONALE[key],
                    weights=_weights_for(key),
                    buy_threshold=buy_threshold,
                    total_return=v_perf.e1_total_return,
                    benchmark_return=v_perf.e0_total_return,
                    excess_return=v_perf.excess_total_return,
                    delta_return_vs_baseline=d_ret,
                    max_drawdown=v_perf.drawdown_episode.max_drawdown,
                    delta_drawdown_vs_baseline=d_dd,
                    total_fills=v_perf.total_fills,
                    realized_sales=v_perf.realized_sales,
                    delta_fills_vs_baseline=d_fills,
                    total_costs_inr=v_perf.total_costs_inr,
                    win_rate=v_perf.win_rate,
                    profit_factor=v_perf.profit_factor,
                    sharpe_ratio=v_perf.sharpe_ratio,
                    cash_reconciled=v_perf.cash_reconciled,
                    outcome=outcome,
                    explanation=explanation,
                )
            )
        except Exception as exc:  # Preserve failed variants explicitly
            variants.append(
                FactorAblationVariant(
                    variant_id=f"drop-{key}",
                    label=f"Without {label}",
                    excluded_factor=key,
                    rationale=FACTOR_RATIONALE[key],
                    weights=_weights_for(key),
                    buy_threshold=buy_threshold,
                    outcome="FAILED",
                    cash_reconciled=False,
                    error_detail=str(exc),
                    explanation=f"Variant failed cleanly and is preserved for audit: {exc}",
                )
            )

    threshold_cmp: ThresholdComparison | None = None
    if after_threshold is not None:
        after_replay = replay_fixed_universe(
            universe_bars,
            benchmark_bars,
            start_date=s_date,
            end_date=e_date,
            universe_id=universe_id,
            buy_threshold=after_threshold,
        )
        after_perf = build_e0_e1_report(after_replay, benchmark_bars, require_two_years=False)
        d_ret = round(after_perf.e1_total_return - base_perf.e1_total_return, 6)
        d_fills = after_perf.total_fills - base_perf.total_fills
        threshold_cmp = ThresholdComparison(
            before_threshold=buy_threshold,
            after_threshold=after_threshold,
            before_return=base_perf.e1_total_return,
            after_return=after_perf.e1_total_return,
            delta_return=d_ret,
            before_fills=base_perf.total_fills,
            after_fills=after_perf.total_fills,
            delta_fills=d_fills,
            before_max_drawdown=base_perf.drawdown_episode.max_drawdown,
            after_max_drawdown=after_perf.drawdown_episode.max_drawdown,
            before_costs_inr=base_perf.total_costs_inr,
            after_costs_inr=after_perf.total_costs_inr,
            explanation=(
                f"Raising/changing threshold {buy_threshold:.2f} -> {after_threshold:.2f} "
                f"changed return {base_perf.e1_total_return:+.2%} -> {after_perf.e1_total_return:+.2%} "
                f"({d_ret:+.2%}) and fills {base_perf.total_fills} -> {after_perf.total_fills} ({d_fills:+d})."
            ),
        )

    traces = _extract_trade_evidence_traces(
        base_replay.fills,
        universe_bars,
        benchmark_bars,
        buy_threshold=buy_threshold,
        start_date=s_date,
        end_date=e_date,
    )

    now_utc = datetime.now(timezone.utc).replace(microsecond=0)
    checksum = _canonical_checksum(
        {
            "universe_id": universe_id,
            "start_date": s_date.isoformat(),
            "end_date": e_date.isoformat(),
            "buy_threshold": buy_threshold,
            "after_threshold": after_threshold,
            "baseline_return": baseline.total_return,
            "variants": [
                (v.variant_id, v.outcome, v.total_return, v.total_fills) for v in variants
            ],
        }
    )
    resolved_trial_id = trial_id or f"abl-{s_date.isoformat()}-{e_date.isoformat()}-t{int(round(buy_threshold * 100)):02d}-{checksum[:8]}"

    return AblationReport(
        trial_id=resolved_trial_id,
        created_at_utc=now_utc.isoformat(),
        report_name=report_name,
        universe_id=universe_id,
        start_date=s_date,
        end_date=e_date,
        aligned_sessions=base_perf.aligned_sessions,
        buy_threshold=buy_threshold,
        checksum=checksum,
        baseline=baseline,
        variants=tuple(variants),
        threshold_comparison=threshold_cmp,
        evidence_traces=traces,
        notes=(
            "Offline historical simulation only. No external API calls or API keys required.",
            "All five leave-one-out variants are retained, including weaker or failed outcomes.",
            "Remaining four factors are renormalized to 0.25 each (sum = 1.00).",
        ),
    )


def save_ablation_report(
    report: AblationReport,
    base_dir: Path | str = DEFAULT_ABLATIONS_DIR,
) -> Path:
    """Persist every trial immutably and update `latest.json` atomically."""
    root = Path(base_dir)
    trials_dir = root / "trials"
    trials_dir.mkdir(parents=True, exist_ok=True)
    target = trials_dir / f"{report.trial_id}.json"
    seq = 1
    while target.exists():
        existing_checksum = json.loads(target.read_text(encoding="utf-8")).get("checksum")
        if existing_checksum == report.checksum:
            break
        seq += 1
        target = trials_dir / f"{report.trial_id}-r{seq}.json"
    payload = report.model_dump(mode="json")
    _atomic_write_json(target, payload)
    _atomic_write_json(root / "latest.json", payload)
    return target


def load_ablation_report(
    trial_id: str | None = None,
    base_dir: Path | str = DEFAULT_ABLATIONS_DIR,
) -> AblationReport:
    """Load either a specific persisted trial or `latest.json` from offline cache."""
    root = Path(base_dir)
    path = (root / "trials" / f"{trial_id}.json") if trial_id else (root / "latest.json")
    if not path.is_file():
        raise RunNotFoundError(
            f"Ablation report '{path.name}' not found. Run `python -m stratium ablation run` first."
        )
    return AblationReport.model_validate_json(path.read_text(encoding="utf-8"))


def list_ablation_trials(base_dir: Path | str = DEFAULT_ABLATIONS_DIR) -> list[dict[str, object]]:
    """List metadata for every retained ablation trial."""
    trials_dir = Path(base_dir) / "trials"
    if not trials_dir.exists():
        return []
    rows: list[dict[str, object]] = []
    for p in sorted(trials_dir.glob("*.json")):
        rep = AblationReport.model_validate_json(p.read_text(encoding="utf-8"))
        rows.append(
            {
                "trial_id": rep.trial_id,
                "created_at_utc": rep.created_at_utc,
                "start_date": rep.start_date.isoformat(),
                "end_date": rep.end_date.isoformat(),
                "buy_threshold": rep.buy_threshold,
                "baseline_return": rep.baseline.total_return,
                "variants_count": len(rep.variants),
                "checksum": rep.checksum[:12],
            }
        )
    return rows


def build_ablation_fixture_report(
    *,
    before_threshold: float = 0.60,
    after_threshold: float = 0.70,
) -> AblationReport:
    """Deterministic STR-007 fixture displaying all 5 outcomes including weaker & failed variants."""
    baseline = FactorAblationVariant(
        variant_id="baseline",
        label="All 5 factors (baseline)",
        excluded_factor=None,
        rationale="Equal-weight (0.20 each) baseline ensemble requiring composite >= buy threshold.",
        weights=_weights_for(None),
        buy_threshold=before_threshold,
        total_return=0.0688,
        benchmark_return=0.4862,
        excess_return=-0.4174,
        delta_return_vs_baseline=0.0,
        max_drawdown=0.0409,
        delta_drawdown_vs_baseline=0.0,
        total_fills=252,
        realized_sales=126,
        delta_fills_vs_baseline=0,
        total_costs_inr=26856.34,
        win_rate=0.5079,
        profit_factor=1.29,
        sharpe_ratio=0.65,
        cash_reconciled=True,
        outcome="BASELINE",
        explanation="Deterministic baseline fixture with all five equal-weight votes.",
    )
    fixture_specs: list[tuple[str, float | None, float | None, int, Literal["STRONGER", "WEAKER", "UNCHANGED", "FAILED"], str | None]] = [
        ("direction", 0.0412, 0.0560, 290, "WEAKER", None),
        ("strength", 0.0520, 0.0495, 268, "WEAKER", None),
        ("participation", 0.0715, 0.0430, 214, "STRONGER", None),
        ("relative_performance", 0.0688, 0.0409, 252, "UNCHANGED", None),
        ("conditions", None, None, 0, "FAILED", "Synthetic fault injected: benchmark regime series missing."),
    ]
    variants: list[FactorAblationVariant] = []
    for key, ret, dd, fills, outcome, err in fixture_specs:
        d_ret = round(ret - 0.0688, 6) if ret is not None else None
        d_dd = round(dd - 0.0409, 6) if dd is not None else None
        variants.append(
            FactorAblationVariant(
                variant_id=f"drop-{key}",
                label=f"Without {FACTOR_LABELS[key]}",
                excluded_factor=key,
                rationale=FACTOR_RATIONALE[key],
                weights=_weights_for(key),
                buy_threshold=before_threshold,
                total_return=ret,
                benchmark_return=0.4862 if ret is not None else None,
                excess_return=round(ret - 0.4862, 6) if ret is not None else None,
                delta_return_vs_baseline=d_ret,
                max_drawdown=dd,
                delta_drawdown_vs_baseline=d_dd,
                total_fills=fills,
                realized_sales=fills // 2,
                delta_fills_vs_baseline=fills - 252,
                total_costs_inr=round(fills * 106.5, 2),
                win_rate=0.48 if outcome == "WEAKER" else (0.52 if outcome == "STRONGER" else None),
                profit_factor=1.12 if outcome == "WEAKER" else (1.35 if outcome == "STRONGER" else None),
                sharpe_ratio=0.42 if outcome == "WEAKER" else (0.71 if outcome == "STRONGER" else None),
                cash_reconciled=outcome != "FAILED",
                outcome=outcome,
                error_detail=err,
                explanation=(
                    f"Variant failed cleanly and remains visible: {err}"
                    if outcome == "FAILED"
                    else f"Dropping {FACTOR_LABELS[key]} (renormalized to 0.25 each) produced {d_ret:+.2%} return delta and {fills - 252:+d} fills ({outcome})."
                ),
            )
        )

    after_ret = 0.0490 if after_threshold > before_threshold else (0.0810 if after_threshold < before_threshold else 0.0688)
    after_fills = 180 if after_threshold > before_threshold else (310 if after_threshold < before_threshold else 252)
    threshold_cmp = ThresholdComparison(
        before_threshold=before_threshold,
        after_threshold=after_threshold,
        before_return=0.0688,
        after_return=after_ret,
        delta_return=round(after_ret - 0.0688, 6),
        before_fills=252,
        after_fills=after_fills,
        delta_fills=after_fills - 252,
        before_max_drawdown=0.0409,
        after_max_drawdown=0.0320 if after_threshold > before_threshold else 0.0550,
        before_costs_inr=26856.34,
        after_costs_inr=round(after_fills * 106.5, 2),
        explanation=(
            f"Fixture threshold shift {before_threshold:.2f} -> {after_threshold:.2f}: "
            f"return {0.0688:+.2%} -> {after_ret:+.2%}, fills 252 -> {after_fills}."
        ),
    )

    traces = (
        EvidenceTraceItem(
            trace_id="fx-loss-infy",
            symbol="INFY",
            signal_date=date(2022, 4, 18),
            execution_date=date(2022, 4, 29),
            outcome="LOSING_TRADE",
            composite_score=0.64,
            buy_threshold=before_threshold,
            pnl_inr=-1245.50,
            evidence_summary="INFY entered on 2022-04-18 (score +0.64) and stopped out on 2022-04-29 for INR -1,245.50.",
            vote_breakdown={
                "direction": 1.0,
                "strength": 0.2,
                "participation": 1.0,
                "relative_performance": 0.0,
                "conditions": 1.0,
            },
        ),
        EvidenceTraceItem(
            trace_id="fx-veto-tcs",
            symbol="TCS",
            signal_date=date(2022, 6, 14),
            execution_date=None,
            outcome="SKIPPED_VETO",
            composite_score=0.52,
            buy_threshold=before_threshold,
            pnl_inr=None,
            evidence_summary="TCS on 2022-06-14 vetoed (STAY_OUT): composite +0.52 < threshold +0.60.",
            vote_breakdown={
                "direction": 1.0,
                "strength": 0.6,
                "participation": 0.0,
                "relative_performance": 1.0,
                "conditions": 0.0,
            },
        ),
    )

    checksum = _canonical_checksum({"fixture": "str-007", "before": before_threshold, "after": after_threshold})
    return AblationReport(
        trial_id="fx-str-007-ablation",
        created_at_utc="2026-12-28T00:00:00+00:00",
        report_name="STR-007 Fixture (All 5 Outcomes incl. Weaker & Failed)",
        universe_id="SYNTHETIC-STR-007",
        start_date=date(2020, 1, 1),
        end_date=date(2022, 12, 30),
        aligned_sessions=746,
        buy_threshold=before_threshold,
        checksum=checksum,
        baseline=baseline,
        variants=tuple(variants),
        threshold_comparison=threshold_cmp,
        evidence_traces=traces,
        notes=(
            "Synthetic fixture verifying all five removal outcomes remain visible, including WEAKER and FAILED.",
            "Offline judge demo trace works with zero API keys or external services.",
        ),
    )
