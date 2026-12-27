"""Independently runnable integration tests for core contracts and config."""

import pytest

from stratium.core.config import StratiumConfig, validate_config
from stratium.core.contracts import PartitionType, RunMode
from stratium.core.errors import InvalidConfigError


def test_default_config_validates_and_digests_deterministically() -> None:
    c1 = validate_config()
    c2 = validate_config(StratiumConfig())
    assert c1 == c2
    assert c1.canonical_digest() == c2.canonical_digest()
    assert c1.partition == PartitionType.SYNTHETIC
    assert c1.mode == RunMode.SYNTHETIC_FIXTURE


def test_rejects_unknown_component_mode() -> None:
    with pytest.raises(InvalidConfigError, match="Unknown scoring_mode"):
        validate_config({"scoring_mode": "mystery-ml-v9"})


def test_rejects_final_sealed_partition() -> None:
    with pytest.raises(InvalidConfigError, match="FINAL_SEALED"):
        validate_config({"partition": "FINAL_SEALED", "mode": "DEVELOPMENT"})


def test_rejects_mismatched_mode_and_partition() -> None:
    with pytest.raises(InvalidConfigError, match="requires partition='SYNTHETIC'"):
        validate_config({"mode": "SYNTHETIC_FIXTURE", "partition": "DEVELOPMENT"})


def test_rejects_unknown_extra_field() -> None:
    with pytest.raises(InvalidConfigError, match="Invalid configuration"):
        validate_config({"live_broker_api_key": "nope"})


def test_rejects_non_finite_numeric_config() -> None:
    with pytest.raises(InvalidConfigError, match="finite"):
        validate_config({"starting_cash_inr": float("inf")})
    with pytest.raises(InvalidConfigError, match="Invalid configuration"):
        validate_config({"buy_threshold": float("nan")})
