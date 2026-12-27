# STRATIUM AI Log

Honest log of AI assistance, errors caught, verification, and decisions per `SPEC.md` §S12.

## 2026-12-28 · STR-001 · Trace a simulated trade in Stratium

- **Model/Tool**: Antigravity coding assistant.
- **Assistance**:
  - Scaffolded the modular Python package (`stratium.core`, `stratium.engine`, `stratium.storage`, `stratium.cli`, `stratium.api`) with Pydantic v2 S10 contracts.
  - Built the seeded synthetic five-vote fixture using `SPEC.md`'s exact ₹634.92 net P&L example (227 shares bought at ₹100, sold at ₹103, 0.1% per side, end-only rounding).
  - Built independently runnable pytest suites for config, engine, storage, CLI, API, and end-to-end CLI/API reconciliation.
  - Built the React + TypeScript + Vite floating-navigation overview shell following `SPEC.md` §S9 visual tokens (ivory, charcoal, muted gold, sage, slate, lavender, coral).
  - Initialized S12 logs (`engineering-guide.md`, `progress-register.md`, `ai-log.md`, `architecture.md`, `docs/handoffs/STR-001.md`).
- **Errors & Corrections**:
  - `pytest` emitted a `StarletteDeprecationWarning` regarding `httpx` vs `httpx2` in Starlette's `TestClient` (non-blocking upstream warning; all tests pass).
  - No fabricated errors recorded.
- **Verification**:
  - See `docs/handoffs/STR-001.md` for exact test commands and outputs.
- **Rejected Alternatives**:
  - Skipped Docker and database servers for STR-001 to keep the local vertical slice zero-infra and offline-reproducible (`SPEC.md` §S10 prefers simple local modules over distributed infrastructure).
  - Used CSS custom properties directly instead of adding Tailwind/PostCSS config overhead for this single-screen slice.
