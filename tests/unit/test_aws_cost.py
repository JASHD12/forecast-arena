"""The AWS cost result (T493): the request window and the summary, with a fake Cost Explorer."""

from datetime import date

from arena.lab.aws_cost import fetch, month_window, summarise

RESP = {
    "ResultsByTime": [
        {
            "Groups": [
                {"Keys": ["Amazon S3"], "Metrics": {"UnblendedCost": {"Amount": "0.0123456"}}},
                {"Keys": ["AWS Lambda"], "Metrics": {"UnblendedCost": {"Amount": "0.5"}}},
                {"Keys": ["Amazon S3"], "Metrics": {"UnblendedCost": {"Amount": "0.01"}}},
            ]
        }
    ]
}


def test_window_is_month_start_to_tomorrow_exclusive() -> None:
    assert month_window(date(2026, 12, 4)) == ("2026-12-01", "2026-12-05")
    assert month_window(date(2026, 12, 31)) == ("2026-12-01", "2027-01-01")


def test_summary_sorts_sums_and_shares_the_cap() -> None:
    s = summarise(RESP, date(2026, 12, 4), 10.0)
    assert [x["service"] for x in s["services"]] == ["AWS Lambda", "Amazon S3"]
    assert s["services"][1]["usd"] == 0.0223
    assert s["total_usd"] == 0.5223 and s["share_of_cap"] == 0.0522
    assert s["month"] == "2026-12" and s["cap_usd"] == 10.0


def test_empty_response_is_zero() -> None:
    s = summarise({}, date(2026, 12, 4), 10.0)
    assert s["services"] == [] and s["total_usd"] == 0 and s["share_of_cap"] == 0


def test_fetch_makes_one_grouped_call() -> None:
    class Fake:
        def __init__(self) -> None:
            self.calls: list[dict] = []

        def get_cost_and_usage(self, **kw):
            self.calls.append(kw)
            return RESP

    f = Fake()
    fetch(f, date(2026, 12, 4))
    assert len(f.calls) == 1 and f.calls[0]["GroupBy"][0]["Key"] == "SERVICE"


def test_negative_zero_is_written_as_zero() -> None:
    from datetime import date

    from arena.lab import aws_cost as ac

    resp = {
        "ResultsByTime": [
            {
                "Groups": [
                    {
                        "Keys": ["AWS Data Transfer"],
                        "Metrics": {"UnblendedCost": {"Amount": "-0.0"}},
                    }
                ]
            }
        ]
    }
    out = ac.summarise(resp, date(2026, 12, 5), 10.0)
    assert str(out["total_usd"]) == "0.0" and str(out["services"][0]["usd"]) == "0.0"
    assert str(out["share_of_cap"]) == "0.0"
