"""T561: the Space app with a local copy and a fake model (CI job `space`; no torch, no network)."""

from __future__ import annotations

import importlib.util
import json
import math
import re
import shutil
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

gr = pytest.importorskip("gradio")

from arena.hub.dataset import build_dataset  # noqa: E402
from arena.hub.replay import LABEL  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "apps" / "hf_space"


def _load_app() -> ModuleType:
    spec = importlib.util.spec_from_file_location("hf_space_app", APP / "app.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules["hf_space_app"] = mod
    spec.loader.exec_module(mod)
    return mod


app = _load_app()
MAPS = {"base_1_5b": (0.1, -0.2), "qlora_1_5b": (2.0, 0.5)}


def _sig(x: float) -> float:
    return 1 / (1 + math.exp(-x))


def _fake_margin(text: str, arm: str) -> float:
    return (len(text) % 17) / 4 - 2 + (0.5 if arm == "qlora_1_5b" else 0.0)


class FakePair:
    def __init__(self, fail: bool = False) -> None:
        self.fail, self.calls, self.seen = fail, 0, []

    def margins(self, system: str, user: str) -> dict[str, float]:
        self.calls += 1
        self.seen.append(user)
        if self.fail:
            raise RuntimeError("ZeroGPU quota used up")
        return {arm: _fake_margin(user, arm) for arm in MAPS}

    def margins_many(self, items: list[tuple[str, str]]) -> dict[str, Any]:
        self.calls += 1
        if self.fail:
            raise RuntimeError("ZeroGPU quota used up")
        self.seen.extend(user for _, user in items)
        return {
            "margins": [{arm: _fake_margin(u, arm) for arm in MAPS} for _, u in items],
            "device": "fake GPU",
        }

    def environment(self) -> dict[str, Any]:
        return {"dtype": "float16", "torch": "fake"}


@pytest.fixture(scope="module")
def store(tmp_path_factory: pytest.TempPathFactory) -> Any:
    sys.path.insert(0, str(ROOT / "tests" / "e2e"))
    from test_e2e import run_schedule

    tmp = tmp_path_factory.mktemp("space")
    ledger = run_schedule(tmp / "ledger")
    ds = tmp / "ds"
    build_dataset(ledger, ds, results_dir=ROOT / "evals" / "results", namespace="ns")
    sft = tmp / "sft"
    (sft / "data").mkdir(parents=True)
    rows = []
    for split in ("test_oct", "test_nov"):
        shutil.copy(ROOT / "lab" / "data" / "forecast-sft" / f"{split}.jsonl.gz", sft / "data")
    shutil.copy(
        ROOT / "lab" / "data" / "forecast-sft" / "val.jsonl.gz",
        sft / "data" / "validation.jsonl.gz",
    )
    from arena.hub.replay import load_rows

    rows = load_rows(sft)
    scores = []
    for arm, (a, b) in MAPS.items():
        for i, m in enumerate((-1.0, 0.0, 1.0)):
            scores.append(
                {"id": f"v{i}", "split": "val", "variant": arm, "margin": m, "p": _sig(a * m + b)}
            )
        for r in rows[:5]:
            m = _fake_margin(r.user, arm)
            scores.append(
                {"id": r.id, "split": r.split, "variant": arm, "margin": m, "p": _sig(a * m + b)}
            )
    (tmp / "scores.jsonl").write_text("".join(json.dumps(s) + "\n" for s in scores))
    return app.Store(app.LocalSource(ds, sft, tmp / "scores.jsonl"))


CFG = {
    "namespace": "Jash700",
    "site_url": "https://example.invalid/fa/",
    "code_commit": "abc",
    "parity": None,
    "runtime": "nf4",  # the recorded run's runtime: maps read back from the record
}
FP16 = {**CFG, "runtime": "fp16", "calibration": None}


def test_mcp_schema_lists_exactly_the_five_tools(
    store: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SPACE_ID", raising=False)
    from gradio.mcp import GradioMCPServer

    demo = app.build_demo(store, FakePair(), CFG)
    server = GradioMCPServer(demo)
    assert sorted(server.tool_to_endpoint) == sorted(app.TOOLS)
    info = demo.get_api_info()["named_endpoints"]
    assert sorted(k.lstrip("/") for k in info) == sorted(app.TOOLS)
    est = info["/estimate_probability"]["parameters"]
    assert [p["parameter_name"] for p in est] == [
        "domain",
        "entity",
        "variable",
        "threshold",
        "direction",
    ]


def test_every_tool_answers(store: Any) -> None:
    tools = app.make_tools(store)
    qs = tools["list_questions"]("", "all", 5)
    assert len(qs) == 5
    q = tools["get_question"](qs[0]["question_id"])
    assert q["question_id"] == qs[0]["question_id"] and "forecasts" in q
    assert tools["leaderboard"]("")["rows"]
    out = tools["run_sql"](app.SQL_EXAMPLES[0])
    assert out["columns"] == ["forecaster_id", "forecasts"]
    for sql in app.SQL_EXAMPLES:
        tools["run_sql"](sql)
    with pytest.raises(gr.Error):
        tools["run_sql"]("DELETE FROM forecasts")
    with pytest.raises(gr.Error):
        tools["get_question"]("nope")
    with pytest.raises(gr.Error):
        tools["list_questions"]("", "closed", 5)
    with pytest.raises(gr.Error, match="Refused"):
        tools["estimate_probability"]("crypto", "bitcoin", "close", 1.0, "above")


def test_record_tab(store: Any) -> None:
    stamp, open_rows, resolved, board = app.record_view(store)
    assert "last sealed day 2026-10-25" in stamp
    assert resolved and all(r[3] in ("YES", "NO") for r in resolved)
    assert board and board[0][0]
    for row in open_rows:
        assert row[3] == "not locked yet" or "%" in row[3]


def test_replay_matches_the_record_and_never_invents(store: Any) -> None:
    rows = store.rows()
    choices = app.row_choices(store)
    assert len(choices) == len(rows) and choices[0][1] == rows[0].id
    pair = FakePair()
    run = app.make_replay(store, pair, CFG)
    out = run(rows[0].id, rows[0].user)
    assert out["label"] == LABEL and out["parity"] == app.NOT_CHECKED
    for arm in MAPS:
        assert out["arms"][arm]["difference"] == 0.0
    assert pair.calls == 1  # both arms in one GPU call
    edited = run(rows[0].id, rows[0].user + " edited")
    assert edited["edited"] and "recorded_probability" not in edited["arms"]["qlora_1_5b"]
    assert {"outcome", "base_rate", "parity"}.isdisjoint(edited)
    assert "Edited prompt" in edited["label"]
    for blank in ("", "  \n"):
        with pytest.raises(gr.Error, match="Enter a prompt"):
            run(rows[0].id, blank)
    assert pair.calls == 2  # neither blank input triggers a GPU call
    failed = app.make_replay(store, FakePair(fail=True), CFG)(rows[0].id, rows[0].user)
    for arm in MAPS:
        assert set(failed["arms"][arm]) == {"error"}
        assert "quota" in failed["arms"][arm]["error"]
    with pytest.raises(gr.Error):
        run("unknown", "")


def test_footer_uses_the_site_notice_word_for_word(store: Any) -> None:
    base = (ROOT / "src" / "arena" / "site" / "templates" / "base.html").read_text()
    para = re.search(r"<p><strong>Research project, not advice\.</strong>.*?</p>", base, re.S)
    assert para
    words = re.sub(r"<[^>]+>", "", para.group(0))
    text = app.footer(CFG)
    assert words in text
    assert "imprint.html" in text and "privacy.html" in text
    assert "keeps no input" in text


def test_store_rereads_only_when_the_ledger_commit_changes(store: Any, tmp_path: Path) -> None:
    clock = [0.0]
    calls = {"commit": 0, "dataset": 0}
    src = store.source

    class Counting:
        def ledger_commit(self) -> str | None:
            calls["commit"] += 1
            return src.ledger_commit()

        def dataset(self) -> Path:
            calls["dataset"] += 1
            return src.dataset()

        def sft(self) -> Path:
            return src.sft()

        def scores(self) -> Path:
            return src.scores()

    s = app.Store(Counting(), monotonic=lambda: clock[0])
    first = s.bench()
    clock[0] = 10
    assert s.bench() is first and calls["commit"] == 1
    clock[0] = 700
    assert s.bench() is first and calls == {"commit": 2, "dataset": 1}


def test_space_files_are_complete() -> None:
    readme = (APP / "README.md").read_text()
    meta = readme.split("---")[1]
    assert "sdk: gradio" in meta and "sdk_version: 6.33.1" in meta and "app_file: app.py" in meta
    assert "python_version: '3.12'" in meta or 'python_version: "3.12"' in meta
    assert "not advice" in readme
    import yaml  # installed with the Space pins; the Hub parses this header as YAML

    card = yaml.safe_load(meta)
    assert isinstance(card, dict) and card["sdk"] == "gradio", "the header must parse as YAML"
    assert len(card["short_description"]) <= 60, "the Hub refuses a longer short_description"
    reqs = (APP / "requirements.txt").read_text().splitlines()
    pins = [r for r in reqs if r and not r.startswith("#")]
    assert pins and all("==" in r for r in pins), "every Space requirement is pinned exactly"
    assert any(r.startswith("transformers==") for r in pins)
    # ZeroGPU accepts only these torch versions (the Space refused 2.15.0 on 2026-12-16; SOURCES).
    torch = next(r for r in pins if r.startswith("torch=="))
    assert torch.split("==")[1] in {"2.13.0", "2.12.1", "2.11.0", "2.10.0", "2.9.1", "2.8.0"}
    assert not any(r.startswith("gradio") for r in pins), "Spaces install gradio from sdk_version"
    assert not any(r.startswith("spaces==") for r in pins), "ZeroGPU installs its own spaces"


def test_launch_serves_the_mcp_schema(store: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """The app starts on localhost and its MCP schema route lists the five tools."""
    monkeypatch.delenv("SPACE_ID", raising=False)
    import httpx

    demo = app.build_demo(store, FakePair(), CFG)
    demo.launch(mcp_server=True, prevent_thread_lock=True, server_name="127.0.0.1", quiet=True)
    try:
        url = demo.local_url.rstrip("/") + "/gradio_api/mcp/schema"
        with httpx.Client(trust_env=False, timeout=30) as client:
            schema = client.get(url).json()
        names = sorted(t["name"] for t in schema)
        assert names == sorted(app.TOOLS)
        sys.path.insert(0, str(ROOT / "scripts"))
        import smoke_space

        monkeypatch.setenv("NO_PROXY", "127.0.0.1,localhost")
        assert smoke_space.check(demo.local_url.rstrip("/")) == []
    finally:
        demo.close()


def test_gpu_pair_reads_the_adapter_on_the_cpu(monkeypatch: pytest.MonkeyPatch) -> None:
    """ZeroGPU has no GPU at start-up: PEFT must not load the adapter onto "cuda" there."""
    import arena.lab.finetune.format as fmt
    import arena.lab.finetune.load as load

    calls: list[tuple[Any, str, dict[str, Any]]] = []

    class FakePeft:
        @staticmethod
        def from_pretrained(base: Any, repo: str, **kwargs: Any) -> Any:
            calls.append((base, repo, kwargs))
            return type("M", (), {"eval": lambda self: None})()

    class FakeTok:
        @staticmethod
        def from_pretrained(*a: Any, **k: Any) -> Any:
            return object()

    monkeypatch.setitem(sys.modules, "peft", type(sys)("peft"))
    monkeypatch.setattr(sys.modules["peft"], "PeftModel", FakePeft, raising=False)
    monkeypatch.setitem(sys.modules, "transformers", type(sys)("transformers"))
    monkeypatch.setattr(sys.modules["transformers"], "AutoTokenizer", FakeTok, raising=False)
    monkeypatch.setattr(load, "load_base", lambda *a, **k: "base")
    moves: list[tuple[Any, str]] = []
    monkeypatch.setattr(load, "move_stragglers", lambda m, d: moves.append((m, d)) or [])
    monkeypatch.setattr(fmt, "answer_token_ids", lambda tok: (1, 2))
    cfg = {"namespace": "ns", "base_model": "b", "base_revision": "r"}
    app.GpuPair(cfg, four_bit=True)
    assert calls == [("base", "ns/forecast-arena-qwen2.5-1.5b-qlora", {"torch_device": "cpu"})]
    assert [d for _, d in moves] == ["cuda"], "whatever the load left on the CPU goes to cuda"


def test_margin_pass_moves_what_is_left_on_the_cpu_before_the_forward(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Inside a ZeroGPU call the tied input embedding was still on the CPU (2026-12-16)."""
    import contextlib

    import arena.lab.finetune.format as fmt
    import arena.lab.finetune.load as load

    events: list[str] = []

    class Logits(list):  # logits[0, -1] -> itself; .float() -> itself; [token] -> a number
        top = 2.0

        def __getitem__(self, key: Any) -> Any:
            return self if isinstance(key, tuple) else {1: 2.0, 2: 0.5}[key]

        def float(self) -> Any:
            return self

        def abs(self) -> Any:
            return self

        def max(self) -> float:
            return self.top

    class Model:
        def __call__(self, **kw: Any) -> Any:
            events.append("forward")
            return type("Out", (), {"logits": Logits()})()

        def disable_adapter(self) -> Any:
            return contextlib.nullcontext()

    fake_torch = type(sys)("torch")
    fake_torch.tensor = lambda data, device: data  # type: ignore[attr-defined]
    fake_torch.no_grad = contextlib.nullcontext  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "torch", fake_torch)
    monkeypatch.setattr(fmt, "prompt_text", lambda tok, system, user: user)
    monkeypatch.setattr(load, "move_stragglers", lambda m, d: events.append(f"move {d}") or [])
    tok = type("Tok", (), {"encode": lambda self, text, add_special_tokens: [5, 6]})()
    pair = type("Pair", (), {"tok": tok, "model": Model(), "yes_id": 1, "no_id": 2})()
    monkeypatch.setattr(app, "_PAIR", pair)
    out = app._margin_pass("sys", "user")
    assert events[0] == "move cuda" and events.count("forward") == 2
    assert out == {"qlora_1_5b": 1.5, "base_1_5b": 1.5}
    events.clear()
    fake_torch.cuda = type("Cuda", (), {"get_device_name": staticmethod(lambda i: "G")})  # type: ignore[attr-defined]
    many = app._many_pass([("sys", "a"), ("sys", "b")])
    assert events[0] == "move cuda" and events.count("move cuda") == 1
    assert many == {"margins": [out, out], "device": "G"}
    Logits.top = 0.0  # zero weights: an error, never a margin of 0 (the run of 2026-12-16)
    with pytest.raises(RuntimeError, match="all-zero logits"):
        app._margin_pass("sys", "user")
    monkeypatch.setattr(app, "_PAIR", None)
    with pytest.raises(RuntimeError, match="not loaded"):
        app._margin_pass("sys", "user")


def test_gpu_functions_take_no_model_argument() -> None:
    """ZeroGPU pickles a call's arguments into its worker: a model passed that way arrives as
    zero-filled CPU copies (spaces 0.52.1). The GPU functions take strings only."""
    import inspect

    assert list(inspect.signature(app._margin_pass).parameters) == ["system", "user"]
    assert list(inspect.signature(app._many_pass).parameters) == ["items"]
    src = inspect.getsource(app.GpuPair)
    assert "_gpu_margins(system, user)" in src and "_gpu_margins_many(items)" in src
    assert app.SPACE_RUNTIME == "nf4", "the Space runs the recorded run's runtime"


def test_fp16_replay_refuses_until_its_own_calibration_exists(store: Any) -> None:
    """Brief trap 5: the 4-bit map is never reused, and no test row is scored before the fit."""
    row = store.rows()[0]
    pair = FakePair()
    with pytest.raises(gr.Error, match="No calibration for the fp16 runtime"):
        app.make_replay(store, pair, FP16)(row.id, row.user)
    assert pair.calls == 0, "no test row may reach the model before the calibration"
    own = {"base_1_5b": [0.3, 0.1], "qlora_1_5b": [1.1, -0.4]}
    cfg = {**FP16, "calibration": {"runtime": "fp16", "maps": own}}
    out = app.make_replay(store, pair, cfg)(row.id, row.user)
    for arm, (a, b) in own.items():
        got = out["arms"][arm]
        assert got["probability"] == round(min(0.99, max(0.01, _sig(a * got["margin"] + b))), 4)
    wrong = {**FP16, "calibration": {"runtime": "nf4", "maps": own}}
    with pytest.raises(gr.Error):
        app.make_replay(store, pair, wrong)(row.id, row.user)


def test_calibration_scores_only_validation_rows_and_records_everything(
    store: Any, tmp_path: Path
) -> None:
    from arena.lab.finetune.platt import fit_platt

    pair = FakePair()
    run = app.make_calibration(
        store, pair, FP16, now=lambda: "2026-12-17T00:00:00+00:00", out_dir=tmp_path
    )
    summary, path = run()
    val = store.val_rows()
    assert len(val) == 552 and {r.split for r in val} == {"val"}
    assert pair.calls == 4, "552 rows in chunks of 138"
    assert pair.seen == [r.user for r in val], "every validation row once, no test row"
    record = json.loads(Path(path).read_text())
    assert record["run"] == "hf-space-calib-r1" and record["runtime"] == "fp16"
    assert record["n_rows"] == 552 and len(record["rows"]) == 552
    assert record["environment"]["devices"] == ["fake GPU"]
    manifest = json.loads((ROOT / "hub" / "manifest.json").read_text())
    pinned = next(
        f["sha256_gunzip"]
        for e in manifest["repos"]
        if e["card"] == "sft"
        for f in e["files"]
        if f["split"] == "validation"
    )
    assert record["validation_sha256_gunzip"] == pinned
    outcomes = [r.outcome for r in val]
    for arm in MAPS:
        a, b = fit_platt([_fake_margin(r.user, arm) for r in val], outcomes)
        assert record["maps"][arm] == [round(a, 6), round(b, 6)] == summary["maps"][arm]


def test_a_failed_calibration_call_records_nothing(store: Any, tmp_path: Path) -> None:
    with pytest.raises(gr.Error, match="nothing was recorded"):
        app.make_calibration(store, FakePair(fail=True), FP16, out_dir=tmp_path)()
    assert not list(tmp_path.iterdir())


def test_the_calibration_button_shows_only_while_the_runtime_has_no_maps(store: Any) -> None:
    def buttons(cfg: dict[str, Any]) -> list[str]:
        demo = app.build_demo(store, FakePair(), cfg)
        return [b.value for b in demo.blocks.values() if isinstance(b, gr.Button)]

    label = "Score the validation rows and fit the maps"
    assert label in buttons(FP16)
    done = {**FP16, "calibration": {"runtime": "fp16", "maps": MAPS}}
    assert label not in buttons(done) and label not in buttons(CFG)


def test_the_check_runs_the_frozen_rows_once_each_and_keeps_failures(
    store: Any, tmp_path: Path
) -> None:
    """T563: hf-space-r1 through the GPU tab's own path, timed in the Space process."""
    from arena.hub.bench import bench_rows

    pair = FakePair()
    pair.calls = 3  # GPU calls served before the run are recorded (0 is a cold start)
    ticks = iter(range(100))
    run = app.make_bench(
        store, pair, CFG, clock=lambda: float(next(ticks)), now=lambda: "T", out_dir=tmp_path
    )
    summary, path = run()
    raw = json.loads(Path(path).read_text())
    frozen = [r.id for r in bench_rows(store.rows())]
    assert [r["id"] for r in raw["rows"]] == frozen and len(frozen) == 24
    assert raw["gpu_calls_before"] == 3 and raw["environment"]["device"] == "fake GPU"
    assert pair.seen[: len(frozen)] == [r.user for r in bench_rows(store.rows())]
    assert all(r["seconds"] == 1.0 for r in raw["rows"]) and summary["failed"] == 0
    for r, row in zip(raw["rows"], bench_rows(store.rows()), strict=True):
        assert r["margins"] == {arm: _fake_margin(row.user, arm) for arm in MAPS}
    failing = app.make_bench(store, FakePair(fail=True), CFG, out_dir=tmp_path)
    s2, p2 = failing()
    raw2 = json.loads(Path(p2).read_text())
    assert s2["failed"] == 24 and all(set(r) == {"id", "seconds", "error"} for r in raw2["rows"])


def test_the_check_panel_shows_only_until_its_result_is_published(store: Any) -> None:
    def buttons(cfg: dict[str, Any]) -> list[str]:
        demo = app.build_demo(store, FakePair(), cfg)
        return [b.value for b in demo.blocks.values() if isinstance(b, gr.Button)]

    label = "Run the 24 pre-registered rows"
    assert label in buttons(CFG)
    assert label not in buttons({**CFG, "parity": "Checked against the recorded run: met."})
    assert label not in buttons(FP16)


def test_front_page_uses_copy_scope_and_hides_hashes_in_details(store: Any) -> None:
    card, menu, title, board, _, _, stamp, question = app._front_page(store, CFG["site_url"])
    assert question is not None
    assert menu["value"] == question["question_id"]
    assert board and "base_rate" in {row[0] for row in board}
    expected_scope = store.bench().standings()["scope"].title()
    assert f"{expected_scope} standings" in title
    assert "chain hash" in stamp
    assert "chain hash" not in card
    assert "Verify this forecast" in card
    assert "code commit" not in app.footer(CFG, include_hash=False)
    assert "No scores" in app.board_summary({"scope": "rehearsal", "rows": []})


def test_featured_comparison_respects_batch_lock_void_and_scope(store: Any) -> None:
    from copy import deepcopy

    q = deepcopy(store.bench().get_question(store.bench().questions[0]["question_id"]))
    q.update(
        batch_date="2026-10-25",
        lock_time="2026-10-25T09:30:00+00:00",
        status="open",
        title="<b>unsafe title</b>",
        outcome=None,
    )

    def prediction(name: str, p: float) -> dict:
        return {
            "forecaster": name,
            "name": name,
            "probability": p,
            "created_at": "2026-10-25T09:00:00+00:00",
        }

    q["forecasts"] = [prediction("base_rate", 0.4), prediction("ml", 0.6)]
    late = {**prediction("late", 1.0), "created_at": "2026-10-25T11:30:00+02:00"}
    close = [prediction("base_rate", 0.4), prediction("agent", 0.42), late]
    wide = [prediction("ml", 0.0), prediction("agent", 1.0)]

    class Demo:
        def __init__(self) -> None:
            self.questions = [
                {**q, "question_id": "unready", "batch_date": "2026-10-26", "forecasts": []},
                {**q, "question_id": "voided", "status": "void", "forecasts": wide},
                {**q, "question_id": "only-two-in-time", "forecasts": close},
                {**q, "question_id": "featured"},
                {**q, "question_id": "older", "batch_date": "2026-10-24", "forecasts": wide},
            ]

        def get_question(self, qid: str) -> dict:
            return next(row for row in self.questions if row["question_id"] == qid)

    demo = Demo()
    assert app.featured_question(demo)["question_id"] == "featured"
    assert len(app._published(demo.questions[2])) == 2
    card = app.comparison_card(q, None, CFG["site_url"])
    assert "Rehearsal" in card and "Outcome pending" in card
    assert "40.0%" in card and "60.0%" in card
    assert "<b>unsafe" not in card and "&lt;b&gt;unsafe" in card
    assert "Brier 0." not in card
    resolved = {**q, "status": "resolved", "outcome": "YES", "forecasts": wide}
    scored = app.comparison_card(resolved, "2026-10-25", CFG["site_url"])
    assert "Official" in scored and "Outcome · YES" in scored
    assert "Brier 0.9801" in scored and "Brier 0.0001" in scored
    assert "voided" in app.comparison_card(demo.questions[1], None, CFG["site_url"])
    demo.questions = demo.questions[:2]
    assert app.featured_question(demo) is None


def test_guided_questions_use_existing_read_only_queries(store: Any) -> None:
    tools = app.make_tools(store)
    for (title, help_text), query in zip(app.GUIDES, app.SQL_EXAMPLES, strict=True):
        assert app.guided_sql(title) == (query, help_text)
        output = tools["run_sql"](query)
        msg, table = app.sql_result(output)
        assert "returned" in msg
        assert table == {"headers": output["columns"], "data": output["rows"]}
        assert gr.Dataframe(interactive=False).postprocess(table).headers == output["columns"]
    with pytest.raises(gr.Error):
        app.guided_sql("unknown")
    assert "200" in app.sql_result({**output, "truncated": True})[0]


def test_replay_card_uses_both_arms_without_inventing_a_result(store: Any) -> None:
    row = store.rows()[0]
    run = app.make_replay(store, FakePair(), CFG)
    saved = app.replay_summary(run(row.id, row.user))
    assert "Original model" in saved and "With QLoRA adapter" in saved
    assert saved.count("Recorded ") == 2
    assert saved.count("change 0.00 percentage points") == 2
    assert "Observed outcome" in saved and app.NOT_CHECKED in saved
    edited = app.replay_summary(run(row.id, row.user + " edited"))
    assert "Edited prompt" in edited
    assert "Recorded " not in edited and "Observed outcome" not in edited
    assert app.NOT_CHECKED not in edited and "GPU evaluation replay" not in edited
    failed = app.make_replay(store, FakePair(fail=True), CFG)(row.id, row.user)
    summary = app.replay_summary(failed)
    assert summary.count("No score") == 2
    assert "fa-meter" not in summary
