from __future__ import annotations

from dataclasses import FrozenInstanceError

import pytest
from tuntun_core.adapters.sqlcipher.cloud_activation_evidence import (
    SqlCloudActivationEvidenceStore,
)
from tuntun_core.bootstrap.owner_provider_budget_sources import (
    OwnerProviderBudgetReadSources,
)
from tuntun_core.services.budget.catalog import PriceCatalog
from tuntun_core.services.providers.defaults import ProviderDefaultsDocumentV1
from tuntun_core.services.providers.review import RuntimeProviderIdentity


class _SyntheticRuntimeIdentityReader:
    def __init__(self) -> None:
        self.calls = 0

    def require_current(self, provider: str) -> RuntimeProviderIdentity:
        del provider
        self.calls += 1
        return RuntimeProviderIdentity(
            project_id_commitment_sha256="0" * 64,
            credential_kind="project_service_account",
            admin_key_present=False,
        )


class _ProviderDefaultsSubclass(ProviderDefaultsDocumentV1):
    pass


class _PriceCatalogSubclass(PriceCatalog):
    pass


class _ActivationEvidenceSubclass(SqlCloudActivationEvidenceStore):
    pass


def _provider_defaults() -> ProviderDefaultsDocumentV1:
    return ProviderDefaultsDocumentV1.model_construct()


def _activation_evidence() -> SqlCloudActivationEvidenceStore:
    return object.__new__(SqlCloudActivationEvidenceStore)


def test_source_bundle_preserves_exact_sources_without_constructor_io() -> None:
    provider_defaults = _provider_defaults()
    price_catalog = PriceCatalog(prices=(), fx=None)
    runtime_identities = _SyntheticRuntimeIdentityReader()
    activation_evidence = _activation_evidence()

    sources = OwnerProviderBudgetReadSources(
        provider_defaults=provider_defaults,
        price_catalog=price_catalog,
        runtime_identities=runtime_identities,
        activation_evidence=activation_evidence,
    )

    assert sources.provider_defaults is provider_defaults
    assert sources.price_catalog is price_catalog
    assert sources.runtime_identities is runtime_identities
    assert sources.activation_evidence is activation_evidence
    assert runtime_identities.calls == 0


@pytest.mark.parametrize(
    ("field", "invalid"),
    (
        ("provider_defaults", object()),
        ("provider_defaults", _ProviderDefaultsSubclass.model_construct()),
        ("price_catalog", object()),
        ("price_catalog", _PriceCatalogSubclass(prices=(), fx=None)),
        ("runtime_identities", object()),
        ("runtime_identities", _SyntheticRuntimeIdentityReader),
        ("activation_evidence", object()),
        ("activation_evidence", object.__new__(_ActivationEvidenceSubclass)),
    ),
)
def test_source_bundle_rejects_invalid_source_shapes(field: str, invalid: object) -> None:
    values: dict[str, object] = {
        "provider_defaults": _provider_defaults(),
        "price_catalog": PriceCatalog(prices=(), fx=None),
        "runtime_identities": _SyntheticRuntimeIdentityReader(),
        "activation_evidence": _activation_evidence(),
    }
    values[field] = invalid

    with pytest.raises(TypeError, match="owner provider budget read source required"):
        OwnerProviderBudgetReadSources(**values)  # type: ignore[arg-type]


def test_source_bundle_is_frozen_slotted_and_repr_redacted() -> None:
    sources = OwnerProviderBudgetReadSources(
        provider_defaults=_provider_defaults(),
        price_catalog=PriceCatalog(prices=(), fx=None),
        runtime_identities=_SyntheticRuntimeIdentityReader(),
        activation_evidence=_activation_evidence(),
    )

    assert repr(sources) == "OwnerProviderBudgetReadSources()"
    assert not hasattr(sources, "__dict__")
    with pytest.raises(FrozenInstanceError):
        sources.price_catalog = PriceCatalog(prices=(), fx=None)  # type: ignore[misc]
