from __future__ import annotations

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
        PrivacyComponentAckSet.from_missing(self.missing_ack_codes)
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
