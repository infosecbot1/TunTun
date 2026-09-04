from __future__ import annotations

import asyncio
from collections import OrderedDict, deque
from dataclasses import dataclass
from typing import Any
from uuid import UUID


@dataclass(slots=True)
class _FinishEntry:
    barrier: asyncio.Task[Any]
    receipt: object | None = None


class PrivacyFinishRegistry:
    """Process-local post-close finish barriers indexed by activation receipt."""

    def __init__(self, *, max_entries: int = 1_024) -> None:
        if type(max_entries) is not int or max_entries < 1:
            raise ValueError("privacy finish registry capacity must be positive")
        self._max_entries = max_entries
        self._entries: OrderedDict[UUID, _FinishEntry] = OrderedDict()
        self._unobserved_barrier_errors: deque[tuple[UUID, str]] = deque(
            maxlen=max_entries,
        )

    @property
    def unobserved_barrier_errors(self) -> tuple[tuple[UUID, str], ...]:
        return tuple(self._unobserved_barrier_errors)

    def start(self, receipt_id: UUID, finish_factory: object) -> asyncio.Task[Any]:
        if type(receipt_id) is not UUID:
            raise TypeError("privacy receipt id must be exact UUID")
        existing = self._entries.get(receipt_id)
        if existing is not None:
            return existing.barrier
        if not callable(finish_factory):
            raise TypeError("privacy finish factory must be callable")
        replacement_id = self._replacement_id()
        awaitable = finish_factory()
        try:
            barrier = asyncio.create_task(awaitable, name=f"privacy-finish:{receipt_id}")
        except BaseException:
            try:
                close = getattr(awaitable, "close", None)
                if callable(close):
                    close()
            except BaseException:
                pass
            raise
        barrier.add_done_callback(lambda task: self._observe(receipt_id, task))
        if replacement_id is not None:
            self._entries.pop(replacement_id, None)
        self._entries[receipt_id] = _FinishEntry(barrier=barrier)
        return barrier

    def _replacement_id(self) -> UUID | None:
        if len(self._entries) < self._max_entries:
            return None
        terminal_id = next(
            (receipt_id for receipt_id, entry in self._entries.items() if entry.barrier.done()),
            None,
        )
        if terminal_id is None:
            raise RuntimeError("privacy_finish_registry_capacity_exhausted")
        return terminal_id

    def publish(self, receipt: object) -> None:
        receipt_id = getattr(receipt, "receipt_id", None)
        if type(receipt_id) is not UUID:
            raise TypeError("privacy receipt must expose exact UUID")
        entry = self._entries.get(receipt_id)
        if entry is None:
            raise LookupError("privacy_receipt_unknown_process_epoch")
        entry.receipt = receipt

    def query(self, receipt_id: UUID) -> object:
        entry = self._entries.get(receipt_id)
        if entry is None:
            raise LookupError("privacy_receipt_unknown_process_epoch")
        if entry.receipt is None:
            raise LookupError("privacy_receipt_pending")
        return entry.receipt

    async def wait_finished(self, receipt_id: UUID) -> None:
        entry = self._entries.get(receipt_id)
        if entry is None:
            raise LookupError("privacy_receipt_unknown_process_epoch")
        await asyncio.shield(entry.barrier)

    def _observe(self, receipt_id: UUID, task: asyncio.Task[Any]) -> None:
        try:
            task.result()
        except asyncio.CancelledError:
            self._unobserved_barrier_errors.append((receipt_id, "CancelledError"))
        except BaseException as error:
            self._unobserved_barrier_errors.append((receipt_id, type(error).__name__))


__all__ = ["PrivacyFinishRegistry"]
