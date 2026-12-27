# STRATIUM · 27 published vertical milestones

[Full specification](SPEC.md) · This sequence replaces the previous draft. Original numbers on checks refer to the 68-item inventory. All 27 tickets are sub-issues of [the specification](https://github.com/VishaaliS/STRATIUM/issues/1). Blockers below use STR milestone numbers. GitHub issue numbers differ.

**Run order** — Start with 01. Deliver the working web and offline baseline through 07. Protect time for 08–09 after 06. Portfolio screens 21–23 can start after 05. Before 26, select completed enhancements, verify their evidence and repeat the rehearsal on that exact manifest. Owner approval gates evaluation and separately gates publication in 27. Unfinished enhancements remain on the roadmap.

**Context** — Each fresh session targets the indicated thousands of tokens including research, changes, tests and handoff. Allow 15% reading, 50% building, 25% verifying and 10% documenting. The largest estimate leaves 30k headroom. Respect the lower of 150k and actual available context. Reassess at 90k or 70% of available context, whichever comes first. Save a handoff before reaching the ceiling if the remaining scope no longer fits. Read scoped excerpts and compact test summaries only. Exclude raw datasets from prompts.

**Every slice** — Ship a working path through input validation, domain logic, stored evidence, service contract and visible result. Test that path end to end with a deterministic fixture and failure case. Reuse working contracts. Keep calculations in Python, the UI tied to run and date, and the final period sealed until 26. Check accessible, responsive behavior. Use [prior research](trajectory/README.md) and [innovation backlog](INNOVATIONS.md) where relevant. The full SPEC governs implementation.

**Every handoff** — Use S10 contracts and S12 workflow across milestones. Record research, execution, design review, learning exercise, verification and limitations, AI log and handoff. Load only relevant SPEC sections, direct predecessor notes and scoped source. User manages GitHub.

## Order and direct blockers

1. **[STR-001 · Trace a simulated trade in Stratium](#m1)** · [GitHub issue #3](https://github.com/VishaaliS/STRATIUM/issues/3) · [File](docs/tickets/STR-001.md) · P0 · 80k · Blocked by None  
   Launch minimal React and FastAPI from a clean setup and open a seeded five-vote decision.

2. **[STR-002 · Inspect permitted NSE history](#m2)** · [GitHub issue #4](https://github.com/VishaaliS/STRATIUM/issues/4) · [File](docs/tickets/STR-002.md) · P0 · 95k · Blocked by 01  
   Select a development instrument and verify its source, calendar and permitted date range before replay.

3. **[STR-003 · Explain the daily five-factor score](#m3)** · [GitHub issue #5](https://github.com/VishaaliS/STRATIUM/issues/5) · [File](docs/tickets/STR-003.md) · P0 · 95k · Blocked by 02  
   Select a date and follow five votes from reconciled prices to the displayed weighted score.

4. **[STR-004 · Follow a protected position to its exit](#m4)** · [GitHub issue #6](https://github.com/VishaaliS/STRATIUM/issues/6) · [File](docs/tickets/STR-004.md) · P0 · 105k · Blocked by 03  
   Open a receipt and step from signal to actual simulated fills, including a forced exit.

5. **[STR-005 · Scan and fund a NIFTY portfolio](#m5)** · [GitHub issue #7](https://github.com/VishaaliS/STRATIUM/issues/7) · [File](docs/tickets/STR-005.md) · P0 · 110k · Blocked by 04  
   Rank eligible stocks on a historical date and see which orders a shared cash balance can fund.

6. **[STR-006 · Compare portfolio performance with NIFTY](#m6)** · [GitHub issue #8](https://github.com/VishaaliS/STRATIUM/issues/8) · [File](docs/tickets/STR-006.md) · P0 · 100k · Blocked by 05  
   Compare E1 to E0 and export the same evidence shown in Performance.

7. **[STR-007 · Demonstrate factor value offline](#m7)** · [GitHub issue #9](https://github.com/VishaaliS/STRATIUM/issues/9) · [File](docs/tickets/STR-007.md) · P0 · 90k · Blocked by 06  
   Remove any vote and explain how trades and measured results changed in the offline judge demo.

8. **[STR-008 · Compare controlled runs in the Research Lab](#m8)** · [GitHub issue #10](https://github.com/VishaaliS/STRATIUM/issues/10) · [File](docs/tickets/STR-008.md) · P1 · 100k · Blocked by 06  
   Choose two registered configurations and inspect their differences against simple controls.

9. **[STR-009 · Decide whether the flagship earns its place](#m9)** · [GitHub issue #11](https://github.com/VishaaliS/STRATIUM/issues/11) · [File](docs/tickets/STR-009.md) · P2 · 110k · Blocked by 08  
   Review one preregistered hypothesis and inspect changed trades against a matched simpler control.

10. **[STR-010 · Compare historical and fixed membership](#m10)** · [GitHub issue #12](https://github.com/VishaaliS/STRATIUM/issues/12) · [File](docs/tickets/STR-010.md) · P1 · 115k · Blocked by 08  
   Switch universe mode and see which stocks and outcomes change at a rebalance.

11. **[STR-011 · Investigate portfolio risk vetoes](#m11)** · [GitHub issue #13](https://github.com/VishaaliS/STRATIUM/issues/13) · [File](docs/tickets/STR-011.md) · P1 · 110k · Blocked by 08  
   Open the Risk Centre and trace a blocked order to remaining portfolio headroom.

12. **[STR-012 · Compare adaptive exits and risk sizing](#m12)** · [GitHub issue #14](https://github.com/VishaaliS/STRATIUM/issues/14) · [File](docs/tickets/STR-012.md) · P1 · 95k · Blocked by 11  
   Inspect whether an alternative exit or volatility budget changed a specific trade.

13. **[STR-013 · Stress simulated execution](#m13)** · [GitHub issue #15](https://github.com/VishaaliS/STRATIUM/issues/15) · [File](docs/tickets/STR-013.md) · P1 · 115k · Blocked by 08  
   Select a stress scenario and trace its impact from one partial fill to net drawdown.

14. **[STR-014 · Audit learning labels across rolling windows](#m14)** · [GitHub issue #16](https://github.com/VishaaliS/STRATIUM/issues/16) · [File](docs/tickets/STR-014.md) · P1 · 105k · Blocked by 12  
   Select an example and see when its outcome became available to a training fold.

15. **[STR-015 · Compare forecasts with observed outcomes](#m15)** · [GitHub issue #17](https://github.com/VishaaliS/STRATIUM/issues/17) · [File](docs/tickets/STR-015.md) · P1 · 115k · Blocked by 14  
   Inspect expected return, profitability probability, downside and uncertainty for an out-of-fold example.

16. **[STR-016 · Replay model adaptation and fallback](#m16)** · [GitHub issue #18](https://github.com/VishaaliS/STRATIUM/issues/18) · [File](docs/tickets/STR-016.md) · P1 · 110k · Blocked by 15  
   Compare E2 and E3 decisions before and after scheduled updates or drift alerts.

17. **[STR-017 · Explain optimized portfolio weights](#m17)** · [GitHub issue #19](https://github.com/VishaaliS/STRATIUM/issues/19) · [File](docs/tickets/STR-017.md) · P1 · 120k · Blocked by 16  
   Compare equal weighting, risk parity and E4 allocation, then inspect E5 protection effects.

18. **[STR-018 · Test five independent factor substitutions](#m18)** · [GitHub issue #20](https://github.com/VishaaliS/STRATIUM/issues/20) · [File](docs/tickets/STR-018.md) · P2 · 110k · Blocked by 07, 08  
   Use one comparison matrix to examine each challenger against the same five-slot control.

19. **[STR-019 · Evaluate point-in-time external signals](#m19)** · [GitHub issue #21](https://github.com/VishaaliS/STRATIUM/issues/21) · [File](docs/tickets/STR-019.md) · P3 · 110k · Blocked by 14, 18  
   Compare a permitted filing, macro or sentiment variant with its price-based substitute.

20. **[STR-020 · Review integrated evidence and uncertainty](#m20)** · [GitHub issue #22](https://github.com/VishaaliS/STRATIUM/issues/22) · [File](docs/tickets/STR-020.md) · P2 · 115k · Blocked by 09, 17  
   Compare E6 and E7 with baseline and incremental controls before recommending a candidate.

21. **[STR-021 · Explore net worth and income](#m21)** · [GitHub issue #23](https://github.com/VishaaliS/STRATIUM/issues/23) · [File](docs/tickets/STR-021.md) · P1 · 100k · Blocked by 05  
   Follow portfolio value through time and open a holding or cash ribbon to reconcile its income.

22. **[STR-022 · Compare holdings to target allocation](#m22)** · [GitHub issue #24](https://github.com/VishaaliS/STRATIUM/issues/24) · [File](docs/tickets/STR-022.md) · P1 · 90k · Blocked by 05  
   Select a treemap tile and inspect its weight and target gap alongside the four reference gauges.

23. **[STR-023 · Replay market decisions through time](#m23)** · [GitHub issue #25](https://github.com/VishaaliS/STRATIUM/issues/25) · [File](docs/tickets/STR-023.md) · P1 · 95k · Blocked by 05  
   Scrub stock tiles, select a symbol and follow a trade or veto without leaving replay.

24. **[STR-024 · Challenge an explained decision](#m24)** · [GitHub issue #26](https://github.com/VishaaliS/STRATIUM/issues/26) · [File](docs/tickets/STR-024.md) · P2 · 90k · Blocked by 16, 23  
   Inspect model contributions and rerun one supported what-if from a historical decision.

25. **[STR-025 · Ask a grounded research question](#m25)** · [GitHub issue #27](https://github.com/VishaaliS/STRATIUM/issues/27) · [File](docs/tickets/STR-025.md) · P3 · 105k · Blocked by 08, 23  
   Ask why a trade was rejected or preview a bounded development experiment from the assistant drawer.

26. **[STR-026 · Rehearse and release frozen evidence](#m26)** · [GitHub issue #28](https://github.com/VishaaliS/STRATIUM/issues/28) · [File](docs/tickets/STR-026.md) · P0 · 100k · Blocked by 07  
   Reproduce the selected candidate on fixtures and package the authorized evaluation for judging.

27. **[STR-027 · Deliver the public judge experience](#m27)** · [GitHub issue #29](https://github.com/VishaaliS/STRATIUM/issues/29) · [File](docs/tickets/STR-027.md) · P1 · 75k · Blocked by 26  
   Open a public URL anonymously and trace the released evidence to the same verified report.

## Acceptance by milestone

<a id="m1"></a>
### STR-001 · Trace a simulated trade in Stratium

P0 · 80k · Blocked by None · [S9](SPEC.md#s9), [S10](SPEC.md#s10), [S12](SPEC.md#s12) · Q01, Q02, Q23, Q28, Q31, Q33, Q34

Launch minimal React and FastAPI from a clean setup and open a seeded five-vote decision. Persist one typed run and receipt, expose it to CLI and the floating dashboard, and start the project, AI and handoff logs.

**Integration demo** — Compare CLI and rendered receipt IDs, amounts and reasons. An unknown run shows a safe error. Keep the dataset synthetic until 02.

- [ ] **Trace one simulated trade** (original 01). Run a seeded five-vote fixture from CLI to a readable decision receipt and initialize the milestone logs. Validate the versioned run identity and reproduce the same receipt offline. Reject an invalid configuration and record a test, review and learning note.
- [ ] **Browse a run in the Stratium web app** (original 46). Serve a permitted run through FastAPI and render the React overview in the floating navigation shell. Show run, partition, date and source with responsive loading, missing and failure states. Reconcile headline measures against CLI and test invalid run requests.

<a id="m2"></a>
### STR-002 · Inspect permitted NSE history

P0 · 95k · Blocked by 01 · [S2](SPEC.md#s2), [S7](SPEC.md#s7), [S10](SPEC.md#s10) · Q03, Q08, Q25

Select a development instrument and verify its source, calendar and permitted date range before replay. Record prior exposure including trajectory studies, seal evaluation intervals, cache stock and benchmark bars and expose authorized coverage to the source panel.

**Integration demo** — Disconnect the provider and reopen the sample. Reject a range straddling the lock at the data boundary, CLI and API without disclosing values.

- [ ] **Protect the unseen period** (original 02). Review the exposure inventory and enforce the allowed development dates in a sample run. Include prior ETF, index and trajectory research and resolve candidate dates before loading stock outcomes. Reject a cross-boundary request and show why without printing held-out values.
- [ ] **Replay one cached NSE price history** (original 03). Acquire a permitted stock and benchmark sample and inspect its offline coverage report. Verify provenance, checksum, redistribution terms and cache reuse. Flag duplicate, missing and impossible bars on a test calendar.

<a id="m3"></a>
### STR-003 · Explain the daily five-factor score

P0 · 95k · Blocked by 02 · [S2](SPEC.md#s2), [S3](SPEC.md#s3), [S8](SPEC.md#s8) · Q10, Q11, Q12, Q25

Select a date and follow five votes from reconciled prices to the displayed weighted score. Version corporate adjustments, validate publication times and return the five-slot snapshot with evidence links in the inspector.

**Integration demo** — Change future prices and assert unchanged earlier votes. Compare the displayed contributions with hand calculations including a tie and incomplete warm-up.

- [ ] **Reconcile actions and market sessions** (original 04). Inspect a corrected stock history next to its raw observations and see discrepancies. Cross-check sampled bars against NSE and retain correction reasons. Verify a split, dividend, special session and missing quote without double counting.
- [ ] **Explain five daily factor votes** (original 05). Select an eligible date and inspect all five normalized votes, source dates and weighted contributions. Hand-check the five S3 controls including relative strength and market conditions. Warm-up and unavailable data block scoring and future edits leave earlier votes unchanged.

<a id="m4"></a>
### STR-004 · Follow a protected position to its exit

P0 · 105k · Blocked by 03 · [S3](SPEC.md#s3), [S5](SPEC.md#s5), [S6](SPEC.md#s6), [S8](SPEC.md#s8) · Q05, Q07, Q17, Q19, Q26

Open a receipt and step from signal to actual simulated fills, including a forced exit. Persist pending orders, protective state, fees and linked fills. Return the position timeline with separate decision and execution dates.

**Integration demo** — Show the ₹634.92 round trip, a gap overshoot and a permanent halt in the timeline. Reject same-close execution and duplicate exits.

- [ ] **Replay a position from entry to exit** (original 06). Run one historical stock using fixed scoring and inspect next-open actions and net proceeds. Verify BUY, HOLD, SELL and STAY OUT at exact thresholds with distinct signal and fill dates. Check two-sided costs and terminal positions against a hand ledger.
- [ ] **Enforce trade and account losses** (original 07). Trace a risk-sized position through a stop, gap or account halt. Verify 227 shares in the S5 fixture and record actual loss beyond the stop. Show peak, breach, cancellation, next executable liquidation and permanent halt.

<a id="m5"></a>
### STR-005 · Scan and fund a NIFTY portfolio

P0 · 110k · Blocked by 04 · [S2](SPEC.md#s2), [S3](SPEC.md#s3), [S5](SPEC.md#s5), [S6](SPEC.md#s6), [S9](SPEC.md#s9) · Q03, Q04, Q06, Q07

Rank eligible stocks on a historical date and see which orders a shared cash balance can fund. Record a dated fixed universe, batch five-vote decisions and equal-weight allocations. Serve a sortable scanner with cash, rank and links to receipts.

**Integration demo** — Replay competing BUYs and verify deterministic allocation, cash reconciliation and missing-history exclusions. Advance the date and confirm no future rank leaks.

- [ ] **Run the fixed-universe portfolio** (original 08). Replay simultaneous NSE candidates in one cash account and inspect allocation decisions. Record the dated fixed list, missing histories and survivorship warning. Verify equal weights, deterministic ties, affordability, no shorts and no duplicate fills.
- [ ] **Scan a historical market session** (original 53). Select a date and sort eligible stocks by rank, votes and decision. Expose skipped evidence and existing positions. Verify the selected universe and absence of future information.

<a id="m6"></a>
### STR-006 · Compare portfolio performance with NIFTY

P0 · 100k · Blocked by 05 · [S1](SPEC.md#s1), [S7](SPEC.md#s7), [S9](SPEC.md#s9) · Q08, Q20, Q21, Q27

Compare E1 to E0 and export the same evidence shown in Performance. Aggregate ledger rows into period returns, realized sales, risk metrics, drawdown and monthly target outcomes. Serve annual and monthly drill-downs.

**Integration demo** — Reconcile a complete month, no-trade month and unrecovered decline across export and UI. Verify identical benchmark dates and two years minimum.

- [ ] **Produce the E0 and E1 report** (original 09). Compare the five-factor portfolio with the passive benchmark after costs over at least two years. Export linked equity, trades and decision evidence with period profit, target hits, win rate and drawdown. Reconcile cash and costs including zero trades, partial months and incomplete coverage.
- [ ] **Explore strategy performance** (original 52). Compare strategies and benchmarks through monthly returns, realized sales and risk detail. Trace a peak, trough and recovery to the ledger. Handle incomplete months and undefined ratios.

<a id="m7"></a>
### STR-007 · Demonstrate factor value offline

P0 · 90k · Blocked by 06 · [S1](SPEC.md#s1), [S7](SPEC.md#s7), [S8](SPEC.md#s8), [S10](SPEC.md#s10) · Q22, Q23, Q26, Q27

Remove any vote and explain how trades and measured results changed in the offline judge demo. Persist five renormalized variants and threshold comparisons. Serve the same report to the web comparison and Streamlit fallback.

**Integration demo** — Disconnect external services and trace a skipped or losing opportunity. Confirm all five outcomes including failed variants remain visible.

- [ ] **Measure each factor’s contribution** (original 10). View all five removal comparisons and the reason for including each factor. Renormalize, report threshold and trade-count effects and preserve weaker results. Repeat on identical dates with fixed settings and retain every trial.
- [ ] **Launch the offline judge demo** (original 11). Open a Streamlit view of a cached development report and follow a losing trade or skipped entry. Trace recorded evidence to a fill or veto without an API key. Run a development threshold change and display the before and after results.

<a id="m8"></a>
### STR-008 · Compare controlled runs in the Research Lab

P1 · 100k · Blocked by 06 · [S7](SPEC.md#s7), [S9](SPEC.md#s9), [S10](SPEC.md#s10) · Q20, Q21, Q27, Q31

Choose two registered configurations and inspect their differences against simple controls. Store manifest-linked baseline results and expose bounded comparisons or cached equivalents with config and metric differences.

**Integration demo** — Reject incompatible runs and held-out requests. Show turnover, exposure, costs and clearly labelled retrospective controls in a paired view.

- [ ] **Compare versioned development runs** (original 12). Run two allowlisted configurations and inspect changes in inputs, outputs and costs. Record config, seed, source, data and artifact versions plus failures. Reject incompatible comparisons and reproduce the same paired metrics.
- [ ] **Compare passive and simple controls** (original 15). Show equal-weight, exposure-matched and moving-average controls beside E1. Align dates, dividends, costs and initial capital. Label retrospective exposure matching and prevent its use as an executable rule.
- [ ] **Compare experiments in the Research Lab** (original 59). Launch bounded development comparisons or select a cached pair and inspect configuration differences. Reflect costs and metrics from matching runs. Reject inaccessible partitions, arbitrary parameters and excessive workloads.

<a id="m9"></a>
### STR-009 · Decide whether the flagship earns its place

P2 · 110k · Blocked by 08 · [S3](SPEC.md#s3), [S7](SPEC.md#s7), [S11](SPEC.md#s11) · Q27, Q30

Review one preregistered hypothesis and inspect changed trades against a matched simpler control. Start from INNOVATIONS and the trajectory verdict. Record prior art and promotion criteria before running one isolated E1 substitution. Surface evidence in the Research Lab.

**Integration demo** — Trace one changed opportunity or document zero changes. Verify comparable exposure, after-cost outcomes and a recorded rejection, inconclusive result or promotion.

- [ ] **Select the flagship hypothesis** (original 13). Review the existing trajectory, lead-lag, switching and stability evidence and register one falsifiable study. Cite prior art, identify a weakness and specify a simple matched control. Record rejection criteria and why the prior ordered-matching result cannot justify promotion.
- [ ] **Test one flagship rule against E1** (original 14). Toggle one candidate on development data and inspect changed decisions and net outcomes. Match selectivity or exposure and report sample counts, costs and adverse cases. Publish a promote, reject or inconclusive verdict including a 30-second explanation.

<a id="m10"></a>
### STR-010 · Compare historical and fixed membership

P1 · 115k · Blocked by 08 · [S2](SPEC.md#s2), [S7](SPEC.md#s7), [S9](SPEC.md#s9) · Q04, Q09, Q25

Switch universe mode and see which stocks and outcomes change at a rebalance. Persist effective membership intervals, process removals and expose eligibility history plus matched-window differences in the scanner.

**Integration demo** — Test a renamed stock, suspended exit and missing interval. Disable unsupported claims where reconstruction fails.

- [ ] **Replay dated membership changes** (original 16). Run a membership-aware portfolio across verified changes and inspect eligibility history. Cover announcements, effective dates, stable identifiers and removals. Test a suspension and missing exit price and disclose unsupported intervals.
- [ ] **Measure membership sensitivity** (original 17). Compare fixed and historical universes over the common verified interval. Report coverage, turnover, exposure, returns and drawdowns. Fail visibly on incomplete evidence and avoid claiming an exact bias estimate.

<a id="m11"></a>
### STR-011 · Investigate portfolio risk vetoes

P1 · 110k · Blocked by 08 · [S5](SPEC.md#s5), [S6](SPEC.md#s6), [S9](SPEC.md#s9) · Q06, Q07, Q17

Open the Risk Centre and trace a blocked order to remaining portfolio headroom. Persist before-and-after exposure, correlation context, pending risk and loss gates. Expose limits, resets, throttle and defensive cash in the risk view.

**Integration demo** — Exercise projected sector exposure of 34% against 30%, a weekly reset and missing correlation history. Compare the displayed decision with logged policy.

- [ ] **Apply exposure and loss gates** (original 19). Inspect rejected or capped orders and defensive cash when the market weakens. Check sector, stock, aggregate pending risk and cash headroom. Test daily and weekly resets, drawdown throttle and recovery.
- [ ] **Explore the Risk Centre** (original 57). Review concentration, correlations, limit headroom, breaches and defensive cash. Trace a rejected order and a drawdown halt. Check missing history and agreement with risk events.

<a id="m12"></a>
### STR-012 · Compare adaptive exits and risk sizing

P1 · 95k · Blocked by 11 · [S5](SPEC.md#s5), [S7](SPEC.md#s7), [S9](SPEC.md#s9) · Q05, Q17

Inspect whether an alternative exit or volatility budget changed a specific trade. Persist matched holding-period and sizing variants and add exit and quantity attribution to the comparison view.

**Integration demo** — Hold sizing fixed while changing duration and vice versa. Demonstrate stop priority with unavailable factors and zero affordable shares.

- [ ] **Compare adaptive exits** (original 18). Inspect when factor weakening or volatility changed exit timing versus fixed holds. Compare 5, 10 and 15 sessions and an explicit expiry rule. Keep stops active with missing features and prohibit same-day re-entry.
- [ ] **Evaluate volatility-based trade sizing** (original 20). Compare ATR sizing with fixed risk under the same exposure gates. Show stop distance, rounded shares and residual budget. Reconcile overshoot and forgone returns under both policies.

<a id="m13"></a>
### STR-013 · Stress simulated execution

P1 · 115k · Blocked by 08 · [S6](SPEC.md#s6), [S7](SPEC.md#s7), [S9](SPEC.md#s9) · Q19, Q20

Select a stress scenario and trace its impact from one partial fill to net drawdown. Persist dated per-side cost items and liquidity constraints. Expose the stress matrix and fill breakdown in the Research Lab.

**Integration demo** — Cross-check a hand invoice, lagged liquidity, one-day delay and adverse dual-touch case. Verify scenario isolation against the base run.

- [ ] **Audit execution costs by fill** (original 22). Select a simulated fill and see dated fee components and impact on net profit. Record sources, assumptions and buy versus sell treatment. Verify rounding on a worked example and avoid duplicate costs.
- [ ] **Simulate constrained fills** (original 23). Inspect partial fills, slippage and cancellations for a low-liquidity session. Use only lagged volume and known opening information. Test adverse gaps, simultaneous barriers and unfilled residuals.
- [ ] **Run the execution stress matrix** (original 24). Compare standard, doubled fees, triple slippage, lower participation, delayed orders and volatile periods. Report unfilled quantity, cost, turnover, net results and breaches. Ensure each scenario changes only its named assumptions.

<a id="m14"></a>
### STR-014 · Audit learning labels across rolling windows

P1 · 105k · Blocked by 12 · [S4](SPEC.md#s4), [S6](SPEC.md#s6), [S7](SPEC.md#s7), [S9](SPEC.md#s9) · Q13, Q15, Q20

Select an example and see when its outcome became available to a training fold. Record barrier and hybrid outcomes, purge overlap by date and expose labelled paths, maturity dates and exclusions in a fold viewer.

**Integration demo** — Check gap, expiry and censored cases. Prove a label ending after the cutoff stays excluded across all stocks.

- [ ] **Audit rolling validation windows** (original 25). Preview training and evaluation windows with sample exclusions and per-fold metrics. Split all symbols by date and purge overlapping labels with an explicit embargo. Test a boundary-spanning example and prevent access to sealed dates.
- [ ] **Inspect triple-barrier labels** (original 26). Follow a candidate to its first profit, loss or expiry outcome and see the net label. Record entry, label end and first availability. Verify ambiguous bars, gaps, costs and censored examples.
- [ ] **Compare hybrid outcome labels** (original 27). Inspect 5, 10 and 20-session outcomes, excursions and adaptive-exit labels together. Verify time to profit and net outcomes on a known path. Exclude immature outcomes and prevent model feedback into its own labels.

<a id="m15"></a>
### STR-015 · Compare forecasts with observed outcomes

P1 · 115k · Blocked by 14 · [S4](SPEC.md#s4), [S7](SPEC.md#s7), [S9](SPEC.md#s9) · Q14, Q16, Q20

Inspect expected return, profitability probability, downside and uncertainty for an out-of-fold example. Fit regression and boosting controls on matching samples. Persist forecasts and expose model diagnostics and interval coverage in the fold viewer.

**Integration demo** — Compare held-out development predictions with realized values and calibration. Show sparse-fold fallback without fitting on later observations.

- [ ] **Run rolling regression controls** (original 28). View out-of-fold net returns and profit probabilities beside realized outcomes. Use training-only preprocessing and linear and logistic baselines. Report error, ranking, Brier score, calibration and counts.
- [ ] **Benchmark gradient boosting** (original 29). Compare boosted forecasts with regression on identical samples. Record training cutoffs, model IDs and deterministic seeds. Verify fallback for sparse folds and distinguish prediction quality from trading profit.
- [ ] **Add downside and uncertainty estimates** (original 30). Read predicted lower quantiles and calibrated intervals for a selected opportunity. Report quantile loss and interval coverage by horizon. Test an unavailable horizon and avoid interpreting scores as probabilities.

<a id="m16"></a>
### STR-016 · Replay model adaptation and fallback

P1 · 110k · Blocked by 15 · [S3](SPEC.md#s3), [S4](SPEC.md#s4), [S7](SPEC.md#s7), [S8](SPEC.md#s8) · Q11, Q12, Q13

Compare E2 and E3 decisions before and after scheduled updates or drift alerts. Version factor weights, model cutoffs and confidence gates. Return the decision timeline with update reasons and fallback states.

**Integration demo** — Toggle each treatment separately. Inject a shift and verify cooldown, recovery and protective exits. Mutating future rows must leave old decisions intact.

- [ ] **Compare adaptive weights in E2** (original 31). Trace five weight changes back to matured evidence and compare fixed scoring. Enforce valid weights and log update times and fallback. Prove future returns cannot change historical decisions.
- [ ] **Run the E3 hybrid decision engine** (original 32). Compare fixed and adaptive weights with and without the model gate. Log the fusion rule, eligibility, confidence and final action. Verify deterministic fallback and unconditional protective exits.
- [ ] **Test scheduled updates and drift** (original 35). Replay model refreshes against rolling and scheduled-only controls. Log drift thresholds, minimum samples, cooldown and recovery. Verify fallback on a simulated shift without future labels.

<a id="m17"></a>
### STR-017 · Explain optimized portfolio weights

P1 · 120k · Blocked by 16 · [S5](SPEC.md#s5), [S7](SPEC.md#s7), [S9](SPEC.md#s9) · Q06, Q17, Q18

Compare equal weighting, risk parity and E4 allocation, then inspect E5 protection effects. Persist feasible proposals and achieved positions. Expose weights, covariance contributions, solver status and risk differences in the comparison view.

**Integration demo** — Test a two-stock calculation, infeasible solver and rounded cash constraint. Isolate the E5 treatment and verify no duplicate transaction charges.

- [ ] **Compare risk parity with equal weights** (original 21). Replay allocations and inspect individual contributions to portfolio variance. Verify a two-asset example and shared cash handling. Handle insufficient history and singular covariance deterministically.
- [ ] **Compare E4 constrained allocation** (original 33). Inspect optimized target weights, uncertainty penalties and cash against both allocation controls. Align horizons, avoid double fees and verify constraints after rounding. Exercise infeasible inputs and display the solver fallback.
- [ ] **Isolate E5 risk effects** (original 34). Show which optimized trades changed under layered protection. Compare against the same run with baseline sizing and mandatory protections. Report turnover, blocked trades, drawdown and missed gains.

<a id="m18"></a>
### STR-018 · Test five independent factor substitutions

P2 · 110k · Blocked by 07, 08 · [S3](SPEC.md#s3), [S7](SPEC.md#s7), [S8](SPEC.md#s8) · Q10, Q27, Q30

Use one comparison matrix to examine each challenger against the same five-slot control. Reuse the ablation runner and shared price inputs. Implement one bounded alternative per slot, record its rationale and show changed votes, overlap and outcomes.

**Integration demo** — Verify each run replaces exactly one factor. Exclude new provider integrations here. Preserve weak or redundant results alongside improvements.

- [ ] **Test F1 direction persistence** (original 37). Compare the baseline trend vote with one independently designed shock-resistant alternative. Explain origin, formula and delayed availability. Show changed votes and contribution after costs.
- [ ] **Test F2 strength and reversals** (original 38). Replace only the strength vote with a persistence or recovery measure. Check neutral and reversal fixtures and compare with simple momentum. Report redundancy and performance under matched conditions.
- [ ] **Test F3 participation** (original 39). Compare volume confirmation with a session-pressure or dated delivery measure. Check missing activity and publication timing. Report vote overlap and net incremental value.
- [ ] **Test F4 relative strength** (original 40). Compare index-relative and eligible sector-relative rankings. Handle ties, sparse sectors and dated classifications. Report sensitivity to peer selection and future membership.
- [ ] **Test F5 market conditions** (original 41). Compare the market trend control with one volatility-aware alternative. Check calendar alignment and missing regime evidence. Report performance and cash exposure across regimes.

<a id="m19"></a>
### STR-019 · Evaluate point-in-time external signals

P3 · 110k · Blocked by 14, 18 · [S2](SPEC.md#s2), [S3](SPEC.md#s3), [S7](SPEC.md#s7) · Q10, Q25

Compare a permitted filing, macro or sentiment variant with its price-based substitute. Use one as-of adapter and one representative series per type. Persist release eligibility and expose coverage, rejected sources and matched comparisons.

**Integration demo** — Test revision, news duplication and late release. Demonstrate safe fallback and no sixth vote. Do not substitute invented coverage.

- [ ] **Evaluate dated fundamentals** (original 42). Compare a five-slot fundamental-quality variant using permitted filing vintages. Verify delayed publication, restatements and sparse coverage. Disable the variant if a reliable as-of history cannot be established.
- [ ] **Evaluate macro context** (original 43). Test one macro release series within the market factor. Document vintage, timezone, revisions and release lag. Compare with F5 or record a reproducible source rejection.
- [ ] **Evaluate sentiment context** (original 44). Compare a dated news-derived F5 variant with its price control. Deduplicate stories and test publication cutoff and missing feeds. Document data rights and reject unsupported coverage.

<a id="m20"></a>
### STR-020 · Review integrated evidence and uncertainty

P2 · 115k · Blocked by 09, 17 · [S7](SPEC.md#s7), [S9](SPEC.md#s9) · Q20, Q21, Q27, Q30

Compare E6 and E7 with baseline and incremental controls before recommending a candidate. Persist paired block intervals, limited interactions and selection rationale. Serve a Validation Centre showing folds, stress, membership and missing evidence.

**Integration demo** — Verify synchronized resampling and a small-sample warning. Mark absent optional studies unavailable. Never expose locked results before release.

- [ ] **Estimate paired uncertainty** (original 36). Compare two synchronized return histories using a seeded block bootstrap. Show interval, sample limits and sensitivity to block length. Preserve shared dates and suppress unsupported conclusions on tiny samples.
- [ ] **Evaluate E6 and E7 interactions** (original 45). Compare the flagship and combined configuration against simple and incremental controls. Predeclare a limited interaction matrix, parameter sensitivity and multi-objective selection rule. Report uncertainty and adverse results and retain the simpler engine when warranted.
- [ ] **Review validation evidence** (original 60). Read folds, factor tests, stress, uncertainty and membership evidence where available. Show pending or unavailable studies and partition labels. Ensure sealed reports are inaccessible until released.

<a id="m21"></a>
### STR-021 · Explore net worth and income

P1 · 100k · Blocked by 05 · [S2](SPEC.md#s2), [S6](SPEC.md#s6), [S9](SPEC.md#s9) · Q24, Q33

Follow portfolio value through time and open a holding or cash ribbon to reconcile its income. Serve dated ledger aggregates to the area chart, accessible Sankey and income view with privacy and date selection.

**Integration demo** — Reconcile the flow to total equity and dividends to source rows. Test privacy, mobile and unavailable versus zero income.

- [ ] **Explore net worth through time** (original 47). Inspect equity history, period changes, holdings and accessible date controls. Verify privacy, prior-window comparison and supported momentum indicators. Check that the view never exposes later holdings.
- [ ] **Trace net worth flow** (original 48). Expand the composition bar and select a holding-to-sector-to-total ribbon. Reconcile proportional flows, cash and total equity with an accessible table. Check keyboard, privacy and mobile behavior.
- [ ] **Inspect dividend income** (original 51). Explore permitted distributions by month and holding. Separate realized gains and avoid double counting. Show unavailable income distinctly from zero.

<a id="m22"></a>
### STR-022 · Compare holdings to target allocation

P1 · 90k · Blocked by 05 · [S5](SPEC.md#s5), [S9](SPEC.md#s9) · Q06, Q18, Q24

Select a treemap tile and inspect its weight and target gap alongside the four reference gauges. Serve dated actual and target holdings from the active allocator, including equal weights. Implement the summary strip, gauge groupings, treemap modes and target ticks.

**Integration demo** — Cross-check signed gaps, cash and area totals. Check keyboard and mobile alternatives against the allocation reference. Optimizer integration is optional here.

- [ ] **Inspect allocation gauges** (original 49). Render the reference summary strip and four segmented semicircles with genuine grouping labels. Check value, cash, invested amount, cost and unrealized gains. Verify responsive stacking and single-account fallback.
- [ ] **Inspect holdings and target deviations** (original 50). Select treemap tiles and compare weights against same-date targets. Toggle move, profit and return with signed values and target gaps. Check area totals, mobile selection and unavailable targets.

<a id="m23"></a>
### STR-023 · Replay market decisions through time

P1 · 95k · Blocked by 05 · [S3](SPEC.md#s3), [S6](SPEC.md#s6), [S8](SPEC.md#s8), [S9](SPEC.md#s9) · Q24, Q26

Scrub stock tiles, select a symbol and follow a trade or veto without leaving replay. Expose as-of frames, synchronized holdings, event annotations and linked receipts. Wire play, speed, pause, step, seek and selection.

**Integration demo** — Seek during playback and verify no later fill is visible. Check the selected stock, final frame, reduced motion and keyboard controls.

- [ ] **Inspect one decision end to end** (original 54). Open a scanner row to trace five contributions through risk and execution. Show why BUY became STAY OUT or a partial allocation. Reconcile template claims with reason IDs and fill records.
- [ ] **Play back the market** (original 58). Scrub dated stock tiles with play, pause, speed, step and synchronized inspector. Update portfolio, cash and trade annotations as the clock changes. Test seek during playback, keyboard controls and end of history.

<a id="m24"></a>
### STR-024 · Challenge an explained decision

P2 · 90k · Blocked by 16, 23 · [S4](SPEC.md#s4), [S8](SPEC.md#s8), [S9](SPEC.md#s9) · Q11, Q26

Inspect model contributions and rerun one supported what-if from a historical decision. Expose reference units and model attribution with immutable policy replay. Present actual and hypothetical results beside separate risk checks.

**Integration demo** — Reconcile attribution in its declared space. A relaxed sector limit cannot bypass other vetoes or change the original receipt.

- [ ] **Replay a counterfactual decision** (original 55). Change one supported threshold and inspect the rerun alongside original evidence. Test 26% plus 8% against 30% and distinguish partial orders. Show infeasible alternatives without editing the ledger.
- [ ] **Explain model contributions** (original 56). Open the model explanation for a forecast with its baseline and units. Verify additive attribution in the declared output space. Keep risk vetoes separate and explain unavailable attribution.

<a id="m25"></a>
### STR-025 · Ask a grounded research question

P3 · 105k · Blocked by 08, 23 · [S8](SPEC.md#s8), [S9](SPEC.md#s9), [S10](SPEC.md#s10) · Q11, Q26, Q29

Ask why a trade was rejected or preview a bounded development experiment from the assistant drawer. Route typed requests to approved analytics and comparisons. Return evidence IDs, chart links and optional narration with deterministic fallback.

**Integration demo** — Disable the provider, inject an unsupported number and request a forbidden action. Verify citations, no secret exposure and unchanged policy.

- [ ] **Ask evidence-backed portfolio questions** (original 61). Route supported questions to read-only analytics and return cited answers in a contextual drawer. Trace return and loss claims to recorded evidence. Test missing evidence, unsupported requests and offline templates.
- [ ] **Ask for a controlled experiment** (original 62). Preview and execute an approved development scenario from the assistant. Link the resulting run and label it hypothetical. Reject arbitrary SQL, code, trading and sealed data access.
- [ ] **Add optional language generation** (original 63). Narrate retrieved evidence using an optional configured provider. Validate numbers and citations against results and fall back on mismatch. Keep keys server-side and prevent model output from changing orders.

<a id="m26"></a>
### STR-026 · Rehearse and release frozen evidence

P0 · 100k · Blocked by 07 · [S1](SPEC.md#s1), [S7](SPEC.md#s7), [S10](SPEC.md#s10), [S11](SPEC.md#s11), [S12](SPEC.md#s12) · Q20, Q22, Q27, Q34, Q35

Reproduce the selected candidate on fixtures and package the authorized evaluation for judging. Validate the chosen manifest, record owner approval before the single final run, then expose read-only results in the demo and package code, report, demo and summary.

**Integration demo** — Reject tampering and unauthorized runs. Verify clean setup, one-page AI summary and threshold-change rehearsal on development only. If approval is pending stop at the rehearsal.

- [ ] **Rehearse a frozen evaluation** (original 64). Dry-run the complete manifest and reproduction workflow on development fixtures. Lock selected policy, baselines, costs, data, update rules and selection rationale. Verify tamper rejection, logged failures and clean offline reproduction without opening the final period.
- [ ] **Run the owner-approved final evaluation** (original 65). Execute the approved frozen comparison once and export the read-only report. Require the owner’s release decision, exposure audit and at least two years of historical backtesting. Record failures, verified outputs, target misses and deviations without retuning.
- [ ] **Package the submission and rehearse** (original 66). Deliver setup, report, short demo, one-page design and AI log with limitations and omissions. Verify instructions on a clean setup and check evidence against all judging categories. Rehearse a 15-minute development-only change and record any missing deliverables.

<a id="m27"></a>
### STR-027 · Deliver the public judge experience

P1 · 75k · Blocked by 26 · [S1](SPEC.md#s1), [S9](SPEC.md#s9), [S10](SPEC.md#s10), [S11](SPEC.md#s11) · Q23, Q32, Q35

Open a public URL anonymously and trace the released evidence to the same verified report. Stage a restricted cached build, test data rights and service limits, then deploy only after explicit publication authorization. Add the verified URL to the package.

**Integration demo** — Check anonymous desktop and mobile access, rejected private requests, API failure, rollback and offline fallback.

- [ ] **Stage the public dashboard safely** (original 67). Serve permitted cached results in a production-like environment with local fallback. Check secrets, data rights, access restrictions, CORS, rate limits and timeouts. Test desktop, mobile, API failure and blocked private requests before publication.
- [ ] **Publish and verify the judge URL** (original 68). After explicit publication authorization deploy the approved read-only report and app. Open anonymously and trace one released result to its manifest. Verify restricted inputs stay private and record rollback and offline fallback.


