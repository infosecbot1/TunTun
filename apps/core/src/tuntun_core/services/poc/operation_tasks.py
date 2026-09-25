"""Gated task creation for passive operation ownership."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Coroutine
from contextlib import suppress
from inspect import CORO_CREATED, getcoroutinestate, isawaitable
from typing import Any

from ..privacy.operation_lifetime import CoverageFaultCode, OperationAttachments


def _coverage_failed(attachments: OperationAttachments | None, code: CoverageFaultCode) -> None:
    if attachments is not None:
        with suppress(BaseException):
            attachments.coverage_failed(code=code)


def _attach_future[T](
    future: asyncio.Future[T],
    attachments: OperationAttachments | None,
) -> None:
    if attachments is not None:
        try:
            attachments.retain(future)
        except BaseException:
            _coverage_failed(attachments, CoverageFaultCode.ATTACHMENT_FAILED)


def _before_start[T](
    future: asyncio.Future[T],
    callback: Callable[[asyncio.Future[T]], None] | None,
    attachments: OperationAttachments | None,
) -> None:
    if callback is not None:
        try:
            callback(future)
        except BaseException:
            _coverage_failed(attachments, CoverageFaultCode.CALLBACK_REGISTRATION)


def _gated_owner[T](
    coroutine: Coroutine[Any, Any, T],
    create: Callable[[Coroutine[Any, Any, T]], asyncio.Future[T]],
    attachments: OperationAttachments | None,
    before_start: Callable[[asyncio.Future[T]], None] | None,
    on_unstarted: Callable[[], None] | None = None,
) -> asyncio.Future[T]:
    gate = asyncio.get_running_loop().create_future()
    started = False
    disposal_failed = False
    disposed = False

    def close_unstarted() -> None:
        nonlocal disposal_failed, disposed
        if not started and not disposed:
            disposed = True
            try:
                coroutine.close()
            except BaseException:
                disposal_failed = True
                _coverage_failed(attachments, CoverageFaultCode.SOURCE_CLOSE_UNPROVEN)
            if on_unstarted is not None:
                try:
                    on_unstarted()
                except BaseException:
                    disposal_failed = True
                    _coverage_failed(attachments, CoverageFaultCode.SOURCE_CLOSE_UNPROVEN)

    async def gated() -> T:
        nonlocal started
        try:
            await gate
            started = True
            return await coroutine
        finally:
            close_unstarted()

    wrapper = gated()
    try:
        owner = create(wrapper)
    except BaseException:
        gate.cancel()
        if getcoroutinestate(wrapper) == CORO_CREATED:
            wrapper.close()
        else:
            # A factory may start an eager owner, then raise without returning
            # its identity. Wake its gate, but do not close its live coroutine
            # or claim terminal coverage for an owner we could not retain.
            _coverage_failed(attachments, CoverageFaultCode.ATTACHMENT_FAILED)
        close_unstarted()
        raise
    ticket = None
    if attachments is not None:
        try:
            ticket = attachments.retain(owner, completion=True)
        except BaseException:
            _coverage_failed(attachments, CoverageFaultCode.ATTACHMENT_FAILED)

    def finish_disposal(_: asyncio.Future[T]) -> None:
        processed = False

        def process(_: OperationAttachments | None) -> None:
            nonlocal processed
            processed = True
            close_unstarted()
            if disposal_failed:
                raise RuntimeError("operation_unstarted_disposal_failed")

        try:
            if ticket is None:
                process(None)
            else:
                ticket.finish(process)
        except BaseException:
            _coverage_failed(attachments, CoverageFaultCode.COMPLETION_PROCESSING_FAILED)
            if not processed:
                close_unstarted()

    try:
        asyncio.Future.add_done_callback(owner, finish_disposal)
    except BaseException:
        _coverage_failed(attachments, CoverageFaultCode.CALLBACK_REGISTRATION)
    _before_start(owner, before_start, attachments)
    if not gate.done():
        gate.set_result(None)
    return owner


def _create_attached_task[T](
    coroutine: Coroutine[Any, Any, T],
    *,
    operation_attachments: OperationAttachments | None,
    name: str | None = None,
    before_start: Callable[[asyncio.Task[T]], None] | None = None,
    on_unstarted: Callable[[], None] | None = None,
) -> asyncio.Task[T]:
    if operation_attachments is None and on_unstarted is None:
        task = asyncio.create_task(coroutine, name=name)
        if before_start is not None:
            before_start(task)
        return task

    def register(future: asyncio.Future[T]) -> None:
        assert isinstance(future, asyncio.Task)
        if before_start is not None:
            before_start(future)

    result = _gated_owner(
        coroutine,
        lambda gated: asyncio.create_task(gated, name=name),
        operation_attachments,
        register,
        on_unstarted,
    )
    assert isinstance(result, asyncio.Task)
    return result


def _ensure_attached_future[T](
    operation: Awaitable[T],
    *,
    operation_attachments: OperationAttachments | None,
    before_start: Callable[[asyncio.Future[T]], None] | None = None,
) -> asyncio.Future[T]:
    if operation_attachments is None:
        future = asyncio.ensure_future(operation)
        if before_start is not None:
            before_start(future)
        return future
    if isinstance(operation, asyncio.Future):
        _attach_future(operation, operation_attachments)
        _before_start(operation, before_start, operation_attachments)
        return operation
    if not isawaitable(operation):
        # Preserve asyncio's synchronous argument validation.
        return asyncio.ensure_future(operation)
    if isinstance(operation, Coroutine):
        coroutine = operation
    else:

        async def await_operation() -> T:
            return await operation

        coroutine = await_operation()
    # The input is now a coroutine. ensure_future would close the gated wrapper
    # itself on RuntimeError, including one already running in an eager Task.
    return _gated_owner(coroutine, asyncio.create_task, operation_attachments, before_start)
