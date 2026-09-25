from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from contextlib import AbstractContextManager
from dataclasses import dataclass
from pathlib import Path
from threading import Lock
from typing import Any
from uuid import UUID

from sqlalchemy import Engine
from tuntun_core.adapters.sqlcipher.async_unit_of_work import (
    AsyncUnitOfWork,
    AsyncUnitOfWorkFactory,
)
from tuntun_core.adapters.sqlcipher.connection import QualifiedSQLCipherConnection
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.adapters.sqlcipher.installation_ownership import _present, close_ownership_in_tx
from tuntun_core.adapters.sqlcipher.native_terminal import NativeTerminal, PublisherInvocation
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
from tuntun_core.config.secure_paths import absolute_lexical_path
from tuntun_core.deploy.ownership_store import LockedOwnershipStore, OwnershipStore
from tuntun_core.services.data_lifecycle.restore_reconciliation import (
    RestoreReconciliationState,
    mark_restore_failure,
    register_restore_state,
    retire_restore_state,
)
from tuntun_core.services.data_lifecycle.restore_reconciliation import (
    restore_requires_reconciliation as restore_requires_reconciliation,
)
from tuntun_core.services.identity.installation_ownership import OwnershipFence

_TERMINAL_CLOSE_ATTEMPTS = 3

__all__ = ["restore_requires_reconciliation"]


def _require_restore_database_in_tx(tx: Any, *, database: Path) -> None:
    database = absolute_lexical_path(database)
    if type(tx) is not UnitOfWork or tx.connection is None or not tx.active:
        raise RuntimeError("exact_restore_projection_original_required")
    wrapper = tx.connection
    native = wrapper.connection.driver_connection
    terminal = tx._native_terminal
    if (
        type(native) is not QualifiedSQLCipherConnection
        or terminal.native is not native
        or terminal.wrapper is not wrapper
        or terminal.guard is None
        or terminal.guard is not native._path_guard
    ):
        raise RuntimeError("exact_restore_projection_original_required")
    native.revalidate_storage_path()
    rows = tx.exec_driver_sql("PRAGMA database_list").fetchall()
    if terminal.guard.path != database or [row[2] for row in rows if row[1] == "main"] != [
        str(database)
    ]:
        raise PermissionError("restore_projection_database_mismatch")
    native.revalidate_storage_path()


def _project_restore_closure_for_database(
    tx: Any, *, database: Path, fence: OwnershipFence
) -> bool:
    _require_restore_database_in_tx(tx, database=database)
    return project_restore_closure_in_tx(tx, fence=fence)


def project_restore_closure_in_tx(tx: Any, *, fence: OwnershipFence) -> bool:
    if type(fence) is not OwnershipFence:
        raise TypeError("exact ownership fence required")
    if not _present(tx):
        require_known_legacy_negative_in_tx(tx)
        return False
    return close_ownership_in_tx(tx, state="closed_restore", closure_id=fence.first_operation_id)


class PublicationCompletion:
    def __init__(self, reconciliation: RestoreReconciliationState) -> None:
        self._guard = Lock()
        self._state = reconciliation

    def mark_completed(self) -> None:
        with self._guard:
            self._state.publication_completed = True

    def completed(self) -> bool:
        with self._guard:
            return self._state.publication_completed


class PublisherLease:
    def __init__(
        self,
        context: AbstractContextManager[LockedOwnershipStore],
        ownership: LockedOwnershipStore,
        factory: AsyncUnitOfWorkFactory,
        caller: asyncio.Task[Any],
        reconciliation: RestoreReconciliationState,
    ) -> None:
        self.context = context
        self.ownership = ownership
        self.factory = factory
        self.caller = caller
        self.reconciliation = reconciliation
        self.invocation: PublisherInvocation | None = None
        self.original: NativeTerminal | None = None
        self.projection_original: AsyncUnitOfWork | None = None

    @property
    def retained(self) -> bool:
        return self.reconciliation.terminal_quarantined or (
            self.invocation is not None and self.invocation.pending is not None
        )

    def retain_unreleased(self, original: NativeTerminal) -> None:
        self.original = original


_PUBLISHER_LEASES: list[PublisherLease] = []


@dataclass(frozen=True, slots=True)
class _QuarantinedProjection:
    original: AsyncUnitOfWork
    factory: AsyncUnitOfWorkFactory
    caller: asyncio.Task[Any]
    ownership_context: AbstractContextManager[LockedOwnershipStore]
    ownership: LockedOwnershipStore
    operation_id: UUID


_QUARANTINED_PROJECTIONS: list[_QuarantinedProjection] = []


def _preserve(primary: BaseException | None, secondary: BaseException) -> BaseException:
    if primary is None:
        return secondary
    if primary is not secondary:
        try:  # noqa: SIM105 - do not allocate a context manager on the retention path.
            BaseException.add_note(primary, "additional restore terminal cleanup failure")
        except BaseException:
            # Diagnostics must not bypass quarantine or failure classification.
            pass
    return primary


async def _close_original(
    original: AsyncUnitOfWork, primary: BaseException | None
) -> BaseException | None:
    for _ in range(_TERMINAL_CLOSE_ATTEMPTS):
        if original.terminal_release_complete:
            break
        try:
            await original.aclose()
        except BaseException as error:
            primary = _preserve(primary, error)
    return primary


async def run_fenced_restore[ResultT](
    *,
    database: Path,
    factory: AsyncUnitOfWorkFactory,
    operation_id: UUID,
    publish: Callable[[PublicationCompletion, PublisherLease], Awaitable[ResultT]],
    finish_scope: Callable[[], Awaitable[None]] | None = None,
) -> ResultT:
    if type(factory) is not AsyncUnitOfWorkFactory or type(operation_id) is not UUID:
        raise TypeError("exact restore factory and operation required")
    if (
        not isinstance(database, Path)
        or not callable(publish)
        or (finish_scope is not None and not callable(finish_scope))
    ):
        raise TypeError("restore database and publisher required")
    if factory.terminal_cleanup_quarantined:
        raise RuntimeError("sqlcipher_terminal_cleanup_quarantined")
    caller = asyncio.current_task()
    if caller is None:
        raise RuntimeError("restore caller task required")
    context: AbstractContextManager[LockedOwnershipStore] | None = None
    ownership: LockedOwnershipStore | None = None
    holder: PublisherLease | None = None
    original: AsyncUnitOfWork | None = None
    primary: BaseException | None = None
    state = RestoreReconciliationState(operation_id)
    completion = PublicationCompletion(state)
    holder_registered = False
    state_registered = False
    result: ResultT
    try:
        database = absolute_lexical_path(database)
        context = OwnershipStore(database).locked()
        ownership = context.__enter__()
        holder = PublisherLease(context, ownership, factory, caller, state)
        state.keepalive = holder
        _PUBLISHER_LEASES.append(holder)
        holder_registered = True
        register_restore_state(state)
        state_registered = True
        # Both registrations precede fence/publication/projection SQL.
        fence = ownership.fence("restore", operation_id)
        if type(fence) is not OwnershipFence:
            raise TypeError("exact ownership fence required")
        result = await publish(completion, holder)
        if holder.retained:
            raise RuntimeError("restore_publisher_terminal_pending")
        if not completion.completed():
            raise RuntimeError("restore_publication_completion_required")
        ownership.require_fenced()
        original = factory()
        holder.projection_original = original
        await original.__aenter__()
        await original.run_sync(
            lambda tx: _project_restore_closure_for_database(tx, database=database, fence=fence)
        )
        await original.commit()
    except BaseException as error:
        primary = error
        state.error = error
    finally:
        if holder is not None and holder.retained:
            state.terminal_quarantined = True
            primary = _preserve(primary, RuntimeError("restore_publisher_terminal_pending"))
            state.error = primary
        if original is not None:
            primary = await _close_original(original, primary)
            state.error = primary
            if not original.terminal_release_complete:
                state.terminal_quarantined = True
                factory._terminal_quarantine_original = original
                if primary is None:
                    primary = RuntimeError("restore_terminal_cleanup_incomplete")
                state.error = primary
                assert holder is not None and ownership is not None and context is not None
                try:
                    retained = _QuarantinedProjection(
                        original,
                        factory,
                        caller,
                        context,
                        ownership,
                        operation_id,
                    )
                    _QUARANTINED_PROJECTIONS.append(retained)
                    factory.quarantine_original_uow(original)
                except BaseException as error:
                    primary = _preserve(primary, error)
        if not state.terminal_quarantined:
            if primary is None:
                outcome = None if original is None else original.transaction_outcome
                if (
                    original is None
                    or not original.terminal_release_complete
                    or outcome is None
                    or outcome.state != "committed"
                    or outcome.exit_complete is not True
                ):
                    primary = RuntimeError("restore_projection_commit_not_acknowledged")
            # Direct/fresh locally owned scopes finish while the ownership lease and
            # negative-classification state are still registered. Shared managed
            # callers omit this callback and retain their long-lived factory.
            if finish_scope is not None:
                try:
                    await finish_scope()
                except BaseException as error:
                    primary = _preserve(primary, error)
            if ownership is not None and context is not None:
                try:
                    context.__exit__(
                        None if primary is None else type(primary),
                        primary,
                        None if primary is None else primary.__traceback__,
                    )
                except BaseException as error:
                    primary = _preserve(primary, error)
    state.error = primary
    classification_attached = primary is None
    if primary is not None:
        try:
            mark_restore_failure(state, primary)
            classification_attached = True
        except BaseException as error:
            primary = _preserve(primary, error)
    if not state.terminal_quarantined and classification_attached:
        if state_registered:
            retire_restore_state(state)
        if holder_registered:
            assert holder is not None
            _PUBLISHER_LEASES.remove(holder)
    if primary is not None:
        raise primary.with_traceback(primary.__traceback__)
    return result


def restore_with_sql_closure(
    *,
    database: Path,
    key: bytes,
    operation_id: UUID,
    publish: Callable[[], None],
) -> None:
    async def scoped() -> None:
        engine = create_sqlcipher_engine(database, key)
        try:
            factory = AsyncUnitOfWorkFactory(engine)
        except BaseException as error:
            primary = error
            try:
                engine.dispose()
            except BaseException as dispose_error:
                primary = _preserve(primary, dispose_error)
            # Preserve the exact constructor error if disposal also fails.
            raise primary.with_traceback(primary.__traceback__)  # noqa: B904

        async def publication(
            completion: PublicationCompletion,
            publisher_lease: PublisherLease,
        ) -> None:
            def invoke(worker_engine: Engine) -> None:
                del worker_engine
                publish()
                completion.mark_completed()

            await factory.run_exclusive_sync(
                invoke,
                _publisher_lease=publisher_lease,
            )

        async def finish_scope() -> None:
            primary: BaseException | None = None
            try:
                await factory.aclose()
            except BaseException as error:
                primary = error
            try:
                engine.dispose()
            except BaseException as error:
                primary = _preserve(primary, error)
            if primary is not None:
                raise primary.with_traceback(primary.__traceback__)

        await run_fenced_restore(
            database=database,
            factory=factory,
            operation_id=operation_id,
            publish=publication,
            finish_scope=finish_scope,
        )

    try:
        asyncio.get_running_loop()
    except RuntimeError:
        asyncio.run(scoped())
    else:
        raise RuntimeError("synchronous restore boundary cannot run inside an event loop")


_KNOWN_LEGACY_OWNERSHIP_HEADS = frozenset(
    {
        "0001_foundation",
        "0002_profiles_consent_enrollment",
        "0003_biometric_template_enrollment_binding",
        "0004_authentication",
        "0005_memory",
        "0006_timers",
        "0007_privacy_post_response_jobs",
        "0008_prepared_mutations",
        "0009_lifecycle_action_results",
        "0010_production_webauthn",
        "0011_local_presence_recovery",
        "0012_managed_backups",
        "0013_restore_webauthn_challenge_compat",
        "0014_argon2id_human_credentials",
        "0015_owner_action_sessions",
        "0016_private_beta_child_trial_consent",
        "0017_failed_backup_creation",
        "0018_owner_backup_page_index",
        "0019_child_memory_proposal_auth",
        "0020_child_memory_record_auth",
        "0021_child_memory_locators",
        "0022_owner_approval_evidence",
        "0023_search_status_lifecycle",
    }
)


def require_known_legacy_negative_in_tx(tx: Any) -> None:
    from tuntun_core.services.identity.capability_state import (
        SEARCH_FEATURE_HEAD,
        SEARCH_VERSION_TABLE,
        capability_schema_inventory,
        capability_schema_names,
    )

    rows = tx.exec_driver_sql(
        "SELECT type,name FROM sqlite_master WHERE type IN ('table','view')"
    ).fetchall()
    names = {str(row[1]) for row in rows}
    tables = {str(row[1]) for row in rows if row[0] == "table"}
    if "installation_ownership" in names or "alembic_version" not in tables:
        raise PermissionError("ownership_legacy_schema_invalid")
    versions = tx.exec_driver_sql(
        "SELECT substr(version_num,1,129),length(CAST(version_num AS BLOB)),"
        "typeof(version_num) FROM alembic_version LIMIT 2"
    ).fetchall()
    if (
        len(versions) != 1
        or versions[0][2] != "text"
        or type(versions[0][0]) is not str
        or not 1 <= versions[0][1] <= 128
        or versions[0][0] not in _KNOWN_LEGACY_OWNERSHIP_HEADS
    ):
        raise PermissionError("ownership_legacy_schema_invalid")
    inventory = capability_schema_inventory("search_capabilities", names)
    if SEARCH_VERSION_TABLE not in tables:
        if inventory:
            raise PermissionError("ownership_legacy_schema_invalid")
        return
    expected = capability_schema_names("search_capabilities")
    if inventory != expected or not expected.issubset(tables):
        raise PermissionError("ownership_legacy_schema_invalid")
    feature = tx.exec_driver_sql(
        f"SELECT substr(version_num,1,129),length(CAST(version_num AS BLOB)),"
        f"typeof(version_num) FROM {SEARCH_VERSION_TABLE} LIMIT 2"
    ).fetchall()
    if (
        len(feature) != 1
        or feature[0][2] != "text"
        or feature[0][0] != SEARCH_FEATURE_HEAD
        or feature[0][1] != len(SEARCH_FEATURE_HEAD.encode("utf-8"))
    ):
        raise PermissionError("ownership_legacy_schema_invalid")
