from __future__ import annotations

from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, field_validator

from .base import ContractModel

GuestCloudPurpose = Literal["cloud_stt", "cloud_reasoning", "cloud_tts"]
DisclosureVersion = Annotated[
    str,
    Field(
        min_length=1,
        max_length=64,
        pattern=r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,63}$",
    ),
]


def _nonzero_uuid(value: UUID) -> UUID:
    if type(value) is not UUID or value.int == 0:
        raise ValueError("guest disclosure identifier must be nonzero")
    return value


class GuestDisclosurePresentationRequestV1(ContractModel):
    """Core request for an on-device, fixed-version cloud disclosure."""

    schema_version: Literal["tuntun.reachy-guest-disclosure-presentation-request.v1"]
    household_id: UUID
    device_id: UUID
    session_id: UUID
    purpose: GuestCloudPurpose
    disclosure_version: DisclosureVersion

    @field_validator("household_id", "device_id", "session_id")
    @classmethod
    def nonzero_scope(cls, value: UUID) -> UUID:
        return _nonzero_uuid(value)


class GuestDisclosurePresentationReceiptV1(ContractModel):
    """Edge receipt returned only after its signed event was sent first."""

    schema_version: Literal["tuntun.reachy-guest-disclosure-presentation-receipt.v1"]
    presentation_receipt_id: UUID
    household_id: UUID
    device_id: UUID
    session_id: UUID
    purpose: GuestCloudPurpose
    disclosure_version: DisclosureVersion

    @field_validator(
        "presentation_receipt_id",
        "household_id",
        "device_id",
        "session_id",
    )
    @classmethod
    def nonzero_identifiers(cls, value: UUID) -> UUID:
        return _nonzero_uuid(value)


class GuestDisclosurePresentationStatusV1(ContractModel):
    """Private edge-handler result consumed by the authenticated transport."""

    schema_version: Literal["tuntun.reachy-guest-disclosure-presentation-status.v1"]
    presented: Literal[True]


__all__ = (
    "DisclosureVersion",
    "GuestCloudPurpose",
    "GuestDisclosurePresentationReceiptV1",
    "GuestDisclosurePresentationRequestV1",
    "GuestDisclosurePresentationStatusV1",
)
