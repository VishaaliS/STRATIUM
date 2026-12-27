# STRATIUM Engineering Guide

This guide holds the shared rules, commands, and handoff conventions required by `SPEC.md` §S12.

## Scope & Hard Boundaries

- Historical or simulated data only. No live trading, real funds, broker credentials, leverage, shorts, or derivatives.
- Segregate `SYNTHETIC` fixtures from historical NSE datasets (introduced in STR-002).
- Never expose `FINAL_SEALED` partition runs through CLI read commands or public API endpoints.
- Keep trading logic inside `stratium/` Python services; presentation layers (`api`, `frontend`) are read-only consumers of typed contracts.

## Local Setup & Commands

### Python Engine, CLI & API
```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"

# Generate the seeded synthetic five-vote receipt (offline)
.venv/bin/python -m stratium trace

# List / inspect persisted runs
.venv/bin/python -m stratium list
.venv/bin/python -m stratium show <run_id>

# Run FastAPI read service
.venv/bin/uvicorn stratium.api.app:app --reload --port 8000

# Run Python integration tests (independently or all together)
.venv/bin/pytest -v
```

### React Frontend
```bash
cd frontend
npm install
npm run dev        # http://localhost:5173 (proxies /api -> 127.0.0.1:8000)
npm run typecheck
npm run test
npm run build
```

## Handoff Convention

Every milestone writes a compact handoff under `docs/handoffs/<TICKET>.md` covering:
1. Research & sources
2. Execution (files changed, commands, example output)
3. Design review (blocking vs optional findings)
4. Learning note & defense question
5. Verification commands and results
6. AI log pointer
7. Next-ticket minimum context
