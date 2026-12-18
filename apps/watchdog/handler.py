"""Site-freshness watchdog (T490): an hourly Lambda that reads the published `api/v1/latest.json`
from the site bucket and reports how old its `generated_at` is, as a CloudWatch metric.

It watches the daily pipeline from outside GitHub Actions. It only reads one object and writes
one log line in the embedded metric format; it never touches the ledger.
"""

from __future__ import annotations

import json
import os
from datetime import UTC, datetime
from typing import Any

KEY = "api/v1/latest.json"
NAMESPACE = "ForecastArena"
METRIC = "SiteAgeHours"


def age_hours(generated_at: str, now: datetime) -> float:
    """Hours between an ISO-8601 UTC timestamp and `now` (negative never: clamped at 0)."""
    then = datetime.fromisoformat(generated_at.replace("Z", "+00:00"))
    if then.tzinfo is None:
        then = then.replace(tzinfo=UTC)
    return max(0.0, round((now - then).total_seconds() / 3600, 2))


def emf(age: float) -> str:
    """One embedded-metric-format log line (CloudWatch turns it into a metric)."""
    return json.dumps(
        {
            "_aws": {
                "Timestamp": int(datetime.now(UTC).timestamp() * 1000),
                "CloudWatchMetrics": [
                    {
                        "Namespace": NAMESPACE,
                        "Dimensions": [[]],
                        "Metrics": [{"Name": METRIC, "Unit": "None"}],
                    }
                ],
            },
            METRIC: age,
        }
    )


def check(client: Any, bucket: str, now: datetime) -> float:
    """Read the object and return the age of its `generated_at` in hours."""
    body = client.get_object(Bucket=bucket, Key=KEY)["Body"].read()
    return age_hours(json.loads(body)["generated_at"], now)


def lambda_handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    """Scheduler entry point."""
    import boto3

    age = check(boto3.client("s3"), os.environ["SITE_BUCKET"], datetime.now(UTC))
    print(emf(age))  # noqa: T201
    return {"age_hours": age}
