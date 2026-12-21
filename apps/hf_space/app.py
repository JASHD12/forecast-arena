"""Forecast Arena on Hugging Face Spaces (T561; SPEC 17.z item 4).

Four tabs and five read-only MCP tools over the Hugging Face copy of the record, plus a replay
of frozen test questions through the fine-tuned model on a ZeroGPU GPU. The Space writes
nothing anywhere, asks for no sign-in, keeps no input and makes no forecast of record: the git
`ledger` branch is the source of truth and this is a copy of it.

Layout: `build_demo(store, gpu)` builds the app from a `Store` (where the copy comes from) and a
`PairScorer` (where the margins come from), so CI runs every handler with a local folder and a
fake model, without torch and without network. `main()` wires the real Hub copy and the GPU.
"""

from __future__ import annotations

import html
import json
import os
import re
import sys
import tempfile
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from itertools import groupby
from pathlib import Path
from typing import Any, Protocol

import gradio as gr

from arena.hub.bench import RUN as BENCH_RUN
from arena.hub.bench import bench_rows
from arena.hub.reader import EstimateRefused, HubBenchmark
from arena.hub.replay import (
    ARMS,
    LABEL,
    RECORDED_RUNTIME,
    VALIDATION_FILE,
    NotCalibrated,
    Row,
    calibration_record,
    load_rows,
    load_scores,
    recorded,
    replay,
    runtime_maps,
)
from arena.mcp_server import SqlRefused
from arena.naming import domain_name
from arena.scoring.core import brier
from arena.site.shaping import featured_row, question_href

HERE = Path(__file__).resolve().parent
CONFIG_FILE = HERE / "space_config.json"
REFRESH_SECONDS = 600
GPU_SECONDS = 30
CALIBRATION_GPU_SECONDS = 120  # one GPU call per chunk of validation rows
CALIBRATION_CHUNK = 138  # 552 validation rows in four calls
# The recorded run's runtime, so its Platt maps apply. The 4-bit failures of 2026-12-16 came from
# passing the model into the GPU call, not from 4-bit (DECISIONS, T562 addendum 6); fp16 with its
# own calibration run (brief trap 5) stays as the fallback.
SPACE_RUNTIME = RECORDED_RUNTIME
TOOLS = ("list_questions", "get_question", "leaderboard", "run_sql", "estimate_probability")
SQL_EXAMPLES = (
    "SELECT forecaster_id, count(*) AS forecasts FROM forecasts "
    "GROUP BY ALL ORDER BY forecasts DESC",
    "SELECT q.domain, avg(r.outcome) AS yes_rate, count(*) AS n FROM questions q "
    "JOIN resolutions r USING (question_id) GROUP BY ALL ORDER BY q.domain",
    "SELECT reason_code, count(*) AS n FROM skips GROUP BY ALL ORDER BY n DESC",
)
NOT_CHECKED = "Not yet checked against the recorded run (pre-registered check hf-space-r1 pending)."


def config() -> dict[str, Any]:
    """Settings written by the deploy step (namespace, code commit, site URL, parity verdict, the
    model runtime and, once recorded, that runtime's calibration)."""
    data: dict[str, Any] = {
        "namespace": os.environ.get("ARENA_HF_NAMESPACE", ""),
        "site_url": "https://jashd12.github.io/forecast-arena/",
        "code_commit": None,
        "parity": None,
        "base_model": "Qwen/Qwen2.5-1.5B-Instruct",
        "base_revision": "989aa7980e4cf806f80c7fef2b1adb7bc71aa306",
        "runtime": SPACE_RUNTIME,
        "calibration": None,
    }
    if CONFIG_FILE.is_file():
        data.update(json.loads(CONFIG_FILE.read_text(encoding="utf-8")))
    return data


# ----- notices (the site's own words) ------------------------------------------------------------


def site_notice() -> str:
    """The research notice of the site footer, read from the package's own template."""
    from importlib.resources import files

    base = (files("arena") / "site" / "templates" / "base.html").read_text(encoding="utf-8")
    match = re.search(r"<p><strong>Research project, not advice\.</strong>.*?</p>", base, re.S)
    if match is None:
        raise RuntimeError("site footer notice not found")
    return html.unescape(re.sub(r"<[^>]+>", "", match.group(0)))


def footer(cfg: dict[str, Any], *, include_hash: bool = True) -> str:
    """Notices, credits and links shown under every tab."""
    from arena.hub.cards import AI_NOTICE
    from arena.site.content import ATTRIBUTIONS

    site = str(cfg["site_url"]).rstrip("/") + "/"
    credits = " · ".join(ATTRIBUTIONS)
    commit = cfg.get("code_commit") or "unknown"
    version = f" · code commit `{commit}`" if include_hash else ""
    return (
        f"{site_notice()}\n\n{AI_NOTICE}\n\nData credits: {credits}.\n\n"
        f"[Site]({site}) · [Imprint]({site}imprint.html) · [Privacy]({site}privacy.html)"
        f"{version}. This Space keeps no input and needs no sign-in."
    )


# ----- where the copy comes from ---------------------------------------------------------------


class Source(Protocol):
    """A dataset copy, the fine-tuning test rows and the recorded scores."""

    def ledger_commit(self) -> str | None:
        """The ledger commit of the newest published copy (a cheap check)."""

    def dataset(self) -> Path:
        """A folder with the newest copy."""

    def sft(self) -> Path:
        """A folder with `data/test_oct.jsonl.gz`, `data/test_nov.jsonl.gz` and
        `data/validation.jsonl.gz`."""

    def scores(self) -> Path:
        """`scores_qlora_1_5b.jsonl` of the adapter repository."""


@dataclass
class LocalSource:
    """Folders on disk (tests, and a local preview)."""

    dataset_dir: Path
    sft_dir: Path
    scores_file: Path

    def ledger_commit(self) -> str | None:
        return json.loads((self.dataset_dir / "MANIFEST.json").read_text())["ledger_commit"]

    def dataset(self) -> Path:
        return self.dataset_dir

    def sft(self) -> Path:
        return self.sft_dir

    def scores(self) -> Path:
        return self.scores_file


@dataclass
class HubSource:
    """The public Hub repositories of the namespace (read without a token)."""

    namespace: str

    def _repo(self, name: str) -> str:
        return f"{self.namespace}/{name}"

    def ledger_commit(self) -> str | None:
        from huggingface_hub import hf_hub_download

        path = hf_hub_download(
            self._repo("forecast-arena"), "MANIFEST.json", repo_type="dataset", force_download=True
        )
        return json.loads(Path(path).read_text(encoding="utf-8"))["ledger_commit"]

    def dataset(self) -> Path:
        from huggingface_hub import snapshot_download

        return Path(snapshot_download(self._repo("forecast-arena"), repo_type="dataset"))

    def sft(self) -> Path:
        from huggingface_hub import snapshot_download

        return Path(
            snapshot_download(
                self._repo("forecast-arena-sft"),
                repo_type="dataset",
                allow_patterns=["data/test_*.jsonl.gz", f"data/{VALIDATION_FILE}.jsonl.gz"],
            )
        )

    def scores(self) -> Path:
        from huggingface_hub import hf_hub_download

        return Path(
            hf_hub_download(
                self._repo("forecast-arena-qwen2.5-1.5b-qlora"), "eval/scores_qlora_1_5b.jsonl"
            )
        )


@dataclass
class Store:
    """The copy in use; re-read when the Hub MANIFEST names a new ledger commit (at most every
    `REFRESH_SECONDS`)."""

    source: Source
    monotonic: Callable[[], float] = time.monotonic
    _bench: HubBenchmark | None = None
    _checked: float = -1e18
    _rows: list[Row] = field(default_factory=list)
    _val_rows: list[Row] = field(default_factory=list)
    _scores: list[dict[str, Any]] = field(default_factory=list)

    def bench(self) -> HubBenchmark:
        now = self.monotonic()
        if self._bench is None or now - self._checked >= REFRESH_SECONDS:
            self._checked = now
            try:
                commit = self.source.ledger_commit()
            except Exception:
                if self._bench is not None:
                    return self._bench  # keep serving the copy already loaded
                raise
            if self._bench is None or commit != self._bench.manifest.get("ledger_commit"):
                self._bench = HubBenchmark(self.source.dataset())
        return self._bench

    def rows(self) -> list[Row]:
        if not self._rows:
            self._rows = load_rows(self.source.sft())
        return self._rows

    def val_rows(self) -> list[Row]:
        if not self._val_rows:
            self._val_rows = load_rows(self.source.sft(), (VALIDATION_FILE,))
        return self._val_rows

    def validation_sha256(self) -> str:
        """SHA-256 of the decompressed validation file (the manifest pins the same digest)."""
        import gzip
        import hashlib

        path = self.source.sft() / "data" / f"{VALIDATION_FILE}.jsonl.gz"
        with gzip.open(path, "rb") as fh:
            return hashlib.sha256(fh.read()).hexdigest()

    def scores(self) -> list[dict[str, Any]]:
        if not self._scores:
            self._scores = load_scores(self.source.scores())
        return self._scores


# ----- the model -------------------------------------------------------------------------------


class PairScorer(Protocol):
    """Margins logit(YES) - logit(NO) of both arms for one prompt, in one GPU call."""

    def margins(self, system: str, user: str) -> dict[str, float]: ...

    def margins_many(self, items: list[tuple[str, str]]) -> dict[str, Any]:
        """Both arms for many prompts in one GPU call: `{"margins": [...], "device": name}`."""
        ...

    def environment(self) -> dict[str, Any]:
        """Library versions and dtype of the loaded model."""
        ...


class ArmScorer:
    """One arm of a `PairScorer`, as the `Scorer` protocol `replay` expects (cached per prompt)."""

    def __init__(self, pair: PairScorer, arm: str, cache: dict[tuple[str, str], Any]) -> None:
        self.pair, self.arm, self.cache = pair, arm, cache
        self.model = arm

    def margin(self, system: str, user: str) -> float:
        key = (system, user)
        if key not in self.cache:
            try:
                self.cache[key] = self.pair.margins(system, user)
            except Exception as exc:  # noqa: BLE001
                self.cache[key] = exc
        got = self.cache[key]
        if isinstance(got, Exception):
            raise got
        return float(got[self.arm])


# ----- handlers (also the MCP tools) ------------------------------------------------------------


def make_tools(store: Store) -> dict[str, Callable[..., Any]]:
    """The five read-only tools. Their names, type hints and docstrings become the MCP schema."""

    def list_questions(domain: str = "", status: str = "all", limit: int = 50) -> list[dict]:
        """List Forecast Arena questions, newest first.

        Args:
            domain: topic id such as power, weather, markets, crypto or attention; empty for all.
            status: open, resolved or all.
            limit: at most this many rows (1 to 200).
        """
        if status not in ("open", "resolved", "all"):
            raise gr.Error("status must be open, resolved or all")
        return store.bench().list_questions(domain or None, status, int(limit))  # type: ignore[arg-type]

    def get_question(question_id: str) -> dict:
        """One question with its resolution rule, every locked forecast and skip, and the outcome.

        Args:
            question_id: the id from list_questions.
        """
        try:
            return store.bench().get_question(question_id)
        except ValueError as exc:
            raise gr.Error(str(exc)) from exc

    def leaderboard(domain: str = "") -> dict:
        """Brier score, log score and skill against the base rate on every scored question.

        Args:
            domain: topic id; empty for all topics.
        """
        return store.bench().leaderboard(domain or None)

    def run_sql(query: str) -> dict:
        """Run one read-only SQL query (DuckDB) over the tables questions, forecasts,
        resolutions and skips; at most 200 rows.

        Args:
            query: a single SELECT or WITH ... SELECT statement.
        """
        try:
            return store.bench().run_sql(query)
        except SqlRefused as exc:
            raise gr.Error(str(exc)) from exc
        except Exception as exc:
            raise gr.Error(f"query failed: {type(exc).__name__}: {exc}") from exc

    def estimate_probability(
        domain: str, entity: str, variable: str, threshold: float, direction: str = "above"
    ) -> dict:
        """Estimate the chance that a quantity is above or below a threshold on the day of this
        morning's questions, from the ML model's published distribution. Not a locked forecast
        and not part of the record; refused where the pre-registered calibration check failed.

        Args:
            domain: topic id.
            entity: the entity, as listed by the Space (for example DE_LU).
            variable: the quantity, as listed by the Space (for example mean).
            threshold: the threshold in the quantity's unit.
            direction: above or below.
        """
        try:
            return store.bench().estimate_probability(
                domain,
                entity,
                variable,
                float(threshold),
                direction,  # type: ignore[arg-type]
            )
        except EstimateRefused as exc:
            raise gr.Error(f"Refused: {exc}") from exc

    return {
        "list_questions": list_questions,
        "get_question": get_question,
        "leaderboard": leaderboard,
        "run_sql": run_sql,
        "estimate_probability": estimate_probability,
    }


def _pct(p: Any) -> str:
    return "" if p is None else f"{100 * float(p):.0f}%"


def record_view(store: Store) -> tuple[str, list[list[Any]], list[list[Any]], list[list[Any]]]:
    """Stamp, open questions with their locked probabilities, latest outcomes, standings."""
    return _record_view(store.bench())


def _record_view(
    bench: HubBenchmark,
) -> tuple[str, list[list[Any]], list[list[Any]], list[list[Any]]]:
    s = bench.stamp()
    stamp = (
        f"Copy of the ledger at commit `{s['ledger_commit'] or 'unknown'}` · last sealed day "
        f"{s['last_sealed_day'] or 'none'} (chain hash `{s['chain_sha256'] or 'unknown'}`) · "
        f"built {s['generated_at']}. Official record from {s['official_start'] or 'not started'}."
    )
    open_rows = []
    for q in bench.list_questions(status="open", limit=200):
        full = bench.get_question(q["question_id"])
        probs = ", ".join(f"{f['name']} {_pct(f['probability'])}" for f in _published(full))
        open_rows.append([q["title"], q["domain"], q["lock_time"], probs or "not locked yet"])
    resolved = [
        [q["title"], q["domain"], q["target_date"], q["outcome"]]
        for q in bench.list_questions(status="resolved", limit=25)
    ]
    st = bench.standings()
    board = [
        [
            r["forecaster_id"],
            r["n"],
            round(r["brier"], 4),
            None if r["brier_minus_base_rate"] is None else round(r["brier_minus_base_rate"], 4),
            r["verdict"],
        ]
        for r in st["rows"]
    ]
    return stamp, open_rows, resolved, board


# The highlighted example uses the site's disagreement rule and the same clipped score.
# Full precision and every forecast remain available in the technical view.
PANEL_STYLE = """
.fa-card {background:#f4f8ff;color:#112745;border:1px solid #d2e0f4;
          border-radius:17px;padding:clamp(16px,3vw,26px);overflow-wrap:anywhere}
.fa-pair {display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,290px),1fr));
          gap:24px;align-items:center}
.fa-card h2 {font-size:clamp(20px,3vw,29px);font-weight:750;line-height:1.22;
             letter-spacing:-.03em;color:#112745;margin:10px 0}
.fa-card p {margin:6px 0;font-size:14px;line-height:1.5;color:#465977}
.fa-card a {display:inline-block;margin-top:8px;color:#1547ad;font-weight:650;
            text-decoration:underline;text-underline-offset:3px}
.fa-caption {color:#174caa;font-size:12px;letter-spacing:.06em;text-transform:uppercase;
             font-weight:700}
.fa-meter {margin:8px 0 12px;line-height:1.45;font-size:14px}
.fa-label {display:flex;flex-wrap:wrap;justify-content:space-between;gap:4px 8px}
.fa-meter b {font-weight:700;font-variant-numeric:tabular-nums}
.fa-track {height:9px;background:#d9e3f2;border-radius:6px;margin-top:4px;overflow:hidden}
.fa-track i {display:block;background:#2759ce;height:100%;border-radius:6px}
.fa-track i[data-model=ml] {background:#137f83}
.fa-track i[data-model=base_rate] {background:#57709a}
.fa-result {padding-top:8px;border-top:1px solid #cedcf0}
.fa-card details {margin-top:10px}
.fa-card summary {cursor:pointer;font-size:14px;font-weight:650;color:#174caa}
"""


def _published(q: dict[str, Any]) -> list[dict[str, Any]]:
    """Only compare forecasts submitted before the lock, with UTC offsets respected."""
    lock = datetime.fromisoformat(q["lock_time"])
    return [f for f in q["forecasts"] if datetime.fromisoformat(f["created_at"]) < lock]


def featured_question(bench: HubBenchmark) -> dict[str, Any] | None:
    """Widest probability range in the newest batch with two timely forecasts on a question."""
    questions = (q for q in bench.questions if q["status"] in ("open", "resolved"))
    # The Hub copy lists questions newest first, optionally including batches with no forecasts.
    for _, batch in groupby(questions, key=lambda q: q["batch_date"]):
        rows = []
        for q in sorted(batch, key=lambda item: item["question_id"]):
            full = bench.get_question(q["question_id"])
            probs = {f["forecaster"]: f["probability"] for f in _published(full)}
            rows.append({"question": full, "pn": probs})
        if featured := featured_row(rows):
            return featured["question"]
    return None


def _meter(label: str, probability: float, key: str, note: str = "") -> str:
    """Probability with a text equivalent, including zero and one."""
    precision = 2 if key in ARMS else 1
    return (
        f'<div class="fa-meter"><div class="fa-label"><span>{html.escape(label)}</span>'
        f"<b>{probability:.{precision}%}</b></div>"
        f'<div class="fa-track" aria-hidden="true"><i data-model="{html.escape(key)}" '
        f'style="width:{probability * 100:.3f}%"></i></div>'
        f"{f'<p>{html.escape(note)}</p>' if note else ''}</div>"
    )


def _forecast_bar(f: dict[str, Any], outcome: str | None) -> str:
    p = float(f["probability"])
    score = brier([p], [int(outcome == "YES")]) if outcome in ("YES", "NO") else None
    note = f"Brier {score:.4f}" if score is not None else ""
    return _meter(f["name"], p, f["forecaster"], note)


def comparison_card(q: dict[str, Any], start: str | None, site: str) -> str:
    """Render a recorded question with its scope, rule and pre-lock probabilities."""
    published = _published(q)
    if q["status"] not in ("open", "resolved"):
        return "<p>This question was voided. It is excluded from scoring.</p>"
    models = {f["forecaster"]: f for f in published}
    primary = [models.pop(k) for k in ("ml", "agent", "base_rate") if k in models]
    while len(primary) < 3 and models:
        primary.append(models.pop(next(iter(models))))
    outcome = q["outcome"]
    bars = "".join(_forecast_bar(f, outcome) for f in primary)
    if models:
        bars += (
            f"<details><summary>All other forecasts ({len(models)})</summary>"
            + "".join(_forecast_bar(f, outcome) for f in models.values())
            + "</details>"
        )
    if not bars:
        bars = "<p>No pre-lock forecast in this copy.</p>"
    label = "Official" if start and q["batch_date"] >= start else "Rehearsal"
    reading = f"Outcome · {outcome}" if outcome in ("YES", "NO") else "Outcome pending in this copy"
    link = html.escape(site.rstrip("/") + "/" + question_href(q["question_id"]))
    return (
        '<article class="fa-card"><div class="fa-pair"><div>'
        f'<div class="fa-caption">{label} · {html.escape(domain_name(q["domain"]))} · '
        f"{html.escape(q['target_date'])}</div>"
        f"<h2>{html.escape(q['title'])}</h2><strong>{reading}</strong>"
        f"<p>Lock · {html.escape(q['lock_time'])}</p>"
        f'<a href="{link}#verify-forecast" target="_blank" rel="noopener noreferrer">'
        "Verify this forecast ↗</a></div>"
        f'<div><div class="fa-caption">Probability of yes</div>{bars}</div></div>'
        '<details class="fa-result"><summary>Resolution rule and scoring</summary>'
        f"<p>{html.escape(q['resolution_rule'])}</p>"
        "<p>Brier score is the squared distance between probability and outcome "
        "(yes = 1, no = 0). Scoring clips probabilities to 1–99%. Lower is better.</p>"
        f"<p>{len(published)} timely forecasts · {len(q['skips'])} recorded skips.</p>"
        "</details></article>"
    )


def board_summary(board: dict[str, Any]) -> str:
    """Distinguish rehearsal results from official scores and avoid inferring a winner."""
    scope = "Official" if board["scope"] == "official" else "Rehearsal"
    if not board["rows"]:
        return "### Standings\nNo scores are available in this copy yet."
    return (
        f"### {scope} standings · {board['questions']} questions across {board['days']} days\n"
        "Lower Brier scores are better. A negative difference favours the forecaster over "
        "the base rate on shared questions. Read the verdict before drawing conclusions."
    )


def _front_page(store: Store, site: str) -> tuple[Any, ...]:
    bench = store.bench()
    featured = featured_question(bench)
    recent = [q for q in bench.list_questions(limit=200) if q["status"] in ("resolved", "open")]
    choices = [(f"{q['target_date']} · {q['title']}", q["question_id"]) for q in recent]
    if featured is not None:
        selected = featured["question_id"]
        if selected not in {value for _, value in choices}:
            choices.insert(0, (featured["title"], selected))
        card = comparison_card(featured, bench.stamp()["official_start"], site)
    else:
        selected = None
        card = "<p>No question has two timely forecasts yet. Browse the latest records below.</p>"
    stamp, available, resolved, board = _record_view(bench)
    return (
        card,
        gr.update(choices=choices, value=selected),
        board_summary(bench.standings()),
        board,
        available,
        resolved,
        stamp,
        featured,
    )


def _record_panel(demo: gr.Blocks, store: Store, site: str, private: dict[str, Any]) -> None:
    """A comparison first, raw tables and ledger provenance on demand."""
    gr.Markdown(
        "### Compare forecasts\nStart with the widest disagreement in the latest eligible "
        "batch, or pick another question to see how the models differ."
    )
    card = gr.HTML("<p>Reading the ledger copy…</p>", css_template=PANEL_STYLE)
    pick = gr.Dropdown(
        label="Compare another question · search recent titles", choices=[], interactive=True
    )
    heading = gr.Markdown()
    board = gr.Dataframe(
        headers=["Forecaster", "Questions", "Brier", "Minus base rate", "Reading"],
        interactive=False,
        wrap=True,
        max_height=315,
    )
    with gr.Accordion("Open questions and latest outcomes", open=False):
        open_q = gr.Dataframe(
            headers=["Question", "Topic", "Locks", "Locked forecasts"],
            interactive=False,
            wrap=True,
            label="Open questions",
            show_search="search",
        )
        outcomes = gr.Dataframe(
            headers=["Question", "Topic", "Day", "Outcome"],
            interactive=False,
            wrap=True,
            label="Latest outcomes",
        )
    with gr.Accordion(
        "Technical details · ledger commit, chain hash and question data", open=False
    ):
        stamp = gr.Markdown()
        detail = gr.JSON(label="Selected question, forecast times, versions and skips")
    refresh = gr.Button("Refresh ledger copy")
    outputs = [card, pick, heading, board, open_q, outcomes, stamp, detail]
    for trigger in (demo.load, refresh.click):
        trigger(lambda: _front_page(store, site), None, outputs, **private)

    def compare(question_id: str) -> tuple[str, dict[str, Any] | None]:
        if not question_id:
            return "<p>Choose a question to compare.</p>", None
        bench = store.bench()
        question = bench.get_question(question_id)
        return comparison_card(question, bench.stamp()["official_start"], site), question

    pick.input(compare, pick, [card, detail], **private)


def row_choices(store: Store) -> list[tuple[str, str]]:
    """Dropdown labels for the frozen test rows."""
    return [(f"{r.split} · {r.batch_date} · {r.template} · {r.id}", r.id) for r in store.rows()]


def make_replay(
    store: Store, gpu: PairScorer, cfg: dict[str, Any]
) -> Callable[[str, str], dict[str, Any]]:
    """The replay handler: both arms on a frozen row (or its edited text)."""

    def run(row_id: str, user_text: str) -> dict[str, Any]:
        rows = {r.id: r for r in store.rows()}
        if row_id not in rows:
            raise gr.Error("pick a test question first")
        if not user_text or not user_text.strip():
            raise gr.Error("Enter a prompt or select a test question to restore its text.")
        scores = store.scores()
        try:
            maps = runtime_maps(cfg.get("runtime", SPACE_RUNTIME), scores, cfg.get("calibration"))
        except NotCalibrated as exc:
            raise gr.Error(str(exc)) from exc
        cache: dict[tuple[str, str], Any] = {}
        scorers = {arm: ArmScorer(gpu, arm, cache) for arm in ARMS}
        out = replay(rows[row_id], scorers, maps, recorded(scores), user=user_text)
        if out["edited"]:
            # The JSON disclosure must agree with the summary after changing the question.
            out.pop("outcome")
            out.pop("base_rate")
            out["label"] = "Edited prompt experiment. Excluded from the recorded evaluation."
        else:
            out["parity"] = cfg.get("parity") or NOT_CHECKED
        return out

    return run


def make_calibration(
    store: Store,
    gpu: PairScorer,
    cfg: dict[str, Any],
    now: Callable[[], str] | None = None,
    out_dir: Path | None = None,
) -> Callable[[], tuple[dict[str, Any], str]]:
    """The one calibration run of this runtime (brief trap 5): both arms on every validation row,
    a Platt map per arm, and the full record as a file to download and commit. It scores no test
    row; a failed GPU call fails the whole run, so a record is complete or absent."""
    from arena.lab.finetune.platt import fit_platt

    def stamp() -> str:
        if now is not None:
            return now()
        from datetime import UTC, datetime

        return datetime.now(UTC).isoformat(timespec="seconds")

    def run() -> tuple[dict[str, Any], str]:
        rows = store.val_rows()
        started = stamp()
        margins: list[dict[str, float]] = []
        devices: set[str] = set()
        for i in range(0, len(rows), CALIBRATION_CHUNK):
            chunk = rows[i : i + CALIBRATION_CHUNK]
            try:
                got = gpu.margins_many([(r.system, r.user) for r in chunk])
            except Exception as exc:
                raise gr.Error(
                    f"calibration stopped at row {i + 1} of {len(rows)} ({type(exc).__name__}: "
                    f"{exc}); nothing was recorded, run it again"
                ) from exc
            margins.extend(got["margins"])
            devices.add(str(got["device"]))
        meta = {
            "runtime": cfg.get("runtime", SPACE_RUNTIME),
            "code_commit": cfg.get("code_commit"),
            "base_model": cfg.get("base_model"),
            "base_revision": cfg.get("base_revision"),
            "adapter_repo": f"{cfg.get('namespace')}/forecast-arena-qwen2.5-1.5b-qlora",
            "validation_sha256_gunzip": store.validation_sha256(),
            "environment": {**gpu.environment(), "devices": sorted(devices)},
            "started_at": started,
            "finished_at": stamp(),
        }
        try:
            record = calibration_record(rows, margins, fit_platt, meta)
        except ValueError as exc:
            raise gr.Error(f"calibration refused: {exc}; nothing was recorded") from exc
        # Gradio serves files from the system temp directory
        folder = out_dir or Path(tempfile.mkdtemp(prefix="calibration-"))
        path = folder / f"{record['run']}.json"
        path.write_text(json.dumps(record, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        summary = {k: record[k] for k in ("run", "runtime", "n_rows", "maps", "finished_at")}
        return summary, str(path)

    return run


def make_bench(
    store: Store,
    gpu: PairScorer,
    cfg: dict[str, Any],
    clock: Callable[[], float] = time.perf_counter,
    now: Callable[[], str] | None = None,
    out_dir: Path | None = None,
) -> Callable[[], tuple[dict[str, Any], str]]:
    """The pre-registered run of `hf-space-r1` (T563): the 24 frozen rows, one GPU call each through
    the GPU tab's own path, timed in this process. A failed call is kept as a failure (I6)."""

    def stamp() -> str:
        if now is not None:
            return now()
        from datetime import UTC, datetime

        return datetime.now(UTC).isoformat(timespec="seconds")

    def run() -> tuple[dict[str, Any], str]:
        rows = bench_rows(store.rows())
        before = getattr(gpu, "calls", None)
        started = stamp()
        out: list[dict[str, Any]] = []
        for row in rows:
            t0 = clock()
            try:
                margins = gpu.margins(row.system, row.user)
                entry: dict[str, Any] = {"margins": {a: float(margins[a]) for a in ARMS}}
            except Exception as exc:  # noqa: BLE001  (recorded, never replaced by a number)
                entry = {"error": f"{type(exc).__name__}: {exc}"}
            out.append({"id": row.id, "seconds": round(clock() - t0, 4), **entry})
        finished = stamp()
        try:  # the GPU name, read by one more call after the 24 timed ones
            device = str(gpu.margins_many([])["device"])
        except Exception as exc:  # noqa: BLE001
            device = f"unknown ({type(exc).__name__})"
        raw = {
            "schema": 1,
            "run": BENCH_RUN,
            "prereg": "lab/prereg/hf-space-r1.md",
            "run_by": "the owner, signed in, from the Space's GPU tab",
            "code_commit": cfg.get("code_commit"),
            "runtime": cfg.get("runtime", SPACE_RUNTIME),
            "base_model": cfg.get("base_model"),
            "base_revision": cfg.get("base_revision"),
            "environment": {**gpu.environment(), "device": device},
            "gpu_calls_before": before,
            "started_at": started,
            "finished_at": finished,
            "rows": out,
        }
        folder = out_dir or Path(tempfile.mkdtemp(prefix="bench-"))
        path = folder / f"{BENCH_RUN}.raw.json"
        path.write_text(json.dumps(raw, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        summary = {
            "run": BENCH_RUN,
            "rows": len(out),
            "failed": sum("error" in r for r in out),
            "seconds": [r["seconds"] for r in out],
        }
        return summary, str(path)

    return run


def _bench_panel(
    store: Store, gpu: PairScorer, cfg: dict[str, Any], private: dict[str, Any]
) -> None:
    """The pre-registered check, shown on the recorded runtime until its result is published."""
    if cfg.get("runtime", SPACE_RUNTIME) != RECORDED_RUNTIME or cfg.get("parity"):
        return
    with gr.Accordion("Pre-registered check hf-space-r1 (owner)", open=False):
        gr.Markdown(
            "Runs the 24 frozen test rows of `lab/prereg/hf-space-r1.md` through the GPU path "
            "above, one GPU call each, and times them here. Run it once, signed in, as the first "
            "GPU use after a deployment; then download the file and send it to the maintainer."
        )
        go = gr.Button("Run the 24 pre-registered rows")
        summary = gr.JSON(label="Summary")
        raw = gr.File(label="Raw result (download and send it to the maintainer)")
        go.click(make_bench(store, gpu, cfg), None, [summary, raw], **private)


# ----- the app ---------------------------------------------------------------------------------


def _calibration_panel(
    store: Store, gpu: PairScorer, cfg: dict[str, Any], private: dict[str, Any]
) -> None:
    """The one-time calibration run, shown only while this runtime has no maps of its own."""
    runtime = cfg.get("runtime", SPACE_RUNTIME)
    if runtime != RECORDED_RUNTIME and not cfg.get("calibration"):
        with gr.Accordion("One-time calibration of this runtime (owner)", open=False):
            gr.Markdown(
                f"This Space runs the model in {runtime}, not in the 4-bit form of the "
                "recorded run, so the recorded Platt maps do not apply and the replay "
                "above refuses until this runtime has its own. This run scores the 552 "
                "validation rows with both arms (four GPU calls of up to "
                f"{CALIBRATION_GPU_SECONDS} s; sign in first), fits one map per arm and "
                "gives the full record as a file. It scores no test row."
            )
            calibrate = gr.Button("Score the validation rows and fit the maps")
            cal_summary = gr.JSON(label="Maps")
            cal_file = gr.File(label="Record (download and send it to the maintainer)")
            calibrate.click(
                make_calibration(store, gpu, cfg), None, [cal_summary, cal_file], **private
            )


def replay_summary(result: dict[str, Any]) -> str:
    """Present calibrated probabilities, with no invented value or comparison after editing."""
    notes = []
    for arm, label in zip(ARMS, ("Original model", "With QLoRA adapter"), strict=True):
        info = result["arms"].get(arm, {})
        if "probability" not in info:
            notes.append(f"<p><strong>{label}</strong> · No score. Check the GPU details.</p>")
            continue
        note = ""
        if not result["edited"] and "recorded_probability" in info:
            delta = info["difference"]
            change = f"{100 * delta:+.2f}" if delta else "0.00"
            note = (
                f"Recorded {info['recorded_probability']:.2%} · change {change} percentage points"
            )
        notes.append(_meter(label, info["probability"], arm, note))
    if result["edited"]:
        heading = "Edited prompt experiment"
        detail = "The original outcome and recorded scores no longer apply."
        parity = ""
    else:
        heading = "GPU evaluation replay"
        detail = f"Frozen test · Observed outcome {html.escape(result['outcome'])}"
        parity = f"<p>{html.escape(result['parity'])}</p>"
    return (
        f'<article class="fa-card"><div class="fa-caption">{heading}</div>'
        f"<h2>Probability of yes</h2><p>{detail}</p>{''.join(notes)}"
        f"{parity}</article>"
    )


def _gpu_panel(
    demo: gr.Blocks, store: Store, gpu: PairScorer, cfg: dict[str, Any], private: dict[str, Any]
) -> None:
    gr.Markdown(
        "### What changed after fine-tuning?\n"
        "Choose a historical test question. Run Qwen2.5-1.5B twice in one GPU call, "
        "with its original weights and with a small learned adapter. Compare each "
        "probability with the saved evaluation. GPU availability depends on quota.\n\n"
        f"**For the original prompt** · {LABEL}"
    )
    pick = gr.Dropdown(label="1 · Choose a frozen test question", choices=[], interactive=True)
    prompt = gr.Textbox(
        label="2 · Inspect the prompt. Editing removes the recorded comparison.",
        lines=6,
        max_lines=12,
        interactive=True,
    )
    go = gr.Button("3 · Run both models on GPU", variant="primary")
    summary = gr.HTML("", css_template=PANEL_STYLE)
    with gr.Accordion("GPU details · raw outputs, calibration and reproducibility", open=False):
        gr.Markdown(
            f"**Original test set only** · {cfg.get('parity') or NOT_CHECKED}\n\n"
            f"Runtime `{cfg.get('runtime', SPACE_RUNTIME)}` · base model "
            f"`{cfg.get('base_model', 'unknown')}` · revision "
            f"`{cfg.get('base_revision', 'unknown')}`. Each arm uses its own calibration map."
        )
        result = gr.JSON(label="Model outputs and errors")
    replay_one = make_replay(store, gpu, cfg)

    def options() -> Any:
        choices = row_choices(store)
        return gr.update(choices=choices, value=choices[0][1] if choices else None)

    def select(row_id: str) -> tuple[str, str, None]:
        return next((r.user for r in store.rows() if r.id == row_id), ""), "", None

    def run(row_id: str, user_text: str) -> tuple[str, dict[str, Any]]:
        output = replay_one(row_id, user_text)
        return replay_summary(output), output

    demo.load(options, None, pick, **private)
    pick.change(select, pick, [prompt, summary, result], **private)
    # This textbox is also a dropdown output. Gradio's input event can miss its first edit.
    prompt.change(
        lambda: ("<p>Run both models to compare this prompt.</p>", None),
        None,
        [summary, result],
        **private,
    )
    go.click(run, [pick, prompt], [summary, result], **private)
    _calibration_panel(store, gpu, cfg, private)
    _bench_panel(store, gpu, cfg, private)


GUIDES = (
    (
        "Which forecasters submitted most often?",
        "One row per forecaster. Counts describe coverage across the copy, not accuracy.",
    ),
    (
        "How often was the answer yes by topic?",
        "Only questions with a resolution are joined. A yes rate of 0.6 means 60% yes.",
    ),
    (
        "Why did forecasters skip questions?",
        "Each row counts a recorded reason for skipping a forecast.",
    ),
)


def guided_sql(choice: str) -> tuple[str, str]:
    """The question, explanation and editable SQL stay paired when switching examples."""
    for (title, help_text), sql in zip(GUIDES, SQL_EXAMPLES, strict=True):
        if choice == title:
            return sql, help_text
    raise gr.Error("Choose a guided question first.")


def sql_result(output: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    """Translate the existing read-only tool result into a labelled Gradio data table."""
    count = len(output["rows"])
    message = (
        "Showing the first 200 rows. Narrow the query to see a smaller result."
        if output["truncated"]
        else f"{count} row{'s' if count != 1 else ''} returned."
    )
    return message, {"headers": output["columns"], "data": output["rows"]}


def _sql_panel(tools: dict[str, Callable[..., Any]], private: dict[str, Any]) -> None:
    gr.Markdown(
        "### Ask the record with SQL\nPick a question, inspect the query, then run it. "
        "These tables include rehearsal and official batches. Use Compare forecasts "
        "for scored results."
    )
    guide = gr.Radio([q for q, _ in GUIDES], value=GUIDES[0][0], label="1 · Start with a question")
    note = gr.Markdown(GUIDES[0][1])
    query = gr.Textbox(
        label="2 · Read or edit the SQL", value=SQL_EXAMPLES[0], lines=3, interactive=True
    )
    gr.Markdown(
        "One read-only DuckDB SELECT over `questions`, `forecasts`, `resolutions` and "
        "`skips`. Up to 200 rows."
    )
    ask = gr.Button("3 · Run query", variant="primary")
    status = gr.Markdown()
    table = gr.Dataframe(label="Query result", interactive=False, wrap=True, max_height=375)
    guide.input(guided_sql, guide, [query, note], **private)
    query.change(lambda: ("", None), None, [status, table], **private)
    ask.click(lambda q: sql_result(tools["run_sql"](q)), query, [status, table], **private)


def _estimate_panel(
    demo: gr.Blocks, store: Store, tools: dict[str, Callable[..., Any]], private: dict[str, Any]
) -> None:
    gr.Markdown(
        "### Try a different threshold\nA separate estimate from a published ML "
        "distribution. It never enters the locked record."
    )
    quantity = gr.Dropdown(label="Quantity and target date", choices=[], interactive=True)
    threshold = gr.Number(label="Threshold", value=0.0)
    direction = gr.Radio(["above", "below"], value="above", label="Direction")
    est_go = gr.Button("Estimate")
    est_out = gr.JSON(label="Estimate")

    def quantity_choices() -> Any:
        opts = store.bench().estimate_options()
        return gr.update(
            choices=[
                (
                    f"{o['domain']} · {o['entity']} · {o['variable']} ({o['unit']}), {o['target']}",
                    json.dumps(o),
                )
                for o in opts
            ]
        )

    def estimate_from_ui(choice: str, x: float, d: str) -> dict:
        if not choice:
            raise gr.Error("pick a quantity first")
        o = json.loads(choice)
        return tools["estimate_probability"](o["domain"], o["entity"], o["variable"], x, d)

    demo.load(quantity_choices, None, quantity, **private)
    est_go.click(estimate_from_ui, [quantity, threshold, direction], est_out, **private)


def build_demo(store: Store, gpu: PairScorer, cfg: dict[str, Any] | None = None) -> gr.Blocks:
    """The Gradio app. Only the original five tools are exposed through the API and MCP."""
    cfg = cfg or config()
    tools = make_tools(store)
    ns = cfg.get("namespace") or "<namespace>"
    site = str(cfg["site_url"]).rstrip("/") + "/"
    mcp_url = f"https://{ns.lower()}-forecast-arena.hf.space/gradio_api/mcp/"
    private: dict[str, Any] = {"api_visibility": "private"}
    with gr.Blocks(title="Forecast Arena", analytics_enabled=False) as demo:
        gr.Markdown(
            "# Forecast Arena\n"
            "Can AI predict tomorrow? Compare probabilities published before the answer "
            "existed. This Space reads a copy of the public record. "
            f"[Full site]({site}) · [My contribution]({site}recruiters.html#contribution)"
        )
        with gr.Tab("Compare forecasts"):
            _record_panel(demo, store, site, private)
        with gr.Tab("Guided SQL"):
            _sql_panel(tools, private)
            with gr.Accordion("Estimate a custom threshold", open=False):
                _estimate_panel(demo, store, tools, private)
        with gr.Tab("GPU replay"):
            _gpu_panel(demo, store, gpu, cfg, private)
        with gr.Tab("MCP tools"):
            gr.Markdown(
                "### Connect your AI client\n"
                "This Space exposes five read-only tools. Try `list_questions`, then pass "
                "a question ID to `get_question`. "
                f"The available tools are {', '.join(TOOLS)}.\n\n"
                f"Address · `{mcp_url}`\n\n```json\n"
                + json.dumps({"mcpServers": {"forecast-arena": {"url": mcp_url}}}, indent=2)
                + "\n```\nGPU replay is available only in the interface."
            )
        gr.Markdown(footer(cfg, include_hash=False))
        with gr.Accordion("Technical details · code version", open=False):
            gr.Markdown(f"Code commit `{cfg.get('code_commit') or 'unknown'}`")
        for name in TOOLS:
            gr.api(tools[name], api_name=name)
    return demo


# ----- the real GPU path (not run in CI) -------------------------------------------------------


# The loaded model. A @spaces.GPU call runs in a forked worker that receives its arguments
# pickled; ZeroGPU puts the real weights on the GPU only for the tensors the worker inherits (the
# objects `.to("cuda")` turned into fakes at start-up). A model passed as an argument arrives as a
# pickled copy of the fakes: zero-filled CPU tensors (spaces 0.52.1, `zero/torch/patching.py`).
# So the GPU functions take only strings and read the model from here.
_PAIR: GpuPair | None = None


class GpuPair:
    """Qwen2.5-1.5B-Instruct with the QLoRA adapter switched on and off, in fp16 (the Space's
    runtime) or 4-bit NF4 (the recorded run's). Heavy imports stay inside; nothing here runs in
    CI."""

    def __init__(self, cfg: dict[str, Any], four_bit: bool = True) -> None:
        from peft import PeftModel
        from transformers import AutoTokenizer

        from arena.lab.finetune.format import answer_token_ids
        from arena.lab.finetune.load import load_base, move_stragglers

        repo = f"{cfg['namespace']}/forecast-arena-qwen2.5-1.5b-qlora"
        base_id, revision = cfg["base_model"], cfg["base_revision"]
        self.tok = AutoTokenizer.from_pretrained(base_id, revision=revision)
        base = load_base(base_id, revision=revision, four_bit=four_bit)
        if not four_bit:
            base = base.to("cuda")
        # Read the adapter on the CPU: on ZeroGPU a GPU exists only inside a @spaces.GPU call, and
        # PEFT would otherwise load it straight onto "cuda" at start-up ("No CUDA GPUs are
        # available", 2026-12-16). The weights then go where the base model's layers are.
        self.model = PeftModel.from_pretrained(base, repo, torch_device="cpu")
        # Whatever the load left on the CPU goes to "cuda" now, at start-up, where ZeroGPU tracks
        # it; inside a GPU call the input embedding was still on the CPU (2026-12-16).
        moved = move_stragglers(self.model, "cuda")
        sys.stderr.write(f"moved to cuda at start-up: {', '.join(moved) or 'nothing'}\n")
        self.model.eval()
        self.yes_id, self.no_id = answer_token_ids(self.tok)
        self.four_bit = four_bit
        self.calls = 0  # GPU calls served by this process (the check records it: 0 is cold)
        global _PAIR
        _PAIR = self  # where the GPU functions find it (see `_PAIR`)

    def margins(self, system: str, user: str) -> dict[str, float]:
        self.calls += 1
        return _gpu_margins(system, user)

    def margins_many(self, items: list[tuple[str, str]]) -> dict[str, Any]:
        self.calls += 1
        return _gpu_margins_many(items)

    def environment(self) -> dict[str, Any]:
        import peft
        import torch
        import transformers

        return {
            "dtype": "nf4" if self.four_bit else "float16",
            "torch": torch.__version__,
            "transformers": transformers.__version__,
            "peft": peft.__version__,
        }


def _loaded() -> GpuPair:
    if _PAIR is None:
        raise RuntimeError("the model is not loaded")
    return _PAIR


def _margin_pass(system: str, user: str) -> dict[str, float]:
    pair = _loaded()
    _on_gpu(pair)
    return _margins_of(pair, system, user)


def _many_pass(items: list[tuple[str, str]]) -> dict[str, Any]:
    import torch

    pair = _loaded()
    _on_gpu(pair)
    return {
        "margins": [_margins_of(pair, system, user) for system, user in items],
        "device": torch.cuda.get_device_name(0),
    }


def _on_gpu(pair: GpuPair) -> None:
    from arena.lab.finetune.load import move_stragglers

    # A guard, logged: with the model read from `_PAIR` ZeroGPU has put every weight on the GPU
    # and this moves nothing. It moved every layer while the model was passed as an argument.
    moved = move_stragglers(pair.model, "cuda")
    if moved:
        sys.stderr.write(f"moved to cuda in the GPU call: {', '.join(moved)}\n")


def _margins_of(pair: GpuPair, system: str, user: str) -> dict[str, float]:
    import torch

    from arena.lab.finetune.format import prompt_text

    ids = pair.tok.encode(prompt_text(pair.tok, system, user), add_special_tokens=False)
    x = torch.tensor([ids], device="cuda")
    out: dict[str, float] = {}
    with torch.no_grad():
        logits = _checked(pair.model(input_ids=x, logits_to_keep=1).logits[0, -1].float())
        out["qlora_1_5b"] = float(logits[pair.yes_id] - logits[pair.no_id])
        with pair.model.disable_adapter():
            logits = _checked(pair.model(input_ids=x, logits_to_keep=1).logits[0, -1].float())
        out["base_1_5b"] = float(logits[pair.yes_id] - logits[pair.no_id])
    return out


def _checked(logits: Any) -> Any:
    """All-zero logits mean zero weights (a model that never reached the GPU): an error, never a
    margin of 0, which would read as p = 0.5 (I6; the calibration run of 2026-12-16)."""
    if float(logits.abs().max()) == 0.0:
        raise RuntimeError("the model returned all-zero logits; its weights are not loaded")
    return logits


try:  # ZeroGPU: the decorator asks for a GPU for at most GPU_SECONDS per call
    import spaces

    _gpu_margins = spaces.GPU(duration=GPU_SECONDS)(_margin_pass)
    _gpu_margins_many = spaces.GPU(duration=CALIBRATION_GPU_SECONDS)(_many_pass)
except ImportError:  # local runs and CI
    _gpu_margins = _margin_pass
    _gpu_margins_many = _many_pass


def main() -> None:
    """Start the Space: the public Hub copy, the GPU model, the MCP server."""
    cfg = config()
    if not cfg.get("namespace"):
        raise SystemExit("no namespace: space_config.json or ARENA_HF_NAMESPACE")
    four_bit = cfg.get("runtime", SPACE_RUNTIME) == RECORDED_RUNTIME
    demo = build_demo(Store(HubSource(cfg["namespace"])), GpuPair(cfg, four_bit), cfg)
    demo.launch(mcp_server=True)


if __name__ == "__main__":
    main()
