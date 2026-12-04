"""The freshness watchdog (T490): age arithmetic, the metric line and the read, with a fake S3."""

import importlib.util
import io
import json
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("watchdog_handler", ROOT / "apps/watchdog/handler.py")
wd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wd)

NOW = datetime(2026, 12, 4, 12, 0, tzinfo=UTC)


def test_age_hours() -> None:
    assert wd.age_hours("2026-12-04T06:00:00Z", NOW) == 6.0
    assert wd.age_hours("2026-12-03T12:00:00+00:00", NOW) == 24.0
    assert wd.age_hours("2026-12-04T06:00:00", NOW) == 6.0  # naive means UTC


def test_future_timestamp_is_clamped() -> None:
    assert wd.age_hours("2026-12-05T00:00:00Z", NOW) == 0.0


def test_emf_line_declares_the_metric() -> None:
    line = json.loads(wd.emf(7.5))
    assert line["SiteAgeHours"] == 7.5
    m = line["_aws"]["CloudWatchMetrics"][0]
    assert m["Namespace"] == "ForecastArena"
    assert m["Metrics"][0]["Name"] == "SiteAgeHours"


class FakeS3:
    def __init__(self, doc: dict) -> None:
        self.doc = doc
        self.asked: list[tuple[str, str]] = []

    def get_object(self, Bucket: str, Key: str) -> dict:
        self.asked.append((Bucket, Key))
        return {"Body": io.BytesIO(json.dumps(self.doc).encode())}


def test_check_reads_the_one_object() -> None:
    s3 = FakeS3({"generated_at": "2026-12-03T18:00:00Z"})
    assert wd.check(s3, "bucket", NOW) == 18.0
    assert s3.asked == [("bucket", "api/v1/latest.json")]


def test_terraform_and_workflow_are_wired_off_by_default() -> None:
    tf = (ROOT / "infra/aws/watchdog.tf").read_text(encoding="utf-8")
    assert (
        "count" in tf
        and "local.watchdog" in tf
        and 'architectures                  = ["arm64"]' in tf
    )
    assert "api/v1/latest.json" in tf  # the only object the role may read
    variables = (ROOT / "infra/aws/variables.tf").read_text(encoding="utf-8")
    assert 'variable "enable_watchdog"' in variables and "default     = false" in variables
    apply = (ROOT / ".github/workflows/aws-apply.yml").read_text(encoding="utf-8")
    assert "build_watchdog.sh" in apply and "TF_VAR_enable_watchdog" in apply
