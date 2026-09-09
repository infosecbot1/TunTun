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


class GuestCloudDisclosurePresenterPort(Protocol):
    def present_disclosure(
        self,
        *,
        household_id: UUID,
        session_id: UUID,
        purpose: GuestConsentPurpose,
        disclosure_version: str,
    ) -> Awaitable[UUID]: ...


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
        presenter: GuestCloudDisclosurePresenterPort,
        responder: GuestCloudChallengeResponderPort,
        now: datetime,
    ) -> GuestCloudConsentBootstrapResult:
        _require_uuid(household_id, "guest_cloud_consent_scope_invalid")
        _require_uuid(session_id, "guest_cloud_consent_scope_invalid")
        _require_disclosure_version(disclosure_version)
        _require_aware_time(now, "guest_cloud_consent_time_invalid")
        present_disclosure = _require_presenter(presenter)
        respond_to_challenge = _require_responder(responder)
        challenges: list[GuestDisclosureChallenge] = []
        receipts: list[GuestSessionConsentReceipt] = []
        seen_presentations: set[UUID] = set()
        for purpose in _GUEST_CLOUD_CONSENT_PURPOSES:
            presentation_receipt_id = _require_uuid(
                await present_disclosure(
                    household_id=household_id,
                    session_id=session_id,
                    purpose=purpose,
                    disclosure_version=disclosure_version,
                ),
                "guest_disclosure_presentation_receipt_invalid",
            )
            if presentation_receipt_id in seen_presentations:
                raise ConsentDenied("guest_disclosure_presentation_replay")
            seen_presentations.add(presentation_receipt_id)
            issue_now = self._trusted_now()
            challenge = await self._guest_consents.issue_challenge(
                household_id,
                session_id,
                purpose,
                disclosure_version,
                presentation_receipt_id,
                issue_now,
            )
            _require_challenge_for_presentation(
                challenge,
                household_id=household_id,
                session_id=session_id,
                purpose=purpose,
                disclosure_version=disclosure_version,
                presentation_receipt_id=presentation_receipt_id,
                issued_at=issue_now,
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


def _require_challenge_for_presentation(
    challenge: object,
    *,
    household_id: UUID,
    session_id: UUID,
    purpose: GuestConsentPurpose,
    disclosure_version: str,
    presentation_receipt_id: UUID,
    issued_at: datetime,
) -> None:
    if (
        type(challenge) is not GuestDisclosureChallenge
        or type(challenge.id) is not UUID
        or challenge.id.int == 0
        or challenge.household_id != household_id
        or challenge.session_id != session_id
        or challenge.purpose != purpose
        or challenge.disclosure_version != disclosure_version
        or challenge.presentation_receipt_id != presentation_receipt_id
        or challenge.state != "open"
        or challenge.consumed_at is not None
        or challenge.issued_at != issued_at
        or challenge.expires_at <= issued_at
    ):
        raise ConsentDenied("guest_disclosure_challenge_mismatch")


def _require_presenter(
    presenter: object,
) -> Callable[..., Awaitable[UUID]]:
    present_disclosure = getattr(presenter, "present_disclosure", None)
    if not callable(present_disclosure):
        raise TypeError("guest_disclosure_presenter_required")
    return cast(Callable[..., Awaitable[UUID]], present_disclosure)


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
    "GuestCloudDisclosurePresenterPort",
    "GuestCloudChallengeResponderPort",
    "GuestCloudConsentBootstrapResult",
    "GuestCloudConsentBootstrapService",
)
