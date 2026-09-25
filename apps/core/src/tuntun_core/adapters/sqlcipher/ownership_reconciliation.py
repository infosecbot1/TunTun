from __future__ import annotations

import os
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from tuntun_core.adapters.sqlcipher.async_unit_of_work import (
    AsyncUnitOfWork,
    AsyncUnitOfWorkFactory,
)
from tuntun_core.adapters.sqlcipher.installation_ownership import (
    _present,
    ownership_row_in_tx,
    require_exact_genesis_in_tx,
)
from tuntun_core.adapters.sqlcipher.native_terminal import preserve
from tuntun_core.adapters.sqlcipher.restore_ownership import (
    PublicationCompletion,
    PublisherLease,
    _require_restore_database_in_tx,
    require_known_legacy_negative_in_tx,
    run_fenced_restore,
)
from tuntun_core.config.secure_paths import absolute_lexical_path
from tuntun_core.deploy.installation_ownership import (
    _PositiveLease,
    installed_ownership_context,
    require_installed_records_locked,
)
from tuntun_core.deploy.lifecycle import ReleaseLayout, owner_home
from tuntun_core.deploy.ownership_store import LockedOwnershipStore
from tuntun_core.services.identity.installation_ownership import OwnershipIntent

_CLOSED_REASONS = {
    "closed_restore": "restore",
    "closed_enrolled": "enrolled",
    "closed_failed": "failed_install",
}
_Observation = tuple[dict[str, Any] | None, bool]


class _InspectionLease(_PositiveLease):
    def __init__(self, database: Path, factory: AsyncUnitOfWorkFactory) -> None:
        super().__init__(database)
        self.factory = factory
        self.original: AsyncUnitOfWork | None = None


def _observe(tx: Any, database: Path, positive: OwnershipIntent | None) -> _Observation:
    _require_restore_database_in_tx(tx, database=database)
    if not _present(tx):
        require_known_legacy_negative_in_tx(tx)
        return None, False
    row = ownership_row_in_tx(tx)
    exact = False
    # A valid but nonmatching scope is negative evidence, not malformed SQL.
    if (
        row["state"] == "eligible"
        and positive is not None
        and row["scope_json"] == positive.canonical().decode("utf-8")
        and row["scope_sha256"] == positive.digest()
    ):
        try:
            require_exact_genesis_in_tx(tx, positive)
        except PermissionError:
            # Strict row was parsed in this same transaction; owner/history
            # rejection cannot preserve positive eligibility.
            exact = False
        else:
            exact = True
    return row, exact


class InstallationOwnershipReconciler:
    def __init__(self, database: Path, uow_factory: AsyncUnitOfWorkFactory) -> None:
        if type(uow_factory) is not AsyncUnitOfWorkFactory:
            raise TypeError("ownership exact factory required")
        self._database = absolute_lexical_path(database)
        self._factory = uow_factory

    async def _inspect(
        self, lease: _InspectionLease, positive: OwnershipIntent | None = None
    ) -> _Observation:
        if lease.original is not None and not lease.original.terminal_release_complete:
            raise RuntimeError("ownership_original_cleanup_incomplete")
        original: AsyncUnitOfWork | None = None
        primary: BaseException | None = None
        observed: _Observation = (None, False)
        try:
            original = self._factory()
            # Lease is strongly registered before entry; retain directly before
            # any native work or potentially allocating failure-retention helper.
            lease.original = original
            await original.__aenter__()
            observed = await original.run_sync(lambda tx: _observe(tx, self._database, positive))
        except BaseException as error:
            primary = error
        if original is not None:
            for _ in range(3):
                if original.terminal_release_complete:
                    break
                try:
                    await original.aclose()
                except BaseException as error:
                    primary = preserve(primary, error)
            if not original.terminal_release_complete:
                # These assignments precede validators, tuples, diagnostics or
                # snapshots. The registered lease owns original + shared factory.
                lease._denied = True
                self._factory._terminal_quarantine_original = original
                if primary is None:
                    primary = RuntimeError("ownership_original_cleanup_incomplete")
                try:
                    self._factory.quarantine_original_uow(original)
                except BaseException as error:
                    primary = preserve(primary, error)
        if primary is not None:
            raise primary.with_traceback(primary.__traceback__)
        return observed

    @staticmethod
    def _fence(store: LockedOwnershipStore, reason: str, operation: UUID) -> UUID:
        return UUID(store.fence(reason, operation).first_operation_id)

    async def _decide(self, store: LockedOwnershipStore, lease: _InspectionLease) -> UUID | None:
        existing = store.require_fenced() if store.read("closed.json") is not None else None
        if not os.path.lexists(self._database):
            raise PermissionError("ownership_startup_database_unavailable")
        row, _ = await self._inspect(lease)
        if existing is not None:
            return UUID(existing.first_operation_id)
        if row is not None and row["state"] in _CLOSED_REASONS:
            return self._fence(store, _CLOSED_REASONS[row["state"]], UUID(row["closure_id"]))
        # Positive files/authority are not even inspected before terminal SQL.
        intent_raw = store.read("intent.json")
        ready_raw = store.read("ready.json")
        if row is None or row["state"] == "unavailable":
            if intent_raw is None and ready_raw is None:
                return None
            return self._fence(store, "inconsistent", uuid4())
        if intent_raw is None or ready_raw is None:
            return self._fence(store, "inconsistent", uuid4())
        try:
            layout = ReleaseLayout.for_home(owner_home())
            if layout.database != self._database:
                raise PermissionError("ownership_database_mismatch")
            context = installed_ownership_context(layout)
            positive = require_installed_records_locked(store, context)
        except Exception:
            # Existing Appendix D policy: unverified positive evidence cannot
            # preserve eligibility; negative closure needs no signer.
            return self._fence(store, "inconsistent", uuid4())
        row, exact = await self._inspect(lease, positive)
        if row is not None and row["state"] in _CLOSED_REASONS:
            return self._fence(store, _CLOSED_REASONS[row["state"]], UUID(row["closure_id"]))
        if row is not None and row["state"] == "eligible" and exact:
            store.require_open()
            return None
        return self._fence(store, "inconsistent", uuid4())

    async def reconcile(self) -> None:
        if self._factory.terminal_cleanup_quarantined:
            raise RuntimeError("sqlcipher_terminal_cleanup_quarantined")
        lease = _InspectionLease(self._database, self._factory)
        decision_primary: BaseException | None = None
        try:
            with lease as store:
                try:
                    operation_id = await self._decide(store, lease)
                except BaseException as error:
                    decision_primary = error
                    try:
                        store.fence("inconsistent", uuid4())
                    except BaseException as secondary:
                        preserve(decision_primary, secondary)
                    raise
        except BaseException as exit_error:
            if decision_primary is None:
                raise
            preserve(decision_primary, exit_error)
            # Lease/context cleanup cannot replace the decision's exact primary.
            raise decision_primary.with_traceback(decision_primary.__traceback__)  # noqa: B904
        if operation_id is None:
            return

        async def already_finalized(
            completion: PublicationCompletion, holder: PublisherLease
        ) -> None:
            completion.mark_completed()

        await run_fenced_restore(
            database=self._database,
            factory=self._factory,
            operation_id=operation_id,
            publish=already_finalized,
        )
