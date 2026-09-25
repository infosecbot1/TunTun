"""Private, detached metadata snapshots; no profile or biometric payload readers."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import cast
from uuid import UUID

from tuntun_core.api.identity_memory_dtos import IdentityEnrollmentModality, IdentityEnrollmentState
from tuntun_core.api.profile_consent_dtos import ProfileFilter
from tuntun_core.domain.profile import ProfileClass
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol

from .owner_profile_cursor import ProfilePageBoundary

_PROFILE_COLUMNS = (
    "id,household_id,profile_class,active,version,encrypted_display_label,"
    "created_at,updated_at,revoked_at"
)
_ENROLLMENT_QUERY = """
SELECT
  e.id, e.subject_id, e.modality, e.state, e.consent_receipt_id,
  e.synthetic_template_id, e.reenrollment_days,
  e.created_at, e.expires_at, e.closed_at,
  s.household_id, s.profile_class, s.active AS subject_active,
  s.revoked_at AS subject_revoked_at,
  t.id AS template_id, t.created_at AS template_created_at,
  t.expires_at AS template_expires_at, t.revoked_at AS template_revoked_at,
  EXISTS (
    SELECT 1 FROM biometric_templates AS candidate
    WHERE candidate.id = e.synthetic_template_id
  ) AS expected_template_exists,
  EXISTS (
    SELECT 1 FROM biometric_templates AS candidate
    WHERE candidate.enrollment_session_id = e.id
      AND (e.synthetic_template_id IS NULL
        OR candidate.id != e.synthetic_template_id
        OR candidate.subject_id != e.subject_id
        OR candidate.modality != e.modality
        OR candidate.consent_receipt_id != e.consent_receipt_id)
  ) AS has_conflicting_template
FROM enrollment_sessions AS e
JOIN subjects AS s ON s.id = e.subject_id
LEFT JOIN biometric_templates AS t
  ON t.id = e.synthetic_template_id
 AND t.enrollment_session_id = e.id
 AND t.subject_id = e.subject_id
 AND t.modality = e.modality
 AND t.consent_receipt_id = e.consent_receipt_id
WHERE s.household_id = ? AND e.id = ?
"""


def _uuid(value: object) -> UUID:
    if type(value) is not str:
        raise ValueError("noncanonical UUID")
    result = UUID(value)
    if str(result) != value:
        raise ValueError("noncanonical UUID")
    return result


def _nullable_uuid(value: object) -> UUID | None:
    return None if value is None else _uuid(value)


def _time(value: object) -> datetime:
    if type(value) is not str:
        raise ValueError("noncanonical timestamp")
    return parse_utc_storage(value)


def _nullable_time(value: object) -> datetime | None:
    return None if value is None else _time(value)


def _integer(value: object, minimum: int, maximum: int | None = None) -> int:
    if type(value) is not int or value < minimum or (maximum is not None and value > maximum):
        raise ValueError("invalid metadata integer")
    return value


def _class(value: object) -> str:
    if type(value) is not str:
        raise ValueError("invalid profile class")
    result = ProfileClass(value)
    if result is ProfileClass.GUEST:
        raise ValueError("guest is not stored")
    return result.value


@dataclass(frozen=True, slots=True)
class ProfileSnapshot:
    subject_id: UUID
    household_id: UUID
    profile_class: str
    active: bool
    version: int
    encrypted_display_label: bytes
    created_at: datetime
    updated_at: datetime
    revoked_at: datetime | None


# A 101-row page exceeds the UoW's retained caller-record bound. Carry already
# validated immutable field tuples across the worker boundary instead; no caller
# record class or SQL row is retained, and every selected row is still checked.
type ProfileSnapshotData = tuple[
    UUID, UUID, str, bool, int, bytes, datetime, datetime, datetime | None
]


def _profile_snapshot(row: Mapping[str, object], household_id: UUID) -> ProfileSnapshot:
    label = row["encrypted_display_label"]
    if type(label) is not bytes or not 28 <= len(label) <= 1024:
        raise ValueError("invalid label envelope bounds")
    result = ProfileSnapshot(
        _uuid(row["id"]),
        _uuid(row["household_id"]),
        _class(row["profile_class"]),
        bool(_integer(row["active"], 0, 1)),
        _integer(row["version"], 1),
        label,
        _time(row["created_at"]),
        _time(row["updated_at"]),
        _nullable_time(row["revoked_at"]),
    )
    if result.household_id != household_id or result.updated_at < result.created_at:
        raise ValueError("invalid profile metadata scope or time")
    if result.revoked_at is not None and result.revoked_at < result.created_at:
        raise ValueError("invalid profile revocation time")
    return result


def select_profile(tx: UnitOfWorkProtocol, household_id: UUID, subject_id: UUID) -> ProfileSnapshot:
    row = (
        tx.exec_driver_sql(
            f"SELECT {_PROFILE_COLUMNS} FROM subjects WHERE household_id=? AND id=?",
            (str(household_id), str(subject_id)),
        )
        .mappings()
        .one_or_none()
    )
    if row is None:
        raise ValueError("missing scoped profile")
    snapshot = _profile_snapshot(cast(Mapping[str, object], row), household_id)
    if snapshot.subject_id != subject_id:
        raise ValueError("profile identity mismatch")
    return snapshot


def select_profiles(
    tx: UnitOfWorkProtocol,
    household_id: UUID,
    filters: ProfileFilter,
    boundary: ProfilePageBoundary | None,
) -> tuple[ProfileSnapshotData, ...]:
    predicates = ["household_id=?"]
    parameters: list[object] = [str(household_id)]
    if filters.profile_class is not None:
        predicates.append("profile_class=?")
        parameters.append(filters.profile_class.value)
    if filters.active is not None:
        predicates.append("active=?")
        parameters.append(int(filters.active))
    previous = None
    if boundary is not None:
        predicates.append("(created_at>? OR (created_at=? AND id>?))")
        text = utc_storage(boundary.created_at)
        parameters.extend((text, text, str(boundary.subject_id)))
        previous = (boundary.created_at, str(boundary.subject_id))
    parameters.append(filters.limit + 1)
    rows = (
        tx.exec_driver_sql(
            f"SELECT {_PROFILE_COLUMNS} FROM subjects WHERE {' AND '.join(predicates)} "
            "ORDER BY created_at ASC,id ASC LIMIT ?",
            tuple(parameters),
        )
        .mappings()
        .all()
    )
    snapshots = tuple(
        _profile_snapshot(cast(Mapping[str, object], row), household_id) for row in rows
    )
    if len(snapshots) > filters.limit + 1:
        raise ValueError("profile page overflow")
    for row in snapshots:
        position = (row.created_at, str(row.subject_id))
        if previous is not None and position <= previous:
            raise ValueError("profile page order mismatch")
        if filters.profile_class is not None and row.profile_class != filters.profile_class.value:
            raise ValueError("profile class filter mismatch")
        if filters.active is not None and row.active is not filters.active:
            raise ValueError("profile active filter mismatch")
        previous = position
    return tuple(
        (
            row.subject_id,
            row.household_id,
            row.profile_class,
            row.active,
            row.version,
            row.encrypted_display_label,
            row.created_at,
            row.updated_at,
            row.revoked_at,
        )
        for row in snapshots
    )


def select_owner_search_profiles(
    tx: UnitOfWorkProtocol, household_id: UUID
) -> tuple[ProfileSnapshotData, ...]:
    """Read the bounded active corpus without public page truncation."""
    if type(household_id) is not UUID:
        raise TypeError("search household must be exact UUID")
    cursor = tx.exec_driver_sql(
        f"SELECT {_PROFILE_COLUMNS} FROM subjects WHERE household_id=? AND active=1 "
        "ORDER BY id ASC LIMIT 17",
        (str(household_id),),
    )
    try:
        snapshots = tuple(
            _profile_snapshot(cast(Mapping[str, object], row), household_id)
            for row in cursor.mappings().all()
        )
    finally:
        cursor.close()
    previous: str | None = None
    for row in snapshots:
        position = str(row.subject_id)
        if not row.active or row.revoked_at is not None:
            raise ValueError("invalid active search profile")
        if previous is not None and position <= previous:
            raise ValueError("search profile order mismatch")
        previous = position
    if len(snapshots) > 16:
        raise ValueError("search profile corpus overflow")
    return tuple(
        (
            row.subject_id,
            row.household_id,
            row.profile_class,
            row.active,
            row.version,
            row.encrypted_display_label,
            row.created_at,
            row.updated_at,
            row.revoked_at,
        )
        for row in snapshots
    )


@dataclass(frozen=True, slots=True)
class EnrollmentSnapshot:
    enrollment_id: UUID
    subject_id: UUID
    modality: IdentityEnrollmentModality
    state: IdentityEnrollmentState
    consent_receipt_id: UUID
    synthetic_template_id: UUID | None
    reenrollment_days: int
    created_at: datetime
    expires_at: datetime
    closed_at: datetime | None
    household_id: UUID
    profile_class: str
    subject_active: bool
    subject_revoked_at: datetime | None
    template_id: UUID | None
    template_created_at: datetime | None
    template_expires_at: datetime | None
    template_revoked_at: datetime | None
    expected_template_exists: bool
    has_conflicting_template: bool


def select_enrollment(
    tx: UnitOfWorkProtocol,
    household_id: UUID,
    enrollment_id: UUID,
) -> EnrollmentSnapshot:
    row = (
        tx.exec_driver_sql(
            _ENROLLMENT_QUERY,
            (str(household_id), str(enrollment_id)),
        )
        .mappings()
        .one_or_none()
    )
    if row is None:
        raise ValueError("missing scoped enrollment")
    modality, state = row["modality"], row["state"]
    if type(modality) is not str or modality not in {"face", "voice"}:
        raise ValueError("invalid enrollment modality")
    if type(state) is not str or state not in {
        "requested",
        "capturing",
        "calibrating",
        "approved",
        "cancelled",
        "expired",
    }:
        raise ValueError("invalid enrollment state")
    snapshot = EnrollmentSnapshot(
        _uuid(row["id"]),
        _uuid(row["subject_id"]),
        cast(IdentityEnrollmentModality, modality),
        cast(IdentityEnrollmentState, state),
        _uuid(row["consent_receipt_id"]),
        _nullable_uuid(row["synthetic_template_id"]),
        _integer(row["reenrollment_days"], 30, 365),
        _time(row["created_at"]),
        _time(row["expires_at"]),
        _nullable_time(row["closed_at"]),
        _uuid(row["household_id"]),
        _class(row["profile_class"]),
        bool(_integer(row["subject_active"], 0, 1)),
        _nullable_time(row["subject_revoked_at"]),
        _nullable_uuid(row["template_id"]),
        _nullable_time(row["template_created_at"]),
        _nullable_time(row["template_expires_at"]),
        _nullable_time(row["template_revoked_at"]),
        bool(_integer(row["expected_template_exists"], 0, 1)),
        bool(_integer(row["has_conflicting_template"], 0, 1)),
    )
    if snapshot.enrollment_id != enrollment_id or snapshot.household_id != household_id:
        raise ValueError("enrollment scope mismatch")
    if snapshot.template_id is not None and (
        snapshot.template_id != snapshot.synthetic_template_id
        or snapshot.template_created_at is None
    ):
        raise ValueError("template metadata mismatch")
    return snapshot
