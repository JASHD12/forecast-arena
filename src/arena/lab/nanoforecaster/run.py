"""Data, training and scoring of nanoforecaster-r1 (K5)."""

from __future__ import annotations

import gzip
import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np
import torch
from torch.nn import functional as F

from arena.lab.autoresearch import Once
from arena.lab.finetune.train import apply_platt, brier, fit_platt
from arena.lab.nanoforecaster.model import MAX_LEN, PAD, NanoGPT
from arena.lab.tsfm.model import Config

TAIL = 380
STOP = "\n\nAnswer with the JSON"


def read_rows(path: Path) -> list[dict[str, Any]]:
    """Rows of one gzip-compressed jsonl split."""
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def text_of(user: str) -> str:
    """The question sentence plus the tail of the prompt before the answer instruction."""
    q0 = user.find("Question:")
    q1 = user.find("\n", q0) if q0 >= 0 else -1
    question = user[q0:q1] if q0 >= 0 and q1 > q0 else user[:200]
    body = user.split(STOP)[0]
    return question + "\n" + body[-TAIL:]


def encode(user: str) -> list[int]:
    """Bytes of `text_of`, left-padded or truncated (keeping the end) to MAX_LEN."""
    b = list(text_of(user).encode("utf-8"))[-MAX_LEN:]
    return [PAD] * (MAX_LEN - len(b)) + b


def batch(rows: Sequence[Mapping[str, Any]]) -> tuple[torch.Tensor, torch.Tensor]:
    """Ids (n, MAX_LEN) and labels (n,)."""
    x = torch.tensor([encode(r["user"]) for r in rows], dtype=torch.long)
    y = torch.tensor([float(r["outcome"]) for r in rows])
    return x, y


def pretrain(model: NanoGPT, x: torch.Tensor, steps: int, lr: float, bs: int, seed: int) -> float:
    """Next-byte language-model loss on the train texts; returns the last loss."""
    g = torch.Generator().manual_seed(seed)
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=0.01)
    model.train()
    loss = torch.tensor(0.0)
    for _ in range(steps):
        i = torch.randint(0, len(x), (bs,), generator=g)
        ids = x[i]
        logits = model(ids[:, :-1])
        tgt = ids[:, 1:].clone()
        tgt[tgt == PAD] = -100
        loss = F.cross_entropy(logits.reshape(-1, logits.shape[-1]), tgt.reshape(-1))
        opt.zero_grad()
        torch.autograd.backward(loss)
        opt.step()
    return float(loss.detach())


@torch.no_grad()
def margins(model: NanoGPT, x: torch.Tensor, bs: int = 64) -> list[float]:
    """Margins of all rows."""
    model.eval()
    return [float(m) for i in range(0, len(x), bs) for m in model.margin(x[i : i + bs])]


def finetune(  # noqa: PLR0913
    model: NanoGPT,
    xtr: torch.Tensor,
    ytr: torch.Tensor,
    xva: torch.Tensor,
    yva: Sequence[float],
    *,
    epochs: int,
    lr: float,
    bs: int,
    seed: int,
) -> list[dict[str, float]]:
    """Logistic loss on the margin; keeps the epoch with the lowest validation Brier."""
    g = torch.Generator().manual_seed(seed)
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=0.01)
    best, state, log = 9.0, None, []
    for ep in range(epochs):
        model.train()
        order = torch.randperm(len(xtr), generator=g)
        for k in range(0, len(order), bs):
            i = order[k : k + bs]
            loss = F.binary_cross_entropy_with_logits(model.margin(xtr[i]), ytr[i])
            opt.zero_grad()
            torch.autograd.backward(loss)
            opt.step()
        mv = margins(model, xva)
        a, b = fit_platt(mv, yva)
        vb = brier([apply_platt(m, a, b) for m in mv], yva)
        log.append({"epoch": float(ep + 1), "val_brier": round(vb, 4)})
        if vb < best:
            best, state = vb, {k: v.clone() for k, v in model.state_dict().items()}
    if state is not None:
        model.load_state_dict(state)
    return log


def run(
    root: Path,
    *,
    depth: int = 2,
    pre_steps: int = 300,
    epochs: int = 4,
    seed: int = 0,
    limit: int | None = None,
) -> dict[str, Any]:
    """Train and score; the two test sets are scored once."""
    torch.manual_seed(seed)
    np.random.seed(seed)
    d = root / "lab" / "data" / "forecast-sft"
    tr = read_rows(d / "train.jsonl.gz")[:limit]
    va = read_rows(d / "val.jsonl.gz")[:limit]
    xtr, ytr = batch(tr)
    xva, yva = batch(va)
    model = NanoGPT(Config(depth=depth))
    lm = pretrain(model, xtr, pre_steps, 1e-3, 16, seed)
    log = finetune(model, xtr, ytr, xva, yva.tolist(), epochs=epochs, lr=3e-4, bs=16, seed=seed)
    a, b = fit_platt(margins(model, xva), yva.tolist())
    once = Once()
    once.use()  # the test sets are looked at from here; a second run() needs a new Once
    out: dict[str, Any] = {
        "params": model.n_params(),
        "lm_loss": round(lm, 3),
        "epochs": log,
        "platt": (a, b),
        "test": {},
    }
    for name in ("test_oct", "test_nov"):
        rows = read_rows(d / f"{name}.jsonl.gz")[:limit]
        x, y = batch(rows)
        p = [apply_platt(m, a, b) for m in margins(model, x)]
        base = [float(r["base_rate"]) for r in rows]
        out["test"][name] = {
            "n": len(rows),
            "days": [r["batch_date"] for r in rows],
            "p": p,
            "base": base,
            "y": y.tolist(),
        }
    return out


def to_result(
    out: Mapping[str, Any], *, root: Path, created_at: str, prereg_sha256: str, data_sha256: str
) -> Any:
    """The result file: Brier per test set against the base rate, with paired intervals."""
    from arena.lab.results import LabResult
    from arena.scoring.stats import day_block_bootstrap

    ref = json.loads((root / "evals" / "results" / "lab-qlora-r1.json").read_text("utf-8"))
    m: dict[str, dict[str, Any]] = {"nano / size": {"params": out["params"], "n": 0}}
    notes = [
        "EVALUATION, not the live record (I4). One seed, one run; the test sets were scored once.",
    ]
    for name, t in out["test"].items():
        p, base, y = (np.asarray(t[k], dtype=float) for k in ("p", "base", "y"))
        bn, bb = float(np.mean((p - y) ** 2)), float(np.mean((base - y) ** 2))
        diff = day_block_bootstrap(t["days"], list((p - y) ** 2 - (base - y) ** 2))
        m[f"nano / {name}"] = {"n": t["n"], "brier": round(bn, 4)}
        m[f"base_rate / {name}"] = {"n": t["n"], "brier": round(bb, 4)}
        for arm in ("ml", "qlora_1_5b"):
            m[f"{arm} / {name}"] = {
                "n": t["n"],
                "brier": ref["metrics"][f"{arm} / {name}"]["brier"],
            }
        m[f"nano minus base_rate / {name}"] = {
            "n": t["n"],
            "brier": f"{diff.estimate:.4f} [{diff.low:.4f}, {diff.high:.4f}]",
        }
        notes.append(
            f"H-NF1 on {name} (nano beats the base rate, interval below 0): "
            + ("met." if diff.high < 0 else "not met.")
            + f" Brier {bn:.4f} against {bb:.4f}."
        )
        notes.append(
            f"H-NF2 on {name} (nano does not beat ml): "
            + ("met." if bn >= m[f"ml / {name}"]["brier"] else "not met.")
        )
    return LabResult(
        experiment="nanoforecaster-r1",
        title="A tiny byte-level GPT trained from scratch on the yes/no questions (evaluation)",
        created_at=created_at,
        why="the whole language-model pipeline at CPU scale, measured against the base rate",
        prereg_sha256=prereg_sha256,
        dataset_sha256={"forecast-sft": data_sha256},
        metrics=m,
        notes=notes,
        limits=[
            "One seed, 640 bytes of context, a six-template power question set.",
            "Says nothing about larger models.",
        ],
        card="docs/lab/nanoforecaster-r1.md",
    )
