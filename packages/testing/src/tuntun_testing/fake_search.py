from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import cast

from tuntun_contracts.search import SanitizedSearchRequest, SearchFirstPassResult

from .fake_providers import ExpectedCall, ObservedCall, _ScriptedFake


class FakeSearch(_ScriptedFake):
    """Strict scripted fake for the provider-independent search port."""

    def __init__(
        self,
        expectations: Iterable[ExpectedCall],
        observer: Callable[[ObservedCall], None] | None = None,
    ) -> None:
        super().__init__(expectations, observer)

    async def search(self, request: SanitizedSearchRequest) -> SearchFirstPassResult:
        return cast(
            SearchFirstPassResult,
            self._take("search.search", (request,)),
        )


__all__ = ("FakeSearch",)
