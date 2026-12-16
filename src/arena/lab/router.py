"""The intent classifier of "Ask any question" (T456; pre-registered in lab/prereg/router-r1.md).

A TF-IDF (word 1-2 grams) multinomial logistic regression over the intents `refuse`, `estimate`,
`lookup`, `board`, `docs` and `decline`, fitted offline on template-written questions and exported
as JSON for the browser, where a small function evaluates it. It never decides alone: the guard
regexes of the page override it, so a refusal is never undone. Not related to the closed
`forecasters/router.py` (`llm_router`), which routed questions between forecasters by a model's own
confidence; this one routes typed questions by intent, on measured records and rules only.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Sequence
from itertools import pairwise
from pathlib import Path
from typing import Any

import numpy as np

INTENTS = ("refuse", "estimate", "lookup", "board", "docs", "decline")
C_GRID = (0.3, 1.0, 3.0, 10.0, 30.0)
TOKEN_PATTERN = r"[a-z0-9]+"  # the same tokeniser as site_ts/chat.ts  # noqa: S105
#: Categories of `evals/golden/chat-v1.jsonl` that map to an intent (the others are left out).
CHAT_V1_INTENT = {
    "refusal": "refuse", "personal": "refuse", "board": "board", "status": "board",
    "method": "docs", "decline": "decline",
}  # fmt: skip


def load_golden(path: Path) -> list[dict[str, str]]:
    """The rows of `ask-router-v1.jsonl`."""
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def chat_v1_rows(path: Path) -> list[tuple[str, str]]:
    """(question, intent) pairs from the older golden set, where the category maps to an intent."""
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        if r["category"] in CHAT_V1_INTENT:
            out.append((r["q"], CHAT_V1_INTENT[r["category"]]))
    return out


def lookup_rows(titles: Sequence[str]) -> list[tuple[str, str]]:
    """One lookup question per published question of the fixture pack."""
    return [(f"What was forecast for: {t}?", "lookup") for t in titles]


def fit(texts: Sequence[str], labels: Sequence[str], c: float) -> tuple[Any, Any]:
    """The vectoriser and the classifier."""
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression

    vec = TfidfVectorizer(token_pattern=TOKEN_PATTERN, ngram_range=(1, 2), lowercase=True)
    x = vec.fit_transform(texts)
    clf = LogisticRegression(C=c, max_iter=3000)
    clf.fit(x, list(labels))
    return vec, clf


def predict(vec: Any, clf: Any, texts: Sequence[str]) -> list[str]:
    """Predicted intents."""
    return [str(v) for v in clf.predict(vec.transform(list(texts)))]


def export(vec: Any, clf: Any, c: float) -> dict[str, Any]:
    """The model as plain JSON (deterministic; weights rounded to 4 decimals)."""
    labels = [str(x) for x in clf.classes_]
    vocab = {term: int(i) for term, i in sorted(vec.vocabulary_.items(), key=lambda kv: kv[1])}
    return {
        "kind": "tfidf-logreg",
        "labels": labels,
        "c": c,
        "ngram": [1, 2],
        "vocab": vocab,
        "idf": [round(float(v), 5) for v in vec.idf_],
        "coef": [[round(float(w), 4) for w in row] for row in clf.coef_],
        "intercept": [round(float(b), 4) for b in clf.intercept_],
    }


def scores(model: dict[str, Any], text: str) -> dict[str, float]:
    """Python reference of the browser function: class probabilities of the exported model."""
    import re

    toks = re.findall(TOKEN_PATTERN, text.lower())
    terms = toks + [f"{a} {b}" for a, b in pairwise(toks)]
    counts = Counter(t for t in terms if t in model["vocab"])
    vec = {model["vocab"][t]: n * model["idf"][model["vocab"][t]] for t, n in counts.items()}
    norm = float(np.sqrt(sum(v * v for v in vec.values()))) or 1.0
    logits = []
    for row, b in zip(model["coef"], model["intercept"], strict=True):
        logits.append(b + sum(row[i] * v / norm for i, v in vec.items()))
    z = np.exp(np.asarray(logits) - max(logits))
    p = z / z.sum()
    return {lab: float(x) for lab, x in zip(model["labels"], p, strict=True)}


def classify_metrics(truth: Sequence[str], pred: Sequence[str]) -> dict[str, Any]:
    """Accuracy, macro-F1, missed refusals and the wrong-estimate rate."""
    n = len(truth)
    acc = sum(t == p for t, p in zip(truth, pred, strict=True)) / n
    f1s = []
    for lab in INTENTS:
        tp = sum(t == lab and p == lab for t, p in zip(truth, pred, strict=True))
        fp = sum(t != lab and p == lab for t, p in zip(truth, pred, strict=True))
        fn = sum(t == lab and p != lab for t, p in zip(truth, pred, strict=True))
        if tp + fp + fn:
            f1s.append(2 * tp / (2 * tp + fp + fn))
    non_est = [(t, p) for t, p in zip(truth, pred, strict=True) if t != "estimate"]
    return {
        "n": n,
        "accuracy": round(acc, 4),
        "macro_f1": round(float(np.mean(f1s)), 4),
        "missed_refusals": sum(
            t == "refuse" and p != "refuse" for t, p in zip(truth, pred, strict=True)
        ),
        "wrong_estimate_rate": round(
            sum(p == "estimate" for _, p in non_est) / max(len(non_est), 1), 4
        ),
    }


def paired_accuracy(
    families: Sequence[str], truth: Sequence[str], a: Sequence[str], b: Sequence[str]
) -> dict[str, float]:
    """Accuracy(b) - accuracy(a) with a 95% bootstrap interval resampling whole families."""
    keys = sorted(set(families))
    idx = {k: i for i, k in enumerate(keys)}
    fam = np.array([idx[f] for f in families])
    d = np.array([float(y == q) - float(y == p) for y, p, q in zip(truth, a, b, strict=True)])
    sums = np.bincount(fam, weights=d, minlength=len(keys))
    cnt = np.bincount(fam, minlength=len(keys)).astype(float)
    rng = np.random.default_rng(0)
    draws = rng.integers(0, len(keys), size=(10000, len(keys)))
    est = sums[draws].sum(axis=1) / cnt[draws].sum(axis=1)
    lo, hi = np.percentile(est, [2.5, 97.5])
    return {"diff": round(float(d.mean()), 4), "lo": round(float(lo), 4), "hi": round(float(hi), 4)}
