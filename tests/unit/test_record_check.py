"""T624: the forgeries a visitor tries on the guide, judged by the browser's four checks in Node and
by the project's own `ledger verify` on the same bytes."""

from __future__ import annotations

import json
import shutil
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from factories import B, forecast, question

from arena.clock import FixedClock
from arena.ledger import Ledger, layout
from arena.ledger.seal import seal_batch, seal_pending_days
from arena.ledger.verify import verify
from arena.site.record_check import FOLDER, sealed_day, write

RECORD = Path(__file__).resolve().parents[2] / "src/arena/site/static/record.js"
LAST = B + timedelta(days=3)


@pytest.fixture
def led(tmp_path: Path) -> Ledger:
    led = Ledger(tmp_path / "ledger")
    clock = FixedClock(datetime(2026, 11, 12, 6, tzinfo=UTC))
    for n in range(4):
        batch = B + timedelta(days=n)
        clock.set(datetime(batch.year, batch.month, batch.day, 6, tzinfo=UTC))
        qs = [question("A", batch), question("B", batch)]
        led.append(layout.questions_path(batch), qs)
        # a rationale that itself contains the text of a field must not mislead an edit
        rows = [
            forecast(q, f, p).model_copy(update={"rationale": 'Zürich "probability":0.5'})
            for q in qs
            for f, p in (("base_rate", 0.1234567890123), ("ml", 0.7))
        ]
        led.append(layout.forecasts_path(batch), rows)
        seal_batch(led, batch, clock)
    clock.set(datetime(2026, 11, 16, 1, tzinfo=UTC))
    seal_pending_days(led, clock)
    return led


def test_the_newest_day_with_two_later_seals_is_copied_byte_for_byte(
    led: Ledger, tmp_path: Path
) -> None:
    day = sealed_day(led)
    assert day is not None and day["day"] == str(LAST - timedelta(days=2))
    write(led, day, tmp_path / "site")
    served = {**day["files"], **day["seals"]}
    assert len(served) == 6
    for path, name in served.items():
        assert (tmp_path / "site" / FOLDER / name).read_bytes() == led.read_bytes(path)
    assert day["example"]["changed"] != day["example"]["sealed"]


def test_a_young_record_has_no_day_to_show(tmp_path: Path) -> None:
    empty = Ledger(tmp_path / "e")
    assert sealed_day(empty) is None
    write(empty, None, tmp_path / "site")
    assert not (tmp_path / "site").exists()


OK = {"files": True, "lock": True, "chain": True, "next": True}


@pytest.mark.skipif(shutil.which("node") is None, reason="needs Node")
@pytest.mark.parametrize(
    ("steps", "failing"),
    [
        ([], []),
        (["probability"], ["files"]),
        (["delete"], ["files"]),
        (["add"], ["files"]),
        (["time"], ["files", "lock"]),
        (["probability", "seal"], ["next"]),
        (["probability", "seal", "later"], []),
        (["delete", "seal", "later"], []),
        (["add", "add", "seal", "later"], []),
        (["time", "seal", "later"], ["lock"]),
        (["seal", "later"], []),
    ],
)
def test_each_forgery_fails_exactly_the_expected_checks(
    led: Ledger, steps: list[str], failing: list[str]
) -> None:
    day = sealed_day(led)
    assert day is not None
    paths = list(day["files"])
    start = {
        "questions": paths[0],
        "forecasts": paths[1],
        "batch": paths[2],
        "files": {p: led.read_bytes(p).decode() for p in paths},
        "seals": [led.read_bytes(p).decode() for p in day["seals"]],
    }
    fid = json.loads(start["files"][paths[1]].splitlines()[1])["forecast_id"]
    code = """
const m = require(process.argv[1]);
(async () => {
  const {start, steps, fid} = JSON.parse(require('fs').readFileSync(0, 'utf8'));
  let c = start;
  for (const s of steps) {
    if (s === 'seal') c = await m.resealDay(c);
    else if (s === 'later') c = await m.resealLater(c);
    else c = m.forge(c, fid, s, 0.03);
  }
  console.log(JSON.stringify([c, await m.check(c)]));
})();
"""
    out = subprocess.run(
        ["node", "-e", code, str(RECORD)],
        input=json.dumps({"start": start, "steps": steps, "fid": fid}),
        capture_output=True, text=True, check=True,
    )  # fmt: skip
    copy, result = json.loads(out.stdout)
    late = result.pop("late")
    assert result == {**OK, **dict.fromkeys(failing, False)}
    assert late == (1 if "time" in steps else 0)
    if steps in ([], ["seal", "later"]):
        assert copy == start  # sealing an unchanged day changes no byte

    # The same forged bytes in a real ledger: `arena ledger verify` gives the same verdict.
    for path, text in copy["files"].items():
        (led.root / path).write_bytes(text.encode())
    for path, text in zip(day["seals"], copy["seals"], strict=True):
        (led.root / path).write_bytes(text.encode())
    report = verify(led)
    assert report.ok is (not failing), report.errors
