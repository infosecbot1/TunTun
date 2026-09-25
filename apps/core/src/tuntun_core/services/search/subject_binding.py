from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol
from uuid import UUID

from tuntun_core.domain.profile import ProfileClass
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol


@dataclass(frozen=True, slots=True, init=False, eq=False, repr=False)
class SearchSubjectCapture:
    def __init__(self) -> None:
        raise TypeError("search_subject_capture_opaque")


@dataclass(frozen=True, slots=True)
class SearchSubjectSnapshot:
    household_id: UUID
    turn_id: UUID
    context_session_id: UUID
    kind: Literal["verified", "guest"]
    subject_id: UUID | None
    subject_authority_generation: int | None
    profile_class: ProfileClass
    expires_at: datetime

    def __post_init__(self) -> None:
        for value in (self.household_id, self.turn_id, self.context_session_id):
            if type(value) is not UUID or value.int == 0:
                raise ValueError("search_subject_binding_invalid")
        if (
            type(self.expires_at) is not datetime
            or self.expires_at.tzinfo is None
            or self.expires_at.utcoffset() is None
            or type(self.profile_class) is not ProfileClass
        ):
            raise ValueError("search_subject_binding_invalid")
        if self.kind == "guest":
            valid = (
                self.subject_id is None
                and self.subject_authority_generation is None
                and self.profile_class is ProfileClass.GUEST
            )
        elif self.kind == "verified":
            valid = (
                type(self.subject_id) is UUID
                and self.subject_id.int != 0
                and type(self.subject_authority_generation) is int
                and 1 <= self.subject_authority_generation <= (1 << 63) - 1
                and self.profile_class is not ProfileClass.GUEST
            )
        else:
            valid = False
        if type(self.kind) is not str or not valid:
            raise ValueError("search_subject_binding_invalid")


class SearchProcessBindingPort(Protocol):
    def require_start(
        self, original: object, transaction: UnitOfWorkProtocol, *, epoch: UUID
    ) -> None: ...
