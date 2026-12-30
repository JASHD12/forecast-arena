"""T642: dates as a visitor reads them; the ISO date stays in the markup."""

from datetime import UTC, date, datetime

from arena.site.build import _env
from arena.site.typography import day_html, nowrap_dates, short_day

TODAY = date(2026, 12, 29)


def test_a_day_is_readable_and_keeps_its_iso_date() -> None:
    assert day_html(TODAY, TODAY) == '<time datetime="2026-12-29" class="nw">Tue 29 Dec</time>'
    assert day_html("2026-12-01", TODAY).endswith(">Tue 1 Dec</time>")
    assert day_html(datetime(2026, 12, 29, 9, 30, tzinfo=UTC), TODAY) == day_html(TODAY, TODAY)
    assert short_day("2026-11-03") == "3 Nov"


def test_another_year_is_named() -> None:
    assert day_html(date(2027, 1, 4), TODAY).endswith(">Mon 4 Jan 2027</time>")
    assert day_html(TODAY).endswith(">Tue 29 Dec 2026</time>")  # no build day known


def test_the_filter_is_not_escaped_and_not_wrapped_twice() -> None:
    page = _env(TODAY).from_string("<main>How {{ d|day }} went</main>").render(d=TODAY)
    assert page == '<main>How <time datetime="2026-12-29" class="nw">Tue 29 Dec</time> went</main>'
    assert nowrap_dates(page) == page


def test_ids_in_a_sentence_become_names_in_one_pass() -> None:
    from arena.site.build import plain_arms, plain_ids

    assert plain_ids("agent_quant against agent") == (
        "AI agent with a calculator (retired) against AI agent with tools"
    )
    assert plain_arms("qlora_1_5b against base_rate") == "qlora 1.5B against Base rate"
