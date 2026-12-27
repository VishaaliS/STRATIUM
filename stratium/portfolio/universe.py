"""Dated fixed-universe loader for offline NIFTY50 development cache.

Hard invariant: enforces `enforce_permitted_date_range` BEFORE reading any local
Yahoo JSON file and never exposes rows after `DEVELOPMENT_END` (2022-12-31).
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

from pydantic import BaseModel, ConfigDict

from stratium import SCHEMA_VERSION
from stratium.data.cache import DEFAULT_RAW_DIR, MarketBar, _parse_yahoo_chart_json
from stratium.data.exposure import DEVELOPMENT_END, WARMUP_START, enforce_permitted_date_range

DEFAULT_FIXED_UNIVERSE_ID = "NIFTY50-DEV-2022-12-30"
SURVIVORSHIP_WARNING = (
    "Fixed-constituent universe snapshot: uses the cached NIFTY 50 list retroactively "
    "across 2016-2022 and therefore carries survivorship bias. Historical membership "
    "sensitivity comparison is scheduled in STR-010."
)

# Fixed snapshot of cached equity files (INDEX.json is the benchmark, not tradable).
BENCHMARK_FILE = "INDEX.json"


class FixedUniverseSnapshot(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: str = SCHEMA_VERSION
    universe_id: str = DEFAULT_FIXED_UNIVERSE_ID
    as_of_label: str = "2022-12-30"
    benchmark_symbol: str = "NIFTY50"
    symbols: tuple[str, ...]
    missing_symbols: tuple[str, ...] = ()
    survivorship_warning: str = SURVIVORSHIP_WARNING


def _discover_equity_files(raw_dir: Path) -> dict[str, Path]:
    if not raw_dir.is_dir():
        return {}
    found: dict[str, Path] = {}
    for path in sorted(raw_dir.glob("*.json")):
        if path.name == BENCHMARK_FILE:
            continue
        found[path.stem.upper()] = path
    return found


def load_fixed_universe_metadata(
    *,
    raw_dir: Path | str = DEFAULT_RAW_DIR,
    symbols: list[str] | None = None,
) -> FixedUniverseSnapshot:
    """Return the dated fixed-universe manifest without loading sealed data."""
    root = Path(raw_dir)
    available = _discover_equity_files(root)
    requested = [s.upper() for s in symbols] if symbols else sorted(available)
    present = tuple(s for s in requested if s in available)
    missing = tuple(s for s in requested if s not in available)
    return FixedUniverseSnapshot(
        symbols=present,
        missing_symbols=missing,
    )


def load_fixed_universe_bars(
    start: date | str = WARMUP_START,
    end: date | str = DEVELOPMENT_END,
    *,
    raw_dir: Path | str = DEFAULT_RAW_DIR,
    symbols: list[str] | None = None,
    allow_warmup: bool = True,
) -> tuple[FixedUniverseSnapshot, dict[str, list[MarketBar]], list[MarketBar]]:
    """Load permitted bars for the fixed universe and NIFTY50 benchmark.

    Enforces partition boundaries BEFORE opening any raw file.
    """
    start_date, end_date = enforce_permitted_date_range(start, end, allow_warmup=allow_warmup)
    root = Path(raw_dir)
    snapshot = load_fixed_universe_metadata(raw_dir=root, symbols=symbols)
    available = _discover_equity_files(root)

    bench_path = root / BENCHMARK_FILE
    bench_bars: list[MarketBar] = []
    if bench_path.is_file():
        _, parsed_bench = _parse_yahoo_chart_json(bench_path, "NIFTY50", max_date=end_date)
        bench_bars = [b for b in parsed_bench if start_date <= b.session_date <= end_date]

    universe_bars: dict[str, list[MarketBar]] = {}
    for sym in snapshot.symbols:
        raw_path = available[sym]
        _, parsed = _parse_yahoo_chart_json(raw_path, sym, max_date=end_date)
        universe_bars[sym] = [b for b in parsed if start_date <= b.session_date <= end_date]

    for sym in snapshot.missing_symbols:
        universe_bars[sym] = []

    return snapshot, universe_bars, bench_bars
