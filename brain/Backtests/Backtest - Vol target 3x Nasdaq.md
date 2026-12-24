---
tags: [backtest]
---
# Backtest - Vol target 3x Nasdaq

A 30% sleeve in synthetic 3x QQQ (daily reset, 0.95%/yr fee), fixed vs scaled by 18% / QQQ's 20-day volatility (capped at full size).

| 2005 on | Fixed | Vol targeted |
|---|---|---|
| Yearly return | 12.99% | 11.98% |
| Sharpe | 0.72 | 0.85 |
| Max drawdown | -49.53% | -32.82% |
| Worst 8 sessions | -20.27% | -9.78% |

2017 on: Sharpe 0.89 vs 1.02, worst 8 sessions -20.27% vs -9.69%.
On Dec 23, 2026 QQQ's 20-day volatility was 29.5%, so the scale is 0.61 and the leveraged cap is about 18.3% of equity.

**Verdict: live.** Slightly less return, about half the worst 8-session loss. That protects the $920 floor.

## Connected
- [[Volatility targeting]]
- [[Rule - Vol target the leveraged sleeve]]
- [[TQQQ]]
- [[QQQ]]
- [[Rule - Account floor]]
