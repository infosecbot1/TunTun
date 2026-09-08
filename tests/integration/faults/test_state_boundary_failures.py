from __future__ import annotations

import os
from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID

import pytest
import pytest_asyncio
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine
from tuntun_contracts.privacy import PrivacyActivation
from tuntun_contracts.reachy import SafetyReceipt
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.adapters.sqlcipher.privacy_post_response_job_repository import (
    PrivacyPostResponseJobRepository,
)
from tuntun_core.services.privacy.component_reconciliation import (
    PrivacyAckName,
    PrivacyComponentAckReceipt,
    privacy_component_idempotency_key,
)
from tuntun_core.services.privacy.post_response_jobs import (
    EFFECT_NAMES,
    PrivacyEffectName,
    PrivacyPostResponseEffectReceipt,
    PrivacyPostResponseJobDraft,
    privacy_effect_idempotency_key,
)

from tests.integration.faults.state_boundary_support import (
    BOUNDARIES,
    BOUNDARY_DURABILITY,
    PRODUCTION_BOUNDARY_PROBES,
    BoundaryFaultRuntime,
)

NOW = datetime(2026, 8, 27, 1, 2, 3, tzinfo=UTC)


@dataclass(slots=True)
class PrivacyJobDatabase:
    path: Path
    key: bytes
    engine: Engine
    factory: AsyncUnitOfWorkFactory
    repository: PrivacyPostResponseJobRepository

    async def restart(self) -> None:
        await self.factory.aclose()
        self.engine.dispose()
        self.engine = create_sqlcipher_engine(self.path, self.key)
        self.factory = AsyncUnitOfWorkFactory(self.engine)
        self.repository = PrivacyPostResponseJobRepository(self.factory)

    async def close(self) -> None:
        await self.factory.aclose()
        self.engine.dispose()


def _private_path(tmp_path: Path, name: str) -> Path:
    root = Path(os.path.realpath(tmp_path)) / "private"
    root.mkdir(mode=0o700, exist_ok=True)
    root.chmod(0o700)
    return root / name


@pytest_asyncio.fixture
async def privacy_job_database(tmp_path: Path) -> AsyncIterator[PrivacyJobDatabase]:
    path = _private_path(tmp_path, "privacy-jobs.db")
    key = bytes(range(32))
    config = Config("apps/core/alembic.ini")
    config.attributes["sqlcipher_path"] = path
    config.attributes["sqlcipher_key"] = key
    command.upgrade(config, "head")
    engine = create_sqlcipher_engine(path, key)
    factory = AsyncUnitOfWorkFactory(engine)
    database = PrivacyJobDatabase(
        path=path,
        key=key,
        engine=engine,
        factory=factory,
        repository=PrivacyPostResponseJobRepository(factory),
    )
    try:
        yield database
    finally:
        await database.close()
        for candidate in (path, Path(f"{path}-wal"), Path(f"{path}-shm")):
            candidate.unlink(missing_ok=True)


def _draft() -> PrivacyPostResponseJobDraft:
    return PrivacyPostResponseJobDraft(
        job_id=UUID(int=10_001),
        activation_receipt_id=UUID(int=10_002),
        authority_generation=7,
        activation=PrivacyActivation(source="watchdog", turn_id=UUID(int=10_003)),
        receipt_state="degraded_local_blocked",
        local_authority_closed=True,
        edge_acknowledged=False,
        missing_ack_codes=("reachy", "identity_buffers"),
        recovery_state="queued_job",
        created_at=NOW,
    )


def _component_receipt(
    draft: PrivacyPostResponseJobDraft,
    component: PrivacyAckName,
) -> PrivacyComponentAckReceipt:
    safety = None
    if component == "reachy":
        safety = SafetyReceipt(
            turn_id=draft.activation.turn_id,
            playback_stopped=True,
            motion_stopped=True,
            buffers_cleared=True,
        )
    return PrivacyComponentAckReceipt(
        job_id=draft.job_id,
        component_code=component,
        authority_generation=draft.authority_generation,
        idempotency_key=privacy_component_idempotency_key(draft.job_id, component),
        downstream_receipt_id={
            "reachy": UUID(int=30_001),
            "identity_buffers": UUID(int=30_002),
        }[component],
        reachy_safety_receipt=safety,
    )


def _effect_receipt(
    draft: PrivacyPostResponseJobDraft,
    effect: PrivacyEffectName,
) -> PrivacyPostResponseEffectReceipt:
    return PrivacyPostResponseEffectReceipt(
        job_id=draft.job_id,
        effect_name=effect,
        authority_generation=draft.authority_generation,
        idempotency_key=privacy_effect_idempotency_key(draft.job_id, effect),
        downstream_receipt_id={
            "transport": UUID(int=40_001),
            "budget": UUID(int=40_002),
            "audit": UUID(int=40_003),
        }[effect],
    )


@pytest.mark.asyncio
async def test_restart_reconciles_real_sqlcipher_privacy_queue_and_c11_acks(
    privacy_job_database: PrivacyJobDatabase,
) -> None:
    draft = _draft()
    repository = privacy_job_database.repository
    await repository.insert_once(draft)
    first_claim = await repository.claim_next(NOW)
    assert first_claim is not None
    await repository.mark_component_once(
        first_claim,
        _component_receipt(draft, "reachy"),
        NOW + timedelta(seconds=1),
    )

    await privacy_job_database.restart()
    repository = privacy_job_database.repository
    assert await repository.recover_stale(NOW + timedelta(seconds=40)) == 1
    replay_claim = await repository.claim_next(NOW + timedelta(seconds=41))
    assert replay_claim is not None
    replayed_reachy = await repository.mark_component_once(
        replay_claim,
        _component_receipt(draft, "reachy"),
        NOW + timedelta(seconds=42),
    )
    assert replayed_reachy.downstream_receipt_id == UUID(int=30_001)
    await repository.mark_component_once(
        replay_claim,
        _component_receipt(draft, "identity_buffers"),
        NOW + timedelta(seconds=42),
    )
    for effect in EFFECT_NAMES:
        await repository.mark_effect_once(
            replay_claim,
            _effect_receipt(draft, effect),
            NOW + timedelta(seconds=43),
        )
    completed = await repository.complete(replay_claim, NOW + timedelta(seconds=44))

    assert completed.state == "completed"
    assert await repository.outstanding(NOW + timedelta(seconds=45)) == ()
    with privacy_job_database.engine.connect() as connection:
        component_rows = connection.exec_driver_sql(
            "SELECT component_code,state,downstream_receipt_id "
            "FROM privacy_post_response_component_jobs "
            "WHERE privacy_job_id=? ORDER BY component_code",
            (str(draft.job_id),),
        ).fetchall()
        effect_row = connection.exec_driver_sql(
            "SELECT transport_reconciled,budget_reconciled,audit_appended "
            "FROM privacy_post_response_jobs WHERE id=?",
            (str(draft.job_id),),
        ).one()

    assert component_rows == [
        ("identity_buffers", "completed", str(UUID(int=30_002))),
        ("reachy", "completed", str(UUID(int=30_001))),
    ]
    assert effect_row == (1, 1, 1)


@pytest.mark.asyncio
@pytest.mark.parametrize("injection", ("before", "after"))
@pytest.mark.parametrize("boundary", BOUNDARIES)
async def test_failure_is_safe_and_effects_are_unique_after_restart(
    boundary: str,
    injection: str,
) -> None:
    private_sentinel = "synthetic-private-boundary-sentinel"
    runtime = BoundaryFaultRuntime(private_sentinel=private_sentinel)

    await runtime.run_and_restart(boundary=boundary, injection=injection)

    assert runtime.state in {
        "offline_essential",
        "error_safe",
        "privacy_degraded_edge_blocked",
    }
    assert runtime.completed_boundaries == (boundary,)
    assert runtime.production_paths == (PRODUCTION_BOUNDARY_PROBES[boundary].production_path,)
    assert runtime.duplicate_effects() == ()
    assert runtime.private_sentinels() == ()
    assert runtime.recovery_steps == (
        "settle_ambiguous",
        "reconcile_idempotency",
        "discard_stale_media",
        "preserve_unapproved_proposals",
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("injection", ("before", "after"))
async def test_real_crash_restart_replays_the_complete_boundary_matrix(
    injection: str,
) -> None:
    private_sentinel = "synthetic-private-boundary-sentinel"
    runtime = BoundaryFaultRuntime(private_sentinel=private_sentinel)

    await runtime.run_matrix_and_restart(injection=injection)

    assert runtime.completed_boundaries == BOUNDARIES
    assert runtime.production_paths == tuple(
        PRODUCTION_BOUNDARY_PROBES[boundary].production_path for boundary in BOUNDARIES
    )
    assert runtime.duplicate_effects() == ()
    assert runtime.private_sentinels() == ()
    assert runtime.restart_evidence.before_pid != runtime.restart_evidence.after_pid
    assert runtime.restart_evidence.persisted_before_crash == (
        ()
        if injection == "before"
        else tuple(
            boundary for boundary in BOUNDARIES if BOUNDARY_DURABILITY[boundary] == "durable"
        )
    )
    assert runtime.restart_evidence.replayed_after_restart == BOUNDARIES
    assert runtime.restart_evidence.c11_acknowledgements == ("queued", "recovered", "completed")
    assert tuple(run.boundary for run in runtime.restart_evidence.runs) == BOUNDARIES
    for run in runtime.restart_evidence.runs:
        durable = BOUNDARY_DURABILITY[run.boundary] == "durable"
        assert run.injection == injection
        assert run.crash_pid != run.replay_pid
        assert run.production_path == PRODUCTION_BOUNDARY_PROBES[run.boundary].production_path
        assert run.crash_invocations == (() if injection == "before" else (run.boundary,))
        assert run.replay_invocations == (
            () if injection == "after" and durable else (run.boundary,)
        )
        assert run.persisted_effect_count_before_replay == (
            1 if injection == "after" and durable else 0
        )
        assert run.persisted_effect_count_after_replay == (1 if durable else 0)
        assert run.duplicate_effect_count == 0
        if run.boundary == "restore":
            assert run.persistence_adapter.startswith("private-filesystem:")
        else:
            assert run.persistence_adapter.startswith("SQLCipher:" if durable else "ephemeral:")
        assert "sqlite:///:memory:" not in run.persistence_adapter


def test_boundary_matrix_is_exact_closed_and_points_at_production_paths() -> None:
    assert BOUNDARIES == (
        "wake",
        "session",
        "audio",
        "stt",
        "identity",
        "policy",
        "recall",
        "redaction",
        "budget",
        "llm",
        "validation",
        "tts",
        "playback",
        "proposal",
        "audit",
        "timer",
        "export",
        "backup",
        "restore",
        "privacy_ack",
    )
    assert len(BOUNDARIES) == len(set(BOUNDARIES)) == 20
    assert tuple(BOUNDARY_DURABILITY) == BOUNDARIES
    assert tuple(PRODUCTION_BOUNDARY_PROBES) == BOUNDARIES
    for boundary in BOUNDARIES:
        probe = PRODUCTION_BOUNDARY_PROBES[boundary]
        assert probe.name == boundary
        assert "synthetic" not in probe.production_path
        assert "AuditActionSourceReceiptService.ensure_in_uow" not in probe.production_path
        assert "SqlManagedBackupCatalog.delete_all_containing" not in probe.production_path
        assert probe.resolve() is not None
    assert (
        PRODUCTION_BOUNDARY_PROBES["export"].production_path
        == "tuntun_core.adapters.sqlcipher.data_lifecycle.SqlOneTimeActionResultStore.publish_once"
    )
    assert (
        PRODUCTION_BOUNDARY_PROBES["backup"].production_path
        == "tuntun_core.adapters.sqlcipher.data_lifecycle."
        "SqlProfileDeletionJobRepository.mark_backup_reconciliation_pending"
    )
    assert (
        PRODUCTION_BOUNDARY_PROBES["restore"].production_path
        == "tuntun_core.services.actions.providers.external.ExternalServiceActionProvider.execute"
    )
