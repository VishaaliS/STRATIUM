# Opportunity-Cost Switching | No demonstrated net advantage

Keep the one-day score change as a research benchmark. The estimated benefit of replacing an incumbent fell short of costs. Switching beat both benchmarks only in 2021–22. It also increased linked drawdown.

| Policy | 2019–20 | 2021–22 | 2023–24 | Linked net | Sharpe | Max drawdown | Switches | Net at double costs |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| E1 | −1.40% | 7.05% | 1.86% | 7.52% | 0.237 | 12.82% | 0 | −10.47% |
| Score change | −1.32% | 13.56% | 2.03% | 14.34% | 0.409 | 12.61% | 0 | −6.37% |
| Switching on E1 | −1.63% | 16.25% | −7.19% | 6.14% | 0.198 | 14.87% | 186 | −8.33% |
| Switching on score change | −0.74% | 15.54% | −4.29% | 9.77% | 0.291 | 13.88% | 183 | −8.55% |
| 40-point gap | 10.83% | 12.88% | 1.04% | 26.41% | 0.634 | 14.26% | 187 | 0.02% |

## Where the edge went

At 10 bp per side, the 186 switches forecast +15.95 bp net on average. The same replacements realized +18.26 bp gross versus keeping the holding, then −1.79 bp after incremental costs. Only 85 won. The 284 non-gap opportunities passed over averaged −11.82 bp net. Another 12 pairs had a held stock gap through its stop. These shadow trades use equal capital, normal exits and idle proceeds, ignoring later portfolio decisions. They isolate selection and costs. They cannot be summed into the account return.

Without costs the switching portfolio earned 33.13% versus 24.74% for E1 and 34.64% for score change. The zero-cost rule made 349 switches. Double costs reduced that to 55. Different fees change the decision threshold, cash, halts and future positions. The double-cost switches individually averaged +30.17 bp net while the full portfolio lost 8.33%.

The 40-point gap was the closest of the prespecified gaps by realized switch count, selected retrospectively. Its average exposure was 31.04% versus 26.55% for switching. Its return fell to 0.02% with doubled fees. The prespecified 20-point rule lost 5.12% at ordinary fees. Any positive score improvement lost 2.63%. The gap sweep is exploratory.

## Test design

See [protocol](plan.md) and [membership reconstruction](../stress/README.md). Use three independent ₹1m windows and compound their daily paths. Risk limits reset between windows. Each full six-slot book can replace one existing position after regular orders reserve capacity. Skip scheduled exits and gap stops. An opening gap check assumes simultaneous opening prints can be observed before filling the swap at that open. Real execution could be worse. Use regular sizing after selling, so the actual new order may differ in value from the old one.

Simulate each eligible BUY from 2019 onward and its HOLD states until exit. At each close, use only examples closed strictly before that day. Group by completed holding sessions and 20-point score bins with 100 separate. Require at least 20 examples on each side. With fee f and mean gross returns b and h from the next open, switch if (1+b)(1−f)/(1+f) exceeds (1+h). Both alternatives pay a final sale fee. Shadow examples can overlap. No external model or future trade outcomes enter the decision.

The paired annualized Sharpe difference was −0.039 versus E1 (95% interval −0.583 to +0.484) and −0.211 versus score change (−0.741 to +0.284). These are moving-block intervals from 2,000 paired draws of 20 sessions, seed 123, conditional on realized paths. Both include zero. No claim of persistent harm. Normal-cost daily benchmark returns and both fee-level summary metrics reproduced exactly.

The same reconstructed regular NIFTY 50 universe, HDFC price adjustment caveat, missing calendar sessions, simplified industry caps and assumed proportional fees apply. Results reuse development and validation data. No 2025–26 stock outcomes used.

Run `python3 switching.py` from trajectory/ with NumPy, the two cached histories, and prior stress results. [Code](../switching.py) · [Summary](results.csv) · [Switch attribution](attribution.csv) · [Decision ledger](pairs.csv) · [Daily paths](daily.csv) · [Intervals](intervals.csv).
