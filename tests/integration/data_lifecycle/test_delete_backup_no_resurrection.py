from __future__ import annotations

import asyncio
import multiprocessing
import os
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path
from typing import Any, Literal, NoReturn, Protocol, cast
from uuid import UUID, uuid4

import pytest
from alembic import command as alembic_command
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_contracts.budget import (
    BudgetReservationRequest,
    BudgetSettlementRequest,
    WebSearchUsageUnits,
)
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.policy import AuthContext
from tuntun_contracts.reachy import SafetyReceipt
from tuntun_contracts.search import SearchRouteAuthorization
from tuntun_core.adapters.sqlcipher import data_lifecycle as sql_lifecycle
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.data_lifecycle import (
    SqlCipherBackupContentIndexer,
    SqlDatabaseMaintenance,
    SqlManagedBackupCatalog,
)
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.bootstrap.lifecycle import StartupTurnRecovery
from tuntun_core.config.secure_paths import ensure_private_directory
from tuntun_core.deploy.ownership_store import OwnershipStore, fence_installation
from tuntun_core.services.budget.evidence import BudgetEvidenceService
from tuntun_core.services.budget.month import singapore_month_key
from tuntun_core.services.data_lifecycle.backup import (
    BackupCatalogPort,
    BackupCreateCommand,
    ManagedBackup,
    backup_create_parameters,
)
from tuntun_core.services.data_lifecycle.backup_format import (
    BackupFormatError,
    BackupIdentity,
    BackupKeyBundle,
    BackupReader,
    BackupRecipient,
    BackupWriter,
)
from tuntun_core.services.data_lifecycle.deletion import ManagedBackupReconciliationPending
from tuntun_core.services.data_lifecycle.recovery import DataLifecycleStartupReconciler
from tuntun_core.services.providers.call_repository import ProviderCallRepository
from tuntun_core.services.providers.redaction_repository import RedactionReceiptRepository
from tuntun_core.services.search.receipts import ControlledSearchReceiptStore
from tuntun_core.services.search.route_authorization import SqlSearchRouteAuthorizations

from tests.identity_support import build_test_budget_guard
from tests.integration.data_lifecycle.test_export_delete import (
    BACKUP_LOCAL_SLOT_KEY,
    SQLCIPHER_KEY,
    _binding,
    _Clock,
    _lifecycle_config,
    _LifecycleDatabase,
    _private_path,
    _profile_delete_command_for,
    _seed_deleted_profile_memory,
    _seed_deletion_inventory,
    _sql_profile_deletion_service,
    _task1_test_keys,
)
from tests.integration.search.test_search_receipts import _draft as _search_receipt_draft

_LOCAL_SLOT_RECIPIENT_ID = "local-slot"
_LOCAL_SLOT_KEY_ID = "local-slot-v1"
_CRASH_EXIT_CODE = 91
type _DeleteCrashBoundary = Literal[
    "after_tombstone",
    "after_first_backup_delete",
    "after_wal_checkpoint",
    "before_post_backup",
    "after_post_backup_begin_create",
]
_DELETE_CRASH_BOUNDARIES: tuple[_DeleteCrashBoundary, ...] = (
    "after_tombstone",
    "after_first_backup_delete",
    "after_wal_checkpoint",
    "before_post_backup",
)


@pytest.fixture
def lifecycle_database(tmp_path: Path) -> Iterator[_LifecycleDatabase]:
    path = _private_path(tmp_path, "lifecycle.db")
    alembic_command.upgrade(_lifecycle_config(path), "head")
    engine = create_sqlcipher_engine(path, SQLCIPHER_KEY)
    try:
        yield _LifecycleDatabase(path, engine)
    finally:
        engine.dispose()


class _ProfileDataDestroyer(Protocol):
    async def destroy_profile_data(
        self,
        profile_id: UUID,
        expected_version: int,
        auth: AuthContext,
    ) -> UUID: ...


class _DatabaseMaintenance(Protocol):
    async def checkpoint_truncate_wal(self) -> None: ...


class _PostDeletionBackups(Protocol):
    async def create_verified_post_deletion_backup(
        self,
        *,
        job_id: UUID,
        profile_id: UUID,
        household_id: UUID,
    ) -> object: ...


class _CrashAfterTombstone:
    def __init__(self, delegate: _ProfileDataDestroyer) -> None:
        self._delegate = delegate

    async def destroy_profile_data(
        self,
        profile_id: UUID,
        expected_version: int,
        auth: AuthContext,
    ) -> UUID:
        await self._delegate.destroy_profile_data(profile_id, expected_version, auth)
        _crash_now()


class _CrashAfterWalCheckpoint:
    def __init__(self, delegate: _DatabaseMaintenance) -> None:
        self._delegate = delegate

    async def checkpoint_truncate_wal(self) -> None:
        await self._delegate.checkpoint_truncate_wal()
        _crash_now()


class _CrashBeforePostDeletionBackup:
    async def create_verified_post_deletion_backup(
        self,
        *,
        job_id: UUID,
        profile_id: UUID,
        household_id: UUID,
    ) -> object:
        del job_id, profile_id, household_id
        _crash_now()


class _CrashAfterPostDeletionBeginCreate:
    def __init__(self, delegate: BackupCatalogPort) -> None:
        self._delegate = delegate

    async def begin_create(self, command: BackupCreateCommand) -> ManagedBackup | None:
        existing = await self._delegate.begin_create(command)
        if command.binding.action_name == "backup.post_deletion.create":
            _crash_now()
        return existing

    def __getattr__(self, name: str) -> object:
        return getattr(self._delegate, name)


@dataclass(frozen=True, slots=True)
class _ManagedArchive:
    backup_id: UUID
    path: Path
    manifest_sha256: str


type _SettledSearchAccounting = tuple[
    tuple[object, ...],
    tuple[object, ...],
    tuple[object, ...],
]


@dataclass(frozen=True, slots=True)
class _SettledSearchArchiveProof:
    route_authorization_id: UUID
    turn_id: UUID
    attempt_id: UUID
    reservation_id: UUID
    provider_call_id: UUID
    settlement_id: UUID
    route_key: str
    receipt_key: str
    accounting: _SettledSearchAccounting


class _ReadyRecoveryLease:
    def require_held(self) -> None:
        return None


class _ReadyRecoveryReachy:
    def __init__(self, order: list[str]) -> None:
        self._order = order

    async def stop_all(self, turn_id: object) -> SafetyReceipt:
        assert turn_id is None
        self._order.append("reachy")
        return SafetyReceipt(
            turn_id=None,
            playback_stopped=True,
            motion_stopped=True,
            buffers_cleared=True,
        )


class _ReadyRecoveryBudgetReconciler:
    def __init__(self, order: list[str]) -> None:
        self._order = order

    async def drain_restart_open_attempts(self, cutoff: object) -> None:
        del cutoff
        self._order.append("budget")


class _ReadyRecoveryLifecycleReconciler:
    def __init__(self, order: list[str]) -> None:
        self._order = order

    async def reconcile_pending(self) -> object:
        self._order.append("lifecycle")
        return object()


async def _create_real_managed_backup(
    database: _LifecycleDatabase,
    factory: AsyncUnitOfWorkFactory,
    *,
    household_id: UUID,
    actor_id: UUID,
    label: str,
) -> _ManagedArchive:
    backup_id = uuid4()
    destination = database.path.parent / "managed-backups" / f"{label}-{backup_id}.ttbk"
    ensure_private_directory(destination.parent)
    catalog = SqlManagedBackupCatalog(factory, clock=_Clock().now)
    command = _backup_create_command(
        household_id=household_id,
        actor_id=actor_id,
        backup_id=backup_id,
        destination=destination,
    )

    assert await catalog.begin_create(command) is None
    snapshot = await SqlDatabaseMaintenance(
        factory,
        snapshot_root=database.path.parent / "online-snapshots",
    ).verified_online_backup_after_checkpoint()
    content_profile_ids = await SqlCipherBackupContentIndexer().active_profile_ids(
        snapshot,
        SQLCIPHER_KEY,
    )
    manifest = BackupWriter(destination).write(
        snapshot,
        (BackupRecipient.local_slot(_LOCAL_SLOT_RECIPIENT_ID, _LOCAL_SLOT_KEY_ID),),
        BackupKeyBundle(local_slot_key=BACKUP_LOCAL_SLOT_KEY),
    )
    await catalog.complete_create(
        command,
        manifest=manifest,
        path=destination,
        confirmation_label=f"{label}-{manifest.manifest_sha256[:12]}",
        content_profile_ids=content_profile_ids,
    )
    await catalog.mark_verified(backup_id, manifest_sha256=manifest.manifest_sha256)
    return _ManagedArchive(
        backup_id=backup_id,
        path=destination,
        manifest_sha256=manifest.manifest_sha256,
    )


def _backup_create_command(
    *,
    household_id: UUID,
    actor_id: UUID,
    backup_id: UUID,
    destination: Path,
) -> BackupCreateCommand:
    proposal_id = uuid4()
    idempotency_key = uuid4()
    parameters = backup_create_parameters(
        backup_id=backup_id,
        recipient_key_id=_LOCAL_SLOT_KEY_ID,
    )
    return BackupCreateCommand(
        household_id=household_id,
        proposal_id=proposal_id,
        idempotency_key=idempotency_key,
        backup_id=backup_id,
        recipient_key_id=_LOCAL_SLOT_KEY_ID,
        destination=destination,
        binding=_binding(
            household_id=household_id,
            proposal_id=proposal_id,
            idempotency_key=idempotency_key,
            action_name="backup.create",
            resource_type="backup",
            resource_id=backup_id,
            actor_id=actor_id,
            parameters=parameters,
        ),
    )


async def _active_profiles_in_archive(path: Path, quarantine: Path) -> tuple[UUID, ...]:
    ensure_private_directory(quarantine)
    verified = BackupReader(quarantine).verify(
        path,
        BackupIdentity.local_slot(
            _LOCAL_SLOT_RECIPIENT_ID,
            _LOCAL_SLOT_KEY_ID,
            BACKUP_LOCAL_SLOT_KEY,
        ),
    )
    return await SqlCipherBackupContentIndexer().active_profile_ids(
        verified.path,
        SQLCIPHER_KEY,
    )


def _read_settled_search_accounting(
    db: Any,
    *,
    reservation_id: UUID,
    attempt_id: UUID,
    provider_call_id: UUID,
    settlement_id: UUID,
) -> _SettledSearchAccounting:
    reservation = tuple(
        db.exec_driver_sql(
            "SELECT * FROM budget_reservations WHERE id=? AND attempt_id=?",
            (str(reservation_id), str(attempt_id)),
        ).one()
    )
    provider_call = tuple(
        db.exec_driver_sql(
            "SELECT * FROM provider_calls WHERE id=? AND budget_reservation_id=? AND attempt_id=?",
            (str(provider_call_id), str(reservation_id), str(attempt_id)),
        ).one()
    )
    cost_ledger = tuple(
        db.exec_driver_sql(
            "SELECT * FROM cost_ledger WHERE reservation_id=?",
            (str(reservation_id),),
        ).one()
    )
    assert cost_ledger[0] == str(settlement_id)
    return reservation, provider_call, cost_ledger


async def _persist_settled_target_search(
    factory: AsyncUnitOfWorkFactory,
    *,
    clock: _Clock,
    inventory_route: SearchRouteAuthorization,
) -> _SettledSearchArchiveProof:
    keys = _task1_test_keys()
    evidence = BudgetEvidenceService(keys.receipt.root_key, keys.receipt.key_id, clock)
    guard = build_test_budget_guard(factory, clock, keys)
    now = clock.now()
    request_id = uuid4()
    attempt_id = uuid4()
    turn_id = uuid4()
    route_authorization_id = uuid4()
    reservation = await guard.reserve(
        BudgetReservationRequest(
            household_id=inventory_route.household_id,
            turn_id=turn_id,
            request_id=request_id,
            attempt_id=attempt_id,
            provider="openai",
            model="gpt-5.6-sol",
            category="web_search",
            usage_ceiling=WebSearchUsageUnits(
                category="web_search",
                input_tokens=2_000,
                output_tokens=1_000,
                web_search_calls=1,
            ),
            month_key=singapore_month_key(now),
        )
    )
    assert reservation.outcome in {"allow", "allow_soft_warning"}
    assert reservation.pricing_version is not None
    route = SearchRouteAuthorization(
        schema_version="1.0",
        route_authorization_id=route_authorization_id,
        request_id=request_id,
        attempt_id=attempt_id,
        household_id=inventory_route.household_id,
        subject_id=inventory_route.subject_id,
        subject_authority_generation=inventory_route.subject_authority_generation,
        session_id=inventory_route.session_id,
        turn_id=turn_id,
        experimental_parent_capability_id=None,
        pass_number=1,
        consent_receipt_id=inventory_route.consent_receipt_id,
        consent_generation=inventory_route.consent_generation,
        privacy_generation=inventory_route.privacy_generation,
        purpose="web_search",
        provider="openai",
        model="gpt-5.6-sol",
        provider_review_version="provider-review-v1",
        policy_version="policy-v1",
        pricing_version=reservation.pricing_version,
        citation_review_version="citation-review-v1",
        source_cap=8,
        pass_cap=1,
        budget_reservation_id=reservation.reservation_id,
        idempotency_key=uuid4(),
        request_commitment=commit_private(
            keys.receipt.root_key,
            keys.receipt.key_id,
            "provider.request.web_search",
            canonical_mapping_bytes(
                {
                    "profile_id": str(inventory_route.subject_id),
                    "route_authorization_id": str(route_authorization_id),
                }
            ),
        ),
        issued_at=now,
        expires_at=now + timedelta(seconds=30),
    )
    routes = SqlSearchRouteAuthorizations()
    async with factory() as uow:
        await routes.persist_issued_in_uow(uow, route)
        persisted_route, claim = await routes.consume_for_adapter_in_uow(
            uow,
            route.route_authorization_id,
            now,
        )
        await uow.commit()
    assert persisted_route == route

    await guard.mark_sent(route.budget_reservation_id, route.attempt_id)
    provider_calls = ProviderCallRepository(
        factory,
        clock,
        RedactionReceiptRepository(factory, clock),
        evidence=evidence,
    )
    await provider_calls.mark_network_invocation_starting(claim.provider_call_id)
    usage_receipt = evidence.attest_provider_usage(
        call_id=claim.provider_call_id,
        route=route,
        category="web_search",
        accounting_basis="provider_reported_exact",
        billable_usage=WebSearchUsageUnits(
            category="web_search",
            input_tokens=11,
            output_tokens=7,
            web_search_calls=1,
        ),
        provider_response_identifier="resp_profile_search_archive_1",
    )
    await provider_calls.finish(
        claim.provider_call_id,
        "succeeded",
        route,
        usage_receipt,
    )
    settlement = await guard.settle(
        BudgetSettlementRequest(
            reservation_id=route.budget_reservation_id,
            attempt_id=route.attempt_id,
        )
    )
    receipt_store = ControlledSearchReceiptStore(
        uow_factory=factory,
        routes=routes,
        clock=clock,
        budget_evidence=evidence,
        commitment_root=keys.receipt.root_key,
        commitment_key_id=keys.receipt.key_id,
    )
    receipt = await receipt_store.record(_search_receipt_draft(route))
    assert receipt.route_authorization_ids == (route.route_authorization_id,)
    assert receipt.budget_reservation_ids == (route.budget_reservation_id,)
    assert receipt.actual_cost_micro_sgd == settlement.charged_micros_sgd
    assert len(receipt.budget_settlement_ids) == 1
    settlement_id = receipt.budget_settlement_ids[0]

    async with factory() as uow:
        accounting = await uow.run_sync(
            lambda db: _read_settled_search_accounting(
                db,
                reservation_id=route.budget_reservation_id,
                attempt_id=route.attempt_id,
                provider_call_id=claim.provider_call_id,
                settlement_id=settlement_id,
            )
        )
        await uow.rollback()
    return _SettledSearchArchiveProof(
        route_authorization_id=route.route_authorization_id,
        turn_id=route.turn_id,
        attempt_id=route.attempt_id,
        reservation_id=route.budget_reservation_id,
        provider_call_id=claim.provider_call_id,
        settlement_id=settlement_id,
        route_key=routes._key(route.route_authorization_id),
        receipt_key=receipt_store.key_for_turn(route.turn_id),
        accounting=accounting,
    )


def _crash_now() -> NoReturn:
    os._exit(_CRASH_EXIT_CODE)


def _install_delete_crash_boundary(
    deletion: object,
    boundary: _DeleteCrashBoundary,
) -> Callable[[], None]:
    instrumented = cast(Any, deletion)
    if boundary == "after_tombstone":
        instrumented._profile_data = _CrashAfterTombstone(
            cast(_ProfileDataDestroyer, instrumented._profile_data)
        )
        return lambda: None
    if boundary == "after_wal_checkpoint":
        instrumented._database = _CrashAfterWalCheckpoint(
            cast(_DatabaseMaintenance, instrumented._database)
        )
        return lambda: None
    if boundary == "before_post_backup":
        post_deletion = instrumented._post_deletion_backups
        if post_deletion is None:
            raise RuntimeError("post deletion backup creator missing")
        instrumented._post_deletion_backups = _CrashBeforePostDeletionBackup()
        return lambda: None
    if boundary == "after_post_backup_begin_create":
        post_deletion = instrumented._post_deletion_backups
        if post_deletion is None:
            raise RuntimeError("post deletion backup creator missing")
        real_catalog = cast(Any, post_deletion)._catalog
        cast(Any, post_deletion)._catalog = _CrashAfterPostDeletionBeginCreate(real_catalog)

        def restore_catalog() -> None:
            cast(Any, post_deletion)._catalog = real_catalog

        return restore_catalog
    if boundary == "after_first_backup_delete":
        real_unlink = sql_lifecycle._unlink_managed_backup_archive
        calls = 0

        def unlink_and_crash(path: Path) -> None:
            nonlocal calls
            real_unlink(path)
            calls += 1
            if calls == 1:
                _crash_now()

        sql_lifecycle._unlink_managed_backup_archive = unlink_and_crash

        def restore_unlink() -> None:
            sql_lifecycle._unlink_managed_backup_archive = real_unlink

        return restore_unlink
    raise AssertionError(f"unhandled boundary: {boundary}")


def _delete_profile_in_child_until_boundary(
    database_path: Path,
    household_id: UUID,
    profile_id: UUID,
    boundary: _DeleteCrashBoundary,
    actor_id: UUID | None = None,
) -> None:
    async def run() -> None:
        engine = create_sqlcipher_engine(database_path, SQLCIPHER_KEY)
        database = _LifecycleDatabase(database_path, engine)
        factory, deletion = _sql_profile_deletion_service(
            database,
            clock=_Clock(),
            backups=None,
        )
        restore_boundary = _install_delete_crash_boundary(deletion, boundary)
        try:
            command, auth = _profile_delete_command_for(
                profile_id=profile_id,
                household_id=household_id,
                actor_id=actor_id or profile_id,
            )
            await deletion.delete(command, auth)
        finally:
            restore_boundary()
            await factory.aclose()
            engine.dispose()

    asyncio.run(run())


def _run_delete_crash_boundary(
    database: _LifecycleDatabase,
    *,
    household_id: UUID,
    profile_id: UUID,
    boundary: _DeleteCrashBoundary,
    actor_id: UUID | None = None,
) -> None:
    context = multiprocessing.get_context("fork")
    process = context.Process(
        target=_delete_profile_in_child_until_boundary,
        args=(database.path, household_id, profile_id, boundary, actor_id),
    )
    process.start()
    try:
        process.join(timeout=20)
    finally:
        if process.is_alive():
            process.kill()
            process.join(timeout=5)
    assert process.exitcode == _CRASH_EXIT_CODE


def _profile_is_revoked(database: _LifecycleDatabase, profile_id: UUID) -> bool:
    with database.engine.connect() as connection:
        row = connection.exec_driver_sql(
            "SELECT active,revoked_at FROM subjects WHERE id=?",
            (str(profile_id),),
        ).one()
    return row[0] == 0 and row[1] is not None


def _managed_backup_ids(database: _LifecycleDatabase) -> set[UUID]:
    with database.engine.connect() as connection:
        rows = connection.exec_driver_sql("SELECT backup_id FROM managed_backups").fetchall()
    return {_uuid_text(row[0]) for row in rows}


def _deletion_job_states(database: _LifecycleDatabase, profile_id: UUID) -> tuple[str, ...]:
    with database.engine.connect() as connection:
        rows = connection.exec_driver_sql(
            "SELECT state FROM idempotency_receipts "
            "WHERE operation='profile.delete' AND scope=? ORDER BY first_seen_at,id",
            (f"profile:{profile_id}",),
        ).fetchall()
    return tuple(str(row[0]) for row in rows)


def _write_wal_sentinel(
    database: _LifecycleDatabase,
    *,
    profile_id: UUID,
    sentinel: bytes,
) -> None:
    with database.engine.begin() as connection:
        connection.exec_driver_sql("PRAGMA journal_mode=WAL")
        connection.exec_driver_sql(
            "UPDATE subjects SET encrypted_display_label=? WHERE id=?",
            (sentinel, str(profile_id)),
        )


def _assert_wal_sentinel_absent(database: _LifecycleDatabase, sentinel: bytes) -> None:
    wal = Path(f"{database.path}-wal")
    if wal.exists():
        assert sentinel not in wal.read_bytes()
        assert wal.stat().st_size == 0
    shm = Path(f"{database.path}-shm")
    if shm.exists():
        assert sentinel not in shm.read_bytes()


async def _assert_archives_cannot_resurrect_profile(
    database: _LifecycleDatabase,
    *,
    profile_id: UUID,
    pre_delete_archives: tuple[_ManagedArchive, ...],
    post_deletion_backup_id: UUID,
    settled_search: _SettledSearchArchiveProof,
) -> None:
    for archive in pre_delete_archives:
        assert not archive.path.exists()
        with pytest.raises(BackupFormatError, match="archive_or_quarantine_identity"):
            await _active_profiles_in_archive(
                archive.path,
                database.path.parent / f"deleted-{archive.backup_id}",
            )

    post_delete_path = database.path.parent / "managed-backups" / f"{post_deletion_backup_id}.ttbk"
    assert post_delete_path.exists()
    quarantine = database.path.parent / f"post-delete-{post_deletion_backup_id}"
    ensure_private_directory(quarantine)
    verified = BackupReader(quarantine).verify(
        post_delete_path,
        BackupIdentity.local_slot(
            _LOCAL_SLOT_RECIPIENT_ID,
            _LOCAL_SLOT_KEY_ID,
            BACKUP_LOCAL_SLOT_KEY,
        ),
    )
    assert profile_id not in await SqlCipherBackupContentIndexer().active_profile_ids(
        verified.path,
        SQLCIPHER_KEY,
    )
    archive_engine = create_sqlcipher_engine(verified.path, SQLCIPHER_KEY)
    try:
        with archive_engine.connect() as connection:
            route_count = int(
                connection.exec_driver_sql(
                    "SELECT count(*) FROM runtime_settings WHERE key=?",
                    (settled_search.route_key,),
                ).scalar_one()
            )
            receipt_count = int(
                connection.exec_driver_sql(
                    "SELECT count(*) FROM runtime_settings WHERE key=?",
                    (settled_search.receipt_key,),
                ).scalar_one()
            )
            marker_count = int(
                connection.exec_driver_sql(
                    "SELECT count(*) FROM idempotency_receipts "
                    "WHERE operation='search.route.consume' "
                    "AND scope=? AND idempotency_key=?",
                    (
                        str(settled_search.route_authorization_id),
                        str(settled_search.attempt_id),
                    ),
                ).scalar_one()
            )
            accounting = _read_settled_search_accounting(
                connection,
                reservation_id=settled_search.reservation_id,
                attempt_id=settled_search.attempt_id,
                provider_call_id=settled_search.provider_call_id,
                settlement_id=settled_search.settlement_id,
            )
        assert (route_count, receipt_count, marker_count) == (0, 0, 0)
        assert accounting == settled_search.accounting
    finally:
        archive_engine.dispose()


def _uuid_text(value: object) -> UUID:
    if type(value) is not str:
        raise AssertionError(f"expected UUID text, got {type(value).__name__}")
    return UUID(value)


@pytest.mark.asyncio
async def test_startup_turn_recovery_drains_pending_lifecycle_work_before_ready(
    lifecycle_database: _LifecycleDatabase,
) -> None:
    order: list[str] = []
    factory = AsyncUnitOfWorkFactory(lifecycle_database.engine)
    try:
        recovery = StartupTurnRecovery(
            _ReadyRecoveryReachy(order),
            _ReadyRecoveryBudgetReconciler(order),
            factory,
            _Clock(),
            cast(Any, _ReadyRecoveryLease()),
            data_lifecycle_reconciler=_ReadyRecoveryLifecycleReconciler(order),
        )

        await recovery.recover_before_ready()
        recovery.require_ready()
    finally:
        await factory.aclose()

    assert order == ["reachy", "lifecycle", "budget"]


@pytest.mark.asyncio
async def test_completed_profile_delete_unlinks_every_managed_backup_archive(
    lifecycle_database: _LifecycleDatabase,
) -> None:
    household_id = uuid4()
    profile_id = uuid4()
    clock = _Clock()
    fence = fence_installation(lifecycle_database.path, "restore", uuid4())
    marker_path = OwnershipStore(lifecycle_database.path).root / "closed.json"
    marker_before = marker_path.read_bytes()
    _seed_deletion_inventory(
        lifecycle_database,
        household_id=household_id,
        profile_id=profile_id,
        actor_id=profile_id,
    )
    await _seed_deleted_profile_memory(
        lifecycle_database,
        household_id=household_id,
        profile_id=profile_id,
    )
    factory, deletion = _sql_profile_deletion_service(
        lifecycle_database,
        clock=clock,
        backups=None,
    )
    try:
        pre_delete_archives = (
            await _create_real_managed_backup(
                lifecycle_database,
                factory,
                household_id=household_id,
                actor_id=profile_id,
                label="daily",
            ),
            await _create_real_managed_backup(
                lifecycle_database,
                factory,
                household_id=household_id,
                actor_id=profile_id,
                label="weekly",
            ),
        )
        for archive in pre_delete_archives:
            assert archive.path.exists()
            assert profile_id in await _active_profiles_in_archive(
                archive.path,
                lifecycle_database.path.parent / f"verify-{archive.backup_id}",
            )

        command, auth = _profile_delete_command_for(
            profile_id=profile_id,
            household_id=household_id,
            actor_id=profile_id,
        )

        outcome = await deletion.delete(command, auth)

        assert outcome.state == "complete"
        assert {archive.backup_id for archive in pre_delete_archives}.isdisjoint(
            {outcome.post_deletion_backup_id},
        )
        for archive in pre_delete_archives:
            assert not archive.path.exists()
            with pytest.raises(BackupFormatError, match="archive_or_quarantine_identity"):
                await _active_profiles_in_archive(
                    archive.path,
                    lifecycle_database.path.parent / f"deleted-{archive.backup_id}",
                )

        post_delete_path = (
            lifecycle_database.path.parent
            / "managed-backups"
            / f"{outcome.post_deletion_backup_id}.ttbk"
        )
        assert post_delete_path.exists()
        assert profile_id not in await _active_profiles_in_archive(
            post_delete_path,
            lifecycle_database.path.parent / "verify-post-delete",
        )
    finally:
        await factory.aclose()
    assert marker_path.read_bytes() == marker_before
    with OwnershipStore(lifecycle_database.path).locked() as store:
        assert store.require_fenced() == fence


@pytest.mark.parametrize("boundary", _DELETE_CRASH_BOUNDARIES)
@pytest.mark.asyncio
async def test_startup_reconciliation_finishes_delete_after_process_kill_boundaries(
    lifecycle_database: _LifecycleDatabase,
    boundary: _DeleteCrashBoundary,
) -> None:
    household_id = uuid4()
    profile_id = uuid4()
    clock = _Clock()
    wal_sentinel = f"C21-WAL-SENTINEL:{profile_id}".encode("ascii")
    inventory_route = _seed_deletion_inventory(
        lifecycle_database,
        household_id=household_id,
        profile_id=profile_id,
        actor_id=profile_id,
    )
    await _seed_deleted_profile_memory(
        lifecycle_database,
        household_id=household_id,
        profile_id=profile_id,
    )
    _write_wal_sentinel(
        lifecycle_database,
        profile_id=profile_id,
        sentinel=wal_sentinel,
    )
    factory, _deletion = _sql_profile_deletion_service(
        lifecycle_database,
        clock=clock,
        backups=None,
    )
    try:
        settled_search = await _persist_settled_target_search(
            factory,
            clock=clock,
            inventory_route=inventory_route,
        )
        pre_delete_archives = (
            await _create_real_managed_backup(
                lifecycle_database,
                factory,
                household_id=household_id,
                actor_id=profile_id,
                label="daily",
            ),
            await _create_real_managed_backup(
                lifecycle_database,
                factory,
                household_id=household_id,
                actor_id=profile_id,
                label="weekly",
            ),
        )
    finally:
        await factory.aclose()

    _run_delete_crash_boundary(
        lifecycle_database,
        household_id=household_id,
        profile_id=profile_id,
        boundary=boundary,
    )
    assert _profile_is_revoked(lifecycle_database, profile_id)

    restart_factory, restarted = _sql_profile_deletion_service(
        lifecycle_database,
        clock=clock,
        backups=None,
    )
    try:
        startup = DataLifecycleStartupReconciler(profile_deletions=restarted)
        summary = await startup.reconcile_pending()
    finally:
        await restart_factory.aclose()

    outcomes = summary.deletion_outcomes
    assert len(outcomes) == 1
    outcome = outcomes[0]
    assert outcome.profile_id == profile_id
    assert _deletion_job_states(lifecycle_database, profile_id) == ("complete",)
    assert {archive.backup_id for archive in pre_delete_archives}.isdisjoint(
        _managed_backup_ids(lifecycle_database),
    )
    assert outcome.post_deletion_backup_id in _managed_backup_ids(lifecycle_database)
    await _assert_archives_cannot_resurrect_profile(
        lifecycle_database,
        profile_id=profile_id,
        pre_delete_archives=pre_delete_archives,
        post_deletion_backup_id=outcome.post_deletion_backup_id,
        settled_search=settled_search,
    )
    _assert_wal_sentinel_absent(lifecycle_database, wal_sentinel)


@pytest.mark.asyncio
async def test_startup_reconciliation_adopts_post_deletion_creating_row_after_begin_create_crash(
    lifecycle_database: _LifecycleDatabase,
) -> None:
    household_id = uuid4()
    profile_id = uuid4()
    clock = _Clock()
    inventory_route = _seed_deletion_inventory(
        lifecycle_database,
        household_id=household_id,
        profile_id=profile_id,
        actor_id=profile_id,
    )
    await _seed_deleted_profile_memory(
        lifecycle_database,
        household_id=household_id,
        profile_id=profile_id,
    )
    factory, _deletion = _sql_profile_deletion_service(
        lifecycle_database,
        clock=clock,
        backups=None,
    )
    try:
        settled_search = await _persist_settled_target_search(
            factory,
            clock=clock,
            inventory_route=inventory_route,
        )
    finally:
        await factory.aclose()

    _run_delete_crash_boundary(
        lifecycle_database,
        household_id=household_id,
        profile_id=profile_id,
        boundary="after_post_backup_begin_create",
    )
    assert _profile_is_revoked(lifecycle_database, profile_id)

    with lifecycle_database.engine.connect() as connection:
        creating_row = (
            connection.exec_driver_sql(
                "SELECT backup_id,path,state FROM managed_backups WHERE state='creating'"
            )
            .mappings()
            .one()
        )
    creating_backup_id = _uuid_text(creating_row["backup_id"])
    creating_path = Path(str(creating_row["path"]))
    assert creating_path.is_absolute()
    assert not str(creating_path).startswith("post-deletion://")
    assert creating_backup_id in _managed_backup_ids(lifecycle_database)

    restart_factory, restarted = _sql_profile_deletion_service(
        lifecycle_database,
        clock=clock,
        backups=None,
    )
    try:
        summary = await DataLifecycleStartupReconciler(
            profile_deletions=restarted,
        ).reconcile_pending()
    finally:
        await restart_factory.aclose()

    outcomes = summary.deletion_outcomes
    assert len(outcomes) == 1
    outcome = outcomes[0]
    assert outcome.profile_id == profile_id
    assert outcome.post_deletion_backup_id == creating_backup_id
    assert _deletion_job_states(lifecycle_database, profile_id) == ("complete",)
    await _assert_archives_cannot_resurrect_profile(
        lifecycle_database,
        profile_id=profile_id,
        pre_delete_archives=(),
        post_deletion_backup_id=outcome.post_deletion_backup_id,
        settled_search=settled_search,
    )


@pytest.mark.asyncio
async def test_delete_reconciliation_keeps_unrelated_creating_backup_fail_closed(
    lifecycle_database: _LifecycleDatabase,
) -> None:
    household_id = uuid4()
    profile_id = uuid4()
    backup_id = uuid4()
    _seed_deletion_inventory(
        lifecycle_database,
        household_id=household_id,
        profile_id=profile_id,
        actor_id=profile_id,
    )
    factory = AsyncUnitOfWorkFactory(lifecycle_database.engine)
    catalog = SqlManagedBackupCatalog(factory, clock=_Clock().now)
    try:
        command = _backup_create_command(
            household_id=household_id,
            actor_id=profile_id,
            backup_id=backup_id,
            destination=lifecycle_database.path.parent / "managed-backups" / f"{backup_id}.ttbk",
        )
        assert await catalog.begin_create(command) is None

        with pytest.raises(
            ManagedBackupReconciliationPending,
            match="managed_backup_creation_in_progress",
        ):
            await catalog.delete_all_containing(profile_id)
    finally:
        await factory.aclose()

    with lifecycle_database.engine.connect() as connection:
        state = connection.exec_driver_sql(
            "SELECT state FROM managed_backups WHERE backup_id=?",
            (str(backup_id),),
        ).scalar_one()
    assert state == "creating"
