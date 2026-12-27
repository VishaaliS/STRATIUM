# STRATIUM Architecture (STR-001)

## Modular Monolith Overview

```mermaid
flowchart LR
    CLI["stratium.cli (CLI)"] --> Engine["stratium.engine (trace + fixture)"]
    Engine --> Core["stratium.core (contracts + config)"]
    CLI --> Store["stratium.storage (RunStore JSON)"]
    API["stratium.api (FastAPI read-only)"] --> Store
    API --> Core
    UI["frontend (React + Vite)"] --> API
```

## Module Boundaries

- `stratium/core/`: Frozen Pydantic v2 contracts (`RunManifest`, `FactorVote`, `FactorSnapshot`, `Decision`, `ExecutionFill`, `TradeReceipt`), validated `StratiumConfig` with component registry, and typed domain errors (`InvalidConfigError`, `RunNotFoundError`, `PartitionDeniedError`).
- `stratium/engine/`: Offline seeded synthetic five-vote fixture (`fixture.py`) and deterministic trace runner (`trace.py`). Computes exact unrounded cash flows with end-only rounding for INR display.
- `stratium/storage/`: File-backed `RunStore` storing `manifest.json` and `receipt.json` under `data/runs/<run_id>/`. Enforces strict `run_id` regex validation (no path traversal), atomic temp-file writes, and hides `FINAL_SEALED` / unpermitted runs.
- `stratium/cli.py`: `trace`, `list`, and `show` commands calling the exact same engine and store services as the API.
- `stratium/api/app.py`: Read-only FastAPI endpoints (`/health`, `/api/v1/runs`, `/api/v1/runs/{run_id}`, `/api/v1/runs/{run_id}/receipt`) with safe HTTP error mapping (`400`/`403`/`404`) and restricted localhost CORS.
- `frontend/`: React 19 + TypeScript + Vite floating-navigation shell rendering reconciled provenance, KPI strip, Decision Inspector, Five Factor Votes, and Execution & Ledger fills with loading, empty, and error states.
