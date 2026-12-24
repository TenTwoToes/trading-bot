"""Today's quant signals, using the same rules that were backtested in scripts/backtest.py.

Reads data/prices/*.csv (daily closes) and, when present, data/quotes/latest.json
(today's live price is used as a provisional close so intraday runs see current signals).
Writes data/signals/latest.json.
"""
import datetime as dt
import json
import pathlib

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
SECTORS = ["XLK", "XLF", "XLV", "XLE", "XLI", "XLY", "XLP", "XLU", "XLB"]
DIP_LIST = ["SPY", "QQQ", "IWM"] + SECTORS


def load():
    closes = {}
    for f in (ROOT / "data" / "prices").glob("*.csv"):
        closes[f.stem] = pd.read_csv(f, index_col="Date", parse_dates=True)["Close"]
    px = pd.DataFrame(closes).sort_index()
    live = False
    qf = ROOT / "data" / "quotes" / "latest.json"
    if qf.exists():
        q = json.loads(qf.read_text())["quotes"]
        stamps = [pd.Timestamp(v["time"]) for v in q.values() if "time" in v]
        if stamps:
            day = pd.Timestamp(max(stamps).date())
            if day > px.index[-1]:
                row = {t: v["price"] for t, v in q.items() if "price" in v}
                px.loc[day] = pd.Series(row)
                live = True
    return px.sort_index(), live


def rsi2(s):
    d = s.diff()
    g = d.clip(lower=0).ewm(alpha=0.5, adjust=False).mean()
    l = (-d.clip(upper=0)).ewm(alpha=0.5, adjust=False).mean()
    return 100 - 100 / (1 + g / l.replace(0, np.nan))


def dip_state(s):
    """Replays the RSI-2 rule over history to know if the dip trade is currently open."""
    s = s.dropna()
    r, sma5, sma200 = rsi2(s), s.rolling(5).mean(), s.rolling(200).mean()
    inpos, entered = False, None
    for d in s.index:
        if not inpos and r[d] < 10 and s[d] > sma200[d]:
            inpos, entered = True, d
        elif inpos and s[d] > sma5[d]:
            inpos, entered = False, None
    last = s.index[-1]
    return {"price": round(float(s.iloc[-1]), 2), "rsi2": round(float(r.iloc[-1]), 1),
            "sma5": round(float(sma5.iloc[-1]), 2), "sma200": round(float(sma200.iloc[-1]), 2),
            "above_sma200": bool(s.iloc[-1] > sma200.iloc[-1]),
            "dip_trade_open": inpos, "entered": str(entered.date()) if entered is not None else None,
            "note": ("BUY signal today (RSI-2 under 10 in an uptrend)" if inpos and entered == last
                     else "hold, exit when price closes above its 5-day average" if inpos else "no dip signal")}


NYSE_HOLIDAYS = {"2026-12-25", "2027-01-01", "2027-01-18", "2027-02-15", "2027-03-26", "2027-05-31",
                 "2027-06-18", "2027-07-05", "2027-09-06", "2027-11-25", "2027-12-24"}


def next_sessions(day, n):
    out, d = [], day
    while len(out) < n:
        d = d + pd.Timedelta(days=1)
        if d.weekday() < 5 and str(d.date()) not in NYSE_HOLIDAYS:
            out.append(d)
    return out


def playbook(px, last):
    """Second-brain rules that passed the research backtests (scripts/research_tests.py, brain/Playbook.md)."""
    q = px["QQQ"].dropna().pct_change().dropna()
    vol20 = float(q.tail(20).std() * np.sqrt(252))
    scale = min(1.0, 0.18 / vol20)
    today = pd.Timestamp(dt.datetime.now(dt.timezone(dt.timedelta(hours=-5))).date())
    day = today if today.weekday() < 5 and str(today.date()) not in NYSE_HOLIDAYS else last
    nxt = next_sessions(day, 6)
    month_sessions = [d for d in pd.bdate_range(day.replace(day=1), day) if str(d.date()) not in NYSE_HOLIDAYS]
    pos_in_month = len(month_sessions)  # 1 = first session of the month
    last_of_month = nxt[0].month != day.month
    holiday_tomorrow = (day + pd.Timedelta(days=1)).weekday() < 5 and str((day + pd.Timedelta(days=1)).date()) in NYSE_HOLIDAYS
    flags = {
        "session_date": str(day.date()),
        "pre_holiday_session": bool(holiday_tomorrow),
        "last_session_of_year": bool(last_of_month and day.month == 12),
        "turn_of_month_window": bool(last_of_month or pos_in_month <= 3),
        "santa_window": bool((day.month == 12 and len([d for d in nxt if d.month == 12]) <= 4)
                             or (day.month == 1 and pos_in_month <= 2)),
    }
    return {
        "vol_target": {"qqq_vol20_pct": round(vol20 * 100, 1), "target_pct": 18.0, "scale": round(scale, 2),
                       "max_leveraged_pct_of_equity": round(30 * scale, 1),
                       "rule": "Total in 2x/3x ETFs (TQQQ, SSO, QLD, UPRO and similar) stays at or under max_leveraged_pct_of_equity. "
                               "Backtest 2005 on: Sharpe 0.85 vs 0.72, worst 8 sessions -9.8% vs -20.3%."},
        "calendar": flags,
        "overnight_rule": "Most index gains since 2010 came overnight (SPY close to open +334% vs open to close +105%). "
                          "Prefer buying in the LATE run and holding through the close. Avoid same-day round trips.",
        "notes": "Full evidence in brain/Playbook.md and results/research.json.",
    }


def main():
    px, live = load()
    last = px.index[-1]
    out = {"generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
           "as_of": str(last.date()), "uses_live_quote_for_today": live,
           "rules": "Same rules as scripts/backtest.py. See results/backtest.json for how each did since 2005."}

    trend = {}
    for t in ["SPY", "QQQ", "IWM"]:
        s = px[t].dropna()
        sma = s.rolling(200).mean().iloc[-1]
        trend[t] = {"price": round(float(s.iloc[-1]), 2), "sma200": round(float(sma), 2),
                    "pct_above_sma200": round(float((s.iloc[-1] / sma - 1) * 100), 2), "uptrend": bool(s.iloc[-1] > sma)}
    out["trend_filter"] = {"by_index": trend, "signal": "hold SPY" if trend["SPY"]["uptrend"] else "hold SHY (short-term Treasuries)"}

    mom6 = (px[SECTORS].iloc[-1] / px[SECTORS].iloc[-127] - 1).sort_values(ascending=False)
    out["sector_momentum"] = {"ranking_6m_pct": {k: round(float(v) * 100, 2) for k, v in mom6.items()},
                              "top3": list(mom6.index[:3]),
                              "note": "Backtest rebalances at month end. Mid-month changes in the top 3 are a heads-up, not a trade."}

    mom12 = {t: float(px[t].dropna().iloc[-1] / px[t].dropna().iloc[-253] - 1) for t in ["SPY", "QQQ", "IWM", "SHY"]}
    best = max(["SPY", "QQQ", "IWM"], key=lambda t: mom12[t])
    out["dual_momentum"] = {"returns_12m_pct": {k: round(v * 100, 2) for k, v in mom12.items()},
                            "pick": best if mom12[best] > mom12["SHY"] else "IEF"}

    out["mean_reversion"] = {t: dip_state(px[t]) for t in DIP_LIST}

    w = {}
    def add(t, x):
        w[t] = round(w.get(t, 0) + x, 4)
    add("SPY" if trend["SPY"]["uptrend"] else "SHY", 1 / 3)
    for t in out["sector_momentum"]["top3"]:
        add(t, 1 / 9)
    if out["mean_reversion"]["SPY"]["dip_trade_open"]:
        add("SPY", 1 / 3)
    else:
        add("CASH", 1 / 3)
    out["cake_target_weights"] = dict(sorted(w.items(), key=lambda kv: -kv[1]))
    out["cake_note"] = ("The cake = 1/3 trend filter + 1/3 sector momentum (top 3, 1/9 each) + 1/3 SPY dip-buy sleeve "
                        "(cash when no dip). In the backtest it had the best risk-adjusted return and about half SPY's worst drop, "
                        "but a lower raw return than buy-and-hold SPY.")

    out["playbook"] = playbook(px, last)

    bt = ROOT / "results" / "backtest.json"
    if bt.exists():
        out["backtest_summary"] = [{"strategy": r["strategy"], "test_cagr_pct": r["test"]["cagr_pct"],
                                    "test_sharpe": r["test"]["sharpe"], "test_max_drawdown_pct": r["test"]["max_drawdown_pct"]}
                                   for r in json.loads(bt.read_text())["summary"]]
    p = ROOT / "data" / "signals" / "latest.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, indent=1))
    print(json.dumps({k: out[k] for k in ["as_of", "uses_live_quote_for_today", "cake_target_weights"]}, indent=1))
    print("trend:", out["trend_filter"]["signal"], "| top3:", out["sector_momentum"]["top3"], "| dual:", out["dual_momentum"]["pick"])
    print("dips:", {t: v["note"] for t, v in out["mean_reversion"].items() if v["dip_trade_open"]})


if __name__ == "__main__":
    main()
