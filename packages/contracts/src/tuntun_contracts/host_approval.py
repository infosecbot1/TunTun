from __future__ import annotations

from collections.abc import Mapping
from datetime import timedelta
from typing import Annotated, Any, Literal, Self

from pydantic import AwareDatetime, Field, field_validator, model_validator

from .base import ContractModel, canonical_bytes, validate_canonical_base64

Digest = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
TargetId = Annotated[str, Field(pattern=r"^target:[A-Za-z0-9_-]{8,64}$")]


class DarwinTrustedSystemExecutableDigests(ContractModel):
    uname: Digest
    id: Digest
    fdesetup: Digest
    security: Digest
    route: Digest
    ipconfig: Digest
    stat: Digest
    plutil: Digest
    lsof: Digest


class LinuxTrustedSystemExecutableDigests(ContractModel):
    uname: Digest
    id: Digest
    stat: Digest


class _TrustedExecutionClosureBase(ContractModel):
    python_sha256: Digest
    runtime_manifest_sha256: Digest
    preflight_runtime_tar_sha256: Digest
    native_spawn_bridge_sha256: Digest


class DarwinTrustedExecutionClosure(_TrustedExecutionClosureBase):
    platform_id: Literal["darwin-arm64", "darwin-x86_64"]
    system_executable_sha256: DarwinTrustedSystemExecutableDigests


class LinuxTrustedExecutionClosure(_TrustedExecutionClosureBase):
    platform_id: Literal["linux-x86_64"]
    system_executable_sha256: LinuxTrustedSystemExecutableDigests


TrustedExecutionClosure = Annotated[
    DarwinTrustedExecutionClosure | LinuxTrustedExecutionClosure,
    Field(discriminator="platform_id"),
]


class TrustedHostAuthorityRecord(ContractModel):
    schema_version: Literal["1.0"]
    purpose: Literal["phase1.household-core.preflight.v1"]
    authority_generation: Annotated[int, Field(ge=1, le=2**31 - 1)]
    target_id: TargetId
    approval_commitment_sha256: Digest
    target_public_key_sha256: Digest
    valid_from: AwareDatetime
    valid_until: AwareDatetime
    source_policy_sha256: Digest
    execution_closure: TrustedExecutionClosure

    @model_validator(mode="after")
    def bounded_validity(self) -> Self:
        if self.valid_until <= self.valid_from:
            raise ValueError("trusted host authority validity invalid")
        if self.valid_until - self.valid_from > timedelta(days=90):
            raise ValueError("trusted host authority validity invalid")
        return self


class SignedTrustedHostAuthorityRecord(ContractModel):
    record: TrustedHostAuthorityRecord
    owner_key_id: Annotated[str, Field(pattern=r"^owner:authority:v[1-9][0-9]{0,8}$")]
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
        return b"tuntun:trusted-host-authority:v1\0" + canonical_bytes(self.record)


__all__ = (
    "DarwinTrustedExecutionClosure",
    "DarwinTrustedSystemExecutableDigests",
    "Digest",
    "LinuxTrustedExecutionClosure",
    "LinuxTrustedSystemExecutableDigests",
    "SignedTrustedHostAuthorityRecord",
    "TargetId",
    "TrustedExecutionClosure",
    "TrustedHostAuthorityRecord",
)
