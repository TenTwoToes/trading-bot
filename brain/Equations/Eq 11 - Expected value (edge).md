---
tags: [equation]
---
# Eq 11 - Expected value (edge)

`Edge (EV) = (P_win x Average win) - (P_loss x Average loss)`

The average profit per trade. Positive means a mathematical advantage, zero or negative means no edge. It only proves anything over a large sample, so scripts/edge.py also gives a bootstrap 90% interval: if that spans zero, the result could be luck. Run at the end of every challenge and logged in Backtests as Edge notes, so each new test can be compared.

## Connected
- [[Trade Journal]]
- [[Challenge 2]]
- [[Out-of-sample testing]]
- [[Quant math]]
