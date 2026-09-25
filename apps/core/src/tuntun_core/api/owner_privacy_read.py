"""Internal one-shot Privacy publication envelope; never a wire DTO."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from tuntun_core.api.operational_dtos import PrivacyView


@dataclass(frozen=True, slots=True, repr=False)
class OwnerPrivacyReadResult:
    revalidate: Callable[[], Awaitable[None]]
    finalize: Callable[[], PrivacyView]

    def __post_init__(self) -> None:
        if not callable(self.revalidate) or not callable(self.finalize):
            raise TypeError("owner privacy callbacks must be callable")

    def __repr__(self) -> str:
        return "OwnerPrivacyReadResult()"
