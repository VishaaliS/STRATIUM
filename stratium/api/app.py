"""Read-only FastAPI service exposing permitted STRATIUM runs and receipts."""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from stratium import SCHEMA_VERSION, __version__
from stratium.core.contracts import RunManifest, TradeReceipt
from stratium.core.errors import InvalidConfigError, PartitionDeniedError, RunNotFoundError
from stratium.storage.store import DEFAULT_RUNS_DIR, RunStore

ALLOWED_ORIGINS = (
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:4173",
    "http://127.0.0.1:4173",
)


def create_app(runs_dir: Path | str | None = None) -> FastAPI:
    resolved_dir = Path(runs_dir or os.environ.get("STRATIUM_RUNS_DIR", str(DEFAULT_RUNS_DIR)))
    store = RunStore(resolved_dir)

    service = FastAPI(
        title="STRATIUM API",
        version=__version__,
        description="Read-only service for permitted STRATIUM simulation runs and decision receipts.",
    )
    service.add_middleware(
        CORSMiddleware,
        allow_origins=list(ALLOWED_ORIGINS),
        allow_credentials=False,
        allow_methods=["GET"],
        allow_headers=["Accept"],
    )

    @service.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "service": "stratium-api", "schema_version": SCHEMA_VERSION}

    @service.get("/api/v1/runs", response_model=list[RunManifest])
    def list_runs() -> list[RunManifest]:
        return store.list_runs()

    @service.get("/api/v1/runs/{run_id}", response_model=RunManifest)
    def get_run(run_id: str) -> RunManifest:
        try:
            return store.load_manifest(run_id)
        except InvalidConfigError:
            raise HTTPException(status_code=400, detail="Invalid run identifier format.") from None
        except RunNotFoundError:
            raise HTTPException(status_code=404, detail="Requested run was not found.") from None
        except PartitionDeniedError:
            raise HTTPException(status_code=403, detail="Requested run is not permitted.") from None

    @service.get("/api/v1/runs/{run_id}/receipt", response_model=TradeReceipt)
    def get_receipt(run_id: str) -> TradeReceipt:
        try:
            return store.load_receipt(run_id)
        except InvalidConfigError:
            raise HTTPException(status_code=400, detail="Invalid run identifier format.") from None
        except RunNotFoundError:
            raise HTTPException(status_code=404, detail="Requested run receipt was not found.") from None
        except PartitionDeniedError:
            raise HTTPException(status_code=403, detail="Requested run is not permitted.") from None

    return service


app = create_app()
