"""Net worth through time, proportional Sankey flow, and dividend income reporting (STR-021).

Hard invariants:
- Causal slicing: for any ``as_of_date``, neither equity points nor holdings nor dividend
  source rows from later sessions are ever included in the returned payload.
- Flow reconciliation: Holding/Cash -> Sector -> Total Assets -> Net Worth (zero debt).
  Sum of ribbons and sum of sector totals reconcile to ``net_worth_inr`` within 0.01 INR.
- Income integrity: Dividend distributions are reconciled to immutable source rows, kept
  strictly separate from realized trade gains (never double counted), and UNAVAILABLE
  income (``None``) is preserved distinctly from confirmed zero (``0.0``).
"""

from __future__ import annotations

import json
import math
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from stratium import SCHEMA_VERSION
from stratium.core.errors import InvalidConfigError

DEFAULT_NET_WORTH_DIR = Path("data/net_worth")
RECONCILIATION_TOLERANCE_INR = 0.01
VELOCITY_WINDOW_SESSIONS = 5
MOMENTUM_WINDOW_SESSIONS = 20
MIN_PRIOR_WINDOW_SESSIONS = 10


class HoldingSnapshot(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    symbol: str
    sector: str
    quantity: int = Field(ge=0)
    market_price_inr: float = Field(gt=0.0)
    market_value_inr: float = Field(ge=0.0)
    weight: float = Field(ge=0.0, le=1.0)
    as_of_date: date


class NetWorthDayPoint(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    session_date: date
    equity_inr: float = Field(ge=0.0)
    cash_inr: float = Field(ge=0.0)
    holdings_inr: float = Field(ge=0.0)
    velocity_inr_per_day: float | None = None
    momentum_pct: float | None = None
    holdings: tuple[HoldingSnapshot, ...] = ()


class PriorWindowComparison(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    window_label: str
    current_start: date
    current_end: date
    current_start_equity_inr: float
    current_end_equity_inr: float
    current_change_inr: float
    current_change_pct: float
    prior_start: date | None = None
    prior_end: date | None = None
    prior_change_inr: float | None = None
    prior_change_pct: float | None = None
    delta_change_inr: float | None = None
    delta_change_pct: float | None = None
    supported: bool
    note: str


class FlowRibbon(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    ribbon_id: str
    symbol: str
    label: str
    category: Literal["EQUITY", "CASH"]
    sector: str
    amount_inr: float = Field(ge=0.0)
    weight_of_total: float = Field(ge=0.0, le=1.0)
    stage_holding_to_sector_inr: float = Field(ge=0.0)
    stage_sector_to_total_inr: float = Field(ge=0.0)
    stage_total_to_net_worth_inr: float = Field(ge=0.0)


class SectorFlowTotal(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    sector: str
    amount_inr: float = Field(ge=0.0)
    weight_of_total: float = Field(ge=0.0, le=1.0)
    member_symbols: tuple[str, ...] = ()


class NetWorthFlow(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    as_of_date: date
    total_assets_inr: float = Field(ge=0.0)
    total_liabilities_inr: float = Field(ge=0.0)
    net_worth_inr: float = Field(ge=0.0)
    cash_inr: float = Field(ge=0.0)
    invested_inr: float = Field(ge=0.0)
    reconciled: bool
    reconciliation_diff_inr: float
    ribbons: tuple[FlowRibbon, ...] = ()
    sector_totals: tuple[SectorFlowTotal, ...] = ()


class DividendSourceRow(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    distribution_id: str
    session_date: date
    year_month: str
    symbol: str
    sector: str
    shares_entitled: int = Field(gt=0)
    dividend_per_share_inr: float = Field(gt=0.0)
    gross_amount_inr: float = Field(ge=0.0)
    withholding_inr: float = Field(ge=0.0)
    net_amount_inr: float = Field(ge=0.0)
    entitlement_policy: str
    source_ref: str


class MonthlyIncomeRow(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    year_month: str
    dividend_net_inr: float | None = None
    realized_gain_inr: float
    total_cash_distribution_inr: float | None = None
    dividend_rows_count: int = Field(ge=0)
    status: Literal["REPORTED", "ZERO_CONFIRMED", "UNAVAILABLE"]
    note: str


class HoldingIncomeRow(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    symbol: str
    sector: str
    dividend_net_inr: float | None = None
    realized_gain_inr: float
    dividend_rows_count: int = Field(ge=0)
    status: Literal["REPORTED", "ZERO_CONFIRMED", "UNAVAILABLE"]


class IncomeSummary(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    availability_status: Literal["AVAILABLE", "ZERO_CONFIRMED", "UNAVAILABLE"]
    unavailable_reason: str | None = None
    total_dividends_inr: float | None = None
    total_realized_gains_inr: float
    double_count_prevented: bool = True
    entitlement_note: str
    source_rows: tuple[DividendSourceRow, ...] = ()
    by_month: tuple[MonthlyIncomeRow, ...] = ()
    by_holding: tuple[HoldingIncomeRow, ...] = ()
    reconciled_to_source_rows: bool


class NetWorthReport(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: str = SCHEMA_VERSION
    report_id: str
    mode: Literal["success", "failure"]
    partition: str
    universe_id: str
    as_of_date: date
    start_date: date
    end_date: date
    available_dates: tuple[date, ...]
    available_range_presets: tuple[str, ...] = ("1W", "1M", "3M", "ALL")
    series: tuple[NetWorthDayPoint, ...]
    selected_holdings: tuple[HoldingSnapshot, ...]
    current_equity_inr: float
    current_cash_inr: float
    current_invested_inr: float
    period_change_inr: float
    period_change_pct: float
    prior_comparison: PriorWindowComparison
    velocity_supported: bool
    momentum_supported: bool
    flow: NetWorthFlow
    income: IncomeSummary
    warnings: tuple[str, ...] = ()


def _trading_dates(start: date, end: date) -> list[date]:
    days: list[date] = []
    cur = start
    while cur <= end:
        if cur.weekday() < 5:
            days.append(cur)
        cur += timedelta(days=1)
    return days


def _round2(value: float) -> float:
    return round(value, 2)


def _build_flow(
    *,
    as_of_date: date,
    cash_inr: float,
    holdings: tuple[HoldingSnapshot, ...],
) -> NetWorthFlow:
    invested_inr = _round2(sum(h.market_value_inr for h in holdings))
    cash_val = _round2(cash_inr)
    total_assets = _round2(invested_inr + cash_val)
    total_liabilities = 0.0
    net_worth = _round2(total_assets - total_liabilities)

    ribbons: list[FlowRibbon] = []
    sector_amounts: dict[str, float] = defaultdict(float)
    sector_members: dict[str, list[str]] = defaultdict(list)

    for h in sorted(holdings, key=lambda item: (-item.market_value_inr, item.symbol)):
        amt = _round2(h.market_value_inr)
        weight = (amt / total_assets) if total_assets > 0 else 0.0
        ribbons.append(
            FlowRibbon(
                ribbon_id=f"holding:{h.symbol}",
                symbol=h.symbol,
                label=h.symbol,
                category="EQUITY",
                sector=h.sector,
                amount_inr=amt,
                weight_of_total=round(weight, 6),
                stage_holding_to_sector_inr=amt,
                stage_sector_to_total_inr=amt,
                stage_total_to_net_worth_inr=amt,
            )
        )
        sector_amounts[h.sector] += amt
        sector_members[h.sector].append(h.symbol)

    cash_weight = (cash_val / total_assets) if total_assets > 0 else 0.0
    ribbons.append(
        FlowRibbon(
            ribbon_id="cash:CASH",
            symbol="CASH",
            label="Cash Reserve",
            category="CASH",
            sector="Cash",
            amount_inr=cash_val,
            weight_of_total=round(cash_weight, 6),
            stage_holding_to_sector_inr=cash_val,
            stage_sector_to_total_inr=cash_val,
            stage_total_to_net_worth_inr=cash_val,
        )
    )
    sector_amounts["Cash"] += cash_val
    sector_members["Cash"].append("CASH")

    sector_totals = tuple(
        SectorFlowTotal(
            sector=sec,
            amount_inr=_round2(amt),
            weight_of_total=round((amt / total_assets) if total_assets > 0 else 0.0, 6),
            member_symbols=tuple(sector_members[sec]),
        )
        for sec, amt in sorted(sector_amounts.items(), key=lambda kv: (-kv[1], kv[0]))
    )

    ribbon_sum = _round2(sum(r.amount_inr for r in ribbons))
    sector_sum = _round2(sum(s.amount_inr for s in sector_totals))
    diff = _round2(max(abs(ribbon_sum - net_worth), abs(sector_sum - net_worth)))

    return NetWorthFlow(
        as_of_date=as_of_date,
        total_assets_inr=total_assets,
        total_liabilities_inr=total_liabilities,
        net_worth_inr=net_worth,
        cash_inr=cash_val,
        invested_inr=invested_inr,
        reconciled=diff <= RECONCILIATION_TOLERANCE_INR,
        reconciliation_diff_inr=diff,
        ribbons=tuple(ribbons),
        sector_totals=sector_totals,
    )


def _compute_indicators(series: list[NetWorthDayPoint]) -> tuple[tuple[NetWorthDayPoint, ...], bool, bool]:
    out: list[NetWorthDayPoint] = []
    vel_any = False
    mom_any = False
    for idx, pt in enumerate(series):
        velocity: float | None = None
        momentum: float | None = None
        if idx >= VELOCITY_WINDOW_SESSIONS:
            prev = series[idx - VELOCITY_WINDOW_SESSIONS]
            velocity = _round2((pt.equity_inr - prev.equity_inr) / VELOCITY_WINDOW_SESSIONS)
            vel_any = True
        if idx >= MOMENTUM_WINDOW_SESSIONS:
            base = series[idx - MOMENTUM_WINDOW_SESSIONS]
            if base.equity_inr > 0:
                momentum = round((pt.equity_inr / base.equity_inr - 1.0) * 100.0, 3)
                mom_any = True
        out.append(
            pt.model_copy(
                update={
                    "velocity_inr_per_day": velocity,
                    "momentum_pct": momentum,
                }
            )
        )
    return tuple(out), vel_any, mom_any


def _compute_prior_comparison(
    full_series: list[NetWorthDayPoint],
    sliced: tuple[NetWorthDayPoint, ...],
) -> PriorWindowComparison:
    cur_start = sliced[0].session_date
    cur_end = sliced[-1].session_date
    cur_start_eq = sliced[0].equity_inr
    cur_end_eq = sliced[-1].equity_inr
    cur_chg_inr = _round2(cur_end_eq - cur_start_eq)
    cur_chg_pct = round(((cur_end_eq / cur_start_eq) - 1.0) * 100.0, 3) if cur_start_eq > 0 else 0.0

    # Find prior non-overlapping window of the same length in full_series strictly before cur_start.
    idx_start = next(i for i, p in enumerate(full_series) if p.session_date == cur_start)
    win_len = len(sliced)
    if win_len < MIN_PRIOR_WINDOW_SESSIONS or idx_start < win_len:
        return PriorWindowComparison(
            window_label=f"{win_len} sessions",
            current_start=cur_start,
            current_end=cur_end,
            current_start_equity_inr=cur_start_eq,
            current_end_equity_inr=cur_end_eq,
            current_change_inr=cur_chg_inr,
            current_change_pct=cur_chg_pct,
            supported=False,
            note=(
                f"Prior-window comparison unavailable: need at least {win_len} prior "
                f"sessions before {cur_start.isoformat()} (have {idx_start})."
            ),
        )

    prior_slice = full_series[idx_start - win_len : idx_start]
    p_start = prior_slice[0].session_date
    p_end = prior_slice[-1].session_date
    p_chg_inr = _round2(prior_slice[-1].equity_inr - prior_slice[0].equity_inr)
    p_chg_pct = (
        round(((prior_slice[-1].equity_inr / prior_slice[0].equity_inr) - 1.0) * 100.0, 3)
        if prior_slice[0].equity_inr > 0
        else 0.0
    )
    return PriorWindowComparison(
        window_label=f"{win_len} sessions",
        current_start=cur_start,
        current_end=cur_end,
        current_start_equity_inr=cur_start_eq,
        current_end_equity_inr=cur_end_eq,
        current_change_inr=cur_chg_inr,
        current_change_pct=cur_chg_pct,
        prior_start=p_start,
        prior_end=p_end,
        prior_change_inr=p_chg_inr,
        prior_change_pct=p_chg_pct,
        delta_change_inr=_round2(cur_chg_inr - p_chg_inr),
        delta_change_pct=round(cur_chg_pct - p_chg_pct, 3),
        supported=True,
        note="Compared against the immediately preceding non-overlapping session window.",
    )


def _generate_success_data() -> tuple[
    list[NetWorthDayPoint],
    list[DividendSourceRow],
    dict[str, float],
    dict[str, float],
    dict[str, str],
]:
    """Build deterministic 90-session synthetic equity history with staggered entry."""
    dates = _trading_dates(date(2022, 8, 19), date(2022, 12, 30))
    # RELIANCE is intentionally NOT held before 2022-11-01 to verify causal holding slicing.
    reliance_entry = date(2022, 11, 1)

    sectors = {
        "INFY": "IT",
        "TCS": "IT",
        "HDFCBANK": "Financials",
        "RELIANCE": "Energy",
    }

    series: list[NetWorthDayPoint] = []
    for i, d in enumerate(dates):
        infy_px = _round2(1520.0 + 1.45 * i + 28.0 * math.sin(i / 6.5))
        tcs_px = _round2(3310.0 + 1.90 * i + 35.0 * math.cos(i / 7.5))
        hdfc_px = _round2(1460.0 + 1.65 * i + 24.0 * math.sin(i / 5.0 + 0.8))
        rel_px = _round2(2490.0 + 2.10 * i + 30.0 * math.cos(i / 6.0 + 0.4))

        raw_positions: list[tuple[str, str, int, float]] = [
            ("INFY", sectors["INFY"], 18, infy_px),
            ("TCS", sectors["TCS"], 8, tcs_px),
            ("HDFCBANK", sectors["HDFCBANK"], 16, hdfc_px),
        ]
        cash_inr = 26450.0 + 42.0 * i
        if d >= reliance_entry:
            raw_positions.append(("RELIANCE", sectors["RELIANCE"], 6, rel_px))
            cash_inr -= 15200.0  # Funded purchase from cash reserve

        # Credit dividend payouts on/after ex-date entitlement
        if d >= date(2022, 9, 15):
            cash_inr += 267.30
        if d >= date(2022, 10, 20):
            cash_inr += 144.00
        if d >= date(2022, 12, 12):
            cash_inr += 216.00

        cash_inr = _round2(cash_inr)
        holdings_inr = _round2(sum(qty * px for _, _, qty, px in raw_positions))
        equity_inr = _round2(cash_inr + holdings_inr)

        holdings = tuple(
            HoldingSnapshot(
                symbol=sym,
                sector=sec,
                quantity=qty,
                market_price_inr=px,
                market_value_inr=_round2(qty * px),
                weight=round((_round2(qty * px) / equity_inr) if equity_inr > 0 else 0.0, 6),
                as_of_date=d,
            )
            for sym, sec, qty, px in raw_positions
        )
        series.append(
            NetWorthDayPoint(
                session_date=d,
                equity_inr=equity_inr,
                cash_inr=cash_inr,
                holdings_inr=holdings_inr,
                holdings=holdings,
            )
        )

    # Immutable dividend source rows (2022-08 and 2022-11 intentionally have zero confirmed dividends).
    source_rows = [
        DividendSourceRow(
            distribution_id="DIV-2022-09-INFY-01",
            session_date=date(2022, 9, 15),
            year_month="2022-09",
            symbol="INFY",
            sector="IT",
            shares_entitled=18,
            dividend_per_share_inr=16.50,
            gross_amount_inr=297.00,
            withholding_inr=29.70,
            net_amount_inr=267.30,
            entitlement_policy="ex-date close entitlement; credited once, no price double-count",
            source_ref="SYNTHETIC:ledger/dividends/2022-09#INFY",
        ),
        DividendSourceRow(
            distribution_id="DIV-2022-10-TCS-01",
            session_date=date(2022, 10, 20),
            year_month="2022-10",
            symbol="TCS",
            sector="IT",
            shares_entitled=8,
            dividend_per_share_inr=20.00,
            gross_amount_inr=160.00,
            withholding_inr=16.00,
            net_amount_inr=144.00,
            entitlement_policy="ex-date close entitlement; credited once, no price double-count",
            source_ref="SYNTHETIC:ledger/dividends/2022-10#TCS",
        ),
        DividendSourceRow(
            distribution_id="DIV-2022-12-HDFCBANK-01",
            session_date=date(2022, 12, 12),
            year_month="2022-12",
            symbol="HDFCBANK",
            sector="Financials",
            shares_entitled=16,
            dividend_per_share_inr=15.00,
            gross_amount_inr=240.00,
            withholding_inr=24.00,
            net_amount_inr=216.00,
            entitlement_policy="ex-date close entitlement; credited once, no price double-count",
            source_ref="SYNTHETIC:ledger/dividends/2022-12#HDFCBANK",
        ),
    ]

    # Realized trade gains are tracked STRICTLY separately from dividend income.
    realized_by_month = {
        "2022-08": 0.00,
        "2022-09": 845.50,
        "2022-10": 0.00,
        "2022-11": -312.25,
        "2022-12": 1120.00,
    }
    realized_by_holding = {
        "INFY": 845.50,
        "TCS": 0.00,
        "HDFCBANK": -312.25,
        "RELIANCE": 1120.00,
    }
    return series, source_rows, realized_by_month, realized_by_holding, sectors


def _generate_failure_data() -> tuple[
    list[NetWorthDayPoint],
    list[DividendSourceRow],
    dict[str, float],
    dict[str, float],
    dict[str, str],
]:
    """Build deterministic short-history fixture with unavailable dividend feed."""
    dates = _trading_dates(date(2022, 12, 16), date(2022, 12, 30))  # ~11 sessions
    sectors = {"INFY": "IT", "HDFCBANK": "Financials"}

    series: list[NetWorthDayPoint] = []
    for i, d in enumerate(dates):
        infy_px = _round2(1500.0 - 3.5 * i)
        hdfc_px = _round2(1480.0 - 2.0 * i)
        cash_inr = 32000.0
        holdings_inr = _round2(12 * infy_px + 10 * hdfc_px)
        equity_inr = _round2(cash_inr + holdings_inr)
        holdings = (
            HoldingSnapshot(
                symbol="INFY",
                sector="IT",
                quantity=12,
                market_price_inr=infy_px,
                market_value_inr=_round2(12 * infy_px),
                weight=round(_round2(12 * infy_px) / equity_inr, 6),
                as_of_date=d,
            ),
            HoldingSnapshot(
                symbol="HDFCBANK",
                sector="Financials",
                quantity=10,
                market_price_inr=hdfc_px,
                market_value_inr=_round2(10 * hdfc_px),
                weight=round(_round2(10 * hdfc_px) / equity_inr, 6),
                as_of_date=d,
            ),
        )
        series.append(
            NetWorthDayPoint(
                session_date=d,
                equity_inr=equity_inr,
                cash_inr=cash_inr,
                holdings_inr=holdings_inr,
                holdings=holdings,
            )
        )

    return series, [], {"2022-12": -240.00}, {"INFY": -240.00, "HDFCBANK": 0.00}, sectors


def _build_income_summary(
    *,
    mode: Literal["success", "failure"],
    sliced_months: list[str],
    visible_symbols: set[str],
    all_source_rows: list[DividendSourceRow],
    as_of_date: date,
    start_date: date,
    realized_by_month: dict[str, float],
    realized_by_holding: dict[str, float],
    sectors: dict[str, str],
) -> IncomeSummary:
    if mode == "failure":
        by_month = tuple(
            MonthlyIncomeRow(
                year_month=ym,
                dividend_net_inr=None,
                realized_gain_inr=_round2(realized_by_month.get(ym, 0.0)),
                total_cash_distribution_inr=None,
                dividend_rows_count=0,
                status="UNAVAILABLE",
                note="Corporate-action dividend feed unavailable; not reported as zero.",
            )
            for ym in sliced_months
        )
        by_holding = tuple(
            HoldingIncomeRow(
                symbol=sym,
                sector=sectors[sym],
                dividend_net_inr=None,
                realized_gain_inr=_round2(realized_by_holding.get(sym, 0.0)),
                dividend_rows_count=0,
                status="UNAVAILABLE",
            )
            for sym in sorted(visible_symbols)
        )
        return IncomeSummary(
            availability_status="UNAVAILABLE",
            unavailable_reason=(
                "Dividend distribution feed is missing for this fixture window; "
                "value is shown as Unavailable (null) rather than ₹0.00."
            ),
            total_dividends_inr=None,
            total_realized_gains_inr=_round2(sum(r.realized_gain_inr for r in by_month)),
            double_count_prevented=True,
            entitlement_note="Unadjusted cash prices only; no dividends assumed when feed is absent.",
            source_rows=(),
            by_month=by_month,
            by_holding=by_holding,
            reconciled_to_source_rows=True,
        )

    # Strictly filter source rows to [start_date, as_of_date] so future dividends never leak.
    visible_rows = tuple(
        row for row in all_source_rows if start_date <= row.session_date <= as_of_date
    )
    month_rows_map: dict[str, list[DividendSourceRow]] = defaultdict(list)
    holding_rows_map: dict[str, list[DividendSourceRow]] = defaultdict(list)
    for row in visible_rows:
        month_rows_map[row.year_month].append(row)
        holding_rows_map[row.symbol].append(row)

    by_month_list: list[MonthlyIncomeRow] = []
    for ym in sliced_months:
        rows = month_rows_map.get(ym, [])
        div_sum = _round2(sum(r.net_amount_inr for r in rows))
        rg = _round2(realized_by_month.get(ym, 0.0))
        if rows:
            status: Literal["REPORTED", "ZERO_CONFIRMED", "UNAVAILABLE"] = "REPORTED"
            note = f"{len(rows)} dividend distribution row(s) reconciled to source."
        else:
            status = "ZERO_CONFIRMED"
            note = "Confirmed zero dividend distributions in this month."
        by_month_list.append(
            MonthlyIncomeRow(
                year_month=ym,
                dividend_net_inr=div_sum,
                realized_gain_inr=rg,
                total_cash_distribution_inr=div_sum,
                dividend_rows_count=len(rows),
                status=status,
                note=note,
            )
        )

    holding_symbols = sorted(visible_symbols | set(holding_rows_map.keys()))
    by_holding_list: list[HoldingIncomeRow] = []
    for sym in holding_symbols:
        rows = holding_rows_map.get(sym, [])
        div_sum = _round2(sum(r.net_amount_inr for r in rows))
        by_holding_list.append(
            HoldingIncomeRow(
                symbol=sym,
                sector=sectors.get(sym, "Other"),
                dividend_net_inr=div_sum,
                realized_gain_inr=_round2(realized_by_holding.get(sym, 0.0)),
                dividend_rows_count=len(rows),
                status="REPORTED" if rows else "ZERO_CONFIRMED",
            )
        )

    total_div = _round2(sum(r.net_amount_inr for r in visible_rows))
    month_div_sum = _round2(sum((m.dividend_net_inr or 0.0) for m in by_month_list))
    holding_div_sum = _round2(sum((h.dividend_net_inr or 0.0) for h in by_holding_list))
    reconciled = (
        abs(total_div - month_div_sum) <= RECONCILIATION_TOLERANCE_INR
        and abs(total_div - holding_div_sum) <= RECONCILIATION_TOLERANCE_INR
    )

    return IncomeSummary(
        availability_status="AVAILABLE" if visible_rows else "ZERO_CONFIRMED",
        unavailable_reason=None,
        total_dividends_inr=total_div,
        total_realized_gains_inr=_round2(sum(m.realized_gain_inr for m in by_month_list)),
        double_count_prevented=True,
        entitlement_note=(
            "Dividends credited once on ex-date close entitlement and excluded from "
            "realized trade gains to prevent double counting."
        ),
        source_rows=visible_rows,
        by_month=tuple(by_month_list),
        by_holding=tuple(by_holding_list),
        reconciled_to_source_rows=reconciled,
    )


def build_net_worth_report(
    mode: Literal["success", "failure"] = "success",
    *,
    start_date: date | None = None,
    as_of_date: date | None = None,
) -> NetWorthReport:
    """Build a causally sliced NetWorthReport for the requested fixture mode and dates."""
    if mode == "success":
        full_series, source_rows, realized_by_month, realized_by_holding, sectors = (
            _generate_success_data()
        )
        report_id = "fx-str-021-net-worth-success"
        warnings: list[str] = [
            "SYNTHETIC fixture: figures are deterministic development illustrations, not live advice.",
            "No debt or margin leverage: Total Assets equal Net Worth.",
        ]
    elif mode == "failure":
        full_series, source_rows, realized_by_month, realized_by_holding, sectors = (
            _generate_failure_data()
        )
        report_id = "fx-str-021-net-worth-failure"
        warnings = [
            "SYNTHETIC degraded fixture: short history disables prior-window comparison and momentum.",
            "Dividend feed unavailable: income is reported as UNAVAILABLE (distinct from ₹0.00).",
        ]
    else:
        raise InvalidConfigError(f"Unsupported net worth fixture mode: {mode!r}")

    available_dates = tuple(pt.session_date for pt in full_series)
    min_date, max_date = available_dates[0], available_dates[-1]

    eff_as_of = as_of_date or max_date
    eff_start = start_date or min_date

    if eff_as_of > max_date:
        raise InvalidConfigError(
            f"as_of_date {eff_as_of.isoformat()} exceeds permitted fixture end {max_date.isoformat()}."
        )
    if eff_start < min_date:
        raise InvalidConfigError(
            f"start_date {eff_start.isoformat()} precedes fixture start {min_date.isoformat()}."
        )
    if eff_start > eff_as_of:
        raise InvalidConfigError(
            f"start_date {eff_start.isoformat()} cannot be after as_of_date {eff_as_of.isoformat()}."
        )

    raw_sliced = [pt for pt in full_series if eff_start <= pt.session_date <= eff_as_of]
    if not raw_sliced:
        raise InvalidConfigError("No sessions found inside the requested date range.")

    sliced_series, vel_supported, mom_supported = _compute_indicators(raw_sliced)
    latest = sliced_series[-1]
    first = sliced_series[0]
    period_chg_inr = _round2(latest.equity_inr - first.equity_inr)
    period_chg_pct = (
        round(((latest.equity_inr / first.equity_inr) - 1.0) * 100.0, 3)
        if first.equity_inr > 0
        else 0.0
    )

    prior_cmp = _compute_prior_comparison(full_series, sliced_series)
    flow = _build_flow(
        as_of_date=latest.session_date,
        cash_inr=latest.cash_inr,
        holdings=latest.holdings,
    )

    sliced_months = sorted({pt.session_date.strftime("%Y-%m") for pt in sliced_series})
    visible_symbols = {h.symbol for h in latest.holdings}
    income = _build_income_summary(
        mode=mode,
        sliced_months=sliced_months,
        visible_symbols=visible_symbols,
        all_source_rows=source_rows,
        as_of_date=latest.session_date,
        start_date=first.session_date,
        realized_by_month=realized_by_month,
        realized_by_holding=realized_by_holding,
        sectors=sectors,
    )

    return NetWorthReport(
        report_id=report_id,
        mode=mode,
        partition="SYNTHETIC",
        universe_id="NIFTY50-DEV-2022-12-30",
        as_of_date=latest.session_date,
        start_date=first.session_date,
        end_date=latest.session_date,
        available_dates=available_dates,
        series=sliced_series,
        selected_holdings=latest.holdings,
        current_equity_inr=latest.equity_inr,
        current_cash_inr=latest.cash_inr,
        current_invested_inr=latest.holdings_inr,
        period_change_inr=period_chg_inr,
        period_change_pct=period_chg_pct,
        prior_comparison=prior_cmp,
        velocity_supported=vel_supported,
        momentum_supported=mom_supported,
        flow=flow,
        income=income,
        warnings=tuple(warnings),
    )


def build_net_worth_success_fixture(
    *, start_date: date | None = None, as_of_date: date | None = None
) -> NetWorthReport:
    return build_net_worth_report("success", start_date=start_date, as_of_date=as_of_date)


def build_net_worth_failure_fixture(
    *, start_date: date | None = None, as_of_date: date | None = None
) -> NetWorthReport:
    return build_net_worth_report("failure", start_date=start_date, as_of_date=as_of_date)


def save_net_worth_report(
    report: NetWorthReport,
    directory: Path | str = DEFAULT_NET_WORTH_DIR,
) -> Path:
    out_dir = Path(directory)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{report.report_id}.json"
    path.write_text(json.dumps(report.model_dump(mode="json"), indent=2) + "\n", encoding="utf-8")
    return path
