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
  - **Code review catch (Spec + Standards)**: Initial `stratium/engine/trace.py` computed `approved_qty` for `STAY_OUT`/risk-vetoed runs but still set `exec_qty = fixture.quantity`, emitting filled trades and +₹634.92 P&L even when rejected. Fixed so rejected/`STAY_OUT` runs emit `entry_fill = None`, `exit_fill = None`, and `0.0` P&L.
  - **Standards review catch**: Added `math.isfinite` validators to `TradeReceipt` and `StratiumConfig`, unique-key validation on `FactorSnapshot.votes`, `allow_nan=False` on `json.dumps`, and deduplicated `RUN_ID_PATTERN_STR`, `_is_readable`, and `_call_store`. Also added `aria-controls` / `role="tabpanel"` wiring and vetoed signal display (`raw_signal → final_action`) in the React UI.
  - `pytest` emitted a `StarletteDeprecationWarning` regarding `httpx` vs `httpx2` in Starlette's `TestClient` (non-blocking upstream warning; all tests pass).
- **Verification**:
  - See `docs/handoffs/STR-001.md` for exact test commands and outputs.
- **Rejected Alternatives**:
  - Skipped Docker and database servers for STR-001 to keep the local vertical slice zero-infra and offline-reproducible (`SPEC.md` §S10 prefers simple local modules over distributed infrastructure).
  - Used CSS custom properties directly instead of adding Tailwind/PostCSS config overhead for this single-screen slice.
