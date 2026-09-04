from __future__ import annotations

import hmac
from dataclasses import dataclass
from datetime import datetime
from typing import Literal
from uuid import UUID

from tuntun_contracts.privacy import PrivacyActivation
from tuntun_core.services.storage_time import utc_storage

from .component_reconciliation import PrivacyAckName, PrivacyComponentAckSet

PrivacyActivationSource = Literal["edge_keyword", "physical_input", "owner_console", "watchdog"]
PrivacyReceiptState = Literal["active", "degraded_local_blocked"]
PrivacyRecoveryState = Literal["queued_job", "global_sweep_required", "startup_global_sweep"]
PrivacyJobState = Literal["pending", "processing", "completed", "failed_corrupt"]
PrivacyComponentState = Literal["pending", "completed"]
PrivacyEffectName = Literal["transport", "budget", "audit"]

RECEIPT_STATES = frozenset(("active", "degraded_local_blocked"))
RECOVERY_STATES = frozenset(("queued_job", "global_sweep_required", "startup_global_sweep"))
JOB_STATES = frozenset(("pending", "processing", "completed", "failed_corrupt"))
COMPONENT_STATES = frozenset(("pending", "completed"))
EFFECT_NAMES: tuple[PrivacyEffectName, ...] = ("transport", "budget", "audit")
_EFFECT_IDEMPOTENCY_ROLES: dict[PrivacyEffectName, str] = {
    "transport": "transport_reconcile",
    "budget": "budget_reconcile",
    "audit": "audit_append",
}


def require_effect_name(value: str) -> PrivacyEffectName:
    if type(value) is not str or value not in EFFECT_NAMES:
        raise ValueError("privacy_job_effect_unknown")
    return value


def privacy_effect_idempotency_key(job_id: UUID, effect_name: str) -> str:
    if type(job_id) is not UUID:
        raise TypeError("privacy job id must be exact UUID")
    effect = require_effect_name(effect_name)
    return f"privacy-job:{job_id}:effect:{_EFFECT_IDEMPOTENCY_ROLES[effect]}"


def privacy_global_effect_idempotency_key(
    base_idempotency_key: str,
    effect_name: str,
) -> str:
    effect = require_effect_name(effect_name)
    if type(base_idempotency_key) is not str or not base_idempotency_key:
        raise ValueError("privacy global effect idempotency key required")
    return f"{base_idempotency_key}:effect:{_EFFECT_IDEMPOTENCY_ROLES[effect]}"


class PrivacyJobCorrupt(RuntimeError):
    """A persisted privacy post-response row failed closed during projection."""


class PrivacyJobCollision(RuntimeError):
    """An idempotency key or receipt id belongs to a different privacy job."""


class PrivacyJobLeaseLost(RuntimeError):
    """A fenced post-response job mutation lost its live processing lease."""


def _require_uuid(value: UUID, reason: str) -> None:
    if type(value) is not UUID:
        raise TypeError(reason)


def _require_datetime(value: datetime, reason: str) -> None:
    try:
        utc_storage(value)
    except TypeError as error:
        raise TypeError(reason) from error


@dataclass(frozen=True, slots=True)
class PrivacyPostResponseJobDraft:
    job_id: UUID
    activation_receipt_id: UUID
    authority_generation: int
    activation: PrivacyActivation
    receipt_state: PrivacyReceiptState
    local_authority_closed: bool
    edge_acknowledged: bool
    missing_ack_codes: tuple[PrivacyAckName, ...]
    recovery_state: PrivacyRecoveryState
    created_at: datetime

    def __post_init__(self) -> None:
        _require_uuid(self.job_id, "privacy job id must be exact UUID")
        _require_uuid(
            self.activation_receipt_id,
            "privacy activation receipt id must be exact UUID",
        )
        if type(self.authority_generation) is not int or self.authority_generation < 1:
            raise ValueError("privacy authority generation must be positive")
        if type(self.activation) is not PrivacyActivation:
            raise TypeError("privacy activation must reuse the contract type")
        if self.receipt_state not in RECEIPT_STATES:
            raise ValueError("privacy receipt state is invalid")
        if type(self.local_authority_closed) is not bool or not self.local_authority_closed:
            raise ValueError("privacy local authority must be closed")
        if type(self.edge_acknowledged) is not bool:
            raise TypeError("privacy edge acknowledgement must be bool")
        object.__setattr__(
            self,
            "missing_ack_codes",
            PrivacyComponentAckSet.from_missing(self.missing_ack_codes).codes,
        )
        if self.recovery_state not in RECOVERY_STATES:
            raise ValueError("privacy recovery state is invalid")
        _require_datetime(self.created_at, "privacy created timestamp must be aware UTC")


@dataclass(frozen=True, slots=True)
class PrivacyPostResponseJobRow:
    job_id: UUID
    activation_receipt_id: UUID
    authority_generation: int
    activation: PrivacyActivation
    receipt_state: PrivacyReceiptState
    local_authority_closed: bool
    edge_acknowledged: bool
    missing_ack_codes: tuple[PrivacyAckName, ...]
    state: PrivacyJobState
    lease_owner: UUID | None
    lease_fence: int
    lease_heartbeat_at: datetime | None
    leased_until: datetime | None
    attempt_count: int
    transport_reconciled: bool
    transport_receipt_id: UUID | None
    budget_reconciled: bool
    budget_receipt_id: UUID | None
    audit_appended: bool
    audit_receipt_id: UUID | None
    recovery_state: PrivacyRecoveryState
    created_at: datetime
    completed_at: datetime | None
    last_error: str | None


@dataclass(frozen=True, slots=True)
class PrivacyPostResponseJobEffectMarker:
    job_id: UUID
    effect_name: PrivacyEffectName
    receipt_id: UUID


@dataclass(frozen=True, slots=True)
class PrivacyPostResponseEffectReceipt:
    job_id: UUID
    effect_name: PrivacyEffectName
    authority_generation: int
    idempotency_key: str
    downstream_receipt_id: UUID

    @classmethod
    def for_job(
        cls,
        job_id: UUID,
        effect_name: str,
        *,
        authority_generation: int,
        downstream_receipt_id: UUID,
    ) -> PrivacyPostResponseEffectReceipt:
        effect = require_effect_name(effect_name)
        return cls(
            job_id=job_id,
            effect_name=effect,
            authority_generation=authority_generation,
            idempotency_key=privacy_effect_idempotency_key(job_id, effect),
            downstream_receipt_id=downstream_receipt_id,
        )

    def __post_init__(self) -> None:
        _require_uuid(self.job_id, "privacy job id must be exact UUID")
        _require_uuid(
            self.downstream_receipt_id,
            "privacy effect downstream receipt id must be exact UUID",
        )
        if type(self.authority_generation) is not int or self.authority_generation < 1:
            raise ValueError("privacy authority generation must be positive")
        require_effect_name(self.effect_name)
        if type(self.idempotency_key) is not str or not self.idempotency_key:
            raise ValueError("privacy effect idempotency key required")


def require_effect_receipt_matches_job(
    job: PrivacyPostResponseJobRow,
    receipt: PrivacyPostResponseEffectReceipt,
    effect_name: str,
) -> None:
    if type(job) is not PrivacyPostResponseJobRow:
        raise TypeError("privacy_job_row_contract_mismatch")
    if type(receipt) is not PrivacyPostResponseEffectReceipt:
        raise RuntimeError("privacy_effect_receipt_contract_mismatch")
    effect = require_effect_name(effect_name)
    if (
        receipt.job_id != job.job_id
        or receipt.effect_name != effect
        or receipt.authority_generation != job.authority_generation
        or not hmac.compare_digest(
            receipt.idempotency_key,
            privacy_effect_idempotency_key(job.job_id, effect),
        )
    ):
        raise RuntimeError("privacy_effect_receipt_scope_mismatch")
    if type(receipt.downstream_receipt_id) is not UUID:
        raise TypeError("privacy effect downstream receipt id must be exact UUID")


def require_global_effect_receipt_matches(
    receipt: PrivacyPostResponseEffectReceipt,
    *,
    effect_name: str,
    authority_generation: int,
    idempotency_key: str,
) -> None:
    if type(receipt) is not PrivacyPostResponseEffectReceipt:
        raise RuntimeError("privacy_effect_receipt_contract_mismatch")
    effect = require_effect_name(effect_name)
    if (
        receipt.effect_name != effect
        or receipt.authority_generation != authority_generation
        or not hmac.compare_digest(receipt.idempotency_key, idempotency_key)
    ):
        raise RuntimeError("privacy_effect_receipt_scope_mismatch")
    if type(receipt.job_id) is not UUID or type(receipt.downstream_receipt_id) is not UUID:
        raise TypeError("privacy effect downstream receipt id must be exact UUID")


@dataclass(frozen=True, slots=True)
class PrivacyPostResponseJobClaim:
    job: PrivacyPostResponseJobRow
    owner: UUID
    fence: int
    leased_until: datetime


@dataclass(frozen=True, slots=True)
class PrivacyPostResponseComponentRow:
    job_id: UUID
    component_code: PrivacyAckName
    idempotency_key: str
    state: PrivacyComponentState
    downstream_receipt_id: UUID | None
    completed_at: datetime | None
    last_error: str | None


@dataclass(frozen=True, slots=True)
class PrivacyPostResponseOutstandingJob:
    raw_job_id: str
    job_id: UUID | None
    activation_receipt_id: UUID | None
    state: PrivacyJobState
    lease_unexpired: bool
    last_error: str | None
