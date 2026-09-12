# mypy: disable-error-code="no-untyped-def"
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import cast
from uuid import UUID, uuid4

import pytest
from tuntun_contracts.identity import IdentityEvidence
from tuntun_core.domain.profile import BiometricTemplate, ConsentPurpose, ConsentReceipt, Modality
from tuntun_core.services.identity.face_enrollment import (
    BoundedFrameHandle,
    FaceEnrollmentService,
    FaceEnrollmentUnitOfWorkFactoryPort,
    FaceTemplateCiphertext,
)

NOW = datetime(2026, 8, 27, 9, 30, tzinfo=UTC)
HOUSEHOLD = UUID("11111111-1111-4111-8111-111111111111")
SUBJECT_A = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
SUBJECT_B = UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")


def receipt(subject_id: UUID) -> ConsentReceipt:
    return ConsentReceipt(
        id=uuid4(),
        household_id=HOUSEHOLD,
        subject_id=subject_id,
        actor_id=subject_id,
        guardian_id=None,
        guardian_generation=None,
        purpose=ConsentPurpose.FACE,
        granted=True,
        policy_version="phase1-v1",
        disclosure_version="phase1-disclosure-v1",
        commitment_key_id="test-receipt-key",
        receipt_hmac=b"r" * 32,
        created_at=NOW,
        expires_at=NOW + timedelta(days=1),
    )


@dataclass
class EnrollmentState:
    id: UUID
    household_id: UUID = HOUSEHOLD
    subject_id: UUID = SUBJECT_A
    modality: Modality = Modality.FACE
    state: str = "calibrating"
    consent_receipt_id: UUID | None = None
    synthetic_template_id: UUID | None = None


def frames() -> tuple[BoundedFrameHandle, ...]:
    return tuple(
        BoundedFrameHandle(bytearray(b"FACE_ENROLLMENT_SENTINEL" + bytes([i]))) for i in range(5)
    )


class EnrollmentRepo:
    def __init__(self, *, session: EnrollmentState | None = None) -> None:
        self.session = session

    async def require_state(self, enrollment_id: UUID, state: str) -> object:
        if self.session is not None:
            return self.session
        return EnrollmentState(
            id=enrollment_id,
            state=state,
            consent_receipt_id=ACTIVE_RECEIPT_ID,
            synthetic_template_id=PREALLOCATED_TEMPLATE_ID,
        )


class UowWithoutTemplatePort:
    def __init__(self, *, session: EnrollmentState | None = None) -> None:
        self.enrollments = EnrollmentRepo(session=session)

    async def __aenter__(self) -> UowWithoutTemplatePort:
        return self

    async def __aexit__(self, exc_type: object, exc: object, tb: object) -> None:
        return None

    async def commit(self) -> None:
        raise AssertionError("commit must not run without a template write port")


class ConsentSequence:
    def __init__(self, *receipts: ConsentReceipt) -> None:
        self._receipts = list(receipts)

    async def require_current_in_uow(
        self,
        uow: object,
        subject_id: UUID,
        purpose: ConsentPurpose,
        now: datetime,
    ) -> ConsentReceipt:
        del uow, subject_id, purpose, now
        return self._receipts.pop(0)


class ExpiringConsent:
    def __init__(self, receipt_value: ConsentReceipt) -> None:
        self.receipt = receipt_value

    async def require_current_in_uow(
        self,
        uow: object,
        subject_id: UUID,
        purpose: ConsentPurpose,
        now: datetime,
    ) -> ConsentReceipt:
        del uow, subject_id, purpose
        expires_at = self.receipt.expires_at
        assert expires_at is not None
        if now >= expires_at:
            raise PermissionError("face_consent_expired")
        return self.receipt


class Clock:
    def __init__(self, *values: datetime) -> None:
        self._values = list(values)

    def now(self) -> datetime:
        if self._values:
            return self._values.pop(0)
        return NOW


class Matcher:
    def __init__(self, template: object | None = None) -> None:
        if template is None:
            template = bytearray(b"normalized-template")
        self.template = template
        self.observation_calls = 0
        self.models: list[object] = []

    async def enrollment_observations(
        self,
        supplied_frames: Sequence[BoundedFrameHandle],
        model: object,
    ) -> Sequence[IdentityEvidence]:
        del supplied_frames
        self.models.append(model)
        self.observation_calls += 1
        return ()

    def require_quality_consensus(self, observations: Sequence[IdentityEvidence]) -> object:
        del observations
        return self.template


class Crypto:
    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.contexts: list[tuple[UUID, UUID]] = []
        self.plaintexts: list[bytearray] = []

    def encrypt_face_template(
        self,
        plaintext: bytearray,
        *,
        household_id: UUID,
        template_id: UUID,
    ) -> FaceTemplateCiphertext:
        if type(plaintext) is not bytearray:
            raise TypeError("test_plaintext_bytearray_required")
        self.plaintexts.append(plaintext)
        self.contexts.append((household_id, template_id))
        if self.fail:
            raise RuntimeError("scripted_encrypt_failure")
        return FaceTemplateCiphertext(
            ciphertext=b"c" * 17,
            nonce_envelope=(b"n" * 12) + (b"w" * 12),
            wrapped_dek=b"d" * 48,
            root_key_id="records-v1",
        )


class TemplatePort:
    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.writes: list[dict[str, object]] = []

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
    ) -> BiometricTemplate:
        self.writes.append(
            {
                "template_id": template_id,
                "enrollment_session_id": enrollment_session_id,
                "household_id": household_id,
                "subject_id": subject_id,
                "model_version": model_version,
                "encrypted_template": encrypted_template,
                "consent_receipt_id": consent_receipt_id,
                "now": now,
            }
        )
        if self.fail:
            raise RuntimeError("scripted_commit_failure")
        return BiometricTemplate(
            id=template_id,
            enrollment_session_id=enrollment_session_id,
            household_id=household_id,
            subject_id=subject_id,
            modality=Modality.FACE,
            model_version=model_version,
            consent_receipt_id=consent_receipt_id,
            created_at=NOW,
            expires_at=None,
            revoked_at=None,
        )


class UowWithTemplatePort(UowWithoutTemplatePort):
    def __init__(
        self,
        template_port: TemplatePort | None = None,
        *,
        session: EnrollmentState | None = None,
    ) -> None:
        self.enrollments = EnrollmentRepo(session=session)
        self.biometric_templates = template_port or TemplatePort()

    async def commit(self) -> None:
        return None


class Model:
    model_id = "face-yunet-sface"
    revision = "synthetic-v1"


class WrongModel:
    model_id = "other-face-model"
    revision = "synthetic-v1"


class SameIdWrongRevision:
    model_id = "face-yunet-sface"
    revision = "caller-authored"


class ActivatedModel:
    def __init__(self, *, model_id: str = "face-yunet-sface", revision: str = "synthetic-v1"):
        self.model_id = model_id
        self.revision = revision


class Registry:
    def __init__(self, activated: object | None = None) -> None:
        self.activated = activated or ActivatedModel()
        self.calls: list[tuple[str, str]] = []

    def require_activated(self, model_id: str, purpose: str) -> object:
        self.calls.append((model_id, purpose))
        return self.activated


class MissingRegistry:
    pass


@dataclass
class EnrollmentCompletion:
    called: bool = False

    async def complete_in_uow(
        self,
        uow: object,
        enrollment_id: UUID,
        template_ids: tuple[UUID, ...],
        consent: ConsentReceipt,
        now: datetime,
    ) -> object:
        del uow, enrollment_id, template_ids, consent, now
        self.called = True
        return object()


ACTIVE_RECEIPT_ID = uuid4()
PREALLOCATED_TEMPLATE_ID = uuid4()
ENROLLMENT_ID = uuid4()


def session_for_receipt(
    active: ConsentReceipt,
    *,
    enrollment_id: UUID = ENROLLMENT_ID,
    template_id: UUID = PREALLOCATED_TEMPLATE_ID,
    subject_id: UUID = SUBJECT_A,
    household_id: UUID = HOUSEHOLD,
) -> EnrollmentState:
    return EnrollmentState(
        id=enrollment_id,
        household_id=household_id,
        subject_id=subject_id,
        consent_receipt_id=active.id,
        synthetic_template_id=template_id,
    )


def test_face_enrollment_requires_trusted_clock() -> None:
    active = receipt(SUBJECT_A)
    with pytest.raises(TypeError):
        FaceEnrollmentService(  # type: ignore[call-arg]
            Matcher(),
            Registry(),
            lambda: UowWithTemplatePort(session=session_for_receipt(active)),  # type: ignore[arg-type]
            ConsentSequence(active, active),
            EnrollmentCompletion(),
            Crypto(),
        )
    with pytest.raises(TypeError, match="face_clock_required"):
        FaceEnrollmentService(
            Matcher(),
            Registry(),
            lambda: UowWithTemplatePort(session=session_for_receipt(active)),  # type: ignore[arg-type]
            ConsentSequence(active, active),
            EnrollmentCompletion(),
            Crypto(),
            None,  # type: ignore[arg-type]
        )


@pytest.mark.asyncio
async def test_face_enrollment_missing_template_write_port_fails_truthfully_and_wipes_frames() -> (
    None
):
    supplied_frames = frames()
    completion = EnrollmentCompletion()
    active = receipt(SUBJECT_A)
    service = FaceEnrollmentService(
        Matcher(),
        Registry(),
        lambda: UowWithoutTemplatePort(session=session_for_receipt(active)),  # type: ignore[arg-type]
        ConsentSequence(active, active),
        completion,
        Crypto(),
        Clock(NOW, NOW),
    )

    with pytest.raises(RuntimeError, match="face_template_persistence_port_missing"):
        await service.enroll(uuid4(), supplied_frames, Model(), NOW)

    assert completion.called is False
    assert all(frame.cleared for frame in supplied_frames)


@pytest.mark.asyncio
async def test_face_enrollment_rechecks_current_face_consent_at_commit_and_wipes_frames() -> None:
    supplied_frames = frames()
    current = receipt(SUBJECT_A)
    replacement = receipt(SUBJECT_B)
    service = FaceEnrollmentService(
        Matcher(),
        Registry(),
        cast(
            FaceEnrollmentUnitOfWorkFactoryPort,
            lambda: UowWithTemplatePort(
                session=EnrollmentState(
                    id=ENROLLMENT_ID,
                    consent_receipt_id=current.id,
                    synthetic_template_id=PREALLOCATED_TEMPLATE_ID,
                )
            ),
        ),
        ConsentSequence(current, replacement),
        EnrollmentCompletion(),
        Crypto(),
        Clock(NOW, NOW),
    )

    with pytest.raises(PermissionError, match="enrollment_consent_scope_mismatch"):
        await service.enroll(ENROLLMENT_ID, supplied_frames, Model(), NOW)

    assert all(frame.cleared for frame in supplied_frames)


@pytest.mark.asyncio
async def test_face_enrollment_wipes_plaintext_template_when_encryption_fails() -> None:
    plaintext = bytearray(b"template-secret")
    supplied_frames = frames()
    active = receipt(SUBJECT_A)
    service = FaceEnrollmentService(
        Matcher(plaintext),
        Registry(),
        lambda: UowWithTemplatePort(session=session_for_receipt(active)),  # type: ignore[arg-type]
        ConsentSequence(active, active),
        EnrollmentCompletion(),
        Crypto(fail=True),
        Clock(NOW, NOW),
    )

    with pytest.raises(RuntimeError, match="scripted_encrypt_failure"):
        await service.enroll(uuid4(), supplied_frames, Model(), NOW)

    assert plaintext == bytearray(len(plaintext))
    assert all(frame.cleared for frame in supplied_frames)


@pytest.mark.asyncio
async def test_face_enrollment_wipes_plaintext_template_when_commit_fails() -> None:
    plaintext = bytearray(b"template-secret")
    supplied_frames = frames()
    active = receipt(SUBJECT_A)
    service = FaceEnrollmentService(
        Matcher(plaintext),
        Registry(),
        lambda: UowWithTemplatePort(  # type: ignore[arg-type]
            TemplatePort(fail=True),
            session=session_for_receipt(active),
        ),
        ConsentSequence(active, active),
        EnrollmentCompletion(),
        Crypto(),
        Clock(NOW, NOW),
    )

    with pytest.raises(RuntimeError, match="scripted_commit_failure"):
        await service.enroll(uuid4(), supplied_frames, Model(), NOW)

    assert plaintext == bytearray(len(plaintext))
    assert all(frame.cleared for frame in supplied_frames)


@pytest.mark.asyncio
async def test_face_enrollment_requires_typed_model_version_before_template_write() -> None:
    plaintext = bytearray(b"template-secret")
    supplied_frames = frames()
    active = receipt(SUBJECT_A)
    matcher = Matcher(plaintext)
    service = FaceEnrollmentService(
        matcher,
        Registry(),
        lambda: UowWithTemplatePort(session=session_for_receipt(active)),  # type: ignore[arg-type]
        ConsentSequence(active, active),
        EnrollmentCompletion(),
        Crypto(),
        Clock(NOW, NOW),
    )

    with pytest.raises(RuntimeError, match="face_model_version_required"):
        await service.enroll(uuid4(), supplied_frames, object(), NOW)

    assert plaintext == bytearray(b"template-secret")
    assert matcher.observation_calls == 0
    assert all(frame.cleared for frame in supplied_frames)


@pytest.mark.asyncio
async def test_face_enrollment_requires_governed_face_model_before_matching() -> None:
    plaintext = bytearray(b"template-secret")
    supplied_frames = frames()
    active = receipt(SUBJECT_A)
    matcher = Matcher(plaintext)
    service = FaceEnrollmentService(
        matcher,
        Registry(),
        lambda: UowWithTemplatePort(session=session_for_receipt(active)),  # type: ignore[arg-type]
        ConsentSequence(active, active),
        EnrollmentCompletion(),
        Crypto(),
        Clock(NOW, NOW),
    )

    with pytest.raises(RuntimeError, match="face_model_version_required"):
        await service.enroll(uuid4(), supplied_frames, WrongModel(), NOW)

    assert plaintext == bytearray(b"template-secret")
    assert matcher.observation_calls == 0
    assert all(frame.cleared for frame in supplied_frames)


@pytest.mark.asyncio
async def test_face_enrollment_rejects_caller_authored_same_id_revision_before_matching() -> None:
    plaintext = bytearray(b"template-secret")
    supplied_frames = frames()
    active = receipt(SUBJECT_A)
    matcher = Matcher(plaintext)
    template_port = TemplatePort()
    service = FaceEnrollmentService(
        matcher,
        Registry(),
        lambda: UowWithTemplatePort(template_port, session=session_for_receipt(active)),  # type: ignore[arg-type]
        ConsentSequence(active, active),
        EnrollmentCompletion(),
        Crypto(),
        Clock(NOW, NOW),
    )

    with pytest.raises(PermissionError, match="face_model_registry_verifier_required"):
        await service.enroll(uuid4(), supplied_frames, SameIdWrongRevision(), NOW)

    assert matcher.observation_calls == 0
    assert template_port.writes == []
    assert plaintext == bytearray(b"template-secret")
    assert all(frame.cleared for frame in supplied_frames)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "registry",
    (
        MissingRegistry(),
        Registry(ActivatedModel(model_id="other-face-model")),
        Registry(ActivatedModel(revision="")),
        Registry(object()),
    ),
)
async def test_face_enrollment_invalid_registry_token_fails_before_matching(
    registry: object,
) -> None:
    plaintext = bytearray(b"template-secret")
    supplied_frames = frames()
    active = receipt(SUBJECT_A)
    matcher = Matcher(plaintext)
    template_port = TemplatePort()
    service = FaceEnrollmentService(
        matcher,
        registry,
        lambda: UowWithTemplatePort(template_port, session=session_for_receipt(active)),  # type: ignore[arg-type]
        ConsentSequence(active, active),
        EnrollmentCompletion(),
        Crypto(),
        Clock(NOW, NOW),
    )

    with pytest.raises(PermissionError, match="face_model_registry_verifier_required"):
        await service.enroll(uuid4(), supplied_frames, Model(), NOW)

    assert matcher.observation_calls == 0
    assert template_port.writes == []
    assert plaintext == bytearray(b"template-secret")
    assert all(frame.cleared for frame in supplied_frames)


@pytest.mark.asyncio
async def test_face_enrollment_rejects_immutable_template_outputs_and_wipes_frames() -> None:
    immutable_templates: tuple[object, ...] = (
        b"template-secret",
        memoryview(bytearray(b"template-secret")),
        SimpleNamespace(to_bytes=lambda: b"template-secret"),
    )

    for template in immutable_templates:
        supplied_frames = frames()
        active = receipt(SUBJECT_A)

        def uow_factory(active_receipt: ConsentReceipt = active) -> UowWithTemplatePort:
            return UowWithTemplatePort(session=session_for_receipt(active_receipt))

        service = FaceEnrollmentService(
            Matcher(template),
            Registry(),
            uow_factory,  # type: ignore[arg-type]
            ConsentSequence(active, active),
            EnrollmentCompletion(),
            Crypto(),
            Clock(NOW, NOW),
        )

        with pytest.raises(TypeError, match="face_template_bytearray_required"):
            await service.enroll(uuid4(), supplied_frames, Model(), NOW)

        assert all(frame.cleared for frame in supplied_frames)


@pytest.mark.asyncio
async def test_face_enrollment_binds_record_context_to_preallocated_template_and_consent() -> None:
    active = receipt(SUBJECT_A)
    template_id = uuid4()
    enrollment_id = uuid4()
    plaintext = bytearray(b"template-secret")
    crypto = Crypto()
    template_port = TemplatePort()
    matcher = Matcher(plaintext)
    activated = ActivatedModel(revision="accepted-v2")
    service = FaceEnrollmentService(
        matcher,
        Registry(activated),
        cast(
            FaceEnrollmentUnitOfWorkFactoryPort,
            lambda: UowWithTemplatePort(
                template_port,
                session=EnrollmentState(
                    id=enrollment_id,
                    household_id=HOUSEHOLD,
                    subject_id=SUBJECT_A,
                    consent_receipt_id=active.id,
                    synthetic_template_id=template_id,
                ),
            ),
        ),
        ConsentSequence(active, active),
        EnrollmentCompletion(),
        crypto,
        Clock(NOW, NOW),
    )

    template = await service.enroll(enrollment_id, frames(), "face-yunet-sface", NOW)

    assert template.id == template_id
    assert matcher.models == [activated]
    assert crypto.contexts == [(HOUSEHOLD, template_id)]
    assert template_port.writes[0]["template_id"] == template_id
    assert template_port.writes[0]["model_version"] == "face-yunet-sface:accepted-v2"
    assert template_port.writes[0]["consent_receipt_id"] == active.id
    assert plaintext == bytearray(len(plaintext))


@pytest.mark.asyncio
async def test_face_enrollment_rechecks_exact_session_snapshot_before_template_write() -> None:
    active = receipt(SUBJECT_A)
    changed_receipt = receipt(SUBJECT_B)
    enrollment_id = uuid4()
    changed = EnrollmentState(
        id=enrollment_id,
        household_id=HOUSEHOLD,
        subject_id=SUBJECT_B,
        consent_receipt_id=changed_receipt.id,
        synthetic_template_id=PREALLOCATED_TEMPLATE_ID,
    )
    calls = 0

    class ChangingUow(UowWithTemplatePort):
        def __init__(self) -> None:
            nonlocal calls
            calls += 1
            super().__init__(
                session=changed
                if calls == 2
                else session_for_receipt(active, enrollment_id=enrollment_id)
            )

    supplied_frames = frames()
    plaintext = bytearray(b"template-secret")
    service = FaceEnrollmentService(
        Matcher(plaintext),
        Registry(),
        ChangingUow,  # type: ignore[arg-type]
        ConsentSequence(active, changed_receipt),
        EnrollmentCompletion(),
        Crypto(),
        Clock(NOW, NOW),
    )

    with pytest.raises(PermissionError, match="enrollment_session_scope_mismatch"):
        await service.enroll(enrollment_id, supplied_frames, Model(), NOW)

    assert plaintext == bytearray(len(plaintext))
    assert all(frame.cleared for frame in supplied_frames)


@pytest.mark.asyncio
async def test_face_enrollment_uses_fresh_clock_for_final_consent_before_write() -> None:
    active = receipt(SUBJECT_A).model_copy(update={"expires_at": NOW + timedelta(seconds=5)})
    plaintext = bytearray(b"template-secret")
    supplied_frames = frames()
    completion = EnrollmentCompletion()
    template_port = TemplatePort()
    service = FaceEnrollmentService(
        Matcher(plaintext),
        Registry(),
        cast(
            FaceEnrollmentUnitOfWorkFactoryPort,
            lambda: UowWithTemplatePort(template_port, session=session_for_receipt(active)),
        ),
        ExpiringConsent(active),
        completion,
        Crypto(),
        Clock(NOW, NOW + timedelta(seconds=6)),
    )

    with pytest.raises(PermissionError, match="face_consent_expired"):
        await service.enroll(uuid4(), supplied_frames, Model(), NOW - timedelta(days=365))

    assert template_port.writes == []
    assert completion.called is False
    assert plaintext == bytearray(len(plaintext))
    assert all(frame.cleared for frame in supplied_frames)


@pytest.mark.asyncio
async def test_face_enrollment_ignores_forged_caller_now_when_trusted_clock_current() -> None:
    active = receipt(SUBJECT_A).model_copy(update={"expires_at": NOW + timedelta(seconds=5)})
    plaintext = bytearray(b"template-secret")
    template_port = TemplatePort()
    completion = EnrollmentCompletion()
    service = FaceEnrollmentService(
        Matcher(plaintext),
        Registry(),
        cast(
            FaceEnrollmentUnitOfWorkFactoryPort,
            lambda: UowWithTemplatePort(template_port, session=session_for_receipt(active)),
        ),
        ExpiringConsent(active),
        completion,
        Crypto(),
        Clock(NOW, NOW + timedelta(seconds=2)),
    )

    template = await service.enroll(uuid4(), frames(), Model(), NOW + timedelta(days=365))

    assert template.id == PREALLOCATED_TEMPLATE_ID
    assert completion.called is True
    assert template_port.writes[0]["now"] == NOW + timedelta(seconds=2)
    assert plaintext == bytearray(len(plaintext))


@pytest.mark.asyncio
async def test_face_enrollment_invalid_frame_count_wipes_owned_frames() -> None:
    supplied_frames = frames()[:4]
    service = FaceEnrollmentService(
        Matcher(bytearray(b"template-secret")),
        Registry(),
        lambda: UowWithTemplatePort(),  # type: ignore[arg-type]
        ConsentSequence(receipt(SUBJECT_A), receipt(SUBJECT_A)),
        EnrollmentCompletion(),
        Crypto(),
        Clock(NOW, NOW),
    )

    with pytest.raises(ValueError, match="face_enrollment_requires_5_to_10_frames"):
        await service.enroll(uuid4(), supplied_frames, Model(), NOW)

    assert all(frame.cleared for frame in supplied_frames)
