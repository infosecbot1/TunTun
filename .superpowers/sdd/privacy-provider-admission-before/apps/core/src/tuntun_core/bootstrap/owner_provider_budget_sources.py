"""Production-owned sources for owner provider and budget read projections."""

from __future__ import annotations

from dataclasses import dataclass

from tuntun_core.adapters.sqlcipher.cloud_activation_evidence import (
    SqlCloudActivationEvidenceStore,
)
from tuntun_core.services.budget.catalog import PriceCatalog
from tuntun_core.services.providers.defaults import ProviderDefaultsDocumentV1
from tuntun_core.services.providers.review import RuntimeProviderIdentityReader


@dataclass(frozen=True, repr=False, slots=True)
class OwnerProviderBudgetReadSources:
    """Effective read sources assembled by the production container."""

    provider_defaults: ProviderDefaultsDocumentV1
    price_catalog: PriceCatalog
    runtime_identities: RuntimeProviderIdentityReader
    activation_evidence: SqlCloudActivationEvidenceStore

    def __post_init__(self) -> None:
        if (
            type(self.provider_defaults) is not ProviderDefaultsDocumentV1
            or type(self.price_catalog) is not PriceCatalog
            or isinstance(self.runtime_identities, type)
            or not callable(getattr(self.runtime_identities, "require_current", None))
            or type(self.activation_evidence) is not SqlCloudActivationEvidenceStore
        ):
            raise TypeError("owner provider budget read source required")

    def __repr__(self) -> str:
        return "OwnerProviderBudgetReadSources()"


__all__ = ["OwnerProviderBudgetReadSources"]
