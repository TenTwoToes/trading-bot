"""Score recent headlines for each ticker with Robert's BERT model (nlp-bert-model).

Headlines come from Yahoo Finance news via yfinance. The model folder is passed as
the first argument (the GitHub Action checks out the private nlp-bert-model repo).
Writes data/sentiment/latest.json. Labels: negative / neutral / positive, and
score = P(positive) - P(negative) per headline, averaged per ticker (-1 to +1).
"""
import datetime as dt
import json
import pathlib
import sys

import yfinance as yf

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import bert_sentiment as bs  # noqa: E402

MAX_AGE_H = 72
PER_TICKER = 12


def tickers():
    for line in (ROOT / "config" / "universe.txt").read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            yield line.upper()


def headlines(t):
    out = []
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
        out.append({"title": title.strip(), "published": when, "source": prov.get("displayName") if isinstance(prov, dict) else item.get("publisher"), "url": url})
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
    for t in tickers():
        try:
            hs = headlines(t)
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
            "headlines": hs,
        }
    p = ROOT / "data" / "sentiment" / "latest.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, indent=1))
    print("model loaded:", out["model_loaded"], "| tickers with headlines:", sum(1 for v in out["tickers"].values() if v.get("n")))


if __name__ == "__main__":
    main()
