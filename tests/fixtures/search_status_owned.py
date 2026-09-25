"""Actual same-task owner setup shared by owned search budget tests."""

from __future__ import annotations

import hashlib
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
from tuntun_core.adapters.sqlcipher.search_status_repository import SqlSearchStatusRepository
from tuntun_core.bootstrap.search_process_binding import _SearchProcessBinding
from tuntun_core.services.budget.evidence import BudgetEvidenceService
from tuntun_core.services.budget.guard import BudgetGuard
from tuntun_core.services.privacy.operation_lifetime import PrivacyOperationTracker
from tuntun_core.services.providers.review import (
    RuntimeProviderIdentity,
    SqlcipherCurrentProviderReviews,
)
from tuntun_core.services.search.consent_budget import SearchBudgetService
from tuntun_core.services.search.operation_handoff import _Cleanup, _OperationHandoff, _Record
from tuntun_core.services.search.status_writes import _SearchStatusBridge, _SourceIds, _WorkerFacet
from tuntun_core.services.search.subject_binding import SearchSubjectSnapshot
from tuntun_core.services.sessions.manager import SessionAdmission
from tuntun_core.services.storage_time import utc_storage
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol
from tuntun_core.workflows.conversation import SearchCloseReason
from tuntun_testing.fake_clock import FakeClock

from tests.fixtures.search_subject_capture import search_subject_capture


def _review(now: datetime) -> dict[str, Any]:
    # Same canonical reviewed fixture recipe as unit/budget/test_boundaries.py.
    hard: dict[str, Any] = {
        "project_id_commitment_sha256": "a" * 64,
        "threshold_micros_usd": 100_000_000,
        "currency": "USD",
        "interval": "provider_month",
        "enforcement_status": "enforcing",
        "dashboard_evidence_sha256": "b" * 64,
        "runtime_credential_kind": "project_service_account",
        "runtime_admin_key_present": False,
    }
    committed = {
        name: hard[name]
        for name in (
            "project_id_commitment_sha256",
            "threshold_micros_usd",
            "currency",
            "interval",
            "enforcement_status",
            "dashboard_evidence_sha256",
        )
    }
    hard["settings_commitment_sha256"] = hashlib.sha256(
        canonical_mapping_bytes(committed)
    ).hexdigest()
    return {
        "schema_version": "tuntun.provider-review.v1",
        "provider": "openai",
        "accepted": True,
        "expires_at": utc_storage(now + timedelta(days=90)),
        "source_changed": False,
        "dashboard_changed": False,
        "purposes": ["cloud_stt", "cloud_reasoning", "cloud_tts", "web_search"],
        "models": ["gpt-5.6-sol"],
        "endpoint": "https://api.openai.com/v1",
        "workspace_id": None,
        "region": "global",
        "review_version": 1,
        "source_sha256": "c" * 64,
        "provider_hard_limit": hard,
    }


async def _setting(
    database: Any, key: str, value: dict[str, Any], now: datetime, *, original_factory=None
) -> None:
    encoded, updated_at = canonical_mapping_bytes(value).decode(), utc_storage(now)

    def write(tx: UnitOfWorkProtocol) -> None:
        tx.exec_driver_sql(
            "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?) "
            "ON CONFLICT(key) DO UPDATE SET value_json=excluded.value_json,"
            "updated_at=excluded.updated_at,version=runtime_settings.version+1",
            (key, encoded, updated_at),
        )

    factory = database.factory if original_factory is None else original_factory
    async with factory() as original:
        await original.run_sync(write)
        await original.commit()


class _RuntimeIdentities:
    def require_current(self, provider: str) -> RuntimeProviderIdentity:
        assert provider == "openai"
        return RuntimeProviderIdentity(
            project_id_commitment_sha256="a" * 64,
            credential_kind="project_service_account",
            admin_key_present=False,
        )


class _NoResources:
    async def close_turn(self, *, turn_id: UUID, reason: str) -> None:
        raise AssertionError("these fixtures never claim resource cleanup")

    async def close_owned_turn(
        self,
        *,
        handoff: _OperationHandoff,
        record: _Record,
        cleanup: _Cleanup,
        reason: SearchCloseReason,
    ) -> None:
        handoff._cleanup_owner(record, cleanup)
        assert handoff.routes is self
        raise AssertionError("these fixtures never claim resource cleanup")


@dataclass(frozen=True, slots=True)
class _Owner:
    handoff: _OperationHandoff
    record: _Record
    status: _WorkerFacet
    repository: SqlSearchStatusRepository
    guard: BudgetGuard
    service: SearchBudgetService
    clock: FakeClock
    evidence: BudgetEvidenceService
    originals: list[AsyncUnitOfWork]
    subject: SearchSubjectSnapshot


@asynccontextmanager
async def _owner(
    database, clock, catalog, evidence, *, hard=150_000_000, soft=100_000_000, admission=None
):
    # Async generator body executes inline in the actual TEST TASK.
    if admission is None:
        admission = SessionAdmission(
            uuid4(),
            uuid4(),
            context_session_id=uuid4(),
            one_turn_context=False,
        )
    tracker = PrivacyOperationTracker(None, max_turns=2)
    bridge = _SearchStatusBridge(process_epoch=database.process_epoch, clock=clock)
    bridge._configure_process_binding(
        _SearchProcessBinding(
            lease=database.process_lease,
            factory=database.factory,
            database=database.path,
            epoch=database.process_epoch,
        )
    )
    status = bridge._worker_facet()
    repository = SqlSearchStatusRepository(budget_evidence=evidence, clock=clock, status=status)
    originals: list[AsyncUnitOfWork] = []

    def original_factory() -> AsyncUnitOfWork:
        original = database.factory()
        originals.append(original)
        return original

    guard = BudgetGuard(
        original_factory,
        clock,
        catalog,
        SqlcipherCurrentProviderReviews(_RuntimeIdentities()),
        evidence,
        hard_limit=hard,
        soft_limit=soft,
    )
    service = SearchBudgetService(guard, status=status, status_repository=repository)
    async with search_subject_capture(
        database,
        clock,
        bridge,
        tracker,
        admission,
        originals=originals,
    ) as capture:

        def resolve_admission(turn_id):
            active = capture.sessions.active
            return active if active is not None and active.turn_id == turn_id else None

        handoff = _OperationHandoff(
            tracker,
            resolve_admission,
            _NoResources(),
            _NoResources(),
            status=bridge,
            uow_factory=original_factory,
            status_repository=repository,
        )
        record = handoff.begin(capture.admission.turn_id, provider_context=capture.context)
        capture.record = record
        assert record.admission == capture.sessions.active
        yield _Owner(
            handoff,
            record,
            status,
            repository,
            guard,
            service,
            clock,
            evidence,
            originals,
            capture.subject,
        )


def _cursor(owner: _Owner) -> tuple[Any, ...] | None:
    assert owner.record.status is not None
    value = owner.record.status.cursor
    if value is None:
        return None
    return (
        value.key,
        value.revision,
        value.phase,
        value.validation_entered,
        value.cleanup_complete,
        value.sources,
    )


async def _commit_status(database, owner, permit, write, *, original_factory=None) -> None:
    previous = _cursor(owner)
    original = (database.factory if original_factory is None else original_factory)()
    try:
        async with original:
            owner.handoff.status_bind_transaction(owner.record, permit, original)
            await original.run_sync(write)
            assert _cursor(owner) == previous
            assert owner.handoff.status_acknowledge(owner.record, permit) == "unresolved"
            await original.commit()
            assert _cursor(owner) == previous
            assert owner.handoff.status_acknowledge(owner.record, permit) == "unresolved"
    finally:
        acknowledgment = owner.handoff.status_acknowledge(owner.record, permit)
    assert acknowledgment == "committed"
    assert original.transaction_outcome.state == "committed"
    assert original.transaction_outcome.exit_complete


async def start_deciding(
    database: Any, owner: _Owner, *, setup_factory=None, original_factory=None
) -> None:
    repository = owner.repository
    async with (database.factory if setup_factory is None else setup_factory)() as original:
        await original.run_sync(repository.install_legacy_index_in_uow)
        await original.commit()
    start = owner.handoff.status_start(owner.record)

    def begin(tx: UnitOfWorkProtocol) -> None:
        repository.start_in_uow(
            tx,
            household_id=start._household_id,
            operation_id=start._operation_id,
            turn_id=start._turn_id,
            context_session_id=start._context_session_id,
            admitted_at=start._admitted_at,
            ownership=start,
        )

    await _commit_status(database, owner, start, begin, original_factory=original_factory)
    permit = owner.handoff.status_mutation(
        owner.record, event="decision_entered", sources=_SourceIds()
    )

    def decide(tx: UnitOfWorkProtocol) -> None:
        repository.transition_in_uow(
            tx,
            key=permit._key,
            expected_revision=permit._expected_revision,
            ownership=permit,
            event="decision_entered",
            phase="deciding",
            validation_entered=False,
        )

    await _commit_status(database, owner, permit, decide, original_factory=original_factory)
    assert _cursor(owner)[1:] == (1, "deciding", False, False, _SourceIds())
