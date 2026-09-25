from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import cast
from uuid import UUID

from tuntun_core.domain.profile import Modality, ProfileClass
from tuntun_core.services.identity.enrolled_face_templates import (
    MAX_ENROLLED_FACE_TEMPLATES,
    EnrolledFaceTemplateDataInvalid,
    EnrolledFaceTemplateProjection,
    EnrolledFaceTemplatesDenied,
)
from tuntun_core.services.identity.face_enrollment import FaceTemplateCiphertext
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
from tuntun_core.services.transactions.protocols import (
    AsyncUnitOfWorkProtocol,
    UnitOfWorkProtocol,
)

_SELECT = """
SELECT
  subject.household_id,
  template.id,
  template.enrollment_session_id,
  template.subject_id,
  CASE WHEN typeof(template.ciphertext)='blob'
             AND length(template.ciphertext) BETWEEN 17 AND 65552
       THEN template.ciphertext ELSE NULL END,
  typeof(template.ciphertext), length(template.ciphertext),
  CASE WHEN typeof(template.nonce)='blob' AND length(template.nonce)=24
       THEN template.nonce ELSE NULL END,
  typeof(template.nonce), length(template.nonce),
  CASE WHEN typeof(template.wrapped_dek)='blob' AND length(template.wrapped_dek)=48
       THEN template.wrapped_dek ELSE NULL END,
  typeof(template.wrapped_dek), length(template.wrapped_dek),
  CASE WHEN typeof(template.root_key_id)='text'
             AND length(CAST(template.root_key_id AS BLOB)) BETWEEN 1 AND 128
       THEN template.root_key_id ELSE NULL END,
  typeof(template.root_key_id), length(CAST(template.root_key_id AS BLOB)),
  subject.version, subject.authority_generation, subject.profile_class,
  subject.guardian_id, subject.guardian_generation,
  template.consent_receipt_id, template.created_at, template.expires_at,
  enrollment.created_at, enrollment.closed_at, enrollment.state,
  enrollment.modality, enrollment.consent_receipt_id,
  enrollment.synthetic_template_id
FROM biometric_templates AS template
JOIN subjects AS subject ON subject.id=template.subject_id
JOIN enrollment_sessions AS enrollment ON enrollment.id=template.enrollment_session_id
WHERE subject.household_id=?
  AND template.model_version=?
  AND (? IS NULL OR template.subject_id=?)
  AND template.modality='face'
  AND template.revoked_at IS NULL
  AND template.created_at<=?
  AND (template.expires_at IS NULL OR template.expires_at>?)
  AND enrollment.state='approved'
  AND enrollment.modality='face'
  AND enrollment.subject_id=template.subject_id
  AND enrollment.consent_receipt_id=template.consent_receipt_id
  AND enrollment.synthetic_template_id=template.id
  AND enrollment.closed_at IS NOT NULL
  AND enrollment.created_at<=enrollment.closed_at
  AND enrollment.closed_at<=?
  AND (
    subject.profile_class NOT IN ('k2','n1')
    OR (template.expires_at IS NOT NULL AND template.expires_at>?)
  )
ORDER BY template.id
LIMIT 65
"""
ScalarRow = tuple[object, ...]


class EnrolledFaceTemplateRepositoryFacadeFactory:
    def bind(self, uow: object) -> SqlEnrolledFaceTemplateRepository:
        if not callable(getattr(uow, "run_sync", None)):
            raise TypeError("enrolled face templates require async unit of work")
        return SqlEnrolledFaceTemplateRepository(cast(AsyncUnitOfWorkProtocol, uow))


def enrolled_face_template_repository_facades() -> Mapping[
    str, EnrolledFaceTemplateRepositoryFacadeFactory
]:
    return {"enrolled_face_templates": EnrolledFaceTemplateRepositoryFacadeFactory()}


class SqlEnrolledFaceTemplateRepository:
    def __init__(self, uow: AsyncUnitOfWorkProtocol) -> None:
        self._uow = uow

    async def list_for_scope(
        self,
        household_id: UUID,
        model_version: str,
        subject_id: UUID | None,
        now: datetime,
    ) -> tuple[EnrolledFaceTemplateProjection, ...]:
        timestamp = utc_storage(now)
        subject = None if subject_id is None else str(subject_id)
        rows = await self._uow.run_sync(
            lambda tx: _select_rows(
                tx,
                str(household_id),
                model_version,
                subject,
                timestamp,
            )
        )
        if len(rows) > MAX_ENROLLED_FACE_TEMPLATES:
            raise EnrolledFaceTemplatesDenied("enrolled_face_templates_limit_exceeded")
        try:
            return tuple(_projection(row) for row in rows)
        except (TypeError, ValueError) as exc:
            raise EnrolledFaceTemplateDataInvalid(
                "enrolled_face_template_selected_metadata_invalid"
            ) from exc


def _select_rows(
    transaction: UnitOfWorkProtocol,
    household_id: str,
    model_version: str,
    subject_id: str | None,
    now: str,
) -> tuple[ScalarRow, ...]:
    rows = transaction.exec_driver_sql(
        _SELECT,
        (
            household_id,
            model_version,
            subject_id,
            subject_id,
            now,
            now,
            now,
            now,
        ),
    ).fetchall()
    return tuple(tuple(row) for row in rows)


def _projection(row: ScalarRow) -> EnrolledFaceTemplateProjection:
    if len(row) != 30:
        raise ValueError("enrolled_face_template_row_invalid")
    _require_blob_metadata(row[4], row[5], row[6], minimum=17, maximum=65_552)
    _require_blob_metadata(row[7], row[8], row[9], minimum=24, maximum=24)
    _require_blob_metadata(row[10], row[11], row[12], minimum=48, maximum=48)
    root_key_id = _exact_str(row[13], "root key id")
    if row[14] != "text" or type(row[15]) is not int or not 1 <= row[15] <= 128:
        raise ValueError("enrolled_face_template_root_key_invalid")
    encrypted = FaceTemplateCiphertext(
        ciphertext=cast(bytes, row[4]),
        nonce_envelope=cast(bytes, row[7]),
        wrapped_dek=cast(bytes, row[10]),
        root_key_id=root_key_id,
    )
    profile_version = _positive_int(row[16], "profile version")
    authority_generation = _positive_int(row[17], "profile authority generation")
    try:
        profile_class = ProfileClass(_exact_str(row[18], "profile class"))
        modality = Modality(_exact_str(row[27], "enrollment modality"))
    except ValueError as exc:
        raise ValueError("enrolled_face_template_row_invalid") from exc
    guardian_id = _optional_uuid(row[19], "guardian id")
    guardian_generation = _nonnegative_int(row[20], "guardian generation")
    if profile_class in {ProfileClass.K2, ProfileClass.N1}:
        if guardian_id is None or guardian_generation < 1 or row[23] is None:
            raise ValueError("enrolled_face_template_child_authority_invalid")
    elif guardian_id is not None or guardian_generation != 0:
        raise ValueError("enrolled_face_template_adult_authority_invalid")
    template_id = _uuid(row[1], "template id")
    enrollment_id = _uuid(row[2], "enrollment id")
    subject_id = _uuid(row[3], "subject id")
    template_consent_id = _uuid(row[21], "template consent id")
    enrollment_consent_id = _uuid(row[28], "enrollment consent id")
    synthetic_template_id = _uuid(row[29], "synthetic template id")
    template_created_at = _time(row[22], "template created at")
    template_expires_at = _optional_time(row[23], "template expires at")
    enrollment_created_at = _time(row[24], "enrollment created at")
    enrollment_closed_at = _time(row[25], "enrollment closed at")
    enrollment_state = _exact_str(row[26], "enrollment state")
    if (
        enrollment_state != "approved"
        or modality is not Modality.FACE
        or template_consent_id != enrollment_consent_id
        or template_id != synthetic_template_id
        or template_created_at > enrollment_closed_at
        or enrollment_created_at > enrollment_closed_at
    ):
        raise ValueError("enrolled_face_template_linkage_invalid")
    return EnrolledFaceTemplateProjection(
        household_id=_uuid(row[0], "household id"),
        template_id=template_id,
        enrollment_session_id=enrollment_id,
        subject_id=subject_id,
        encrypted=encrypted,
        profile_version=profile_version,
        profile_authority_generation=authority_generation,
        profile_class=profile_class,
        guardian_id=guardian_id,
        guardian_generation=guardian_generation,
        template_consent_receipt_id=template_consent_id,
        template_created_at=template_created_at,
        template_expires_at=template_expires_at,
        enrollment_created_at=enrollment_created_at,
        enrollment_closed_at=enrollment_closed_at,
        enrollment_state=enrollment_state,
        enrollment_modality=modality,
        enrollment_consent_receipt_id=enrollment_consent_id,
        enrollment_synthetic_template_id=synthetic_template_id,
    )


def _require_blob_metadata(
    value: object,
    storage_type: object,
    length: object,
    *,
    minimum: int,
    maximum: int,
) -> None:
    if (
        type(value) is not bytes
        or storage_type != "blob"
        or type(length) is not int
        or not minimum <= length <= maximum
        or len(value) != length
    ):
        raise ValueError("enrolled_face_template_envelope_invalid")


def _exact_str(value: object, label: str) -> str:
    if type(value) is not str:
        raise TypeError(f"enrolled face template {label} must be exact string")
    return value


def _uuid(value: object, label: str) -> UUID:
    text = _exact_str(value, label)
    try:
        parsed = UUID(text)
    except ValueError as exc:
        raise ValueError(f"enrolled face template {label} invalid") from exc
    if str(parsed) != text:
        raise ValueError(f"enrolled face template {label} noncanonical")
    return parsed


def _optional_uuid(value: object, label: str) -> UUID | None:
    return None if value is None else _uuid(value, label)


def _time(value: object, label: str) -> datetime:
    return parse_utc_storage(_exact_str(value, label))


def _optional_time(value: object, label: str) -> datetime | None:
    return None if value is None else _time(value, label)


def _positive_int(value: object, label: str) -> int:
    if type(value) is not int or value < 1:
        raise ValueError(f"enrolled face template {label} invalid")
    return value


def _nonnegative_int(value: object, label: str) -> int:
    if type(value) is not int or value < 0:
        raise ValueError(f"enrolled face template {label} invalid")
    return value
