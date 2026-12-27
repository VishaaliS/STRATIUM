# Five-factor system • Innovation backlog

These are research hypotheses and engineering references. None is a commitment to implement or a claim of worldwide novelty.

## Flagship shortlist for STRATIUM

**Prototype update.** [2019–2024 exploratory replay](trajectory/README.md) found no demonstrated edge for ordered matching. Keep E1 as the control. The ranking below records the pre-test research rationale.

**Build the vote-path experiment first.** Two stocks can end today with identical votes. One just regained participation while the other has been losing strength. If there is cash for one, does the sequence tell us which to buy?

This is a research recommendation for [Q30 and S7](SPEC.md#s7). The ranking weighs fit with the five-factor engine, how clearly a judge can inspect a changed decision, and feasibility after E1. No STRATIUM returns have been measured. The proposed contribution is the decision rule and controlled comparison. The underlying methods have prior art.

| Rank | Candidate | Decision changed | Why it ranks here |
|---|---|---|---|
| 1 | Match historical five-vote paths | Which eligible BUY gets scarce cash? | Reuses E1 data and can show the exact historical precedents. Sparse matches are the main risk. |
| 2 | Follow delayed peer moves | Should F4 reward a stock still catching up? | Distinct economic hypothesis with a strong placebo test. Noisy links and overnight repricing make it harder to validate. |
| 3 | Make challengers earn a switch | Should a new BUY displace a valid HOLD? | Directly measurable in rupees. Closest to the planned cost-aware optimizer and requires discretionary replacements. |

### 1. Match historical five-vote paths

[Lo, Mamaysky and Wang](https://www.nber.org/papers/w7613) studied conditional return distributions after algorithmically identified price patterns. [sktime’s source](https://github.com/sktime/sktime/blob/main/sktime/regression/distance_based/_time_series_neighbors.py) and [tslearn’s regression documentation](https://tslearn.readthedocs.io/en/latest/gen_modules/neighbors/tslearn.neighbors.KNeighborsTimeSeriesRegressor.html) show how to predict from nearby time series. STRATIUM would match sequences of five factor votes. The old perturbation test asks whether removing a day changes a BUY. This test keeps every day intact and asks whether order matters.

1. At close t, keep all E1 gates and rank by score first. Only break ties at the funding boundary between flat, eligible stocks with identical current factor vectors. Use exact discrete vote counts before floating-point conversion. Keep the E1 tie-break elsewhere.
2. For each contender, retrieve prior eligible signals across the historical universe with that same final vector. Compare the preceding four sessions using the sum of squared differences over all four dates and five factors. Use only examples whose simulated outcomes were available before the query window began.
3. Take the nearest 20, breaking distance ties by date then symbol. Greedily exclude examples whose feature-to-exit intervals overlap any already chosen. Use mean net return from next-open entry under a fixed five-session E1 policy with normal stops and costs, including signals the portfolio could not fund. Apply the same hypothetical order size and fill rules to both contenders. Fall back to E1 for the entire tie if either lacks 20 examples.
4. Fund the higher estimate subject to unchanged limits. Show both paths, dates, distances, realized historical outcomes and the displaced order. Example for F3 alone, with all other votes equal, is `0 0 −1 0 +1` versus `+1 +1 +1 0 +1`. Neither path wins by definition.

**Decisive test.** Compare E1, a one-day score-change tie-break, and matching after averaging the four prior vectors over time. Use identical eligible history and sampling rules. If averaging works equally well, sequence adds no demonstrated value. Count funded ties and actual changes before looking at returns. Exact matches may be too scarce, particularly if F2 later becomes continuous. Brute-force search is sufficient for a prototype. Cache paths by final vote vector.

### 2. Follow delayed peer moves

**Reverse stress test.** [Historical membership and randomized peers](trajectory/stress/README.md) placed the primary reverse model near the random median. Do not promote.

**Prototype update.** [2019–2024 network replay](trajectory/leadlag/README.md) trailed both benchmarks. Reversed links led on realized returns but remain an unconfirmed exploratory result.

[Bennett, Cucuringu and Reinert](https://arxiv.org/abs/2201.08283) investigate directed lead–lag clusters in US equities and provide [research code](https://github.com/stefanosbennett/mlj-lead-lag). Test a smaller question on NSE daily data. Does today’s leader predict a move that remains tradable after tomorrow’s open?

- Replace F4 alone. Let x be each stock’s close-to-close return minus the index return. At month start use 126 completed paired observations to compute `D(j,i) = corr(x_j[s−1], x_i[s]) − corr(x_i[s−1], x_j[s])`. Freeze the three largest positive D links per stock for the month, requiring positive forward correlation too. Use eligible peers with complete history. Set F4 to zero if fewer than three qualify.
- At close t set `F4_i = sign(mean(x_j[t] for leaders j) − x_i[t])`. A laggard can now receive a positive vote. Apply normal missing-data gates. Log leaders and contributions. Pairwise estimation grows quadratically with universe size.
- Compare original F4, the same gap to all other constituents and reversed links. Separate overnight gaps from subsequent returns. Reject if the effect is gone at the fill, reversed links perform equally well or a broad rebound explains it. Common news, stale closes and selecting extreme correlations can manufacture apparent leaders.

### 3. Make challengers earn a switch

**Prototype update.** [Historical switching replay](trajectory/switching/README.md) produced 6.14% linked net versus 7.52% for E1 and 14.34% for one-day score change. The 186 replacements averaged −1.79 bp after costs. Do not promote.

[Novy-Marx and Velikov](https://mysimon.rochester.edu/novy-marx/research/ToAatTC.pdf) studied separate buy and hold requirements as a way to reduce trading costs. [Microsoft Qlib](https://github.com/microsoft/qlib/blob/main/qlib/contrib/strategy/signal_strategy.py) implements rank-based replacement in TopkDropoutStrategy. E1 already has separate entry and exit thresholds. The additional question is whether a particular replacement pays for itself.

- Only when fully allocated, pair the highest eligible unfunded BUY with the weakest replaceable HOLD. Never delay mandatory exits. For equal capital, estimate the five-session gross return difference using trailing completed simulations grouped by score in 0.2-wide bins and position state. Respect remaining expiry and hold proceeds in cash after exit.
- Switch only if the estimated difference exceeds the extra modeled costs of switching versus holding, including eventual liquidation, all in basis points. Require 20 completed examples per bin, otherwise retain the incumbent. Recheck cash after the sale fills. Log both alternatives and replay the forgone path separately.
- Compare unconditional rank replacement, no voluntary switches and a fixed score gap at similar turnover. Attribute results to avoided fees versus missed winners. Reject if a fixed gap does as well. The extra work is maintaining paired ledgers. If E1 rarely runs out of cash this cannot be a flagship.

### Evidence and promotion rule

[FRONTLINE’s documentary transcript, *To Catch a Trader*](https://www.pbs.org/wgbh/frontline/documentary/to-catch-a-trader/), examines the pursuit of an information advantage at SAC. For the peer experiment, a judge should be able to inspect precisely when each public price became available. [Paul Tudor Jones’s interview excerpt](https://mebfaber.com/2014/11/06/paul-tudor-jones-on-the-200-day-moving-average/) describes an explicit trend exit. Keep protective exits independent of all three experiments. These accounts inform design and supply no estimate of NSE profitability.

**Proposed development screen, to freeze before inspecting outcomes.** Run #1 first against E1 without ML. Require at least 30 changed decision dates spread across three chronological validation windows with at least five per window. This is a feasibility floor, not statistical proof. If ties are too rare, move to #2 and log the reason. Preserve the original stability probe as a separate benchmark.

Use the paired difference in annualized Sharpe of daily net portfolio returns with the same cash convention. Require positive improvement over E1 and the strongest simple control in at least two of three windows and pooled, no worse pooled maximum drawdown, and a positive pooled advantage at double modeled costs. Report paired 20-session block-bootstrap intervals and matched-exposure results. Treat an interval spanning zero as inconclusive. Keep the simpler rule if evidence is weak. Freeze one winner before any untouched evaluation. Apply the safeguards below to every run.

## Original stability experiment

**Does decision stability tell us anything beyond score strength?** Hold the five factors and trading rules fixed. For each potential entry, neutralize each of the last ten sessions in turn. Set that day's overnight and intraday returns to zero, preserve later returns and volume, and recompute the votes. Stability is the fraction of scenarios still producing BUY. These scenarios are sensitivity tests, not probabilities.

[Exploratory probe](signal_probe.py) on [baseline prices](https://github.com/ChBhargavi26/trading-system/blob/main/prices.csv), 2020–2025 only. Of 379 BUY days, 87 changed under at least one perturbation. Of 124 days scoring at least +3, 29 dropped below +2. These are signals, potentially clustered, not completed trades. A single event may carry genuine information. Rejecting fragile signals could remove the best trades.

Compare the unchanged baseline, a stricter score threshold, stability-filtered entries and stability-scaled sizing. Change one rule at a time. Compare within score bands and against matched exposure. Reject the added complexity if it cannot improve development results consistently after costs. Freeze a single candidate before the final evaluation.

## Research candidates

| Idea | Mechanism | Test or failure mode |
|---|---|---|
| Event attribution | Rank historical dates by how much neutralizing each changes the five votes. | Explain which day drove a trade. Sensitivity alone cannot establish cause. |
| Shared-event redundancy | Compare factors' responses to the same perturbations and discount overlapping votes. | Compare with equal weights and ordinary correlation adjustment. |
| Decision reversal distance | Find the smallest plausible change to a recent return that flips the action, measured in trailing volatility units. | Compare with simple distance from the score threshold. |
| Disagreement penalty | Reduce conviction when votes conflict despite a positive average. | Match signals by total score to isolate dispersion. |
| Evidence decay | Downweight old signals according to the age of the event that triggered them. | Compare with fixed lookbacks. Persistent trends may deserve continued weight. |
| Selective abstention | Skip entries when comparable prior decisions have too few completed observations or uncertain net outcomes. | Plot performance against fraction accepted. Use only outcomes known at decision time. |
| Opportunity cost of waiting | Compare entering now with a predeclared one-session delay using historical training examples. | Count missed moves, fees and idle cash. Never use tomorrow's price to decide today. |
| Stability-based risk sizing | Multiply the ordinary risk budget by stability, capped at the baseline limit. | Compare with uniform size reduction at similar exposure. Never weaken protective exits. |
| Dip recovery versus failed rallies | Count reversals around yesterday's close over ten sessions. Use the signed difference as one factor. | Compare with simple momentum and check for double counting. |
| Counterfactual explanations | Show the smallest vote change that would alter a decision and any overriding risk rule. | Replay the proposed change through the actual engine. |

## Approaches observed in reference projects

| Reference | What to study | Why it matters |
|---|---|---|
| [QuantEdge AI](https://github.com/Rishith1705/QuantEdge-AI) | Overnight shock absorption, matched-exposure benchmark, future-data mutation tests and frozen rules | Distinguish selection skill from cash exposure and detect leakage. |
| [FactorLens](https://github.com/Das-R10/dumroo) | Attention versus persistent adoption, rolling rank-correlation weights, risk throttling, profit protection and walk-forward comparisons | Test adaptive weights against equal weights. Verify publication timing before using external data. |
| [Quorum](https://github.com/rohitsagar9/quorum) | Intraday versus overnight pressure, cross-market timing, split corrections, temporary pause and permanent halt | Audit calendar alignment and compare corrected data with the original series. |
| [Trading Decision System](https://github.com/vishxcodes/trading-decision-system) | Session factors, versioned data freeze, stop and threshold sweeps, post-test halt diagnostics | Distinguish frozen results from later explanations. |
| [Five Factor Trading](https://github.com/husse1n10/five-factor-trading) | Volatility-scaled exits, time exit, monthly loss pause and reason ledger | Explain trade lifecycle and distinguish periodic limits from overall limits. |
| [Trading System](https://github.com/ChBhargavi26/trading-system) | Transparent vote baseline, buyer strength and leave-one-factor-out tests | Check whether each factor earns its place and account for threshold changes when removing votes. |

## Experiment safeguards

- Keep exactly five primary factors. Compare replacements in the same slot. Keep execution and risk adjustments separate.
- Establish next-open fills, gap-aware stops, explicit costs, cash constraints and chronological splits before comparisons.
- Report returns, drawdown, target hits, trade count, turnover, exposure, cost sensitivity and uncertainty. Use block resampling if there are enough observations to study dependence.
- Record every attempted variant. Label reused public evaluation periods accurately. Prior exposure to published results matters when choosing a fresh test.
- Independently implement ideas and attribute references. Verify permissions before reusing source code or redistributing datasets.
