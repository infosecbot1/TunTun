from __future__ import annotations

from typing import Annotated, Final, Literal
from uuid import UUID

from pydantic import AwareDatetime, Field
from tuntun_contracts.base import ContractModel

type StepUpRequiredAssurance = Literal[
    "confirmed",
    "pin_verified",
    "passkey_verified",
    "recovery_verified",
]


class OwnerApiModel(ContractModel):
    """Base class for owner-console wire DTOs."""


class BoundMutationRequest(OwnerApiModel):
    idempotency_key: UUID
    step_up_grant_id: UUID | None


class PreemptivePrivacyMutationRequest(OwnerApiModel):
    idempotency_key: UUID
    step_up_grant_id: None


class PrivacyActivateRequest(PreemptivePrivacyMutationRequest):
    reason_code: Literal["owner_console", "suspected_exposure"]


class PrivacyDeactivateRequest(BoundMutationRequest):
    pass


class BudgetPatchRequest(BoundMutationRequest):
    hard_limit_micros_sgd: Annotated[int, Field(ge=1)]


class ProfileDeleteRequest(BoundMutationRequest):
    pass


class StepUpRequiredView(OwnerApiModel):
    code: Literal["step_up_required"]
    prepared_mutation_id: UUID
    idempotency_key: UUID
    required_assurance: StepUpRequiredAssurance
    display_text: Annotated[str, Field(min_length=1, max_length=256)]


class StepUpGrantView(OwnerApiModel):
    step_up_grant_id: UUID
    expires_at: AwareDatetime


class AcceptedOperationView(OwnerApiModel):
    operation_id: UUID
    state: Literal["accepted", "pending", "external_pending", "executed"]


class OneTimeDownloadView(OwnerApiModel):
    one_time_token: Annotated[str, Field(min_length=32, max_length=512)]
    expires_in_seconds: Annotated[int, Field(ge=1, le=3_600)]


DOMAIN_MUTATION_REQUEST_MODELS: Final[tuple[type[OwnerApiModel], ...]] = (
    BoundMutationRequest,
    BudgetPatchRequest,
    PreemptivePrivacyMutationRequest,
    PrivacyActivateRequest,
    PrivacyDeactivateRequest,
    ProfileDeleteRequest,
)

PREEMPTIVE_PRIVACY_REQUEST_MODELS: Final[tuple[type[PreemptivePrivacyMutationRequest], ...]] = (
    PrivacyActivateRequest,
)

__all__ = (
    "AcceptedOperationView",
    "BoundMutationRequest",
    "BudgetPatchRequest",
    "DOMAIN_MUTATION_REQUEST_MODELS",
    "OneTimeDownloadView",
    "OwnerApiModel",
    "PREEMPTIVE_PRIVACY_REQUEST_MODELS",
    "PreemptivePrivacyMutationRequest",
    "PrivacyActivateRequest",
    "PrivacyDeactivateRequest",
    "ProfileDeleteRequest",
    "StepUpGrantView",
    "StepUpRequiredAssurance",
    "StepUpRequiredView",
)
