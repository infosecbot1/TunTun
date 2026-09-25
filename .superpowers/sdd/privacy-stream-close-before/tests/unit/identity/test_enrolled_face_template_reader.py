# mypy: disable-error-code="arg-type"
from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID

import pytest
from tuntun_core.domain.profile import (
    ConsentPurpose,
    ConsentReceipt,
    Modality,
    Profile,
    ProfileClass,
)
from tuntun_core.services.identity.consent import ConsentDenied
from tuntun_core.services.identity.enrolled_face_templates import (
    EnrolledFaceTemplateProjection,
    EnrolledFaceTemplateReader,
    EnrolledFaceTemplatesDenied,
)
from tuntun_core.services.identity.face_enrollment import FaceTemplateCiphertext

NOW = datetime(2026, 9, 20, 8, 0, tzinfo=UTC)
HOUSEHOLD_ID = UUID("11111111-1111-4111-8111-111111111111")
SUBJECT_ID = UUID("22222222-2222-4222-8222-222222222222")
TEMPLATE_ID = UUID("33333333-3333-4333-8333-333333333333")
ENROLLMENT_ID = UUID("44444444-4444-4444-8444-444444444444")
CONSENT_ID = UUID("55555555-5555-4555-8555-555555555555")
MODEL_VERSION = "face-model-v1"


class MutableClock:
    def __init__(self, value: datetime) -> None:
        self.value = value
        self.calls: list[datetime] = []
        self.factory: UnitOfWorkFactory | None = None

    def now(self) -> datetime:
        if self.factory is not None:
            assert self.factory.active_count == 1, "clock sampled outside the UoW lease"
        self.calls.append(self.value)
        return self.value


class TemplateRepository:
    def __init__(
        self,
        projections: tuple[EnrolledFaceTemplateProjection, ...],
        failure: BaseException | None = None,
    ) -> None:
        self.projections = projections
        self.failure = failure
        self.read_times: list[datetime] = []

    async def list_for_scope(
        self,
        household_id: UUID,
        model_version: str,
        subject_id: UUID | None,
        now: datetime,
    ) -> tuple[EnrolledFaceTemplateProjection, ...]:
        assert household_id == HOUSEHOLD_ID
        assert model_version == MODEL_VERSION
        assert subject_id is None
        self.read_times.append(now)
        if self.failure is not None:
            raise self.failure
        return self.projections


class ProfileRepository:
    def __init__(self, profile: Profile, failure: BaseException | None = None) -> None:
        self.profile = profile
        self.failure = failure

    async def get_scoped(self, household_id: UUID, subject_id: UUID) -> Profile:
        assert household_id == HOUSEHOLD_ID
        assert subject_id == SUBJECT_ID
        if self.failure is not None:
            raise self.failure
        return self.profile

    async def require_current_owner_guardian_generation(
        self,
        household_id: UUID,
        guardian_id: UUID,
        now: datetime,
    ) -> int:
        del household_id, guardian_id, now
        raise AssertionError("adult contract fixture must not ask for guardian authority")


class ConsentPortBoundary:
    def __init__(
        self,
        receipt: ConsentReceipt,
        failure: BaseException | None = None,
    ) -> None:
        self.receipt = receipt
        self.failure = failure

    async def require_current_in_uow(
        self,
        uow: object,
        subject_id: UUID,
        purpose: ConsentPurpose,
        now: datetime,
    ) -> ConsentReceipt:
        assert isinstance(uow, ReaderUnitOfWork)
        assert subject_id == SUBJECT_ID
        assert purpose is ConsentPurpose.FACE
        assert now >= NOW
        if self.failure is not None:
            raise self.failure
        return self.receipt


class ReaderUnitOfWork:
    def __init__(
        self,
        factory: UnitOfWorkFactory,
        templates: TemplateRepository,
        profiles: ProfileRepository,
    ) -> None:
        self._factory = factory
        self.enrolled_face_templates = templates
        self.profiles = profiles
        self.enter_started = asyncio.Event()
        self.entered = False
        self.exited = False
        self.rollbacks = 0

    async def __aenter__(self) -> ReaderUnitOfWork:
        self.enter_started.set()
        await self._factory.entry_lock.acquire()
        assert self._factory.active_count == 0, "reader attempted a nested UoW"
        self._factory.active_count += 1
        self._factory.max_active_count = max(
            self._factory.max_active_count,
            self._factory.active_count,
        )
        self.entered = True
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: object,
    ) -> None:
        del exc_type, exc, traceback
        self.exited = True
        self._factory.active_count -= 1
        self._factory.entry_lock.release()

    async def rollback(self) -> None:
        self.rollbacks += 1


class UnitOfWorkFactory:
    def __init__(
        self,
        templates: TemplateRepository,
        profiles: ProfileRepository,
    ) -> None:
        self.templates = templates
        self.profiles = profiles
        self.entry_lock = asyncio.Lock()
        self.uows: list[ReaderUnitOfWork] = []
        self.created_uows: asyncio.Queue[ReaderUnitOfWork] = asyncio.Queue()
        self.active_count = 0
        self.max_active_count = 0

    def __call__(self) -> ReaderUnitOfWork:
        uow = ReaderUnitOfWork(self, self.templates, self.profiles)
        self.uows.append(uow)
        self.created_uows.put_nowait(uow)
        return uow


def consent_receipt() -> ConsentReceipt:
    return ConsentReceipt(
        id=CONSENT_ID,
        household_id=HOUSEHOLD_ID,
        subject_id=SUBJECT_ID,
        actor_id=SUBJECT_ID,
        guardian_id=None,
        guardian_generation=None,
        purpose=ConsentPurpose.FACE,
        granted=True,
        policy_version="phase1-v1",
        disclosure_version="phase1-disclosure-v1",
        commitment_key_id="test-consent-key-v1",
        receipt_hmac=b"h" * 32,
        created_at=NOW - timedelta(minutes=2),
        expires_at=None,
    )


def profile() -> Profile:
    return Profile(
        id=SUBJECT_ID,
        household_id=HOUSEHOLD_ID,
        guardian_id=None,
        guardian_generation=0,
        profile_class=ProfileClass.ADULT,
        encrypted_display_label=b"d" * 28,
        encrypted_persona_traits=None,
        current_consent_receipt_ids=(CONSENT_ID,),
        active=True,
        authority_generation=3,
        version=4,
        next_reenrollment_reminder_at=None,
        created_at=NOW - timedelta(days=2),
        updated_at=NOW - timedelta(minutes=3),
        revoked_at=None,
    )


def projection() -> EnrolledFaceTemplateProjection:
    return EnrolledFaceTemplateProjection(
        household_id=HOUSEHOLD_ID,
        template_id=TEMPLATE_ID,
        enrollment_session_id=ENROLLMENT_ID,
        subject_id=SUBJECT_ID,
        encrypted=FaceTemplateCiphertext(
            ciphertext=b"c" * 17,
            nonce_envelope=b"n" * 12 + b"w" * 12,
            wrapped_dek=b"k" * 48,
            root_key_id="test-face-root-v1",
        ),
        profile_version=4,
        profile_authority_generation=3,
        profile_class=ProfileClass.ADULT,
        guardian_id=None,
        guardian_generation=0,
        template_consent_receipt_id=CONSENT_ID,
        template_created_at=NOW - timedelta(seconds=30),
        template_expires_at=None,
        enrollment_created_at=NOW - timedelta(minutes=1),
        enrollment_closed_at=NOW - timedelta(seconds=20),
        enrollment_state="approved",
        enrollment_modality=Modality.FACE,
        enrollment_consent_receipt_id=CONSENT_ID,
        enrollment_synthetic_template_id=TEMPLATE_ID,
    )


def reader_fixture(
    *,
    repository_failure: BaseException | None = None,
    profile_failure: BaseException | None = None,
    consent_failure: BaseException | None = None,
    include_projection: bool = True,
    now: datetime = NOW,
) -> tuple[
    EnrolledFaceTemplateReader,
    UnitOfWorkFactory,
    MutableClock,
    TemplateRepository,
]:
    templates = TemplateRepository(
        (projection(),) if include_projection else (),
        repository_failure,
    )
    profiles = ProfileRepository(profile(), profile_failure)
    factory = UnitOfWorkFactory(templates, profiles)
    clock = MutableClock(now)
    clock.factory = factory
    reader = EnrolledFaceTemplateReader(
        factory,
        ConsentPortBoundary(consent_receipt(), consent_failure),
        clock,
    )
    return reader, factory, clock, templates


@pytest.mark.asyncio
async def test_snapshot_samples_trusted_clock_only_after_uow_lock_entry() -> None:
    reader, factory, clock, _templates = reader_fixture(include_projection=False)
    await factory.entry_lock.acquire()

    task = asyncio.create_task(
        reader.snapshot(household_id=HOUSEHOLD_ID, model_version=MODEL_VERSION)
    )
    try:
        uow = await factory.created_uows.get()
        await uow.enter_started.wait()
        assert clock.calls == []

        clock.value = NOW + timedelta(seconds=3)
        factory.entry_lock.release()
        snapshot = await task
    finally:
        if factory.entry_lock.locked():
            factory.entry_lock.release()
        if not task.done():
            task.cancel()
        await asyncio.gather(task, return_exceptions=True)

    assert snapshot.observed_at == NOW + timedelta(seconds=3)
    assert uow.entered is True
    assert uow.exited is True
    assert uow.rollbacks == 1


@pytest.mark.asyncio
async def test_revalidate_uses_post_lock_time_and_denies_deadline_before_read() -> None:
    reader, factory, clock, templates = reader_fixture(include_projection=False)
    snapshot = await reader.snapshot(
        household_id=HOUSEHOLD_ID,
        model_version=MODEL_VERSION,
    )
    assert templates.read_times == [NOW]
    first_uow = factory.created_uows.get_nowait()
    assert first_uow is factory.uows[0]
    await factory.entry_lock.acquire()

    task = asyncio.create_task(reader.revalidate(snapshot))
    try:
        revalidation_uow = await factory.created_uows.get()
        await revalidation_uow.enter_started.wait()
        assert clock.calls == [NOW]

        clock.value = snapshot.expires_at
        factory.entry_lock.release()
        with pytest.raises(
            EnrolledFaceTemplatesDenied,
            match="^enrolled_face_templates_snapshot_expired$",
        ):
            await task
    finally:
        if factory.entry_lock.locked():
            factory.entry_lock.release()
        if not task.done():
            task.cancel()
        await asyncio.gather(task, return_exceptions=True)

    assert templates.read_times == [NOW]
    assert clock.calls == [NOW, snapshot.expires_at]
    assert revalidation_uow.exited is True


@pytest.mark.asyncio
async def test_successful_revalidation_uses_separate_uow_and_never_renews_snapshot() -> None:
    reader, factory, clock, templates = reader_fixture(include_projection=False)
    snapshot = await reader.snapshot(
        household_id=HOUSEHOLD_ID,
        model_version=MODEL_VERSION,
    )

    clock.value = NOW + timedelta(seconds=4)
    revalidated = await reader.revalidate(snapshot)

    assert revalidated == snapshot
    assert revalidated.observed_at == NOW
    assert revalidated.expires_at == NOW + timedelta(seconds=10)
    assert len(factory.uows) == 2
    assert factory.uows[0] is not factory.uows[1]
    assert factory.max_active_count == 1
    assert [uow.rollbacks for uow in factory.uows] == [1, 1]
    assert [uow.exited for uow in factory.uows] == [True, True]
    assert templates.read_times == [NOW, NOW + timedelta(seconds=4)]


FailureBoundary = Literal["repository", "profile", "consent"]


@pytest.mark.asyncio
@pytest.mark.parametrize("boundary", ["repository", "profile", "consent"])
@pytest.mark.parametrize("error_type", [TypeError, ValueError, RuntimeError, MemoryError])
async def test_unrelated_collaborator_failures_propagate_with_original_identity(
    boundary: FailureBoundary,
    error_type: type[Exception],
) -> None:
    error = error_type(f"{boundary}-failure")
    reader, _factory, _clock, _templates = reader_fixture(
        repository_failure=error if boundary == "repository" else None,
        profile_failure=error if boundary == "profile" else None,
        consent_failure=error if boundary == "consent" else None,
    )

    with pytest.raises(error_type) as caught:
        await reader.snapshot(household_id=HOUSEHOLD_ID, model_version=MODEL_VERSION)

    assert caught.value is error


@pytest.mark.asyncio
@pytest.mark.parametrize("boundary", ["repository", "profile", "consent"])
@pytest.mark.parametrize(
    "error_type",
    [asyncio.CancelledError, GeneratorExit, KeyboardInterrupt, SystemExit],
)
async def test_cancellation_and_control_flow_propagate_with_original_identity(
    boundary: FailureBoundary,
    error_type: type[BaseException],
) -> None:
    error = error_type(f"{boundary}-control-flow")
    reader, _factory, _clock, _templates = reader_fixture(
        repository_failure=error if boundary == "repository" else None,
        profile_failure=error if boundary == "profile" else None,
        consent_failure=error if boundary == "consent" else None,
    )

    with pytest.raises(error_type) as caught:
        await reader.snapshot(household_id=HOUSEHOLD_ID, model_version=MODEL_VERSION)

    assert caught.value is error


@pytest.mark.asyncio
async def test_expected_consent_denial_becomes_controlled_reader_denial() -> None:
    denial = ConsentDenied("current_consent_required")
    reader, _factory, _clock, _templates = reader_fixture(consent_failure=denial)

    with pytest.raises(
        EnrolledFaceTemplatesDenied,
        match="^enrolled_face_templates_consent_invalid$",
    ) as caught:
        await reader.snapshot(household_id=HOUSEHOLD_ID, model_version=MODEL_VERSION)

    assert caught.value.__cause__ is denial
