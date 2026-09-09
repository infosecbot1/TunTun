"""Authenticated Reachy collection of one challenge-bound Guest decision."""

from __future__ import annotations

import asyncio
from uuid import UUID

from tuntun_contracts.base import canonical_bytes, parse_contract_json
from tuntun_contracts.reachy_disclosure import (
    GuestConsentChallengeRequestV1,
    GuestConsentChallengeResponseV1,
)
from tuntun_contracts.reachy_wire import MAX_CONTROL_PAYLOAD_BYTES
from tuntun_core.adapters.reachy.current_session import CurrentReachySessionChannel
from tuntun_core.domain.profile import GuestDisclosureChallenge

_UNAVAILABLE = "reachy_guest_consent_response_unavailable"


class ReachyGuestConsentResponseCollector:
    """Request a local decision over the current authenticated Reachy session."""

    def __init__(self, channel: CurrentReachySessionChannel) -> None:
        if type(channel) is not CurrentReachySessionChannel:
            raise TypeError("current Reachy session channel required")
        self._channel = channel
        self._lock = asyncio.Lock()

    async def collect_response(
        self,
        *,
        household_id: UUID,
        device_id: UUID,
        context_session_id: UUID,
        challenge: GuestDisclosureChallenge,
        disclosure_version: str,
    ) -> str:
        try:
            _require_uuid(household_id)
            _require_uuid(device_id)
            _require_uuid(context_session_id)
            if (
                type(challenge) is not GuestDisclosureChallenge
                or type(disclosure_version) is not str
                or challenge.household_id != household_id
                or challenge.session_id != context_session_id
                or challenge.disclosure_version != disclosure_version
                or challenge.state != "open"
                or challenge.consumed_at is not None
                or challenge.expires_at <= challenge.issued_at
            ):
                raise PermissionError(_UNAVAILABLE)
            request = GuestConsentChallengeRequestV1(
                schema_version="tuntun.reachy-guest-consent-challenge-request.v1",
                household_id=household_id,
                device_id=device_id,
                session_id=context_session_id,
                challenge_id=challenge.id,
                presentation_receipt_id=challenge.presentation_receipt_id,
                purpose=challenge.purpose,
                disclosure_version=disclosure_version,
                issued_at=challenge.issued_at,
                expires_at=challenge.expires_at,
            )
            async with self._lock:
                raw = await self._channel.exchange_signed(
                    purpose="reachy.guest_consent.v1",
                    payload=canonical_bytes(request),
                )
            response = parse_contract_json(
                GuestConsentChallengeResponseV1,
                raw,
                max_bytes=MAX_CONTROL_PAYLOAD_BYTES,
                require_canonical=True,
            )
            if (
                response.household_id != request.household_id
                or response.device_id != request.device_id
                or response.session_id != request.session_id
                or response.challenge_id != request.challenge_id
                or response.presentation_receipt_id != request.presentation_receipt_id
                or response.purpose != request.purpose
                or response.disclosure_version != request.disclosure_version
            ):
                raise PermissionError(_UNAVAILABLE)
            return "yes" if response.decision == "yes" else "no"
        except asyncio.CancelledError:
            raise
        except Exception:
            raise PermissionError(_UNAVAILABLE) from None

    def __repr__(self) -> str:
        return "ReachyGuestConsentResponseCollector()"


def _require_uuid(value: object) -> UUID:
    if type(value) is not UUID or value.int == 0:
        raise ValueError(_UNAVAILABLE)
    return value


__all__ = ("ReachyGuestConsentResponseCollector",)
