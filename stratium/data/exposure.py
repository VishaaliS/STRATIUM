"""Date partition locks and prior-exposure inventory (SPEC.md §S2 & §S7).

Enforces strict separation between permitted Development dates (with separate
2016 warm-up) and sealed Validation / Final evaluation windows before any
individual-stock outcomes are loaded.
"""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, ConfigDict, Field

from stratium.core.contracts import PartitionType
from stratium.core.errors import InvalidConfigError, PartitionDeniedError

WARMUP_START = date(2016, 1, 1)
WARMUP_END = date(2016, 12, 31)
DEVELOPMENT_START = date(2017, 1, 1)
DEVELOPMENT_END = date(2022, 12, 31)
VALIDATION_START = date(2023, 1, 1)
VALIDATION_END = date(2024, 12, 31)
FINAL_SEALED_START = date(2025, 1, 1)
FINAL_SEALED_END = date(2026, 12, 31)


class PartitionBoundary(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str
    partition: str
    start_date: date
    end_date: date
    permitted_for_dev_read: bool
    permitted_actions: str


class ExposureRecord(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    record_id: str = Field(min_length=1)
    source: str = Field(min_length=1)
    scope: str = Field(min_length=1)
    date_range: str = Field(min_length=1)
    exposure_type: str = Field(min_length=1)
    impact: str = Field(min_length=1)
    notes: str = Field(min_length=1)


def get_partition_policy() -> list[PartitionBoundary]:
    return [
        PartitionBoundary(
            name="Warm-up",
            partition="WARMUP",
            start_date=WARMUP_START,
            end_date=WARMUP_END,
            permitted_for_dev_read=True,
            permitted_actions="Indicator warm-up only; excluded from headline strategy returns.",
        ),
        PartitionBoundary(
            name="Development",
            partition=PartitionType.DEVELOPMENT.value,
            start_date=DEVELOPMENT_START,
            end_date=DEVELOPMENT_END,
            permitted_for_dev_read=True,
            permitted_actions="Research, rolling training, and walk-forward evaluation.",
        ),
        PartitionBoundary(
            name="Validation",
            partition=PartitionType.VALIDATION.value,
            start_date=VALIDATION_START,
            end_date=VALIDATION_END,
            permitted_for_dev_read=False,
            permitted_actions="Locked during development; explored previously by trajectory study.",
        ),
        PartitionBoundary(
            name="Final (Sealed)",
            partition=PartitionType.FINAL_SEALED.value,
            start_date=FINAL_SEALED_START,
            end_date=FINAL_SEALED_END,
            permitted_for_dev_read=False,
            permitted_actions="Sealed until owner approval gate in STR-026.",
        ),
    ]


def get_exposure_inventory() -> list[ExposureRecord]:
    """Return the documented prior-exposure audit required before evaluation."""
    return [
        ExposureRecord(
            record_id="exp-trajectory-stocks-2016-2024",
            source="trajectory/study.py & trajectory/cache/*.json",
            scope="Fixed NIFTY 50 list (mirrored 2025-01-15), 50 NSE equities",
            date_range="2016-01-01 to 2024-12-31",
            exposure_type="PRIOR_EXPLORATION",
            impact="Validation window 2023-2024 previously explored for ordered matching variants (failed promotion).",
            notes="Individual stock bars after 2024 were not included in trajectory/study.py.",
        ),
        ExposureRecord(
            record_id="exp-trajectory-index-2026",
            source="trajectory/README.md (initial availability check)",
            scope="^NSEI index availability probe",
            date_range="Through 2026 (excluded from cached series)",
            exposure_type="METADATA_AVAILABILITY",
            impact="Index availability inspected; cached INDEX.json ends 2024-12-31.",
            notes="No individual-stock outcomes after 2024 were loaded by that check.",
        ),
        ExposureRecord(
            record_id="exp-signal-probe-niftybees-2020-2025",
            source="signal_probe.py",
            scope="NIFTYBEES ETF sensitivity probe (external prices.csv)",
            date_range="2020-01-01 to 2025-12-31",
            exposure_type="PRIOR_ETF_PROBE",
            impact="Overlaps 2025 of the proposed Final window; no orders or returns simulated.",
            notes="Probe checks score flip sensitivity only; documented per SPEC.md §S2.",
        ),
        ExposureRecord(
            record_id="exp-public-results-2025-2026",
            source="SPEC.md §S2 exposure audit",
            scope="Public reference projects overlapping 2025-2026",
            date_range="2025-01-01 to 2026-12-31",
            exposure_type="LITERATURE_REVIEW",
            impact="General awareness of public benchmarks; cannot claim untouched 2025-2026 without audit disclosure.",
            notes="Keep final individual-stock outcomes sealed until STR-026 owner approval.",
        ),
    ]


def _parse_iso_date(value: date | str, field_name: str) -> date:
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError) as exc:
        raise InvalidConfigError(
            f"Invalid {field_name} '{value}'. Expected YYYY-MM-DD."
        ) from exc


def enforce_permitted_date_range(
    start: date | str,
    end: date | str,
    *,
    allow_warmup: bool = True,
) -> tuple[date, date]:
    """Validate that a requested date window lies strictly inside permitted bounds.

    Raises PartitionDeniedError without disclosing any held-out data values if
    the request touches Validation (2023-2024) or Final Sealed (2025-2026).
    """
    start_date = _parse_iso_date(start, "start_date")
    end_date = _parse_iso_date(end, "end_date")

    if start_date > end_date:
        raise InvalidConfigError(
            f"start_date ({start_date.isoformat()}) must be <= end_date ({end_date.isoformat()})."
        )

    min_allowed = WARMUP_START if allow_warmup else DEVELOPMENT_START
    if start_date < min_allowed:
        raise InvalidConfigError(
            f"start_date ({start_date.isoformat()}) precedes permitted lower bound ({min_allowed.isoformat()})."
        )

    if end_date >= VALIDATION_START:
        partition = (
            PartitionType.FINAL_SEALED.value
            if end_date >= FINAL_SEALED_START
            else PartitionType.VALIDATION.value
        )
        raise PartitionDeniedError(
            f"Requested range ({start_date.isoformat()} to {end_date.isoformat()}) "
            f"crosses into sealed {partition} window starting {VALIDATION_START.isoformat()}. "
            f"Maximum permitted development end_date is {DEVELOPMENT_END.isoformat()}. "
            "No held-out values were loaded."
        )

    return start_date, end_date
