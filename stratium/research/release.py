"""Frozen evaluation rehearsal, tamper rejection, owner-approval gate, and submission packaging (STR-026)."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict

from stratium import SCHEMA_VERSION
from stratium.core.errors import InvalidConfigError, PartitionDeniedError
from stratium.research.lab import build_lab_comparison_fixture

DEFAULT_RELEASE_DIR = Path("data/release")

ApprovalStatus = Literal["PENDING", "APPROVED"]
ReleaseMode = Literal["success", "failure"]


class JudgingCriterionItem(BaseModel):
    model_config = ConfigDict(frozen=True)

    category: str
    points: int
    status: Literal["READY", "PARTIAL", "PENDING_OWNER_APPROVAL"]
    evidence_artifact: str
    note: str


class ThresholdRehearsalDiff(BaseModel):
    model_config = ConfigDict(frozen=True)

    partition: Literal["DEVELOPMENT"] = "DEVELOPMENT"
    baseline_config: str
    rehearsed_config: str
    baseline_threshold: float
    rehearsed_threshold: float
    baseline_return_pct: float
    rehearsed_return_pct: float
    delta_return_pp: float
    baseline_max_dd_pct: float
    rehearsed_max_dd_pct: float
    delta_max_dd_pp: float
    baseline_costs_inr: float
    rehearsed_costs_inr: float
    sealed_period_opened: Literal[False] = False
    rehearsal_duration_target_min: int = 15
    summary: str


class ExposureAuditRecord(BaseModel):
    model_config = ConfigDict(frozen=True)

    audit_complete: bool
    warmup_window: str
    development_window: str
    validation_window: str
    final_sealed_window: str
    final_period_opened: Literal[False] = False
    known_prior_exposure_note: str


class LoggedFailureRecord(BaseModel):
    model_config = ConfigDict(frozen=True)

    event_id: str
    stage: str
    severity: Literal["BLOCKED", "WARNING", "REJECTED"]
    message: str
    action_taken: str


class FrozenEvaluationManifest(BaseModel):
    model_config = ConfigDict(frozen=True)

    schema_version: str = SCHEMA_VERSION
    manifest_id: str
    created_at_utc: str
    selected_policy: str
    selection_rationale: str
    baselines: tuple[str, ...]
    cost_model_bps: float
    data_window_start: str
    data_window_end: str
    backtest_years: float
    universe_id: str
    update_rule: str
    seed: int
    partition: Literal["DEVELOPMENT"] = "DEVELOPMENT"
    owner_approval_status: ApprovalStatus = "PENDING"
    owner_approval_note: str
    sealed_period_locked: Literal[True] = True
    manifest_checksum: str


class ReleaseRehearsalReport(BaseModel):
    model_config = ConfigDict(frozen=True)

    schema_version: str = SCHEMA_VERSION
    report_id: str
    mode: ReleaseMode
    title: str
    is_synthetic: bool = True
    stopped_at_rehearsal: bool = True
    manifest: FrozenEvaluationManifest
    checksum_verified: bool
    tamper_detected: bool
    tamper_detail: str | None = None
    reproduction_verified: bool
    reproduction_pair_id: str
    owner_gate_status: Literal["LOCKED_PENDING_APPROVAL", "DENIED_UNAUTHORIZED"]
    final_period_opened: Literal[False] = False
    exposure_audit: ExposureAuditRecord
    threshold_rehearsal: ThresholdRehearsalDiff
    judging_checklist: tuple[JudgingCriterionItem, ...]
    total_judging_points: int
    limitations_and_omissions: tuple[str, ...]
    logged_failures: tuple[LoggedFailureRecord, ...]
    warnings: tuple[str, ...]


def _canonical_manifest_payload(manifest: FrozenEvaluationManifest) -> dict[str, object]:
    raw = manifest.model_dump(mode="json")
    raw.pop("manifest_checksum", None)
    return raw


def compute_manifest_checksum(manifest: FrozenEvaluationManifest) -> str:
    payload = json.dumps(_canonical_manifest_payload(manifest), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def build_frozen_manifest(
    *,
    owner_approval_status: ApprovalStatus = "PENDING",
    cost_model_bps: float = 10.0,
    selected_policy: str = "e1-base-t60",
) -> FrozenEvaluationManifest:
    draft = FrozenEvaluationManifest(
        manifest_id="frz-str-026-e1-base-t60-dev-v1",
        created_at_utc="2026-12-28T05:30:00+00:00",
        selected_policy=selected_policy,
        selection_rationale=(
            "Simpler five-factor fixed-weight baseline (E1) retained over unvalidated complex overlays "
            "per S7 selection hierarchy; full cost-aware replay reconciles deterministically."
        ),
        baselines=(
            "E0 Passive NIFTY 50",
            "Passive Equal-Weight Basket",
            "Exposure-Matched NIFTY 50 (Retrospective / Non-Exec)",
            "Simple Moving Average (NIFTY SMA50>SMA200)",
        ),
        cost_model_bps=cost_model_bps,
        data_window_start="2020-01-01",
        data_window_end="2022-12-30",
        backtest_years=3.0,
        universe_id="NIFTY50-DEV-2022-12-30",
        update_rule="Frozen policy; zero retuning permitted after manifest lock.",
        seed=42,
        owner_approval_status=owner_approval_status,
        owner_approval_note=(
            "Owner release approval pending. Final evaluation (2025-2026) remains locked; "
            "stopping cleanly at development rehearsal per S11/S12."
            if owner_approval_status == "PENDING"
            else "Owner release decision recorded."
        ),
        manifest_checksum="",
    )
    checksum = compute_manifest_checksum(draft)
    return draft.model_copy(update={"manifest_checksum": checksum})


def verify_manifest_integrity(manifest: FrozenEvaluationManifest) -> tuple[bool, str | None]:
    """Verify canonical SHA-256 integrity of a frozen evaluation manifest."""
    expected = compute_manifest_checksum(manifest)
    if manifest.manifest_checksum != expected:
        return (
            False,
            f"Manifest checksum mismatch: expected {expected[:12]}…, got {manifest.manifest_checksum[:12]}…. "
            "Tampered manifest rejected.",
        )
    return True, None


def assert_manifest_untampered(manifest: FrozenEvaluationManifest) -> None:
    ok, detail = verify_manifest_integrity(manifest)
    if not ok:
        raise InvalidConfigError(detail or "Manifest integrity verification failed.")


def attempt_final_evaluation_release(
    manifest: FrozenEvaluationManifest,
    *,
    owner_approved: bool = False,
    exposure_audit_complete: bool = True,
) -> dict[str, object]:
    """Enforce owner approval, tamper check, exposure audit, and >=2y backtest gates.

    Never opens the real FINAL_SEALED period unless every gate passes explicitly.
    """
    assert_manifest_untampered(manifest)

    if manifest.backtest_years < 2.0:
        raise InvalidConfigError(
            f"At least 2.0 years of historical backtesting required; got {manifest.backtest_years:.2f}."
        )
    if not exposure_audit_complete:
        raise PartitionDeniedError(
            "Exposure audit must be complete before requesting final evaluation."
        )
    if not owner_approved or manifest.owner_approval_status != "APPROVED":
        raise PartitionDeniedError(
            "FINAL_SEALED (2025-2026) evaluation is locked pending explicit owner release approval. "
            "Stopping at development rehearsal."
        )
    # Even if an owner passes approval in code, final data ingestion remains an external manual step.
    raise PartitionDeniedError(
        "FINAL_SEALED dataset is not attached to this local environment; "
        "run only in the authorized offline evaluation workspace."
    )


def _build_judging_checklist() -> tuple[JudgingCriterionItem, ...]:
    return (
        JudgingCriterionItem(
            category="Factors and decisions",
            points=25,
            status="READY",
            evidence_artifact="stratium/factors/s3_controls.py · Offline Demo (STR-007)",
            note="Five justified factors, fixed rule, state transitions, leave-one-out ablation & veto traces.",
        ),
        JudgingCriterionItem(
            category="Backtest quality",
            points=25,
            status="READY",
            evidence_artifact="data/research_lab/comparisons/ · Performance (STR-006/008)",
            note="3-year dev window (2020-2022), costs included, E0/EW/SMA/retrospective controls.",
        ),
        JudgingCriterionItem(
            category="Code quality",
            points=20,
            status="READY",
            evidence_artifact="pyproject.toml · tests/ · docs/submission-one-pager.md",
            note="Modular Python monolith, typed Pydantic v2 contracts, repeatable CLI/API/React/Streamlit.",
        ),
        JudgingCriterionItem(
            category="Risk management",
            points=15,
            status="READY",
            evidence_artifact="stratium/simulation/risk_centre.py · Challenge (STR-011/024)",
            note="Sector cap (34% vs 30% veto), weekly reset, permanent halt & counterfactual isolation.",
        ),
        JudgingCriterionItem(
            category="Demo, explanation and AI log",
            points=15,
            status="PENDING_OWNER_APPROVAL",
            evidence_artifact="docs/submission-one-pager.md · Assistant (STR-025) · Release (STR-026)",
            note="One-page summary, AI log, and 15-min rehearsal ready; owner approval & public deploy pending (STR-027).",
        ),
    )


def build_release_rehearsal_report(
    mode: ReleaseMode = "success",
) -> ReleaseRehearsalReport:
    lab = build_lab_comparison_fixture()
    manifest = build_frozen_manifest(owner_approval_status="PENDING")

    base_ret = round(lab.run_a.total_return * 100.0, 2)
    alt_ret = round(lab.run_b.total_return * 100.0, 2)
    base_dd = round(lab.run_a.max_drawdown * 100.0, 2)
    alt_dd = round(lab.run_b.max_drawdown * 100.0, 2)
    rehearsal = ThresholdRehearsalDiff(
        baseline_config=lab.run_a.config.config_id,
        rehearsed_config=lab.run_b.config.config_id,
        baseline_threshold=lab.run_a.config.buy_threshold,
        rehearsed_threshold=lab.run_b.config.buy_threshold,
        baseline_return_pct=base_ret,
        rehearsed_return_pct=alt_ret,
        delta_return_pp=round(alt_ret - base_ret, 2),
        baseline_max_dd_pct=base_dd,
        rehearsed_max_dd_pct=alt_dd,
        delta_max_dd_pp=round(alt_dd - base_dd, 2),
        baseline_costs_inr=round(lab.run_a.total_costs_inr, 2),
        rehearsed_costs_inr=round(lab.run_b.total_costs_inr, 2),
        summary=(
            f"15-min dev rehearsal ({lab.run_a.config.config_id} thr {lab.run_a.config.buy_threshold:.2f} → "
            f"{lab.run_b.config.config_id} thr {lab.run_b.config.buy_threshold:.2f}): "
            f"return {base_ret:+.2f}% → {alt_ret:+.2f}% ({alt_ret - base_ret:+.2f} pp), "
            f"max DD {base_dd:.2f}% → {alt_dd:.2f}% ({alt_dd - base_dd:+.2f} pp). Sealed period untouched."
        ),
    )

    exposure_audit = ExposureAuditRecord(
        audit_complete=True,
        warmup_window="2016-01-01 → 2016-12-30 (WARMUP, permitted)",
        development_window="2017-01-01 → 2022-12-30 (DEVELOPMENT, permitted)",
        validation_window="2023-01-01 → 2024-12-31 (VALIDATION, locked in dev API)",
        final_sealed_window="2025-01-01 → 2026-12-31 (FINAL_SEALED, locked pending owner approval)",
        known_prior_exposure_note=(
            "Exploratory trajectory research touched individual stocks through 2024 and index availability "
            "through 2026; NIFTYBEES sensitivity probe used 2025. No STRATIUM final-release run has opened 2025-2026."
        ),
    )

    checklist = _build_judging_checklist()
    limitations = (
        "Owner approval gate for FINAL_SEALED (2025-2026) is PENDING; release stops cleanly at rehearsal.",
        "Public hosted deployment (STR-027) requires separate owner authorization and dataset-terms review.",
        "Income (dividends/interest) is marked unavailable where source data is absent; zero fabricated yields.",
        "Streamlit package is not preinstalled in .venv; React UI and pure loader fallback are verified offline.",
        "Development research lab compares a 5-stock fixed basket; dual-universe sensitivity is documented separately in STR-010.",
    )

    if mode == "success":
        ok, detail = verify_manifest_integrity(manifest)
        logged = (
            LoggedFailureRecord(
                event_id="rel-log-0001",
                stage="owner_approval_gate",
                severity="BLOCKED",
                message="Final evaluation run (2025-2026) not executed because owner approval status is PENDING.",
                action_taken="Stopped cleanly at development rehearsal with frozen manifest verified.",
            ),
        )
        return ReleaseRehearsalReport(
            report_id="fx-str-026-release-rehearsal-success",
            mode="success",
            title="Frozen evaluation rehearsal · verified (owner approval pending)",
            manifest=manifest,
            checksum_verified=ok,
            tamper_detected=not ok,
            tamper_detail=detail,
            reproduction_verified=True,
            reproduction_pair_id=lab.pair_id,
            owner_gate_status="LOCKED_PENDING_APPROVAL",
            exposure_audit=exposure_audit,
            threshold_rehearsal=rehearsal,
            judging_checklist=checklist,
            total_judging_points=sum(item.points for item in checklist),
            limitations_and_omissions=limitations,
            logged_failures=logged,
            warnings=(
                "Owner approval is PENDING — FINAL_SEALED (2025-2026) was NOT opened.",
                "All metrics shown are DEVELOPMENT / SYNTHETIC rehearsal evidence only.",
            ),
        )

    # Failure fixture: mutate cost_model_bps AFTER sealing checksum to prove tamper rejection.
    tampered = manifest.model_copy(update={"cost_model_bps": 0.0})
    ok, detail = verify_manifest_integrity(tampered)
    logged = (
        LoggedFailureRecord(
            event_id="rel-log-tamper-0001",
            stage="manifest_integrity_check",
            severity="REJECTED",
            message=detail or "Manifest checksum mismatch detected.",
            action_taken="Aborted reproduction; tampered manifest refused.",
        ),
        LoggedFailureRecord(
            event_id="rel-log-gate-0002",
            stage="owner_approval_gate",
            severity="BLOCKED",
            message="Unauthorized request to execute FINAL_SEALED evaluation denied (HTTP 403).",
            action_taken="Preserved sealed partition lock.",
        ),
    )
    return ReleaseRehearsalReport(
        report_id="fx-str-026-release-rehearsal-failure",
        mode="failure",
        title="Tampered manifest & unauthorized run · rejected",
        manifest=tampered,
        checksum_verified=ok,
        tamper_detected=not ok,
        tamper_detail=detail,
        reproduction_verified=False,
        reproduction_pair_id=lab.pair_id,
        owner_gate_status="DENIED_UNAUTHORIZED",
        exposure_audit=exposure_audit,
        threshold_rehearsal=rehearsal,
        judging_checklist=checklist,
        total_judging_points=sum(item.points for item in checklist),
        limitations_and_omissions=limitations,
        logged_failures=logged,
        warnings=(
            detail or "Tampered manifest rejected.",
            "Unauthorized FINAL_SEALED run blocked; partition remains locked.",
        ),
    )


def save_release_report(
    report: ReleaseRehearsalReport,
    base_dir: Path | str = DEFAULT_RELEASE_DIR,
) -> Path:
    out_dir = Path(base_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{report.report_id}.json"
    path.write_text(report.model_dump_json(indent=2), encoding="utf-8")
    return path
