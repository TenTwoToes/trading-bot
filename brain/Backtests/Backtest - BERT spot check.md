---
tags: [backtest]
---
# Backtest - BERT spot check

Ten clear headlines run through NLP_BERT_Model on Dec 26, 2026, plus three news-style ones.

| Headline type | Example | BERT |
|---|---|---|
| Results with numbers | "Operating profit rose to EUR 13.1 mn from EUR 8.7 mn" | positive 0.98 (right) |
| Price move | "Shares soar 20% after earnings beat expectations" | positive 0.98 (right) |
| Price move | "The shares fell sharply after the profit warning" | negative 0.97 (right) |
| Results with numbers | "Net sales decreased to EUR 220.5 mn from EUR 470.0 mn" | negative 0.98 (right) |
| Event | "Firm files for bankruptcy as debt mounts" | neutral 0.99 (wrong) |
| Event | "Company announces layoffs of 10,000 workers" | neutral 0.98 (debatable) |
| Event | "Company reports record profits and raises full-year guidance" | neutral 0.98 (wrong) |
| Macro | "Fed signals more rate hikes as inflation stays hot" | positive 0.80 (wrong for stocks) |
| Commodity | "Oil falls 4% as Iran tensions ease" | negative 0.91 (bad for XLE, not for the market) |
| Mixed | "Nvidia shares jump after record data center revenue" | negative 0.75 (wrong) |

**Verdict:** BERT learned from short results-style sentences, so it reads numbers and price moves well and events, macro and longer news headlines poorly. Use it as a second opinion that has to agree with the research, never as the deciding vote.

## Connected
- [[Research and sentiment layer]]
- [[Rule - Research and sentiment must agree]]
