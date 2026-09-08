from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol, cast
from uuid import UUID

from tuntun_core.domain.profile import (
    GuestConsentPurpose,
    GuestDisclosureChallenge,
    GuestSessionConsentReceipt,
)
from tuntun_core.services.identity.consent import ConsentDenied, GuestSessionConsentService

_GUEST_CLOUD_CONSENT_PURPOSES: tuple[GuestConsentPurpose, ...] = (
    "cloud_stt",
    "cloud_reasoning",
    "cloud_tts",
)
type GuestCloudPresentationRef = tuple[GuestConsentPurpose, UUID]


class GuestCloudChallengeResponderPort(Protocol):
    def respond_to_challenge(
        self,
        challenge: GuestDisclosureChallenge,
    ) -> Awaitable[str]: ...


class GuestCloudConsentClock(Protocol):
    def now(self) -> datetime: ...


@dataclass(frozen=True, repr=False, slots=True)
class GuestCloudConsentBootstrapResult:
    challenges: tuple[GuestDisclosureChallenge, ...]
    receipts: tuple[GuestSessionConsentReceipt, ...]

    def __post_init__(self) -> None:
        if type(self.challenges) is not tuple or type(self.receipts) is not tuple:
            raise TypeError("guest_cloud_consent_result_invalid")
        if len(self.challenges) != len(_GUEST_CLOUD_CONSENT_PURPOSES) or len(self.receipts) != len(
            _GUEST_CLOUD_CONSENT_PURPOSES
        ):
            raise ValueError("guest_cloud_consent_result_invalid")
        if tuple(item.purpose for item in self.challenges) != _GUEST_CLOUD_CONSENT_PURPOSES:
            raise ValueError("guest_cloud_consent_result_invalid")
        if tuple(item.purpose for item in self.receipts) != _GUEST_CLOUD_CONSENT_PURPOSES:
            raise ValueError("guest_cloud_consent_result_invalid")
        for challenge, receipt in zip(self.challenges, self.receipts, strict=True):
            if (
                receipt.challenge_id != challenge.id
                or receipt.presentation_receipt_id != challenge.presentation_receipt_id
            ):
                raise ValueError("guest_cloud_consent_result_invalid")


class GuestCloudConsentBootstrapService:
    def __init__(
        self,
        *,
        guest_consents: GuestSessionConsentService,
        clock: GuestCloudConsentClock,
    ) -> None:
        if type(guest_consents) is not GuestSessionConsentService:
            raise TypeError("guest_session_consent_service_required")
        if not callable(getattr(clock, "now", None)):
            raise TypeError("guest_cloud_consent_clock_required")
        self._guest_consents = guest_consents
        self._clock = clock

    async def issue_presented_challenge(
        self,
        household_id: UUID,
        session_id: UUID,
        purpose: GuestConsentPurpose,
        disclosure_version: str,
        presentation_receipt_id: UUID,
        now: datetime,
    ) -> GuestDisclosureChallenge:
        _require_uuid(household_id, "guest_cloud_consent_scope_invalid")
        _require_uuid(session_id, "guest_cloud_consent_scope_invalid")
        guest_purpose = _require_guest_purpose(purpose)
        _require_disclosure_version(disclosure_version)
        _require_uuid(presentation_receipt_id, "guest_disclosure_presentation_receipt_invalid")
        _require_aware_time(now, "guest_cloud_consent_time_invalid")
        return await self._guest_consents.issue_challenge(
            household_id,
            session_id,
            guest_purpose,
            disclosure_version,
            presentation_receipt_id,
            now,
        )

    async def accept_session_cloud(
        self,
        household_id: UUID,
        session_id: UUID,
        *,
        disclosure_version: str,
        presentations: tuple[GuestCloudPresentationRef, ...],
        responder: GuestCloudChallengeResponderPort,
        now: datetime,
    ) -> GuestCloudConsentBootstrapResult:
        _require_uuid(household_id, "guest_cloud_consent_scope_invalid")
        _require_uuid(session_id, "guest_cloud_consent_scope_invalid")
        _require_disclosure_version(disclosure_version)
        _require_aware_time(now, "guest_cloud_consent_time_invalid")
        presentation_refs = _require_presentation_refs(presentations)
        respond_to_challenge = _require_responder(responder)
        challenges: list[GuestDisclosureChallenge] = []
        receipts: list[GuestSessionConsentReceipt] = []
        for purpose, presentation_receipt_id in presentation_refs:
            issue_now = self._trusted_now()
            challenge = await self._guest_consents.issue_challenge(
                household_id,
                session_id,
                purpose,
                disclosure_version,
                presentation_receipt_id,
                issue_now,
            )
            response = await respond_to_challenge(challenge)
            accept_now = self._trusted_now()
            receipt = await self._guest_consents.accept_challenge(
                challenge.id,
                response,
                accept_now,
            )
            _require_receipt_for_challenge(receipt, challenge)
            challenges.append(challenge)
            receipts.append(receipt)
        return GuestCloudConsentBootstrapResult(tuple(challenges), tuple(receipts))

    def _trusted_now(self) -> datetime:
        return _require_aware_time(self._clock.now(), "guest_cloud_consent_time_invalid")


def _require_receipt_for_challenge(
    receipt: GuestSessionConsentReceipt,
    challenge: GuestDisclosureChallenge,
) -> None:
    if (
        type(receipt) is not GuestSessionConsentReceipt
        or type(challenge) is not GuestDisclosureChallenge
        or receipt.household_id != challenge.household_id
        or receipt.session_id != challenge.session_id
        or receipt.challenge_id != challenge.id
        or receipt.purpose != challenge.purpose
        or receipt.disclosure_version != challenge.disclosure_version
        or receipt.presentation_receipt_id != challenge.presentation_receipt_id
    ):
        raise ConsentDenied("guest_disclosure_presentation_mismatch")


def _require_presentation_refs(
    presentations: object,
) -> tuple[GuestCloudPresentationRef, ...]:
    if type(presentations) is not tuple or len(presentations) != len(_GUEST_CLOUD_CONSENT_PURPOSES):
        raise ConsentDenied("guest_disclosure_presentation_scope_mismatch")
    checked: list[GuestCloudPresentationRef] = []
    seen_receipts: set[UUID] = set()
    for expected_purpose, item in zip(
        _GUEST_CLOUD_CONSENT_PURPOSES,
        presentations,
        strict=True,
    ):
        if type(item) is not tuple or len(item) != 2:
            raise ConsentDenied("guest_disclosure_presentation_scope_mismatch")
        purpose = _require_guest_purpose(item[0])
        if purpose != expected_purpose:
            raise ConsentDenied("guest_disclosure_presentation_scope_mismatch")
        presentation_receipt_id = _require_uuid(
            item[1],
            "guest_disclosure_presentation_receipt_invalid",
        )
        if presentation_receipt_id in seen_receipts:
            raise ConsentDenied("guest_disclosure_presentation_replay")
        seen_receipts.add(presentation_receipt_id)
        checked.append((purpose, presentation_receipt_id))
    return tuple(checked)


def _require_responder(
    responder: object,
) -> Callable[[GuestDisclosureChallenge], Awaitable[str]]:
    respond_to_challenge = getattr(responder, "respond_to_challenge", None)
    if not callable(respond_to_challenge):
        raise TypeError("guest_disclosure_challenge_responder_required")
    return cast(Callable[[GuestDisclosureChallenge], Awaitable[str]], respond_to_challenge)


def _require_guest_purpose(purpose: object) -> GuestConsentPurpose:
    if type(purpose) is not str or purpose not in _GUEST_CLOUD_CONSENT_PURPOSES:
        raise ConsentDenied("guest_disclosure_purpose_denied")
    return purpose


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
        raise ValueError("guest_disclosure_version_invalid")
    return value


def _require_uuid(value: object, reason: str) -> UUID:
    if type(value) is not UUID or value.int == 0:
        raise TypeError(reason)
    return value


def _require_aware_time(value: object, reason: str) -> datetime:
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() is None:
        raise TypeError(reason)
    return value


__all__ = (
    "GuestCloudChallengeResponderPort",
    "GuestCloudConsentBootstrapResult",
    "GuestCloudPresentationRef",
    "GuestCloudConsentBootstrapService",
)
