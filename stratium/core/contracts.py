"""Typed S10 shared contracts for STRATIUM.

All internal monetary amounts are INR floats/rounded end-only for display,
returns and weights are fractional, and every record carries schema_version
and run context.
"""

from __future__ import annotations

import math
from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from stratium import SCHEMA_VERSION


RUN_ID_PATTERN_STR = r"^[a-z0-9][a-z0-9._-]{2,80}$"


class PartitionType(str, Enum):
    SYNTHETIC = "SYNTHETIC"
    DEVELOPMENT = "DEVELOPMENT"
    VALIDATION = "VALIDATION"
    FINAL_SEALED = "FINAL_SEALED"


class RunMode(str, Enum):
    SYNTHETIC_FIXTURE = "SYNTHETIC_FIXTURE"
    DEVELOPMENT = "DEVELOPMENT"


class ActionType(str, Enum):
    BUY = "BUY"
    SELL = "SELL"
    HOLD = "HOLD"
    STAY_OUT = "STAY_OUT"


class FactorVote(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    index: int = Field(ge=1, le=5)
    key: str = Field(min_length=1)
    label: str = Field(min_length=1)
    score: float = Field(ge=-1.0, le=1.0)
    vote: Literal[-1, 0, 1]
    weight: float = Field(gt=0.0, le=1.0)
    evidence: str = Field(min_length=1)
    available: bool = True

    @field_validator("score", "weight")
    @classmethod
    def _finite(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("value must be finite")
        return value


class FactorSnapshot(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: str = SCHEMA_VERSION
    run_id: str = Field(min_length=1)
    instrument: str = Field(min_length=1)
    cutoff: str = Field(min_length=10)
    votes: tuple[FactorVote, FactorVote, FactorVote, FactorVote, FactorVote]
    normalization: str = "fixed-equal-weight-v1"

    @model_validator(mode="after")
    def _ordered_five_votes(self) -> "FactorSnapshot":
        indices = [v.index for v in self.votes]
        if indices != [1, 2, 3, 4, 5]:
            raise ValueError("votes must be ordered indices [1, 2, 3, 4, 5]")
        keys = [v.key for v in self.votes]
        if len(set(keys)) != len(keys):
            raise ValueError("factor vote keys must be unique")
        total_weight = sum(v.weight for v in self.votes)
        if not math.isclose(total_weight, 1.0, rel_tol=1e-6, abs_tol=1e-6):
            raise ValueError(f"factor weights must sum to 1.0, got {total_weight}")
        return self


class Decision(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: str = SCHEMA_VERSION
    decision_id: str = Field(min_length=1)
    run_id: str = Field(min_length=1)
    instrument: str = Field(min_length=1)
    as_of_date: str = Field(min_length=10)
    prior_position_qty: int = Field(ge=0)
    composite_score: float
    buy_threshold: float
    raw_signal: ActionType
    risk_gate_passed: bool
    risk_gate_note: str = Field(min_length=1)
    final_action: ActionType
    proposed_qty: int = Field(ge=0)
    approved_qty: int = Field(ge=0)
    reason: str = Field(min_length=1)

    @field_validator("composite_score", "buy_threshold")
    @classmethod
    def _finite(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("value must be finite")
        return value


class ExecutionFill(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    fill_id: str = Field(min_length=1)
    decision_id: str = Field(min_length=1)
    side: Literal["BUY", "SELL"]
    instrument: str = Field(min_length=1)
    quantity: int = Field(gt=0)
    trade_date: str = Field(min_length=10)
    execution_timing: str = Field(min_length=1)
    price_inr: float = Field(gt=0.0)
    fee_rate: float = Field(ge=0.0, lt=0.1)
    gross_amount_inr: float = Field(gt=0.0)
    cost_inr: float = Field(ge=0.0)
    net_cash_flow_inr: float
    status: Literal["FILLED"] = "FILLED"

    @field_validator(
        "price_inr",
        "fee_rate",
        "gross_amount_inr",
        "cost_inr",
        "net_cash_flow_inr",
    )
    @classmethod
    def _finite(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("value must be finite")
        return value


class RunManifest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: str = SCHEMA_VERSION
    run_id: str = Field(pattern=RUN_ID_PATTERN_STR)
    parent_run_id: str | None = None
    partition: PartitionType
    mode: RunMode
    data_source: str = Field(min_length=1)
    synthetic: bool
    universe: str = Field(min_length=1)
    start_date: str = Field(min_length=10)
    end_date: str = Field(min_length=10)
    as_of_date: str = Field(min_length=10)
    seed: int = Field(ge=0)
    config_version: str = Field(min_length=1)
    scoring_mode: str = Field(min_length=1)
    allocation_mode: str = Field(min_length=1)
    risk_mode: str = Field(min_length=1)
    execution_mode: str = Field(min_length=1)
    source_revision: str = Field(min_length=1)
    checksum: str = Field(pattern=r"^[a-f0-9]{64}$")
    currency: Literal["INR"] = "INR"
    permitted_for_read: bool = True


class TradeReceipt(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: str = SCHEMA_VERSION
    receipt_id: str = Field(min_length=1)
    run_id: str = Field(min_length=1)
    checksum: str = Field(pattern=r"^[a-f0-9]{64}$")
    manifest: RunManifest
    factors: FactorSnapshot
    decision: Decision
    entry_fill: ExecutionFill | None = None
    exit_fill: ExecutionFill | None = None
    starting_cash_inr: float = Field(gt=0.0)
    ending_cash_inr: float = Field(ge=0.0)
    gross_pnl_inr: float
    total_costs_inr: float = Field(ge=0.0)
    net_pnl_inr: float
    deployed_return: float
    portfolio_return: float
    summary: str = Field(min_length=1)
    provenance_note: str = Field(min_length=1)
    warnings: tuple[str, ...] = ()

    @field_validator(
        "starting_cash_inr",
        "ending_cash_inr",
        "gross_pnl_inr",
        "total_costs_inr",
        "net_pnl_inr",
        "deployed_return",
        "portfolio_return",
    )
    @classmethod
    def _finite(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("value must be finite")
        return value

    @model_validator(mode="after")
    def _consistent_ids(self) -> "TradeReceipt":
        if self.manifest.run_id != self.run_id:
            raise ValueError("manifest.run_id must match receipt.run_id")
        if self.factors.run_id != self.run_id:
            raise ValueError("factors.run_id must match receipt.run_id")
        if self.decision.run_id != self.run_id:
            raise ValueError("decision.run_id must match receipt.run_id")
        if self.checksum != self.manifest.checksum:
            raise ValueError("receipt checksum must match manifest checksum")
        return self
