from __future__ import annotations

from pathlib import Path
from uuid import UUID

from tuntun_core.adapters.sqlcipher.async_unit_of_work import (
    AsyncUnitOfWork,
    AsyncUnitOfWorkFactory,
)
from tuntun_core.adapters.sqlcipher.restore_ownership import _require_restore_database_in_tx
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
from tuntun_core.bootstrap.lifecycle import CoreProcessLease
from tuntun_core.config.secure_paths import absolute_lexical_path
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol


class _SearchProcessBinding:
    def __init__(
        self,
        *,
        lease: CoreProcessLease,
        factory: AsyncUnitOfWorkFactory,
        database: Path,
        epoch: UUID,
    ) -> None:
        if type(lease) is not CoreProcessLease or type(factory) is not AsyncUnitOfWorkFactory:
            raise TypeError("search_process_binding_roots_required")
        if type(epoch) is not UUID or epoch.int == 0:
            raise TypeError("search_process_epoch_required")
        database = absolute_lexical_path(database)
        lease.require_held()
        if lease.path != database.parent / "core-process.lock":
            raise PermissionError("search_process_database_root_mismatch")
        self._lease, self._factory = lease, factory
        self._database, self._epoch = database, epoch

    def require_start(
        self, original: object, transaction: UnitOfWorkProtocol, *, epoch: UUID
    ) -> None:
        self._lease.require_held()
        if (
            type(original) is not AsyncUnitOfWork
            or type(transaction) is not UnitOfWork
            or epoch != self._epoch
            or original._sync is not transaction
            or original._engine is not self._factory._engine
            or transaction.engine is not self._factory._engine
            or original._executor is not self._factory._executor
            or original._transaction_lock is not self._factory._transaction_lock
            or self._factory._closing
            or self._factory._closed
        ):
            raise PermissionError("search_process_original_mismatch")
        # This existing primitive proves only actual tx/native/path identity.
        # It issues no restore fence or ownership/recovery capability.
        _require_restore_database_in_tx(transaction, database=self._database)
        self._lease.require_held()
