"""T661: the ForecastBench entry (lab/prereg/forecastbench-r1.md). No network, no model call."""

from __future__ import annotations

import ast
import json
from dataclasses import replace
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
import yaml
from click.testing import CliRunner

from arena.cli import main
from arena.external.forecastbench import classical, llm, submission
from arena.external.forecastbench.questions import (
    FBQuestion,
    NotPublished,
    QuestionFileError,
    QuestionSet,
    fetch,
    parse,
)
from arena.llm.client import LLMError, Usage
from arena.llm.spend import SpendController
from arena.sources.http import HttpClient, HttpResponse

ROOT = Path(__file__).resolve().parents[2]
SAMPLE = ROOT / "tests" / "fixtures" / "forecastbench" / "2026-12-20-llm-sample.json"
DUE = date(2026, 12, 20)
PACKAGE = ROOT / "src" / "arena" / "external"


@pytest.fixture
def qs() -> QuestionSet:
    return parse(SAMPLE.read_bytes())


def _question(**kw: Any) -> FBQuestion:
    base: dict[str, Any] = dict.fromkeys(
        ("resolution_criteria", "background", "market_criteria", "opened", "closes"), ""
    )
    base |= {"id": "a", "source": "acled", "question": "Will there be more?", "dates": ()}
    base |= {"frozen_on": "2026-12-16", "freeze_value": "", "freeze_explanation": ""}
    return FBQuestion(**(base | kw))


def _doc(**changes: Any) -> bytes:
    doc = json.loads(SAMPLE.read_bytes())
    doc.update(changes)
    return json.dumps(doc).encode()


# ---- questions ---------------------------------------------------------------------------------


def test_real_questions_are_sorted_by_whether_they_ask_for_dates(qs: QuestionSet) -> None:
    assert (qs.due, qs.name, len(qs.questions)) == (DUE, "2026-12-20-llm.json", 16)
    assert {q.source for q in qs.of_kind("market")} == {"kalshi", "polymarket", "metaculus"}
    dataset = qs.of_kind("dataset")
    assert {q.source for q in dataset} == {"serpapi", "acled", "fred", "yfinance", "dbnomics"}
    assert all(q.dates[0] == "2026-12-27" for q in dataset)
    assert "{" not in dataset[0].text(DUE) and "2026-12-20" in dataset[0].text(DUE)


def test_combination_questions_of_older_rounds_are_left_out(qs: QuestionSet) -> None:
    raw = json.loads(SAMPLE.read_bytes())["questions"]
    combined = {**raw[0], "id": [raw[0]["id"], raw[1]["id"]]}
    got = parse(_doc(questions=[*raw, combined]))
    assert len(got.questions) == len(qs.questions) and got.combinations_skipped == 1


@pytest.mark.parametrize(
    "change",
    [
        {"questions": []},
        {"forecast_due_date": "soon"},
        {"questions": [{"id": "x", "source": "fred", "question": "?", "resolution_dates": []}]},
        {"questions": [{"id": "x", "source": "", "question": "?", "resolution_dates": "N/A"}]},
        {"questions": [{"id": "x", "source": "s", "question": "?", "resolution_dates": "N/A"}] * 2},
    ],
)
def test_an_odd_file_is_refused(change: dict[str, Any]) -> None:
    with pytest.raises(QuestionFileError):
        parse(_doc(**change))


def test_fetch_says_when_the_round_is_not_online_yet() -> None:
    def client(status: int, body: bytes) -> HttpClient:
        return HttpClient(
            "test-agent", transport=lambda r: HttpResponse(r.url, status, {}, body), retries=0
        )

    assert fetch(client(200, b"x"), DUE) == b"x"
    with pytest.raises(NotPublished):
        fetch(client(404, b""), DUE)


# ---- the set without a language model ----------------------------------------------------------


def _outcome(due: date, on: date, value: float, **kw: Any) -> classical.Outcome:
    return classical.Outcome(due, on, _question(dates=(on.isoformat(),), **kw), value)


def test_rates_use_no_answer_from_the_future_and_count_rounds_once() -> None:
    old, new = date(2026, 1, 4), date(2026, 1, 18)
    many = [_outcome(old, date(2026, 1, 11), 0.0, freeze_value="1.0", id=str(i)) for i in range(50)]
    late = _outcome(new, date(2026, 1, 25), 1.0, freeze_value="1.0")
    before = classical.build_table([*many, late], date(2026, 1, 25))
    assert before["answers_used"] == 50  # the answer dated on the as-of day is not used
    cell = before["rates"]["acled|above_average|2"]
    assert cell["rounds"] == 1 and cell["p"] == pytest.approx((0 + 2 * 0.5) / 3, abs=1e-4)
    after = classical.build_table([*many, late], date(2026, 1, 26))
    assert after["rates"]["acled|above_average|2"]["p"] == pytest.approx(0.5)


def test_market_questions_take_the_price_in_the_file(qs: QuestionSet) -> None:
    q = qs.of_kind("market")[0]
    assert classical.predict({"rates": {}}, q, DUE) == {None: float(q.freeze_value)}
    for text, want in (("0", 0.01), ("1", 0.99), ("", 0.5), ("LULU: 90", 0.5), ("nan", 0.5)):
        got = classical.predict({"rates": {}}, _question(source="kalshi", freeze_value=text), DUE)
        assert got == {None: want}


def test_sources_without_a_proven_rate_get_one_half(qs: QuestionSet) -> None:
    table = json.loads((ROOT / "lab/data/forecastbench/classical-r1.json").read_text())
    for q in qs.of_kind("dataset"):
        got = classical.predict(table, q, DUE)
        assert set(got) == set(q.dates)
        assert (set(got.values()) == {0.5}) == (q.source in {"fred", "yfinance", "dbnomics"})


# ---- Claude ------------------------------------------------------------------------------------


def _reply(text: str, *, searches: int = 0, stop: str = "end_turn") -> llm.Reply:
    return llm.Reply(text, stop, "m", Usage(1, 1000, 100), searches)


def test_answers_must_cover_exactly_the_dates(qs: QuestionSet) -> None:
    q = qs.of_kind("dataset")[0]
    good = json.dumps({"probabilities": dict.fromkeys(q.dates, 0.2), "reason": "r"})
    assert llm.read_answer("Some prose {not json} " + good, q)[0] == dict.fromkeys(q.dates, 0.2)
    short = json.dumps({"probabilities": {q.dates[0]: 0.2}})
    for bad in (short, "no json", good.replace("0.2", "1.2", 1), good.replace("0.2", "true", 1)):
        with pytest.raises(ValueError, match=r"."):
            llm.read_answer(bad, q)


def test_a_bad_answer_is_asked_once_more_and_both_calls_are_paid(qs: QuestionSet) -> None:
    q, arm = qs.of_kind("market")[0], llm.ARMS["market"]
    replies = iter([_reply("I think 40%", searches=1), _reply('{"probability": 0.4}', searches=2)])
    spend = SpendController(5.0)
    a = llm.ask(q, DUE, arm, lambda *_: next(replies), spend)
    want = 2 * (1000 * 2 + 100 * 10) / 1e6 + 3 * 0.01
    assert a.probabilities == {"final": 0.4} and not a.skip and a.searches == 3
    assert a.cost_usd == pytest.approx(want) and spend.spent == pytest.approx(want)
    assert spend.reserved == pytest.approx(0.0)


def test_failures_are_recorded_with_a_reason_and_never_a_number(qs: QuestionSet) -> None:
    q, arm = qs.of_kind("market")[0], llm.ARMS["market"]

    def fails(*_: object) -> llm.Reply:
        raise LLMError("HTTP 500: down")

    a = llm.ask(q, DUE, arm, fails, SpendController(5.0))
    assert a.probabilities == {} and a.skip.startswith("llm_error")
    assert a.cost_usd > 0  # unknown usage stays charged at its worst case
    refused = llm.ask(q, DUE, arm, lambda *_: _reply("", stop="refusal"), SpendController(5.0))
    assert refused.skip == "refusal" and refused.probabilities == {}
    broke = llm.ask(q, DUE, arm, lambda *_: _reply("{}"), SpendController(0.0001))
    assert broke.skip == "budget_exhausted" and broke.cost_usd == 0


def test_the_cap_covers_searches() -> None:
    spend = SpendController(1.0)
    with_fee, _ = spend.reserve("anthropic", "claude-sonnet-5-6", 0, 0, fees_usd=0.02)
    assert with_fee == pytest.approx(0.02)


def test_a_stopped_run_goes_on_where_it_ended(qs: QuestionSet, tmp_path: Path) -> None:
    store, asked = tmp_path / "answers.jsonl", []

    def caller(arm: llm.Arm, system: str, user: str) -> llm.Reply:
        asked.append(user)
        return llm.canned()(arm, system, user)

    first = llm.sample(qs.questions, 5)
    assert len({q.source for q in first}) == 5  # a pilot takes every source in turn
    llm.run(first, DUE, caller, SpendController(5.0), store, workers=4)
    done = llm.run(qs.questions, DUE, caller, SpendController(5.0), store, workers=4)
    assert len(asked) == len(done) == 16 and not any(a.skip for a in done.values())
    assert llm.load_answers(store) == done


def test_claude_gets_the_search_tool_only_for_markets_and_a_paused_turn_goes_on() -> None:
    sent: list[dict[str, Any]] = []
    block = SimpleNamespace(type="text", text='{"probability": 0.3}', to_dict=lambda: {"t": 1})

    def usage(n: int) -> Any:
        return SimpleNamespace(
            input_tokens=10, output_tokens=5, server_tool_use=SimpleNamespace(web_search_requests=n)
        )

    turns = iter([("pause_turn", 1), ("end_turn", 1), ("end_turn", 0)])

    def create(**kw: Any) -> Any:
        sent.append({**kw, "messages": list(kw["messages"])})
        stop, n = next(turns)
        return SimpleNamespace(content=[block], stop_reason=stop, model="m", usage=usage(n))

    client: Any = SimpleNamespace(messages=SimpleNamespace(create=create))
    caller = llm.ClaudeCaller("k", client=client)
    r = caller(llm.ARMS["market"], "s", "u")
    assert (r.searches, r.usage.requests, r.usage.input_tokens) == (2, 2, 20)
    assert sent[0]["tools"][0]["max_uses"] == 2
    assert sent[1]["messages"][1] == {"role": "assistant", "content": [{"t": 1}]}
    caller(llm.ARMS["dataset"], "s", "u")
    assert "tools" not in sent[2] and sent[2]["model"] == "claude-opus-5-6"


# ---- the files to upload -----------------------------------------------------------------------


def _answers(
    qs: QuestionSet, p: float, leave_out: int = 0, model: str = ""
) -> dict[Any, llm.Answer]:
    return {
        q.key: llm.Answer(
            q.source,
            q.id,
            q.kind,
            model or llm.ARMS[q.kind].model,
            dict.fromkeys(q.dates or ("final",), p),
            prompt="t",
        )
        for q in qs.questions[leave_out:]
    }


def test_three_files_pass_their_own_check(qs: QuestionSet, tmp_path: Path) -> None:
    built = submission.build(qs, {"rates": {}}, _answers(qs, 0.2))
    paths = submission.write(qs, built, "Forecast Arena", "Anonymous 7", tmp_path)
    assert [p.name for p in paths.values()] == [
        "2026-12-20.Forecast Arena.1.json",
        "2026-12-20.anonymous-7.2.json",
        "2026-12-20.anonymous-7.3.json",
    ]
    hidden = json.loads(paths["llm"].read_text())
    assert hidden["organization"] == hidden["model_organization"] == "Anonymous 7"
    doc = json.loads(paths["ensemble"].read_text())
    assert len(doc["forecasts"]) == 6 + 10 * 5 and submission.check(doc, qs) == []
    fred = next(f for f in doc["forecasts"] if f["source"] == "fred")
    assert fred["forecast"] == pytest.approx(1 / 3, abs=1e-6)  # 0.5 and 0.2, half way in log-odds


def test_an_anonymous_entry_puts_its_number_on_all_three_files(
    qs: QuestionSet, tmp_path: Path
) -> None:
    built = submission.build(qs, {"rates": {}}, _answers(qs, 0.2))
    paths = submission.write(qs, built, "Anonymous 7", "Anonymous 7", tmp_path)
    assert [p.name for p in paths.values()] == [
        f"2026-12-20.anonymous-7.{n}.json" for n in (1, 2, 3)
    ]
    for path in paths.values():
        doc = json.loads(path.read_text())
        assert doc["organization"] == doc["model_organization"] == "Anonymous 7"
        assert "Arena" not in path.read_text() and submission.check(doc, qs) == []


def test_a_file_named_after_claude_must_hold_its_forecasts(qs: QuestionSet, tmp_path: Path) -> None:
    built = submission.build(qs, {"rates": {}}, _answers(qs, 0.2, leave_out=3))
    assert sum(built.missing.values()) == 3 and built.reasons == {"not_asked": 3}
    assert set(submission.write(qs, built, "A", "B", tmp_path)) == {"classical"}


def test_the_names_say_which_model_answered(qs: QuestionSet) -> None:
    both = submission.build(qs, {"rates": {}}, _answers(qs, 0.2)).names
    assert "Claude Opus 5.6 and Claude Sonnet 5.6" in both["ensemble"]
    opus = _answers(qs, 0.2, model="claude-opus-5-6")
    assert "Sonnet" not in str(submission.build(qs, {"rates": {}}, opus).names)
    first = qs.of_kind("market")[0].key
    mixed = {**opus, first: _answers(qs, 0.2)[first]}
    with pytest.raises(ValueError, match="several models"):
        submission.build(qs, {"rates": {}}, mixed)


def test_a_run_does_not_continue_with_another_model(qs: QuestionSet, tmp_path: Path) -> None:
    store, spend = tmp_path / "answers.jsonl", SpendController(5.0)
    llm.run(qs.questions, DUE, llm.canned(), spend, store)
    other = {**llm.ARMS, "market": replace(llm.ARMS["market"], model="claude-opus-5-6")}
    with pytest.raises(ValueError, match="stored market answers"):
        llm.run(qs.questions, DUE, llm.canned(), spend, store, arms=other)


def test_the_check_finds_what_would_be_rejected(qs: QuestionSet) -> None:
    built = submission.build(qs, {"rates": {}}, _answers(qs, 0.2))
    good = submission.document(qs, built.names["llm"], built.sets["llm"], "A")
    rows = good["forecasts"]
    for change, words in (
        ({"forecasts": rows[8:]}, "forecasts present"),
        ({"forecasts": [*rows, rows[0]]}, "2 forecasts"),
        ({"forecasts": [{**rows[0], "forecast": 1.5}, *rows[1:]]}, "not between"),
        ({"forecasts": [*rows, {**rows[0], "id": "else"}]}, "not asked for"),
        ({"question_set": "old.json"}, "question_set"),
        ({"model": ""}, "`model` is missing"),
    ):
        assert any(words in p for p in submission.check({**good, **change}, qs)), words
    with pytest.raises(ValueError, match="organisation"):
        submission.file_name(qs, "a/b", 1)


# ---- commands, workflow, rules -----------------------------------------------------------------


def test_dry_run_from_question_file_to_checked_files(tmp_path: Path) -> None:
    runner, answers, out = CliRunner(), tmp_path / "answers.jsonl", tmp_path / "out"
    q = ["--questions", str(SAMPLE)]
    ran = runner.invoke(main, ["forecastbench", "run", *q, "--answers", str(answers)])
    assert ran.exit_code == 0, ran.output
    assert "2 searches): 6 of 6 answered" in ran.output
    assert "0 searches): 10 of 10 answered" in ran.output and "whole round" in ran.output
    names = ["--organization", "Forecast Arena", "--anonymous", "Anonymous 7"]
    table = ["--table", str(ROOT / "lab/data/forecastbench/classical-r1.json")]
    made = runner.invoke(
        main,
        [
            "forecastbench",
            "build",
            *q,
            "--answers",
            str(answers),
            *names,
            *table,
            "--out",
            str(out),
        ],
    )
    assert made.exit_code == 0, made.output
    files = sorted(str(p) for p in out.iterdir())
    checked = runner.invoke(main, ["forecastbench", "check", *files, *q])
    assert checked.exit_code == 0 and checked.output.count(": ok") == 3


def test_real_calls_are_refused_outside_actions(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    args = ["forecastbench", "run", "--questions", str(SAMPLE), "--mode", "real"]
    got = CliRunner().invoke(main, [*args, "--answers", str(tmp_path / "a.jsonl")])
    assert got.exit_code == 1 and "S8" in got.output


def test_the_entry_never_touches_the_live_record() -> None:
    def imports(path: Path) -> set[str]:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        named = {n.module or "" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
        return named | {
            a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names
        }

    for path in PACKAGE.rglob("*.py"):
        assert not {i for i in imports(path) if i.startswith(("arena.ledger", "arena.ops"))}
    users = {
        p.relative_to(ROOT / "src/arena").as_posix()
        for p in (ROOT / "src/arena").rglob("*.py")
        if PACKAGE not in p.parents and any(i.startswith("arena.external") for i in imports(p))
    }
    assert users == {"cli/forecastbench_cmds.py"}


def test_the_workflow_is_manual_capped_and_shows_the_key_to_one_step() -> None:
    text = (ROOT / ".github/workflows/forecastbench.yml").read_text(encoding="utf-8")
    doc = yaml.safe_load(text)
    assert set(doc.get("on", doc.get(True))) == {"workflow_dispatch"}
    assert doc["permissions"] == {"contents": "read", "actions": "read"}
    steps = doc["jobs"]["forecast"]["steps"]
    with_key = [s for s in steps if "secrets.ARENA_LLM_API_KEY" in json.dumps(s)]
    assert len(with_key) == 1 and "forecastbench run" in with_key[0]["run"]
    assert text.count("secrets.") == 1
    assert not [s for s in steps if "${{ inputs." in s.get("run", "")]  # inputs come through env
