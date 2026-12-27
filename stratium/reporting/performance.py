"""E0 (passive NIFTY50) vs E1 (five-factor portfolio) performance report (STR-006).

Handles:
- Identical aligned benchmark dates & minimum 2-year window enforcement for full comparisons.
- Complete vs partial/incomplete months, zero-trade months, and realized sales reconciliation.
- Drawdown peak, trough, and recovery tracing (unrecovered declines preserve recovery_date=None).
- Undefined ratios (Sharpe, win rate, profit factor) returned safely as None.
- CSV/JSON export generated from the exact same report object served to the UI.
"""

from __future__ import annotations

import calendar
import csv
import io
import math
from collections import defaultdict
from datetime import date

from pydantic import BaseModel, ConfigDict, Field

from stratium import SCHEMA_VERSION
from stratium.core.errors import InvalidConfigError
from stratium.data.cache import MarketBar
from stratium.portfolio.replay import EquityCurvePoint, PortfolioFill, PortfolioReplayResult

DEFAULT_MONTHLY_TARGET = 0.01  # 1.0% illustrative monthly hurdle
MIN_COMPARISON_DAYS = 720  # ~2 calendar years


class ComparisonCurvePoint(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    session_date: date
    strategy_equity_inr: float
    benchmark_equity_inr: float
    strategy_drawdown: float
    benchmark_drawdown: float
    peak_equity_inr: float


class DrawdownEpisode(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    peak_date: date
    peak_equity_inr: float
    trough_date: date
    trough_equity_inr: float
    recovery_date: date | None = None
    max_drawdown: float
    recovered: bool


class MonthlyPerformanceRow(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    year_month: str
    sessions: int = Field(ge=1)
    is_complete_month: bool
    start_equity_inr: float
    end_equity_inr: float
    net_pnl_inr: float
    strategy_return: float
    benchmark_return: float
    excess_return: float
    target_return: float
    target_hit: bool
    buy_fills: int = Field(ge=0)
    realized_sales: int = Field(ge=0)
    costs_inr: float = Field(ge=0.0)


class AnnualPerformanceRow(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    year: int
    months_count: int = Field(ge=1)
    complete_months: int = Field(ge=0)
    strategy_return: float
    benchmark_return: float
    excess_return: float
    target_hits: int = Field(ge=0)
    realized_sales: int = Field(ge=0)
    costs_inr: float = Field(ge=0.0)
    max_drawdown: float


class E0E1ComparisonReport(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: str = SCHEMA_VERSION
    report_name: str
    universe_id: str
    start_date: date
    end_date: date
    aligned_sessions: int = Field(ge=1)
    meets_two_year_minimum: bool
    starting_cash_inr: float
    e1_ending_equity_inr: float
    e0_ending_equity_inr: float
    e1_total_return: float
    e0_total_return: float
    excess_total_return: float
    total_costs_inr: float
    total_fills: int = Field(ge=0)
    realized_sales: int = Field(ge=0)
    win_rate: float | None = None
    profit_factor: float | None = None
    sharpe_ratio: float | None = None
    target_return_monthly: float
    target_hits: int = Field(ge=0)
    total_months: int = Field(ge=0)
    cash_reconciled: bool
    benchmark_dates_aligned: bool
    drawdown_episode: DrawdownEpisode
    monthly_rows: tuple[MonthlyPerformanceRow, ...]
    annual_rows: tuple[AnnualPerformanceRow, ...]
    equity_curve: tuple[ComparisonCurvePoint, ...]
    fills: tuple[PortfolioFill, ...]


def _compute_drawdown_episode(points: list[ComparisonCurvePoint]) -> DrawdownEpisode:
    peak_eq = points[0].strategy_equity_inr
    peak_date = points[0].session_date
    best_dd = 0.0
    best_peak_eq = peak_eq
    best_peak_date = peak_date
    best_trough_eq = peak_eq
    best_trough_date = peak_date

    for pt in points:
        if pt.strategy_equity_inr > peak_eq:
            peak_eq = pt.strategy_equity_inr
            peak_date = pt.session_date
        dd = (peak_eq - pt.strategy_equity_inr) / peak_eq if peak_eq > 0 else 0.0
        if dd > best_dd:
            best_dd = dd
            best_peak_eq = peak_eq
            best_peak_date = peak_date
            best_trough_eq = pt.strategy_equity_inr
            best_trough_date = pt.session_date

    recovery_date: date | None = None
    if best_dd > 0:
        for pt in points:
            if pt.session_date > best_trough_date and pt.strategy_equity_inr >= best_peak_eq:
                recovery_date = pt.session_date
                break

    return DrawdownEpisode(
        peak_date=best_peak_date,
        peak_equity_inr=round(best_peak_eq, 2),
        trough_date=best_trough_date,
        trough_equity_inr=round(best_trough_eq, 2),
        recovery_date=recovery_date,
        max_drawdown=round(best_dd, 6),
        recovered=best_dd == 0 or recovery_date is not None,
    )


def _compute_trade_ratios(fills: tuple[PortfolioFill, ...]) -> tuple[float | None, float | None]:
    """Compute FIFO realized trade win rate and profit factor; return None when undefined."""
    lots: dict[str, list[tuple[int, float]]] = defaultdict(list)
    wins = 0
    losses = 0
    gross_win = 0.0
    gross_loss = 0.0

    for f in sorted(fills, key=lambda x: (x.execution_date, x.fill_id)):
        if f.side == "BUY":
            unit_cost = f.price_inr + (f.cost_inr / f.quantity)
            lots[f.symbol].append((f.quantity, unit_cost))
        else:
            rem = f.quantity
            sell_net_per_share = f.price_inr - (f.cost_inr / f.quantity)
            trade_pnl = 0.0
            while rem > 0 and lots[f.symbol]:
                lot_qty, lot_cost = lots[f.symbol][0]
                take = min(rem, lot_qty)
                trade_pnl += (sell_net_per_share - lot_cost) * take
                if take == lot_qty:
                    lots[f.symbol].pop(0)
                else:
                    lots[f.symbol][0] = (lot_qty - take, lot_cost)
                rem -= take
            if trade_pnl > 0:
                wins += 1
                gross_win += trade_pnl
            elif trade_pnl < 0:
                losses += 1
                gross_loss += abs(trade_pnl)

    total_closed = wins + losses
    win_rate = round(wins / total_closed, 4) if total_closed > 0 else None
    profit_factor = round(gross_win / gross_loss, 4) if gross_loss > 0 else None
    return win_rate, profit_factor


def _compute_sharpe(points: list[ComparisonCurvePoint]) -> float | None:
    if len(points) < 3:
        return None
    rets = []
    for i in range(1, len(points)):
        prev_eq = points[i - 1].strategy_equity_inr
        if prev_eq > 0:
            rets.append((points[i].strategy_equity_inr - prev_eq) / prev_eq)
    if len(rets) < 2:
        return None
    mean = sum(rets) / len(rets)
    var = sum((r - mean) ** 2 for r in rets) / (len(rets) - 1)
    std = math.sqrt(var)
    if std <= 1e-12:
        return None
    return round((mean / std) * math.sqrt(252.0), 4)


def _is_complete_month(month_dates: list[date]) -> bool:
    """Heuristic: a calendar month is complete if coverage spans from <= day 5 to >= last_day - 4."""
    if not month_dates:
        return False
    y, m = month_dates[0].year, month_dates[0].month
    last_day = calendar.monthrange(y, m)[1]
    return min(d.day for d in month_dates) <= 5 and max(d.day for d in month_dates) >= last_day - 4


def build_e0_e1_report(
    replay: PortfolioReplayResult,
    benchmark_bars: list[MarketBar],
    *,
    report_name: str = "E1 Five-Factor vs E0 NIFTY50",
    monthly_target: float = DEFAULT_MONTHLY_TARGET,
    require_two_years: bool = False,
) -> E0E1ComparisonReport:
    """Build a reconciled E0 vs E1 comparison report from a replay and NIFTY50 bars."""
    if not replay.equity_curve:
        raise InvalidConfigError("Replay result has no equity_curve points to compare.")

    bench_map = {b.session_date: b.close for b in benchmark_bars}
    aligned: list[tuple[EquityCurvePoint, float]] = [
        (pt, bench_map[pt.session_date])
        for pt in replay.equity_curve
        if pt.session_date in bench_map
    ]
    if not aligned:
        raise InvalidConfigError("No overlapping dates between replay equity curve and benchmark.")

    dates_aligned = len(aligned) == len(replay.equity_curve)
    span_days = (aligned[-1][0].session_date - aligned[0][0].session_date).days
    meets_two_years = span_days >= MIN_COMPARISON_DAYS
    if require_two_years and not meets_two_years:
        raise InvalidConfigError(
            f"Comparison window spans {span_days} days; minimum {MIN_COMPARISON_DAYS} days (2 years) required."
        )

    bench_start = aligned[0][1]
    start_cash = replay.starting_cash_inr
    bench_peak = start_cash
    curve: list[ComparisonCurvePoint] = []
    for pt, b_close in aligned:
        b_eq = start_cash * (b_close / bench_start)
        if b_eq > bench_peak:
            bench_peak = b_eq
        b_dd = (bench_peak - b_eq) / bench_peak if bench_peak > 0 else 0.0
        curve.append(
            ComparisonCurvePoint(
                session_date=pt.session_date,
                strategy_equity_inr=round(pt.equity_inr, 2),
                benchmark_equity_inr=round(b_eq, 2),
                strategy_drawdown=round(pt.drawdown, 6),
                benchmark_drawdown=round(b_dd, 6),
                peak_equity_inr=round(pt.peak_equity_inr, 2),
            )
        )

    # Group fills by YYYY-MM
    fills_by_month: dict[str, list[PortfolioFill]] = defaultdict(list)
    for f in replay.fills:
        fills_by_month[f.execution_date.strftime("%Y-%m")].append(f)

    # Group curve points by YYYY-MM
    pts_by_month: dict[str, list[ComparisonCurvePoint]] = defaultdict(list)
    for pt in curve:
        pts_by_month[pt.session_date.strftime("%Y-%m")].append(pt)

    monthly_rows: list[MonthlyPerformanceRow] = []
    prev_strat_eq = start_cash
    prev_bench_eq = start_cash
    for ym in sorted(pts_by_month):
        m_pts = pts_by_month[ym]
        m_fills = fills_by_month.get(ym, [])
        end_strat = m_pts[-1].strategy_equity_inr
        end_bench = m_pts[-1].benchmark_equity_inr
        strat_ret = (end_strat - prev_strat_eq) / prev_strat_eq if prev_strat_eq > 0 else 0.0
        bench_ret = (end_bench - prev_bench_eq) / prev_bench_eq if prev_bench_eq > 0 else 0.0
        monthly_rows.append(
            MonthlyPerformanceRow(
                year_month=ym,
                sessions=len(m_pts),
                is_complete_month=_is_complete_month([p.session_date for p in m_pts]),
                start_equity_inr=round(prev_strat_eq, 2),
                end_equity_inr=round(end_strat, 2),
                net_pnl_inr=round(end_strat - prev_strat_eq, 2),
                strategy_return=round(strat_ret, 6),
                benchmark_return=round(bench_ret, 6),
                excess_return=round(strat_ret - bench_ret, 6),
                target_return=monthly_target,
                target_hit=strat_ret >= monthly_target,
                buy_fills=sum(1 for f in m_fills if f.side == "BUY"),
                realized_sales=sum(1 for f in m_fills if f.side == "SELL"),
                costs_inr=round(sum(f.cost_inr for f in m_fills), 2),
            )
        )
        prev_strat_eq = end_strat
        prev_bench_eq = end_bench

    # Annual aggregation
    months_by_year: dict[int, list[MonthlyPerformanceRow]] = defaultdict(list)
    pts_by_year: dict[int, list[ComparisonCurvePoint]] = defaultdict(list)
    for row in monthly_rows:
        months_by_year[int(row.year_month[:4])].append(row)
    for pt in curve:
        pts_by_year[pt.session_date.year].append(pt)

    annual_rows: list[AnnualPerformanceRow] = []
    for yr in sorted(months_by_year):
        m_list = months_by_year[yr]
        strat_comp = 1.0
        bench_comp = 1.0
        for r in m_list:
            strat_comp *= 1.0 + r.strategy_return
            bench_comp *= 1.0 + r.benchmark_return
        s_ret = strat_comp - 1.0
        b_ret = bench_comp - 1.0
        yr_dd = max(p.strategy_drawdown for p in pts_by_year[yr])
        annual_rows.append(
            AnnualPerformanceRow(
                year=yr,
                months_count=len(m_list),
                complete_months=sum(1 for r in m_list if r.is_complete_month),
                strategy_return=round(s_ret, 6),
                benchmark_return=round(b_ret, 6),
                excess_return=round(s_ret - b_ret, 6),
                target_hits=sum(1 for r in m_list if r.target_hit),
                realized_sales=sum(r.realized_sales for r in m_list),
                costs_inr=round(sum(r.costs_inr for r in m_list), 2),
                max_drawdown=round(yr_dd, 6),
            )
        )

    e1_end = curve[-1].strategy_equity_inr
    e0_end = curve[-1].benchmark_equity_inr
    e1_ret = (e1_end - start_cash) / start_cash if start_cash > 0 else 0.0
    e0_ret = (e0_end - start_cash) / start_cash if start_cash > 0 else 0.0
    win_rate, profit_factor = _compute_trade_ratios(replay.fills)
    sharpe = _compute_sharpe(curve)
    episode = _compute_drawdown_episode(curve)

    return E0E1ComparisonReport(
        report_name=report_name,
        universe_id=replay.universe_id,
        start_date=curve[0].session_date,
        end_date=curve[-1].session_date,
        aligned_sessions=len(curve),
        meets_two_year_minimum=meets_two_years,
        starting_cash_inr=round(start_cash, 2),
        e1_ending_equity_inr=round(e1_end, 2),
        e0_ending_equity_inr=round(e0_end, 2),
        e1_total_return=round(e1_ret, 6),
        e0_total_return=round(e0_ret, 6),
        excess_total_return=round(e1_ret - e0_ret, 6),
        total_costs_inr=round(replay.total_costs_inr, 2),
        total_fills=len(replay.fills),
        realized_sales=sum(1 for f in replay.fills if f.side == "SELL"),
        win_rate=win_rate,
        profit_factor=profit_factor,
        sharpe_ratio=sharpe,
        target_return_monthly=monthly_target,
        target_hits=sum(1 for r in monthly_rows if r.target_hit),
        total_months=len(monthly_rows),
        cash_reconciled=replay.cash_reconciled,
        benchmark_dates_aligned=dates_aligned,
        drawdown_episode=episode,
        monthly_rows=tuple(monthly_rows),
        annual_rows=tuple(annual_rows),
        equity_curve=tuple(curve),
        fills=replay.fills,
    )


def build_performance_fixture_report() -> E0E1ComparisonReport:
    """Deterministic fixture covering complete month, no-trade month, and unrecovered 9% decline.

    SPEC minimum acceptance suite: fall from ₹110,000 to ₹100,100 = 9.00% drawdown.
    """
    eq_points = (
        EquityCurvePoint(session_date=date(2022, 1, 3), cash_inr=100_000.0, holdings_inr=0.0, equity_inr=100_000.0, peak_equity_inr=100_000.0, drawdown=0.0),
        EquityCurvePoint(session_date=date(2022, 1, 31), cash_inr=110_000.0, holdings_inr=0.0, equity_inr=110_000.0, peak_equity_inr=110_000.0, drawdown=0.0),
        EquityCurvePoint(session_date=date(2022, 2, 1), cash_inr=110_000.0, holdings_inr=0.0, equity_inr=110_000.0, peak_equity_inr=110_000.0, drawdown=0.0),
        EquityCurvePoint(session_date=date(2022, 2, 28), cash_inr=110_000.0, holdings_inr=0.0, equity_inr=110_000.0, peak_equity_inr=110_000.0, drawdown=0.0),
        EquityCurvePoint(session_date=date(2022, 3, 1), cash_inr=105_000.0, holdings_inr=0.0, equity_inr=105_000.0, peak_equity_inr=110_000.0, drawdown=round(5_000.0 / 110_000.0, 6)),
        EquityCurvePoint(session_date=date(2022, 3, 15), cash_inr=100_100.0, holdings_inr=0.0, equity_inr=100_100.0, peak_equity_inr=110_000.0, drawdown=0.09),
    )
    bench = [
        MarketBar(symbol="NIFTY50", session_date=pt.session_date, open=p, high=p, low=p, close=p, volume=1.0)
        for pt, p in zip(eq_points, (100.0, 102.0, 102.0, 101.0, 100.0, 99.0))
    ]
    replay = PortfolioReplayResult(
        universe_id="SYNTHETIC-STR-006",
        start_date=date(2022, 1, 3),
        end_date=date(2022, 3, 15),
        symbols_evaluated=1,
        starting_cash_inr=100_000.0,
        ending_cash_inr=100_100.0,
        total_costs_inr=0.0,
        net_pnl_inr=100.0,
        peak_equity_inr=110_000.0,
        max_drawdown=0.09,
        halted=False,
        cash_reconciled=True,
        fills=(),
        equity_curve=eq_points,
    )
    return build_e0_e1_report(
        replay,
        bench,
        report_name="STR-006 Fixture (Complete, No-Trade, Unrecovered 9% DD)",
        require_two_years=False,
    )


def export_report_csv(report: E0E1ComparisonReport) -> str:
    """Export monthly E0 vs E1 rows as CSV generated from the exact UI report object."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "year_month",
            "sessions",
            "is_complete_month",
            "start_equity_inr",
            "end_equity_inr",
            "net_pnl_inr",
            "strategy_return",
            "benchmark_return",
            "excess_return",
            "target_return",
            "target_hit",
            "buy_fills",
            "realized_sales",
            "costs_inr",
        ]
    )
    for r in report.monthly_rows:
        writer.writerow(
            [
                r.year_month,
                r.sessions,
                r.is_complete_month,
                r.start_equity_inr,
                r.end_equity_inr,
                r.net_pnl_inr,
                r.strategy_return,
                r.benchmark_return,
                r.excess_return,
                r.target_return,
                r.target_hit,
                r.buy_fills,
                r.realized_sales,
                r.costs_inr,
            ]
        )
    return buf.getvalue()
