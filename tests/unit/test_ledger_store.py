import os
from pathlib import Path

import pytest
from factories import B, forecast, question, resolution, skip

from arena.ledger import Ledger, LedgerError, layout


@pytest.fixture
def led(tmp_path: Path) -> Ledger:
    return Ledger(tmp_path)


def test_append_never_changes_earlier_bytes(led: Ledger) -> None:
    qp = layout.questions_path(B)
    led.append(qp, [question("A")])
    first = led.read_bytes(qp)
    led.append(qp, [question("B"), question("C")])
    second = led.read_bytes(qp)
    assert second.startswith(first) and len(second) > len(first)
    assert [q.entity for q in led.read(qp)] == ["A", "B", "C"]


def test_mixed_kinds_per_family(led: Ledger) -> None:
    q = question()
    led.append(layout.forecasts_path(B), [forecast(q), skip(q)])
    led.append(layout.resolutions_path(B), [resolution(q)])
    with pytest.raises(LedgerError, match="accepts only"):
        led.append(layout.questions_path(B), [forecast(q, "ml")])


def test_duplicates_refused_within_and_across_files(led: Ledger) -> None:
    q = question()
    led.append(layout.questions_path(B), [q])
    with pytest.raises(LedgerError, match="duplicate"):
        led.append(layout.questions_path(B), [q])
    with pytest.raises(LedgerError, match="duplicate"):
        led.append("questions/2026/11/13.jsonl", [q])
    with pytest.raises(LedgerError, match="duplicate"):
        led.append(layout.forecasts_path(B), [forecast(q), skip(q, "base_rate")])
    assert led.read(layout.forecasts_path(B)) == []


def test_crash_before_rename_leaves_no_partial_file(
    led: Ledger, monkeypatch: pytest.MonkeyPatch
) -> None:
    qp = layout.questions_path(B)
    led.append(qp, [question("A")])
    before = led.read_bytes(qp)

    def boom(*_a, **_k):
        raise OSError("simulated crash")

    monkeypatch.setattr(os, "replace", boom)
    with pytest.raises(OSError):
        led.append(qp, [question("B")])
    monkeypatch.undo()
    assert led.read_bytes(qp) == before
    assert led.list_files() == [qp], "no temp file may be left behind"


def test_corrupt_or_non_canonical_lines_rejected_on_read(led: Ledger) -> None:
    qp = layout.questions_path(B)
    led.append(qp, [question("A")])
    path = led.abspath(qp)
    path.write_text(path.read_text().replace('{"base', '{ "base'))
    with pytest.raises(LedgerError, match="canonical"):
        led.read(qp)
    path.write_text("not json\n")
    with pytest.raises(LedgerError, match="invalid record"):
        led.read(qp)


def test_write_json_never_overwrites(led: Ledger) -> None:
    q = question()
    led.write_json("meta/x.json", q)
    with pytest.raises(LedgerError, match="already exists"):
        led.write_json("meta/x.json", q)


def test_paths_cannot_escape_root(led: Ledger) -> None:
    for bad in ("../x.jsonl", "/etc/passwd", ""):
        with pytest.raises(LedgerError):
            led.abspath(bad)
    with pytest.raises(LedgerError, match="not a record file"):
        led.append("notes.txt", [question()])


def test_id_cache_gives_the_same_ids_as_a_full_scan_and_saves_parsing(
    led: Ledger, monkeypatch: pytest.MonkeyPatch
) -> None:
    """T482: many appends in one run parse the family once, not once per append."""
    reads = {"n": 0}
    real = Ledger.read

    def counting(self: Ledger, rel: str):  # type: ignore[no-untyped-def]
        reads["n"] += 1
        return real(self, rel)

    qs = [question(f"E{i}") for i in range(6)]
    led.append(layout.questions_path(B), [qs[0]])  # first append: one full scan, then remembered
    monkeypatch.setattr(Ledger, "read", counting)
    for q in qs[1:]:
        led.append(layout.questions_path(B), [q])
    assert reads["n"] <= 1  # not one parse of the file per append
    monkeypatch.undo()
    fresh = Ledger(led.root)
    assert led.ids("questions") == fresh.ids("questions") == {q.record_id for q in qs}


def test_id_cache_sees_changes_made_by_another_ledger_object(led: Ledger) -> None:
    other = Ledger(led.root)
    q1, q2 = question("A"), question("B")
    led.append(layout.questions_path(B), [q1])
    assert led.ids("questions") == {q1.record_id}  # cached now
    other.append("questions/2026/11/13.jsonl", [q2])  # written behind the first object's back
    assert led.ids("questions") == {q1.record_id, q2.record_id}
    with pytest.raises(LedgerError, match="duplicate"):
        led.append(layout.questions_path(B), [q2])  # still refused through the stale object


def _old_list_files(ledger: Ledger, prefix: str = "") -> list[str]:
    """The Path-walk implementation `list_files` replaced (T482), kept as the reference."""
    base = ledger.abspath(prefix) if prefix else ledger.root
    if not base.exists():
        return []
    out = []
    for p in base.rglob("*"):
        if p.is_file() and ".git" not in p.relative_to(ledger.root).parts:
            out.append(p.relative_to(ledger.root).as_posix())
    return sorted(out)


def test_list_files_matches_the_old_path_walk(tmp_path) -> None:
    root = tmp_path / "l"
    for rel in [
        "questions/2026-11/a.jsonl",
        "questions/2026-11/b.jsonl",
        "chain/day/2026-11-01.json",
        "runs/.tmp-x.json",
        "zz.json",
        ".git/config",
        ".git/objects/ab/cd",
        "questions/.git/inner",
        "deep/a/b/c/d.json",
    ]:
        f = root / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("x")
    (root / "empty/dir").mkdir(parents=True)
    (root / "link.json").symlink_to(root / "zz.json")
    (root / "dirlink").symlink_to(root / "deep")
    (root / "broken").symlink_to(root / "nowhere")
    led = Ledger(root)
    for prefix in [
        "",
        "questions",
        "questions/2026-11",
        "chain/day",
        "deep/a",
        "empty",
        ".git",
        "missing",
        "zz.json",
    ]:
        assert led.list_files(prefix) == _old_list_files(led, prefix), prefix
    assert ".git/config" not in led.list_files() and "questions/.git/inner" not in led.list_files()
