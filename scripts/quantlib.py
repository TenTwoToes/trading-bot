"""The quant layer's math, in one place. Pure Python + numpy so the check-in runs can import it anywhere.

The ten equations Robert added to the quant layer (Dec 26, 2026):
 1. Time value of money   FV = PV (1 + r)^n            -> required_rate()
 2. Log return             r_t = ln(P_t / P_t-1)        -> log_returns()
 3. Sharpe ratio           (Rp - Rf) / SD(Rp)           -> sharpe()
 4. CAPM                   E(R) = Rf + beta (Rm - Rf)   -> capm()
 5. Black-Scholes          N(d2) = chance S_T > K       -> prob_above()
 6. Binomial model         u = e^(vol sqrt(dt)), d = 1/u -> prob_target_before_stop()
 7. Geometric Brownian     dS/S = mu dt + vol dW        -> gbm_paths()
 8. Standard deviation     sqrt(E[(R - mean)^2])        -> stdev()
 9. Beta                   Cov(Ri, Rm) / Var(Rm)        -> beta()
10. Value at Risk          loss not exceeded at 95%     -> var_parametric(), var_historical()
"""
import csv
import math

import numpy as np

TRADING_DAYS = 252
Z95 = 1.6448536269514722


def load_closes(path):
    dates, closes = [], []
    with open(path) as f:
        for row in csv.DictReader(f):
            try:
                c = float(row["Close"])
            except (TypeError, ValueError):
                continue
            dates.append(row["Date"])
            closes.append(c)
    return dates, np.array(closes)


def norm_cdf(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


# 1. Time value of money
def required_rate(pv, fv, n):
    """Per-period growth r so that FV = PV (1 + r)^n."""
    return (fv / pv) ** (1.0 / n) - 1.0 if n > 0 and pv > 0 else float("nan")


def future_value(pv, r, n):
    return pv * (1.0 + r) ** n


# 2. Log returns
def log_returns(closes):
    closes = np.asarray(closes, dtype=float)
    return np.diff(np.log(closes))


# 8. Standard deviation
def stdev(x):
    x = np.asarray(x, dtype=float)
    return float(np.sqrt(np.mean((x - x.mean()) ** 2))) if len(x) > 1 else float("nan")


# 3. Sharpe ratio (annualized, from daily log returns)
def sharpe(daily, rf_annual):
    sd = stdev(daily)
    return (float(np.mean(daily)) * TRADING_DAYS - rf_annual) / (sd * math.sqrt(TRADING_DAYS)) if sd > 0 else float("nan")


# 9. Beta
def beta(asset_daily, market_daily):
    a, m = np.asarray(asset_daily), np.asarray(market_daily)
    n = min(len(a), len(m))
    a, m = a[-n:], m[-n:]
    var = np.var(m)
    return float(np.cov(a, m, bias=True)[0, 1] / var) if var > 0 else float("nan")


# 4. CAPM
def capm(rf, b, market_premium):
    return rf + b * market_premium


# 10. Value at Risk (as a positive loss fraction)
def var_parametric(sd_daily, days=1, mu_daily=0.0, z=Z95):
    return max(0.0, z * sd_daily * math.sqrt(days) - mu_daily * days)


def var_historical(daily, q=0.05):
    return float(-np.quantile(np.expm1(np.asarray(daily)), q))


# 5. Black-Scholes N(d2): chance the price ends above K after T years (lognormal, drift mu)
def prob_above(s, k, sigma_annual, t_years, mu_annual):
    if t_years <= 0 or sigma_annual <= 0:
        return 1.0 if s > k else 0.0
    d2 = (math.log(s / k) + (mu_annual - 0.5 * sigma_annual ** 2) * t_years) / (sigma_annual * math.sqrt(t_years))
    return norm_cdf(d2)


# 6. Binomial tree: chance the price touches the target before the stop, within the horizon
def prob_target_before_stop(s, stop, target, sigma_annual, days, mu_annual=0.0, steps_per_day=26):
    if days <= 0 or sigma_annual <= 0 or not (stop < s < target):
        return float("nan"), float("nan")
    n = int(days * steps_per_day)
    dt = 1.0 / (TRADING_DAYS * steps_per_day)
    u = math.exp(sigma_annual * math.sqrt(dt))
    d = 1.0 / u
    p = (math.exp(mu_annual * dt) - d) / (u - d)
    p = min(max(p, 0.0), 1.0)
    # node j = number of up moves minus down moves, price = s * u^j
    up_k = math.ceil(math.log(target / s) / math.log(u))
    dn_k = math.floor(math.log(stop / s) / math.log(u))
    width = up_k - dn_k + 1
    prob = np.zeros(width)
    prob[-dn_k] = 1.0  # index of j=0
    hit_target = hit_stop = 0.0
    for _ in range(n):
        new = np.zeros(width)
        new[1:] += prob[:-1] * p
        new[:-1] += prob[1:] * (1 - p)
        hit_target += new[-1]
        hit_stop += new[0]
        new[-1] = 0.0  # absorbed at target
        new[0] = 0.0   # absorbed at stop
        prob = new
    return float(hit_target), float(hit_stop)


# 7. Geometric Brownian motion, correlated, for a whole portfolio
def gbm_paths(values, mu_daily, cov_daily, days, n_paths=20000, seed=7):
    """values: $ in each holding now. Returns simulated portfolio value (holdings only) per day, shape (n_paths, days)."""
    values = np.asarray(values, dtype=float)
    if len(values) == 0 or days <= 0:
        return np.zeros((n_paths, max(days, 1)))
    rng = np.random.default_rng(seed)
    cov = np.asarray(cov_daily, dtype=float) + np.eye(len(values)) * 1e-12
    L = np.linalg.cholesky(cov)
    drift = np.asarray(mu_daily) - 0.5 * np.diag(cov)
    z = rng.standard_normal((n_paths, days, len(values)))
    shocks = z @ L.T + drift
    growth = np.exp(np.cumsum(shocks, axis=1))
    return (growth * values).sum(axis=2)
