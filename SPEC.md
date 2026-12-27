# STRATIUM · Product and engineering specification v1.1

## Problem Statement

As a solo hackathon entrant I need to show how five pieces of evidence lead to a simulated trading decision, how much capital is at risk and whether the approach survives realistic costs and unseen data. Judges need to verify the reasoning behind accepted and rejected trades and reproduce the reported results.

## Solution

STRATIUM replays daily NSE cash equities with one shared portfolio. A judge can select a date, inspect five votes, follow an order through risk checks and execution, and compare its strategy with simpler alternatives. A separate development workspace supports controlled experiments. Public visitors see approved results only.

## User Stories

1. As a solo entrant, I want to run a seeded example locally and in the web app, so that I can explain one trade before acquiring data.
2. As a researcher, I want to see permissible dates, data provenance and access restrictions, so that I can protect the unseen period.
3. As an analyst, I want to inspect exactly five as-of votes and their source observations, so that I can verify the score.
4. As a judge, I want to trace a decision from close through next-open fill, fees and exit, so that I can check the realized outcome.
5. As a portfolio manager, I want to rank eligible NSE equities against one cash balance, so that simultaneous orders respect available capital.
6. As a judge, I want to compare monthly net profits and losses with targets and a benchmark, so that I can evaluate the strategy after costs.
7. As an entrant, I want to demonstrate each factor’s contribution offline, so that I can defend the chosen five even without network access.
8. As a researcher, I want to compare immutable runs and configuration changes, so that I can isolate the effect of a rule.
9. As a researcher, I want to test one original hypothesis against a matched control, so that I can reject unsupported improvements.
10. As an analyst, I want to compare historical and fixed index membership, so that I can identify sensitivity to survivorship.
11. As a risk reviewer, I want to inspect the reason a proposed order was blocked, so that I can check that limits outrank forecasts.
12. As a researcher, I want to vary exits and sizing separately, so that I can distinguish their effects.
13. As a judge, I want to stress fees, gaps and fill delays, so that I can see whether execution assumptions drive returns.
14. As a researcher, I want to inspect when training labels matured, so that I can detect leakage across validation folds.
15. As an analyst, I want to compare boosted and regression forecasts alongside uncertainty, so that I can judge calibration.
16. As a researcher, I want to replay weight changes, drift and scheduled model updates, so that I can trace adaptation to available evidence.
17. As a portfolio manager, I want to compare constrained allocation against two simple controls, so that I can assess incremental value after turnover.
18. As a researcher, I want to substitute one factor at a time, so that I can measure redundant evidence.
19. As a data reviewer, I want to check publication lags and fallback behavior for alternative inputs, so that I can exclude unreliable series.
20. As a judge, I want to inspect paired uncertainty, failed trials and selection criteria, so that I can assess the evidence behind the release.
21. As a viewer, I want to trace holdings and income through the net worth flow, so that I can reconcile each amount without double counting.
22. As a viewer, I want to compare actual weights and target gaps, so that I can identify concentrations.
23. As a viewer, I want to scrub a historical session and select a stock, so that I can inspect what was knowable then.
24. As a judge, I want to change a threshold in a separate scenario, so that I can verify the explanation without modifying the original trade.
25. As a researcher, I want to ask an evidence-linked question or request an allowed development comparison, so that I can investigate without exposing sealed results.
26. As an entrant, I want to rehearse, approve and reproduce a frozen evaluation, so that I can submit honest results and explain limitations.
27. As a judge, I want to open the released report anonymously, so that I can verify the demo without credentials.
28. As a maintainer, I want to run a separate integration check for each module, so that I can locate regressions before the full replay.
29. As a solo developer, I want to receive one bounded vertical milestone and its learning note per session, so that I can continue from recorded evidence and explain my changes.

## Implementation Decisions

**Status** — The 35-question design interview is closed. This document defines the agreed product and the order in which to deliver it. It does not certify that the system has been built or that the strategy makes money.

**Mission** — A solo entrant can run, explain and modify a five-factor decision system for Indian equities. A judge can trace a simulated trade from evidence available at the time through a risk decision to its net outcome, and test whether each added algorithm earned its place.

**Reading guide** — Use the decision register to locate the relevant requirements for a ticket. Sections S1–S12 are stable references. “Baseline” means an executable comparison. “Target” means agreed full-product scope. “Proposed” marks an implementation starting point requiring validation. An experiment can fail without invalidating the work. Record later changes in decision records and update this document.

Use S1–S12 and Q01–Q35 for traceability. The acceptance suite appears under Testing Decisions.

### Decision register

Letters refer to the alternatives in each interview question. The descriptions govern implementation. Later explicit decisions supersede earlier recommendations.

| ID | Selection | Decision and comparison | Section |
|---|---|---|---|
| Q01 | A, superseded | Originally clone and modify QuantEdge AI. Q28 replaces this instruction entirely. | S10 |
| Q02 | B | Selective rebuild philosophy. Preserve modular boundaries, independently implement data and replay, replace factors selectively, redesign decisions, UI, risk and evaluation. | S10 |
| Q03 | B | Indian NSE individual cash equities. | S2 |
| Q04 | C | NIFTY 50 constituents as the stock universe. | S2 |
| Q05 | E | Adaptive holding periods with swing trading as the starting point. Compare fixed 5, 10 and 15 sessions. | S5 |
| Q06 | E | Dynamic number of positions and dynamic capital allocation. Cash is allowed. | S5 |
| Q07 | C | Long-only, with defensive cash allocation. | S5 |
| Q08 | C | Ten years of daily history plus indicator warm-up. | S2 |
| Q09 | D | Historical constituents versus a fixed contemporary universe, conditional on data availability. | S2 |
| Q10 | E over B, explore C | Five separately researched algorithms representing distinct behaviours. Prioritize fundamental, macro and sentiment inputs where justified. | S3 |
| Q11 | E | Hybrid mathematical rules, selective ML and optional explanatory AI. Deterministic execution and risk. | S3–S4, S8 |
| Q12 | E over A | Hierarchical filters, adaptive weighting and ML with a fixed weighted control. | S3 |
| Q13 | E over C | Scheduled retraining with drift detection against rolling-window learning. | S4 |
| Q14 | E over C | Predict net return, profitability probability, downside and uncertainty against net-return prediction alone. | S4 |
| Q15 | E over C | Multi-horizon and adaptive-exit labels against triple barriers. | S4 |
| Q16 | C over A | Gradient boosting against linear and logistic regression. LightGBM is the first candidate. | S4 |
| Q17 | E over A | Volatility, portfolio and drawdown controls against fixed risk sizing. | S5 |
| Q18 | E over A+B | Constrained portfolio optimization against equal weighting and risk parity. | S5 |
| Q19 | E over C | Execution constraints and stress tests against cost-aware event-driven replay. | S6 |
| Q20 | E over B | Layered validation and statistical robustness against chronological train, validation and test partitions. | S7 |
| Q21 | E over B | Multi-objective selection against risk-adjusted performance alone. | S7 |
| Q22 | E over B | Baseline first, then independently testable upgrades. | S11 |
| Q23 | E over A | Independent Python engine, FastAPI, React and a Streamlit baseline and fallback. | S10 |
| Q24 | Custom | Wealthfolio-inspired product, allocation screenshot and interactive market replay. Earlier mockups remain studies. | S9 |
| Q25 | E over C | Modular, cached, validated sources with Yahoo Finance and NSE cross-checks as baseline. | S2 |
| Q26 | E over A+B | Decision templates and factor maths augmented by model attribution, counterfactuals and optional narration. | S8 |
| Q27 | E over B+D | Baseline comparison and incremental additions plus removal, interaction and uncertainty tests. | S7 |
| Q28 | B+D | Independent implementation using appropriately licensed libraries. QuantEdge AI remains the primary architectural reference. | S10 |
| Q29 | E over B | Evidence-grounded research assistant, starting with trade explanations. | S8 |
| Q30 | E focused on C | One flagship decision algorithm, supported by factor, portfolio and engineering work. Selection pending research. | S7 |
| Q31 | E over B | Modular monolith with replaceable components and shared contracts. | S10 |
| Q32 | C | Public web application for judges, with local setup for reproduction. Hosting providers remain open. | S10 |
| Q33 | STRATIUM | Product name confirmed. Wordmark, logo and tagline are proposals. | S9 |
| Q34 | Custom | User publishes GitHub issues and hands over one milestone per session. Every ticket includes teaching, research and review. | S12 |
| Q35 | E | Full specification, dependency-aware tickets, judging-weighted priorities and progressive releases. | S11–S12 |

<a id="s1"></a>
### S1. Submission contract

The official two-page challenge brief governs Dumroo Hackathon 2026, Problem 1, Finance. Window from **27 December 2026 at 19:00 IST through 28 December 2026 at 19:00 IST**. Budget remaining time from the actual clock when scheduling.

**Hard boundaries** — Historical or simulated data only. No real money, live orders, broker credentials, leverage, shorts, derivatives or live trading integration. Use one market and product, daily observations and at least two years of history for the submitted historical backtest. Simulated fixtures are useful for tests and UI previews. Clearly segregate them from historical evidence.

| Judging area | Points | Evidence required for release |
|---|---:|---|
| Factors and decisions | 25 | Exactly five justified factors, combination rule, state transitions, reason for every trade and evidence for each factor |
| Backtest quality | 25 | Dated historical data, costs, chronological isolation, benchmark, period profits, win rate, maximum drawdown and target comparison |
| Code quality | 20 | Working code, setup instructions, replaceable components, documented assumptions, tests and repeatable run |
| Risk management | 15 | Entry, exit, position sizing, explicit periodic profit target, per-trade and overall loss limits, actual breaches |
| Demo, explanation and AI log | 15 | Short demo plus one page summarizing design, limits, omissions and reasons, AI use, mistakes and changes or rejections |

Provide a public demo URL, code, setup and data acquisition instructions, backtest report, short demo and the single-page summary with AI log. A detailed log can supplement the page. A custom factor may break a tie and adds no points. Explain its origin. Missing the profit target carries no penalty when honestly tested and explained. Never tune the report to conceal a miss.

For the 15-minute finalist call, rehearse tracing one order, changing a threshold or replacing a factor, predicting the impact, rerunning a development case and explaining the diff. Keep the final evaluation sealed during demonstrations.

<a id="s2"></a>
### S2. Universe, data and time

**Time plan** — Target January 2017 through the last complete available NSE session in December 2026. Acquire earlier warm-up rows separately. Report real coverage and any incomplete year. Approximately 125,000 stock-days is a planning estimate, not an assertion of completeness or independence.

| Partition | Proposed dates | Permitted actions |
|---|---|---|
| Development | 2017–2022 | Research, rolling training and walk-forward evaluation |
| Validation | 2023–2024 | Compare algorithms, choose parameters, fix stress scenarios and freeze |
| Final | 2025–2026 | Run the predeclared evaluation once after locking choices, subject to the exposure audit below |

**Exposure audit before ingesting evaluation data.** Exploratory fixed-universe trajectory research covered individual stocks through 2024 and inspected index availability through 2026. Ordered matching failed its promotion criteria. Treat the earlier validation window as previously explored for those variants. Public project results overlapping 2025–26 have been reviewed. A NIFTYBEES sensitivity probe used observations through 2025. Record exactly what was seen. Keep individual-stock evaluation data and outcomes isolated. If the proposed period influenced selection, reserve a genuinely unexamined later slice before experimentation, revise the split with a reason and label contaminated results exploratory. Do not claim the entire period was unseen. A public benchmark comparison cannot substitute for an untouched test.

**Universe comparison.** Reconstruct membership intervals with announcement dates, effective dates, stable security IDs, ticker changes, removals and delisted securities. Only use changes known and effective by the decision. No pre-listing observations. Predeclare handling of removals, suspension, merger proceeds and unavailable exits. Proposed default is to block new exposure on removal and exit at the next executable price, carrying a flagged position if no fill is available. No fictional sales at stale closes.

Snapshot the contemporary list with an as-of date. Replay both universes with identical costs, clocks, constraints, model policy and initialization. Compare symbol coverage, turnover, trades, net return, drawdown and exposure. Describe the observed difference as sensitivity to membership selection. If reconstruction fails, disclose coverage, use a named fixed-universe fallback for the MVP and defer claims about bias magnitude.

| Input | Candidate sources | Acceptance check |
|---|---|---|
| Daily open, high, low, close and volume | Yahoo Finance with NSE archives | Match dates, currency, units, outliers, split days and sampled cross-source discrepancies |
| Constituents, sectors, actions | NSE Indices notices, NSE and BSE filings | Effective intervals, identifier history, publication time and event treatment |
| Relative and macro context | NIFTY 50, sector indices, India VIX, RBI and FRED | Exact benchmark variant, time zones, original releases and revision vintages |
| Fundamental, delivery and news signals | Dated filings, delivery archives and permitted historical news | Publication delay, revisions, missing coverage, permitted use and deduplication |

Prefer free sources. Verify access and redistribution rights separately. Public availability alone does not establish permission. If redistribution is restricted, publish permitted aggregate results and reproducible retrieval instructions. Provide offline reruns after authorized acquisition. Do not expose raw restricted files through the website.

**Pipeline** — Provider adapters → immutable raw snapshots → validation and reconciliation → corporate action treatment → as-of joins → versioned Parquet indexed by DuckDB → feature snapshots. Use NSE session calendars, including special sessions, and timezone-aware timestamps. Separate event time, availability time and retrieval time. Any observation used at cutoff t must have been available by t. Never join a filing on fiscal period end alone. Apply conservative delays or exclude uncertain inputs.

Validate unique instrument-session keys, increasing dates, positive prices, low ≤ open and close ≤ high, nonnegative volume, missing sessions, stale bars and unexplained jumps. Preserve original and corrected data, reason and source. Separate execution prices from adjusted features. Apply splits to shares and stops and credit dividends once under a documented entitlement policy. Never double-count adjusted returns and dividends. Missing optional feeds trigger a logged, prevalidated five-factor fallback or abstention. Missing required prices block unsafe fills. Persist source versions, checksums, corrections and coverage by split.

<a id="s3"></a>
### S3. Five factors and decision rules

**Invariant** — Each eligible stock has exactly five documented directional scores. Filters, sizing, execution, uncertainty and risk controls have separate responsibilities. Any new directional input belongs inside a named factor. Version and disclose all historical context available to ML. Prevent hidden sixth predictors.

The following formulas are **proposed reproducible controls**, not finalized research algorithms. C is the as-of close, V volume, SMA a trailing mean, R20 a 20-session return and sign maps negative, zero and positive values to −1, 0 and +1. Use consistent action-adjusted histories.

| Slot | Question | Simple behavioural baseline | Research path |
|---|---|---|---|
| F1 Direction | Is price trending upward? | sign(SMA50(C) − SMA200(C)) | Distinguish persistent movement from isolated shocks |
| F2 Strength | Is the move sustained? | Mean of the last 20 daily return signs | Test persistence, reversal and dated fundamental support |
| F3 Participation | Does activity confirm direction? | sign(close − open) when V exceeds the preceding 20-session mean, otherwise 0 | Delivery, unusual volume and session pressure |
| F4 Relative performance | Is this stock outperforming alternatives? | sign(stock R20 − NIFTY 50 R20) | Sector-adjusted ranks or a replacement fundamental-quality specification |
| F5 Conditions | Is the market supportive? | sign(index close − its SMA100) | Volatility, macro releases or dated sentiment |

The alternative hybrid representation discussed was price behaviour, participation, relative strength, fundamental quality and market environment. Test it as a complete five-slot alternative. Do not append extra factors. Implement and research independent algorithms per slot. Document intuition, exact formula, lookback, time availability, direction, output range, missing-value rules, redundancy and ablation findings. Include one independently constructed factor if supported by evidence. Compare with a simpler substitute. Require complete warm-up, including lagged inputs, before a valid score.

**Proposed baseline contract.** Normalize each score to [−1,1] on development-only or trailing information. Fixed nonnegative weights sum to one. Start at 0.2 each. Score S = sum of weight × factor. Report each contribution. Proposed controls below resolve open implementation details for a first development run and must be versioned before use.

| Prior position | Condition in priority order | Decision |
|---|---|---|
| Long | Mandatory exit, halt liquidation, stop or expiry | SELL with overriding reason |
| Long | S ≤ 0, adaptive exit or reduced target | SELL all or the specified reduction |
| Long | No exit or rebalance | HOLD |
| Flat | Missing evidence, ineligible, frozen or risk-blocked | STAY OUT with reason |
| Flat | S ≥ 0.60 and allocation survives sizing | BUY |
| Flat | Otherwise | STAY OUT |

HOLD means no action on an existing position. STAY OUT means no entry. For three-action reporting both map to no new order with position state retained. Separate raw signal, portfolio intent, approved order and actual fill. A rejected BUY must never appear in executed trades. A partial reduction cannot sell more than held. Compare thresholds at full precision with a documented tolerance.

**Engine progression** — V1 fixed score → V2 adaptive weights using matured historical evidence → V3 ML-assisted scoring → V4 eligibility filters, adaptive weights, calibrated predictions, confidence assessment and portfolio selection. V3 should also run on fixed weights to isolate effects. Record the gate sequence, weight update algorithm, thresholds, calibration window and fallback. Freeze an explicit fusion function before validation. Use a simpler version if the advanced engine fails its comparison. Always process protective exits even when features are missing.

<a id="s4"></a>
### S4. Learning, outcomes and adaptation

1. Construct examples from eligible stock-dates with a documented hypothetical next-open entry and common cost policy. Separate these from the ledger of trades actually accepted. Record feature cutoff, entry, label end and when each outcome became knowable.
2. **Label baseline.** Triple barriers use first touch of profit, loss or maximum holding time. The interview's +5%, −3%, 15 sessions were illustrative. Predeclare barriers, opening gaps, tie handling and expiry price. Use the same fill semantics as replay. Store outcome category, time and net return.
3. **Hybrid labels.** Compute 5, 10 and 20-session net outcomes, maximum adverse and favourable excursion, time to profitability and realized outcome under the frozen adaptive exit. Censor unavailable outcomes. No label becomes a feature. Avoid circular training by using a fixed exit policy or out-of-fold historical policy predictions.
4. **Prediction baseline.** Linear regression for expected net return and logistic regression for probability of positive net return. Compare gradient boosting, initially LightGBM, using the same examples. Primary single-output control is expected net return. Multi-output target includes probability, a downside estimate such as the conditional 10th percentile and calibrated prediction intervals. State horizon, units, cost basis and uncertainty method. A score is not a probability.
5. **Evaluation.** Compare return error and ranking quality, probability calibration and Brier score, quantile loss and interval coverage on time-ordered validation. Report sample counts by horizon and regime. Assess trading outcomes separately. Use training-only scaling, imputation, fitting and calibration data with proper time ordering.
6. **Adaptation.** Rolling learning is the baseline. Proposed schedule uses a three-year trailing window, quarterly refits, daily monitoring and monthly factor checks. Schedule the first eligible fit only after sufficient matured observations. Predeclare minimum samples, drift statistic, reference distribution, alert threshold, cooldown, fallback and recovery. Compare scheduled-only with scheduled plus drift response. Drift can trigger reevaluation or a move to fixed scoring or cash.
7. **Final evaluation.** Freeze the algorithm, schedule and all update rules. Automated updates may consume only already matured outcomes at each simulated cutoff. No manual tuning or retrospective drift thresholds. Track training intervals, data versions, seed, model IDs and every fallback. Distinguish frozen-policy adaptive evaluation from a completely static model.

<a id="s5"></a>
### S5. Portfolio, exits and risk

**Policy** — One unlevered, long-only INR account with a shared cash balance. Proposed starting equity ₹10,00,000. Zero or many simultaneous positions. Allow 100% cash. No forced investment. Reduce exposure in adverse conditions under a documented regime rule. The 90%, 70%, 40%, 15% and 0% invested examples for strong bull through severe stress are exploratory. Define regimes using available evidence and log the cap.

**Exits** — Compare fixed 5, 10 and 15-session holds under identical protective rules against adaptive exits driven by weakening factors, trend persistence, volatility, portfolio changes and a configured maximum holding time. Define which conditions tighten stops, trim or close positions before experiments. Barriers used as training labels do not silently become live simulation exit rules. Prevent repeated same-session entries following stops.

**Portfolio comparison** — Use identical eligible candidates and hard limits for equal weighting, risk parity and constrained optimization. For risk parity seek comparable contributions wᵢ(Σw)ᵢ to total variance among active positions. Document cash policy, minimum history, covariance regularization, sector grouping, rebalance schedule, turnover threshold and deterministic tie-breaking.

Proposed optimizer with nonnegative weights w, current weights w₀, expected returns μ, covariance Σ and uncertainty u uses

Maximize expected portfolio return less weighted variance, weighted uncertainty exposure and incremental turnover costs. Use nonnegative risk and uncertainty penalties. Weights must satisfy all stated exposure caps. Keep the unallocated balance in cash.

Align forecast and risk horizons. Reconcile net forecasts with incremental turnover costs so the same charge is never penalized twice. Round down to permitted share quantities, then recheck every constraint and cash including costs. Log solver status and proposed versus achieved allocations. On failure use a prevalidated feasible baseline or prohibit entries while processing exits. Do not bypass caps to satisfy the solver.

**Risk baseline** — Fixed percentage stop and fixed planned risk budget. Target adds volatility-scaled stops and sizing, covariance and concentration controls, daily and weekly gates and drawdown-based risk reduction. Define ATR as average true range including gaps. Freeze lookback and multiplier if used.

| Control | Proposed development setting | Required response |
|---|---:|---|
| Planned loss per trade | 0.5% of equity | Size against stop distance and cost allowance |
| Stock allocation | 15% | Cap or reject oversized order |
| Sector allocation | 30% | Cap or reject projected excess |
| Aggregate open risk | 3% | Include existing and pending risk before adding |
| Daily loss | 2% | Block new exposure for rest of session |
| Weekly loss | 4% | Block new exposure through week end |
| Drawdown throttle | 6% | Reduce risk using a frozen multiplier and recovery rule |
| Overall peak-to-trough drawdown | 10% | Cancel entries, queue liquidation at next executable price, halt for rest of run |
| Monthly profit target | +2% | Report monthly hits and misses, no automatic profit lock by default |

These numbers are provisional, not performance promises. Freeze actual limits, sizing and pause/reset rules before final testing. Calculate daily and weekly losses relative to the preceding period-end marked equity. Use the NSE calendar and initial capital at inception. Daily bars cannot enforce an intraday equity floor. Record first observable trigger, pending exposure, actual loss, overshoot and recovery. Forced exits outrank every model, UI and assistant instruction.

For a proposed entry, planned quantity is the floor of the minimum of risk budget divided by per-share planned loss, affordable shares including fees, and remaining position, sector, liquidity and portfolio headroom in shares. Handle nonlinear fees by recalculating and reducing quantity. Reject invalid distances and zero quantities. Example with ₹10,00,000 equity, ₹5,000 budget and ₹22 planned loss per share gives 227 shares before other caps. An overnight gap can lose more. Report it.

<a id="s6"></a>
### S6. Historical execution and ledger

**Daily reference clock**

1. Start with prior cash, shares, pending orders, risk state and corporate actions effective before open. Load eligible securities and tradability. A security suspension is not a zero return or a guaranteed exit.
2. Process mandatory exits and gaps through a long stop at the available open less adverse slippage. Deduplicate competing exits. Process other sells before buys with explicit settlement and available-cash assumptions.
3. Execute only previously queued entries, no earlier than the next tradable open. Size from prior information, allowing only a conservative fill-time reduction for price gaps or insufficient cash. No full-day volume or high/low to determine that opening size. Resolve partial fills, expiry and cancellation deterministically.
4. Check active intraday stops including entry day. If both stop and profit barrier touch and sequence is unknown, use adverse-first and record ambiguity. Apply fees to each fill. No duplicate fills.
5. Mark cash, dividends, positions and equity at close. Reconcile ledger balances, update high-water mark and risk state. Generate evidence and predictions as of this close, including no-trade outcomes. Queue approved intentions for a future session. A close-derived BUY cannot fill at that same close.
6. At partition end handle pending orders explicitly, either predeclare a terminal liquidation with exit fees or report open positions and mark-to-market separately. Do not silently move trades between splits. Proposed evaluation uses fresh cash per partition and earlier features for warm-up only.

**Costs** — Baseline includes documented per-side charges and slippage. Target models configurable brokerage, STT, GST on applicable fees, exchange charges, stamp duty and other applicable charges with source, effective date and buy/sell treatment. Verify schedules before using them. Allow labelled estimates. Include spread, volatility-dependent slippage, participation limits and market impact using lagged liquidity. Report gross profit, each cost component and net profit.

**Stress matrix** — Standard settings, double charges, triple slippage, reduced volume participation, one extra session of delay and preselected high-volatility periods. Compare turnover, unfilled quantities, costs, net return, drawdown and limit breaches. Mark daily-bar execution as an approximation.

<a id="s7"></a>
### S7. Research, evaluation and the Experiment Engine

#### Flagship contribution

Select one decision-making research question that the entrant can explain in 30 seconds. Keep supporting factor, adaptive risk, portfolio, replay and explanation work subordinate to that question. The innovation backlog remains separate and unchanged. Reopen it in the research phase. No specific invention or global novelty claim has been approved.

A leading hypothesis is whether decisions that survive neutralizing one recent historical session give better net outcomes at comparable score and exposure. The exploratory stability probe found sensitivity on 87 of 379 BUY days and 29 of 124 stronger BUY days in an external NIFTYBEES example. It measured sensitivity, not returns, and is not STRATIUM evaluation evidence. The initial 95 and 37 counts arose from a floating-point comparison and were corrected. Preserve this lesson in reproducibility tests.

For any candidate, document prior art, the failure being addressed, mechanism, formula, data availability, baseline, falsifiable hypothesis, decision criteria, expected costs, failure modes and counterexamples. Evaluate substitutions and interactions. Report negative findings. An explanatory counterfactual need not become a trading signal.

#### Experiment protocol

Each run records the hypothesis, parent run, universe mode, snapshot, date ranges, feature and label versions, costs, policy, seed, commit, dependency versions, config digest, runtime and output checksums. Preserve failures. Make the following progression reproducible with versioned configuration.

| Run | Treatment | Purpose |
|---|---|---|
| E0 | NIFTY 50 passive benchmark | Market comparison |
| E1 | Five fixed weights and simple portfolio policy | End-to-end control |
| E2 | Add adaptive weights | Isolate adaptation |
| E3 | Add ML-assisted scoring | Assess incremental prediction value |
| E4 | Add constrained allocation | Compare with equal weighting and risk parity |
| E5 | Add adaptive risk | Measure protection and forgone returns |
| E6 | Add the flagship under controlled conditions | Compare with an equally selective simpler rule |
| E7 | Integrated release candidate | Evaluate interactions and total complexity |

Run the flagship against E1 early so it does not depend on finishing E2–E5. Also compare equal-weight NIFTY 50, passive exposure-matched investment, simple moving-average crossover and risk parity. Define the crossover windows, rebalancing, cash return, index price versus total-return version, cost assumptions and whether a comparator is theoretical. Label retrospective average-exposure matching as diagnostic. Prefer lagged or prespecified exposure for an executable comparator.

Use identical dates and comparable capital and transaction assumptions. Add one change at a time, then remove each component independently. For five leave-one-factor-out experiments, renormalize weights and check effective threshold changes and trade counts. Where appropriate refit without the removed factor. Report selected pairwise interactions, sensitivity to thresholds, lookbacks, retraining and costs. Keep trial count and rejected variants visible.

**Validation sequence** — Chronological control → rolling or expanding walk-forward folds → purge overlapping label intervals and apply an explicit embargo where needed → compare periods and market conditions → block-bootstrap synchronized portfolio returns when sample size permits → select and lock → final report. Split on trading dates across all stocks, never random rows. Avoid treating correlated symbols or overlapping trades as independent samples. Record block length, repetitions, seed, intervals and small-sample limitations.

**Selection hierarchy** — Enforce hard risk constraints first. Compare against risk-adjusted-only selection, then consider downside-adjusted net performance, consistency across windows, stress resilience, exposure and turnover. Predeclare the primary metric, minimum evidence, pass/fail criteria and tie-break before comparing candidates. Prefer the simpler implementation when added value is unsupported. A high win rate with few trades does not establish reliability.

**Final lock** — Protect evaluation data outside the public experiment process. Save a manifest of selected code, data, parameters, baselines, predeclared universe comparisons and update policy. The owner initiates final evaluation. Append run metadata and failures to an audit log. Publish the resulting read-only report. A deterministic reproduction uses the identical manifest. Any post-test modification or unplanned comparison is labelled exploratory and requires fresh data for a new unseen claim.

#### Reporting definitions

- End equity = cash + marked positions + recognized receivables − liabilities. With no external flows, period net profit = ending equity − starting equity. Return = profit / starting equity. Monthly target attainment = qualifying complete months / eligible complete months. Show partial months separately.
- Win rate = profitable completed round trips after costs / completed round trips. A round trip runs from flat to flat including partial fills. Report scratches, open positions, sample size and undefined rates when no closed trades exist.
- Drawdown magnitude = 1 − equity / running maximum equity including starting capital. Report maximum, peak, trough, recovery date or unrecovered status and duration. Report worst trade and overall limit outcomes separately.
- Report daily equity, monthly and yearly profit, cumulative return, CAGR where meaningful, volatility, Sharpe, Sortino, Calmar, profit factor, turnover, exposure, time in cash, benchmark excess, breaches and costs. Document annualization, downside target, risk-free rate and undefined denominators. No fabricated zeroes.
- Export machine-readable decisions, orders, fills, closed trades, equity, costs, risk events, model updates and metrics alongside a readable report with dataset coverage, assumptions, ablations, stress tests and limitations. Keep development, validation and final figures visually distinct.

<a id="s8"></a>
### S8. Explanations and research assistant

For every stock-session capture decision ID, as-of timestamp, position before, eligibility, five raw and normalized inputs, weighted contributions, model and forecast horizon, uncertainty, thresholds, raw signal, desired and approved allocations, ordered risk checks, binding rule, final action, reason codes and linked execution IDs. Append outcomes later without modifying original evidence.

**Four evidence layers** — Template and arithmetic breakdown → model attribution such as SHAP with declared units and reference → risk and allocation audit → replayed counterfactual. Attribute model output separately from a risk veto. Never add log-odds to a probability or present attribution as causation. Verify the counterfactual with the same rules, specifying other conditions held fixed. If no feasible change is found, say so.

Example fixture for an all-or-nothing order: INFY passes the signal, current sector exposure is 26%, proposed addition is 8%, projected exposure is 34% against 30%. Reject and log STAY OUT. Four percentage points of room remain before other checks. A partial-fill policy could instead cap the request and must explain the different result.

**Assistant target** — Natural-language questions about underperformance, individual decisions, drawdown contributors, innovation impact and hypothetical development changes. Route to allowlisted portfolio analytics, decision lookup and bounded development experiments. Return computed numbers, chart references, run IDs and evidence links. Never invent explanations. State when evidence is missing. No arbitrary code, unrestricted SQL, trading, policy overrides, model mutation or access to sealed data. Separate experiment results from the historical ledger. LLM service is optional. Templates, charts and core execution must work without keys, network calls or an available LLM.

<a id="s9"></a>
### S9. Brand, product experience and interface

**STRATIUM** is the selected name. Proposed display wordmark *Stratium*, five converging layers as a logo concept and tagline *Intelligence behind every decision.* Branding details and name availability remain unverified.

The primary visual reference is [Wealthfolio’s portfolio dashboard guide](https://wealthfolio.app/docs/guide/dashboards/). The approved allocation reference controls the layout specified below. The portfolio and market replay studies used fictional data. Implement original components and branding. Do not use reference screenshots as the interface.

**Visual language** — Premium fintech first, institutional detail on demand, clear AI evidence and distinctive replay. Floating translucent pill-shaped top navigation with restrained blur and shadow, refined serif wordmark, clean system sans-serif text, tabular numerals, warm ivory surfaces, charcoal text, muted gold charts and sage, slate, lavender and soft coral accents. Use rounded white panels, fine separators and generous whitespace. Keep compact controls and global portfolio, date, evaluation partition and run context. Avoid neon, decorative AI graphics, excessive gradients and generic admin layouts. Reconcile the floating top bar with the screenshot's slim icon rail for secondary tools.

| View | Required experience |
|---|---|
| Command Centre / Investments | Value, gain, return, cash, risk status, account and position summaries, top holdings, benchmark and route to decisions |
| Net Worth | Area chart, hover values, privacy toggle, shared ranges from short periods to all history and custom periods, previous-period comparison, velocity and momentum where supported |
| Net Worth Flow | Click the composition bar to expand a proportional Sankey. Select a holding or cash ribbon → category or sector → total assets → net worth. Show amounts, weights and accessible equivalent table. With no debt, assets equal net worth. |
| Portfolio Intelligence / Allocation | Follow the screenshot contract below. Include concentration, correlation and target deviations. |
| Income | Dividends and any modelled interest by period, source and holding. Separate realized trade gains from income. Show unavailable income honestly. |
| Performance | Strategy and benchmark comparison, monthly return grid and bars, realized gains by sale, drawdown, risk ratios and exposure |
| Market Scanner | Eligible constituents for the selected date, sortable five-factor scores, candidate rank, availability, reasons and position status |
| Decision Inspector | Inspect the five factors, forecasts, confidence, portfolio decision, vetoes, counterfactuals, execution and costs. Link back to original evidence. |
| Risk Centre | Trade, sector and account limits, headroom, drawdown, loss triggers, blocked entries, liquidation and overshoots |
| Research Lab | Compare baseline and upgraded runs side by side. Toggle components and change allowed development parameters with a visible config diff. |
| Market Replay | Preserve the original selectable stock tiles, score legend, selected-symbol inspector, playback, pause, speed, steps, seek and synchronized portfolio and cash changes. Add annotated trade and risk events. |
| Validation Centre | Walk-forward periods, factor contribution, fixed versus historical membership, sensitivity, uncertainty, stress and frozen results |
| Research assistant | Context-aware evidence drawer with suggested questions, traceable results and controlled development scenarios |

**Allocation screenshot contract**

1. Top toolbar with overview, performance and income views, portfolio selector and layout controls. Personal spending from the reference is outside trading scope. Use simulated cash movements or omit it.
2. One aligned strip for portfolio value, cash balance, invested value, book cost and unrealized profit/loss. Show currency, holding count and meaningful secondary figures.
3. Four equal cards with segmented semicircular gauges, centre labels, amounts and percentages. Preserve the Accounts, Classes, Regions and Sectors layout. For a single NSE portfolio expose useful alternate groupings such as holdings, equity/cash, risk bands and sectors. Label changes honestly. Never invent accounts or regions.
4. Wide composition treemap with rectangular area proportional to holding value, muted signed colour, ticker and percentage. Switch among daily move, profit/loss and period return. Hover or select to open the position.
5. Narrow target panel with current weights, target ticks, signed percentage-point gaps and rupee deviations. Use optimizer targets for the same timestamp. Cash must reconcile to total equity.

**Acceptance** — All pages use the same selected run and as-of clock. No future information during replay. Keep synthetic previews conspicuously labelled. Display loading, missing, empty, error and stale states. No dead controls, fabricated metrics or bypass buttons. Provide keyboard access, focus indicators, non-colour labels, reduced motion and responsive layouts. Check desktop and mobile, including stacked allocation cards, chart reading and slider drag. Review against the reference before UI acceptance.

<a id="s10"></a>
### S10. Architecture, interfaces and deployment

**Independent implementation.** Use [QuantEdge AI](https://github.com/Rishith1705/QuantEdge-AI) for modular boundaries, exposure controls and evaluation ideas. Q28 cancels cloning and modifying its source. Rebuild the modules independently, attribute research, verify dependency and dataset terms, record versions and licenses. No permission to reuse competitor source is assumed.

Other design references include [Trading System](https://github.com/ChBhargavi26/trading-system) for compact voting, [Five Factor Trading](https://github.com/husse1n10/five-factor-trading) for ledgers, [Trading Decision System](https://github.com/vishxcodes/trading-decision-system) for freeze discipline, [Quorum](https://github.com/rohitsagar9/quorum) for data corrections and [FactorLens](https://github.com/Das-R10/dumroo) for experimental comparisons. Report their claims as external observations only.

**Modular monolith** — One Python research engine callable without a web server. CLI, Streamlit and FastAPI call the same services. React consumes results through typed endpoints. Keep trading logic out of presentation code and the LLM. Prefer simple local modules over distributed infrastructure.

| Module | Responsibility |
|---|---|
| core, configs | Typed records, calendar, money and time conventions, seed, validated configuration and component registry |
| data, factors | Provider adapters, versioned snapshots, point-in-time joins, factor contracts |
| models, decisions | Labelling, fitting, prediction, drift, raw signals and position-aware actions |
| portfolio, risk | Target weights, sizing, constraints, vetoes and risk events |
| execution, backtesting | Simulated fills, accounting, calendar loop and ledger |
| experiments, validation | Comparable runs, diagnostics, isolation, freeze and reporting |
| explainability, assistant | Attributions, replayable reasons and allowlisted queries |
| api, frontend | FastAPI, React, TypeScript, Tailwind and Streamlit fallback |
| tests, research, reports,  | Fixtures, tests, experiments, reproducible evidence and documentation |

**Preferred toolkit** — Python, pandas, NumPy, SciPy, Statsmodels, scikit-learn, LightGBM, SHAP, CVXPY, Parquet, DuckDB, Pytest, FastAPI, React, TypeScript, Tailwind, Plotly and Lightweight Charts as appropriate. Use a custom daily event loop. Pin tested versions. Keep optional dependencies out of the minimum path where feasible.

#### Shared contracts

Every record carries schema version and run context. Use stable IDs, timestamped cutoffs, INR amounts, fractional returns and weights internally and explicit display units. Validate finite values, rounding, permitted enums and unique keys at boundaries.

| Object | Minimum content |
|---|---|
| RunManifest | run and parent IDs, partition, mode, dates, data, universe, model and config versions, seed, source revision and checksums |
| MarketSnapshot | instrument, session, available-at, OHLCV, action flags, eligibility, sector and quality |
| FactorSnapshot | instrument, cutoff, five ordered values, evidence, normalization and availability |
| Forecast | horizon, model, training cutoff, expected net return, probability, downside, interval and fallback state |
| Decision | prior state, factor contributions, gates, signal, reason, proposed size and final action |
| Allocation and RiskEvent | current and target weights, proposed and approved quantity, limits, observed values, breach, response and expiry |
| Order and Fill | decision link, side, quantity, submission and execution times, price, costs, status and residual |
| PortfolioSnapshot | positions, cash, equity, cost basis, realized and unrealized gains, income, peak, drawdown and exposure |
| ExperimentResult | manifest, metrics, comparison IDs, uncertainty, ledger references, warnings and report paths |

Swap components through a validated name registry. Reject incompatible configurations before execution. Example development configuration, subject to ticket-level schemas:

Start development with historical membership where available, fixed scoring, equal weights, fixed percentage risk and event-driven execution. Keep adaptive weights, ML, drift, dynamic allocation, adaptive risk and counterfactual analysis off until explicitly selected.

**Proposed service boundary** — Read endpoints for runs, portfolio by date, holdings, income, allocation, signals, decision details, risk, trades, replay frames, metrics and comparisons. Validated requests for bounded development experiments and assistant queries. Return run ID, as-of time, partition, provenance and units. Reject unauthorized dataset, horizon, range and compute requests. No endpoint for real orders or public final-test unlocking.

**Public release** — A judge can open a URL without installing software or providing credentials. Serve verified precomputed results immediately with provenance. Host the frontend on a suitable static platform and the API on a Python host. Vercel and Railway or Render are candidates, not commitments. Keep secrets server-side. Restrict CORS, size and rate-limit requests, enforce timeouts and isolate writes. Use cached comparisons if remote compute is unavailable. Keep an offline demo and local reproduction path. Docker is optional. Publishing requires the user's authorization and a review of dataset permissions.

**Proposed command surface** — Provide documented commands for opening verified outputs, running development backtests, executing controlled experiments, testing and reproducing released manifests. None should silently download restricted data, publish or unlock unseen evaluation.

<a id="s11"></a>
### S11. Progressive delivery and quality gates

The reviewed roadmap groups 68 acceptance outcomes into 27 proposed vertical milestones. Stories 1–27 follow that sequence. Begin with a synthetic CLI, FastAPI and React receipt in milestone 01. Carry each feature through storage, service, presentation and verification as it lands. Streamlit remains the offline baseline. Milestones 01–07 establish the working baseline. Reserve 08–09 for early research. Milestone 26 requires owner authorization for final evaluation and 27 requires separate publication authorization. Keep the ticket set in review until approved.

Priorities express delivery order. The full product remains specified even if some targets are deferred. This is a solo, time-limited build. Recalculate time available before each milestone. The initial planning split was 30% working baseline, 25% advanced algorithms, 20% research, 15% dashboard and demo, 10% testing and submission. Use these as guides. Integrate tests and the AI log from the first ticket. Reserve a protected final window for freeze, report, deployment verification, recording and submission.

| Priority | Release outcome | Exit evidence |
|---|---|---|
| P0 Critical | Runnable baseline from permitted daily data through five factors, fixed rules, risk, cost-aware replay, explanations, validation split and report. Include code setup, basic UI or CLI demo and submission materials. | Fresh run, reconciled ledger, known-answer tests, demo, target and risk audit, honest limitations and protected final process |
| P1 Competitive | Strengthen evidence and judging coverage. Multi-stock history, data quality, factor removal, benchmarks, adaptive exits, regression and boosting, allocation and risk comparisons, polished primary dashboard and public demo. | Reproducible development comparisons and accessible demo with verified provenance |
| P2 Differentiator | Flagship study, advanced factor research, dual universe, uncertainty and interaction studies, visual replay, flow and decision inspector | Defensible original experiment, meaningful negative or positive results and a repeatable judge walkthrough |
| P3 Extension | Advanced drift policies, optional alternative feeds, deeper stress scenarios, conversational experiments and further visual refinements | Incremental gains or documented learning, no degradation of core reliability |

Protect one early flagship experiment immediately after the baseline, regardless of P2 classification. Basic leakage checks, cost handling, explanation and risk tests remain P0. Public hosting is a committed product goal. If the service fails, retain a working local demo and record the shortfall. If ten years or historical constituents are unavailable, retain the official minimum and label the deviation. If complex models fail, release the strongest defensible simpler candidate. Never silently reduce the number of factors, omit costs or reuse evaluation evidence for tuning.

**Dependencies for future epics** — Foundations and data rights → partition lock and fixtures → point-in-time data and universe → five-factor baseline → risk, sizing and execution → ledger and report → early flagship experiment. Layer ML and optimizer comparisons on the verified baseline. UI can consume typed fixtures once schemas exist, then replace them with verified outputs. Finalize validation protocol before promotion. Freeze → evaluate → release report → verify public and local demos → submit. Prepare documentation throughout. These are planning groups, not issued GitHub tickets.

<a id="s12"></a>
### S12. GitHub issue workflow and knowledge continuity

The user publishes GitHub issues and provides one issue per session. One issue is one independently verifiable milestone. Plan 75k–120k tokens including reading, tests and handoff. Respect the lower of available context and 150k. Reassess at 90k or 70% of available context, whichever comes first. Split unfinished scope before exceeding the limit. The assistant implements the authorized ticket, explains it and provides a handoff. No automatic issue creation, posting, closure or deployment follows from this specification.

**Persistent documents** — This file is authoritative. Preserve the mission, sources, lessons and innovation backlog. Maintain the following project records.

| Record | Contents |
|---|---|
| Engineering guide | Shared engineering rules, scope, commands, safe evaluation and handoff convention |
| Progress register | Completed issues, current milestone, blockers, next dependencies and remaining time |
| AI log | Actual AI help, errors, verification, corrections, rejected suggestions and rationale |
| architecture | Components, interfaces, data lifecycle and diagrams |
| algorithms | Equations, assumptions, examples, baselines and test cases |
| Research | Prior art, research notes and executable investigations |
| decisions | Dated decisions, alternatives, consequences and supersession links |
| design-system | Visual references, tokens, interaction rules and acceptance captures |
| tickets and learning | Issue drafts, milestone summaries, design reviews and short teaching notes |
| Setup guide and reports | Setup, reproduction, demo guide, reports and submission evidence |

**Context rule** — Load the engineering guide, the assigned issue, relevant specification sections, necessary decisions, source files and predecessor handoffs. Do not require the conversation history. Flag contradictions at source and record material scope changes. Separate implementation from teaching without losing the reasoning behind the work.

#### GitHub-ready ticket template

Include the milestone ID and observable outcome, priority, effort, direct blockers, judging relevance, decision references, motivation, sources, baseline, hypothesis, formulas, scope, exclusions, inputs, outputs, tests, fixtures, verification commands, review risks, fallback, documentation and handoff criteria.

#### Completion note for every issue

1. **Research** — Briefly explain the concept, source, alternatives and why this approach was chosen. State when no external research was necessary.
2. **Execution** — What changed, where the relevant code lives, how it runs and a small example.
3. **Design review** — Assess interfaces, correctness, trade-offs, edge cases, technical debt and design or visual checks. Distinguish blocking findings from optional improvements.
4. **Learning** — One compact takeaway and a question or code change the entrant should be able to defend.
5. **Verification** — Commands, outcomes, evidence for each criterion, failures, limitations and checks not run.
6. **AI log** — Record actual assistance, mistakes and decisions. Never invent an error for the log.
7. **Handoff** — Update progress, unresolved items and the minimum context required by the next dependent ticket.

A ticket is complete only when its scoped acceptance criteria, tests, review and notes are accounted for. Mark unmet requirements explicitly. The user controls GitHub status.

## Testing Decisions

The primary acceptance boundary is a complete simulation through its supported run interface and resulting report. Run a small, dated fixture with published expected amounts. Match the CLI, API and displayed receipt to the same manifest. Verify a clean offline rerun. Browser tests exercise the actual React and Streamlit interactions, including loading, errors, keyboard navigation, small screens, privacy and replay.

**Separate module integration tests are required in addition to the full run.** Give every module its own independently runnable integration case against its real adjacent contract. Where a row lists several modules, test each separately. Use small deterministic fixtures, isolated storage and recorded provider responses. Assert externally observable outputs, errors and persisted effects. Avoid assertions about private method calls, internal class layout or incidental rendering details.

| Boundary | Observable integration evidence |
|---|---|
| Shared types and configuration | Round-trip a valid manifest and reject incompatible settings before execution. |
| Data and universe | Ingest a dated fixture and read back permitted bars, actions and membership through the snapshot interface. |
| Factors | Convert corrected snapshots to exactly five votes with timestamps and unavailable reasons. |
| Labels, learning and adaptation | Show mature labels only, reproducible forecasts, calibrations, refits and safe fallback through each interface. |
| Decisions | Map the same snapshot and position to the expected action, contribution total and reason. |
| Portfolio | Convert competing requests into affordable allocations, including cash and solver fallback. |
| Risk | Pass a projected breach through the approval boundary and verify veto and cancellation records. |
| Execution | Submit a queued order to simulated fills and reconcile date, charges and residual quantity. |
| Backtesting and ledger | Reconcile positions, cash and period-end values from actual event records. |
| Experiments and validation | Compare matching manifests, deny restricted runs and verify disjoint time windows and trial history. |
| Reporting | Recompute exports from fixture records including missing values and partial periods. |
| Explanation and assistant | Verify numerical evidence, read-only counterfactuals, refusal of prohibited operations and offline fallback. |
| API and presentation | Verify each client against real service responses including invalid IDs and inaccessible partitions. |
| Release | Smoke-test an anonymous approved report and confirm private artifacts remain inaccessible. |

**Prior art** — The existing trajectory study checks identical vote vectors, non-overlapping histories and aligned comparison dates. The stability probe supplies a floating-point regression case. Adapt those observable invariants to the public interfaces. Neither exploratory study establishes production correctness. Each milestone records test commands, expected and actual results, limitations and a small reproducible failure fixture where relevant.

#### Minimum acceptance suite

- **Data** — Duplicates, split discontinuity, missing session, delisting, late filing, constituent change and insufficient warm-up. Changing future observations must leave earlier factors, orders, model state and portfolio unchanged.
- **Signals** — Known five-score example, equality at each threshold, missing factor, no SELL while flat, no duplicate entry, HOLD versus STAY OUT and exact reason reconstruction.
- **Portfolio** — Competing buys with insufficient cash, target weights plus cash sum to one within tolerance, sector cap veto, deterministic rounding, unavailable covariance and solver failure.
- **Risk and fills** — Entry-day stop, gap through stop, competing exits, ambiguous daily bar, zero volume, cost on both sides, daily and weekly resets, portfolio halt and last-session close. Example fixture buying 227 at ₹100 and selling at ₹103 at 0.1% per side yields ₹634.92 net with end-only rounding.
- **Accounting** — Reconcile cash movements, dividends, realized gains, shares and marked equity every session. Test empty trades, drawdown from an earlier peak and incomplete months. A fall from ₹110,000 to ₹100,100 is 9%.
- **ML and validation** — No overlapping labels across forbidden boundaries, no fitting on future data, same seed and manifest reproduce within declared tolerances, isolated final-run access, identical benchmark periods.
- **Product** — Trace one loss, one successful trade and a rejected decision from UI to ledger. Test as-of replay, allocation sums, charts, keyboard navigation, mobile view, public read-only report, invalid assistant requests and graceful offline fallback.

## Out of Scope

Live trading, real funds, broker access, leverage, short selling, additional traded markets, personal spending management, unrestricted assistant execution and public access to sealed data are excluded. No third-party submission is to be cloned as the implementation. Optional post-hackathon work remains in the product roadmap. This specification does not authorize release, evaluation or creation of the 27 child issues.

## Further Notes

### Open implementation decisions

Resolve through scoped research and tickets, without reopening settled choices. Confirm source permissions and coverage, actual untouched dates, historical membership completeness, the flagship hypothesis and exact five formulas. Specify model fusion, drift rules, confidence calibration, horizons, covariance assumptions, cost schedules, risk settings, objective weights, statistical criteria, design tokens and hosting. Freeze evaluation-sensitive choices before inspecting final results. Keep a dated record of every scope reduction, its reason and the evidence it affects.
