"""Per-ticker quant math for the check-ins: writes data/quant/latest.json.

Uses data/prices/*.csv (daily closes) and data/quotes/latest.json (latest price). See scripts/quantlib.py for the formulas.
"""
import datetime as dt
import json
import math
import pathlib
import sys

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import quantlib as q  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[1]
SESSIONS = ["2026-12-24", "2026-12-28", "2026-12-29", "2026-12-30", "2026-12-31", "2027-01-04", "2027-01-05", "2027-01-06"]
ET = dt.timezone(dt.timedelta(hours=-5))


def remaining_closes(now_et):
    today = now_et.date().isoformat()
    after_close = now_et.hour >= 16
    return sum(1 for s in SESSIONS if s > today or (s == today and not after_close))


def main():
    now = dt.datetime.now(ET)
    h = remaining_closes(now)
    quotes = {}
    qp = ROOT / "data" / "quotes" / "latest.json"
    if qp.exists():
        quotes = json.loads(qp.read_text()).get("quotes", {})

    _, spy = q.load_closes(ROOT / "data" / "prices" / "SPY.csv")
    dates_shy, shy = q.load_closes(ROOT / "data" / "prices" / "SHY.csv")
    rf, rf_source = None, None
    try:  # 13-week T-bill yield, the textbook risk-free rate
        import yfinance as yf
        irx = yf.Ticker("^IRX").history(period="10d")["Close"].dropna()
        if len(irx):
            rf, rf_source = float(irx.iloc[-1]) / 100.0, "13-week T-bill yield (^IRX)"
    except Exception:  # noqa: BLE001
        pass
    if rf is None:  # fallback: trailing 12-month total return of 1-3 year Treasuries
        rf, rf_source = float(shy[-1] / shy[-253] - 1), "SHY trailing 12-month return (fallback)"
    spy_r = q.log_returns(spy)
    # Market risk premium: SPY's long-run yearly return minus SHY's, 2005 on (log, annualized)
    i05 = next(i for i, d in enumerate(dates_shy) if d >= "2005-01-01")
    yrs = (len(shy) - i05) / q.TRADING_DAYS
    shy_lr = math.log(shy[-1] / shy[i05]) / yrs
    spy_lr = math.log(spy[-1] / spy[-(len(shy) - i05)]) / yrs
    mrp = spy_lr - shy_lr

    out = {"generated_at": dt.datetime.now(dt.timezone.utc).isoformat(), "remaining_closes": h,
           "risk_free_annual": round(rf, 4), "risk_free_source": rf_source, "market_premium_annual": round(mrp, 4),
           "how_to_read": {
               "logret_1d / logret_5d": "log return over the last 1 and 5 closes (equation 2)",
               "sd_ann_20 / sd_ann_252": "annualized standard deviation of daily log returns, 20 and 252 days (equation 8)",
               "sharpe_1y": "(1-year return - risk free) / 1-year volatility (equation 3)",
               "beta_1y": "Cov(ticker, SPY) / Var(SPY) on 252 daily returns (equation 9)",
               "capm_er_ann / capm_er_horizon": "CAPM expected return per year and over the remaining challenge closes (equation 4)",
               "var95_1d_hist / var95_1d / var95_horizon": "95% Value at Risk as a fraction of the position: historical 1-day, parametric 1-day, parametric to Jan 6 (equation 10)",
               "p_up_horizon": "Black-Scholes N(d2): chance the price is higher at the Jan 6 close, lognormal with CAPM drift (equations 5 and 7)",
               "range_1sd_horizon": "price band of plus or minus one standard deviation by Jan 6 (equation 7)",
           },
           "tickers": {}}
    for p in sorted((ROOT / "data" / "prices").glob("*.csv")):
        t = p.stem
        try:
            _, c = q.load_closes(p)
            if len(c) < 260:
                continue
            r = q.log_returns(c)
            last = float(quotes.get(t, {}).get("price") or c[-1])
            sd20 = q.stdev(r[-20:])
            sd252 = q.stdev(r[-252:])
            b = q.beta(r[-252:], spy_r[-252:])
            er = q.capm(rf, b, mrp)
            sig = sd20 * math.sqrt(q.TRADING_DAYS)
            T = h / q.TRADING_DAYS
            out["tickers"][t] = {
                "last": round(last, 4),
                "logret_1d": round(float(r[-1]), 5), "logret_5d": round(float(np.log(c[-1] / c[-6])), 5),
                "sd_daily_20": round(sd20, 5), "sd_ann_20": round(sig, 4), "sd_ann_252": round(sd252 * math.sqrt(q.TRADING_DAYS), 4),
                "sharpe_1y": round(q.sharpe(r[-252:], rf), 2),
                "beta_1y": round(b, 2),
                "capm_er_ann": round(er, 4), "capm_er_horizon": round(er * T, 5),
                "var95_1d_hist": round(q.var_historical(r[-252:]), 4),
                "var95_1d": round(q.var_parametric(sd20), 4),
                "var95_horizon": round(q.var_parametric(sd20, max(h, 1), er / q.TRADING_DAYS), 4),
                "p_up_horizon": round(q.prob_above(last, last, sig, T, er), 3) if h else None,
                "range_1sd_horizon": [round(last * math.exp(-sig * math.sqrt(T)), 2), round(last * math.exp(sig * math.sqrt(T)), 2)] if h else None,
            }
        except Exception as ex:  # noqa: BLE001
            out["tickers"][t] = {"error": str(ex)}
    path = ROOT / "data" / "quant" / "latest.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, indent=1))
    print("tickers:", len(out["tickers"]), "rf", out["risk_free_annual"], "mrp", out["market_premium_annual"], "h", h)


if __name__ == "__main__":
    main()
