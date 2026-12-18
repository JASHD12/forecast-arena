"""T419/T420: the track-record memory, `recall_memory` and `agent_memory` (FakeLLM only)."""

import json
from datetime import UTC, datetime, timedelta

from test_vision_render import CASES

from arena.agent.memory import AgentMemory
from arena.agent.tools import MEMORY_SPEC, ToolBox
from arena.llm.client import FakeLLM, ToolCall, ToolResults, tool_reply
from arena.memory.store import BIAS_MARGIN, MEMORY_REVISION, MIN_CARD_N, Case, TrackRecordMemory
from arena.models import Forecast

ASOF = datetime(2026, 11, 12, 6, tzinfo=UTC)
GOOD = json.dumps({"probability": 0.6, "rationale": "Trend.", "key_factors": ["trend"]})
Q, CTX = CASES["power"]


def case(i, *, days_ago=3, p=0.7, outcome=1, template=None, domain=None):
    return Case(
        f"c{i}",
        domain or Q.domain,
        template or Q.template,
        f"Earlier question {i}",
        ASOF - timedelta(days=days_ago, hours=i),
        outcome,
        p,
    )


def test_recall_returns_only_cases_resolved_before_the_forecast_time():
    mem = TrackRecordMemory([case(1), case(2, days_ago=-1)])  # the second resolves after asof
    out = mem.recall(Q, ASOF)
    assert [c["question"] for c in out["cases"]] == ["Earlier question 1"]
    assert out["calibration"]["n"] == 1


def test_the_question_itself_is_never_recalled():
    same = Case(Q.question_id, Q.domain, Q.template, "itself", ASOF - timedelta(days=1), 1, 0.9)
    assert TrackRecordMemory([same]).recall(Q, ASOF)["cases"] == []


def test_the_calibration_card_reads_a_bias_only_with_enough_cases():
    few = TrackRecordMemory([case(i, p=0.9, outcome=0) for i in range(MIN_CARD_N - 1)])
    assert "too few" in few.recall(Q, ASOF)["calibration"]["reading"]
    many = TrackRecordMemory([case(i, p=0.9, outcome=0) for i in range(MIN_CARD_N)])
    card = many.recall(Q, ASOF)["calibration"]
    assert "higher" in card["reading"] and card["brier_own"] > card["brier_if_always_yes_rate"]
    close = TrackRecordMemory([case(i, p=0.5, outcome=i % 2) for i in range(MIN_CARD_N)])
    assert "close" in close.recall(Q, ASOF)["calibration"]["reading"]
    assert BIAS_MARGIN > 0


def test_closest_cases_are_the_same_kind_first_then_the_same_domain():
    mem = TrackRecordMemory(
        [
            case(1, template="other", days_ago=1),
            case(2, days_ago=5),
            case(3, domain="weather", template="x", days_ago=1),
        ]
    )
    texts = [c["question"] for c in mem.recall(Q, ASOF, k=5)["cases"]]
    assert texts == ["Earlier question 2", "Earlier question 1"]  # no other domain
    wide = [c["question"] for c in mem.recall(Q, ASOF, k=5, same_domain=False)["cases"]]
    assert wide[0] == "Earlier question 2" and "Earlier question 3" in wide


def test_the_memory_is_a_pure_function_of_its_cases():
    cases = [case(1), case(2, p=None)]
    a, b = TrackRecordMemory(cases), TrackRecordMemory(reversed(cases))
    assert a.fingerprint() == b.fingerprint() and len(a) == 2
    a.add(case(1, p=0.1))  # the first resolution counts
    assert len(a) == 2 and a.fingerprint() == b.fingerprint()
    assert TrackRecordMemory([case(1, p=0.2)]).fingerprint() != a.fingerprint()


def test_the_tool_has_its_own_limit_and_does_not_use_research_calls():
    mem = TrackRecordMemory([case(1)])
    b = ToolBox(
        CTX, ASOF, memory=lambda k, sd: mem.recall(Q, ASOF, k=k, same_domain=sd), max_calls=1
    )
    text, err = b.run(ToolCall("1", "recall_memory", {"k": 3}))
    assert not err and json.loads(text)["data"]["calibration"]["n"] == 1
    assert b.calls_left == 1
    text, err = b.run(ToolCall("2", "recall_memory", {}))
    assert err and "limit" in text
    text, err = ToolBox(CTX, ASOF).run(ToolCall("3", "recall_memory", {}))
    assert err and "no memory" in text


def test_the_trace_holds_no_cases():
    mem = TrackRecordMemory([case(1)])
    b = ToolBox(CTX, ASOF, memory=lambda k, sd: mem.recall(Q, ASOF, k=k, same_domain=sd))
    b.run(ToolCall("1", "recall_memory", {}))
    assert "Earlier question" not in json.dumps(b.compact_trace())


def test_forecast_loop_recalls_memory_and_records_what_it_held():
    mem = TrackRecordMemory([case(1), case(2)])
    fake = FakeLLM([tool_reply(ToolCall("m1", "recall_memory", {})), GOOD])
    f = AgentMemory(fake, per_domain=3, max_tool_calls=3, memory=mem)
    out = f.forecast(Q, CTX, ASOF)
    assert isinstance(out, Forecast) and out.probability == 0.6
    results = next(t for t in fake.calls[1][1] if isinstance(t, ToolResults))
    assert "Earlier question" in json.dumps(results.results)
    assert out.meta["memory"] == MEMORY_REVISION and out.meta["memory_cases"] == 2
    assert out.meta["memory_fingerprint"] == mem.fingerprint()
    assert any(t.name == MEMORY_SPEC.name for t in fake.calls[0][2])


def test_version_and_prompt_name_the_memory_tool():
    f = AgentMemory(FakeLLM([]), per_domain=3)
    assert MEMORY_REVISION in f.version() and "skills-r2" in f.version()
    assert "recall_memory" in f._system(Q)


def test_replay_is_walk_forward_and_recalls_only_answers_that_arrived_before(tmp_path):
    """The harness feeds `agent_memory` in time order; a recall never holds a later outcome."""
    from pathlib import Path

    from arena.clock import FixedClock
    from arena.evals.golden import load
    from arena.evals.run import case_of, memory_from_history, run

    items, sha = load(Path("evals/golden/power-2026-10.jsonl"))
    sample = items[:6]
    history = items[6:]

    def answer(system, turns, tools):
        return GOOD

    res = run(
        sample,
        {"agent_memory": FakeLLM(answer)},
        FixedClock(datetime(2026, 11, 13, 12, tzinfo=UTC)),
        golden="g",
        golden_sha256=sha,
        history=history,
    )
    assert res["metrics"]["agent_memory"]["answered"] == 6
    assert "memory-r1" in res["versions"]["agent_memory"]
    # the order of the rows is by forecast time, then question id
    days = [r["day"] for r in res["rows"]]
    assert days == sorted(days)
    # a memory from history only holds cases whose answer arrives before the question's asof
    mem = memory_from_history(history)
    first = min(sample, key=lambda i: (i.asof, i.question.question_id))
    recalled = mem.recall(first.question, first.asof, k=10)
    assert all(c["resolved"] <= first.asof.date().isoformat() for c in recalled["cases"])
    c = case_of(first, 0.4)
    assert c.resolved_at == first.question.resolve_after and c.probability == 0.4
