"""Ids as words: forecasters, the arms of a lab experiment, and texts that mention them."""

from __future__ import annotations

import html
import re

from markupsafe import Markup

from arena.naming import FORECASTER_NAMES

#: The arms of the lab that need more than their id with spaces (T653).
ARM_NAMES = {
    "haiku-5.5": "Haiku 5.5",
    "sonnet-5.6": "Sonnet 5.6",
    "opus-5.6": "Opus 5.6",
    "fable-5.2": "Fable 5.2",
    "qlora_1_5b": "QLoRA 1.5B",
    "base_1_5b": "Untuned 1.5B",
    "base_0_5b": "Untuned 0.5B",
    "lora_0_5b": "LoRA 0.5B",
    "gguf_q4": "4-bit export (GGUF)",
    "dpo_1_5b": "DPO 1.5B",
    "distill_1_5b": "Distilled 1.5B",
    "claude_teacher": "Claude (teacher)",
    "llm_vision_only": "AI with the chart only",
    "llm_context_sc5": "AI with data, five samples",
    "equal_mean": "Equal mean",
    "tsfm_own": "Own transformer",
    "residual_tx": "Residual transformer",
    "lightgbm": "LightGBM",
    "bm25": "BM25",
    "hybrid_rrf": "Hybrid (rank fusion)",
    "hybrid_rerank": "Hybrid, reranked",
    "dense_qdrant": "Dense (Qdrant)",
    "dense_numpy": "Dense (NumPy)",
    "ucb": "UCB",
    "linucb": "LinUCB",
    "sql": "SQL",
    "ips": "IPS",
    "snips": "SNIPS",
    "dm": "Direct method",
    "dr": "Doubly robust",
    "vllm": "vLLM",
    "llama": "llama.cpp",
    "ev": "Electric car",
    "heatpump": "Heat pump",
}
SET_NAMES = {
    "test_oct": "October test days",
    "test_nov": "November test days",
    "test_all": "all test days",
    "eval": "the evaluation questions",
    "all": "all questions",
    "bigmove": "big moves",
    "up": "up or down",
    "p1 official": "pool 1, official days",
    "p1 rehearsal": "pool 1, rehearsal days",
    "p2 official": "pool 2, official days",
    "p2 rehearsal": "pool 2, rehearsal days",
}
_KNOWN = {**FORECASTER_NAMES, **ARM_NAMES}
_NOTE = re.compile(r" \((?:experimental|retired)\)")


def _swap(text: str, names: dict[str, str]) -> str:
    """Replace ids by names in one pass: a name may itself contain an id."""
    ids = "|".join(re.escape(f) for f in sorted(names, key=len, reverse=True))
    return re.sub(rf"(?<![\w-])(?:{ids})(?![\w-])", lambda m: names[m.group(0)], text)


def plain_ids(text: str) -> str:
    """Replace forecaster ids in a sentence by their display names, in one pass: a name
    may itself contain an id ("AI agent with tools" contains "agent")."""
    return _swap(text, FORECASTER_NAMES)


def plain_arms(text: str) -> str:
    """`plain_ids`, and the arms of a lab experiment as words: `qlora_1_5b` is `qlora 1.5B`."""
    return re.sub(r"(?<=\w)_(?=\w)", " ", plain_ids(re.sub(r"_(\d)_(\d)b\b", r" \1.\2B", text)))


def arm_name(arm: str) -> str:
    """The arm of an experiment as a reader would say it, without its status."""
    text = re.sub(r"(?<=\w)_(?=\w)", " ", _NOTE.sub("", _swap(arm, _KNOWN)))
    text = re.sub(r"\bml\b", "ML", text)
    return text[:1].upper() + text[1:]


def set_name(split: str) -> str:
    """The questions a row was measured on."""
    return SET_NAMES.get(split, split.replace("_", " "))


_PATHLIKE = re.compile(
    r"`([^`]+)`|(\S*(?:[/=]|\.(?:py|md|json|jsonl|yml|parquet)\b)\S*)|(\b\w+_\w+\b)"
)


def plain_note(text: str) -> Markup:
    """A committed note with its ids as names; paths, versions and hashes stay as code."""

    def one(m: re.Match[str]) -> str:
        whole = m.group(1) or m.group(2) or m.group(3)
        if whole in _KNOWN:
            return html.escape(arm_name(whole))
        if m.group(3):
            return html.escape(whole.replace("_", " "))
        return f"<code>{html.escape(whole)}</code>"

    parts, at = [], 0
    for m in _PATHLIKE.finditer(text):
        parts += [html.escape(text[at : m.start()]), one(m)]
        at = m.end()
    return Markup("".join([*parts, html.escape(text[at:])]))  # noqa: S704 - escaped above
