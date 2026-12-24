"""Download full daily price history for every ticker in config/universe.txt.

Runs on GitHub Actions (which has open internet) and writes one CSV per ticker
to data/prices/TICKER.csv with split- and dividend-adjusted prices:
Date,Open,High,Low,Close,Volume
"""
import pathlib
import sys

import pandas as pd
import yfinance as yf

ROOT = pathlib.Path(__file__).resolve().parents[1]
UNIVERSE = ROOT / "config" / "universe.txt"
OUT = ROOT / "data" / "prices"


def tickers():
    for line in UNIVERSE.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            yield line.upper()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    failed = []
    for t in tickers():
        try:
            df = yf.Ticker(t).history(period="max", interval="1d", auto_adjust=True)
            if df.empty:
                raise ValueError("no rows")
            df = df[["Open", "High", "Low", "Close", "Volume"]].copy()
            df.index = pd.to_datetime(df.index).tz_localize(None).date
            df.index.name = "Date"
            df = df.round(4)
            df.to_csv(OUT / f"{t}.csv")
            print(f"{t}: {len(df)} rows, {df.index[0]} to {df.index[-1]}")
        except Exception as e:  # keep going so one bad ticker does not stop the rest
            failed.append(t)
            print(f"{t}: FAILED ({e})", file=sys.stderr)
    if failed:
        print("Failed:", ", ".join(failed), file=sys.stderr)
    if len(failed) == len(list(tickers())):
        sys.exit(1)


if __name__ == "__main__":
    main()
