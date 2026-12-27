"""Causal historical session scanner over a fixed NSE universe (STR-005)."""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from stratium import SCHEMA_VERSION
from stratium.data.cache import MarketBar
from stratium.factors.s3_controls import compute_s3_daily_score
from stratium.portfolio.universe import (
    DEFAULT_FIXED_UNIVERSE_ID,
    SURVIVORSHIP_WARNING,
)

SIGNAL_PRIORITY: dict[str, int] = {
    "BUY": 0,
    "STAY_OUT": 1,
    "HOLD": 1,
    "SELL": 2,
    "UNAVAILABLE": 3,
}


class ScanCandidate(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    rank: int = Field(ge=1)
    symbol: str
    decision_id: str
    as_of_date: date
    eligible: bool
    signal: Literal["BUY", "STAY_OUT", "UNAVAILABLE"]
    composite_score: float | None = None
    positive_votes: int = Field(ge=0, le=5)
    total_votes: int = Field(ge=0, le=5)
    close_inr: float | None = None
    existing_qty: int = Field(default=0, ge=0)
    skipped_reason: str | None = None
    reason: str


class SessionScanResult(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: str = SCHEMA_VERSION
    universe_id: str = DEFAULT_FIXED_UNIVERSE_ID
    as_of_date: date
    survivorship_warning: str = SURVIVORSHIP_WARNING
    total_symbols: int = Field(ge=0)
    eligible_count: int = Field(ge=0)
    buy_candidate_count: int = Field(ge=0)
    skipped_count: int = Field(ge=0)
    missing_symbols: tuple[str, ...] = ()
    candidates: tuple[ScanCandidate, ...]


def scan_session(
    as_of_date: date | str,
    universe_bars: dict[str, list[MarketBar]],
    benchmark_bars: list[MarketBar],
    *,
    universe_id: str = DEFAULT_FIXED_UNIVERSE_ID,
    existing_positions: dict[str, int] | None = None,
    missing_symbols: tuple[str, ...] = (),
) -> SessionScanResult:
    """Evaluate and deterministically rank every symbol strictly using data <= as_of_date."""
    target = as_of_date if isinstance(as_of_date, date) else date.fromisoformat(as_of_date)
    positions = existing_positions or {}

    # Hard causality filter: strip any future bars before scoring.
    causal_bench = [b for b in benchmark_bars if b.session_date <= target]
    raw_rows: list[dict[str, object]] = []

    for sym in sorted(universe_bars):
        bars = [b for b in universe_bars[sym] if b.session_date <= target]
        qty = max(0, int(positions.get(sym, 0)))
        if not bars:
            raw_rows.append(
                {
                    "symbol": sym,
                    "eligible": False,
                    "signal": "UNAVAILABLE",
                    "composite_score": None,
                    "positive_votes": 0,
                    "total_votes": 0,
                    "close_inr": None,
                    "existing_qty": qty,
                    "skipped_reason": "MISSING_HISTORY",
                    "reason": f"No bars available for {sym} on or before {target.isoformat()}.",
                }
            )
            continue

        last_bar = max(bars, key=lambda b: b.session_date)
        score = compute_s3_daily_score(sym, bars, causal_bench, target)
        pos_votes = sum(1 for f in score.factors if f.score is not None and f.score > 0.0)
        tot_votes = sum(1 for f in score.factors if f.score is not None)
        skipped: str | None = None
        if not score.eligible:
            skipped = "INSUFFICIENT_WARMUP"
        elif qty > 0:
            skipped = "EXISTING_POSITION"

        raw_rows.append(
            {
                "symbol": sym,
                "eligible": score.eligible,
                "signal": score.signal,
                "composite_score": score.composite_score,
                "positive_votes": pos_votes,
                "total_votes": tot_votes,
                "close_inr": round(last_bar.close, 4),
                "existing_qty": qty,
                "skipped_reason": skipped,
                "reason": score.reason,
            }
        )

    # Deterministic total order: eligible first, BUY first, highest composite, alphabetical symbol tie-break.
    raw_rows.sort(
        key=lambda r: (
            0 if r["eligible"] else 1,
            SIGNAL_PRIORITY.get(str(r["signal"]), 9),
            -(float(r["composite_score"]) if r["composite_score"] is not None else -1e9),
            str(r["symbol"]),
        )
    )

    candidates = tuple(
        ScanCandidate(
            rank=idx + 1,
            symbol=str(r["symbol"]),
            decision_id=f"scan-{target.isoformat()}-{r['symbol']}",
            as_of_date=target,
            eligible=bool(r["eligible"]),
            signal=r["signal"],  # type: ignore[arg-type]
            composite_score=r["composite_score"],  # type: ignore[arg-type]
            positive_votes=int(r["positive_votes"]),  # type: ignore[arg-type]
            total_votes=int(r["total_votes"]),  # type: ignore[arg-type]
            close_inr=r["close_inr"],  # type: ignore[arg-type]
            existing_qty=int(r["existing_qty"]),  # type: ignore[arg-type]
            skipped_reason=r["skipped_reason"],  # type: ignore[arg-type]
            reason=str(r["reason"]),
        )
        for idx, r in enumerate(raw_rows)
    )

    eligible_count = sum(1 for c in candidates if c.eligible)
    buy_count = sum(1 for c in candidates if c.signal == "BUY")
    skipped_count = sum(1 for c in candidates if not c.eligible)

    return SessionScanResult(
        universe_id=universe_id,
        as_of_date=target,
        total_symbols=len(candidates),
        eligible_count=eligible_count,
        buy_candidate_count=buy_count,
        skipped_count=skipped_count,
        missing_symbols=missing_symbols,
        candidates=candidates,
    )
