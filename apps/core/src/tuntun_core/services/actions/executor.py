from __future__ import annotations

import hmac
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID

from pydantic import ValidationError
from tuntun_contracts.actions import ActionBinding, ActionReceipt, ValidatedActionProposal
from tuntun_contracts.base import canonical_bytes
from tuntun_contracts.policy import AuthContext, PolicyDecision, PolicyEffect
from tuntun_core.services.transactions.protocols import AsyncUnitOfWorkProtocol

from .proposals import StagedActionProposal
from .provider_registry import ActionProviderRegistration
from .receipts import ActionReceiptValidator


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


class _ExecutorPort(Protocol):
    async def prepare_in_uow(
        self,
        uow: object,
        proposal: ValidatedActionProposal,
        auth: AuthContext,
    ) -> ActionReceipt | PreparedExternalExecution: ...

    def require_exact_receipt(
        self,
        proposal: ValidatedActionProposal,
        receipt: ActionReceipt,
    ) -> ActionReceipt: ...


class _ActionReceiptRepositoryPort(Protocol):
    async def get_optional_by_proposal(self, proposal_id: UUID) -> ActionReceipt | None: ...

    async def add_or_get_exact(self, receipt: ActionReceipt) -> tuple[ActionReceipt, bool]: ...


class _ActionProposalRepositoryPort(Protocol):
    async def mark_executed(self, proposal_id: UUID, receipt_id: UUID) -> object: ...


class _ActionUnitOfWorkPort(Protocol):
    @property
    def action_receipts(self) -> _ActionReceiptRepositoryPort: ...

    @property
    def action_proposals(self) -> _ActionProposalRepositoryPort: ...


class _ReceiptAuditMapperPort(Protocol):
    def to_audit_draft(self, receipt: ActionReceipt, auth: AuthContext) -> object: ...


class _AuditPort(Protocol):
    async def append(self, uow: object, draft: object) -> None: ...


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


class ActionMutationCoordinatorPort(Protocol):
    async def execute(self, proposal_id: UUID, grant_id: UUID) -> ActionReceipt: ...

    async def execute_in_uow(
        self,
        uow: AsyncUnitOfWorkProtocol,
        proposal_id: UUID,
        grant_id: UUID,
    ) -> ActionReceipt | PreparedExternalExecution: ...

    async def complete_post_commit(self, claim_id: UUID) -> ActionReceipt: ...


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
    ) -> ActionReceipt | PreparedExternalExecution:
        if type(proposal) is not ValidatedActionProposal or type(auth) is not AuthContext:
            raise PermissionError("validated_action_and_auth_required")
        request = self._policy_requests.build(proposal, auth)
        decision = await self._policy.decide_in_uow(uow, request)
        self._require_current_allow(decision, proposal)
        registration = self._providers.get(proposal.draft.action_name)
        self._require_exact_registration(registration, proposal)
        if registration.effect_kind != "database_local":
            raise PermissionError("external_action_execution_not_implemented")
        execute = getattr(registration.provider, "execute_in_uow", None)
        if not callable(execute):
            raise PermissionError("action_provider_not_registered")
        receipt = await execute(uow, proposal, auth)
        return self._receipt_validator.require_exact(
            receipt,
            proposal_id=proposal.draft.proposal_id,
            household_id=proposal.binding.household_id,
            action_name=proposal.draft.action_name,
            resource_scope=proposal.resource_scope,
            resource_id=proposal.draft.resource_id,
            idempotency_key=proposal.draft.idempotency_key,
        )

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
        audit: _AuditPort,
    ) -> None:
        self._proposals = proposals
        self._authentication = authentication
        self._executor = executor
        self._receipt_audits = receipt_audits
        self._audit = audit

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
        auth = _require_exact_auth_context(
            await self._authentication.consume_in_uow(
                uow,
                grant_id,
                proposal.validated.binding,
            ),
            grant_id=grant_id,
            binding=proposal.validated.binding,
        )
        existing = await uow.action_receipts.get_optional_by_proposal(proposal_id)
        if existing is not None:
            exact = self._executor.require_exact_receipt(proposal.validated, existing)
            if (
                proposal.status != "executed"
                or proposal.execution_receipt_id != exact.receipt_id
            ):
                raise PermissionError("action_proposal_receipt_mismatch")
            return exact
        current = await self._proposals.require_pending_current_in_uow(
            uow,
            proposal_id,
            proposal.validated.binding,
        )
        if type(current) is not StagedActionProposal or current != proposal:
            raise PermissionError("action_proposal_row_invalid")
        result = await self._executor.prepare_in_uow(uow, proposal.validated, auth)
        if isinstance(result, PreparedExternalExecution):
            return result
        stored, created = await uow.action_receipts.add_or_get_exact(result)
        exact = self._executor.require_exact_receipt(proposal.validated, stored)
        if not created:
            raise PermissionError("action_receipt_state_conflict")
        await uow.action_proposals.mark_executed(proposal_id, exact.receipt_id)
        await self._audit.append(uow, self._receipt_audits.to_audit_draft(exact, auth))
        return exact
