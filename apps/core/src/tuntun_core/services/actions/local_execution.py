"""Internal local action execution result."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from tuntun_contracts.actions import ActionReceipt


@dataclass(frozen=True, slots=True)
class LocalActionExecution:
    receipt: ActionReceipt
    enrollment_id: UUID | None

    def __post_init__(self) -> None:
        if type(self.receipt) is not ActionReceipt:
            raise TypeError("exact action receipt required")
        if self.enrollment_id is not None and type(self.enrollment_id) is not UUID:
            raise TypeError("exact enrollment id required")
