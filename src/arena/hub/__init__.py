"""Hugging Face Hub copies of the public record, the lab models and the Space (SPEC 17.z).

The git `ledger` branch stays the source of truth (I2): everything here is built from a verified
ledger checkout or from SHA-256-pinned lab files, and nothing flows back.
"""


class HubError(Exception):
    """A copy would be wrong: refused, never published."""
