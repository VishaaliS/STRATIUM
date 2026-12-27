"""Independently runnable integration tests for file-backed RunStore."""

from pathlib import Path

import pytest

from stratium.core.contracts import PartitionType
from stratium.core.errors import InvalidConfigError, PartitionDeniedError, RunNotFoundError
from stratium.engine.trace import run_seeded_trace
from stratium.storage.store import RunStore


def test_store_round_trips_manifest_and_receipt(tmp_path: Path) -> None:
    store = RunStore(tmp_path)
    receipt = run_seeded_trace(source_revision="testrev")

    store.save_receipt(receipt)
    listed = store.list_runs()
    assert len(listed) == 1
    assert listed[0].run_id == receipt.run_id

    loaded = store.load_receipt(receipt.run_id)
    assert loaded == receipt


def test_store_rejects_missing_and_unsafe_ids(tmp_path: Path) -> None:
    store = RunStore(tmp_path)
    with pytest.raises(RunNotFoundError):
        store.load_receipt("missing-run-001")
    with pytest.raises(InvalidConfigError):
        store.load_receipt("../escape")


def test_store_hides_sealed_partition_runs(tmp_path: Path) -> None:
    store = RunStore(tmp_path)
    receipt = run_seeded_trace(source_revision="testrev")
    sealed_manifest = receipt.manifest.model_copy(
        update={
            "run_id": "sealed-test-001",
            "partition": PartitionType.FINAL_SEALED,
            "permitted_for_read": False,
        }
    )
    sealed_receipt = receipt.model_copy(
        update={
            "run_id": "sealed-test-001",
            "manifest": sealed_manifest,
            "factors": receipt.factors.model_copy(update={"run_id": "sealed-test-001"}),
            "decision": receipt.decision.model_copy(update={"run_id": "sealed-test-001"}),
        }
    )
    store.save_receipt(sealed_receipt)

    assert store.list_runs() == []
    with pytest.raises(PartitionDeniedError):
        store.load_manifest("sealed-test-001")
