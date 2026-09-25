from __future__ import annotations

import asyncio
import hmac
import json
from collections.abc import AsyncIterator, Mapping
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta
from types import MappingProxyType
from typing import Protocol, cast
from uuid import UUID

from pydantic import ValidationError
from tuntun_contracts.actions import (
    ActionBinding,
    ActionReceipt,
    IdentityActionDraft,
    MemoryActionDraft,
    ProfileActionDraft,
    ValidatedActionProposal,
)
from tuntun_contracts.base import canonical_bytes
from tuntun_contracts.policy import AssuranceLevel, AuthContext, PolicyDecision, PolicyEffect
from tuntun_core.services.data_lifecycle.export import ActionResult
from tuntun_core.services.policy.assurance import assurance_satisfies
from tuntun_core.services.transactions.protocols import AsyncUnitOfWorkProtocol

from .approval_history import AcceptedActionApprovalHistoryPort
from .claims import ActionExecutionClaim
from .completion import ExternalActionCompletion as ExternalActionCompletion
from .local_execution import LocalActionExecution
from .proposals import StagedActionProposal
from .provider_registry import ActionProviderRegistration
from .receipts import ActionReceiptValidator

_EXTERNAL_RESULT_MEDIA_TYPE = "application/json"
_PROFILE_EXPORT_RESULT_MEDIA_TYPE = "application/octet-stream"
_PROFILE_EXPORT_RESULT_FILENAME = "profile-export.ttbk"
_PROFILE_EXPORT_RESULT_MAGIC = b"TTBK1"
_EXTERNAL_RESULT_TTL = timedelta(minutes=10)
_MAX_EXTERNAL_RESULT_DOCUMENT_BYTES = 16_384
_MAX_EXTERNAL_RESULT_FILENAME_CHARS = 128
_MAPPING_PROXY_TYPE: type[object] = type(MappingProxyType({}))


class _ClockPort(Protocol):
    def now(self) -> datetime: ...


class _PolicyRequestFactoryPort(Protocol):
    def build(self, proposal: ValidatedActionProposal, auth: AuthContext) -> object: ...


class _TransactionalPolicyPort(Protocol):
    async def decide_in_uow(
        self,
        uow: object,
        request: object,
    ) -> PolicyDecision: ...


class _ProviderRegistryPort(Protocol):
    def get(self, action_name: str) -> ActionProviderRegistration: ...


class _ProposalServicePort(Protocol):
    async def reload_validated_in_uow(
        self,
        uow: object,
        proposal_id: UUID,
    ) -> StagedActionProposal: ...

    async def require_pending_current_in_uow(
        self,
        uow: object,
        proposal_id: UUID,
        binding: ActionBinding,
    ) -> StagedActionProposal: ...


class _AuthenticationPort(Protocol):
    async def consume_in_uow(
        self,
        uow: object,
        grant_id: UUID,
        binding: ActionBinding,
    ) -> AuthContext: ...

    async def require_consumed_context_in_uow(
        self,
        uow: object,
        grant_id: UUID,
        binding: ActionBinding,
    ) -> AuthContext: ...

    async def require_consumed_self_delete_context_after_revocation_in_uow(
        self,
        uow: object,
        grant_id: UUID,
        binding: ActionBinding,
    ) -> AuthContext: ...


class _ExecutorPort(Protocol):
    async def prepare_in_uow(
        self,
        uow: object,
        proposal: ValidatedActionProposal,
        auth: AuthContext,
    ) -> LocalActionExecution | PreparedExternalExecution: ...

    async def require_external_completion_in_uow(
        self,
        uow: object,
        proposal: ValidatedActionProposal,
        auth: AuthContext,
        provider_name: str,
    ) -> ActionProviderRegistration: ...

    async def recover_external_receipt_after_authority_loss_in_uow(
        self,
        uow: object,
        proposal: ValidatedActionProposal,
        auth: AuthContext,
        claim: ActionExecutionClaim,
    ) -> ActionReceipt: ...

    def require_exact_receipt(
        self,
        proposal: ValidatedActionProposal,
        receipt: ActionReceipt,
    ) -> ActionReceipt: ...

    def now(self) -> datetime: ...


class _ActionReceiptRepositoryPort(Protocol):
    async def get_optional_by_proposal(self, proposal_id: UUID) -> ActionReceipt | None: ...

    async def get_by_proposal(self, proposal_id: UUID) -> ActionReceipt: ...

    async def add_or_get_exact(self, receipt: ActionReceipt) -> tuple[ActionReceipt, bool]: ...


class _ActionProposalRepositoryPort(Protocol):
    async def mark_executed(self, proposal_id: UUID, receipt_id: UUID) -> object: ...


class _ActionExecutionClaimRepositoryPort(Protocol):
    async def get_by_proposal(self, proposal_id: UUID) -> ActionExecutionClaim | None: ...

    async def claim(
        self,
        *,
        proposal_id: UUID,
        grant_id: UUID,
        provider_name: str,
        now: datetime,
    ) -> tuple[ActionExecutionClaim, bool]: ...

    async def lock(self, claim_id: UUID) -> ActionExecutionClaim: ...

    async def mark_sent(self, claim_id: UUID, now: datetime) -> ActionExecutionClaim: ...

    async def mark_ambiguous_once(
        self,
        claim_id: UUID,
        now: datetime,
    ) -> tuple[ActionExecutionClaim, bool]: ...

    async def mark_succeeded(
        self,
        claim_id: UUID,
        receipt_id: UUID,
        now: datetime,
    ) -> ActionExecutionClaim: ...

    async def dispose_subject_revoked(
        self,
        claim_id: UUID,
        now: datetime,
    ) -> ActionExecutionClaim: ...


_ACTION_RESULT_CANCELLED_OUTCOME = ("action_result_cancelled",)
_ActionResultPublicationOutcome = ActionResult | tuple[str]
_ExternalFinalizeOutcome = ActionReceipt | tuple[str]


class _ActionResultRepositoryPort(Protocol):
    async def publish_once_in_uow(
        self,
        result: ActionResult,
    ) -> _ActionResultPublicationOutcome: ...


class _ActionUnitOfWorkPort(AsyncUnitOfWorkProtocol, Protocol):
    @property
    def action_receipts(self) -> _ActionReceiptRepositoryPort: ...

    @property
    def action_proposals(self) -> _ActionProposalRepositoryPort: ...

    @property
    def action_execution_claims(self) -> _ActionExecutionClaimRepositoryPort: ...

    async def commit(self) -> None: ...


class _ReceiptAuditMapperPort(Protocol):
    def to_audit_draft(self, receipt: ActionReceipt, auth: AuthContext) -> object: ...


class _ClaimAuditMapperPort(Protocol):
    def prepared(
        self,
        claim: ActionExecutionClaim,
        proposal: StagedActionProposal,
        auth: AuthContext,
    ) -> object: ...

    def sent(
        self,
        claim: ActionExecutionClaim,
        proposal: StagedActionProposal,
        auth: AuthContext,
    ) -> object: ...

    def ambiguous(
        self,
        claim: ActionExecutionClaim,
        proposal: StagedActionProposal,
        auth: AuthContext,
    ) -> object: ...


class _AuditPort(Protocol):
    async def append(self, uow: object, draft: object) -> None: ...


class _MutationScopePort(Protocol):
    def open(self) -> AbstractAsyncContextManager[_ActionUnitOfWorkPort]: ...


class _ExecutionLockPort(Protocol):
    def for_key(self, key: UUID) -> AbstractAsyncContextManager[None]: ...


@dataclass(slots=True)
class _LockEntry:
    lock: asyncio.Lock
    references: int


class ActionExecutionLocks:
    """Bounded-lifetime, same-process serialization for proposal and claim IDs."""

    def __init__(self) -> None:
        self._guard = asyncio.Lock()
        self._entries: dict[UUID, _LockEntry] = {}

    @asynccontextmanager
    async def for_key(self, key: UUID) -> AsyncIterator[None]:
        if type(key) is not UUID:
            raise TypeError("action execution lock key must be an exact UUID")
        async with self._guard:
            entry = self._entries.get(key)
            if entry is None:
                entry = _LockEntry(asyncio.Lock(), 0)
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


def _require_exact_auth_context(
    auth: object,
    *,
    grant_id: UUID,
    binding: ActionBinding,
) -> AuthContext:
    if type(auth) is not AuthContext:
        raise PermissionError("auth_context_mismatch")
    try:
        exact = AuthContext.model_validate(
            {field: getattr(auth, field) for field in AuthContext.model_fields}
        )
        binding_matches = hmac.compare_digest(
            canonical_bytes(exact.binding),
            canonical_bytes(binding),
        )
    except (AttributeError, TypeError, ValidationError, ValueError) as exc:
        raise PermissionError("auth_context_mismatch") from exc
    if exact != auth or exact.grant_id != grant_id or not binding_matches:
        raise PermissionError("auth_context_mismatch")
    return exact


@dataclass(frozen=True, slots=True)
class PreparedExternalExecution:
    claim_id: UUID
    proposal_id: UUID
    provider_name: str
    claim_created: bool

    def __post_init__(self) -> None:
        if type(self.claim_id) is not UUID or type(self.proposal_id) is not UUID:
            raise TypeError("prepared external execution identifiers must be exact UUID values")
        if type(self.provider_name) is not str or not self.provider_name:
            raise ValueError("prepared external execution provider name is invalid")
        if type(self.claim_created) is not bool:
            raise TypeError("prepared external execution creation flag must be an exact bool")


class ActionMutationCoordinatorPort(Protocol):
    async def execute(self, proposal_id: UUID, grant_id: UUID) -> ActionReceipt: ...

    async def execute_in_uow(
        self,
        uow: AsyncUnitOfWorkProtocol,
        proposal_id: UUID,
        grant_id: UUID,
    ) -> ActionReceipt | PreparedExternalExecution: ...

    async def complete_post_commit(self, claim_id: UUID) -> ActionReceipt: ...

    async def require_durable_acceptance_in_uow(
        self,
        uow: AsyncUnitOfWorkProtocol,
        *,
        proposal_id: UUID,
        grant_id: UUID,
        claim_id: UUID | None,
        provider_name: str | None,
        receipt: ActionReceipt,
    ) -> None: ...


class ActionExecutor:
    def __init__(
        self,
        *,
        policy: _TransactionalPolicyPort,
        policy_requests: _PolicyRequestFactoryPort,
        providers: _ProviderRegistryPort,
        receipt_validator: ActionReceiptValidator,
        clock: _ClockPort,
    ) -> None:
        self._policy = policy
        self._policy_requests = policy_requests
        self._providers = providers
        self._receipt_validator = receipt_validator
        self._clock = clock

    async def prepare_in_uow(
        self,
        uow: object,
        proposal: ValidatedActionProposal,
        auth: AuthContext,
    ) -> LocalActionExecution | PreparedExternalExecution:
        if type(proposal) is not ValidatedActionProposal or type(auth) is not AuthContext:
            raise PermissionError("validated_action_and_auth_required")
        request = self._policy_requests.build(proposal, auth)
        decision = await self._policy.decide_in_uow(uow, request)
        self._require_current_allow(decision, proposal)
        self._require_proposal_assurance(proposal, auth)
        registration = self._providers.get(proposal.draft.action_name)
        self._require_exact_registration(registration, proposal)
        if registration.effect_kind == "database_local":
            execute = getattr(registration.provider, "execute_in_uow", None)
            if not callable(execute):
                raise PermissionError("action_provider_not_registered")
            result = await execute(uow, proposal, auth)
            if type(result) is LocalActionExecution:
                result.__post_init__()
                receipt, enrollment_id = result.receipt, result.enrollment_id
            else:
                receipt, enrollment_id = result, None
            if proposal.draft.action_name == "identity.enroll":
                if (
                    type(proposal.draft) is not IdentityActionDraft
                    or type(enrollment_id) is not UUID
                ):
                    raise PermissionError("action_execution_result_invalid")
            elif enrollment_id is not None:
                raise PermissionError("action_execution_result_invalid")
            exact = self._receipt_validator.require_exact(
                receipt,
                proposal_id=proposal.draft.proposal_id,
                household_id=proposal.binding.household_id,
                action_name=proposal.draft.action_name,
                resource_scope=proposal.resource_scope,
                resource_id=proposal.draft.resource_id,
                idempotency_key=proposal.draft.idempotency_key,
            )
            return LocalActionExecution(exact, enrollment_id)
        if registration.effect_kind != "external_post_commit":
            raise PermissionError("action_provider_registration_changed")
        return await self._prepare_external_in_uow(uow, proposal, auth, registration)

    def require_exact_receipt(
        self,
        proposal: ValidatedActionProposal,
        receipt: object,
    ) -> ActionReceipt:
        if type(proposal) is not ValidatedActionProposal:
            raise PermissionError("validated_action_and_auth_required")
        return self._receipt_validator.require_exact(
            receipt,
            proposal_id=proposal.draft.proposal_id,
            household_id=proposal.binding.household_id,
            action_name=proposal.draft.action_name,
            resource_scope=proposal.resource_scope,
            resource_id=proposal.draft.resource_id,
            idempotency_key=proposal.draft.idempotency_key,
        )

    async def require_external_completion_in_uow(
        self,
        uow: object,
        proposal: ValidatedActionProposal,
        auth: AuthContext,
        provider_name: str,
    ) -> ActionProviderRegistration:
        if (
            type(proposal) is not ValidatedActionProposal
            or type(auth) is not AuthContext
            or type(provider_name) is not str
        ):
            raise PermissionError("validated_action_and_auth_required")
        request = self._policy_requests.build(proposal, auth)
        decision = await self._policy.decide_in_uow(uow, request)
        self._require_current_allow(decision, proposal)
        self._require_proposal_assurance(proposal, auth)
        registration = self._providers.get(proposal.draft.action_name)
        self._require_exact_registration(registration, proposal)
        execute = getattr(registration.provider, "execute", None)
        if (
            registration.effect_kind != "external_post_commit"
            or registration.replay_policy not in {"deny", "idempotent_resume"}
            or registration.provider_name != provider_name
            or not callable(execute)
        ):
            raise PermissionError("action_provider_registration_changed")
        return registration

    async def recover_external_receipt_after_authority_loss_in_uow(
        self,
        uow: object,
        proposal: ValidatedActionProposal,
        auth: AuthContext,
        claim: ActionExecutionClaim,
    ) -> ActionReceipt:
        if (
            type(proposal) is not ValidatedActionProposal
            or type(auth) is not AuthContext
            or type(claim) is not ActionExecutionClaim
            or auth.grant_id != claim.grant_id
        ):
            raise PermissionError("current_subject_authority_required")
        registration = self._providers.get(proposal.draft.action_name)
        self._require_exact_registration(registration, proposal)
        recover = getattr(
            registration.provider,
            "recover_receipt_after_authority_loss_in_uow",
            None,
        )
        if (
            registration.effect_kind != "external_post_commit"
            or registration.replay_policy != "idempotent_resume"
            or registration.provider_name != claim.provider_name
            or not callable(recover)
        ):
            raise PermissionError("current_subject_authority_required")
        return self.require_exact_receipt(
            proposal,
            await recover(uow, proposal, auth, claim),
        )

    def now(self) -> datetime:
        return self._clock.now()

    def _require_current_allow(
        self,
        decision: object,
        proposal: ValidatedActionProposal,
    ) -> None:
        if type(decision) is not PolicyDecision:
            raise PermissionError("invalid_policy_decision")
        if decision.policy_version != proposal.binding.policy_version:
            raise PermissionError("policy_version_changed")
        if decision.expires_at <= self._clock.now():
            raise PermissionError("policy_decision_expired")
        if decision.effect is PolicyEffect.ALLOW:
            return
        if decision.effect is PolicyEffect.STEP_UP and decision.required_assurance is not None:
            raise PermissionError(f"{decision.required_assurance.value}_assurance_required")
        raise PermissionError(decision.reason_code)

    @staticmethod
    def _require_proposal_assurance(
        proposal: ValidatedActionProposal,
        auth: AuthContext,
    ) -> None:
        raw_floor = proposal.required_assurance
        if type(raw_floor) is not str:
            raise PermissionError("invalid_proposal_required_assurance")
        try:
            floor = AssuranceLevel(raw_floor)
        except ValueError as exc:
            raise PermissionError("invalid_proposal_required_assurance") from exc
        if not assurance_satisfies(auth.assurance, floor):
            raise PermissionError(f"{floor.value}_assurance_required")

    async def _prepare_external_in_uow(
        self,
        uow: object,
        proposal: ValidatedActionProposal,
        auth: AuthContext,
        registration: ActionProviderRegistration,
    ) -> PreparedExternalExecution:
        if type(auth.grant_id) is not UUID:
            raise PermissionError("external_action_grant_required")
        claims = getattr(uow, "action_execution_claims", None)
        if claims is None:
            raise PermissionError("action_execution_claim_repository_required")
        repository = cast(_ActionExecutionClaimRepositoryPort, claims)
        proposal_id = proposal.draft.proposal_id
        claim = await repository.get_by_proposal(proposal_id)
        claim_created = False
        if claim is None:
            claim, created = await repository.claim(
                proposal_id=proposal_id,
                grant_id=auth.grant_id,
                provider_name=registration.provider_name,
                now=self._clock.now(),
            )
            if type(created) is not bool:
                raise PermissionError("action_execution_claim_state_invalid")
            claim_created = created
        if type(claim) is not ActionExecutionClaim:
            raise PermissionError("action_execution_claim_state_invalid")
        if claim.proposal_id != proposal_id or claim.provider_name != registration.provider_name:
            raise PermissionError("action_execution_claim_conflict")
        if claim.state in {"sent", "ambiguous"}:
            raise PermissionError("execution_ambiguous_requires_reconciliation")
        if claim.state != "pending":
            raise PermissionError("action_execution_claim_state_invalid")
        if claim.grant_id != auth.grant_id:
            raise PermissionError("action_execution_claim_conflict")
        return PreparedExternalExecution(
            claim_id=claim.claim_id,
            proposal_id=claim.proposal_id,
            provider_name=claim.provider_name,
            claim_created=claim_created,
        )

    @staticmethod
    def _require_exact_registration(
        registration: object,
        proposal: ValidatedActionProposal,
    ) -> None:
        if (
            type(registration) is not ActionProviderRegistration
            or registration.action_name != proposal.draft.action_name
        ):
            raise PermissionError("action_provider_registration_changed")


class ActionMutationCoordinator:
    def __init__(
        self,
        *,
        proposals: _ProposalServicePort,
        authentication: _AuthenticationPort,
        executor: _ExecutorPort,
        receipt_audits: _ReceiptAuditMapperPort,
        claim_audits: _ClaimAuditMapperPort,
        audit: _AuditPort,
        history: AcceptedActionApprovalHistoryPort,
        mutation_scope: _MutationScopePort | None = None,
        execution_locks: _ExecutionLockPort | None = None,
    ) -> None:
        self._proposals = proposals
        self._authentication = authentication
        self._executor = executor
        self._receipt_audits = receipt_audits
        self._claim_audits = claim_audits
        self._audit = audit
        self._history = history
        self._scope = mutation_scope
        self._locks = execution_locks if execution_locks is not None else ActionExecutionLocks()

    async def execute(self, proposal_id: UUID, grant_id: UUID) -> ActionReceipt:
        if type(proposal_id) is not UUID or type(grant_id) is not UUID:
            raise TypeError("action execution identifiers must be exact UUID values")
        if self._scope is None:
            raise RuntimeError("action mutation scope is not configured")
        async with self._locks.for_key(proposal_id), self._scope.open() as uow:
            result = await self.execute_in_uow(uow, proposal_id, grant_id)
            await uow.commit()
        if type(result) is ActionReceipt:
            return result
        if type(result) is not PreparedExternalExecution:
            raise PermissionError("action_execution_result_invalid")
        return await self.complete_post_commit(result.claim_id)

    async def require_durable_acceptance_in_uow(
        self,
        uow: _ActionUnitOfWorkPort,
        *,
        proposal_id: UUID,
        grant_id: UUID,
        claim_id: UUID | None,
        provider_name: str | None,
        receipt: ActionReceipt,
    ) -> None:
        if (
            type(proposal_id) is not UUID
            or type(grant_id) is not UUID
            or (claim_id is not None and type(claim_id) is not UUID)
            or (provider_name is not None and (type(provider_name) is not str or not provider_name))
            or ((claim_id is None) != (provider_name is None))
            or type(receipt) is not ActionReceipt
        ):
            raise TypeError("exact durable action acceptance required")
        proposal = await self._require_exact_proposal_in_uow(uow, proposal_id)
        durable = self._executor.require_exact_receipt(
            proposal.validated,
            await uow.action_receipts.get_by_proposal(proposal_id),
        )
        if (
            durable != receipt
            or proposal.status != "executed"
            or proposal.execution_receipt_id != durable.receipt_id
        ):
            raise PermissionError("action_proposal_receipt_mismatch")

        claims = getattr(uow, "action_execution_claims", None)
        if claim_id is None:
            if (
                claims is not None
                and await cast(
                    _ActionExecutionClaimRepositoryPort,
                    claims,
                ).get_by_proposal(proposal_id)
                is not None
            ):
                raise PermissionError("action_execution_claim_receipt_mismatch")
            history_receipt_id = durable.receipt_id
        else:
            if claims is None:
                raise PermissionError("action_execution_claim_repository_required")
            claim = self._require_exact_claim(
                await cast(
                    _ActionExecutionClaimRepositoryPort,
                    claims,
                ).get_by_proposal(proposal_id),
                claim_id=claim_id,
                proposal_id=proposal_id,
                provider_name=provider_name,
                grant_id=grant_id,
            )
            if claim.state != "succeeded" or claim.receipt_id != durable.receipt_id:
                raise PermissionError("action_execution_claim_receipt_mismatch")
            history_receipt_id = None
        await self._history.require_accepted_action_in_uow(
            uow,
            proposal=proposal,
            grant_id=grant_id,
            claim_id=claim_id,
            receipt_id=history_receipt_id,
        )

    async def complete_post_commit(self, claim_id: UUID) -> ActionReceipt:
        if type(claim_id) is not UUID:
            raise TypeError("action execution claim id must be an exact UUID")
        if self._scope is None:
            raise RuntimeError("action mutation scope is not configured")
        async with self._locks.for_key(claim_id):
            async with self._scope.open() as uow:
                claim = self._require_exact_claim(
                    await uow.action_execution_claims.lock(claim_id),
                    claim_id=claim_id,
                )
                proposal = await self._require_exact_proposal_in_uow(
                    uow,
                    claim.proposal_id,
                )
                await self._history.require_accepted_action_in_uow(
                    uow, proposal=proposal, claim_id=claim.claim_id, receipt_id=None
                )
                if claim.state == "succeeded":
                    return await self._require_succeeded_receipt_in_uow(
                        uow,
                        claim,
                        proposal,
                    )
                if claim.state in {
                    "cancelled_subject_revoked",
                    "settled_subject_revoked",
                }:
                    raise PermissionError("current_subject_authority_required")
                if claim.state not in {"pending", "sent", "ambiguous"}:
                    raise PermissionError("external_execution_claim_state_invalid")
                try:
                    auth = _require_exact_auth_context(
                        await self._authentication.require_consumed_context_in_uow(
                            uow,
                            claim.grant_id,
                            proposal.validated.binding,
                        ),
                        grant_id=claim.grant_id,
                        binding=proposal.validated.binding,
                    )
                    current = await self._proposals.require_pending_current_in_uow(
                        uow,
                        claim.proposal_id,
                        proposal.validated.binding,
                    )
                except PermissionError as error:
                    if str(error) != "current_subject_authority_required":
                        raise
                    recovered = await self._try_finalize_authority_lost_self_delete_in_uow(
                        uow,
                        claim,
                        proposal,
                    )
                    if recovered is not None:
                        await uow.commit()
                        return recovered
                    disposed = self._require_exact_claim(
                        await uow.action_execution_claims.dispose_subject_revoked(
                            claim.claim_id,
                            self._executor.now(),
                        ),
                        claim_id=claim.claim_id,
                        proposal_id=claim.proposal_id,
                        provider_name=claim.provider_name,
                        grant_id=claim.grant_id,
                    )
                    expected_state = (
                        "cancelled_subject_revoked"
                        if claim.state == "pending"
                        else "settled_subject_revoked"
                    )
                    if disposed.state != expected_state:
                        raise PermissionError("external_execution_claim_state_invalid") from error
                    await uow.commit()
                    raise
                if type(current) is not StagedActionProposal or current != proposal:
                    raise PermissionError("action_proposal_row_invalid")
                registration = await self._executor.require_external_completion_in_uow(
                    uow,
                    proposal.validated,
                    auth,
                    claim.provider_name,
                )
                if type(registration) is not ActionProviderRegistration:
                    raise PermissionError("action_provider_registration_changed")
                prepared = PreparedExternalExecution(
                    claim_id=claim.claim_id,
                    proposal_id=claim.proposal_id,
                    provider_name=claim.provider_name,
                    claim_created=False,
                )
                durable_receipt = await uow.action_receipts.get_optional_by_proposal(
                    claim.proposal_id
                )
                if durable_receipt is not None:
                    finalized = await self._finalize_external_in_uow(
                        uow,
                        prepared,
                        proposal,
                        auth,
                        ExternalActionCompletion(receipt=durable_receipt),
                    )
                    await uow.commit()
                    if finalized == _ACTION_RESULT_CANCELLED_OUTCOME:
                        raise PermissionError("action_result_cancelled")
                    if type(finalized) is not ActionReceipt:
                        raise PermissionError("action_execution_result_invalid")
                    return finalized
                if (
                    claim.state in {"sent", "ambiguous"}
                    and registration.replay_policy != "idempotent_resume"
                ):
                    raise PermissionError("execution_ambiguous_requires_reconciliation")
                if claim.state == "pending":
                    sent = self._require_exact_claim(
                        await uow.action_execution_claims.mark_sent(
                            claim.claim_id,
                            self._executor.now(),
                        ),
                        claim_id=claim.claim_id,
                        proposal_id=claim.proposal_id,
                        provider_name=claim.provider_name,
                        grant_id=claim.grant_id,
                    )
                    if sent.state != "sent":
                        raise PermissionError("external_execution_claim_state_invalid")
                    await self._audit.append(
                        uow,
                        self._claim_audits.sent(sent, proposal, auth),
                    )
                    await uow.commit()
            execute = getattr(registration.provider, "execute", None)
            if not callable(execute):
                raise PermissionError("action_provider_registration_changed")
            try:
                candidate = await execute(proposal.validated, auth)
                completion = self._require_external_completion(
                    proposal.validated,
                    auth,
                    candidate,
                )
            except BaseException as error:
                await self._record_ambiguous_after_send(
                    prepared,
                    proposal,
                    auth,
                    error,
                )
                self._raise_ambiguous(error)
            try:
                return await self._finalize_external(prepared, proposal, auth, completion)
            except BaseException as error:
                if type(error) is PermissionError and str(error) == "action_result_cancelled":
                    raise
                await self._record_ambiguous_after_send(
                    prepared,
                    proposal,
                    auth,
                    error,
                )
                self._raise_ambiguous(error)
        raise AssertionError("unreachable external execution state")

    async def _try_finalize_authority_lost_self_delete_in_uow(
        self,
        uow: _ActionUnitOfWorkPort,
        claim: ActionExecutionClaim,
        proposal: StagedActionProposal,
    ) -> ActionReceipt | None:
        if claim.state not in {"sent", "ambiguous"}:
            return None
        if proposal.status != "pending" or proposal.execution_receipt_id is not None:
            return None
        recover_auth = getattr(
            self._authentication,
            "require_consumed_self_delete_context_after_revocation_in_uow",
            None,
        )
        if not callable(recover_auth):
            return None
        try:
            auth = _require_exact_auth_context(
                await recover_auth(
                    uow,
                    claim.grant_id,
                    proposal.validated.binding,
                ),
                grant_id=claim.grant_id,
                binding=proposal.validated.binding,
            )
            receipt = await self._executor.recover_external_receipt_after_authority_loss_in_uow(
                uow,
                proposal.validated,
                auth,
                claim,
            )
        except PermissionError:
            return None
        prepared = PreparedExternalExecution(
            claim_id=claim.claim_id,
            proposal_id=claim.proposal_id,
            provider_name=claim.provider_name,
            claim_created=False,
        )
        finalized = await self._finalize_external_in_uow(
            uow,
            prepared,
            proposal,
            auth,
            ExternalActionCompletion(receipt=receipt),
        )
        if finalized == _ACTION_RESULT_CANCELLED_OUTCOME:
            raise PermissionError("action_result_cancelled")
        if type(finalized) is not ActionReceipt:
            raise PermissionError("action_execution_result_invalid")
        return finalized

    async def execute_in_uow(
        self,
        uow: _ActionUnitOfWorkPort,
        proposal_id: UUID,
        grant_id: UUID,
    ) -> ActionReceipt | PreparedExternalExecution:
        if type(proposal_id) is not UUID or type(grant_id) is not UUID:
            raise TypeError("action execution identifiers must be exact UUID values")
        proposal = await self._proposals.reload_validated_in_uow(uow, proposal_id)
        if type(proposal) is not StagedActionProposal or proposal.proposal_id != proposal_id:
            raise PermissionError("action_proposal_row_invalid")
        existing = await uow.action_receipts.get_optional_by_proposal(proposal_id)
        if existing is not None:
            exact = self._executor.require_exact_receipt(proposal.validated, existing)
            if proposal.status != "executed" or proposal.execution_receipt_id != exact.receipt_id:
                raise PermissionError("action_proposal_receipt_mismatch")
            claims = getattr(uow, "action_execution_claims", None)
            if claims is not None:
                claim = await cast(
                    _ActionExecutionClaimRepositoryPort,
                    claims,
                ).get_by_proposal(proposal_id)
                if claim is not None:
                    exact_claim = self._require_exact_claim(
                        claim,
                        proposal_id=proposal_id,
                    )
                    if (
                        exact_claim.state != "succeeded"
                        or exact_claim.receipt_id != exact.receipt_id
                    ):
                        raise PermissionError("action_execution_claim_receipt_mismatch")
                    await self._history.require_accepted_action_in_uow(
                        uow, proposal=proposal, claim_id=exact_claim.claim_id, receipt_id=None
                    )
                    if exact_claim.grant_id == grant_id:
                        await self.require_durable_acceptance_in_uow(
                            uow,
                            proposal_id=proposal_id,
                            grant_id=grant_id,
                            claim_id=exact_claim.claim_id,
                            provider_name=exact_claim.provider_name,
                            receipt=exact,
                        )
                    else:
                        _require_exact_auth_context(
                            await self._authentication.consume_in_uow(
                                uow,
                                grant_id,
                                proposal.validated.binding,
                            ),
                            grant_id=grant_id,
                            binding=proposal.validated.binding,
                        )
                    return exact
            original_grant_id = await self._history.require_accepted_action_in_uow(
                uow, proposal=proposal, claim_id=None, receipt_id=exact.receipt_id
            )
            if original_grant_id == grant_id:
                await self.require_durable_acceptance_in_uow(
                    uow,
                    proposal_id=proposal_id,
                    grant_id=grant_id,
                    claim_id=None,
                    provider_name=None,
                    receipt=exact,
                )
            else:
                _require_exact_auth_context(
                    await self._authentication.consume_in_uow(
                        uow,
                        grant_id,
                        proposal.validated.binding,
                    ),
                    grant_id=grant_id,
                    binding=proposal.validated.binding,
                )
            return exact
        claims = getattr(uow, "action_execution_claims", None)
        if claims is not None:
            claim = await cast(
                _ActionExecutionClaimRepositoryPort,
                claims,
            ).get_by_proposal(proposal_id)
            if claim is not None:
                exact_claim = self._require_exact_claim(
                    claim,
                    proposal_id=proposal_id,
                )
                if exact_claim.grant_id != grant_id:
                    raise PermissionError("action_execution_claim_conflict")
                if exact_claim.state == "succeeded":
                    raise PermissionError("action_execution_claim_receipt_mismatch")
                if exact_claim.state in {
                    "cancelled_subject_revoked",
                    "settled_subject_revoked",
                }:
                    raise PermissionError("current_subject_authority_required")
                await self._history.require_accepted_action_in_uow(
                    uow, proposal=proposal, claim_id=exact_claim.claim_id, receipt_id=None
                )
                _require_exact_auth_context(
                    await self._authentication.require_consumed_context_in_uow(
                        uow, grant_id, proposal.validated.binding
                    ),
                    grant_id=grant_id,
                    binding=proposal.validated.binding,
                )
                await self._proposals.require_pending_current_in_uow(
                    uow, proposal_id, proposal.validated.binding
                )
                return PreparedExternalExecution(
                    claim_id=exact_claim.claim_id,
                    proposal_id=exact_claim.proposal_id,
                    provider_name=exact_claim.provider_name,
                    claim_created=False,
                )
        await self._history.require_action_request_in_uow(uow, proposal=proposal)
        auth = _require_exact_auth_context(
            await self._authentication.consume_in_uow(
                uow,
                grant_id,
                proposal.validated.binding,
            ),
            grant_id=grant_id,
            binding=proposal.validated.binding,
        )
        current = await self._proposals.require_pending_current_in_uow(
            uow,
            proposal_id,
            proposal.validated.binding,
        )
        if type(current) is not StagedActionProposal or current != proposal:
            raise PermissionError("action_proposal_row_invalid")
        result = await self._executor.prepare_in_uow(uow, proposal.validated, auth)
        if type(result) is PreparedExternalExecution:
            if result.claim_created:
                claims = getattr(uow, "action_execution_claims", None)
                if claims is None:
                    raise PermissionError("action_execution_claim_repository_required")
                claim = self._require_exact_claim(
                    await cast(
                        _ActionExecutionClaimRepositoryPort,
                        claims,
                    ).get_by_proposal(proposal_id),
                    claim_id=result.claim_id,
                    proposal_id=result.proposal_id,
                    provider_name=result.provider_name,
                    grant_id=grant_id,
                )
                if claim.state != "pending":
                    raise PermissionError("external_execution_claim_state_invalid")
                await self._history.record_accepted_action_in_uow(
                    uow,
                    proposal=proposal,
                    auth=auth,
                    claim_id=claim.claim_id,
                    receipt_id=None,
                    enrollment_id=None,
                )
                await self._audit.append(
                    uow,
                    self._claim_audits.prepared(claim, proposal, auth),
                )
            else:
                await self._history.require_accepted_action_in_uow(
                    uow, proposal=proposal, claim_id=result.claim_id, receipt_id=None
                )
            return result
        if type(result) is not LocalActionExecution:
            raise PermissionError("action_execution_result_invalid")
        result.__post_init__()
        stored, created = await uow.action_receipts.add_or_get_exact(result.receipt)
        exact = self._executor.require_exact_receipt(proposal.validated, stored)
        if not created:
            raise PermissionError("action_receipt_state_conflict")
        await uow.action_proposals.mark_executed(proposal_id, exact.receipt_id)
        await self._history.record_accepted_action_in_uow(
            uow,
            proposal=proposal,
            auth=auth,
            claim_id=None,
            receipt_id=exact.receipt_id,
            enrollment_id=result.enrollment_id,
        )
        await self._audit.append(uow, self._receipt_audits.to_audit_draft(exact, auth))
        return exact

    async def _require_exact_proposal_in_uow(
        self,
        uow: _ActionUnitOfWorkPort,
        proposal_id: UUID,
    ) -> StagedActionProposal:
        proposal = await self._proposals.reload_validated_in_uow(uow, proposal_id)
        if type(proposal) is not StagedActionProposal or proposal.proposal_id != proposal_id:
            raise PermissionError("action_proposal_row_invalid")
        return proposal

    async def _require_succeeded_receipt_in_uow(
        self,
        uow: _ActionUnitOfWorkPort,
        claim: ActionExecutionClaim,
        proposal: StagedActionProposal,
    ) -> ActionReceipt:
        receipt = self._executor.require_exact_receipt(
            proposal.validated,
            await uow.action_receipts.get_by_proposal(claim.proposal_id),
        )
        if (
            claim.receipt_id != receipt.receipt_id
            or proposal.status != "executed"
            or proposal.execution_receipt_id != receipt.receipt_id
        ):
            raise PermissionError("action_execution_claim_receipt_mismatch")
        return receipt

    async def _finalize_external(
        self,
        prepared: PreparedExternalExecution,
        proposal: StagedActionProposal,
        auth: AuthContext,
        completion: ExternalActionCompletion,
    ) -> ActionReceipt:
        if self._scope is None:
            raise RuntimeError("action mutation scope is not configured")
        async with self._scope.open() as uow:
            outcome = await self._finalize_external_in_uow(
                uow,
                prepared,
                proposal,
                auth,
                completion,
            )
            await uow.commit()
        if outcome == _ACTION_RESULT_CANCELLED_OUTCOME:
            raise PermissionError("action_result_cancelled")
        if type(outcome) is not ActionReceipt:
            raise PermissionError("action_execution_result_invalid")
        return outcome

    async def _finalize_external_in_uow(
        self,
        uow: _ActionUnitOfWorkPort,
        prepared: PreparedExternalExecution,
        proposal: StagedActionProposal,
        auth: AuthContext,
        completion: ExternalActionCompletion,
    ) -> _ExternalFinalizeOutcome:
        claim = self._require_exact_claim(
            await uow.action_execution_claims.lock(prepared.claim_id),
            claim_id=prepared.claim_id,
            proposal_id=prepared.proposal_id,
            provider_name=prepared.provider_name,
            grant_id=auth.grant_id,
        )
        if proposal.proposal_id != claim.proposal_id:
            raise PermissionError("action_proposal_row_invalid")
        await self._history.require_accepted_action_in_uow(
            uow, proposal=proposal, claim_id=claim.claim_id, receipt_id=None
        )
        if claim.state not in {"sent", "ambiguous"}:
            raise PermissionError("external_execution_claim_state_invalid")
        exact_receipt = self._executor.require_exact_receipt(
            proposal.validated,
            completion.receipt,
        )
        result = None
        if completion.result is not None:
            result = self._require_external_result(
                proposal.validated,
                auth,
                exact_receipt,
                completion.result,
                require_published=False,
            )
        stored, _created = await uow.action_receipts.add_or_get_exact(exact_receipt)
        exact_stored = self._executor.require_exact_receipt(
            proposal.validated,
            stored,
        )
        succeeded = self._require_exact_claim(
            await uow.action_execution_claims.mark_succeeded(
                claim.claim_id,
                exact_stored.receipt_id,
                self._executor.now(),
            ),
            claim_id=claim.claim_id,
            proposal_id=claim.proposal_id,
            provider_name=claim.provider_name,
            grant_id=claim.grant_id,
        )
        if succeeded.state != "succeeded" or succeeded.receipt_id != exact_stored.receipt_id:
            raise PermissionError("external_execution_claim_state_invalid")
        await uow.action_proposals.mark_executed(
            proposal.proposal_id,
            exact_stored.receipt_id,
        )
        await self._audit.append(
            uow,
            self._receipt_audits.to_audit_draft(exact_stored, auth),
        )
        if result is not None:
            published = await _action_results_in_uow(uow).publish_once_in_uow(result)
            if published == _ACTION_RESULT_CANCELLED_OUTCOME:
                return _ACTION_RESULT_CANCELLED_OUTCOME
            if type(published) is not ActionResult:
                raise PermissionError("action_execution_result_invalid")
            self._require_external_result(
                proposal.validated,
                auth,
                exact_stored,
                published,
                require_published=True,
            )
        return exact_stored

    async def _record_ambiguous_after_send(
        self,
        prepared: PreparedExternalExecution,
        proposal: StagedActionProposal,
        auth: AuthContext,
        primary: BaseException,
    ) -> None:
        if self._scope is None:
            return
        try:
            async with self._scope.open() as uow:
                claim = self._require_exact_claim(
                    await uow.action_execution_claims.lock(prepared.claim_id),
                    claim_id=prepared.claim_id,
                    proposal_id=prepared.proposal_id,
                    provider_name=prepared.provider_name,
                    grant_id=auth.grant_id,
                )
                if proposal.proposal_id != claim.proposal_id:
                    raise PermissionError("action_proposal_row_invalid")
                await self._history.require_accepted_action_in_uow(
                    uow, proposal=proposal, claim_id=claim.claim_id, receipt_id=None
                )
                if claim.state == "succeeded":
                    return
                if claim.state == "sent":
                    ambiguous, changed = await uow.action_execution_claims.mark_ambiguous_once(
                        claim.claim_id,
                        self._executor.now(),
                    )
                    if type(changed) is not bool:
                        raise PermissionError("external_execution_claim_state_invalid")
                    exact = self._require_exact_claim(
                        ambiguous,
                        claim_id=claim.claim_id,
                        proposal_id=claim.proposal_id,
                        provider_name=claim.provider_name,
                        grant_id=claim.grant_id,
                    )
                    if exact.state != "ambiguous":
                        raise PermissionError("external_execution_claim_state_invalid")
                    if changed:
                        await self._audit.append(
                            uow,
                            self._claim_audits.ambiguous(exact, proposal, auth),
                        )
                    await uow.commit()
                elif claim.state != "ambiguous":
                    raise PermissionError("external_execution_claim_state_invalid")
        except BaseException as cleanup_error:
            if cleanup_error is not primary:
                primary.add_note(
                    "failed to persist ambiguous external execution state: "
                    f"{type(cleanup_error).__name__}: {cleanup_error}"
                )

    @staticmethod
    def _require_external_completion(
        proposal: ValidatedActionProposal,
        auth: AuthContext,
        candidate: object,
    ) -> ExternalActionCompletion:
        if type(candidate) is ActionReceipt:
            return ExternalActionCompletion(
                receipt=candidate,
            )
        if type(candidate) is not ExternalActionCompletion:
            raise PermissionError("action_execution_result_invalid")
        if candidate.result is not None:
            ActionMutationCoordinator._require_external_result(
                proposal,
                auth,
                candidate.receipt,
                candidate.result,
                require_published=False,
            )
        return candidate

    @staticmethod
    def _require_external_result(
        proposal: ValidatedActionProposal,
        auth: AuthContext,
        receipt: ActionReceipt,
        result: object,
        *,
        require_published: bool,
    ) -> ActionResult:
        if type(proposal) is not ValidatedActionProposal or type(auth) is not AuthContext:
            raise PermissionError("validated_action_and_auth_required")
        if type(receipt) is not ActionReceipt or type(result) is not ActionResult:
            raise PermissionError("action_result_binding_mismatch")
        if (
            result.proposal_id != proposal.draft.proposal_id
            or result.idempotency_key != proposal.draft.idempotency_key
            or result.subject_id != auth.subject_id
            or result.grant_id != auth.grant_id
            or result.receipt_id != receipt.receipt_id
            or result.receipt != receipt
        ):
            raise PermissionError("action_result_binding_mismatch")
        ActionMutationCoordinator._require_external_result_metadata(proposal, result)
        ActionMutationCoordinator._require_external_result_payload(proposal, result)
        if (
            result.cache_control != "no-store"
            or result.expires_at != receipt.occurred_at + _EXTERNAL_RESULT_TTL
            or type(result.filename) is not str
            or not 1 <= len(result.filename) <= _MAX_EXTERNAL_RESULT_FILENAME_CHARS
        ):
            raise PermissionError("action_result_binding_mismatch")
        _require_external_result_document(result.document, require_immutable=not require_published)
        if require_published and (
            type(result.token) is not str
            or not result.token
            or type(result.content_disposition) is not str
            or not result.content_disposition
        ):
            raise PermissionError("action_result_token_invalid")
        if not require_published and (
            result.token is not None or result.content_disposition is not None
        ):
            raise PermissionError("action_result_token_invalid")
        return result

    @staticmethod
    def _require_external_result_metadata(
        proposal: ValidatedActionProposal,
        result: ActionResult,
    ) -> None:
        draft = proposal.draft
        if draft.action_name == "memory.export":
            if (
                type(draft) is not MemoryActionDraft
                or draft.memory_id is None
                or draft.expected_version is None
                or result.memory_id != draft.memory_id
                or result.memory_id != draft.resource_id
                or result.memory_version != draft.expected_version
                or result.profile_id != draft.subject_id
            ):
                raise PermissionError("action_result_binding_mismatch")
            return
        if draft.action_name == "profile.export":
            if (
                type(draft) is not ProfileActionDraft
                or result.profile_id != draft.subject_id
                or result.profile_id != draft.resource_id
                or result.memory_id is not None
                or result.memory_version is not None
            ):
                raise PermissionError("action_result_binding_mismatch")
            return
        if (
            result.memory_id is not None
            or result.memory_version is not None
            or result.profile_id is not None
        ):
            raise PermissionError("action_result_binding_mismatch")

    @staticmethod
    def _require_external_result_payload(
        proposal: ValidatedActionProposal,
        result: ActionResult,
    ) -> None:
        if proposal.draft.action_name == "profile.export":
            if (
                result.media_type != _PROFILE_EXPORT_RESULT_MEDIA_TYPE
                or result.filename != _PROFILE_EXPORT_RESULT_FILENAME
                or type(result.payload) is not bytes
                or not result.payload.startswith(_PROFILE_EXPORT_RESULT_MAGIC)
            ):
                raise PermissionError("action_result_binding_mismatch")
            return
        if result.media_type != _EXTERNAL_RESULT_MEDIA_TYPE or result.payload is not None:
            raise PermissionError("action_result_binding_mismatch")

    @staticmethod
    def _raise_ambiguous(error: BaseException) -> None:
        if isinstance(error, (asyncio.CancelledError, KeyboardInterrupt, SystemExit)):
            raise error
        raise PermissionError("execution_ambiguous_requires_reconciliation") from error

    @staticmethod
    def _require_exact_claim(
        claim: object,
        *,
        claim_id: UUID | None = None,
        proposal_id: UUID | None = None,
        provider_name: str | None = None,
        grant_id: UUID | None = None,
    ) -> ActionExecutionClaim:
        if type(claim) is not ActionExecutionClaim:
            raise PermissionError("action_execution_claim_state_invalid")
        if (
            (claim_id is not None and claim.claim_id != claim_id)
            or (proposal_id is not None and claim.proposal_id != proposal_id)
            or (provider_name is not None and claim.provider_name != provider_name)
            or (grant_id is not None and claim.grant_id != grant_id)
        ):
            raise PermissionError("action_execution_claim_state_invalid")
        return claim


def _action_results_in_uow(uow: _ActionUnitOfWorkPort) -> _ActionResultRepositoryPort:
    repository = getattr(uow, "action_results", None)
    publish = getattr(repository, "publish_once_in_uow", None)
    if repository is None or not callable(publish):
        raise PermissionError("action_result_repository_required")
    return cast(_ActionResultRepositoryPort, repository)


def _require_external_result_document(
    document: object,
    *,
    require_immutable: bool,
) -> None:
    if require_immutable and not _is_immutable_json_value(document):
        raise PermissionError("action_result_document_mismatch")
    ready = _plain_json_value(document)
    if not isinstance(ready, dict):
        raise PermissionError("action_result_document_mismatch")
    try:
        encoded = json.dumps(
            ready,
            allow_nan=False,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise PermissionError("action_result_document_mismatch") from exc
    if len(encoded) > _MAX_EXTERNAL_RESULT_DOCUMENT_BYTES:
        raise PermissionError("action_result_document_mismatch")


def _plain_json_value(value: object) -> object:
    if type(value) in {str, int, float, bool} or value is None:
        return value
    if isinstance(value, MappingProxyType):
        return {
            key: _plain_json_value(item) for key, item in cast(Mapping[str, object], value).items()
        }
    if isinstance(value, dict):
        result: dict[str, object] = {}
        for key, item in value.items():
            if type(key) is not str:
                raise TypeError("action result document keys must be text")
            result[key] = _plain_json_value(item)
        return result
    if type(value) is tuple:
        return [_plain_json_value(item) for item in cast(tuple[object, ...], value)]
    if type(value) is list:
        return [_plain_json_value(item) for item in cast(list[object], value)]
    raise TypeError("action result document must be JSON compatible")


def _is_immutable_json_value(value: object) -> bool:
    if type(value) in {str, int, float, bool} or value is None:
        return True
    if type(value) is not _MAPPING_PROXY_TYPE and type(value) is not tuple:
        return False
    if type(value) is _MAPPING_PROXY_TYPE:
        for key, item in cast(Mapping[object, object], value).items():
            if type(key) is not str or not _is_immutable_json_value(item):
                return False
        return True
    return all(_is_immutable_json_value(item) for item in cast(tuple[object, ...], value))
