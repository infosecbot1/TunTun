from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID

from tuntun_contracts.actions import ActionReceipt, ValidatedActionProposal
from tuntun_contracts.policy import AuthContext, PolicyDecision, PolicyEffect
from tuntun_core.services.transactions.protocols import AsyncUnitOfWorkProtocol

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
