"""The object-store interface shared by the lab retrain and the data lake (T575)."""

from __future__ import annotations

from typing import Protocol


class ObjectStore(Protocol):
    """Where the registry entry goes (a folder locally, an S3 prefix in the cloud)."""

    def put(self, key: str, data: bytes) -> None: ...
