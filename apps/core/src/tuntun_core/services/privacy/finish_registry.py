from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any
from uuid import UUID


@dataclass(slots=True)
class _FinishEntry:
    barrier: asyncio.Task[Any]
    receipt: object | None = None


class PrivacyFinishRegistry:
    """Process-local post-close finish barriers indexed by activation receipt."""

    def __init__(self) -> None:
        self._entries: dict[UUID, _FinishEntry] = {}
        self._unobserved_barrier_errors: list[tuple[UUID, str]] = []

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
        self._entries[receipt_id] = _FinishEntry(barrier=barrier)
        return barrier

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
