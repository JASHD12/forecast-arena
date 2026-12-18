"""Off-policy evaluation and a contextual bandit on the forecaster record (T522).

Bandit feedback means only the score of the chosen forecaster is seen. The record is full
information (every forecaster answered every question), so the true value of any selection
policy is known and the estimators can be checked against it: IPS, self-normalised IPS (SNIPS),
a direct model (DM) and a doubly robust estimator (DR), the set used by experimentation
platforms. A disjoint LinUCB policy is replayed walk-forward with bandit feedback.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np

from arena.scoring.core import Scored

ARMS = ("base_rate", "persistence", "ml")
DOMAINS = ("power", "weather", "attention", "crypto", "markets")


@dataclass(frozen=True)
class Log:
    """Full-information losses: loss[i, a] is the Brier score of arm a on question i."""

    ids: list[str]
    days: list[str]
    domain: np.ndarray  # (n,) int index into DOMAINS
    loss: np.ndarray  # (n, A)
    probs: np.ndarray  # (n, A)
    y: np.ndarray  # (n,)


def build_log(scored: Sequence[Scored], arms: Sequence[str] = ARMS) -> Log:
    """Questions answered by every arm, ordered by batch day then id."""
    cells: dict[str, dict[str, Scored]] = defaultdict(dict)
    for s in scored:
        if s.forecaster_id in arms:
            cells[s.question_id][s.forecaster_id] = s
    rows = [
        (c[arms[0]].batch_date.isoformat(), qid, c)
        for qid, c in cells.items()
        if all(a in c for a in arms)
    ]
    rows.sort(key=lambda r: (r[0], r[1]))
    probs = np.array([[c[a].probability for a in arms] for _, _, c in rows], float)
    y = np.array([c[arms[0]].outcome for _, _, c in rows], float)
    return Log(
        ids=[r[1] for r in rows],
        days=[r[0] for r in rows],
        domain=np.array([DOMAINS.index(c[arms[0]].domain) for _, _, c in rows]),
        loss=(probs - y[:, None]) ** 2,
        probs=probs,
        y=y,
    )


def fit_target_policy(log: Log, idx: np.ndarray) -> np.ndarray:
    """For each domain, the arm with the lowest mean loss on the questions `idx`."""
    n_arms = log.loss.shape[1]
    pol = np.zeros(len(DOMAINS), int)
    overall = int(np.argmin(log.loss[idx].mean(0)))
    for d in range(len(DOMAINS)):
        sel = idx[log.domain[idx] == d]
        pol[d] = int(np.argmin(log.loss[sel].mean(0))) if len(sel) else overall
    assert n_arms >= 1  # noqa: S101
    return pol


def true_value(log: Log, pol: np.ndarray, idx: np.ndarray) -> float:
    """Mean loss of the policy on the questions `idx` (full information)."""
    return float(np.mean(log.loss[idx, pol[log.domain[idx]]]))


def estimate(
    log: Log, pol: np.ndarray, idx: np.ndarray, chosen: np.ndarray, propensity: float
) -> dict[str, float]:
    """IPS, SNIPS, DM and DR from a log with the arm `chosen` per question in `idx`."""
    dom = log.domain[idx]
    target = pol[dom]
    seen = log.loss[idx, chosen]
    w = (chosen == target) / propensity
    n_arms = log.loss.shape[1]
    # reward model, 2-fold cross-fitted: mean logged loss per (domain, arm) from the other half
    # (fitted on the same log, DR would equal DM exactly), arm mean where a cell is empty
    dm_each = np.zeros(len(idx))
    logged_hat = np.zeros(len(idx))
    fold = np.arange(len(idx)) % 2
    for k in (0, 1):
        tr, te = fold != k, fold == k
        r = np.full((len(DOMAINS), n_arms), np.nan)
        for a in range(n_arms):
            mk = tr & (chosen == a)
            arm_mean = seen[mk].mean() if mk.any() else seen[tr].mean()
            for d in range(len(DOMAINS)):
                m = mk & (dom == d)
                r[d, a] = seen[m].mean() if m.any() else arm_mean
        dm_each[te] = r[dom[te], target[te]]
        logged_hat[te] = r[dom[te], chosen[te]]
    return {
        "ips": float(np.mean(w * seen)),
        "snips": float(np.sum(w * seen) / np.sum(w)) if np.sum(w) > 0 else float("nan"),
        "dm": float(np.mean(dm_each)),
        "dr": float(np.mean(dm_each + w * (seen - logged_hat))),
    }


def simulate(
    log: Log, pol: np.ndarray, idx: np.ndarray, n_sims: int = 500
) -> dict[str, dict[str, float]]:
    """Bias and RMSE of every estimator over `n_sims` uniformly random logs."""
    n_arms = log.loss.shape[1]
    truth = true_value(log, pol, idx)
    errs: dict[str, list[float]] = defaultdict(list)
    for seed in range(n_sims):
        chosen = np.random.default_rng(seed).integers(0, n_arms, size=len(idx))
        for k, v in estimate(log, pol, idx, chosen, 1.0 / n_arms).items():
            if np.isfinite(v):
                errs[k].append(v - truth)
    out = {
        k: {
            "bias": round(float(np.mean(e)), 5),
            "rmse": round(float(np.sqrt(np.mean(np.square(e)))), 5),
        }
        for k, e in errs.items()
    }
    out["truth"] = {"bias": 0.0, "rmse": 0.0, "value": round(truth, 5)}
    return out


def linucb(log: Log, alpha: float = 0.5, ridge: float = 1.0) -> np.ndarray:
    """Arm chosen for every question, walking forward, learning only from the chosen loss."""
    n_arms = log.loss.shape[1]
    dim = len(DOMAINS) + 1
    a_inv = [np.eye(dim) / ridge for _ in range(n_arms)]
    b = [np.zeros(dim) for _ in range(n_arms)]
    chosen = np.zeros(len(log.ids), int)
    for i in range(len(log.ids)):
        x = np.zeros(dim)
        x[log.domain[i]] = 1.0
        x[-1] = 1.0
        score = [
            float((a_inv[a] @ b[a]) @ x - alpha * np.sqrt(x @ a_inv[a] @ x)) for a in range(n_arms)
        ]
        a = int(np.argmin(score))
        chosen[i] = a
        # Sherman-Morrison update of the inverse
        v = a_inv[a] @ x
        a_inv[a] = a_inv[a] - np.outer(v, v) / (1.0 + x @ v)
        b[a] = b[a] + log.loss[i, a] * x
    return chosen


def policy_rows(log: Log, chosen: np.ndarray) -> dict[str, Any]:
    """Mean Brier of LinUCB and of the references on the same questions."""
    n = len(log.ids)
    rows: dict[str, Any] = {"linucb": float(np.mean(log.loss[np.arange(n), chosen]))}
    for a, name in enumerate(ARMS):
        rows[name] = float(np.mean(log.loss[:, a]))
    rows["equal_mean"] = float(np.mean((log.probs.mean(1) - log.y) ** 2))
    rows["uniform_random"] = float(
        np.mean(
            [
                np.mean(log.loss[np.arange(n), np.random.default_rng(s).integers(0, len(ARMS), n)])
                for s in range(500)
            ]
        )
    )
    return rows


def summarise(log: Log, n_sims: int = 500) -> dict[str, Any]:
    """The whole study on a log."""
    from arena.scoring.stats import day_block_bootstrap

    n = len(log.ids)
    days = sorted(set(log.days))
    half = days[len(days) // 2]
    first = np.array([i for i in range(n) if log.days[i] < half])
    second = np.array([i for i in range(n) if log.days[i] >= half])
    pol = fit_target_policy(log, first)
    sim = simulate(log, pol, second, n_sims)
    chosen = linucb(log)
    rows = policy_rows(log, chosen)
    seen = log.loss[np.arange(n), chosen]
    rnd = np.mean(
        [
            log.loss[np.arange(n), np.random.default_rng(s).integers(0, len(ARMS), n)]
            for s in range(500)
        ],
        axis=0,
    )
    diff = day_block_bootstrap(log.days, list(rnd - seen))
    return {
        "n_questions": n,
        "n_days": len(days),
        "n_eval": len(second),
        "policy": {d: ARMS[int(a)] for d, a in zip(DOMAINS, pol, strict=True)},
        "simulation": sim,
        "linucb": rows,
        "gain_vs_random": (diff.estimate, diff.low, diff.high),
        "linucb_share": {ARMS[a]: round(float(np.mean(chosen == a)), 3) for a in range(len(ARMS))},
    }


def as_mapping(x: Mapping[str, Any]) -> dict[str, Any]:
    """A plain dict (for JSON)."""
    return dict(x)


def to_result(
    st: Mapping[str, Any], *, created_at: str, prereg_sha256: str, ledger_hash: str
) -> Any:
    """The result file of ope-r1."""
    from arena.lab.results import LabResult

    sim = st["simulation"]
    m: dict[str, dict[str, Any]] = {}
    for k in ("ips", "snips", "dm", "dr"):
        m[f"estimator / {k}"] = {
            "n": st["n_eval"],
            "bias": sim[k]["bias"],
            "rmse": sim[k]["rmse"],
        }
    lin = st["linucb"]
    for k, v in lin.items():
        m[f"policy / {k}"] = {"n": st["n_questions"], "brier": round(v, 4)}
    g, lo, hi = st["gain_vs_random"]
    r = {k: sim[k]["rmse"] for k in ("ips", "snips", "dm", "dr")}
    notes = [
        f"EVALUATION, not the live record (I4). {st['n_questions']} questions over "
        f"{st['n_days']} batch days answered by every arm ({', '.join(ARMS)}); the first half of "
        f"the days fits the target policy, the {st['n_eval']} questions of the second half are the "
        f"evaluation set. True value of the target policy: {sim['truth']['value']} (mean Brier).",
        "Target policy (best arm per domain on the first half): "
        + ", ".join(f"{d} {a}" for d, a in st["policy"].items())
        + ".",
        f"H-OPE1 (DR RMSE < IPS RMSE): {r['dr']} vs {r['ips']}, "
        + ("met." if r["dr"] < r["ips"] else "not met."),
        f"H-OPE2 (SNIPS RMSE < IPS RMSE): {r['snips']} vs {r['ips']}, "
        + ("met." if r["snips"] < r["ips"] else "not met."),
        f"H-OPE3 (LinUCB beats uniform random, paired): gain {g:.4f} [{lo:.4f}, {hi:.4f}], "
        + ("met." if lo > 0 else "not met."),
        "LinUCB chose: " + ", ".join(f"{a} {s}" for a, s in st["linucb_share"].items()) + ".",
    ]
    return LabResult(
        experiment="ope-r1",
        title="Off-policy evaluation and a contextual bandit for choosing a forecaster",
        created_at=created_at,
        why=(
            "experimentation platforms evaluate a new policy from logged bandit feedback with "
            "IPS, SNIPS and doubly robust estimators; here they are checked against known truth"
        ),
        prereg_sha256=prereg_sha256,
        dataset_sha256={"ledger_question_ids": ledger_hash},
        metrics=m,
        notes=notes,
        limits=[
            "A few weeks of record: every interval is wide; this checks the mechanism.",
            "Simulated logs choose arms uniformly at random; real logging policies are not "
            "uniform and need propensities.",
            "LinUCB sees one arm's loss per question; the references see all arms.",
        ],
        card="docs/lab/ope-r1.md",
    )
