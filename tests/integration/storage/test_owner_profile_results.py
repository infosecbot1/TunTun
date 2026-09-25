from __future__ import annotations

import asyncio
import base64
import importlib
import importlib.util
import json
from collections.abc import AsyncIterator
from dataclasses import dataclass, replace
from datetime import timedelta
from typing import Any
from uuid import uuid4

import pytest
import pytest_asyncio
from cryptography.hazmat.primitives.asymmetric import ec
from tuntun_core.adapters.sqlcipher.cloud_activation_evidence import (
    SqlCloudActivationEvidenceStore,
)
from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
from tuntun_core.api.auth_dtos import BoundActionRequest, BoundPasskeyAssertionRequest
from tuntun_core.api.owner_auth import OwnerRequestContext
from tuntun_core.api.profile_action_mapper import ProfileExportIntent
from tuntun_core.bootstrap.action_memory import (
    build_sqlcipher_action_memory_runtime,
    build_sqlcipher_lifecycle_external_action_provider,
    install_lifecycle_external_action_provider,
)
from tuntun_core.bootstrap.container import (
    build_task1_identity_container,
)
from tuntun_core.bootstrap.owner_mutations import build_owner_profile_mutation_runtime
from tuntun_core.bootstrap.owner_provider_budget_sources import (
    OwnerProviderBudgetReadSources,
)
from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty
from tuntun_core.services.budget.catalog import PriceCatalog
from tuntun_core.services.budget.evidence import BudgetEvidenceService
from tuntun_core.services.providers.defaults import ProviderDefaultsDocumentV1
from tuntun_core.services.providers.review import RuntimeProviderIdentity
from tuntun_core.services.storage_time import utc_storage
from tuntun_core.services.transactions.mutation_scope import AtomicMutationScope

from tests.identity_support import build_test_task1_accounting_factory
from tests.integration.data_lifecycle.test_export_delete import (
    _CompletingManagedBackupCatalog,
    _insert_lifecycle_subject,
    _profile_export_verifier,
    _profile_export_writer,
    _task1_test_keys,
)
from tests.integration.storage import test_production_owner_passkeys as passkeys
from tests.owner_privacy_read_support import disabled_owner_privacy_read_bundles
from tests.unit.api.test_owner_reachy_access_sources import sources as _reachy_access_sources


class Clock(passkeys._MutableClock):
    def monotonic(self) -> float:
        return self.now().timestamp()


class _UnavailableRuntimeIdentities:
    def require_current(self, provider: str) -> RuntimeProviderIdentity:
        del provider
        raise RuntimeError("synthetic runtime identity unavailable")


def _provider_budget_sources() -> OwnerProviderBudgetReadSources:
    return OwnerProviderBudgetReadSources(
        provider_defaults=ProviderDefaultsDocumentV1.model_validate(
            {
                "schema_version": "tuntun.provider-defaults.v1",
                "budget": {
                    "timezone": "Asia/Singapore",
                    "soft_limit_micros_sgd": 100_000_000,
                    "hard_limit_micros_sgd": 150_000_000,
                    "reservation_expiry_seconds": 300,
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
                    "qwen": None,
                },
            },
            strict=True,
        ),
        price_catalog=PriceCatalog(prices=(), fx=None),
        runtime_identities=_UnavailableRuntimeIdentities(),
        activation_evidence=object.__new__(SqlCloudActivationEvidenceStore),
    )


@dataclass
class ExportHarness:
    database: Any
    factory: Any
    clock: Any
    owner: Any
    actions: Any
    authentication: Any
    context: OwnerRequestContext
    prepared: Any
    grant: Any
    receipt: Any

    def gate(self) -> Any:
        name = "tuntun_core.api.profile_results"
        assert importlib.util.find_spec(name) is not None, "session-bound result gate is missing"
        module = importlib.import_module(name)
        return module.OwnerProfileExportResults(
            uow_factory=AtomicMutationScope(self.factory),
            authority=self.owner.auth.sessions,
            proposals=self.actions.action_proposals,
            authentication=self.authentication,
            store=self.actions.action_results,
            clock=self.clock,
        )


@pytest_asyncio.fixture
async def exported(migrated_database: Any) -> AsyncIterator[ExportHarness]:
    private_key = ec.generate_private_key(ec.SECP256R1())
    household_id, owner_id = passkeys._seed_owner_and_passkey(migrated_database.engine, private_key)
    principal = passkeys._principal(household_id, owner_id)
    context = OwnerRequestContext(principal=principal)
    passkeys._seed_admin_session(migrated_database.engine, principal)
    passkeys._seed_webauthn_session_authority(migrated_database.engine, principal)
    profile_id = uuid4()
    keys, clock = _task1_test_keys(), Clock()
    with migrated_database.engine.begin() as connection:
        _insert_lifecycle_subject(connection, household_id=household_id, subject_id=profile_id)
        connection.exec_driver_sql(
            "UPDATE subjects SET encrypted_display_label=? WHERE id=?",
            (
                ProfileCrypto(keys.profile.root_key, key_id=keys.profile.key_id).seal_display_label(
                    household_id, owner_id, 1, "Owner"
                ),
                str(owner_id),
            ),
        )
    factory, budget_guard = build_test_task1_accounting_factory(
        migrated_database.engine,
        clock,
        keys,
    )
    try:
        identity = build_task1_identity_container(
            factory,
            clock,
            keys,
            budget_guard=budget_guard,
            action_authorities_installed=True,
        )
        actions = build_sqlcipher_action_memory_runtime(
            factory,
            clock,
            keys,
            identity_services=identity.identity_services,
            budget_evidence=BudgetEvidenceService(bytes(range(32)), "budget-evidence-v1", clock),
        )
        provider = build_sqlcipher_lifecycle_external_action_provider(
            factory,
            clock,
            keys,
            budget_guard=budget_guard,
            receipts=actions.action_receipts,
            action_results=actions.action_results,
            memory_queries=actions.memory_queries,
            subject_revocations=identity.subject_revocation_cascade,
            backups=_CompletingManagedBackupCatalog(),
            profile_export_verifier=_profile_export_verifier(),
            profile_export_writer=_profile_export_writer(migrated_database.path.parent),
        )
        install_lifecycle_external_action_provider(actions.action_provider_registry, provider)
        privacy_sources = disabled_owner_privacy_read_bundles(
            factory=factory,
            clock=clock,
            boundary=_reachy_access_sources(privacy_authority=None).boundary,
        )
        owner = build_owner_profile_mutation_runtime(
            household_id=household_id,
            async_uow_factory=factory,
            clock=clock,
            keys=keys,
            action_memory=actions,
            authentication=identity.identity_services.authentication,
            relying_party=WebAuthnRelyingParty(
                rp_id=passkeys._RP_ID, origin=passkeys._ORIGIN, rp_name="Tuntun"
            ),
            provider_budget_read_sources=_provider_budget_sources(),
            reachy_access_read_sources=privacy_sources.reachy_access,
            offline_read_sources=privacy_sources.offline,
            privacy_read_sources=privacy_sources.privacy,
        )
        intent = ProfileExportIntent(profile_id=profile_id, exact_label="Shalini")
        idempotency_key = uuid4()
        prepared = await owner.mutations.prepare(context, intent, idempotency_key)
        step_up = owner.auth.step_up
        assert step_up is not None
        options = await step_up.create_passkey_options(
            BoundActionRequest(prepared_mutation_id=prepared.id, idempotency_key=idempotency_key),
            context,
        )
        payload = json.loads(base64.b64decode(options.public_key_options_json_b64))
        grant = await step_up.verify_passkey_assertion(
            BoundPasskeyAssertionRequest(
                prepared_mutation_id=prepared.id,
                idempotency_key=idempotency_key,
                assertion=passkeys._assertion(
                    private_key=private_key,
                    challenge=passkeys._unb64url(payload["challenge"]),
                    user_handle=passkeys._user_handle(household_id, owner_id),
                ),
            ),
            context,
        )
        receipt = await owner.mutations.execute(
            context, intent, idempotency_key, grant.step_up_grant_id
        )
        yield ExportHarness(
            migrated_database,
            factory,
            clock,
            owner,
            actions,
            identity.identity_services.authentication,
            context,
            prepared,
            grant,
            receipt,
        )
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_export_result_resolves_after_restart_and_consumes_once(
    exported: ExportHarness,
) -> None:
    view = await exported.gate().view_for_receipt(exported.context, exported.receipt)
    assert view.expires_in_seconds == 60
    artifact = await exported.gate().consume_once(view.one_time_token, exported.context, 60)
    payload = b"".join([chunk async for chunk in artifact.chunks])
    assert payload.startswith(b"TTBK1")
    assert artifact.safe_ascii_name == "profile-export.ttbk"
    await artifact.revalidate_authority()
    with pytest.raises(PermissionError):
        await exported.gate().consume_once(view.one_time_token, exported.context, 60)
    with exported.database.engine.connect() as connection:
        row = connection.exec_driver_sql(
            "SELECT state,token,token_sha256,document_json FROM lifecycle_action_results"
        ).one()
        assert tuple(row) == ("consumed", None, None, None)


@pytest.mark.asyncio
async def test_same_owner_different_session_cannot_consume(exported: ExportHarness) -> None:
    view = await exported.gate().view_for_receipt(exported.context, exported.receipt)
    other = exported.context.principal.model_copy(update={"admin_session_id": uuid4()})
    passkeys._seed_admin_session(exported.database.engine, other)
    passkeys._seed_webauthn_session_authority(exported.database.engine, other)
    with pytest.raises(PermissionError):
        await exported.gate().consume_once(
            view.one_time_token, OwnerRequestContext(principal=other), 60
        )
    await exported.gate().consume_once(view.one_time_token, exported.context, 60)


@pytest.mark.asyncio
async def test_result_lifetime_is_immutable_and_exact_sixty_seconds(
    exported: ExportHarness,
) -> None:
    first = await exported.gate().view_for_receipt(exported.context, exported.receipt)
    exported.clock.advance(timedelta(seconds=59))
    second = await exported.gate().view_for_receipt(exported.context, exported.receipt)
    assert second.one_time_token == first.one_time_token
    assert second.expires_in_seconds == 1
    exported.clock.advance(timedelta(seconds=1))
    with pytest.raises(PermissionError):
        await exported.gate().consume_once(first.one_time_token, exported.context, 60)
    with pytest.raises(PermissionError):
        await exported.gate().view_for_receipt(exported.context, exported.receipt)


@pytest.mark.asyncio
async def test_concurrent_result_consumers_have_one_winner(exported: ExportHarness) -> None:
    view = await exported.gate().view_for_receipt(exported.context, exported.receipt)
    results = await asyncio.gather(
        *(
            exported.gate().consume_once(view.one_time_token, exported.context, 60)
            for _ in range(2)
        ),
        return_exceptions=True,
    )
    assert sum(isinstance(result, PermissionError) for result in results) == 1
    assert sum(not isinstance(result, BaseException) for result in results) == 1


@pytest.mark.asyncio
async def test_rejected_context_does_not_decode_payload(
    exported: ExportHarness,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    view = await exported.gate().view_for_receipt(exported.context, exported.receipt)

    def fail_decode(*args: Any, **kwargs: Any) -> None:
        pytest.fail("payload decoded before authority validation")

    monkeypatch.setattr(
        "tuntun_core.adapters.sqlcipher.data_lifecycle._action_result_from_row", fail_decode
    )
    context = replace(
        exported.context,
        principal=exported.context.principal.model_copy(update={"session_version": 2}),
    )
    with pytest.raises(PermissionError):
        await exported.gate().consume_once(view.one_time_token, context, 60)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "field",
    ["grant_id", "receipt_id", "idempotency_key", "proposal_id", "resource_id", "profile_id"],
)
async def test_swapped_metadata_is_denied_before_payload_decode(
    exported: ExportHarness,
    monkeypatch: pytest.MonkeyPatch,
    field: str,
) -> None:
    view = await exported.gate().view_for_receipt(exported.context, exported.receipt)
    with exported.database.engine.begin() as connection:
        connection.exec_driver_sql(
            f"UPDATE lifecycle_action_results SET {field}=?", (str(uuid4()),)
        )

    def fail_decode(*args: Any, **kwargs: Any) -> None:
        pytest.fail("payload decoded for mismatched result authority")

    monkeypatch.setattr(
        "tuntun_core.adapters.sqlcipher.data_lifecycle._action_result_from_row", fail_decode
    )
    with pytest.raises(PermissionError):
        await exported.gate().consume_once(view.one_time_token, exported.context, 60)
    with exported.database.engine.connect() as connection:
        assert (
            connection.exec_driver_sql("SELECT state FROM lifecycle_action_results").scalar_one()
            == "available"
        )


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ["receipt", "grant", "proposal"])
async def test_authenticated_evidence_tampering_denies_before_decode(
    exported: ExportHarness,
    monkeypatch: pytest.MonkeyPatch,
    kind: str,
) -> None:
    view = await exported.gate().view_for_receipt(exported.context, exported.receipt)
    statements = {
        "receipt": "UPDATE action_receipts SET receipt_hmac=?",
        "grant": "UPDATE authentication_grants SET binding_hmac=?",
        "proposal": "UPDATE action_proposals SET draft_commitment_hmac=?",
    }
    with exported.database.engine.begin() as connection:
        connection.exec_driver_sql(statements[kind], (bytes(32),))

    def fail_decode(*args: Any, **kwargs: Any) -> None:
        pytest.fail("payload decoded for unauthenticated evidence")

    monkeypatch.setattr(
        "tuntun_core.adapters.sqlcipher.data_lifecycle._action_result_from_row", fail_decode
    )
    with pytest.raises(PermissionError):
        await exported.gate().consume_once(view.one_time_token, exported.context, 60)


@pytest.mark.asyncio
async def test_changed_caller_receipt_does_not_recover_token(exported: ExportHarness) -> None:
    receipt = exported.receipt.model_copy(update={"reason_code": "changed"})
    with pytest.raises(PermissionError):
        await exported.gate().view_for_receipt(exported.context, receipt)
    await exported.gate().view_for_receipt(exported.context, exported.receipt)


@pytest.mark.asyncio
async def test_download_at_fifty_nine_seconds_succeeds(exported: ExportHarness) -> None:
    view = await exported.gate().view_for_receipt(exported.context, exported.receipt)
    exported.clock.advance(timedelta(seconds=59))
    await exported.gate().consume_once(view.one_time_token, exported.context, 60)


@pytest.mark.asyncio
@pytest.mark.parametrize("age,max_age", [(60, 600), (10, 10), (-1, 60)])
async def test_download_age_cap_and_clock_rollback(
    exported: ExportHarness, age: int, max_age: int
) -> None:
    view = await exported.gate().view_for_receipt(exported.context, exported.receipt)
    exported.clock.advance(timedelta(seconds=age))
    with pytest.raises(PermissionError):
        await exported.gate().consume_once(view.one_time_token, exported.context, max_age)


@pytest.mark.asyncio
async def test_recovery_remembers_last_observed_time(exported: ExportHarness) -> None:
    exported.clock.advance(timedelta(seconds=30))
    view = await exported.gate().view_for_receipt(exported.context, exported.receipt)
    exported.clock.advance(timedelta(seconds=-1))
    with pytest.raises(PermissionError):
        await exported.gate().consume_once(view.one_time_token, exported.context, 60)


@pytest.mark.asyncio
async def test_deleted_target_is_terminalized_before_denial(exported: ExportHarness) -> None:
    view = await exported.gate().view_for_receipt(exported.context, exported.receipt)
    with exported.database.engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE subjects SET active=0 WHERE id=?", (str(exported.receipt.resource_id),)
        )
    with pytest.raises(PermissionError):
        await exported.gate().consume_once(view.one_time_token, exported.context, 60)
    with exported.database.engine.connect() as connection:
        row = connection.exec_driver_sql(
            "SELECT state,token,token_sha256,document_json FROM lifecycle_action_results"
        ).one()
        assert tuple(row) == ("cancelled", None, None, None)


@pytest.mark.asyncio
async def test_stream_revalidator_observes_target_revocation(exported: ExportHarness) -> None:
    view = await exported.gate().view_for_receipt(exported.context, exported.receipt)
    artifact = await exported.gate().consume_once(view.one_time_token, exported.context, 60)
    with exported.database.engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE subjects SET active=0 WHERE id=?", (str(exported.receipt.resource_id),)
        )
    with pytest.raises(PermissionError):
        await artifact.revalidate_authority()


@pytest.mark.asyncio
async def test_revoked_owner_session_rejects_result(exported: ExportHarness) -> None:
    view = await exported.gate().view_for_receipt(exported.context, exported.receipt)
    with exported.database.engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE admin_sessions SET revoked_at=?", (utc_storage(exported.clock.now()),)
        )
    with pytest.raises(PermissionError):
        await exported.gate().consume_once(view.one_time_token, exported.context, 60)


@pytest.mark.asyncio
async def test_consumed_grant_cannot_postdate_receipt(exported: ExportHarness) -> None:
    view = await exported.gate().view_for_receipt(exported.context, exported.receipt)
    exported.clock.advance(timedelta(seconds=5))
    with exported.database.engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE authentication_grants SET consumed_at=?", (utc_storage(exported.clock.now()),)
        )
    with pytest.raises(PermissionError):
        await exported.gate().consume_once(view.one_time_token, exported.context, 60)


@pytest.mark.asyncio
async def test_completed_result_survives_preparation_expiry(exported: ExportHarness) -> None:
    with exported.database.engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE prepared_mutations SET expires_at=?",
            (utc_storage(exported.clock.now() + timedelta(seconds=1)),),
        )
    exported.clock.advance(timedelta(seconds=2))
    view = await exported.gate().view_for_receipt(exported.context, exported.receipt)
    await exported.gate().consume_once(view.one_time_token, exported.context, 60)


class ScalarFatal(BaseException):
    pass


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", [PermissionError, asyncio.CancelledError, ScalarFatal])
async def test_final_fence_failure_rolls_back_consumption_and_preserves_fatal(
    exported: ExportHarness,
    failure: type[BaseException],
) -> None:
    view = await exported.gate().view_for_receipt(exported.context, exported.receipt)
    gate = exported.gate()
    trusted = gate._authority

    class FinalFenceFailure:
        def __init__(self) -> None:
            self.uow: object | None = None

        async def require_current_in_uow(
            self, uow: object, context: OwnerRequestContext, now: Any
        ) -> OwnerRequestContext:
            if self.uow is not None:
                assert self.uow is uow
                raise failure("final authority fence")
            self.uow = uow
            return await trusted.require_current_in_uow(uow, context, now)

    gate._authority = FinalFenceFailure()
    with pytest.raises(failure):
        await gate.consume_once(view.one_time_token, exported.context, 60)
    await exported.gate().consume_once(view.one_time_token, exported.context, 60)


@pytest.mark.asyncio
async def test_final_fence_checks_elapsed_token_deadline(exported: ExportHarness) -> None:
    view = await exported.gate().view_for_receipt(exported.context, exported.receipt)
    gate = exported.gate()
    trusted = gate._authority

    class AdvancingAuthority:
        calls = 0

        async def require_current_in_uow(
            self, uow: object, context: OwnerRequestContext, now: Any
        ) -> OwnerRequestContext:
            result = await trusted.require_current_in_uow(uow, context, now)
            self.calls += 1
            if self.calls == 2:
                exported.clock.advance(timedelta(seconds=60))
            return result

    gate._authority = AdvancingAuthority()
    with pytest.raises(PermissionError):
        await gate.consume_once(view.one_time_token, exported.context, 60)
    with exported.database.engine.connect() as connection:
        assert (
            connection.exec_driver_sql("SELECT state FROM lifecycle_action_results").scalar_one()
            == "available"
        )


@pytest.mark.asyncio
@pytest.mark.parametrize("operation", ["recover", "consume"])
async def test_deleted_target_clearing_commits_when_release_deadline_elapses(
    exported: ExportHarness,
    monkeypatch: pytest.MonkeyPatch,
    operation: str,
) -> None:
    view = await exported.gate().view_for_receipt(exported.context, exported.receipt)
    with exported.database.engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE subjects SET active=0 WHERE id=?", (str(exported.receipt.resource_id),)
        )
    store = exported.actions.action_results
    method = (
        "recover_token_for_receipt_in_uow"
        if operation == "recover"
        else "consume_authenticated_once_in_uow"
    )
    original = getattr(store, method)

    async def delayed_terminalization(*args: Any, **kwargs: Any) -> Any:
        result = await original(*args, **kwargs)
        assert result is None
        exported.clock.advance(timedelta(seconds=60))
        return result

    monkeypatch.setattr(store, method, delayed_terminalization)
    with pytest.raises(PermissionError):
        if operation == "recover":
            await exported.gate().view_for_receipt(exported.context, exported.receipt)
        else:
            await exported.gate().consume_once(view.one_time_token, exported.context, 60)
    with exported.database.engine.connect() as connection:
        row = connection.exec_driver_sql(
            "SELECT state,token,token_sha256,document_json FROM lifecycle_action_results"
        ).one()
        assert tuple(row) == ("cancelled", None, None, None)


@pytest.mark.asyncio
async def test_recovery_persists_final_observation_and_denies_later_rollback(
    exported: ExportHarness,
) -> None:
    gate = exported.gate()
    trusted = gate._authority

    class AdvancingFinalAuthority:
        calls = 0

        async def require_current_in_uow(
            self,
            uow: object,
            context: OwnerRequestContext,
            now: Any,
        ) -> OwnerRequestContext:
            result = await trusted.require_current_in_uow(uow, context, now)
            self.calls += 1
            if self.calls == 2:
                exported.clock.advance(timedelta(seconds=2))
            return result

    gate._authority = AdvancingFinalAuthority()
    view = await gate.view_for_receipt(exported.context, exported.receipt)
    assert view.expires_in_seconds == 58
    with exported.database.engine.connect() as connection:
        last_seen = connection.exec_driver_sql(
            "SELECT last_seen_at FROM lifecycle_action_results"
        ).scalar_one()
        assert last_seen == utc_storage(exported.clock.now())
    exported.clock.advance(timedelta(seconds=-1))
    with pytest.raises(PermissionError):
        await exported.gate().consume_once(view.one_time_token, exported.context, 60)


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", [asyncio.CancelledError, ScalarFatal])
async def test_terminal_denial_preserves_fatal_failure_and_transaction_rollback(
    exported: ExportHarness,
    monkeypatch: pytest.MonkeyPatch,
    failure: type[BaseException],
) -> None:
    view = await exported.gate().view_for_receipt(exported.context, exported.receipt)
    with exported.database.engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE subjects SET active=0 WHERE id=?", (str(exported.receipt.resource_id),)
        )
    store = exported.actions.action_results
    original = store.consume_authenticated_once_in_uow

    async def interrupted_terminalization(*args: Any, **kwargs: Any) -> Any:
        result = await original(*args, **kwargs)
        assert result is None
        raise failure("interrupted before terminal commit")

    monkeypatch.setattr(store, "consume_authenticated_once_in_uow", interrupted_terminalization)
    with pytest.raises(failure):
        await exported.gate().consume_once(view.one_time_token, exported.context, 60)
    with exported.database.engine.connect() as connection:
        assert (
            connection.exec_driver_sql("SELECT state FROM lifecycle_action_results").scalar_one()
            == "available"
        )


@pytest.mark.asyncio
@pytest.mark.parametrize("delay_seconds", [60, -1])
async def test_recovery_rechecks_release_time_after_observation_write(
    exported: ExportHarness,
    monkeypatch: pytest.MonkeyPatch,
    delay_seconds: int,
) -> None:
    initial = utc_storage(exported.clock.now())
    exported.clock.advance(timedelta(seconds=1))
    store = exported.actions.action_results
    original = store.record_recovery_observation_in_uow

    async def delayed_observation(*args: Any, **kwargs: Any) -> None:
        await original(*args, **kwargs)
        exported.clock.advance(timedelta(seconds=delay_seconds))

    monkeypatch.setattr(store, "record_recovery_observation_in_uow", delayed_observation)
    with pytest.raises(PermissionError):
        await exported.gate().view_for_receipt(exported.context, exported.receipt)
    with exported.database.engine.connect() as connection:
        row = connection.exec_driver_sql(
            "SELECT state,last_seen_at FROM lifecycle_action_results"
        ).one()
        assert tuple(row) == ("available", initial)


@pytest.mark.asyncio
async def test_recovery_persists_authority_time_once_and_reports_release_remaining_time(
    exported: ExportHarness,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    exported.clock.advance(timedelta(seconds=1))
    authorized_at = utc_storage(exported.clock.now())
    store = exported.actions.action_results
    original = store.record_recovery_observation_in_uow
    writes = 0

    async def delayed_observation(*args: Any, **kwargs: Any) -> None:
        nonlocal writes
        writes += 1
        await original(*args, **kwargs)
        exported.clock.advance(timedelta(seconds=2))

    monkeypatch.setattr(store, "record_recovery_observation_in_uow", delayed_observation)
    view = await exported.gate().view_for_receipt(exported.context, exported.receipt)
    assert writes == 1
    assert view.expires_in_seconds == 57
    with exported.database.engine.connect() as connection:
        assert (
            connection.exec_driver_sql(
                "SELECT last_seen_at FROM lifecycle_action_results"
            ).scalar_one()
            == authorized_at
        )
