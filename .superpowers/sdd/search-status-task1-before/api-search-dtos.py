from __future__ import annotations

from typing import Final

from tuntun_contracts.search import (
    SearchModeSummaryV1 as ContractSearchModeSummaryV1,
)
from tuntun_contracts.search import SearchStatusV1 as ContractSearchStatusV1
from tuntun_core.api.dtos import OwnerApiModel


class SearchModeSummaryV1(ContractSearchModeSummaryV1, OwnerApiModel):
    """Content-minimal web-mode projection safe for the owner console."""


class SearchStatusV1(ContractSearchStatusV1, OwnerApiModel):
    """Fresh owner-only search status with no query or retrieved content."""

    mode: SearchModeSummaryV1


SEARCH_OWNER_DTO_MODELS: Final[tuple[type[OwnerApiModel], ...]] = (
    SearchModeSummaryV1,
    SearchStatusV1,
)


__all__ = (
    "SEARCH_OWNER_DTO_MODELS",
    "SearchModeSummaryV1",
    "SearchStatusV1",
)
