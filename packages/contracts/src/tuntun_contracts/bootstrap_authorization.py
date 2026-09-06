from __future__ import annotations

from collections.abc import Mapping
from datetime import timedelta
from typing import Annotated, Any, Literal, Self

from pydantic import AwareDatetime, Field, field_validator, model_validator

from .base import ContractModel, canonical_bytes, validate_canonical_base64
from .host_approval import Digest, TargetId, TrustedExecutionClosure

GitObjectId = Annotated[str, Field(pattern=r"^[0-9a-f]{40}$")]
CandidateVersion = Literal["0.1.0-beta.1"]
ReleaseTag = Literal["v0.1.0-beta.1"]


class BootstrapAuthorizationRecord(ContractModel):
    schema_version: Literal["1.0"]
    purpose: Literal["phase1.household-core.bootstrap.v1"]
    candidate_version: CandidateVersion
    release_tag: ReleaseTag
    authority_generation: Annotated[int, Field(ge=1, le=2**31 - 1)]
    target_id: TargetId
    target_public_key_sha256: Digest
    candidate_commit: GitObjectId
    candidate_tree: GitObjectId
    candidate_manifest_sha256: Digest
    source_policy_sha256: Digest
    preflight_runtime_manifest_sha256: Digest
    preflight_runtime_tar_sha256: Digest
    approval_commitment_sha256: Digest
    execution_closure: TrustedExecutionClosure
    one_use_nonce: Annotated[str, Field(pattern=r"^nonce:[A-Za-z0-9_-]{16,86}$")]
    valid_from: AwareDatetime
    valid_until: AwareDatetime

    @model_validator(mode="after")
    def short_lived(self) -> Self:
        if self.valid_until <= self.valid_from:
            raise ValueError("bootstrap validity invalid")
        if self.valid_until - self.valid_from > timedelta(minutes=15):
            raise ValueError("bootstrap validity invalid")
        if self.execution_closure.runtime_manifest_sha256 != self.preflight_runtime_manifest_sha256:
            raise ValueError("bootstrap execution closure drift")
        if self.execution_closure.preflight_runtime_tar_sha256 != self.preflight_runtime_tar_sha256:
            raise ValueError("bootstrap execution closure drift")
        return self


class SignedBootstrapAuthorization(ContractModel):
    record: BootstrapAuthorizationRecord
    owner_credential_id: Annotated[str, Field(pattern=r"^owner:external:v[1-9][0-9]{0,8}$")]
    owner_presence_receipt_sha256: Digest
    signature_b64: Annotated[str, Field(pattern=r"^[A-Za-z0-9+/]{86}==$")]

    @field_validator("signature_b64")
    @classmethod
    def canonical_signature(cls, value: str) -> str:
        return validate_canonical_base64(value, expected_bytes=64, label="signature")

    def model_copy(self, *, update: Mapping[str, Any] | None = None, deep: bool = False) -> Self:
        if update:
            data = self.model_dump(mode="python")
            data.update(update)
            return type(self).model_validate(data, strict=True)
        return super().model_copy(deep=deep)

    def signing_bytes(self) -> bytes:
        return b"tuntun:bootstrap-authorization:v1\0" + canonical_bytes(self.record)


__all__ = (
    "BootstrapAuthorizationRecord",
    "SignedBootstrapAuthorization",
)
