from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol, cast
from uuid import UUID, uuid4

from sqlalchemy.exc import IntegrityError
from tuntun_contracts.base import Commitment, canonical_mapping_bytes
from tuntun_core.domain.profile import (
    GuestConsentPurpose,
    GuestDisclosureChallenge,
    GuestSessionConsentReceipt,
)
from tuntun_core.offline.prompts import (
    PROMPT_CATALOG_VERSION,
    PromptLanguage,
    PromptVersion,
    prompt_catalog_sha256,
    prompt_text,
)
from tuntun_core.services.identity.consent import ConsentDenied, GuestSessionConsentService
from tuntun_core.services.storage_time import utc_storage
from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWorkFactory
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol

_GUEST_CLOUD_CONSENT_PURPOSES: tuple[GuestConsentPurpose, ...] = (
    "cloud_stt",
    "cloud_reasoning",
    "cloud_tts",
)
_ACCEPTED_RESPONSES = frozenset({"yes", "haan", "हाँ"})
_MAX_DEVICE_SEQUENCE = 9_000_000_000_000_000
_DISCLOSURE_SCHEMA_VERSION = "tuntun.guest-cloud-disclosure-presentation.v1"
_PROMPT_VERSION = cast(PromptVersion, PROMPT_CATALOG_VERSION)


class GuestCloudDisclosureCommitmentPort(Protocol):
    def commit_private(self, purpose: str, payload: bytes) -> Commitment: ...


class GuestCloudDisclosurePresentationWriterPort(Protocol):
    async def record_accepted(
        self,
        household_id: UUID,
        session_id: UUID,
        purpose: GuestConsentPurpose,
        *,
        language: PromptLanguage,
        disclosure_version: str,
        now: datetime,
    ) -> GuestCloudDisclosurePresentationEvidence: ...


@dataclass(frozen=True, repr=False, slots=True)
class GuestCloudDisclosurePresentationEvidence:
    receipt_id: UUID
    household_id: UUID
    session_id: UUID
    device_id: UUID
    purpose: GuestConsentPurpose
    disclosure_version: str
    prompt_id: str
    prompt_language: PromptLanguage
    prompt_version: PromptVersion
    prompt_catalog_sha256: str
    payload_commitment: Commitment
    device_sequence: int
    presented_at: datetime

    def __post_init__(self) -> None:
        _require_uuid(self.receipt_id, "guest_disclosure_presentation_receipt_invalid")
        _require_uuid(self.household_id, "guest_disclosure_presentation_scope_invalid")
        _require_uuid(self.session_id, "guest_disclosure_presentation_scope_invalid")
        _require_uuid(self.device_id, "guest_disclosure_presentation_scope_invalid")
        _require_guest_purpose(self.purpose)
        _require_disclosure_version(self.disclosure_version)
        if self.prompt_id != _prompt_id(self.purpose):
            raise ValueError("guest_disclosure_prompt_mismatch")
        if self.prompt_language not in {"en", "hi", "hinglish"}:
            raise ValueError("guest_disclosure_prompt_language_invalid")
        if self.prompt_version != PROMPT_CATALOG_VERSION:
            raise ValueError("guest_disclosure_prompt_version_invalid")
        if (
            type(self.prompt_catalog_sha256) is not str
            or len(self.prompt_catalog_sha256) != 64
            or any(character not in "0123456789abcdef" for character in self.prompt_catalog_sha256)
        ):
            raise ValueError("guest_disclosure_prompt_catalog_invalid")
        if type(self.payload_commitment) is not Commitment:
            raise TypeError("guest_disclosure_payload_commitment_required")
        if (
            type(self.device_sequence) is not int
            or not 1 <= self.device_sequence <= _MAX_DEVICE_SEQUENCE
        ):
            raise ValueError("guest_disclosure_device_sequence_invalid")
        _require_aware_time(self.presented_at, "guest_disclosure_presented_at_invalid")


@dataclass(frozen=True, repr=False, slots=True)
class GuestCloudConsentBootstrapResult:
    presentations: tuple[GuestCloudDisclosurePresentationEvidence, ...]
    receipts: tuple[GuestSessionConsentReceipt, ...]

    def __post_init__(self) -> None:
        if type(self.presentations) is not tuple or type(self.receipts) is not tuple:
            raise TypeError("guest_cloud_consent_result_invalid")
        if len(self.presentations) != len(_GUEST_CLOUD_CONSENT_PURPOSES) or len(
            self.receipts
        ) != len(_GUEST_CLOUD_CONSENT_PURPOSES):
            raise ValueError("guest_cloud_consent_result_invalid")
        if tuple(item.purpose for item in self.presentations) != _GUEST_CLOUD_CONSENT_PURPOSES:
            raise ValueError("guest_cloud_consent_result_invalid")


class SqlGuestCloudDisclosurePresentationWriter:
    def __init__(
        self,
        uow_factory: IdentityUnitOfWorkFactory,
        commitments: GuestCloudDisclosureCommitmentPort,
        *,
        receipt_id_factory: Callable[[], UUID] = uuid4,
    ) -> None:
        if not callable(uow_factory):
            raise TypeError("guest_disclosure_uow_factory_required")
        if not callable(getattr(commitments, "commit_private", None)):
            raise TypeError("guest_disclosure_commitments_required")
        if not callable(receipt_id_factory):
            raise TypeError("guest_disclosure_receipt_id_factory_required")
        self._uow_factory = uow_factory
        self._commitments = commitments
        self._receipt_id_factory = receipt_id_factory

    async def record_accepted(
        self,
        household_id: UUID,
        session_id: UUID,
        purpose: GuestConsentPurpose,
        *,
        language: PromptLanguage,
        disclosure_version: str,
        now: datetime,
    ) -> GuestCloudDisclosurePresentationEvidence:
        _require_uuid(household_id, "guest_disclosure_presentation_scope_invalid")
        _require_uuid(session_id, "guest_disclosure_presentation_scope_invalid")
        guest_purpose = _require_guest_purpose(purpose)
        _require_disclosure_version(disclosure_version)
        _require_aware_time(now, "guest_disclosure_presented_at_invalid")
        prompt_id = _prompt_id(guest_purpose)
        display_text = prompt_text(prompt_id, language, _PROMPT_VERSION)
        event_type = _guest_disclosure_event_type(guest_purpose, disclosure_version)
        payload_commitment = self._commitments.commit_private(
            event_type,
            _presentation_payload(
                household_id=household_id,
                session_id=session_id,
                purpose=guest_purpose,
                disclosure_version=disclosure_version,
                prompt_id=prompt_id,
                prompt_language=language,
                prompt_version=_PROMPT_VERSION,
                display_text=display_text,
            ),
        )
        receipt_id = self._receipt_id_factory()
        _require_uuid(receipt_id, "guest_disclosure_presentation_receipt_invalid")
        async with self._uow_factory() as uow:
            await uow.sessions.lock_active(household_id, session_id, now)
            try:
                device_id, device_sequence = await uow.run_sync(
                    lambda transaction: _insert_presentation_receipt(
                        transaction,
                        receipt_id=receipt_id,
                        household_id=household_id,
                        session_id=session_id,
                        purpose=guest_purpose,
                        disclosure_version=disclosure_version,
                        event_type=event_type,
                        payload_commitment=payload_commitment,
                        now=now,
                    )
                )
            except IntegrityError:
                raise ConsentDenied("guest_disclosure_presentation_write_failed") from None
            await uow.commit()
        return GuestCloudDisclosurePresentationEvidence(
            receipt_id=receipt_id,
            household_id=household_id,
            session_id=session_id,
            device_id=device_id,
            purpose=guest_purpose,
            disclosure_version=disclosure_version,
            prompt_id=prompt_id,
            prompt_language=language,
            prompt_version=_PROMPT_VERSION,
            prompt_catalog_sha256=prompt_catalog_sha256(),
            payload_commitment=payload_commitment,
            device_sequence=device_sequence,
            presented_at=now,
        )


class GuestCloudConsentBootstrapService:
    def __init__(
        self,
        *,
        guest_consents: GuestSessionConsentService,
        presentations: GuestCloudDisclosurePresentationWriterPort,
    ) -> None:
        if type(guest_consents) is not GuestSessionConsentService:
            raise TypeError("guest_session_consent_service_required")
        if not callable(getattr(presentations, "record_accepted", None)):
            raise TypeError("guest_disclosure_presentation_writer_required")
        self._guest_consents = guest_consents
        self._presentations = presentations

    async def accept_session_cloud(
        self,
        household_id: UUID,
        session_id: UUID,
        *,
        language: PromptLanguage,
        disclosure_version: str,
        responses: Mapping[str, str],
        now: datetime,
    ) -> GuestCloudConsentBootstrapResult:
        _require_uuid(household_id, "guest_cloud_consent_scope_invalid")
        _require_uuid(session_id, "guest_cloud_consent_scope_invalid")
        _require_disclosure_version(disclosure_version)
        _require_aware_time(now, "guest_cloud_consent_time_invalid")
        _require_accepted_responses(responses)
        presentations: list[GuestCloudDisclosurePresentationEvidence] = []
        receipts: list[GuestSessionConsentReceipt] = []
        for purpose in _GUEST_CLOUD_CONSENT_PURPOSES:
            presentation = await self._presentations.record_accepted(
                household_id,
                session_id,
                purpose,
                language=language,
                disclosure_version=disclosure_version,
                now=now,
            )
            challenge = await self._guest_consents.issue_challenge(
                household_id,
                session_id,
                purpose,
                disclosure_version,
                presentation.receipt_id,
                now,
            )
            _require_challenge_for_presentation(challenge, presentation)
            receipt = await self._guest_consents.accept_challenge(
                challenge.id,
                responses[purpose],
                now,
            )
            presentations.append(presentation)
            receipts.append(receipt)
        return GuestCloudConsentBootstrapResult(tuple(presentations), tuple(receipts))


def _insert_presentation_receipt(
    transaction: UnitOfWorkProtocol,
    *,
    receipt_id: UUID,
    household_id: UUID,
    session_id: UUID,
    purpose: GuestConsentPurpose,
    disclosure_version: str,
    event_type: str,
    payload_commitment: Commitment,
    now: datetime,
) -> tuple[UUID, int]:
    row = transaction.exec_driver_sql(
        "SELECT sessions.device_id,devices.last_sequence "
        "FROM sessions JOIN devices ON devices.id=sessions.device_id "
        "WHERE sessions.id=? AND sessions.household_id=? AND sessions.closed_at IS NULL "
        "AND devices.household_id=? AND devices.revoked_at IS NULL",
        (str(session_id), str(household_id), str(household_id)),
    ).fetchone()
    if row is None:
        raise ConsentDenied("active_guest_session_required")
    device_id = _uuid_from_row(row[0], "guest_disclosure_presentation_scope_invalid")
    last_sequence = row[1]
    if type(last_sequence) is not int or last_sequence < 0 or last_sequence >= _MAX_DEVICE_SEQUENCE:
        raise ConsentDenied("guest_disclosure_presentation_sequence_invalid")
    device_sequence = last_sequence + 1
    updated = transaction.exec_driver_sql(
        "UPDATE devices SET last_sequence=? "
        "WHERE id=? AND household_id=? AND revoked_at IS NULL AND last_sequence=?",
        (device_sequence, str(device_id), str(household_id), last_sequence),
    ).rowcount
    if updated != 1:
        raise ConsentDenied("guest_disclosure_presentation_sequence_conflict")
    inserted = transaction.exec_driver_sql(
        "INSERT INTO event_receipts("
        "id,household_id,device_id,event_type,correlation_id,device_sequence,"
        "payload_hmac_key_id,payload_hmac_b64,decision,occurred_at"
        ") VALUES(?,?,?,?,?,?,?,?,?,?)",
        (
            str(receipt_id),
            str(household_id),
            str(device_id),
            event_type,
            str(session_id),
            device_sequence,
            payload_commitment.key_id,
            payload_commitment.value_b64,
            "accepted",
            utc_storage(now),
        ),
    ).rowcount
    if inserted != 1:
        raise RuntimeError("guest_disclosure_presentation_insert_lost_ownership")
    return device_id, device_sequence


def _presentation_payload(
    *,
    household_id: UUID,
    session_id: UUID,
    purpose: GuestConsentPurpose,
    disclosure_version: str,
    prompt_id: str,
    prompt_language: PromptLanguage,
    prompt_version: PromptVersion,
    display_text: str,
) -> bytes:
    return canonical_mapping_bytes(
        {
            "schema_version": _DISCLOSURE_SCHEMA_VERSION,
            "household_id": household_id,
            "session_id": session_id,
            "purpose": purpose,
            "disclosure_version": disclosure_version,
            "prompt_id": prompt_id,
            "prompt_language": prompt_language,
            "prompt_version": prompt_version,
            "prompt_catalog_sha256": prompt_catalog_sha256(),
            "display_text": display_text,
        }
    )


def _require_accepted_responses(responses: Mapping[str, str]) -> None:
    if not isinstance(responses, Mapping) or set(responses) != set(_GUEST_CLOUD_CONSENT_PURPOSES):
        raise ConsentDenied("guest_disclosure_response_scope_mismatch")
    for purpose in _GUEST_CLOUD_CONSENT_PURPOSES:
        response = responses[purpose]
        if type(response) is not str or response not in _ACCEPTED_RESPONSES:
            raise ConsentDenied("guest_disclosure_declined")


def _require_challenge_for_presentation(
    challenge: GuestDisclosureChallenge,
    presentation: GuestCloudDisclosurePresentationEvidence,
) -> None:
    if (
        type(challenge) is not GuestDisclosureChallenge
        or challenge.household_id != presentation.household_id
        or challenge.session_id != presentation.session_id
        or challenge.purpose != presentation.purpose
        or challenge.disclosure_version != presentation.disclosure_version
        or challenge.presentation_receipt_id != presentation.receipt_id
    ):
        raise ConsentDenied("guest_disclosure_presentation_mismatch")


def _require_guest_purpose(purpose: object) -> GuestConsentPurpose:
    if type(purpose) is not str or purpose not in _GUEST_CLOUD_CONSENT_PURPOSES:
        raise ConsentDenied("guest_disclosure_purpose_denied")
    return purpose


def _prompt_id(purpose: GuestConsentPurpose) -> str:
    return f"guest_{purpose}"


def _guest_disclosure_event_type(
    purpose: GuestConsentPurpose,
    disclosure_version: str,
) -> str:
    return f"guest_disclosure_presentation:{purpose}:{disclosure_version}"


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


def _uuid_from_row(value: object, reason: str) -> UUID:
    if type(value) is not str:
        raise ConsentDenied(reason)
    try:
        parsed = UUID(value)
    except ValueError:
        raise ConsentDenied(reason) from None
    if str(parsed) != value or parsed.int == 0:
        raise ConsentDenied(reason)
    return parsed


def _require_aware_time(value: object, reason: str) -> datetime:
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() is None:
        raise TypeError(reason)
    return value


__all__ = (
    "GuestCloudConsentBootstrapResult",
    "GuestCloudConsentBootstrapService",
    "GuestCloudDisclosurePresentationEvidence",
    "GuestCloudDisclosurePresentationWriterPort",
    "SqlGuestCloudDisclosurePresentationWriter",
)
