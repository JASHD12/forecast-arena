"""'For recruiters' page (T140): every technology named links to code CI runs."""

from datetime import UTC, datetime
from pathlib import Path

from arena.clock import FixedClock
from arena.ledger import Ledger
from arena.site.build import build_site
from arena.site.recruiters import PROOFS

ROOT = Path(__file__).resolve().parents[2]
#: Folders and files exercised by CI (make check, a11y, notebook, docker, kind, dbt, airflow).
CI_COVERED = (
    "src/arena",
    "tests",
    "notebooks",  # executed by `make notebook` in the CI a11y job
    "Makefile",
    "analytics/dbt",
    "infra/aws",  # terraform fmt and validate in the CI job `terraform`
    "site_ts",  # compiled and compared in the CI a11y job
    "tools/site-ts",
    "scripts",  # smoke_observability.sh runs in the CI job `observability`
    "apps/dashboard",
    "apps/hf_space",  # CI job `space` runs its handlers and MCP schema (T561)
    "tools/a11y",
    "examples/forecast-audit",  # CI job `forecast-audit` runs its self-check and report diff
    "Dockerfile",
    "deploy/k8s",
    "orchestration/airflow",
    ".github/workflows",
)


def _plain(html: str) -> str:
    """Page text without the no-break wrappers around dates."""
    return html.replace('<span class="nw">', "").replace("</span>", "")


def test_every_named_path_exists_and_is_run_by_ci() -> None:
    for skill, _, _, paths in PROOFS:
        assert paths, skill
        for p in paths:
            assert (ROOT / p).exists(), (skill, p)
            assert any(
                p == c or p.startswith(c + "/") or c.startswith(p + "/") for c in CI_COVERED
            ), (skill, p)


def test_page_links_resolve_and_placeholder_stays_private(tmp_path) -> None:
    clock = FixedClock(datetime(2026, 11, 13, tzinfo=UTC))
    res = build_site(Ledger(tmp_path / "l"), tmp_path / "site", clock, ROOT / "site_content")
    page = _plain((res.out_dir / "recruiters.html").read_text())
    stack = (res.out_dir / "stack.html").read_text()  # the proofs table (T577: no "More" menu)
    for _, _, link, _ in PROOFS:
        if link:
            assert (res.out_dir / link.split("#")[0]).exists(), link
            assert f'href="{link}"' in stack
    main = page.split('id="main"', 1)[1].split("<footer", 1)[0]  # "About me" is also a menu item
    assert "FILL IN" not in page and "About me" not in main  # H16 not done yet
    assert 'href="recruiters.html"' in (res.out_dir / "index.html").read_text()  # in the nav


def test_german_page_language_and_link(tmp_path) -> None:
    clock = FixedClock(datetime(2026, 11, 13, tzinfo=UTC))
    res = build_site(Ledger(tmp_path / "l"), tmp_path / "site", clock)
    de = (res.out_dir / "de.html").read_text()
    assert '<html lang="de">' in de and "Forschungsprojekt, keine Beratung" in de
    assert '<header class="site-header" lang="en">' in de  # the shared English chrome
    home = (res.out_dir / "index.html").read_text()
    assert '<html lang="en">' in home and 'hreflang="de"' in home


def test_role_cards_link_to_real_pages_and_code(tmp_path) -> None:
    """P2: every role-card link resolves in the built site or in the repository."""
    from arena.site.recruiters import ROLE_PATHS

    clock = FixedClock(datetime(2026, 11, 13, tzinfo=UTC))
    res = build_site(Ledger(tmp_path / "l"), tmp_path / "site", clock, ROOT / "site_content")
    page = "".join(  # T580: the seven role cards live on the four role pages
        (res.out_dir / name).read_text()
        for name in (
            "for-ai-engineer.html",
            "for-ml-engineer.html",
            "for-data-scientist.html",
            "for-software-engineer.html",
        )
    )
    page = page.replace('<span class="nw">', "").replace("</span>", "")
    assert len(ROLE_PATHS) == 7
    for role, _, links in ROLE_PATHS:
        assert role in page and len(links) >= 2
        for _, target, is_repo in links:
            if is_repo:
                assert (ROOT / target).is_file(), target
                assert any(target.startswith(c + "/") for c in CI_COVERED), target
            else:
                assert (res.out_dir / target.split("#")[0]).exists(), target
                assert f'href="{target}"' in page


def test_first_screen_result_comes_from_the_model_card(tmp_path) -> None:
    """P1: kicker, headline, a generated result and a button; no personal facts shown yet."""
    from arena.site.cards_page import headline_backtest

    bt = headline_backtest(ROOT / "docs" / "models")
    assert bt is not None
    ml = {f: v for f, v, _ in bt["rows"]}
    clock = FixedClock(datetime(2026, 11, 13, tzinfo=UTC))
    res = build_site(
        Ledger(tmp_path / "l"),
        tmp_path / "site",
        clock,
        ROOT / "site_content",
        models_dir=ROOT / "docs" / "models",
    )
    page = _plain((res.out_dir / "recruiters.html").read_text())
    assert "I build forecasting systems and test them honestly." in page
    assert f"Brier {ml['ml']} vs {ml['persistence']} over {bt['days']} backtest days" in page
    vp = bt["vs_persistence"]
    assert f"paired difference {vp['diff']} {vp['interval']}, excludes zero" in page
    assert "Werkstudent" not in page and "Jashdeep Singh · ML / AI engineer" in page  # T543
    student = _plain((res.out_dir / "recruiters-student.html").read_text())
    assert "Werkstudent AI / Machine Learning / Data Science" in student
    assert "Download CV" not in page and "LinkedIn" not in page  # H16 facts absent: omitted


def test_owner_facts_are_shown_only_when_valid(tmp_path) -> None:
    """P1: facts from recruiter_facts.json appear; drafts, empty values and unsafe links do not."""
    import json

    from arena.site.recruiters import load_facts

    assert load_facts(None) == {} and load_facts(tmp_path) == {}
    (tmp_path / "recruiter_facts.json").write_text(
        json.dumps(
            {
                "city": "Berlin",
                "availability": "20 h/week from 2027-01-04",
                "linkedin": "javascript:alert(1)",
                "cv_url": "https://example.org/cv.pdf",
                "email": "[FILL IN]",
                "languages": " ",
            }
        )
    )
    facts = load_facts(tmp_path)
    assert facts == {
        "city": "Berlin",
        "availability": "20 h/week from 2027-01-04",
        "cv_url": "https://example.org/cv.pdf",
    }
    content = tmp_path / "c"
    content.mkdir()
    (content / "recruiter_facts.json").write_text((tmp_path / "recruiter_facts.json").read_text())
    clock = FixedClock(datetime(2026, 11, 13, tzinfo=UTC))
    res = build_site(Ledger(tmp_path / "l"), tmp_path / "site", clock, content)
    page = _plain((res.out_dir / "recruiters.html").read_text())
    assert "· Berlin · 20 h/week from 2027-01-04" in page
    assert 'href="https://example.org/cv.pdf">Download CV (PDF)' in page
    assert "javascript:" not in page


def test_experienced_page_leads_with_work_experience_and_owner_facts(tmp_path: Path) -> None:
    """T543: the default page shows the owner's CV experience before the project, the facts an
    experienced-hire screen asks for only when filled, and the authorship counts."""
    import json

    from arena.site.recruiters import load_experience

    assert load_experience(None) is None and load_experience(tmp_path) is None
    content = tmp_path / "c"
    content.mkdir()
    (content / "profile_cv.md").write_text(
        "Engineer with three years.\n\n## Work experience\n\n"
        "**Software Engineer, Example Co** · India · Jan 2025 – Sep 2026\n"
        "- Built a thing.\n- Ran it.\n\n## Skills\n\n- Python\n",
        encoding="utf-8",
    )
    exp = load_experience(content)
    assert exp == {
        "summary": "Engineer with three years.",
        "jobs": [
            {
                "title": "Software Engineer, Example Co",
                "meta": "India · Jan 2025 – Sep 2026",
                "bullets": ["Built a thing.", "Ran it."],
            }
        ],
    }
    (content / "recruiter_facts.json").write_text(
        json.dumps({"target_role": "Machine learning engineer", "notice_period": "[FILL IN]"})
    )
    clock = FixedClock(datetime(2026, 11, 13, tzinfo=UTC))
    res = build_site(Ledger(tmp_path / "l"), tmp_path / "site", clock, content)
    page = _plain((res.out_dir / "recruiters.html").read_text())
    assert "Jashdeep Singh · Machine learning engineer" in page
    assert page.index("Work experience") > page.index("Where to look for your role")
    assert "Software Engineer, Example Co" in page and "Built a thing." in page
    assert "Notice period" not in page  # a draft value is never shown
    assert "How this was built" in page and "HOW_THIS_WAS_BUILT.md" in page
    assert 'href="recruiters-student.html"' in page
    student = _plain((res.out_dir / "recruiters-student.html").read_text())
    assert "Work experience" not in student and "Working-student version" not in student


def test_about_me_first_screen_has_contact_tiles_and_a_diagram(tmp_path) -> None:
    """T579: name, role, the CV sentence, contact and code buttons, three generated tiles and a
    system diagram, all inside the hero; the contact button comes before the tiles."""
    clock = FixedClock(datetime(2026, 11, 13, tzinfo=UTC))
    res = build_site(
        Ledger(tmp_path / "l"),
        tmp_path / "site",
        clock,
        ROOT / "site_content",
        evals_dir=ROOT / "evals" / "results",
    )
    page = (res.out_dir / "recruiters.html").read_text()
    hero = page.split('<section class="hero recruiter-hero">', 1)[1].split("</section>", 1)[0]
    assert "ML / AI engineer" in hero and "three years" in hero
    assert hero.index("Contact by email") < hero.index('class="me-tiles"')
    assert hero.count('<li><a href="') == 3 and 'class="me-flow"' in hero
    assert 'href="https://github.com/' in hero


def test_role_pages_rows_resolve(tmp_path) -> None:
    """T580: every row of a role table has a number, a page link and a code link that resolve."""
    import re

    from arena.site.pages.roles import ROLES

    clock = FixedClock(datetime(2026, 11, 13, tzinfo=UTC))
    res = build_site(
        Ledger(tmp_path / "l"),
        tmp_path / "site",
        clock,
        ROOT / "site_content",
        evals_dir=ROOT / "evals" / "results",
    )
    for role in ROLES:
        page = (res.out_dir / role.href).read_text()
        body = page.split("<tbody", 1)[1].split("</tbody>", 1)[0]
        rows = re.findall(r"<tr\b[^>]*>(.*?)</tr>", body, re.S)
        assert len(rows) >= 4, role.href
        for row in rows:
            cells = re.findall(r"<td\b[^>]*>(.*?)</td>", row, re.S)
            assert re.search(r"\d", cells[1]), (role.href, cells[1])
            page_link = re.search(r'<a href="([^"]+)">Page</a>', row).group(1)
            assert (res.out_dir / page_link.split("#")[0]).exists(), page_link
            code = re.search(r'/(?:blob|tree)/main/([^"]+)">Code</a>', row).group(1)
            assert (ROOT / code).exists(), code
        assert page.count('href="notes/') >= 2  # two deep dives
    me = (res.out_dir / "recruiters.html").read_text()
    for role in ROLES:
        assert f'href="{role.href}"' in me
