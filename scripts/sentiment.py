"""Score recent headlines for each ticker with Robert's BERT model (nlp-bert-model).

Headlines come from Alpaca's news API (Benzinga feed, near real time, needs the APCA_API_KEY_ID and
APCA_API_SECRET_KEY secrets) plus Yahoo Finance news via yfinance. Analyst upgrades and downgrades
for single stocks come from yfinance. The model folder is passed as the first argument.
Writes data/sentiment/latest.json. Labels: negative / neutral / positive, and
score = P(positive) - P(negative) per headline, averaged per ticker (-1 to +1).
"""
import datetime as dt
import json
import os
import pathlib
import sys
import urllib.parse
import urllib.request

import yfinance as yf

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import bert_sentiment as bs  # noqa: E402

MAX_AGE_H = 72
PER_TICKER = 15
ETFS = {"SPY", "QQQ", "IWM", "DIA", "XLK", "XLF", "XLV", "XLE", "XLI", "XLY", "XLP", "XLU", "XLB", "XLC", "XLRE",
        "TLT", "IEF", "SHY", "GLD", "SH", "PSQ", "TQQQ", "SQQQ", "SSO", "SDS"}


def alpaca_news(symbols):
    """Recent articles per symbol from Alpaca's news API. Returns {symbol: [headline dicts]} or {} without keys."""
    key, secret = os.environ.get("APCA_API_KEY_ID"), os.environ.get("APCA_API_SECRET_KEY")
    if not (key and secret):
        return {}, "no Alpaca keys"
    start = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=MAX_AGE_H)).strftime("%Y-%m-%dT%H:%M:%SZ")
    per, token, pages, err = {}, None, 0, None
    while pages < 8:
        q = {"symbols": ",".join(symbols), "start": start, "limit": 50, "sort": "desc", "include_content": "false"}
        if token:
            q["page_token"] = token
        req = urllib.request.Request("https://data.alpaca.markets/v1beta1/news?" + urllib.parse.urlencode(q),
                                     headers={"APCA-API-KEY-ID": key, "APCA-API-SECRET-KEY": secret})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                d = json.load(r)
        except Exception as e:  # noqa: BLE001
            err = str(e)[:120]
            break
        for a in d.get("news", []):
            h = {"title": (a.get("headline") or "").strip(), "published": a.get("created_at"),
                 "source": a.get("source") or "alpaca", "url": a.get("url"), "feed": "alpaca"}
            if not h["title"]:
                continue
            for s_ in a.get("symbols", []):
                if s_ in symbols:
                    per.setdefault(s_, []).append(h)
        token, pages = d.get("next_page_token"), pages + 1
        if not token:
            break
    return per, err


def analyst_moves(t, days=10):
    """Upgrades, downgrades, initiations and price-target changes in the last `days` days (single stocks)."""
    try:
        df = yf.Ticker(t).upgrades_downgrades
    except Exception:  # noqa: BLE001
        return []
    if df is None or len(df) == 0:
        return []
    cutoff = dt.datetime.now() - dt.timedelta(days=days)
    out = []
    for when, r in df.iterrows():
        w = when.to_pydatetime().replace(tzinfo=None) if hasattr(when, "to_pydatetime") else when
        if w < cutoff:
            continue
        out.append({"date": str(w.date()), "firm": r.get("Firm"), "action": r.get("Action"), "from": r.get("FromGrade"),
                    "to": r.get("ToGrade"), "price_target": None if str(r.get("currentPriceTarget", "")) in ("", "nan") else r.get("currentPriceTarget"),
                    "target_action": r.get("priceTargetAction")})
    return out[:8]


def tickers():
    for line in (ROOT / "config" / "universe.txt").read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            yield line.upper()


def headlines(t, extra=()):
    out = list(extra)
    now = dt.datetime.now(dt.timezone.utc)
    for item in (yf.Ticker(t).news or []):
        c = item.get("content", item)
        title = c.get("title")
        when = c.get("pubDate") or c.get("displayTime")
        if when is None and item.get("providerPublishTime"):
            when = dt.datetime.fromtimestamp(item["providerPublishTime"], dt.timezone.utc).isoformat()
        try:
            age = (now - dt.datetime.fromisoformat(str(when).replace("Z", "+00:00"))).total_seconds() / 3600
        except Exception:
            age = None
        if not title or (age is not None and age > MAX_AGE_H):
            continue
        prov = c.get("provider", {})
        url = (c.get("canonicalUrl") or {}).get("url") or item.get("link")
        out.append({"title": title.strip(), "published": when, "source": prov.get("displayName") if isinstance(prov, dict) else item.get("publisher"), "url": url, "feed": "yahoo"})
    seen, uniq = set(), []
    for h in out:
        if h["title"] not in seen:
            seen.add(h["title"])
            uniq.append(h)
    return uniq[:PER_TICKER]


def main():
    model_dir = sys.argv[1] if len(sys.argv) > 1 else None
    out = {"generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
           "model": "NLP_BERT_Model (Robert's fine-tuned BERT, labels negative/neutral/positive)",
           "model_loaded": False, "max_headline_age_hours": MAX_AGE_H, "tickers": {}}
    model = None
    if model_dir and pathlib.Path(model_dir, "config.json").exists():
        model = bs.load(model_dir)
        out["model_loaded"] = True
    syms = list(tickers())
    alp, alp_err = alpaca_news(syms)
    out["feeds"] = {"alpaca_news": {"ok": alp_err is None and bool(alp), "articles": sum(len(v) for v in alp.values()), "error": alp_err},
                    "yahoo_news": {"ok": True}}
    for t in syms:
        try:
            hs = headlines(t, alp.get(t, []))
        except Exception as e:
            out["tickers"][t] = {"error": str(e)[:120]}
            continue
        if model and hs:
            cfg, w, tok = model
            for h in hs:
                p = bs.forward(cfg, w, tok.encode(h["title"]).ids)
                i = int(p.argmax())
                h["label"], h["score"] = bs.LABELS[i], round(float(p[2] - p[0]), 3)
        scored = [h for h in hs if "score" in h]
        out["tickers"][t] = {
            "n": len(hs),
            "avg_score": round(sum(h["score"] for h in scored) / len(scored), 3) if scored else None,
            "positive": sum(h.get("label") == "positive" for h in hs),
            "neutral": sum(h.get("label") == "neutral" for h in hs),
            "negative": sum(h.get("label") == "negative" for h in hs),
            "from_alpaca": sum(h.get("feed") == "alpaca" for h in hs),
            "headlines": hs,
        }
        if t not in ETFS:
            out["tickers"][t]["analyst"] = analyst_moves(t)
    p = ROOT / "data" / "sentiment" / "latest.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, indent=1))
    print("model loaded:", out["model_loaded"], "| tickers with headlines:", sum(1 for v in out["tickers"].values() if v.get("n")))


if __name__ == "__main__":
    main()
