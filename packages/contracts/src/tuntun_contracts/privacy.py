from __future__ import annotations

from typing import Literal
from uuid import UUID

from .base import ContractModel


class PrivacyActivation(ContractModel):
    source: Literal["edge_keyword", "physical_input", "owner_console", "watchdog"]
    turn_id: UUID | None
