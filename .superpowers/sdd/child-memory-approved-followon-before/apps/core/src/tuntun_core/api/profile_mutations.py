from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from tuntun_contracts.actions import ActionReceipt
from tuntun_core.api.dtos import OneTimeDownloadView
from tuntun_core.api.mutations import PreparedMutation
from tuntun_core.api.owner_auth import OwnerRequestContext


class ProfileMutationCoordinatorPort(Protocol):
    async def prepare(
        self, context: OwnerRequestContext, intent: object, idempotency_key: UUID
    ) -> PreparedMutation: ...

    async def execute(
        self, context: OwnerRequestContext, intent: object, idempotency_key: UUID, grant_id: UUID
    ) -> ActionReceipt: ...


@dataclass(frozen=True, slots=True)
class OwnerProfileMutationPorts:
    mutations: ProfileMutationCoordinatorPort | None = None
    export_view: (
        Callable[[OwnerRequestContext, ActionReceipt], Awaitable[OneTimeDownloadView]] | None
    ) = None

    def __post_init__(self) -> None:
        if self.mutations is not None and (
            not callable(getattr(self.mutations, "prepare", None))
            or not callable(getattr(self.mutations, "execute", None))
        ):
            raise TypeError("owner profile mutation coordinator is invalid")
        if self.export_view is not None and not callable(self.export_view):
            raise TypeError("owner profile result callback is invalid")
