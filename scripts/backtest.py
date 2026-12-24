"""Backtest simple rule-based strategies against buy-and-hold SPY.

Assumptions (kept deliberately conservative and simple):
- Signals use only data up to each day's close and are traded at that close
  (weights are shifted one day before earning returns, so no look-ahead).
- Prices are split- and dividend-adjusted, so returns include dividends.
- Trading cost: 0.05% of the value traded, every time a weight changes.
- Uninvested money earns nothing (cash), except where a strategy holds SHY/IEF.
- In-sample (training) period: 2005-2016. Out-of-sample (test): 2017 to today.
  Strategy rules and parameters were picked from well-known published ideas,
  not tuned on this data, and the test period is reported separately.

Usage: python scripts/backtest.py  -> writes results/backtest.json and prints a table
"""
import json
import pathlib

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
PRICES = ROOT / "data" / "prices"
OUT = ROOT / "results"
COST = 0.0005
START, SPLIT = "2005-01-01", "2017-01-01"
SECTORS = ["XLK", "XLF", "XLV", "XLE", "XLI", "XLY", "XLP", "XLU", "XLB"]


def load():
    closes = {}
    for f in PRICES.glob("*.csv"):
        df = pd.read_csv(f, index_col="Date", parse_dates=True)
        closes[f.stem] = df["Close"]
    return pd.DataFrame(closes).sort_index()


def month_ends(idx):
    s = pd.Series(idx, index=idx)
    return set(s.groupby([idx.year, idx.month]).max())


def run(weights, rets):
    """Daily strategy returns after costs from a target-weight frame."""
    w = weights.reindex(rets.index).ffill().fillna(0.0)
    held = w.shift(1).fillna(0.0)
    gross = (held * rets.reindex(columns=w.columns).fillna(0.0)).sum(axis=1)
    turnover = w.diff().abs().sum(axis=1).fillna(w.abs().sum(axis=1))
    return gross - turnover.shift(1).fillna(0.0) * COST, held


def monthly_rebalanced(px, pick):
    """pick(date) -> dict of weights, evaluated at each month end."""
    me = month_ends(px.index)
    rows = {}
    for d in px.index:
        if d in me:
            rows[d] = pick(d)
    # A ticker not picked this month must be 0, not carried over from an earlier month
    return pd.DataFrame(rows).T.fillna(0.0).reindex(px.index).ffill().fillna(0.0)


def strategies(px):
    rets = px.pct_change()
    s = {}

    # 1. Benchmark: buy and hold SPY
    s["Buy & hold SPY"] = pd.DataFrame({"SPY": 1.0}, index=px.index)

    # 2. Trend filter: SPY above its 200-day average, else short-term Treasuries (SHY)
    sma200 = px["SPY"].rolling(200).mean()
    up = (px["SPY"] > sma200).astype(float)
    s["Trend filter (SPY 200-day)"] = pd.DataFrame({"SPY": up, "SHY": 1 - up}, index=px.index).where(sma200.notna(), 0.0)

    # 3. Sector momentum: each month hold the 3 sectors with the best 6-month return
    mom6 = px[SECTORS].pct_change(126)

    def pick_sectors(d):
        r = mom6.loc[d].dropna()
        if len(r) < 3:
            return {}
        return {t: 1 / 3 for t in r.nlargest(3).index}
    s["Sector momentum (top 3 of 9)"] = monthly_rebalanced(px, pick_sectors)

    # 4. Dual momentum: best of SPY/QQQ/IWM by 12-month return if it beats SHY, else IEF
    mom12 = px[["SPY", "QQQ", "IWM", "SHY"]].pct_change(252)

    def pick_dual(d):
        r = mom12.loc[d]
        if r.isna().any():
            return {}
        best = r[["SPY", "QQQ", "IWM"]].idxmax()
        return {best: 1.0} if r[best] > r["SHY"] else {"IEF": 1.0}
    s["Dual momentum (SPY/QQQ/IWM vs bonds)"] = monthly_rebalanced(px, pick_dual)

    # 5. Mean reversion (short-term swing): buy SPY after a sharp 2-day dip in an uptrend
    delta = px["SPY"].diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / 2, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / 2, adjust=False).mean()
    rsi2 = 100 - 100 / (1 + gain / loss.replace(0, np.nan))
    sma5 = px["SPY"].rolling(5).mean()
    pos, inpos = [], False
    for d in px.index:
        if not inpos and rsi2.get(d, 50) < 10 and px["SPY"][d] > sma200.get(d, np.inf):
            inpos = True
        elif inpos and px["SPY"][d] > sma5[d]:
            inpos = False
        pos.append(1.0 if inpos else 0.0)
    s["Mean reversion (RSI-2 dip buy)"] = pd.DataFrame({"SPY": pos}, index=px.index)

    # 6. The cake: equal mix of the trend, sector momentum and mean reversion sleeves
    return s, rets


def metrics(r):
    r = r.dropna()
    if len(r) < 20:
        return {}
    eq = (1 + r).cumprod()
    years = len(r) / 252
    cagr = eq.iloc[-1] ** (1 / years) - 1
    vol = r.std() * np.sqrt(252)
    dd = (eq / eq.cummax() - 1).min()
    return {
        "cagr_pct": round(cagr * 100, 2),
        "vol_pct": round(vol * 100, 2),
        "sharpe": round(r.mean() / r.std() * np.sqrt(252), 2) if r.std() > 0 else None,
        "max_drawdown_pct": round(dd * 100, 2),
        "total_return_pct": round((eq.iloc[-1] - 1) * 100, 1),
    }


def main():
    px = load().loc["2003-01-01":]
    strat_w, rets = strategies(px)
    daily = {}
    exposure = {}
    trades = {}
    for name, w in strat_w.items():
        total = w.reindex(px.index).ffill().fillna(0.0).sum(axis=1)
        assert total.max() <= 1.0 + 1e-9, f"{name} is more than 100% invested"
        r, held = run(w, rets)
        daily[name] = r
        exposure[name] = round(float((held.sum(axis=1) > 0).loc[START:].mean() * 100), 1)
        trades[name] = int((w.diff().abs().sum(axis=1) > 1e-9).loc[START:].sum())
    sleeves = ["Trend filter (SPY 200-day)", "Sector momentum (top 3 of 9)", "Mean reversion (RSI-2 dip buy)"]
    daily["The cake (equal mix of 3)"] = pd.concat([daily[k] for k in sleeves], axis=1).mean(axis=1)
    exposure["The cake (equal mix of 3)"] = None
    trades["The cake (equal mix of 3)"] = sum(trades[k] for k in sleeves)

    rows = []
    for name, r in daily.items():
        r = r.loc[START:]
        rows.append({
            "strategy": name,
            "full": metrics(r),
            "train": metrics(r.loc[:SPLIT].iloc[:-1]),
            "test": metrics(r.loc[SPLIT:]),
            "pct_time_invested": exposure[name],
            "rebalance_days": trades[name],
        })

    eq = pd.DataFrame({k: (1 + v.loc[START:]).cumprod() * 10000 for k, v in daily.items()})
    weekly = eq.resample("W-FRI").last().dropna(how="all").round(2)
    OUT.mkdir(exist_ok=True)
    payload = {
        "assumptions": {"start": START, "test_start": SPLIT, "cost_per_trade_pct": COST * 100,
                        "data_through": str(px.index[-1].date()), "starting_value": 10000},
        "summary": rows,
        "equity_weekly": [{"date": str(d.date()), **{k: (None if pd.isna(v) else float(v)) for k, v in row.items()}}
                          for d, row in weekly.iterrows()],
    }
    (OUT / "backtest.json").write_text(json.dumps(payload, indent=1))

    print(f"Data {START} to {px.index[-1].date()}, cost {COST*100:.2f}% per trade. Test period starts {SPLIT}.")
    print(f"{'strategy':40s} {'CAGR full':>9s} {'CAGR test':>9s} {'Sharpe test':>11s} {'MaxDD full':>10s} {'MaxDD test':>10s}")
    for row in rows:
        f, t = row["full"], row["test"]
        print(f"{row['strategy']:40s} {f['cagr_pct']:9.2f} {t['cagr_pct']:9.2f} {t['sharpe']:11.2f} {f['max_drawdown_pct']:10.2f} {t['max_drawdown_pct']:10.2f}")


if __name__ == "__main__":
    main()
