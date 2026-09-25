# mypy: disable-error-code="no-untyped-def"
from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import cast
from uuid import UUID, uuid4, uuid5

import pytest
import rfc8785
from rfc8785._impl import _Value as Rfc8785Value
from tuntun_contracts.actions import ActionBinding
from tuntun_contracts.base import Commitment, Sensitivity, canonical_bytes
from tuntun_contracts.budget import BudgetReservationRequest, WebSearchUsageUnits
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.policy import AssuranceLevel, AuthContext
from tuntun_contracts.provider import RouteAuthorization
from tuntun_contracts.search import SearchRouteAuthorization
from tuntun_core.adapters.keychain.provider import InMemorySecretProvider
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.identity_repositories import (
    SqlProviderCallsRevocationPort,
    _receipt_ids_blob,
)
from tuntun_core.adapters.sqlcipher.search_status_repository import SqlSearchStatusRepository
from tuntun_core.adapters.sqlcipher.subject_revocation_effect_repository import (
    DownstreamEffectReceipt,
)
from tuntun_core.bootstrap.container import (
    SEARCH_FEATURE_HEAD,
    Task1CapabilityStage,
    build_task1_identity_container,
    build_task1_identity_services_container,
    build_task1_sqlcipher_uow_factory,
)
from tuntun_core.domain.profile import (
    ConsentPurpose,
    ConsentReceipt,
    Profile,
    ProfileClass,
    RevokeConsent,
)
from tuntun_core.services.actions.parameter_binding import consent_parameters
from tuntun_core.services.audit.ledger import AsyncAuditLedger, AuditLedger
from tuntun_core.services.budget.month import singapore_month_key
from tuntun_core.services.identity.consent import _subject_consent_receipt_fields
from tuntun_core.services.identity.runtime import (
    HmacReceiptSigner,
    IdentityAuditLedger,
    PrivateCommitmentService,
    Task1ConsentRevocationAuditMapper,
)
from tuntun_core.services.identity.subject_revocation import NotInstalledSubjectAuthorityHandler
from tuntun_core.services.identity.subject_revocation_handlers import (
    LeaseHeartbeatRunner,
    MemoryAuthorityRevocationHandler,
    NotInstalledAuthorityRevocationHandler,
    ProviderRouteRevocationHandler,
    SearchAuthorityRevocationHandler,
    _OnceHandler,
)
from tuntun_core.services.providers.route_authorization import RouteAuthorizationEnvelopeV1
from tuntun_core.services.search.active_tasks import SearchFirstPassTaskCanceller
from tuntun_core.services.search.route_authorization import SqlSearchRouteAuthorizations
from tuntun_core.services.search.status_writes import _SearchStatusBridge
from tuntun_core.services.storage_time import utc_storage
from tuntun_core.services.transactions.identity_uow import (
    IdentityUnitOfWork,
    IdentityUnitOfWorkFactory,
)
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol

from tests import owner_lockout_support as lockout_support
from tests.fixtures.owner_lockout_custody import owner_original, require_owner_observation
from tests.identity_support import (
    FacadeFactory,
    FakeClock,
    build_test_budget_guard,
    build_test_task1_accounting_factory,
)
from tests.integration.actions.test_external_execution import (
    head_sqlcipher_engine as head_sqlcipher_engine,
)

pytest_plugins = ("tests.owner_lockout_support",)

EXPECTED_HANDLER_TYPES = {
    "provider_routes": ProviderRouteRevocationHandler,
    "search_capabilities": SearchAuthorityRevocationHandler,
    "action_authorities": NotInstalledAuthorityRevocationHandler,
    "memory_authorities": MemoryAuthorityRevocationHandler,
}
_DEFAULT_ROUTE_REQUEST_ID = UUID("00000000-0000-4000-8000-000000000211")
_DEFAULT_ROUTE_ATTEMPT_ID = UUID("00000000-0000-4000-8000-000000000212")
_DEFAULT_ROUTE_RESERVATION_ID = UUID("00000000-0000-4000-8000-000000000216")


def _task1_test_root(seed: int) -> bytes:
    return bytes(((seed + index) % 251) + 1 for index in range(32))


def _task1_test_keys():
    from tuntun_core.services.identity.runtime import (
        Task1IdentityKeyBundle,
        Task1IdentityKeyMaterial,
    )

    return Task1IdentityKeyBundle(
        profile=Task1IdentityKeyMaterial(_task1_test_root(1), "task1-profile-test-v1"),
        receipt=Task1IdentityKeyMaterial(_task1_test_root(33), "task1-receipt-test-v1"),
        action_parameters=Task1IdentityKeyMaterial(
            _task1_test_root(65),
            "task1-action-parameters-test-v1",
        ),
        audit_chain=Task1IdentityKeyMaterial(
            _task1_test_root(97),
            "task1-audit-chain-test-v1",
        ),
        audit_payload=Task1IdentityKeyMaterial(
            _task1_test_root(129),
            "task1-audit-payload-test-v1",
        ),
    )


def test_task1_production_sources_do_not_embed_known_roots_or_zero_guest_bindings() -> None:
    repo = Path(__file__).resolve().parents[3]
    checked = (
        repo / "apps/core/src/tuntun_core/bootstrap/container.py",
        repo / "apps/core/src/tuntun_core/services/identity/runtime.py",
        repo / "apps/core/src/tuntun_core/adapters/sqlcipher/identity_repositories.py",
    )
    forbidden = (
        'b"p" * 32',
        "b'p' * 32",
        'b"r" * 32',
        "b'r' * 32",
        'b"a" * 32',
        "b'a' * 32",
        'b"l" * 32',
        "b'l' * 32",
        'b"u" * 32',
        "b'u' * 32",
        'b"i" * 32',
        "b'i' * 32",
        'b"\\0" * 32',
        "b'\\0' * 32",
        "_TASK1_PROFILE_ROOT_KEY",
        "_TASK1_RECEIPT_ROOT_KEY",
        "_TASK1_ACTION_PARAMETER_ROOT_KEY",
        "_TASK1_AUDIT_ROOT_KEY",
        "_AUDIT_PAYLOAD_ROOT",
        "_AUDIT_ROOT",
    )
    hits = [
        f"{path.relative_to(repo)}:{needle}"
        for path in checked
        for needle in forbidden
        if needle in path.read_text(encoding="utf-8")
    ]

    assert hits == []


@pytest.mark.asyncio
async def test_task1_identity_audit_rows_do_not_persist_raw_subject_identifiers(
    migrated_sqlcipher_engine,
    clock,
) -> None:
    keys = _task1_test_keys()
    uow_factory = build_task1_sqlcipher_uow_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    audit = IdentityAuditLedger(
        AsyncAuditLedger(AuditLedger(keys.audit_chain.key_id, keys.audit_chain.root_key, clock))
    )
    subject_id = UUID("00000000-0000-4000-8000-00000000a111")
    household_id = UUID("00000000-0000-4000-8000-00000000a112")
    binding = ActionBinding(
        household_id=household_id,
        proposal_id=uuid4(),
        turn_id=uuid4(),
        idempotency_key=uuid4(),
        action_name="profile.revoke",
        resource_type="profile",
        resource_id=subject_id,
        parameter_commitment=Commitment(
            algorithm="HMAC-SHA-256",
            key_id=keys.action_parameters.key_id,
            value_b64="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
        ),
        policy_version="phase1-v1",
        session_id=uuid4(),
        subject_id=subject_id,
    )
    auth = AuthContext(
        grant_id=uuid4(),
        subject_id=subject_id,
        binding=binding,
        assurance=AssuranceLevel.PASSKEY_VERIFIED,
        assurance_source="passkey",
        consumed_at=clock.now(),
    )
    profile = Profile(
        id=subject_id,
        household_id=household_id,
        guardian_id=None,
        guardian_generation=0,
        profile_class=ProfileClass.ADULT,
        encrypted_display_label=b"x" * 28,
        encrypted_persona_traits=None,
        current_consent_receipt_ids=(),
        active=False,
        authority_generation=2,
        version=2,
        next_reenrollment_reminder_at=None,
        created_at=clock.now(),
        updated_at=clock.now(),
        revoked_at=clock.now(),
    )
    receipt = ConsentReceipt(
        id=UUID("00000000-0000-4000-8000-00000000a113"),
        household_id=household_id,
        subject_id=subject_id,
        actor_id=subject_id,
        guardian_id=None,
        guardian_generation=None,
        purpose=ConsentPurpose.CLOUD_STT,
        granted=False,
        policy_version="phase1-v1",
        disclosure_version="phase1-disclosure-v1",
        commitment_key_id=keys.receipt.key_id,
        receipt_hmac=b"h" * 32,
        created_at=clock.now(),
        expires_at=clock.now(),
    )

    async with uow_factory() as uow:
        await audit.append(uow, uow.profiles.created_audit(profile, auth))
        await audit.append(
            uow,
            uow.profiles.persona_changed_audit(profile, auth, operation="clear"),
        )
        await audit.append(uow, uow.profiles.revoked_audit(profile, auth))
        await audit.append(uow, uow.consent_receipts.audit_draft(receipt, auth))
        await audit.append(
            uow,
            Task1ConsentRevocationAuditMapper(PrivateCommitmentService(keys.audit_payload)).revoked(
                {"receipt_id": receipt.id}, auth
            ),
        )
        await uow.commit()

    with migrated_sqlcipher_engine.engine.connect() as connection:
        rows = connection.exec_driver_sql(
            "SELECT canonical_body_json FROM audit_receipts ORDER BY ordinal"
        ).all()
    persisted = "\n".join(str(row[0]) for row in rows)
    assert str(subject_id) not in persisted
    for body in (json.loads(str(row[0])) for row in rows):
        assert body["event_id"] != str(subject_id)
        assert body["correlation_id"] != str(subject_id)
        assert body["actor_pseudonym"].startswith("actor:pseudonym:v1:")


def test_task1_identity_uow_scope_does_not_export_later_action_or_memory_facades() -> None:
    repo = Path(__file__).resolve().parents[3]
    base_uow = repo / "apps/core/src/tuntun_core/services/transactions/identity_uow.py"
    base_source = base_uow.read_text(encoding="utf-8")

    for facade_name in (
        "experimental_search_attempts:",
        "action_proposals:",
        "action_execution_claims:",
        "action_receipts:",
        "memory_proposals:",
    ):
        assert facade_name not in base_source


def test_task1_identity_keys_resolve_from_secret_provider_and_reject_known_roots() -> None:
    from tuntun_core.services.identity.runtime import SecretProviderTask1IdentityKeyProvider

    provider = InMemorySecretProvider()
    for service, seed, key_id in (
        ("tuntun.identity.profile", 1, "task1-profile-secret-v1"),
        ("tuntun.identity.receipts", 33, "task1-receipts-secret-v1"),
        ("tuntun.identity.action-parameters", 65, "task1-action-params-secret-v1"),
        ("tuntun.identity.audit-chain", 97, "task1-audit-chain-secret-v1"),
        ("tuntun.identity.audit-payload", 129, "task1-audit-payload-secret-v1"),
    ):
        provider.set(service, "root-v1", _task1_test_root(seed))
        provider.set(service, "key-id-v1", key_id.encode("ascii"))

    keys = SecretProviderTask1IdentityKeyProvider(provider).current_keys()

    assert keys.profile.key_id == "task1-profile-secret-v1"
    assert keys.receipt.root_key == _task1_test_root(33)

    provider.set("tuntun.identity.profile", "root-v1", b"p" * 32)
    with pytest.raises(RuntimeError, match="task1_identity_key_material_invalid"):
        SecretProviderTask1IdentityKeyProvider(provider).current_keys()


class _LeakTrackingUow:
    def __init__(self) -> None:
        self.closed = False


class _LeakTrackingUowContext:
    def __init__(self, uow: _LeakTrackingUow) -> None:
        self.uow = uow
        self.exits: list[tuple[type[BaseException] | None, str | None]] = []

    async def __aenter__(self) -> _LeakTrackingUow:
        return self.uow

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: object,
    ) -> bool:
        del traceback
        self.uow.closed = True
        self.exits.append((exc_type, None if exc is None else str(exc)))
        return False


class _LeakTrackingFactory:
    def __init__(self) -> None:
        self.contexts: list[_LeakTrackingUowContext] = []

    def __call__(self) -> _LeakTrackingUowContext:
        context = _LeakTrackingUowContext(_LeakTrackingUow())
        self.contexts.append(context)
        return context


class _PostOpenRejectingMutationScope:
    def __init__(self, delegate) -> None:
        self._delegate = delegate

    def open(self):
        return self._delegate.open()

    def require_active_uow(self):
        return self._delegate.require_active_uow()

    def _reject_nested_active(self) -> None:
        return None

    def _set_active(self, uow):
        return self._delegate._set_active(uow)

    def _clear_active(self, token) -> None:
        self._delegate._clear_active(token)

    def _open_uow(self):
        return self._delegate._open_uow()


@pytest.mark.asyncio
async def test_identity_mutation_scope_unwinds_uow_if_activation_rejects_nested_scope() -> None:
    from tuntun_core.services.identity.runtime import (
        SqlIdentityMutationScope,
        _SqlIdentityMutationContext,
    )

    factory = _LeakTrackingFactory()
    delegate = SqlIdentityMutationScope(cast(AsyncUnitOfWorkFactory, factory))
    scope = _PostOpenRejectingMutationScope(delegate)

    async with _SqlIdentityMutationContext(cast(SqlIdentityMutationScope, scope)) as outer_uow:
        assert scope.require_active_uow() is outer_uow
        with pytest.raises(RuntimeError, match="nested identity mutation scope"):
            async with _SqlIdentityMutationContext(cast(SqlIdentityMutationScope, scope)):
                pass

        assert len(factory.contexts) == 2
        assert factory.contexts[1].uow.closed is True
        assert factory.contexts[1].exits[0][0] is RuntimeError
        assert scope.require_active_uow() is outer_uow

    assert factory.contexts[0].uow.closed is True


def test_task1_sqlcipher_uow_factory_requires_application_clock(
    migrated_sqlcipher_engine,
) -> None:
    with pytest.raises(TypeError):
        build_task1_sqlcipher_uow_factory(migrated_sqlcipher_engine.engine)  # type: ignore[call-arg]


@pytest.mark.asyncio
@pytest.mark.parametrize("cleanup_type", [RuntimeError, asyncio.CancelledError])
async def test_identity_activation_cleanup_failure_preserves_primary(cleanup_type) -> None:
    from tuntun_core.services.identity.runtime import (
        SqlIdentityMutationScope,
        _SqlIdentityMutationContext,
    )

    class FailingExitContext(_LeakTrackingUowContext):
        async def __aexit__(self, exc_type, exc, traceback):
            await super().__aexit__(exc_type, exc, traceback)
            raise cleanup_type("exit fault")

    class Factory(_LeakTrackingFactory):
        def __call__(self):
            if len(self.contexts) == 1:
                context = FailingExitContext(_LeakTrackingUow())
                self.contexts.append(context)
                return context
            return super().__call__()

    factory = Factory()
    delegate = SqlIdentityMutationScope(cast(AsyncUnitOfWorkFactory, factory))
    scope = _PostOpenRejectingMutationScope(delegate)
    async with _SqlIdentityMutationContext(cast(SqlIdentityMutationScope, scope)) as outer_uow:
        with pytest.raises(RuntimeError, match="nested identity mutation scope") as raised:
            async with _SqlIdentityMutationContext(cast(SqlIdentityMutationScope, scope)):
                pytest.fail("activation must reject")
        assert len(factory.contexts) == 2
        assert factory.contexts[1].uow.closed is True
        assert factory.contexts[1].exits == [(RuntimeError, "nested identity mutation scope")]
        assert "cleanup failure after rejected activation" in raised.value.__notes__[0]
        assert f"{cleanup_type.__name__}: exit fault" in raised.value.__notes__[0]
        assert scope.require_active_uow() is outer_uow
    assert factory.contexts[0].uow.closed is True
    with pytest.raises(RuntimeError, match="no active atomic mutation scope"):
        scope.require_active_uow()


@pytest.mark.asyncio
async def test_identity_mutation_scope_is_task_local(
    migrated_sqlcipher_engine,
    clock,
) -> None:
    from tuntun_core.services.identity.runtime import SqlIdentityMutationScope
    from tuntun_core.services.transactions.mutation_scope import AtomicMutationScope

    uow_factory = build_task1_sqlcipher_uow_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        _task1_test_keys(),
    )
    scopes = (SqlIdentityMutationScope(uow_factory), AtomicMutationScope(uow_factory))
    wrong_calls = 0

    def wrong_factory():
        nonlocal wrong_calls
        wrong_calls += 1
        return uow_factory()

    wrong = (SqlIdentityMutationScope(wrong_factory), AtomicMutationScope(wrong_factory))
    try:
        for outer in scopes:
            async with outer.open() as parent_uow:
                for scope in scopes:
                    assert scope.require_active_uow() is parent_uow
                for scope in wrong:
                    with pytest.raises(RuntimeError, match="mutation scope factory mismatch"):
                        scope.require_active_uow()

                async def inherited_context_probe():
                    for scope in (*scopes, *wrong):
                        with pytest.raises(RuntimeError, match="no active atomic mutation scope"):
                            scope.require_active_uow()
                        with pytest.raises(
                            RuntimeError, match="copied .* mutation scope authority"
                        ):
                            async with scope.open():
                                pytest.fail("copied context opened a transaction")

                task = None
                try:
                    task = asyncio.create_task(inherited_context_probe())
                    await task
                finally:
                    if task is not None:
                        if not task.done():
                            task.cancel()
                        await asyncio.gather(task, return_exceptions=True)
                for scope in scopes:
                    with pytest.raises(RuntimeError, match="nested .* mutation scope"):
                        async with scope.open():
                            pytest.fail("nested transaction opened")
                    assert scope.require_active_uow() is parent_uow
            for scope in scopes:
                with pytest.raises(RuntimeError, match="no active atomic mutation scope"):
                    scope.require_active_uow()
        assert wrong_calls == 0
    finally:
        await uow_factory.aclose()


def _test_commitment() -> Commitment:
    return Commitment(
        algorithm="HMAC-SHA-256",
        key_id="route-test-key",
        value_b64="A" * 43 + "=",
    )


def _route_envelope(
    *,
    authorization_id: UUID,
    household_id: UUID,
    subject_id: UUID,
    consent_id: UUID,
    expires_at: datetime,
    request_id: UUID = _DEFAULT_ROUTE_REQUEST_ID,
    attempt_id: UUID = _DEFAULT_ROUTE_ATTEMPT_ID,
    reservation_id: UUID = _DEFAULT_ROUTE_RESERVATION_ID,
) -> RouteAuthorizationEnvelopeV1:
    route = RouteAuthorization(
        authorization_id=authorization_id,
        request_id=request_id,
        attempt_id=attempt_id,
        purpose="cloud_reasoning",
        household_id=household_id,
        subject_id=subject_id,
        session_id=UUID("00000000-0000-4000-8000-000000000213"),
        turn_id=UUID("00000000-0000-4000-8000-000000000214"),
        provider="openai",
        model="gpt-5.6-sol",
        request_commitment=_test_commitment(),
        max_input_bytes=8192,
        max_input_units=2048,
        privacy_receipt_id=UUID("00000000-0000-4000-8000-000000000215"),
        consent_receipt_ids=(consent_id,),
        budget_reservation_id=reservation_id,
        maximum_sensitivity=Sensitivity.HOUSEHOLD,
        expires_at=expires_at.astimezone(UTC),
    )
    return RouteAuthorizationEnvelopeV1(route=route, subject_authority_generation=1)


def _insert_started_provider_call(
    tx: UnitOfWorkProtocol,
    *,
    call_id: UUID,
    reservation_id: UUID,
    request_id: UUID,
    attempt_id: UUID,
    authorization_id: UUID,
    transport_phase: str,
    now: datetime,
) -> None:
    tx.exec_driver_sql(
        "INSERT INTO budget_reservations "
        "(id,request_id,attempt_id,month_key,category,provider,model,outcome,"
        "reserved_micros_sgd,charged_micros_sgd,usage_ceiling_json,price_snapshot_json,"
        "primary_accounting_basis,missing_evidence_policy,pricing_version,price_source_sha256,"
        "fx_version,fx_source_sha256,pricing_commitment_key_id,pricing_commitment_hmac_b64,"
        "estimate_overrun,state,gateway_ordering_version,transport_phase,created_at,expires_at,"
        "settled_at,reconciled_at) VALUES "
        "(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,NULL,NULL)",
        (
            str(reservation_id),
            str(request_id),
            str(attempt_id),
            "2026-09",
            "llm",
            "openai",
            "gpt-5.6-sol",
            "allow",
            100,
            None,
            "{}",
            "{}",
            "provider_reported_exact",
            "freeze_unknown_overage",
            "test-price-v1",
            "a" * 64,
            "test-fx-v1",
            "b" * 64,
            "pricing-test-key",
            "A" * 43 + "=",
            0,
            "sent" if transport_phase not in {"not_claimed", "claim_begun"} else "reserved",
            1,
            transport_phase,
            utc_storage(now),
            utc_storage(now + timedelta(minutes=5)),
        ),
    )
    tx.exec_driver_sql(
        "INSERT INTO provider_calls "
        "(id,request_id,attempt_id,authorization_id,budget_reservation_id,purpose,"
        "provider,model,request_hmac_key_id,request_hmac_b64,category,outcome,"
        "gateway_ordering_version,transport_phase,started_at) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            str(call_id),
            str(request_id),
            str(attempt_id),
            str(authorization_id),
            str(reservation_id),
            "cloud_reasoning",
            "openai",
            "gpt-5.6-sol",
            "provider-request-v1",
            "A" * 43 + "=",
            "llm",
            "started",
            1,
            transport_phase,
            utc_storage(now),
        ),
    )


def _search_route_authorization(
    *,
    route_authorization_id: UUID,
    household_id: UUID,
    subject_id: UUID,
    session_id: UUID,
    turn_id: UUID,
    consent_id: UUID,
    request_id: UUID,
    attempt_id: UUID,
    reservation_id: UUID,
    now: datetime,
    pricing_version: str = "openai-web-search-2026-08-27",
) -> SearchRouteAuthorization:
    return SearchRouteAuthorization(
        schema_version="1.0",
        route_authorization_id=route_authorization_id,
        request_id=request_id,
        attempt_id=attempt_id,
        household_id=household_id,
        subject_id=subject_id,
        subject_authority_generation=1,
        session_id=session_id,
        turn_id=turn_id,
        experimental_parent_capability_id=None,
        pass_number=1,
        consent_receipt_id=consent_id,
        consent_generation=1,
        privacy_generation=1,
        purpose="web_search",
        provider="openai",
        model="gpt-5.6-sol",
        provider_review_version="provider-review-v1",
        policy_version="policy-v1",
        pricing_version=pricing_version,
        citation_review_version="citation-review-v1",
        source_cap=8,
        pass_cap=1,
        budget_reservation_id=reservation_id,
        idempotency_key=UUID("00000000-0000-4000-8000-0000000005ff"),
        request_commitment=_test_commitment(),
        issued_at=now,
        expires_at=now + timedelta(seconds=30),
    )


def _insert_search_budget_reservation(
    tx: UnitOfWorkProtocol,
    *,
    reservation_id: UUID,
    request_id: UUID,
    attempt_id: UUID,
    transport_phase: str,
    now: datetime,
) -> None:
    tx.exec_driver_sql(
        "INSERT INTO budget_reservations "
        "(id,request_id,attempt_id,month_key,category,provider,model,outcome,"
        "reserved_micros_sgd,charged_micros_sgd,usage_ceiling_json,price_snapshot_json,"
        "primary_accounting_basis,missing_evidence_policy,pricing_version,price_source_sha256,"
        "fx_version,fx_source_sha256,pricing_commitment_key_id,pricing_commitment_hmac_b64,"
        "estimate_overrun,state,gateway_ordering_version,transport_phase,created_at,expires_at,"
        "settled_at,reconciled_at) VALUES "
        "(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,NULL,NULL)",
        (
            str(reservation_id),
            str(request_id),
            str(attempt_id),
            "2026-09",
            "web_search",
            "openai",
            "gpt-5.6-sol",
            "allow",
            100,
            None,
            '{"category":"web_search","input_tokens":1,"output_tokens":1,"web_search_calls":1}',
            "{}",
            "provider_reported_exact",
            "conservative_full_reservation",
            "openai-web-search-2026-08-27",
            "a" * 64,
            "test-fx-v1",
            "b" * 64,
            "pricing-test-key",
            "A" * 43 + "=",
            0,
            "reserved" if transport_phase in {"not_claimed", "claim_begun"} else "sent",
            1,
            transport_phase,
            utc_storage(now),
            utc_storage(now + timedelta(minutes=5)),
        ),
    )


def _insert_started_search_provider_call(
    tx: UnitOfWorkProtocol,
    *,
    call_id: UUID,
    reservation_id: UUID,
    request_id: UUID,
    attempt_id: UUID,
    authorization_id: UUID,
    transport_phase: str,
    now: datetime,
    insert_budget: bool = True,
) -> None:
    if insert_budget:
        _insert_search_budget_reservation(
            tx,
            reservation_id=reservation_id,
            request_id=request_id,
            attempt_id=attempt_id,
            transport_phase=transport_phase,
            now=now,
        )
    tx.exec_driver_sql(
        "INSERT INTO provider_calls "
        "(id,request_id,attempt_id,authorization_id,budget_reservation_id,purpose,"
        "provider,model,request_hmac_key_id,request_hmac_b64,category,outcome,"
        "gateway_ordering_version,transport_phase,started_at) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            str(call_id),
            str(request_id),
            str(attempt_id),
            str(authorization_id),
            str(reservation_id),
            "web_search",
            "openai",
            "gpt-5.6-sol",
            "provider-request-v1",
            "A" * 43 + "=",
            "web_search",
            "started",
            1,
            transport_phase,
            utc_storage(now),
        ),
    )


def _insert_route_authorization_setting(
    tx: UnitOfWorkProtocol,
    *,
    authorization_id: UUID,
    household_id: UUID,
    subject_id: UUID,
    consent_id: UUID,
    now: datetime,
    value_json: str | None = None,
    request_id: UUID = _DEFAULT_ROUTE_REQUEST_ID,
    attempt_id: UUID = _DEFAULT_ROUTE_ATTEMPT_ID,
    reservation_id: UUID = _DEFAULT_ROUTE_RESERVATION_ID,
) -> str:
    route_json = (
        canonical_bytes(
            _route_envelope(
                authorization_id=authorization_id,
                household_id=household_id,
                subject_id=subject_id,
                consent_id=consent_id,
                expires_at=now + timedelta(seconds=30),
                request_id=request_id,
                attempt_id=attempt_id,
                reservation_id=reservation_id,
            )
        ).decode("utf-8")
        if value_json is None
        else value_json
    )
    tx.exec_driver_sql(
        "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
        (
            f"route.authorization.{authorization_id}",
            route_json,
            utc_storage(now),
        ),
    )
    return route_json


def _provider_revocation_rows(engine, call_id: UUID, reservation_id: UUID):
    with engine.connect() as connection:
        call = connection.exec_driver_sql(
            "SELECT outcome,transport_phase,finished_at FROM provider_calls WHERE id=?",
            (str(call_id),),
        ).one()
        reservation = connection.exec_driver_sql(
            "SELECT state,transport_phase,charged_micros_sgd,settled_at "
            "FROM budget_reservations WHERE id=?",
            (str(reservation_id),),
        ).one()
    return tuple(call), tuple(reservation)


async def _authentic_started_search_call(
    uow_factory,
    budget_guard,
    clock,
    *,
    subject_id: UUID,
    household_id: UUID,
    session_id: UUID,
    turn_id: UUID,
    consent_id: UUID,
    request_id: UUID,
    attempt_id: UUID,
    authorization_id: UUID,
    mark_sent: bool = True,
):
    now = clock.now()
    reservation = await budget_guard.reserve(
        BudgetReservationRequest(
            household_id=household_id,
            turn_id=turn_id,
            request_id=request_id,
            attempt_id=attempt_id,
            provider="openai",
            model="gpt-5.6-sol",
            category="web_search",
            usage_ceiling=WebSearchUsageUnits(
                category="web_search",
                input_tokens=2_000,
                output_tokens=1_000,
                web_search_calls=1,
            ),
            month_key=singapore_month_key(now),
        )
    )
    route = _search_route_authorization(
        route_authorization_id=authorization_id,
        household_id=household_id,
        subject_id=subject_id,
        session_id=session_id,
        turn_id=turn_id,
        consent_id=consent_id,
        request_id=request_id,
        attempt_id=attempt_id,
        reservation_id=reservation.reservation_id,
        now=now,
        pricing_version=reservation.pricing_version,
    )
    routes = SqlSearchRouteAuthorizations()
    async with uow_factory() as uow:
        await routes.persist_issued_in_uow(uow, route)
        consumed_route, claim = await routes.consume_for_adapter_in_uow(
            uow,
            route.route_authorization_id,
            now,
        )
        assert consumed_route == route
        await uow.commit()
    if mark_sent:
        await budget_guard.mark_sent(route.budget_reservation_id, route.attempt_id)
    return route, claim, reservation


def _subject_revocation_profile(
    *,
    subject_id: UUID,
    household_id: UUID,
    authority_generation: int,
    now: datetime,
    active: bool = True,
    revoked_at: datetime | None = None,
) -> Profile:
    return Profile(
        id=subject_id,
        household_id=household_id,
        guardian_id=None,
        guardian_generation=0,
        profile_class=ProfileClass.ADULT,
        encrypted_display_label=b"subject-revocation-test-label",
        encrypted_persona_traits=None,
        current_consent_receipt_ids=(),
        active=active,
        authority_generation=authority_generation,
        version=authority_generation,
        next_reenrollment_reminder_at=None,
        created_at=now,
        updated_at=now,
        revoked_at=revoked_at,
    )


async def _tracked_controlled_first_pass(
    active_tasks: SearchFirstPassTaskCanceller,
    subject_id: UUID,
    started: asyncio.Event,
) -> None:
    task = asyncio.current_task()
    assert task is not None
    tracked = active_tasks.track(subject_id=subject_id, purpose="web_search", task=task)
    try:
        started.set()
        await asyncio.Future()
    finally:
        tracked.close()


def test_task1_container_composes_exact_schema_stage_handlers(task1_identity_container) -> None:
    handlers = task1_identity_container.post_commit_revocation_handlers

    assert set(handlers) == set(EXPECTED_HANDLER_TYPES)
    assert all(type(handlers[name]) is kind for name, kind in EXPECTED_HANDLER_TYPES.items())
    assert handlers["action_authorities"].owning_revision == "0004_authentication"
    assert task1_identity_container.revocation_processor.handlers is handlers


def test_action_authority_placeholder_waits_for_task8_facades() -> None:
    schema_names = frozenset(
        {
            "action_proposals",
            "action_execution_claims",
            "action_receipts",
        }
    )
    stage = Task1CapabilityStage(
        frozenset({"0004_authentication"}),
        installed_schema_names=schema_names,
    )
    handler = NotInstalledAuthorityRevocationHandler(
        object(),  # type: ignore[arg-type]
        LeaseHeartbeatRunner(FakeClock()),
        stage,
        family="action_authorities",
        owning_revision="0004_authentication",
    )

    handler.require_stage_match()

    stale_stage = Task1CapabilityStage(
        frozenset({"0004_authentication"}),
        installed_facades=frozenset({"action_proposals"}),
        installed_schema_names=schema_names,
    )
    stale_handler = NotInstalledAuthorityRevocationHandler(
        object(),  # type: ignore[arg-type]
        LeaseHeartbeatRunner(FakeClock()),
        stale_stage,
        family="action_authorities",
        owning_revision="0004_authentication",
    )
    with pytest.raises(RuntimeError, match="not_installed_authority_handler_stale"):
        stale_handler.require_stage_match()


@pytest.mark.asyncio
async def test_subject_revocation_cancels_matching_live_controlled_search_after_commit(
    head_sqlcipher_engine,
    clock,
) -> None:
    engine = head_sqlcipher_engine
    keys = _task1_test_keys()
    uow_factory, budget_guard = build_test_task1_accounting_factory(engine, clock, keys)
    container = build_task1_identity_container(
        uow_factory,
        clock,
        keys,
        budget_guard=budget_guard,
    )
    target_subject_id = UUID("00000000-0000-4000-8000-000000000761")
    other_subject_id = UUID("00000000-0000-4000-8000-000000000762")
    household_id = UUID("00000000-0000-4000-8000-000000000763")
    session_id = UUID("00000000-0000-4000-8000-000000000764")
    turn_id = UUID("00000000-0000-4000-8000-000000000765")
    consent_id = UUID("00000000-0000-4000-8000-000000000766")
    request_id = UUID("00000000-0000-4000-8000-000000000768")
    attempt_id = UUID("00000000-0000-4000-8000-000000000769")
    route_authorization_id = UUID("00000000-0000-4000-8000-00000000076a")
    now = clock.now()
    with engine.begin() as connection:
        assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1
        connection.exec_driver_sql(
            "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
            "VALUES (?,?,?,?)",
            (
                str(household_id),
                b"controlled-search-revocation-household",
                "Asia/Singapore",
                utc_storage(now),
            ),
        )
    reservation = await budget_guard.reserve(
        BudgetReservationRequest(
            household_id=household_id,
            turn_id=turn_id,
            request_id=request_id,
            attempt_id=attempt_id,
            provider="openai",
            model="gpt-5.6-sol",
            category="web_search",
            usage_ceiling=WebSearchUsageUnits(
                category="web_search",
                input_tokens=2_000,
                output_tokens=1_000,
                web_search_calls=1,
            ),
            month_key=singapore_month_key(now),
        )
    )
    reservation_id = reservation.reservation_id
    route = _search_route_authorization(
        route_authorization_id=route_authorization_id,
        household_id=household_id,
        subject_id=target_subject_id,
        session_id=session_id,
        turn_id=turn_id,
        consent_id=consent_id,
        request_id=request_id,
        attempt_id=attempt_id,
        reservation_id=reservation_id,
        now=now,
        pricing_version=reservation.pricing_version,
    )
    routes = SqlSearchRouteAuthorizations()
    async with uow_factory() as uow:
        await routes.persist_issued_in_uow(uow, route)
        await uow.commit()
    async with uow_factory() as uow:
        consumed_route, consumption = await routes.consume_for_adapter_in_uow(
            uow,
            route_authorization_id,
            clock.now(),
        )
        assert consumed_route == route
        await uow.commit()
    await budget_guard.mark_sent(reservation_id, attempt_id)

    active_tasks = SearchFirstPassTaskCanceller()
    container.search_active_tasks.register("controlled-openai-search", active_tasks)
    target_started = asyncio.Event()
    other_started = asyncio.Event()
    target_task = asyncio.create_task(
        _tracked_controlled_first_pass(active_tasks, target_subject_id, target_started)
    )
    other_task = asyncio.create_task(
        _tracked_controlled_first_pass(active_tasks, other_subject_id, other_started)
    )
    await asyncio.wait_for(target_started.wait(), timeout=1)
    await asyncio.wait_for(other_started.wait(), timeout=1)

    current = _subject_revocation_profile(
        subject_id=target_subject_id,
        household_id=household_id,
        authority_generation=1,
        now=now,
    )
    revoked = _subject_revocation_profile(
        subject_id=target_subject_id,
        household_id=household_id,
        authority_generation=2,
        now=now,
        active=False,
        revoked_at=now,
    )
    try:
        async with uow_factory() as uow:
            await uow.profiles.insert(revoked)
            await container.subject_revocation_cascade.apply_in_uow(
                uow,
                current,
                revoked,
                cast(AuthContext, object()),
                now,
            )
            assert not target_task.done()
            assert not other_task.done()
            await uow.commit()
        assert not target_task.done()
        assert not other_task.done()

        assert await container.revocation_worker.run_one_periodic_drain() == 1
        with pytest.raises(asyncio.CancelledError):
            await asyncio.wait_for(target_task, timeout=1)
        assert not other_task.done()
        assert active_tasks.cancel_subject(target_subject_id, "web_search") == 0
        assert active_tasks.cancel_subject(other_subject_id, "web_search") == 1
        assert _provider_revocation_rows(engine, consumption.provider_call_id, reservation_id) == (
            ("ambiguous", "finished", utc_storage(clock.now())),
            (
                "settled",
                "finished",
                reservation.amount_micros_sgd,
                utc_storage(clock.now()),
            ),
        )
        with engine.connect() as connection:
            assert (
                connection.exec_driver_sql(
                    "SELECT COUNT(*) FROM cost_ledger WHERE reservation_id=?",
                    (str(reservation_id),),
                ).scalar_one()
                == 1
            )
        assert await container.revocation_worker.run_one_periodic_drain() == 0
        assert active_tasks.cancel_subject(target_subject_id, "web_search") == 0
    finally:
        for task in (target_task, other_task):
            if not task.done():
                task.cancel()
        await asyncio.gather(target_task, other_task, return_exceptions=True)
        await uow_factory.aclose()


@pytest.mark.asyncio
async def test_live_worker_runs_task1_handlers_once_without_later_schema_access(
    task1_identity_runtime,
    subject_with_task1_started_authorities,
    revoke_profile_grant,
) -> None:
    runtime = await task1_identity_runtime.start()
    event = await runtime.revoke_profile(
        subject_with_task1_started_authorities, revoke_profile_grant
    )
    await runtime.revocation_worker.wait_until_idle()

    assert await runtime.revocation_outbox.state(event.id) == "completed"
    assert runtime.process_restart_count == 0
    assert runtime.revocation_effects.counts(event.id) == {
        "provider_routes": 1,
        "search_capabilities": 1,
        "action_authorities": 1,
        "memory_authorities": 1,
    }
    assert runtime.revocation_effects.dispositions(event.id) == {
        "provider_routes": "conservatively_settled",
        "search_capabilities": "cancelled",
        "action_authorities": "not_installed_no_authority",
        "memory_authorities": "none_open",
    }
    await runtime.revocation_worker.recover_and_drain_before_ready()
    assert all(value == 1 for value in runtime.revocation_effects.counts(event.id).values())


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "crash_after",
    ("effect_claim_commit", "downstream_effect_commit", "effect_complete_commit"),
)
async def test_effect_crash_boundaries_reuse_one_key_receipt_and_side_effect(
    task1_file_backed_identity_runtime,
    subject_with_task1_started_authorities,
    revoke_profile_grant,
    revocation_effect_faults,
    clock,
    crash_after,
) -> None:
    runtime = await task1_file_backed_identity_runtime.start()
    revocation_effect_faults.crash_after(crash_after, family="provider_routes")
    event = await runtime.revoke_profile(
        subject_with_task1_started_authorities, revoke_profile_grant
    )

    with pytest.raises(BaseException, match="simulated_process_crash"):
        await runtime.revocation_worker.wait_for_crash()

    key = runtime.revocation_effects.fixed_key(event.id, "provider_routes")
    assert key == uuid5(event.id, "provider_routes")
    first_receipt = runtime.downstream_effects.receipt_for_key(key)
    clock.advance(seconds=31)
    restarted = await task1_file_backed_identity_runtime.restart()
    await restarted.revocation_worker.recover_and_drain_before_ready()
    completed = await restarted.revocation_effects.completed(key)

    assert completed is not None
    assert completed.idempotency_key == key
    assert restarted.downstream_effects.effect_count(key) == 1
    if first_receipt is not None:
        assert completed.id == first_receipt.id
        assert restarted.downstream_effects.receipt_for_key(key).id == first_receipt.id


@pytest.mark.asyncio
async def test_periodic_drain_takes_expired_effect_but_not_live_effect(
    task1_identity_runtime,
    stale_and_live_effect_claims,
    clock,
) -> None:
    runtime = await task1_identity_runtime.start_without_initial_drain()
    stale, live = stale_and_live_effect_claims

    await runtime.revocation_worker.run_one_periodic_drain()

    assert await runtime.revocation_effects.state(stale.id) == "completed"
    assert await runtime.revocation_effects.lease_owner(stale.id) != stale.lease_owner
    assert await runtime.revocation_effects.state(live.id) == "applying"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "changed",
    ("idempotency_key", "event_id", "family", "subject_id", "through_generation"),
)
async def test_fenced_effect_completion_rejects_exact_scope_substitution(
    claimed_revocation_effect,
    revocation_effects,
    downstream_receipt_variant,
    changed,
) -> None:
    claim, receipt = claimed_revocation_effect

    with pytest.raises(RuntimeError, match="revocation_downstream_receipt_scope_mismatch"):
        await revocation_effects.complete(
            claim.idempotency_key,
            claim.lease_owner,
            claim.fencing_token,
            downstream_receipt_variant(receipt, changed),
            claim.now,
        )

    assert await revocation_effects.state(claim.id) == "applying"


@pytest.mark.asyncio
@pytest.mark.parametrize("operation", ("renew", "complete", "abandon"))
async def test_stale_effect_lease_cannot_be_renewed_completed_or_abandoned(
    claimed_revocation_effect,
    revocation_effects,
    clock,
    operation,
) -> None:
    claim, receipt = claimed_revocation_effect
    clock.advance(seconds=31)

    if operation == "renew":
        renewed = await revocation_effects.renew(
            claim.idempotency_key,
            claim.lease_owner,
            claim.fencing_token,
            clock.now(),
        )
        assert renewed is False
    elif operation == "complete":
        with pytest.raises(RuntimeError, match="revocation_effect_claim_lost"):
            await revocation_effects.complete(
                claim.idempotency_key,
                claim.lease_owner,
                claim.fencing_token,
                receipt,
                clock.now(),
            )
    else:
        with pytest.raises(RuntimeError, match="revocation_effect_claim_lost"):
            await revocation_effects.abandon(
                claim.idempotency_key,
                claim.lease_owner,
                claim.fencing_token,
                "handler_error:RuntimeError",
                clock.now(),
            )

    assert await revocation_effects.state(claim.id) == "applying"


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
async def test_biometric_consent_revocation_handler_revokes_live_face_authority_rows(
    lockout_case,
) -> None:
    case = lockout_case

    async def exercise():
        container, services = case.identity, case.services
        uow_factory, budget_guard = case.factory, case.budget_guard
        keys, clock = case.keys, case.clock
        assert case.phase == "identity_base"
        assert case.custody["factory"] is uow_factory
        assert container.identity_services is services
        assert container.budget_guard is budget_guard
        household_id = UUID("00000000-0000-4000-8000-00000000b001")
        subject_id = UUID("00000000-0000-4000-8000-00000000b002")
        device_id = UUID("00000000-0000-4000-8000-00000000b003")
        session_id = UUID("00000000-0000-4000-8000-00000000b004")
        face_consent_id = UUID("00000000-0000-4000-8000-00000000b005")
        face_enrollment_id = UUID("00000000-0000-4000-8000-00000000b006")
        face_template_id = UUID("00000000-0000-4000-8000-00000000b007")
        voice_template_id = UUID("00000000-0000-4000-8000-00000000b008")
        now = clock.now()
        later = now + timedelta(days=30)
        receipt_signer = HmacReceiptSigner(keys.receipt.root_key, key_id=keys.receipt.key_id)
        receipt_key_id, receipt_hmac = receipt_signer.sign_fields(
            "subject_consent_receipt",
            _subject_consent_receipt_fields(
                household_id=household_id,
                subject_id=subject_id,
                purpose=ConsentPurpose.FACE,
                actor_id=subject_id,
                guardian_id=None,
                guardian_generation=None,
                granted=True,
                policy_version="phase1-v1",
                disclosure_version="phase1-disclosure-v1",
                created_at=now,
                expires_at=None,
            ),
        )

        def seed(connection):
            connection.exec_driver_sql(
                "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
                "VALUES (?,?,?,?)",
                (str(household_id), b"household-label", "Asia/Singapore", utc_storage(now)),
            )
            connection.exec_driver_sql(
                "INSERT INTO devices "
                "(id,household_id,kind,certificate_fingerprint,signing_public_key,signing_key_id,"
                "last_sequence,paired_at,revoked_at) VALUES (?,?,?,?,?,?,?,?,NULL)",
                (
                    str(device_id),
                    str(household_id),
                    "reachy",
                    "fixture-face-voice-handler",
                    b"public-key",
                    "fixture-signing-key",
                    1,
                    utc_storage(now),
                ),
            )
            connection.exec_driver_sql(
                "INSERT INTO subjects "
                "(id,household_id,guardian_id,guardian_generation,profile_class,"
                "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
                "active,authority_generation,version,next_reenrollment_reminder_at,"
                "created_at,updated_at,revoked_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    str(subject_id),
                    str(household_id),
                    None,
                    0,
                    "adult",
                    b"profile-label-ciphertext-has-enough-bytes",
                    None,
                    _receipt_ids_blob((face_consent_id,)),
                    1,
                    1,
                    1,
                    None,
                    utc_storage(now),
                    utc_storage(now),
                    None,
                ),
            )
            connection.exec_driver_sql(
                "INSERT INTO sessions "
                "(id,household_id,device_id,state,speaker_subject_id,opened_at,last_activity_at,"
                "closed_at) VALUES (?,?,?,?,?,?,?,NULL)",
                (
                    str(session_id),
                    str(household_id),
                    str(device_id),
                    "active",
                    str(subject_id),
                    utc_storage(now),
                    utc_storage(now),
                ),
            )
            connection.exec_driver_sql(
                "INSERT INTO consent_receipts "
                "(id,household_id,subject_id,actor_id,guardian_id,guardian_generation,purpose,"
                "granted,policy_version,disclosure_version,commitment_key_id,receipt_hmac,"
                "created_at,expires_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,NULL)",
                (
                    str(face_consent_id),
                    str(household_id),
                    str(subject_id),
                    str(subject_id),
                    None,
                    None,
                    "face",
                    1,
                    "phase1-v1",
                    "phase1-disclosure-v1",
                    receipt_key_id,
                    receipt_hmac,
                    utc_storage(now),
                ),
            )
            connection.exec_driver_sql(
                "INSERT INTO enrollment_sessions "
                "(id,subject_id,modality,state,auth_receipt_id,consent_receipt_id,"
                "reenrollment_days,created_at,expires_at,closed_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,NULL)",
                (
                    str(face_enrollment_id),
                    str(subject_id),
                    "face",
                    "capturing",
                    str(uuid4()),
                    str(face_consent_id),
                    180,
                    utc_storage(now),
                    utc_storage(later),
                ),
            )
            for template_id, modality in (
                (face_template_id, "face"),
                (voice_template_id, "voice"),
            ):
                connection.exec_driver_sql(
                    "INSERT INTO biometric_templates "
                    "(id,enrollment_session_id,subject_id,modality,model_version,ciphertext,"
                    "nonce,wrapped_dek,root_key_id,consent_receipt_id,created_at,"
                    "expires_at,revoked_at) "
                    "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,NULL)",
                    (
                        str(template_id),
                        str(face_enrollment_id) if modality == "face" else None,
                        str(subject_id),
                        modality,
                        f"{modality}-model-v1",
                        b"template-ciphertext",
                        b"n" * 12,
                        b"wrapped-dek",
                        keys.profile.key_id,
                        str(face_consent_id),
                        utc_storage(now),
                        utc_storage(later),
                    ),
                )

        await lockout_support._canonical_sql(uow_factory, seed, commit=True)
        binding = ActionBinding(
            household_id=household_id,
            proposal_id=uuid4(),
            turn_id=uuid4(),
            idempotency_key=uuid4(),
            action_name="consent.revoke",
            resource_type="consent",
            resource_id=subject_id,
            parameter_commitment=Commitment(
                algorithm="HMAC-SHA-256",
                key_id=keys.action_parameters.key_id,
                value_b64="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
            ),
            policy_version="phase1-v1",
            session_id=session_id,
            subject_id=subject_id,
        )
        command = RevokeConsent(
            subject_id=subject_id,
            actor_id=subject_id,
            purpose=ConsentPurpose.FACE,
            expected_latest_receipt_id=face_consent_id,
            guardian_generation=None,
            policy_version="phase1-v1",
            disclosure_version="phase1-disclosure-v1",
            action_binding=binding,
        )
        bound_command = command.model_copy(
            update={
                "action_binding": binding.model_copy(
                    update={
                        "parameter_commitment": commit_private(
                            keys.action_parameters.root_key,
                            keys.action_parameters.key_id,
                            "action.parameters",
                            rfc8785.dumps(cast(Rfc8785Value, consent_parameters(command))),
                        )
                    }
                )
            }
        )
        # Original nonfamily service input, not an issued grant or family qualification.
        auth = AuthContext(
            grant_id=uuid4(),
            subject_id=subject_id,
            binding=bound_command.action_binding,
            assurance=AssuranceLevel.PASSKEY_VERIFIED,
            assurance_source="passkey",
            consumed_at=now,
        )

        revoked = await services.consents.revoke(bound_command, auth)
        revocation_time = revoked.created_at

        def read_state(connection):
            speaker_subject_id, last_activity_at = connection.exec_driver_sql(
                "SELECT speaker_subject_id,last_activity_at FROM sessions WHERE id=?",
                (str(session_id),),
            ).one()
            face_state, face_closed_at = connection.exec_driver_sql(
                "SELECT state,closed_at FROM enrollment_sessions WHERE id=?",
                (str(face_enrollment_id),),
            ).one()
            face_template = tuple(
                connection.exec_driver_sql(
                    "SELECT revoked_at,expires_at FROM biometric_templates WHERE id=?",
                    (str(face_template_id),),
                ).one()
            )
            voice_template = tuple(
                connection.exec_driver_sql(
                    "SELECT revoked_at,expires_at FROM biometric_templates WHERE id=?",
                    (str(voice_template_id),),
                ).one()
            )
            erasure_audit_count = sum(
                json.loads(str(body))["action_code"]
                == "identity.biometric_template.erasure_requested"
                for (body,) in connection.exec_driver_sql(
                    "SELECT canonical_body_json FROM audit_receipts",
                ).all()
            )
            return (
                speaker_subject_id,
                last_activity_at,
                face_state,
                face_closed_at,
                face_template,
                voice_template,
                erasure_audit_count,
            )

        (
            speaker_subject_id,
            last_activity_at,
            face_state,
            face_closed_at,
            face_template,
            voice_template,
            erasure_audit_count,
        ) = await lockout_support._canonical_sql(uow_factory, read_state)
        assert speaker_subject_id is None
        assert last_activity_at == utc_storage(revocation_time)
        assert (face_state, face_closed_at) == ("cancelled", utc_storage(revocation_time))
        assert face_template == (utc_storage(revocation_time), utc_storage(revocation_time))
        assert voice_template == (None, utc_storage(later))
        assert erasure_audit_count == 1

    await lockout_support._canonical_await(case.factory, exercise())


def test_absent_search_build_uses_closed_concrete_no_authority_handler(
    absent_search_identity_container,
) -> None:
    handler = absent_search_identity_container.post_commit_revocation_handlers[
        "search_capabilities"
    ]

    assert type(handler) is SearchAuthorityRevocationHandler
    assert handler.feature_state == "absent"
    assert type(handler).__name__ != NotInstalledSubjectAuthorityHandler.__name__


@pytest.mark.asyncio
async def test_absent_search_stage_uses_future_feature_revision_and_verifies_schema_and_facade(
    migrated_sqlcipher_engine,
) -> None:
    stage = Task1CapabilityStage()
    uow_factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)

    async with uow_factory() as uow:
        identity_uow = cast(IdentityUnitOfWork, uow)
        await stage.require_schema_and_facade_absent_in_uow(
            identity_uow,
            "search_capabilities",
            SEARCH_FEATURE_HEAD,
        )
        with pytest.raises(RuntimeError, match="capability_owning_revision_mismatch"):
            await stage.require_schema_and_facade_absent_in_uow(
                identity_uow,
                "search_capabilities",
                "0002_profiles_consent_enrollment",
            )
        await uow.rollback()

    with migrated_sqlcipher_engine.engine.begin() as connection:
        connection.exec_driver_sql(
            "CREATE TABLE alembic_version_experimental_search(version_num VARCHAR(64) NOT NULL)"
        )
        connection.exec_driver_sql(
            "INSERT INTO alembic_version_experimental_search(version_num) VALUES (?)",
            (SEARCH_FEATURE_HEAD,),
        )
    async with uow_factory() as uow:
        identity_uow = cast(IdentityUnitOfWork, uow)
        with pytest.raises(RuntimeError, match="not_installed_authority_handler_stale"):
            await stage.require_schema_and_facade_absent_in_uow(
                identity_uow,
                "search_capabilities",
                SEARCH_FEATURE_HEAD,
            )
        await uow.rollback()


@pytest.mark.asyncio
async def test_absent_search_stage_rejects_registered_facade_even_without_feature_table(
    migrated_sqlcipher_engine,
) -> None:
    stage = Task1CapabilityStage()
    uow_factory = AsyncUnitOfWorkFactory(
        migrated_sqlcipher_engine.engine,
        {"search_capabilities": FacadeFactory(object())},
    )

    async with uow_factory() as uow:
        identity_uow = cast(IdentityUnitOfWork, uow)
        with pytest.raises(RuntimeError, match="not_installed_authority_handler_stale"):
            await stage.require_schema_and_facade_absent_in_uow(
                identity_uow,
                "search_capabilities",
                SEARCH_FEATURE_HEAD,
            )
        await uow.rollback()


def test_task1_container_requires_sqlcipher_identity_facades(
    migrated_sqlcipher_engine,
    clock,
) -> None:
    keys = _task1_test_keys()
    uow_factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)
    budget_guard = build_test_budget_guard(uow_factory, clock, keys)
    with pytest.raises(RuntimeError, match="task1_identity_repository_facades_required"):
        build_task1_identity_container(
            uow_factory,
            clock,
            keys,
            budget_guard=budget_guard,
        )


def test_task1_container_rejects_ambiguous_action_authority_install_state(
    migrated_sqlcipher_engine,
    clock,
) -> None:
    keys = _task1_test_keys()
    uow_factory, budget_guard = build_test_task1_accounting_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )

    with pytest.raises(TypeError, match="action authority install state must be boolean"):
        build_task1_identity_container(
            uow_factory,
            clock,
            keys,
            budget_guard=budget_guard,
            action_authorities_installed=1,  # type: ignore[arg-type]
        )


def test_task1_container_fails_stale_action_placeholder_readiness(
    migrated_sqlcipher_engine,
    clock,
) -> None:
    with migrated_sqlcipher_engine.engine.begin() as connection:
        connection.exec_driver_sql(
            "CREATE TABLE IF NOT EXISTS alembic_version(version_num VARCHAR(64) NOT NULL)"
        )
        connection.exec_driver_sql(
            "DELETE FROM alembic_version",
        )
        connection.exec_driver_sql(
            "INSERT INTO alembic_version(version_num) VALUES (?)",
            ("0004_authentication",),
        )
    keys = _task1_test_keys()
    uow_factory, budget_guard = build_test_task1_accounting_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    uow_factory.register_repository_facades({"action_proposals": FacadeFactory(object())})

    with pytest.raises(RuntimeError, match="not_installed_authority_handler_stale"):
        build_task1_identity_container(
            uow_factory,
            clock,
            keys,
            budget_guard=budget_guard,
        )


@pytest.mark.parametrize("lockout_case", ["identity_services_only_inputs"], indirect=True)
def test_task1_identity_services_container_composes_without_provider_workers(
    lockout_case,
) -> None:
    case = lockout_case
    assert case.phase == "identity_services_only_inputs"
    uow_factory = case.factory
    assert case.custody["factory"] is uow_factory
    assert case.custody["originals"] == [] and not uow_factory._registration_closed
    assert "provider_calls" not in uow_factory._repository_facades
    assert "owner_lockout" not in uow_factory._repository_facades
    assert uow_factory._commit_signals == {}
    before_facades = set(uow_factory._repository_facades)
    case.scope_authority.require_uow_factory(uow_factory)
    require_owner_observation(case.custody)

    services = build_task1_identity_services_container(
        uow_factory,
        case.clock,
        case.keys,
        owner_lockout_authority=case.scope_authority,
    )

    assert services.identity_services.authentication is not None
    assert services.identity_services.policy is not None
    assert services.identity_services.consents is not None
    assert services.identity_services.enrollments is not None
    assert services.subject_revocation_cascade is not None
    assert set(services.transactional_subject_revocation_handlers)
    assert "provider_calls" not in uow_factory._repository_facades
    assert not hasattr(services, "revocation_worker")
    assert services.uow_factory is uow_factory
    services.identity_services.authentication.require_uow_factory(uow_factory)
    scope = services.identity_services.enrollment_mutations.mutation_scope
    scope.require_uow_factory(uow_factory)
    assert scope._installation_authority is case.scope_authority
    assert set(uow_factory._repository_facades) - before_facades == {"owner_lockout"}
    assert uow_factory._commit_signals == {}
    assert case.custody["factory"] is uow_factory
    assert case.custody["originals"] == [] and not uow_factory._registration_closed
    require_owner_observation(case.custody)


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
async def test_task1_sqlcipher_factory_exposes_required_identity_facades(lockout_case) -> None:
    case = lockout_case

    async def exercise():
        uow_factory = case.factory
        container = case.identity
        budget_guard = case.budget_guard
        assert case.phase == "identity_base"
        assert case.custody["factory"] is uow_factory
        assert container.identity_services is case.services

        async with owner_original(uow_factory) as uow:
            for name in (
                "profiles",
                "consent_receipts",
                "guest_disclosure_challenges",
                "guest_session_consents",
                "sessions",
                "event_receipts",
                "provider_calls",
            ):
                assert hasattr(uow, name)
            await uow.rollback()

        assert set(container.post_commit_revocation_handlers) == set(EXPECTED_HANDLER_TYPES)
        assert container.identity_services.profiles is not None
        assert container.identity_services.consents is not None
        assert container.identity_services.guest_consents is not None
        assert container.identity_services.mutations is not None
        assert container.budget_guard is budget_guard

    await lockout_support._canonical_await(case.factory, exercise())


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
async def test_task1_production_identity_services_fail_closed_without_auth_grant(
    lockout_case,
) -> None:
    case = lockout_case

    async def exercise():
        keys = case.keys
        uow_factory = case.factory
        container = case.identity
        assert case.phase == "identity_base"
        assert case.custody["factory"] is uow_factory
        assert container.identity_services is case.services
        assert container.budget_guard is case.budget_guard
        subject_id = UUID("00000000-0000-4000-8000-000000000311")
        binding = ActionBinding(
            household_id=UUID("00000000-0000-4000-8000-000000000312"),
            proposal_id=uuid4(),
            turn_id=uuid4(),
            idempotency_key=uuid4(),
            action_name="profile.revoke",
            resource_type="profile",
            resource_id=subject_id,
            parameter_commitment=Commitment(
                algorithm="HMAC-SHA-256",
                key_id=keys.action_parameters.key_id,
                value_b64="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
            ),
            policy_version="phase1-v1",
            session_id=uuid4(),
            subject_id=subject_id,
        )
        async with owner_original(uow_factory) as uow:
            identity_uow = cast(IdentityUnitOfWork, uow)
            with pytest.raises(TypeError, match="action binding required"):
                await container.identity_services.authentication.consume_in_uow(
                    identity_uow,
                    UUID("00000000-0000-4000-8000-000000000310"),
                    object(),
                )
            with pytest.raises(PermissionError, match="auth_grant_required"):
                await container.identity_services.authentication.consume_in_uow(
                    identity_uow,
                    UUID("00000000-0000-4000-8000-000000000310"),
                    binding,
                )
            await uow.rollback()

    await lockout_support._canonical_await(case.factory, exercise())


@pytest.mark.asyncio
async def test_sql_provider_revocation_closes_call_and_settles_budget_atomically(
    migrated_sqlcipher_engine,
    clock,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    keys = _task1_test_keys()
    uow_factory, budget_guard = build_test_task1_accounting_factory(engine, clock, keys)
    subject_id = UUID("00000000-0000-4000-8000-000000000511")
    household_id = UUID("00000000-0000-4000-8000-000000000512")
    consent_id = UUID("00000000-0000-4000-8000-000000000513")
    request_id = UUID("00000000-0000-4000-8000-000000000516")
    attempt_id = UUID("00000000-0000-4000-8000-000000000517")
    authorization_id = UUID("00000000-0000-4000-8000-000000000518")
    now = clock.now()
    route, claim, reservation = await _authentic_started_search_call(
        uow_factory,
        budget_guard,
        clock,
        subject_id=subject_id,
        household_id=household_id,
        session_id=uuid4(),
        turn_id=uuid4(),
        consent_id=consent_id,
        request_id=request_id,
        attempt_id=attempt_id,
        authorization_id=authorization_id,
    )
    call_id = claim.provider_call_id
    reservation_id = route.budget_reservation_id
    trigger = f"test_identity_ledger_ignore_{attempt_id.hex}"
    with engine.begin() as connection:
        connection.exec_driver_sql(
            f"CREATE TRIGGER {trigger} BEFORE INSERT ON cost_ledger BEGIN SELECT RAISE(IGNORE); END"
        )
    port = SqlProviderCallsRevocationPort(
        cast(IdentityUnitOfWorkFactory, uow_factory),
        clock.now,
        budget_guard,
    )
    try:
        with pytest.raises(PermissionError, match="budget_ledger_insert_failed"):
            await port.reconcile_revoked_subject_once(
                event_id=UUID("00000000-0000-4000-8000-000000000519"),
                family="provider_routes",
                subject_id=subject_id,
                through_generation=2,
                idempotency_key=UUID("00000000-0000-4000-8000-00000000051a"),
            )
    finally:
        with engine.begin() as connection:
            connection.exec_driver_sql(f"DROP TRIGGER {trigger}")

    assert _provider_revocation_rows(engine, call_id, reservation_id) == (
        ("started", "marked_sent", None),
        ("sent", "marked_sent", None, None),
    )

    summary = await port.reconcile_revoked_subject_once(
        event_id=UUID("00000000-0000-4000-8000-000000000519"),
        family="provider_routes",
        subject_id=subject_id,
        through_generation=2,
        idempotency_key=UUID("00000000-0000-4000-8000-00000000051a"),
    )

    assert summary.network_started_reservation_ids == (reservation_id,)
    assert _provider_revocation_rows(engine, call_id, reservation_id) == (
        ("ambiguous", "finished", utc_storage(now)),
        ("settled", "finished", reservation.amount_micros_sgd, utc_storage(now)),
    )
    with engine.connect() as connection:
        assert (
            connection.exec_driver_sql(
                "SELECT COUNT(*) FROM cost_ledger WHERE reservation_id=?",
                (str(reservation_id),),
            ).scalar_one()
            == 1
        )
    replay = await port.reconcile_revoked_subject_once(
        event_id=UUID("00000000-0000-4000-8000-000000000519"),
        family="provider_routes",
        subject_id=subject_id,
        through_generation=2,
        idempotency_key=UUID("00000000-0000-4000-8000-00000000051a"),
    )
    assert replay.network_started_reservation_ids == (reservation_id,)
    assert _provider_revocation_rows(engine, call_id, reservation_id) == (
        ("ambiguous", "finished", utc_storage(now)),
        ("settled", "finished", reservation.amount_micros_sgd, utc_storage(now)),
    )


@pytest.mark.asyncio
async def test_sql_provider_revocation_uses_consumed_search_route_metadata_to_settle_active_call(
    migrated_sqlcipher_engine,
    clock,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    keys = _task1_test_keys()
    uow_factory, budget_guard = build_test_task1_accounting_factory(engine, clock, keys)
    subject_id = UUID("00000000-0000-4000-8000-000000000541")
    household_id = UUID("00000000-0000-4000-8000-000000000542")
    session_id = UUID("00000000-0000-4000-8000-000000000543")
    turn_id = UUID("00000000-0000-4000-8000-000000000544")
    consent_id = UUID("00000000-0000-4000-8000-000000000545")
    request_id = UUID("00000000-0000-4000-8000-000000000548")
    attempt_id = UUID("00000000-0000-4000-8000-000000000549")
    authorization_id = UUID("00000000-0000-4000-8000-00000000054a")
    route, claim, reservation = await _authentic_started_search_call(
        uow_factory,
        budget_guard,
        clock,
        subject_id=subject_id,
        household_id=household_id,
        session_id=session_id,
        turn_id=turn_id,
        consent_id=consent_id,
        request_id=request_id,
        attempt_id=attempt_id,
        authorization_id=authorization_id,
    )
    clock.advance(seconds=1)
    now = clock.now()
    call_id = claim.provider_call_id
    reservation_id = route.budget_reservation_id

    summary = await SqlProviderCallsRevocationPort(
        cast(IdentityUnitOfWorkFactory, uow_factory),
        clock.now,
        budget_guard,
    ).reconcile_revoked_subject_once(
        event_id=UUID("00000000-0000-4000-8000-00000000054b"),
        family="provider_routes",
        subject_id=subject_id,
        through_generation=2,
        idempotency_key=UUID("00000000-0000-4000-8000-00000000054c"),
    )

    assert summary.network_started_reservation_ids == (reservation_id,)
    assert _provider_revocation_rows(engine, call_id, reservation_id) == (
        ("ambiguous", "finished", utc_storage(now)),
        ("settled", "finished", reservation.amount_micros_sgd, utc_storage(now)),
    )
    with engine.connect() as connection:
        assert (
            connection.exec_driver_sql(
                "SELECT COUNT(*) FROM cost_ledger WHERE reservation_id=?",
                (str(reservation_id),),
            ).scalar_one()
            == 1
        )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("reservation_state", "reservation_phase"),
    (("released", "finished"), ("settled", "finished")),
)
async def test_sql_provider_revocation_requires_proven_conservative_reservation_settlement(
    migrated_sqlcipher_engine,
    clock,
    reservation_state,
    reservation_phase,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    keys = _task1_test_keys()
    uow_factory, budget_guard = build_test_task1_accounting_factory(engine, clock, keys)
    subject_id = UUID("00000000-0000-4000-8000-000000000531")
    household_id = UUID("00000000-0000-4000-8000-000000000532")
    consent_id = UUID("00000000-0000-4000-8000-000000000533")
    request_id = UUID("00000000-0000-4000-8000-000000000536")
    attempt_id = UUID("00000000-0000-4000-8000-000000000537")
    authorization_id = UUID("00000000-0000-4000-8000-000000000538")
    now = clock.now()
    route, claim, reservation = await _authentic_started_search_call(
        uow_factory,
        budget_guard,
        clock,
        subject_id=subject_id,
        household_id=household_id,
        session_id=uuid4(),
        turn_id=uuid4(),
        consent_id=consent_id,
        request_id=request_id,
        attempt_id=attempt_id,
        authorization_id=authorization_id,
    )
    call_id = claim.provider_call_id
    reservation_id = route.budget_reservation_id
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE budget_reservations SET state=?,transport_phase=?,"
            "charged_micros_sgd=?,settled_at=? WHERE id=?",
            (
                reservation_state,
                reservation_phase,
                reservation.amount_micros_sgd if reservation_state == "settled" else None,
                utc_storage(now) if reservation_state == "settled" else None,
                str(reservation_id),
            ),
        )

    port = SqlProviderCallsRevocationPort(
        cast(IdentityUnitOfWorkFactory, uow_factory),
        clock.now,
        budget_guard,
    )
    with pytest.raises(PermissionError):
        await port.reconcile_revoked_subject_once(
            event_id=UUID("00000000-0000-4000-8000-000000000539"),
            family="provider_routes",
            subject_id=subject_id,
            through_generation=2,
            idempotency_key=UUID("00000000-0000-4000-8000-00000000053a"),
        )
    assert _provider_revocation_rows(engine, call_id, reservation_id) == (
        ("started", "marked_sent", None),
        (
            reservation_state,
            reservation_phase,
            reservation.amount_micros_sgd if reservation_state == "settled" else None,
            utc_storage(now) if reservation_state == "settled" else None,
        ),
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("corruption", "expected_error"),
    (
        ("missing_route", "provider_route_authority_metadata_corrupt"),
        ("non_text_route", "provider_route_authority_metadata_corrupt"),
        ("malformed_route", "provider_route_authority_metadata_corrupt"),
        ("unknown_transport_phase", "provider_call_transport_phase_unknown"),
    ),
)
async def test_sql_provider_revocation_fails_closed_on_hostile_started_call_metadata(
    migrated_sqlcipher_engine,
    clock,
    corruption,
    expected_error,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    keys = _task1_test_keys()
    uow_factory, budget_guard = build_test_task1_accounting_factory(engine, clock, keys)
    subject_id = UUID("00000000-0000-4000-8000-000000000521")
    household_id = UUID("00000000-0000-4000-8000-000000000522")
    consent_id = UUID("00000000-0000-4000-8000-000000000523")
    call_id = UUID("00000000-0000-4000-8000-000000000524")
    reservation_id = UUID("00000000-0000-4000-8000-000000000525")
    authorization_id = UUID("00000000-0000-4000-8000-000000000528")
    request_id = UUID("00000000-0000-4000-8000-000000000526")
    attempt_id = UUID("00000000-0000-4000-8000-000000000527")
    now = clock.now()
    with engine.begin() as connection:
        _insert_started_provider_call(
            connection,
            call_id=call_id,
            reservation_id=reservation_id,
            request_id=request_id,
            attempt_id=attempt_id,
            authorization_id=authorization_id,
            transport_phase="marked_sent",
            now=now,
        )
        if corruption == "non_text_route":
            connection.exec_driver_sql("PRAGMA ignore_check_constraints=ON")
            connection.exec_driver_sql(
                "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
                (
                    f"route.authorization.{authorization_id}",
                    b"not-text",
                    utc_storage(now),
                ),
            )
            connection.exec_driver_sql("PRAGMA ignore_check_constraints=OFF")
        elif corruption == "malformed_route":
            _insert_route_authorization_setting(
                connection,
                authorization_id=authorization_id,
                household_id=household_id,
                subject_id=subject_id,
                consent_id=consent_id,
                now=now,
                value_json="{}",
            )
        elif corruption == "unknown_transport_phase":
            _insert_route_authorization_setting(
                connection,
                authorization_id=authorization_id,
                household_id=household_id,
                subject_id=subject_id,
                consent_id=consent_id,
                now=now,
                request_id=request_id,
                attempt_id=attempt_id,
                reservation_id=reservation_id,
            )
            connection.exec_driver_sql("PRAGMA ignore_check_constraints=ON")
            connection.exec_driver_sql(
                "UPDATE provider_calls SET transport_phase='transport_magic' WHERE id=?",
                (str(call_id),),
            )
            connection.exec_driver_sql("PRAGMA ignore_check_constraints=OFF")

    port = SqlProviderCallsRevocationPort(
        cast(IdentityUnitOfWorkFactory, uow_factory),
        clock.now,
        budget_guard,
    )
    with pytest.raises(RuntimeError, match=expected_error):
        await port.reconcile_revoked_subject_once(
            event_id=UUID("00000000-0000-4000-8000-000000000529"),
            family="provider_routes",
            subject_id=subject_id,
            through_generation=2,
            idempotency_key=UUID("00000000-0000-4000-8000-00000000052a"),
        )

    assert _provider_revocation_rows(engine, call_id, reservation_id)[0][0] == "started"
    assert _provider_revocation_rows(engine, call_id, reservation_id)[1][0] in {
        "reserved",
        "sent",
    }


class InvalidDispositionHandler(_OnceHandler):
    family = "provider_routes"

    async def _apply(
        self,
        event_id: UUID,
        subject_id: UUID,
        through_generation: int,
        key: UUID,
    ) -> DownstreamEffectReceipt:
        return DownstreamEffectReceipt(
            uuid5(key, "invalid"),
            key,
            event_id,
            self.family,
            subject_id,
            through_generation,
            "corrupt_restored_disposition",
        )


@pytest.mark.asyncio
async def test_invalid_downstream_disposition_is_not_completed_or_retry_poisoned(
    task1_identity_runtime,
    clock,
) -> None:
    runtime = await task1_identity_runtime.start_without_initial_drain()
    event = await runtime.enqueue_event()
    handler = InvalidDispositionHandler(
        runtime.revocation_effects,
        runtime.clock.heartbeats,
    )

    with pytest.raises(RuntimeError, match="invalid_subject_revocation_disposition"):
        await handler.reconcile_started_once(
            event_id=event.id,
            subject_id=event.subject_id,
            through_generation=1,
            idempotency_key=uuid5(event.id, "provider_routes"),
            lease_owner=uuid5(event.id, "lease-owner"),
            now=clock.now(),
        )

    assert runtime.revocation_effects.dispositions(event.id) == {}


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
async def test_transactional_revocation_handlers_mutate_real_authority_rows_and_rollback(
    lockout_case,
) -> None:
    case = lockout_case

    async def exercise():
        container, services = case.identity, case.services
        uow_factory, budget_guard = case.factory, case.budget_guard
        clock = case.clock
        assert case.phase == "identity_base"
        assert case.custody["factory"] is uow_factory
        assert container.identity_services is services
        assert container.budget_guard is budget_guard
        subject_id = UUID("00000000-0000-4000-8000-000000000111")
        household_id = UUID("00000000-0000-4000-8000-000000000112")
        consent_id = UUID("00000000-0000-4000-8000-000000000113")
        authorization_id = UUID("00000000-0000-4000-8000-000000000117")
        now = clock.now()
        expires = now + timedelta(days=90)
        route_key = f"route.authorization.{authorization_id}"
        route_json = canonical_bytes(
            _route_envelope(
                authorization_id=authorization_id,
                household_id=household_id,
                subject_id=subject_id,
                consent_id=consent_id,
                expires_at=now + timedelta(seconds=30),
            )
        ).decode("utf-8")

        def seed(connection):
            connection.exec_driver_sql(
                "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
                "VALUES (?,?,?,?)",
                (str(household_id), b"label", "Asia/Singapore", utc_storage(now)),
            )
            connection.exec_driver_sql(
                "INSERT INTO subjects "
                "(id,household_id,guardian_id,guardian_generation,profile_class,"
                "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
                "active,authority_generation,version,next_reenrollment_reminder_at,"
                "created_at,updated_at,revoked_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    str(subject_id),
                    str(household_id),
                    None,
                    0,
                    "adult",
                    b"profile-label-ciphertext-has-enough-bytes",
                    None,
                    b"[]",
                    1,
                    1,
                    1,
                    None,
                    utc_storage(now),
                    utc_storage(now),
                    None,
                ),
            )
            connection.exec_driver_sql(
                "INSERT INTO consent_receipts "
                "(id,household_id,subject_id,actor_id,guardian_id,guardian_generation,purpose,"
                "granted,policy_version,disclosure_version,commitment_key_id,receipt_hmac,"
                "created_at,expires_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    str(consent_id),
                    str(household_id),
                    str(subject_id),
                    str(subject_id),
                    None,
                    None,
                    "face",
                    1,
                    "phase1-v1",
                    "phase1-disclosure-v1",
                    "test",
                    b"h" * 32,
                    utc_storage(now),
                    None,
                ),
            )
            connection.exec_driver_sql(
                "INSERT INTO enrollment_sessions "
                "(id,subject_id,modality,state,auth_receipt_id,consent_receipt_id,"
                "reenrollment_days,created_at,expires_at,closed_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,NULL)",
                (
                    str(UUID("00000000-0000-4000-8000-000000000114")),
                    str(subject_id),
                    "face",
                    "capturing",
                    str(UUID("00000000-0000-4000-8000-000000000115")),
                    str(consent_id),
                    180,
                    utc_storage(now),
                    utc_storage(expires),
                ),
            )
            connection.exec_driver_sql(
                "INSERT INTO biometric_templates "
                "(id,enrollment_session_id,subject_id,modality,model_version,ciphertext,nonce,"
                "wrapped_dek,root_key_id,consent_receipt_id,created_at,expires_at,revoked_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,NULL,NULL)",
                (
                    str(UUID("00000000-0000-4000-8000-000000000116")),
                    str(UUID("00000000-0000-4000-8000-000000000114")),
                    str(subject_id),
                    "face",
                    "face-v1",
                    b"ciphertext",
                    b"nonce",
                    b"wrapped",
                    "root-v1",
                    str(consent_id),
                    utc_storage(now),
                ),
            )
            connection.exec_driver_sql(
                "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
                (route_key, route_json, utc_storage(now)),
            )

        await lockout_support._canonical_sql(uow_factory, seed, commit=True)

        # Install real empty search coverage before testing ordinary provider-route cleanup.
        status_bridge = _SearchStatusBridge(process_epoch=uuid4(), clock=clock)
        search_status = SqlSearchStatusRepository(
            budget_evidence=budget_guard._evidence,
            clock=clock,
            status=status_bridge._worker_facet(),
        )

        def coverage_row(connection):
            return tuple(
                connection.exec_driver_sql(
                    "SELECT singleton,projection_version,writer_protocol_version,state,"
                    "admission_baseline,installed_route_count,installed_receipt_count "
                    "FROM search_status_coverage"
                ).one()
            )

        assert await lockout_support._canonical_sql(uow_factory, coverage_row) == (
            1,
            1,
            1,
            "incomplete",
            0,
            None,
            None,
        )
        await lockout_support._canonical_sql(
            uow_factory, search_status.install_legacy_index_in_uow, commit=True
        )
        assert await lockout_support._canonical_sql(uow_factory, coverage_row) == (
            1,
            1,
            1,
            "complete",
            0,
            0,
            0,
        )
        assert status_bridge._slot is None and status_bridge._process_binding is None

        async with owner_original(uow_factory) as uow:
            identity_uow = cast(IdentityUnitOfWork, uow)
            await container.transactional_subject_revocation_handlers["enrollments"].revoke_in_uow(
                identity_uow,
                household_id=household_id,
                subject_id=subject_id,
                through_generation=1,
                reason="test",
                now=now,
            )
            await container.transactional_subject_revocation_handlers[
                "biometric_templates"
            ].revoke_in_uow(
                identity_uow,
                household_id=household_id,
                subject_id=subject_id,
                through_generation=1,
                reason="test",
                now=now,
            )
            await container.transactional_subject_revocation_handlers[
                "provider_routes"
            ].revoke_in_uow(
                identity_uow,
                household_id=household_id,
                subject_id=subject_id,
                through_generation=1,
                reason="test",
                now=now,
            )
            # Deliberately no commit or explicit rollback: test the original exit behavior.

        def read_rolled_back(connection):
            enrollment = tuple(
                connection.exec_driver_sql(
                    "SELECT state,closed_at FROM enrollment_sessions WHERE subject_id=?",
                    (str(subject_id),),
                ).one()
            )
            template = tuple(
                connection.exec_driver_sql(
                    "SELECT revoked_at,expires_at FROM biometric_templates WHERE subject_id=?",
                    (str(subject_id),),
                ).one()
            )
            stored_route = connection.exec_driver_sql(
                "SELECT value_json FROM runtime_settings WHERE key=?",
                (route_key,),
            ).scalar_one()
            return enrollment, template, stored_route

        enrollment, template, stored_route = await lockout_support._canonical_sql(
            uow_factory, read_rolled_back
        )
        assert enrollment == ("capturing", None)
        assert template == (None, None)
        assert stored_route == route_json

        async with owner_original(uow_factory) as uow:
            identity_uow = cast(IdentityUnitOfWork, uow)
            await container.transactional_subject_revocation_handlers["enrollments"].revoke_in_uow(
                identity_uow,
                household_id=household_id,
                subject_id=subject_id,
                through_generation=1,
                reason="test",
                now=now,
            )
            await container.transactional_subject_revocation_handlers[
                "biometric_templates"
            ].revoke_in_uow(
                identity_uow,
                household_id=household_id,
                subject_id=subject_id,
                through_generation=1,
                reason="test",
                now=now,
            )
            await container.transactional_subject_revocation_handlers[
                "provider_routes"
            ].revoke_in_uow(
                identity_uow,
                household_id=household_id,
                subject_id=subject_id,
                through_generation=1,
                reason="test",
                now=now,
            )
            await uow.commit()

        def read_committed(connection):
            enrollment = tuple(
                connection.exec_driver_sql(
                    "SELECT state,closed_at FROM enrollment_sessions WHERE subject_id=?",
                    (str(subject_id),),
                ).one()
            )
            template = tuple(
                connection.exec_driver_sql(
                    "SELECT revoked_at,expires_at FROM biometric_templates WHERE subject_id=?",
                    (str(subject_id),),
                ).one()
            )
            route_count = connection.exec_driver_sql(
                "SELECT count(*) FROM runtime_settings WHERE key=?",
                (route_key,),
            ).scalar_one()
            return enrollment, template, route_count

        enrollment, template, route_count = await lockout_support._canonical_sql(
            uow_factory, read_committed
        )
        assert enrollment == ("cancelled", utc_storage(now))
        assert template == (utc_storage(now), utc_storage(now))
        assert route_count == 0

    await lockout_support._canonical_await(case.factory, exercise())
