"""Multi-symbol fixed-universe portfolio scanner, equal-weight allocator, and replay."""

from stratium.portfolio.replay import (
    AllocationDecision,
    EquityCurvePoint,
    PortfolioFill,
    PortfolioReplayResult,
    allocate_equal_weight_buys,
    build_competing_buys_fixture,
    replay_fixed_universe,
)
from stratium.portfolio.scanner import (
    ScanCandidate,
    SessionScanResult,
    scan_session,
)
from stratium.portfolio.universe import (
    DEFAULT_FIXED_UNIVERSE_ID,
    SURVIVORSHIP_WARNING,
    FixedUniverseSnapshot,
    load_fixed_universe_bars,
    load_fixed_universe_metadata,
)

__all__ = [
    "AllocationDecision",
    "DEFAULT_FIXED_UNIVERSE_ID",
    "EquityCurvePoint",
    "FixedUniverseSnapshot",
    "PortfolioFill",
    "PortfolioReplayResult",
    "SURVIVORSHIP_WARNING",
    "ScanCandidate",
    "SessionScanResult",
    "allocate_equal_weight_buys",
    "build_competing_buys_fixture",
    "load_fixed_universe_bars",
    "load_fixed_universe_metadata",
    "replay_fixed_universe",
    "scan_session",
]
