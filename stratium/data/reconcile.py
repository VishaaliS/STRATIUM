"""Corporate action and market-session reconciliation (SPEC.md §S2).

Separates raw execution prices from backward-adjusted feature prices, records
dividends once on ex-date without double-counting, and retains explicit audit
reasons for splits, special sessions, and missing quotes.
"""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from stratium.data.cache import MarketBar

RECONCILIATION_VERSION = "reconcile-v1"


class CorporateAction(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    action_type: Literal["SPLIT", "DIVIDEND"]
    ex_date: date
    # For SPLIT: new_shares / old_shares (e.g. 2.0 for a 2-for-1 split).
    split_ratio: float | None = Field(default=None, gt=0.0)
    # For DIVIDEND: cash dividend per share in INR.
    dividend_inr: float | None = Field(default=None, ge=0.0)
    source: str = Field(min_length=1)
    note: str = Field(min_length=1)


class SessionMarker(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    session_date: date
    marker_type: Literal["SPECIAL_SESSION"]
    note: str = Field(min_length=1)


class ReconciledBar(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    session_date: date
    raw_open: float | None
    raw_high: float | None
    raw_low: float | None
    raw_close: float | None
    raw_volume: float | None
    adj_close: float | None
    adj_volume: float | None
    dividend_cash_inr: float = 0.0
    split_factor_applied: float = 1.0
    status: Literal["OK", "ADJUSTED", "SPECIAL_SESSION", "MISSING_QUOTE"]
    reasons: tuple[str, ...] = ()


class ReconciliationReport(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    version: str = RECONCILIATION_VERSION
    symbol: str
    entitlement_policy: str = (
        "Backward split-adjusted closes for indicators only; raw OHLC preserved for "
        "execution; cash dividends credited once on ex-date (never double-counted "
        "into adjusted returns)."
    )
    split_count: int = Field(ge=0)
    dividend_count: int = Field(ge=0)
    special_session_count: int = Field(ge=0)
    missing_quote_count: int = Field(ge=0)
    bars: tuple[ReconciledBar, ...]


def reconcile_history(
    symbol: str,
    raw_bars: list[MarketBar],
    *,
    actions: list[CorporateAction] | None = None,
    special_sessions: list[SessionMarker] | None = None,
    expected_sessions: list[date] | None = None,
) -> ReconciliationReport:
    """Produce an auditable raw-vs-corrected history without double counting."""
    action_list = list(actions or [])
    special_map = {m.session_date: m for m in (special_sessions or [])}
    raw_map = {b.session_date: b for b in raw_bars}

    all_dates = sorted(set(raw_map.keys()) | set(expected_sessions or []))
    splits = [a for a in action_list if a.action_type == "SPLIT" and a.split_ratio]
    dividends = [a for a in action_list if a.action_type == "DIVIDEND" and a.dividend_inr]
    div_by_date: dict[date, list[CorporateAction]] = {}
    for d in dividends:
        div_by_date.setdefault(d.ex_date, []).append(d)

    reconciled: list[ReconciledBar] = []
    missing_count = 0
    special_count = 0

    for d in all_dates:
        # Backward split adjustment factor: divide pre-split prices by cumulative future ratios.
        cum_split = 1.0
        reasons: list[str] = []
        for s in splits:
            if d < s.ex_date and s.split_ratio is not None:
                cum_split *= s.split_ratio
                reasons.append(
                    f"Backward split adj ÷{s.split_ratio:g} (ex {s.ex_date.isoformat()}; {s.note})"
                )

        div_cash = 0.0
        for dv in div_by_date.get(d, []):
            amt = dv.dividend_inr or 0.0
            div_cash += amt
            reasons.append(
                f"Dividend ₹{amt:.2f}/share credited once on ex-date ({dv.note})"
            )

        bar = raw_map.get(d)
        if bar is None:
            missing_count += 1
            reasons.append("Missing quote on expected market session; no price fabricated.")
            reconciled.append(
                ReconciledBar(
                    session_date=d,
                    raw_open=None,
                    raw_high=None,
                    raw_low=None,
                    raw_close=None,
                    raw_volume=None,
                    adj_close=None,
                    adj_volume=None,
                    dividend_cash_inr=round(div_cash, 4),
                    split_factor_applied=round(cum_split, 6),
                    status="MISSING_QUOTE",
                    reasons=tuple(reasons),
                )
            )
            continue

        marker = special_map.get(d)
        if marker is not None:
            special_count += 1
            reasons.append(f"Special session: {marker.note}")

        adj_close = round(bar.close / cum_split, 4)
        adj_vol = round(bar.volume * cum_split, 2)

        if marker is not None:
            status: Literal["OK", "ADJUSTED", "SPECIAL_SESSION", "MISSING_QUOTE"] = "SPECIAL_SESSION"
        elif cum_split != 1.0 or div_cash > 0:
            status = "ADJUSTED"
        else:
            status = "OK"

        reconciled.append(
            ReconciledBar(
                session_date=d,
                raw_open=bar.open,
                raw_high=bar.high,
                raw_low=bar.low,
                raw_close=bar.close,
                raw_volume=bar.volume,
                adj_close=adj_close,
                adj_volume=adj_vol,
                dividend_cash_inr=round(div_cash, 4),
                split_factor_applied=round(cum_split, 6),
                status=status,
                reasons=tuple(reasons),
            )
        )

    return ReconciliationReport(
        symbol=symbol.upper(),
        split_count=len(splits),
        dividend_count=len(dividends),
        special_session_count=special_count,
        missing_quote_count=missing_count,
        bars=tuple(reconciled),
    )


def build_reconciliation_demo() -> ReconciliationReport:
    """Deterministic fixture illustrating split, dividend, special session & missing quote."""
    bars = [
        MarketBar(symbol="DEMO", session_date=date(2022, 10, 20), open=200.0, high=206.0, low=198.0, close=204.0, volume=1000.0),
        MarketBar(symbol="DEMO", session_date=date(2022, 10, 21), open=102.0, high=105.0, low=101.0, close=104.0, volume=2200.0),
        MarketBar(symbol="DEMO", session_date=date(2022, 10, 24), open=104.5, high=106.0, low=103.5, close=105.0, volume=800.0),
        MarketBar(symbol="DEMO", session_date=date(2022, 10, 26), open=104.0, high=106.0, low=103.0, close=105.5, volume=1900.0),
    ]
    actions = [
        CorporateAction(
            action_type="SPLIT",
            ex_date=date(2022, 10, 21),
            split_ratio=2.0,
            source="demo-exchange-notice",
            note="2-for-1 stock split",
        ),
        CorporateAction(
            action_type="DIVIDEND",
            ex_date=date(2022, 10, 26),
            dividend_inr=3.0,
            source="demo-exchange-notice",
            note="Interim dividend INR 3.00/share",
        ),
    ]
    special = [
        SessionMarker(
            session_date=date(2022, 10, 24),
            marker_type="SPECIAL_SESSION",
            note="Diwali Muhurat trading session",
        )
    ]
    expected = [
        date(2022, 10, 20),
        date(2022, 10, 21),
        date(2022, 10, 24),
        date(2022, 10, 25),
        date(2022, 10, 26),
    ]
    return reconcile_history(
        "DEMO",
        bars,
        actions=actions,
        special_sessions=special,
        expected_sessions=expected,
    )
