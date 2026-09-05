from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from tuntun_contracts.actions import ActionReceipt

if TYPE_CHECKING:
    from tuntun_core.services.data_lifecycle.export import ActionResult


@dataclass(frozen=True, slots=True)
class ExternalActionCompletion:
    receipt: ActionReceipt
    result: ActionResult | None = None

    def __post_init__(self) -> None:
        if type(self.receipt) is not ActionReceipt:
            raise TypeError("external action completion receipt must be exact")
        if self.result is not None:
            from tuntun_core.services.data_lifecycle.export import ActionResult

            if type(self.result) is not ActionResult:
                raise TypeError("external action completion result must be exact when present")
