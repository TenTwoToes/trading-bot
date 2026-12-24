"""Backtests of the published short-horizon effects collected in the second brain (brain/).

Each test uses data/prices/*.csv (daily adjusted OHLC from Yahoo Finance).
Writes results/research.json. Every rule is checked on two eras: up to 2009 and 2010 on,
because published effects often fade after they become well known.
"""
import json
import pathlib

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
SECTORS = ["XLK", "XLF", "XLV", "XLE", "XLI", "XLY", "XLP", "XLU", "XLB"]


def ohlc(t):
    return pd.read_csv(ROOT / "data" / "prices" / f"{t}.csv", index_col="Date", parse_dates=True)


def closes(ts):
    return pd.DataFrame({t: ohlc(t)["Close"] for t in ts}).sort_index()


def stats(x):
    x = pd.Series(x).dropna()
    if len(x) == 0:
        return None
    return {"n": int(len(x)), "avg_pct": round(100 * x.mean(), 3), "median_pct": round(100 * x.median(), 3),
            "win_rate_pct": round(100 * (x > 0).mean(), 1), "worst_pct": round(100 * x.min(), 2),
            "best_pct": round(100 * x.max(), 2)}


def eras(x):
    x = pd.Series(x).dropna()
    return {"all": stats(x), "to_2009": stats(x[x.index.year <= 2009]), "2010_on": stats(x[x.index.year >= 2010])}


def santa_windows(idx):
    """For each year Y: entry at the close 6 trading days before the year's last close
    (so we hold the last 5 sessions of December) and exit at the close of the 2nd session of Y+1."""
    out = []
    years = sorted(set(idx.year))
    for y in years[:-1]:
        dec = idx[(idx.year == y)]
        jan = idx[(idx.year == y + 1)]
        if len(dec) < 6 or len(jan) < 2 or dec[-1].month != 12:
            continue
        out.append((y, dec[-6], jan[1]))
    return out


def window_returns(px, windows):
    r = {}
    for y, a, b in windows:
        if a in px.index and b in px.index and not np.isnan(px[a]) and not np.isnan(px[b]):
            r[pd.Timestamp(f"{y}-12-31")] = px[b] / px[a] - 1
    return pd.Series(r)


def rolling_7day(px):
    return (px.shift(-7) / px - 1).dropna()


def main():
    out = {}
    px = closes(["SPY", "QQQ", "IWM", "TQQQ", "SSO"] + SECTORS + ["SHY"])
    spy = px["SPY"].dropna()
    w = santa_windows(spy.index)

    # 1) Santa Claus rally: last 5 sessions of Dec + first 2 of Jan
    santa = {}
    for t in ["SPY", "QQQ", "IWM"]:
        s = px[t].dropna()
        santa[t] = {"window": eras(window_returns(s, w)), "any_7_day_period": stats(rolling_7day(s))}
        santa[t]["last_10_years"] = {str(k.year): round(100 * v, 2) for k, v in window_returns(s, w).tail(10).items()}
    out["santa_claus_rally"] = santa

    # 2) Turn of the year: small caps (IWM) vs large caps (SPY) in the same window and in Jan's first 5 sessions
    iwm_minus_spy = window_returns(px["IWM"].dropna(), w) - window_returns(spy, w)
    jan5 = {}
    for y in sorted(set(spy.index.year))[1:]:
        dec = spy.index[spy.index.year == y - 1]
        jan = spy.index[spy.index.year == y]
        if len(dec) and len(jan) >= 5:
            a, b = dec[-1], jan[4]
            if not np.isnan(px["IWM"].get(a, np.nan)):
                jan5[pd.Timestamp(f"{y}-01-07")] = (px["IWM"][b] / px["IWM"][a]) - (spy[b] / spy[a])
    out["turn_of_year_small_vs_large"] = {"santa_window_IWM_minus_SPY": eras(iwm_minus_spy),
                                          "first_5_jan_sessions_IWM_minus_SPY": eras(pd.Series(jan5))}

    # 3) Pre-holiday: the session before Christmas and the last session of the year
    d = spy.pct_change().dropna()
    pre_xmas = {}
    nye = {}
    for y in sorted(set(d.index.year)):
        dd = d[d.index.year == y]
        before = dd[(dd.index.month == 12) & (dd.index.day < 25)]
        if len(before):
            pre_xmas[before.index[-1]] = before.iloc[-1]
        if dd.index[-1].month == 12:
            nye[dd.index[-1]] = dd.iloc[-1]
    out["pre_holiday"] = {"session_before_christmas_SPY": eras(pd.Series(pre_xmas)),
                          "last_session_of_year_SPY": eras(pd.Series(nye)),
                          "any_session_SPY": eras(d)}

    # 4) Turn of the month: last session of a month + first 3 of the next, vs all other sessions
    month = d.index.to_period("M")
    pos = d.groupby(month).cumcount()
    rev = d.groupby(month).cumcount(ascending=False)
    tom_mask = (pos <= 2) | (rev == 0)
    out["turn_of_month"] = {"tom_days_SPY": eras(d[tom_mask]), "other_days_SPY": eras(d[~tom_mask])}

    # 5) Overnight vs intraday (SPY, QQQ): close to next open vs open to close
    on = {}
    for t in ["SPY", "QQQ"]:
        o = ohlc(t)
        overnight = (o["Open"] / o["Close"].shift(1) - 1).dropna()
        intraday = (o["Close"] / o["Open"] - 1).dropna()
        on[t] = {"overnight": eras(overnight), "intraday": eras(intraday),
                 "cumulative_2010_on_overnight_pct": round(100 * ((1 + overnight[overnight.index.year >= 2010]).prod() - 1), 1),
                 "cumulative_2010_on_intraday_pct": round(100 * ((1 + intraday[intraday.index.year >= 2010]).prod() - 1), 1)}
    out["overnight_vs_intraday"] = on

    # 6) Short-term reversal across the 9 sector ETFs: buy the 3 worst of the last 5 sessions, hold 5 sessions,
    #    compare with the 3 best and with equal weight. Non-overlapping 5-session steps.
    sec = px[SECTORS].dropna()
    r5 = sec / sec.shift(5) - 1
    fwd = sec.shift(-5) / sec - 1
    rows = []
    for i in range(5, len(sec) - 5, 5):
        dt_ = sec.index[i]
        past = r5.iloc[i]
        nxt = fwd.iloc[i]
        losers = past.nsmallest(3).index
        winners = past.nlargest(3).index
        rows.append((dt_, nxt[losers].mean(), nxt[winners].mean(), nxt.mean()))
    rv = pd.DataFrame(rows, columns=["date", "losers", "winners", "equal"]).set_index("date")
    out["sector_short_term_reversal"] = {"losers_minus_equal": eras(rv["losers"] - rv["equal"]),
                                         "winners_minus_equal": eras(rv["winners"] - rv["equal"]),
                                         "losers_minus_winners": eras(rv["losers"] - rv["winners"])}

    # 7) Volatility targeting on a synthetic 3x Nasdaq (daily 3x QQQ, 0.95%/yr fee):
    #    fixed 30% position vs a position scaled so its expected daily swing stays steady.
    q = px["QQQ"].dropna().pct_change().dropna()
    lev = 3 * q - 0.0095 / 252
    vol20 = q.rolling(20).std().shift(1) * np.sqrt(252)
    target = 0.18  # QQQ's long-run volatility is roughly 20-25%; 18% keeps sizes modest
    scale = (target / vol20).clip(upper=1.0)
    fixed = 0.30 * lev
    managed = 0.30 * scale * lev
    def perf(x, start):
        x = x[x.index >= start].dropna()
        eq = (1 + x).cumprod()
        yrs = len(x) / 252
        return {"cagr_pct": round(100 * (eq.iloc[-1] ** (1 / yrs) - 1), 2),
                "vol_pct": round(100 * x.std() * np.sqrt(252), 2),
                "sharpe": round(x.mean() / x.std() * np.sqrt(252), 2),
                "max_drawdown_pct": round(100 * (eq / eq.cummax() - 1).min(), 2),
                "worst_8_session_pct": round(100 * ((1 + x).rolling(8).apply(np.prod, raw=True) - 1).min(), 2)}
    out["vol_target_3x_nasdaq_30pct_sleeve"] = {
        "fixed_2005_on": perf(fixed, "2005-01-01"), "managed_2005_on": perf(managed, "2005-01-01"),
        "fixed_2017_on": perf(fixed, "2017-01-01"), "managed_2017_on": perf(managed, "2017-01-01"),
        "current_qqq_vol20_pct": round(100 * float(q.tail(20).std() * np.sqrt(252)), 1),
        "current_scale": round(float(min(1.0, target / (q.tail(20).std() * np.sqrt(252)))), 2)}

    # 8) What the stretch goal needs: 8-session returns of QQQ and a max-risk mix since 2010
    q8 = (px["QQQ"].dropna().pct_change(8)).dropna()
    q8 = q8[q8.index.year >= 2010]
    out["goal_check_8_sessions"] = {"qqq_8_session": stats(q8),
                                    "share_of_8_session_runs_over_18_5pct": round(100 * float((q8 >= 0.185).mean()), 3),
                                    "share_of_8_session_runs_under_minus_3pct": round(100 * float((q8 <= -0.03).mean()), 1)}

    # 9) Santa window with leverage: a 30% 3x Nasdaq sleeve + 65% QQQ + 5% cash, held through the window
    port = 0.30 * lev + 0.65 * q
    pw = {}
    for y, a, b in w:
        seg = port[(port.index > a) & (port.index <= b)]
        if len(seg) >= 5:
            pw[pd.Timestamp(f"{y}-12-31")] = (1 + seg).prod() - 1
    out["santa_window_aggressive_mix"] = {"mix": "30% synthetic 3x QQQ, 65% QQQ, 5% cash", **eras(pd.Series(pw))}

    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "results" / "research.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
