"""Authenticated Reachy collection of locally presented cloud disclosures."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from uuid import UUID

from tuntun_contracts.base import canonical_bytes, parse_contract_json
from tuntun_contracts.reachy_disclosure import (
    GuestCloudPurpose,
    GuestDisclosurePresentationReceiptV1,
    GuestDisclosurePresentationRequestV1,
)
from tuntun_contracts.reachy_wire import MAX_CONTROL_PAYLOAD_BYTES
from tuntun_core.adapters.reachy.current_session import CurrentReachySessionChannel

_UNAVAILABLE = "reachy_guest_disclosure_collection_unavailable"
_PURPOSES: tuple[GuestCloudPurpose, ...] = (
    "cloud_stt",
    "cloud_reasoning",
    "cloud_tts",
)


@dataclass(frozen=True, repr=False, slots=True)
class ReachyGuestDisclosurePresentations:
    presentations: tuple[tuple[GuestCloudPurpose, UUID], ...]

    def __post_init__(self) -> None:
        if type(self.presentations) is not tuple or len(self.presentations) != len(_PURPOSES):
            raise ValueError(_UNAVAILABLE)
        seen: set[UUID] = set()
        for expected_purpose, item in zip(_PURPOSES, self.presentations, strict=True):
            if type(item) is not tuple or len(item) != 2 or item[0] != expected_purpose:
                raise ValueError(_UNAVAILABLE)
            receipt_id = item[1]
            if type(receipt_id) is not UUID or receipt_id.int == 0 or receipt_id in seen:
                raise ValueError(_UNAVAILABLE)
            seen.add(receipt_id)

    def __repr__(self) -> str:
        return "ReachyGuestDisclosurePresentations()"


class ReachyGuestDisclosureCollector:
    """Collect authenticated edge proof that a requested disclosure was presented."""

    def __init__(self, channel: CurrentReachySessionChannel) -> None:
        if type(channel) is not CurrentReachySessionChannel:
            raise TypeError("current Reachy session channel required")
        self._channel = channel
        self._ceremony_lock = asyncio.Lock()

    async def collect_presentation(
        self,
        *,
        household_id: UUID,
        device_id: UUID,
        context_session_id: UUID,
        purpose: GuestCloudPurpose,
        disclosure_version: str,
    ) -> tuple[GuestCloudPurpose, UUID]:
        try:
            _require_uuid(household_id)
            _require_uuid(device_id)
            _require_uuid(context_session_id)
            checked_purpose = _require_purpose(purpose)
            _require_disclosure_version(disclosure_version)
            async with self._ceremony_lock:
                return await self._exchange_presentation(
                    household_id=household_id,
                    device_id=device_id,
                    context_session_id=context_session_id,
                    purpose=checked_purpose,
                    disclosure_version=disclosure_version,
                )
        except asyncio.CancelledError:
            raise
        except Exception:
            raise PermissionError(_UNAVAILABLE) from None

    async def collect_presentations(
        self,
        *,
        household_id: UUID,
        device_id: UUID,
        context_session_id: UUID,
        disclosure_version: str,
    ) -> ReachyGuestDisclosurePresentations:
        try:
            _require_uuid(household_id)
            _require_uuid(device_id)
            _require_uuid(context_session_id)
            _require_disclosure_version(disclosure_version)
            async with self._ceremony_lock:
                presentations: list[tuple[GuestCloudPurpose, UUID]] = []
                seen_receipts: set[UUID] = set()
                for purpose in _PURPOSES:
                    presentation = await self._exchange_presentation(
                        household_id=household_id,
                        device_id=device_id,
                        context_session_id=context_session_id,
                        purpose=purpose,
                        disclosure_version=disclosure_version,
                    )
                    if presentation[1] in seen_receipts:
                        raise PermissionError(_UNAVAILABLE)
                    seen_receipts.add(presentation[1])
                    presentations.append(presentation)
                return ReachyGuestDisclosurePresentations(tuple(presentations))
        except asyncio.CancelledError:
            raise
        except Exception:
            raise PermissionError(_UNAVAILABLE) from None

    async def _exchange_presentation(
        self,
        *,
        household_id: UUID,
        device_id: UUID,
        context_session_id: UUID,
        purpose: GuestCloudPurpose,
        disclosure_version: str,
    ) -> tuple[GuestCloudPurpose, UUID]:
        request = GuestDisclosurePresentationRequestV1(
            schema_version=("tuntun.reachy-guest-disclosure-presentation-request.v1"),
            household_id=household_id,
            device_id=device_id,
            session_id=context_session_id,
            purpose=purpose,
            disclosure_version=disclosure_version,
        )
        response = await self._channel.exchange_signed(
            purpose="reachy.guest_disclosure.v1",
            payload=canonical_bytes(request),
        )
        receipt = parse_contract_json(
            GuestDisclosurePresentationReceiptV1,
            response,
            max_bytes=MAX_CONTROL_PAYLOAD_BYTES,
            require_canonical=True,
        )
        if (
            receipt.household_id != household_id
            or receipt.device_id != device_id
            or receipt.session_id != context_session_id
            or receipt.purpose != purpose
            or receipt.disclosure_version != disclosure_version
        ):
            raise PermissionError(_UNAVAILABLE)
        return purpose, receipt.presentation_receipt_id


def _require_uuid(value: object) -> UUID:
    if type(value) is not UUID or value.int == 0:
        raise ValueError(_UNAVAILABLE)
    return value


def _require_disclosure_version(value: object) -> str:
    if (
        type(value) is not str
        or not 1 <= len(value) <= 64
        or not value[0].isalnum()
        or any(
            character not in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._:-"
            for character in value
        )
    ):
        raise ValueError(_UNAVAILABLE)
    return value


def _require_purpose(value: object) -> GuestCloudPurpose:
    if type(value) is not str or value not in _PURPOSES:
        raise ValueError(_UNAVAILABLE)
    return value


__all__ = (
    "ReachyGuestDisclosureCollector",
    "ReachyGuestDisclosurePresentations",
)
