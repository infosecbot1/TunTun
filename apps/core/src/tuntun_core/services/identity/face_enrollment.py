from __future__ import annotations

import re
from collections import Counter
from collections.abc import Sequence
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Protocol, cast
from uuid import UUID

from tuntun_contracts.identity import IdentityEvidence
from tuntun_core.domain.profile import BiometricTemplate, ConsentPurpose, ConsentReceipt, Modality

FACE_CONSENSUS_WINDOW_SECONDS = 10
FACE_MIN_QUALITY_MICROS = 700_000
FACE_MIN_CONSENSUS = 3
FACE_MAX_AMBIGUOUS_RUNNER_UP = 2
FACE_MODEL_ID = "face-yunet-sface"
FACE_PURPOSE = "face_personalization"
MAX_FRAME_BYTES = 2_000_000
MAX_TEMPLATE_BYTES = 65_536
_ROOT_KEY_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$", flags=re.ASCII)


class BoundedFrameHandle:
    def __init__(self, buffer: bytearray, *, max_bytes: int = MAX_FRAME_BYTES) -> None:
        if type(max_bytes) is not int or max_bytes <= 0:
            raise ValueError("face_frame_bounds")
        effective_max = min(max_bytes, MAX_FRAME_BYTES)
        if type(buffer) is not bytearray or not 0 < len(buffer) <= effective_max:
            raise ValueError("face_frame_bounds")
        self._buffer = buffer
        self._cleared = False

    @property
    def cleared(self) -> bool:
        return self._cleared

    def view(self) -> memoryview:
        return memoryview(self._buffer)

    def clear(self) -> None:
        if self._cleared:
            return
        self._buffer[:] = b"\x00" * len(self._buffer)
        self._cleared = True


@dataclass(frozen=True, slots=True)
class FaceCalibrationReport:
    activation: str
    comparison_count: int
    false_personalizations: int | None
    accepted_quality_genuine_rate: float | None
    printed_face_attacks_accepted: int | None
    screen_face_attacks_accepted: int | None
    injected_frame_attacks_accepted: int | None
    contains_raw_media: bool

    def __post_init__(self) -> None:
        if self.activation not in {"blocked_owner_acceptance", "accepted"}:
            raise ValueError("face_calibration_report_invalid")
        if type(self.comparison_count) is not int or self.comparison_count < 0:
            raise ValueError("face_calibration_report_invalid")
        if type(self.contains_raw_media) is not bool:
            raise ValueError("face_calibration_report_invalid")
        for value in (
            self.false_personalizations,
            self.printed_face_attacks_accepted,
            self.screen_face_attacks_accepted,
            self.injected_frame_attacks_accepted,
        ):
            if value is not None and (type(value) is not int or value < 0):
                raise ValueError("face_calibration_report_invalid")
        if self.accepted_quality_genuine_rate is not None and (
            type(self.accepted_quality_genuine_rate) is not float
            or not 0.0 <= self.accepted_quality_genuine_rate <= 1.0
        ):
            raise ValueError("face_calibration_report_invalid")

    @classmethod
    def blocked_unaccepted(cls) -> FaceCalibrationReport:
        return cls(
            activation="blocked_owner_acceptance",
            comparison_count=0,
            false_personalizations=None,
            accepted_quality_genuine_rate=None,
            printed_face_attacks_accepted=None,
            screen_face_attacks_accepted=None,
            injected_frame_attacks_accepted=None,
            contains_raw_media=False,
        )

    @property
    def production_ready(self) -> bool:
        return (
            self.activation == "accepted"
            and self.comparison_count >= 500
            and self.false_personalizations == 0
            and self.accepted_quality_genuine_rate is not None
            and self.accepted_quality_genuine_rate >= 0.90
            and self.printed_face_attacks_accepted == 0
            and self.screen_face_attacks_accepted == 0
            and self.injected_frame_attacks_accepted == 0
            and not self.contains_raw_media
        )


class FaceEnrollmentSessionPort(Protocol):
    id: UUID
    household_id: UUID | None
    subject_id: UUID
    modality: Modality
    state: str
    consent_receipt_id: UUID | None
    synthetic_template_id: UUID | None


class FaceEnrollmentSessionRepositoryPort(Protocol):
    async def require_state(
        self,
        enrollment_id: UUID,
        states: str | tuple[str, ...],
    ) -> FaceEnrollmentSessionPort: ...


class FaceBiometricTemplateRepositoryPort(Protocol):
    async def write_preallocated_face_template(
        self,
        *,
        template_id: UUID,
        enrollment_session_id: UUID,
        household_id: UUID,
        subject_id: UUID,
        model_version: str,
        encrypted_template: FaceTemplateCiphertext,
        consent_receipt_id: UUID,
        now: datetime,
    ) -> BiometricTemplate: ...


class FaceEnrollmentUnitOfWorkPort(Protocol):
    enrollments: FaceEnrollmentSessionRepositoryPort
    biometric_templates: FaceBiometricTemplateRepositoryPort

    async def commit(self) -> None: ...


class FaceEnrollmentUnitOfWorkFactoryPort(Protocol):
    def __call__(self) -> AbstractAsyncContextManager[FaceEnrollmentUnitOfWorkPort]: ...


class ConsentReadPort(Protocol):
    async def require_current_in_uow(
        self,
        uow: object,
        subject_id: UUID,
        purpose: ConsentPurpose,
        now: datetime,
    ) -> ConsentReceipt: ...


class EnrollmentCompletionPort(Protocol):
    async def complete_in_uow(
        self,
        uow: object,
        enrollment_id: UUID,
        template_ids: tuple[UUID, ...],
        consent_receipt: ConsentReceipt,
        now: datetime,
    ) -> object: ...


class FaceEnrollmentMatcherPort(Protocol):
    async def enrollment_observations(
        self,
        frames: Sequence[BoundedFrameHandle],
        model: object,
    ) -> Sequence[IdentityEvidence]: ...

    def require_quality_consensus(self, observations: Sequence[IdentityEvidence]) -> object: ...


class RecordAeadCodecPort(Protocol):
    def encrypt_face_template(
        self,
        plaintext: bytearray,
        *,
        household_id: UUID,
        template_id: UUID,
    ) -> FaceTemplateCiphertext: ...


class ClockPort(Protocol):
    def now(self) -> datetime: ...


class FaceModelRegistryPort(Protocol):
    def require_activated(self, model_id: str, purpose: str) -> object: ...


@dataclass(frozen=True, slots=True)
class ActivatedFaceModel:
    token: object
    model_id: str
    revision: str

    @property
    def version(self) -> str:
        return f"{self.model_id}:{self.revision}"


@dataclass(frozen=True, slots=True)
class FaceTemplateCiphertext:
    ciphertext: bytes
    nonce_envelope: bytes
    wrapped_dek: bytes
    root_key_id: str

    def __post_init__(self) -> None:
        if (
            type(self.ciphertext) is not bytes
            or type(self.nonce_envelope) is not bytes
            or type(self.wrapped_dek) is not bytes
            or type(self.root_key_id) is not str
            or len(self.ciphertext) < 17
            or len(self.ciphertext) > MAX_TEMPLATE_BYTES + 16
            or len(self.nonce_envelope) != 24
            or self.nonce_envelope[:12] == self.nonce_envelope[12:]
            or len(self.wrapped_dek) != 48
            or _ROOT_KEY_ID.fullmatch(self.root_key_id) is None
        ):
            raise ValueError("face_template_ciphertext_invalid")


@dataclass(frozen=True, slots=True)
class FaceEnrollmentSnapshot:
    enrollment_id: UUID
    household_id: UUID
    subject_id: UUID
    modality: Modality
    state: str
    consent_receipt_id: UUID
    synthetic_template_id: UUID


def guest_face(reason: str, now: datetime) -> IdentityEvidence:
    return IdentityEvidence(
        modality="face",
        subject_id=None,
        confidence_micros=0,
        quality_micros=0,
        liveness_accepted=False,
        model_version=f"unaccepted:{reason}",
        observed_at=now,
        expires_at=now,
    )


def resolve_face_consensus(
    observations: Sequence[IdentityEvidence],
    now: datetime,
    *,
    accepted_model_version: str,
) -> IdentityEvidence:
    if type(accepted_model_version) is not str or not accepted_model_version:
        return guest_face("model_not_accepted", now)
    if len(observations) != 5:
        return guest_face("observation_count_not_five", now)
    if not observations:
        return guest_face("insufficient_consensus", now)
    if any(item.modality != "face" for item in observations):
        return guest_face("non_face_evidence", now)
    if any(item.observed_at > now for item in observations):
        return guest_face("future_evidence", now)
    if any(
        item.expires_at <= now
        or now - item.observed_at > timedelta(seconds=FACE_CONSENSUS_WINDOW_SECONDS)
        for item in observations
    ):
        return guest_face("stale_or_expired_evidence", now)
    if any(item.model_version == "multiple_faces" for item in observations):
        return guest_face("multiple_or_no_face", now)
    if any(item.model_version != accepted_model_version for item in observations):
        return guest_face("model_not_accepted", now)

    subject_observations = [item for item in observations if item.subject_id is not None]
    if not subject_observations:
        return guest_face("insufficient_consensus", now)

    accepted_quality = [
        item for item in subject_observations if item.quality_micros >= FACE_MIN_QUALITY_MICROS
    ]
    if not accepted_quality:
        return guest_face("insufficient_quality", now)

    model_versions = {item.model_version for item in accepted_quality}
    if len(model_versions) != 1:
        return guest_face("model_version_conflict", now)
    model_version = next(iter(model_versions))
    if model_version != accepted_model_version:
        return guest_face("model_not_accepted", now)

    counts: Counter[UUID | None] = Counter(item.subject_id for item in accepted_quality)
    ranked = counts.most_common(2)
    subject_id, count = ranked[0]
    if subject_id is None or count < FACE_MIN_CONSENSUS:
        return guest_face("insufficient_consensus", now)
    if len(ranked) > 1 and ranked[1][1] >= FACE_MAX_AMBIGUOUS_RUNNER_UP:
        return guest_face("ambiguous_candidates", now)

    matches = [item for item in accepted_quality if item.subject_id == subject_id]
    if any(not item.liveness_accepted for item in matches):
        return guest_face("liveness_not_accepted", now)
    return IdentityEvidence(
        modality="face",
        subject_id=subject_id,
        confidence_micros=min(item.confidence_micros for item in matches),
        quality_micros=min(item.quality_micros for item in matches),
        liveness_accepted=True,
        model_version=model_version,
        observed_at=now,
        expires_at=min(
            now + timedelta(seconds=FACE_CONSENSUS_WINDOW_SECONDS),
            *(item.expires_at for item in matches),
        ),
    )


class FaceEnrollmentService:
    def __init__(
        self,
        matcher: FaceEnrollmentMatcherPort,
        registry: FaceModelRegistryPort | object,
        uow_factory: FaceEnrollmentUnitOfWorkFactoryPort,
        consents: ConsentReadPort,
        enrollment_service: EnrollmentCompletionPort,
        crypto: RecordAeadCodecPort,
        clock: ClockPort,
    ) -> None:
        self._matcher = matcher
        self._registry = registry
        self._uow_factory = uow_factory
        self._consents = consents
        self._enrollments = enrollment_service
        self._crypto = crypto
        self._clock = _require_clock(clock)

    async def enroll(
        self,
        enrollment_id: UUID,
        frames: Sequence[BoundedFrameHandle],
        model: object,
        now: datetime,
    ) -> BiometricTemplate:
        handles = tuple(frames)
        primary: BaseException | None = None
        try:
            del now
            _require_enrollment_frames(handles)
            preflight_now = self._trusted_now()
            async with self._uow_factory() as preflight:
                session = await preflight.enrollments.require_state(enrollment_id, "calibrating")
                consent = await self._consents.require_current_in_uow(
                    preflight,
                    session.subject_id,
                    ConsentPurpose.FACE,
                    preflight_now,
                )
                snapshot = _enrollment_snapshot(session, consent)

            activated = _require_enrollment_model(self._registry, model)
            observations = await self._matcher.enrollment_observations(handles, activated.token)
            centroid = self._matcher.require_quality_consensus(observations)
            plaintext = _template_buffer(centroid)
            try:
                encrypted = self._crypto.encrypt_face_template(
                    plaintext,
                    household_id=snapshot.household_id,
                    template_id=snapshot.synthetic_template_id,
                )
            finally:
                _wipe(plaintext)
            async with self._uow_factory() as uow:
                commit_now = self._trusted_now()
                session = await uow.enrollments.require_state(enrollment_id, "calibrating")
                consent = await self._consents.require_current_in_uow(
                    uow,
                    session.subject_id,
                    ConsentPurpose.FACE,
                    commit_now,
                )
                current_snapshot = _enrollment_snapshot(session, consent)
                if current_snapshot != snapshot:
                    raise PermissionError("enrollment_session_scope_mismatch")
                template_port = _require_template_write_port(uow)
                template = await template_port.write_preallocated_face_template(
                    template_id=snapshot.synthetic_template_id,
                    enrollment_session_id=session.id,
                    household_id=snapshot.household_id,
                    subject_id=session.subject_id,
                    model_version=activated.version,
                    encrypted_template=encrypted,
                    consent_receipt_id=consent.id,
                    now=commit_now,
                )
                await self._enrollments.complete_in_uow(
                    uow,
                    enrollment_id,
                    (template.id,),
                    consent,
                    commit_now,
                )
                await uow.commit()
                return template
        except BaseException as exc:
            primary = exc
            raise
        finally:
            cleanup_error = _clear_owned_frames(handles)
            if cleanup_error is not None:
                if primary is not None:
                    primary.add_note("face_frame_cleanup_failed")
                else:
                    raise RuntimeError("face_frame_cleanup_failed") from cleanup_error

    def _trusted_now(self) -> datetime:
        value = self._clock.now()
        return _aware_datetime(value, "face_clock_invalid")


def _require_clock(clock: object) -> ClockPort:
    now = getattr(clock, "now", None)
    if not callable(now):
        raise TypeError("face_clock_required")
    return cast(ClockPort, clock)


def _template_buffer(value: object) -> bytearray:
    if type(value) is not bytearray:
        raise TypeError("face_template_bytearray_required")
    buffer = value
    if not 0 < len(buffer) <= MAX_TEMPLATE_BYTES:
        _wipe(buffer)
        raise ValueError("face_template_bounds")
    return buffer


def _wipe(buffer: bytearray) -> None:
    buffer[:] = b"\x00" * len(buffer)


def _require_template_write_port(uow: object) -> FaceBiometricTemplateRepositoryPort:
    template_port = getattr(uow, "biometric_templates", None)
    write = getattr(template_port, "write_preallocated_face_template", None)
    if not callable(write):
        raise RuntimeError("face_template_persistence_port_missing")
    return cast(FaceBiometricTemplateRepositoryPort, template_port)


def _require_enrollment_model(registry: object, model: object) -> ActivatedFaceModel:
    verifier = getattr(registry, "require_activated", None)
    if not callable(verifier):
        raise PermissionError("face_model_registry_verifier_required")
    requested_model_id = _requested_model_id(model)
    if requested_model_id != FACE_MODEL_ID:
        raise RuntimeError("face_model_version_required")
    activated = verifier(requested_model_id, FACE_PURPOSE)
    model_id = getattr(activated, "model_id", None)
    revision = getattr(activated, "revision", None)
    if (
        type(model_id) is not str
        or type(revision) is not str
        or not model_id
        or not revision
        or model_id != FACE_MODEL_ID
        or ":" in model_id
        or ":" in revision
    ):
        raise PermissionError("face_model_registry_verifier_required")
    requested_revision = getattr(model, "revision", None)
    if requested_revision is not None and (
        type(requested_revision) is not str or requested_revision != revision
    ):
        raise PermissionError("face_model_registry_verifier_required")
    return ActivatedFaceModel(token=activated, model_id=model_id, revision=revision)


def _requested_model_id(model: object) -> str:
    if type(model) is str:
        return model
    model_id = getattr(model, "model_id", None)
    if type(model_id) is not str or not model_id or ":" in model_id:
        raise RuntimeError("face_model_version_required")
    return model_id


def _require_enrollment_frames(frames: tuple[BoundedFrameHandle, ...]) -> None:
    if not 5 <= len(frames) <= 10:
        raise ValueError("face_enrollment_requires_5_to_10_frames")
    if any(type(frame) is not BoundedFrameHandle for frame in frames):
        raise TypeError("face_frame_handle_required")


def _clear_owned_frames(frames: tuple[object, ...]) -> BaseException | None:
    first_error: BaseException | None = None
    for frame in frames:
        if type(frame) is BoundedFrameHandle:
            try:
                frame.clear()
            except BaseException as exc:
                if first_error is None:
                    first_error = exc
    return first_error


def _enrollment_snapshot(
    session: FaceEnrollmentSessionPort,
    consent: ConsentReceipt,
) -> FaceEnrollmentSnapshot:
    household_id = _required_uuid(session.household_id, "enrollment_household_required")
    consent_receipt_id = _required_uuid(
        session.consent_receipt_id,
        "enrollment_consent_receipt_required",
    )
    synthetic_template_id = _required_uuid(
        session.synthetic_template_id,
        "enrollment_template_id_required",
    )
    if session.modality is not Modality.FACE:
        raise PermissionError("enrollment_modality_mismatch")
    if session.state != "calibrating":
        raise PermissionError("enrollment_state_mismatch")
    if (
        consent.id != consent_receipt_id
        or consent.household_id != household_id
        or consent.subject_id != session.subject_id
        or consent.purpose is not ConsentPurpose.FACE
    ):
        raise PermissionError("enrollment_consent_scope_mismatch")
    return FaceEnrollmentSnapshot(
        enrollment_id=session.id,
        household_id=household_id,
        subject_id=session.subject_id,
        modality=session.modality,
        state=session.state,
        consent_receipt_id=consent_receipt_id,
        synthetic_template_id=synthetic_template_id,
    )


def _required_uuid(value: UUID | None, reason: str) -> UUID:
    if type(value) is not UUID:
        raise RuntimeError(reason)
    return value


def _aware_datetime(value: datetime, reason: str) -> datetime:
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(reason)
    return value
