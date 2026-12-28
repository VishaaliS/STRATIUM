"""Target allocation view: summary strip, 4 genuine gauges, treemap, and target gaps (STR-022).

Hard invariants:
- Single NSE portfolio honesty: never invent accounts or regions; label the single-account
  fallback explicitly and use genuine NSE groupings (Holdings, Equity/Cash, Risk Bands, Sectors).
- Reconciliation: ``invested_value_inr + cash_balance_inr == portfolio_value_inr`` and
  ``unrealized_pnl_inr == invested_value_inr - book_cost_inr`` within 0.01 INR.
- Area & target totals: actual weights (holdings + cash) sum to 1.00. When targets are
  available, target weights sum to 1.00, signed percentage-point gaps sum to 0.00 pp, and
  rupee deviations sum to 0.00 INR.
- Unavailable targets are represented explicitly as ``None`` (never coerced to 0%).
"""

from __future__ import annotations

import json
from collections import defaultdict
from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from stratium import SCHEMA_VERSION
from stratium.core.errors import InvalidConfigError

DEFAULT_TARGET_ALLOCATION_DIR = Path("data/target_allocation")
RECONCILIATION_TOL_INR = 0.05
RECONCILIATION_TOL_WEIGHT = 0.001

PALETTE_GOLD = "#b08b3e"
PALETTE_SAGE = "#4f7c66"
PALETTE_SLATE = "#526478"
PALETTE_LAVENDER = "#6f658e"
PALETTE_CORAL = "#b86357"

SECTOR_COLORS: dict[str, str] = {
    "IT": PALETTE_GOLD,
    "Financials": PALETTE_SAGE,
    "Energy": PALETTE_LAVENDER,
    "Cash": PALETTE_SLATE,
}

RISK_COLORS: dict[str, str] = {
    "LOW_VOL": PALETTE_SAGE,
    "MODERATE": PALETTE_GOLD,
    "HIGH_BETA": PALETTE_CORAL,
    "CASH": PALETTE_SLATE,
}

HOLDING_COLORS: dict[str, str] = {
    "INFY": PALETTE_GOLD,
    "TCS": "#c7a860",
    "HDFCBANK": PALETTE_SAGE,
    "RELIANCE": PALETTE_LAVENDER,
    "CASH": PALETTE_SLATE,
}


class AllocationHolding(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    symbol: str
    sector: str
    risk_band: Literal["LOW_VOL", "MODERATE", "HIGH_BETA"]
    quantity: int = Field(gt=0)
    avg_cost_inr: float = Field(gt=0.0)
    market_price_inr: float = Field(gt=0.0)
    book_cost_inr: float = Field(ge=0.0)
    market_value_inr: float = Field(ge=0.0)
    unrealized_pnl_inr: float
    unrealized_pnl_pct: float
    daily_move_pct: float
    period_return_pct: float
    actual_weight: float = Field(ge=0.0, le=1.0)
    target_weight: float | None = Field(default=None, ge=0.0, le=1.0)
    weight_gap_pp: float | None = None
    deviation_inr: float | None = None


class GaugeSegment(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    label: str
    amount_inr: float = Field(ge=0.0)
    weight: float = Field(ge=0.0, le=1.0)
    color: str


class AllocationGauge(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    gauge_id: str
    title: str
    subtitle: str
    centre_label: str
    centre_amount_inr: float = Field(ge=0.0)
    single_account_fallback: bool = False
    segments: tuple[GaugeSegment, ...]
    total_amount_inr: float = Field(ge=0.0)
    total_weight: float = Field(ge=0.0)


class TargetAllocationReport(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: str = SCHEMA_VERSION
    report_id: str
    mode: Literal["success", "failure"]
    partition: str = "SYNTHETIC"
    universe_id: str
    portfolio_label: str
    as_of_date: date
    allocator_policy: Literal["EQUAL_WEIGHT", "UNAVAILABLE"]
    targets_available: bool
    unavailable_targets_reason: str | None = None
    portfolio_value_inr: float
    cash_balance_inr: float
    invested_value_inr: float
    book_cost_inr: float
    unrealized_pnl_inr: float
    unrealized_pnl_pct: float
    holding_count: int = Field(ge=0)
    cash_actual_weight: float = Field(ge=0.0, le=1.0)
    cash_target_weight: float | None = Field(default=None, ge=0.0, le=1.0)
    cash_gap_pp: float | None = None
    cash_deviation_inr: float | None = None
    cash_reconciled: bool
    area_total_weight: float
    area_reconciled: bool
    target_weight_sum: float | None = None
    reconciliation_diff_inr: float
    gauges: tuple[AllocationGauge, ...]
    holdings: tuple[AllocationHolding, ...]
    warnings: tuple[str, ...] = ()


def _round2(value: float) -> float:
    return round(value, 2)


def _build_gauges(
    *,
    holdings: tuple[AllocationHolding, ...],
    cash_inr: float,
    total_value_inr: float,
) -> tuple[AllocationGauge, ...]:
    inv_inr = _round2(sum(h.market_value_inr for h in holdings))

    # 1. Holdings (honest single-account fallback replacing multi-account card)
    h_segments = [
        GaugeSegment(
            label=h.symbol,
            amount_inr=h.market_value_inr,
            weight=round(h.market_value_inr / total_value_inr, 6),
            color=HOLDING_COLORS.get(h.symbol, PALETTE_GOLD),
        )
        for h in sorted(holdings, key=lambda item: (-item.market_value_inr, item.symbol))
    ]
    h_segments.append(
        GaugeSegment(
            label="Cash",
            amount_inr=cash_inr,
            weight=round(cash_inr / total_value_inr, 6),
            color=HOLDING_COLORS["CASH"],
        )
    )
    g_holdings = AllocationGauge(
        gauge_id="holdings",
        title="Holdings",
        subtitle="Single NSE account fallback",
        centre_label=f"{len(holdings)} stocks",
        centre_amount_inr=total_value_inr,
        single_account_fallback=True,
        segments=tuple(h_segments),
        total_amount_inr=_round2(sum(s.amount_inr for s in h_segments)),
        total_weight=round(sum(s.weight for s in h_segments), 6),
    )

    # 2. Equity / Cash (Classes)
    ec_segments = (
        GaugeSegment(
            label="NSE Equity",
            amount_inr=inv_inr,
            weight=round(inv_inr / total_value_inr, 6),
            color=PALETTE_GOLD,
        ),
        GaugeSegment(
            label="Cash Reserve",
            amount_inr=cash_inr,
            weight=round(cash_inr / total_value_inr, 6),
            color=PALETTE_SLATE,
        ),
    )
    g_classes = AllocationGauge(
        gauge_id="equity_cash",
        title="Equity / Cash",
        subtitle="Asset class mix",
        centre_label=f"{(inv_inr / total_value_inr) * 100:.1f}% eq",
        centre_amount_inr=inv_inr,
        segments=ec_segments,
        total_amount_inr=_round2(inv_inr + cash_inr),
        total_weight=round(sum(s.weight for s in ec_segments), 6),
    )

    # 3. Risk Bands (replacing invented regions)
    risk_totals: dict[str, float] = defaultdict(float)
    for h in holdings:
        risk_totals[h.risk_band] += h.market_value_inr
    risk_totals["CASH"] += cash_inr
    risk_order = ("LOW_VOL", "MODERATE", "HIGH_BETA", "CASH")
    risk_labels = {
        "LOW_VOL": "Low Vol",
        "MODERATE": "Moderate",
        "HIGH_BETA": "High Beta",
        "CASH": "Cash",
    }
    r_segments = tuple(
        GaugeSegment(
            label=risk_labels[k],
            amount_inr=_round2(risk_totals[k]),
            weight=round(_round2(risk_totals[k]) / total_value_inr, 6),
            color=RISK_COLORS[k],
        )
        for k in risk_order
        if risk_totals.get(k, 0.0) > 0
    )
    g_risk = AllocationGauge(
        gauge_id="risk_bands",
        title="Risk Bands",
        subtitle="Domestic NSE volatility tiers",
        centre_label="Single market",
        centre_amount_inr=total_value_inr,
        single_account_fallback=True,
        segments=r_segments,
        total_amount_inr=_round2(sum(s.amount_inr for s in r_segments)),
        total_weight=round(sum(s.weight for s in r_segments), 6),
    )

    # 4. Sectors
    sec_totals: dict[str, float] = defaultdict(float)
    for h in holdings:
        sec_totals[h.sector] += h.market_value_inr
    sec_totals["Cash"] += cash_inr
    s_segments = tuple(
        GaugeSegment(
            label=sec,
            amount_inr=_round2(amt),
            weight=round(_round2(amt) / total_value_inr, 6),
            color=SECTOR_COLORS.get(sec, PALETTE_CORAL),
        )
        for sec, amt in sorted(sec_totals.items(), key=lambda kv: (-kv[1], kv[0]))
    )
    top_sec = s_segments[0]
    g_sectors = AllocationGauge(
        gauge_id="sectors",
        title="Sectors",
        subtitle="NSE sector exposure",
        centre_label=top_sec.label,
        centre_amount_inr=top_sec.amount_inr,
        segments=s_segments,
        total_amount_inr=_round2(sum(s.amount_inr for s in s_segments)),
        total_weight=round(sum(s.weight for s in s_segments), 6),
    )

    return (g_holdings, g_classes, g_risk, g_sectors)


def build_target_allocation_report(
    mode: Literal["success", "failure"] = "success",
) -> TargetAllocationReport:
    """Build deterministic target allocation comparison fixture."""
    if mode not in ("success", "failure"):
        raise InvalidConfigError(f"Unsupported target allocation mode: {mode!r}")

    as_of = date(2022, 12, 30)
    raw_rows: list[tuple[str, str, Literal["LOW_VOL", "MODERATE", "HIGH_BETA"], int, float, float, float, float]] = [
        # (symbol, sector, risk_band, qty, avg_cost, mkt_price, daily_move_pct, period_return_pct)
        ("INFY", "IT", "LOW_VOL", 18, 1480.00, 1624.50, 1.15, 9.76),
        ("TCS", "IT", "LOW_VOL", 8, 3260.00, 3440.00, 0.42, 5.52),
        ("HDFCBANK", "Financials", "MODERATE", 16, 1515.00, 1608.25, -0.68, 6.16),
        ("RELIANCE", "Energy", "HIGH_BETA", 6, 2580.00, 2510.00, -1.45, -2.71),
    ]
    cash_balance_inr = 16500.00
    invested_value_inr = _round2(sum(qty * px for _, _, _, qty, _, px, _, _ in raw_rows))
    book_cost_inr = _round2(sum(qty * ac for _, _, _, qty, ac, _, _, _ in raw_rows))
    portfolio_value_inr = _round2(invested_value_inr + cash_balance_inr)
    unrealized_pnl_inr = _round2(invested_value_inr - book_cost_inr)
    unrealized_pnl_pct = round((unrealized_pnl_inr / book_cost_inr) * 100.0, 2) if book_cost_inr > 0 else 0.0

    targets_available = mode == "success"
    equal_stock_target = 0.20  # 4 holdings * 20% = 80% equity, 20% cash reserve
    cash_target: float | None = 0.20 if targets_available else None

    holdings_list: list[AllocationHolding] = []
    for sym, sec, risk, qty, ac, px, day_move, per_ret in raw_rows:
        bc = _round2(qty * ac)
        mv = _round2(qty * px)
        pnl = _round2(mv - bc)
        pnl_pct = round((pnl / bc) * 100.0, 2) if bc > 0 else 0.0
        actual_w = round(mv / portfolio_value_inr, 6)
        tgt_w: float | None = equal_stock_target if targets_available else None
        gap_pp = round((actual_w - tgt_w) * 100.0, 2) if tgt_w is not None else None
        dev_inr = _round2((actual_w - tgt_w) * portfolio_value_inr) if tgt_w is not None else None
        holdings_list.append(
            AllocationHolding(
                symbol=sym,
                sector=sec,
                risk_band=risk,
                quantity=qty,
                avg_cost_inr=ac,
                market_price_inr=px,
                book_cost_inr=bc,
                market_value_inr=mv,
                unrealized_pnl_inr=pnl,
                unrealized_pnl_pct=pnl_pct,
                daily_move_pct=day_move,
                period_return_pct=per_ret,
                actual_weight=actual_w,
                target_weight=tgt_w,
                weight_gap_pp=gap_pp,
                deviation_inr=dev_inr,
            )
        )

    holdings = tuple(sorted(holdings_list, key=lambda h: (-h.market_value_inr, h.symbol)))
    cash_actual_w = round(cash_balance_inr / portfolio_value_inr, 6)
    cash_gap_pp = round((cash_actual_w - cash_target) * 100.0, 2) if cash_target is not None else None
    cash_dev_inr = (
        _round2((cash_actual_w - cash_target) * portfolio_value_inr)
        if cash_target is not None
        else None
    )

    area_total_weight = round(sum(h.actual_weight for h in holdings) + cash_actual_w, 6)
    target_weight_sum = (
        round(sum(h.target_weight or 0.0 for h in holdings) + (cash_target or 0.0), 6)
        if targets_available
        else None
    )
    reconciliation_diff = _round2(abs((invested_value_inr + cash_balance_inr) - portfolio_value_inr))
    gauges = _build_gauges(
        holdings=holdings,
        cash_inr=cash_balance_inr,
        total_value_inr=portfolio_value_inr,
    )

    if mode == "success":
        report_id = "fx-str-022-allocation-success"
        warnings = (
            "SYNTHETIC fixture: single NSE portfolio; Holdings and Risk Bands substitute for multi-account/region cards.",
            "Targets come from the active equal-weight allocator (20% per holding, 20% cash reserve).",
        )
        unavail_reason = None
    else:
        report_id = "fx-str-022-allocation-failure"
        warnings = (
            "SYNTHETIC degraded fixture: same-date allocator target weights are unavailable.",
            "Deviations and target ticks are suppressed (null) rather than defaulted to zero.",
        )
        unavail_reason = (
            "Active allocator did not publish target weights for 2022-12-30; "
            "actual weights and gauges remain valid, target gaps are unavailable."
        )

    return TargetAllocationReport(
        report_id=report_id,
        mode=mode,
        partition="SYNTHETIC",
        universe_id="NIFTY50-DEV-2022-12-30",
        portfolio_label="STRATIUM NSE Simulation (Single Account)",
        as_of_date=as_of,
        allocator_policy="EQUAL_WEIGHT" if targets_available else "UNAVAILABLE",
        targets_available=targets_available,
        unavailable_targets_reason=unavail_reason,
        portfolio_value_inr=portfolio_value_inr,
        cash_balance_inr=cash_balance_inr,
        invested_value_inr=invested_value_inr,
        book_cost_inr=book_cost_inr,
        unrealized_pnl_inr=unrealized_pnl_inr,
        unrealized_pnl_pct=unrealized_pnl_pct,
        holding_count=len(holdings),
        cash_actual_weight=cash_actual_w,
        cash_target_weight=cash_target,
        cash_gap_pp=cash_gap_pp,
        cash_deviation_inr=cash_dev_inr,
        cash_reconciled=reconciliation_diff <= RECONCILIATION_TOL_INR,
        area_total_weight=area_total_weight,
        area_reconciled=abs(area_total_weight - 1.0) <= RECONCILIATION_TOL_WEIGHT,
        target_weight_sum=target_weight_sum,
        reconciliation_diff_inr=reconciliation_diff,
        gauges=gauges,
        holdings=holdings,
        warnings=warnings,
    )


def build_target_allocation_success_fixture() -> TargetAllocationReport:
    return build_target_allocation_report("success")


def build_target_allocation_failure_fixture() -> TargetAllocationReport:
    return build_target_allocation_report("failure")


def save_target_allocation_report(
    report: TargetAllocationReport,
    directory: Path | str = DEFAULT_TARGET_ALLOCATION_DIR,
) -> Path:
    out_dir = Path(directory)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{report.report_id}.json"
    path.write_text(json.dumps(report.model_dump(mode="json"), indent=2) + "\n", encoding="utf-8")
    return path
