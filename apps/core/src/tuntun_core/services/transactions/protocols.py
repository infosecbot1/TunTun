from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, Literal, Protocol, TypeVar, runtime_checkable
from uuid import UUID

from sqlalchemy.engine import CursorResult
from sqlalchemy.sql import Executable

T = TypeVar("T")


@dataclass(frozen=True, slots=True)
class TransactionOutcome:
    """Content-free observation of one original transaction, not write authority."""

    transaction_id: UUID
    state: Literal["not_started", "active", "committed", "rolled_back", "unknown"]
    exit_complete: bool

    def __post_init__(self) -> None:
        if type(self.transaction_id) is not UUID or self.transaction_id.int == 0:
            raise ValueError("transaction outcome requires an exact non-nil UUID")
        if type(self.state) is not str or self.state not in {
            "not_started",
            "active",
            "committed",
            "rolled_back",
            "unknown",
        }:
            raise ValueError("invalid transaction outcome state")
        if type(self.exit_complete) is not bool:
            raise TypeError("transaction outcome exit must be an exact bool")
        if self.state == "active" and self.exit_complete:
            raise ValueError("active transaction cannot have completed exit")


@runtime_checkable
class TransactionOutcomeSource(Protocol):
    @property
    def transaction_outcome(self) -> TransactionOutcome | None: ...


@runtime_checkable
class AsyncUnitOfWorkReleaseSource(Protocol):
    """Observation of complete native original release, not write authority."""

    @property
    def terminal_release_complete(self) -> bool: ...


@runtime_checkable
class UnitOfWorkProtocol(Protocol):
    def execute(
        self,
        statement: Executable,
        parameters: Mapping[str, object] | None = None,
    ) -> CursorResult[Any]: ...

    def exec_driver_sql(
        self,
        statement: str,
        parameters: tuple[object, ...] | Mapping[str, object] = (),
    ) -> CursorResult[Any]: ...

    def commit(self) -> None: ...

    def rollback(self) -> None: ...


@runtime_checkable
class AsyncUnitOfWorkProtocol(Protocol):
    async def run_sync(self, operation: Callable[[UnitOfWorkProtocol], T]) -> T: ...

    def signal_after_commit(self, name: str) -> None: ...

    async def commit(self) -> None: ...

    async def rollback(self) -> None: ...
