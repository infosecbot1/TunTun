"""Internal synchronous publication seam; never an HTTP request or response DTO."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from tuntun_core.api.operational_read_dtos import OwnerOfflineStatusView


@dataclass(frozen=True, slots=True, repr=False)
class OwnerOfflineReadResult:
    finalize: Callable[[], OwnerOfflineStatusView]

    def __post_init__(self) -> None:
        if not callable(self.finalize):
            raise TypeError("owner offline finalizer must be callable")

    def __repr__(self) -> str:
        return "OwnerOfflineReadResult()"


__all__ = ("OwnerOfflineReadResult",)
