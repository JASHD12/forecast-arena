"""Property-based tests (Hypothesis): invariants that must hold for any input, not just
the hand-picked examples of the other tests."""

import math
import random
import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from factories import B, forecast, question
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from arena.analytics.readout import holm
from arena.clock import FixedClock
from arena.domains.base import AsOfStore, Observation
from arena.domains.toy import ToyDomain
from arena.ledger import Ledger, layout
from arena.ledger.seal import seal_batch
from arena.ledger.store import LedgerError
from arena.ledger.verify import verify
from arena.models import canonical_json, parse_record
from arena.scoring.core import CLIP_HIGH, CLIP_LOW, brier, clip, log_score
from arena.scoring.stats import day_block_bootstrap, paired_brier_difference

probs = st.floats(min_value=0.0, max_value=1.0, allow_nan=False)
outcomes = st.integers(min_value=0, max_value=1)
pairs = st.lists(st.tuples(probs, outcomes), min_size=1, max_size=60)


@given(p=probs, fid=st.from_regex(r"[a-z][a-z0-9_]{0,20}", fullmatch=True))
def test_canonical_json_round_trips_and_is_stable(p: float, fid: str) -> None:
    f = forecast(question(), fid, p)
    line = canonical_json(f)
    back = parse_record(line)
    assert back == f
    assert canonical_json(back) == line  # serialising twice changes nothing
    assert line.endswith("\n") and line.count("\n") == 1


@given(pairs)
def test_brier_and_log_score_bounds(data: list[tuple[float, int]]) -> None:
    ps, ys = [p for p, _ in data], [y for _, y in data]
    b = brier(ps, ys)
    assert (CLIP_LOW**2) - 1e-12 <= b <= (CLIP_HIGH**2) + 1e-12  # clipping bounds it
    assert 0.0 <= brier(ps, ys, clipped=False) <= 1.0
    ls = log_score(ps, ys)
    assert -math.log(CLIP_HIGH) - 1e-12 <= ls <= -math.log(CLIP_LOW) + 1e-12
    # A coin flip always scores 0.25, whatever happened.
    assert brier([0.5] * len(ys), ys) == 0.25


@given(pairs)
def test_perfect_hindsight_beats_any_forecast(data: list[tuple[float, int]]) -> None:
    ps, ys = [p for p, _ in data], [y for _, y in data]
    assert brier([float(y) for y in ys], ys) <= brier(ps, ys) + 1e-12


@given(probs)
def test_clip_is_monotone_and_bounded(p: float) -> None:
    c = clip(p)
    assert CLIP_LOW <= c <= CLIP_HIGH
    assert clip(min(1.0, p + 0.1)) >= c


@settings(max_examples=25, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(st.data())
def test_any_single_byte_change_in_a_sealed_batch_is_detected(data: st.DataObject) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        led = Ledger(Path(tmp))
        q = question()
        led.append(layout.questions_path(B), [q])
        led.append(layout.forecasts_path(B), [forecast(q, "base_rate", 0.6)])
        seal_batch(led, B, FixedClock(datetime(2026, 11, 12, 5, 35, tzinfo=UTC)))
        assert verify(led).ok
        rel = data.draw(st.sampled_from([layout.questions_path(B), layout.forecasts_path(B)]))
        path = led.abspath(rel)
        raw = bytearray(path.read_bytes())
        i = data.draw(st.integers(min_value=0, max_value=len(raw) - 1))
        new = data.draw(st.integers(min_value=0, max_value=255).filter(lambda b: b != raw[i]))
        raw[i] = new
        path.write_bytes(bytes(raw))
        assert not verify(led).ok


@given(st.integers(min_value=0, max_value=200))
def test_forecasts_after_lock_never_verify(minutes_late: int) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        led = Ledger(Path(tmp))
        q = question()
        late = forecast(q).model_copy(
            update={"created_at": q.lock_time + timedelta(minutes=minutes_late, seconds=1)}
        )
        led.append(layout.questions_path(B), [q])
        led.append(layout.forecasts_path(B), [late])
        assert not verify(led).ok


# --- T573: the seven invariants the project rests on, each as a property ---------------

T0 = datetime(2026, 10, 1, tzinfo=UTC)
hours = st.integers(min_value=0, max_value=24 * 40)
observations = st.lists(
    st.tuples(hours, hours, st.floats(min_value=-50, max_value=50, allow_nan=False)),
    min_size=0,
    max_size=60,
)


def _obs(rows: list[tuple[int, int, float]]) -> list[Observation]:
    """(observed hour, delay in hours, value) -> observations of the series `toy`."""
    return [
        Observation(T0 + timedelta(hours=o + d), T0 + timedelta(hours=o), "toy", round(v, 3))
        for o, d, v in rows
    ]


@settings(max_examples=50, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(rows=observations, asof_h=hours)
def test_asof_gateway_never_returns_a_row_from_after_the_asof_time(
    rows: list[tuple[int, int, float]], asof_h: int
) -> None:
    """I3: nothing a forecaster sees was published after its as-of time."""
    asof = T0 + timedelta(hours=asof_h)
    store = AsOfStore(_obs(rows))
    got = store.series("toy", asof)
    assert all(o.available_at <= asof for o in got)
    # and adding data published later changes nothing seen at `asof`
    later = AsOfStore([*_obs(rows), Observation(asof + timedelta(seconds=1), T0, "toy", 1.0)])
    assert later.series("toy", asof) == got


@settings(max_examples=40, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(rows=observations, seed=st.randoms(use_true_random=False), day=st.integers(10, 35))
def test_question_generation_is_deterministic(
    rows: list[tuple[int, int, float]], seed: random.Random, day: int
) -> None:
    """Same data at the same as-of time: the same questions, whatever the insertion order."""
    obs = _obs(rows)
    shuffled = list(obs)
    seed.shuffle(shuffled)
    batch = (T0 + timedelta(days=day)).date()
    asof = datetime.combine(batch, datetime.min.time(), tzinfo=UTC) + timedelta(hours=5)
    a = ToyDomain(AsOfStore(obs)).generate_questions(batch, asof)
    b = ToyDomain(AsOfStore(shuffled)).generate_questions(batch, asof)
    assert [canonical_json(q) for q in a] == [canonical_json(q) for q in b]


@settings(max_examples=25, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(p=probs)
def test_appending_the_same_record_twice_changes_nothing(p: float) -> None:
    """I2: a repeated append is refused and leaves the file byte for byte as it was."""
    with tempfile.TemporaryDirectory() as tmp:
        led = Ledger(Path(tmp))
        q = question()
        f = forecast(q, "base_rate", p)
        led.append(layout.questions_path(B), [q])
        led.append(layout.forecasts_path(B), [f])
        before = led.abspath(layout.forecasts_path(B)).read_bytes()
        with pytest.raises(LedgerError):
            led.append(layout.forecasts_path(B), [f])
        assert led.abspath(layout.forecasts_path(B)).read_bytes() == before


@settings(max_examples=25, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(st.data())
def test_any_reorder_of_a_sealed_day_fails_verification(data: st.DataObject) -> None:
    """I2: swapping two records of a sealed file is detected like any other edit."""
    with tempfile.TemporaryDirectory() as tmp:
        led = Ledger(Path(tmp))
        q = question()
        fids = ["base_rate", "climatology", "ml", "llm_context"]
        led.append(layout.questions_path(B), [q])
        led.append(layout.forecasts_path(B), [forecast(q, f, 0.5) for f in fids])
        seal_batch(led, B, FixedClock(datetime(2026, 11, 12, 5, 35, tzinfo=UTC)))
        assert verify(led).ok
        path = led.abspath(layout.forecasts_path(B))
        lines = path.read_bytes().splitlines(keepends=True)
        i, j = data.draw(
            st.tuples(st.integers(0, len(lines) - 1), st.integers(0, len(lines) - 1)).filter(
                lambda t: t[0] != t[1]
            )
        )
        lines[i], lines[j] = lines[j], lines[i]
        path.write_bytes(b"".join(lines))
        assert not verify(led).ok


paired = st.lists(
    st.tuples(st.integers(0, 9), probs, probs, st.integers(0, 1)), min_size=2, max_size=60
)


@settings(max_examples=40, deadline=None)
@given(paired)
def test_paired_difference_is_antisymmetric(rows: list[tuple[int, float, float, int]]) -> None:
    """Swapping the two forecasters negates the estimate and mirrors the interval."""
    days, pa, pb, y = (list(x) for x in zip(*rows, strict=True))
    ab = paired_brier_difference(days, pa, pb, y)
    ba = paired_brier_difference(days, pb, pa, y)
    assert math.isclose(ab.estimate, -ba.estimate, abs_tol=1e-12)
    assert math.isclose(ab.low, -ba.high, abs_tol=1e-9)
    assert math.isclose(ab.high, -ba.low, abs_tol=1e-9)


@settings(max_examples=60, deadline=None)
@given(
    st.lists(
        st.tuples(st.integers(0, 9), st.floats(min_value=-1, max_value=1, allow_nan=False)),
        min_size=1,
        max_size=80,
    )
)
def test_interval_contains_the_estimate(rows: list[tuple[int, float]]) -> None:
    """The day-block interval is ordered and contains the point estimate."""
    days, values = (list(x) for x in zip(*rows, strict=True))
    iv = day_block_bootstrap(days, values)
    tol = 1e-12
    assert iv.low <= iv.high
    assert iv.low - tol <= iv.estimate <= iv.high + tol


@given(st.lists(st.one_of(st.none(), st.floats(min_value=0, max_value=1)), max_size=30))
def test_holm_is_monotone_at_least_the_raw_value_and_at_most_one(
    ps: list[float | None],
) -> None:
    """Holm keeps the order of the raw p-values, never lowers one, never passes 1."""
    adj = holm(ps)
    pairs = [(p, a) for p, a in zip(ps, adj, strict=True) if p is not None]
    assert all((a is None) == (p is None) for p, a in zip(ps, adj, strict=True))
    for p, a in pairs:
        assert a is not None
        assert p <= a <= 1.0
    for (p1, a1), (p2, a2) in ((x, y) for x in pairs for y in pairs):
        if p1 < p2:
            assert a1 is not None and a2 is not None and a1 <= a2
