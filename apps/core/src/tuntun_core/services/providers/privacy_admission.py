from __future__ import annotations

from dataclasses import dataclass
from typing import Annotated, Self
from uuid import UUID

from pydantic import Field, field_validator, model_validator
from tuntun_contracts.base import ContractModel
from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
from tuntun_privacy_atomic import GENERATION_MAX


class RoutePrivacyBindingV1(ContractModel):
    process_epoch: UUID
    # Native counters exceed JCS's safe integer range; persist exact decimal text.
    generation: Annotated[str, Field(min_length=1, max_length=19, pattern=r"^[1-9][0-9]*$")]
    raw_word: Annotated[str, Field(min_length=1, max_length=20, pattern=r"^(0|[1-9][0-9]*)$")]

    @field_validator("generation", "raw_word", mode="before")
    @classmethod
    def exact_decimal_strings(cls, value: object) -> str:
        if type(value) is not str:
            raise ValueError("privacy binding requires exact decimal strings")
        return value

    @model_validator(mode="after")
    def exact_types(self) -> Self:
        if (
            type(self.process_epoch) is not UUID
            or type(self.generation) is not str
            or type(self.raw_word) is not str
        ):
            raise TypeError("privacy binding requires exact field types")
        if int(self.generation) > GENERATION_MAX or int(self.raw_word) > (1 << 64) - 1:
            raise ValueError("privacy binding exceeds native integer range")
        return self


@dataclass(frozen=True, slots=True)
class RoutePrivacyPermit:
    authority: PrivacyAuthorityStore
    binding: RoutePrivacyBindingV1

    def __post_init__(self) -> None:
        if type(self.authority) is not PrivacyAuthorityStore:
            raise TypeError("privacy authority must be an exact PrivacyAuthorityStore")
        if type(self.binding) is not RoutePrivacyBindingV1:
            raise TypeError("privacy binding must be an exact RoutePrivacyBindingV1")
        self.require_current()

    def require_current(self) -> None:
        snapshot = self.authority.state_snapshot()
        if (
            snapshot.closed
            or snapshot.process_epoch != self.binding.process_epoch
            or str(snapshot.generation) != self.binding.generation
            or str(snapshot.raw_word) != self.binding.raw_word
        ):
            raise PermissionError("route_invalidated:privacy")


def capture_privacy_permit(authority: PrivacyAuthorityStore | None) -> RoutePrivacyPermit | None:
    if authority is None:
        return None
    if type(authority) is not PrivacyAuthorityStore:
        raise TypeError("privacy authority must be an exact PrivacyAuthorityStore")
    snapshot = authority.state_snapshot()
    if snapshot.closed:
        raise PermissionError("route_invalidated:privacy")
    return RoutePrivacyPermit(
        authority,
        RoutePrivacyBindingV1(
            process_epoch=snapshot.process_epoch,
            generation=str(snapshot.generation),
            raw_word=str(snapshot.raw_word),
        ),
    )


def require_privacy_binding(
    permit: RoutePrivacyPermit | None,
    binding: RoutePrivacyBindingV1 | None,
) -> None:
    if permit is None and binding is None:
        return
    if (
        type(permit) is not RoutePrivacyPermit
        or type(binding) is not RoutePrivacyBindingV1
        or permit.binding != binding
    ):
        raise PermissionError("route_invalidated:privacy")
    permit.require_current()
