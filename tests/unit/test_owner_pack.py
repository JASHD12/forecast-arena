"""Owner pack: CV bullets are current and carry no private data; docs lint finds seeded errors."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_cv_bullets_are_current_and_have_five_bullets() -> None:
    r = subprocess.run(
        [sys.executable, "scripts/cv_bullets.py", "--check"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    assert r.returncode == 0, r.stdout
    text = (ROOT / "docs/owner/cv_bullets.md").read_text(encoding="utf-8")
    assert sum(1 for ln in text.splitlines() if ln.startswith("- ")) == 5
    assert "@" not in text  # no e-mail address


def test_owner_docs_have_no_email_address_and_no_dead_paths() -> None:
    for f in (ROOT / "docs/owner").glob("*.md"):
        assert "@gmail" not in f.read_text(encoding="utf-8"), f
    r = subprocess.run(
        [sys.executable, "scripts/docs_lint.py"], cwd=ROOT, capture_output=True, text=True
    )
    assert "docs/owner/" not in r.stdout, r.stdout


def test_docs_lint_reports_a_seeded_dead_path(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    sys.path.insert(0, str(ROOT / "scripts"))
    import docs_lint

    monkeypatch.setattr(docs_lint, "ROOT", tmp_path)
    (tmp_path / "docs").mkdir()
    (tmp_path / "README.md").write_text("see `src/arena/nothing.py` and `README.md`\n")
    monkeypatch.setattr(docs_lint, "TARGETS", ["README.md"])
    found = docs_lint.dead_paths()
    assert len(found) == 1 and "src/arena/nothing.py" in found[0]
