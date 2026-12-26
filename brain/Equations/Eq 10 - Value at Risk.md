---
tags: [equation]
---
# Eq 10 - Value at Risk

`VaR95 = 1.645 x SD x sqrt(days) - drift`

The loss the portfolio should not exceed on 95% of days. The bot checks it to Jan 6 against the distance to the $920 floor before every trade (var95_horizon, floor_guard_ok).

## Connected
- [[Rule - VaR floor guard]]
- [[Rule - Account floor]]
- [[Max drawdown]]
- [[Quant math]]
