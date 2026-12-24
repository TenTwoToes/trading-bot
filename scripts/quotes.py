"""Snapshot the latest (delayed) price for every ticker in config/universe.txt.

Includes pre-market and after-hours trades, so the 7:45am ET run captures
pre-market prices. Writes data/quotes/latest.json.
"""
import datetime as dt
import json
import pathlib

import yfinance as yf

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "quotes" / "latest.json"


def tickers():
    for line in (ROOT / "config" / "universe.txt").read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            yield line.upper()


def main():
    out = {"generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
           "note": "Delayed quotes from Yahoo via yfinance, including pre/post-market. 'prev_close' is the last regular-session close.",
           "quotes": {}}
    for t in tickers():
        try:
            tk = yf.Ticker(t)
            daily = tk.history(period="5d", interval="1d", auto_adjust=False)
            intraday = tk.history(period="2d", interval="5m", prepost=True, auto_adjust=False)
            if intraday.empty or daily.empty:
                raise ValueError("no data")
            last = intraday.iloc[-1]
            ts = intraday.index[-1]
            today = dt.datetime.now(ts.tz).date()
            regular_today = daily.index[-1].date() == today
            prev_close = float(daily["Close"].iloc[-2] if regular_today else daily["Close"].iloc[-1])
            out["quotes"][t] = {
                "price": round(float(last["Close"]), 4),
                "time": ts.isoformat(),
                "prev_close": round(prev_close, 4),
                "change_pct": round((float(last["Close"]) / prev_close - 1) * 100, 2),
                "session_high": round(float(intraday.loc[intraday.index.date == ts.date(), "High"].max()), 4),
                "session_low": round(float(intraday.loc[intraday.index.date == ts.date(), "Low"].min()), 4),
            }
        except Exception as e:
            out["quotes"][t] = {"error": str(e)[:120]}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=1))
    ok = sum(1 for q in out["quotes"].values() if "price" in q)
    print(f"{ok}/{len(out['quotes'])} quotes")


if __name__ == "__main__":
    main()
