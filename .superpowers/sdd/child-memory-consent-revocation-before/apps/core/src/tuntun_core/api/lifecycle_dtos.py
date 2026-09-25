from __future__ import annotations

import unicodedata
from typing import Annotated, Final, Literal, Self

from pydantic import AwareDatetime, Field, field_validator, model_validator
from tuntun_core.api.dtos import (
    AcceptedOperationView,
    BoundMutationRequest,
    OneTimeDownloadView,
    OwnerApiModel,
)

_NO_CONTROL_CHARS_PATTERN: Final = r"^[^\x00-\x1F\x7F]*$"

type AuditCategory = Literal[
    "auth",
    "profile",
    "consent",
    "memory",
    "provider",
    "budget",
    "privacy",
    "access",
    "backup",
    "download",
    "system",
]
type AuditOutcome = Literal["allowed", "denied", "executed", "failed", "blocked", "redacted"]
type AuditIntegrityState = Literal["verified", "gap", "tampered", "unavailable"]
type AuditExportFormat = Literal["json"]
type BackupLifecycleState = Literal[
    "available",
    "creating",
    "verifying",
    "verified",
    "restore_pending",
    "restore_running",
    "restored",
    "failed",
    "expired",
]
type BackupIntegrityState = Literal["not_verified", "verified", "failed", "unavailable"]
type BackupCreateScope = Literal["owner_private_data"]
type BackupConfirmationLabel = Annotated[
    str,
    Field(
        min_length=8,
        max_length=128,
        pattern=(
            r"^(?:backup-[A-Za-z0-9][A-Za-z0-9._-]{0,120}"
            r"|post-deletion-[0-9a-f]{12}-[0-9a-f]{12})$"
        ),
    ),
]
type LifecycleCountBand = Literal["none", "single", "few", "many"]
type LifecycleSizeBand = Literal["empty", "small", "medium", "large"]
type SafeLifecycleCode = Annotated[
    str,
    Field(min_length=1, max_length=128, pattern=_NO_CONTROL_CHARS_PATTERN),
]
type IntegrityHashHex = Annotated[
    str,
    Field(min_length=64, max_length=64, pattern=r"^[0-9a-f]{64}$"),
]
type OpaqueAuditHandle = Annotated[
    str,
    Field(min_length=16, max_length=128, pattern=r"^audh_v1_[A-Za-z0-9_]+$"),
]
type OpaqueBackupHandle = Annotated[
    str,
    Field(min_length=16, max_length=128, pattern=r"^backh_v1_[A-Za-z0-9_]+$"),
]
type OpaqueLifecycleCursor = Annotated[
    str,
    Field(min_length=16, max_length=512, pattern=r"^curh_v1_[A-Za-z0-9_]+$"),
]


def _require_unique[T](values: tuple[T, ...], field_name: str) -> tuple[T, ...]:
    if len(values) != len(set(values)):
        raise ValueError(f"{field_name} values must be unique")
    return values


def _require_nfc(value: str, field_name: str) -> str:
    if unicodedata.normalize("NFC", value) != value:
        raise ValueError(f"{field_name} must be NFC normalized")
    return value


class LifecycleOwnerApiModel(OwnerApiModel):
    """Base class for the C13 lifecycle/audit/backup owner-console DTO slice."""


class LifecycleBoundMutationRequest(BoundMutationRequest, LifecycleOwnerApiModel):
    """Lifecycle mutations all carry idempotency plus required-nullable step-up grants."""


class AuditFilter(LifecycleOwnerApiModel):
    categories: Annotated[tuple[AuditCategory, ...], Field(min_length=0, max_length=11)] = ()
    outcomes: Annotated[tuple[AuditOutcome, ...], Field(min_length=0, max_length=6)] = ()
    occurred_after: AwareDatetime | None = None
    occurred_before: AwareDatetime | None = None
    limit: Annotated[int, Field(ge=1, le=100)] = 50
    cursor: OpaqueLifecycleCursor | None = None

    @field_validator("categories")
    @classmethod
    def categories_are_unique(
        cls,
        values: tuple[AuditCategory, ...],
    ) -> tuple[AuditCategory, ...]:
        return _require_unique(values, "audit category")

    @field_validator("outcomes")
    @classmethod
    def outcomes_are_unique(cls, values: tuple[AuditOutcome, ...]) -> tuple[AuditOutcome, ...]:
        return _require_unique(values, "audit outcome")

    @model_validator(mode="after")
    def audit_window_is_ordered(self) -> Self:
        if (
            self.occurred_after is not None
            and self.occurred_before is not None
            and self.occurred_before <= self.occurred_after
        ):
            raise ValueError("audit end time must be after audit start time")
        return self


class AuditEventSummaryView(LifecycleOwnerApiModel):
    audit_handle: OpaqueAuditHandle
    occurred_at: AwareDatetime
    category: AuditCategory
    outcome: AuditOutcome
    reason_code: SafeLifecycleCode
    integrity_state: AuditIntegrityState
    public_hash_hex: IntegrityHashHex

    @field_validator("reason_code")
    @classmethod
    def reason_code_is_nfc(cls, value: str) -> str:
        return _require_nfc(value, "audit reason code")


class AuditListView(LifecycleOwnerApiModel):
    items: Annotated[tuple[AuditEventSummaryView, ...], Field(min_length=0, max_length=100)]
    next_cursor: OpaqueLifecycleCursor | None


class AuditVerifyRequest(LifecycleBoundMutationRequest):
    start_audit_handle: OpaqueAuditHandle | None = None
    end_audit_handle: OpaqueAuditHandle | None = None


class AuditVerificationView(LifecycleOwnerApiModel):
    state: AuditIntegrityState
    checked_at: AwareDatetime
    checked_count_band: LifecycleCountBand
    first_audit_handle: OpaqueAuditHandle | None
    last_audit_handle: OpaqueAuditHandle | None
    root_hash_hex: IntegrityHashHex | None

    @model_validator(mode="after")
    def audit_verification_summary_is_consistent(self) -> Self:
        endpoints = (self.first_audit_handle, self.last_audit_handle)
        if self.checked_count_band == "none":
            if any(value is not None for value in (*endpoints, self.root_hash_hex)):
                raise ValueError("empty audit verification must not expose chain details")
            if self.state not in {"verified", "unavailable"}:
                raise ValueError("empty audit verification must be verified or unavailable")
            return self
        if any(value is None for value in endpoints):
            raise ValueError("non-empty audit verification requires bounded endpoints")
        if self.checked_count_band == "single" and endpoints[0] != endpoints[1]:
            raise ValueError("single-event audit verification requires one exact endpoint")
        if self.checked_count_band in {"few", "many"} and endpoints[0] == endpoints[1]:
            raise ValueError("multi-event audit verification requires distinct endpoints")
        if self.state == "verified" and self.root_hash_hex is None:
            raise ValueError("verified audit chain requires a root hash summary")
        if self.state == "unavailable" and any(
            value is not None for value in (*endpoints, self.root_hash_hex)
        ):
            raise ValueError("unavailable audit verification must not expose chain details")
        return self


class AuditExportRequest(LifecycleBoundMutationRequest):
    format: AuditExportFormat
    start_audit_handle: OpaqueAuditHandle | None = None
    end_audit_handle: OpaqueAuditHandle | None = None


class BackupFilter(LifecycleOwnerApiModel):
    cursor: OpaqueLifecycleCursor | None = None


class BackupSummaryView(LifecycleOwnerApiModel):
    backup_handle: OpaqueBackupHandle
    confirmation_label: BackupConfirmationLabel | None
    state: BackupLifecycleState
    created_at: AwareDatetime
    completed_at: AwareDatetime | None
    expires_at: AwareDatetime | None
    size_band: LifecycleSizeBand | None
    chunk_count_band: LifecycleCountBand | None
    integrity_state: BackupIntegrityState
    manifest_hash_hex: IntegrityHashHex | None

    @model_validator(mode="after")
    def backup_lifecycle_summary_is_consistent(self) -> Self:
        public_metadata = (
            self.confirmation_label,
            self.size_band,
            self.chunk_count_band,
        )
        if any(value is None for value in public_metadata):
            if not all(value is None for value in public_metadata):
                raise ValueError("backup public metadata must be wholly present or unavailable")
            allowed_incomplete_state = (
                self.state == "creating" and self.integrity_state == "unavailable"
            ) or (self.state == "failed" and self.integrity_state == "failed")
            if not allowed_incomplete_state or self.manifest_hash_hex is not None:
                raise ValueError("unavailable backup metadata requires an incomplete backup state")
        if self.completed_at is not None and self.completed_at < self.created_at:
            raise ValueError("backup completion must not precede creation")
        if self.expires_at is not None and self.expires_at <= self.created_at:
            raise ValueError("backup expiry must be after creation")
        if (
            self.completed_at is not None
            and self.expires_at is not None
            and self.expires_at <= self.completed_at
        ):
            raise ValueError("backup expiry must be after completion")
        if self.state == "expired" and self.expires_at is None:
            raise ValueError("expired backup requires expiry time")

        active_states = {"creating", "verifying"}
        terminal_or_available_states = {
            "available",
            "verified",
            "restore_pending",
            "restore_running",
            "restored",
            "failed",
            "expired",
        }
        if self.state in active_states and self.completed_at is not None:
            raise ValueError("in-progress backup must not carry a completion time")
        if self.state in terminal_or_available_states and self.completed_at is None:
            raise ValueError("available or terminal backup state requires completion time")
        if self.integrity_state == "verified" and self.manifest_hash_hex is None:
            raise ValueError("verified backup integrity requires a manifest hash summary")
        if self.integrity_state != "verified" and self.manifest_hash_hex is not None:
            raise ValueError("unverified backup integrity must not expose manifest hash")
        if (
            self.state in {"verified", "restore_pending", "restored"}
            and self.integrity_state != "verified"
        ):
            raise ValueError("verified or restoring backup requires verified integrity")
        return self


class BackupListView(LifecycleOwnerApiModel):
    items: Annotated[tuple[BackupSummaryView, ...], Field(min_length=0, max_length=100)]
    next_cursor: OpaqueLifecycleCursor | None


class BackupCreateRequest(LifecycleBoundMutationRequest):
    scope: BackupCreateScope


class BackupView(BackupSummaryView):
    confirmation_label: BackupConfirmationLabel
    size_band: LifecycleSizeBand
    chunk_count_band: LifecycleCountBand
    verified_at: AwareDatetime | None
    restore_available: bool

    @model_validator(mode="after")
    def backup_detail_summary_is_consistent(self) -> Self:
        if (
            self.state in {"verified", "restore_pending", "restore_running", "restored"}
            and self.integrity_state != "verified"
        ):
            raise ValueError("verified or restoring backup requires verified integrity")
        if self.verified_at is not None and self.verified_at < self.created_at:
            raise ValueError("backup verification must not precede creation")
        if (
            self.verified_at is not None
            and self.completed_at is not None
            and self.verified_at < self.completed_at
        ):
            raise ValueError("backup verification must not precede completion")
        if (
            self.verified_at is not None
            and self.expires_at is not None
            and self.expires_at <= self.verified_at
        ):
            raise ValueError("backup expiry must be after verification")
        if self.integrity_state != "verified" and self.verified_at is not None:
            raise ValueError("unverified backup must not carry verification time")
        if self.integrity_state == "verified" and self.verified_at is None:
            raise ValueError("verified backup detail requires verification time")
        if not self.restore_available and self.state in {"restore_pending", "restore_running"}:
            raise ValueError("restore-in-progress backup must remain restore-addressable")
        restore_addressable_states = {
            "available",
            "verified",
            "restore_pending",
            "restore_running",
            "restored",
        }
        if self.restore_available and (
            self.state not in restore_addressable_states or self.integrity_state != "verified"
        ):
            raise ValueError("restore-addressable backup requires verified usable state")
        return self


class BackupVerifyRequest(LifecycleBoundMutationRequest):
    pass


class BackupVerificationView(LifecycleOwnerApiModel):
    backup_handle: OpaqueBackupHandle
    state: BackupIntegrityState
    verified_at: AwareDatetime
    checked_size_band: LifecycleSizeBand
    checked_chunk_count_band: LifecycleCountBand
    manifest_hash_hex: IntegrityHashHex | None

    @model_validator(mode="after")
    def backup_verification_summary_is_consistent(self) -> Self:
        if self.state == "verified" and self.manifest_hash_hex is None:
            raise ValueError("verified backup requires a manifest hash summary")
        if self.state != "verified" and self.manifest_hash_hex is not None:
            raise ValueError("unverified backup must not expose manifest hash")
        return self


class BackupRestoreRequest(LifecycleBoundMutationRequest):
    exact_label: BackupConfirmationLabel


LIFECYCLE_DOMAIN_MUTATION_REQUEST_MODELS: Final[tuple[type[LifecycleBoundMutationRequest], ...]] = (
    AuditVerifyRequest,
    AuditExportRequest,
    BackupCreateRequest,
    BackupVerifyRequest,
    BackupRestoreRequest,
)

LIFECYCLE_ROUTE_REQUEST_MODELS: Final[tuple[type[LifecycleOwnerApiModel], ...]] = (
    AuditFilter,
    AuditVerifyRequest,
    AuditExportRequest,
    BackupFilter,
    BackupCreateRequest,
    BackupVerifyRequest,
    BackupRestoreRequest,
)

LIFECYCLE_ROUTE_RESPONSE_MODELS: Final[tuple[type[OwnerApiModel], ...]] = (
    AuditListView,
    AuditVerificationView,
    OneTimeDownloadView,
    BackupListView,
    BackupView,
    BackupVerificationView,
    AcceptedOperationView,
)

LIFECYCLE_PUBLIC_DTO_MODELS: Final[tuple[type[LifecycleOwnerApiModel], ...]] = (
    AuditFilter,
    AuditEventSummaryView,
    AuditListView,
    AuditVerifyRequest,
    AuditVerificationView,
    AuditExportRequest,
    BackupFilter,
    BackupSummaryView,
    BackupListView,
    BackupCreateRequest,
    BackupView,
    BackupVerifyRequest,
    BackupVerificationView,
    BackupRestoreRequest,
)

__all__ = (
    "AcceptedOperationView",
    "AuditCategory",
    "AuditEventSummaryView",
    "AuditExportFormat",
    "AuditExportRequest",
    "AuditFilter",
    "AuditIntegrityState",
    "AuditListView",
    "AuditOutcome",
    "AuditVerificationView",
    "AuditVerifyRequest",
    "BackupCreateRequest",
    "BackupCreateScope",
    "BackupConfirmationLabel",
    "BackupFilter",
    "BackupIntegrityState",
    "BackupLifecycleState",
    "BackupListView",
    "BackupRestoreRequest",
    "BackupSummaryView",
    "BackupVerificationView",
    "BackupVerifyRequest",
    "BackupView",
    "BoundMutationRequest",
    "IntegrityHashHex",
    "LIFECYCLE_DOMAIN_MUTATION_REQUEST_MODELS",
    "LIFECYCLE_PUBLIC_DTO_MODELS",
    "LIFECYCLE_ROUTE_REQUEST_MODELS",
    "LIFECYCLE_ROUTE_RESPONSE_MODELS",
    "LifecycleBoundMutationRequest",
    "LifecycleCountBand",
    "LifecycleOwnerApiModel",
    "LifecycleSizeBand",
    "OneTimeDownloadView",
    "OpaqueAuditHandle",
    "OpaqueBackupHandle",
    "OpaqueLifecycleCursor",
    "SafeLifecycleCode",
)
