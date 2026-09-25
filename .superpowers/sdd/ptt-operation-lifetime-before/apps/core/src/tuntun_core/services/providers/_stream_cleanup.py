from __future__ import annotations

import asyncio
from collections.abc import Coroutine
from inspect import isawaitable
from typing import Any, cast


async def join_cleanup[T](operation: Coroutine[Any, Any, T]) -> T:
    try:
        task = asyncio.create_task(operation)
    except BaseException:
        operation.close()
        raise
    cancellation: asyncio.CancelledError | None = None
    while not task.done():
        try:
            await asyncio.shield(task)
        except asyncio.CancelledError as error:
            if cancellation is None:
                cancellation = error
    result = task.result()
    if cancellation is not None:
        raise cancellation
    return result


async def close_streams(*sources: object) -> None:
    distinct: list[object] = []
    for source in sources:
        if any(source is existing for existing in distinct):
            continue
        distinct.append(source)

    first_error: BaseException | None = None
    first_traceback = None
    last_error: BaseException | None = None
    for source in distinct:
        try:
            close = getattr(source, "aclose", None)
            if close is None:
                continue
            result = close()
            if not isawaitable(result):
                raise TypeError("invalid async close")
            await cast(Any, result)
        except BaseException as error:
            if first_error is None:
                first_error = error
                first_traceback = error.__traceback__
            else:
                last_error = error

    if first_error is not None:
        if last_error is not None:
            raise first_error.with_traceback(first_traceback) from last_error
        raise first_error.with_traceback(first_traceback)
