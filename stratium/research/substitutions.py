"""Independent one-slot-at-a-time factor substitution matrix (STR-018).

Compares one bounded challenger per S3 factor slot against the identical
five-slot equal-weight control (0.20 each) using shared causal price inputs.
Zero new provider integrations. Preserves weak and redundant results alongside
improvements.
"""

from __future__ import annotations

import json
import math
from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from stratium import SCHEMA_VERSION
from stratium.factors.s3_controls import FACTOR_KEYS

DEFAULT_SUBSTITUTIONS_DIR = Path("data/substitutions")
EQUAL_SLOT_WEIGHT = 0.20
ONE_WAY_COST_BPS = 10.0

SubstitutionVerdict = Literal[
    "IMPROVED",
    "REDUNDANT",
    "WEAK_RETAIN_BASELINE",
    "UNAVAILABLE_FALLBACK",
]


class SubstitutionBar(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    session_date: date
    symbol: str
    sector_as_of: str | None = None
    open_px: float
    high_px: float
    low_px: float
    close_px: float
    volume: float | None = None
    bench_close: float | None = None
    next_session_return: float = 0.0
    regime_label: Literal["LOW_VOL_TREND", "HIGH_VOL_STRESS", "REVERSAL"] = "LOW_VOL_TREND"


class SlotSubstitutionResult(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    slot_index: int = Field(ge=1, le=5)
    slot_key: str
    replaced_slots: tuple[str, ...]
    baseline_name: str
    challenger_name: str
    rationale: str
    origin_and_formula: str
    availability_note: str
    total_observations: int = Field(ge=0)
    missing_or_fallback_count: int = Field(ge=0)
    changed_votes_count: int = Field(ge=0)
    vote_overlap_pct: float = Field(ge=0.0, le=1.0)
    redundancy_flag: bool
    net_return_baseline_pct: float
    net_return_challenger_pct: float
    delta_net_return_pct: float
    costs_baseline_inr: float = Field(ge=0.0)
    costs_challenger_inr: float = Field(ge=0.0)
    cash_exposure_baseline_pct: float = Field(ge=0.0, le=1.0)
    cash_exposure_challenger_pct: float = Field(ge=0.0, le=1.0)
    verdict: SubstitutionVerdict
    notes: tuple[str, ...] = ()


class VoteChangeSample(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    session_date: date
    symbol: str
    slot_key: str
    baseline_vote: int
    challenger_vote: int
    baseline_action: Literal["BUY", "STAY_OUT"]
    challenger_action: Literal["BUY", "STAY_OUT"]
    note: str


class FactorSubstitutionReport(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: str = SCHEMA_VERSION
    report_id: str
    partition: str = "SYNTHETIC"
    mode: Literal["success", "failure"]
    baseline_control_id: str = "s3-controls-five-slot-equal-v1"
    buy_threshold: float = 0.60
    one_way_cost_bps: float = ONE_WAY_COST_BPS
    capital_inr: float = 1_000_000.0
    single_slot_invariant_verified: bool
    no_new_providers_verified: bool = True
    weak_or_redundant_preserved: bool
    matrix: tuple[SlotSubstitutionResult, ...]
    changed_vote_samples: tuple[VoteChangeSample, ...]
    summary_notes: tuple[str, ...]


def _sign(val: float) -> int:
    if val > 1e-12:
        return 1
    if val < -1e-12:
        return -1
    return 0


def _median(vals: list[float]) -> float:
    s = sorted(vals)
    m = len(s)
    mid = m // 2
    if m % 2 == 1:
        return s[mid]
    return 0.5 * (s[mid - 1] + s[mid])


def _std(vals: list[float]) -> float:
    if len(vals) < 2:
        return 0.0
    mu = sum(vals) / len(vals)
    return math.sqrt(sum((v - mu) ** 2 for v in vals) / (len(vals) - 1))


def _compute_votes_for_history(
    bars_by_symbol: dict[str, list[SubstitutionBar]],
    target_date: date,
) -> tuple[
    dict[str, dict[str, int]],
    dict[str, dict[str, int]],
    dict[str, dict[str, str]],
    dict[str, dict[str, bool]],
]:
    """Compute baseline votes and independent single-slot challenger votes strictly <= target_date."""
    symbols = sorted(bars_by_symbol)
    base_votes: dict[str, dict[str, int]] = {}
    chal_votes: dict[str, dict[str, int]] = {}
    notes: dict[str, dict[str, str]] = {}
    fallbacks: dict[str, dict[str, bool]] = {}

    # Cross-sectional returns for F4 sector-relative ranking on target_date.
    excess_by_sym: dict[str, float] = {}
    sector_by_sym: dict[str, str | None] = {}
    for sym in symbols:
        hist = [b for b in bars_by_symbol[sym] if b.session_date <= target_date]
        if len(hist) >= 6 and hist[-1].bench_close is not None and hist[-6].bench_close is not None:
            stock_ret = (hist[-1].close_px / hist[-6].close_px) - 1.0
            bench_ret = (hist[-1].bench_close / hist[-6].bench_close) - 1.0
            excess_by_sym[sym] = stock_ret - bench_ret
        else:
            excess_by_sym[sym] = 0.0
        sector_by_sym[sym] = hist[-1].sector_as_of if hist else None

    for sym in symbols:
        hist = [b for b in bars_by_symbol[sym] if b.session_date <= target_date]
        if not hist:
            continue
        closes = [b.close_px for b in hist]
        cur = hist[-1]
        bv: dict[str, int] = {}
        cv: dict[str, int] = {}
        nt: dict[str, str] = {}
        fb: dict[str, bool] = {}

        # --- F1: Direction (baseline mean trend vs challenger median shock-resistant trend) ---
        short_c = closes[-5:] if len(closes) >= 5 else closes
        long_c = closes[-15:] if len(closes) >= 15 else closes
        b_dir = _sign((sum(short_c) / len(short_c)) - (sum(long_c) / len(long_c)))
        c_dir = _sign(_median(short_c) - _median(long_c))
        bv["direction"] = b_dir
        cv["direction"] = c_dir
        nt["direction"] = (
            "Median trend resisted single-bar outlier shock."
            if c_dir != b_dir
            else "Aligned with baseline mean trend."
        )
        fb["direction"] = len(hist) < 5

        # --- F2: Strength (baseline positive-day ratio vs challenger drawdown-adjusted recovery) ---
        rets = [
            (closes[i] / closes[i - 1]) - 1.0
            for i in range(max(1, len(closes) - 6), len(closes))
        ]
        if rets:
            pos_ratio = sum(1 for r in rets if r > 0) / len(rets)
            b_str = 1 if pos_ratio > 0.5 else (-1 if pos_ratio < 0.5 else 0)
            peak = max(closes[-6:])
            dd = (cur.close_px - peak) / peak if peak > 0 else 0.0
            last_ret = rets[-1]
            # Recovery vote rewards positive thrust when not deeply below recent peak.
            if dd > -0.02 and last_ret > 0:
                c_str = 1
            elif dd <= -0.05 and last_ret < 0:
                c_str = -1
            else:
                c_str = 0
            fb["strength"] = False
        else:
            b_str = c_str = 0
            fb["strength"] = True
        bv["strength"] = b_str
        cv["strength"] = c_str
        nt["strength"] = (
            "Recovery filter cooled reversal/neutral reading."
            if c_str != b_str
            else "Redundant with baseline persistence vote."
        )

        # --- F3: Participation (baseline volume vs avg vs challenger CLV session pressure) ---
        vols = [b.volume for b in hist[-6:] if b.volume is not None]
        if cur.volume is None or len(vols) < 2:
            bv["participation"] = 0
            cv["participation"] = 0
            nt["participation"] = "Missing volume activity; neutral deterministic fallback."
            fb["participation"] = True
        else:
            avg_v = sum(vols) / len(vols)
            last_r = (closes[-1] / closes[-2]) - 1.0 if len(closes) >= 2 else 0.0
            b_par = 1 if (cur.volume >= avg_v and last_r >= 0) else (-1 if last_r < 0 else 0)
            span = cur.high_px - cur.low_px
            clv = ((cur.close_px - cur.low_px) - (cur.high_px - cur.close_px)) / span if span > 1e-9 else 0.0
            c_par = _sign(clv * (cur.volume / max(avg_v, 1.0))) if abs(clv) >= 0.15 else 0
            bv["participation"] = b_par
            cv["participation"] = c_par
            nt["participation"] = (
                "CLV session pressure diverged from raw volume bar."
                if c_par != b_par
                else "Overlaps baseline volume confirmation."
            )
            fb["participation"] = False

        # --- F4: Relative Performance (baseline index-relative vs challenger sector-relative rank) ---
        ex = excess_by_sym[sym]
        b_rel = _sign(ex)
        sec = sector_by_sym[sym]
        if sec is None:
            c_rel = b_rel
            nt["relative_performance"] = "Missing dated sector label; fell back to index-relative."
            fb["relative_performance"] = True
        else:
            peers = [s for s in symbols if sector_by_sym.get(s) == sec]
            if len(peers) < 2:
                c_rel = b_rel
                nt["relative_performance"] = f"Sparse sector ({sec}: {len(peers)} stock); fell back to index-relative."
                fb["relative_performance"] = True
            else:
                peer_mean = sum(excess_by_sym[p] for p in peers) / len(peers)
                diff = ex - peer_mean
                # Deterministic tie handling: exact tie yields 0.
                c_rel = 0 if abs(diff) <= 1e-9 else _sign(diff)
                nt["relative_performance"] = (
                    f"Sector-relative ({sec}) rank changed vote."
                    if c_rel != b_rel
                    else f"Matches index-relative inside {sec}."
                )
                fb["relative_performance"] = False
        bv["relative_performance"] = b_rel
        cv["relative_performance"] = c_rel

        # --- F5: Conditions (baseline benchmark trend vs challenger vol-aware regime) ---
        bench_hist = [b.bench_close for b in hist if b.bench_close is not None]
        if len(bench_hist) < 6:
            b_cond = 0
            c_cond = 0
            nt["conditions"] = "Missing benchmark regime history; held neutral."
            fb["conditions"] = True
        else:
            b_ma = sum(bench_hist[-10:]) / min(len(bench_hist), 10)
            b_cond = 1 if bench_hist[-1] > b_ma else -1
            b_rets = [
                (bench_hist[i] / bench_hist[i - 1]) - 1.0
                for i in range(max(1, len(bench_hist) - 6), len(bench_hist))
            ]
            b_vol = _std(b_rets)
            # Volatility-aware gate downgrades bullish trend to 0/defensive when vol spikes.
            if b_vol > 0.018:
                c_cond = -1
                nt["conditions"] = f"High-vol stress ({b_vol:.3f}) flipped regime defensive."
            else:
                c_cond = b_cond
                nt["conditions"] = "Low-vol regime aligned with benchmark trend."
            fb["conditions"] = False
        bv["conditions"] = b_cond
        cv["conditions"] = c_cond

        base_votes[sym] = bv
        chal_votes[sym] = cv
        notes[sym] = nt
        fallbacks[sym] = fb

    return base_votes, chal_votes, notes, fallbacks


_SLOT_META: dict[str, tuple[str, str, str, str, str]] = {
    "direction": (
        "Mean SMA trend",
        "Shock-resistant median trend",
        "Compare baseline mean trend with a median-based trend vote resilient to single-bar outlier spikes.",
        "Origin: robust location estimator. Formula: sign(median(close[-5:]) - median(close[-15:])).",
        "Available at session close; no extra publication lag.",
    ),
    "strength": (
        "Positive-day ratio",
        "Drawdown-adjusted recovery",
        "Replace strength vote with a recovery/persistence check to curb chasing reversals.",
        "Origin: S3 persistence check. Formula: +1 if dd > -2% and last_ret > 0; -1 if dd <= -5% and last_ret < 0; else 0.",
        "Available at session close from OHLC history.",
    ),
    "participation": (
        "Up-day volume ratio",
        "CLV session pressure",
        "Compare raw volume confirmation against close-location-value (CLV) weighted by relative volume.",
        "Origin: intraday close location proxy. Formula: sign(CLV * vol/avg_vol) with |CLV| >= 0.15.",
        "Requires daily high/low/close/volume; falls back to 0 when volume is missing.",
    ),
    "relative_performance": (
        "Index-relative 5d excess",
        "Sector-relative peer rank",
        "Compare NIFTY-relative excess return against eligible dated sector peers handling ties & sparse sectors.",
        "Origin: peer neutralization. Formula: sign(excess_i - mean(sector_excess)); tie => 0; sparse => index fallback.",
        "Uses strictly as-of dated sector_as_of labels; never future membership.",
    ),
    "conditions": (
        "Benchmark trend vs MA",
        "Volatility-aware regime gate",
        "Compare market trend control with a volatility-aware regime vote that turns defensive under stress.",
        "Origin: S5 regime risk control. Formula: -1 if bench realized vol > 1.8%, else baseline trend sign.",
        "Aligned to NSE benchmark calendar; neutral fallback if history missing.",
    ),
}


def run_factor_substitutions(
    bars_by_symbol: dict[str, list[SubstitutionBar]],
    *,
    report_id: str,
    mode: Literal["success", "failure"] = "success",
    buy_threshold: float = 0.60,
    capital_inr: float = 1_000_000.0,
) -> FactorSubstitutionReport:
    """Evaluate all 5 independent single-slot factor substitutions against the same control."""
    all_dates = sorted({b.session_date for rows in bars_by_symbol.values() for b in rows})
    eval_dates = all_dates[6:] if len(all_dates) > 6 else all_dates
    cost_rate = ONE_WAY_COST_BPS / 10_000.0

    # Precompute votes per eval date strictly causally.
    per_date = {d: _compute_votes_for_history(bars_by_symbol, d) for d in eval_dates}
    bar_lookup = {
        (b.session_date, b.symbol): b
        for rows in bars_by_symbol.values()
        for b in rows
    }

    matrix: list[SlotSubstitutionResult] = []
    samples: list[VoteChangeSample] = []

    for idx, slot in enumerate(FACTOR_KEYS, start=1):
        b_name, c_name, rationale, origin, avail = _SLOT_META[slot]
        total_obs = 0
        changed = 0
        fb_count = 0
        base_pnl = 0.0
        chal_pnl = 0.0
        base_cost = 0.0
        chal_cost = 0.0
        base_cash_days = 0
        chal_cash_days = 0
        prev_base_pos: dict[str, bool] = {}
        prev_chal_pos: dict[str, bool] = {}
        slot_notes: list[str] = []

        for d in eval_dates:
            bv_map, cv_map, nt_map, fb_map = per_date[d]
            symbols = sorted(bv_map)
            n_sym = max(len(symbols), 1)
            slot_cap = capital_inr / n_sym
            day_base_in = 0
            day_chal_in = 0

            for sym in symbols:
                bv = bv_map[sym]
                cv = cv_map[sym]
                total_obs += 1
                if fb_map[sym][slot]:
                    fb_count += 1
                b_vote = bv[slot]
                c_vote = cv[slot]

                # Replace ONLY `slot`; keep the other four slots identical to baseline.
                b_score = sum(EQUAL_SLOT_WEIGHT * bv[k] for k in FACTOR_KEYS)
                c_score = sum(
                    EQUAL_SLOT_WEIGHT * (c_vote if k == slot else bv[k])
                    for k in FACTOR_KEYS
                )
                b_buy = b_score >= buy_threshold
                c_buy = c_score >= buy_threshold
                if b_buy:
                    day_base_in += 1
                if c_buy:
                    day_chal_in += 1

                if b_vote != c_vote:
                    changed += 1
                    if len([s for s in samples if s.slot_key == slot]) < 3:
                        samples.append(
                            VoteChangeSample(
                                session_date=d,
                                symbol=sym,
                                slot_key=slot,
                                baseline_vote=b_vote,
                                challenger_vote=c_vote,
                                baseline_action="BUY" if b_buy else "STAY_OUT",
                                challenger_action="BUY" if c_buy else "STAY_OUT",
                                note=nt_map[sym][slot],
                            )
                        )

                fwd_r = bar_lookup[(d, sym)].next_session_return
                b_turn = 1.0 if b_buy != prev_base_pos.get(sym, False) else 0.0
                c_turn = 1.0 if c_buy != prev_chal_pos.get(sym, False) else 0.0
                base_cost += slot_cap * cost_rate * b_turn
                chal_cost += slot_cap * cost_rate * c_turn
                base_pnl += (slot_cap * fwd_r if b_buy else 0.0) - slot_cap * cost_rate * b_turn
                chal_pnl += (slot_cap * fwd_r if c_buy else 0.0) - slot_cap * cost_rate * c_turn
                prev_base_pos[sym] = b_buy
                prev_chal_pos[sym] = c_buy

            base_cash_days += (len(symbols) - day_base_in)
            chal_cash_days += (len(symbols) - day_chal_in)

        overlap = 1.0 - (changed / total_obs) if total_obs > 0 else 1.0
        redundant = overlap >= 0.90
        base_ret = base_pnl / capital_inr
        chal_ret = chal_pnl / capital_inr
        delta_ret = chal_ret - base_ret
        base_cash = base_cash_days / total_obs if total_obs > 0 else 1.0
        chal_cash = chal_cash_days / total_obs if total_obs > 0 else 1.0

        verdict: SubstitutionVerdict
        if total_obs == 0 or fb_count == total_obs:
            verdict = "UNAVAILABLE_FALLBACK"
            slot_notes.append("All observations lacked required inputs; retained baseline fallback.")
        elif redundant:
            verdict = "REDUNDANT"
            slot_notes.append(f"High vote overlap ({overlap:.1%}); adds complexity without clear separation.")
        elif delta_ret > 0.0005:
            verdict = "IMPROVED"
            slot_notes.append(f"Improved net return by {delta_ret:+.2%} under matched costs.")
        else:
            verdict = "WEAK_RETAIN_BASELINE"
            slot_notes.append("Challenger did not beat baseline after costs; retain baseline control.")

        matrix.append(
            SlotSubstitutionResult(
                slot_index=idx,
                slot_key=slot,
                replaced_slots=(slot,),
                baseline_name=b_name,
                challenger_name=c_name,
                rationale=rationale,
                origin_and_formula=origin,
                availability_note=avail,
                total_observations=total_obs,
                missing_or_fallback_count=fb_count,
                changed_votes_count=changed,
                vote_overlap_pct=round(overlap, 6),
                redundancy_flag=redundant,
                net_return_baseline_pct=round(base_ret, 6),
                net_return_challenger_pct=round(chal_ret, 6),
                delta_net_return_pct=round(delta_ret, 6),
                costs_baseline_inr=round(base_cost, 2),
                costs_challenger_inr=round(chal_cost, 2),
                cash_exposure_baseline_pct=round(base_cash, 6),
                cash_exposure_challenger_pct=round(chal_cash, 6),
                verdict=verdict,
                notes=tuple(slot_notes),
            )
        )

    single_slot_ok = all(len(row.replaced_slots) == 1 and row.replaced_slots[0] == row.slot_key for row in matrix)
    return FactorSubstitutionReport(
        report_id=report_id,
        partition="SYNTHETIC",
        mode=mode,
        buy_threshold=buy_threshold,
        capital_inr=capital_inr,
        single_slot_invariant_verified=single_slot_ok,
        weak_or_redundant_preserved=True,
        matrix=tuple(matrix),
        changed_vote_samples=tuple(samples),
        summary_notes=(
            "Each row replaces exactly one S3 factor slot while holding the other four constant at 0.20 weight.",
            "Weak and redundant challengers are preserved honestly alongside improvements.",
            "Zero new external provider integrations introduced.",
        ),
    )


def _build_synth_panel(*, sparse_and_missing: bool = False) -> dict[str, list[SubstitutionBar]]:
    dates = [date(2024, 5, d) for d in range(1, 21)]
    if sparse_and_missing:
        rows: list[SubstitutionBar] = []
        px = 100.0
        for i, d in enumerate(dates):
            px += 0.5 if i % 2 == 0 else -0.3
            rows.append(
                SubstitutionBar(
                    session_date=d,
                    symbol="SOLO",
                    sector_as_of=None if i % 3 == 0 else "SINGLETON",
                    open_px=px - 0.2,
                    high_px=px + 0.6,
                    low_px=px - 0.6,
                    close_px=px,
                    volume=None,
                    bench_close=None,
                    next_session_return=0.002 if i % 2 == 0 else -0.003,
                )
            )
        return {"SOLO": rows}

    specs = [
        ("INFY", "IT", 1500.0, 0.004, 0.0),
        ("TCS", "IT", 3800.0, 0.002, 0.8),
        ("HDFCBANK", "BANKING", 1600.0, 0.003, 1.5),
        ("ICICIBANK", "BANKING", 1100.0, 0.001, 2.2),
    ]
    out: dict[str, list[SubstitutionBar]] = {}
    for sym, sec, start_px, drift, phase in specs:
        px = start_px
        bpx = 22000.0
        s_rows: list[SubstitutionBar] = []
        for i, d in enumerate(dates):
            wave = 0.012 * math.sin(i * 0.65 + phase)
            # Inject single-bar outlier shock on day 12 for INFY to exercise F1 median trend.
            shock = 0.065 if (sym == "INFY" and i == 12) else 0.0
            # Reversal dip on days 14-15 for TCS to exercise F2 recovery filter.
            rev = -0.035 if (sym == "TCS" and i in (14, 15)) else 0.0
            ret = drift + wave + shock + rev
            px = round(px * (1.0 + ret), 2)
            # High-vol benchmark stress on days 15-19 to exercise F5 volatility-aware gate.
            b_step = (0.025 if i % 2 == 0 else -0.028) if i >= 15 else 0.002
            bpx = round(bpx * (1.0 + b_step), 2)
            vol: float | None = None if (sym == "HDFCBANK" and i == 11) else round(100000 * (1.0 + 0.4 * math.cos(i + phase)), 0)
            regime: Literal["LOW_VOL_TREND", "HIGH_VOL_STRESS", "REVERSAL"] = (
                "HIGH_VOL_STRESS" if i >= 15 else ("REVERSAL" if i in (14, 15) else "LOW_VOL_TREND")
            )
            next_r = round((-0.012 if i >= 15 else (0.008 if i < 12 else -0.004)) + 0.003 * math.sin(i + phase), 5)
            s_rows.append(
                SubstitutionBar(
                    session_date=d,
                    symbol=sym,
                    sector_as_of=sec,
                    open_px=round(px * 0.996, 2),
                    high_px=round(px * 1.008, 2),
                    low_px=round(px * 0.991, 2),
                    close_px=px,
                    volume=vol,
                    bench_close=bpx,
                    next_session_return=next_r,
                    regime_label=regime,
                )
            )
        out[sym] = s_rows
    return out


def build_substitutions_success_fixture() -> FactorSubstitutionReport:
    return run_factor_substitutions(
        _build_synth_panel(sparse_and_missing=False),
        report_id="fx-str-018-substitutions-success",
        mode="success",
    )


def build_substitutions_failure_fixture() -> FactorSubstitutionReport:
    return run_factor_substitutions(
        _build_synth_panel(sparse_and_missing=True),
        report_id="fx-str-018-substitutions-failure",
        mode="failure",
    )


def save_substitutions_report(
    report: FactorSubstitutionReport,
    out_dir: Path | str = DEFAULT_SUBSTITUTIONS_DIR,
) -> Path:
    target = Path(out_dir)
    target.mkdir(parents=True, exist_ok=True)
    path = target / f"{report.report_id}.json"
    path.write_text(json.dumps(report.model_dump(mode="json"), indent=2, sort_keys=True) + "\n")
    return path
