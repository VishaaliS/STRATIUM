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
from stratium.simulation.risk_centre import (
    DEFAULT_RISK_DIR,
    CorrelationEntry,
    LossGateEvent,
    LossGateState,
    OrderRiskCheck,
    PortfolioRiskPolicy,
    RiskCentreReport,
    RiskHeadroomItem,
    build_risk_halt_fixture,
    build_risk_veto_fixture,
    compute_pairwise_correlation,
    evaluate_loss_gates,
    evaluate_order_risk_gate,
    save_risk_report,
)

__all__ = [
    "CorrelationEntry",
    "DEFAULT_RISK_DIR",
    "LossGateEvent",
    "LossGateState",
    "OrderRiskCheck",
    "PendingOrder",
    "PortfolioRiskPolicy",
    "PositionTimeline",
    "RiskBreachEvent",
    "RiskCentreReport",
    "RiskConfig",
    "RiskHeadroomItem",
    "SimulatedFill",
    "TimelineEvent",
    "build_risk_halt_fixture",
    "build_risk_veto_fixture",
    "build_s5_gap_overshoot_timeline",
    "build_s5_halt_timeline",
    "build_s5_round_trip_timeline",
    "compute_pairwise_correlation",
    "evaluate_loss_gates",
    "evaluate_order_risk_gate",
    "replay_single_stock",
    "save_risk_report",
    "size_position",
]
