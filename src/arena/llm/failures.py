"""Why an API call to the AI provider failed, read from the recorded skip detail (T634, T635).

The ledger keeps one reason code (`error`) and the provider's own message. The health check and
the site both need the cause behind it, so they read the message here. Nothing is written back:
old records are explained the same way as new ones.
"""

from __future__ import annotations

import re
from typing import Literal

#: `credit`: the account has no money left or reached its spend limit. `access`: the key was
#: refused. `provider`: any other failed call.
Cause = Literal["credit", "access", "provider"]

_CREDIT = re.compile(r"credit balance|billing_error|spend limit|usage limit|\bHTTP 402\b", re.I)
_ACCESS = re.compile(r"authentication_error|permission_error|AccessDenied|\bHTTP 40[13]\b", re.I)
_CALL = re.compile(r"\bHTTP \d{3}\b|connection error|\bbedrock \w+:", re.I)


def failure_cause(detail: str) -> Cause | None:
    """The cause named in a skip's detail, or None when it does not describe a failed API call."""
    if "LLMError" not in detail:
        return None
    if _CREDIT.search(detail):
        return "credit"
    if _ACCESS.search(detail):
        return "access"
    return "provider" if _CALL.search(detail) else None
