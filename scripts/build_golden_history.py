"""Freeze the Tier D question set: crypto and currency questions built from price history (T408).

    python scripts/build_golden_history.py          # writes evals/golden/replay-crypto-markets-*
    python scripts/build_golden_history.py --check  # fails if the committed files differ

Offline: the recorded CoinGecko and ECB fixtures, the production `crypto` and `markets` domains
(questions, as-of contexts, outcomes), the production base-rate forecaster, and the replayed `ml`
probabilities of each topic. 60 questions per topic are drawn by `sample_per_topic` (seed 0,
spread over batch days) from the pool of resolved questions, as pre-registered in
`lab/prereg/tier-d-crypto-currencies.md`. Evaluation only (I4): a replay, never a live score.
"""

from __future__ import annotations

import functools
import gzip
import json
import sys
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from arena.domains.crypto import COINS, crypto_domain_from_prices  # noqa: E402
from arena.domains.markets import markets_domain_from_rates  # noqa: E402
from arena.evals.golden import GoldenItem, build, dump  # noqa: E402
from arena.evals.run import sample_per_topic, topic_of  # noqa: E402
from arena.forecasters.ml_crypto import CryptoModel  # noqa: E402
from arena.forecasters.ml_markets import MarketsModel  # noqa: E402
from arena.sources.coingecko import parse_daily  # noqa: E402
from arena.sources.ecb import parse_csv  # noqa: E402

FIRST, LAST = date(2026, 7, 21), date(2026, 11, 10)
RESOLVE_AT = datetime(2026, 11, 14, tzinfo=UTC)
PER_TOPIC = 60
OUT = ROOT / "evals" / "golden" / "replay-crypto-markets-history.jsonl"


def _remember(domain: Any, *names: str) -> Any:
    """Let the replay reuse answers: each batch day asks again for the questions of the same 200
    mornings. The prices do not change during the build, so a repeated call has the same answer."""
    for name in names:
        setattr(domain, name, functools.cache(getattr(domain, name)))
    return domain


def pool() -> list[GoldenItem]:
    """Every resolved crypto and currency question of the window, with its as-of context."""
    prices = {
        c: parse_daily(
            json.loads(
                gzip.decompress(
                    (ROOT / "tests/fixtures/coingecko" / f"{c}_365d.json.gz").read_bytes()
                )
            )
        )
        for c in COINS
    }
    crypto = crypto_domain_from_prices(prices, {c: (f"fixture://{c}", "c" * 64) for c in COINS})
    text = gzip.decompress(
        (ROOT / "tests/fixtures/ecb/exr_usd_jpy_2019-01-01.csv.gz").read_bytes()
    ).decode()
    markets = markets_domain_from_rates(parse_csv(text), "fixture://ecb", "e" * 64)
    _remember(crypto, "generate_questions", "prices")
    _remember(markets, "generate_questions", "fixings")
    return [*build(crypto, FIRST, LAST, RESOLVE_AT), *build(markets, FIRST, LAST, RESOLVE_AT)]


def render() -> tuple[bytes, dict[str, object], dict[str, object]]:
    """The golden file body, its ml-probabilities document and its meta document."""
    import hashlib
    import tempfile

    items = sample_per_topic(pool(), PER_TOPIC)
    with tempfile.TemporaryDirectory() as tmp:
        sha = dump(items, Path(tmp) / "x.jsonl")
        body = (Path(tmp) / "x.jsonl").read_bytes()
    models = {"crypto": CryptoModel(), "markets": MarketsModel()}
    probs = {
        it.question.question_id: round(
            models[topic_of(it.question.question_id)].probability(it.question, it.context), 6
        )
        for it in items
    }
    per_topic: dict[str, int] = {}
    for it in items:
        t = topic_of(it.question.question_id)
        per_topic[t] = per_topic.get(t, 0) + 1
    ml_doc = {
        "golden": OUT.name,
        "golden_sha256": sha,
        "kind": "replay",
        "note": "the production ml model of each topic (no fitted parameters) replayed on the "
        "as-of context of each question; not the live forecaster",
        "probabilities": probs,
    }
    meta = {
        "file": OUT.name,
        "sha256": hashlib.sha256(body).hexdigest(),
        "label": "replay from price history",
        "kind": "evaluation set, never a live score (I4); never tune on it (I8)",
        "topics": sorted(per_topic),
        "batch_days": [FIRST.isoformat(), LAST.isoformat()],
        "items": len(items),
        "items_per_topic": per_topic,
        "preregistration": "lab/prereg/tier-d-crypto-currencies.md",
    }
    return body, ml_doc, meta


def main() -> int:
    """Write the three files, or with --check compare them."""
    body, ml_doc, meta = render()
    files = {
        OUT: body.decode(),
        OUT.with_suffix(".ml-probs.json"): json.dumps(ml_doc, indent=1, sort_keys=True) + "\n",
        OUT.with_suffix(".meta.json"): json.dumps(meta, indent=1, sort_keys=True) + "\n",
    }
    if "--check" in sys.argv:
        stale = [p.name for p, t in files.items() if not p.exists() or p.read_text() != t]
        if stale:
            print("Tier D files are stale: run python scripts/build_golden_history.py", stale)
            return 1
        print("Tier D files up to date")
        return 0
    for p, t in files.items():
        p.write_text(t, encoding="utf-8")
    print(f"wrote {OUT.name}: {meta['items']} items {meta['items_per_topic']}")
    print(f"sha256 {meta['sha256']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
