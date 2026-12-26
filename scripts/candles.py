"""Intraday and daily candles from Alpaca's market data API, with simple candle-pattern reads.

Keys come from the GitHub secrets APCA_API_KEY_ID and APCA_API_SECRET_KEY (Robert's free paper account).
Uses the full-market SIP feed delayed 16 minutes (free plan rule), and falls back to the IEX feed,
then to yfinance, so the file is always written. Writes data/candles/latest.json.
"""
import datetime as dt
import json
import os
import pathlib
import urllib.parse
import urllib.request

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
SYMBOLS = ["SPY", "QQQ", "IWM", "DIA", "TQQQ", "SQQQ", "SSO", "SDS", "SH", "PSQ",
           "XLK", "XLF", "XLV", "XLE", "XLI", "XLY", "XLP", "XLU", "XLB", "XLC", "XLRE",
           "TLT", "IEF", "SHY", "GLD",
           "AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "TSLA", "AVGO", "AMD", "NFLX", "JPM", "UNH", "LLY", "XOM", "COST"]
ET = dt.timezone(dt.timedelta(hours=-5))  # winter (EST). Fine for this challenge, which ends Jan 6.
KEY = os.environ.get("APCA_API_KEY_ID", "")
SECRET = os.environ.get("APCA_API_SECRET_KEY", "")
BASE = "https://data.alpaca.markets/v2/stocks/bars"


def alpaca_bars(timeframe, start, end, feed):
    out, token = {}, None
    while True:
        q = {"symbols": ",".join(SYMBOLS), "timeframe": timeframe, "start": start.isoformat(), "end": end.isoformat(),
             "feed": feed, "adjustment": "all", "limit": 10000}
        if token:
            q["page_token"] = token
        req = urllib.request.Request(BASE + "?" + urllib.parse.urlencode(q),
                                     headers={"APCA-API-KEY-ID": KEY, "APCA-API-SECRET-KEY": SECRET})
        with urllib.request.urlopen(req, timeout=30) as r:
            d = json.load(r)
        for s, rows in (d.get("bars") or {}).items():
            out.setdefault(s, []).extend(rows)
        token = d.get("next_page_token")
        if not token:
            break
    frames = {}
    for s, rows in out.items():
        df = pd.DataFrame(rows)
        df["t"] = pd.to_datetime(df["t"], utc=True).dt.tz_convert(ET)
        frames[s] = df.rename(columns={"o": "Open", "h": "High", "l": "Low", "c": "Close", "v": "Volume", "vw": "VWAP"}).set_index("t")
    return frames


def yf_bars(interval, period):
    import yfinance as yf
    frames = {}
    for s in SYMBOLS:
        try:
            df = yf.Ticker(s).history(period=period, interval=interval, prepost=False, auto_adjust=True)
            if len(df):
                df.index = df.index.tz_convert(ET)
                frames[s] = df[["Open", "High", "Low", "Close", "Volume"]]
        except Exception:
            pass
    return frames


def pattern(df):
    """Name the pattern of the last completed candle against the one before it."""
    if len(df) < 3:
        return None
    a, b = df.iloc[-2], df.iloc[-1]
    rng = b.High - b.Low
    if rng <= 0:
        return None
    body = abs(b.Close - b.Open)
    upper = b.High - max(b.Close, b.Open)
    lower = min(b.Close, b.Open) - b.Low
    names = []
    if b.Close > b.Open and a.Close < a.Open and b.Close >= a.Open and b.Open <= a.Close:
        names.append("bullish engulfing")
    if b.Close < b.Open and a.Close > a.Open and b.Open >= a.Close and b.Close <= a.Open:
        names.append("bearish engulfing")
    if body <= 0.1 * rng:
        names.append("doji")
    elif lower >= 2 * body and upper <= body:
        names.append("hammer")
    elif upper >= 2 * body and lower <= body:
        names.append("shooting star")
    if b.High <= a.High and b.Low >= a.Low:
        names.append("inside bar")
    return ", ".join(names) or "none"


def ema(x, n):
    return x.ewm(span=n, adjust=False).mean()


def summarize(sym, m5, h1, d1):
    o = {}
    if sym in d1 and len(d1[sym]) >= 2:
        d = d1[sym]
        o["daily"] = {"last_close": round(float(d.Close.iloc[-1]), 2), "date": str(d.index[-1].date()),
                      "pattern": pattern(d), "ema20_above": bool(d.Close.iloc[-1] > ema(d.Close, 20).iloc[-1]),
                      "range_pct_10d_avg": round(float(((d.High - d.Low) / d.Close).tail(10).mean() * 100), 2)}
    if sym in h1 and len(h1[sym]) >= 3:
        h = h1[sym]
        o["hourly"] = {"pattern": pattern(h), "ema20_above": bool(h.Close.iloc[-1] > ema(h.Close, 20).iloc[-1]),
                       "last_8": [[str(i.strftime("%m-%d %H:%M")), round(float(r.Open), 2), round(float(r.High), 2),
                                   round(float(r.Low), 2), round(float(r.Close), 2), int(r.Volume)] for i, r in h.tail(8).iterrows()]}
    if sym in m5 and len(m5[sym]):
        m = m5[sym]
        m = m[(m.index.time >= dt.time(9, 30)) & (m.index.time < dt.time(16, 0))]
        if len(m):
            day = m.index[-1].date()
            today = m[m.index.date == day]
            prev = m[m.index.date < day]
            prev_close = float(prev.Close.iloc[-1]) if len(prev) else None
            orng = today[today.index.time < dt.time(10, 0)]
            last = float(today.Close.iloc[-1])
            vwap = float((((today.High + today.Low + today.Close) / 3) * today.Volume).sum() / max(today.Volume.sum(), 1))
            info = {"session": str(day), "as_of": str(today.index[-1].strftime("%H:%M")) + " ET (bar start)",
                    "open": round(float(today.Open.iloc[0]), 2), "high": round(float(today.High.max()), 2),
                    "low": round(float(today.Low.min()), 2), "last": round(last, 2),
                    "gap_pct": round((float(today.Open.iloc[0]) / prev_close - 1) * 100, 2) if prev_close else None,
                    "vwap": round(vwap, 2), "above_vwap": last > vwap,
                    "pattern": pattern(today), "ema20_5m_above": bool(last > ema(today.Close, 20).iloc[-1])}
            if len(orng) >= 6:
                hi, lo = float(orng.High.max()), float(orng.Low.min())
                info["opening_range_30m"] = {"high": round(hi, 2), "low": round(lo, 2),
                                             "status": "broke above" if last > hi else "broke below" if last < lo else "inside"}
            info["last_12"] = [[str(i.strftime("%H:%M")), round(float(r.Open), 2), round(float(r.High), 2),
                                round(float(r.Low), 2), round(float(r.Close), 2), int(r.Volume)] for i, r in today.tail(12).iterrows()]
            o["intraday_5m"] = info
    return o


def main():
    now = dt.datetime.now(dt.timezone.utc)
    end = now - dt.timedelta(minutes=16)
    source, err = None, None
    if KEY and SECRET:
        for feed in ("sip", "iex"):
            try:
                e = end if feed == "sip" else now
                m5 = alpaca_bars("5Min", e - dt.timedelta(days=5), e, feed)
                h1 = alpaca_bars("1Hour", e - dt.timedelta(days=20), e, feed)
                d1 = alpaca_bars("1Day", e - dt.timedelta(days=60), e, feed)
                if m5 or d1:
                    source = f"alpaca-{feed}"
                    break
            except Exception as ex:  # noqa: BLE001
                err = f"{feed}: {ex}"
    else:
        err = "Alpaca keys not set (GitHub secrets APCA_API_KEY_ID and APCA_API_SECRET_KEY)"
    if not source:
        m5, h1, d1 = yf_bars("5m", "5d"), yf_bars("1h", "1mo"), yf_bars("1d", "3mo")
        source = "yfinance (fallback)"
    out = {"generated_at": now.isoformat(), "source": source, "alpaca_ok": source.startswith("alpaca"),
           "alpaca_error": err if not source.startswith("alpaca") else None,
           "notes": "Candles are [time, open, high, low, close, volume]. SIP is all US exchanges, delayed 16 min on the free plan. "
                    "Patterns read the last completed candle only and are weak signals on their own.",
           "symbols": {s: summarize(s, m5, h1, d1) for s in SYMBOLS}}
    p = ROOT / "data" / "candles" / "latest.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, indent=1, default=lambda x: bool(x) if isinstance(x, np.bool_) else str(x)))
    print(source, "symbols with data:", sum(1 for v in out["symbols"].values() if v), "error:", out["alpaca_error"])


if __name__ == "__main__":
    main()
