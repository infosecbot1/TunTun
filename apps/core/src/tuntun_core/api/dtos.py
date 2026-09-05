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

BUDGET_SOFT_LIMIT_MICROS_SGD: Final = 100_000_000
BUDGET_HARD_LIMIT_MICROS_SGD: Final = 150_000_000
ONE_TIME_DOWNLOAD_TOKEN_PATTERN: Final = r"^[A-Za-z0-9_-]+$"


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
    hard_limit_micros_sgd: Annotated[
        int,
        Field(ge=BUDGET_SOFT_LIMIT_MICROS_SGD, le=BUDGET_HARD_LIMIT_MICROS_SGD),
    ]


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
    one_time_token: Annotated[
        str,
        Field(min_length=32, max_length=512, pattern=ONE_TIME_DOWNLOAD_TOKEN_PATTERN),
    ]
    expires_in_seconds: Literal[60]


DOMAIN_MUTATION_REQUEST_MODELS: Final[tuple[type[OwnerApiModel], ...]] = (
    BoundMutationRequest,
    BudgetPatchRequest,
    PrivacyActivateRequest,
    PrivacyDeactivateRequest,
    ProfileDeleteRequest,
)

PREEMPTIVE_PRIVACY_REQUEST_MODELS: Final[tuple[type[PreemptivePrivacyMutationRequest], ...]] = (
    PrivacyActivateRequest,
)

__all__ = (
    "AcceptedOperationView",
    "BUDGET_HARD_LIMIT_MICROS_SGD",
    "BUDGET_SOFT_LIMIT_MICROS_SGD",
    "BoundMutationRequest",
    "BudgetPatchRequest",
    "DOMAIN_MUTATION_REQUEST_MODELS",
    "ONE_TIME_DOWNLOAD_TOKEN_PATTERN",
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
