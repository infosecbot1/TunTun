"""Durable Core-terminal disclosure presentation receipts for the SSH POC."""

from __future__ import annotations

import asyncio
import hashlib
import inspect
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Protocol, cast
from uuid import UUID, uuid4, uuid5

from tuntun_contracts.base import Commitment, canonical_mapping_bytes
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.domain.profile import GuestConsentPurpose
from tuntun_core.services.storage_time import utc_storage
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol

LOCAL_GUEST_DISCLOSURE_PRESENTATION_PREFIX = "local_guest_disclosure_presentation"
LOCAL_GUEST_DISCLOSURE_COMMITMENT_PURPOSE = "guest.local_disclosure_presentation.v1"
_UNAVAILABLE = "local_guest_disclosure_presentation_unavailable"
_DISCLOSURE_VERSION = "phase1-disclosure-v1"
_PURPOSES = frozenset(("cloud_stt", "cloud_reasoning", "cloud_tts"))
_MAX_DEVICE_SEQUENCE = 9_000_000_000_000_000
_SOURCE_DEVICE_NAMESPACE = UUID("4ec87f4e-683a-4e84-9c55-054393eaa148")
_SOURCE_DEVICE_KIND = "core_terminal"
_SOURCE_AUTHORITY_PURPOSE = "guest.local_disclosure_terminal_authority.v1"
_SOURCE_AUTHORITY_PAYLOAD = b"tuntun-core-terminal-authority-v1"


class _Clock(Protocol):
    def now(self) -> datetime: ...


class _Commitments(Protocol):
    def commit_private(self, purpose: str, payload: bytes) -> Commitment: ...


def local_guest_disclosure_event_type(
    purpose: GuestConsentPurpose,
    disclosure_version: str,
) -> str:
    checked_purpose = _require_purpose(purpose)
    checked_version = _require_disclosure_version(disclosure_version)
    return (
        f"{LOCAL_GUEST_DISCLOSURE_PRESENTATION_PREFIX}:"
        f"{checked_purpose}:{checked_version}"
    )


def local_guest_disclosure_source_device_id(household_id: UUID) -> UUID:
    return uuid5(
        _SOURCE_DEVICE_NAMESPACE,
        f"tuntun.local-guest-disclosure-source.v1:{_require_uuid(household_id)}",
    )


def local_guest_disclosure_source_fingerprint(household_id: UUID) -> str:
    return hashlib.sha256(
        (
            "tuntun.local-guest-disclosure-source.v1:"
            f"{_require_uuid(household_id)}"
        ).encode("ascii")
    ).hexdigest()


def local_guest_disclosure_authority_commitment(
    commitments: _Commitments,
) -> Commitment:
    result = commitments.commit_private(
        _SOURCE_AUTHORITY_PURPOSE,
        _SOURCE_AUTHORITY_PAYLOAD,
    )
    if type(result) is not Commitment:
        raise ValueError(_UNAVAILABLE)
    return result


def local_guest_disclosure_commitment_payload(
    *,
    presentation_receipt_id: UUID,
    household_id: UUID,
    session_device_id: UUID,
    source_device_id: UUID,
    context_session_id: UUID,
    purpose: GuestConsentPurpose,
    disclosure_version: str,
    device_sequence: int,
    occurred_at: datetime,
) -> bytes:
    return canonical_mapping_bytes(
        {
            "device_sequence": _require_device_sequence(device_sequence),
            "disclosure_version": _require_disclosure_version(disclosure_version),
            "household_id": str(_require_uuid(household_id)),
            "occurred_at": utc_storage(_require_time(occurred_at)),
            "presentation_receipt_id": str(_require_uuid(presentation_receipt_id)),
            "purpose": _require_purpose(purpose),
            "session_device_id": str(_require_uuid(session_device_id)),
            "session_id": str(_require_uuid(context_session_id)),
            "source_device_id": str(_require_uuid(source_device_id)),
        }
    )


class SqlLocalGuestDisclosurePresentationWriter:
    """Persist a fixed local disclosure after its terminal write succeeds."""

    def __init__(
        self,
        uow_factory: AsyncUnitOfWorkFactory,
        clock: object,
        commitments: object,
        *,
        receipt_id_factory: object = uuid4,
    ) -> None:
        if type(uow_factory) is not AsyncUnitOfWorkFactory:
            raise TypeError("local disclosure UOW factory required")
        if not _has_sync_method(clock, "now"):
            raise TypeError("local disclosure clock required")
        if not _has_sync_method(commitments, "commit_private"):
            raise TypeError("local disclosure commitments required")
        if not callable(receipt_id_factory) or _is_async_callable(receipt_id_factory):
            raise TypeError("local disclosure receipt ID factory required")
        self._uow_factory = uow_factory
        self._clock = cast(_Clock, clock)
        self._commitments = cast(_Commitments, commitments)
        self._receipt_id_factory = cast(Callable[[], object], receipt_id_factory)

    async def record_presentation(
        self,
        *,
        household_id: UUID,
        device_id: UUID,
        context_session_id: UUID,
        purpose: GuestConsentPurpose,
        disclosure_version: str,
    ) -> UUID:
        try:
            checked_household_id = _require_uuid(household_id)
            checked_device_id = _require_uuid(device_id)
            checked_session_id = _require_uuid(context_session_id)
            checked_purpose = _require_purpose(purpose)
            checked_version = _require_disclosure_version(disclosure_version)
            receipt_id = _require_uuid(self._receipt_id_factory())
            occurred_at = _require_time(self._clock.now())

            async with self._uow_factory() as uow:
                await uow.run_sync(
                    lambda transaction: self._persist(
                        transaction,
                        presentation_receipt_id=receipt_id,
                        household_id=checked_household_id,
                        device_id=checked_device_id,
                        context_session_id=checked_session_id,
                        purpose=checked_purpose,
                        disclosure_version=checked_version,
                        occurred_at=occurred_at,
                    )
                )
                await uow.commit()
            return receipt_id
        except asyncio.CancelledError:
            raise
        except Exception:
            raise PermissionError(_UNAVAILABLE) from None

    def _persist(
        self,
        transaction: UnitOfWorkProtocol,
        *,
        presentation_receipt_id: UUID,
        household_id: UUID,
        device_id: UUID,
        context_session_id: UUID,
        purpose: GuestConsentPurpose,
        disclosure_version: str,
        occurred_at: datetime,
    ) -> None:
        row = transaction.exec_driver_sql(
            "SELECT sessions.household_id,sessions.device_id,sessions.state,"
            "sessions.speaker_subject_id,sessions.closed_at,devices.kind,"
            "devices.revoked_at "
            "FROM sessions JOIN devices ON devices.id=sessions.device_id "
            "AND devices.household_id=sessions.household_id "
            "WHERE sessions.id=?",
            (str(context_session_id),),
        ).fetchone()
        if row is None:
            raise PermissionError(_UNAVAILABLE)
        values = tuple(row)
        if (
            len(values) != 7
            or values[0] != str(household_id)
            or values[1] != str(device_id)
            or values[2] != "active"
            or values[3] is not None
            or values[4] is not None
            or values[5] != "reachy"
            or values[6] is not None
        ):
            raise PermissionError(_UNAVAILABLE)
        source_device_id = local_guest_disclosure_source_device_id(household_id)
        authority = local_guest_disclosure_authority_commitment(self._commitments)
        fingerprint = local_guest_disclosure_source_fingerprint(household_id)
        public_marker = authority.value_b64.encode("ascii")
        source_row = transaction.exec_driver_sql(
            "SELECT household_id,kind,certificate_fingerprint,signing_public_key,"
            "signing_key_id,last_sequence,revoked_at FROM devices WHERE id=?",
            (str(source_device_id),),
        ).fetchone()
        if source_row is None:
            inserted_source = transaction.exec_driver_sql(
                "INSERT INTO devices("
                "id,household_id,kind,certificate_fingerprint,signing_public_key,"
                "signing_key_id,last_sequence,paired_at,revoked_at"
                ") VALUES(?,?,?,?,?,?,0,?,NULL)",
                (
                    str(source_device_id),
                    str(household_id),
                    _SOURCE_DEVICE_KIND,
                    fingerprint,
                    public_marker,
                    authority.key_id,
                    utc_storage(occurred_at),
                ),
            ).rowcount
            if inserted_source != 1:
                raise PermissionError(_UNAVAILABLE)
            previous_sequence = 0
        else:
            source_values = tuple(source_row)
            if (
                len(source_values) != 7
                or source_values[0] != str(household_id)
                or source_values[1] != _SOURCE_DEVICE_KIND
                or source_values[2] != fingerprint
                or source_values[3] != public_marker
                or source_values[4] != authority.key_id
                or type(source_values[5]) is not int
                or not 0 <= source_values[5] < _MAX_DEVICE_SEQUENCE
                or source_values[6] is not None
            ):
                raise PermissionError(_UNAVAILABLE)
            previous_sequence = source_values[5]
        device_sequence = previous_sequence + 1
        updated = transaction.exec_driver_sql(
            "UPDATE devices SET last_sequence=? WHERE id=? AND household_id=? "
            "AND kind=? AND revoked_at IS NULL AND last_sequence=?",
            (
                device_sequence,
                str(source_device_id),
                str(household_id),
                _SOURCE_DEVICE_KIND,
                previous_sequence,
            ),
        ).rowcount
        if updated != 1:
            raise PermissionError(_UNAVAILABLE)
        payload = local_guest_disclosure_commitment_payload(
            presentation_receipt_id=presentation_receipt_id,
            household_id=household_id,
            session_device_id=device_id,
            source_device_id=source_device_id,
            context_session_id=context_session_id,
            purpose=purpose,
            disclosure_version=disclosure_version,
            device_sequence=device_sequence,
            occurred_at=occurred_at,
        )
        commitment = self._commitments.commit_private(
            LOCAL_GUEST_DISCLOSURE_COMMITMENT_PURPOSE,
            payload,
        )
        if type(commitment) is not Commitment:
            raise PermissionError(_UNAVAILABLE)
        inserted = transaction.exec_driver_sql(
            "INSERT INTO event_receipts("
            "id,household_id,device_id,event_type,correlation_id,device_sequence,"
            "payload_hmac_key_id,payload_hmac_b64,decision,occurred_at"
            ") VALUES(?,?,?,?,?,?,?,?,?,?)",
            (
                str(presentation_receipt_id),
                str(household_id),
                str(source_device_id),
                local_guest_disclosure_event_type(purpose, disclosure_version),
                str(context_session_id),
                device_sequence,
                commitment.key_id,
                commitment.value_b64,
                "accepted",
                utc_storage(occurred_at),
            ),
        ).rowcount
        if inserted != 1:
            raise PermissionError(_UNAVAILABLE)

    def __repr__(self) -> str:
        return "SqlLocalGuestDisclosurePresentationWriter()"


def _require_uuid(candidate: object) -> UUID:
    if type(candidate) is not UUID or candidate.int == 0:
        raise ValueError(_UNAVAILABLE)
    return candidate


def _require_purpose(candidate: object) -> GuestConsentPurpose:
    if type(candidate) is not str or candidate not in _PURPOSES:
        raise ValueError(_UNAVAILABLE)
    return cast(GuestConsentPurpose, candidate)


def _require_disclosure_version(candidate: object) -> str:
    if type(candidate) is not str or candidate != _DISCLOSURE_VERSION:
        raise ValueError(_UNAVAILABLE)
    return candidate


def _require_device_sequence(candidate: object) -> int:
    if type(candidate) is not int or not 1 <= candidate <= _MAX_DEVICE_SEQUENCE:
        raise ValueError(_UNAVAILABLE)
    return candidate


def _require_time(candidate: object) -> datetime:
    if type(candidate) is not datetime or candidate.tzinfo is None or candidate.utcoffset() is None:
        raise ValueError(_UNAVAILABLE)
    return candidate.astimezone(UTC)


def _has_sync_method(candidate: object, name: str) -> bool:
    method = getattr(candidate, name, None)
    return callable(method) and not inspect.iscoroutinefunction(method)


def _is_async_callable(candidate: object) -> bool:
    call_method = inspect.getattr_static(type(candidate), "__call__", None)
    return inspect.iscoroutinefunction(candidate) or inspect.iscoroutinefunction(call_method)


__all__ = [
    "LOCAL_GUEST_DISCLOSURE_COMMITMENT_PURPOSE",
    "LOCAL_GUEST_DISCLOSURE_PRESENTATION_PREFIX",
    "SqlLocalGuestDisclosurePresentationWriter",
    "local_guest_disclosure_authority_commitment",
    "local_guest_disclosure_commitment_payload",
    "local_guest_disclosure_event_type",
    "local_guest_disclosure_source_device_id",
    "local_guest_disclosure_source_fingerprint",
]
