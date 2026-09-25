from __future__ import annotations

import asyncio
import hmac
from collections.abc import AsyncIterator
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from typing import Protocol
from uuid import UUID

from tuntun_contracts.actions import ActionBinding, ActionReceipt, ValidatedActionProposal
from tuntun_contracts.base import Commitment
from tuntun_contracts.memory import ProposalContext
from tuntun_core.api.memory_review import PreparedMemoryReview
from tuntun_core.api.owner_auth import OwnerRequestContext
from tuntun_core.services.actions.executor import (
    ActionMutationCoordinatorPort,
    PreparedExternalExecution,
)
from tuntun_core.services.actions.proposals import StagedActionProposal
from tuntun_core.services.auth.persistence import (
    EncryptedPreparedMutationDisplay,
    PreparedMutationRecord,
    PreparedMutationRepositoryPort,
)
from tuntun_core.services.transactions.protocols import AsyncUnitOfWorkProtocol

_MAX_PREPARED_LIFETIME = timedelta(minutes=5)
_MAX_DISPLAY_TEXT_CHARS = 256


@dataclass(frozen=True, slots=True)
class MappedOwnerMutation:
    draft: object
    context: ProposalContext
    resource_scope: str
    intent_commitment: Commitment
    display_text: str

    def __post_init__(self) -> None:
        if type(self.context) is not ProposalContext:
            raise TypeError("mapped owner mutation context must be exact")
        if type(self.resource_scope) is not str or not 1 <= len(self.resource_scope) <= 256:
            raise ValueError("mapped owner mutation resource scope is invalid")
        if type(self.intent_commitment) is not Commitment:
            raise TypeError("mapped owner mutation commitment must be exact")
        if type(self.display_text) is not str or not 1 <= len(self.display_text) <= 256:
            raise ValueError("mapped owner mutation display text is invalid")


@dataclass(frozen=True, slots=True)
class PreparedMutation:
    id: UUID
    proposal: ValidatedActionProposal
    display_text: str
    expires_at: datetime
    prepared_review: PreparedMemoryReview | None = None

    def __post_init__(self) -> None:
        if type(self.id) is not UUID:
            raise TypeError("prepared mutation id must be an exact UUID")
        if type(self.proposal) is not ValidatedActionProposal:
            raise TypeError("prepared mutation proposal must be exact")
        if type(self.display_text) is not str or not 1 <= len(self.display_text) <= 256:
            raise ValueError("prepared mutation display text is invalid")
        if type(self.expires_at) is not datetime:
            raise TypeError("prepared mutation expiry must be an exact datetime")

    @property
    def binding(self) -> ActionBinding:
        return self.proposal.binding


class _ClockPort(Protocol):
    def now(self) -> datetime: ...


class _IdPort(Protocol):
    def uuid4(self) -> UUID: ...


class _AuthorityPort(Protocol):
    async def require_current_in_uow(
        self,
        uow: object,
        context: OwnerRequestContext,
        now: datetime,
    ) -> OwnerRequestContext: ...


class _MapperPort(Protocol):
    async def review_in_uow(
        self,
        uow: object,
        context: OwnerRequestContext,
        intent: object,
        action: ValidatedActionProposal,
    ) -> PreparedMemoryReview | None: ...

    def intent_commitment(
        self,
        context: OwnerRequestContext,
        idempotency_key: UUID,
        intent: object,
    ) -> Commitment: ...

    async def map_in_uow(
        self,
        uow: object,
        context: OwnerRequestContext,
        intent: object,
        idempotency_key: UUID,
    ) -> MappedOwnerMutation: ...


class _ProposalPort(Protocol):
    async def stage_in_uow(
        self,
        uow: object,
        draft: object,
        context: ProposalContext,
    ) -> StagedActionProposal: ...

    async def reload_validated_in_uow(
        self,
        uow: object,
        proposal_id: UUID,
    ) -> StagedActionProposal: ...


class _DisplayCipherPort(Protocol):
    def seal(
        self,
        display_text: str,
        *,
        prepared_mutation_id: UUID,
        proposal_id: UUID,
        admin_session_id: UUID,
    ) -> EncryptedPreparedMutationDisplay: ...

    def open(
        self,
        envelope: EncryptedPreparedMutationDisplay,
        *,
        prepared_mutation_id: UUID,
        proposal_id: UUID,
        admin_session_id: UUID,
    ) -> str: ...


class _OwnerMutationUow(AsyncUnitOfWorkProtocol, Protocol):
    prepared_mutations: PreparedMutationRepositoryPort
    action_receipts: _ActionReceiptRepositoryPort


class _ActionReceiptRepositoryPort(Protocol):
    async def get_optional_by_proposal(self, proposal_id: UUID) -> ActionReceipt | None: ...

    async def get_by_proposal(self, proposal_id: UUID) -> ActionReceipt: ...


class _UowFactoryPort(Protocol):
    def open(self) -> AbstractAsyncContextManager[_OwnerMutationUow]: ...


class _ExecutionLockPort(Protocol):
    def for_scope(
        self,
        admin_session_id: UUID,
        idempotency_key: UUID,
    ) -> AbstractAsyncContextManager[None]: ...


@dataclass(slots=True)
class _LockEntry:
    lock: asyncio.Lock
    references: int


class OwnerMutationLocks:
    """Serialize one owner-session idempotency scope without retaining identifiers."""

    def __init__(self) -> None:
        self._guard = asyncio.Lock()
        self._entries: dict[tuple[UUID, UUID], _LockEntry] = {}

    @asynccontextmanager
    async def for_scope(
        self,
        admin_session_id: UUID,
        idempotency_key: UUID,
    ) -> AsyncIterator[None]:
        key = (
            _require_uuid(admin_session_id, "owner mutation admin session id"),
            _require_uuid(idempotency_key, "owner mutation idempotency key"),
        )
        async with self._guard:
            entry = self._entries.get(key)
            if entry is None:
                entry = _LockEntry(lock=asyncio.Lock(), references=0)
                self._entries[key] = entry
            entry.references += 1
        acquired = False
        try:
            await entry.lock.acquire()
            acquired = True
            yield
        finally:
            if acquired:
                entry.lock.release()
            async with self._guard:
                entry.references -= 1
                if entry.references == 0:
                    self._entries.pop(key, None)


class MutationCoordinator:
    def __init__(
        self,
        *,
        proposals: _ProposalPort,
        prepared_display: _DisplayCipherPort,
        mapper: _MapperPort,
        authority: _AuthorityPort,
        clock: _ClockPort,
        ids: _IdPort,
        uow_factory: _UowFactoryPort,
        actions: ActionMutationCoordinatorPort,
        execution_locks: _ExecutionLockPort | None = None,
    ) -> None:
        self._proposals = proposals
        self._display = prepared_display
        self._mapper = mapper
        self._authority = authority
        self._clock = clock
        self._ids = ids
        self._uow_factory = uow_factory
        self._actions = actions
        self._locks = execution_locks if execution_locks is not None else OwnerMutationLocks()

    async def prepare(
        self,
        context: OwnerRequestContext,
        intent: object,
        idempotency_key: UUID,
    ) -> PreparedMutation:
        _require_context(context)
        _require_uuid(idempotency_key, "owner mutation idempotency key")
        async with self._locks.for_scope(
            context.principal.admin_session_id,
            idempotency_key,
        ):
            return await self._prepare_locked(context, intent, idempotency_key)

    async def _prepare_locked(
        self,
        context: OwnerRequestContext,
        intent: object,
        idempotency_key: UUID,
    ) -> PreparedMutation:
        now = _require_now(self._clock.now())
        async with self._uow_factory.open() as uow:
            await self._require_current(uow, context, now)
            supplied_commitment = _require_commitment(
                self._mapper.intent_commitment(context, idempotency_key, intent)
            )
            try:
                existing = await uow.prepared_mutations.lock_by_scope(
                    context.principal.admin_session_id,
                    idempotency_key,
                    now=now,
                )
            except KeyError:
                existing = None
            if existing is not None:
                prepared = await self._project_existing(
                    uow,
                    context,
                    idempotency_key,
                    supplied_commitment,
                    existing,
                    intent,
                )
                await self._require_current(uow, context, _require_now(self._clock.now()))
                await uow.commit()
                return prepared

            mapped = await self._mapper.map_in_uow(uow, context, intent, idempotency_key)
            if type(mapped) is not MappedOwnerMutation:
                raise PermissionError("mapped_owner_mutation_invalid")
            _require_exact_commitment(
                supplied_commitment,
                mapped.intent_commitment,
                reason="owner_mutation_intent_commitment_mismatch",
            )
            staged = await self._proposals.stage_in_uow(uow, mapped.draft, mapped.context)
            self._require_staged(staged, context, mapped, idempotency_key, now)
            prepared_id = _require_uuid(self._ids.uuid4(), "prepared mutation id")
            expiry = min(staged.expires_at, now + _MAX_PREPARED_LIFETIME)
            envelope = self._display.seal(
                mapped.display_text,
                prepared_mutation_id=prepared_id,
                proposal_id=staged.proposal_id,
                admin_session_id=context.principal.admin_session_id,
            )
            if type(envelope) is not EncryptedPreparedMutationDisplay:
                raise PermissionError("prepared_mutation_display_envelope_invalid")
            principal = context.principal
            candidate = PreparedMutationRecord(
                id=prepared_id,
                admin_session_id=principal.admin_session_id,
                proposal_id=staged.proposal_id,
                idempotency_key=idempotency_key,
                owner_generation=principal.owner_generation,
                profile_version=principal.profile_version,
                session_version=principal.session_version,
                access_mode=principal.access_mode,
                lan_origin_generation=context.lan_origin_generation,
                intent_commitment=supplied_commitment,
                encrypted_display=envelope,
                state="open",
                grant_id=None,
                claim_id=None,
                provider_name=None,
                receipt_id=None,
                created_at=now,
                expires_at=expiry,
                executed_at=None,
            )
            stored = await uow.prepared_mutations.insert_once_in_uow(
                candidate, now=_require_now(self._clock.now())
            )
            if type(stored) is not PreparedMutationRecord or stored != candidate:
                raise PermissionError("prepared_mutation_record_mismatch")
            display_text = self._open_display(stored)
            review = await self._mapper.review_in_uow(uow, context, intent, staged.validated)
            await self._require_current(uow, context, _require_now(self._clock.now()))
            await uow.commit()
            return PreparedMutation(
                id=stored.id,
                proposal=staged.validated,
                display_text=display_text,
                expires_at=stored.expires_at,
                prepared_review=review,
            )

    async def execute(
        self,
        context: OwnerRequestContext,
        intent: object,
        idempotency_key: UUID,
        step_up_grant_id: UUID,
    ) -> ActionReceipt:
        _require_context(context)
        _require_uuid(idempotency_key, "owner mutation idempotency key")
        _require_uuid(step_up_grant_id, "owner mutation step-up grant id")
        async with self._locks.for_scope(
            context.principal.admin_session_id,
            idempotency_key,
        ):
            return await self._execute_locked(
                context,
                intent,
                idempotency_key,
                step_up_grant_id,
            )

    async def _execute_locked(
        self,
        context: OwnerRequestContext,
        intent: object,
        idempotency_key: UUID,
        step_up_grant_id: UUID,
    ) -> ActionReceipt:
        now = _require_now(self._clock.now())
        external_to_complete: PreparedExternalExecution | None = None
        async with self._uow_factory.open() as uow:
            supplied_commitment = _require_commitment(
                self._mapper.intent_commitment(context, idempotency_key, intent)
            )
            stored = await uow.prepared_mutations.lock_for_execution_by_scope(
                context.principal.admin_session_id,
                idempotency_key,
                now=now,
            )
            self._require_record_scope(stored, context, idempotency_key)
            _require_exact_commitment(
                stored.intent_commitment,
                supplied_commitment,
                reason="prepared_mutation_intent_mismatch",
            )
            if stored.state == "executed":
                if stored.grant_id != step_up_grant_id or type(stored.receipt_id) is not UUID:
                    raise PermissionError("prepared_mutation_replay_mismatch")
                staged = await self._proposals.reload_validated_in_uow(uow, stored.proposal_id)
                self._require_persisted_proposal(staged, stored)
                observed_at = _require_now(self._clock.now())
                receipt = self._require_receipt(
                    await uow.action_receipts.get_by_proposal(stored.proposal_id),
                    staged,
                    stored,
                    observed_at,
                    require_active_observation=False,
                )
                if (
                    receipt.receipt_id != stored.receipt_id
                    or receipt.occurred_at != stored.executed_at
                ):
                    raise PermissionError("prepared_mutation_replay_mismatch")
                await self._actions.require_durable_acceptance_in_uow(
                    uow,
                    proposal_id=stored.proposal_id,
                    grant_id=step_up_grant_id,
                    claim_id=stored.claim_id,
                    provider_name=stored.provider_name,
                    receipt=receipt,
                )
                return receipt
            if stored.state == "external_pending":
                if (
                    stored.grant_id != step_up_grant_id
                    or type(stored.claim_id) is not UUID
                    or type(stored.provider_name) is not str
                    or not stored.provider_name
                ):
                    raise PermissionError("prepared_mutation_external_mismatch")
                durable_receipt = await uow.action_receipts.get_optional_by_proposal(
                    stored.proposal_id
                )
                if durable_receipt is not None:
                    staged = await self._proposals.reload_validated_in_uow(
                        uow,
                        stored.proposal_id,
                    )
                    self._require_persisted_proposal(staged, stored)
                    observed_at = _require_now(self._clock.now())
                    receipt = self._require_receipt(
                        durable_receipt,
                        staged,
                        stored,
                        observed_at,
                        require_active_observation=False,
                    )
                    await self._actions.require_durable_acceptance_in_uow(
                        uow,
                        proposal_id=stored.proposal_id,
                        grant_id=step_up_grant_id,
                        claim_id=stored.claim_id,
                        provider_name=stored.provider_name,
                        receipt=receipt,
                    )
                    await self._mark_executed(
                        uow,
                        stored,
                        step_up_grant_id,
                        receipt,
                        observed_at,
                    )
                    await uow.commit()
                    return receipt
                await self._require_current(uow, context, _require_now(self._clock.now()))
                external_to_complete = PreparedExternalExecution(
                    claim_id=stored.claim_id,
                    proposal_id=stored.proposal_id,
                    provider_name=stored.provider_name,
                    claim_created=False,
                )
            elif stored.state != "open":
                raise PermissionError("prepared_mutation_not_open")
            else:
                await self._require_current(uow, context, _require_now(self._clock.now()))
                staged = await self._proposals.reload_validated_in_uow(uow, stored.proposal_id)
                self._require_persisted_proposal(staged, stored)
                result = await self._actions.execute_in_uow(
                    uow,
                    stored.proposal_id,
                    step_up_grant_id,
                )
                if type(result) is ActionReceipt:
                    observed_at = _require_now(self._clock.now())
                    receipt = self._require_receipt(
                        result,
                        staged,
                        stored,
                        observed_at,
                        require_active_observation=True,
                    )
                    await self._require_current(uow, context, observed_at)
                    await self._mark_executed(
                        uow,
                        stored,
                        step_up_grant_id,
                        receipt,
                        observed_at,
                    )
                    await self._require_current(uow, context, _require_now(self._clock.now()))
                    await uow.commit()
                    return receipt
                if type(result) is not PreparedExternalExecution or (
                    result.proposal_id != stored.proposal_id
                ):
                    raise PermissionError("owner_mutation_execution_result_invalid")
                observed_at = _require_now(self._clock.now())
                await self._require_current(uow, context, observed_at)
                external = await uow.prepared_mutations.mark_external_pending_in_uow(
                    stored.id,
                    step_up_grant_id,
                    result.claim_id,
                    result.provider_name,
                    now=observed_at,
                )
                expected_external = replace(
                    stored,
                    state="external_pending",
                    grant_id=step_up_grant_id,
                    claim_id=result.claim_id,
                    provider_name=result.provider_name,
                )
                if type(external) is not PreparedMutationRecord or external != expected_external:
                    raise PermissionError("prepared_mutation_external_transition_mismatch")
                await self._require_current(uow, context, _require_now(self._clock.now()))
                await uow.commit()
                external_to_complete = result

        if external_to_complete is None:
            raise AssertionError("owner mutation external completion is missing")
        completed = await self._actions.complete_post_commit(external_to_complete.claim_id)
        if type(completed) is not ActionReceipt:
            raise PermissionError("owner_mutation_execution_result_invalid")
        return await self._finalize_external(
            context,
            idempotency_key,
            supplied_commitment,
            step_up_grant_id,
            external_to_complete,
            completed,
        )

    async def _finalize_external(
        self,
        context: OwnerRequestContext,
        idempotency_key: UUID,
        supplied_commitment: Commitment,
        step_up_grant_id: UUID,
        external: PreparedExternalExecution,
        completed: ActionReceipt,
    ) -> ActionReceipt:
        now = _require_now(self._clock.now())
        async with self._uow_factory.open() as uow:
            stored = await uow.prepared_mutations.lock_for_execution_by_scope(
                context.principal.admin_session_id,
                idempotency_key,
                now=now,
            )
            self._require_record_scope(stored, context, idempotency_key)
            _require_exact_commitment(
                stored.intent_commitment,
                supplied_commitment,
                reason="prepared_mutation_intent_mismatch",
            )
            if (
                stored.state not in {"external_pending", "executed"}
                or stored.proposal_id != external.proposal_id
                or stored.grant_id != step_up_grant_id
                or stored.claim_id != external.claim_id
                or stored.provider_name != external.provider_name
            ):
                raise PermissionError("prepared_mutation_external_mismatch")
            staged = await self._proposals.reload_validated_in_uow(uow, stored.proposal_id)
            self._require_persisted_proposal(staged, stored)
            observed_at = _require_now(self._clock.now())
            durable_receipt = await uow.action_receipts.get_by_proposal(stored.proposal_id)
            if type(completed) is not ActionReceipt or completed != durable_receipt:
                raise PermissionError("owner_mutation_receipt_mismatch")
            receipt = self._require_receipt(
                durable_receipt,
                staged,
                stored,
                observed_at,
                require_active_observation=False,
            )
            await self._actions.require_durable_acceptance_in_uow(
                uow,
                proposal_id=stored.proposal_id,
                grant_id=step_up_grant_id,
                claim_id=stored.claim_id,
                provider_name=stored.provider_name,
                receipt=receipt,
            )
            if stored.state == "executed":
                if (
                    stored.receipt_id != receipt.receipt_id
                    or stored.executed_at != receipt.occurred_at
                ):
                    raise PermissionError("prepared_mutation_replay_mismatch")
                return receipt
            await self._mark_executed(
                uow,
                stored,
                step_up_grant_id,
                receipt,
                observed_at,
            )
            await uow.commit()
            return receipt

    @staticmethod
    async def _mark_executed(
        uow: _OwnerMutationUow,
        stored: PreparedMutationRecord,
        step_up_grant_id: UUID,
        receipt: ActionReceipt,
        observed_at: datetime,
    ) -> None:
        marked = await uow.prepared_mutations.mark_executed_in_uow(
            stored.id,
            step_up_grant_id,
            receipt.receipt_id,
            receipt.occurred_at,
            now=observed_at,
        )
        expected = replace(
            stored,
            state="executed",
            grant_id=step_up_grant_id,
            receipt_id=receipt.receipt_id,
            executed_at=receipt.occurred_at,
        )
        if type(marked) is not PreparedMutationRecord or marked != expected:
            raise PermissionError("prepared_mutation_execution_transition_mismatch")

    async def _require_current(
        self,
        uow: object,
        context: OwnerRequestContext,
        now: datetime,
    ) -> None:
        current = await self._authority.require_current_in_uow(uow, context, now)
        if type(current) is not OwnerRequestContext or current != context:
            raise PermissionError("owner_mutation_authority_mismatch")

    async def _project_existing(
        self,
        uow: object,
        context: OwnerRequestContext,
        idempotency_key: UUID,
        supplied_commitment: Commitment,
        stored: PreparedMutationRecord,
        intent: object,
    ) -> PreparedMutation:
        self._require_record_scope(stored, context, idempotency_key)
        _require_exact_commitment(
            stored.intent_commitment,
            supplied_commitment,
            reason="prepared_mutation_intent_mismatch",
        )
        staged = await self._proposals.reload_validated_in_uow(uow, stored.proposal_id)
        self._require_persisted_proposal(staged, stored)
        review = await self._mapper.review_in_uow(uow, context, intent, staged.validated)
        return PreparedMutation(
            id=stored.id,
            proposal=staged.validated,
            display_text=self._open_display(stored),
            expires_at=stored.expires_at,
            prepared_review=review,
        )

    def _open_display(self, stored: PreparedMutationRecord) -> str:
        display_text = self._display.open(
            stored.encrypted_display,
            prepared_mutation_id=stored.id,
            proposal_id=stored.proposal_id,
            admin_session_id=stored.admin_session_id,
        )
        if type(display_text) is not str or not 1 <= len(display_text) <= _MAX_DISPLAY_TEXT_CHARS:
            raise PermissionError("prepared_mutation_display_invalid")
        return display_text

    @staticmethod
    def _require_staged(
        staged: StagedActionProposal,
        context: OwnerRequestContext,
        mapped: MappedOwnerMutation,
        idempotency_key: UUID,
        now: datetime,
    ) -> None:
        if type(staged) is not StagedActionProposal:
            raise PermissionError("admin_action_proposal_invalid")
        validated = staged.validated
        binding = validated.binding
        if (
            staged.origin != "admin"
            or staged.status != "pending"
            or staged.execution_receipt_id is not None
            or staged.expires_at <= now
            or type(validated.draft) is not type(mapped.draft)
            or validated.draft != mapped.draft
            or validated.resource_scope != mapped.resource_scope
            or binding.idempotency_key != idempotency_key
            or binding.household_id != context.principal.household_id
            or binding.subject_id != context.principal.subject_id
            or binding.session_id != context.principal.admin_session_id
            or mapped.context.household_id != context.principal.household_id
            or mapped.context.subject_id != context.principal.subject_id
            or mapped.context.actor_subject_id != context.principal.subject_id
            or mapped.context.session_id != context.principal.admin_session_id
            or mapped.context.turn_id != binding.turn_id
        ):
            raise PermissionError("admin_action_proposal_mismatch")

    @staticmethod
    def _require_record_scope(
        stored: PreparedMutationRecord,
        context: OwnerRequestContext,
        idempotency_key: UUID,
    ) -> None:
        principal = context.principal
        if type(stored) is not PreparedMutationRecord or (
            stored.admin_session_id != principal.admin_session_id
            or stored.idempotency_key != idempotency_key
            or stored.owner_generation != principal.owner_generation
            or stored.profile_version != principal.profile_version
            or stored.session_version != principal.session_version
            or stored.access_mode != principal.access_mode
            or stored.lan_origin_generation != context.lan_origin_generation
        ):
            raise PermissionError("prepared_mutation_principal_epoch_mismatch")

    @staticmethod
    def _require_persisted_proposal(
        staged: StagedActionProposal,
        stored: PreparedMutationRecord,
    ) -> None:
        if type(staged) is not StagedActionProposal or (
            staged.proposal_id != stored.proposal_id
            or staged.origin != "admin"
            or staged.validated.binding.idempotency_key != stored.idempotency_key
        ):
            raise PermissionError("prepared_mutation_proposal_mismatch")

    @staticmethod
    def _require_receipt(
        receipt: ActionReceipt,
        staged: StagedActionProposal,
        stored: PreparedMutationRecord,
        observed_at: datetime,
        *,
        require_active_observation: bool,
    ) -> ActionReceipt:
        validated = staged.validated
        if type(receipt) is not ActionReceipt or (
            receipt.proposal_id != stored.proposal_id
            or receipt.proposal_id != validated.binding.proposal_id
            or receipt.household_id != validated.binding.household_id
            or receipt.action_name != validated.binding.action_name
            or receipt.resource_scope != validated.resource_scope
            or receipt.resource_id != validated.binding.resource_id
            or receipt.idempotency_key != stored.idempotency_key
            or receipt.idempotency_key != validated.binding.idempotency_key
            or receipt.outcome not in {"executed", "duplicate"}
            or not _is_utc_datetime(receipt.occurred_at)
            or not stored.created_at <= receipt.occurred_at <= observed_at
            or receipt.occurred_at >= stored.expires_at
            or (require_active_observation and observed_at >= stored.expires_at)
        ):
            raise PermissionError("owner_mutation_receipt_mismatch")
        return receipt


def _require_context(value: object) -> OwnerRequestContext:
    if type(value) is not OwnerRequestContext:
        raise PermissionError("owner_request_context_required")
    return value


def _require_uuid(value: object, label: str) -> UUID:
    if type(value) is not UUID:
        raise TypeError(f"{label} must be an exact UUID")
    return value


def _require_now(value: object) -> datetime:
    if type(value) is not datetime or value.tzinfo is None:
        raise TypeError("owner mutation clock must return an aware UTC datetime")
    offset = value.utcoffset()
    if offset is None or offset.total_seconds() != 0:
        raise TypeError("owner mutation clock must return an aware UTC datetime")
    return value


def _is_utc_datetime(value: object) -> bool:
    if type(value) is not datetime or value.tzinfo is None:
        return False
    offset = value.utcoffset()
    return offset is not None and offset.total_seconds() == 0


def _require_commitment(value: object) -> Commitment:
    if type(value) is not Commitment:
        raise PermissionError("owner_mutation_intent_commitment_invalid")
    return value


def _require_exact_commitment(
    expected: Commitment,
    actual: Commitment,
    *,
    reason: str,
) -> None:
    if type(expected) is not Commitment or type(actual) is not Commitment:
        raise PermissionError(reason)
    metadata_equal = expected.algorithm == actual.algorithm and expected.key_id == actual.key_id
    value_equal = hmac.compare_digest(
        expected.value_b64.encode("ascii"),
        actual.value_b64.encode("ascii"),
    )
    if not metadata_equal or not value_equal:
        raise PermissionError(reason)


__all__ = (
    "MappedOwnerMutation",
    "MutationCoordinator",
    "OwnerMutationLocks",
    "PreparedMutation",
)
