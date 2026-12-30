"""Pages added on the owner's request (2026-11-12): guide, privacy, imprint, 404, feed,
topic filters, per-question scores, and the no-third-party-requests rule."""

import re
import xml.etree.ElementTree as ET
from datetime import UTC, datetime, timedelta
from html.parser import HTMLParser

from factories import B, forecast, question, skip

from arena.clock import FixedClock
from arena.ledger import Ledger, layout
from arena.models import Evidence, Resolution
from arena.site.build import build_site, question_scores

CLOCK = FixedClock(datetime(2026, 11, 13, tzinfo=UTC))


def _site(tmp_path, content=None):
    led = Ledger(tmp_path / "l")
    q = question()
    led.append(layout.questions_path(q.batch_date), [q])
    led.append(
        layout.forecasts_path(q.batch_date),
        [forecast(q, "base_rate", 0.61), forecast(q, "llm_context", 0.2)],
    )
    res = Resolution(
        question_id=q.question_id,
        outcome=0,
        observed_value=70.0,
        resolved_at=datetime(2026, 11, 14, 12, tzinfo=UTC),
        evidence=Evidence(
            source_url="https://www.smard.de/x", snapshot_sha256="a" * 64, values_used={}
        ),
    )
    led.append(layout.resolutions_path(B), [res])
    return q, build_site(
        led,
        tmp_path / "site",
        CLOCK,
        content or tmp_path / "none",
        site_url="https://example.org/arena",
    )


class _Refs(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.loaded: list[str] = []
        self.scripts: list[tuple[str, str]] = []
        self.handlers: list[str] = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("script", "img", "iframe", "video", "audio", "source") and a.get("src"):
            self.loaded.append(a["src"])
        if tag == "link" and a.get("rel") in ("stylesheet", "icon", "preload") and a.get("href"):
            self.loaded.append(a["href"])
        if tag == "script":
            kind = "src" if a.get("src") else a.get("type", "inline")
            self.scripts.append((kind, a.get("src") or ""))
        self.handlers += [k for k in a if k.startswith("on")]


def test_new_pages_exist_and_are_linked_from_every_page(tmp_path) -> None:
    _, res = _site(tmp_path)
    for name in (
        "guide.html",
        "privacy.html",
        "imprint.html",
        "404.html",
        "feed.xml",
        "static/favicon.svg",
        "questions/topic-power.html",
    ):
        assert (res.out_dir / name).is_file(), name
    for page in res.out_dir.rglob("*.html"):
        text = page.read_text()
        assert 'imprint.html"' in text and 'privacy.html"' in text, page
        assert "AI disclosure" in text and "not advice" in text, page


def test_no_third_party_requests_scripts_only_self_hosted(tmp_path) -> None:
    """SPEC 11 amendment: one self-hosted script, data blocks only, no inline code or
    handlers, nothing from another origin, and a CSP on every page."""
    _, res = _site(tmp_path)
    for page in res.out_dir.rglob("*.html"):
        text = page.read_text()
        p = _Refs()
        p.feed(text)
        for ref in p.loaded:
            assert not re.match(r"^(https?:)?//", ref), f"{page} loads {ref}"
        for kind, src in p.scripts:
            assert kind in ("src", "application/json", "application/ld+json"), (
                f"inline script in {page}"
            )
            if kind == "src":
                assert src.endswith(
                    (
                        "static/app.js",
                        "static/portfolio.js",
                        "static/archive.js",
                        "static/chat.js",
                        "static/dist.js",
                        "static/play.js",
                        "static/record.js",
                        "static/run.js",
                        "static/what_if.js",
                        "static/chat-llm.js",
                        "static/charging.js",
                        "static/tsfm.js",
                        "static/tsfm-demo.js",
                        "static/explore.js",
                    )
                ), f"{page} loads script {src}"
        assert not p.handlers, f"inline event handlers {p.handlers} in {page}"
        assert "Content-Security-Policy" in text and "script-src 'self'" in text, page
    css = (res.out_dir / "static" / "style.css").read_text()
    assert "@import" not in css and "url(http" not in css and "fonts.g" not in css
    js = (res.out_dir / "static" / "app.js").read_text()
    for banned in (
        "fetch(",
        "XMLHttpRequest",
        "localStorage",
        "sessionStorage",
        "cookie",
        "indexedDB",
        "http://",
        "https://",
    ):
        assert banned not in js, banned
    # the chat script reads only the site's own data file: no storage, no cookies, no outside URL
    chat = (res.out_dir / "static" / "chat.js").read_text()
    for banned in ("XMLHttpRequest", "localStorage", "sessionStorage", "cookie", "indexedDB",
                   "http://", "https://"):  # fmt: skip
        assert banned not in chat, banned


def test_legal_pages_pending_until_owner_writes_them(tmp_path) -> None:
    _, res = _site(tmp_path)
    assert "Pending" in (res.out_dir / "imprint.html").read_text()
    privacy = (res.out_dir / "privacy.html").read_text()
    assert "Pending" in privacy and "GitHub Pages" in privacy and "IP address" in privacy
    content = tmp_path / "content"
    content.mkdir()
    (content / "imprint.md").write_text("# Provider\n\nJane Example, Somewhere 1")
    (content / "privacy.md").write_text("Controller: Jane Example")
    _, res2 = _site(tmp_path / "x", content)
    assert "Jane Example, Somewhere 1" in (res2.out_dir / "imprint.html").read_text()
    assert "Controller: Jane Example" in (res2.out_dir / "privacy.html").read_text()


def test_feed_is_valid_atom_with_absolute_links(tmp_path) -> None:
    _, res = _site(tmp_path)
    root = ET.fromstring((res.out_dir / "feed.xml").read_text())  # noqa: S314
    ns = {"a": "http://www.w3.org/2005/Atom"}
    entries = root.findall("a:entry", ns)
    assert len(entries) == 1
    assert root.find("a:link[@rel='self']", ns).get("href") == "https://example.org/arena/feed.xml"
    assert "https://example.org/arena/questions/" in entries[0].find("a:content", ns).text


def test_404_uses_absolute_base(tmp_path) -> None:
    _, res = _site(tmp_path)
    assert '<base href="https://example.org/arena/">' in (res.out_dir / "404.html").read_text()


def test_question_page_ranks_closest_first(tmp_path) -> None:
    q, res = _site(tmp_path)
    page = (res.out_dir / "questions" / f"{q.question_id}.html").read_text()
    assert "Who was closest?" in page and "NO" in page
    assert page.index("AI with data") < page.index("Base rate")  # 0.2 beats 0.61 on a NO
    rows = question_scores([forecast(q, "a", 0.9), forecast(q, "b", 0.1)], 1)
    assert [r["f"].forecaster_id for r in rows] == ["a", "b"]
    assert rows[0]["brier"] == (0.9 - 1) ** 2
    assert all(r["brier"] is None for r in question_scores([forecast(q, "a", 0.9)], None))


def test_stack_page_reads_versions_from_environment_and_ledger(tmp_path) -> None:
    from importlib.metadata import version

    from arena.site.build import live_versions

    _, res = _site(tmp_path)
    page = (res.out_dir / "stack.html").read_text()
    assert version("scikit-learn") in page and version("anthropic") in page
    assert "HistGradientBoostingRegressor" in page and "Running right now" in page

    from types import SimpleNamespace

    f = forecast(question(), "llm_context", 0.3).model_copy(
        update={"forecaster_version": "claude-opus-5-5|prompt-v1-abc"}
    )
    assert live_versions(SimpleNamespace(forecasts=[f], questions={f.question_id: question()})) == [
        {
            "id": "llm_context",
            "domain": "power",
            "version": "claude-opus-5-5|prompt-v1-abc",
            "model": "claude-opus-5-5",
        }
    ]


def test_home_race_spotlight_and_honest_ml_status(tmp_path) -> None:
    from types import SimpleNamespace

    from arena.site.build import featured_row, race_data
    from arena.site.charts import race_svg

    _, res = _site(tmp_path)
    home = (res.out_dir / "index.html").read_text()
    assert "Biggest disagreement in the latest batch" in home
    # honest ML status (T186): no ML forecasts in this ledger, so the hero does not claim one
    assert "a gradient-boosted ML model" not in home and "joining soon" not in home
    rows = [{"pn": {"a": 0.1, "b": 0.9}, "q": 1}, {"pn": {"a": 0.5, "b": 0.6}, "q": 2}]
    assert featured_row(rows)["q"] == 1 and featured_row([]) is None
    d = datetime(2026, 11, 1, tzinfo=UTC).date()
    sc = [
        SimpleNamespace(question_id=q, forecaster_id=f, batch_date=d, probability=p, outcome=1)
        for q in ("q1", "q2")
        for f, p in (("base_rate", 0.5), ("ml", 0.9))
    ] + [
        SimpleNamespace(
            question_id="q3", forecaster_id="ml", batch_date=d, probability=0.1, outcome=1
        )
    ]
    r = race_data(sc)
    assert r["n"] == 2  # q3 is not in the common set
    assert r["series"]["base_rate"] == [("2026-11-01", 0.25)]
    assert abs(r["series"]["ml"][0][1] - 0.01) < 1e-12
    # one day is too little for a chart: a note, not a picture (see test_race_chart for the chart)
    note = race_svg(r["series"], {"ml": "ML model"}, r["days"])
    assert "race chart appears after 7 days" in note and "<svg" not in note


def test_unfinished_legal_draft_is_never_published(tmp_path) -> None:
    from pathlib import Path

    content = tmp_path / "content"
    content.mkdir()
    repo = Path(__file__).parents[2]
    for name in ("imprint.md", "privacy.md"):
        draft = (repo / "docs" / "legal" / name).read_text()
        assert "[FILL IN" in draft
        (content / name).write_text(draft)
    _, res = _site(tmp_path / "x", content)
    assert "Pending" in (res.out_dir / "imprint.html").read_text()
    assert "FILL IN" not in (res.out_dir / "privacy.html").read_text()


def test_leaderboard_forest_and_about_architecture(tmp_path) -> None:
    from types import SimpleNamespace

    from arena.site.charts import forest_svg

    iv = SimpleNamespace(estimate=0.2, low=0.15, high=0.26)
    rows = [
        SimpleNamespace(forecaster_id="ml", n=40, brier=iv),
        SimpleNamespace(
            forecaster_id="base_rate", n=40, brier=SimpleNamespace(estimate=0.24, low=0.2, high=0.3)
        ),
    ]
    svg = forest_svg(rows, {"ml": "ML model", "base_rate": "Base rate"})
    assert svg.index("ML model") < svg.index("Base rate")  # best first
    assert "ML model: 0.200 (95% interval 0.150 to 0.260, n = 40)" in svg
    _, res = _site(tmp_path)
    about = (res.out_dir / "case-study.html").read_text()
    assert "Jashdeep Singh" in about and "As-of gateway" in about
    assert "As-of gateway" in (res.out_dir / "methods.html").read_text()


def test_chat_tier2_script_names_only_its_pinned_hosts(tmp_path) -> None:
    """Tier 2 (T316) is the only script that may name an outside URL, and only the pinned ones;
    the CSP that allows those hosts is on the chat page alone."""
    _, res = _site(tmp_path)
    llm = (res.out_dir / "static" / "chat-llm.js").read_text()
    urls = set(re.findall(r"https?://[^\s'\"]+", llm))
    assert urls == {"https://cdn.jsdelivr.net/npm/@mlc-ai/web-llm@0.2.87/lib/index.js"}
    assert "3bff4c55cd2f0200711517341babcebe7a91a8ef85b983420439fcf26835a674" in llm
    for banned in ("localStorage", "sessionStorage", "cookie", "XMLHttpRequest"):
        assert banned not in llm, banned
    for page in res.out_dir.rglob("*.html"):
        text = page.read_text()
        outside = "cdn.jsdelivr.net" in text.split("</head>")[0]
        assert outside == (page.name == "ask.html"), page


def test_empty_boards_are_one_sentence_and_methods_blanks_are_labelled(tmp_path) -> None:
    led = Ledger(tmp_path / "l")
    q = question()
    led.append(layout.questions_path(q.batch_date), [q])
    led.append(layout.forecasts_path(q.batch_date), [forecast(q, "base_rate", 0.61)])
    res = build_site(led, tmp_path / "site", CLOCK, tmp_path / "none")
    lb = re.sub(r"<[^>]+>", " ", (res.out_dir / "leaderboard.html").read_text())
    assert "0 questions on 0 days" not in lb
    assert "no question has resolved yet" in lb
    assert "Incomplete common set: no scored forecasts from" in lb  # the reason is kept
    methods = (res.out_dir / "methods.html").read_text()
    assert "<td></td>" not in methods and 'aria-label="not applicable"' in methods


def test_stack_page_describes_the_keyless_eu_aws_setup(tmp_path) -> None:
    _, res = _site(tmp_path)
    text = (res.out_dir / "stack.html").read_text()
    assert "OIDC" in text and "Stockholm" in text and "EU-only" in text and "lab arm" in text


def test_race_ignores_a_late_forecaster_outside_the_headline_group() -> None:
    """T570: an experimental forecaster that answers only the last day must not shorten the
    race (it used to empty the live home page chart)."""
    from datetime import date, timedelta
    from types import SimpleNamespace

    from arena.site.shaping import race_data

    d0 = date(2026, 11, 23)
    sc = [
        SimpleNamespace(
            question_id=f"q{i}",
            forecaster_id=f,
            batch_date=d0 + timedelta(days=i),
            probability=p,
            outcome=1,
        )
        for i in range(5)
        for f, p in (("base_rate", 0.5), ("ml", 0.8), ("llm_context", 0.7))
    ]
    late = SimpleNamespace(
        question_id="q4",
        forecaster_id="agent_new",
        batch_date=d0 + timedelta(days=4),
        probability=0.9,
        outcome=1,
    )
    r = race_data([*sc, late])
    assert r["n"] == 5 and len(r["days"]) == 5
    assert r["fids"] == ["base_rate", "llm_context", "ml"]
    assert race_data([*sc, late], group=None)["n"] == 1  # the old rule: one common question


def test_question_page_keeps_every_record_and_opens_with_the_headline_four(tmp_path) -> None:
    """T622: each probability once in the open part; everything recorded is still on the page."""
    led = Ledger(tmp_path / "l")
    q = question()
    fids = ["base_rate", "ml", "llm_context", "agent", "persistence", "ensemble", "llm_plain"]
    fs = [
        forecast(q, fid, 0.11 * (i + 1)).model_copy(
            update={
                "forecaster_version": f"version-{fid}",
                "created_at": q.lock_time - timedelta(minutes=10 + i),
                "meta": {"model_hash": "f" * 64} if fid == "ml" else {},
            }
        )
        for i, fid in enumerate(fids)
    ]
    led.append(layout.questions_path(B), [q])
    sk = skip(q, "agent_graph")
    led.append(layout.forecasts_path(B), [*fs, sk])
    out = build_site(led, tmp_path / "s", CLOCK, tmp_path / "none").out_dir
    page = (out / "questions" / f"{q.question_id}.html").read_text()
    text = " ".join(re.sub(r"<[^>]+>", "", page).split())
    for f in fs:
        assert f.forecaster_version in text and f"{f.probability:.3f}" in text
        assert f.created_at.strftime("%Y-%m-%d %H:%M:%S") in text
    assert "f" * 64 in text and sk.reason_code in text and sk.detail in text
    shown = re.sub(r"<details.*?</details>", "", page.split("<main", 1)[1], flags=re.S)
    shown = re.sub(r'style="[^"]*"', "", shown)
    for i in range(len(fids)):
        assert len(re.findall(rf"\b{11 * (i + 1)}%", shown)) == (1 if i < 4 else 0)
