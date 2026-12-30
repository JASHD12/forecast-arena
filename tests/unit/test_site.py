from datetime import UTC, datetime

from factories import forecast, question

from arena.clock import FixedClock
from arena.ledger import Ledger, layout
from arena.site.build import build_site, simple_markdown
from arena.site.linkcheck import check_site

CLOCK = FixedClock(datetime(2026, 11, 13, tzinfo=UTC))


def test_empty_ledger_builds_every_page(tmp_path) -> None:
    res = build_site(Ledger(tmp_path / "l"), tmp_path / "site", CLOCK, tmp_path / "none")
    assert res.pages == [
        "404.html",
        "about.html",
        "api.html",
        "ask.html",
        "audit.html",
        "aws.html",
        "backtests.html",
        "calibration.html",
        "case-study.html",
        "data.html",
        "de.html",
        "evals.html",
        "experiments.html",
        "findings.html",
        "for-ai-engineer.html",
        "for-data-scientist.html",
        "for-ml-engineer.html",
        "for-software-engineer.html",
        "forecasters/index.html",
        "guide.html",
        "imprint.html",
        "index.html",
        "lab.html",
        "leaderboard.html",
        "llm-engineering.html",
        "llm.html",
        "methods.html",
        "notes/agent-budget.html",
        "notes/how-many-days.html",
        "notes/index.html",
        "notes/ledger.html",
        "notes/no-look-ahead.html",
        "notes/serving.html",
        "notes/the-eval-that-caught-a-bug.html",
        "pages.html",
        "play.html",
        "privacy.html",
        "questions/index.html",
        "recruiters-ml.html",
        "recruiters-student.html",
        "recruiters.html",
        "stack.html",
        "status.html",
        "topics/index.html",
        "value.html",
    ]
    assert check_site(res.out_dir) == []
    for page in res.pages:
        text = (res.out_dir / page).read_text()
        assert "Deutscher Wetterdienst" in text and "European Central Bank" in text
        assert "Research project, not advice" in text
        assert "Bundesnetzagentur | SMARD.de" in text
        assert "Rehearsal" in text
        assert 'name="viewport"' in text
        # every page loads the one self-hosted script (T137); the chat page adds its own (T313)
        assert 'static/app.js" defer></script>' in text
        assert ("static/chat.js" in text) == (page == "ask.html")
    css = (res.out_dir / "static" / "style.css").read_text()
    assert "prefers-color-scheme: dark" in css


def test_home_shows_questions_and_forecasts(tmp_path) -> None:
    led = Ledger(tmp_path / "l")
    q = question()
    led.append(layout.questions_path(q.batch_date), [q])
    led.append(layout.forecasts_path(q.batch_date), [forecast(q, "base_rate", 0.61)])
    res = build_site(led, tmp_path / "site", CLOCK, tmp_path / "none")
    home = (res.out_dir / "index.html").read_text()
    import html as _html
    import re as _re

    from arena.naming import plain_title

    assert "Base rate <strong>61%</strong>" in home  # the card line (T582)
    assert _html.escape(plain_title(q)) in home
    text = (res.out_dir / "questions" / f"{q.question_id}.html").read_text()
    text = _re.sub(r'<span class="nw">(.*?)</span>', r"\1", text)  # dates are wrapped to not break
    assert "Exact question:" in text
    assert _html.escape(q.text) in text and _html.escape(q.resolution_rule) in text


def test_home_explains_questions_that_have_no_forecasts_yet(tmp_path) -> None:
    """Evening batch: questions exist, the morning run has not written forecasts yet."""
    led = Ledger(tmp_path / "l")
    q = question()
    led.append(layout.questions_path(q.batch_date), [q])
    res = build_site(led, tmp_path / "site", CLOCK, tmp_path / "none")
    home = (res.out_dir / "index.html").read_text()
    assert "No forecaster has answered yet." in home
    assert "published last evening" in home and "Forecasts appear after the morning run." in home
    assert "did not answer this one" not in home
    # once any forecast exists the usual bars come back
    led.append(layout.forecasts_path(q.batch_date), [forecast(q, "base_rate", 0.61)])
    home = (
        build_site(led, tmp_path / "site2", CLOCK, tmp_path / "none").out_dir / "index.html"
    ).read_text()
    assert "No forecaster has answered yet." not in home and "<strong>61%</strong>" in home


def test_about_from_site_content_is_escaped(tmp_path) -> None:
    content = tmp_path / "content"
    content.mkdir()
    (content / "about.md").write_text("# Me\n\nHello <script>x</script> [site](https://e.org)")
    res = build_site(Ledger(tmp_path / "l"), tmp_path / "site", CLOCK, content)
    about = (res.out_dir / "case-study.html").read_text()
    assert "&lt;script&gt;" in about and '<a href="https://e.org">site</a>' in about
    assert "<script>" not in about


def test_link_check_finds_broken_links(tmp_path) -> None:
    (tmp_path / "index.html").write_text('<a href="missing.html">x</a><a href="#nope">y</a>')
    errors = check_site(tmp_path)
    assert len(errors) == 2


def test_public_addresses_reach_pages_with_quoted_names(tmp_path) -> None:
    """T618: a title with "&" is stored as %26 in the file name; its address quotes that again."""
    led = Ledger(tmp_path / "l")
    q = question(entity="enwiki.Simon_%26_Garfunkel")
    led.append(layout.questions_path(q.batch_date), [q])
    out = build_site(led, tmp_path / "site", CLOCK, tmp_path / "none").out_dir
    page = out / "questions" / f"{q.question_id}.html"
    assert "%26" in page.name and check_site(out) == []
    address = f"questions/{q.question_id.replace('%', '%25')}.html"
    sitemap = (out / "sitemap.xml").read_text()
    assert f"{address}</loc>" in sitemap and "Garfunkel" in sitemap
    html = page.read_text()
    assert html.count(address) >= 2  # canonical and og:url
    # the check finds both kinds of mistake
    (out / "sitemap.xml").write_text(sitemap.replace("%2526", "%26"))
    page.write_text(html.replace("%2526", "%26"))
    errors = check_site(out)
    assert any(e.startswith("sitemap.xml: no page at") for e in errors)
    assert sum("its address leads elsewhere" in e for e in errors) == 2


def test_simple_markdown() -> None:
    assert str(simple_markdown("## Title\n\npara")) == "<h3>Title</h3>\n<p>para</p>"


def test_question_pages_rationales_and_changelog(tmp_path) -> None:
    from arena.models import Forecast

    led = Ledger(tmp_path / "l")
    q = question(entity="dewiki.Salpeters%C3%A4ure")
    led.append(layout.questions_path(q.batch_date), [q])
    f = forecast(q, "llm_plain", 0.3)
    f = Forecast(**{**f.model_dump(), "rationale": "Short reason."})
    led.append(layout.forecasts_path(q.batch_date), [f])
    res = build_site(led, tmp_path / "site", CLOCK, tmp_path / "none")
    assert check_site(res.out_dir) == []
    page = (res.out_dir / "questions" / f"{q.question_id}.html").read_text()
    assert "Short reason." in page and "AI-generated" in page
    assert "llm_plain" in (res.out_dir / "methods.html").read_text()


def test_experiments_page_lists_weekly_runs(tmp_path) -> None:
    from pathlib import Path

    led = Ledger(tmp_path / "l")
    fx = Path(__file__).parents[1] / "fixtures" / "weekly" / "2026-11-10-summary.json"
    led.write_raw("models/weekly/2026-11-10-summary.json", fx.read_bytes())
    res = build_site(led, tmp_path / "site", CLOCK, tmp_path / "none")
    page = (res.out_dir / "experiments.html").read_text()
    assert "2026-11-10" in page and "power" in page and "first model" in page
    assert 'href="experiments.html"' in (res.out_dir / "status.html").read_text()
    assert check_site(res.out_dir) == []


def test_data_dictionary_documents_every_exported_column() -> None:
    from arena.analytics.sql import COLUMN_DOCS, TABLES, column_types

    types = column_types()
    assert set(COLUMN_DOCS) == set(TABLES)
    for table in TABLES:
        assert set(COLUMN_DOCS[table]) == set(types[table]), table
        assert all(len(v) > 10 for v in COLUMN_DOCS[table].values())


def test_home_does_not_count_a_retired_forecaster_as_missing(tmp_path) -> None:
    from datetime import timedelta

    led = Ledger(tmp_path / "l")
    q1 = question()
    q2 = question(batch=q1.batch_date + timedelta(days=1))
    led.append(layout.questions_path(q1.batch_date), [q1])
    led.append(
        layout.forecasts_path(q1.batch_date),
        [forecast(q1, "base_rate", 0.6), forecast(q1, "llm_plain", 0.3)],
    )
    led.append(layout.questions_path(q2.batch_date), [q2])
    led.append(layout.forecasts_path(q2.batch_date), [forecast(q2, "base_rate", 0.55)])
    clock = FixedClock(datetime(2026, 11, 14, tzinfo=UTC))
    home = (
        build_site(led, tmp_path / "site", clock, tmp_path / "none").out_dir / "index.html"
    ).read_text()
    assert "<strong>55%</strong>" in home
    assert "did not answer this one" not in home  # llm_plain is retired, not missing


def test_question_page_shows_extreme_answers_as_bounds_not_as_certainty(tmp_path) -> None:
    """Scoring clips to [0.01, 0.99]; a raw 100% must not read as certainty (T403)."""
    led = Ledger(tmp_path / "l")
    q = question()
    led.append(layout.questions_path(q.batch_date), [q])
    led.append(
        layout.forecasts_path(q.batch_date),
        [forecast(q, "base_rate", 1.0), forecast(q, "llm_context", 0.0), forecast(q, "ml", 0.61)],
    )
    res = build_site(led, tmp_path / "site", CLOCK, tmp_path / "none")
    page = (res.out_dir / "questions" / f"{q.question_id}.html").read_text()
    assert "&gt;99%" in page and "&lt;1%" in page and "61%" in page
    assert ">100%<" not in page


def test_ask_page_has_the_cloud_opt_in_only_when_an_https_endpoint_is_configured(tmp_path) -> None:
    def ask(url, name):
        res = build_site(
            Ledger(tmp_path / name / "l"),
            tmp_path / name / "s",
            CLOCK,
            tmp_path / "none",
            ask_api_url=url,
        )
        return (res.out_dir / "ask.html").read_text(), res.out_dir

    off, _ = ask(None, "off")
    assert "ask-cloud" not in off and "chat-cloud.js" not in off and "unless you tick" not in off
    insecure, _ = ask("http://example.com/ask", "http")
    assert "ask-cloud" not in insecure and "http://example.com" not in insecure
    on, out = ask("https://abc.execute-api.eu-north-1.amazonaws.com/ask", "on")
    assert 'id="ask-cloud-consent"' in on and "chat-cloud.js" in on and "unless you tick" in on
    assert "connect-src 'self' https://abc.execute-api.eu-north-1.amazonaws.com " in on
    js = (out / "static" / "chat-cloud.js").read_text()
    assert "consent: true" in js and "credentials: 'omit'" in js and "innerHTML" not in js


def test_privacy_page_describes_the_cloud_answer_only_when_it_exists(tmp_path) -> None:
    def priv(url, name):
        res = build_site(
            Ledger(tmp_path / name / "l"),
            tmp_path / name / "s",
            CLOCK,
            tmp_path / "none",
            ask_api_url=url,
        )
        return (res.out_dir / "privacy.html").read_text()

    assert "Optional cloud answer" not in priv(None, "a") and "never sent anywhere" in priv(
        None, "b"
    )
    on = priv("https://x.example.eu/ask", "c")
    assert (
        "Optional cloud answer" in on and "Art. 6(1)(a)" in on and "never sent anywhere" not in on
    )


def test_link_check_tells_values_for_a_script_from_element_ids(tmp_path) -> None:
    """T620: `#q=…` names no element; a plain `#…` still must."""
    (tmp_path / "a.html").write_text(
        '<a href="b.html#q=rain&amp;state=open">x</a><a href="b.html#gone">y</a>'
        '<a href="c.html#q=rain">z</a>'
    )
    (tmp_path / "b.html").write_text('<h2 id="here">b</h2>')
    assert check_site(tmp_path) == [
        "a.html: missing anchor b.html#gone",
        "a.html: broken link c.html#q=rain",
    ]
