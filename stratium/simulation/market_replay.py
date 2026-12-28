"""As-of market replay engine with synchronized holdings, annotations, and decision receipts (STR-023)."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from stratium import SCHEMA_VERSION
from stratium.core.errors import InvalidConfigError

DEFAULT_MARKET_REPLAY_DIR = Path("data/market_replay")

ReplayMode = Literal["success", "failure"]
EventKind = Literal[
    "BUY_FILL",
    "SELL_FILL",
    "PARTIAL_FILL",
    "RISK_VETO",
    "STOP_LOSS",
    "DATA_GAP",
]


class ScoreLegendItem(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    key: str
    label: str
    min_score: float | None = None
    max_score: float | None = None
    tone: Literal["strong_buy", "neutral", "weak", "unavailable"]


class ReplayFactorContribution(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    factor_id: Literal["F1", "F2", "F3", "F4", "F5"]
    label: str
    raw_value: str
    normalized_score: float | None = None
    weight: float = Field(ge=0.0, le=1.0)
    weighted_contribution: float | None = None
    available: bool
    note: str


class ReplayRiskCheck(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    rule_id: str
    label: str
    observed: str
    limit: str
    passed: bool
    binding: bool
    detail: str


class ReplayClaimReconciliation(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    claim_id: str
    template_text: str
    reason_id: str
    linked_fill_id: str | None = None
    matches_evidence: bool


class ReplayDecisionTrace(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    decision_id: str
    symbol: str
    session_date: date
    prior_position_qty: int = Field(ge=0)
    raw_signal: Literal["BUY", "HOLD", "STAY_OUT", "SELL", "UNAVAILABLE"]
    composite_score: float | None = None
    buy_threshold: float = 0.60
    portfolio_intent: str
    final_action: Literal["BUY", "HOLD", "STAY_OUT", "SELL"]
    allocation_status: Literal[
        "FUNDED",
        "PARTIAL",
        "VETOED_RISK",
        "NO_ORDER",
        "DATA_UNAVAILABLE",
    ]
    requested_qty: int = Field(ge=0)
    approved_qty: int = Field(ge=0)
    fill_qty: int = Field(ge=0)
    fill_id: str | None = None
    fill_price_inr: float | None = None
    fill_cost_inr: float | None = None
    reason_ids: tuple[str, ...] = ()
    primary_reason: str
    factors: tuple[ReplayFactorContribution, ...] = ()
    risk_checks: tuple[ReplayRiskCheck, ...] = ()
    claims: tuple[ReplayClaimReconciliation, ...] = ()
    template_reconciled: bool
    data_status: Literal["OK", "MISSING_BAR"] = "OK"


class ReplayStockTile(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    symbol: str
    name: str
    sector: str
    close_inr: float | None = None
    daily_change_pct: float | None = None
    composite_score: float | None = None
    positive_votes: int = Field(ge=0, le=5)
    total_votes: int = Field(ge=0, le=5)
    signal: Literal["BUY", "HOLD", "STAY_OUT", "SELL", "UNAVAILABLE"]
    final_action: Literal["BUY", "HOLD", "STAY_OUT", "SELL"]
    position_qty: int = Field(ge=0)
    market_value_inr: float | None = None
    decision_id: str
    has_event_today: bool = False
    event_kind: EventKind | None = None
    data_status: Literal["OK", "MISSING_BAR"] = "OK"


class ReplayHoldingRow(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    symbol: str
    quantity: int = Field(gt=0)
    avg_cost_inr: float = Field(gt=0.0)
    close_inr: float | None = None
    market_value_inr: float | None = None
    unrealized_pnl_inr: float | None = None
    weight_pct: float | None = None


class ReplayFillRecord(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    fill_id: str
    decision_id: str
    symbol: str
    side: Literal["BUY", "SELL"]
    signal_date: date
    execution_date: date
    quantity: int = Field(gt=0)
    price_inr: float = Field(gt=0.0)
    cost_inr: float = Field(ge=0.0)
    net_cash_flow_inr: float
    reason_id: str


class ReplayEventAnnotation(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    event_id: str
    session_date: date
    symbol: str
    kind: EventKind
    label: str
    detail: str
    decision_id: str
    fill_id: str | None = None


class MarketReplayFrame(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    frame_index: int = Field(ge=0)
    session_date: date
    cash_inr: float
    holdings_value_inr: float | None = None
    equity_inr: float | None = None
    peak_equity_inr: float | None = None
    drawdown_pct: float | None = None
    cash_reconciled: bool
    tiles: tuple[ReplayStockTile, ...] = ()
    holdings: tuple[ReplayHoldingRow, ...] = ()
    visible_fills: tuple[ReplayFillRecord, ...] = ()
    visible_events: tuple[ReplayEventAnnotation, ...] = ()
    decisions: tuple[ReplayDecisionTrace, ...] = ()
    frame_warning: str | None = None


class MarketReplayReport(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: str = SCHEMA_VERSION
    report_id: str
    mode: ReplayMode
    title: str
    is_synthetic: bool = True
    data_available: bool
    starting_cash_inr: float
    ending_equity_inr: float | None = None
    total_frames: int = Field(ge=1)
    symbols: tuple[str, ...] = ()
    score_legend: tuple[ScoreLegendItem, ...] = ()
    frames: tuple[MarketReplayFrame, ...] = ()
    all_claims_reconciled: bool
    causality_verified: bool
    warnings: tuple[str, ...] = ()


_DEFAULT_LEGEND: tuple[ScoreLegendItem, ...] = (
    ScoreLegendItem(key="strong_buy", label="BUY eligible (≥ +0.60)", min_score=0.60, max_score=1.0, tone="strong_buy"),
    ScoreLegendItem(key="neutral", label="Neutral (0.00 to +0.59)", min_score=0.0, max_score=0.5999, tone="neutral"),
    ScoreLegendItem(key="weak", label="Weak / Exit (< 0.00)", min_score=-1.0, max_score=-0.0001, tone="weak"),
    ScoreLegendItem(key="unavailable", label="Unavailable / Missing bar", min_score=None, max_score=None, tone="unavailable"),
)

_STOCK_META: dict[str, tuple[str, str]] = {
    "INFY": ("Infosys Ltd", "IT"),
    "TCS": ("Tata Consultancy Services", "IT"),
    "RELIANCE": ("Reliance Industries", "Energy"),
    "HDFCBANK": ("HDFC Bank Ltd", "Financials"),
    "ICICIBANK": ("ICICI Bank Ltd", "Financials"),
}

_SYMBOLS: tuple[str, ...] = ("INFY", "TCS", "RELIANCE", "HDFCBANK", "ICICIBANK")


def _make_factors(
    scores: tuple[float | None, float | None, float | None, float | None, float | None],
    *,
    raw_notes: tuple[str, str, str, str, str] | None = None,
) -> tuple[ReplayFactorContribution, ...]:
    defs = (
        ("F1", "Direction (SMA50 vs SMA200)", "Trend alignment"),
        ("F2", "Strength (20-day persistence)", "Return sign mean"),
        ("F3", "Participation (volume confirm)", "Volume vs SMA20"),
        ("F4", "Relative performance (vs NIFTY)", "20-day excess return"),
        ("F5", "Market conditions (index regime)", "NIFTY vs SMA100"),
    )
    out: list[ReplayFactorContribution] = []
    for idx, ((fid, label, default_note), norm) in enumerate(zip(defs, scores, strict=True)):
        w = 0.20
        if norm is None:
            out.append(
                ReplayFactorContribution(
                    factor_id=fid,  # type: ignore[arg-type]
                    label=label,
                    raw_value="UNAVAILABLE",
                    normalized_score=None,
                    weight=w,
                    weighted_contribution=None,
                    available=False,
                    note="Missing bar prevents causal factor calculation.",
                )
            )
        else:
            note = raw_notes[idx] if raw_notes else default_note
            out.append(
                ReplayFactorContribution(
                    factor_id=fid,  # type: ignore[arg-type]
                    label=label,
                    raw_value=f"{norm:+.2f}",
                    normalized_score=round(norm, 4),
                    weight=w,
                    weighted_contribution=round(norm * w, 4),
                    available=True,
                    note=note,
                )
            )
    return tuple(out)


def _composite(factors: tuple[ReplayFactorContribution, ...]) -> float | None:
    if any(not f.available or f.weighted_contribution is None for f in factors):
        return None
    return round(sum(f.weighted_contribution for f in factors if f.weighted_contribution is not None), 4)


def _pos_votes(factors: tuple[ReplayFactorContribution, ...]) -> tuple[int, int]:
    avail = [f for f in factors if f.available and f.normalized_score is not None]
    pos = sum(1 for f in avail if (f.normalized_score or 0.0) > 0.0)
    return pos, len(avail)


def _verify_causality(frames: tuple[MarketReplayFrame, ...]) -> bool:
    for frame in frames:
        if any(f.execution_date > frame.session_date for f in frame.visible_fills):
            return False
        if any(ev.session_date > frame.session_date for ev in frame.visible_events):
            return False
    return True


def build_market_replay_success_fixture() -> MarketReplayReport:
    """Deterministic 10-session synthetic replay demonstrating BUY, PARTIAL, VETO, HOLD, and SELL."""
    starting_cash = 500_000.0
    sessions = [
        date(2022, 12, 1),
        date(2022, 12, 2),
        date(2022, 12, 5),
        date(2022, 12, 6),
        date(2022, 12, 7),
        date(2022, 12, 8),
        date(2022, 12, 9),
        date(2022, 12, 12),
        date(2022, 12, 13),
        date(2022, 12, 14),
    ]

    closes: dict[str, list[float]] = {
        "INFY": [1542.0, 1558.0, 1572.0, 1568.0, 1585.0, 1592.0, 1604.0, 1612.0, 1618.0, 1626.0],
        "TCS": [3320.0, 3355.0, 3370.0, 3362.0, 3348.0, 3350.0, 3340.0, 3335.0, 3342.0, 3350.0],
        "RELIANCE": [2590.0, 2612.0, 2635.0, 2648.0, 2655.0, 2672.0, 2684.0, 2676.0, 2662.0, 2650.0],
        "HDFCBANK": [1605.0, 1612.0, 1618.0, 1614.0, 1622.0, 1630.0, 1636.0, 1642.0, 1648.0, 1654.0],
        "ICICIBANK": [928.0, 932.0, 930.0, 934.0, 936.0, 938.0, 935.0, 939.0, 941.0, 944.0],
    }

    factor_presets: dict[str, list[tuple[float, float, float, float, float]]] = {
        "INFY": [
            (1.0, 0.8, 1.0, 0.6, 0.4),   # d0: +0.76 BUY queued
            (1.0, 0.8, 0.6, 0.6, 0.4),   # d1: +0.68 HOLD
            (1.0, 0.8, 0.6, 0.6, 0.4),   # d2: +0.68 HOLD
            (1.0, 0.6, 0.4, 0.6, 0.4),   # d3: +0.60 HOLD
            (1.0, 0.8, 0.6, 0.6, 0.4),   # d4: +0.68 HOLD
            (1.0, 0.8, 0.6, 0.6, 0.4),   # d5: +0.68 HOLD
            (1.0, 0.8, 0.6, 0.6, 0.4),   # d6: +0.68 HOLD
            (1.0, 0.8, 0.6, 0.6, 0.4),   # d7: +0.68 HOLD
            (1.0, 0.8, 0.6, 0.6, 0.4),   # d8: +0.68 HOLD
            (1.0, 0.8, 0.6, 0.6, 0.4),   # d9: +0.68 HOLD
        ],
        "TCS": [
            (0.6, 0.4, 0.2, 0.2, 0.4),   # d0: +0.36 STAY_OUT
            (1.0, 0.8, 0.8, 0.6, 0.4),   # d1: +0.72 BUY raw (queued for veto review)
            (1.0, 0.8, 0.8, 0.6, 0.4),   # d2: +0.72 VETOED by IT sector cap 30%
            (0.6, 0.4, 0.2, 0.2, 0.4),   # d3: +0.36 STAY_OUT
            (0.6, 0.2, 0.0, 0.2, 0.4),   # d4: +0.28 STAY_OUT
            (0.6, 0.2, 0.0, 0.2, 0.4),   # d5: +0.28 STAY_OUT
            (0.4, 0.0, 0.0, 0.0, 0.4),   # d6: +0.16 STAY_OUT
            (0.4, 0.0, 0.0, 0.0, 0.4),   # d7: +0.16 STAY_OUT
            (0.4, 0.2, 0.0, 0.0, 0.4),   # d8: +0.20 STAY_OUT
            (0.4, 0.2, 0.0, 0.0, 0.4),   # d9: +0.20 STAY_OUT
        ],
        "RELIANCE": [
            (1.0, 0.6, 0.8, 0.6, 0.4),   # d0: +0.68 BUY queued (will partially fill)
            (1.0, 0.6, 0.6, 0.6, 0.4),   # d1: +0.64 PARTIAL fill executed
            (1.0, 0.6, 0.4, 0.6, 0.4),   # d2: +0.60 HOLD
            (1.0, 0.6, 0.4, 0.4, 0.4),   # d3: +0.56 HOLD
            (0.8, 0.4, 0.2, 0.2, 0.4),   # d4: +0.40 HOLD
            (0.6, 0.2, 0.0, 0.2, 0.4),   # d5: +0.28 HOLD
            (-0.4, -0.2, -0.4, 0.0, 0.4), # d6: -0.12 SELL queued
            (-0.4, -0.4, -0.4, 0.0, 0.4), # d7: -0.16 SELL fill executed
            (-0.4, -0.4, -0.2, -0.2, 0.4), # d8: -0.16 STAY_OUT
            (-0.4, -0.4, -0.2, -0.2, 0.4), # d9: -0.16 STAY_OUT
        ],
        "HDFCBANK": [
            (0.6, 0.4, 0.4, 0.2, 0.4),   # d0: +0.40 STAY_OUT
            (0.6, 0.4, 0.4, 0.2, 0.4),   # d1: +0.40 STAY_OUT
            (0.6, 0.4, 0.4, 0.2, 0.4),   # d2: +0.40 STAY_OUT
            (0.8, 0.6, 0.4, 0.4, 0.4),   # d3: +0.52 STAY_OUT
            (1.0, 0.6, 0.6, 0.6, 0.4),   # d4: +0.64 BUY queued
            (1.0, 0.6, 0.6, 0.6, 0.4),   # d5: +0.64 BUY fill executed
            (1.0, 0.6, 0.4, 0.6, 0.4),   # d6: +0.60 HOLD
            (1.0, 0.6, 0.4, 0.6, 0.4),   # d7: +0.60 HOLD
            (1.0, 0.6, 0.6, 0.6, 0.4),   # d8: +0.64 HOLD
            (1.0, 0.6, 0.6, 0.6, 0.4),   # d9: +0.64 HOLD
        ],
        "ICICIBANK": [
            (0.4, 0.2, 0.2, 0.0, 0.4),
            (0.4, 0.2, 0.2, 0.0, 0.4),
            (0.4, 0.2, 0.0, 0.0, 0.4),
            (0.4, 0.4, 0.2, 0.2, 0.4),
            (0.6, 0.4, 0.2, 0.2, 0.4),
            (0.6, 0.4, 0.2, 0.2, 0.4),
            (0.6, 0.2, 0.0, 0.2, 0.4),
            (0.6, 0.4, 0.2, 0.2, 0.4),
            (0.6, 0.4, 0.2, 0.2, 0.4),
            (0.6, 0.4, 0.2, 0.2, 0.4),
        ],
    }

    all_fills: list[ReplayFillRecord] = [
        ReplayFillRecord(
            fill_id="mr-fill-0001",
            decision_id="mr-2022-12-02-INFY",
            symbol="INFY",
            side="BUY",
            signal_date=sessions[0],
            execution_date=sessions[1],
            quantity=100,
            price_inr=1550.0,
            cost_inr=155.0,
            net_cash_flow_inr=-155_155.0,
            reason_id="ENTRY_SIGNAL_BUY",
        ),
        ReplayFillRecord(
            fill_id="mr-fill-0002",
            decision_id="mr-2022-12-02-RELIANCE",
            symbol="RELIANCE",
            side="BUY",
            signal_date=sessions[0],
            execution_date=sessions[1],
            quantity=60,
            price_inr=2600.0,
            cost_inr=156.0,
            net_cash_flow_inr=-156_156.0,
            reason_id="ENTRY_PARTIAL_CASH_CAP",
        ),
        ReplayFillRecord(
            fill_id="mr-fill-0003",
            decision_id="mr-2022-12-08-HDFCBANK",
            symbol="HDFCBANK",
            side="BUY",
            signal_date=sessions[4],
            execution_date=sessions[5],
            quantity=80,
            price_inr=1620.0,
            cost_inr=129.60,
            net_cash_flow_inr=-129_729.60,
            reason_id="ENTRY_SIGNAL_BUY",
        ),
        ReplayFillRecord(
            fill_id="mr-fill-0004",
            decision_id="mr-2022-12-12-RELIANCE",
            symbol="RELIANCE",
            side="SELL",
            signal_date=sessions[6],
            execution_date=sessions[7],
            quantity=60,
            price_inr=2680.0,
            cost_inr=160.80,
            net_cash_flow_inr=160_639.20,
            reason_id="EXIT_SCORE_BELOW_ZERO",
        ),
    ]

    all_events: list[ReplayEventAnnotation] = [
        ReplayEventAnnotation(
            event_id="mr-ev-0001",
            session_date=sessions[1],
            symbol="INFY",
            kind="BUY_FILL",
            label="INFY BUY 100 @ ₹1,550",
            detail="Queued on 2022-12-01 (score +0.76) and executed next-open with ₹155.00 fee.",
            decision_id="mr-2022-12-02-INFY",
            fill_id="mr-fill-0001",
        ),
        ReplayEventAnnotation(
            event_id="mr-ev-0002",
            session_date=sessions[1],
            symbol="RELIANCE",
            kind="PARTIAL_FILL",
            label="RELIANCE PARTIAL 60/100 @ ₹2,600",
            detail="BUY intent requested 100 shares (₹2,60,000); capped at 60 shares under shared-cash headroom after INFY.",
            decision_id="mr-2022-12-02-RELIANCE",
            fill_id="mr-fill-0002",
        ),
        ReplayEventAnnotation(
            event_id="mr-ev-0003",
            session_date=sessions[2],
            symbol="TCS",
            kind="RISK_VETO",
            label="TCS VETOED (IT sector 34% > 30%)",
            detail="Raw signal BUY (+0.72) rejected: current IT exposure 26.0% + proposed 8.0% = 34.0% > 30.0% sector cap.",
            decision_id="mr-2022-12-05-TCS",
            fill_id=None,
        ),
        ReplayEventAnnotation(
            event_id="mr-ev-0004",
            session_date=sessions[5],
            symbol="HDFCBANK",
            kind="BUY_FILL",
            label="HDFCBANK BUY 80 @ ₹1,620",
            detail="Queued on 2022-12-07 (score +0.64) and executed next-open with ₹129.60 fee.",
            decision_id="mr-2022-12-08-HDFCBANK",
            fill_id="mr-fill-0003",
        ),
        ReplayEventAnnotation(
            event_id="mr-ev-0005",
            session_date=sessions[7],
            symbol="RELIANCE",
            kind="SELL_FILL",
            label="RELIANCE SELL 60 @ ₹2,680",
            detail="Score weakened to -0.12 on 2022-12-09; exited next-open for +₹4,483.20 net realized gain.",
            decision_id="mr-2022-12-12-RELIANCE",
            fill_id="mr-fill-0004",
        ),
    ]

    cash = starting_cash
    pos_qty: dict[str, int] = {s: 0 for s in _SYMBOLS}
    pos_avg: dict[str, float] = {s: 0.0 for s in _SYMBOLS}
    peak_equity = starting_cash
    frames: list[MarketReplayFrame] = []

    for i, d in enumerate(sessions):
        prior_qty = dict(pos_qty)
        today_fills = [f for f in all_fills if f.execution_date == d]
        fills_by_sym = {f.symbol: f for f in today_fills}
        for f in today_fills:
            cash += f.net_cash_flow_inr
            if f.side == "BUY":
                prev_q = pos_qty[f.symbol]
                prev_cost = prev_q * pos_avg[f.symbol]
                new_q = prev_q + f.quantity
                pos_qty[f.symbol] = new_q
                pos_avg[f.symbol] = (prev_cost + f.quantity * f.price_inr) / new_q
            else:
                pos_qty[f.symbol] = max(0, pos_qty[f.symbol] - f.quantity)
                if pos_qty[f.symbol] == 0:
                    pos_avg[f.symbol] = 0.0

        visible_fills = tuple(f for f in all_fills if f.execution_date <= d)
        visible_events = tuple(ev for ev in all_events if ev.session_date <= d)
        today_events_by_sym = {ev.symbol: ev for ev in all_events if ev.session_date == d}

        holdings_val = sum(pos_qty[s] * closes[s][i] for s in _SYMBOLS)
        equity = cash + holdings_val
        if equity > peak_equity:
            peak_equity = equity
        dd_pct = ((peak_equity - equity) / peak_equity * 100.0) if peak_equity > 0 else 0.0
        cash_check = abs((starting_cash + sum(f.net_cash_flow_inr for f in visible_fills)) - cash) < 0.05

        holdings: list[ReplayHoldingRow] = []
        for s in _SYMBOLS:
            q = pos_qty[s]
            if q <= 0:
                continue
            mv = q * closes[s][i]
            unrl = mv - q * pos_avg[s]
            wt = (mv / equity * 100.0) if equity > 0 else 0.0
            holdings.append(
                ReplayHoldingRow(
                    symbol=s,
                    quantity=q,
                    avg_cost_inr=round(pos_avg[s], 2),
                    close_inr=closes[s][i],
                    market_value_inr=round(mv, 2),
                    unrealized_pnl_inr=round(unrl, 2),
                    weight_pct=round(wt, 2),
                )
            )

        tiles: list[ReplayStockTile] = []
        decisions: list[ReplayDecisionTrace] = []

        for s in _SYMBOLS:
            name, sector = _STOCK_META[s]
            px = closes[s][i]
            prev_px = closes[s][i - 1] if i > 0 else px
            chg_pct = ((px - prev_px) / prev_px * 100.0) if i > 0 else 0.0
            factors = _make_factors(factor_presets[s][i])
            comp = _composite(factors)
            pos_v, tot_v = _pos_votes(factors)
            dec_id = f"mr-{d.isoformat()}-{s}"
            ev_today = today_events_by_sym.get(s)
            fill_today = fills_by_sym.get(s)

            if comp is not None and prior_qty[s] > 0:
                raw_sig: Literal["BUY", "HOLD", "STAY_OUT", "SELL", "UNAVAILABLE"] = "SELL" if comp <= 0.0 else "HOLD"
            elif comp is not None and comp >= 0.60:
                raw_sig = "BUY"
            else:
                raw_sig = "STAY_OUT"

            # Build synchronized decision trace, risk checks, and claim reconciliation
            requested_qty = 0
            approved_qty = 0
            fill_qty = 0
            fill_id: str | None = None
            fill_px: float | None = None
            fill_cost: float | None = None
            alloc_status: ReplayDecisionTrace.__annotations__["allocation_status"] = "NO_ORDER"
            final_action: Literal["BUY", "HOLD", "STAY_OUT", "SELL"] = "HOLD" if prior_qty[s] > 0 else "STAY_OUT"
            reason_ids: tuple[str, ...] = ("SIGNAL_BELOW_THRESHOLD",)
            primary_reason = f"Composite score {comp:+.2f} is below BUY threshold +0.60."
            intent = "No new order"
            risk_checks: list[ReplayRiskCheck] = []
            claims: list[ReplayClaimReconciliation] = []

            if fill_today is not None and fill_today.side == "BUY" and s == "RELIANCE":
                requested_qty = 100
                approved_qty = 60
                fill_qty = fill_today.quantity
                fill_id = fill_today.fill_id
                fill_px = fill_today.price_inr
                fill_cost = fill_today.cost_inr
                alloc_status = "PARTIAL"
                final_action = "BUY"
                intent = "Queue BUY 100 shares (shared-cash allocator)"
                reason_ids = ("ENTRY_PARTIAL_CASH_CAP", "RANK_ALLOCATOR_CAP")
                primary_reason = (
                    "BUY signal (+0.68 prior close) partially filled 60/100 shares "
                    "due to shared-cash allocation limit after INFY."
                )
                risk_checks = [
                    ReplayRiskCheck(
                        rule_id="R-STOCK-30",
                        label="Single-stock cap",
                        observed="31.2%",
                        limit="35.0%",
                        passed=True,
                        binding=False,
                        detail="RELIANCE allocation stays within single-stock limit.",
                    ),
                    ReplayRiskCheck(
                        rule_id="R-CASH-CAP",
                        label="Shared cash headroom",
                        observed="₹2,60,000 requested",
                        limit="₹1,56,156 filled (60 sh)",
                        passed=False,
                        binding=True,
                        detail="Remaining cash after INFY could fund 60 shares (not 100).",
                    ),
                ]
                claims = [
                    ReplayClaimReconciliation(
                        claim_id=f"clm-{d.isoformat()}-{s}-1",
                        template_text="BUY reduced to partial fill (60/100) by cash headroom.",
                        reason_id="ENTRY_PARTIAL_CASH_CAP",
                        linked_fill_id=fill_id,
                        matches_evidence=True,
                    )
                ]
            elif fill_today is not None and fill_today.side == "BUY":
                requested_qty = fill_today.quantity
                approved_qty = fill_today.quantity
                fill_qty = fill_today.quantity
                fill_id = fill_today.fill_id
                fill_px = fill_today.price_inr
                fill_cost = fill_today.cost_inr
                alloc_status = "FUNDED"
                final_action = "BUY"
                intent = f"Execute queued BUY {fill_qty} shares"
                reason_ids = (fill_today.reason_id,)
                primary_reason = f"Funded {fill_qty} shares at next-open ₹{fill_px:,.2f} with ₹{fill_cost:,.2f} fee."
                risk_checks = [
                    ReplayRiskCheck(
                        rule_id="R-SECTOR-30",
                        label="Sector exposure cap",
                        observed="26.0%",
                        limit="30.0%",
                        passed=True,
                        binding=False,
                        detail=f"{sector} exposure remains within 30.0% policy limit.",
                    ),
                    ReplayRiskCheck(
                        rule_id="R-CASH-CAP",
                        label="Shared cash check",
                        observed=f"₹{fill_qty * fill_px + fill_cost:,.2f}",
                        limit="Within available cash",
                        passed=True,
                        binding=False,
                        detail="Sufficient settled cash available at session open.",
                    ),
                ]
                claims = [
                    ReplayClaimReconciliation(
                        claim_id=f"clm-{d.isoformat()}-{s}-1",
                        template_text=f"Executed BUY {fill_qty} shares with fee ₹{fill_cost:,.2f}.",
                        reason_id=fill_today.reason_id,
                        linked_fill_id=fill_id,
                        matches_evidence=True,
                    )
                ]
            elif fill_today is not None and fill_today.side == "SELL":
                requested_qty = fill_today.quantity
                approved_qty = fill_today.quantity
                fill_qty = fill_today.quantity
                fill_id = fill_today.fill_id
                fill_px = fill_today.price_inr
                fill_cost = fill_today.cost_inr
                alloc_status = "FUNDED"
                final_action = "SELL"
                intent = f"Exit {fill_qty} shares on score weakening"
                reason_ids = (fill_today.reason_id,)
                primary_reason = f"Exited {fill_qty} shares at open ₹{fill_px:,.2f} after score fell below 0.00."
                risk_checks = [
                    ReplayRiskCheck(
                        rule_id="R-EXIT-POS",
                        label="Held quantity check",
                        observed=f"{fill_qty} sold",
                        limit=f"{prior_qty[s]} held",
                        passed=True,
                        binding=False,
                        detail="Exit quantity matches held position; no short sale.",
                    )
                ]
                claims = [
                    ReplayClaimReconciliation(
                        claim_id=f"clm-{d.isoformat()}-{s}-1",
                        template_text=f"Exited {fill_qty} shares at ₹{fill_px:,.2f} on score decay.",
                        reason_id=fill_today.reason_id,
                        linked_fill_id=fill_id,
                        matches_evidence=True,
                    )
                ]
            elif s == "TCS" and i == 2:
                requested_qty = 12
                approved_qty = 0
                fill_qty = 0
                alloc_status = "VETOED_RISK"
                final_action = "STAY_OUT"
                intent = "BUY 12 shares (8.0% weight) blocked by sector gate"
                reason_ids = ("RISK_SECTOR_CAP_30PCT",)
                primary_reason = (
                    "BUY (+0.72) vetoed to STAY_OUT: IT sector exposure is 26.0%, "
                    "proposed addition 8.0% → projected 34.0% exceeds 30.0% limit (4.0 pp headroom)."
                )
                risk_checks = [
                    ReplayRiskCheck(
                        rule_id="R-SECTOR-30",
                        label="Sector exposure cap (IT)",
                        observed="34.0% (26.0% + 8.0%)",
                        limit="30.0%",
                        passed=False,
                        binding=True,
                        detail="4.0 percentage points of room remain before other checks; all-or-nothing order rejected.",
                    ),
                    ReplayRiskCheck(
                        rule_id="R-CASH-CAP",
                        label="Shared cash check",
                        observed="₹40,480",
                        limit="₹1,88,689 available",
                        passed=True,
                        binding=False,
                        detail="Cash was sufficient; sector cap is the binding veto.",
                    ),
                ]
                claims = [
                    ReplayClaimReconciliation(
                        claim_id=f"clm-{d.isoformat()}-{s}-1",
                        template_text="BUY vetoed to STAY_OUT due to IT sector exposure 34.0% > 30.0%.",
                        reason_id="RISK_SECTOR_CAP_30PCT",
                        linked_fill_id=None,
                        matches_evidence=True,
                    )
                ]
            elif prior_qty[s] > 0:
                if comp is not None and comp <= 0.0:
                    final_action = "SELL"
                    intent = f"Queue SELL {prior_qty[s]} shares for next open"
                    reason_ids = ("EXIT_QUEUED_SCORE_BELOW_ZERO",)
                    primary_reason = f"Score {comp:+.2f} ≤ 0.00; queued next-open exit (no same-close fill)."
                else:
                    final_action = "HOLD"
                    intent = f"Retain {prior_qty[s]} shares"
                    reason_ids = ("HOLD_SCORE_POSITIVE",)
                    primary_reason = f"Holding {prior_qty[s]} shares with supportive score {comp:+.2f}."
                risk_checks = [
                    ReplayRiskCheck(
                        rule_id="R-STOP-ACTIVE",
                        label="Protective stop check",
                        observed=f"₹{px:,.2f}",
                        limit=f"₹{pos_avg[s] * 0.95:,.2f} (-5%)",
                        passed=True,
                        binding=False,
                        detail="Close remains above active protective stop.",
                    )
                ]
                claims = [
                    ReplayClaimReconciliation(
                        claim_id=f"clm-{d.isoformat()}-{s}-1",
                        template_text=primary_reason,
                        reason_id=reason_ids[0],
                        linked_fill_id=None,
                        matches_evidence=True,
                    )
                ]
            elif raw_sig == "BUY":
                final_action = "STAY_OUT"
                intent = "BUY signal queued for next tradable open"
                reason_ids = ("ENTRY_QUEUED_NEXT_OPEN",)
                primary_reason = f"Score {comp:+.2f} ≥ +0.60; order queued for next-open execution (no same-close fill)."
                risk_checks = [
                    ReplayRiskCheck(
                        rule_id="R-CAUSAL-OPEN",
                        label="Next-open execution rule",
                        observed="Same-close signal",
                        limit="Next session open",
                        passed=True,
                        binding=True,
                        detail="Close-derived BUY cannot fill at the same close.",
                    )
                ]
                claims = [
                    ReplayClaimReconciliation(
                        claim_id=f"clm-{d.isoformat()}-{s}-1",
                        template_text=primary_reason,
                        reason_id="ENTRY_QUEUED_NEXT_OPEN",
                        linked_fill_id=None,
                        matches_evidence=True,
                    )
                ]
            else:
                claims = [
                    ReplayClaimReconciliation(
                        claim_id=f"clm-{d.isoformat()}-{s}-1",
                        template_text=primary_reason,
                        reason_id="SIGNAL_BELOW_THRESHOLD",
                        linked_fill_id=None,
                        matches_evidence=True,
                    )
                ]

            decisions.append(
                ReplayDecisionTrace(
                    decision_id=dec_id,
                    symbol=s,
                    session_date=d,
                    prior_position_qty=prior_qty[s],
                    raw_signal=raw_sig,
                    composite_score=comp,
                    portfolio_intent=intent,
                    final_action=final_action,
                    allocation_status=alloc_status,
                    requested_qty=requested_qty,
                    approved_qty=approved_qty,
                    fill_qty=fill_qty,
                    fill_id=fill_id,
                    fill_price_inr=fill_px,
                    fill_cost_inr=fill_cost,
                    reason_ids=reason_ids,
                    primary_reason=primary_reason,
                    factors=factors,
                    risk_checks=tuple(risk_checks),
                    claims=tuple(claims),
                    template_reconciled=all(c.matches_evidence for c in claims),
                    data_status="OK",
                )
            )

            tiles.append(
                ReplayStockTile(
                    symbol=s,
                    name=name,
                    sector=sector,
                    close_inr=px,
                    daily_change_pct=round(chg_pct, 2),
                    composite_score=comp,
                    positive_votes=pos_v,
                    total_votes=tot_v,
                    signal=raw_sig,
                    final_action=final_action,
                    position_qty=pos_qty[s],
                    market_value_inr=round(pos_qty[s] * px, 2),
                    decision_id=dec_id,
                    has_event_today=ev_today is not None,
                    event_kind=ev_today.kind if ev_today else None,
                    data_status="OK",
                )
            )

        frames.append(
            MarketReplayFrame(
                frame_index=i,
                session_date=d,
                cash_inr=round(cash, 2),
                holdings_value_inr=round(holdings_val, 2),
                equity_inr=round(equity, 2),
                peak_equity_inr=round(peak_equity, 2),
                drawdown_pct=round(dd_pct, 2),
                cash_reconciled=cash_check,
                tiles=tuple(tiles),
                holdings=tuple(holdings),
                visible_fills=visible_fills,
                visible_events=visible_events,
                decisions=tuple(decisions),
                frame_warning=None,
            )
        )

    frames_tuple = tuple(frames)
    all_reconciled = all(d.template_reconciled for f in frames_tuple for d in f.decisions)
    return MarketReplayReport(
        report_id="fx-str-023-replay-success",
        mode="success",
        title="STR-023 Market Replay · Synthetic 10-Session Fixture",
        is_synthetic=True,
        data_available=True,
        starting_cash_inr=starting_cash,
        ending_equity_inr=frames_tuple[-1].equity_inr,
        total_frames=len(frames_tuple),
        symbols=_SYMBOLS,
        score_legend=_DEFAULT_LEGEND,
        frames=frames_tuple,
        all_claims_reconciled=all_reconciled,
        causality_verified=_verify_causality(frames_tuple),
        warnings=(
            "SYNTHETIC fixture demonstrating causal as-of replay, shared-cash partial fills, and sector veto tracing.",
        ),
    )


def build_market_replay_failure_fixture() -> MarketReplayReport:
    """Deterministic degraded-feed fixture: missing OHLCV bars block fill and mark equity unavailable."""
    starting_cash = 500_000.0
    sessions = [
        date(2022, 12, 1),
        date(2022, 12, 2),
        date(2022, 12, 5),
    ]
    events = (
        ReplayEventAnnotation(
            event_id="mr-fail-ev-0001",
            session_date=sessions[1],
            symbol="RELIANCE",
            kind="DATA_GAP",
            label="RELIANCE DATA GAP (missing open bar)",
            detail="Pending BUY could not execute: 2022-12-02 opening bar is missing. No price or fill invented.",
            decision_id="mr-fail-2022-12-02-RELIANCE",
            fill_id=None,
        ),
    )

    frames: list[MarketReplayFrame] = []
    for i, d in enumerate(sessions):
        missing_today = i >= 1
        tiles: list[ReplayStockTile] = []
        decisions: list[ReplayDecisionTrace] = []
        for s in _SYMBOLS:
            name, sector = _STOCK_META[s]
            is_gap = missing_today and s in ("RELIANCE", "INFY")
            factors = _make_factors(
                (None, None, None, None, None) if is_gap else (0.6, 0.4, 0.2, 0.2, 0.4)
            )
            comp = _composite(factors)
            pos_v, tot_v = _pos_votes(factors)
            dec_id = f"mr-fail-{d.isoformat()}-{s}"
            if is_gap:
                reason_id = "DATA_MISSING_OPEN_BAR"
                reason = "Market bar unavailable; order blocked and no synthetic fill fabricated."
                claims = (
                    ReplayClaimReconciliation(
                        claim_id=f"clm-fail-{d.isoformat()}-{s}",
                        template_text=reason,
                        reason_id=reason_id,
                        linked_fill_id=None,
                        matches_evidence=True,
                    ),
                )
                decisions.append(
                    ReplayDecisionTrace(
                        decision_id=dec_id,
                        symbol=s,
                        session_date=d,
                        prior_position_qty=0,
                        raw_signal="UNAVAILABLE",
                        composite_score=None,
                        portfolio_intent="Blocked pending valid market bar",
                        final_action="STAY_OUT",
                        allocation_status="DATA_UNAVAILABLE",
                        requested_qty=0,
                        approved_qty=0,
                        fill_qty=0,
                        fill_id=None,
                        reason_ids=(reason_id,),
                        primary_reason=reason,
                        factors=factors,
                        risk_checks=(
                            ReplayRiskCheck(
                                rule_id="R-DATA-BAR",
                                label="Tradable bar integrity",
                                observed="MISSING_BAR",
                                limit="Valid OHLCV required",
                                passed=False,
                                binding=True,
                                detail="Cannot price or fill security without a valid session bar.",
                            ),
                        ),
                        claims=claims,
                        template_reconciled=True,
                        data_status="MISSING_BAR",
                    )
                )
                tiles.append(
                    ReplayStockTile(
                        symbol=s,
                        name=name,
                        sector=sector,
                        close_inr=None,
                        daily_change_pct=None,
                        composite_score=None,
                        positive_votes=0,
                        total_votes=0,
                        signal="UNAVAILABLE",
                        final_action="STAY_OUT",
                        position_qty=0,
                        market_value_inr=None,
                        decision_id=dec_id,
                        has_event_today=(i == 1 and s == "RELIANCE"),
                        event_kind="DATA_GAP" if (i == 1 and s == "RELIANCE") else None,
                        data_status="MISSING_BAR",
                    )
                )
            else:
                px = {"INFY": 1542.0, "TCS": 3320.0, "RELIANCE": 2590.0, "HDFCBANK": 1605.0, "ICICIBANK": 928.0}[s]
                reason = f"Composite score {comp:+.2f} is below BUY threshold +0.60."
                decisions.append(
                    ReplayDecisionTrace(
                        decision_id=dec_id,
                        symbol=s,
                        session_date=d,
                        prior_position_qty=0,
                        raw_signal="STAY_OUT",
                        composite_score=comp,
                        portfolio_intent="No new order",
                        final_action="STAY_OUT",
                        allocation_status="NO_ORDER",
                        requested_qty=0,
                        approved_qty=0,
                        fill_qty=0,
                        reason_ids=("SIGNAL_BELOW_THRESHOLD",),
                        primary_reason=reason,
                        factors=factors,
                        claims=(
                            ReplayClaimReconciliation(
                                claim_id=f"clm-fail-{d.isoformat()}-{s}",
                                template_text=reason,
                                reason_id="SIGNAL_BELOW_THRESHOLD",
                                linked_fill_id=None,
                                matches_evidence=True,
                            ),
                        ),
                        template_reconciled=True,
                        data_status="OK",
                    )
                )
                tiles.append(
                    ReplayStockTile(
                        symbol=s,
                        name=name,
                        sector=sector,
                        close_inr=px,
                        daily_change_pct=0.0,
                        composite_score=comp,
                        positive_votes=pos_v,
                        total_votes=tot_v,
                        signal="STAY_OUT",
                        final_action="STAY_OUT",
                        position_qty=0,
                        market_value_inr=0.0,
                        decision_id=dec_id,
                        data_status="OK",
                    )
                )

        frames.append(
            MarketReplayFrame(
                frame_index=i,
                session_date=d,
                cash_inr=starting_cash,
                holdings_value_inr=None if missing_today else 0.0,
                equity_inr=None if missing_today else starting_cash,
                peak_equity_inr=None if missing_today else starting_cash,
                drawdown_pct=None if missing_today else 0.0,
                cash_reconciled=True,
                tiles=tuple(tiles),
                holdings=(),
                visible_fills=(),
                visible_events=tuple(ev for ev in events if ev.session_date <= d),
                decisions=tuple(decisions),
                frame_warning=(
                    "Missing OHLCV bars for INFY and RELIANCE; valuation and pending fills suspended honestly."
                    if missing_today
                    else None
                ),
            )
        )

    frames_tuple = tuple(frames)
    return MarketReplayReport(
        report_id="fx-str-023-replay-failure",
        mode="failure",
        title="STR-023 Market Replay · Degraded Feed Failure Fixture",
        is_synthetic=True,
        data_available=False,
        starting_cash_inr=starting_cash,
        ending_equity_inr=None,
        total_frames=len(frames_tuple),
        symbols=_SYMBOLS,
        score_legend=_DEFAULT_LEGEND,
        frames=frames_tuple,
        all_claims_reconciled=True,
        causality_verified=_verify_causality(frames_tuple),
        warnings=(
            "Degraded feed simulation: missing bars suppress prices, factor scores, and fills instead of fabricating data.",
        ),
    )


def build_market_replay_report(mode: ReplayMode = "success") -> MarketReplayReport:
    if mode == "success":
        return build_market_replay_success_fixture()
    if mode == "failure":
        return build_market_replay_failure_fixture()
    raise InvalidConfigError(f"Unsupported market replay mode: {mode!r}")


def save_market_replay_report(
    report: MarketReplayReport,
    directory: Path | str = DEFAULT_MARKET_REPLAY_DIR,
) -> Path:
    out_dir = Path(directory)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{report.report_id}.json"
    path.write_text(
        json.dumps(report.model_dump(mode="json"), indent=2, sort_keys=True),
        encoding="utf-8",
    )
    return path
