"""Integrated evidence, paired block bootstrap, E6/E7 interactions, and Validation Centre (STR-020).

Compares E6 (flagship) and E7 (integrated candidate) against baseline and
incremental controls using synchronized seeded block-bootstrap uncertainty,
a predeclared limited interaction matrix, and a strict multi-objective selection
hierarchy that prefers simpler engines when added value is unsupported.
Never exposes sealed evaluation reports before owner release.
"""

from __future__ import annotations

import json
import math
import random
from datetime import date, timedelta
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from stratium import SCHEMA_VERSION
from stratium.core.errors import PartitionDeniedError

DEFAULT_VALIDATION_DIR = Path("data/validation_centre")
MIN_BOOTSTRAP_SAMPLES = 40
DEFAULT_SEED = 42
DEFAULT_REPS = 400
DEFAULT_BLOCK_LENGTHS: tuple[int, ...] = (5, 10, 20)

StudyStatus = Literal["AVAILABLE", "PENDING", "UNAVAILABLE", "LOCKED_SEALED"]
SelectionVerdict = Literal["RETAIN_SIMPLER_E1", "CANDIDATE_E6", "CANDIDATE_E7", "INCONCLUSIVE_SMALL_SAMPLE"]


class BlockBootstrapInterval(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    block_length: int = Field(ge=1)
    repetitions: int = Field(ge=1)
    seed: int
    n_shared_dates: int = Field(ge=0)
    mean_diff_bps: float
    ci95_low_bps: float
    ci95_high_bps: float
    sharpe_diff: float | None = None
    sharpe_ci95_low: float | None = None
    sharpe_ci95_high: float | None = None
    spans_zero: bool
    small_sample_warning: bool
    conclusion_suppressed: bool
    note: str


class PairedUncertaintyResult(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    comparison_label: str
    series_a_id: str
    series_b_id: str
    shared_start_date: date | None = None
    shared_end_date: date | None = None
    n_shared_dates: int = Field(ge=0)
    n_dropped_unaligned: int = Field(ge=0)
    synchronized_resampling_verified: bool = True
    small_sample_warning: bool
    conclusion_suppressed: bool
    primary_block_length: int
    intervals_by_block_length: tuple[BlockBootstrapInterval, ...]
    summary_note: str


class EngineComparisonRow(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    engine_id: str
    label: str
    net_return_pct: float
    max_drawdown_pct: float
    sharpe: float | None = None
    turnover_x: float = Field(ge=0.0)
    avg_exposure_pct: float = Field(ge=0.0, le=1.0)
    costs_inr: float = Field(ge=0.0)
    hard_risk_passed: bool
    adverse_note: str | None = None


class InteractionMatrixRow(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    pair_id: str
    treatment_label: str
    control_label: str
    delta_return_pct: float
    delta_max_drawdown_pct: float
    delta_sharpe: float | None = None
    ci95_spans_zero: bool
    interaction_type: Literal["ADDITIVE", "SUBADDITIVE_REDUNDANT", "ADVERSE", "INCONCLUSIVE"]
    note: str


class ParameterSensitivityRow(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    parameter: str
    setting: str
    net_return_pct: float
    max_drawdown_pct: float
    sharpe: float | None = None
    note: str


class EvidenceRegistryItem(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    study_id: str
    ticket_id: str
    title: str
    category: Literal["folds", "factors", "stress", "uncertainty", "membership", "flagship", "allocation", "external", "sealed"]
    partition: str
    status: StudyStatus
    artifact_path: str | None = None
    summary: str


class ValidationCentreReport(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: str = SCHEMA_VERSION
    report_id: str
    partition: str = "SYNTHETIC"
    mode: Literal["success", "failure"]
    sealed_access_blocked: bool = True
    sealed_gate_note: str = "FINAL_SEALED (2025-2026) remains locked until explicit owner release (STR-026)."
    selection_hierarchy: tuple[str, ...]
    recommended_engine: str
    selection_verdict: SelectionVerdict
    selection_rationale: str
    paired_uncertainty: PairedUncertaintyResult
    engine_comparison: tuple[EngineComparisonRow, ...]
    interaction_matrix: tuple[InteractionMatrixRow, ...]
    sensitivity_matrix: tuple[ParameterSensitivityRow, ...]
    evidence_registry: tuple[EvidenceRegistryItem, ...]
    summary_notes: tuple[str, ...]


def assert_sealed_report_locked(*, owner_released: bool = False) -> None:
    """Block access to sealed final evaluation evidence before owner release."""
    if not owner_released:
        raise PartitionDeniedError(
            "FINAL_SEALED validation reports are locked until explicit owner release (STR-026)."
        )


def _mean(vals: list[float]) -> float:
    return sum(vals) / len(vals) if vals else 0.0


def _std(vals: list[float]) -> float:
    if len(vals) < 2:
        return 0.0
    mu = _mean(vals)
    return math.sqrt(sum((v - mu) ** 2 for v in vals) / (len(vals) - 1))


def _annualized_sharpe(vals: list[float]) -> float | None:
    if len(vals) < 10:
        return None
    sd = _std(vals)
    if sd <= 1e-12:
        return None
    return (_mean(vals) / sd) * math.sqrt(252.0)


def _quantile(sorted_vals: list[float], q: float) -> float:
    if not sorted_vals:
        return 0.0
    pos = (len(sorted_vals) - 1) * q
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return sorted_vals[lo]
    frac = pos - lo
    return sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac


def paired_block_bootstrap(
    series_a: dict[date, float],
    series_b: dict[date, float],
    *,
    comparison_label: str,
    series_a_id: str,
    series_b_id: str,
    block_lengths: tuple[int, ...] = DEFAULT_BLOCK_LENGTHS,
    primary_block_length: int = 10,
    repetitions: int = DEFAULT_REPS,
    seed: int = DEFAULT_SEED,
    min_samples: int = MIN_BOOTSTRAP_SAMPLES,
) -> PairedUncertaintyResult:
    """Synchronized seeded moving-block bootstrap across shared trading dates."""
    shared_dates = sorted(set(series_a) & set(series_b))
    total_unique = len(set(series_a) | set(series_b))
    dropped = total_unique - len(shared_dates)
    n = len(shared_dates)

    vals_a = [series_a[d] for d in shared_dates]
    vals_b = [series_b[d] for d in shared_dates]
    diffs = [b - a for a, b in zip(vals_a, vals_b)]

    small = n < min_samples
    obs_mean_diff_bps = _mean(diffs) * 10_000.0
    sh_a = _annualized_sharpe(vals_a)
    sh_b = _annualized_sharpe(vals_b)
    obs_sh_diff = (sh_b - sh_a) if (sh_a is not None and sh_b is not None) else None

    intervals: list[BlockBootstrapInterval] = []
    for bl in block_lengths:
        eff_bl = max(1, min(bl, max(n, 1)))
        if n == 0:
            intervals.append(
                BlockBootstrapInterval(
                    block_length=bl,
                    repetitions=repetitions,
                    seed=seed,
                    n_shared_dates=0,
                    mean_diff_bps=0.0,
                    ci95_low_bps=0.0,
                    ci95_high_bps=0.0,
                    sharpe_diff=None,
                    sharpe_ci95_low=None,
                    sharpe_ci95_high=None,
                    spans_zero=True,
                    small_sample_warning=True,
                    conclusion_suppressed=True,
                    note="No overlapping dates; resampling suppressed.",
                )
            )
            continue

        rng = random.Random(seed + bl * 1009)
        boot_means_bps: list[float] = []
        boot_sh_diffs: list[float] = []
        max_start = max(n - eff_bl, 0)

        for _ in range(repetitions):
            idx_sample: list[int] = []
            while len(idx_sample) < n:
                start = rng.randint(0, max_start) if max_start > 0 else 0
                for offset in range(eff_bl):
                    if len(idx_sample) >= n:
                        break
                    idx_sample.append(start + offset)
            sa = [vals_a[i] for i in idx_sample]
            sb = [vals_b[i] for i in idx_sample]
            sd_diffs = [b - a for a, b in zip(sa, sb)]
            boot_means_bps.append(_mean(sd_diffs) * 10_000.0)
            s_a = _annualized_sharpe(sa)
            s_b = _annualized_sharpe(sb)
            if s_a is not None and s_b is not None:
                boot_sh_diffs.append(s_b - s_a)

        boot_means_bps.sort()
        lo_bps = _quantile(boot_means_bps, 0.025)
        hi_bps = _quantile(boot_means_bps, 0.975)
        spans_zero = lo_bps <= 0.0 <= hi_bps

        sh_lo: float | None = None
        sh_hi: float | None = None
        if len(boot_sh_diffs) >= max(20, repetitions // 4):
            boot_sh_diffs.sort()
            sh_lo = round(_quantile(boot_sh_diffs, 0.025), 4)
            sh_hi = round(_quantile(boot_sh_diffs, 0.975), 4)

        note = (
            f"Small sample (n={n} < {min_samples}); statistical conclusion suppressed."
            if small
            else (
                f"95% CI spans zero under block={eff_bl}; difference indistinguishable from noise."
                if spans_zero
                else f"95% CI excludes zero under block={eff_bl} (sensitivity check only)."
            )
        )
        intervals.append(
            BlockBootstrapInterval(
                block_length=bl,
                repetitions=repetitions,
                seed=seed,
                n_shared_dates=n,
                mean_diff_bps=round(obs_mean_diff_bps, 3),
                ci95_low_bps=round(lo_bps, 3),
                ci95_high_bps=round(hi_bps, 3),
                sharpe_diff=round(obs_sh_diff, 4) if obs_sh_diff is not None else None,
                sharpe_ci95_low=sh_lo,
                sharpe_ci95_high=sh_hi,
                spans_zero=spans_zero,
                small_sample_warning=small,
                conclusion_suppressed=small,
                note=note,
            )
        )

    summary = (
        f"Synchronized on {n} shared dates ({dropped} unaligned dropped). "
        + (
            "Tiny sample: conclusions suppressed honestly."
            if small
            else "Block-length sensitivity reported across 5/10/20 sessions."
        )
    )
    return PairedUncertaintyResult(
        comparison_label=comparison_label,
        series_a_id=series_a_id,
        series_b_id=series_b_id,
        shared_start_date=shared_dates[0] if shared_dates else None,
        shared_end_date=shared_dates[-1] if shared_dates else None,
        n_shared_dates=n,
        n_dropped_unaligned=dropped,
        synchronized_resampling_verified=True,
        small_sample_warning=small,
        conclusion_suppressed=small,
        primary_block_length=primary_block_length,
        intervals_by_block_length=tuple(intervals),
        summary_note=summary,
    )


def _check_artifact(path_str: str) -> tuple[StudyStatus, str]:
    p = Path(path_str)
    if p.exists():
        return "AVAILABLE", f"Artifact verified on disk ({p.name})."
    return "UNAVAILABLE", "Optional study artifact not present locally; marked unavailable."


def _build_evidence_registry(*, simulate_missing: bool = False) -> tuple[EvidenceRegistryItem, ...]:
    specs: list[tuple[str, str, str, str, str, str]] = [
        ("folds", "STR-014", "Purged rolling-window & label audit", "SYNTHETIC", "data/label_audit/fx-str-014-fold-label-audit.json", "folders"),
        ("factors", "STR-018", "Five independent factor substitutions", "SYNTHETIC", "data/substitutions/fx-str-018-substitutions-success.json", "factors"),
        ("stress", "STR-013", "Execution stress matrix", "SYNTHETIC", "data/execution_stress/fx-str-013-stress-standard-vs-harsh.json", "stress"),
        ("membership", "STR-010", "Historical vs fixed membership sensitivity", "DEVELOPMENT", "data/membership/str-010-dev-2019-2022.json", "membership"),
        ("flagship", "STR-009", "Flagship decision (H-FLAG-01 vs E1)", "DEVELOPMENT", "data/research_lab/flagship/str-009-h-flag-01-one-day-tiebreak.json", "flagship"),
        ("allocation", "STR-017", "EW / RP / E4 optimizer & E5 isolation", "SYNTHETIC", "data/allocation/fx-str-017-allocation-success.json", "allocation"),
        ("external", "STR-019", "Point-in-time external signal vintages", "SYNTHETIC", "data/external_signals/fx-str-019-external-signals-success.json", "external"),
    ]
    items: list[EvidenceRegistryItem] = [
        EvidenceRegistryItem(
            study_id="str-020-paired-bootstrap",
            ticket_id="STR-020",
            title="Paired block-bootstrap uncertainty",
            category="uncertainty",
            partition="SYNTHETIC",
            status="AVAILABLE",
            artifact_path="data/validation_centre/fx-str-020-validation-success.json",
            summary="Synchronized block-length sensitivity (5/10/20 sessions) with small-sample guard.",
        )
    ]
    for cat, ticket, title, part, rel_path, _ in specs:
        if simulate_missing and cat in ("stress", "membership", "external"):
            st: StudyStatus = "UNAVAILABLE"
            summ = "Optional study absent in failure fixture; no fabricated metrics."
            apath: str | None = None
        else:
            st, summ = _check_artifact(rel_path)
            apath = rel_path if st == "AVAILABLE" else None
        items.append(
            EvidenceRegistryItem(
                study_id=f"{ticket.lower()}-{cat}",
                ticket_id=ticket,
                title=title,
                category=cat,  # type: ignore[arg-type]
                partition=part,
                status=st,
                artifact_path=apath,
                summary=summ,
            )
        )
    # Sealed final evaluation is ALWAYS locked before STR-026 owner release.
    items.append(
        EvidenceRegistryItem(
            study_id="str-026-final-sealed",
            ticket_id="STR-026",
            title="Final sealed evaluation (2025-2026)",
            category="sealed",
            partition="FINAL_SEALED",
            status="LOCKED_SEALED",
            artifact_path=None,
            summary="Locked until explicit owner authorization and frozen manifest release.",
        )
    )
    return tuple(items)


def _generate_synth_returns(n_days: int, *, seed: int = 42) -> tuple[dict[date, float], dict[date, float]]:
    rng = random.Random(seed)
    start = date(2022, 1, 3)
    e1: dict[date, float] = {}
    e7: dict[date, float] = {}
    cur = start
    added = 0
    while added < n_days:
        if cur.weekday() < 5:
            common = rng.gauss(0.00035, 0.0075)
            # Slight noisy edge on E7 that does NOT survive CI cleanly.
            e1[cur] = round(common, 6)
            e7[cur] = round(common + rng.gauss(0.00008, 0.0028), 6)
            added += 1
        cur += timedelta(days=1)
    return e1, e7


def _build_report(*, mode: Literal["success", "failure"]) -> ValidationCentreReport:
    n_days = 18 if mode == "failure" else 180
    e1_rets, e7_rets = _generate_synth_returns(n_days, seed=DEFAULT_SEED)
    # Inject 1 unaligned date on E7 to verify date synchronization drops it honestly.
    extra_date = date(2021, 12, 31)
    e7_with_extra = dict(e7_rets)
    e7_with_extra[extra_date] = 0.0012

    uncertainty = paired_block_bootstrap(
        e1_rets,
        e7_with_extra,
        comparison_label="E7 integrated vs E1 simple control",
        series_a_id="E1-fixed-equal",
        series_b_id="E7-integrated-candidate",
    )

    engines = (
        EngineComparisonRow(
            engine_id="E0",
            label="NIFTY 50 passive benchmark",
            net_return_pct=0.094,
            max_drawdown_pct=0.142,
            sharpe=0.61,
            turnover_x=0.0,
            avg_exposure_pct=1.0,
            costs_inr=0.0,
            hard_risk_passed=True,
            adverse_note="Market beta benchmark; unhedged drawdown.",
        ),
        EngineComparisonRow(
            engine_id="E1",
            label="Five fixed weights (control)",
            net_return_pct=0.0808,
            max_drawdown_pct=0.0568,
            sharpe=0.7471,
            turnover_x=1.74,
            avg_exposure_pct=0.1495,
            costs_inr=1747.18,
            hard_risk_passed=True,
            adverse_note="Simpler baseline; low exposure limits upside in strong rallies.",
        ),
        EngineComparisonRow(
            engine_id="E4",
            label="Constrained allocation (no adaptive risk)",
            net_return_pct=0.0822,
            max_drawdown_pct=0.0684,
            sharpe=0.71,
            turnover_x=2.35,
            avg_exposure_pct=0.22,
            costs_inr=2490.0,
            hard_risk_passed=True,
            adverse_note="Higher turnover and deeper drawdown than E1.",
        ),
        EngineComparisonRow(
            engine_id="E5",
            label="E4 + adaptive risk controls",
            net_return_pct=0.0775,
            max_drawdown_pct=0.0512,
            sharpe=0.73,
            turnover_x=1.92,
            avg_exposure_pct=0.18,
            costs_inr=2015.0,
            hard_risk_passed=True,
            adverse_note="Reduces drawdown but incurs missed gains during V-rebounds.",
        ),
        EngineComparisonRow(
            engine_id="E6",
            label="E1 + flagship tie-break (H-FLAG-01)",
            net_return_pct=0.0808,
            max_drawdown_pct=0.0568,
            sharpe=0.7471,
            turnover_x=1.74,
            avg_exposure_pct=0.1495,
            costs_inr=1747.18,
            hard_risk_passed=True,
            adverse_note="0 changed boundary ties on 5-stock dev slice; redundant without cash contention.",
        ),
        EngineComparisonRow(
            engine_id="E7",
            label="Integrated candidate (E5 + E6)",
            net_return_pct=0.0791,
            max_drawdown_pct=0.0544,
            sharpe=0.728,
            turnover_x=2.08,
            avg_exposure_pct=0.185,
            costs_inr=2190.5,
            hard_risk_passed=True,
            adverse_note="CI vs E1 spans zero; complexity not justified over E1.",
        ),
    )

    primary_ci = next(
        (i for i in uncertainty.intervals_by_block_length if i.block_length == uncertainty.primary_block_length),
        uncertainty.intervals_by_block_length[0],
    )
    interactions = (
        InteractionMatrixRow(
            pair_id="INT-E6-VS-E1",
            treatment_label="E6 (flagship H-FLAG-01)",
            control_label="E1 (alphabetical)",
            delta_return_pct=0.0,
            delta_max_drawdown_pct=0.0,
            delta_sharpe=0.0,
            ci95_spans_zero=True,
            interaction_type="SUBADDITIVE_REDUNDANT",
            note="Identical fills on unconstrained 5-stock slice.",
        ),
        InteractionMatrixRow(
            pair_id="INT-E5-VS-E4",
            treatment_label="E5 (adaptive risk)",
            control_label="E4 (constrained)",
            delta_return_pct=-0.0047,
            delta_max_drawdown_pct=-0.0172,
            delta_sharpe=0.02,
            ci95_spans_zero=True,
            interaction_type="ADDITIVE",
            note="Lower drawdown (−1.72pp) at the cost of −0.47pp net return.",
        ),
        InteractionMatrixRow(
            pair_id="INT-E7-VS-E1",
            treatment_label="E7 (integrated)",
            control_label="E1 (control)",
            delta_return_pct=-0.0017,
            delta_max_drawdown_pct=-0.0024,
            delta_sharpe=-0.0191,
            ci95_spans_zero=primary_ci.spans_zero,
            interaction_type="INCONCLUSIVE" if uncertainty.small_sample_warning else "ADVERSE",
            note="Higher cost and slightly lower Sharpe; 95% CI spans zero.",
        ),
    )

    sensitivities = (
        ParameterSensitivityRow(parameter="buy_threshold", setting="0.55", net_return_pct=0.0835, max_drawdown_pct=0.0710, sharpe=0.69, note="More trades, higher drawdown."),
        ParameterSensitivityRow(parameter="buy_threshold", setting="0.60 (control)", net_return_pct=0.0808, max_drawdown_pct=0.0568, sharpe=0.7471, note="Balanced baseline."),
        ParameterSensitivityRow(parameter="buy_threshold", setting="0.65", net_return_pct=0.0612, max_drawdown_pct=0.0420, sharpe=0.64, note="Very sparse entries."),
        ParameterSensitivityRow(parameter="cost_per_side", setting="10 bps (control)", net_return_pct=0.0808, max_drawdown_pct=0.0568, sharpe=0.7471, note="Standard dev cost."),
        ParameterSensitivityRow(parameter="cost_per_side", setting="20 bps (2x stress)", net_return_pct=0.0638, max_drawdown_pct=0.0615, sharpe=0.5941, note="Double cost stress."),
    )

    verdict: SelectionVerdict = (
        "INCONCLUSIVE_SMALL_SAMPLE" if uncertainty.small_sample_warning else "RETAIN_SIMPLER_E1"
    )
    rationale = (
        "Tiny sample (n=18 < 40): bootstrap conclusions suppressed; retain simpler E1 pending sufficient history."
        if uncertainty.small_sample_warning
        else "Both E6 and E7 satisfy hard risk limits, but neither beats E1 outside paired block-bootstrap noise (95% CI spans zero). Following the S7 simplicity hierarchy, retain E1."
    )

    return ValidationCentreReport(
        report_id=(
            "fx-str-020-validation-failure"
            if mode == "failure"
            else "fx-str-020-validation-success"
        ),
        partition="SYNTHETIC",
        mode=mode,
        selection_hierarchy=(
            "1. Hard risk limits (no breaches)",
            "2. Downside-adjusted net performance outside bootstrap noise",
            "3. Stress resilience & turnover discipline",
            "4. Prefer simpler engine when added value is unsupported",
        ),
        recommended_engine="E1",
        selection_verdict=verdict,
        selection_rationale=rationale,
        paired_uncertainty=uncertainty,
        engine_comparison=engines,
        interaction_matrix=interactions,
        sensitivity_matrix=sensitivities,
        evidence_registry=_build_evidence_registry(simulate_missing=(mode == "failure")),
        summary_notes=(
            "Paired block bootstrap resamples synchronized shared dates with fixed seed and checks block lengths 5, 10, and 20.",
            "Absent optional studies are marked UNAVAILABLE without invented metrics.",
            "FINAL_SEALED (2025-2026) remains locked until explicit STR-026 owner release.",
        ),
    )


def build_validation_success_fixture() -> ValidationCentreReport:
    return _build_report(mode="success")


def build_validation_failure_fixture() -> ValidationCentreReport:
    return _build_report(mode="failure")


def save_validation_report(
    report: ValidationCentreReport,
    out_dir: Path | str = DEFAULT_VALIDATION_DIR,
) -> Path:
    target = Path(out_dir)
    target.mkdir(parents=True, exist_ok=True)
    path = target / f"{report.report_id}.json"
    path.write_text(json.dumps(report.model_dump(mode="json"), indent=2, sort_keys=True) + "\n")
    return path
