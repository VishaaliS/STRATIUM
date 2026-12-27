"""Dated historical membership intervals, removals, and sensitivity comparison (STR-010).

Guarantees:
- Enforces `enforce_permitted_date_range` BEFORE opening any raw bar file.
- Resolves renamed symbols to stable identifiers so history is never silently split.
- Tracks announcement date, effective date, removals, suspensions, and missing exit prices.
- Compares FIXED vs HISTORICAL membership over the exact common verified DEVELOPMENT window
  without claiming an exact survivorship-bias estimate.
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
from stratium.core.errors import InvalidConfigError
from stratium.data.cache import DEFAULT_RAW_DIR, MarketBar, _parse_yahoo_chart_json
from stratium.data.exposure import DEVELOPMENT_END, WARMUP_START, enforce_permitted_date_range
from stratium.portfolio.replay import PortfolioReplayResult, replay_fixed_universe
from stratium.portfolio.universe import BENCHMARK_FILE
from stratium.simulation.risk import RiskConfig

DEFAULT_STRESS_CACHE_DIR = Path("trajectory/stress/cache")
DEFAULT_MEMBERSHIP_DIR = Path("data/membership")
DEFAULT_COMPARE_START = date(2019, 3, 29)
DEFAULT_COMPARE_END = date(2022, 12, 30)

BIAS_DISCLAIMER = (
    "Sensitivity comparison over the verified common interval only. Does NOT claim an exact "
    "survivorship-bias estimate due to vendor adjustments, proxy calendars, and excluded demergers."
)


class SymbolAlias(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    stable_id: str
    legacy_symbol: str
    current_symbol: str
    effective_date: date
    note: str


class MembershipEvent(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    event_id: str
    announcement_date: date
    effective_date: date
    removed_symbols: tuple[str, ...]
    added_symbols: tuple[str, ...]
    notice_ref: str
    verified: bool = True
    notes: str = ""


class MembershipInterval(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    stable_id: str
    symbol: str
    aliases: tuple[str, ...] = ()
    start_date: date
    end_date: date | None = None
    announcement_date: date | None = None
    removal_reason: str | None = None
    verified: bool = True
    unsupported_note: str | None = None


class MembershipRebalanceTrace(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    effective_date: date
    announcement_date: date
    notice_ref: str
    removed_symbols: tuple[str, ...]
    added_symbols: tuple[str, ...]
    active_count_after: int = Field(ge=0)
    note: str


class MembershipRemovalOutcome(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    symbol: str
    stable_id: str
    effective_date: date
    exit_status: Literal[
        "EXIT_AT_OPEN",
        "SUSPENDED_LAST_CLOSE_ESTIMATE",
        "MISSING_EXIT_PRICE_UNSUPPORTED",
    ]
    exit_price_inr: float | None = None
    note: str


class UniverseModeSummary(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    mode: Literal["FIXED", "HISTORICAL"]
    universe_id: str
    symbols_count: int = Field(ge=0)
    coverage_pct: float = Field(ge=0.0, le=100.0)
    total_return: float | None = None
    max_drawdown: float | None = None
    avg_exposure: float | None = None
    turnover: float | None = None
    total_costs_inr: float = 0.0
    total_fills: int = Field(ge=0)
    realized_sales: int = Field(ge=0)
    cash_reconciled: bool
    removals_processed: int = Field(ge=0)
    unsupported_intervals: int = Field(ge=0)


class MembershipSensitivityReport(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: str = SCHEMA_VERSION
    report_id: str
    created_at_utc: str
    partition: PartitionType = PartitionType.DEVELOPMENT
    start_date: date
    end_date: date
    aligned_sessions: int = Field(ge=0)
    checksum: str
    bias_disclaimer: str = BIAS_DISCLAIMER
    incomplete_evidence: bool = False
    unsupported_notes: tuple[str, ...] = ()
    fixed_summary: UniverseModeSummary
    historical_summary: UniverseModeSummary
    return_delta_hist_minus_fixed: float | None = None
    drawdown_delta_hist_minus_fixed: float | None = None
    exposure_delta_hist_minus_fixed: float | None = None
    turnover_delta_hist_minus_fixed: float | None = None
    coverage_delta_hist_minus_fixed: float
    aliases: tuple[SymbolAlias, ...] = ()
    rebalance_traces: tuple[MembershipRebalanceTrace, ...] = ()
    removal_outcomes: tuple[MembershipRemovalOutcome, ...] = ()
    sample_intervals: tuple[MembershipInterval, ...] = ()


def get_symbol_aliases() -> tuple[SymbolAlias, ...]:
    """Return known NIFTY symbol renames mapped to stable identifiers."""
    return (
        SymbolAlias(
            stable_id="SID-TATAMOTORS",
            legacy_symbol="TATAMOTORS",
            current_symbol="TMPV",
            effective_date=date(2025, 10, 16),
            note="NSE circular CML70875 symbol rename from TATAMOTORS to TMPV (post-dev).",
        ),
        SymbolAlias(
            stable_id="SID-INFRATEL",
            legacy_symbol="INFRATEL",
            current_symbol="INDUSTOWER",
            effective_date=date(2020, 12, 10),
            note="Bharti Infratel merger & rename to Indus Towers after Sep 2020 removal.",
        ),
        SymbolAlias(
            stable_id="SID-IBULHSGFIN",
            legacy_symbol="IBULHSGFIN",
            current_symbol="SAMMAANCAP",
            effective_date=date(2024, 7, 23),
            note="Indiabulls Housing Finance renamed to Sammaan Capital (post-dev).",
        ),
    )


def resolve_stable_id(symbol: str) -> str:
    """Resolve a current or legacy NSE symbol to its stable identifier."""
    upper = symbol.strip().upper()
    for alias in get_symbol_aliases():
        if upper in (alias.legacy_symbol, alias.current_symbol):
            return alias.stable_id
    return f"SID-{upper}"


def get_verified_dev_events() -> tuple[MembershipEvent, ...]:
    """Verified NIFTY 50 rebalance events within the DEVELOPMENT window (<= 2022-12-31).

    Source: trajectory/stress/events.csv (NSE Indices press releases).
    Post-2022 events (HDFC/LTIM, UPL/SHRIRAMFIN, DIVISLAB/LTIM -> BEL/TRENT) are excluded
    from DEVELOPMENT replay to preserve the held-out VALIDATION boundary.
    """
    return (
        MembershipEvent(
            event_id="nifty50-2019-03-29",
            announcement_date=date(2019, 2, 25),
            effective_date=date(2019, 3, 29),
            removed_symbols=("HINDPETRO",),
            added_symbols=("BRITANNIA",),
            notice_ref="ind_prs25022019",
            notes="2019-03-29 absent in some vendor calendars; next available open is 2019-04-01.",
        ),
        MembershipEvent(
            event_id="nifty50-2019-09-27",
            announcement_date=date(2019, 8, 28),
            effective_date=date(2019, 9, 27),
            removed_symbols=("IBULHSGFIN",),
            added_symbols=("NESTLEIND",),
            notice_ref="ind_prs28082019",
        ),
        MembershipEvent(
            event_id="nifty50-2020-03-19",
            announcement_date=date(2020, 3, 16),
            effective_date=date(2020, 3, 19),
            removed_symbols=("YESBANK",),
            added_symbols=("SHREECEM",),
            notice_ref="ind_prs16032020",
            notes="Ad-hoc reconstruction removal.",
        ),
        MembershipEvent(
            event_id="nifty50-2020-07-31",
            announcement_date=date(2020, 7, 2),
            effective_date=date(2020, 7, 31),
            removed_symbols=("VEDL",),
            added_symbols=("HDFCLIFE",),
            notice_ref="ind_prs02072020_1",
        ),
        MembershipEvent(
            event_id="nifty50-2020-09-25",
            announcement_date=date(2020, 8, 20),
            effective_date=date(2020, 9, 25),
            removed_symbols=("INFRATEL", "ZEEL"),
            added_symbols=("DIVISLAB", "SBILIFE"),
            notice_ref="ind_prs20082020",
        ),
        MembershipEvent(
            event_id="nifty50-2021-03-31",
            announcement_date=date(2021, 2, 23),
            effective_date=date(2021, 3, 31),
            removed_symbols=("GAIL",),
            added_symbols=("TATACONSUM",),
            notice_ref="ind_prs23022021",
        ),
        MembershipEvent(
            event_id="nifty50-2022-03-31",
            announcement_date=date(2022, 2, 24),
            effective_date=date(2022, 3, 31),
            removed_symbols=("IOC",),
            added_symbols=("APOLLOHOSP",),
            notice_ref="ind_prs24022022_1",
        ),
        MembershipEvent(
            event_id="nifty50-2022-09-30",
            announcement_date=date(2022, 9, 1),
            effective_date=date(2022, 9, 30),
            removed_symbols=("SHREECEM",),
            added_symbols=("ADANIENT",),
            notice_ref="ind_prs01092022",
        ),
    )


def build_membership_intervals(
    symbols: list[str] | tuple[str, ...],
    events: tuple[MembershipEvent, ...] | None = None,
    *,
    base_start: date = date(2019, 1, 1),
    unsupported_symbols: tuple[str, ...] = (),
) -> tuple[MembershipInterval, ...]:
    """Construct effective membership intervals for the requested symbols."""
    ev_list = sorted(events if events is not None else get_verified_dev_events(), key=lambda e: e.effective_date)
    alias_map: dict[str, tuple[str, ...]] = {}
    for a in get_symbol_aliases():
        alias_map[a.legacy_symbol] = (a.current_symbol,)
        alias_map[a.current_symbol] = (a.legacy_symbol,)

    added_on: dict[str, tuple[date, date]] = {}
    removed_on: dict[str, tuple[date, date, str]] = {}
    for ev in ev_list:
        for sym in ev.added_symbols:
            added_on.setdefault(sym, (ev.effective_date, ev.announcement_date))
        for sym in ev.removed_symbols:
            removed_on.setdefault(sym, (ev.effective_date, ev.announcement_date, f"Removed per {ev.notice_ref}"))

    intervals: list[MembershipInterval] = []
    for raw_sym in sorted({s.upper() for s in symbols}):
        if raw_sym in unsupported_symbols:
            intervals.append(
                MembershipInterval(
                    stable_id=resolve_stable_id(raw_sym),
                    symbol=raw_sym,
                    aliases=alias_map.get(raw_sym, ()),
                    start_date=base_start,
                    end_date=None,
                    verified=False,
                    unsupported_note="Missing historical membership interval or bar history.",
                )
            )
            continue
        start_d, ann_d = added_on.get(raw_sym, (base_start, None))
        rem = removed_on.get(raw_sym)
        end_d = rem[0] if rem else None
        reason = rem[2] if rem else None
        intervals.append(
            MembershipInterval(
                stable_id=resolve_stable_id(raw_sym),
                symbol=raw_sym,
                aliases=alias_map.get(raw_sym, ()),
                start_date=start_d,
                end_date=end_d,
                announcement_date=ann_d or (rem[1] if rem else None),
                removal_reason=reason,
                verified=True,
            )
        )
    return tuple(intervals)


def is_member_on_date(
    symbol: str,
    as_of_date: date,
    intervals: tuple[MembershipInterval, ...],
) -> bool:
    """Return True if the resolved stable identifier is an active verified member on `as_of_date`."""
    sid = resolve_stable_id(symbol)
    for iv in intervals:
        if iv.stable_id == sid:
            if not iv.verified:
                return False
            if as_of_date < iv.start_date:
                return False
            if iv.end_date is not None and as_of_date > iv.end_date:
                return False
            return True
    return False


def evaluate_removal_outcome(
    symbol: str,
    effective_date: date,
    bars: list[MarketBar],
) -> MembershipRemovalOutcome:
    """Determine exit price handling on a removal date, including suspensions/missing prices."""
    sid = resolve_stable_id(symbol)
    ordered = sorted(bars, key=lambda b: b.session_date)
    if not ordered:
        return MembershipRemovalOutcome(
            symbol=symbol.upper(),
            stable_id=sid,
            effective_date=effective_date,
            exit_status="MISSING_EXIT_PRICE_UNSUPPORTED",
            exit_price_inr=None,
            note="No cached bars available to price removal exit; claim disabled.",
        )
    on_or_after = [b for b in ordered if b.session_date >= effective_date]
    if on_or_after:
        bar = on_or_after[0]
        return MembershipRemovalOutcome(
            symbol=symbol.upper(),
            stable_id=sid,
            effective_date=effective_date,
            exit_status="EXIT_AT_OPEN",
            exit_price_inr=round(bar.open, 2),
            note=f"Exited at first available open ({bar.session_date.isoformat()}).",
        )
    last_bar = ordered[-1]
    return MembershipRemovalOutcome(
        symbol=symbol.upper(),
        stable_id=sid,
        effective_date=effective_date,
        exit_status="SUSPENDED_LAST_CLOSE_ESTIMATE",
        exit_price_inr=round(last_bar.close, 2),
        note=(
            f"No trading bar on/after {effective_date.isoformat()} (suspended/delisted); "
            f"flagged using last close on {last_bar.session_date.isoformat()}."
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


def persist_membership_intervals(
    intervals: tuple[MembershipInterval, ...],
    base_dir: Path | str = DEFAULT_MEMBERSHIP_DIR,
) -> Path:
    target = Path(base_dir) / "intervals.json"
    _atomic_write_json(
        target,
        {
            "schema_version": SCHEMA_VERSION,
            "intervals": [iv.model_dump(mode="json") for iv in intervals],
            "aliases": [a.model_dump(mode="json") for a in get_symbol_aliases()],
        },
    )
    return target


def load_membership_bars(
    symbols: list[str] | tuple[str, ...],
    start: date | str = WARMUP_START,
    end: date | str = DEVELOPMENT_END,
    *,
    raw_dir: Path | str = DEFAULT_RAW_DIR,
    stress_dir: Path | str = DEFAULT_STRESS_CACHE_DIR,
) -> tuple[dict[str, list[MarketBar]], list[MarketBar], tuple[str, ...]]:
    """Load permitted bars from primary and historical stress caches.

    Enforces `enforce_permitted_date_range` strictly BEFORE opening any file.
    """
    s_date, e_date = enforce_permitted_date_range(start, end, allow_warmup=True)
    r_root = Path(raw_dir)
    s_root = Path(stress_dir)

    bench_path = r_root / BENCHMARK_FILE
    bench_bars: list[MarketBar] = []
    if bench_path.is_file():
        _, parsed = _parse_yahoo_chart_json(bench_path, "NIFTY50", max_date=e_date)
        bench_bars = [b for b in parsed if s_date <= b.session_date <= e_date]

    bars_by_sym: dict[str, list[MarketBar]] = {}
    missing: list[str] = []
    for raw_sym in sorted({s.upper() for s in symbols}):
        p_primary = r_root / f"{raw_sym}.json"
        p_stress = s_root / f"{raw_sym}.json"
        chosen = p_primary if p_primary.is_file() else (p_stress if p_stress.is_file() else None)
        if chosen is None:
            missing.append(raw_sym)
            bars_by_sym[raw_sym] = []
            continue
        _, parsed = _parse_yahoo_chart_json(chosen, raw_sym, max_date=e_date)
        bars_by_sym[raw_sym] = [b for b in parsed if s_date <= b.session_date <= e_date]

    return bars_by_sym, bench_bars, tuple(missing)


def _compute_avg_exposure(replay: PortfolioReplayResult) -> float:
    if not replay.equity_curve:
        return 0.0
    ratios = [
        (pt.holdings_inr / pt.equity_inr) if pt.equity_inr > 0 else 0.0
        for pt in replay.equity_curve
    ]
    return round(sum(ratios) / len(ratios), 6)


def _compute_turnover(replay: PortfolioReplayResult) -> float:
    if replay.starting_cash_inr <= 0 or not replay.fills:
        return 0.0
    traded = sum(f.quantity * f.price_inr for f in replay.fills)
    return round(traded / (2.0 * replay.starting_cash_inr), 6)


def _coverage_pct(bars_by_sym: dict[str, list[MarketBar]], start_date: date, end_date: date) -> float:
    if not bars_by_sym:
        return 0.0
    present = sum(
        1
        for bars in bars_by_sym.values()
        if any(start_date <= b.session_date <= end_date for b in bars)
    )
    return round((present / len(bars_by_sym)) * 100.0, 2)


def compare_membership_sensitivity(
    *,
    start_date: date | str = DEFAULT_COMPARE_START,
    end_date: date | str = DEFAULT_COMPARE_END,
    raw_dir: Path | str = DEFAULT_RAW_DIR,
    stress_dir: Path | str = DEFAULT_STRESS_CACHE_DIR,
    starting_cash_inr: float = 100_000.0,
) -> MembershipSensitivityReport:
    """Compare FIXED vs HISTORICAL rebalance baskets over the common verified DEV window."""
    s_date, e_date = enforce_permitted_date_range(start_date, end_date, allow_warmup=False)
    if s_date > e_date:
        raise InvalidConfigError("start_date must be <= end_date.")

    # Focused, bounded basket capturing the actual DEV rebalance swaps:
    # Removed historical members vs their fixed-list replacements.
    fixed_syms = ("BRITANNIA", "NESTLEIND", "HDFCLIFE", "SBILIFE", "TATACONSUM", "APOLLOHOSP", "ADANIENT")
    hist_syms = ("HINDPETRO", "IBULHSGFIN", "YESBANK", "VEDL", "INFRATEL", "ZEEL", "GAIL", "IOC", "SHREECEM")
    all_syms = sorted(set(fixed_syms) | set(hist_syms))

    all_bars, bench_bars, missing_syms = load_membership_bars(
        all_syms,
        WARMUP_START,
        e_date,
        raw_dir=raw_dir,
        stress_dir=stress_dir,
    )
    events = tuple(ev for ev in get_verified_dev_events() if s_date <= ev.effective_date <= e_date)
    intervals = build_membership_intervals(all_syms, events, unsupported_symbols=missing_syms)

    removal_outcomes: list[MembershipRemovalOutcome] = []
    rebalance_traces: list[MembershipRebalanceTrace] = []
    for ev in events:
        for rem in ev.removed_symbols:
            removal_outcomes.append(
                evaluate_removal_outcome(rem, ev.effective_date, all_bars.get(rem, []))
            )
        active_after = sum(1 for iv in intervals if is_member_on_date(iv.symbol, ev.effective_date, intervals))
        rebalance_traces.append(
            MembershipRebalanceTrace(
                effective_date=ev.effective_date,
                announcement_date=ev.announcement_date,
                notice_ref=ev.notice_ref,
                removed_symbols=ev.removed_symbols,
                added_symbols=ev.added_symbols,
                active_count_after=active_after,
                note=ev.notes or f"Processed {len(ev.removed_symbols)} removal(s), {len(ev.added_symbols)} addition(s).",
            )
        )

    fixed_bars = {s: all_bars[s] for s in fixed_syms if all_bars.get(s)}
    hist_bars = {s: all_bars[s] for s in hist_syms if all_bars.get(s)}
    unsupported_notes: list[str] = []
    if missing_syms:
        unsupported_notes.append(f"Missing cached bar files for: {', '.join(missing_syms)}.")
    for ro in removal_outcomes:
        if ro.exit_status != "EXIT_AT_OPEN":
            unsupported_notes.append(f"{ro.symbol}: {ro.note}")

    cfg = RiskConfig(starting_equity_inr=starting_cash_inr, max_stock_weight=0.25, fee_rate=0.001)
    fixed_replay = replay_fixed_universe(
        fixed_bars,
        bench_bars,
        start_date=s_date,
        end_date=e_date,
        config=cfg,
        universe_id="NIFTY50-FIXED-SWAPS",
    )
    hist_replay = replay_fixed_universe(
        hist_bars,
        bench_bars,
        start_date=s_date,
        end_date=e_date,
        config=cfg,
        universe_id="NIFTY50-HISTORICAL-REMOVED",
    )

    fixed_ret = round((fixed_replay.ending_cash_inr - starting_cash_inr) / starting_cash_inr, 6)
    hist_ret = round((hist_replay.ending_cash_inr - starting_cash_inr) / starting_cash_inr, 6)
    fixed_cov = _coverage_pct({s: all_bars.get(s, []) for s in fixed_syms}, s_date, e_date)
    hist_cov = _coverage_pct({s: all_bars.get(s, []) for s in hist_syms}, s_date, e_date)
    fixed_exp = _compute_avg_exposure(fixed_replay)
    hist_exp = _compute_avg_exposure(hist_replay)
    fixed_to = _compute_turnover(fixed_replay)
    hist_to = _compute_turnover(hist_replay)

    fixed_summary = UniverseModeSummary(
        mode="FIXED",
        universe_id="NIFTY50-FIXED-SWAPS",
        symbols_count=len(fixed_syms),
        coverage_pct=fixed_cov,
        total_return=fixed_ret,
        max_drawdown=fixed_replay.max_drawdown,
        avg_exposure=fixed_exp,
        turnover=fixed_to,
        total_costs_inr=fixed_replay.total_costs_inr,
        total_fills=len(fixed_replay.fills),
        realized_sales=sum(1 for f in fixed_replay.fills if f.side == "SELL"),
        cash_reconciled=fixed_replay.cash_reconciled,
        removals_processed=0,
        unsupported_intervals=sum(1 for s in fixed_syms if s in missing_syms),
    )
    hist_summary = UniverseModeSummary(
        mode="HISTORICAL",
        universe_id="NIFTY50-HISTORICAL-REMOVED",
        symbols_count=len(hist_syms),
        coverage_pct=hist_cov,
        total_return=hist_ret,
        max_drawdown=hist_replay.max_drawdown,
        avg_exposure=hist_exp,
        turnover=hist_to,
        total_costs_inr=hist_replay.total_costs_inr,
        total_fills=len(hist_replay.fills),
        realized_sales=sum(1 for f in hist_replay.fills if f.side == "SELL"),
        cash_reconciled=hist_replay.cash_reconciled,
        removals_processed=len(removal_outcomes),
        unsupported_intervals=sum(1 for s in hist_syms if s in missing_syms),
    )

    incomplete = bool(missing_syms) or any(
        ro.exit_status == "MISSING_EXIT_PRICE_UNSUPPORTED" for ro in removal_outcomes
    )
    checksum = _canonical_checksum(
        {
            "start": s_date.isoformat(),
            "end": e_date.isoformat(),
            "fixed_ret": fixed_ret,
            "hist_ret": hist_ret,
            "removals": len(removal_outcomes),
        }
    )
    return MembershipSensitivityReport(
        report_id=f"mem-{s_date.isoformat()}-{e_date.isoformat()}-{checksum[:8]}",
        created_at_utc=datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        partition=PartitionType.DEVELOPMENT,
        start_date=s_date,
        end_date=e_date,
        aligned_sessions=len(fixed_replay.equity_curve),
        checksum=checksum,
        incomplete_evidence=incomplete,
        unsupported_notes=tuple(unsupported_notes),
        fixed_summary=fixed_summary,
        historical_summary=hist_summary,
        return_delta_hist_minus_fixed=round(hist_ret - fixed_ret, 6),
        drawdown_delta_hist_minus_fixed=round(hist_replay.max_drawdown - fixed_replay.max_drawdown, 6),
        exposure_delta_hist_minus_fixed=round(hist_exp - fixed_exp, 6),
        turnover_delta_hist_minus_fixed=round(hist_to - fixed_to, 6),
        coverage_delta_hist_minus_fixed=round(hist_cov - fixed_cov, 2),
        aliases=get_symbol_aliases(),
        rebalance_traces=tuple(rebalance_traces),
        removal_outcomes=tuple(removal_outcomes),
        sample_intervals=intervals[:12],
    )


def build_membership_success_fixture() -> MembershipSensitivityReport:
    """Deterministic STR-010 success fixture with verified rebalance, rename, and removal."""
    events = get_verified_dev_events()[:3]
    intervals = build_membership_intervals(("BRITANNIA", "HINDPETRO", "INFRATEL", "TATAMOTORS", "YESBANK"), events)
    fixed_s = UniverseModeSummary(
        mode="FIXED",
        universe_id="SYNTHETIC-FIXED-5",
        symbols_count=5,
        coverage_pct=100.0,
        total_return=0.142,
        max_drawdown=0.068,
        avg_exposure=0.285,
        turnover=4.20,
        total_costs_inr=840.0,
        total_fills=42,
        realized_sales=21,
        cash_reconciled=True,
        removals_processed=0,
        unsupported_intervals=0,
    )
    hist_s = UniverseModeSummary(
        mode="HISTORICAL",
        universe_id="SYNTHETIC-HISTORICAL-5",
        symbols_count=5,
        coverage_pct=100.0,
        total_return=0.091,
        max_drawdown=0.094,
        avg_exposure=0.262,
        turnover=4.85,
        total_costs_inr=970.0,
        total_fills=48,
        realized_sales=24,
        cash_reconciled=True,
        removals_processed=2,
        unsupported_intervals=0,
    )
    return MembershipSensitivityReport(
        report_id="fx-str-010-membership-ok",
        created_at_utc="2026-12-28T00:00:00+00:00",
        partition=PartitionType.SYNTHETIC,
        start_date=date(2019, 3, 29),
        end_date=date(2022, 12, 30),
        aligned_sessions=930,
        checksum="1" * 64,
        incomplete_evidence=False,
        fixed_summary=fixed_s,
        historical_summary=hist_s,
        return_delta_hist_minus_fixed=-0.051,
        drawdown_delta_hist_minus_fixed=0.026,
        exposure_delta_hist_minus_fixed=-0.023,
        turnover_delta_hist_minus_fixed=0.65,
        coverage_delta_hist_minus_fixed=0.0,
        aliases=get_symbol_aliases(),
        rebalance_traces=(
            MembershipRebalanceTrace(
                effective_date=date(2019, 3, 29),
                announcement_date=date(2019, 2, 25),
                notice_ref="ind_prs25022019",
                removed_symbols=("HINDPETRO",),
                added_symbols=("BRITANNIA",),
                active_count_after=5,
                note="Processed 1 removal, 1 addition.",
            ),
            MembershipRebalanceTrace(
                effective_date=date(2020, 3, 19),
                announcement_date=date(2020, 3, 16),
                notice_ref="ind_prs16032020",
                removed_symbols=("YESBANK",),
                added_symbols=("SHREECEM",),
                active_count_after=5,
                note="Ad-hoc reconstruction removal.",
            ),
        ),
        removal_outcomes=(
            MembershipRemovalOutcome(
                symbol="HINDPETRO",
                stable_id="SID-HINDPETRO",
                effective_date=date(2019, 3, 29),
                exit_status="EXIT_AT_OPEN",
                exit_price_inr=236.4,
                note="Exited at first available open (2019-04-01).",
            ),
            MembershipRemovalOutcome(
                symbol="YESBANK",
                stable_id="SID-YESBANK",
                effective_date=date(2020, 3, 19),
                exit_status="EXIT_AT_OPEN",
                exit_price_inr=53.95,
                note="Exited at removal open.",
            ),
        ),
        sample_intervals=intervals,
    )


def build_membership_failure_fixture() -> MembershipSensitivityReport:
    """Deterministic STR-010 failure fixture: suspended exit, missing exit price, missing interval."""
    fixed_s = UniverseModeSummary(
        mode="FIXED",
        universe_id="SYNTHETIC-FIXED-5",
        symbols_count=5,
        coverage_pct=100.0,
        total_return=0.142,
        max_drawdown=0.068,
        avg_exposure=0.285,
        turnover=4.20,
        total_costs_inr=840.0,
        total_fills=42,
        realized_sales=21,
        cash_reconciled=True,
        removals_processed=0,
        unsupported_intervals=0,
    )
    hist_s = UniverseModeSummary(
        mode="HISTORICAL",
        universe_id="SYNTHETIC-HISTORICAL-INCOMPLETE",
        symbols_count=5,
        coverage_pct=60.0,
        total_return=None,
        max_drawdown=None,
        avg_exposure=None,
        turnover=None,
        total_costs_inr=0.0,
        total_fills=0,
        realized_sales=0,
        cash_reconciled=False,
        removals_processed=2,
        unsupported_intervals=2,
    )
    return MembershipSensitivityReport(
        report_id="fx-str-010-membership-incomplete",
        created_at_utc="2026-12-28T00:00:00+00:00",
        partition=PartitionType.SYNTHETIC,
        start_date=date(2019, 3, 29),
        end_date=date(2022, 12, 30),
        aligned_sessions=0,
        checksum="0" * 64,
        incomplete_evidence=True,
        unsupported_notes=(
            "SUSPENDEDCO: Suspended before removal date; no exit price available.",
            "MISSINGCO: Missing historical membership interval; comparison claim disabled.",
        ),
        fixed_summary=fixed_s,
        historical_summary=hist_s,
        return_delta_hist_minus_fixed=None,
        drawdown_delta_hist_minus_fixed=None,
        exposure_delta_hist_minus_fixed=None,
        turnover_delta_hist_minus_fixed=None,
        coverage_delta_hist_minus_fixed=-40.0,
        aliases=get_symbol_aliases(),
        removal_outcomes=(
            MembershipRemovalOutcome(
                symbol="SUSPENDEDCO",
                stable_id="SID-SUSPENDEDCO",
                effective_date=date(2020, 3, 19),
                exit_status="MISSING_EXIT_PRICE_UNSUPPORTED",
                exit_price_inr=None,
                note="Suspended with no exit bar; unsupported claim disabled.",
            ),
            MembershipRemovalOutcome(
                symbol="HALTEDCO",
                stable_id="SID-HALTEDCO",
                effective_date=date(2021, 3, 31),
                exit_status="SUSPENDED_LAST_CLOSE_ESTIMATE",
                exit_price_inr=118.2,
                note="No trading bar on/after 2021-03-31; flagged using last close.",
            ),
        ),
        sample_intervals=build_membership_intervals(("MISSINGCO", "SUSPENDEDCO"), (), unsupported_symbols=("MISSINGCO",)),
    )
