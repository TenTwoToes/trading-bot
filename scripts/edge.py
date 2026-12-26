"""Trading edge for a finished paper challenge: Expected Value per trade (Robert's equation 11).

  Edge (EV) = (P_win x Average win) - (P_loss x Average loss)

Usage: python3 scripts/edge.py trades.json positions.json [closes.json]
  trades.json     list of fills: {id, at, side, ticker, shares, price, notional, sources}
  positions.json  list of open positions: {ticker, shares, last_price}  (marked at the final close)
  closes.json     optional {TICKER: final close}, overrides last_price

Each buy lot becomes one trade. Lots are matched to sells first in, first out. A lot still open at the end is
counted as if sold at the final close ("marked"), and reported separately too, so the edge can be read both ways.
Prints JSON: overall EV in $ and % per trade with win rate, average win and loss, profit factor, a bootstrap 90%
interval for EV, and the same split by layer (from each buy's sources) and by research-and-BERT agreement.
"""
import json
import random
import re
import sys

LAYERS = {
    "Quant signals": r"quant signal|strategy signal|backtest|trend filter|momentum|cake target|rsi-?2",
    "Quant math": r"quant math|portfolio_risk|sharpe|capm|value at risk|\bvar ?95|gbm|binomial|n\(d2\)|black-scholes",
    "Candles": r"candle|vwap|opening range|engulfing",
    "Research + sentiment": r"research \+ sentiment|bert|trader-news|news",
    "Second brain": r"mind beta",
}


def ev_stats(pnls, pcts):
    n = len(pnls)
    if n == 0:
        return {"n": 0}
    wins = [p for p in pnls if p > 0]
    losses = [-p for p in pnls if p <= 0]
    p_win = len(wins) / n
    avg_win = sum(wins) / len(wins) if wins else 0.0
    avg_loss = sum(losses) / len(losses) if losses else 0.0
    ev = p_win * avg_win - (1 - p_win) * avg_loss
    rng = random.Random(7)
    boots = sorted(sum(rng.choice(pnls) for _ in range(n)) / n + 0.0 for _ in range(4000))
    return {"n": n, "p_win": round(p_win, 3), "avg_win": round(avg_win, 2), "avg_loss": round(avg_loss, 2),
            "ev_per_trade": round(ev, 2), "ev_pct_per_trade": round(sum(pcts) / n, 3),
            "profit_factor": round(sum(wins) / sum(losses), 2) if losses and sum(losses) > 0 else None,
            "total_pl": round(sum(pnls), 2),
            "ev_90pct_interval": [round(boots[int(0.05 * len(boots))], 2), round(boots[int(0.95 * len(boots))], 2)],
            "edge_is_positive": ev > 0,
            "interval_excludes_zero": n >= 5 and (boots[int(0.05 * len(boots))] > 0 or boots[int(0.95 * len(boots))] < 0),
            "sample_note": "under 5 trades, the interval means little" if n < 5 else None}


def main(tp, pp, cp=None):
    trades = sorted(json.load(open(tp)), key=lambda t: t.get("id", t.get("at", "")))
    positions = json.load(open(pp))
    closes = json.load(open(cp)) if cp else {}
    lots, done = {}, []
    for t in trades:
        side, tk, sh, px = str(t["side"]).lower(), t["ticker"], float(t["shares"]), float(t["price"])
        src = " | ".join(t.get("sources") or []) if isinstance(t.get("sources"), list) else str(t.get("sources") or "")
        if side == "buy":
            lots.setdefault(tk, []).append({"ticker": tk, "shares": sh, "cost": px, "opened": t.get("at"), "src": src})
        else:
            left = sh
            while left > 1e-9 and lots.get(tk):
                lot = lots[tk][0]
                q = min(left, lot["shares"])
                done.append({**lot, "shares": q, "exit": px, "closed": t.get("at"), "status": "closed"})
                lot["shares"] -= q
                left -= q
                if lot["shares"] <= 1e-9:
                    lots[tk].pop(0)
    last = {p["ticker"]: float(closes.get(p["ticker"], p.get("last_price", 0))) for p in positions}
    for tk, ls in lots.items():
        for lot in ls:
            if lot["shares"] > 1e-9:
                done.append({**lot, "exit": last.get(tk, lot["cost"]), "closed": "final close (marked)", "status": "marked"})
    for d in done:
        d["pl"] = (d["exit"] - d["cost"]) * d["shares"]
        d["pct"] = (d["exit"] / d["cost"] - 1) * 100

    def group(rows):
        return ev_stats([r["pl"] for r in rows], [r["pct"] for r in rows])

    out = {"formula": "Edge (EV) = (P_win x Average win) - (P_loss x Average loss), per buy lot, FIFO",
           "all_marked": group(done), "closed_only": group([d for d in done if d["status"] == "closed"]),
           "by_layer": {L: group([d for d in done if re.search(rx, d["src"], re.I)]) for L, rx in LAYERS.items()},
           "research_vs_bert": {
               "agreed": group([d for d in done if re.search(r"my read agrees", d["src"], re.I)]),
               "disagreed": group([d for d in done if re.search(r"my read disagrees", d["src"], re.I)])},
           "lots": [{k: (round(v, 4) if isinstance(v, float) else v) for k, v in d.items() if k != "src"} for d in done],
           "caveat": "A handful of trades over 8 sessions is far too small a sample to prove an edge. Read the 90% interval: if it spans zero, the result is consistent with luck either way."}
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:4])
