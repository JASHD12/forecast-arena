"""Tests for the three core exercises (T551). They fail until you write the code.

Run with `.venv/bin/pytest exercises/core -q`. Not part of `make check`.
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, date, datetime, timedelta

import numpy as np
import pytest

from exercises.core.asof import AsOfStore
from exercises.core.ledger_chain import GENESIS, Chain, verify
from exercises.core.scoring import brier, paired_day_bootstrap, reliability


def _h(prev: str, rec: dict) -> str:
    body = json.dumps(rec, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(prev.encode() + body).hexdigest()


def test_chain_hashes_and_refuses_duplicates() -> None:
    c = Chain()
    assert c.head == GENESIS
    h1 = c.append({"id": "a", "p": 0.3})
    assert h1 == _h(GENESIS, {"id": "a", "p": 0.3})
    h2 = c.append({"id": "b", "p": 0.7})
    assert h2 == _h(h1, {"id": "b", "p": 0.7}) and c.head == h2
    with pytest.raises(ValueError):
        c.append({"id": "a", "p": 0.9})
    assert [r["id"] for r, _ in c.entries] == ["a", "b"]


def test_verify_finds_the_first_tampered_entry() -> None:
    c = Chain()
    for i in range(5):
        c.append({"id": str(i), "p": i / 10})
    good = list(c.entries)
    assert verify(good) is None
    changed = [*good]
    changed[2] = ({**good[2][0], "p": 0.99}, good[2][1])
    assert verify(changed) == 2
    assert verify([good[0], good[2], good[1], *good[3:]]) == 1  # reordered
    assert verify(good[:1] + good[2:]) == 1  # removed


def test_brier_matches_the_project() -> None:
    from arena.scoring.core import brier as ref

    p, y = [0.0, 0.3, 0.8, 1.0, 0.5], [0, 1, 1, 0, 1]
    assert brier(p, y) == pytest.approx(ref(p, y))


def test_bootstrap_resamples_days() -> None:
    from arena.scoring.stats import paired_brier_difference

    rng = np.random.default_rng(1)
    days = [date(2026, 11, 1) + timedelta(days=i // 10) for i in range(300)]
    y = [int(v) for v in rng.random(300) < 0.5]
    a = [float(v) for v in rng.uniform(0.3, 0.7, 300)]
    b = [0.8 if v else 0.2 for v in y]
    mean, lo, hi = paired_day_bootstrap(days, a, b, y)
    ref = paired_brier_difference(days, a, b, y)
    assert mean == pytest.approx(ref.estimate)
    assert lo < mean < hi
    assert (hi - lo) == pytest.approx(ref.high - ref.low, rel=0.25)  # same method, other draws


def test_reliability_table() -> None:
    p = [0.05, 0.08, 0.55, 0.95, 1.0]
    y = [0, 1, 1, 1, 0]
    assert reliability(p, y, bins=10) == [
        (pytest.approx(0.065), 0.5, 2),
        (pytest.approx(0.55), 1.0, 1),
        (pytest.approx(0.975), 0.5, 2),
    ]


def test_asof_store_never_shows_the_future() -> None:
    s = AsOfStore()
    t = datetime(2026, 12, 1, 6, tzinfo=UTC)
    s.put("price", 80.0, t)
    s.put("price", 95.0, t + timedelta(days=7))  # a revision published a week later
    s.put("price", 70.0, t - timedelta(days=1))
    assert s.get("price", t) == 80.0
    assert s.get("price", t + timedelta(days=8)) == 95.0
    with pytest.raises(LookupError):
        s.get("price", t - timedelta(days=2))
    with pytest.raises(LookupError):
        s.get("weather", t)
    with pytest.raises(ValueError):
        s.put("price", 1.0, datetime(2026, 12, 1))  # noqa: DTZ001 - naive on purpose
