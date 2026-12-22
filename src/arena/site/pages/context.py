"""Everything the pages share, computed once per build (T576).

`SiteContext.load` reads the ledger, scores it and splits the record into the official
part and the rehearsal days. Page modules only read from it.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any, TypeVar

from markupsafe import Markup

from arena.clock import Clock
from arena.config import DEFAULT_REPO_URL, DEFAULT_SITE_URL
from arena.hub.links import hub_links
from arena.ledger import Ledger
from arena.ledger.meta import official_start
from arena.ledger.verify import VerifyReport, verify
from arena.models import Question
from arena.naming import domain_name, forecaster_name, plain_title
from arena.ops.official import STREAK, update_official_start
from arena.scoring.boards import Board, all_boards, official, settling_rule
from arena.scoring.core import Record, Scored, load
from arena.site import seo
from arena.site.aws_page import load_page as load_aws_page
from arena.site.content import ATTRIBUTIONS, NAV, PLACEHOLDER
from arena.site.forecast_audit import load_case
from arena.site.llm_engineering import load_page as load_llm_page
from arena.site.participation import participants
from arena.site.recruiters import load_facts
from arena.site.shaping import _rows, phase_line, question_href, simple_markdown
from arena.site.value_page import load_page as load_value_page

REPO_ROOT = Path(__file__).resolve().parents[4]

START_RULE = (
    "The official record starts after five clean days in a row, and not before a start date "
    "the owner fixes in advance; until then results are shown but don't count "
    "towards headline scores."
)

# The values of a page: a typed dict for the main pages (pages/data.py), plain elsewhere.
Pages = dict[str, tuple[str, Mapping[str, Any]]]
T = TypeVar("T")


@dataclass(frozen=True)
class SiteSettings:
    """The options of one build (the keyword arguments of `build_site`)."""

    content_dir: Path | None = None
    site_url: str = DEFAULT_SITE_URL
    llm_token_cap: int | None = None
    evals_dir: Path | None = None
    golden_path: Path | None = None
    models_dir: Path | None = None
    dashboard_url: str | None = None
    marts_dir: Path | None = None
    official_not_before: date | None = None
    audit_dir: Path | None = None
    ask_api_url: str | None = None
    #: T567: Hugging Face namespace to link to; set only when the owner switched the links on.
    hf_namespace: str | None = None


@dataclass
class SiteContext:
    """Ledger views, scored records, page switches and the template values every page gets."""

    ledger: Ledger
    clock: Clock
    settings: SiteSettings
    rec: Record
    rep: VerifyReport
    by_batch: dict[date, list[Question]]
    batches: list[date]
    start_s: str | None
    decision: Any
    start: date | None
    off: list[Scored]
    rehearsal: list[Scored]
    domains: list[str]
    headline: list[Board]
    rehearsal_boards: list[Board]
    audit_case: dict[str, Any] | None
    llm_page: dict[str, Any] | None
    aws_page: dict[str, Any] | None
    value_page: dict[str, Any] | None
    common: dict[str, Any] = field(default_factory=dict)
    _memo: dict[str, Any] = field(default_factory=dict)

    def memo(self, key: str, compute: Callable[[], T]) -> T:
        """`compute()` once per build; later calls with the same key get the same value."""
        if key not in self._memo:
            self._memo[key] = compute()
        value: T = self._memo[key]
        return value

    @property
    def latest_b(self) -> date | None:
        """The newest question batch."""
        return self.batches[-1] if self.batches else None

    @property
    def answered_b(self) -> date | None:
        """The newest batch that has forecasts (T616), else the newest batch.

        Questions are published the evening before and answered after midnight UTC, so for
        some hours of every day the newest batch has no forecasts yet."""

        def newest() -> date | None:
            questions = self.rec.questions
            days = {
                questions[f.question_id].batch_date
                for f in self.rec.forecasts
                if f.question_id in questions
            }
            return max(days) if days else self.latest_b

        return self.memo("answered_b", newest)

    @property
    def prev_b(self) -> date | None:
        """The batch before `answered_b`."""
        earlier = [b for b in self.batches if self.answered_b is not None and b < self.answered_b]
        return earlier[-1] if earlier else None

    def rows_of(self, batch: date | None) -> list[dict[str, Any]]:
        """The display rows of one batch, ordered by question id."""
        if batch is None:
            return []
        questions = sorted(self.by_batch[batch], key=lambda q: q.question_id)
        return _rows(questions, self.rec, self.clock.now())[0]

    @property
    def off_days(self) -> int:
        """Days in the official record."""
        return len({s.batch_date for s in self.off})

    @property
    def scored_view(self) -> list[Scored]:
        """The official record once it has started, else the rehearsal days."""
        return self.off if self.off else self.rehearsal

    @property
    def boards(self) -> list[Board]:
        """Headline boards once the official record has started, else the rehearsal boards."""
        return self.headline if self.off else self.rehearsal_boards

    @property
    def scope(self) -> str:
        """What `scored_view` is, in words."""
        return "official record" if self.off else "rehearsal days"

    @property
    def content(self) -> Path:
        """The owner's content folder."""
        return self.settings.content_dir or Path("site_content")

    def read_content(self, name: str) -> Markup | None:
        """An owner text as HTML, or None when it is missing or still a draft."""
        path = self.content / name
        if not path.is_file():
            return None
        text = path.read_text(encoding="utf-8")
        if PLACEHOLDER in text:  # an unfinished draft is never published
            return None
        return simple_markdown(text)

    @classmethod
    def load(cls, ledger: Ledger, clock: Clock, settings: SiteSettings) -> SiteContext:
        """Read and score the ledger once for the whole build."""
        rec = load(ledger)
        by_batch: dict[date, list[Question]] = {}
        for q in rec.questions.values():
            by_batch.setdefault(q.batch_date, []).append(q)
        batches = sorted(by_batch)

        start_s = official_start(ledger)
        start = date.fromisoformat(start_s) if start_s else None
        off = official(rec.scored, start)
        domains = sorted({q.domain for q in rec.questions.values()})
        off_days = len({s.batch_date for s in off})
        ctx = cls(
            ledger=ledger,
            clock=clock,
            settings=settings,
            rec=rec,
            rep=verify(ledger),
            by_batch=by_batch,
            batches=batches,
            start_s=start_s,
            decision=update_official_start(
                ledger, clock.now(), settings.official_not_before, write=False
            ),
            start=start,
            off=off,
            rehearsal=[s for s in rec.scored if start is None or s.batch_date < start],
            domains=domains,
            headline=all_boards(off, domains, off_days, settling_rule(rec.scored, start)),
            rehearsal_boards=[],
            audit_case=load_case(settings.audit_dir),
            llm_page=load_llm_page(settings.evals_dir, None),
            aws_page=load_aws_page(),
            value_page=load_value_page(),
        )
        ctx.rehearsal_boards = all_boards(ctx.rehearsal, domains)
        ctx.common = ctx._common()
        return ctx

    def head(self, path: str, page: str | None = None) -> dict[str, Any]:
        """The shared values plus the head of one page (T577): its menu group, description,
        canonical address and structured data. `page` is the menu page when it differs."""
        page = page or path
        site_url = self.common["site_url"]
        return {
            **self.common,
            "root": "../" * path.count("/"),
            "page": page,
            "group": seo.group_of(page),
            "description": seo.description(path),
            "canonical": seo.canonical(site_url, path),
            "structured": seo.structured(path, site_url, self.common["repo_url"], self.facts),
        }

    @property
    def facts(self) -> dict[str, str]:
        """The owner's confirmed facts (`site_content/recruiter_facts.json`)."""
        return self.memo("facts", lambda: load_facts(self.content))

    def phase(self) -> str:
        """The sentence about where the official start stands."""
        return phase_line(self.decision, STREAK, self.settings.official_not_before, START_RULE)

    def _common(self) -> dict[str, Any]:
        rec, now = self.rec, self.clock.now()
        return {
            "nav": NAV,
            "llm_page_available": self.llm_page is not None,
            "has_aws_page": self.aws_page is not None,
            "has_value_page": self.value_page is not None,
            "root": "",
            "attributions": ATTRIBUTIONS,
            "built_at": now.strftime("%Y-%m-%d %H:%M UTC"),
            "official_start": self.start_s,
            "start_rule": self.phase(),
            "qhref": question_href,
            "plain_title": plain_title,
            "fname": forecaster_name,
            "has_crypto": any(q.domain == "crypto" for q in rec.questions.values()),
            "dname": domain_name,
            "site_url": self.settings.site_url.rstrip("/") + "/",
            "repo_url": DEFAULT_REPO_URL,
            "dashboard_url": self.settings.dashboard_url,
            "hf_links": hub_links(self.settings.hf_namespace) if self.settings.hf_namespace else [],
            "participants": participants(rec),
        }
