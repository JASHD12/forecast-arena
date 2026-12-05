"""T502: the claim checker, from hand-written rationales and a stored-context-shaped table."""

from datetime import UTC, date, datetime

from arena.lab import claims as cl

CTX = {
    "daily": [
        {
            "day": "2026-11-08",
            "evening": 300.0,
            "max": 317.0,
            "mean": 200.0,
            "min": 90.0,
            "spread": 120.0,
        },
        {
            "day": "2026-11-14",
            "evening": 254.62,
            "max": 280.0,
            "mean": 197.72,
            "min": 100.0,
            "spread": 78.0,
        },
    ]
}


def _check(text: str) -> list[tuple[str, str, float, str]]:
    return [
        (c.day, c.metric, c.value, c.verdict) for c in cl.claims_of("agent", "q", text, CTX, 2026)
    ]


def test_supported_contradicted_and_unverifiable() -> None:
    assert _check("Nov 8 hit 317") == [("2026-11-08", "max", 317.0, "supported")]
    assert _check("Nov 8 hit 350") == [("2026-11-08", "max", 350.0, "contradicted")]
    assert _check("1 Nov hit 302") == [
        ("2026-11-01", "max", 302.0, "unverifiable")
    ]  # day not in the context
    assert _check("Sat 14 Nov evening mean was 254.62") == [
        ("2026-11-14", "evening", 254.62, "supported")
    ]  # evening wins over mean
    assert _check("The 14th Nov spread was only 78") == [
        ("2026-11-14", "spread", 78.0, "supported")
    ]


def test_clauses_are_split_and_ambiguous_ones_skipped() -> None:
    got = _check("Nov 8 hit 317 and Nov 14 peak was 280, while Oct 18 reached only 226")
    assert [g[3] for g in got] == ["supported", "supported", "unverifiable"]
    assert _check("Nov 8 and Nov 14 hit 317") == []  # two dates in one clause
    assert _check("Nov 8 was windy") == []  # no number
    assert _check("Nov 8 hit 317 or 280") == []  # two numbers
    assert _check("The price rose 317 percent") == []  # no date
    assert _check("Nov 8 was 317") == []  # no metric word
    assert _check("On Nov 8 I called 3 tools and saw a max of 317") == [
        ("2026-11-08", "max", 317.0, "supported")
    ]  # trivial 3 ignored


def test_tolerance_is_half_a_unit_or_half_a_percent() -> None:
    assert (
        cl.check(254.6, 254.62) == "supported"
        and cl.check(317, 316.0) == "supported"
        and cl.check(320, 317.0) == "contradicted"
    )
    assert cl.check(10, None) == "unverifiable"


def test_dates_in_both_orders_and_bad_dates() -> None:
    assert cl.parse_clause("max 8 Nov 317", 2026) == (date(2026, 11, 8), "max", 317.0)
    assert cl.parse_clause("max Nov 8th 317", 2026) == (date(2026, 11, 8), "max", 317.0)
    assert cl.parse_clause("max 31 Feb 317", 2026) is None


def test_sheet_is_seeded_and_unlabelled() -> None:
    cs = [
        cl.Claim("agent", f"q{i}", f"clause {i}", "2026-11-08", "max", 1.0, 1.0, "supported")
        for i in range(50)
    ]
    a, b = cl.sheet(cs), cl.sheet(cs)
    assert a == b and len(a.strip().splitlines()) == 31 and a.splitlines()[1].endswith(",")


def test_result_counts_and_unknown_precision_is_stated() -> None:
    from types import SimpleNamespace

    from arena.scoring.core import Scored

    rec = SimpleNamespace(
        scored=[
            Scored("q1", "agent", "v", "power", date(2026, 11, 9), 0.9, 0),
            Scored("q2", "agent", "v", "power", date(2026, 11, 9), 0.6, 1),
        ]
    )
    claims = [
        cl.Claim("agent", "q1", "c", "d", "max", 1, 2, "contradicted"),
        cl.Claim("agent", "q2", "c", "d", "max", 1, 1, "supported"),
    ]
    res = cl.to_lab_result(
        claims, {("agent", "q1"): 1}, rec, datetime(2026, 12, 5, tzinfo=UTC), "prereg"
    )
    m = res.metrics["agent"]
    assert (
        m["contradiction_rate_pct"] == 50.0
        and m["n_with_contradiction"] == 1
        and m["n_without"] == 1
    )
    assert m["brier_with_contradiction"] == 0.81 and any("unknown" in n for n in res.notes)
