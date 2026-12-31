"""One experiment as its page shows it (T653): the verdict, a chart, tables with names.

Nothing is computed here beyond formatting: every number is copied from the result file (I5).
"""

from __future__ import annotations

import re
from typing import Any

from arena.lab.results import COLUMNS
from arena.site.diffchart import bars_svg, diff_svg, reading, signed
from arena.site.plain import SET_NAMES, arm_name, set_name

#: Rows of a table shown before the rest folds.
OPEN_ROWS = 10
#: Columns of the table shown first; a table with all of them is in a fold.
OPEN_COLUMNS = 5
#: Headings of stored values that `COLUMNS` does not name.
MORE_COLUMNS = {
    "false_alarm_pct": "False alarms %",
    "macro_f1": "Macro F1",
    "h_est1": "Rule H-EST1",
    "h_hor1": "Rule H-HOR1",
    "brier_half": "Brier of always 50%",
    "wall_s": "Wall time (s)",
    "req_per_s": "Requests per second",
    "out_tokens_per_s": "Output tokens per second",
    "p50_s": "p50 (s)",
    "p95_s": "p95 (s)",
}
#: The measure a chart may show, the first one present, with what is better.
CHARTED = (
    ("brier", "lower is better"),
    ("test_pinball", "lower is better"),
    ("profile_pinball", "lower is better"),
    ("pinball", "lower is better"),
    ("ndcg5", "higher is better"),
    ("accuracy_pct", "higher is better"),
    ("accuracy", "higher is better"),
    ("detected_pct", "higher is better"),
    ("spike_detected_pct", "higher is better"),
    ("hit_pct", "higher is better"),
    ("correct_refusal_pct", "higher is better"),
    ("weighted_kappa", "higher is better"),
    ("req_per_s", "higher is better"),
    ("conformal80", "closer to 80 is better"),
    ("contradiction_rate_pct", "lower is better"),
    ("not_in_prompt_pct", "lower is better"),
    ("tool_error_rate_pct", "lower is better"),
)
SCORES = {"brier", "log_score", "ece", "brier_with_contradiction", "brier_without", "brier_half"}
BEST_IS_LOWEST = {"brier", "log_score", "ece", "test_pinball", "val_pinball", "profile_pinball"}
#: Experiments whose decision line has another key in `llm_engineering`.
DECISION_KEYS = {
    "qlora-r1": "qlora",
    "dpo-r1": "dpo",
    "distill-r1": "distill",
    "prompt-opt": "prompt",
    "judge-llm": "judge",
    "ask-arena": "arena",
    "analyst-and-calibration": "analyst",
}


_SOURCE = re.compile(r"\s*\((?:source: )?[a-z0-9]+(?:-[a-z0-9]+)+\)\.?$")


def reason(why: str) -> str:
    """Why companies use a technique, without the id of its source, as a sentence."""
    text = _SOURCE.sub("", why).strip()
    return text[:1].upper() + text[1:] + ("" if text.endswith((".", "?")) else ".")


def heading(column: str) -> str:
    """The heading of a metric column."""
    named = COLUMNS.get(column) or MORE_COLUMNS.get(column)
    return named or column.replace("_pct", " %").replace("_", " ").capitalize()


def cell(column: str, value: Any) -> str:
    """A stored value as text; scores with three decimals (T571)."""
    if value is None:
        return "\u2013"
    if column in SCORES and isinstance(value, float):
        return f"{value:.3f}"
    if isinstance(value, int) and not isinstance(value, bool):
        return f"{value:,}"
    return str(value).replace("_", " ")


def _bare(arm: str, split: str) -> str:
    """The arm without its test set in brackets: `llm_vision (all)` measured on `all`."""
    return arm.removesuffix(f" ({split})").removesuffix(f" [{split}]")


#: A registered reading that also asks for a corrected p-value; it overrides the interval alone.
NOT_SHOWN = "no difference shown"


def comparisons(paired: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Every paired comparison that has an interval, with names and its test set."""
    out = []
    for p in paired:
        if "lo" not in p or "diff" not in p:
            continue
        split = str(p.get("split") or " ".join(str(p[k]) for k in ("pool", "scope") if k in p))
        if "a" in p:
            a, b = arm_name(_bare(p["a"], split)), arm_name(_bare(p["b"], split))
        else:
            a, b = f"Candidate {p.get('version') or ''}".strip(), "the current version"
        out.append(
            {
                "a": a, "b": b, "label": f"{a} against {b}",
                "set": set_name(split) if split else "",
                "diff": p["diff"], "lo": p["lo"], "hi": p["hi"], "n": p["n"], "days": p.get("days"),
                "kind": "none" if p.get("label") == NOT_SHOWN else reading(p["lo"], p["hi"]),
                "span": f"{signed(p['lo'])} to {signed(p['hi'])}", "by": signed(p["diff"]),
            }
        )  # fmt: skip
    return out


def verdict(pairs: list[dict[str, Any]]) -> dict[str, str] | None:
    """The first comparison in one sentence, and the word for it."""
    if not pairs:
        return None
    p = pairs[0]
    words = {
        "better": f"{p['a']} scored better than {p['b']}",
        "worse": f"{p['a']} scored worse than {p['b']}",
        "none": f"{p['a']} against {p['b']}",
    }
    chip = {"better": "better", "worse": "worse", "none": "no clear difference"}
    days = f" on {p['days']} days" if p["days"] else ""
    where = f" ({p['set']})" if p["set"] else ""
    return {
        "chip": chip[p["kind"]],
        "text": f"{words[p['kind']]}, over {p['n']:,} questions{days}.",
        "numbers": f"Brier difference {p['by']}, 95% interval {p['span']}{where}.",
    }


def _groups(pairs: list[dict[str, Any]], uid: str) -> list[dict[str, Any]]:
    """The comparisons by test set, that of the first comparison first, each with its chart."""
    by: dict[str, list[dict[str, Any]]] = {}
    for p in pairs:
        by.setdefault(p["set"], []).append(p)
    return [
        {"set": name, "rows": rows, "svg": diff_svg(rows, f"{uid}-{i}")}
        for i, (name, rows) in enumerate(by.items())
    ]


def tables(
    metrics: dict[str, dict[str, Any]], paired: list[dict[str, Any]], first_set: str
) -> list[dict[str, Any]]:
    """The metrics as one table per test set or part, each with only the columns it fills."""
    sets = {str(p["split"]) for p in paired if p.get("split")} | set(SET_NAMES)
    names = [k.rsplit(" / ", 1) if " / " in k else ["", k] for k in metrics]
    by_set = any(right in sets for _, right in names)
    out: dict[str, dict[str, Any]] = {}
    for (left, right), (raw, values) in zip(names, metrics.items(), strict=True):
        part, arm = (right, left) if by_set and left else (left, right)
        pieces = part.replace(".jsonl", "").split(" / ")
        title = set_name(part) if by_set else " / ".join(map(arm_name, pieces))
        table = out.setdefault(part, {"title": title[:1].upper() + title[1:], "rows": []})
        table["rows"].append({"raw": raw, "name": arm_name(arm), "values": values})
    for table in out.values():
        _fill(table)
    return sorted(out.values(), key=lambda t: t["title"].lower() != first_set.lower())


def _fill(table: dict[str, Any]) -> None:
    rows = table["rows"]
    known = [c for c in COLUMNS if any(r["values"].get(c) is not None for r in rows)]
    if not [c for c in known if c != "n"]:  # nothing named: show what the file has
        known += [
            c for c in dict.fromkeys(k for r in rows for k in r["values"]) if c not in COLUMNS
        ]
    same_n = len({r["values"].get("n") for r in rows}) == 1
    best: dict[str, float] = {}
    for c in BEST_IS_LOWEST & set(known) if same_n and len(rows) > 1 else ():
        found = [r["values"].get(c) for r in rows]
        if all(isinstance(v, int | float) for v in found):
            best[c] = min(found)
    table["columns"] = [{"key": c, "name": heading(c)} for c in known]
    for r in rows:
        r["cells"] = [
            {
                "text": cell(c, r["values"].get(c)),
                "best": c in best and r["values"].get(c) == best[c],
            }
            for c in known
        ]
    table["short"] = len(rows) > OPEN_ROWS or len(known) > OPEN_COLUMNS


def bars(table: dict[str, Any]) -> dict[str, Any] | None:
    """A bar chart of one measure of a table whose better direction is known."""
    for key, better in CHARTED:
        rows = [
            (r["name"], float(r["values"][key]), cell(key, r["values"][key]))
            for r in table["rows"]
            if isinstance(r["values"].get(key), int | float)
        ]
        if len(rows) >= 2 and min(v for _, v, _ in rows) >= 0:
            same = len({r["values"].get("n") for r in table["rows"]}) == 1
            name = heading(key)
            return {
                "svg": bars_svg(rows[:OPEN_ROWS], f"{name}, {better}"),
                "name": name, "better": better, "same": same, "more": len(table["columns"]) > 2,
            }  # fmt: skip
    return None


def experiment_view(
    card: dict[str, Any], decisions: dict[str, str], uid: str = "x"
) -> dict[str, Any]:
    """Everything the page of one experiment shows."""
    pairs = comparisons(card["paired"])
    groups = _groups(pairs, uid)
    shown = tables(card["metrics"], card["paired"], groups[0]["set"] if groups else "")
    exp = card["experiment"]
    return {
        "verdict": verdict(pairs),
        "groups": groups,
        "pairs": pairs,
        "gates": [
            f"{set_name(str(p.get('split', '')))}, round {p.get('iteration', '?')}: "
            f"{str(p.get('status', '?')).replace('_', ' ')}"
            for p in card["paired"]
            if "status" in p
        ],
        "why": reason(card["why"]),
        "tables": shown,
        "open_rows": OPEN_ROWS,
        "open_columns": OPEN_COLUMNS,
        "bars": bars(shown[0]) if shown and not pairs and not card.get("svgs") else None,
        "decision": decisions.get(DECISION_KEYS.get(exp, exp)),
    }
