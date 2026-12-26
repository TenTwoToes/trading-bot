---
tags: [hub, equation]
---
# Quant math

The fundamental equations in the quant layer. Code: scripts/quantlib.py. Per-ticker numbers refresh in data/quant/latest.json, and each check-in runs scripts/portfolio_risk.py on its planned portfolio.

- [[Eq 01 - Time value of money]]: `FV = PV x (1 + r)^n`
- [[Eq 02 - Log return]]: `r_t = ln(P_t / P_t-1)`
- [[Eq 03 - Sharpe ratio]]: `SR = (Rp - Rf) / SD(Rp)`
- [[Eq 04 - CAPM]]: `E(R) = Rf + Beta x (Rm - Rf)`
- [[Eq 05 - Black-Scholes N(d2)]]: `d2 = [ln(S/K) + (mu - vol^2/2) T] / (vol sqrt T), chance = N(d2)`
- [[Eq 06 - Binomial model]]: `u = e^(vol sqrt dt), d = 1/u`
- [[Eq 07 - Geometric Brownian motion]]: `dS/S = mu dt + vol dW`
- [[Eq 08 - Standard deviation]]: `SD = sqrt(E[(R - mean)^2])`
- [[Eq 09 - Beta]]: `Beta = Cov(Ri, Rm) / Var(Rm)`
- [[Eq 11 - Expected value (edge)]]: `Edge (EV) = (P_win x Average win) - (P_loss x Average loss)`
- [[Eq 10 - Value at Risk]]: `VaR95 = 1.645 x SD x sqrt(days) - drift`

## Connected
- [[Quant layer]]
- [[Playbook]]
- [[Rule - VaR floor guard]]
- [[Rule - Check the odds before entry]]
