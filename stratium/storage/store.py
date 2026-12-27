"""File-backed JSON artifact store for STRATIUM runs and receipts.

Enforces strict run ID validation (preventing path traversal), atomic writes,
and read-time partition permission checks.
"""

from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path

from stratium.core.contracts import (
    RUN_ID_PATTERN_STR,
    PartitionType,
    RunManifest,
    TradeReceipt,
)
from stratium.core.errors import InvalidConfigError, PartitionDeniedError, RunNotFoundError

DEFAULT_RUNS_DIR = Path("data/runs")
RUN_ID_PATTERN = re.compile(RUN_ID_PATTERN_STR)


def _is_readable(manifest: RunManifest) -> bool:
    return manifest.permitted_for_read and manifest.partition != PartitionType.FINAL_SEALED


def validate_run_id(run_id: str) -> str:
    if not isinstance(run_id, str) or not RUN_ID_PATTERN.match(run_id):
        raise InvalidConfigError(
            f"Invalid run_id '{run_id}'. Must match {RUN_ID_PATTERN.pattern}."
        )
    return run_id


def _atomic_write_json(target: Path, data: dict) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(data, indent=2, sort_keys=True, allow_nan=False) + "\n"
    fd, tmp_name = tempfile.mkstemp(dir=target.parent, prefix=".tmp-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(payload)
        os.replace(tmp_name, target)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


class RunStore:
    """Stores RunManifest and TradeReceipt artifacts under <base_dir>/<run_id>/."""

    def __init__(self, base_dir: Path | str = DEFAULT_RUNS_DIR) -> None:
        self.base_dir = Path(base_dir)

    def _run_dir(self, run_id: str) -> Path:
        safe_id = validate_run_id(run_id)
        candidate = (self.base_dir / safe_id).resolve()
        root = self.base_dir.resolve()
        if root not in candidate.parents:
            raise InvalidConfigError(f"Unsafe run_id path: '{run_id}'.")
        return candidate

    def save_receipt(self, receipt: TradeReceipt) -> Path:
        run_dir = self._run_dir(receipt.run_id)
        _atomic_write_json(run_dir / "manifest.json", receipt.manifest.model_dump(mode="json"))
        _atomic_write_json(run_dir / "receipt.json", receipt.model_dump(mode="json"))
        return run_dir

    def list_runs(self, *, include_unpermitted: bool = False) -> list[RunManifest]:
        if not self.base_dir.exists():
            return []
        manifests: list[RunManifest] = []
        for entry in sorted(self.base_dir.iterdir()):
            if not entry.is_dir():
                continue
            manifest_path = entry / "manifest.json"
            if not manifest_path.is_file():
                continue
            manifest = RunManifest.model_validate_json(manifest_path.read_text(encoding="utf-8"))
            if not include_unpermitted and not _is_readable(manifest):
                continue
            manifests.append(manifest)
        return manifests

    def load_manifest(self, run_id: str) -> RunManifest:
        run_dir = self._run_dir(run_id)
        manifest_path = run_dir / "manifest.json"
        if not manifest_path.is_file():
            raise RunNotFoundError(f"Run '{run_id}' was not found.")
        manifest = RunManifest.model_validate_json(manifest_path.read_text(encoding="utf-8"))
        if not _is_readable(manifest):
            raise PartitionDeniedError(f"Run '{run_id}' is not permitted for read access.")
        return manifest

    def load_receipt(self, run_id: str) -> TradeReceipt:
        manifest = self.load_manifest(run_id)
        receipt_path = self._run_dir(manifest.run_id) / "receipt.json"
        if not receipt_path.is_file():
            raise RunNotFoundError(f"Receipt for run '{run_id}' was not found.")
        return TradeReceipt.model_validate_json(receipt_path.read_text(encoding="utf-8"))
