---
tags: [hub]
---
# Playbook

The rules the bot reads first each run. Built from the papers in this vault and re-tested on Robert's price data (scripts/research_tests.py).

## Live
- [[Rule - Vol target the leveraged sleeve]]: cap 2x/3x ETFs at signals.playbook.vol_target.max_leveraged_pct_of_equity (about 18.3% of equity on Dec 23).
- [[Rule - Hold overnight]]: do buys in the LATE run, hold through the close, no same-day round trips.
- [[Rule - Pre-holiday session]]: Dec 24 (before Christmas) leans positive for staying invested (small).
- [[Rule - Turn of month]]: Dec 31 to Jan 6, mild reason to be invested, not in cash.

## Caution
- [[Rule - Last session of year]]: no new leveraged buys during Dec 31 because of the calendar alone.

## Context only
- [[Rule - Santa rally]]: faded since 2010.

## Rejected
- [[Rule - Small cap January tilt]]
- [[Rule - Sector reversal]]

## Quant math (before every trade)
- [[Rule - VaR floor guard]]: 95% VaR to Jan 6 must fit inside the distance to $920 (hard).
- [[Rule - Check the odds before entry]]: stop and target first, then read the binomial and N(d2) odds.
- All ten equations: [[Quant math]].

## Research and sentiment together
- [[Rule - Research and sentiment must agree]]: find the news, score those exact headlines with BERT, act only when the two line up.

## Learn from the journal
- Read the last few session notes in [[Trade Journal]] before trading and avoid repeating a mistake they name.

## Always on
- [[Rule - Risk limits]], [[Rule - Account floor]] and [[Rule - VaR floor guard]] beat every other rule.
- Core quant rules: [[Rule - The cake]], [[Rule - Trend filter]], [[Rule - Sector momentum]], [[Rule - Dual momentum]], [[Rule - RSI-2 dip buy]].

## How to cite
In a trade's sources write "Mind Beta 1: <rule note name> (<what it said today>)".
Today's calendar flags are in data/signals/latest.json under playbook.calendar.

## Connected
- [[Home]]
- [[Second brain layer]]
- [[Challenge 2]]
- [[Rule - Only trade what survives 2010 on]]
