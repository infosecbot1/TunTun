from __future__ import annotations

from typing import Protocol

from tuntun_contracts.actions import ActionBinding, IdentityActionDraft, ValidatedActionProposal
from tuntun_contracts.base import Commitment
from tuntun_contracts.policy import AuthContext
from tuntun_core.domain.profile import (
    CancelEnrollment,
    EnrollmentSession,
    Modality,
    RequestEnrollment,
)
from tuntun_core.services.actions.local_execution import LocalActionExecution
from tuntun_core.services.actions.parameter_binding import (
    ActionBindingVerifier,
    ActionResourceScopeBuilder,
)
from tuntun_core.services.actions.providers.timer import ActionReceiptFactoryPort
from tuntun_core.services.actions.receipts import ActionReceiptValidator
from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWork


class EnrollmentActionServicePort(Protocol):
    async def request_in_uow(
        self, uow: IdentityUnitOfWork, command: RequestEnrollment, auth: AuthContext
    ) -> EnrollmentSession: ...

    async def cancel_in_uow(
        self, uow: IdentityUnitOfWork, command: CancelEnrollment, auth: AuthContext
    ) -> EnrollmentSession: ...


class IdentityLocalActionProvider:
    provider_name = "identity"
    action_names = frozenset({"identity.enroll", "identity.enrollment.cancel"})

    def __init__(
        self, enrollments: EnrollmentActionServicePort, receipts: ActionReceiptFactoryPort
    ) -> None:
        self._enrollments = enrollments
        self._receipts = receipts

    async def execute_in_uow(
        self, uow: IdentityUnitOfWork, proposal: ValidatedActionProposal, auth: AuthContext
    ) -> LocalActionExecution:
        closed = self._require_operation(proposal, auth)
        draft = closed.draft
        assert type(draft) is IdentityActionDraft
        assert draft.subject_id is not None
        if draft.action_name == "identity.enroll":
            assert draft.modality is not None
            assert draft.expected_profile_version is not None
            assert draft.expected_consent_receipt_id is not None
            assert draft.reenrollment_days is not None
            result = await self._enrollments.request_in_uow(
                uow,
                RequestEnrollment(
                    subject_id=draft.subject_id,
                    modality=Modality(draft.modality),
                    expected_profile_version=draft.expected_profile_version,
                    expected_consent_receipt_id=draft.expected_consent_receipt_id,
                    action_binding=closed.binding,
                    reenrollment_days=draft.reenrollment_days,
                ),
                auth,
            )
        else:
            assert draft.enrollment_id is not None
            result = await self._enrollments.cancel_in_uow(
                uow,
                CancelEnrollment(
                    subject_id=draft.subject_id,
                    enrollment_id=draft.enrollment_id,
                    action_binding=closed.binding,
                ),
                auth,
            )
        session = self._require_result(result, closed, draft)
        receipt = self._receipts.executed(closed, provider_name=self.provider_name)
        exact_receipt = ActionReceiptValidator().require_exact(
            receipt,
            proposal_id=closed.binding.proposal_id,
            household_id=closed.binding.household_id,
            action_name=closed.binding.action_name,
            resource_scope=closed.resource_scope,
            resource_id=closed.binding.resource_id,
            idempotency_key=closed.binding.idempotency_key,
        )
        return LocalActionExecution(
            exact_receipt, session.id if draft.action_name == "identity.enroll" else None
        )

    @staticmethod
    def _require_operation(
        proposal: ValidatedActionProposal, auth: AuthContext
    ) -> ValidatedActionProposal:
        if (
            type(proposal) is not ValidatedActionProposal
            or type(proposal.draft) is not IdentityActionDraft
            or proposal.draft.action_name not in IdentityLocalActionProvider.action_names
            or type(proposal.binding) is not ActionBinding
            or type(proposal.binding.parameter_commitment) is not Commitment
            or type(proposal.draft.parameters_commitment) is not Commitment
            or type(auth) is not AuthContext
            or type(auth.binding) is not ActionBinding
            or type(auth.binding.parameter_commitment) is not Commitment
        ):
            raise PermissionError("action_provider_operation_mismatch")
        closed = ValidatedActionProposal.model_validate(
            proposal.model_dump(mode="python"), strict=True
        )
        exact_auth = AuthContext.model_validate(auth.model_dump(mode="python"), strict=True)
        if closed != proposal or exact_auth != auth:
            raise PermissionError("action_provider_operation_mismatch")
        if closed.resource_scope != ActionResourceScopeBuilder().build(closed.draft):
            raise PermissionError("action_provider_operation_mismatch")
        ActionBindingVerifier().require_exact(closed.binding, exact_auth.binding)
        return closed

    @staticmethod
    def _require_result(
        result: EnrollmentSession, proposal: ValidatedActionProposal, draft: IdentityActionDraft
    ) -> EnrollmentSession:
        if type(result) is not EnrollmentSession:
            raise PermissionError("identity_enrollment_result_mismatch")
        exact = EnrollmentSession.model_validate(
            {field: getattr(result, field) for field in EnrollmentSession.model_fields},
            strict=True,
        )
        if (
            exact != result
            or exact.household_id != proposal.binding.household_id
            or exact.subject_id != draft.subject_id
        ):
            raise PermissionError("identity_enrollment_result_mismatch")
        if draft.action_name == "identity.enroll":
            assert draft.modality is not None
            matches = (
                exact.state == "requested"
                and exact.modality is Modality(draft.modality)
                and exact.consent_receipt_id == draft.expected_consent_receipt_id
                and exact.reenrollment_days == draft.reenrollment_days
            )
        else:
            matches = exact.state == "cancelled" and exact.id == draft.enrollment_id
        if not matches:
            raise PermissionError("identity_enrollment_result_mismatch")
        return exact
