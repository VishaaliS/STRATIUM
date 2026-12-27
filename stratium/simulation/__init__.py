"""Position sizing, protective exits, and causal daily replay engine (SPEC.md §S5–S6)."""

from stratium.simulation.fixtures import (
    build_s5_gap_overshoot_timeline,
    build_s5_halt_timeline,
    build_s5_round_trip_timeline,
)
from stratium.simulation.replay import (
    PendingOrder,
    PositionTimeline,
    RiskBreachEvent,
    SimulatedFill,
    TimelineEvent,
    replay_single_stock,
)
from stratium.simulation.risk import RiskConfig, size_position

__all__ = [
    "PendingOrder",
    "PositionTimeline",
    "RiskBreachEvent",
    "RiskConfig",
    "SimulatedFill",
    "TimelineEvent",
    "build_s5_gap_overshoot_timeline",
    "build_s5_halt_timeline",
    "build_s5_round_trip_timeline",
    "replay_single_stock",
    "size_position",
]
