"""Offline NSE cache, Yahoo JSON snapshot builder, and bar quality validator.

Snapshots only permitted warm-up + development dates (2016-01-01 to 2022-12-31)
from local cached Yahoo Finance chart files. Never copies or exposes 2023-2026
rows into the development cache.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import tempfile
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from stratium import SCHEMA_VERSION
from stratium.core.errors import InvalidConfigError, RunNotFoundError
from stratium.data.exposure import (
    DEVELOPMENT_END,
    WARMUP_START,
    enforce_permitted_date_range,
)

DEFAULT_RAW_DIR = Path("trajectory/cache")
DEFAULT_CACHE_DIR = Path("data/cache/nse_dev")

REDISTRIBUTION_TERMS = (
    "Yahoo Finance chart JSON (local research cache). Public availability does not "
    "grant redistribution rights; expose authorized aggregates/coverage only, never "
    "raw vendor files on a public host."
)

ALLOWED_SYMBOLS: dict[str, tuple[str, str]] = {
    "INFY": ("INFY.json", "INFY.NS"),
    "NIFTY50": ("INDEX.json", "^NSEI"),
}


class MarketBar(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    symbol: str = Field(min_length=1)
    session_date: date
    open: float = Field(gt=0.0)
    high: float = Field(gt=0.0)
    low: float = Field(gt=0.0)
    close: float = Field(gt=0.0)
    volume: float = Field(ge=0.0)

    @field_validator("open", "high", "low", "close", "volume")
    @classmethod
    def _finite(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("bar numeric value must be finite")
        return value


class DataQualityIssue(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    issue_type: Literal["DUPLICATE_DATE", "NON_INCREASING_DATE", "IMPOSSIBLE_BAR", "MISSING_SESSION"]
    session_date: date
    detail: str


class CoverageReport(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: str = SCHEMA_VERSION
    symbol: str
    vendor_symbol: str
    benchmark_symbol: str | None = None
    currency: str = "INR"
    source: str
    redistribution_terms: str
    checksum: str = Field(pattern=r"^[a-f0-9]{64}$")
    first_date: date
    last_date: date
    warmup_bars: int = Field(ge=0)
    development_bars: int = Field(ge=0)
    total_bars: int = Field(ge=0)
    duplicate_count: int = Field(ge=0)
    impossible_count: int = Field(ge=0)
    missing_vs_benchmark_count: int = Field(ge=0)
    issues: tuple[DataQualityIssue, ...] = ()
    offline_reusable: bool = True


class CachedSeries(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: str = SCHEMA_VERSION
    coverage: CoverageReport
    bars: tuple[MarketBar, ...]


def _sha256_json(payload: Any) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _atomic_write_json(target: Path, data: dict[str, Any]) -> None:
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


def validate_bars(
    bars: list[dict[str, Any]] | list[MarketBar],
    *,
    benchmark_dates: set[date] | None = None,
) -> list[DataQualityIssue]:
    """Check raw or typed bars for duplicate, non-increasing, impossible, and missing sessions."""
    issues: list[DataQualityIssue] = []
    seen_dates: set[date] = set()
    prev_date: date | None = None

    for raw in bars:
        if isinstance(raw, MarketBar):
            d = raw.session_date
            o, h, l, c, v = raw.open, raw.high, raw.low, raw.close, raw.volume
        else:
            d_val = raw["session_date"]
            d = d_val if isinstance(d_val, date) else date.fromisoformat(str(d_val))
            o = float(raw["open"])
            h = float(raw["high"])
            l = float(raw["low"])
            c = float(raw["close"])
            v = float(raw["volume"])

        if d in seen_dates:
            issues.append(
                DataQualityIssue(
                    issue_type="DUPLICATE_DATE",
                    session_date=d,
                    detail=f"Duplicate bar for session {d.isoformat()}.",
                )
            )
        else:
            seen_dates.add(d)

        if prev_date is not None and d < prev_date:
            issues.append(
                DataQualityIssue(
                    issue_type="NON_INCREASING_DATE",
                    session_date=d,
                    detail=f"Date {d.isoformat()} precedes previous session {prev_date.isoformat()}.",
                )
            )
        prev_date = d

        invalid_num = not all(math.isfinite(x) for x in (o, h, l, c, v))
        impossible_price = min(o, h, l, c) <= 0 or v < 0
        impossible_ohlc = l > min(o, c) or h < max(o, c) or h < l
        if invalid_num or impossible_price or impossible_ohlc:
            issues.append(
                DataQualityIssue(
                    issue_type="IMPOSSIBLE_BAR",
                    session_date=d,
                    detail=f"Invalid OHLCV values (O={o}, H={h}, L={l}, C={c}, V={v}).",
                )
            )

    if benchmark_dates is not None:
        for missing in sorted(benchmark_dates - seen_dates):
            issues.append(
                DataQualityIssue(
                    issue_type="MISSING_SESSION",
                    session_date=missing,
                    detail=f"Session {missing.isoformat()} present in benchmark but missing in stock.",
                )
            )

    return issues


def _parse_yahoo_chart_json(
    raw_path: Path,
    symbol: str,
    *,
    max_date: date = DEVELOPMENT_END,
) -> tuple[str, list[MarketBar]]:
    """Parse local Yahoo Finance chart JSON, strictly filtering to [WARMUP_START, max_date]."""
    payload = json.loads(raw_path.read_text(encoding="utf-8"))
    result = payload["chart"]["result"][0]
    meta = result.get("meta", {})
    vendor_symbol = str(meta.get("symbol", symbol))
    timestamps = result["timestamp"]
    quote = result["indicators"]["quote"][0]

    opens = quote["open"]
    highs = quote["high"]
    lows = quote["low"]
    closes = quote["close"]
    volumes = quote["volume"]

    bars: list[MarketBar] = []
    seen: set[date] = set()
    for ts, o, h, l, c, v in zip(timestamps, opens, highs, lows, closes, volumes):
        if None in (o, h, l, c, v):
            continue
        session_date = datetime.fromtimestamp(ts, timezone.utc).date()
        # Hard boundary: never ingest rows past permitted development cutoff.
        if session_date < WARMUP_START or session_date > max_date:
            continue
        if session_date in seen:
            continue
        seen.add(session_date)
        bars.append(
            MarketBar(
                symbol=symbol,
                session_date=session_date,
                open=round(float(o), 4),
                high=round(float(h), 4),
                low=round(float(l), 4),
                close=round(float(c), 4),
                volume=float(v),
            )
        )

    bars.sort(key=lambda b: b.session_date)
    return vendor_symbol, bars


def build_dev_snapshot_from_yahoo_cache(
    *,
    raw_dir: Path | str = DEFAULT_RAW_DIR,
    cache_dir: Path | str = DEFAULT_CACHE_DIR,
    symbol: str = "INFY",
) -> dict[str, CoverageReport]:
    """Snapshot permitted INFY and NIFTY50 bars offline into data/cache/nse_dev/."""
    normalized = symbol.upper()
    if normalized not in ALLOWED_SYMBOLS or normalized == "NIFTY50":
        raise InvalidConfigError(
            f"Unsupported development sample symbol '{symbol}'. Allowed: ['INFY']."
        )

    raw_root = Path(raw_dir)
    out_root = Path(cache_dir)
    bench_file, bench_vendor = ALLOWED_SYMBOLS["NIFTY50"]
    stock_file, stock_vendor = ALLOWED_SYMBOLS[normalized]

    bench_path = raw_root / bench_file
    stock_path = raw_root / stock_file
    if not bench_path.is_file() or not stock_path.is_file():
        raise RunNotFoundError(
            f"Required local cache files not found under '{raw_root}'."
        )

    _, bench_bars = _parse_yahoo_chart_json(bench_path, "NIFTY50", max_date=DEVELOPMENT_END)
    _, stock_bars = _parse_yahoo_chart_json(stock_path, normalized, max_date=DEVELOPMENT_END)

    bench_dates = {b.session_date for b in bench_bars}
    bench_issues = validate_bars(bench_bars)
    stock_issues = validate_bars(stock_bars, benchmark_dates=bench_dates)

    reports: dict[str, CoverageReport] = {}
    for sym, vendor, bars, issues, bench_ref in (
        ("NIFTY50", bench_vendor, bench_bars, bench_issues, None),
        (normalized, stock_vendor, stock_bars, stock_issues, "NIFTY50"),
    ):
        bar_dicts = [b.model_dump(mode="json") for b in bars]
        checksum = _sha256_json(bar_dicts)
        warmup_count = sum(1 for b in bars if b.session_date.year == WARMUP_START.year)
        dev_count = len(bars) - warmup_count
        coverage = CoverageReport(
            schema_version=SCHEMA_VERSION,
            symbol=sym,
            vendor_symbol=vendor,
            benchmark_symbol=bench_ref,
            currency="INR",
            source=f"yahoo-finance-local-cache://{raw_root.name}/{ALLOWED_SYMBOLS[sym][0]}",
            redistribution_terms=REDISTRIBUTION_TERMS,
            checksum=checksum,
            first_date=bars[0].session_date,
            last_date=bars[-1].session_date,
            warmup_bars=warmup_count,
            development_bars=dev_count,
            total_bars=len(bars),
            duplicate_count=sum(1 for i in issues if i.issue_type == "DUPLICATE_DATE"),
            impossible_count=sum(1 for i in issues if i.issue_type == "IMPOSSIBLE_BAR"),
            missing_vs_benchmark_count=sum(1 for i in issues if i.issue_type == "MISSING_SESSION"),
            issues=tuple(issues),
            offline_reusable=True,
        )
        series = CachedSeries(
            schema_version=SCHEMA_VERSION,
            coverage=coverage,
            bars=tuple(bars),
        )
        _atomic_write_json(out_root / f"{sym}.json", series.model_dump(mode="json"))
        reports[sym] = coverage

    return reports


def load_cached_series(
    symbol: str,
    *,
    cache_dir: Path | str = DEFAULT_CACHE_DIR,
) -> CachedSeries:
    """Load an offline cached series and verify its SHA-256 checksum."""
    normalized = symbol.upper()
    if normalized not in ALLOWED_SYMBOLS:
        raise InvalidConfigError(
            f"Unknown cached symbol '{symbol}'. Allowed: {sorted(ALLOWED_SYMBOLS)}."
        )
    target = Path(cache_dir) / f"{normalized}.json"
    if not target.is_file():
        raise RunNotFoundError(
            f"Cached series for '{normalized}' not found. Run `python -m stratium data snapshot` first."
        )
    series = CachedSeries.model_validate_json(target.read_text(encoding="utf-8"))
    actual = _sha256_json([b.model_dump(mode="json") for b in series.bars])
    if actual != series.coverage.checksum:
        raise InvalidConfigError(
            f"Checksum mismatch for cached symbol '{normalized}' (corrupted snapshot)."
        )
    return series


def query_permitted_bars(
    symbol: str,
    start: date | str,
    end: date | str,
    *,
    cache_dir: Path | str = DEFAULT_CACHE_DIR,
    allow_warmup: bool = True,
) -> list[MarketBar]:
    """Enforce partition boundary BEFORE loading any cached bars."""
    start_date, end_date = enforce_permitted_date_range(start, end, allow_warmup=allow_warmup)
    series = load_cached_series(symbol, cache_dir=cache_dir)
    return [
        bar for bar in series.bars if start_date <= bar.session_date <= end_date
    ]
