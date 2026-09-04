from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal, Protocol, cast
from uuid import UUID

MemoryLifecycleKind = Literal[
    "working",
    "episodic",
    "semantic",
    "preference",
    "procedural",
    "relational",
    "policy",
]
RetentionDataClass = Literal[
    "working_memory",
    "memory_proposal",
    "provider_cost_ledger",
    "approved_memory",
    "audit_receipt",
]
BackupCadence = Literal["daily", "weekly"]

WORKING_MEMORY_GRACE = timedelta(minutes=30)
EPISODIC_MEMORY_RETENTION = timedelta(days=180)
ANNUAL_MEMORY_REVIEW = timedelta(days=365)
BACKUP_DAILY_GENERATIONS = 7
BACKUP_WEEKLY_GENERATIONS = 4

_ALLOWED_RETENTION_DATA_CLASSES = frozenset(
    {
        "working_memory",
        "memory_proposal",
        "provider_cost_ledger",
        "approved_memory",
        "audit_receipt",
    }
)
_ANNUAL_REVIEW_MEMORY_KINDS = frozenset(
    {"semantic", "preference", "procedural", "relational", "policy"}
)


@dataclass(frozen=True, slots=True)
class MemoryLifecycle:
    expires_at: datetime | None
    next_review_at: datetime | None


@dataclass(frozen=True, slots=True)
class RetentionCandidate:
    record_id: UUID
    data_class: str
    expires_at: datetime
    reason_code: str


@dataclass(frozen=True, slots=True)
class DeleteExpiredRecord:
    record_id: UUID
    data_class: RetentionDataClass
    reason_code: str


@dataclass(frozen=True, slots=True)
class BackupGeneration:
    backup_id: UUID
    created_at: datetime
    cadence: BackupCadence


@dataclass(frozen=True, slots=True)
class DeleteManagedBackup:
    backup_id: UUID
    cadence: BackupCadence
    reason_code: str = "managed_backup_rotation"


@dataclass(frozen=True, slots=True)
class RetentionPlan:
    record_deletions: tuple[DeleteExpiredRecord, ...]
    backup_deletions: tuple[DeleteManagedBackup, ...] = ()


class RetentionInventoryPort(Protocol):
    def expired_at(self, now: datetime, limit: int) -> Sequence[RetentionCandidate]: ...


class ManagedBackupCatalogPort(Protocol):
    def generations(self) -> Sequence[BackupGeneration]: ...


class RetentionPlanner:
    def __init__(
        self,
        inventory: RetentionInventoryPort,
        *,
        backup_catalog: ManagedBackupCatalogPort | None = None,
    ) -> None:
        self._inventory = inventory
        self._backup_catalog = backup_catalog

    def plan(self, now: datetime, limit: int) -> RetentionPlan:
        _require_aware(now, label="retention planning time")
        if type(limit) is not int or limit < 1:
            raise ValueError("retention limit must be a positive integer")
        candidates = self._inventory.expired_at(now, limit)
        deletions = tuple(
            self._delete_expired_record(candidate)
            for candidate in candidates
            if candidate.expires_at <= now
        )
        if len(deletions) > limit:
            deletions = deletions[:limit]
        remaining = limit - len(deletions)
        return RetentionPlan(
            record_deletions=deletions,
            backup_deletions=self._backup_rotation_deletions(limit=remaining),
        )

    @staticmethod
    def _delete_expired_record(candidate: RetentionCandidate) -> DeleteExpiredRecord:
        if candidate.data_class == "unknown_biometric_candidate":
            raise ValueError("unknown biometric candidates are not retained")
        if candidate.data_class not in _ALLOWED_RETENTION_DATA_CLASSES:
            raise ValueError("retention data class is not supported")
        data_class = cast(RetentionDataClass, candidate.data_class)
        return DeleteExpiredRecord(
            record_id=candidate.record_id,
            data_class=data_class,
            reason_code=candidate.reason_code,
        )

    def _backup_rotation_deletions(self, *, limit: int) -> tuple[DeleteManagedBackup, ...]:
        if self._backup_catalog is None or limit <= 0:
            return ()
        generations = tuple(self._backup_catalog.generations())
        deletions: list[DeleteManagedBackup] = []
        for cadence, keep in (
            ("daily", BACKUP_DAILY_GENERATIONS),
            ("weekly", BACKUP_WEEKLY_GENERATIONS),
        ):
            cadence_generations = sorted(
                (backup for backup in generations if backup.cadence == cadence),
                key=lambda backup: (backup.created_at, backup.backup_id.int),
                reverse=True,
            )
            stale_generations = sorted(
                cadence_generations[keep:],
                key=lambda backup: (-backup.created_at.timestamp(), backup.backup_id.int),
            )
            deletions.extend(
                DeleteManagedBackup(backup.backup_id, backup.cadence)
                for backup in stale_generations
            )
        return tuple(deletions[:limit])


def default_memory_lifecycle(
    kind: MemoryLifecycleKind | str,
    *,
    created_at: datetime,
    session_ended_at: datetime | None = None,
) -> MemoryLifecycle:
    _require_aware(created_at, label="memory creation time")
    if session_ended_at is not None:
        _require_aware(session_ended_at, label="session end time")
    if kind == "working":
        if session_ended_at is None:
            raise ValueError("working memory lifecycle requires session end time")
        return MemoryLifecycle(
            expires_at=session_ended_at + WORKING_MEMORY_GRACE,
            next_review_at=None,
        )
    if kind == "episodic":
        return MemoryLifecycle(
            expires_at=created_at + EPISODIC_MEMORY_RETENTION,
            next_review_at=None,
        )
    if kind in _ANNUAL_REVIEW_MEMORY_KINDS:
        return MemoryLifecycle(
            expires_at=None,
            next_review_at=created_at + ANNUAL_MEMORY_REVIEW,
        )
    raise ValueError("memory kind is not supported")


def _require_aware(value: datetime, *, label: str) -> None:
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{label} must be timezone-aware")


__all__ = [
    "ANNUAL_MEMORY_REVIEW",
    "BACKUP_DAILY_GENERATIONS",
    "BACKUP_WEEKLY_GENERATIONS",
    "BackupGeneration",
    "DeleteExpiredRecord",
    "DeleteManagedBackup",
    "EPISODIC_MEMORY_RETENTION",
    "MemoryLifecycle",
    "RetentionCandidate",
    "RetentionPlan",
    "RetentionPlanner",
    "WORKING_MEMORY_GRACE",
    "default_memory_lifecycle",
]
