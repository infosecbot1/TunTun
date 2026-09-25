"""UNEXECUTED Task 2 draft for tests/contract/test_owner_search_catalog.py.

The source-text checks deliberately resolve from the future real test location and
the repository root.  Do not rewrite them to resolve relative to .superpowers/sdd.
"""

from __future__ import annotations

from pathlib import Path
from typing import cast

import pytest
from tuntun_core.bootstrap.owner_search_catalog import build_owner_search_catalog
from tuntun_core.services.owner_search import (
    OwnerSearchCatalog,
    OwnerSearchProviderLabel,
    OwnerSearchRouteLabel,
)
from tuntun_core.services.providers.defaults import ProviderDefaultsDocumentV1

PROJECT_ROOT = Path(__file__).resolve().parents[2]
ROUTES = (
    ("home", "route.home", "Home", "होम"),
    ("family", "route.family", "Family + memory", "परिवार और स्मृति"),
    ("approvals", "route.approvals", "Approvals", "अनुमोदन"),
    ("people-identity", "route.peopleIdentity", "People & identity", "लोग और पहचान"),
    ("memory", "route.memory", "Memory", "स्मृति"),
    ("ai-budget", "route.aiBudget", "AI & budget", "एआई और बजट"),
    ("reachy-offline", "route.reachyOffline", "Reachy & offline", "रीची और ऑफलाइन"),
    ("privacy", "route.privacy", "Privacy", "गोपनीयता"),
    ("privacy-access", "route.privacyAccess", "Privacy & access", "गोपनीयता और पहुंच"),
    ("backups", "route.backups", "Backups", "बैकअप"),
    ("audit", "route.audit", "Audit", "ऑडिट"),
    ("system", "route.system", "System", "सिस्टम"),
)


def _provider_defaults_payload(*, qwen_enabled: bool | None) -> dict[str, object]:
    providers: dict[str, object] = {
        "openai": {
            "sdk_retries": 0,
            "telemetry_enabled": False,
            "dedicated_project_required": True,
            "provider_hard_limit": {
                "currency": "USD",
                "interval": "provider_month",
                "maximum_threshold_micros_usd": 100_000_000,
                "enforcement_status": "enforcing",
                "runtime_admin_key_forbidden": True,
            },
        },
        "qwen": None,
    }
    if qwen_enabled is not None:
        providers["qwen"] = {
            "enabled": qwen_enabled,
            "live_shadow": False,
            "region": "ap-southeast-1",
            "endpoint_authority_receipt_id": None,
            "sdk_retries": 0,
            "runtime_models": ("qwen3.7-plus",),
            "benchmark_only_models": ("qwen3.7-max",),
            "maximum_sensitivity": "household",
        }
    return {
        "schema_version": "tuntun.provider-defaults.v1",
        "budget": {
            "timezone": "Asia/Singapore",
            "soft_limit_micros_sgd": 100_000_000,
            "hard_limit_micros_sgd": 150_000_000,
            "reservation_expiry_seconds": 900,
        },
        "providers": providers,
    }


def _provider_defaults(*, qwen_enabled: bool | None) -> ProviderDefaultsDocumentV1:
    return ProviderDefaultsDocumentV1.model_validate(
        _provider_defaults_payload(qwen_enabled=qwen_enabled),
        strict=True,
    )


def test_catalog_has_all_twelve_routes_in_exact_server_order_with_exact_labels() -> None:
    catalog = build_owner_search_catalog(_provider_defaults(qwen_enabled=None))

    assert type(catalog) is OwnerSearchCatalog
    assert catalog.routes == tuple(
        OwnerSearchRouteLabel(route_id, english, hindi)
        for route_id, _label_key, english, hindi in ROUTES
    )
    assert tuple(route.route_id for route in catalog.routes) == tuple(row[0] for row in ROUTES)
    assert len(catalog.routes) == len(set(route.route_id for route in catalog.routes)) == 12


def test_i18n_has_each_exact_english_and_hindi_route_entry_once_per_locale() -> None:
    source = (PROJECT_ROOT / "apps/admin/src/i18n.ts").read_text(encoding="utf-8")
    english_source = source.split("const englishMessages = {", 1)[1].split(
        "} as const;\n\nexport type MessageKey",
        1,
    )[0]
    hindi_source = source.split(
        "const hindiMessages: Record<MessageKey, string> = {",
        1,
    )[1].split("\n};\n\nexport const messages", 1)[0]

    for _route_id, label_key, english, hindi in ROUTES:
        assert english_source.count(f'  "{label_key}": "{english}",') == 1
        assert hindi_source.count(f'  "{label_key}": "{hindi}",') == 1


def test_app_registers_each_exact_route_id_and_label_key_pair_once() -> None:
    source = (PROJECT_ROOT / "apps/admin/src/app.tsx").read_text(encoding="utf-8")
    route_source = source.split(
        "const routes: Array<{id: RouteId; labelKey: MessageKey}> = [",
        1,
    )[1].split("\n];", 1)[0]

    assert route_source.count("{id:") == 12
    for route_id, label_key, _english, _hindi in ROUTES:
        assert route_source.count(f'  {{id: "{route_id}", labelKey: "{label_key}"}},') == 1


def test_catalog_construction_rejects_non_exact_provider_defaults_object() -> None:
    faithful_but_non_model_payload = _provider_defaults_payload(qwen_enabled=False)

    class ProviderDefaultsDocumentV1Subclass(ProviderDefaultsDocumentV1):
        pass

    faithful_but_non_exact_model = ProviderDefaultsDocumentV1Subclass.model_validate(
        faithful_but_non_model_payload,
        strict=True,
    )

    with pytest.raises(TypeError):
        build_owner_search_catalog(
            cast(ProviderDefaultsDocumentV1, faithful_but_non_model_payload)
        )
    with pytest.raises(TypeError):
        build_owner_search_catalog(faithful_but_non_exact_model)


@pytest.mark.parametrize(
    ("qwen_enabled", "expected"),
    (
        (None, (OwnerSearchProviderLabel("openai", "OpenAI"),)),
        (
            False,
            (
                OwnerSearchProviderLabel("openai", "OpenAI"),
                OwnerSearchProviderLabel("qwen", "Qwen"),
            ),
        ),
        (
            True,
            (
                OwnerSearchProviderLabel("openai", "OpenAI"),
                OwnerSearchProviderLabel("qwen", "Qwen"),
            ),
        ),
    ),
)
def test_catalog_provider_order_depends_only_on_optional_qwen_presence(
    qwen_enabled: bool | None,
    expected: tuple[OwnerSearchProviderLabel, ...],
) -> None:
    catalog = build_owner_search_catalog(_provider_defaults(qwen_enabled=qwen_enabled))

    assert catalog.providers == expected
