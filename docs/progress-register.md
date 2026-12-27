# STRATIUM Progress Register

| Ticket | Status | Partition / Data | Blockers | Next Dependency |
|---|---|---|---|---|
| STR-001 · Trace a simulated trade in Stratium | Implemented (`a0bc4d8`, `c38a43e`) | `SYNTHETIC` seeded fixture | None | STR-002 |
| STR-002 · Inspect permitted NSE history | Implemented (`0d9174a`) | Offline `INFY.NS` + `^NSEI` dev cache (`2016–2022`) | None | STR-003 |
| STR-003 · Explain the daily five-factor score | Implemented (`4f43b0f`) | S3 controls + reconciliation demo (`2016–2022`) | None | STR-004 |
| STR-004 · Follow a protected position to its exit | Implemented (`ce4463f` + `hold_sessions` fix) | S5 fixtures + `INFY` replay (`2017–2022`) | None | STR-005 |
| STR-005 · Scan and fund a NIFTY portfolio | Implemented & pushed (`01d1484`) | Fixed `NIFTY50-DEV-2022-12-30` + competing-BUYs fixture | None | STR-006 |
| STR-006 · Compare portfolio performance with NIFTY | Implemented (awaiting commit/push) | `E1 vs E0` (`2020–2022`, ≥2y) + 9% DD fixture | None | STR-007 |
| STR-007 · Demonstrate factor value offline | Implemented (awaiting commit/push) | Offline 5-factor ablation (`2020–2022`) + fixture + Streamlit fallback | None | STR-018, STR-026 |
| STR-008 · Compare controlled runs in the Research Lab | Implemented (awaiting commit/push) | Allowlisted paired runs + 4 controls (`2020–2022`) + fixture | None | STR-009, STR-010, STR-011, STR-013, STR-018, STR-025 |
| STR-009 · Decide whether the flagship earns its place | Implemented & pushed (`d4b7c1e`, #11 closed) | Preregistered `H-FLAG-01` vs E1 (`2020–2022`) + changed/zero-change fixtures | None | STR-020 |
| STR-010 · Compare historical and fixed membership | Implemented & pushed (`8264281`, #12 closed) | Verified DEV rebalance intervals (`2019–2022`) + failure fixture | None | STR-020 |
| STR-011 · Investigate portfolio risk vetoes | Implemented (awaiting commit/push) | Sector veto `34% vs 30%`, weekly reset, halt & missing-corr fixtures | None | STR-012, STR-017 |

## Remaining Milestones

- STR-012 through STR-027 remain queued on GitHub under Parent #1.
- Validation (`2023–2024`) and Final Sealed (`2025–2026`) remain locked behind `enforce_permitted_date_range`.
- Owner approval gates remain locked for final evaluation (STR-026) and public deployment (STR-027).
