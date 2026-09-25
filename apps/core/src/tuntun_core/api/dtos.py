from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Annotated, Any, Final, Literal, cast
from uuid import UUID

from pydantic import AwareDatetime, Field, ValidationInfo, field_validator, model_validator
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
_EXACT_LABEL_PATTERN: Final = r"^[^\x00-\x1f\x7f-\x9f]+$"


class OwnerApiModel(ContractModel):
    """Base class for owner-console wire DTOs."""


class BoundMutationRequest(OwnerApiModel):
    idempotency_key: UUID
    step_up_grant_id: UUID | None


class ExactLabelMutationRequest(BoundMutationRequest):
    exact_label: Annotated[
        str,
        Field(strict=True, min_length=1, max_length=128, pattern=_EXACT_LABEL_PATTERN),
    ]

    @model_validator(mode="before")
    @classmethod
    def normalize_and_validate_contract_value(
        cls,
        value: Any,
        info: ValidationInfo,
    ) -> Any:
        normalize = cast(
            Callable[[Any, ValidationInfo], Any],
            super().normalize_and_validate_contract_value,
        )
        if not isinstance(value, Mapping) or "exact_label" not in value:
            return normalize(value, info)
        raw_exact_label = value["exact_label"]
        normalized_input = dict(value)
        del normalized_input["exact_label"]
        normalized = normalize(normalized_input, info)
        if not isinstance(normalized, Mapping):
            return normalized
        result = dict(normalized)
        result["exact_label"] = raw_exact_label
        return result

    @field_validator("exact_label")
    @classmethod
    def exact_label_is_utf8_encodable(cls, value: str) -> str:
        try:
            value.encode("utf-8")
        except UnicodeEncodeError as error:
            raise ValueError("exact_label must be UTF-8 encodable") from error
        return value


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


class ProfileDeleteRequest(ExactLabelMutationRequest):
    pass


class StepUpRequiredView(OwnerApiModel):
    code: Literal["step_up_required"]
    prepared_mutation_id: UUID
    idempotency_key: UUID
    required_assurance: StepUpRequiredAssurance
    display_text: Annotated[str, Field(min_length=1, max_length=256)]

    @model_validator(mode="before")
    @classmethod
    def normalize_and_validate_contract_value(
        cls,
        value: Any,
        info: ValidationInfo,
    ) -> Any:
        normalize = cast(
            Callable[[Any, ValidationInfo], Any],
            super().normalize_and_validate_contract_value,
        )
        if not isinstance(value, Mapping) or "display_text" not in value:
            return normalize(value, info)
        raw_display_text = value["display_text"]
        normalized_input = dict(value)
        del normalized_input["display_text"]
        normalized = normalize(normalized_input, info)
        if not isinstance(normalized, Mapping):
            return normalized
        result = dict(normalized)
        result["display_text"] = raw_display_text
        return result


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
    expires_in_seconds: Annotated[int, Field(strict=True, ge=1, le=60)]


DOMAIN_MUTATION_REQUEST_MODELS: Final[tuple[type[OwnerApiModel], ...]] = (
    BoundMutationRequest,
    BudgetPatchRequest,
    ExactLabelMutationRequest,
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
    "ExactLabelMutationRequest",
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
