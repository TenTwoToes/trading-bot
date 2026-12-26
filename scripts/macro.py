"""Market fear and macro gauges plus the US economic calendar. Writes data/macro/latest.json.

Gauges (Yahoo via yfinance): VIX and its 9-day and 3-month versions (fear and its term structure), the 10-year
and 13-week Treasury yields, the dollar index, crude oil, gold, bitcoin and high-yield bonds (HYG, credit stress).
Calendar: this week's and next week's US events from the public Forex Factory feed (high and medium impact).
"""
import datetime as dt
import json
import pathlib
import urllib.request

import yfinance as yf

ROOT = pathlib.Path(__file__).resolve().parents[1]
GAUGES = {"VIX": "^VIX", "VIX9D": "^VIX9D", "VIX3M": "^VIX3M", "TNX_10y_yield": "^TNX", "IRX_13w_yield": "^IRX",
          "DXY_dollar": "DX-Y.NYB", "CL_crude": "CL=F", "GC_gold": "GC=F", "BTC": "BTC-USD", "HYG_high_yield": "HYG"}
CAL_URLS = ["https://nfs.faireconomy.media/ff_calendar_thisweek.json", "https://nfs.faireconomy.media/ff_calendar_nextweek.json"]


def gauge(sym):
    h = yf.Ticker(sym).history(period="1y", interval="1d")["Close"].dropna()
    if len(h) < 6:
        return None
    last = float(h.iloc[-1])
    return {"last": round(last, 3), "date": str(h.index[-1].date()),
            "chg_1d": round(last - float(h.iloc[-2]), 3), "chg_1d_pct": round((last / float(h.iloc[-2]) - 1) * 100, 2),
            "chg_5d_pct": round((last / float(h.iloc[-6]) - 1) * 100, 2),
            "pctile_1y": round(float((h <= last).mean()) * 100, 1)}


def calendar():
    events, errors = [], []
    now = dt.datetime.now(dt.timezone.utc)
    for url in CAL_URLS:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (trading-bot research)"})
            with urllib.request.urlopen(req, timeout=20) as r:
                rows = json.load(r)
        except Exception as e:  # noqa: BLE001
            errors.append(f"{url.rsplit('/', 1)[-1]}: {str(e)[:80]}")
            continue
        for e in rows:
            if e.get("country") != "USD" or e.get("impact") not in ("High", "Medium"):
                continue
            try:
                when = dt.datetime.fromisoformat(e["date"])
            except Exception:  # noqa: BLE001
                continue
            if when < now - dt.timedelta(days=1):
                continue
            et = when.astimezone(dt.timezone(dt.timedelta(hours=-5)))
            events.append({"when_et": et.strftime("%a %b %d %I:%M %p ET"), "date": str(et.date()), "event": e.get("title"),
                           "impact": e.get("impact"), "forecast": e.get("forecast") or None, "previous": e.get("previous") or None,
                           "actual": e.get("actual") or None})
    events.sort(key=lambda x: x["when_et"] and x["date"])
    return events, errors


def regime(g):
    vix = (g.get("VIX") or {}).get("last")
    v3m = (g.get("VIX3M") or {}).get("last")
    if vix is None:
        return "unknown", "no VIX"
    ratio = vix / v3m if v3m else None
    tnx5 = (g.get("TNX_10y_yield") or {}).get("chg_5d_pct", 0)
    hyg5 = (g.get("HYG_high_yield") or {}).get("chg_5d_pct", 0)
    why = [f"VIX {vix:.1f}"] + ([f"VIX/VIX3M {ratio:.2f}"] if ratio else [])
    if vix >= 25 or (ratio and ratio > 1.0) or hyg5 <= -1.5:
        return "risk-off", ", ".join(why + (["credit selling off"] if hyg5 <= -1.5 else []))
    if vix <= 16 and (ratio is None or ratio < 0.92) and tnx5 < 4:
        return "risk-on", ", ".join(why + ["calm and in contango"])
    return "neutral", ", ".join(why)


def main():
    g = {}
    for name, sym in GAUGES.items():
        try:
            g[name] = gauge(sym)
        except Exception as e:  # noqa: BLE001
            g[name] = {"error": str(e)[:80]}
    vix, v3m = (g.get("VIX") or {}).get("last"), (g.get("VIX3M") or {}).get("last")
    events, errs = calendar()
    reg, why = regime(g)
    out = {"generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
           "regime": reg, "regime_why": why,
           "vix_term_ratio": round(vix / v3m, 3) if vix and v3m else None,
           "how_to_read": {"regime": "risk-on: VIX 16 or less and calm term structure. risk-off: VIX 25 or more, VIX above VIX3M (stress now), or high-yield bonds down 1.5% in 5 days. Otherwise neutral.",
                           "TNX_10y_yield": "10-year yield in percent. A fast rise hurts growth stocks and QQQ.",
                           "pctile_1y": "where today's level sits in the last year, 0 = lowest, 100 = highest"},
           "gauges": g, "calendar_us": events, "calendar_errors": errs}
    p = ROOT / "data" / "macro" / "latest.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, indent=1))
    print("regime:", reg, "|", why, "| calendar events:", len(events), "| errors:", errs)


if __name__ == "__main__":
    main()
