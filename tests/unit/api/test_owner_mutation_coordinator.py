from __future__ import annotations

import asyncio
import base64
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import UTC, datetime, timedelta, timezone
from typing import cast
from uuid import UUID

import pytest
from tuntun_contracts.actions import (
    ActionBinding,
    ActionReceipt,
    TimerCreateActionDraft,
    ValidatedActionProposal,
)
from tuntun_contracts.base import Commitment
from tuntun_contracts.memory import ProposalContext
from tuntun_contracts.policy import AdminSessionPrincipal
from tuntun_core.api.mutations import (
    MappedOwnerMutation,
    MutationCoordinator,
    OwnerMutationLocks,
    PreparedMutation,
)
from tuntun_core.api.owner_auth import OwnerRequestContext
from tuntun_core.services.actions.executor import PreparedExternalExecution
from tuntun_core.services.actions.proposals import StagedActionProposal
from tuntun_core.services.auth.persistence import (
    EncryptedPreparedMutationDisplay,
    PreparedMutationRecord,
)

_NOW = datetime(2026, 9, 5, 12, 0, tzinfo=UTC)


def _uuid(value: int) -> UUID:
    return UUID(f"00000000-0000-0000-0000-{value:012d}")


def _commitment(value: str = "A") -> Commitment:
    return Commitment(
        algorithm="HMAC-SHA-256",
        key_id="owner-intent-v1",
        value_b64=base64.b64encode(value.encode("ascii") * 32).decode("ascii"),
    )


def _context() -> OwnerRequestContext:
    return OwnerRequestContext(
        principal=AdminSessionPrincipal(
            admin_session_id=_uuid(1),
            household_id=_uuid(2),
            subject_id=_uuid(3),
            owner_generation=4,
            profile_version=5,
            session_version=6,
            access_mode="loopback",
            authenticated_at=_NOW - timedelta(minutes=1),
            idle_expires_at=_NOW + timedelta(minutes=10),
            absolute_expires_at=_NOW + timedelta(hours=1),
        )
    )


def _staged(context: OwnerRequestContext, idempotency_key: UUID) -> StagedActionProposal:
    proposal_id = _uuid(10)
    timer_id = _uuid(11)
    parameter_commitment = _commitment("B")
    draft = TimerCreateActionDraft(
        proposal_id=proposal_id,
        schema_version="1.0",
        action_name="timer.create",
        resource_type="timer",
        resource_id=timer_id,
        parameters_commitment=parameter_commitment,
        uncertainty_micros=0,
        expires_at=_NOW + timedelta(minutes=4),
        idempotency_key=idempotency_key,
        duration_seconds=60,
        label="tea",
    )
    proposal_context = ProposalContext(
        household_id=context.principal.household_id,
        subject_id=context.principal.subject_id,
        actor_subject_id=context.principal.subject_id,
        session_id=context.principal.admin_session_id,
        turn_id=_uuid(12),
    )
    validated = ValidatedActionProposal(
        draft=draft,
        binding=ActionBinding(
            household_id=proposal_context.household_id,
            proposal_id=proposal_id,
            turn_id=proposal_context.turn_id,
            idempotency_key=idempotency_key,
            action_name="timer.create",
            resource_type="timer",
            resource_id=timer_id,
            parameter_commitment=parameter_commitment,
            policy_version="phase1-v1",
            session_id=proposal_context.session_id,
            subject_id=proposal_context.subject_id,
        ),
        resource_scope=f"timer:{timer_id}",
        required_assurance="confirmed",
    )
    return StagedActionProposal(
        validated=validated,
        origin="admin",
        provenance_receipt_id=_uuid(13),
        subject_authority_generation=1,
        status="pending",
        execution_receipt_id=None,
        created_at=_NOW,
        expires_at=draft.expires_at,
    )


class _Clock:
    def now(self) -> datetime:
        return _NOW


class _FixedClock:
    def __init__(self, now: datetime) -> None:
        self._now = now

    def now(self) -> datetime:
        return self._now


class _OffsetClock:
    def now(self) -> datetime:
        return _NOW.astimezone(timezone(timedelta(hours=8)))


class _Ids:
    def uuid4(self) -> UUID:
        return _uuid(20)


class _Authority:
    def __init__(self) -> None:
        self.calls: list[tuple[object, OwnerRequestContext, datetime]] = []

    async def require_current_in_uow(
        self,
        uow: object,
        context: OwnerRequestContext,
        now: datetime,
    ) -> OwnerRequestContext:
        self.calls.append((uow, context, now))
        return context


class _RejectingAuthority(_Authority):
    async def require_current_in_uow(
        self,
        uow: object,
        context: OwnerRequestContext,
        now: datetime,
    ) -> OwnerRequestContext:
        self.calls.append((uow, context, now))
        raise PermissionError("owner_session_not_current")


class _Locks:
    def __init__(self) -> None:
        self.active = False
        self.calls: list[tuple[UUID, UUID]] = []

    @asynccontextmanager
    async def for_scope(
        self,
        admin_session_id: UUID,
        idempotency_key: UUID,
    ) -> AsyncIterator[None]:
        assert not self.active
        self.calls.append((admin_session_id, idempotency_key))
        self.active = True
        try:
            yield
        finally:
            self.active = False


class _LockCheckingAuthority(_Authority):
    def __init__(self, locks: _Locks) -> None:
        super().__init__()
        self._locks = locks

    async def require_current_in_uow(
        self,
        uow: object,
        context: OwnerRequestContext,
        now: datetime,
    ) -> OwnerRequestContext:
        assert self._locks.active
        return await super().require_current_in_uow(uow, context, now)


class _Mapper:
    async def review_in_uow(self, uow, context, intent, action):
        return None

    def __init__(self, mapped: MappedOwnerMutation) -> None:
        self.mapped = mapped
        self.intent_calls: list[tuple[OwnerRequestContext, UUID, object]] = []
        self.calls: list[tuple[object, OwnerRequestContext, object, UUID]] = []

    def intent_commitment(
        self,
        context: OwnerRequestContext,
        idempotency_key: UUID,
        intent: object,
    ) -> Commitment:
        self.intent_calls.append((context, idempotency_key, intent))
        return self.mapped.intent_commitment

    async def map_in_uow(
        self,
        uow: object,
        context: OwnerRequestContext,
        intent: object,
        idempotency_key: UUID,
    ) -> MappedOwnerMutation:
        self.calls.append((uow, context, intent, idempotency_key))
        return self.mapped


class _Proposals:
    def __init__(self, staged: StagedActionProposal) -> None:
        self.staged = staged
        self.stage_calls: list[tuple[object, object, ProposalContext]] = []
        self.reload_calls: list[tuple[object, UUID]] = []

    async def stage_in_uow(
        self,
        uow: object,
        draft: object,
        context: ProposalContext,
    ) -> StagedActionProposal:
        self.stage_calls.append((uow, draft, context))
        return self.staged

    async def reload_validated_in_uow(
        self,
        uow: object,
        proposal_id: UUID,
    ) -> StagedActionProposal:
        self.reload_calls.append((uow, proposal_id))
        return self.staged


class _PreparedStore:
    def __init__(self, existing: PreparedMutationRecord | None = None) -> None:
        self.existing = existing
        self.lock_calls: list[tuple[UUID, UUID, datetime]] = []
        self.inserted: list[PreparedMutationRecord] = []
        self.external_pending: list[tuple[UUID, UUID, UUID, str, datetime]] = []
        self.executed: list[tuple[UUID, UUID, UUID, datetime, datetime]] = []

    async def lock_by_scope(
        self,
        admin_session_id: UUID,
        idempotency_key: UUID,
        *,
        now: datetime,
    ) -> PreparedMutationRecord:
        self.lock_calls.append((admin_session_id, idempotency_key, now))
        if self.existing is None:
            raise KeyError("missing")
        return self.existing

    async def lock_for_execution_by_scope(
        self,
        admin_session_id: UUID,
        idempotency_key: UUID,
        *,
        now: datetime,
    ) -> PreparedMutationRecord:
        self.lock_calls.append((admin_session_id, idempotency_key, now))
        if self.existing is None:
            raise KeyError("missing")
        if (
            self.existing.state not in {"external_pending", "executed"}
            and now >= self.existing.expires_at
        ):
            raise PermissionError("prepared_mutation_expired")
        return self.existing

    async def insert_once_in_uow(
        self,
        record: PreparedMutationRecord,
        *,
        now: datetime,
    ) -> PreparedMutationRecord:
        assert now == _NOW
        self.inserted.append(record)
        return record

    async def mark_external_pending_in_uow(
        self,
        prepared_mutation_id: UUID,
        grant_id: UUID,
        claim_id: UUID,
        provider_name: str,
        *,
        now: datetime,
    ) -> PreparedMutationRecord:
        self.external_pending.append((prepared_mutation_id, grant_id, claim_id, provider_name, now))
        assert self.existing is not None
        self.existing = replace(
            self.existing,
            state="external_pending",
            grant_id=grant_id,
            claim_id=claim_id,
            provider_name=provider_name,
        )
        return self.existing

    async def mark_executed_in_uow(
        self,
        prepared_mutation_id: UUID,
        grant_id: UUID,
        receipt_id: UUID,
        executed_at: datetime,
        *,
        now: datetime,
    ) -> PreparedMutationRecord:
        self.executed.append((prepared_mutation_id, grant_id, receipt_id, executed_at, now))
        assert self.existing is not None
        self.existing = replace(
            self.existing,
            state="executed",
            grant_id=grant_id,
            receipt_id=receipt_id,
            executed_at=executed_at,
        )
        return self.existing


class _WrongExecutedTransitionStore(_PreparedStore):
    async def mark_executed_in_uow(
        self,
        prepared_mutation_id: UUID,
        grant_id: UUID,
        receipt_id: UUID,
        executed_at: datetime,
        *,
        now: datetime,
    ) -> PreparedMutationRecord:
        result = await super().mark_executed_in_uow(
            prepared_mutation_id,
            grant_id,
            receipt_id,
            executed_at,
            now=now,
        )
        return replace(result, id=_uuid(999))


class _WrongExternalTransitionStore(_PreparedStore):
    async def mark_external_pending_in_uow(
        self,
        prepared_mutation_id: UUID,
        grant_id: UUID,
        claim_id: UUID,
        provider_name: str,
        *,
        now: datetime,
    ) -> PreparedMutationRecord:
        result = await super().mark_external_pending_in_uow(
            prepared_mutation_id,
            grant_id,
            claim_id,
            provider_name,
            now=now,
        )
        return replace(result, proposal_id=_uuid(999))


class _DisplayCipher:
    envelope = EncryptedPreparedMutationDisplay(
        ciphertext=b"c" * 32,
        nonce=b"n" * 24,
        wrapped_dek=b"w" * 48,
        root_key_id="owner-display-v1",
    )

    def seal(
        self,
        display_text: str,
        *,
        prepared_mutation_id: UUID,
        proposal_id: UUID,
        admin_session_id: UUID,
    ) -> EncryptedPreparedMutationDisplay:
        assert display_text == "Create a 60-second tea timer"
        assert prepared_mutation_id == _uuid(20)
        assert proposal_id == _uuid(10)
        assert admin_session_id == _uuid(1)
        return self.envelope

    def open(
        self,
        envelope: EncryptedPreparedMutationDisplay,
        *,
        prepared_mutation_id: UUID,
        proposal_id: UUID,
        admin_session_id: UUID,
    ) -> str:
        assert envelope is self.envelope
        assert prepared_mutation_id == _uuid(20)
        assert proposal_id == _uuid(10)
        assert admin_session_id == _uuid(1)
        return "Create a 60-second tea timer"


class _Actions:
    def __init__(
        self,
        result: object | None = None,
        *,
        complete_result: object | None = None,
        events: list[str] | None = None,
    ) -> None:
        self.result = result
        self.complete_result = complete_result
        self.events = events
        self.execute_calls: list[tuple[object, UUID, UUID]] = []
        self.complete_calls: list[UUID] = []
        self.require_calls: list[
            tuple[object, UUID, UUID, UUID | None, str | None, ActionReceipt]
        ] = []

    async def execute_in_uow(
        self,
        uow: object,
        proposal_id: UUID,
        grant_id: UUID,
    ) -> object:
        self.execute_calls.append((uow, proposal_id, grant_id))
        if self.result is None:
            raise AssertionError((uow, proposal_id, grant_id))
        return self.result

    async def complete_post_commit(self, claim_id: UUID) -> object:
        self.complete_calls.append(claim_id)
        if self.events is not None:
            self.events.append("complete")
        if self.complete_result is None:
            raise AssertionError(claim_id)
        return self.complete_result

    async def require_durable_acceptance_in_uow(
        self,
        uow: object,
        *,
        proposal_id: UUID,
        grant_id: UUID,
        claim_id: UUID | None,
        provider_name: str | None,
        receipt: ActionReceipt,
    ) -> None:
        self.require_calls.append((uow, proposal_id, grant_id, claim_id, provider_name, receipt))


class _Receipts:
    def __init__(self, receipt: ActionReceipt | None = None) -> None:
        self.receipt = receipt
        self.calls: list[UUID] = []

    async def get_by_proposal(self, proposal_id: UUID) -> ActionReceipt:
        self.calls.append(proposal_id)
        if self.receipt is None:
            raise KeyError(proposal_id)
        return self.receipt

    async def get_optional_by_proposal(self, proposal_id: UUID) -> ActionReceipt | None:
        self.calls.append(proposal_id)
        return self.receipt


class _Uow:
    def __init__(
        self,
        prepared: _PreparedStore,
        receipts: _Receipts | None = None,
        *,
        label: str = "uow",
        events: list[str] | None = None,
    ) -> None:
        self.prepared_mutations = prepared
        self.action_receipts = receipts if receipts is not None else _Receipts()
        self.label = label
        self.events = events
        self.commit_count = 0

    async def commit(self) -> None:
        self.commit_count += 1
        if self.events is not None:
            self.events.append(f"commit:{self.label}")


class _UowFactory:
    def __init__(self, *uows: _Uow) -> None:
        self.uows = uows
        self.open_count = 0

    @asynccontextmanager
    async def open(self) -> AsyncIterator[_Uow]:
        if self.open_count >= len(self.uows):
            raise AssertionError("unexpected owner mutation unit of work")
        uow = self.uows[self.open_count]
        self.open_count += 1
        yield uow


def _mapped(context: OwnerRequestContext, staged: StagedActionProposal) -> MappedOwnerMutation:
    return MappedOwnerMutation(
        draft=staged.validated.draft,
        context=ProposalContext(
            household_id=context.principal.household_id,
            subject_id=context.principal.subject_id,
            actor_subject_id=context.principal.subject_id,
            session_id=context.principal.admin_session_id,
            turn_id=staged.validated.binding.turn_id,
        ),
        resource_scope=staged.validated.resource_scope,
        intent_commitment=_commitment(),
        display_text="Create a 60-second tea timer",
    )


def _record(
    context: OwnerRequestContext,
    staged: StagedActionProposal,
    idempotency_key: UUID,
) -> PreparedMutationRecord:
    principal = context.principal
    return PreparedMutationRecord(
        id=_uuid(20),
        admin_session_id=principal.admin_session_id,
        proposal_id=staged.proposal_id,
        idempotency_key=idempotency_key,
        owner_generation=principal.owner_generation,
        profile_version=principal.profile_version,
        session_version=principal.session_version,
        access_mode="loopback",
        lan_origin_generation=None,
        intent_commitment=_commitment(),
        encrypted_display=_DisplayCipher.envelope,
        state="open",
        grant_id=None,
        claim_id=None,
        provider_name=None,
        receipt_id=None,
        created_at=_NOW,
        expires_at=staged.expires_at,
        executed_at=None,
    )


def _receipt(staged: StagedActionProposal) -> ActionReceipt:
    validated = staged.validated
    return ActionReceipt(
        receipt_id=_uuid(30),
        proposal_id=validated.draft.proposal_id,
        household_id=validated.binding.household_id,
        action_name=validated.draft.action_name,
        resource_scope=validated.resource_scope,
        resource_id=validated.draft.resource_id,
        idempotency_key=validated.draft.idempotency_key,
        outcome="executed",
        reason_code="ok",
        occurred_at=_NOW,
    )


@pytest.mark.asyncio
async def test_prepare_stages_and_persists_authority_bound_mutation_atomically() -> None:
    context = _context()
    idempotency_key = _uuid(14)
    staged = _staged(context, idempotency_key)
    mapped = _mapped(context, staged)
    mapper = _Mapper(mapped)
    proposals = _Proposals(staged)
    prepared_store = _PreparedStore()
    uow = _Uow(prepared_store)
    authority = _Authority()
    intent = object()
    coordinator = MutationCoordinator(
        proposals=proposals,
        prepared_display=_DisplayCipher(),
        mapper=mapper,
        authority=authority,
        clock=_Clock(),
        ids=_Ids(),
        uow_factory=_UowFactory(uow),
        actions=cast(object, _Actions()),
    )

    prepared = await coordinator.prepare(context, intent, idempotency_key)

    assert type(prepared) is PreparedMutation
    assert prepared.id == _uuid(20)
    assert prepared.proposal == staged.validated
    assert prepared.display_text == "Create a 60-second tea timer"
    assert prepared.expires_at == staged.expires_at
    assert authority.calls == [(uow, context, _NOW), (uow, context, _NOW)]
    assert mapper.calls == [(uow, context, intent, idempotency_key)]
    assert proposals.stage_calls == [(uow, mapped.draft, mapped.context)]
    assert uow.commit_count == 1
    assert len(prepared_store.inserted) == 1
    row = prepared_store.inserted[0]
    assert row == PreparedMutationRecord(
        id=_uuid(20),
        admin_session_id=context.principal.admin_session_id,
        proposal_id=staged.proposal_id,
        idempotency_key=idempotency_key,
        owner_generation=context.principal.owner_generation,
        profile_version=context.principal.profile_version,
        session_version=context.principal.session_version,
        access_mode="loopback",
        lan_origin_generation=None,
        intent_commitment=mapped.intent_commitment,
        encrypted_display=_DisplayCipher.envelope,
        state="open",
        grant_id=None,
        claim_id=None,
        provider_name=None,
        receipt_id=None,
        created_at=_NOW,
        expires_at=staged.expires_at,
        executed_at=None,
    )


@pytest.mark.asyncio
async def test_prepare_samples_fresh_time_at_prepared_insert(monkeypatch) -> None:
    context = _context()
    idempotency_key = _uuid(14)
    staged = _staged(context, idempotency_key)
    proposals = _Proposals(staged)
    prepared_store = _PreparedStore()
    uow = _Uow(prepared_store)
    authority = _Authority()
    clock = _FixedClock(_NOW)
    original_stage = proposals.stage_in_uow
    observed = []

    async def stage(*args):
        result = await original_stage(*args)
        clock._now += timedelta(seconds=1)
        return result

    async def insert(record, *, now):
        observed.append((record.created_at, now))
        prepared_store.inserted.append(record)
        return record

    monkeypatch.setattr(proposals, "stage_in_uow", stage)
    monkeypatch.setattr(prepared_store, "insert_once_in_uow", insert)
    coordinator = MutationCoordinator(
        proposals=proposals,
        prepared_display=_DisplayCipher(),
        mapper=_Mapper(_mapped(context, staged)),
        authority=authority,
        clock=clock,
        ids=_Ids(),
        uow_factory=_UowFactory(uow),
        actions=cast(object, _Actions()),
    )
    await coordinator.prepare(context, object(), idempotency_key)

    assert observed == [(_NOW, _NOW + timedelta(seconds=1))]
    assert authority.calls == [(uow, context, _NOW), (uow, context, clock.now())]
    assert uow.commit_count == 1


@pytest.mark.asyncio
async def test_prepare_retry_returns_existing_without_regenerating_authority() -> None:
    context = _context()
    idempotency_key = _uuid(14)
    staged = _staged(context, idempotency_key)
    existing = _record(context, staged, idempotency_key)
    mapper = _Mapper(_mapped(context, staged))
    proposals = _Proposals(staged)
    prepared_store = _PreparedStore(existing)
    uow = _Uow(prepared_store)
    authority = _Authority()
    intent = object()
    coordinator = MutationCoordinator(
        proposals=proposals,
        prepared_display=_DisplayCipher(),
        mapper=mapper,
        authority=authority,
        clock=_Clock(),
        ids=_Ids(),
        uow_factory=_UowFactory(uow),
        actions=cast(object, _Actions()),
    )

    prepared = await coordinator.prepare(context, intent, idempotency_key)

    assert prepared == PreparedMutation(
        id=existing.id,
        proposal=staged.validated,
        display_text="Create a 60-second tea timer",
        expires_at=existing.expires_at,
    )
    assert authority.calls == [(uow, context, _NOW), (uow, context, _NOW)]
    assert mapper.intent_calls == [(context, idempotency_key, intent)]
    assert mapper.calls == []
    assert proposals.stage_calls == []
    assert proposals.reload_calls == [(uow, staged.proposal_id)]
    assert prepared_store.inserted == []
    assert uow.commit_count == 1


@pytest.mark.asyncio
async def test_prepare_serializes_the_session_idempotency_scope() -> None:
    context = _context()
    idempotency_key = _uuid(14)
    staged = _staged(context, idempotency_key)
    prepared_store = _PreparedStore()
    uow = _Uow(prepared_store)
    locks = _Locks()
    coordinator = MutationCoordinator(
        proposals=_Proposals(staged),
        prepared_display=_DisplayCipher(),
        mapper=_Mapper(_mapped(context, staged)),
        authority=_LockCheckingAuthority(locks),
        clock=_Clock(),
        ids=_Ids(),
        uow_factory=_UowFactory(uow),
        actions=cast(object, _Actions()),
        execution_locks=locks,
    )

    await coordinator.prepare(context, object(), idempotency_key)

    assert locks.calls == [(context.principal.admin_session_id, idempotency_key)]
    assert not locks.active


@pytest.mark.asyncio
async def test_prepare_accepts_the_validator_exact_value_copy_of_the_mapped_draft() -> None:
    context = _context()
    idempotency_key = _uuid(14)
    staged = _staged(context, idempotency_key)
    mapped = _mapped(context, staged)
    validated_draft = type(mapped.draft).model_validate(mapped.draft.model_dump(mode="python"))
    assert validated_draft == mapped.draft
    assert validated_draft is not mapped.draft
    validated = ValidatedActionProposal(
        draft=validated_draft,
        binding=staged.validated.binding,
        resource_scope=staged.validated.resource_scope,
        required_assurance=staged.validated.required_assurance,
    )
    copied_staged = replace(staged, validated=validated)
    prepared_store = _PreparedStore()
    coordinator = MutationCoordinator(
        proposals=_Proposals(copied_staged),
        prepared_display=_DisplayCipher(),
        mapper=_Mapper(mapped),
        authority=_Authority(),
        clock=_Clock(),
        ids=_Ids(),
        uow_factory=_UowFactory(_Uow(prepared_store)),
        actions=cast(object, _Actions()),
    )

    prepared = await coordinator.prepare(context, object(), idempotency_key)

    assert prepared.proposal.draft is validated_draft
    assert len(prepared_store.inserted) == 1


@pytest.mark.asyncio
async def test_prepare_rejects_non_utc_clock_before_opening_storage() -> None:
    context = _context()
    idempotency_key = _uuid(14)
    staged = _staged(context, idempotency_key)
    uow_factory = _UowFactory(_Uow(_PreparedStore()))
    coordinator = MutationCoordinator(
        proposals=_Proposals(staged),
        prepared_display=_DisplayCipher(),
        mapper=_Mapper(_mapped(context, staged)),
        authority=_Authority(),
        clock=_OffsetClock(),
        ids=_Ids(),
        uow_factory=uow_factory,
        actions=cast(object, _Actions()),
    )

    with pytest.raises(TypeError, match="UTC"):
        await coordinator.prepare(context, object(), idempotency_key)

    assert uow_factory.open_count == 0


@pytest.mark.asyncio
async def test_execute_database_local_rechecks_authority_and_marks_prepared_atomically() -> None:
    context = _context()
    idempotency_key = _uuid(14)
    grant_id = _uuid(21)
    staged = _staged(context, idempotency_key)
    existing = _record(context, staged, idempotency_key)
    receipt = _receipt(staged)
    mapper = _Mapper(_mapped(context, staged))
    proposals = _Proposals(staged)
    prepared_store = _PreparedStore(existing)
    uow = _Uow(prepared_store)
    authority = _Authority()
    actions = _Actions(receipt)
    intent = object()
    coordinator = MutationCoordinator(
        proposals=proposals,
        prepared_display=_DisplayCipher(),
        mapper=mapper,
        authority=authority,
        clock=_Clock(),
        ids=_Ids(),
        uow_factory=_UowFactory(uow),
        actions=cast(object, actions),
    )

    result = await coordinator.execute(context, intent, idempotency_key, grant_id)

    assert result == receipt
    assert authority.calls == [
        (uow, context, _NOW),
        (uow, context, _NOW),
        (uow, context, _NOW),
    ]
    assert mapper.intent_calls == [(context, idempotency_key, intent)]
    assert mapper.calls == []
    assert actions.execute_calls == [(uow, staged.proposal_id, grant_id)]
    assert actions.complete_calls == []
    assert prepared_store.executed == [
        (existing.id, grant_id, receipt.receipt_id, receipt.occurred_at, _NOW)
    ]
    assert uow.commit_count == 1


@pytest.mark.asyncio
async def test_execute_external_commits_claim_before_completion_then_finalizes_prepared() -> None:
    context = _context()
    idempotency_key = _uuid(14)
    grant_id = _uuid(21)
    claim_id = _uuid(22)
    staged = _staged(context, idempotency_key)
    existing = _record(context, staged, idempotency_key)
    receipt = _receipt(staged)
    prepared_store = _PreparedStore(existing)
    events: list[str] = []
    first_uow = _Uow(prepared_store, label="prepare", events=events)
    finalize_uow = _Uow(
        prepared_store,
        _Receipts(receipt),
        label="finalize",
        events=events,
    )
    uow_factory = _UowFactory(first_uow, finalize_uow)
    authority = _Authority()
    actions = _Actions(
        PreparedExternalExecution(
            claim_id=claim_id,
            proposal_id=staged.proposal_id,
            provider_name="phase1-external",
            claim_created=True,
        ),
        complete_result=receipt,
        events=events,
    )
    mapper = _Mapper(_mapped(context, staged))
    proposals = _Proposals(staged)
    intent = object()
    coordinator = MutationCoordinator(
        proposals=proposals,
        prepared_display=_DisplayCipher(),
        mapper=mapper,
        authority=authority,
        clock=_Clock(),
        ids=_Ids(),
        uow_factory=uow_factory,
        actions=cast(object, actions),
    )

    result = await coordinator.execute(context, intent, idempotency_key, grant_id)

    assert result == receipt
    assert events == ["commit:prepare", "complete", "commit:finalize"]
    assert actions.execute_calls == [(first_uow, staged.proposal_id, grant_id)]
    assert actions.complete_calls == [claim_id]
    assert actions.require_calls == [
        (
            finalize_uow,
            staged.proposal_id,
            grant_id,
            claim_id,
            "phase1-external",
            receipt,
        )
    ]
    assert prepared_store.external_pending == [
        (existing.id, grant_id, claim_id, "phase1-external", _NOW)
    ]
    assert prepared_store.executed == [
        (existing.id, grant_id, receipt.receipt_id, receipt.occurred_at, _NOW)
    ]
    assert authority.calls == [
        (first_uow, context, _NOW),
        (first_uow, context, _NOW),
        (first_uow, context, _NOW),
    ]
    assert first_uow.commit_count == 1
    assert finalize_uow.commit_count == 1
    assert uow_factory.open_count == 2


@pytest.mark.asyncio
async def test_execute_external_rejects_substituted_post_commit_receipt() -> None:
    context = _context()
    idempotency_key = _uuid(14)
    grant_id = _uuid(21)
    claim_id = _uuid(22)
    staged = _staged(context, idempotency_key)
    durable_receipt = _receipt(staged)
    substituted_receipt = durable_receipt.model_copy(update={"reason_code": "substituted"})
    prepared_store = _PreparedStore(_record(context, staged, idempotency_key))
    first_uow = _Uow(prepared_store)
    finalize_uow = _Uow(prepared_store, _Receipts(durable_receipt))
    actions = _Actions(
        PreparedExternalExecution(
            claim_id=claim_id,
            proposal_id=staged.proposal_id,
            provider_name="phase1-external",
            claim_created=True,
        ),
        complete_result=substituted_receipt,
    )
    coordinator = MutationCoordinator(
        proposals=_Proposals(staged),
        prepared_display=_DisplayCipher(),
        mapper=_Mapper(_mapped(context, staged)),
        authority=_Authority(),
        clock=_Clock(),
        ids=_Ids(),
        uow_factory=_UowFactory(first_uow, finalize_uow),
        actions=cast(object, actions),
    )

    with pytest.raises(PermissionError, match="receipt"):
        await coordinator.execute(context, object(), idempotency_key, grant_id)

    assert actions.complete_calls == [claim_id]
    assert prepared_store.executed == []
    assert first_uow.commit_count == 1
    assert finalize_uow.commit_count == 0


@pytest.mark.asyncio
async def test_execute_resumes_committed_external_pending_without_reexecuting_domain() -> None:
    context = _context()
    idempotency_key = _uuid(14)
    grant_id = _uuid(21)
    claim_id = _uuid(22)
    staged = _staged(context, idempotency_key)
    existing = replace(
        _record(context, staged, idempotency_key),
        state="external_pending",
        grant_id=grant_id,
        claim_id=claim_id,
        provider_name="phase1-external",
    )
    receipt = _receipt(staged)
    prepared_store = _PreparedStore(existing)
    events: list[str] = []
    inspect_uow = _Uow(prepared_store, label="inspect", events=events)
    finalize_uow = _Uow(
        prepared_store,
        _Receipts(receipt),
        label="finalize",
        events=events,
    )
    uow_factory = _UowFactory(inspect_uow, finalize_uow)
    authority = _Authority()
    actions = _Actions(complete_result=receipt, events=events)
    mapper = _Mapper(_mapped(context, staged))
    coordinator = MutationCoordinator(
        proposals=_Proposals(staged),
        prepared_display=_DisplayCipher(),
        mapper=mapper,
        authority=authority,
        clock=_Clock(),
        ids=_Ids(),
        uow_factory=uow_factory,
        actions=cast(object, actions),
    )

    result = await coordinator.execute(
        context,
        object(),
        idempotency_key,
        grant_id,
    )

    assert result == receipt
    assert actions.execute_calls == []
    assert actions.complete_calls == [claim_id]
    assert actions.require_calls == [
        (
            finalize_uow,
            staged.proposal_id,
            grant_id,
            claim_id,
            "phase1-external",
            receipt,
        )
    ]
    assert events == ["complete", "commit:finalize"]
    assert inspect_uow.commit_count == 0
    assert finalize_uow.commit_count == 1
    assert prepared_store.external_pending == []
    assert len(prepared_store.executed) == 1
    assert authority.calls == [(inspect_uow, context, _NOW)]


@pytest.mark.asyncio
async def test_execute_replays_exact_executed_receipt_without_reexecuting_domain() -> None:
    context = _context()
    idempotency_key = _uuid(14)
    grant_id = _uuid(21)
    staged = _staged(context, idempotency_key)
    receipt = _receipt(staged)
    existing = replace(
        _record(context, staged, idempotency_key),
        state="executed",
        grant_id=grant_id,
        receipt_id=receipt.receipt_id,
        executed_at=receipt.occurred_at,
    )
    prepared_store = _PreparedStore(existing)
    receipts = _Receipts(receipt)
    uow = _Uow(prepared_store, receipts)
    authority = _Authority()
    actions = _Actions()
    coordinator = MutationCoordinator(
        proposals=_Proposals(staged),
        prepared_display=_DisplayCipher(),
        mapper=_Mapper(_mapped(context, staged)),
        authority=authority,
        clock=_Clock(),
        ids=_Ids(),
        uow_factory=_UowFactory(uow),
        actions=cast(object, actions),
    )

    result = await coordinator.execute(
        context,
        object(),
        idempotency_key,
        grant_id,
    )

    assert result == receipt
    assert actions.execute_calls == []
    assert actions.complete_calls == []
    assert actions.require_calls == [(uow, staged.proposal_id, grant_id, None, None, receipt)]
    assert receipts.calls == [staged.proposal_id]
    assert prepared_store.executed == []
    assert authority.calls == []
    assert uow.commit_count == 0


@pytest.mark.asyncio
async def test_execute_replays_executed_after_expiry_without_live_authority() -> None:
    context = _context()
    idempotency_key = _uuid(14)
    grant_id = _uuid(21)
    staged = _staged(context, idempotency_key)
    receipt = _receipt(staged)
    existing = replace(
        _record(context, staged, idempotency_key),
        state="executed",
        grant_id=grant_id,
        receipt_id=receipt.receipt_id,
        executed_at=receipt.occurred_at,
    )
    observed_at = existing.expires_at + timedelta(seconds=1)
    prepared_store = _PreparedStore(existing)
    receipts = _Receipts(receipt)
    uow = _Uow(prepared_store, receipts)
    authority = _RejectingAuthority()
    actions = _Actions()
    coordinator = MutationCoordinator(
        proposals=_Proposals(staged),
        prepared_display=_DisplayCipher(),
        mapper=_Mapper(_mapped(context, staged)),
        authority=authority,
        clock=_FixedClock(observed_at),
        ids=_Ids(),
        uow_factory=_UowFactory(uow),
        actions=cast(object, actions),
    )

    result = await coordinator.execute(
        context,
        object(),
        idempotency_key,
        grant_id,
    )

    assert result == receipt
    assert actions.execute_calls == []
    assert actions.complete_calls == []
    assert actions.require_calls == [(uow, staged.proposal_id, grant_id, None, None, receipt)]
    assert authority.calls == []
    assert prepared_store.lock_calls == [
        (context.principal.admin_session_id, idempotency_key, observed_at)
    ]
    assert uow.commit_count == 0


@pytest.mark.asyncio
async def test_execute_finalizes_durable_external_receipt_after_expiry_and_authority_drift() -> (
    None
):
    context = _context()
    idempotency_key = _uuid(14)
    grant_id = _uuid(21)
    claim_id = _uuid(22)
    staged = _staged(context, idempotency_key)
    receipt = _receipt(staged)
    existing = replace(
        _record(context, staged, idempotency_key),
        state="external_pending",
        grant_id=grant_id,
        claim_id=claim_id,
        provider_name="phase1-external",
    )
    observed_at = existing.expires_at + timedelta(seconds=1)
    prepared_store = _PreparedStore(existing)
    receipts = _Receipts(receipt)
    uow = _Uow(prepared_store, receipts)
    authority = _RejectingAuthority()
    actions = _Actions()
    coordinator = MutationCoordinator(
        proposals=_Proposals(staged),
        prepared_display=_DisplayCipher(),
        mapper=_Mapper(_mapped(context, staged)),
        authority=authority,
        clock=_FixedClock(observed_at),
        ids=_Ids(),
        uow_factory=_UowFactory(uow),
        actions=cast(object, actions),
    )

    result = await coordinator.execute(
        context,
        object(),
        idempotency_key,
        grant_id,
    )

    assert result == receipt
    assert actions.execute_calls == []
    assert actions.complete_calls == []
    assert actions.require_calls == [
        (uow, staged.proposal_id, grant_id, claim_id, "phase1-external", receipt)
    ]
    assert authority.calls == []
    assert prepared_store.executed == [
        (existing.id, grant_id, receipt.receipt_id, receipt.occurred_at, observed_at)
    ]
    assert uow.commit_count == 1


@pytest.mark.asyncio
async def test_execute_requires_live_authority_before_resuming_unreceipted_external_effect() -> (
    None
):
    context = _context()
    idempotency_key = _uuid(14)
    grant_id = _uuid(21)
    claim_id = _uuid(22)
    staged = _staged(context, idempotency_key)
    existing = replace(
        _record(context, staged, idempotency_key),
        state="external_pending",
        grant_id=grant_id,
        claim_id=claim_id,
        provider_name="phase1-external",
    )
    prepared_store = _PreparedStore(existing)
    uow = _Uow(prepared_store)
    authority = _RejectingAuthority()
    actions = _Actions(complete_result=_receipt(staged))
    coordinator = MutationCoordinator(
        proposals=_Proposals(staged),
        prepared_display=_DisplayCipher(),
        mapper=_Mapper(_mapped(context, staged)),
        authority=authority,
        clock=_Clock(),
        ids=_Ids(),
        uow_factory=_UowFactory(uow),
        actions=cast(object, actions),
    )

    with pytest.raises(PermissionError, match="owner_session_not_current"):
        await coordinator.execute(
            context,
            object(),
            idempotency_key,
            grant_id,
        )

    assert authority.calls == [(uow, context, _NOW)]
    assert actions.execute_calls == []
    assert actions.complete_calls == []
    assert prepared_store.executed == []
    assert uow.commit_count == 0


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "occurred_at",
    (_NOW - timedelta(microseconds=1), _NOW + timedelta(microseconds=1)),
)
async def test_execute_rejects_receipt_outside_observed_prepared_interval(
    occurred_at: datetime,
) -> None:
    context = _context()
    idempotency_key = _uuid(14)
    grant_id = _uuid(21)
    staged = _staged(context, idempotency_key)
    receipt = _receipt(staged).model_copy(update={"occurred_at": occurred_at})
    prepared_store = _PreparedStore(_record(context, staged, idempotency_key))
    uow = _Uow(prepared_store)
    actions = _Actions(receipt)
    coordinator = MutationCoordinator(
        proposals=_Proposals(staged),
        prepared_display=_DisplayCipher(),
        mapper=_Mapper(_mapped(context, staged)),
        authority=_Authority(),
        clock=_Clock(),
        ids=_Ids(),
        uow_factory=_UowFactory(uow),
        actions=cast(object, actions),
    )

    with pytest.raises(PermissionError, match="receipt"):
        await coordinator.execute(context, object(), idempotency_key, grant_id)

    assert prepared_store.executed == []
    assert uow.commit_count == 0


@pytest.mark.asyncio
async def test_execute_rejects_wrong_prepared_transition_record_before_commit() -> None:
    context = _context()
    idempotency_key = _uuid(14)
    grant_id = _uuid(21)
    staged = _staged(context, idempotency_key)
    prepared_store = _WrongExecutedTransitionStore(_record(context, staged, idempotency_key))
    uow = _Uow(prepared_store)
    coordinator = MutationCoordinator(
        proposals=_Proposals(staged),
        prepared_display=_DisplayCipher(),
        mapper=_Mapper(_mapped(context, staged)),
        authority=_Authority(),
        clock=_Clock(),
        ids=_Ids(),
        uow_factory=_UowFactory(uow),
        actions=cast(object, _Actions(_receipt(staged))),
    )

    with pytest.raises(PermissionError, match="transition"):
        await coordinator.execute(context, object(), idempotency_key, grant_id)

    assert uow.commit_count == 0


@pytest.mark.asyncio
async def test_execute_rejects_wrong_external_transition_before_commit_or_completion() -> None:
    context = _context()
    idempotency_key = _uuid(14)
    grant_id = _uuid(21)
    claim_id = _uuid(22)
    staged = _staged(context, idempotency_key)
    prepared_store = _WrongExternalTransitionStore(_record(context, staged, idempotency_key))
    uow = _Uow(prepared_store)
    actions = _Actions(
        PreparedExternalExecution(
            claim_id=claim_id,
            proposal_id=staged.proposal_id,
            provider_name="phase1-external",
            claim_created=True,
        ),
        complete_result=_receipt(staged),
    )
    coordinator = MutationCoordinator(
        proposals=_Proposals(staged),
        prepared_display=_DisplayCipher(),
        mapper=_Mapper(_mapped(context, staged)),
        authority=_Authority(),
        clock=_Clock(),
        ids=_Ids(),
        uow_factory=_UowFactory(uow),
        actions=cast(object, actions),
    )

    with pytest.raises(PermissionError, match="external_transition"):
        await coordinator.execute(context, object(), idempotency_key, grant_id)

    assert uow.commit_count == 0
    assert actions.complete_calls == []


@pytest.mark.asyncio
async def test_default_mutation_locks_serialize_only_the_exact_scope() -> None:
    locks = OwnerMutationLocks()
    first_entered = asyncio.Event()
    release_first = asyncio.Event()
    same_entered = asyncio.Event()
    other_entered = asyncio.Event()
    session_id = _uuid(1)
    idempotency_key = _uuid(14)

    async def first() -> None:
        async with locks.for_scope(session_id, idempotency_key):
            first_entered.set()
            await release_first.wait()

    async def same() -> None:
        async with locks.for_scope(session_id, idempotency_key):
            same_entered.set()

    async def other() -> None:
        async with locks.for_scope(_uuid(99), idempotency_key):
            other_entered.set()

    first_task = asyncio.create_task(first())
    await asyncio.wait_for(first_entered.wait(), timeout=1)
    same_task = asyncio.create_task(same())
    other_task = asyncio.create_task(other())
    await asyncio.wait_for(other_entered.wait(), timeout=1)
    assert not same_entered.is_set()

    release_first.set()
    await asyncio.wait_for(asyncio.gather(first_task, same_task, other_task), timeout=1)

    assert same_entered.is_set()


@pytest.mark.asyncio
async def test_default_mutation_locks_remove_cancelled_waiters_and_remain_reusable() -> None:
    locks = OwnerMutationLocks()
    session_id = _uuid(1)
    idempotency_key = _uuid(14)
    waiter_started = asyncio.Event()

    async with locks.for_scope(session_id, idempotency_key):

        async def waiter() -> None:
            waiter_started.set()
            async with locks.for_scope(session_id, idempotency_key):
                raise AssertionError("cancelled waiter acquired the owner mutation lock")

        task = asyncio.create_task(waiter())
        await asyncio.wait_for(waiter_started.wait(), timeout=1)
        await asyncio.sleep(0)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    async with asyncio.timeout(1):
        async with locks.for_scope(session_id, idempotency_key):
            pass
