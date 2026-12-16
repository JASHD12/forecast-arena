"""Role cards, the German cards, the case-study page and its PDF (T391)."""

from __future__ import annotations

import re
from pathlib import Path
from types import SimpleNamespace as NS

from arena.site.recruiters import ROLE_PATHS, case_results, role_cards

ROOT = Path(__file__).parents[2]
HERO = {
    "ml": "0.1930",
    "persistence": "0.2205",
    "days": "365",
    "diff": "-0.0275",
    "interval": "[-0.0378, -0.0162]",
}
JSON = {"before": "17%", "after": "100%"}


SIM = {"requests": 24, "hash_pct": "19.0%", "radix_pct": "20.0%"}


def test_seven_cards_with_what_a_number_and_a_code_link() -> None:
    cards = role_cards(ROLE_PATHS, HERO, JSON, {"questions": 10, "forecasts": 50}, SIM)
    assert [c["role"] for c in cards] == [
        "AI engineering",
        "ML and MLOps",
        "Data science",
        "Cloud and platform",
        "LLM inference",
        "Models from scratch",
        "Evaluation engineering",
    ]
    assert cards[3]["number"] is None  # no figure is invented for the cloud card
    assert "simulation" in cards[4]["number"] and "pending" not in cards[4]["number"]
    assert (
        "17%" in cards[0]["number"]
        and "0.1930" in cards[1]["number"]
        and "50 forecasts" in cards[2]["number"]
    )
    for c in cards:
        assert c["what"] and c["code"][1].startswith(("src/arena/", "infra/"))
        assert c["code"][1] not in [x[1] for x in c["more"]]


def test_no_data_means_no_number_never_a_guess() -> None:
    cards = role_cards(ROLE_PATHS, None, None, {})
    assert [c["number"] for c in cards] == [None] * 7


def _lab(exp: str, paired: list, metrics: dict | None = None) -> NS:
    return NS(experiment=exp, paired=paired, metrics=metrics or {})


def test_case_results_copy_the_measured_results() -> None:
    p = {"diff": 0.006, "lo": -0.0036, "hi": 0.0152, "n": 87, "split": "eval"}
    m = {
        "agent_committee / eval": {"cost_usd_per_1k": 2.0},
        "agent_skills / eval": {"cost_usd_per_1k": 1.0},
    }
    s = {"diff": 0.0035, "lo": -0.0005, "hi": 0.0077, "n": 1000, "split": "bigmove", "b": "ml"}
    out = case_results([_lab("agent-committee-r2", [p], m), _lab("sentiment", [s])])
    assert out["committee"]["cost_ratio"] == 2.0 and out["sentiment"]["n"] == 1000
    assert case_results([]) == {
        "committee": None,
        "sentiment": None,
        "analyst": None,
        "memory": None,
    }
    a = {"a": "agent_analyst", "b": "ml", "diff": -0.0095, "lo": -0.0168, "hi": -0.0025, "n": 90}
    got = case_results([_lab("analyst-and-calibration", [a])])
    assert got["analyst"] == {"diff": -0.0095, "lo": -0.0168, "hi": -0.0025, "n": 90}
    mem = {
        "a": "agent_memory (all)",
        "b": "agent_skills (all)",
        "diff": 0.0029,
        "lo": -0.0037,
        "hi": 0.0092,
        "n": 330,
    }
    lab = _lab("agent-memory-r1", [mem], {"agent_memory / recall": {"share_recalled": 0.0076}})
    assert case_results([lab])["memory"] == {
        "diff": 0.0029,
        "lo": -0.0037,
        "hi": 0.0092,
        "n": 330,
        "recall_pct": 0.8,
    }


def test_the_site_has_the_case_study_german_cards_and_the_skills_table_on_the_stack_page() -> None:
    site = ROOT / "_site_e2e"
    if not (site / "case-study.html").is_file():
        import pytest

        pytest.skip("run `make site-e2e` first")
    assert "Can an AI agent beat" in (site / "case-study.html").read_text("utf-8")
    assert "KI- und LLM-Entwicklung" in (site / "de.html").read_text("utf-8")
    assert 'id="skills"' in (site / "stack.html").read_text("utf-8")
    rec = (site / "recruiters.html").read_text("utf-8")
    assert "case-study.html" in rec
    # the seven role cards moved to the four role pages (T564, T565)
    roles = [p.read_text("utf-8") for p in sorted(site.glob("for-*.html"))]
    assert len(roles) == 4 and sum(r.count('class="card role-card"') for r in roles) == 7


def test_the_committed_case_study_pdf_is_one_page() -> None:
    pdf = (ROOT / "docs" / "case-study.pdf").read_bytes()
    assert pdf.startswith(b"%PDF") and len(pdf) > 20_000
    assert len(re.findall(rb"/Type\s*/Page\b", pdf)) == 1


def test_measured_numbers_replace_the_pending_text_and_fill_the_evaluation_card() -> None:
    measured = {
        "serving": {"p50": 23, "tps": 21, "n": 24},
        "lambda": {"p50": 214, "usd": "10.13", "memory": 3008},
        "sql": {"correct": 34, "n": 40},
        "scratch": {
            "params": 446520,
            "pin": 7.262,
            "pin_lgbm": 8.299,
            "trials": "30 of 216; kept 7, crashed 0",
            "gain": "-0.031 [-0.290, 0.227]",
            "rmse_ips": 0.01674,
            "rmse_dr": 0.01241,
        },
    }
    cards = role_cards(ROLE_PATHS, HERO, JSON, {"questions": 1, "forecasts": 2}, SIM, measured)
    assert "Measured on 24 golden questions" in cards[4]["number"]
    assert "446,520-parameter" in cards[5]["number"] and "7.262" in cards[5]["number"]
    assert "34 of 40" in cards[6]["number"]
    for c in cards:
        assert "pending" not in (c["number"] or "")
    assert not re.search(r"\bpending\b", " ".join(c["what"] for c in cards))
