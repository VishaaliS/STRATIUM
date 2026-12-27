"""Exact S3 five-factor daily baseline controls (SPEC.md §S3).

Zero lookahead: both stock and benchmark series are sliced strictly to
session_date <= as_of_date before computing any indicator or vote.
Warm-up and missing aligned benchmark quotes block scoring cleanly.
"""

from __future__ import annotations

import math
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from stratium import SCHEMA_VERSION
from stratium.core.errors import InvalidConfigError
from stratium.data.cache import MarketBar

S3_VERSION = "s3-controls-v1"
EQUAL_WEIGHT = 0.20
BUY_THRESHOLD = 0.60
FACTOR_KEYS: tuple[str, ...] = (
    "direction",
    "strength",
    "participation",
    "relative_performance",
    "conditions",
)
FACTOR_RATIONALE: dict[str, str] = {
    "direction": "Confirms longer-term trend alignment (SMA50 vs SMA200) to avoid fighting secular downtrends.",
    "strength": "Measures recent 20-day persistence of positive returns so entries favor steady accumulation.",
    "participation": "Requires above-average volume on up days to filter low-conviction price drift.",
    "relative_performance": "Selects stocks outperforming NIFTY 50 over 20 sessions rather than laggards.",
    "conditions": "Checks overall NIFTY 50 regime (close vs SMA100) to reduce buying into broad drawdowns.",
}


def _sign(value: float) -> Literal[-1, 0, 1]:
    if value > 0:
        return 1
    if value < 0:
        return -1
    return 0


def _mean(values: list[float]) -> float:
    return sum(values) / len(values)


class FactorContribution(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    index: int = Field(ge=1, le=5)
    key: str = Field(min_length=1)
    label: str = Field(min_length=1)
    formula: str = Field(min_length=1)
    lookback: str = Field(min_length=1)
    raw_metric: float | None = None
    score: float | None = Field(default=None, ge=-1.0, le=1.0)
    weight: float = Field(ge=0.0, le=1.0)
    contribution: float | None = None
    source_start: date | None = None
    source_end: date | None = None
    available: bool
    evidence: str = Field(min_length=1)

    @field_validator("raw_metric", "score", "contribution")
    @classmethod
    def _finite_optional(cls, value: float | None) -> float | None:
        if value is not None and not math.isfinite(value):
            raise ValueError("value must be finite")
        return value


class DailyScoreExplanation(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: str = SCHEMA_VERSION
    version: str = S3_VERSION
    symbol: str
    benchmark_symbol: str
    as_of_date: date
    eligible: bool
    blocked_reason: str | None = None
    composite_score: float | None = None
    buy_threshold: float = BUY_THRESHOLD
    signal: Literal["BUY", "STAY_OUT", "BLOCKED"]
    reason: str
    factors: tuple[
        FactorContribution,
        FactorContribution,
        FactorContribution,
        FactorContribution,
        FactorContribution,
    ]


def compute_s3_daily_score(
    symbol: str,
    stock_bars: list[MarketBar],
    benchmark_bars: list[MarketBar],
    as_of_date: date | str,
    *,
    benchmark_symbol: str = "NIFTY50",
    excluded_factor: str | None = None,
    buy_threshold: float = BUY_THRESHOLD,
) -> DailyScoreExplanation:
    """Compute the five S3 baseline factor votes strictly as-of `as_of_date`.

    When `excluded_factor` is provided, that factor is zero-weighted (ablated)
    and the remaining four factors are renormalized to 0.25 each (sum = 1.0).
    """
    if excluded_factor is not None and excluded_factor not in FACTOR_KEYS:
        raise InvalidConfigError(
            f"Unknown excluded_factor '{excluded_factor}'. Expected one of {FACTOR_KEYS}."
        )
    if not math.isfinite(buy_threshold) or buy_threshold <= -1.0 or buy_threshold > 1.0:
        raise InvalidConfigError(
            f"buy_threshold must be finite and in (-1.0, 1.0], got {buy_threshold}."
        )
    active_weight = 0.25 if excluded_factor is not None else EQUAL_WEIGHT

    cutoff = as_of_date if isinstance(as_of_date, date) else date.fromisoformat(as_of_date)

    # Hard causal slice: future observations after cutoff are never read.
    s_bars = sorted(
        (b for b in stock_bars if b.session_date <= cutoff),
        key=lambda b: b.session_date,
    )
    b_bars = sorted(
        (b for b in benchmark_bars if b.session_date <= cutoff),
        key=lambda b: b.session_date,
    )

    def _blocked(reason: str) -> DailyScoreExplanation:
        specs = (
            (1, "direction", "Direction", "sign(SMA50(C) - SMA200(C))", "200 sessions"),
            (2, "strength", "Strength", "mean(last 20 daily return signs)", "21 sessions"),
            (3, "participation", "Participation", "sign(C - O) if V > mean(prev 20 V) else 0", "21 sessions"),
            (4, "relative_performance", "Relative performance", "sign(stock R20 - index R20)", "21 aligned sessions"),
            (5, "conditions", "Conditions", "sign(index C - index SMA100)", "100 index sessions"),
        )
        return DailyScoreExplanation(
            symbol=symbol.upper(),
            benchmark_symbol=benchmark_symbol.upper(),
            as_of_date=cutoff,
            eligible=False,
            blocked_reason=reason,
            composite_score=None,
            buy_threshold=buy_threshold,
            signal="BLOCKED",
            reason=reason,
            factors=tuple(
                FactorContribution(
                    index=idx,
                    key=key,
                    label=label,
                    formula=formula,
                    lookback=lookback,
                    weight=0.0 if key == excluded_factor else active_weight,
                    available=False,
                    evidence=reason,
                )
                for idx, key, label, formula, lookback in specs
            ),  # type: ignore[arg-type]
        )

    if not s_bars or s_bars[-1].session_date != cutoff:
        return _blocked(
            f"No {symbol.upper()} bar available on {cutoff.isoformat()}."
        )
    if not b_bars or b_bars[-1].session_date != cutoff:
        return _blocked(
            f"No aligned {benchmark_symbol.upper()} benchmark bar available on {cutoff.isoformat()}."
        )
    if len(s_bars) < 200:
        return _blocked(
            f"Incomplete stock warm-up: {len(s_bars)}/200 sessions available as of {cutoff.isoformat()}."
        )
    if len(b_bars) < 100:
        return _blocked(
            f"Incomplete benchmark warm-up: {len(b_bars)}/100 sessions available as of {cutoff.isoformat()}."
        )

    # F1 Direction: sign(SMA50(C) - SMA200(C))
    closes = [b.close for b in s_bars]
    sma50 = _mean(closes[-50:])
    sma200 = _mean(closes[-200:])
    f1_raw = sma50 - sma200
    f1_score = float(_sign(f1_raw))
    f1 = FactorContribution(
        index=1,
        key="direction",
        label="Direction",
        formula="sign(SMA50(C) - SMA200(C))",
        lookback="200 sessions",
        raw_metric=round(f1_raw, 4),
        score=f1_score,
        weight=EQUAL_WEIGHT,
        contribution=round(f1_score * EQUAL_WEIGHT, 6),
        source_start=s_bars[-200].session_date,
        source_end=cutoff,
        available=True,
        evidence=f"SMA50 {sma50:.2f} vs SMA200 {sma200:.2f} (diff {f1_raw:+.2f}).",
    )

    # F2 Strength: mean of last 20 daily return signs
    ret_signs = [
        _sign(s_bars[i].close - s_bars[i - 1].close)
        for i in range(len(s_bars) - 20, len(s_bars))
    ]
    f2_score = _mean([float(x) for x in ret_signs])
    pos_days = sum(1 for x in ret_signs if x > 0)
    neg_days = sum(1 for x in ret_signs if x < 0)
    f2 = FactorContribution(
        index=2,
        key="strength",
        label="Strength",
        formula="mean(last 20 daily return signs)",
        lookback="21 sessions",
        raw_metric=round(f2_score, 6),
        score=round(f2_score, 6),
        weight=EQUAL_WEIGHT,
        contribution=round(f2_score * EQUAL_WEIGHT, 6),
        source_start=s_bars[-21].session_date,
        source_end=cutoff,
        available=True,
        evidence=f"{pos_days} up, {neg_days} down, {20 - pos_days - neg_days} flat in last 20 sessions.",
    )

    # F3 Participation: sign(close - open) if V > mean(preceding 20 V), else 0
    today = s_bars[-1]
    prev_20_vol = _mean([b.volume for b in s_bars[-21:-1]])
    vol_ratio = (today.volume / prev_20_vol) if prev_20_vol > 0 else 0.0
    if today.volume > prev_20_vol:
        f3_score = float(_sign(today.close - today.open))
        f3_ev = f"Volume {today.volume:,.0f} > 20d avg {prev_20_vol:,.0f} ({vol_ratio:.2f}x); C-O={today.close - today.open:+.2f}."
    else:
        f3_score = 0.0
        f3_ev = f"Volume {today.volume:,.0f} <= 20d avg {prev_20_vol:,.0f} ({vol_ratio:.2f}x); vote neutral (0)."
    f3 = FactorContribution(
        index=3,
        key="participation",
        label="Participation",
        formula="sign(C - O) if V > mean(prev 20 V) else 0",
        lookback="21 sessions",
        raw_metric=round(vol_ratio, 4),
        score=f3_score,
        weight=EQUAL_WEIGHT,
        contribution=round(f3_score * EQUAL_WEIGHT, 6),
        source_start=s_bars[-21].session_date,
        source_end=cutoff,
        available=True,
        evidence=f3_ev,
    )

    # F4 Relative performance: sign(stock R20 - NIFTY 50 R20)
    stock_r20 = (s_bars[-1].close / s_bars[-21].close) - 1.0
    bench_r20 = (b_bars[-1].close / b_bars[-21].close) - 1.0
    rel_diff = stock_r20 - bench_r20
    f4_score = float(_sign(rel_diff))
    f4 = FactorContribution(
        index=4,
        key="relative_performance",
        label="Relative performance",
        formula="sign(stock R20 - index R20)",
        lookback="21 sessions",
        raw_metric=round(rel_diff, 6),
        score=f4_score,
        weight=EQUAL_WEIGHT,
        contribution=round(f4_score * EQUAL_WEIGHT, 6),
        source_start=s_bars[-21].session_date,
        source_end=cutoff,
        available=True,
        evidence=f"Stock R20 {stock_r20:+.2%} vs {benchmark_symbol.upper()} R20 {bench_r20:+.2%} (spread {rel_diff:+.2%}).",
    )

    # F5 Conditions: sign(index close - index SMA100)
    b_closes = [b.close for b in b_bars]
    b_sma100 = _mean(b_closes[-100:])
    f5_raw = b_bars[-1].close - b_sma100
    f5_score = float(_sign(f5_raw))
    f5 = FactorContribution(
        index=5,
        key="conditions",
        label="Conditions",
        formula="sign(index C - index SMA100)",
        lookback="100 index sessions",
        raw_metric=round(f5_raw, 4),
        score=f5_score,
        weight=EQUAL_WEIGHT,
        contribution=round(f5_score * EQUAL_WEIGHT, 6),
        source_start=b_bars[-100].session_date,
        source_end=cutoff,
        available=True,
        evidence=f"{benchmark_symbol.upper()} close {b_bars[-1].close:.2f} vs SMA100 {b_sma100:.2f} ({f5_raw:+.2f}).",
    )

    raw_factors = (f1, f2, f3, f4, f5)
    if excluded_factor is not None:
        factors = tuple(
            fc.model_copy(
                update={
                    "weight": 0.0 if fc.key == excluded_factor else active_weight,
                    "contribution": 0.0
                    if fc.key == excluded_factor
                    else round((fc.score or 0.0) * active_weight, 6),
                    "evidence": (
                        f"[EXCLUDED for ablation] {fc.evidence}"
                        if fc.key == excluded_factor
                        else fc.evidence
                    ),
                }
            )
            for fc in raw_factors
        )  # type: ignore[assignment]
    else:
        factors = raw_factors

    # Full precision comparison against S >= buy_threshold (SPEC.md §S3 / STR-007)
    composite_exact = sum((f.score or 0.0) * f.weight for f in factors)
    composite_display = round(composite_exact, 6)
    signal: Literal["BUY", "STAY_OUT"] = (
        "BUY" if composite_exact >= buy_threshold else "STAY_OUT"
    )
    reason = (
        f"Composite score {composite_exact:+.4f} >= buy threshold {buy_threshold:+.2f}; signal BUY."
        if signal == "BUY"
        else f"Composite score {composite_exact:+.4f} < buy threshold {buy_threshold:+.2f}; stay out."
    )

    return DailyScoreExplanation(
        symbol=symbol.upper(),
        benchmark_symbol=benchmark_symbol.upper(),
        as_of_date=cutoff,
        eligible=True,
        composite_score=composite_display,
        buy_threshold=buy_threshold,
        signal=signal,
        reason=reason,
        factors=factors,
    )
