"""Point-in-time external signal evaluation (STR-019).

Evaluates one representative series per external signal type (dated filings,
macro release vintage, and dated news sentiment) using a single shared as-of
adapter. Every challenger occupies an existing S3 factor slot — strictly no
sixth vote — and never invents coverage when rights, lag, or history fail.
"""

from __future__ import annotations

import json
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from stratium import SCHEMA_VERSION
from stratium.factors.s3_controls import FACTOR_KEYS

DEFAULT_EXTERNAL_SIGNALS_DIR = Path("data/external_signals")
EQUAL_SLOT_WEIGHT = 0.20
ONE_WAY_COST_BPS = 10.0

SignalType = Literal["fundamentals", "macro", "sentiment"]
EligibilityStatus = Literal[
    "ELIGIBLE",
    "SUPERSEDED_REVISION",
    "DEDUP_DROPPED",
    "REJECTED_LATE_RELEASE",
    "REJECTED_RIGHTS",
    "REJECTED_MISSING_VALUE",
]
VariantStatus = Literal[
    "EVALUATED",
    "DISABLED_FALLBACK",
    "REJECTED_SOURCE",
]


class ExternalReleaseRecord(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    record_id: str
    source_id: str
    signal_type: SignalType
    symbol: str | None = None
    event_date: date
    available_at_utc: str
    original_timezone: str = "Asia/Kolkata"
    retrieved_at_utc: str
    release_lag_days: int = Field(ge=0)
    vintage_seq: int = Field(ge=1, default=1)
    value: float | None = None
    canonical_dedup_key: str | None = None
    headline: str | None = None
    permitted: bool = True
    license_note: str


class ReleaseAuditEntry(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    record_id: str
    source_id: str
    signal_type: SignalType
    symbol: str | None = None
    event_date: date
    cutoff_utc: str
    available_at_utc: str
    vintage_seq: int
    status: EligibilityStatus
    reason: str


class RejectedSourceRecord(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    source_id: str
    signal_type: SignalType
    reason_code: str
    license_note: str
    reproducible_note: str


class PriceControlBar(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    session_date: date
    cutoff_utc: str
    symbol: str
    base_votes: dict[str, int]
    next_session_return: float


class ExternalSignalVariantResult(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    signal_type: SignalType
    source_id: str
    series_name: str
    replaced_slot: str
    active_slot_count: int = Field(default=5)
    sixth_vote_blocked: bool = True
    original_timezone: str
    license_and_rights: str
    release_lag_summary: str
    revision_policy: str
    total_observations: int = Field(ge=0)
    covered_observations: int = Field(ge=0)
    coverage_pct: float = Field(ge=0.0, le=1.0)
    fallback_count: int = Field(ge=0)
    late_releases_blocked: int = Field(ge=0)
    revisions_superseded: int = Field(ge=0)
    duplicates_dropped: int = Field(ge=0)
    rights_rejected: int = Field(ge=0)
    changed_votes_count: int = Field(ge=0)
    net_return_control_pct: float
    net_return_variant_pct: float
    delta_net_return_pct: float
    costs_control_inr: float = Field(ge=0.0)
    costs_variant_inr: float = Field(ge=0.0)
    status: VariantStatus
    verdict_note: str


class ExternalSignalsReport(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: str = SCHEMA_VERSION
    report_id: str
    partition: str = "SYNTHETIC"
    mode: Literal["success", "failure"]
    adapter_id: str = "as-of-vintage-adapter-v1"
    buy_threshold: float = 0.60
    one_way_cost_bps: float = ONE_WAY_COST_BPS
    capital_inr: float = 1_000_000.0
    five_slot_invariant_verified: bool
    no_invented_coverage_verified: bool = True
    variants: tuple[ExternalSignalVariantResult, ...]
    rejected_sources: tuple[RejectedSourceRecord, ...]
    release_audit: tuple[ReleaseAuditEntry, ...]
    summary_notes: tuple[str, ...]


def _parse_utc(ts: str) -> datetime:
    dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _sign(val: float) -> int:
    if val > 1e-12:
        return 1
    if val < -1e-12:
        return -1
    return 0


def select_as_of_vintages(
    records: list[ExternalReleaseRecord],
    *,
    cutoff_utc: str,
    signal_type: SignalType,
    symbol: str | None = None,
) -> tuple[list[ExternalReleaseRecord], list[ReleaseAuditEntry]]:
    """Shared as-of adapter enforcing rights, publication cutoff, dedup, and latest revision vintage."""
    cutoff_dt = _parse_utc(cutoff_utc)
    audit: list[ReleaseAuditEntry] = []
    candidates: list[ExternalReleaseRecord] = []

    for rec in records:
        if rec.signal_type != signal_type:
            continue
        if symbol is not None and rec.symbol != symbol:
            continue
        if not rec.permitted:
            audit.append(
                ReleaseAuditEntry(
                    record_id=rec.record_id,
                    source_id=rec.source_id,
                    signal_type=rec.signal_type,
                    symbol=rec.symbol,
                    event_date=rec.event_date,
                    cutoff_utc=cutoff_utc,
                    available_at_utc=rec.available_at_utc,
                    vintage_seq=rec.vintage_seq,
                    status="REJECTED_RIGHTS",
                    reason="Source lacks permitted historical redistribution/use rights.",
                )
            )
            continue
        if _parse_utc(rec.available_at_utc) > cutoff_dt:
            audit.append(
                ReleaseAuditEntry(
                    record_id=rec.record_id,
                    source_id=rec.source_id,
                    signal_type=rec.signal_type,
                    symbol=rec.symbol,
                    event_date=rec.event_date,
                    cutoff_utc=cutoff_utc,
                    available_at_utc=rec.available_at_utc,
                    vintage_seq=rec.vintage_seq,
                    status="REJECTED_LATE_RELEASE",
                    reason="Publication timestamp is strictly after decision cutoff.",
                )
            )
            continue
        if rec.value is None:
            audit.append(
                ReleaseAuditEntry(
                    record_id=rec.record_id,
                    source_id=rec.source_id,
                    signal_type=rec.signal_type,
                    symbol=rec.symbol,
                    event_date=rec.event_date,
                    cutoff_utc=cutoff_utc,
                    available_at_utc=rec.available_at_utc,
                    vintage_seq=rec.vintage_seq,
                    status="REJECTED_MISSING_VALUE",
                    reason="Missing value; refusing to invent coverage.",
                )
            )
            continue
        candidates.append(rec)

    if signal_type == "sentiment":
        # Deduplicate news stories by canonical key (or normalized headline + event_date).
        seen_keys: set[str] = set()
        eligible: list[ExternalReleaseRecord] = []
        ordered = sorted(
            candidates,
            key=lambda r: (_parse_utc(r.available_at_utc), r.record_id),
        )
        for rec in ordered:
            key = (
                rec.canonical_dedup_key
                or f"{rec.event_date.isoformat()}|{(rec.headline or '').strip().lower()}"
            )
            if key in seen_keys:
                audit.append(
                    ReleaseAuditEntry(
                        record_id=rec.record_id,
                        source_id=rec.source_id,
                        signal_type=rec.signal_type,
                        symbol=rec.symbol,
                        event_date=rec.event_date,
                        cutoff_utc=cutoff_utc,
                        available_at_utc=rec.available_at_utc,
                        vintage_seq=rec.vintage_seq,
                        status="DEDUP_DROPPED",
                        reason=f"Duplicate news story key '{key}' dropped.",
                    )
                )
                continue
            seen_keys.add(key)
            eligible.append(rec)
            audit.append(
                ReleaseAuditEntry(
                    record_id=rec.record_id,
                    source_id=rec.source_id,
                    signal_type=rec.signal_type,
                    symbol=rec.symbol,
                    event_date=rec.event_date,
                    cutoff_utc=cutoff_utc,
                    available_at_utc=rec.available_at_utc,
                    vintage_seq=rec.vintage_seq,
                    status="ELIGIBLE",
                    reason="Permitted, pre-cutoff, deduplicated news item.",
                )
            )
        return eligible, audit

    # Fundamentals & macro: keep highest vintage_seq available as of cutoff per (symbol, event_date).
    grouped: dict[tuple[str | None, date], list[ExternalReleaseRecord]] = {}
    for rec in candidates:
        grouped.setdefault((rec.symbol, rec.event_date), []).append(rec)

    eligible = []
    for key in sorted(grouped, key=lambda k: (k[0] or "", k[1])):
        group = sorted(
            grouped[key],
            key=lambda r: (r.vintage_seq, _parse_utc(r.available_at_utc), r.record_id),
        )
        latest = group[-1]
        for older in group[:-1]:
            audit.append(
                ReleaseAuditEntry(
                    record_id=older.record_id,
                    source_id=older.source_id,
                    signal_type=older.signal_type,
                    symbol=older.symbol,
                    event_date=older.event_date,
                    cutoff_utc=cutoff_utc,
                    available_at_utc=older.available_at_utc,
                    vintage_seq=older.vintage_seq,
                    status="SUPERSEDED_REVISION",
                    reason=f"Superseded as-of cutoff by vintage {latest.vintage_seq} ({latest.record_id}).",
                )
            )
        eligible.append(latest)
        audit.append(
            ReleaseAuditEntry(
                record_id=latest.record_id,
                source_id=latest.source_id,
                signal_type=latest.signal_type,
                symbol=latest.symbol,
                event_date=latest.event_date,
                cutoff_utc=cutoff_utc,
                available_at_utc=latest.available_at_utc,
                vintage_seq=latest.vintage_seq,
                status="ELIGIBLE",
                reason=f"Latest permitted vintage ({latest.vintage_seq}) known at cutoff.",
            )
        )
    return eligible, audit


def _eval_variant(
    bars: list[PriceControlBar],
    records: list[ExternalReleaseRecord],
    *,
    signal_type: SignalType,
    source_id: str,
    series_name: str,
    replaced_slot: str,
    original_timezone: str,
    license_and_rights: str,
    release_lag_summary: str,
    revision_policy: str,
    buy_threshold: float,
    capital_inr: float,
    min_coverage_pct: float = 0.50,
) -> tuple[ExternalSignalVariantResult, list[ReleaseAuditEntry], RejectedSourceRecord | None]:
    assert replaced_slot in FACTOR_KEYS, f"Unknown slot {replaced_slot}"
    cost_rate = ONE_WAY_COST_BPS / 10_000.0
    symbols = sorted({b.symbol for b in bars})
    slot_cap = capital_inr / max(len(symbols), 1)

    total_obs = 0
    covered = 0
    fb_count = 0
    changed = 0
    ctrl_pnl = 0.0
    var_pnl = 0.0
    ctrl_cost = 0.0
    var_cost = 0.0
    prev_ctrl: dict[str, bool] = {}
    prev_var: dict[str, bool] = {}

    late_blocked_ids: set[str] = set()
    superseded_ids: set[str] = set()
    dedup_ids: set[str] = set()
    rights_rejected_ids: set[str] = set()
    all_audit: list[ReleaseAuditEntry] = []

    for bar in sorted(bars, key=lambda b: (b.session_date, b.symbol)):
        total_obs += 1
        sym_filter = bar.symbol if signal_type in ("fundamentals", "sentiment") else None
        eligible, entries = select_as_of_vintages(
            records,
            cutoff_utc=bar.cutoff_utc,
            signal_type=signal_type,
            symbol=sym_filter,
        )
        all_audit.extend(entries)
        for e in entries:
            if e.status == "REJECTED_LATE_RELEASE":
                late_blocked_ids.add(e.record_id)
            elif e.status == "SUPERSEDED_REVISION":
                superseded_ids.add(e.record_id)
            elif e.status == "DEDUP_DROPPED":
                dedup_ids.add(e.record_id)
            elif e.status == "REJECTED_RIGHTS":
                rights_rejected_ids.add(e.record_id)

        ctrl_vote = bar.base_votes[replaced_slot]
        if not eligible:
            fb_count += 1
            var_vote = ctrl_vote
        else:
            covered += 1
            if signal_type == "fundamentals":
                # Pick latest event_date vintage known at cutoff; ROE >= 15% => +1, <= 8% => -1, else 0.
                latest_f = max(eligible, key=lambda r: (r.event_date, r.vintage_seq))
                assert latest_f.value is not None
                var_vote = 1 if latest_f.value >= 15.0 else (-1 if latest_f.value <= 8.0 else 0)
            elif signal_type == "macro":
                # Macro regime (e.g., CPI YoY %): <= 5.0% supportive (+1), >= 6.0% restrictive (-1), else 0.
                latest_m = max(eligible, key=lambda r: (r.event_date, r.vintage_seq))
                assert latest_m.value is not None
                var_vote = 1 if latest_m.value <= 5.0 else (-1 if latest_m.value >= 6.0 else 0)
            else:
                # Sentiment: average deduplicated headline tone for the session or recent window.
                avg_tone = sum((r.value or 0.0) for r in eligible) / len(eligible)
                var_vote = _sign(avg_tone)

        if var_vote != ctrl_vote:
            changed += 1

        ctrl_score = sum(EQUAL_SLOT_WEIGHT * bar.base_votes[k] for k in FACTOR_KEYS)
        var_score = sum(
            EQUAL_SLOT_WEIGHT * (var_vote if k == replaced_slot else bar.base_votes[k])
            for k in FACTOR_KEYS
        )
        ctrl_buy = ctrl_score >= buy_threshold
        var_buy = var_score >= buy_threshold

        c_turn = 1.0 if ctrl_buy != prev_ctrl.get(bar.symbol, False) else 0.0
        v_turn = 1.0 if var_buy != prev_var.get(bar.symbol, False) else 0.0
        ctrl_cost += slot_cap * cost_rate * c_turn
        var_cost += slot_cap * cost_rate * v_turn
        ctrl_pnl += (slot_cap * bar.next_session_return if ctrl_buy else 0.0) - slot_cap * cost_rate * c_turn
        var_pnl += (slot_cap * bar.next_session_return if var_buy else 0.0) - slot_cap * cost_rate * v_turn
        prev_ctrl[bar.symbol] = ctrl_buy
        prev_var[bar.symbol] = var_buy

    coverage_pct = (covered / total_obs) if total_obs > 0 else 0.0
    ctrl_ret = ctrl_pnl / capital_inr
    var_ret = var_pnl / capital_inr
    rejected: RejectedSourceRecord | None = None

    if len(rights_rejected_ids) > 0 and covered == 0:
        status: VariantStatus = "REJECTED_SOURCE"
        verdict = (
            f"Source rejected reproducibly: unpermitted data rights ({len(rights_rejected_ids)} blocked); "
            "retained price control with zero invented coverage."
        )
        rejected = RejectedSourceRecord(
            source_id=source_id,
            signal_type=signal_type,
            reason_code="UNPERMITTED_RIGHTS",
            license_note=license_and_rights,
            reproducible_note="All records failed permitted-use check before as-of join.",
        )
    elif coverage_pct < min_coverage_pct:
        status = "DISABLED_FALLBACK"
        verdict = (
            f"Disabled due to sparse/unavailable as-of coverage ({coverage_pct:.1%} < {min_coverage_pct:.0%}); "
            "fell back safely to price control."
        )
        rejected = RejectedSourceRecord(
            source_id=source_id,
            signal_type=signal_type,
            reason_code="INSUFFICIENT_AS_OF_COVERAGE",
            license_note=license_and_rights,
            reproducible_note=f"Eligible coverage {coverage_pct:.1%} below minimum {min_coverage_pct:.0%}.",
        )
    else:
        status = "EVALUATED"
        delta = var_ret - ctrl_ret
        verdict = (
            f"Evaluated strictly as-of with {coverage_pct:.1%} coverage "
            f"(Δ net return {delta:+.2%} vs price control; {changed} changed votes)."
        )

    result = ExternalSignalVariantResult(
        signal_type=signal_type,
        source_id=source_id,
        series_name=series_name,
        replaced_slot=replaced_slot,
        active_slot_count=len(FACTOR_KEYS),
        sixth_vote_blocked=True,
        original_timezone=original_timezone,
        license_and_rights=license_and_rights,
        release_lag_summary=release_lag_summary,
        revision_policy=revision_policy,
        total_observations=total_obs,
        covered_observations=covered,
        coverage_pct=round(coverage_pct, 6),
        fallback_count=fb_count,
        late_releases_blocked=len(late_blocked_ids),
        revisions_superseded=len(superseded_ids),
        duplicates_dropped=len(dedup_ids),
        rights_rejected=len(rights_rejected_ids),
        changed_votes_count=changed,
        net_return_control_pct=round(ctrl_ret, 6),
        net_return_variant_pct=round(var_ret, 6),
        delta_net_return_pct=round(var_ret - ctrl_ret, 6),
        costs_control_inr=round(ctrl_cost, 2),
        costs_variant_inr=round(var_cost, 2),
        status=status,
        verdict_note=verdict,
    )
    return result, all_audit, rejected


def _dedup_audit_sample(entries: list[ReleaseAuditEntry], limit: int = 24) -> tuple[ReleaseAuditEntry, ...]:
    """Keep a compact, representative audit trail showing every distinct status encountered."""
    seen: set[tuple[str, str]] = set()
    picked: list[ReleaseAuditEntry] = []
    # Prioritize interesting non-eligible statuses first so UI & reviewers see them clearly.
    priority = {
        "REJECTED_RIGHTS": 0,
        "REJECTED_LATE_RELEASE": 1,
        "SUPERSEDED_REVISION": 2,
        "DEDUP_DROPPED": 3,
        "REJECTED_MISSING_VALUE": 4,
        "ELIGIBLE": 5,
    }
    for e in sorted(entries, key=lambda x: (priority[x.status], x.cutoff_utc, x.record_id)):
        key = (e.record_id, e.status)
        if key in seen:
            continue
        seen.add(key)
        picked.append(e)
        if len(picked) >= limit:
            break
    return tuple(picked)


def evaluate_external_signals(
    bars: list[PriceControlBar],
    records: list[ExternalReleaseRecord],
    *,
    report_id: str,
    mode: Literal["success", "failure"],
    buy_threshold: float = 0.60,
    capital_inr: float = 1_000_000.0,
) -> ExternalSignalsReport:
    """Run all three point-in-time external signal evaluations through one shared adapter."""
    specs = [
        (
            "fundamentals",
            "nse-filing-roe-vintage",
            "Quarterly ROE (filing vintages)",
            "relative_performance",
            "Asia/Kolkata (IST → UTC)",
            "Permitted public filing summary (no raw redistribution)",
            "45-day conservative delay post fiscal quarter end",
            "Use latest restatement vintage with available_at <= cutoff",
        ),
        (
            "macro",
            "mospi-india-cpi-yoy-vintage",
            "India CPI YoY % (release vintages)",
            "conditions",
            "Asia/Kolkata (17:30 IST → 12:00 UTC)",
            "Public statistical release; attribution required",
            "12–15 day lag post reference month end",
            "First release vs revised vintage strictly gated by available_at",
        ),
        (
            "sentiment",
            "permitted-news-headline-tone",
            "Dated news tone (deduplicated)",
            "conditions",
            "Asia/Kolkata (IST → UTC)",
            "Fixture/permitted headline metadata only; reject unpermitted feeds",
            "Same-day pre-close cutoff (15:30 IST / 10:00 UTC)",
            "Keep earliest eligible canonical story; drop duplicates",
        ),
    ]

    variants: list[ExternalSignalVariantResult] = []
    rejected_sources: list[RejectedSourceRecord] = []
    all_audit: list[ReleaseAuditEntry] = []

    for sig_type, src_id, name, slot, tz, rights, lag, rev_pol in specs:
        res, audit, rej = _eval_variant(
            bars,
            records,
            signal_type=sig_type,  # type: ignore[arg-type]
            source_id=src_id,
            series_name=name,
            replaced_slot=slot,
            original_timezone=tz,
            license_and_rights=rights,
            release_lag_summary=lag,
            revision_policy=rev_pol,
            buy_threshold=buy_threshold,
            capital_inr=capital_inr,
        )
        variants.append(res)
        all_audit.extend(audit)
        if rej is not None:
            rejected_sources.append(rej)

    five_slot_ok = all(
        v.active_slot_count == 5 and v.sixth_vote_blocked and v.replaced_slot in FACTOR_KEYS
        for v in variants
    )
    return ExternalSignalsReport(
        report_id=report_id,
        partition="SYNTHETIC",
        mode=mode,
        buy_threshold=buy_threshold,
        capital_inr=capital_inr,
        five_slot_invariant_verified=five_slot_ok,
        variants=tuple(variants),
        rejected_sources=tuple(rejected_sources),
        release_audit=_dedup_audit_sample(all_audit),
        summary_notes=(
            "Single shared as-of adapter enforces rights, UTC cutoff, deduplication, and revision vintage selection.",
            "Every external variant replaces exactly one existing S3 slot (no sixth vote permitted).",
            "Sparse, late, or unpermitted feeds disable/reject reproducibly without inventing coverage.",
        ),
    )


def _synth_bars() -> list[PriceControlBar]:
    dates = [
        date(2024, 5, 13),
        date(2024, 5, 14),
        date(2024, 5, 15),
        date(2024, 5, 16),
        date(2024, 5, 17),
        date(2024, 5, 20),
    ]
    bars: list[PriceControlBar] = []
    for i, d in enumerate(dates):
        cutoff = f"{d.isoformat()}T10:00:00Z"  # 15:30 IST NSE close
        bars.append(
            PriceControlBar(
                session_date=d,
                cutoff_utc=cutoff,
                symbol="INFY",
                base_votes={
                    "direction": 1,
                    "strength": 1,
                    "participation": 1 if i % 2 == 0 else 0,
                    "relative_performance": 0,
                    "conditions": 1 if i < 4 else -1,
                },
                next_session_return=0.006 if i < 4 else -0.005,
            )
        )
        bars.append(
            PriceControlBar(
                session_date=d,
                cutoff_utc=cutoff,
                symbol="TCS",
                base_votes={
                    "direction": 1,
                    "strength": 0 if i < 3 else 1,
                    "participation": 1,
                    "relative_performance": 1,
                    "conditions": 1 if i < 4 else -1,
                },
                next_session_return=0.004 if i % 2 == 0 else -0.002,
            )
        )
    return bars


def build_external_signals_success_fixture() -> ExternalSignalsReport:
    bars = _synth_bars()
    records = [
        # Fundamentals: INFY original filing available May 13; restatement available May 16.
        ExternalReleaseRecord(
            record_id="FUND-INFY-Q4-V1",
            source_id="nse-filing-roe-vintage",
            signal_type="fundamentals",
            symbol="INFY",
            event_date=date(2024, 3, 31),
            available_at_utc="2024-05-12T12:00:00Z",
            retrieved_at_utc="2024-05-13T03:00:00Z",
            release_lag_days=42,
            vintage_seq=1,
            value=18.2,
            license_note="Permitted filing summary",
        ),
        ExternalReleaseRecord(
            record_id="FUND-INFY-Q4-V2",
            source_id="nse-filing-roe-vintage",
            signal_type="fundamentals",
            symbol="INFY",
            event_date=date(2024, 3, 31),
            available_at_utc="2024-05-16T06:00:00Z",
            retrieved_at_utc="2024-05-16T07:00:00Z",
            release_lag_days=46,
            vintage_seq=2,
            value=7.4,  # Restated lower — must NOT leak before May 16
            license_note="Permitted filing restatement",
        ),
        # TCS sparse: only available May 15 (fallback on May 13-14).
        ExternalReleaseRecord(
            record_id="FUND-TCS-Q4-V1",
            source_id="nse-filing-roe-vintage",
            signal_type="fundamentals",
            symbol="TCS",
            event_date=date(2024, 3, 31),
            available_at_utc="2024-05-15T09:00:00Z",
            retrieved_at_utc="2024-05-15T09:30:00Z",
            release_lag_days=45,
            vintage_seq=1,
            value=21.5,
            license_note="Permitted filing summary",
        ),
        # Macro: CPI release available May 13 12:00 UTC (17:30 IST — after May 13 10:00 UTC close).
        ExternalReleaseRecord(
            record_id="MACRO-CPI-APR-V1",
            source_id="mospi-india-cpi-yoy-vintage",
            signal_type="macro",
            symbol=None,
            event_date=date(2024, 4, 30),
            available_at_utc="2024-05-13T12:00:00Z",
            retrieved_at_utc="2024-05-13T12:30:00Z",
            release_lag_days=13,
            vintage_seq=1,
            value=4.8,
            license_note="Public MoSPI release",
        ),
        ExternalReleaseRecord(
            record_id="MACRO-CPI-APR-V2",
            source_id="mospi-india-cpi-yoy-vintage",
            signal_type="macro",
            symbol=None,
            event_date=date(2024, 4, 30),
            available_at_utc="2024-05-17T08:00:00Z",
            retrieved_at_utc="2024-05-17T08:30:00Z",
            release_lag_days=17,
            vintage_seq=2,
            value=6.2,  # Revised restrictive — invisible before May 17
            license_note="Public MoSPI revised vintage",
        ),
        # Sentiment: duplicate headline dropped, late post-close headline excluded.
        ExternalReleaseRecord(
            record_id="NEWS-INFY-1",
            source_id="permitted-news-headline-tone",
            signal_type="sentiment",
            symbol="INFY",
            event_date=date(2024, 5, 13),
            available_at_utc="2024-05-13T05:00:00Z",
            retrieved_at_utc="2024-05-13T05:05:00Z",
            release_lag_days=0,
            value=1.0,
            canonical_dedup_key="infy-order-win-2024-05-13",
            headline="INFY reports steady enterprise deal win",
            license_note="Permitted synthetic headline metadata",
        ),
        ExternalReleaseRecord(
            record_id="NEWS-INFY-1-DUP",
            source_id="permitted-news-headline-tone",
            signal_type="sentiment",
            symbol="INFY",
            event_date=date(2024, 5, 13),
            available_at_utc="2024-05-13T06:00:00Z",
            retrieved_at_utc="2024-05-13T06:05:00Z",
            release_lag_days=0,
            value=1.0,
            canonical_dedup_key="infy-order-win-2024-05-13",
            headline="INFY reports steady enterprise deal win (syndicated copy)",
            license_note="Permitted synthetic headline metadata",
        ),
        ExternalReleaseRecord(
            record_id="NEWS-TCS-1",
            source_id="permitted-news-headline-tone",
            signal_type="sentiment",
            symbol="TCS",
            event_date=date(2024, 5, 14),
            available_at_utc="2024-05-14T08:00:00Z",
            retrieved_at_utc="2024-05-14T08:05:00Z",
            release_lag_days=0,
            value=-1.0,
            canonical_dedup_key="tcs-margin-note-2024-05-14",
            headline="TCS flags near-term discretionary caution",
            license_note="Permitted synthetic headline metadata",
        ),
        ExternalReleaseRecord(
            record_id="NEWS-TCS-LATE",
            source_id="permitted-news-headline-tone",
            signal_type="sentiment",
            symbol="TCS",
            event_date=date(2024, 5, 20),
            available_at_utc="2024-05-20T14:00:00Z",  # After final cutoff 10:00 UTC
            retrieved_at_utc="2024-05-20T14:05:00Z",
            release_lag_days=0,
            value=1.0,
            canonical_dedup_key="tcs-after-close-2024-05-20",
            headline="TCS post-close announcement",
            license_note="Permitted synthetic headline metadata",
        ),
    ]
    return evaluate_external_signals(
        bars,
        records,
        report_id="fx-str-019-external-signals-success",
        mode="success",
    )


def build_external_signals_failure_fixture() -> ExternalSignalsReport:
    bars = _synth_bars()
    records = [
        # Late-only fundamental filing (unavailable for entire eval window -> DISABLED_FALLBACK).
        ExternalReleaseRecord(
            record_id="FUND-LATE-ONLY",
            source_id="nse-filing-roe-vintage",
            signal_type="fundamentals",
            symbol="INFY",
            event_date=date(2024, 3, 31),
            available_at_utc="2024-06-30T12:00:00Z",
            retrieved_at_utc="2024-07-01T00:00:00Z",
            release_lag_days=91,
            vintage_seq=1,
            value=20.0,
            license_note="Permitted but delayed past window",
        ),
        # Unpermitted macro feed -> REJECTED_SOURCE.
        ExternalReleaseRecord(
            record_id="MACRO-RESTRICTED",
            source_id="mospi-india-cpi-yoy-vintage",
            signal_type="macro",
            symbol=None,
            event_date=date(2024, 4, 30),
            available_at_utc="2024-05-12T10:00:00Z",
            retrieved_at_utc="2024-05-12T10:30:00Z",
            release_lag_days=12,
            vintage_seq=1,
            value=4.5,
            permitted=False,
            license_note="Restricted commercial redistribution terms",
        ),
        # Missing news feed (no usable values) -> DISABLED_FALLBACK.
        ExternalReleaseRecord(
            record_id="NEWS-MISSING-VAL",
            source_id="permitted-news-headline-tone",
            signal_type="sentiment",
            symbol="INFY",
            event_date=date(2024, 5, 13),
            available_at_utc="2024-05-13T05:00:00Z",
            retrieved_at_utc="2024-05-13T05:05:00Z",
            release_lag_days=0,
            value=None,
            canonical_dedup_key="missing-feed-row",
            headline="Feed unavailable",
            license_note="Permitted metadata only",
        ),
    ]
    return evaluate_external_signals(
        bars,
        records,
        report_id="fx-str-019-external-signals-failure",
        mode="failure",
    )


def save_external_signals_report(
    report: ExternalSignalsReport,
    out_dir: Path | str = DEFAULT_EXTERNAL_SIGNALS_DIR,
) -> Path:
    target = Path(out_dir)
    target.mkdir(parents=True, exist_ok=True)
    path = target / f"{report.report_id}.json"
    path.write_text(json.dumps(report.model_dump(mode="json"), indent=2, sort_keys=True) + "\n")
    return path
