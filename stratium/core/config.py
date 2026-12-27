"""Validated configuration and component registry for STRATIUM."""

from __future__ import annotations

import hashlib
import json
import math
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from stratium.core.contracts import PartitionType, RunMode
from stratium.core.errors import InvalidConfigError

COMPONENT_REGISTRY: dict[str, frozenset[str]] = {
    "scoring_mode": frozenset({"fixed-five-vote-v1"}),
    "allocation_mode": frozenset({"single-position-fixed-v1"}),
    "risk_mode": frozenset({"fixed-cash-cap-v1"}),
    "execution_mode": frozenset({"next-open-cost-aware-v1"}),
    "universe": frozenset({"SYNTHETIC-NSE-1"}),
}


class StratiumConfig(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    config_version: str = Field(default="1.0.0", min_length=1)
    partition: PartitionType = PartitionType.SYNTHETIC
    mode: RunMode = RunMode.SYNTHETIC_FIXTURE
    universe: str = "SYNTHETIC-NSE-1"
    seed: int = Field(default=42, ge=0)
    starting_cash_inr: float = Field(default=100_000.0, gt=0.0)
    fee_rate: float = Field(default=0.001, ge=0.0, lt=0.05)
    buy_threshold: float = Field(default=0.50, ge=0.0, le=1.0)
    max_position_weight: float = Field(default=0.30, gt=0.0, le=1.0)
    scoring_mode: str = "fixed-five-vote-v1"
    allocation_mode: str = "single-position-fixed-v1"
    risk_mode: str = "fixed-cash-cap-v1"
    execution_mode: str = "next-open-cost-aware-v1"

    @field_validator(
        "starting_cash_inr",
        "fee_rate",
        "buy_threshold",
        "max_position_weight",
    )
    @classmethod
    def _finite(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("value must be finite")
        return value

    def canonical_digest(self) -> str:
        payload = json.dumps(
            self.model_dump(mode="json"),
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:12]


def validate_config(raw: StratiumConfig | dict[str, Any] | None = None) -> StratiumConfig:
    """Validate config schema and registered component names before execution."""
    if raw is None:
        cfg = StratiumConfig()
    elif isinstance(raw, StratiumConfig):
        cfg = raw
    elif isinstance(raw, dict):
        try:
            cfg = StratiumConfig.model_validate(raw)
        except ValidationError as exc:
            raise InvalidConfigError(f"Invalid configuration: {exc}") from exc
    else:
        raise InvalidConfigError(f"Unsupported config type: {type(raw).__name__}")

    if cfg.partition == PartitionType.FINAL_SEALED:
        raise InvalidConfigError(
            "FINAL_SEALED partition cannot be executed from the development/synthetic runner."
        )

    if cfg.mode == RunMode.SYNTHETIC_FIXTURE and cfg.partition != PartitionType.SYNTHETIC:
        raise InvalidConfigError(
            "SYNTHETIC_FIXTURE mode requires partition='SYNTHETIC'."
        )

    for field_name, allowed in COMPONENT_REGISTRY.items():
        value = getattr(cfg, field_name)
        if value not in allowed:
            raise InvalidConfigError(
                f"Unknown {field_name} '{value}'. Allowed: {sorted(allowed)}."
            )

    return cfg
