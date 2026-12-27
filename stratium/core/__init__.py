"""Shared contracts, configuration validation, and domain errors."""

from stratium.core.config import COMPONENT_REGISTRY, StratiumConfig, validate_config
from stratium.core.contracts import (
    ActionType,
    Decision,
    ExecutionFill,
    FactorSnapshot,
    FactorVote,
    PartitionType,
    RunManifest,
    RunMode,
    TradeReceipt,
)
from stratium.core.errors import (
    InvalidConfigError,
    PartitionDeniedError,
    RunNotFoundError,
    StratiumError,
)

__all__ = [
    "ActionType",
    "COMPONENT_REGISTRY",
    "Decision",
    "ExecutionFill",
    "FactorSnapshot",
    "FactorVote",
    "InvalidConfigError",
    "PartitionDeniedError",
    "PartitionType",
    "RunManifest",
    "RunMode",
    "RunNotFoundError",
    "StratiumConfig",
    "StratiumError",
    "TradeReceipt",
    "validate_config",
]
