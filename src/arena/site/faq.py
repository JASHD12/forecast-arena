"""Short answers to what visitors ask (T617): one list for the guide's FAQ and Ask the Arena.

Every number is filled in from the ledger or a committed result file when the site is built (I5);
an entry whose number does not exist in a build is left out. The wording is neutral ("the
project", never "I") because it stands beside the owner's name (H114)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from string import Formatter
from typing import Any

from arena.analytics.readout import WINDOWS
from arena.ops.jobs import LOCK as LOCK_TIME
from arena.scoring.core import counts
from arena.scoring.findings import findings
from arena.site.llm_obs import load_spans, totals, usage_rows
from arena.site.ops_status import missed_days
from arena.site.pages.context import REPO_ROOT, SiteContext
from arena.site.pages.hiring import authorship
from arena.site.pages.roles import numbers
from arena.site.seo import OWNER_NAME
from arena.site.shaping import live_versions

GROUPS = ("The project", "How it works", "Engineering", "Results", "This site")


@dataclass(frozen=True)
class Entry:
    """One question with other wordings, its answer and the page that shows more."""

    group: str
    question: str
    also: tuple[str, ...]
    answer: str
    href: str
    label: str

    @property
    def needs(self) -> set[str]:
        """The names of the values that the answer uses."""
        return {name for _, name, _, _ in Formatter().parse(self.answer) if name}


REPO = "{repo}"
QUALITY = REPO_ROOT / "docs" / "data" / "quality.json"
_PROJECT, _HOW, _ENG, _RESULTS, _SITE = GROUPS

ENTRIES: tuple[Entry, ...] = (
    Entry(
        _PROJECT, "What is this project about?",
        ("What is Forecast Arena?", "What does this project do?", "Explain the project",
         "What problem does it solve?", "Explain this website in simple words",
         "Give me a summary of the project"),
        "Every day the system publishes yes/no questions about tomorrow from live public data. "
        "Statistical baselines, a classical ML model and AI agents each publish a probability "
        "before the answer exists, and every forecast is scored in public. The research "
        "question: when does an AI agent beat a classical model at forecasting, and when not?",
        "guide.html", "Guide",
    ),
    Entry(
        _PROJECT, "Who built this?",
        ("Who made this site?", "Who is behind this project?", "Who is the author?",
         "Who developed Forecast Arena?", "Who runs it?"),
        "Forecast Arena is built and run by {owner}. The page about the owner shows their work "
        "experience, skills and what they contributed.",
        "recruiters.html", "About the owner",
    ),
    Entry(
        _PROJECT, "How can I contact the owner?",
        ("How do I contact the author?", "Is there an email address for the author?",
         "How can I reach you?", "How do I get in touch?",
         "Contact", "Can I hire you?"),
        "The page about the owner lists the ways to get in contact, and the imprint has the "
        "address.",
        "recruiters.html", "Contact",
    ),
    Entry(
        _PROJECT, "Did AI write the code?",
        ("How much of this was written by AI?", "Was this built with AI coding agents?",
         "What was the human's contribution?", "What did you do yourself?"),
        "AI coding agents wrote the code. {owner} wrote the specification, set the data cutoffs "
        "and evaluation rules, and merged {pull_requests} pull requests. Tests and CI enforce the "
        "integrity rules.",
        "recruiters.html#contribution", "The owner's contribution",
    ),
    Entry(
        _PROJECT, "Where is the source code?",
        ("Is it open source?", "Is the code public?", "GitHub repository",
         "Where can I read the code?",
         "Show me the code", "Can I see the repo?"),
        "The code, the tests and the whole public record are in one GitHub repository.",
        REPO, "Source code on GitHub",
    ),
    Entry(
        _PROJECT, "Can I take part?",
        ("Can I submit my own forecasts?", "Can humans play against the AI?"),
        "You can guess and compare yourself with the forecasters in the game. That is practice "
        "and not part of the record. A human panel on the same questions is planned.",
        "play.html", "Play",
    ),
    Entry(
        _HOW, "Why only yes/no questions?",
        ("Why are the questions binary?",),
        "They can be scored fairly and simply, and they make different kinds of forecasters "
        "directly comparable.",
        "methods.html", "Methods",
    ),
    Entry(
        _HOW, "How does the AI agent work?",
        ("How does the LLM agent work?", "What tools does the agent have?",
         "Explain the agent architecture", "What can the agent do?"),
        "The agent gets the question, its rule and the recent data. It may then call read-only "
        "tools, such as news headlines or a Wikipedia summary, and must return one probability "
        "with a short reason as JSON. Limits are set by the program, not by the prompt: at most "
        "{tool_calls} and a daily token cap. If it fails, a skip is recorded.",
        "llm-engineering.html", "LLM engineering",
    ),
    Entry(
        _HOW, "When do forecasts lock?",
        ("What time is the deadline for forecasts?", "When are the questions published?",
         "When are the forecasts made?"),
        "Every day at {lock} UTC. Questions are published the evening before, the forecasters "
        "answer after midnight UTC, and nothing can be added after the lock.",
        "status.html#daily-schedule-utc", "Daily schedule",
    ),
    Entry(
        _HOW, "How does scoring work?",
        ("How are forecasts scored?", "How is a forecaster scored?"),
        "Each answered question gives every forecaster a Brier score, the squared gap between its "
        "probability and the answer. The headline comparison uses only questions that all headline "
        "forecasters answered, with intervals that resample whole days.",
        "methods.html#scoring", "Scoring",
    ),
    Entry(
        _HOW, "How is data leakage prevented?",
        ("How do you avoid look-ahead bias?", "Can a forecaster see the future?",
         "Can the model see the answer?",

         "How do you make sure there is no data leakage?", "What is the as-of gateway?",
         "How do you prevent lookahead?"),
        "Every value carries the time it became public. Forecasters read data only through an "
        "as-of gateway that returns what was public at forecast time, and forecasts are sealed "
        "before the {lock} UTC lock. On the record: {late}.",
        "methods.html", "Methods",
    ),
    Entry(
        _HOW, "How do I know the forecasts were not changed afterwards?",
        ("Can I check that nothing was changed afterwards?", "Can the record be manipulated?",
         "How can I verify the forecasts?", "Is the ledger tamper proof?",
         "Could you secretly edit old forecasts?"),
        "Every question, forecast and answer is a file in an append-only ledger on a public git "
        "branch, and each day is sealed with a hash that includes the day before. Five commands "
        "re-check all of it on your own computer.",
        "guide.html#verify", "Check it yourself",
    ),
    Entry(
        _HOW, "What happens if a forecaster fails?",
        ("What happens if the LLM fails?", "What if the model returns invalid output?",
         "What happens when the API is down?", "How are errors handled?"),
        "The failure is recorded as a skip with a reason. Nobody fills in a 50% guess or a value "
        "from another model.",
        "status.html#skipped-forecasts", "Skipped forecasts",
    ),
    Entry(
        _HOW, "Why do you use the Brier score?",
        ("Why the Brier score?", "Why is the Brier score used for scoring?"),
        "The Brier score is a proper score: a forecaster gets the best expected result only by "
        "saying what it really believes. It is the squared gap between the probability and the "
        "answer, so lower is better and always saying 50% scores 0.25.",
        "guide.html#brier", "What is the Brier score?",
    ),
    Entry(
        _HOW, "Why are there no stock-price questions?",
        ("Why do you not forecast the stock market?",),
        "Stock and index prices are licensed data; no free source was found whose terms allow "
        "publishing them here. Daily predictions about named shares could also fall under EU "
        "rules for investment recommendations.",
        "methods.html#limits", "Limits",
    ),
    Entry(
        _ENG, "What is the tech stack?",
        ("Which technologies are used?", "Which programming language and libraries do you use?",
         "What frameworks does it use?", "What is it built with?", "Which cloud do you use?",
         "What database do you use?"),
        "Python with scikit-learn and LightGBM for the classical models, Claude and small open "
        "models for the AI forecasters, DuckDB and Parquet for the data, and TypeScript for this "
        "site. GitHub Actions runs every job and GitHub Pages serves the static site.",
        "stack.html", "Tech stack",
    ),
    Entry(
        _ENG, "Which LLM do you use?",
        ("Which language model does the agent use?", "Do you use GPT or Claude?",
         "What model is behind the AI forecasters?"),
        "The AI forecasters use Claude, a commercial model by Anthropic; the agent's current "
        "version runs on {agent_model}. Small open models take part as experiments. The model is "
        "part of each forecaster's version, so a change is visible.",
        "methods.html#version-changelog", "Version changelog",
    ),
    Entry(
        _ENG, "What does it cost to run?",
        ("How much does this cost?", "What are the LLM costs?", "How expensive is it?",
         "What is the budget?", "How expensive are the LLM calls?",
         "How much do the LLM calls cost?"),
        "The language models have cost about US${llm_cost} at list prices so far, for "
        "{llm_calls} calls. Daily caps are checked before every call, and reaching one is a "
        "recorded skip. The jobs run on GitHub Actions and the site is static, so there is no "
        "server to pay for.",
        "llm.html", "LLM usage and cost",
    ),
    Entry(
        _ENG, "How is it tested?",
        ("What tests are there?", "How do you test the pipeline?",
         "Do you have CI?", "How do you ensure code quality?",
         "What is the test coverage?", "Do you have unit tests?"),
        "Every push runs linting, strict type checks on the whole package, {tests} test functions "
        "and an offline end-to-end run of the whole pipeline. The daily jobs run only code that "
        "passed.",
        "for-software-engineer.html", "For software engineers",
    ),
    Entry(
        _ENG, "How do you monitor it in production?",
        ("How is the system monitored?", "How do you know when something breaks?",
         "Is this production ready?",
         "What monitoring and alerting is there?",
         "How do you detect model drift?", "What happens when a job fails?"),
        "The jobs write health checks, for example on the sealed batch, the sources, the budgets "
        "and the data contracts, and a failed check opens an incident issue. The status page shows "
        "them with the skips and the health of each model.",
        "status.html", "System status",
    ),
    Entry(
        _ENG, "Do you retrain the models?",
        ("How often are the models retrained?", "Do you do continuous training?",
         "How is a new model deployed?"),
        "Yes. A weekly job retrains classical models and tests them on past days next to the "
        "current ones. A new version takes over only if a rule written in advance is met; "
        "{weekly_runs}.",
        "stack.html#mlops", "MLOps",
    ),
    Entry(
        _ENG, "Is there an API?",
        ("Do you have a REST API?", "Can I get the forecasts as JSON?"),
        "Yes. The site publishes its questions, forecasts and leaderboard as static JSON files "
        "with a schema: free, without a key.",
        "api.html", "JSON API",
    ),
    Entry(
        _ENG, "Can I download the data?",
        ("Where can I download the dataset?", "Is there a CSV export?",
         "Is the data open?", "How do I get the raw data?"),
        "Yes. The whole record is available as Parquet and SQLite files, and you can query it "
        "with SQL in the browser.",
        "data.html", "Open data",
    ),
    Entry(
        _ENG, "Does it have an MCP server?",
        ("Can I connect my AI client?", "Do you support MCP or A2A?",
         "Is there a Model Context Protocol server?"),
        "Yes. A read-only MCP server gives an AI client the questions, forecasts and "
        "leaderboard, and an A2A agent answers questions about the record.",
        "stack.html#agent-interfaces-mcp-and-a2a", "Agent interfaces",
    ),
    Entry(
        _RESULTS, "Does the AI agent beat the ML model?",
        ("Is the LLM better than the classical model?", "Do AI agents beat machine learning?",
         "Which is better, the agent or ML?", "What is the main result?",
         "What did you find out?"),
        "Two hypotheses were written down before any data existed. Electricity and weather, ML "
        "beats every AI forecaster: {h1}. Wikipedia attention, the agent beats ML: {h2}. A "
        "difference is called real only when its 95% interval excludes zero.",
        "findings.html", "Findings",
    ),
    Entry(
        _RESULTS, "When is the first read-out?",
        ("When will there be results?", "When will the results be final?",
         "How long until we know?",
         "When will the hypotheses be judged?"),
        "The first read-out uses the first {r1} official days and the second one {r2}. So far "
        "{official_days} official days are answered.",
        "findings.html", "Findings",
    ),
    Entry(
        _RESULTS, 'Why does it say "too early to tell"?',
        ("What does too early to tell mean?", "Why are there no conclusions yet?"),
        "Differences between forecasters are only called real when a 95% interval excludes zero, "
        "which needs at least {r1} official days. Until then the honest answer is that nobody "
        "knows yet.",
        "findings.html", "Findings",
    ),
    Entry(
        _RESULTS, "What went wrong so far?",
        ("What problems did you have?", "What was the biggest failure?",
         "What were the failures?", "Did anything break?",
         "Which incidents were there?", "What mistakes were made?"),
        "{missed} In total, {skipped} forecasts were skipped, each with a recorded reason, and "
        "{voided} questions were voided.",
        "status.html#missed-title", "Missed days",
    ),
    Entry(
        _RESULTS, "What comes next?",
        ("What would you do next?", "What are the next steps?", "What is on the roadmap?"),
        "First the two read-outs, after {r1} and {r2} official days. The case study lists what "
        "would follow and why.",
        "case-study.html#cs-next", "Next steps",
    ),
    Entry(
        _RESULTS, "How many forecasts have been made?",
        ("How many questions are there?", "How big is the dataset?",
         "How many days of data do you have?",
         "How much data has been collected?"),
        "{forecasts} forecasts on {questions} questions from {days} days so far, by {forecasters} "
        "forecasters.",
        "leaderboard.html", "Leaderboard",
    ),
    Entry(
        _RESULTS, "Are the forecasts well calibrated?",
        ("How good is the calibration?", "Is the ML model calibrated?",
         "Is a 70% forecast right 70% of the time?"),
        "It differs by forecaster. The calibration page shows for each one how often the answer "
        "was YES when it said 10%, 20% and so on, with the number of forecasts behind each point.",
        "calibration.html", "Calibration",
    ),
    Entry(
        _RESULTS, "Did fine-tuning help?",
        ("What was the result of the fine-tuning experiment?", "Did you fine-tune a model?",
         "Did QLoRA work?"),
        "A little, but not enough. The fine-tuned 1.5B open model scored in a test on frozen "
        "questions: {fine_tuning}",
        "llm-engineering.html", "LLM engineering",
    ),
    Entry(
        _SITE, 'What is the "rehearsal"?',
        ("What was the rehearsal?", "What does rehearsal mean?"),
        "The first days, while the pipeline proved itself. They are shown but kept out of the "
        "headline scores. The official record starts after five clean days in a row, and not "
        "before a date the owner fixed in advance.{started}",
        "methods.html#official-start", "Official start",
    ),
    Entry(
        _SITE, "Is Ask the Arena a chatbot?",
        ("Are you ChatGPT?", "Are you an AI?", "Are you a bot?", "How does this chat work?",
         "Who answers these questions?"),
        "No language model writes the answers. The page looks up published forecasts, short texts "
        "like this one and passages of the project's documents, all in the browser. What it "
        "cannot find, it says.",
        "ask.html#ask-how", "How it answers",
    ),
    Entry(
        _SITE, "Is this investment or energy advice?",
        ("Is this financial advice?",),
        "No. It is a research benchmark. The probabilities are experimental outputs and may be "
        "wrong.",
        "case-study.html", "Case study",
    ),
    Entry(
        _SITE, "Does this site track me?",
        ("Do you use cookies?", "Is my data stored?", "What about privacy?"),
        "No cookies, no analytics, no third-party scripts or fonts. The privacy page says what "
        "the hosting provider logs.",
        "privacy.html", "Privacy",
    ),
)  # fmt: skip


def _missed_line(ctx: SiteContext) -> str:
    now = ctx.clock.now()
    missed = missed_days(ctx.ledger, now.date(), after_lock=now.time() >= LOCK_TIME)
    if not missed:
        return "No day has missed its lock."
    days = ", ".join(d.isoformat() for d in missed)
    return (
        f"{len(missed)} {'day' if len(missed) == 1 else 'days'} without a sealed batch ({days}): "
        "no forecasts were locked in, and nothing was added afterwards."
    )


def values(ctx: SiteContext) -> dict[str, str]:
    """Everything the answers may use, computed from the ledger and committed files."""
    out = dict(ctx.memo("role_numbers", lambda: numbers(ctx)))
    rec = ctx.rec
    now = counts(rec)
    status = {f.key: f.status for f in findings(ctx.off, ctx.off_days)}
    out |= {
        "owner": OWNER_NAME,
        "repo": ctx.common["repo_url"],
        "lock": f"{LOCK_TIME:%H:%M}",
        "missed": _missed_line(ctx),
        "skipped": f"{sum(now.skips.values()):,}",
        "voided": f"{sum(now.voided.values()):,}",
        "forecasts": f"{len(rec.forecasts):,}",
        "questions": f"{len(rec.questions):,}",
        "days": str(len(ctx.batches)),
        "forecasters": str(len({f.forecaster_id for f in rec.forecasts})),
        "official_days": str(ctx.off_days),
        "r1": str(WINDOWS["r1"]),
        "r2": str(WINDOWS["r2"]),
        "h1": status["H1"],
        "h2": status["H2"],
        "started": f" It started on {ctx.start}." if ctx.start else "",
    }
    usage = totals(usage_rows(load_spans(ctx.ledger)))
    if usage["cost_usd"] is not None:
        out |= {"llm_cost": f"{usage['cost_usd']:,.2f}", "llm_calls": f"{usage['calls']:,}"}
    agent = [r["model"] for r in live_versions(rec) if r["id"] == "agent"]
    if agent:
        out["agent_model"] = agent[-1]
    work = authorship()
    if work:
        out["pull_requests"] = str(work["pull_requests_merged"])
    if QUALITY.is_file():
        tests = json.loads(QUALITY.read_text(encoding="utf-8"))["test_functions"]
        out["tests"] = f"{tests:,}"
    tuning = [r["result"] for r in (ctx.llm_page or {}).get("rows", []) if r["key"] == "qlora"]
    if tuning:
        out["fine_tuning"] = tuning[0]
    return out


def answers(ctx: SiteContext, built: set[str]) -> list[dict[str, Any]]:
    """The entries whose values and pages exist in this build, with the values filled in."""
    have = values(ctx)
    out = []
    for e in ENTRIES:
        page = e.href.split("#")[0]
        if not e.needs <= set(have) or (page != REPO and page not in built):
            continue
        out.append(
            {
                "group": e.group,
                "q": e.question,
                "also": list(e.also),
                "a": e.answer.format(**have),
                "href": e.href.format(**have),
                "label": e.label,
            }
        )
    return out


def grouped(entries: list[dict[str, Any]]) -> list[tuple[str, list[dict[str, Any]]]]:
    """The answers by group, for the guide."""
    return [(g, [e for e in entries if e["group"] == g]) for g in GROUPS]
