from __future__ import annotations

import re
from datetime import timedelta
from typing import Annotated, Final, Literal, Self
from uuid import UUID

from pydantic import AwareDatetime, Field, model_validator

from tuntun_contracts.base import Commitment, ContractModel

QWEN_MODEL: Final[Literal["qwen3.7-plus"]] = "qwen3.7-plus"
QWEN_MODEL_SNAPSHOT: Final[Literal["qwen3.7-plus-2026-05-26"]] = "qwen3.7-plus-2026-05-26"
QWEN_REGION: Final[Literal["ap-southeast-1"]] = "ap-southeast-1"
QWEN_ENDPOINT_SOURCE_URL: Final = (
    "https://www.alibabacloud.com/help/en/model-studio/compatibility-of-openai-with-dashscope"
)
QWEN_PRICE_SOURCE_URL: Final = "https://www.alibabacloud.com/help/en/model-studio/model-pricing"
QWEN_TERMS_SOURCE_URL: Final = (
    "https://www.alibabacloud.com/help/en/model-studio/faq-about-alibaba-cloud-model-studio"
)

_WORKSPACE_ID = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")
_RESERVED_SHARED_LABELS = frozenset({"trial", "token-plan", "coding-intl", "dashscope-intl"})
_DIGEST = re.compile(r"^[0-9a-f]{64}$")


def qwen_workspace_base_url(workspace_id: str) -> str:
    if (
        type(workspace_id) is not str
        or _WORKSPACE_ID.fullmatch(workspace_id) is None
        or workspace_id in _RESERVED_SHARED_LABELS
    ):
        raise ValueError("qwen_workspace_or_endpoint_invalid")
    return f"https://{workspace_id}.{QWEN_REGION}.maas.aliyuncs.com/compatible-mode/v1"


class QwenWorkspaceProbeReceiptV1(ContractModel):
    schema_version: Literal["tuntun.qwen-workspace-probe-receipt.v1"]
    receipt_id: UUID
    generation: Annotated[int, Field(ge=1)]
    workspace_id: str
    base_url: Annotated[str, Field(min_length=1, max_length=256)]
    region: Literal["ap-southeast-1"]
    model: Literal["qwen3.7-plus"]
    resolved_model_snapshot: Literal["qwen3.7-plus-2026-05-26"]
    probe_kind: Literal["authenticated_content_free_models_check"]
    probed_at: AwareDatetime
    expires_at: AwareDatetime
    receipt_commitment: Commitment

    @model_validator(mode="after")
    def exact_probe(self) -> Self:
        try:
            expected = qwen_workspace_base_url(self.workspace_id)
        except ValueError as error:
            raise ValueError("qwen_workspace_probe_invalid") from error
        if (
            self.base_url != expected
            or not self.probed_at < self.expires_at
            or self.expires_at - self.probed_at > timedelta(days=7)
        ):
            raise ValueError("qwen_workspace_probe_invalid")
        return self


class QwenEndpointAuthorityV1(ContractModel):
    schema_version: Literal["tuntun.qwen-endpoint-authority.v1"]
    workspace_id: str
    base_url: Annotated[str, Field(min_length=1, max_length=256)]
    region: Literal["ap-southeast-1"]
    model: Literal["qwen3.7-plus"]
    resolved_model_snapshot: Literal["qwen3.7-plus-2026-05-26"]
    workspace_probe_receipt_id: UUID
    workspace_probe_generation: Annotated[int, Field(ge=1)]
    workspace_probe_commitment: Commitment
    workspace_probe_expires_at: AwareDatetime
    owner_passkey_receipt_id: UUID
    endpoint_review_version: Annotated[int, Field(ge=1)]
    endpoint_source_url: Literal[
        "https://www.alibabacloud.com/help/en/model-studio/compatibility-of-openai-with-dashscope"
    ]
    endpoint_source_sha256: Annotated[str, Field(min_length=64, max_length=64)]
    terms_review_version: Annotated[int, Field(ge=1)]
    terms_reviewed_at: AwareDatetime
    terms_source_url: Literal[
        "https://www.alibabacloud.com/help/en/model-studio/faq-about-alibaba-cloud-model-studio"
    ]
    terms_source_sha256: Annotated[str, Field(min_length=64, max_length=64)]
    evaluation_report_commitment: Commitment
    evaluation_report_expires_at: AwareDatetime
    evaluation_prompt_version: Annotated[str, Field(min_length=1, max_length=128)]
    evaluation_prompt_sha256: Annotated[str, Field(min_length=64, max_length=64)]
    pricing_version: Annotated[str, Field(min_length=1, max_length=128)]
    price_source_url: Literal["https://www.alibabacloud.com/help/en/model-studio/model-pricing"]
    price_source_sha256: Annotated[str, Field(min_length=64, max_length=64)]
    pricing_schedule_commitment: Commitment
    fx_micros_sgd_per_usd: Annotated[int, Field(ge=1, le=10_000_000)]
    fx_version: Annotated[str, Field(min_length=1, max_length=128)]
    fx_source: Annotated[str, Field(min_length=1, max_length=256)]
    fx_source_sha256: Annotated[str, Field(min_length=64, max_length=64)]
    fx_effective_at: AwareDatetime
    fx_expires_at: AwareDatetime
    fx_record_commitment: Commitment
    reviewed_at: AwareDatetime
    expires_at: AwareDatetime
    authority_commitment: Commitment

    @model_validator(mode="after")
    def exact_owner_workspace(self) -> Self:
        try:
            expected = qwen_workspace_base_url(self.workspace_id)
        except ValueError as error:
            raise ValueError("qwen_workspace_or_endpoint_invalid") from error
        if (
            self.base_url != expected
            or _DIGEST.fullmatch(self.endpoint_source_sha256) is None
            or _DIGEST.fullmatch(self.terms_source_sha256) is None
            or _DIGEST.fullmatch(self.evaluation_prompt_sha256) is None
            or _DIGEST.fullmatch(self.price_source_sha256) is None
            or _DIGEST.fullmatch(self.fx_source_sha256) is None
            or not self.fx_effective_at < self.fx_expires_at
            or not self.terms_reviewed_at < self.expires_at
            or not self.reviewed_at < self.expires_at
            or self.expires_at > self.workspace_probe_expires_at
            or self.expires_at > self.evaluation_report_expires_at
            or self.expires_at > self.fx_expires_at
            or self.expires_at - self.reviewed_at > timedelta(days=90)
            or self.expires_at - self.terms_reviewed_at > timedelta(days=90)
        ):
            raise ValueError("qwen_workspace_or_endpoint_invalid")
        return self
