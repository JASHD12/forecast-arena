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
        self.fail, self.calls = fail, 0

    def margins(self, system: str, user: str) -> dict[str, float]:
        self.calls += 1
        if self.fail:
            raise RuntimeError("ZeroGPU quota used up")
        return {arm: _fake_margin(user, arm) for arm in MAPS}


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
}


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
    failed = app.make_replay(store, FakePair(fail=True), CFG)(rows[0].id, "")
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
        def __getitem__(self, key: Any) -> Any:
            return self if isinstance(key, tuple) else {1: 2.0, 2: 0.5}[key]

        def float(self) -> Any:
            return self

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
    out = app._margin_pass(pair, "sys", "user")
    assert events[0] == "move cuda" and events.count("forward") == 2
    assert out == {"qlora_1_5b": 1.5, "base_1_5b": 1.5}
