# trading-bot

Robert's trading information bot: research, quant testing, sentiment and risk rules combined into one system. Paper trading only. Nothing here is investment advice.

## Layers

1. Research: news, X, Reddit trackers, congressional trades
2. Quant: rule-based strategies backtested on years of daily prices
3. Sentiment: Robert's fine-tuned BERT model (repo `nlp-bert-model`)
4. Discipline: position limits, stops and risk checks (trader-skill pack)
5. Track record: every paper trade logged with the sources behind it

## Data

`data/prices/` holds split- and dividend-adjusted daily prices for the tickers in `config/universe.txt`. A GitHub Action (`.github/workflows/update-prices.yml`) refreshes it every weekday after the close, and whenever the ticker list changes.
