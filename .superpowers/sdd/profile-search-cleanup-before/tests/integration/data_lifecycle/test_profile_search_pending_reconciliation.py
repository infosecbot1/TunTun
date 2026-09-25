from __future__ import annotations

from datetime import timedelta
from types import SimpleNamespace
from typing import Any, NoReturn
from uuid import UUID, uuid4

import pytest
from tuntun_contracts.base import canonical_bytes
from tuntun_core.adapters.sqlcipher.data_lifecycle import (
    SqlProfileDeletionJobRepository,
    SqlProfileDeletionSourceIntegrity,
    _post_deletion_backup_id,
    _profile_deletion_tombstone_id,
)
from tuntun_core.services.actions.parameter_binding import ActionBindingVerifier
from tuntun_core.services.budget.evidence import BudgetEvidenceService
from tuntun_core.services.data_lifecycle.deletion import (
    BackupReconciliationResult,
    ManagedBackupReconciliationPending,
    PostDeletionBackup,
    ProfileDeletionService,
)
from tuntun_core.services.storage_time import utc_storage

from tests.identity_support import build_test_task1_accounting_factory
from tests.integration.data_lifecycle.test_export_delete import (
    NOW,
    _MutableClock,
    _profile_delete_command_for,
    _task1_test_keys,
)
from tests.integration.data_lifecycle.test_profile_search_transaction import (
    _authentic_search_chain,
    _seed_owner_profile,
)
from tests.integration.storage.conftest import migrated_database as migrated_database


def _complete_rows(db: Any, statement: str, parameters: tuple[object, ...] = ()) -> tuple:
    return tuple(
        tuple((str(key), row[key]) for key in row)
        for row in db.exec_driver_sql(statement, parameters).mappings().all()
    )


async def _pending_case(migrated_database: Any) -> SimpleNamespace:
    clock = _MutableClock(NOW)
    keys = _task1_test_keys()
    factory, guard = build_test_task1_accounting_factory(
        migrated_database.engine,
        clock,
        keys,
    )
    try:
        evidence = BudgetEvidenceService(
            keys.receipt.root_key,
            keys.receipt.key_id,
            clock,
        )
        profile_id, household_id = uuid4(), uuid4()
        _seed_owner_profile(migrated_database.engine, household_id, profile_id)
        command, auth = _profile_delete_command_for(
            profile_id=profile_id,
            household_id=household_id,
            actor_id=profile_id,
        )
        jobs = SqlProfileDeletionJobRepository(factory, clock)
        open_job = await jobs.begin_or_resume(command, auth)
        pending = await jobs.mark_backup_reconciliation_pending(
            open_job.job_id,
            _profile_deletion_tombstone_id(profile_id, command.idempotency_key),
        )
        assert pending.state == "backup_reconciliation_pending"
        with migrated_database.engine.begin() as connection:
            changed = connection.exec_driver_sql(
                "UPDATE subjects SET active=0,authority_generation=2,version=4,"
                "updated_at=?,revoked_at=? WHERE id=? AND active=1 AND version=3",
                (utc_storage(NOW), utc_storage(NOW), str(profile_id)),
            ).rowcount
            assert changed == 1
        return SimpleNamespace(
            factory=factory,
            guard=guard,
            evidence=evidence,
            clock=clock,
            jobs=jobs,
            job=pending,
            profile_id=profile_id,
            household_id=household_id,
        )
    except BaseException:
        await factory.aclose()
        raise


async def _settled_chain(
    case: SimpleNamespace,
    *,
    subject_id: UUID | None = None,
    turn_id: UUID | None = None,
    record_receipt: bool = True,
) -> SimpleNamespace:
    return await _authentic_search_chain(
        factory=case.factory,
        clock=case.clock,
        guard=case.guard,
        budget_evidence=case.evidence,
        household_id=case.household_id if subject_id == case.profile_id else uuid4(),
        subject_id=subject_id or uuid4(),
        transport_phase="network_invocation_starting",
        decision_code="answered_with_citations",
        turn_id=turn_id,
        record_receipt=record_receipt,
    )


async def _mutate_one(
    factory: Any,
    statement: str,
    parameters: tuple[object, ...],
) -> None:
    async with factory() as uow:
        changed = await uow.run_sync(
            lambda db: int(db.exec_driver_sql(statement, parameters).rowcount)
        )
        assert changed == 1
        await uow.commit()


def _route_key(chain: SimpleNamespace) -> str:
    return f"search.route.authorization.{chain.route.route_authorization_id}"


async def _delete_route(case: SimpleNamespace, chain: SimpleNamespace) -> None:
    await _mutate_one(
        case.factory,
        "DELETE FROM runtime_settings WHERE key=?",
        (_route_key(chain),),
    )


async def _delete_receipt(case: SimpleNamespace, chain: SimpleNamespace) -> None:
    await _mutate_one(
        case.factory,
        "DELETE FROM runtime_settings WHERE key=?",
        (chain.receipt_key,),
    )


async def _delete_marker(case: SimpleNamespace, chain: SimpleNamespace) -> None:
    await _mutate_one(
        case.factory,
        "DELETE FROM idempotency_receipts "
        "WHERE operation='search.route.consume' AND scope=? AND idempotency_key=?",
        (
            str(chain.route.route_authorization_id),
            str(chain.route.attempt_id),
        ),
    )


async def _ledger_id(case: SimpleNamespace, chain: SimpleNamespace) -> UUID:
    async with case.factory() as uow:
        raw = await uow.run_sync(
            lambda db: str(
                db.exec_driver_sql(
                    "SELECT id FROM cost_ledger WHERE reservation_id=?",
                    (str(chain.route.budget_reservation_id),),
                ).scalar_one()
            )
        )
        await uow.rollback()
    return UUID(raw)


async def _state_snapshot(case: SimpleNamespace) -> dict[str, tuple]:
    profile_id = str(case.profile_id)
    scope = f"profile:{case.profile_id}"
    statements = {
        "search_sources": (
            "SELECT * FROM runtime_settings "
            "WHERE key GLOB 'search.route.authorization.*' "
            "OR key GLOB 'search.receipt.*' ORDER BY key",
            (),
        ),
        "consume_markers": (
            "SELECT * FROM idempotency_receipts "
            "WHERE operation='search.route.consume' ORDER BY scope,idempotency_key,id",
            (),
        ),
        "provider_calls": ("SELECT * FROM provider_calls ORDER BY id", ()),
        "reservations": ("SELECT * FROM budget_reservations ORDER BY id", ()),
        "ledger": ("SELECT * FROM cost_ledger ORDER BY id", ()),
        "deletion_job": (
            "SELECT * FROM idempotency_receipts "
            "WHERE operation='profile.delete' AND scope=? ORDER BY id",
            (scope,),
        ),
        "profile": ("SELECT * FROM subjects WHERE id=?", (profile_id,)),
        "sessions": (
            "SELECT * FROM sessions WHERE speaker_subject_id=? ORDER BY id",
            (profile_id,),
        ),
        "managed_backups": ("SELECT * FROM managed_backups ORDER BY backup_id", ()),
    }

    def read(db: Any) -> dict[str, tuple]:
        return {
            name: _complete_rows(db, statement, parameters)
            for name, (statement, parameters) in statements.items()
        }

    async with case.factory() as uow:
        snapshot = await uow.run_sync(read)
        await uow.rollback()
    return snapshot


class _DestroyForbidden:
    async def destroy_profile_data(self, *_args: object, **_kwargs: object) -> UUID:
        raise AssertionError("upgrade-pending reconciliation must not rerun destruction")


class _ForbiddenDownstream:
    def __init__(self) -> None:
        self.calls: list[str] = []

    def _called(self, operation: str) -> NoReturn:
        self.calls.append(operation)
        raise AssertionError(f"integrity must run before downstream effect: {operation}")

    async def revoke_subject(self, _profile_id: UUID) -> None:
        self._called("sessions")

    async def cancel_available_for_deleted_profile(self, _profile_id: UUID) -> tuple[str, ...]:
        self._called("action_results")

    async def delete_all_containing(self, _profile_id: UUID) -> BackupReconciliationResult:
        self._called("backups.delete")

    async def checkpoint_truncate_wal(self) -> None:
        self._called("database.checkpoint")

    async def create_verified_post_deletion_backup(
        self,
        *,
        job_id: UUID,
        profile_id: UUID,
        household_id: UUID,
    ) -> PostDeletionBackup:
        del job_id, profile_id, household_id
        self._called("post_delete_archive")

    async def create_verified_post_deletion_once(
        self,
        job_id: UUID,
        profile_id: UUID,
    ) -> PostDeletionBackup:
        del job_id, profile_id
        self._called("backups.create")


class _OrderedDownstream:
    def __init__(self, case: SimpleNamespace) -> None:
        self.case = case
        self.calls: list[str] = []

    async def revoke_subject(self, profile_id: UUID) -> None:
        assert profile_id == self.case.profile_id
        self.calls.append("sessions")

    async def cancel_available_for_deleted_profile(self, profile_id: UUID) -> tuple[str, ...]:
        assert profile_id == self.case.profile_id
        self.calls.append("action_results")
        return ()

    async def delete_all_containing(self, profile_id: UUID) -> BackupReconciliationResult:
        assert profile_id == self.case.profile_id
        self.calls.append("backups.delete")
        return BackupReconciliationResult(deleted_backup_ids=())

    async def checkpoint_truncate_wal(self) -> None:
        self.calls.append("database.checkpoint")

    async def create_verified_post_deletion_backup(
        self,
        *,
        job_id: UUID,
        profile_id: UUID,
        household_id: UUID,
    ) -> PostDeletionBackup:
        assert (job_id, profile_id, household_id) == (
            self.case.job.job_id,
            self.case.profile_id,
            self.case.household_id,
        )
        self.calls.append("post_delete_archive")
        return PostDeletionBackup(
            job_id=job_id,
            profile_id=profile_id,
            backup_id=_post_deletion_backup_id(job_id, profile_id),
        )

    async def create_verified_post_deletion_once(
        self,
        job_id: UUID,
        profile_id: UUID,
    ) -> PostDeletionBackup:
        assert (job_id, profile_id) == (self.case.job.job_id, self.case.profile_id)
        self.calls.append("backups.create")
        return PostDeletionBackup(
            job_id=job_id,
            profile_id=profile_id,
            backup_id=_post_deletion_backup_id(job_id, profile_id),
        )


def _service(case: SimpleNamespace, downstream: Any) -> ProfileDeletionService:
    return ProfileDeletionService(
        sessions=downstream,
        source_integrity=SqlProfileDeletionSourceIntegrity(case.factory),
        profile_data=_DestroyForbidden(),
        deletion_jobs=case.jobs,
        backups=downstream,
        database=downstream,
        binding_verifier=ActionBindingVerifier(),
        post_deletion_backups=downstream,
        action_results=downstream,
    )


async def _assert_pending_failure(case: SimpleNamespace, reason: str) -> None:
    downstream = _ForbiddenDownstream()
    service = _service(case, downstream)
    before = await _state_snapshot(case)

    with pytest.raises(ManagedBackupReconciliationPending) as caught:
        await service.reconcile_pending()

    assert caught.value.args == (reason,)
    assert downstream.calls == []
    assert await _state_snapshot(case) == before
    pending = await case.jobs.pending_backup_reconciliation_jobs()
    assert len(pending) == 1
    assert pending[0].job_id == case.job.job_id
    assert pending[0].state == "backup_reconciliation_pending"


@pytest.mark.asyncio
async def test_upgrade_pending_target_graph_blocks_before_every_downstream_effect(
    migrated_database,
) -> None:
    case = await _pending_case(migrated_database)
    try:
        await _settled_chain(case, subject_id=case.profile_id)
        await _assert_pending_failure(case, "profile_search_evidence_retained")
    finally:
        await case.factory.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("shape", "reason"),
    (
        ("orphan", "profile_search_receipt_orphan_unassignable"),
        ("malformed", "profile_search_receipt_integrity"),
        ("missing", "profile_search_receipt_orphan_unassignable"),
        ("mixed", "profile_search_receipt_integrity"),
    ),
)
async def test_upgrade_pending_receipt_graph_blocks_before_downstream_effects(
    migrated_database,
    shape: str,
    reason: str,
) -> None:
    case = await _pending_case(migrated_database)
    try:
        first = await _settled_chain(case)
        assert first.receipt is not None
        first_ledger_id = await _ledger_id(case, first)
        if shape == "orphan":
            await _delete_route(case, first)
            await _delete_marker(case, first)
        elif shape == "malformed":
            await _mutate_one(
                case.factory,
                "UPDATE runtime_settings SET value_json=? WHERE key=?",
                ("{}", first.receipt_key),
            )
        else:
            receipt_values = first.receipt.model_dump(mode="python")
            if shape == "missing":
                second_route_id = uuid4()
                second_reservation_id = uuid4()
                second_ledger_id = uuid4()
            else:
                second = await _settled_chain(
                    case,
                    turn_id=first.route.turn_id,
                    record_receipt=False,
                )
                second_route_id = second.route.route_authorization_id
                second_reservation_id = second.route.budget_reservation_id
                second_ledger_id = await _ledger_id(case, second)
                assert second.receipt is None
                assert second.route.turn_id == first.route.turn_id
                assert second.route.subject_id != first.route.subject_id
                assert second.route.household_id != first.route.household_id
            receipt_values.update(
                route_authorization_ids=(
                    first.route.route_authorization_id,
                    second_route_id,
                ),
                budget_reservation_ids=(
                    first.route.budget_reservation_id,
                    second_reservation_id,
                ),
                budget_settlement_ids=(first_ledger_id, second_ledger_id),
                mode="experimental_multi_pass",
                pass_count=2,
            )
            changed_receipt = type(first.receipt).model_validate(receipt_values)
            await _mutate_one(
                case.factory,
                "UPDATE runtime_settings SET value_json=? WHERE key=?",
                (canonical_bytes(changed_receipt).decode("utf-8"), first.receipt_key),
            )

        await _assert_pending_failure(case, reason)
    finally:
        await case.factory.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("expired", (False, True))
async def test_upgrade_pending_orphan_marker_blocks_regardless_of_expiry(
    migrated_database,
    expired: bool,
) -> None:
    case = await _pending_case(migrated_database)
    try:
        chain = await _settled_chain(case)
        await _delete_route(case, chain)
        await _delete_receipt(case, chain)
        if expired:
            await _mutate_one(
                case.factory,
                "UPDATE idempotency_receipts SET expires_at=? "
                "WHERE operation='search.route.consume' AND scope=? AND idempotency_key=?",
                (
                    utc_storage(case.clock.now() - timedelta(seconds=1)),
                    str(chain.route.route_authorization_id),
                    str(chain.route.attempt_id),
                ),
            )
        await _assert_pending_failure(
            case,
            "profile_search_consumption_orphan_unassignable",
        )
    finally:
        await case.factory.aclose()


@pytest.mark.asyncio
async def test_upgrade_pending_complete_unrelated_graph_preserves_source_and_orders_completion(
    migrated_database,
) -> None:
    case = await _pending_case(migrated_database)
    try:
        unrelated = await _settled_chain(case)
        assert unrelated.route.subject_id != case.profile_id
        before = await _state_snapshot(case)
        downstream = _OrderedDownstream(case)

        outcomes = await _service(case, downstream).reconcile_pending()

        assert len(outcomes) == 1
        outcome = outcomes[0]
        assert outcome.job_id == case.job.job_id
        assert outcome.profile_id == case.profile_id
        assert outcome.state == "complete"
        assert outcome.post_deletion_backup_id == _post_deletion_backup_id(
            case.job.job_id,
            case.profile_id,
        )
        assert downstream.calls == [
            "sessions",
            "action_results",
            "backups.delete",
            "database.checkpoint",
            "post_delete_archive",
            "backups.create",
        ]
        after = await _state_snapshot(case)
        for name in before.keys() - {"deletion_job"}:
            assert after[name] == before[name]
        job = dict(after["deletion_job"][0])
        assert job["state"] == "complete"
        assert await case.jobs.pending_backup_reconciliation_jobs() == ()
    finally:
        await case.factory.aclose()
