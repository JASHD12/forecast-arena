"""T296: the site script is compiled from TypeScript; the committed output is marked as such."""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SOURCES = sorted(p.name for p in (ROOT / "site_ts").glob("*.ts") if not p.name.endswith(".d.ts"))


def test_the_static_app_is_generated_from_typescript_sources() -> None:
    ts = (ROOT / "site_ts" / "app.ts").read_text(encoding="utf-8")
    js = (ROOT / "src/arena/site/static/app.js").read_text(encoding="utf-8")
    assert "TypeScript since T296" in ts and "TypeScript since T296" in js
    assert js.startswith('"use strict";') and "interface " not in js  # types are gone
    assert "make site-ts" in js
    cfg = (ROOT / "tools/site-ts/tsconfig.json").read_text(encoding="utf-8")
    assert '"strict": true' in cfg and '"noUnusedLocals": true' in cfg


@pytest.mark.parametrize("name", SOURCES)
def test_the_typescript_has_no_any_and_no_ignore_comments(name: str) -> None:
    ts = (ROOT / "site_ts" / name).read_text(encoding="utf-8")
    assert not re.search(r"(:|\bas|<)\s*any\b(?! [a-z]|\[\d)", ts) and "@ts-ignore" not in ts


@pytest.mark.parametrize("name", SOURCES)
def test_every_source_has_its_compiled_script(name: str) -> None:
    js = ROOT / "src/arena/site/static" / name.replace(".ts", ".js")
    assert js.read_text(encoding="utf-8").startswith('"use strict";')
