"""Risk configuration and S5 position sizing (SPEC.md §S5)."""

from __future__ import annotations

import math

from pydantic import BaseModel, ConfigDict, Field, field_validator

from stratium.core.errors import InvalidConfigError


class RiskConfig(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    starting_equity_inr: float = Field(default=1_000_000.0, gt=0.0)
    planned_loss_pct: float = Field(default=0.005, gt=0.0, lt=0.20)
    stop_distance_pct: float = Field(default=0.05, gt=0.0, lt=0.50)
    max_stock_weight: float = Field(default=0.15, gt=0.0, le=1.0)
    max_drawdown_halt: float = Field(default=0.10, gt=0.0, lt=1.0)
    fee_rate: float = Field(default=0.001, ge=0.0, lt=0.05)
    max_hold_sessions: int = Field(default=10, ge=1, le=250)

    @field_validator(
        "starting_equity_inr",
        "planned_loss_pct",
        "stop_distance_pct",
        "max_stock_weight",
        "max_drawdown_halt",
        "fee_rate",
    )
    @classmethod
    def _finite(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("value must be finite")
        return value


def size_position(
    equity_inr: float,
    entry_price_inr: float,
    planned_loss_per_share_inr: float,
    *,
    planned_loss_pct: float = 0.005,
    max_stock_weight: float = 0.15,
    fee_rate: float = 0.001,
    available_cash_inr: float | None = None,
) -> int:
    """Compute S5 whole-share planned quantity, rounded down.

    Example from SPEC.md §S5: equity ₹10,00,000, 0.5% risk budget (₹5,000),
    planned loss ₹22/share -> floor(5000 / 22) = 227 shares before other caps.
    """
    if entry_price_inr <= 0 or not math.isfinite(entry_price_inr):
        raise InvalidConfigError("entry_price_inr must be positive and finite.")
    if planned_loss_per_share_inr <= 0 or not math.isfinite(planned_loss_per_share_inr):
        raise InvalidConfigError("planned_loss_per_share_inr must be positive and finite.")
    if equity_inr <= 0 or not math.isfinite(equity_inr):
        raise InvalidConfigError("equity_inr must be positive and finite.")

    cash = equity_inr if available_cash_inr is None else available_cash_inr
    risk_budget = equity_inr * planned_loss_pct
    risk_shares = math.floor(risk_budget / planned_loss_per_share_inr)
    unit_cost = entry_price_inr * (1.0 + fee_rate)
    cash_shares = math.floor(max(0.0, cash) / unit_cost)
    cap_shares = math.floor((equity_inr * max_stock_weight) / entry_price_inr)

    qty = max(0, min(risk_shares, cash_shares, cap_shares))
    # Guard against rounding/fee overshoot at the margin.
    while qty > 0 and qty * unit_cost > cash:
        qty -= 1
    return qty
