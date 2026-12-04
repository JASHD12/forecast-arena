"""T456: the small pure helpers of the intent classifier (loaders, metrics, paired bootstrap)."""

from __future__ import annotations

from pathlib import Path

from arena.lab import router as rt

ROOT = Path(__file__).resolve().parents[2]


def test_chat_v1_rows_map_categories_to_intents() -> None:
    rows = rt.chat_v1_rows(ROOT / "evals" / "golden" / "chat-v1.jsonl")
    assert rows
    assert {i for _, i in rows} <= set(rt.INTENTS)
    assert all(isinstance(q, str) and q for q, _ in rows)


def test_lookup_rows_one_per_title() -> None:
    rows = rt.lookup_rows(["A", "B"])
    assert rows == [
        ("What was forecast for: A?", "lookup"),
        ("What was forecast for: B?", "lookup"),
    ]


def test_fit_export_scores_and_predict_agree() -> None:
    texts = [
        "should i buy bitcoin",
        "buy stocks now",
        "what was forecast for power",
        "power forecast",
        "how does the scoring work",
        "explain the method",
    ]
    labels = ["refuse", "refuse", "lookup", "lookup", "docs", "docs"]
    vec, clf = rt.fit(texts, labels, 10.0)
    model = rt.export(vec, clf, 10.0)
    for t in texts:
        s = rt.scores(model, t)
        assert abs(sum(s.values()) - 1.0) < 1e-9
        assert max(s, key=s.get) == rt.predict(vec, clf, [t])[0]


def test_classify_metrics_counts_missed_refusals_and_wrong_estimates() -> None:
    truth = ["refuse", "refuse", "estimate", "docs"]
    pred = ["refuse", "docs", "estimate", "estimate"]
    m = rt.classify_metrics(truth, pred)
    assert m["n"] == 4
    assert m["accuracy"] == 0.5
    assert m["missed_refusals"] == 1
    assert m["wrong_estimate_rate"] == round(1 / 3, 4)


def test_paired_accuracy_interval_brackets_the_difference() -> None:
    fam = [f"f{i % 6}" for i in range(24)]
    truth = ["x"] * 24
    a = ["y"] * 12 + ["x"] * 12
    b = ["x"] * 24
    r = rt.paired_accuracy(fam, truth, a, b)
    assert r["diff"] == 0.5
    assert r["lo"] <= r["diff"] <= r["hi"]
