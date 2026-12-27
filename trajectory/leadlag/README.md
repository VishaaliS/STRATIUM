# Market Lead–Lag Networks | No demonstrated edge

The proposed F4 replacement lost to both benchmarks on linked return, Sharpe and drawdown. It changed the selected entry set on 592 dates versus applying E1 to the same holdings. It cleared the [opportunity threshold](plan.md) in every window. It failed the performance criteria.

| Strategy | 2019–20 | 2021–22 | 2023–24 | Linked net | Sharpe | Max drawdown | Net at double costs |
|---|---:|---:|---:|---:|---:|---:|---:|
| E1 proxy | 9.87% | 9.48% | 6.42% | 28.01% | 0.670 | 11.96% | 8.11% |
| One-day change | 10.06% | 12.80% | 9.52% | 35.98% | 0.789 | 12.31% | 11.51% |
| Lead–lag | −2.53% | 9.08% | 8.98% | 15.86% | 0.419 | 13.38% | −3.34% |
| Reversed direction | 9.81% | 13.91% | 14.75% | 43.54% | 0.932 | 6.95% | 12.35% |
| All peers | −0.73% | −1.62% | 10.45% | 7.86% | 0.232 | 12.68% | −6.24% |

**Mechanism.** Each month rank peers by forward minus backward one-day correlation of index-excess returns using the last 126 complete adjacent pairs before that month. Require positive forward correlation and positive difference. Replace only F4 for both entries and exits with the sign of the three leaders’ average current excess return minus the stock’s own. Zero if fewer than three qualify. Reverse selects the three strongest eligible followers by swapping correlation direction, keeping the same gap formula. Broad uses all available other names. As in E1, score ties use alphabetical priority. The one-day benchmark uses original F4 and breaks identical boundary ties by score improvement.

**Diagnostics.** Across 993 dates with both network-only and baseline-only BUY signals, the first group averaged 1.17 bp less overnight and 3.01 bp more from next open to close. These are gross equal-weight differences before allocation. A small intraday difference did not translate to better portfolio returns. Mean exposure was 29.56% versus E1’s 29.61%. Scaling daily returns retrospectively to 27.25% mean exposure gave 14.64% versus 25.63% for E1 and 32.01% for one-day change.

**Uncertainty.** Paired 20-session moving-block bootstrap, 2,000 draws, seed 123. Approximate 95% intervals for network minus benchmark Sharpe were [−1.02, +0.53] against E1 and [−1.11, +0.36] against one-day change. The reversed control beat one-day change by 0.143 Sharpe with interval [−0.61, +0.84]. These conditional intervals resample realized daily paths without refitting or multiple-testing adjustment. The reversed result is a new hypothesis selected after seeing results. Keep it exploratory.

**Scope.** Same [data and E1 limitations](../README.md), including January 2025 fixed members, survivor bias, vendor adjustments and simplified risk controls. Three independent ₹1m windows reset risk limits and holdings. Linked net compounds them and linked drawdown can exceed a window halt. Fees are 10 or 20 bp each side. No 2025–26 outcomes. Missing consecutive index data also suppresses network signals on the first session back. The validation period has been reused.

Run `python3 leadlag.py` from trajectory/ after reproducing the parent study. Both benchmark daily returns, equity and halt flags matched exactly at both costs. Link timestamps precede each month. Inspect [summary](summary.csv), [daily paths](daily.csv), [links](links.csv), [votes](votes.csv), [changed orders](changes.csv), [timing](timing.csv), [matched exposure](matched.csv), [bootstrap](bootstrap.csv) and [reverse comparison](reverse_bootstrap.csv).
