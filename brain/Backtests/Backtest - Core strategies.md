---
tags: [backtest]
---
# Backtest - Core strategies

Test period 2017 on (scripts/backtest.py).

| Strategy | Yearly return | Sharpe | Max drawdown |
|---|---|---|---|
| Buy & hold SPY | 14.47% | 0.83 | -33.72% |
| Trend filter (SPY 200-day) | 10.44% | 0.88 | -22.63% |
| Sector momentum (top 3 of 9) | 10.49% | 0.64 | -31.38% |
| Dual momentum (SPY/QQQ/IWM vs bonds) | 9.2% | 0.53 | -33.6% |
| Mean reversion (RSI-2 dip buy) | 3.99% | 0.63 | -12.29% |
| The cake (equal mix of 3) | 8.64% | 0.86 | -17.78% |

None beat buy-and-hold SPY on raw return, but the trend filter and the cake cut the worst drops roughly in half.

## Connected
- [[Rule - Trend filter]]
- [[Rule - Sector momentum]]
- [[Rule - Dual momentum]]
- [[Rule - RSI-2 dip buy]]
- [[Rule - The cake]]
- [[Strategy lab]]
