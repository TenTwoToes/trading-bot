#!/usr/bin/env python3
"""Robert's NLP_BERT_Model (BertForSequenceClassification, 3 labels) run in pure NumPy.

Labels follow the NLP + Finance project: 0 = negative, 1 = neutral, 2 = positive.
No PyTorch needed: needs numpy, safetensors and tokenizers.

Usage:
  python3 bert_sentiment.py MODEL_DIR "headline one" "headline two" ...
  python3 bert_sentiment.py MODEL_DIR --file headlines.txt [--json]
Prints one line per text: label, confidence, score (P(pos) - P(neg)), text.
"""
import json, math, os, sys
import numpy as np
from safetensors.numpy import load_file
try:
    from tokenizers import BertWordPieceTokenizer
except ImportError:  # newer tokenizers releases moved it
    from tokenizers.implementations import BertWordPieceTokenizer

LABELS = ["negative", "neutral", "positive"]


def load(model_dir):
    cfg = json.load(open(os.path.join(model_dir, "config.json")))
    w = {}
    for f in sorted(os.listdir(model_dir)):
        if f.endswith(".safetensors"):
            w.update(load_file(os.path.join(model_dir, f)))
    w = {k.replace("bert.", "", 1) if k.startswith("bert.") else k: v.astype(np.float32) for k, v in w.items()}
    tok = BertWordPieceTokenizer(os.path.join(model_dir, "vocab.txt"), lowercase=True)
    tok.enable_truncation(max_length=128)
    return cfg, w, tok


def layer_norm(x, g, b, eps):
    m = x.mean(-1, keepdims=True)
    v = ((x - m) ** 2).mean(-1, keepdims=True)
    return (x - m) / np.sqrt(v + eps) * g + b


def gelu(x):
    return 0.5 * x * (1.0 + _erf(x / math.sqrt(2.0)))


def _erf(x):
    # Numerical Recipes erfc approximation, accurate to about 1e-7, vectorized
    a = np.abs(x)
    t = 1.0 / (1.0 + 0.5 * a)
    y = 1 - t * np.exp(-a * a - 1.26551223 + t * (1.00002368 + t * (0.37409196 + t * (0.09678418 + t * (-0.18628806 + t * (0.27886807 + t * (-1.13520398 + t * (1.48851587 + t * (-0.82215223 + t * 0.17087277)))))))))
    return np.sign(x) * y


def forward(cfg, w, ids):
    eps = cfg.get("layer_norm_eps", 1e-12)
    H, nh = cfg["hidden_size"], cfg["num_attention_heads"]
    hd = H // nh
    n = len(ids)
    x = w["embeddings.word_embeddings.weight"][ids] + w["embeddings.position_embeddings.weight"][:n] + w["embeddings.token_type_embeddings.weight"][0]
    x = layer_norm(x, w["embeddings.LayerNorm.weight"], w["embeddings.LayerNorm.bias"], eps)
    for i in range(cfg["num_hidden_layers"]):
        p = "encoder.layer.%d." % i
        lin = lambda h, name: h @ w[p + name + ".weight"].T + w[p + name + ".bias"]
        q = lin(x, "attention.self.query").reshape(n, nh, hd).transpose(1, 0, 2)
        k = lin(x, "attention.self.key").reshape(n, nh, hd).transpose(1, 0, 2)
        v = lin(x, "attention.self.value").reshape(n, nh, hd).transpose(1, 0, 2)
        s = q @ k.transpose(0, 2, 1) / math.sqrt(hd)
        s = np.exp(s - s.max(-1, keepdims=True))
        s /= s.sum(-1, keepdims=True)
        a = (s @ v).transpose(1, 0, 2).reshape(n, H)
        a = lin(a, "attention.output.dense")
        x = layer_norm(a + x, w[p + "attention.output.LayerNorm.weight"], w[p + "attention.output.LayerNorm.bias"], eps)
        h = gelu(lin(x, "intermediate.dense"))
        h = lin(h, "output.dense")
        x = layer_norm(h + x, w[p + "output.LayerNorm.weight"], w[p + "output.LayerNorm.bias"], eps)
    pooled = np.tanh(x[0] @ w["pooler.dense.weight"].T + w["pooler.dense.bias"])
    logits = pooled @ w["classifier.weight"].T + w["classifier.bias"]
    e = np.exp(logits - logits.max())
    return e / e.sum()


def score(model_dir, texts):
    cfg, w, tok = load(model_dir)
    out = []
    for t in texts:
        probs = forward(cfg, w, tok.encode(t).ids)
        i = int(probs.argmax())
        out.append({"text": t, "label": LABELS[i], "confidence": round(float(probs[i]), 3),
                    "p_neg": round(float(probs[0]), 3), "p_neu": round(float(probs[1]), 3), "p_pos": round(float(probs[2]), 3),
                    "score": round(float(probs[2] - probs[0]), 3)})
    return out


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args:
        sys.exit(__doc__)
    model_dir, rest = args[0], args[1:]
    as_json = "--json" in rest
    rest = [r for r in rest if r != "--json"]
    if rest[:1] == ["--file"]:
        rest = [l.strip() for l in open(rest[1]) if l.strip()]
    res = score(model_dir, rest)
    if as_json:
        print(json.dumps(res, indent=1))
    else:
        for r in res:
            print("%-8s %.2f  score %+.2f  %s" % (r["label"], r["confidence"], r["score"], r["text"]))
        if res:
            print("average score %+.3f over %d texts (+1 = all positive, -1 = all negative)" % (sum(r["score"] for r in res) / len(res), len(res)))
