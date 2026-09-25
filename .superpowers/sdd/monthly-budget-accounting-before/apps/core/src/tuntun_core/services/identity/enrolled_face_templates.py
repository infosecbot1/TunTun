from __future__ import annotations

from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Protocol
from uuid import UUID

from tuntun_core.domain.profile import (
    ConsentPurpose,
    ConsentReceipt,
    Modality,
    Profile,
    ProfileClass,
)
from tuntun_core.services.identity.consent import ConsentDenied
from tuntun_core.services.identity.face_enrollment import FaceTemplateCiphertext

MAX_ENROLLED_FACE_TEMPLATES = 64
SNAPSHOT_SECONDS = 10


class EnrolledFaceTemplatesDenied(PermissionError):
    pass


class EnrolledFaceTemplateDataInvalid(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class EnrolledFaceTemplateProjection:
    household_id: UUID
    template_id: UUID
    enrollment_session_id: UUID
    subject_id: UUID
    encrypted: FaceTemplateCiphertext
    profile_version: int
    profile_authority_generation: int
    profile_class: ProfileClass
    guardian_id: UUID | None
    guardian_generation: int
    template_consent_receipt_id: UUID
    template_created_at: datetime
    template_expires_at: datetime | None
    enrollment_created_at: datetime
    enrollment_closed_at: datetime
    enrollment_state: str
    enrollment_modality: Modality
    enrollment_consent_receipt_id: UUID
    enrollment_synthetic_template_id: UUID


@dataclass(frozen=True, slots=True)
class EnrolledFaceTemplate:
    template_id: UUID
    enrollment_session_id: UUID
    subject_id: UUID
    encrypted: FaceTemplateCiphertext
    profile_version: int
    profile_authority_generation: int
    profile_class: ProfileClass
    guardian_id: UUID | None
    guardian_generation: int
    consent: ConsentReceipt
    template_created_at: datetime
    template_expires_at: datetime | None
    enrollment_created_at: datetime
    enrollment_closed_at: datetime
    enrollment_state: str
    enrollment_modality: Modality
    enrollment_consent_receipt_id: UUID
    enrollment_synthetic_template_id: UUID


@dataclass(frozen=True, slots=True)
class EnrolledFaceTemplateSnapshot:
    household_id: UUID
    model_version: str
    subject_id: UUID | None
    observed_at: datetime
    expires_at: datetime
    templates: tuple[EnrolledFaceTemplate, ...]


class EnrolledFaceTemplateRepositoryPort(Protocol):
    async def list_for_scope(
        self,
        household_id: UUID,
        model_version: str,
        subject_id: UUID | None,
        now: datetime,
    ) -> tuple[EnrolledFaceTemplateProjection, ...]: ...


class ProfileRepositoryPort(Protocol):
    async def get_scoped(self, household_id: UUID, subject_id: UUID) -> Profile: ...

    async def require_current_owner_guardian_generation(
        self,
        household_id: UUID,
        guardian_id: UUID,
        now: datetime,
    ) -> int: ...


class EnrolledFaceTemplateUnitOfWorkPort(Protocol):
    enrolled_face_templates: EnrolledFaceTemplateRepositoryPort
    profiles: ProfileRepositoryPort

    async def rollback(self) -> None: ...


class AsyncUnitOfWorkFactory(Protocol):
    def __call__(self) -> AbstractAsyncContextManager[EnrolledFaceTemplateUnitOfWorkPort]: ...


class ConsentReadPort(Protocol):
    async def require_current_in_uow(
        self,
        uow: object,
        subject_id: UUID,
        purpose: ConsentPurpose,
        now: datetime,
    ) -> ConsentReceipt: ...


class ClockPort(Protocol):
    def now(self) -> datetime: ...


class EnrolledFaceTemplateReader:
    def __init__(
        self,
        async_uow_factory: AsyncUnitOfWorkFactory,
        consents: ConsentReadPort,
        clock: ClockPort,
    ) -> None:
        self._uow_factory = async_uow_factory
        self._consents = consents
        self._clock = clock

    async def snapshot(
        self,
        *,
        household_id: UUID,
        model_version: str,
        subject_id: UUID | None = None,
    ) -> EnrolledFaceTemplateSnapshot:
        _require_scope(household_id, model_version, subject_id)
        async with self._uow_factory() as uow:
            now = _trusted_now(self._clock)
            templates = await self._authorized_templates(
                uow,
                household_id=household_id,
                model_version=model_version,
                subject_id=subject_id,
                now=now,
            )
            await uow.rollback()
        expiry_candidates = [now + timedelta(seconds=SNAPSHOT_SECONDS)]
        for template in templates:
            if template.template_expires_at is not None:
                expiry_candidates.append(template.template_expires_at)
            if template.consent.expires_at is not None:
                expiry_candidates.append(template.consent.expires_at)
        return EnrolledFaceTemplateSnapshot(
            household_id=household_id,
            model_version=model_version,
            subject_id=subject_id,
            observed_at=now,
            expires_at=min(expiry_candidates),
            templates=templates,
        )

    async def revalidate(
        self,
        snapshot: EnrolledFaceTemplateSnapshot,
    ) -> EnrolledFaceTemplateSnapshot:
        original = _validated_snapshot(snapshot)
        async with self._uow_factory() as uow:
            now = _trusted_now(self._clock)
            if now < original.observed_at or now >= original.expires_at:
                raise EnrolledFaceTemplatesDenied("enrolled_face_templates_snapshot_expired")
            templates = await self._authorized_templates(
                uow,
                household_id=original.household_id,
                model_version=original.model_version,
                subject_id=original.subject_id,
                now=now,
            )
            if templates != original.templates:
                raise EnrolledFaceTemplatesDenied("enrolled_face_templates_changed")
            await uow.rollback()
        return original

    async def _authorized_templates(
        self,
        uow: EnrolledFaceTemplateUnitOfWorkPort,
        *,
        household_id: UUID,
        model_version: str,
        subject_id: UUID | None,
        now: datetime,
    ) -> tuple[EnrolledFaceTemplate, ...]:
        try:
            projections = await uow.enrolled_face_templates.list_for_scope(
                household_id,
                model_version,
                subject_id,
                now,
            )
            if len(projections) > MAX_ENROLLED_FACE_TEMPLATES:
                raise EnrolledFaceTemplatesDenied("enrolled_face_templates_limit_exceeded")
            authorized: list[EnrolledFaceTemplate] = []
            profiles: dict[UUID, Profile] = {}
            receipts: dict[UUID, ConsentReceipt] = {}
            for projection in projections:
                if type(projection) is not EnrolledFaceTemplateProjection:
                    raise EnrolledFaceTemplatesDenied("enrolled_face_templates_projection_invalid")
                profile = profiles.get(projection.subject_id)
                if profile is None:
                    try:
                        profile = await uow.profiles.get_scoped(
                            household_id,
                            projection.subject_id,
                        )
                    except KeyError as exc:
                        raise EnrolledFaceTemplatesDenied(
                            "enrolled_face_templates_profile_invalid"
                        ) from exc
                    if type(profile) is not Profile:
                        raise EnrolledFaceTemplatesDenied("enrolled_face_templates_profile_invalid")
                    profiles[projection.subject_id] = profile
                receipt = receipts.get(projection.subject_id)
                if receipt is None:
                    try:
                        receipt = await self._consents.require_current_in_uow(
                            uow,
                            projection.subject_id,
                            ConsentPurpose.FACE,
                            now,
                        )
                    except ConsentDenied as exc:
                        raise EnrolledFaceTemplatesDenied(
                            "enrolled_face_templates_consent_invalid"
                        ) from exc
                    if type(receipt) is not ConsentReceipt:
                        raise EnrolledFaceTemplatesDenied("enrolled_face_templates_consent_invalid")
                    receipts[projection.subject_id] = receipt
                _require_authorization(projection, profile, receipt, now)
                if projection.profile_class in {ProfileClass.K2, ProfileClass.N1}:
                    guardian_id = projection.guardian_id
                    if guardian_id is None:
                        raise EnrolledFaceTemplatesDenied(
                            "enrolled_face_templates_guardian_changed"
                        )
                    try:
                        generation = await uow.profiles.require_current_owner_guardian_generation(
                            household_id,
                            guardian_id,
                            now,
                        )
                    except PermissionError as exc:
                        raise EnrolledFaceTemplatesDenied(
                            "enrolled_face_templates_guardian_changed"
                        ) from exc
                    if generation != projection.guardian_generation:
                        raise EnrolledFaceTemplatesDenied(
                            "enrolled_face_templates_guardian_changed"
                        )
                authorized.append(_authorized_template(projection, receipt))
        except EnrolledFaceTemplateDataInvalid as exc:
            raise EnrolledFaceTemplatesDenied("enrolled_face_templates_data_invalid") from exc
        result = tuple(authorized)
        if len({item.template_id for item in result}) != len(result):
            raise EnrolledFaceTemplatesDenied("enrolled_face_templates_duplicate")
        if result != tuple(sorted(result, key=lambda item: item.template_id.int)):
            raise EnrolledFaceTemplatesDenied("enrolled_face_templates_order_invalid")
        return result


def _require_scope(
    household_id: object,
    model_version: object,
    subject_id: object,
) -> None:
    if type(household_id) is not UUID:
        raise EnrolledFaceTemplatesDenied("enrolled_face_templates_scope_invalid")
    if type(subject_id) is not UUID and subject_id is not None:
        raise EnrolledFaceTemplatesDenied("enrolled_face_templates_scope_invalid")
    if type(model_version) is not str or not 1 <= len(model_version) <= 128:
        raise EnrolledFaceTemplatesDenied("enrolled_face_templates_model_invalid")


def _trusted_now(clock: ClockPort) -> datetime:
    now = clock.now()
    if type(now) is not datetime or now.tzinfo is None or now.utcoffset() is None:
        raise EnrolledFaceTemplatesDenied("enrolled_face_templates_time_invalid")
    return now.astimezone(UTC)


def _validated_snapshot(value: object) -> EnrolledFaceTemplateSnapshot:
    if type(value) is not EnrolledFaceTemplateSnapshot:
        raise EnrolledFaceTemplatesDenied("enrolled_face_templates_snapshot_invalid")
    snapshot = value
    try:
        household_id = snapshot.household_id
        model_version = snapshot.model_version
        subject_id = snapshot.subject_id
        observed_value = snapshot.observed_at
        expires_value = snapshot.expires_at
        template_values = snapshot.templates
    except (AttributeError, TypeError) as exc:
        raise EnrolledFaceTemplatesDenied("enrolled_face_templates_snapshot_invalid") from exc
    _require_scope(household_id, model_version, subject_id)
    observed_at = _exact_time(observed_value)
    expires_at = _exact_time(expires_value)
    if (
        expires_at <= observed_at
        or type(template_values) is not tuple
        or any(type(item) is not EnrolledFaceTemplate for item in template_values)
        or len(template_values) > MAX_ENROLLED_FACE_TEMPLATES
    ):
        raise EnrolledFaceTemplatesDenied("enrolled_face_templates_snapshot_invalid")
    templates = tuple(_validated_template(item) for item in template_values)
    if (
        len({item.template_id for item in templates}) != len(templates)
        or templates != tuple(sorted(templates, key=lambda item: item.template_id.int))
        or any(item.consent.household_id != household_id for item in templates)
        or (subject_id is not None and any(item.subject_id != subject_id for item in templates))
        or any(
            item.template_created_at > observed_at
            or item.enrollment_closed_at > observed_at
            or (item.template_expires_at is not None and item.template_expires_at <= observed_at)
            or item.consent.created_at > observed_at
            or (item.consent.expires_at is not None and item.consent.expires_at <= observed_at)
            for item in templates
        )
    ):
        raise EnrolledFaceTemplatesDenied("enrolled_face_templates_snapshot_invalid")
    deadline_candidates = [observed_at + timedelta(seconds=SNAPSHOT_SECONDS)]
    for item in templates:
        if item.template_expires_at is not None:
            deadline_candidates.append(item.template_expires_at)
        if item.consent.expires_at is not None:
            deadline_candidates.append(item.consent.expires_at)
    if expires_at != min(deadline_candidates):
        raise EnrolledFaceTemplatesDenied("enrolled_face_templates_snapshot_invalid")
    return EnrolledFaceTemplateSnapshot(
        household_id=household_id,
        model_version=model_version,
        subject_id=subject_id,
        observed_at=observed_at,
        expires_at=expires_at,
        templates=templates,
    )


def _validated_template(value: EnrolledFaceTemplate) -> EnrolledFaceTemplate:
    try:
        if (
            type(value.template_id) is not UUID
            or type(value.enrollment_session_id) is not UUID
            or type(value.subject_id) is not UUID
            or type(value.encrypted) is not FaceTemplateCiphertext
            or type(value.profile_version) is not int
            or value.profile_version < 1
            or type(value.profile_authority_generation) is not int
            or value.profile_authority_generation < 1
            or type(value.profile_class) is not ProfileClass
            or type(value.guardian_id) is not UUID
            and value.guardian_id is not None
            or type(value.guardian_generation) is not int
            or value.guardian_generation < 0
            or type(value.enrollment_state) is not str
            or value.enrollment_state != "approved"
            or type(value.enrollment_modality) is not Modality
            or value.enrollment_modality is not Modality.FACE
            or type(value.enrollment_consent_receipt_id) is not UUID
            or type(value.enrollment_synthetic_template_id) is not UUID
            or type(value.consent) is not ConsentReceipt
        ):
            raise ValueError("enrolled face template fields invalid")
        if value.profile_class in {ProfileClass.K2, ProfileClass.N1}:
            if (
                value.guardian_id is None
                or value.guardian_generation < 1
                or value.template_expires_at is None
            ):
                raise ValueError("enrolled child face template authority invalid")
        elif (
            value.profile_class not in {ProfileClass.OWNER, ProfileClass.ADULT}
            or value.guardian_id is not None
            or value.guardian_generation != 0
        ):
            raise ValueError("enrolled adult face template authority invalid")
        encrypted = FaceTemplateCiphertext(
            ciphertext=value.encrypted.ciphertext,
            nonce_envelope=value.encrypted.nonce_envelope,
            wrapped_dek=value.encrypted.wrapped_dek,
            root_key_id=value.encrypted.root_key_id,
        )
        consent = ConsentReceipt(
            id=value.consent.id,
            household_id=value.consent.household_id,
            subject_id=value.consent.subject_id,
            actor_id=value.consent.actor_id,
            guardian_id=value.consent.guardian_id,
            guardian_generation=value.consent.guardian_generation,
            purpose=value.consent.purpose,
            granted=value.consent.granted,
            policy_version=value.consent.policy_version,
            disclosure_version=value.consent.disclosure_version,
            commitment_key_id=value.consent.commitment_key_id,
            receipt_hmac=value.consent.receipt_hmac,
            created_at=value.consent.created_at,
            expires_at=value.consent.expires_at,
        )
        template_created_at = _exact_time(value.template_created_at)
        template_expires_at = (
            None if value.template_expires_at is None else _exact_time(value.template_expires_at)
        )
        enrollment_created_at = _exact_time(value.enrollment_created_at)
        enrollment_closed_at = _exact_time(value.enrollment_closed_at)
        if (
            value.template_id != value.enrollment_synthetic_template_id
            or consent.id != value.enrollment_consent_receipt_id
            or consent.subject_id != value.subject_id
            or consent.purpose is not ConsentPurpose.FACE
            or consent.granted is not True
            or template_created_at > enrollment_closed_at
            or enrollment_created_at > enrollment_closed_at
        ):
            raise ValueError("enrolled face template linkage invalid")
        return EnrolledFaceTemplate(
            template_id=value.template_id,
            enrollment_session_id=value.enrollment_session_id,
            subject_id=value.subject_id,
            encrypted=encrypted,
            profile_version=value.profile_version,
            profile_authority_generation=value.profile_authority_generation,
            profile_class=value.profile_class,
            guardian_id=value.guardian_id,
            guardian_generation=value.guardian_generation,
            consent=consent,
            template_created_at=template_created_at,
            template_expires_at=template_expires_at,
            enrollment_created_at=enrollment_created_at,
            enrollment_closed_at=enrollment_closed_at,
            enrollment_state=value.enrollment_state,
            enrollment_modality=value.enrollment_modality,
            enrollment_consent_receipt_id=value.enrollment_consent_receipt_id,
            enrollment_synthetic_template_id=value.enrollment_synthetic_template_id,
        )
    except (AttributeError, TypeError, ValueError) as exc:
        raise EnrolledFaceTemplatesDenied("enrolled_face_templates_snapshot_invalid") from exc


def _require_authorization(
    projection: EnrolledFaceTemplateProjection,
    profile: Profile,
    receipt: ConsentReceipt,
    now: datetime,
) -> None:
    required = (
        profile.id == projection.subject_id
        and profile.household_id == projection.household_id
        and profile.version == projection.profile_version
        and profile.authority_generation == projection.profile_authority_generation
        and profile.profile_class is projection.profile_class
        and profile.guardian_id == projection.guardian_id
        and profile.guardian_generation == projection.guardian_generation
        and profile.active is True
        and profile.revoked_at is None
        and receipt.id == projection.template_consent_receipt_id
        and receipt.id == projection.enrollment_consent_receipt_id
        and receipt.household_id == projection.household_id
        and receipt.subject_id == projection.subject_id
        and receipt.purpose is ConsentPurpose.FACE
        and receipt.granted is True
        and receipt.created_at <= now
        and (receipt.expires_at is None or receipt.expires_at > now)
        and receipt.id in profile.current_consent_receipt_ids
    )
    if not required:
        raise EnrolledFaceTemplatesDenied("enrolled_face_templates_authority_changed")


def _authorized_template(
    projection: EnrolledFaceTemplateProjection,
    receipt: ConsentReceipt,
) -> EnrolledFaceTemplate:
    return EnrolledFaceTemplate(
        template_id=projection.template_id,
        enrollment_session_id=projection.enrollment_session_id,
        subject_id=projection.subject_id,
        encrypted=projection.encrypted,
        profile_version=projection.profile_version,
        profile_authority_generation=projection.profile_authority_generation,
        profile_class=projection.profile_class,
        guardian_id=projection.guardian_id,
        guardian_generation=projection.guardian_generation,
        consent=receipt,
        template_created_at=projection.template_created_at,
        template_expires_at=projection.template_expires_at,
        enrollment_created_at=projection.enrollment_created_at,
        enrollment_closed_at=projection.enrollment_closed_at,
        enrollment_state=projection.enrollment_state,
        enrollment_modality=projection.enrollment_modality,
        enrollment_consent_receipt_id=projection.enrollment_consent_receipt_id,
        enrollment_synthetic_template_id=projection.enrollment_synthetic_template_id,
    )


def _exact_time(value: object) -> datetime:
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() is None:
        raise EnrolledFaceTemplatesDenied("enrolled_face_templates_snapshot_invalid")
    return value.astimezone(UTC)
