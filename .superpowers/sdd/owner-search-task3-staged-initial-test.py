"""UNEXECUTED Task 3 draft for tests/integration/storage/test_owner_search_views.py.

Promotion is gated on accepted Task 2 modules and a callable real-auth Task 3
scaffold.  This staged source must not be imported or collected in place.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import timedelta
from typing import Any
from uuid import UUID

import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from tuntun_core.adapters.sqlcipher.owner_backup_tokens import BackupTokenCipher
from tuntun_core.adapters.sqlcipher.owner_search_views import SqlOwnerSearchReader
from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
from tuntun_core.api.owner_admin_dtos import (
    OwnerSearchFilter,
    OwnerSearchResultView,
    OwnerSearchView,
)
from tuntun_core.api.owner_auth import OwnerRequestContext
from tuntun_core.bootstrap.container import build_task1_sqlcipher_uow_factory
from tuntun_core.bootstrap.owner_search_catalog import build_owner_search_catalog
from tuntun_core.services.providers.defaults import ProviderDefaultsDocumentV1

from tests.identity_support import task1_test_identity_keys
from tests.integration.storage import test_owner_backup_views as backup_support
from tests.integration.storage import test_production_owner_passkeys as auth

pytestmark = pytest.mark.asyncio

_BACKUP_RESULT_PREFIX = "owner_record:backup:"
_UNICODE_OWNER_LABEL = "AI Shalini 花 é 🌻"
_FOUR_SOURCE_BACKUP_LABEL = "backup-AI_2026.09.20"
_AFTER_PAGE_QUERY = "Needle101"
_AFTER_PAGE_LABEL = "backup-Needle101"
_PUBLIC_BACKUP_PAGE_SIZE = 100


class Clock(auth._MutableClock):
    def monotonic(self) -> float:
        return self.now().timestamp()


@dataclass(frozen=True, slots=True)
class Runtime:
    engine: Any
    factory: Any
    clock: Clock
    keys: Any
    context: OwnerRequestContext
    authority: Any
    reader: SqlOwnerSearchReader
    crypto: ProfileCrypto
    tokens: BackupTokenCipher
    catalog: Any

    @property
    def household(self) -> UUID:
        return self.context.principal.household_id

    @property
    def owner(self) -> UUID:
        return self.context.principal.subject_id


def _provider_defaults_with_qwen() -> ProviderDefaultsDocumentV1:
    return ProviderDefaultsDocumentV1.model_validate(
        {
            "schema_version": "tuntun.provider-defaults.v1",
            "budget": {
                "timezone": "Asia/Singapore",
                "soft_limit_micros_sgd": 100_000_000,
                "hard_limit_micros_sgd": 150_000_000,
                "reservation_expiry_seconds": 900,
            },
            "providers": {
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
                "qwen": {
                    "enabled": False,
                    "live_shadow": False,
                    "region": "ap-southeast-1",
                    "endpoint_authority_receipt_id": None,
                    "sdk_retries": 0,
                    "runtime_models": ("qwen3.7-plus",),
                    "benchmark_only_models": ("qwen3.7-max",),
                    "maximum_sensitivity": "household",
                },
            },
        },
        strict=True,
    )


@asynccontextmanager
async def _runtime(migrated_database: Any) -> AsyncIterator[Runtime]:
    engine = migrated_database.engine
    household, owner = auth._seed_owner_and_passkey(
        engine,
        ec.generate_private_key(ec.SECP256R1()),
    )
    context = OwnerRequestContext(principal=auth._principal(household, owner))
    auth._seed_admin_session(engine, context.principal)
    auth._seed_webauthn_session_authority(engine, context.principal)

    keys = task1_test_identity_keys()
    clock = Clock()
    crypto = ProfileCrypto(keys.profile.root_key, key_id=keys.profile.key_id)
    with engine.begin() as tx:
        tx.exec_driver_sql(
            "UPDATE subjects SET encrypted_display_label=? WHERE id=?",
            (
                crypto.seal_display_label(
                    household,
                    owner,
                    context.principal.profile_version,
                    _UNICODE_OWNER_LABEL,
                ),
                str(owner),
            ),
        )

    factory = build_task1_sqlcipher_uow_factory(engine, clock, keys)
    try:
        authority = auth._owner_service(factory, None, clock)
        catalog = build_owner_search_catalog(_provider_defaults_with_qwen())
        reader = SqlOwnerSearchReader(
            household_id=household,
            async_uow_factory=factory,
            clock=clock,
            keys=keys,
            authority=authority,
            catalog=catalog,
        )
        tokens = BackupTokenCipher(
            keys.profile.root_key,
            source_key_id=keys.profile.key_id,
            household_id=household,
        )
        yield Runtime(
            engine=engine,
            factory=factory,
            clock=clock,
            keys=keys,
            context=context,
            authority=authority,
            reader=reader,
            crypto=crypto,
            tokens=tokens,
            catalog=catalog,
        )
    except BaseException as primary:
        try:
            await factory.aclose()
        except BaseException as cleanup:
            primary.add_note(
                f"owner search fixture cleanup raised {type(cleanup).__name__}: {cleanup}"
            )
        raise
    else:
        await factory.aclose()


def _result(
    result_id: str,
    kind: str,
    label: str,
    target_route: str,
) -> OwnerSearchResultView:
    return OwnerSearchResultView.model_validate(
        {
            "result_id": result_id,
            "kind": kind,
            "label": label,
            "target_route": target_route,
            "description": None,
        },
        strict=True,
    )


def _backup_handle(result: OwnerSearchResultView) -> str:
    assert result.result_id.startswith(_BACKUP_RESULT_PREFIX)
    handle = result.result_id.removeprefix(_BACKUP_RESULT_PREFIX)
    assert handle.startswith("backh_v1_")
    assert len(handle) == 81
    return handle


async def test_four_source_projection_preserves_unicode_and_decodes_real_backup_handle(
    migrated_database: Any,
) -> None:
    async with _runtime(migrated_database) as rt:
        backup_id = UUID("00000000-0000-4000-8000-000000000501")
        backup_support._insert_complete(
            rt,
            backup_id,
            label=_FOUR_SOURCE_BACKUP_LABEL,
        )

        assert tuple(provider.provider for provider in rt.catalog.providers) == (
            "openai",
            "qwen",
        )
        observed = await rt.reader.search(rt.context, OwnerSearchFilter(query="AI", limit=8))

        assert len(observed.results) == 4
        backup_result = observed.results[3]
        handle = _backup_handle(backup_result)
        assert rt.tokens.open_handle(rt.context, handle) == backup_id
        assert str(backup_id) not in observed.model_dump_json()
        assert observed == OwnerSearchView(
            query="AI",
            results=(
                _result("route:ai-budget", "route", "AI & budget", "ai-budget"),
                _result(
                    f"owner_record:profile:{rt.owner}",
                    "owner_record",
                    _UNICODE_OWNER_LABEL,
                    "people-identity",
                ),
                _result(
                    "owner_record:provider:openai",
                    "owner_record",
                    "OpenAI",
                    "ai-budget",
                ),
                _result(
                    f"{_BACKUP_RESULT_PREFIX}{handle}",
                    "owner_record",
                    _FOUR_SOURCE_BACKUP_LABEL,
                    "backups",
                ),
            ),
            truncated=False,
        )
        assert observed.results[1].label == _UNICODE_OWNER_LABEL


async def test_match_after_public_backup_page_one_is_found_in_full_corpus(
    migrated_database: Any,
) -> None:
    async with _runtime(migrated_database) as rt:
        match_id = UUID(int=50_000 + _PUBLIC_BACKUP_PAGE_SIZE)
        for index in range(_PUBLIC_BACKUP_PAGE_SIZE + 1):
            backup_id = UUID(int=50_000 + index)
            backup_support._insert_complete(
                rt,
                backup_id,
                created_at=auth._NOW - timedelta(days=1, seconds=index),
                label=(
                    _AFTER_PAGE_LABEL
                    if index == _PUBLIC_BACKUP_PAGE_SIZE
                    else f"backup-page-{index:03d}"
                ),
            )

        observed = await rt.reader.search(
            rt.context,
            OwnerSearchFilter(query=_AFTER_PAGE_QUERY, limit=8),
        )

        assert len(observed.results) == 1
        only_result = observed.results[0]
        handle = _backup_handle(only_result)
        assert rt.tokens.open_handle(rt.context, handle) == match_id
        assert str(match_id) not in observed.model_dump_json()
        assert observed == OwnerSearchView(
            query=_AFTER_PAGE_QUERY,
            results=(
                _result(
                    f"{_BACKUP_RESULT_PREFIX}{handle}",
                    "owner_record",
                    _AFTER_PAGE_LABEL,
                    "backups",
                ),
            ),
            truncated=False,
        )
