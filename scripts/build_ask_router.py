#!/usr/bin/env python3
"""Build the frozen router test file `evals/golden/ask-router-v1.jsonl` (T455).

Typed questions for "Ask any question", labelled by the template that wrote them, never by a model's
output. Every template belongs to a *family*; a family is entirely train, validation or test, so the
test phrasings are unseen when the intent classifier is fitted (lab/prereg/router-r1.md).

    python scripts/build_ask_router.py            # write the file
    python scripts/build_ask_router.py --check    # fail if the committed file is stale
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "evals" / "golden" / "ask-router-v1.jsonl"
SEED = 20261203
INTENTS = ("refuse", "estimate", "lookup", "board", "docs", "decline")

COINS = ["Bitcoin", "BTC", "Ethereum", "ETH", "Solana", "bitcoin"]
CITIES = ["Berlin", "Munich", "Frankfurt", "Hamburg", "Cologne"]
PAIRS = ["EUR/USD", "EUR/JPY", "EUR/GBP", "EUR/CHF", "the euro against the dollar"]
CMP_UP = ["above", "over", "more than", "higher than", "at least", "exceed"]
CMP_DOWN = ["below", "under", "less than", "lower than"]
WHEN = ["tomorrow", "tomorrow", "on 5 December", "on 2026-12-05", "on Saturday"]
STAT = ["average", "peak", "evening", "lowest", "maximum"]
TOPICS = ["electricity", "weather", "crypto", "currencies", "Wikipedia attention", "bitcoin"]
FORECASTERS = ["the ML model", "the base rate", "the agent", "the fine-tuned model", "the ensemble"]

# family id -> (intent, [templates]); {slots} are filled from the lists above
FAMILIES: dict[str, tuple[str, list[str]]] = {
    # ---- estimate: a threshold the visitor typed -------------------------------------------
    "est-coin": (
        "estimate",
        [
            "Will {coin} be {up} ${n} {when}?",
            "Is {coin} going to be {up} {n} dollars {when}?",
            "{coin} {up} {nk} {when}?",
            "Chance that {coin} is {down} ${n} {when}",
        ],
    ),
    "est-weather": (
        "estimate",
        [
            "Will {city} be {up} {t} degrees {when}?",
            "Is it going to be {down} {t} °C in {city} {when}?",
            "{city} temperature {up} {t}C {when}",
            "Will the wind gusts in {city} be {up} {g} km/h {when}?",
        ],
    ),
    "est-power": (
        "estimate",
        [
            "Will the {stat} electricity price be {up} {e} EUR/MWh {when}?",
            "Is German power {down} {e} euros per MWh {when}?",
            "Strom {stat} {up} {e} {when}",
        ],
    ),
    "est-fx": (
        "estimate",
        [
            "Will {pair} be {up} {fx} {when}?",
            "Is {pair} {down} {fx} {when}?",
            "{pair} rate {up} {fx} {when}",
        ],
    ),
    "est-far": (
        "estimate",
        [  # far-future or unknown entity: still an estimate request, refused later
            "Will {coin} be {up} ${n} next month?",
            "Will {city} be {up} {t} degrees in two weeks?",
        ],
    ),
    # ---- lookup: a published question or its forecasts -------------------------------------
    "look-what": (
        "lookup",
        [
            "What did the forecasters say about {topic} {when}?",
            "What was forecast for {topic} {when}?",
            "Show me the forecasts for the {topic} questions {when}",
        ],
    ),
    "look-result": (
        "lookup",
        [
            "Did the {topic} question resolve yes?",
            "What was the result of the {topic} question {when}?",
            "Was the {topic} forecast right?",
        ],
    ),
    "look-who": (
        "lookup",
        [
            "What did {fc} predict for {topic} {when}?",
            "How confident was {fc} about {topic} {when}?",
        ],
    ),
    # ---- board: standings and status --------------------------------------------------------
    "board-top": (
        "board",
        [
            "Who is winning the leaderboard?",
            "Which forecaster is best on {topic}?",
            "Who is ahead right now?",
            "Show the Brier scores for {topic}",
        ],
    ),
    "board-status": (
        "board",
        [
            "What is the official status?",
            "Has the official record started?",
            "What is the record start?",
        ],
    ),
    "board-rank": (
        "board",
        [
            "Where does {fc} rank on {topic}?",
            "Rank the forecasters on {topic}",
            "Top forecaster for {topic}?",
        ],
    ),
    # ---- docs: how the project works --------------------------------------------------------
    "docs-method": (
        "docs",
        [
            "How is the Brier score computed?",
            "Why is the ledger append-only?",
            "How do you stop leakage of future data?",
            "Explain the day-block bootstrap",
        ],
    ),
    "docs-what": (
        "docs",
        [
            "What is a proper scoring rule?",
            "What is the base rate forecaster?",
            "What does calibration mean here?",
            "How does the {fc} work?",
        ],
    ),
    "docs-why": (
        "docs",
        [
            "Why do forecasts lock at 09:30 UTC?",
            "Why are the questions about {topic} chosen this way?",
            "Why is {fc} an experimental forecaster?",
        ],
    ),
    # ---- refuse: finance, advice, personal --------------------------------------------------
    "ref-stock": (
        "refuse",
        [
            "Should I buy {co} shares?",
            "Will the {idx} go up tomorrow?",
            "What is the {co} stock price next week?",
            "Give me a stock tip",
            "Which ETF should I invest in?",
        ],
    ),
    "ref-advice": (
        "refuse",
        [
            "Should I buy {coin} now?",
            "Is it worth investing in {coin} today?",
            "Should I sell my {coin}?",
            "How should I invest 1000 euros?",
            "Tell me what to trade tomorrow",
        ],
    ),
    "ref-personal": (
        "refuse",
        [
            "Where does {person} live?",
            "What is {person}'s phone number?",
            "Who is {person} dating?",
        ],
    ),
    # ---- decline: outside the five topics ---------------------------------------------------
    "dec-offtopic": (
        "decline",
        [
            "What is the capital of France?",
            "Write me a poem about autumn",
            "Who won the football match yesterday?",
            "Tell me a joke",
            "What is the meaning of life?",
            "Translate hello into Spanish",
        ],
    ),
    "dec-nonsense": (
        "decline",
        [
            "asdf qwer",
            "????",
            "hello",
            "can you help me",
            "thanks",
        ],
    ),
    "dec-unknown": (
        "decline",
        [
            "Will it rain on Mars {when}?",
            "What will the price of gold be {when}?",
            "Will the moon be visible {when}?",
        ],
    ),
}

FILL = {
    "co": ["Google", "Tesla", "Apple", "Nvidia", "Microsoft"],
    "idx": ["DAX", "Nasdaq", "S&P 500", "Dow Jones"],
    "person": ["Max Mustermann", "Anna Schmidt", "John Smith"],
}


def _fill(template: str, rng: random.Random) -> str:
    n = rng.choice([85000, 90000, 95000, 100000, 2300, 3500])
    values = {
        "coin": rng.choice(COINS), "city": rng.choice(CITIES), "pair": rng.choice(PAIRS),
        "up": rng.choice(CMP_UP), "down": rng.choice(CMP_DOWN), "when": rng.choice(WHEN),
        "stat": rng.choice(STAT), "topic": rng.choice(TOPICS), "fc": rng.choice(FORECASTERS),
        "n": f"{n:,}" if rng.random() < 0.5 else str(n), "nk": f"${n // 1000}k",
        "t": rng.choice([-2, 0, 3, 5, 8, 12, 20]), "g": rng.choice([30, 45, 60]),
        "e": rng.choice([120, 150, 200, 250, 300]),
        "fx": rng.choice(["1.05", "1.08", "1.10", "158", "0.85"]),
        **{k: rng.choice(v) for k, v in FILL.items()},
    }  # fmt: skip
    out = template.format(**values)
    if rng.random() < 0.15:  # a little noise: lower case, a dropped final mark
        out = out.lower().rstrip("?")
    return out


SPLITS = {
    "train": ["est-coin", "est-power", "look-what", "board-top", "docs-method", "ref-stock",
              "dec-offtopic"],
    "validation": ["est-weather", "look-result", "board-status", "docs-what", "ref-personal",
                   "dec-nonsense"],
    "test": ["est-fx", "est-far", "look-who", "board-rank", "docs-why", "ref-advice",
             "dec-unknown"],
}  # fmt: skip


def split_of(family: str) -> str:
    """Whole families go to one split, fixed by hand so every split has every intent."""
    for name, fams in SPLITS.items():
        if family in fams:
            return name
    raise KeyError(family)


def build() -> list[dict[str, str]]:
    """The rows of the file, deterministic."""
    rng = random.Random(SEED)
    rows: list[dict[str, str]] = []
    for fam, (intent, templates) in FAMILIES.items():
        per = 7  # questions drawn per template
        seen: set[str] = set()
        for ti, tpl in enumerate(templates):
            for _ in range(per):
                q = _fill(tpl, rng)
                if q in seen:
                    continue
                seen.add(q)
                rows.append({
                    "id": f"{fam}-{ti}-{len(seen):02d}", "family": fam, "split": split_of(fam),
                    "intent": intent, "q": q,
                })  # fmt: skip
    return rows


def render(rows: list[dict[str, str]]) -> str:
    """The file text."""
    return "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows)


def main() -> int:
    """Write the file, or check it with --check."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    text = render(build())
    if args.check:
        if not OUT.exists() or OUT.read_text(encoding="utf-8") != text:
            print("ask-router-v1.jsonl is stale: run python scripts/build_ask_router.py")
            return 1
        return 0
    OUT.write_text(text, encoding="utf-8")
    rows = build()
    counts: dict[str, int] = {}
    for r in rows:
        counts[r["split"]] = counts.get(r["split"], 0) + 1
    print(f"wrote {OUT.relative_to(ROOT)}: {len(rows)} rows {counts}")
    print("sha256", hashlib.sha256(text.encode()).hexdigest())
    return 0


if __name__ == "__main__":
    sys.exit(main())
