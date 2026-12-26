---
tags: [equation]
---
# Eq 05 - Black-Scholes N(d2)

`d2 = [ln(S/K) + (mu - vol^2/2) T] / (vol sqrt T), chance = N(d2)`

No options are traded here, but the N(d2) piece of Black-Scholes gives the chance a price ends above a level. The bot uses it for the chance of finishing above a target or below a stop by Jan 6 (p_end_above_target, p_up_horizon).

## Connected
- [[Eq 07 - Geometric Brownian motion]]
- [[Rule - Check the odds before entry]]
- [[Quant math]]
