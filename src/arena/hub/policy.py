"""Which measured values the Hub copy may carry (SPEC 17.z item 2, default deny).

A domain's `observed_value` is copied only when `docs/SOURCES.md` has a dated row that allows
redistribution with credit. Outcomes (YES/NO) are the project's own and are always kept.
"""

from __future__ import annotations

#: Raised whenever the table below changes; recorded in the MANIFEST and the commit message.
POLICY_VERSION = 1

#: Domain -> (kept?, reason shown on the card).
REDISTRIBUTION: dict[str, tuple[bool, str]] = {
    "power": (True, "SMARD.de, Bundesnetzagentur, CC BY 4.0"),
    "weather": (True, "Deutscher Wetterdienst through Bright Sky, CC BY 4.0"),
    "markets": (True, "European Central Bank reference rates; source cited, changes stated"),
    "toy": (True, "synthetic values made by this project's tests"),
    "crypto": (False, "CoinGecko API terms not yet read, so prices are not redistributed"),
    "attention": (False, "Wikimedia pageviews licence not yet verified"),
}


def keeps_values(domain: str) -> bool:
    """True when measured values of `domain` may be copied (unknown domains: no)."""
    return REDISTRIBUTION.get(domain, (False, ""))[0]


def reason(domain: str) -> str:
    """Why a domain's values are kept or left empty."""
    return REDISTRIBUTION.get(domain, (False, "no redistribution terms recorded"))[1]
