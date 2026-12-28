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

## 2026-12-28 · STR-002 · Inspect permitted NSE history

- **Model/Tool**: Antigravity coding assistant.
- **Assistance**:
  - Built `stratium/data/exposure.py` documenting the exact prior-exposure audit from `trajectory/README.md`, `signal_probe.py`, and `SPEC.md` §S2, and enforcing hard locks on Validation (`2023–2024`) and Final Sealed (`2025–2026`).
  - Built `stratium/data/cache.py` to snapshot only permitted warm-up + development bars (`2016–2022`) from the existing local `trajectory/cache/` Yahoo Finance files (`INFY.json`, `INDEX.json`) without hitting external networks or copying post-2022 rows.
  - Added bar quality validation (duplicates, non-increasing dates, impossible OHLCV, missing sessions vs benchmark) and SHA-256 tamper detection.
  - Added `stratium data {snapshot,coverage,exposure,range}` CLI commands, `/api/v1/data/{exposure,coverage,range}` FastAPI endpoints, and the `SourcesPanel` tab in React.
  - Excluded `data/cache/` in `.gitignore` so raw vendor-derived price JSON files are not committed or redistributed publicly.
- **Errors & Corrections**:
  - None encountered during STR-002 verification; all 27 Python tests and 4 Vitest tests passed on the first run.
- **Verification**:
  - See `docs/handoffs/STR-002.md` for exact commands and coverage figures.

## 2026-12-28 · STR-003 · Explain the daily five-factor score

- **Model/Tool**: Antigravity coding assistant.
- **Assistance**:
  - Built `stratium/data/reconcile.py` separating raw execution prices from backward split-adjusted closes, recording dividends once on ex-date without double-counting, and flagging special sessions and missing quotes.
  - Built `stratium/factors/s3_controls.py` implementing the exact 5 S3 controls (`F1 Direction`, `F2 Strength`, `F3 Participation`, `F4 Relative performance`, `F5 Conditions`) with causal `<= as_of_date` slicing, complete warm-up blocking (`200` stock / `100` benchmark bars), equal `0.20` weights, and full-precision `>= 0.60` tie handling.
  - Wired `stratium factors score`, `stratium data reconcile-demo`, `GET /api/v1/factors/score`, `GET /api/v1/data/reconcile-demo`, and the React `Factor Lab` tab (`FactorLabPanel.tsx`).
  - Added `tests/test_data_reconcile.py` and `tests/test_factors_s3.py` (including future-price mutation invariance and exact `0.60` tie).
- **Errors & Corrections**:
  - None encountered during STR-003 verification; all 31 Python tests and 4 Vitest tests passed cleanly.
- **Verification**:
  - See `docs/handoffs/STR-003.md`.

## 2026-12-28 · STR-004 · Follow a protected position to its exit

- **Model/Tool**: Antigravity coding assistant.
- **Assistance**:
  - Built `stratium/simulation/risk.py` implementing S5 whole-share sizing (`equity=₹10L`, `0.5%` risk budget, `₹22/share` loss → `227` shares before caps) with fee-aware cash capping.
  - Built `stratium/simulation/replay.py` enforcing the S6 causal daily clock (distinct `signal_date < execution_date`, deduplicated exits, intraday stop check, gap-through-stop overshoot, permanent 10% drawdown halt cancelling pending entries and queueing liquidation, and explicit terminal close).
  - Built `stratium/simulation/fixtures.py` with the three deterministic timelines (`round_trip` ₹634.92 net, `gap_overshoot` ₹1,589.00 beyond stop, `permanent_halt` 10.91% drawdown).
  - Wired `stratium sim {fixtures,replay}` CLI, `GET /api/v1/sim/{fixtures,replay}` FastAPI endpoints, and the React `Timeline` tab (`TimelinePanel.tsx`).
- **Errors & Corrections**:
  - None encountered during STR-004 verification; all 37 Python tests and 4 Vitest tests passed cleanly.
- **Verification**:
  - See `docs/handoffs/STR-004.md`.

## 2026-12-28 · STR-016 · Replay model adaptation and fallback

- **Model/Tool**: Antigravity coding assistant.
- **Assistance**:
  - Built `stratium/research/adaptation.py` (weight validation, strictly matured-evidence E2 updates, E1/E2/E3 fusion toggles, rolling vs scheduled vs scheduled+drift replay with cooldown/recovery, causal invariance check, and unconditional protective exits).
  - Wired `stratium adaptation fixture` CLI, `GET /api/v1/adaptation/fixture` FastAPI endpoint, persisted `data/adaptation/*.json` fixtures, and built `AdaptationReplaySection.tsx` inside `ResearchLabPanel.tsx`.
  - Added `tests/test_adaptation.py` (5 tests) and a Vitest case in `frontend/src/App.test.tsx`.
- **Errors & Corrections**:
  - Caught `ROLLING_BASELINE` latching into sparse fallback on `idx=4` (`len(matured_available)==5 < min_samples=6`); set `min_samples=5` for the success fixture while keeping `12` in the failure fixture.
  - Restored `frontend/src/types.ts` after a non-unique `edit_file` target matched 4 interfaces, then re-applied cleanly with a unique anchor.
- **Verification**:
  - See `docs/handoffs/STR-016.md`.

## 2026-12-28 · STR-019 · Evaluate point-in-time external signals

- **Model/Tool**: Antigravity coding assistant.
- **Assistance**:
  - Built `stratium/research/external_signals.py` with one shared as-of adapter (`select_as_of_vintages`) covering rights checks, UTC publication cutoffs, news deduplication, restatement/revision vintage selection, and safe fallback without inventing coverage.
  - Wired `stratium external-signals fixture` CLI, `GET /api/v1/external-signals/fixture` FastAPI endpoint, persisted `data/external_signals/*.json` fixtures, and built `ExternalSignalsSection.tsx` inside `ResearchLabPanel.tsx`.
  - Added `tests/test_external_signals.py` (4 tests) and a Vitest case in `frontend/src/App.test.tsx`.
- **Errors & Corrections**:
  - None encountered during STR-019 verification; all 9 pytest tests, `tsc --noEmit`, 15 Vitest tests, and Vite build passed on the first run.
- **Verification**:
  - See `docs/handoffs/STR-019.md`.

## 2026-12-28 · STR-020 · Review integrated evidence and uncertainty

- **Model/Tool**: Antigravity coding assistant.
- **Assistance**:
  - Built `stratium/research/validation_centre.py` with synchronized seeded moving-block bootstrap across block lengths 5/10/20, tiny-sample suppression, E6/E7 interaction & sensitivity matrix, study availability registry reading real on-disk artifacts, and `FINAL_SEALED` owner-release lock gate.
  - Wired `stratium validation fixture` CLI, `GET /api/v1/validation/fixture` + `GET /api/v1/validation/sealed` (403) endpoints, persisted `data/validation_centre/*.json` fixtures, and built `ValidationCentrePanel.tsx` as a top-level `Validation` tab in `FloatingNav.tsx` / `App.tsx`.
  - Added `tests/test_validation_centre.py` (4 tests) and a Vitest case in `frontend/src/App.test.tsx`.
- **Errors & Corrections**:
  - None encountered during STR-020 verification; all 10 pytest tests, `tsc --noEmit`, 16 Vitest tests, and Vite build passed on the first run.
- **Verification**:
  - See `docs/handoffs/STR-020.md`.
