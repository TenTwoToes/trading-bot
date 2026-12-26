"""Portfolio risk check for a check-in, run BEFORE placing orders and again on the planned portfolio.

Usage (from /tmp/tb):
  python3 scripts/portfolio_risk.py plan.json
where plan.json is {"cash": 155.23, "positions": {"SPY": {"value": 280.0, "stop": 714, "target": 758}, ...}}
(value = current $ value, or give "shares" and it is priced from data/quotes or the last close).

Prints JSON with:
  equity, remaining_closes
  tvm: per-close growth needed to reach $1,500 by Jan 6 (equation 1)
  var95_1d / var95_horizon: portfolio 95% Value at Risk in $ (equations 8, 9, 10, 60-day covariance)
  floor_gap and floor_guard_ok: whether the horizon VaR stays inside the distance to the $920 floor (hard rule)
  gbm: 20,000 correlated GBM paths to Jan 6: chance of ending at or above $1,500, chance any close is at or below $920,
       median and 5th to 95th percentile end values (equation 7, CAPM drift from equation 4)
  positions: for each holding with a stop and target, the binomial chances the target or the stop is touched first by Jan 6
             (equation 6) and the Black-Scholes N(d2) chance of ending above the target and below the stop (equation 5)
"""
import json
import math
import pathlib
import sys

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import quantlib as q  # noqa: E402
from quant_math import ET, remaining_closes  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[1]
FLOOR, GOAL = 920.0, 1500.0


def main(plan_path):
    import datetime as dt
    plan = json.loads(pathlib.Path(plan_path).read_text())
    quant = json.loads((ROOT / "data" / "quant" / "latest.json").read_text())
    quotes = {}
    qp = ROOT / "data" / "quotes" / "latest.json"
    if qp.exists():
        quotes = json.loads(qp.read_text()).get("quotes", {})
    h = remaining_closes(dt.datetime.now(ET))
    rf, mrp = quant["risk_free_annual"], quant["market_premium_annual"]

    tickers, values, rets, info = [], [], [], {}
    for t, pos in plan.get("positions", {}).items():
        _, c = q.load_closes(ROOT / "data" / "prices" / f"{t}.csv")
        last = float(pos.get("price") or quotes.get(t, {}).get("price") or c[-1])
        val = float(pos.get("value") or float(pos["shares"]) * last)
        r = q.log_returns(c)[-60:]
        tickers.append(t)
        values.append(val)
        rets.append(r)
        info[t] = {"last": last, "value": val, "stop": pos.get("stop"), "target": pos.get("target")}
    cash = float(plan.get("cash", 0))
    equity = cash + sum(values)
    out = {"equity": round(equity, 2), "cash": round(cash, 2), "remaining_closes": h,
           "tvm": {"needed_per_close_pct": round(100 * q.required_rate(equity, GOAL, h), 2) if h else None,
                   "needed_total_pct": round(100 * (GOAL / equity - 1), 2)}}
    if tickers:
        n = min(len(r) for r in rets)
        R = np.vstack([r[-n:] for r in rets])
        cov = np.atleast_2d(np.cov(R, bias=True))
        w = np.array(values)
        port_sd_daily = math.sqrt(float(w @ cov @ w)) / equity  # as a fraction of equity
        betas = np.array([quant["tickers"].get(t, {}).get("beta_1y", 1.0) for t in tickers])
        mu_daily = (rf + betas * mrp) / q.TRADING_DAYS
        port_mu = float((w * mu_daily).sum()) / equity
        hist = (np.expm1(R).T @ w)  # $ P/L on each of the last n days with today's holdings
        out["var95_1d"] = round(equity * q.var_parametric(port_sd_daily), 2)
        out["var95_1d_hist"] = round(float(-np.quantile(hist, 0.05)), 2)
        out["var95_horizon"] = round(equity * q.var_parametric(port_sd_daily, max(h, 1), port_mu), 2)
        out["floor_gap"] = round(equity - FLOOR, 2)
        out["floor_guard_ok"] = out["var95_horizon"] <= out["floor_gap"]
        out["port_vol_ann_pct"] = round(100 * port_sd_daily * math.sqrt(q.TRADING_DAYS), 2)
        out["beta_to_spy"] = round(float((w * betas).sum()) / equity, 2)
        if h:
            paths = q.gbm_paths(w, mu_daily, cov, h) + cash
            out["gbm"] = {"p_end_at_or_above_1500": round(float((paths[:, -1] >= GOAL).mean()), 4),
                          "p_any_close_at_or_below_920": round(float((paths.min(axis=1) <= FLOOR).mean()), 4),
                          "median_end": round(float(np.median(paths[:, -1])), 2),
                          "p5_end": round(float(np.quantile(paths[:, -1], 0.05)), 2),
                          "p95_end": round(float(np.quantile(paths[:, -1], 0.95)), 2)}
        pos_out = {}
        for i, t in enumerate(tickers):
            d = info[t]
            sig = math.sqrt(cov[i, i] * q.TRADING_DAYS)
            mu = float(mu_daily[i] * q.TRADING_DAYS)
            T = max(h, 1) / q.TRADING_DAYS
            row = {"value": round(d["value"], 2), "weight_pct": round(100 * d["value"] / equity, 1), "vol_ann_pct": round(100 * sig, 1)}
            if d["stop"] and d["target"]:
                s, k_lo, k_hi = d["last"], float(d["stop"]), float(d["target"])
                pt, ps = q.prob_target_before_stop(s, k_lo, k_hi, sig, max(h, 1), mu)
                row["p_target_first"] = round(pt, 3)
                row["p_stop_first"] = round(ps, 3)
                row["p_neither_by_jan6"] = round(1 - pt - ps, 3)
                row["p_end_above_target"] = round(q.prob_above(s, k_hi, sig, T, mu), 3)
                row["p_end_below_stop"] = round(1 - q.prob_above(s, k_lo, sig, T, mu), 3)
                row["reward_to_risk"] = round((k_hi - s) / (s - k_lo), 2) if s > k_lo else None
            pos_out[t] = row
        out["positions"] = pos_out
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
