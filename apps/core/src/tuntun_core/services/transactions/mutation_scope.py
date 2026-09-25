from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from contextvars import ContextVar, Token
from dataclasses import dataclass
from types import TracebackType
from typing import Literal, Protocol, Self

from .protocols import AsyncUnitOfWorkProtocol


class _AsyncContextUnitOfWork(AsyncUnitOfWorkProtocol, Protocol):
    async def __aenter__(self) -> Self: ...

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> bool: ...


@dataclass(frozen=True, slots=True)
class _MutationAuthority:
    uow: AsyncUnitOfWorkProtocol
    owner: asyncio.Task[object]
    factory: object


type MutationScopeToken = Token[_MutationAuthority | None]


_CURRENT_MUTATION: ContextVar[_MutationAuthority | None] = ContextVar(
    "tuntun_current_atomic_mutation",
    default=None,
)


class MutationScopeAuthority:
    def __init__(self, factory: object, *, kind: Literal["atomic", "identity"]) -> None:
        self._factory = factory
        self._kind = kind

    def _owner(self) -> asyncio.Task[object]:
        try:
            current = asyncio.current_task()
        except RuntimeError:
            current = None
        if current is None:
            message = (
                "identity mutation scope requires an asyncio task"
                if self._kind == "identity"
                else "no active atomic mutation scope"
            )
            raise RuntimeError(message)
        return current

    def reject_active(self) -> None:
        owner = self._owner()
        active = _CURRENT_MUTATION.get()
        if active is not None:
            if active.owner is owner:
                raise RuntimeError(f"nested {self._kind} mutation scope")
            raise RuntimeError(f"copied {self._kind} mutation scope authority")

    def activate(self, uow: AsyncUnitOfWorkProtocol) -> MutationScopeToken:
        self.reject_active()
        return _CURRENT_MUTATION.set(_MutationAuthority(uow, self._owner(), self._factory))

    def clear(self, token: MutationScopeToken) -> None:
        _CURRENT_MUTATION.reset(token)

    def require_active_uow(self) -> AsyncUnitOfWorkProtocol:
        active = _CURRENT_MUTATION.get()
        try:
            owner = self._owner()
        except RuntimeError:
            raise RuntimeError("no active atomic mutation scope") from None
        if active is None or active.owner is not owner:
            raise RuntimeError("no active atomic mutation scope")
        if active.factory is not self._factory:
            raise RuntimeError("mutation scope factory mismatch")
        return active.uow


class AtomicMutationScope:
    def __init__(self, factory: Callable[[], _AsyncContextUnitOfWork]) -> None:
        self._factory = factory
        self._authority = MutationScopeAuthority(factory, kind="atomic")

    @asynccontextmanager
    async def open(self) -> AsyncIterator[AsyncUnitOfWorkProtocol]:
        self._authority.reject_active()
        async with self._factory() as uow:
            token = self._authority.activate(uow)
            try:
                yield uow
            finally:
                self._authority.clear(token)

    def require_active_uow(self) -> AsyncUnitOfWorkProtocol:
        return self._authority.require_active_uow()
