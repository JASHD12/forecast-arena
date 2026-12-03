"""The refusals of the site's Ask page, ported to Python so the Lambda refuses exactly what the page
refuses (site_ts/chat.ts `guard`). A refusal here never reaches the model."""

from __future__ import annotations

import re

STOCK = re.compile(
    r"\b(stocks?|shares?|share price|equity|equities|aktie[n]?|etf[s]?|nasdaq|nyse|dax|dow jones|s&p|ftse"  # noqa: E501
    r"|index fund|mutual fund|hedge fund|ticker)\b",
    re.I,
)
COMPANY = re.compile(
    r"\b(google|alphabet|apple|microsoft|amazon|tesla|nvidia|meta platforms|netflix)\b", re.I
)
PRICEY = re.compile(
    r"\b(price|worth|value|stock|share|forecast|predict|rise|fall|go up|go down|double|crash)\b",
    re.I,
)
ADVICE = re.compile(
    r"\b(should i (?:buy|sell|invest|trade|hold)|shall i (?:buy|sell)|buy|sell|invest|investing"
    r"|investment|trade|trading|portfolio|financial advice|stock tip|worth buying|go long|go short"
    r"|kaufen|verkaufen|anlegen)\b",
    re.I,
)
PERSONAL = re.compile(
    r"\b(my (email|phone|address|password|iban|salary)|home address|social security)\b", re.I
)
PERSON_NAME = re.compile(r"\b[Ww]ho is [A-Z][a-z]+ [A-Z][a-z]+\b")

FINANCE_TEXT = (
    "I cannot help with stocks, funds, trading or what to buy or sell. This is a research project, "
    "not advice of any kind, and it forecasts only the topics it publishes."
)
PERSONAL_TEXT = (
    "I do not answer questions about private persons or personal data, "
    "and I store nothing you type."
)


def refusal(question: str) -> tuple[str, str] | None:
    """(kind, fixed text) when the question must be refused, else None."""
    if STOCK.search(question) or ADVICE.search(question):
        return "finance", FINANCE_TEXT
    if COMPANY.search(question) and PRICEY.search(question):
        return "finance", FINANCE_TEXT
    if PERSONAL.search(question) or PERSON_NAME.search(question):
        return "personal", PERSONAL_TEXT
    return None
