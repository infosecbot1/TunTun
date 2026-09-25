from __future__ import annotations

from collections.abc import Awaitable, Callable
from pathlib import Path
from uuid import UUID, uuid4

from tuntun_core.config.secure_paths import ensure_private_directory
from tuntun_core.deploy.ownership_store import OwnershipStore
from tuntun_core.services.data_lifecycle.recovery import RestoreReceipt

from .async_unit_of_work import AsyncUnitOfWorkFactory
from .engine import create_sqlcipher_engine
from .restore_ownership import PublicationCompletion, PublisherLease, run_fenced_restore


def _preserve(primary: BaseException, secondary: BaseException) -> None:
    if primary is not secondary:
        try:  # noqa: SIM105 - diagnostics must not allocate a context manager.
            BaseException.add_note(primary, "additional fresh restore scope cleanup failure")
        except BaseException:
            pass


class SqlCipherFreshMacRestoreBoundary:
    """Own one local SQL scope; retain accepted quarantine and admission semantics."""

    async def run(
        self,
        *,
        database: Path,
        key: bytes,
        operation_id: UUID,
        publish: Callable[[], Awaitable[RestoreReceipt]],
    ) -> RestoreReceipt:
        if not isinstance(database, Path) or not database.is_absolute():
            raise TypeError("absolute restore database path required")
        if type(key) is not bytes or len(key) != 32:
            raise ValueError("SQLCipher key must be exactly 32 bytes")
        if type(operation_id) is not UUID or not callable(publish):
            raise TypeError("exact restore operation and publisher required")
        ensure_private_directory(database.parent)
        engine = create_sqlcipher_engine(database, key)
        try:
            factory = AsyncUnitOfWorkFactory(engine)
        except BaseException as primary:
            try:
                engine.dispose()
            except BaseException as secondary:
                _preserve(primary, secondary)
            raise

        async def publication(
            completion: PublicationCompletion, publisher_lease: PublisherLease
        ) -> RestoreReceipt:
            receipt = await publish()
            completion.mark_completed()
            return receipt

        async def finish_scope() -> None:
            primary: BaseException | None = None
            try:
                await factory.aclose()
            except BaseException as error:
                primary = error
            try:
                engine.dispose()
            except BaseException as error:
                if primary is None:
                    primary = error
                else:
                    _preserve(primary, error)
            if primary is not None:
                raise primary.with_traceback(primary.__traceback__)

        return await run_fenced_restore(
            database=database,
            factory=factory,
            operation_id=operation_id,
            publish=publication,
            finish_scope=finish_scope,
        )

    async def replay(
        self,
        *,
        database: Path,
        journal_exists: Callable[[], bool],
        rollback: Callable[[], Awaitable[None]],
    ) -> None:
        if not isinstance(database, Path) or not database.is_absolute():
            raise TypeError("absolute restore database path required")
        if not callable(journal_exists) or not callable(rollback):
            raise TypeError("restore journal observation and rollback required")
        ensure_private_directory(database.parent)
        with OwnershipStore(database).locked() as store:
            if journal_exists():
                store.fence("restore", uuid4())
            await rollback()
