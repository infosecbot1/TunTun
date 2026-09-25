from __future__ import annotations

from typing import Final

from tuntun_core.services.owner_search import (
    CANONICAL_OWNER_SEARCH_ROUTE_LABELS,
    OwnerSearchCatalog,
    OwnerSearchProviderLabel,
    OwnerSearchRouteLabel,
)
from tuntun_core.services.providers.defaults import ProviderDefaultsDocumentV1

_PHASE1_ROUTES: Final = tuple(
    OwnerSearchRouteLabel(route_id, english_label, hindi_label)
    for route_id, english_label, hindi_label in CANONICAL_OWNER_SEARCH_ROUTE_LABELS
)


def build_owner_search_catalog(
    provider_defaults: ProviderDefaultsDocumentV1,
) -> OwnerSearchCatalog:
    if type(provider_defaults) is not ProviderDefaultsDocumentV1:
        raise TypeError("owner search provider defaults must have the exact type")
    validated = ProviderDefaultsDocumentV1.model_validate(
        provider_defaults.model_dump(mode="python"),
        strict=True,
    )
    providers = [OwnerSearchProviderLabel("openai", "OpenAI")]
    if validated.providers.qwen is not None:
        providers.append(OwnerSearchProviderLabel("qwen", "Qwen"))
    return OwnerSearchCatalog(
        routes=_PHASE1_ROUTES,
        providers=tuple(providers),
    )
