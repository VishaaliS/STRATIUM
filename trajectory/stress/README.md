# Reverse Lead–Lag | Stress test

**Do not promote.** On reconstructed membership, the primary 126-session strategy had almost exactly the median randomized Sharpe. The original comparison cannot distinguish skill in choosing peers from the generic effect of buying stocks lagging a peer group.

| Rule | Fixed net | Fixed Sharpe | Historical net | Historical Sharpe | Historical max drawdown | Historical net at double cost |
|---|---:|---:|---:|---:|---:|---:|
| E1 | 28.01% | 0.670 | 7.52% | 0.237 | 12.82% | −10.47% |
| One-day score change | 35.98% | 0.789 | 14.34% | 0.409 | 12.61% | −6.37% |
| 63 pairs | 35.94% | 0.816 | 39.27% | 0.901 | 8.41% | 15.77% |
| 126 pairs | 43.54% | 0.932 | 18.74% | 0.471 | 11.57% | −3.32% |
| 189 pairs | 9.60% | 0.295 | 12.63% | 0.350 | 10.84% | −9.17% |
| 252 pairs | 40.20% | 0.891 | 21.65% | 0.560 | 9.58% | −7.38% |

Linked net compounds independent 2019–20, 2021–22 and 2023–24 windows, including resets of drawdown controls. Same [execution rules](../README.md) and 10 bp per side, doubled to 20 bp. Fixed baseline, score change and 126 daily return paths matched the earlier study at both fees. Historical 126 returned 7.80%, 3.90% and 6.01% respectively. Its 24.80 percentage point decline versus fixed reflects overall membership sensitivity including data and rebalance handling. Both benchmarks declined too.

## Randomized peers

For each of 199 seeds replace the three selected followers by three distinct uniformly sampled contemporaneous peers excluding self. Keep the same dates, availability masks, monthly updates, fees, exits and sizing. Rebuild at membership transitions using only pre-month returns. Preserve zero votes for inadequate links. Randomization preserves outdegree but not sector mix or peer popularity. Each trial replays the full portfolio. Identical availability masks reuse identical draws across horizons.

At 126 pairs, 20 of 199 fixed and 99 of 199 historical random networks reached the real Sharpe, giving plus-one upper-tail estimates 0.105 and 0.500. Historical random median Sharpe was 0.468. For net return, 81 of 199 historical networks matched or beat the original. The historical Sharpe advantage over score change was 0.062 with approximate paired 95% interval [−0.755, +0.837] from 2,000 moving-block draws of 20 sessions. This conditions on realized strategy paths. The [protocol](plan.md) required passing both random and interval checks. Both failed.

## Reconstruction and reproducibility

Start with the December 2018 [tracker snapshot](https://github.com/floyds1995/Auto-Index-Constituents-Tracker/blob/main/NSE/Nifty_50.csv). Apply [changes](events.csv) from NSE Indices notices. See [2019 March](https://www.niftyindices.com/Press_Release/ind_prs25022019.pdf), [September](https://www.niftyindices.com/Press_Release/ind_prs28082019.pdf), [2020 March](https://niftyindices.com/Press_Release/ind_prs16032020.pdf), [July](https://www.niftyindices.com/Press_Release/ind_prs02072020_1.pdf), [September](https://www.niftyindices.com/Press_Release/ind_prs20082020.pdf), [2021 March](https://www.niftyindices.com/Press_Release/ind_prs23022021.pdf), [2022 March](https://www.niftyindices.com/Press_Release/ind_prs24022022_1.pdf), [September](https://niftyindices.com/Press_Release/ind_prs01092022.pdf), [2023 July](https://www.niftyindices.com/Press_Release/ind_prs04072023.pdf), [2024 March](https://www.niftyindices.com/Press_Release/ind_prs28022024.pdf) and [September](https://niftyindices.com/Press_Release/ind_prs23082024.pdf).

Use 50 regular constituents per session, 63 distinct stocks. Exclude temporary demerger placeholders and Jio Financial, which lacked 200 bars. March 29, 2019 is absent in the original calendar, so switch April 1. Exits at removal open except HDFC at its last available open July 12, 2023, following the July 4 announcement. Eligibility is required at signal and execution. Prior prices can inform newly admitted names. Historical industry groups are proxies. This is a reconstruction with vendor calendar gaps and no complete corporate-action audit.

Use the original cached adjusted data and 12 additional Yahoo histories including SAMMAANCAP, INDUSTOWER and LTM for legacy symbols. HDFC Ltd uses unadjusted EQ bars from the [NSE archive mirror](https://github.com/floyds1995/Auto-Index-Constituents-Tracker/tree/main/NSE/RawDataOHLCV) with two missing special sessions from [Kaggle](https://www.kaggle.com/datasets/rohanrao/nifty50-stock-market-data). Dividend treatment therefore differs. No 2025–26 stock outcomes used.

Run from trajectory/ with NumPy and the prior study cache. If needed run fetch.py inside stress/ for the extra Yahoo files. HDFC.csv is already extracted. Run `python3 stress.py`, then `cd stress && python3 analyze.py`. [Results](results.csv) · [Daily returns](daily.csv) · [Random trials](random_all.csv) · [Statistical checks](stats.txt).

## Follow-up after seeing the lookbacks

The historical 63-pair variant led the comparison. Extending the random test to all four horizons gave a raw upper-tail estimate of 0.030 for that variant, 0.120 after Bonferroni correction for four lookbacks within historical membership. Its fixed-universe estimate was 0.250. This adjustment covers only four lookbacks, excluding earlier strategy searches. Treat the shorter horizon as exploratory.
