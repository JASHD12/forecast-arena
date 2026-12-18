"""Hard spend limits of the Ask API, kept in one DynamoDB table (T468).

Two atomic counters: model calls per UTC day, and micro-dollars per month. Both are checked with a
conditional update, so concurrent invocations cannot jump over a limit. A refusal by the meter costs
nothing and never reaches the model.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

MICRO = 1_000_000


class LimitReached(Exception):
    """A daily call limit or the monthly dollar limit is used up."""


class Meter:
    """`table` is a boto3 DynamoDB Table resource (or a stand-in with `update_item`)."""

    def __init__(self, table: Any, daily_calls: int, monthly_usd: float) -> None:
        self.table = table
        self.daily_calls = daily_calls
        self.monthly_micro = int(monthly_usd * MICRO)

    def _add(self, key: str, field: str, amount: int, limit: int, expires: int) -> int:
        if amount > limit:
            raise LimitReached(key)
        try:
            # Conditions cannot add: it may grow by `amount` only while it is <= limit - amount
            r = self.table.update_item(
                Key={"pk": key},
                UpdateExpression=f"ADD {field} :a SET expires = :e",
                ConditionExpression=f"attribute_not_exists({field}) OR {field} <= :room",
                ExpressionAttributeValues={":a": amount, ":room": limit - amount, ":e": expires},
                ReturnValues="UPDATED_NEW",
            )
        except Exception as exc:  # ConditionalCheckFailedException
            code = getattr(exc, "response", {}).get("Error", {}).get("Code", "")
            if code == "ConditionalCheckFailedException":
                raise LimitReached(key) from exc
            raise
        return int(r["Attributes"][field])

    def reserve(self, now: datetime, est_micro: int) -> None:
        """Count one call and reserve its worst-case cost, or raise `LimitReached`."""
        now = now.astimezone(UTC)
        ttl = int(now.timestamp()) + 40 * 86400
        self._add(f"day#{now:%Y-%m-%d}", "calls", 1, self.daily_calls, ttl)
        self._add(f"month#{now:%Y-%m}", "micro", est_micro, self.monthly_micro, ttl)

    def settle(self, now: datetime, reserved_micro: int, actual_micro: int) -> int:
        """Replace the reservation with the real cost; returns the month's micro-dollars."""
        now = now.astimezone(UTC)
        ttl = int(now.timestamp()) + 40 * 86400
        r = self.table.update_item(
            Key={"pk": f"month#{now:%Y-%m}"},
            UpdateExpression="ADD micro :d SET expires = :e",
            ExpressionAttributeValues={":d": actual_micro - reserved_micro, ":e": ttl},
            ReturnValues="UPDATED_NEW",
        )
        return int(r["Attributes"]["micro"])


def cost_micro(input_tokens: int, output_tokens: int, in_price: float, out_price: float) -> int:
    """Micro-dollars of one call; prices are US$ per million tokens."""
    return round(input_tokens * in_price + output_tokens * out_price)
