from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from tuntun_core.services.data_lifecycle.retention import (
    BACKUP_DAILY_GENERATIONS,
    BACKUP_WEEKLY_GENERATIONS,
    BackupGeneration,
    RetentionCandidate,
    RetentionPlanner,
    default_memory_lifecycle,
)

NOW = datetime(2026, 9, 5, 8, 30, tzinfo=UTC)


class _RetentionInventory:
    def __init__(self, candidates: tuple[RetentionCandidate, ...]) -> None:
        self.candidates = candidates
        self.extension_requests: list[UUID] = []
        self.unknown_biometric_candidate_queries = 0

    def expired_at(self, now: datetime, limit: int) -> tuple[RetentionCandidate, ...]:
        due = tuple(candidate for candidate in self.candidates if candidate.expires_at <= now)
        return due[:limit]

    def extend(self, record_id: UUID) -> None:
        self.extension_requests.append(record_id)

    def unknown_biometric_candidates(self) -> tuple[object, ...]:
        self.unknown_biometric_candidate_queries += 1
        return ()


class _BackupCatalog:
    def __init__(self, backups: tuple[BackupGeneration, ...]) -> None:
        self.backups = backups

    def generations(self) -> tuple[BackupGeneration, ...]:
        return self.backups


def test_memory_defaults_match_phase1_retention_windows() -> None:
    session_end = NOW + timedelta(minutes=3)

    working = default_memory_lifecycle("working", created_at=NOW, session_ended_at=session_end)
    episodic = default_memory_lifecycle("episodic", created_at=NOW)
    semantic = default_memory_lifecycle("semantic", created_at=NOW)

    assert working.expires_at == session_end + timedelta(minutes=30)
    assert episodic.expires_at == NOW + timedelta(days=180)
    assert semantic.expires_at is None
    assert semantic.next_review_at == NOW + timedelta(days=365)


def test_retention_plan_deletes_only_due_records_without_extending_anything() -> None:
    due = RetentionCandidate(
        record_id=uuid4(),
        data_class="working_memory",
        expires_at=NOW - timedelta(seconds=1),
        reason_code="working_memory_expired",
    )
    future = RetentionCandidate(
        record_id=uuid4(),
        data_class="approved_memory",
        expires_at=NOW + timedelta(seconds=1),
        reason_code="approved_memory_not_due",
    )
    inventory = _RetentionInventory((due, future))

    plan = RetentionPlanner(inventory).plan(NOW, limit=10)

    assert tuple(action.record_id for action in plan.record_deletions) == (due.record_id,)
    assert tuple(action.reason_code for action in plan.record_deletions) == (
        "working_memory_expired",
    )
    assert inventory.extension_requests == []
    assert inventory.unknown_biometric_candidate_queries == 0


def test_retention_plan_respects_record_limit_before_destructive_work() -> None:
    candidates = tuple(
        RetentionCandidate(
            record_id=uuid4(),
            data_class="memory_proposal",
            expires_at=NOW - timedelta(days=index + 1),
            reason_code="memory_proposal_expired",
        )
        for index in range(4)
    )

    plan = RetentionPlanner(_RetentionInventory(candidates)).plan(NOW, limit=2)

    assert tuple(action.record_id for action in plan.record_deletions) == tuple(
        candidate.record_id for candidate in candidates[:2]
    )


def test_backup_rotation_keeps_seven_daily_and_four_weekly_generations() -> None:
    daily = tuple(
        BackupGeneration(
            backup_id=uuid4(),
            created_at=NOW - timedelta(days=index),
            cadence="daily",
        )
        for index in range(BACKUP_DAILY_GENERATIONS + 2)
    )
    weekly = tuple(
        BackupGeneration(
            backup_id=uuid4(),
            created_at=NOW - timedelta(days=7 * index),
            cadence="weekly",
        )
        for index in range(BACKUP_WEEKLY_GENERATIONS + 2)
    )
    catalog = _BackupCatalog(daily + weekly)

    plan = RetentionPlanner(_RetentionInventory(()), backup_catalog=catalog).plan(NOW, limit=50)

    assert tuple(deletion.backup_id for deletion in plan.backup_deletions) == tuple(
        backup.backup_id
        for backup in (
            *daily[BACKUP_DAILY_GENERATIONS:],
            *weekly[BACKUP_WEEKLY_GENERATIONS:],
        )
    )


def test_backup_rotation_counts_against_total_plan_limit() -> None:
    due = RetentionCandidate(
        record_id=uuid4(),
        data_class="memory_proposal",
        expires_at=NOW - timedelta(days=1),
        reason_code="memory_proposal_expired",
    )
    stale_daily = tuple(
        BackupGeneration(
            backup_id=uuid4(),
            created_at=NOW - timedelta(days=index),
            cadence="daily",
        )
        for index in range(BACKUP_DAILY_GENERATIONS + 3)
    )

    plan = RetentionPlanner(
        _RetentionInventory((due,)),
        backup_catalog=_BackupCatalog(stale_daily),
    ).plan(NOW, limit=2)

    assert tuple(action.record_id for action in plan.record_deletions) == (due.record_id,)
    assert len(plan.backup_deletions) == 1


def test_backup_rotation_tie_breaks_deterministically_by_backup_id() -> None:
    daily = tuple(
        BackupGeneration(
            backup_id=UUID(int=index),
            created_at=NOW,
            cadence="daily",
        )
        for index in range(BACKUP_DAILY_GENERATIONS + 2, 0, -1)
    )

    plan = RetentionPlanner(_RetentionInventory(()), backup_catalog=_BackupCatalog(daily)).plan(
        NOW,
        limit=20,
    )

    assert tuple(deletion.backup_id for deletion in plan.backup_deletions) == (
        UUID(int=1),
        UUID(int=2),
    )


def test_retention_plan_rejects_unknown_biometric_candidate_data_class() -> None:
    candidate = RetentionCandidate(
        record_id=uuid4(),
        data_class="unknown_biometric_candidate",
        expires_at=NOW,
        reason_code="unknown_candidate_expired",
    )

    with pytest.raises(ValueError, match="unknown biometric candidates are not retained"):
        RetentionPlanner(_RetentionInventory((candidate,))).plan(NOW, limit=1)
