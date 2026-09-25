from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import cast
from uuid import UUID, uuid4, uuid5

import pytest
import sqlalchemy as sa
from sqlalchemy.exc import IntegrityError
from tuntun_contracts.actions import (
    ActionBinding,
    ActionReceipt,
    TimerCreateActionDraft,
    ValidatedActionProposal,
)
from tuntun_contracts.audit import AuditDraft
from tuntun_contracts.base import Commitment
from tuntun_contracts.memory import ProposalContext
from tuntun_contracts.policy import (
    AssuranceLevel,
    AuthContext,
    AuthenticationRequest,
    AuthenticationResponse,
)
from tuntun_core.adapters.sqlcipher.action_claim_repositories import (
    action_claim_repository_facades,
)
from tuntun_core.adapters.sqlcipher.action_proposal_crypto import ActionProposalCrypto
from tuntun_core.adapters.sqlcipher.action_repositories import (
    SqlActionProposalRepository,
    _pack_action_proposal_values,
    _unpack_action_proposal_row,
    action_receipt_repository_facades,
    action_repository_facades,
)
from tuntun_core.adapters.sqlcipher.approval_evidence import ApprovalEvidenceRepository
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.subject_revocation_effect_repository import (
    SubjectRevocationEffectRepository,
)
from tuntun_core.adapters.sqlcipher.subject_revocation_outbox_repository import (
    SubjectRevocationOutboxRepository,
)
from tuntun_core.services.actions.approval_evidence import ApprovalEvidenceCommitments
from tuntun_core.services.actions.claims import (
    ActionExecutionClaimAuthenticator,
    ActionExecutionClaimAuthorityService,
)
from tuntun_core.services.actions.parameter_binding import (
    ActionBindingVerifier,
    ActionResourceScopeBuilder,
)
from tuntun_core.services.actions.proposals import ActionProposalService, PersistedActionProposal
from tuntun_core.services.actions.provenance import ActionProposalProvenance
from tuntun_core.services.actions.receipts import ActionReceiptAuthenticator, ActionReceiptValidator
from tuntun_core.services.actions.validator import ActionValidator
from tuntun_core.services.identity.runtime import PrivateCommitmentService
from tuntun_core.services.identity.subject_revocation_handlers import (
    ActionAuthorityRevocationHandler,
    LeaseHeartbeatRunner,
)
from tuntun_core.services.policy.action_registry import ActionRegistry
from tuntun_core.services.storage_time import utc_storage
from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWorkFactory

from tests.identity_support import (
    build_test_local_authentication,
    build_test_task1_accounting_factory,
    task1_test_identity_keys,
)

_NOW = datetime(2026, 9, 4, 20, 0, tzinfo=UTC)


def test_action_proposal_row_scalar_codec_is_exact_and_closed() -> None:
    packed = _pack_action_proposal_values(
        {
            "none": None,
            "text": "value",
            "integer": 7,
            "bytes": b"bytes",
            "bytearray": bytearray(b"bytearray"),
            "memoryview": memoryview(b"memoryview"),
        }
    )
    assert type(packed) is bytes
    assert _unpack_action_proposal_row(packed) == {
        "none": None,
        "text": "value",
        "integer": 7,
        "bytes": b"bytes",
        "bytearray": b"bytearray",
        "memoryview": b"memoryview",
    }

    for row in (
        {"bool": True},
        {"object": object()},
        cast(dict[str, object], {1: "non-string-key"}),
    ):
        with pytest.raises(ValueError, match="action proposal row"):
            _pack_action_proposal_values(row)


@pytest.mark.parametrize(
    "packed",
    (
        b"",
        b"{",
        b"{}",
        b'[["key","n"],["key","n"]]',
        b'[["key","unknown","value"]]',
        b'[["key","b","!"]]',
        b'[["key","b","AB=="]]',
        b'[["key","i",true]]',
        b'[["key","s",7]]',
        b'[["key","n",null]]',
        b"[\xff]",
        b"x" * 1_000_001,
    ),
)
def test_action_proposal_row_scalar_codec_rejects_malformed_payloads(packed: bytes) -> None:
    with pytest.raises(ValueError, match="packed action proposal row"):
        _unpack_action_proposal_row(packed)


class _Clock:
    def __init__(self, now: datetime = _NOW) -> None:
        self._now = now

    def now(self) -> datetime:
        return self._now

    def monotonic(self) -> float:
        return self._now.timestamp()


class _UnusedSourceEvidence:
    async def require_exact_source_in_uow(self, *args: object) -> None:
        raise AssertionError("source evidence is not used by claim authority tests")


class _UnusedAudit:
    async def append(self, *args: object) -> None:
        raise AssertionError("audit is not used by claim authority tests")


class _UnusedAuditMapper:
    def staged(self, *args: object) -> AuditDraft:
        raise AssertionError("audit mapper is not used by claim authority tests")


def _seed_authority(engine):
    household_id = uuid4()
    subject_id = uuid4()
    device_id = uuid4()
    session_id = uuid4()
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO households (id,display_label_ciphertext,timezone,created_at) "
            "VALUES (?,?,?,?)",
            (str(household_id), b"encrypted-household", "Asia/Singapore", utc_storage(_NOW)),
        )
        connection.exec_driver_sql(
            "INSERT INTO devices "
            "(id,household_id,kind,certificate_fingerprint,signing_public_key,"
            "signing_key_id,last_sequence,paired_at,revoked_at) "
            "VALUES (?,?,?,?,?,?,0,?,NULL)",
            (
                str(device_id),
                str(household_id),
                "reachy-mini",
                f"fixture-{device_id}",
                b"p" * 32,
                "reachy-signing-test-v1",
                utc_storage(_NOW),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO sessions "
            "(id,household_id,device_id,state,speaker_subject_id,opened_at,"
            "last_activity_at,closed_at) VALUES (?,?,?,?,?,?,?,NULL)",
            (
                str(session_id),
                str(household_id),
                str(device_id),
                "active",
                str(subject_id),
                utc_storage(_NOW),
                utc_storage(_NOW),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO subjects "
            "(id,household_id,guardian_id,guardian_generation,profile_class,"
            "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
            "active,authority_generation,version,next_reenrollment_reminder_at,"
            "created_at,updated_at,revoked_at) "
            "VALUES (?,?,NULL,0,'adult',?,NULL,?,1,7,1,NULL,?,?,NULL)",
            (
                str(subject_id),
                str(household_id),
                b"encrypted-profile-label-fixture-v1",
                b"[]",
                utc_storage(_NOW),
                utc_storage(_NOW),
            ),
        )
    return household_id, subject_id, session_id


def _persisted(
    household_id,
    subject_id,
    session_id,
    *,
    idempotency_key=None,
    timer_id=None,
    created_at=_NOW,
    expires_at=None,
):
    proposal_id = uuid4()
    timer_id = timer_id or uuid4()
    idempotency_key = idempotency_key or uuid4()
    expires_at = expires_at or _NOW + timedelta(minutes=5)
    commitment = Commitment(
        algorithm="HMAC-SHA-256",
        key_id="action-parameters-test-v1",
        value_b64="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
    )
    draft = TimerCreateActionDraft(
        proposal_id=proposal_id,
        schema_version="1.0",
        action_name="timer.create",
        resource_type="timer",
        resource_id=timer_id,
        parameters_commitment=commitment,
        uncertainty_micros=10_000,
        expires_at=expires_at,
        idempotency_key=idempotency_key,
        duration_seconds=60,
        label="chai",
    )
    turn_id = uuid4()
    validated = ValidatedActionProposal(
        draft=draft,
        binding=ActionBinding(
            household_id=household_id,
            proposal_id=proposal_id,
            turn_id=turn_id,
            idempotency_key=idempotency_key,
            action_name="timer.create",
            resource_type="timer",
            resource_id=timer_id,
            parameter_commitment=commitment,
            policy_version="phase1-v1",
            session_id=session_id,
            subject_id=subject_id,
        ),
        resource_scope=f"timer:{timer_id}",
        required_assurance="confirmed",
    )
    context = ProposalContext(
        household_id=household_id,
        subject_id=subject_id,
        actor_subject_id=subject_id,
        session_id=session_id,
        turn_id=turn_id,
    )
    provenance = ActionProposalProvenance(b"p" * 32, key_id="provenance-test-v1")
    attestation = provenance.attach_local(
        draft,
        context,
        source_receipt_id=uuid4(),
        origin="local",
    )
    crypto = ActionProposalCrypto(
        bytes(range(32)),
        source_key_id="action-parameters-root-test-v1",
    )
    return PersistedActionProposal(
        proposal_id=proposal_id,
        household_id=household_id,
        subject_id=subject_id,
        subject_authority_generation=7,
        session_id=session_id,
        turn_id=turn_id,
        origin="local",
        schema_version="1.0",
        action_name="timer.create",
        resource_type="timer",
        resource_id=timer_id,
        resource_scope=f"timer:{timer_id}",
        encrypted_draft=crypto.seal(validated),
        parameter_commitment=commitment,
        provenance=attestation,
        uncertainty_micros=10_000,
        idempotency_key=idempotency_key,
        policy_version="phase1-v1",
        required_assurance="confirmed",
        status="pending",
        execution_receipt_id=None,
        created_at=created_at,
        expires_at=draft.expires_at,
    )


@pytest.mark.asyncio
async def test_action_proposal_repository_round_trips_exact_encrypted_row(
    migrated_sqlcipher_engine,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    household_id, subject_id, session_id = _seed_authority(engine)
    candidate = _persisted(household_id, subject_id, session_id)
    factory = AsyncUnitOfWorkFactory(engine, action_repository_facades())
    try:
        async with factory() as uow:
            await uow.action_proposals.insert(candidate, now=candidate.created_at)
            by_scope = await uow.action_proposals.find_scope_locked(candidate.idempotency_scope)
            assert by_scope == candidate
            await uow.commit()

        async with factory() as uow:
            assert await uow.action_proposals.lock(candidate.proposal_id) == candidate
            await uow.rollback()
    finally:
        await factory.aclose()

    with engine.connect() as connection:
        row = connection.exec_driver_sql(
            "SELECT draft_ciphertext,draft_nonce,wrapped_dek,"
            "parameter_commitment_hmac,draft_commitment_hmac,"
            "provenance_commitment_hmac FROM action_proposals WHERE id=?",
            (str(candidate.proposal_id),),
        ).one()
    assert b"chai" not in bytes(row[0])
    assert tuple(len(bytes(value)) for value in row[1:]) == (24, 48, 32, 32, 32)


@pytest.mark.asyncio
async def test_action_proposal_repository_lock_retains_missing_id_error(
    migrated_sqlcipher_engine,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    missing_id = uuid4()
    factory = AsyncUnitOfWorkFactory(engine, action_repository_facades())
    try:
        async with factory() as uow:
            with pytest.raises(KeyError) as caught:
                await uow.action_proposals.lock(missing_id)
            assert caught.value.args == (missing_id,)
            await uow.rollback()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_action_proposal_repository_repeated_locks_use_registered_scalar_handoff(
    migrated_sqlcipher_engine,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    household_id, subject_id, session_id = _seed_authority(engine)
    candidates = tuple(_persisted(household_id, subject_id, session_id) for _index in range(130))
    factory = AsyncUnitOfWorkFactory(engine, action_repository_facades())
    try:
        async with factory() as uow:
            for candidate in candidates:
                await uow.action_proposals.insert(candidate, now=candidate.created_at)
            await uow.commit()

        statements: list[str] = []

        def observe(
            connection: object,
            cursor: object,
            statement: str,
            parameters: object,
            context: object,
            executemany: bool,
        ) -> None:
            del connection, cursor, parameters, context, executemany
            statements.append(statement)

        async with factory() as uow:
            assert type(uow.action_proposals) is SqlActionProposalRepository
            changed = await uow.run_sync(
                lambda tx: (
                    tx.exec_driver_sql(
                        "UPDATE action_proposals SET policy_version=? WHERE id=?",
                        ("phase1-v2", str(candidates[0].proposal_id)),
                    ).rowcount
                )
            )
            assert changed == 1
            sa.event.listen(engine, "before_cursor_execute", observe)
            try:
                loaded_values = []
                for candidate in candidates:
                    loaded_values.append(await uow.action_proposals.lock(candidate.proposal_id))
                loaded = tuple(loaded_values)
            finally:
                sa.event.remove(engine, "before_cursor_execute", observe)
            await uow.rollback()
        expected = (replace(candidates[0], policy_version="phase1-v2"), *candidates[1:])
        assert loaded == expected
        assert len(statements) == 130
        assert all(statement.lstrip().upper().startswith("SELECT") for statement in statements)

        async with factory() as uow:
            assert await uow.action_proposals.lock(candidates[0].proposal_id) == candidates[0]
            await uow.rollback()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_action_proposal_repository_enforces_exact_scoped_idempotency(
    migrated_sqlcipher_engine,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    household_id, subject_id, session_id = _seed_authority(engine)
    first = _persisted(household_id, subject_id, session_id)
    conflict = _persisted(
        household_id,
        subject_id,
        session_id,
        idempotency_key=first.idempotency_key,
        timer_id=first.resource_id,
    )
    independent = _persisted(
        household_id,
        subject_id,
        session_id,
        idempotency_key=first.idempotency_key,
    )
    factory = AsyncUnitOfWorkFactory(engine, action_repository_facades())
    try:
        async with factory() as uow:
            await uow.action_proposals.insert(first, now=first.created_at)
            await uow.action_proposals.insert(independent, now=independent.created_at)
            await uow.commit()

        async with factory() as uow:
            with pytest.raises(IntegrityError):
                await uow.action_proposals.insert(conflict, now=conflict.created_at)
            await uow.rollback()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_action_proposal_repository_rejects_non_integer_storage_projection(
    migrated_sqlcipher_engine,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    household_id, subject_id, session_id = _seed_authority(engine)
    candidate = _persisted(household_id, subject_id, session_id)
    factory = AsyncUnitOfWorkFactory(engine, action_repository_facades())
    try:
        async with factory() as uow:
            await uow.action_proposals.insert(candidate, now=candidate.created_at)
            await uow.commit()
        with engine.begin() as connection:
            connection.exec_driver_sql("PRAGMA ignore_check_constraints=ON")
            connection.exec_driver_sql(
                "UPDATE action_proposals SET uncertainty_micros=1.5 WHERE id=?",
                (str(candidate.proposal_id),),
            )
        async with factory() as uow:
            with pytest.raises(ValueError, match="row integer"):
                await uow.action_proposals.lock(candidate.proposal_id)
            await uow.rollback()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_action_proposal_repository_rejects_noncanonical_uuid_storage(
    migrated_sqlcipher_engine,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    household_id, subject_id, session_id = _seed_authority(engine)
    candidate = _persisted(household_id, subject_id, session_id)
    factory = AsyncUnitOfWorkFactory(engine, action_repository_facades())
    try:
        async with factory() as uow:
            await uow.action_proposals.insert(candidate, now=candidate.created_at)
            await uow.commit()
        with engine.begin() as connection:
            connection.exec_driver_sql("PRAGMA ignore_check_constraints=ON")
            connection.exec_driver_sql(
                "UPDATE action_proposals SET turn_id=? WHERE id=?",
                (str(candidate.turn_id).upper(), str(candidate.proposal_id)),
            )
        async with factory() as uow:
            with pytest.raises(ValueError, match="row UUID"):
                await uow.action_proposals.lock(candidate.proposal_id)
            await uow.rollback()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("column", "value", "reason"),
    (
        ("draft_nonce", b"short", "row blob"),
        ("policy_version", "", "row text"),
    ),
)
async def test_action_proposal_repository_rejects_malformed_blob_or_text_storage(
    migrated_sqlcipher_engine,
    column: str,
    value: object,
    reason: str,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    household_id, subject_id, session_id = _seed_authority(engine)
    candidate = _persisted(household_id, subject_id, session_id)
    factory = AsyncUnitOfWorkFactory(engine, action_repository_facades())
    try:
        async with factory() as uow:
            await uow.action_proposals.insert(candidate, now=candidate.created_at)
            await uow.commit()
        with engine.begin() as connection:
            connection.exec_driver_sql("PRAGMA ignore_check_constraints=ON")
            if column == "draft_nonce":
                connection.exec_driver_sql(
                    "UPDATE action_proposals SET draft_nonce=? WHERE id=?",
                    (value, str(candidate.proposal_id)),
                )
            else:
                assert column == "policy_version"
                connection.exec_driver_sql(
                    "UPDATE action_proposals SET policy_version=? WHERE id=?",
                    (value, str(candidate.proposal_id)),
                )
        async with factory() as uow:
            with pytest.raises(ValueError, match=reason):
                await uow.action_proposals.lock(candidate.proposal_id)
            await uow.rollback()
    finally:
        await factory.aclose()


def _receipt(
    candidate: PersistedActionProposal,
    *,
    reason_code: str = "timer_created",
    occurred_at: datetime = _NOW,
):
    return ActionReceipt(
        receipt_id=uuid4(),
        proposal_id=candidate.proposal_id,
        household_id=candidate.household_id,
        action_name=candidate.action_name,
        resource_scope=candidate.resource_scope,
        resource_id=candidate.resource_id,
        idempotency_key=candidate.idempotency_key,
        outcome="executed",
        reason_code=reason_code,
        occurred_at=occurred_at,
    )


def _receipt_authenticator() -> ActionReceiptAuthenticator:
    return ActionReceiptAuthenticator(
        bytes((index + 17) % 251 for index in range(32)),
        key_id="action-receipt-test-v1",
    )


def _claim_authenticator() -> ActionExecutionClaimAuthenticator:
    return ActionExecutionClaimAuthenticator(
        bytes((index + 17) % 251 for index in range(32)),
        key_id="action-receipt-test-v1",
    )


def _proposal_authority_service(factory, clock, authentication):
    binding_verifier = ActionBindingVerifier()
    approval_commitments = ApprovalEvidenceCommitments(
        PrivateCommitmentService(task1_test_identity_keys().action_parameters)
    )
    proposal_service = ActionProposalService(
        approval_evidence=ApprovalEvidenceRepository(commitments=approval_commitments),
        approval_commitments=approval_commitments,
        validator=ActionValidator(
            ActionRegistry.default(),
            ActionResourceScopeBuilder(),
            clock,
        ),
        provenance=ActionProposalProvenance(b"p" * 32, key_id="provenance-test-v1"),
        source_evidence=_UnusedSourceEvidence(),
        crypto=ActionProposalCrypto(
            bytes(range(32)),
            source_key_id="action-parameters-root-test-v1",
        ),
        binding_verifier=binding_verifier,
        uow_factory=factory,
        audit=_UnusedAudit(),
        audit_mapper=_UnusedAuditMapper(),
        clock=clock,
    )
    return ActionExecutionClaimAuthorityService(
        proposals=proposal_service,
        authentication=authentication,
        binding_verifier=binding_verifier,
        receipt_validator=ActionReceiptValidator(),
    )


def _claim_factory_with_authority(engine, authority_factory):
    clock = _Clock()
    keys = task1_test_identity_keys()
    factory, _factory_budget_guard = build_test_task1_accounting_factory(engine, clock, keys)
    authentication = build_test_local_authentication(factory, clock, keys)
    factory.register_repository_facades(action_repository_facades())
    factory.register_repository_facades(action_receipt_repository_facades(_receipt_authenticator()))
    authority = authority_factory(factory, clock, authentication)
    factory.register_repository_facades(
        action_claim_repository_facades(_claim_authenticator(), authority)
    )
    return factory, authentication


def _claim_factory(engine):
    return _claim_factory_with_authority(engine, _proposal_authority_service)


async def _confirmed_grant(authentication, candidate: PersistedActionProposal):
    if candidate.subject_id is None:
        raise AssertionError("claim tests require a subject-bound proposal")
    binding = candidate.binding_projection()
    challenge = await authentication.start(
        AuthenticationRequest(
            subject_id=candidate.subject_id,
            binding=binding,
            requested_assurance=AssuranceLevel.CONFIRMED,
        )
    )
    return await authentication.verify(
        AuthenticationResponse(
            challenge_id=challenge.challenge_id,
            response="CONFIRM",
            occurred_at=_NOW,
        )
    )


async def _confirmed_consumed_grant(factory, authentication, candidate: PersistedActionProposal):
    grant = await _confirmed_grant(authentication, candidate)
    async with factory() as uow:
        context = await authentication.consume_in_uow(
            uow,
            grant.grant_id,
            candidate.binding_projection(),
        )
        await uow.commit()
    if context.grant_id is None:
        raise AssertionError("confirmed grant must be grant-backed")
    return context.grant_id


class _RecoveryConsumedAuthentication:
    def __init__(self, *, grant_id: UUID, binding: ActionBinding) -> None:
        self._grant_id = grant_id
        self._binding = binding

    async def require_consumed_context_in_uow(
        self,
        _uow,
        grant_id: UUID,
        binding: object,
    ) -> AuthContext:
        if grant_id != self._grant_id or binding != self._binding:
            raise PermissionError("auth_grant_binding_mismatch")
        return AuthContext(
            grant_id=grant_id,
            subject_id=self._binding.subject_id,
            binding=self._binding,
            assurance=AssuranceLevel.RECOVERY_VERIFIED,
            assurance_source="recovery",
            consumed_at=_NOW,
        )


class _DelegatingConsumedAuthentication:
    def __init__(self, delegate: object) -> None:
        self.delegate = delegate

    async def require_consumed_context_in_uow(self, *args, **kwargs):
        return await self.delegate.require_consumed_context_in_uow(*args, **kwargs)


class _NonExactClaimAuthorityResult:
    async def require_claim_authority_in_uow(
        self,
        _uow,
        *,
        proposal_id,
        grant_id,
        now,
    ):
        return SimpleNamespace(
            proposal_id=proposal_id,
            grant_id=grant_id,
            consumed_at=now,
        )

    async def require_receipt_authority_in_uow(self, *args, **kwargs):
        raise AssertionError("receipt authority is not used by claim creation")


class _NonExactReceiptAuthorityResult:
    def __init__(self, delegate) -> None:
        self._delegate = delegate

    async def require_claim_authority_in_uow(self, *args, **kwargs):
        return await self._delegate.require_claim_authority_in_uow(*args, **kwargs)

    async def require_receipt_authority_in_uow(self, *args, **kwargs):
        exact = await self._delegate.require_receipt_authority_in_uow(*args, **kwargs)
        return SimpleNamespace(
            claim_id=exact.claim_id,
            proposal_id=exact.proposal_id,
            receipt_id=exact.receipt_id,
            occurred_at=exact.occurred_at,
        )


@pytest.mark.asyncio
async def test_action_receipt_repository_authenticates_exact_idempotent_retry(
    migrated_sqlcipher_engine,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    household_id, subject_id, session_id = _seed_authority(engine)
    candidate = _persisted(household_id, subject_id, session_id)
    receipt = _receipt(candidate)
    authenticator = _receipt_authenticator()
    facades = dict(action_repository_facades())
    facades.update(action_receipt_repository_facades(authenticator))
    factory = AsyncUnitOfWorkFactory(engine, facades)
    try:
        async with factory() as uow:
            await uow.action_proposals.insert(candidate, now=candidate.created_at)
            stored, created = await uow.action_receipts.add_or_get_exact(receipt)
            assert (stored, created) == (receipt, True)
            same, created_again = await uow.action_receipts.add_or_get_exact(receipt)
            assert (same, created_again) == (receipt, False)
            await uow.commit()

        async with factory() as uow:
            assert await uow.action_receipts.get_by_proposal(candidate.proposal_id) == receipt
            await uow.rollback()
    finally:
        await factory.aclose()

    with engine.connect() as connection:
        row = connection.exec_driver_sql(
            "SELECT receipt_hmac_key_id,receipt_hmac FROM action_receipts WHERE id=?",
            (str(receipt.receipt_id),),
        ).one()
    assert row[0] == "action-receipt-test-v1"
    assert len(bytes(row[1])) == 32


@pytest.mark.asyncio
async def test_action_receipt_repository_rejects_scope_or_body_conflict(
    migrated_sqlcipher_engine,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    household_id, subject_id, session_id = _seed_authority(engine)
    candidate = _persisted(household_id, subject_id, session_id)
    receipt = _receipt(candidate)
    authenticator = _receipt_authenticator()
    facades = dict(action_repository_facades())
    facades.update(action_receipt_repository_facades(authenticator))
    factory = AsyncUnitOfWorkFactory(engine, facades)
    try:
        async with factory() as uow:
            await uow.action_proposals.insert(candidate, now=candidate.created_at)
            await uow.action_receipts.add_or_get_exact(receipt)
            await uow.commit()

        conflicting = receipt.model_copy(
            update={"receipt_id": uuid4(), "reason_code": "substituted"}
        )
        async with factory() as uow:
            with pytest.raises(PermissionError, match="action_receipt_scope_conflict"):
                await uow.action_receipts.add_or_get_exact(conflicting)
            await uow.rollback()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "field",
    ("household_id", "action_name", "resource_scope", "resource_id", "idempotency_key"),
)
async def test_action_receipt_repository_rejects_first_receipt_projection_substitution(
    migrated_sqlcipher_engine,
    field: str,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    household_id, subject_id, session_id = _seed_authority(engine)
    candidate = _persisted(household_id, subject_id, session_id)
    substitutions = {
        "household_id": uuid4(),
        "action_name": "timer.cancel",
        "resource_scope": f"timer:{uuid4()}",
        "resource_id": uuid4(),
        "idempotency_key": uuid4(),
    }
    receipt = _receipt(candidate).model_copy(update={field: substitutions[field]})
    authenticator = _receipt_authenticator()
    facades = dict(action_repository_facades())
    facades.update(action_receipt_repository_facades(authenticator))
    factory = AsyncUnitOfWorkFactory(engine, facades)
    try:
        async with factory() as uow:
            await uow.action_proposals.insert(candidate, now=candidate.created_at)
            with pytest.raises(PermissionError, match="action_receipt_scope_conflict"):
                await uow.action_receipts.add_or_get_exact(receipt)
            count = await uow.run_sync(
                lambda tx: tx.exec_driver_sql("SELECT count(*) FROM action_receipts").scalar_one()
            )
            assert count == 0
            await uow.rollback()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_action_receipt_repository_rejects_tampered_authenticated_row(
    migrated_sqlcipher_engine,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    household_id, subject_id, session_id = _seed_authority(engine)
    candidate = _persisted(household_id, subject_id, session_id)
    receipt = _receipt(candidate)
    authenticator = _receipt_authenticator()
    facades = dict(action_repository_facades())
    facades.update(action_receipt_repository_facades(authenticator))
    factory = AsyncUnitOfWorkFactory(engine, facades)
    try:
        async with factory() as uow:
            await uow.action_proposals.insert(candidate, now=candidate.created_at)
            await uow.action_receipts.add_or_get_exact(receipt)
            await uow.commit()
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE action_receipts SET reason_code='tampered' WHERE id=?",
                (str(receipt.receipt_id),),
            )
        async with factory() as uow:
            with pytest.raises(PermissionError, match="action_receipt_authentication_failed"):
                await uow.action_receipts.get_by_proposal(candidate.proposal_id)
            await uow.rollback()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_action_proposal_mark_executed_requires_its_authenticated_receipt(
    migrated_sqlcipher_engine,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    household_id, subject_id, session_id = _seed_authority(engine)
    candidate = _persisted(household_id, subject_id, session_id)
    receipt = _receipt(candidate)
    facades = dict(action_repository_facades())
    facades.update(action_receipt_repository_facades(_receipt_authenticator()))
    factory = AsyncUnitOfWorkFactory(engine, facades)
    try:
        async with factory() as uow:
            await uow.action_proposals.insert(candidate, now=candidate.created_at)
            with pytest.raises(PermissionError, match="action_proposal_receipt_mismatch"):
                await uow.action_proposals.mark_executed(
                    candidate.proposal_id,
                    receipt.receipt_id,
                )
            await uow.action_receipts.add_or_get_exact(receipt)
            executed = await uow.action_proposals.mark_executed(
                candidate.proposal_id,
                receipt.receipt_id,
            )
            assert executed.status == "executed"
            assert executed.execution_receipt_id == receipt.receipt_id
            assert (
                await uow.action_proposals.mark_executed(
                    candidate.proposal_id,
                    receipt.receipt_id,
                )
                == executed
            )
            await uow.commit()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_action_execution_claim_repository_authenticates_idempotent_claim(
    migrated_sqlcipher_engine,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    household_id, subject_id, session_id = _seed_authority(engine)
    candidate = _persisted(household_id, subject_id, session_id)
    factory, authentication = _claim_factory(engine)
    grant_id = await _confirmed_consumed_grant(factory, authentication, candidate)
    try:
        async with factory() as uow:
            await uow.action_proposals.insert(candidate, now=candidate.created_at)
            claim, created = await uow.action_execution_claims.claim(
                proposal_id=candidate.proposal_id,
                grant_id=grant_id,
                provider_name="cloud_provider",
                now=_NOW,
            )
            assert created is True
            assert claim.state == "pending"
            same, created_again = await uow.action_execution_claims.claim(
                proposal_id=candidate.proposal_id,
                grant_id=grant_id,
                provider_name="cloud_provider",
                now=_NOW,
            )
            assert (same, created_again) == (claim, False)
            await uow.commit()

        async with factory() as uow:
            assert await uow.action_execution_claims.lock(claim.claim_id) == claim
            assert await uow.action_execution_claims.get_by_proposal(candidate.proposal_id) == claim
            await uow.rollback()
    finally:
        await factory.aclose()

    with engine.connect() as connection:
        row = connection.exec_driver_sql(
            "SELECT claim_hmac_key_id,claim_hmac FROM action_execution_claims WHERE id=?",
            (str(claim.claim_id),),
        ).one()
    assert row[0] == "action-receipt-test-v1"
    assert len(bytes(row[1])) == 32


@pytest.mark.asyncio
async def test_action_execution_claim_repository_rejects_conflicting_retry(
    migrated_sqlcipher_engine,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    household_id, subject_id, session_id = _seed_authority(engine)
    candidate = _persisted(household_id, subject_id, session_id)
    factory, authentication = _claim_factory(engine)
    first_grant = await _confirmed_consumed_grant(factory, authentication, candidate)
    second_grant = await _confirmed_consumed_grant(factory, authentication, candidate)
    try:
        async with factory() as uow:
            await uow.action_proposals.insert(candidate, now=candidate.created_at)
            await uow.action_execution_claims.claim(
                proposal_id=candidate.proposal_id,
                grant_id=first_grant,
                provider_name="cloud_provider",
                now=_NOW,
            )
            with pytest.raises(PermissionError, match="action_execution_claim_conflict"):
                await uow.action_execution_claims.claim(
                    proposal_id=candidate.proposal_id,
                    grant_id=second_grant,
                    provider_name="cloud_provider",
                    now=_NOW,
                )
            await uow.rollback()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("case", ("wrong_authority", "unconsumed"))
async def test_action_execution_claim_rejects_invalid_grant_authority_before_insert(
    migrated_sqlcipher_engine,
    case: str,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    household_id, subject_id, session_id = _seed_authority(engine)
    candidate = _persisted(household_id, subject_id, session_id)
    factory, authentication = _claim_factory(engine)
    if case == "wrong_authority":
        other_household, other_subject, other_session = _seed_authority(engine)
        grant_candidate = _persisted(other_household, other_subject, other_session)
        grant_id = await _confirmed_consumed_grant(factory, authentication, grant_candidate)
    else:
        grant = await _confirmed_grant(authentication, candidate)
        grant_id = grant.grant_id
    try:
        async with factory() as uow:
            await uow.action_proposals.insert(candidate, now=candidate.created_at)
            with pytest.raises(PermissionError, match="action_execution_claim_authority_mismatch"):
                await uow.action_execution_claims.claim(
                    proposal_id=candidate.proposal_id,
                    grant_id=grant_id,
                    provider_name="cloud_provider",
                    now=_NOW,
                )
            count = await uow.run_sync(
                lambda tx: tx.exec_driver_sql(
                    "SELECT count(*) FROM action_execution_claims"
                ).scalar_one()
            )
            assert count == 0
            await uow.rollback()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_action_execution_claim_rejects_recovery_assurance_for_pending_non_recovery_proposal(
    migrated_sqlcipher_engine,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    household_id, subject_id, session_id = _seed_authority(engine)
    candidate = _persisted(household_id, subject_id, session_id)
    clock = _Clock()
    keys = task1_test_identity_keys()
    factory, _factory_budget_guard = build_test_task1_accounting_factory(engine, clock, keys)
    real_authentication = build_test_local_authentication(factory, clock, keys)
    authority_authentication = _DelegatingConsumedAuthentication(real_authentication)
    factory.register_repository_facades(action_repository_facades())
    factory.register_repository_facades(action_receipt_repository_facades(_receipt_authenticator()))
    authority = _proposal_authority_service(factory, clock, authority_authentication)
    factory.register_repository_facades(
        action_claim_repository_facades(_claim_authenticator(), authority)
    )
    grant_id = await _confirmed_consumed_grant(factory, real_authentication, candidate)
    authority_authentication.delegate = _RecoveryConsumedAuthentication(
        grant_id=grant_id,
        binding=candidate.binding_projection(),
    )
    try:
        async with factory() as uow:
            await uow.action_proposals.insert(candidate, now=candidate.created_at)
            with pytest.raises(PermissionError, match="action_execution_claim_authority_mismatch"):
                await uow.action_execution_claims.claim(
                    proposal_id=candidate.proposal_id,
                    grant_id=grant_id,
                    provider_name="cloud_provider",
                    now=_NOW,
                )
            count = await uow.run_sync(
                lambda tx: tx.exec_driver_sql(
                    "SELECT count(*) FROM action_execution_claims"
                ).scalar_one()
            )
            assert count == 0
            await uow.rollback()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_action_execution_claim_rejects_same_subject_consumed_grant_bound_to_other_proposal(
    migrated_sqlcipher_engine,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    household_id, subject_id, session_id = _seed_authority(engine)
    candidate = _persisted(household_id, subject_id, session_id)
    other_action = _persisted(household_id, subject_id, session_id)
    factory, authentication = _claim_factory(engine)
    grant_id = await _confirmed_consumed_grant(factory, authentication, other_action)
    try:
        async with factory() as uow:
            await uow.action_proposals.insert(candidate, now=candidate.created_at)
            with pytest.raises(PermissionError, match="action_execution_claim_authority_mismatch"):
                await uow.action_execution_claims.claim(
                    proposal_id=candidate.proposal_id,
                    grant_id=grant_id,
                    provider_name="cloud_provider",
                    now=_NOW,
                )
            count = await uow.run_sync(
                lambda tx: tx.exec_driver_sql(
                    "SELECT count(*) FROM action_execution_claims"
                ).scalar_one()
            )
            assert count == 0
            await uow.rollback()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_action_execution_claim_rejects_revocation_consumed_grant(
    migrated_sqlcipher_engine,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    household_id, subject_id, session_id = _seed_authority(engine)
    candidate = _persisted(household_id, subject_id, session_id)
    factory, authentication = _claim_factory(engine)
    grant = await _confirmed_grant(authentication, candidate)
    grant_id = grant.grant_id
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE subjects SET active=0,authority_generation=authority_generation+1,"
            "revoked_at=? WHERE id=?",
            (utc_storage(_NOW), str(subject_id)),
        )
        connection.exec_driver_sql(
            "UPDATE authentication_grants SET consumed_at=? WHERE id=?",
            (utc_storage(_NOW), str(grant_id)),
        )
    try:
        async with factory() as uow:
            await uow.action_proposals.insert(candidate, now=candidate.created_at)
            with pytest.raises(PermissionError, match="action_execution_claim_authority_mismatch"):
                await uow.action_execution_claims.claim(
                    proposal_id=candidate.proposal_id,
                    grant_id=grant_id,
                    provider_name="cloud_provider",
                    now=_NOW,
                )
            count = await uow.run_sync(
                lambda tx: tx.exec_driver_sql(
                    "SELECT count(*) FROM action_execution_claims"
                ).scalar_one()
            )
            assert count == 0
            await uow.rollback()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_action_execution_claim_rejects_consumed_grant_after_original_expiry(
    migrated_sqlcipher_engine,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    household_id, subject_id, session_id = _seed_authority(engine)
    candidate = _persisted(household_id, subject_id, session_id)
    factory, authentication = _claim_factory(engine)
    grant = await _confirmed_grant(authentication, candidate)
    grant_id = grant.grant_id
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE authentication_grants SET expires_at=?,consumed_at=? WHERE id=?",
            (
                utc_storage(_NOW + timedelta(seconds=1)),
                utc_storage(_NOW + timedelta(seconds=2)),
                str(grant_id),
            ),
        )
    try:
        async with factory() as uow:
            await uow.action_proposals.insert(candidate, now=candidate.created_at)
            with pytest.raises(PermissionError, match="action_execution_claim_authority_mismatch"):
                await uow.action_execution_claims.claim(
                    proposal_id=candidate.proposal_id,
                    grant_id=grant_id,
                    provider_name="cloud_provider",
                    now=_NOW + timedelta(seconds=3),
                )
            count = await uow.run_sync(
                lambda tx: tx.exec_driver_sql(
                    "SELECT count(*) FROM action_execution_claims"
                ).scalar_one()
            )
            assert count == 0
            await uow.rollback()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_action_execution_claim_rejects_expired_pending_proposal(
    migrated_sqlcipher_engine,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    household_id, subject_id, session_id = _seed_authority(engine)
    candidate = _persisted(
        household_id,
        subject_id,
        session_id,
        created_at=_NOW - timedelta(minutes=10),
        expires_at=_NOW - timedelta(minutes=5),
    )
    factory, authentication = _claim_factory(engine)
    grant_id = await _confirmed_consumed_grant(factory, authentication, candidate)
    try:
        async with factory() as uow:
            await uow.action_proposals.insert(candidate, now=candidate.created_at)
            with pytest.raises(PermissionError, match="action_execution_claim_authority_mismatch"):
                await uow.action_execution_claims.claim(
                    proposal_id=candidate.proposal_id,
                    grant_id=grant_id,
                    provider_name="cloud_provider",
                    now=_NOW,
                )
            count = await uow.run_sync(
                lambda tx: tx.exec_driver_sql(
                    "SELECT count(*) FROM action_execution_claims"
                ).scalar_one()
            )
            assert count == 0
            await uow.rollback()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_action_execution_claim_rejects_non_exact_claim_authority_result_before_insert(
    migrated_sqlcipher_engine,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    household_id, subject_id, session_id = _seed_authority(engine)
    candidate = _persisted(household_id, subject_id, session_id)
    factory, authentication = _claim_factory_with_authority(
        engine,
        lambda _factory, _clock, _authentication: _NonExactClaimAuthorityResult(),
    )
    grant_id = await _confirmed_consumed_grant(factory, authentication, candidate)
    try:
        async with factory() as uow:
            await uow.action_proposals.insert(candidate, now=candidate.created_at)
            with pytest.raises(PermissionError, match="action_execution_claim_authority_mismatch"):
                await uow.action_execution_claims.claim(
                    proposal_id=candidate.proposal_id,
                    grant_id=grant_id,
                    provider_name="cloud_provider",
                    now=_NOW,
                )
            count = await uow.run_sync(
                lambda tx: tx.exec_driver_sql(
                    "SELECT count(*) FROM action_execution_claims"
                ).scalar_one()
            )
            assert count == 0
            await uow.rollback()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_action_execution_claim_transitions_are_authenticated_and_cas_guarded(
    migrated_sqlcipher_engine,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    household_id, subject_id, session_id = _seed_authority(engine)
    candidate = _persisted(household_id, subject_id, session_id)
    factory, authentication = _claim_factory(engine)
    grant_id = await _confirmed_consumed_grant(factory, authentication, candidate)
    try:
        async with factory() as uow:
            await uow.action_proposals.insert(candidate, now=candidate.created_at)
            claim, _created = await uow.action_execution_claims.claim(
                proposal_id=candidate.proposal_id,
                grant_id=grant_id,
                provider_name="cloud_provider",
                now=_NOW,
            )
            sent = await uow.action_execution_claims.mark_sent(
                claim.claim_id,
                _NOW + timedelta(seconds=1),
            )
            assert sent.state == "sent" and sent.sent_at == _NOW + timedelta(seconds=1)
            ambiguous, changed = await uow.action_execution_claims.mark_ambiguous_once(
                claim.claim_id,
                _NOW + timedelta(seconds=2),
            )
            assert changed is True and ambiguous.state == "ambiguous"
            same, changed_again = await uow.action_execution_claims.mark_ambiguous_once(
                claim.claim_id,
                _NOW + timedelta(seconds=3),
            )
            assert (same, changed_again) == (ambiguous, False)
            receipt = _receipt(candidate, occurred_at=_NOW + timedelta(seconds=2))
            await uow.action_receipts.add_or_get_exact(receipt)
            succeeded = await uow.action_execution_claims.mark_succeeded(
                claim.claim_id,
                receipt.receipt_id,
                _NOW + timedelta(seconds=3),
            )
            assert succeeded.state == "succeeded"
            assert succeeded.receipt_id == receipt.receipt_id
            await uow.commit()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_action_execution_claim_success_rejects_non_exact_receipt_authority_result(
    migrated_sqlcipher_engine,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    household_id, subject_id, session_id = _seed_authority(engine)
    candidate = _persisted(household_id, subject_id, session_id)

    def authority_factory(factory, clock, authentication):
        return _NonExactReceiptAuthorityResult(
            _proposal_authority_service(factory, clock, authentication)
        )

    factory, authentication = _claim_factory_with_authority(engine, authority_factory)
    grant_id = await _confirmed_consumed_grant(factory, authentication, candidate)
    receipt = _receipt(candidate, occurred_at=_NOW + timedelta(seconds=2))
    try:
        async with factory() as uow:
            await uow.action_proposals.insert(candidate, now=candidate.created_at)
            claim, _created = await uow.action_execution_claims.claim(
                proposal_id=candidate.proposal_id,
                grant_id=grant_id,
                provider_name="cloud_provider",
                now=_NOW,
            )
            await uow.action_execution_claims.mark_sent(
                claim.claim_id,
                _NOW + timedelta(seconds=1),
            )
            await uow.action_receipts.add_or_get_exact(receipt)
            with pytest.raises(PermissionError, match="action_execution_claim_receipt_mismatch"):
                await uow.action_execution_claims.mark_succeeded(
                    claim.claim_id,
                    receipt.receipt_id,
                    _NOW + timedelta(seconds=3),
                )
            stored = await uow.action_execution_claims.lock(claim.claim_id)
            assert stored.state == "sent"
            assert stored.receipt_id is None
            await uow.rollback()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("receipt_time", "completion_time"),
    (
        (_NOW, _NOW + timedelta(seconds=3)),
        (_NOW + timedelta(seconds=4), _NOW + timedelta(seconds=3)),
    ),
)
async def test_action_execution_claim_success_rejects_receipt_time_outside_claim_boundary(
    migrated_sqlcipher_engine,
    receipt_time: datetime,
    completion_time: datetime,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    household_id, subject_id, session_id = _seed_authority(engine)
    candidate = _persisted(household_id, subject_id, session_id)
    factory, authentication = _claim_factory(engine)
    grant_id = await _confirmed_consumed_grant(factory, authentication, candidate)
    receipt = _receipt(candidate, occurred_at=receipt_time)
    try:
        async with factory() as uow:
            await uow.action_proposals.insert(candidate, now=candidate.created_at)
            claim, _created = await uow.action_execution_claims.claim(
                proposal_id=candidate.proposal_id,
                grant_id=grant_id,
                provider_name="cloud_provider",
                now=_NOW,
            )
            await uow.action_execution_claims.mark_sent(
                claim.claim_id,
                _NOW + timedelta(seconds=1),
            )
            await uow.action_receipts.add_or_get_exact(receipt)
            with pytest.raises(PermissionError, match="action_execution_claim_receipt_mismatch"):
                await uow.action_execution_claims.mark_succeeded(
                    claim.claim_id,
                    receipt.receipt_id,
                    completion_time,
                )
            stored = await uow.action_execution_claims.lock(claim.claim_id)
            assert stored.state == "sent"
            assert stored.receipt_id is None
            await uow.rollback()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_action_execution_claim_success_rejects_tampered_receipt_before_transition(
    migrated_sqlcipher_engine,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    household_id, subject_id, session_id = _seed_authority(engine)
    candidate = _persisted(household_id, subject_id, session_id)
    factory, authentication = _claim_factory(engine)
    grant_id = await _confirmed_consumed_grant(factory, authentication, candidate)
    receipt = _receipt(candidate, occurred_at=_NOW + timedelta(seconds=2))
    try:
        async with factory() as uow:
            await uow.action_proposals.insert(candidate, now=candidate.created_at)
            claim, _created = await uow.action_execution_claims.claim(
                proposal_id=candidate.proposal_id,
                grant_id=grant_id,
                provider_name="cloud_provider",
                now=_NOW,
            )
            await uow.action_execution_claims.mark_sent(
                claim.claim_id,
                _NOW + timedelta(seconds=1),
            )
            await uow.action_receipts.add_or_get_exact(receipt)
            await uow.commit()
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE action_receipts SET reason_code='tampered' WHERE id=?",
                (str(receipt.receipt_id),),
            )
        async with factory() as uow:
            with pytest.raises(PermissionError, match="action_receipt_authentication_failed"):
                await uow.action_execution_claims.mark_succeeded(
                    claim.claim_id,
                    receipt.receipt_id,
                    _NOW + timedelta(seconds=2),
                )
            stored = await uow.action_execution_claims.lock(claim.claim_id)
            assert stored.state == "sent"
            assert stored.receipt_id is None
            await uow.rollback()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_action_execution_claim_repository_rejects_tampered_state(
    migrated_sqlcipher_engine,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    household_id, subject_id, session_id = _seed_authority(engine)
    candidate = _persisted(household_id, subject_id, session_id)
    factory, authentication = _claim_factory(engine)
    grant_id = await _confirmed_consumed_grant(factory, authentication, candidate)
    try:
        async with factory() as uow:
            await uow.action_proposals.insert(candidate, now=candidate.created_at)
            claim, _created = await uow.action_execution_claims.claim(
                proposal_id=candidate.proposal_id,
                grant_id=grant_id,
                provider_name="cloud_provider",
                now=_NOW,
            )
            await uow.commit()
        with engine.begin() as connection:
            connection.exec_driver_sql("PRAGMA ignore_check_constraints=ON")
            connection.exec_driver_sql(
                "UPDATE action_execution_claims SET provider_name='substituted' WHERE id=?",
                (str(claim.claim_id),),
            )
        async with factory() as uow:
            with pytest.raises(
                PermissionError,
                match="action_execution_claim_authentication_failed",
            ):
                await uow.action_execution_claims.lock(claim.claim_id)
            await uow.rollback()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("sent_first", "expected_state"),
    ((False, "cancelled_subject_revoked"), (True, "settled_subject_revoked")),
)
async def test_action_execution_claim_subject_revocation_preserves_send_boundary(
    migrated_sqlcipher_engine,
    sent_first: bool,
    expected_state: str,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    household_id, subject_id, session_id = _seed_authority(engine)
    candidate = _persisted(household_id, subject_id, session_id)
    factory, authentication = _claim_factory(engine)
    grant_id = await _confirmed_consumed_grant(factory, authentication, candidate)
    try:
        async with factory() as uow:
            await uow.action_proposals.insert(candidate, now=candidate.created_at)
            claim, _created = await uow.action_execution_claims.claim(
                proposal_id=candidate.proposal_id,
                grant_id=grant_id,
                provider_name="cloud_provider",
                now=_NOW,
            )
            if sent_first:
                await uow.action_execution_claims.mark_sent(
                    claim.claim_id,
                    _NOW + timedelta(seconds=1),
                )
            disposed = await uow.action_execution_claims.dispose_subject_revoked(
                claim.claim_id,
                _NOW + timedelta(seconds=2),
            )
            assert disposed.state == expected_state
            assert (disposed.sent_at is not None) is sent_first
            assert disposed.finished_at == _NOW + timedelta(seconds=2)
            await uow.commit()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_action_authority_handler_disposes_only_revoked_subject_generation_claims(
    migrated_sqlcipher_engine,
    clock,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    clock.advance(days=8, seconds=12 * 60 * 60)
    assert clock.now() == _NOW
    household_id, subject_id, session_id = _seed_authority(engine)
    other_household_id, other_subject_id, other_session_id = _seed_authority(engine)
    selected_pending = _persisted(household_id, subject_id, session_id)
    selected_sent = _persisted(household_id, subject_id, session_id)
    future_generation = _persisted(household_id, subject_id, session_id)
    unrelated_subject = _persisted(other_household_id, other_subject_id, other_session_id)
    candidates = (
        selected_pending,
        selected_sent,
        future_generation,
        unrelated_subject,
    )
    factory, authentication = _claim_factory(engine)
    try:
        grant_ids = {
            candidate.proposal_id: await _confirmed_consumed_grant(
                factory,
                authentication,
                candidate,
            )
            for candidate in candidates
        }
        async with factory() as uow:
            for candidate in candidates:
                await uow.action_proposals.insert(candidate, now=candidate.created_at)
            pending_claim, _ = await uow.action_execution_claims.claim(
                proposal_id=selected_pending.proposal_id,
                grant_id=grant_ids[selected_pending.proposal_id],
                provider_name="cloud_provider",
                now=_NOW,
            )
            sent_claim, _ = await uow.action_execution_claims.claim(
                proposal_id=selected_sent.proposal_id,
                grant_id=grant_ids[selected_sent.proposal_id],
                provider_name="cloud_provider",
                now=_NOW,
            )
            future_claim, _ = await uow.action_execution_claims.claim(
                proposal_id=future_generation.proposal_id,
                grant_id=grant_ids[future_generation.proposal_id],
                provider_name="cloud_provider",
                now=_NOW,
            )
            unrelated_claim, _ = await uow.action_execution_claims.claim(
                proposal_id=unrelated_subject.proposal_id,
                grant_id=grant_ids[unrelated_subject.proposal_id],
                provider_name="cloud_provider",
                now=_NOW,
            )
            await uow.action_execution_claims.mark_sent(
                sent_claim.claim_id,
                _NOW + timedelta(seconds=1),
            )
            changed = await uow.run_sync(
                lambda tx: (
                    tx.exec_driver_sql(
                        "UPDATE action_proposals SET subject_authority_generation=? WHERE id=?",
                        (8, str(future_generation.proposal_id)),
                    ).rowcount
                )
            )
            assert changed == 1
            await uow.commit()
        clock.advance(seconds=2)
        identity_factory = cast(IdentityUnitOfWorkFactory, factory)
        revocation_outbox = SubjectRevocationOutboxRepository(identity_factory)
        revocation_effects = SubjectRevocationEffectRepository(identity_factory)
        handler = ActionAuthorityRevocationHandler(
            revocation_effects,
            LeaseHeartbeatRunner(clock),
            identity_factory,
        )
        async with factory() as uow:
            event = await revocation_outbox.enqueue_in_uow(
                uow,
                event_key=f"subject-revoked-{subject_id}",
                subject_id=subject_id,
                new_authority_generation=8,
                occurred_at=clock.now(),
            )
            await uow.commit()
        assert event is not None
        idempotency_key = uuid5(event.id, "action_authorities")

        disposition = await handler.reconcile_started_once(
            event_id=event.id,
            subject_id=subject_id,
            through_generation=7,
            idempotency_key=idempotency_key,
            lease_owner=uuid5(event.id, "lease-owner"),
            now=clock.now(),
        )

        assert disposition == "conservatively_settled"
        with engine.connect() as connection:
            rows = connection.exec_driver_sql(
                "SELECT id,proposal_id,state,finished_at FROM action_execution_claims "
                "WHERE id IN (?,?,?,?)",
                (
                    str(pending_claim.claim_id),
                    str(sent_claim.claim_id),
                    str(future_claim.claim_id),
                    str(unrelated_claim.claim_id),
                ),
            ).all()
        states = {UUID(str(row[0])): (UUID(str(row[1])), str(row[2]), row[3]) for row in rows}
        assert states[pending_claim.claim_id] == (
            selected_pending.proposal_id,
            "cancelled_subject_revoked",
            utc_storage(clock.now()),
        )
        assert states[sent_claim.claim_id] == (
            selected_sent.proposal_id,
            "settled_subject_revoked",
            utc_storage(clock.now()),
        )
        assert states[future_claim.claim_id] == (
            future_generation.proposal_id,
            "pending",
            None,
        )
        assert states[unrelated_claim.claim_id] == (
            unrelated_subject.proposal_id,
            "pending",
            None,
        )
        replayed = await handler._apply(
            event.id,
            subject_id,
            7,
            idempotency_key,
        )
        assert replayed.disposition == "conservatively_settled"
        completed = await revocation_effects.completed(idempotency_key)
        assert completed is not None
        assert completed.disposition == "conservatively_settled"
    finally:
        await factory.aclose()
