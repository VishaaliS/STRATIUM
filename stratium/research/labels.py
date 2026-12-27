"""Learning label auditing and purged rolling-window validation (STR-014).

Covers SPEC.md §S4 (triple-barrier baseline, hybrid 5/10/20d + MAE/MFE + fixed
adaptive-exit labels, no model feedback, censoring), §S6, §S7, and §S9 (Q13, Q15, Q20).
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from stratium import SCHEMA_VERSION
from stratium.core.contracts import PartitionType
from stratium.core.errors import PartitionDeniedError
from stratium.data.cache import MarketBar
from stratium.data.exposure import DEVELOPMENT_END

DEFAULT_LABELS_DIR = Path("data/label_audit")

BarrierOutcome = Literal["PROFIT_HIT", "LOSS_HIT", "EXPIRY", "GAP_STOP", "GAP_PROFIT", "CENSORED"]
FoldDecision = Literal["INCLUDED_TRAIN", "PURGED_OVERLAP_CUTOFF", "EMBARGO_WINDOW", "CENSORED_IMMATURE", "EVAL_SET"]


class TripleBarrierLabel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    sample_id: str
    symbol: str
    feature_cutoff_date: date
    entry_date: date
    label_end_date: date
    first_available_date: date
    entry_price_inr: float = Field(gt=0.0)
    exit_price_inr: float | None = None
    profit_barrier_pct: float = Field(gt=0.0)
    loss_barrier_pct: float = Field(gt=0.0)
    max_hold_sessions: int = Field(ge=1)
    outcome: BarrierOutcome
    hold_sessions: int = Field(ge=0)
    gross_return_pct: float | None = None
    cost_pct: float = Field(ge=0.0)
    net_return_pct: float | None = None
    ambiguous_dual_touch: bool = False
    gap_triggered: bool = False
    censored: bool = False
    note: str


class HybridOutcomeLabel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    sample_id: str
    symbol: str
    entry_date: date
    ret_5d_net_pct: float | None = None
    ret_10d_net_pct: float | None = None
    ret_20d_net_pct: float | None = None
    mae_pct: float | None = None
    mfe_pct: float | None = None
    time_to_profit_sessions: int | None = None
    adaptive_exit_sessions: int | None = None
    adaptive_exit_net_pct: float | None = None
    immature_horizons: tuple[int, ...] = ()
    model_feedback_blocked: bool = True
    note: str


class FoldSampleAudit(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    sample_id: str
    symbol: str
    feature_cutoff_date: date
    entry_date: date
    label_end_date: date
    first_available_date: date
    decision: FoldDecision
    boundary_spanning: bool = False
    reason: str


class RollingFoldAudit(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    fold_id: str
    train_start: date
    train_end: date
    embargo_sessions: int = Field(ge=0)
    eval_start: date
    eval_end: date
    included_train_count: int = Field(ge=0)
    purged_count: int = Field(ge=0)
    embargo_count: int = Field(ge=0)
    censored_count: int = Field(ge=0)
    eval_count: int = Field(ge=0)
    boundary_spanning_purged: int = Field(ge=0)
    sealed_dates_blocked: bool = True
    sample_audits: tuple[FoldSampleAudit, ...]


class LabelAuditReport(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: str = SCHEMA_VERSION
    report_id: str
    created_at_utc: str
    partition: PartitionType = PartitionType.SYNTHETIC
    scenario_name: str
    checksum: str
    profit_barrier_pct: float
    loss_barrier_pct: float
    max_hold_sessions: int
    round_trip_cost_pct: float
    sealed_cutoff_date: date
    triple_barriers: tuple[TripleBarrierLabel, ...]
    hybrid_labels: tuple[HybridOutcomeLabel, ...]
    folds: tuple[RollingFoldAudit, ...]
    failure_flags: tuple[str, ...] = ()
    summary_notes: tuple[str, ...] = ()


def guard_sealed_cutoff(target_date: date, *, max_permitted: date = DEVELOPMENT_END) -> None:
    """Block any label or fold query touching sealed/post-DEV dates."""
    if target_date > max_permitted:
        raise PartitionDeniedError(
            f"Label audit denied: date {target_date.isoformat()} exceeds permitted DEV boundary {max_permitted.isoformat()}."
        )


def compute_triple_barrier_label(
    *,
    sample_id: str,
    symbol: str,
    bars: list[MarketBar],
    entry_index: int,
    profit_barrier_pct: float = 0.05,
    loss_barrier_pct: float = 0.03,
    max_hold_sessions: int = 15,
    round_trip_cost_pct: float = 0.002,
) -> TripleBarrierLabel:
    """Compute causal triple-barrier label with gaps, ambiguous-bar handling, and censoring."""
    if entry_index < 1 or entry_index >= len(bars):
        raise ValueError("entry_index must be >= 1 and < len(bars).")

    cutoff = bars[entry_index - 1].session_date
    entry_bar = bars[entry_index]
    guard_sealed_cutoff(entry_bar.session_date)

    entry_price = entry_bar.open
    profit_price = entry_price * (1.0 + profit_barrier_pct)
    loss_price = entry_price * (1.0 - loss_barrier_pct)
    remaining = bars[entry_index : entry_index + max_hold_sessions]

    for offset, bar in enumerate(remaining):
        guard_sealed_cutoff(bar.session_date)
        sessions = offset + 1
        # Opening gaps (checked after entry bar)
        if offset > 0 and bar.open <= loss_price:
            gross = (bar.open - entry_price) / entry_price
            net = gross - round_trip_cost_pct
            return TripleBarrierLabel(
                sample_id=sample_id,
                symbol=symbol.upper(),
                feature_cutoff_date=cutoff,
                entry_date=entry_bar.session_date,
                label_end_date=bar.session_date,
                first_available_date=bar.session_date,
                entry_price_inr=round(entry_price, 4),
                exit_price_inr=round(bar.open, 4),
                profit_barrier_pct=profit_barrier_pct,
                loss_barrier_pct=loss_barrier_pct,
                max_hold_sessions=max_hold_sessions,
                outcome="GAP_STOP",
                hold_sessions=sessions,
                gross_return_pct=round(gross, 6),
                cost_pct=round_trip_cost_pct,
                net_return_pct=round(net, 6),
                gap_triggered=True,
                note=f"Opening gap ₹{bar.open:.2f} below loss barrier ₹{loss_price:.2f}.",
            )
        if offset > 0 and bar.open >= profit_price:
            gross = (bar.open - entry_price) / entry_price
            net = gross - round_trip_cost_pct
            return TripleBarrierLabel(
                sample_id=sample_id,
                symbol=symbol.upper(),
                feature_cutoff_date=cutoff,
                entry_date=entry_bar.session_date,
                label_end_date=bar.session_date,
                first_available_date=bar.session_date,
                entry_price_inr=round(entry_price, 4),
                exit_price_inr=round(bar.open, 4),
                profit_barrier_pct=profit_barrier_pct,
                loss_barrier_pct=loss_barrier_pct,
                max_hold_sessions=max_hold_sessions,
                outcome="GAP_PROFIT",
                hold_sessions=sessions,
                gross_return_pct=round(gross, 6),
                cost_pct=round_trip_cost_pct,
                net_return_pct=round(net, 6),
                gap_triggered=True,
                note=f"Opening gap ₹{bar.open:.2f} above profit barrier ₹{profit_price:.2f}.",
            )

        hit_profit = bar.high >= profit_price
        hit_loss = bar.low <= loss_price
        if hit_profit and hit_loss:
            # Ambiguous dual-touch bar: adverse-first (loss barrier).
            gross = -loss_barrier_pct
            net = gross - round_trip_cost_pct
            return TripleBarrierLabel(
                sample_id=sample_id,
                symbol=symbol.upper(),
                feature_cutoff_date=cutoff,
                entry_date=entry_bar.session_date,
                label_end_date=bar.session_date,
                first_available_date=bar.session_date,
                entry_price_inr=round(entry_price, 4),
                exit_price_inr=round(loss_price, 4),
                profit_barrier_pct=profit_barrier_pct,
                loss_barrier_pct=loss_barrier_pct,
                max_hold_sessions=max_hold_sessions,
                outcome="LOSS_HIT",
                hold_sessions=sessions,
                gross_return_pct=round(gross, 6),
                cost_pct=round_trip_cost_pct,
                net_return_pct=round(net, 6),
                ambiguous_dual_touch=True,
                note=f"Ambiguous bar {bar.session_date} touched both profit & loss barriers; resolved adverse-first (LOSS_HIT).",
            )
        if hit_loss:
            gross = -loss_barrier_pct
            net = gross - round_trip_cost_pct
            return TripleBarrierLabel(
                sample_id=sample_id,
                symbol=symbol.upper(),
                feature_cutoff_date=cutoff,
                entry_date=entry_bar.session_date,
                label_end_date=bar.session_date,
                first_available_date=bar.session_date,
                entry_price_inr=round(entry_price, 4),
                exit_price_inr=round(loss_price, 4),
                profit_barrier_pct=profit_barrier_pct,
                loss_barrier_pct=loss_barrier_pct,
                max_hold_sessions=max_hold_sessions,
                outcome="LOSS_HIT",
                hold_sessions=sessions,
                gross_return_pct=round(gross, 6),
                cost_pct=round_trip_cost_pct,
                net_return_pct=round(net, 6),
                note=f"Hit loss barrier ₹{loss_price:.2f} on session {sessions}.",
            )
        if hit_profit:
            gross = profit_barrier_pct
            net = gross - round_trip_cost_pct
            return TripleBarrierLabel(
                sample_id=sample_id,
                symbol=symbol.upper(),
                feature_cutoff_date=cutoff,
                entry_date=entry_bar.session_date,
                label_end_date=bar.session_date,
                first_available_date=bar.session_date,
                entry_price_inr=round(entry_price, 4),
                exit_price_inr=round(profit_price, 4),
                profit_barrier_pct=profit_barrier_pct,
                loss_barrier_pct=loss_barrier_pct,
                max_hold_sessions=max_hold_sessions,
                outcome="PROFIT_HIT",
                hold_sessions=sessions,
                gross_return_pct=round(gross, 6),
                cost_pct=round_trip_cost_pct,
                net_return_pct=round(net, 6),
                note=f"Hit profit barrier ₹{profit_price:.2f} on session {sessions}.",
            )

    last_bar = remaining[-1]
    if len(remaining) < max_hold_sessions:
        return TripleBarrierLabel(
            sample_id=sample_id,
            symbol=symbol.upper(),
            feature_cutoff_date=cutoff,
            entry_date=entry_bar.session_date,
            label_end_date=last_bar.session_date,
            first_available_date=last_bar.session_date,
            entry_price_inr=round(entry_price, 4),
            exit_price_inr=None,
            profit_barrier_pct=profit_barrier_pct,
            loss_barrier_pct=loss_barrier_pct,
            max_hold_sessions=max_hold_sessions,
            outcome="CENSORED",
            hold_sessions=len(remaining),
            gross_return_pct=None,
            cost_pct=round_trip_cost_pct,
            net_return_pct=None,
            censored=True,
            note=f"Censored: only {len(remaining)}/{max_hold_sessions} sessions available before window end.",
        )

    gross = (last_bar.close - entry_price) / entry_price
    net = gross - round_trip_cost_pct
    return TripleBarrierLabel(
        sample_id=sample_id,
        symbol=symbol.upper(),
        feature_cutoff_date=cutoff,
        entry_date=entry_bar.session_date,
        label_end_date=last_bar.session_date,
        first_available_date=last_bar.session_date,
        entry_price_inr=round(entry_price, 4),
        exit_price_inr=round(last_bar.close, 4),
        profit_barrier_pct=profit_barrier_pct,
        loss_barrier_pct=loss_barrier_pct,
        max_hold_sessions=max_hold_sessions,
        outcome="EXPIRY",
        hold_sessions=max_hold_sessions,
        gross_return_pct=round(gross, 6),
        cost_pct=round_trip_cost_pct,
        net_return_pct=round(net, 6),
        note=f"Expired at session {max_hold_sessions} close ₹{last_bar.close:.2f}.",
    )


def compute_hybrid_outcome_label(
    *,
    sample_id: str,
    symbol: str,
    bars: list[MarketBar],
    entry_index: int,
    round_trip_cost_pct: float = 0.002,
    fixed_adaptive_stop_pct: float = 0.04,
    fixed_adaptive_max_sessions: int = 12,
) -> HybridOutcomeLabel:
    """Compute 5/10/20-session net outcomes, MAE/MFE, time-to-profit, and fixed adaptive-exit label."""
    entry_bar = bars[entry_index]
    entry_price = entry_bar.open
    immature: list[int] = []

    def _horizon_net(h: int) -> float | None:
        idx = entry_index + h - 1
        if idx >= len(bars):
            immature.append(h)
            return None
        gross = (bars[idx].close - entry_price) / entry_price
        return round(gross - round_trip_cost_pct, 6)

    r5 = _horizon_net(5)
    r10 = _horizon_net(10)
    r20 = _horizon_net(20)

    window = bars[entry_index : min(len(bars), entry_index + 20)]
    mae = min((b.low - entry_price) / entry_price for b in window)
    mfe = max((b.high - entry_price) / entry_price for b in window)

    ttp: int | None = None
    for i, b in enumerate(window):
        if ((b.close - entry_price) / entry_price - round_trip_cost_pct) > 0:
            ttp = i + 1
            break

    # Non-circular frozen adaptive exit rule (fixed stop + fixed max hold; zero model feedback).
    ad_window = bars[entry_index : min(len(bars), entry_index + fixed_adaptive_max_sessions)]
    ad_sessions: int | None = len(ad_window)
    ad_net: float | None = None
    stop_px = entry_price * (1.0 - fixed_adaptive_stop_pct)
    for i, b in enumerate(ad_window):
        if b.low <= stop_px:
            ad_sessions = i + 1
            ad_net = round(-fixed_adaptive_stop_pct - round_trip_cost_pct, 6)
            break
    if ad_net is None and len(ad_window) == fixed_adaptive_max_sessions:
        ad_net = round(((ad_window[-1].close - entry_price) / entry_price) - round_trip_cost_pct, 6)

    note = (
        f"Immature horizons censored: {immature}. No model feedback permitted."
        if immature
        else "All 5/10/20d horizons matured. Fixed adaptive exit avoids circular model feedback."
    )
    return HybridOutcomeLabel(
        sample_id=sample_id,
        symbol=symbol.upper(),
        entry_date=entry_bar.session_date,
        ret_5d_net_pct=r5,
        ret_10d_net_pct=r10,
        ret_20d_net_pct=r20,
        mae_pct=round(mae, 6),
        mfe_pct=round(mfe, 6),
        time_to_profit_sessions=ttp,
        adaptive_exit_sessions=ad_sessions,
        adaptive_exit_net_pct=ad_net,
        immature_horizons=tuple(immature),
        model_feedback_blocked=True,
        note=note,
    )


def audit_rolling_fold(
    *,
    fold_id: str,
    train_start: date,
    train_end: date,
    eval_start: date,
    eval_end: date,
    embargo_sessions: int,
    labels: list[TripleBarrierLabel],
) -> RollingFoldAudit:
    """Split all symbols simultaneously by date and purge overlapping labels across every stock."""
    guard_sealed_cutoff(eval_end)
    audits: list[FoldSampleAudit] = []
    inc = purged = emb = cens = ev_cnt = boundary_purged = 0

    for lbl in labels:
        spans = (lbl.entry_date <= train_end) and (lbl.label_end_date > train_end or lbl.first_available_date > train_end)
        if lbl.censored:
            cens += 1
            audits.append(
                FoldSampleAudit(
                    sample_id=lbl.sample_id,
                    symbol=lbl.symbol,
                    feature_cutoff_date=lbl.feature_cutoff_date,
                    entry_date=lbl.entry_date,
                    label_end_date=lbl.label_end_date,
                    first_available_date=lbl.first_available_date,
                    decision="CENSORED_IMMATURE",
                    boundary_spanning=spans,
                    reason="Label outcome immature/censored; excluded from training & eval.",
                )
            )
        elif eval_start <= lbl.entry_date <= eval_end:
            ev_cnt += 1
            audits.append(
                FoldSampleAudit(
                    sample_id=lbl.sample_id,
                    symbol=lbl.symbol,
                    feature_cutoff_date=lbl.feature_cutoff_date,
                    entry_date=lbl.entry_date,
                    label_end_date=lbl.label_end_date,
                    first_available_date=lbl.first_available_date,
                    decision="EVAL_SET",
                    boundary_spanning=False,
                    reason=f"Entry {lbl.entry_date} inside evaluation window [{eval_start}, {eval_end}].",
                )
            )
        elif train_end < lbl.entry_date < eval_start:
            emb += 1
            audits.append(
                FoldSampleAudit(
                    sample_id=lbl.sample_id,
                    symbol=lbl.symbol,
                    feature_cutoff_date=lbl.feature_cutoff_date,
                    entry_date=lbl.entry_date,
                    label_end_date=lbl.label_end_date,
                    first_available_date=lbl.first_available_date,
                    decision="EMBARGO_WINDOW",
                    boundary_spanning=False,
                    reason=f"Entry {lbl.entry_date} falls in {embargo_sessions}-session embargo gap before eval.",
                )
            )
        elif spans:
            purged += 1
            boundary_purged += 1
            audits.append(
                FoldSampleAudit(
                    sample_id=lbl.sample_id,
                    symbol=lbl.symbol,
                    feature_cutoff_date=lbl.feature_cutoff_date,
                    entry_date=lbl.entry_date,
                    label_end_date=lbl.label_end_date,
                    first_available_date=lbl.first_available_date,
                    decision="PURGED_OVERLAP_CUTOFF",
                    boundary_spanning=True,
                    reason=(
                        f"Label ends {lbl.label_end_date} > train_end {train_end}; "
                        f"purged across ALL symbols to prevent leakage."
                    ),
                )
            )
        elif train_start <= lbl.entry_date <= train_end and lbl.first_available_date <= train_end:
            inc += 1
            audits.append(
                FoldSampleAudit(
                    sample_id=lbl.sample_id,
                    symbol=lbl.symbol,
                    feature_cutoff_date=lbl.feature_cutoff_date,
                    entry_date=lbl.entry_date,
                    label_end_date=lbl.label_end_date,
                    first_available_date=lbl.first_available_date,
                    decision="INCLUDED_TRAIN",
                    boundary_spanning=False,
                    reason=f"Outcome available {lbl.first_available_date} <= train_end {train_end}.",
                )
            )

    return RollingFoldAudit(
        fold_id=fold_id,
        train_start=train_start,
        train_end=train_end,
        embargo_sessions=embargo_sessions,
        eval_start=eval_start,
        eval_end=eval_end,
        included_train_count=inc,
        purged_count=purged,
        embargo_count=emb,
        censored_count=cens,
        eval_count=ev_cnt,
        boundary_spanning_purged=boundary_purged,
        sealed_dates_blocked=True,
        sample_audits=tuple(audits),
    )


def _synth_series(symbol: str, start: date, count: int, base: float, drift: float) -> list[MarketBar]:
    bars: list[MarketBar] = []
    cur = start
    px = base
    for i in range(count):
        while cur.weekday() >= 5:
            cur += timedelta(days=1)
        o = round(px, 2)
        c = round(px * (1.0 + drift), 2)
        h = round(max(o, c) * 1.012, 2)
        l = round(min(o, c) * 0.991, 2)
        bars.append(MarketBar(symbol=symbol.upper(), session_date=cur, open=o, high=h, low=l, close=c, volume=500_000))
        px = c
        cur += timedelta(days=1)
    return bars


def _checksum(payload: dict[str, object]) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode("utf-8")).hexdigest()


def build_label_audit_success_fixture() -> LabelAuditReport:
    """Multi-symbol purged rolling-window & hybrid-label fixture (INFY & TCS)."""
    infy = _synth_series("INFY", date(2022, 9, 1), 45, 1500.0, 0.004)
    tcs = _synth_series("TCS", date(2022, 9, 1), 45, 3200.0, -0.0025)

    # Indices chosen so entry_idx=1 is clean train, entry_idx=16 spans train_end, entry_idx=28 is eval
    train_end = infy[20].session_date
    eval_start = infy[26].session_date
    eval_end = infy[42].session_date

    lbls = [
        compute_triple_barrier_label(sample_id="INFY-TRAIN-1", symbol="INFY", bars=infy, entry_index=1),
        compute_triple_barrier_label(sample_id="TCS-TRAIN-1", symbol="TCS", bars=tcs, entry_index=1),
        compute_triple_barrier_label(sample_id="INFY-BOUNDARY-1", symbol="INFY", bars=infy, entry_index=16),
        compute_triple_barrier_label(sample_id="TCS-BOUNDARY-1", symbol="TCS", bars=tcs, entry_index=16),
        compute_triple_barrier_label(sample_id="INFY-EVAL-1", symbol="INFY", bars=infy, entry_index=28),
    ]
    hybs = [
        compute_hybrid_outcome_label(sample_id="INFY-TRAIN-1", symbol="INFY", bars=infy, entry_index=1),
        compute_hybrid_outcome_label(sample_id="TCS-TRAIN-1", symbol="TCS", bars=tcs, entry_index=1),
        compute_hybrid_outcome_label(sample_id="INFY-EVAL-1", symbol="INFY", bars=infy, entry_index=28),
    ]
    fold = audit_rolling_fold(
        fold_id="fold-2022-q4",
        train_start=infy[0].session_date,
        train_end=train_end,
        eval_start=eval_start,
        eval_end=eval_end,
        embargo_sessions=5,
        labels=lbls,
    )
    cs = _checksum({"report_id": "fx-str-014-fold-label-audit", "fold": fold.model_dump(mode="json")})
    return LabelAuditReport(
        report_id="fx-str-014-fold-label-audit",
        created_at_utc=datetime.now(timezone.utc).isoformat(),
        partition=PartitionType.SYNTHETIC,
        scenario_name="Success · Purged Rolling Fold & Hybrid Outcome Audit (INFY + TCS)",
        checksum=cs,
        profit_barrier_pct=0.05,
        loss_barrier_pct=0.03,
        max_hold_sessions=15,
        round_trip_cost_pct=0.002,
        sealed_cutoff_date=DEVELOPMENT_END,
        triple_barriers=tuple(lbls),
        hybrid_labels=tuple(hybs),
        folds=(fold,),
        summary_notes=(
            "Both INFY-BOUNDARY-1 and TCS-BOUNDARY-1 span train_end and are PURGED across all symbols.",
            "Hybrid 5/10/20d labels use a fixed non-circular adaptive exit rule with model_feedback_blocked=True.",
        ),
    )


def build_label_audit_failure_fixture() -> LabelAuditReport:
    """Edge-case fixture: gap-stop, ambiguous dual-touch bar, censored 20d label."""
    bars = _synth_series("INFY", date(2022, 11, 1), 10, 1500.0, 0.001)
    # Force bar[2] to be an ambiguous dual-touch bar (hits both +5% and -3%)
    b2 = bars[2]
    bars[2] = b2.model_copy(update={"high": round(bars[1].open * 1.07, 2), "low": round(bars[1].open * 0.94, 2)})
    # Force bar[5] to gap down through stop for sample starting at bar[4]
    b5 = bars[5]
    bars[5] = b5.model_copy(update={"open": round(bars[4].open * 0.92, 2), "low": round(bars[4].open * 0.91, 2)})

    lbl_amb = compute_triple_barrier_label(sample_id="INFY-AMBIG-BAR", symbol="INFY", bars=bars, entry_index=1)
    lbl_gap = compute_triple_barrier_label(sample_id="INFY-GAP-STOP", symbol="INFY", bars=bars, entry_index=4)
    lbl_cens = compute_triple_barrier_label(sample_id="INFY-CENSORED", symbol="INFY", bars=bars, entry_index=7)
    hyb_cens = compute_hybrid_outcome_label(sample_id="INFY-CENSORED", symbol="INFY", bars=bars, entry_index=7)

    fold = audit_rolling_fold(
        fold_id="fold-2022-edge",
        train_start=bars[0].session_date,
        train_end=bars[4].session_date,
        eval_start=bars[6].session_date,
        eval_end=bars[9].session_date,
        embargo_sessions=1,
        labels=[lbl_amb, lbl_gap, lbl_cens],
    )
    cs = _checksum({"report_id": "fx-str-014-edge-cases", "fold": fold.model_dump(mode="json")})
    return LabelAuditReport(
        report_id="fx-str-014-edge-cases",
        created_at_utc=datetime.now(timezone.utc).isoformat(),
        partition=PartitionType.SYNTHETIC,
        scenario_name="Failure · Ambiguous Dual-Touch, Gap-Stop & Censored Horizons",
        checksum=cs,
        profit_barrier_pct=0.05,
        loss_barrier_pct=0.03,
        max_hold_sessions=15,
        round_trip_cost_pct=0.002,
        sealed_cutoff_date=DEVELOPMENT_END,
        triple_barriers=(lbl_amb, lbl_gap, lbl_cens),
        hybrid_labels=(hyb_cens,),
        folds=(fold,),
        failure_flags=(
            "AMBIGUOUS_DUAL_TOUCH_ADVERSE_FIRST",
            "GAP_STOP_OVERSHOOT",
            "CENSORED_IMMATURE_EXCLUDED",
            "SEALED_DATE_BOUNDARY_ENFORCED",
        ),
        summary_notes=(
            "INFY-AMBIG-BAR touches both +5% and -3% on the same bar -> resolved adverse-first as LOSS_HIT.",
            "INFY-GAP-STOP gaps down at open -> recorded as GAP_STOP at open price.",
            "INFY-CENSORED has < 15 sessions remaining -> outcome=CENSORED, excluded from training.",
        ),
    )


def save_label_audit_report(
    report: LabelAuditReport,
    base_dir: Path | str = DEFAULT_LABELS_DIR,
) -> Path:
    target_dir = Path(base_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    target_path = target_dir / f"{report.report_id}.json"
    payload = json.dumps(report.model_dump(mode="json"), indent=2, sort_keys=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".labels-", suffix=".tmp", dir=str(target_dir))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(payload)
        os.replace(tmp_name, target_path)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
    return target_path
