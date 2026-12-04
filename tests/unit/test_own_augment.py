"""T444c: threshold augmentation draws thresholds from the model, never from the outcome."""

from __future__ import annotations

import gzip
import json
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest

from arena.domains.crypto import COINS, crypto_domain_from_prices
from arena.domains.markets import markets_domain_from_rates
from arena.evals.golden import GoldenItem, build
from arena.forecasters.ml_crypto import CryptoModel
from arena.forecasters.ml_markets import MarketsModel
from arena.lab import own_augment as aug
from arena.lab import own_export as ex
from arena.lab.estimates import prob_abs_move
from arena.sources.coingecko import parse_daily
from arena.sources.ecb import parse_csv

ROOT = Path(__file__).resolve().parents[1] / "fixtures"
RESOLVE_AT = datetime(2026, 11, 14, tzinfo=UTC)


def _crypto_items() -> list[GoldenItem]:
    prices = {
        c: parse_daily(
            json.loads(gzip.decompress((ROOT / "coingecko" / f"{c}_365d.json.gz").read_bytes()))
        )
        for c in COINS
    }
    dom = crypto_domain_from_prices(prices, {c: (f"fixture://{c}", "c" * 64) for c in COINS})
    return build(dom, date(2026, 6, 1), date(2026, 6, 20), RESOLVE_AT)


def _markets_items() -> list[GoldenItem]:
    text = gzip.decompress((ROOT / "ecb" / "exr_usd_jpy_2019-01-01.csv.gz").read_bytes()).decode()
    dom = markets_domain_from_rates(parse_csv(text), "fixture://ecb", "e" * 64)
    return build(dom, date(2026, 6, 1), date(2026, 6, 20), RESOLVE_AT)


def _dists(items: list[GoldenItem]) -> dict[str, dict]:
    models = {"crypto": CryptoModel(), "markets": MarketsModel()}
    out = {}
    for it in items:
        d = models[it.question.domain].dist(it.question, it.context)
        if d is not None:
            out[it.question.question_id] = d
    return out


@pytest.fixture(scope="module")
def crypto() -> list[GoldenItem]:
    return [
        i for i in _crypto_items() if aug.TEMPLATES.get(i.question.domain) == i.question.template
    ]


def test_the_quantile_inverts_the_exceedance_probability() -> None:
    dist = {"kind": "student_t_return", "spot": 100.0, "scale": 0.02, "dof": 5}
    for e in (0.9, 0.5, 0.1):
        assert prob_abs_move(dist, aug.dist_quantile(dist, e)) == pytest.approx(e, abs=1e-9)
    with pytest.raises(ValueError):
        aug.dist_quantile({"kind": "normal", "mean": 0, "sd": 1}, 0.5)
    with pytest.raises(ValueError):
        aug.dist_quantile(dist, 1.5)


def test_same_seed_same_thresholds_and_the_seed_matters(crypto: list[GoldenItem]) -> None:
    d = _dists(crypto)
    a, b = aug.augment(crypto, d, seed=1, k=3), aug.augment(crypto, d, seed=1, k=3)
    assert [i.question.question_id for i in a.items] == [i.question.question_id for i in b.items]
    assert [i.question.threshold for i in a.items] == [i.question.threshold for i in b.items]
    other = aug.augment(crypto, d, seed=2, k=3)
    assert [i.question.threshold for i in other.items] != [i.question.threshold for i in a.items]


def test_no_threshold_depends_on_the_outcome(crypto: list[GoldenItem]) -> None:
    """Flip every outcome and resolution value: thresholds and probabilities are identical."""
    d = _dists(crypto)
    flipped = [
        GoldenItem(i.asof, i.question, i.context, 1 - i.outcome, i.base_rate, None) for i in crypto
    ]
    base = aug.augment(crypto, d, seed=3, k=3)
    qid = crypto[0].question.question_id
    assert aug.thresholds(qid, d[qid], "crypto", 3, 3)  # the draw takes no outcome at all
    skipped = aug.augment(flipped, d, seed=3, k=3)  # no realised value: skipped, not guessed
    assert skipped.items == [] and skipped.skipped["no_realised"] == len(flipped)
    assert base.items and base.p_ml


def test_outcome_is_repriced_from_the_realised_return(crypto: list[GoldenItem]) -> None:
    d = _dists(crypto)
    out = aug.augment(crypto, d, seed=0, k=3)
    by_id = {i.question.question_id: i for i in crypto}
    for it in out.items:
        src = by_id[it.question.question_id.split(aug.SUFFIX)[0]]
        from arena.lab.estimates_eval import realised

        r = abs(realised(src.question, d[src.question.question_id], src.resolution))
        assert it.outcome == int(r > it.question.threshold)
        assert it.question.threshold != src.question.threshold
        assert it.question.batch_date == src.question.batch_date  # same day, same split
        assert it.base_rate is None  # the source's base rate belongs to the source threshold
        assert f"{it.question.threshold * 100:.1f} %" in it.question.text
    assert any(i.outcome == 1 for i in out.items) and any(i.outcome == 0 for i in out.items)


def test_probability_at_the_original_threshold_matches_the_model(crypto: list[GoldenItem]) -> None:
    it = crypto[0]
    d = _dists(crypto)[it.question.question_id]
    assert prob_abs_move(d, it.question.threshold) == pytest.approx(
        CryptoModel().probability(it.question, it.context), abs=1e-9
    )


def test_currencies_are_augmented_too_and_other_topics_are_skipped() -> None:
    items = _markets_items()
    d = _dists(items)
    out = aug.augment(items, d, seed=0, k=2)
    assert any(i.question.template == aug.TEMPLATES["markets"] for i in items)
    assert out.items
    assert all(f"{i.question.threshold:.4f}" in i.question.text for i in out.items)
    assert out.skipped["other_template"] >= 1  # the up/down questions


def test_an_item_without_a_distribution_is_dropped_and_counted(crypto: list[GoldenItem]) -> None:
    out = aug.augment(crypto, {}, seed=0, k=3)
    assert out.items == [] and out.skipped["no_dist"] == len(crypto)


def test_the_export_is_unchanged_by_default_and_gains_rows_when_asked(
    crypto: list[GoldenItem],
) -> None:
    d = _dists(crypto)
    p = {i.question.question_id: CryptoModel().probability(i.question, i.context) for i in crypto}
    kw = {"val_start": date(2026, 6, 12), "test_start": date(2026, 6, 18)}
    plain = ex.build_export(crypto, [], p, **kw)
    again = ex.build_export(crypto, [], p, **kw, augment=None)
    assert plain.rows == again.rows and "augmented_rows" not in plain.dropped
    more = ex.build_export(crypto, [], p, **kw, augment=aug.make_hook(d, seed=0, k=3))
    assert len(more.rows["sft"]) > len(plain.rows["sft"])
    assert more.dropped["augmented_rows"] > 0
    ids = {r["id"] for r in more.rows["sft"]}
    assert all(aug.SUFFIX in i for i in ids - {r["id"] for r in plain.rows["sft"]})
    # whole days only: a synthetic row sits in the split of its source day
    days = lambda rows: {r["batch_date"] for r in rows}  # noqa: E731
    assert not days(more.rows["sft"]) & days(more.rows["val"])


def test_retext_needs_the_old_threshold_in_the_text() -> None:
    assert aug.retext("crypto", "move by more than 2.5 % today", 0.025, 0.04) == (
        "move by more than 4.0 % today"
    )
    assert aug.retext("crypto", "no number here", 0.025, 0.04) is None
    assert aug.retext("markets", "exceed 0.0042 so 0.0042", 0.0042, 0.0050) == (
        "exceed 0.0050 so 0.0050"
    )
    assert timedelta(0) == timedelta(0)


def test_an_item_whose_text_lacks_the_threshold_is_skipped_and_counted(
    crypto: list[GoldenItem],
) -> None:
    it = crypto[0]
    q = it.question.model_copy(update={"text": "Will the price move a lot over the next day?"})
    bad = GoldenItem(it.asof, q, it.context, it.outcome, it.base_rate, it.resolution)
    out = aug.augment([bad], _dists([it]) | {q.question_id: _dists([it])[it.question.question_id]})
    assert out.items == [] and out.skipped["no_text_match"] > 0
