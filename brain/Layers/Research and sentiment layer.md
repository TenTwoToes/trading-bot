---
tags: [layer]
---
# Research and sentiment layer

One layer since Dec 26, 2026, because what the news says and how it feels go together. Each check-in finds the news (trader-news method: overnight news, earnings, macro events, Reddit trackers), scores those exact headlines with Robert's NLP_BERT_Model, and checks BERT against its own reading of the story. The GitHub Action also scores Yahoo Finance headlines every 15 minutes (data/sentiment/latest.json). BERT is trusted most on company results and price-move headlines and least on events and macro news, where Claude's reading wins (see [[Backtest - BERT spot check]]).

## Connected
- [[Home]]
- [[Backtest - BERT spot check]]
- [[Rule - Research and sentiment must agree]]
