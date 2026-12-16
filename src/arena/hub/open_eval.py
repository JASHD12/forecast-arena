"""Open-weights arm through Hugging Face Inference Providers (T587; prereg hf-open-r1).

Three open-licence models, picked on 2026-12-16 by the written rule of the pre-registration from
the public model list of the router, answer the `llm_context` prompt on exactly the questions the
Claude Haiku 5.5 comparator answered (two committed result files, pinned by SHA-256). Each model
is reached through one pinned provider (`model:provider`), under one hard US dollar cap shared by
the whole run (`SpendController`), and the run is refused when it could take the month's Hugging
Face credit past its limit. Evaluation only: nothing here touches a live forecaster (I4, I8).

The Hugging Face spend is kept out of the lab budget (`lab-*.json`, US$6.50): its results are
`hf-*.json` files with their own monthly limit, the US$2 of compute credit in the PRO plan.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from arena.hub import HubError

ROUTER = "https://router.huggingface.co/v1"
PREREG = "lab/prereg/hf-open-r1.md"
#: The PRO plan's monthly compute credit; automatic recharge stays off (H101).
HF_MONTHLY_CREDIT_USD = 2.00
#: Hard cap of one open-weights run (T588).
OPEN_CAP_USD = 0.80
#: Highest cost of the GPU serving jobs of T589 (three jobs of 45 minutes on t4-small).
SERVE_CAP_USD = 0.90
OUT_TOKENS = 4096


@dataclass(frozen=True)
class OpenModel:
    """A model of the arm, pinned at selection time."""

    model: str  # Hub model id
    provider: str  # the one Inference Provider used
    hub_sha: str  # model repository commit at selection
    licence: str
    parameters: int
    price: tuple[float, float]  # USD per 1M input, output tokens (router list, 2026-12-16)
    extra: Mapping[str, Any] = field(default_factory=dict)

    @property
    def routed(self) -> str:
        """The `model` string sent to the router."""
        return f"{self.model}:{self.provider}"


MODELS: tuple[OpenModel, ...] = (
    OpenModel(
        "deepseek-ai/DeepSeek-V4.1-Flash",
        "relace",
        "314113f8a7dadb388215396ba5fbee2c610a04d6",
        "mit",
        763_205_315_794,
        (0.15, 0.20),
        {"reasoning_effort": "none"},
    ),
    OpenModel(
        "Qwen/Qwen3-235B-A22B-Instruct-2507",
        "deepinfra",
        "ac9c66cc9b46af7306746a9250f23d47083d689e",
        "apache-2.0",
        235_093_634_560,
        (0.09, 0.55),
    ),
    OpenModel(
        "zai-org/GLM-4.7-Flash",
        "cloudflare",
        "7dd20894a642a0aa287e9827cb1a1f7f91386b67",
        "mit",
        31_221_488_576,
        (0.0605, 0.40),
    ),
)

#: golden set -> (comparator result file, its sha256, golden sha256)
COMPARATORS: dict[str, tuple[str, str, str]] = {
    "power-2026-11a.jsonl": (
        "evals/results/eval-20261129T105754.json",
        "8ef205db939076a894b4f2276ebd5a9c6ea1638fa4e0ecd691588f638a2c63ec",
        "fd31d14b6c5123b30e1c95c18063b28dd41718414af7826d1de02da48801ceac",
    ),
    "replay-weather-attention-2026-11-25.jsonl": (
        "evals/results/eval-20261129T110756.json",
        "382d363e4dfec2a9b71c4d1f1d04a929c6cd54f8858b379e89f759c408054da4",
        "4bd18abc3c0bf65560959ed464eaf2fe003575ff8d617765f36242036f68fd0a",
    ),
}


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def comparator_ids(root: Path, golden: str) -> list[str]:
    """Question ids the Haiku `llm_context` comparator answered on `golden` (file checked)."""
    rel, pin, _ = COMPARATORS[golden]
    path = root / rel
    if _sha(path) != pin:
        raise HubError(f"{rel} changed since the pre-registration (sha256 differs)")
    rows = json.loads(path.read_text(encoding="utf-8"))["rows"]
    return sorted({r["question_id"] for r in rows if r["variant"] == "llm_context"})


def hf_spent(results_dir: Path, month: str) -> float:
    """Hugging Face spend recorded in `hf-*.json` results created in `month` (YYYY-MM)."""
    total = 0.0
    for p in sorted(results_dir.glob("hf-*.json")):
        data = json.loads(p.read_text(encoding="utf-8"))
        if str(data.get("created_at", ""))[:7] == month:
            total += float(data.get("cost_usd") or 0.0)
    return round(total, 6)


def check_hf_budget(
    results_dir: Path, month: str, adding: float, limit: float = HF_MONTHLY_CREDIT_USD
) -> float:
    """Refuse a run whose cap could take the month's Hugging Face spend past `limit`."""
    spent = hf_spent(results_dir, month)
    if spent + adding > limit + 1e-9:
        raise HubError(
            f"Hugging Face credit: {spent:.2f} USD spent in {month}, a run capped at "
            f"{adding:.2f} USD could pass the monthly {limit:.2f} USD"
        )
    return spent


def hf_price(provider: str, model: str) -> tuple[float, float] | None:
    """Price rows of the pinned models only (anything else is refused, never guessed)."""
    for m in MODELS:
        if model == m.routed:
            return m.price
    return None


def run_open_eval(
    root: Path,
    goldens: Sequence[str],
    make_client: Callable[[OpenModel], Any],
    clock: Any,
    *,
    cap_usd: float = OPEN_CAP_USD,
    models: Sequence[OpenModel] = MODELS,
) -> tuple[list[dict[str, Any]], float]:
    """Every model on every golden set's comparator questions, under one USD cap.

    Returns the eval results (one per model and set, in the format of `arena eval run`) and the
    dollars spent. Calls the cap cannot cover become `budget_exhausted` skips (I6)."""
    from arena.evals.golden import load
    from arena.evals.run import EvalCaps, run
    from arena.llm.spend import SpendController

    spend = SpendController(cap_usd, price=hf_price)
    out: list[dict[str, Any]] = []
    for golden in goldens:
        items, sha = load(root / "evals" / "golden" / golden)
        if sha != COMPARATORS[golden][2]:
            raise HubError(f"{golden} changed since the pre-registration")
        ids = set(comparator_ids(root, golden))
        chosen = [i for i in items if i.question.question_id in ids]
        if len(chosen) != len(ids):
            raise HubError(f"{golden}: comparator questions missing from the golden set")
        for m in models:
            res = run(
                chosen,
                {"llm_context": make_client(m)},
                clock,
                golden=golden,
                golden_sha256=sha,
                caps=EvalCaps(
                    max_requests=2 * len(chosen),
                    max_tokens=len(chosen) * (8_000 + OUT_TOKENS),
                    max_output_tokens=OUT_TOKENS,
                ),
                spend=spend,
            )
            res["open_model"] = {
                "model": m.model,
                "provider": m.provider,
                "hub_sha": m.hub_sha,
                "licence": m.licence,
                "parameters": m.parameters,
                "price_usd_per_mtok": list(m.price),
            }
            out.append(res)
    return out, round(spend.spent, 6)


EXCLUDED_WORDS = ("coder", "guard", "vl", "vision", "ui-tars")
CUTOFF = "2026-11-01"


def select_models(candidates: Sequence[Mapping[str, Any]], k: int = 3) -> list[str]:
    """Steps 2 to 4 of the selection rule on the saved candidates (step 1 was the price filter).

    Licence MIT or Apache-2.0, repository unchanged since before `CUTOFF`, not a model made for
    another job, then the largest per maker, the first `k` makers."""

    def excluded(model_id: str) -> bool:
        name = model_id.lower().split("/", 1)[1]
        return any(w in name.replace("_", "-").split("-") or w in name for w in EXCLUDED_WORDS)

    ok = [
        c
        for c in candidates
        if c.get("licence") in ("apache-2.0", "mit")
        and str(c.get("lastModified") or "9999")[:10] < CUTOFF
        and c.get("params")
        and not excluded(str(c["id"]))
    ]
    ok.sort(key=lambda c: (-int(c["params"]), str(c["id"])))
    picked: list[str] = []
    makers: set[str] = set()
    for c in ok:
        maker = str(c["id"]).split("/", 1)[0]
        if maker not in makers:
            makers.add(maker)
            picked.append(str(c["id"]))
    return picked[:k]
