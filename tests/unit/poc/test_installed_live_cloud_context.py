from __future__ import annotations

import asyncio
from contextlib import AbstractAsyncContextManager
from types import TracebackType
from typing import Any
from uuid import UUID, uuid4

import pytest
from tuntun_core.bootstrap.installed_live_cloud import (
    InstalledGuestLiveContext,
    InstalledGuestLiveContextResolver,
)

HOUSEHOLD_ID = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
OWNER_ID = UUID("22222222-2222-4222-8222-222222222222")
DEVICE_ID = UUID("33333333-3333-4333-8333-333333333333")
CONTEXT_ID = UUID("44444444-4444-4444-8444-444444444444")


class _Rows:
    def __init__(self, rows: tuple[tuple[object, ...], ...]) -> None:
        self._rows = rows

    def fetchall(self) -> list[tuple[object, ...]]:
        return list(self._rows)


class _Transaction:
    def __init__(
        self,
        *,
        owners: tuple[tuple[object, ...], ...],
        devices: tuple[tuple[object, ...], ...],
    ) -> None:
        self._owners = owners
        self._devices = devices
        self.calls: list[tuple[str, tuple[object, ...] | None]] = []

    def exec_driver_sql(
        self,
        statement: str,
        parameters: tuple[object, ...] | None = None,
    ) -> _Rows:
        self.calls.append((statement, parameters))
        if "FROM current_owner_authority" in statement:
            assert parameters is None
            return _Rows(self._owners)
        if "FROM devices" in statement:
            assert parameters == (str(HOUSEHOLD_ID),)
            return _Rows(self._devices)
        raise AssertionError(statement)


class _UnitOfWork:
    def __init__(self, transaction: _Transaction) -> None:
        self._transaction = transaction
        self.rollback_count = 0
        self.commit_count = 0

    async def run_sync(self, operation: Any) -> Any:
        return operation(self._transaction)

    async def rollback(self) -> None:
        self.rollback_count += 1

    async def commit(self) -> None:
        self.commit_count += 1


class _Factory(AbstractAsyncContextManager[_UnitOfWork]):
    def __init__(self, uow: _UnitOfWork) -> None:
        self.uow = uow
        self.enter_count = 0
        self.exit_count = 0

    def __call__(self) -> _Factory:
        return self

    async def __aenter__(self) -> _UnitOfWork:
        self.enter_count += 1
        return self.uow

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        del exc_type, exc_value, traceback
        self.exit_count += 1


def _resolver(
    *,
    owners: tuple[tuple[object, ...], ...] = ((str(HOUSEHOLD_ID), str(OWNER_ID), 7),),
    devices: tuple[tuple[object, ...], ...] = ((str(DEVICE_ID),),),
    context_id: object = CONTEXT_ID,
) -> tuple[InstalledGuestLiveContextResolver, _Factory, _Transaction]:
    transaction = _Transaction(owners=owners, devices=devices)
    uow = _UnitOfWork(transaction)
    factory = _Factory(uow)
    return (
        InstalledGuestLiveContextResolver(
            factory,
            context_id_factory=lambda: context_id,
        ),
        factory,
        transaction,
    )


@pytest.mark.asyncio
async def test_resolver_derives_one_guest_context_from_current_database_authority() -> None:
    resolver, factory, transaction = _resolver()

    context = await resolver.resolve()

    assert type(context) is InstalledGuestLiveContext
    assert context.household_id == HOUSEHOLD_ID
    assert context.device_id == DEVICE_ID
    assert context.context_session_id == CONTEXT_ID
    assert context.owner_generation == 7
    assert repr(context) == "InstalledGuestLiveContext()"
    assert factory.enter_count == 1
    assert factory.exit_count == 1
    assert factory.uow.rollback_count == 1
    assert factory.uow.commit_count == 0
    assert len(transaction.calls) == 2
    assert all("LIMIT 2" in statement for statement, _parameters in transaction.calls)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "owners",
    (
        (),
        (
            (str(HOUSEHOLD_ID), str(OWNER_ID), 7),
            (str(uuid4()), str(uuid4()), 1),
        ),
    ),
)
async def test_resolver_rejects_missing_or_ambiguous_current_owner_before_device_lookup(
    owners: tuple[tuple[object, ...], ...],
) -> None:
    resolver, factory, transaction = _resolver(owners=owners)

    with pytest.raises(PermissionError, match="^installed_live_cloud_context_unavailable$"):
        await resolver.resolve()

    assert len(transaction.calls) == 1
    assert "FROM current_owner_authority" in transaction.calls[0][0]
    assert factory.uow.rollback_count == 1
    assert factory.uow.commit_count == 0


@pytest.mark.asyncio
@pytest.mark.parametrize("devices", ((), ((str(DEVICE_ID),), (str(uuid4()),))))
async def test_resolver_rejects_missing_or_ambiguous_active_reachy_device(
    devices: tuple[tuple[object, ...], ...],
) -> None:
    resolver, factory, transaction = _resolver(devices=devices)

    with pytest.raises(PermissionError, match="^installed_live_cloud_context_unavailable$"):
        await resolver.resolve()

    assert len(transaction.calls) == 2
    assert factory.uow.rollback_count == 1
    assert factory.uow.commit_count == 0


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "owners",
    (
        (("not-a-uuid", str(OWNER_ID), 7),),
        ((str(HOUSEHOLD_ID), "not-a-uuid", 7),),
        ((str(HOUSEHOLD_ID), str(OWNER_ID), True),),
        ((str(HOUSEHOLD_ID), str(OWNER_ID), 0),),
        ((str(HOUSEHOLD_ID).upper(), str(OWNER_ID), 7),),
    ),
)
async def test_resolver_rejects_noncanonical_or_invalid_owner_authority(
    owners: tuple[tuple[object, ...], ...],
) -> None:
    resolver, factory, _transaction = _resolver(owners=owners)

    with pytest.raises(PermissionError, match="^installed_live_cloud_context_unavailable$"):
        await resolver.resolve()

    assert factory.uow.rollback_count == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("device_id", ("not-a-uuid", str(UUID(int=0))))
async def test_resolver_rejects_invalid_reachy_device_identity(device_id: str) -> None:
    resolver, factory, _transaction = _resolver(devices=((device_id,),))

    with pytest.raises(PermissionError, match="^installed_live_cloud_context_unavailable$"):
        await resolver.resolve()

    assert factory.uow.rollback_count == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("context_id", (None, "not-a-uuid", UUID(int=0)))
async def test_resolver_rejects_invalid_generated_context_identity(context_id: object) -> None:
    resolver, factory, _transaction = _resolver(context_id=context_id)

    with pytest.raises(PermissionError, match="^installed_live_cloud_context_unavailable$"):
        await resolver.resolve()

    assert factory.uow.rollback_count == 1


@pytest.mark.asyncio
async def test_resolver_collapses_database_and_factory_failures_to_content_free_error() -> None:
    class BrokenFactory:
        def __call__(self) -> AbstractAsyncContextManager[object]:
            raise RuntimeError("private-database-path")

    resolver = InstalledGuestLiveContextResolver(BrokenFactory())

    with pytest.raises(PermissionError) as captured:
        await resolver.resolve()

    assert str(captured.value) == "installed_live_cloud_context_unavailable"
    assert "private" not in repr(captured.value)


@pytest.mark.asyncio
async def test_resolver_preserves_cancellation_and_still_rolls_back() -> None:
    class CancellingUnitOfWork(_UnitOfWork):
        async def run_sync(self, operation: Any) -> Any:
            del operation
            raise asyncio.CancelledError

    transaction = _Transaction(
        owners=((str(HOUSEHOLD_ID), str(OWNER_ID), 7),),
        devices=((str(DEVICE_ID),),),
    )
    uow = CancellingUnitOfWork(transaction)
    factory = _Factory(uow)
    resolver = InstalledGuestLiveContextResolver(factory)

    with pytest.raises(asyncio.CancelledError):
        await resolver.resolve()

    assert uow.rollback_count == 1
    assert uow.commit_count == 0
    assert factory.exit_count == 1


@pytest.mark.asyncio
async def test_resolver_collapses_rollback_failure_without_leaking_details() -> None:
    class RollbackFailingUnitOfWork(_UnitOfWork):
        async def rollback(self) -> None:
            raise OSError("private-database-path")

    transaction = _Transaction(
        owners=((str(HOUSEHOLD_ID), str(OWNER_ID), 7),),
        devices=((str(DEVICE_ID),),),
    )
    factory = _Factory(RollbackFailingUnitOfWork(transaction))
    resolver = InstalledGuestLiveContextResolver(
        factory,
        context_id_factory=lambda: CONTEXT_ID,
    )

    with pytest.raises(PermissionError) as captured:
        await resolver.resolve()

    assert str(captured.value) == "installed_live_cloud_context_unavailable"
    assert "private" not in repr(captured.value)
    assert factory.exit_count == 1


def test_resolver_rejects_non_callable_dependencies() -> None:
    with pytest.raises(TypeError, match="^installed live cloud UOW factory required$"):
        InstalledGuestLiveContextResolver(object())
    with pytest.raises(TypeError, match="^installed live cloud context ID factory required$"):
        InstalledGuestLiveContextResolver(lambda: object(), context_id_factory=object())


def test_resolver_rejects_async_factories_before_they_can_leak_coroutines() -> None:
    class AsyncFactory:
        async def __call__(self) -> object:
            return object()

    with pytest.raises(TypeError, match="^installed live cloud UOW factory required$"):
        InstalledGuestLiveContextResolver(AsyncFactory())
    with pytest.raises(TypeError, match="^installed live cloud context ID factory required$"):
        InstalledGuestLiveContextResolver(
            lambda: object(),
            context_id_factory=AsyncFactory(),
        )
