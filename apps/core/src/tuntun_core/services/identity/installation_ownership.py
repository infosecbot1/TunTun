from __future__ import annotations

import hashlib
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator
from tuntun_contracts.base import canonical_mapping_bytes

Digest = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
Identifier = Annotated[
    str,
    Field(pattern=r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"),
]


class OwnershipIntent(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)
    schema_version: Literal["tuntun.installation-ownership.intent.v1"]
    installation_epoch: Identifier
    database_genesis_id: Identifier
    install_record_id: Identifier
    target_id: Annotated[str, Field(pattern=r"^target:[A-Za-z0-9_-]{8,64}$")]
    target_public_key_sha256: Digest
    approved_uid: Annotated[int, Field(ge=1)]
    home_sha256: Digest
    home_device: Annotated[int, Field(ge=0)]
    home_inode: Annotated[int, Field(gt=0)]
    approval_commitment_sha256: Digest
    source_policy_sha256: Digest
    consumed_claim_sha256: Digest
    preflight_report_sha256: Digest
    candidate_manifest_sha256: Digest

    @field_validator("installation_epoch", "database_genesis_id", "install_record_id")
    @classmethod
    def non_nil_identifiers(cls, value: str) -> str:
        if UUID(value).int == 0 or str(UUID(value)) != value:
            raise ValueError("ownership identifier invalid")
        return value

    def canonical(self) -> bytes:
        return canonical_mapping_bytes(self.model_dump(mode="python"))

    def digest(self) -> str:
        return hashlib.sha256(self.canonical()).hexdigest()


class OwnershipReady(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)
    schema_version: Literal["tuntun.installation-ownership.ready.v1"]
    intent_sha256: Digest
    installation_epoch: Identifier
    database_genesis_id: Identifier

    @field_validator("installation_epoch", "database_genesis_id")
    @classmethod
    def non_nil_identifiers(cls, value: str) -> str:
        if UUID(value).int == 0 or str(UUID(value)) != value:
            raise ValueError("ownership identifier invalid")
        return value

    def canonical(self) -> bytes:
        return canonical_mapping_bytes(self.model_dump(mode="python"))


class OwnershipFence(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)
    schema_version: Literal["tuntun.installation-ownership.closed.v1"]
    first_operation_id: Identifier
    reason: Literal["restore", "rollback", "failed_install", "enrolled", "inconsistent"]

    @field_validator("first_operation_id")
    @classmethod
    def non_nil_identifiers(cls, value: str) -> str:
        if UUID(value).int == 0 or str(UUID(value)) != value:
            raise ValueError("ownership identifier invalid")
        return value

    def canonical(self) -> bytes:
        return canonical_mapping_bytes(self.model_dump(mode="python"))


class SignedOwnershipRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)
    payload_b64: Annotated[str, Field(min_length=4, max_length=24000)]
    signature_b64: Annotated[str, Field(min_length=4, max_length=256)]

    def canonical(self) -> bytes:
        return canonical_mapping_bytes(self.model_dump(mode="python"))
