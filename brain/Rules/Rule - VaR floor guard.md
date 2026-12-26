---
tags: [rule, hard]
status: HARD
---
# Rule - VaR floor guard

**Status: HARD**

Before any buy, run portfolio_risk.py on the planned portfolio. The 95% VaR to Jan 6 must stay at or under the distance from equity to $920 (floor_guard_ok true). If not, shrink or drop the riskiest buy first, starting with leveraged ETFs.

## Connected
- [[Eq 10 - Value at Risk]]
- [[Rule - Account floor]]
- [[Risk layer]]
- [[Quant math]]
- [[Playbook]]
