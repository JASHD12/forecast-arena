"""K5: the byte-level GPT is causal, deterministic, scores once and builds a result file."""

from __future__ import annotations

import json
from pathlib import Path

import torch

from arena.lab.nanoforecaster import run as nf
from arena.lab.nanoforecaster.model import MAX_LEN, PAD, NanoGPT
from arena.lab.tsfm.model import Config

ROOT = Path(__file__).resolve().parents[2]


def test_encoding_is_fixed_length_left_padded_and_keeps_the_question() -> None:
    user = "intro\nQuestion: Will X?\nrule\n" + "d" * 900 + "\n\nAnswer with the JSON object only."
    ids = nf.encode(user)
    assert len(ids) == MAX_LEN and ids[0] == PAD
    assert bytes(i for i in ids if i != PAD).startswith(b"Question: Will X?")


def test_the_model_is_causal() -> None:
    torch.manual_seed(0)
    m = NanoGPT(Config(depth=1)).eval()
    a = torch.randint(0, 256, (1, 20))
    b = a.clone()
    b[0, 15:] = 7
    assert torch.allclose(m(a)[0, :15], m(b)[0, :15], atol=1e-5)


def test_a_tiny_run_is_deterministic_and_builds_the_result() -> None:
    kw = {"depth": 1, "pre_steps": 3, "epochs": 1, "limit": 40}
    a, b = nf.run(ROOT, **kw), nf.run(ROOT, **kw)
    assert a["test"]["test_oct"]["p"] == b["test"]["test_oct"]["p"]
    res = nf.to_result(a, root=ROOT, created_at="t", prereg_sha256="p", data_sha256="d")
    assert "nano / test_oct" in res.metrics and any("H-NF1" in n for n in res.notes)
    json.loads(res.model_dump_json())
