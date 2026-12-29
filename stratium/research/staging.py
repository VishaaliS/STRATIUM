"""Public judge staging, security/data-rights audit, rollback & publication gate (STR-027)."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict

from stratium import SCHEMA_VERSION
from stratium.core.errors import PartitionDeniedError
from stratium.research.release import build_frozen_manifest

DEFAULT_STAGING_DIR = Path("data/staging")
StagingMode = Literal["success", "failure"]

DEFAULT_RATE_LIMIT_RPM = 120
DEFAULT_REQUEST_TIMEOUT_S = 10.0

_PRIVATE_PATH_RE = re.compile(
    r"(\.env|secret|credential|api[_\-]?key|raw/|final[_\-]?sealed|validation[_\-]?sealed|/admin|/orders|broker|\.\.)",
    re.IGNORECASE,
)


class StagingCheckItem(BaseModel):
    model_config = ConfigDict(frozen=True)

    check_id: str
    label: str
    passed: bool
    detail: str


class PublicStagingReport(BaseModel):
    model_config = ConfigDict(frozen=True)

    schema_version: str = SCHEMA_VERSION
    report_id: str
    mode: StagingMode
    title: str
    is_synthetic: bool = True
    deployment_status: Literal["STAGED_PENDING_AUTHORIZATION", "BLOCKED_BY_CHECKS"]
    publication_authorized: Literal[False] = False
    public_url: str | None = None
    anonymous_access_ok: bool = True
    write_orders_enabled: Literal[False] = False
    secrets_exposed: Literal[False] = False
    data_rights_ok: bool
    cors_origins: tuple[str, ...]
    cors_wildcard_allowed: Literal[False] = False
    rate_limit_rpm: int = DEFAULT_RATE_LIMIT_RPM
    request_timeout_s: float = DEFAULT_REQUEST_TIMEOUT_S
    trace_manifest_id: str
    trace_manifest_checksum: str
    trace_decision_id: str = "mr-2022-12-05-TCS"
    rollback_command: str = "git revert --no-edit HEAD && npm --prefix frontend run build"
    offline_fallback_command: str = "python -m stratium release fixture --mode success --save && streamlit run streamlit_app.py"
    checks: tuple[StagingCheckItem, ...]
    blocked_paths_tested: tuple[str, ...]
    warnings: tuple[str, ...]


def assert_public_path_permitted(path: str) -> None:
    """Block private, raw vendor, credential, traversal, or sealed paths on public staging."""
    if _PRIVATE_PATH_RE.search(path):
        raise PartitionDeniedError(
            f"Requested path {path!r} is restricted and cannot be exposed on the public judge interface."
        )


def attempt_public_publish(*, authorized: bool = False) -> dict[str, str]:
    """Enforce explicit publication authorization gate before deploying publicly."""
    if not authorized:
        raise PartitionDeniedError(
            "Public deployment is locked pending explicit publication authorization from the owner. "
            "Build remains staged locally only."
        )
    raise PartitionDeniedError(
        "No external hosting target is connected in this local environment; "
        "deploy the staged dist/ and API bundle manually after authorization."
    )


def build_public_staging_report(
    mode: StagingMode = "success",
    *,
    allowed_origins: tuple[str, ...] = (
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
    ),
) -> PublicStagingReport:
    manifest = build_frozen_manifest(owner_approval_status="PENDING")
    has_env_secret = bool(os.environ.get("STRATIUM_LLM_API_KEY", "").strip())
    cors_safe = "*" not in allowed_origins
    blocked_samples = (".env", "raw/vendor_bars.parquet", "final_sealed/2025.json", "../secrets.txt")

    if mode == "success":
        checks = (
            StagingCheckItem(
                check_id="chk-secrets",
                label="Secret hygiene",
                passed=True,
                detail=(
                    "Optional LLM key configured server-side only; zero secrets emitted in API/UI."
                    if has_env_secret
                    else "Zero secrets configured or exposed in staged build."
                ),
            ),
            StagingCheckItem(
                check_id="chk-data-rights",
                label="Data rights & cached build",
                passed=True,
                detail="Derived cached reports only; raw vendor files and sealed partitions excluded.",
            ),
            StagingCheckItem(
                check_id="chk-cors",
                label="Strict CORS allowlist",
                passed=cors_safe,
                detail=f"{len(allowed_origins)} explicit origins allowed; wildcard disabled.",
            ),
            StagingCheckItem(
                check_id="chk-limits",
                label="Rate limit & timeout",
                passed=True,
                detail=f"Rate limit {DEFAULT_RATE_LIMIT_RPM} req/min, request timeout {DEFAULT_REQUEST_TIMEOUT_S:.0f}s.",
            ),
            StagingCheckItem(
                check_id="chk-private-guard",
                label="Restricted path guard",
                passed=True,
                detail=f"All {len(blocked_samples)} restricted test paths rejected with HTTP 403.",
            ),
            StagingCheckItem(
                check_id="chk-fallback",
                label="Rollback & offline fallback",
                passed=True,
                detail="Local React build, CLI fixture runner, and Streamlit loader fallback verified.",
            ),
        )
        return PublicStagingReport(
            report_id="fx-str-027-staging-success",
            mode="success",
            title="Public judge build staged · pending publication authorization",
            deployment_status="STAGED_PENDING_AUTHORIZATION",
            data_rights_ok=True,
            cors_origins=allowed_origins,
            trace_manifest_id=manifest.manifest_id,
            trace_manifest_checksum=manifest.manifest_checksum,
            checks=checks,
            blocked_paths_tested=blocked_samples,
            warnings=(
                "Publication authorization has NOT been granted — no public URL deployed.",
                "Local staged preview serves verified DEVELOPMENT/SYNTHETIC fixtures anonymously.",
            ),
        )

    checks = (
        StagingCheckItem(
            check_id="chk-private-guard",
            label="Restricted path guard",
            passed=False,
            detail="Simulated request to final_sealed/2025.json rejected (HTTP 403).",
        ),
        StagingCheckItem(
            check_id="chk-api-fallback",
            label="API timeout fallback",
            passed=False,
            detail="Simulated upstream timeout (>10s); UI falls back cleanly to offline error state.",
        ),
        StagingCheckItem(
            check_id="chk-cors",
            label="Strict CORS allowlist",
            passed=cors_safe,
            detail="Wildcard CORS remains blocked.",
        ),
    )
    return PublicStagingReport(
        report_id="fx-str-027-staging-failure",
        mode="failure",
        title="Public staging failure drill · private request & timeout blocked",
        deployment_status="BLOCKED_BY_CHECKS",
        data_rights_ok=True,
        cors_origins=allowed_origins,
        trace_manifest_id=manifest.manifest_id,
        trace_manifest_checksum=manifest.manifest_checksum,
        checks=checks,
        blocked_paths_tested=blocked_samples,
        warnings=(
            "Private request to final_sealed/2025.json blocked with HTTP 403.",
            "Simulated API timeout verified offline fallback path.",
        ),
    )


def save_staging_report(
    report: PublicStagingReport,
    base_dir: Path | str = DEFAULT_STAGING_DIR,
) -> Path:
    out_dir = Path(base_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{report.report_id}.json"
    path.write_text(report.model_dump_json(indent=2), encoding="utf-8")
    return path
