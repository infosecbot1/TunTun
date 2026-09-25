from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
import tuntun_core.bootstrap.installed_live_cloud as installed_live_cloud
from tuntun_core.bootstrap.installed_live_cloud import (
    GuestCloudDisclosureCeremony,
    InstalledGuestLiveAdmissionEvidence,
    InstalledGuestLiveAdmissionService,
    InstalledGuestLiveContext,
    ReachyGuestDisclosureCeremonyAdapter,
)
from tuntun_core.bootstrap.live_voice import GuestVoiceContextAdmission
from tuntun_core.domain.profile import (
    GuestConsentPurpose,
    GuestDisclosureChallenge,
    GuestSessionConsentReceipt,
)
from tuntun_core.services.identity.guest_cloud_consent import (
    GuestCloudConsentBootstrapResult,
)

HOUSEHOLD_ID = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
DEVICE_ID = UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")
CONTEXT_ID = UUID("cccccccc-cccc-4ccc-8ccc-cccccccccccc")
NOW = datetime(2026, 9, 9, 12, tzinfo=UTC)
PURPOSES: tuple[GuestConsentPurpose, ...] = (
    "cloud_stt",
    "cloud_reasoning",
    "cloud_tts",
)


class _Resolver:
    def __init__(self, events: list[str]) -> None:
        self.events = events

    async def resolve(self) -> InstalledGuestLiveContext:
        self.events.append("resolve")
        return InstalledGuestLiveContext(
            household_id=HOUSEHOLD_ID,
            device_id=DEVICE_ID,
            context_session_id=CONTEXT_ID,
            owner_generation=7,
        )


class _Sessions:
    def __init__(
        self,
        events: list[str],
        *,
        context_result: object = None,
        abort_result: object = None,
        cleanup_error: BaseException | None = None,
    ) -> None:
        self.events = events
        self.context_result = context_result
        self.abort_result = abort_result
        self.cleanup_error = cleanup_error

    async def open_context(
        self,
        household_id: UUID,
        *,
        context_session_id: UUID,
    ) -> object:
        assert (household_id, context_session_id) == (
            HOUSEHOLD_ID,
            CONTEXT_ID,
        )
        self.events.append("open_context")
        if self.context_result is not None:
            return self.context_result
        return GuestVoiceContextAdmission(
            household_id=household_id,
            device_id=DEVICE_ID,
            context_session_id=context_session_id,
        )

    async def open(self, *args: object, **kwargs: object) -> object:
        raise AssertionError("local admission must not open a physical turn")

    async def finish(self, turn_id: UUID) -> object:
        raise AssertionError("local admission must not finish a physical turn")

    async def cancel(self, turn_id: UUID, reason: str) -> None:
        raise AssertionError("local admission must not cancel a physical turn")

    async def abort_context(self) -> object:
        self.events.append("abort_context")
        if self.cleanup_error is not None:
            raise self.cleanup_error
        return self.abort_result

    async def close_context(self) -> bool:
        self.events.append("close")
        if self.cleanup_error is not None:
            raise self.cleanup_error
        return True


class _SessionFactory:
    def __init__(self, events: list[str], sessions: _Sessions) -> None:
        self.events = events
        self.sessions = sessions

    def __call__(self, context: InstalledGuestLiveContext) -> _Sessions:
        assert context.household_id == HOUSEHOLD_ID
        assert context.device_id == DEVICE_ID
        assert context.context_session_id == CONTEXT_ID
        self.events.append("session_factory")
        return self.sessions


class _Responder:
    async def respond_to_challenge(self, challenge: GuestDisclosureChallenge) -> str:
        del challenge
        return "haan"


class _PresentationSource:
    def __init__(
        self,
        presentations: tuple[tuple[GuestConsentPurpose, UUID], ...],
    ) -> None:
        self._presentations = presentations

    async def present_disclosure(
        self,
        *,
        household_id: UUID,
        session_id: UUID,
        purpose: GuestConsentPurpose,
        disclosure_version: str,
    ) -> UUID:
        assert household_id == HOUSEHOLD_ID
        assert session_id == CONTEXT_ID
        assert disclosure_version == "phase1-disclosure-v1"
        return dict(self._presentations)[purpose]


class _Collector:
    def __init__(
        self,
        events: list[str],
        presentations: tuple[tuple[GuestConsentPurpose, UUID], ...],
        *,
        failure: BaseException | None = None,
    ) -> None:
        self.events = events
        self.presentations = presentations
        self.failure = failure

    async def collect(
        self,
        *,
        household_id: UUID,
        device_id: UUID,
        context_session_id: UUID,
        disclosure_version: str,
    ) -> GuestCloudDisclosureCeremony:
        assert (household_id, device_id, context_session_id) == (
            HOUSEHOLD_ID,
            DEVICE_ID,
            CONTEXT_ID,
        )
        assert disclosure_version == "phase1-disclosure-v1"
        self.events.append("collect")
        if self.failure is not None:
            raise self.failure
        return GuestCloudDisclosureCeremony(
            presenter=_PresentationSource(self.presentations),
            responder=_Responder(),
        )


class _Consents:
    def __init__(
        self,
        events: list[str],
        result: GuestCloudConsentBootstrapResult,
        *,
        failure: BaseException | None = None,
    ) -> None:
        self.events = events
        self.result = result
        self.failure = failure

    async def accept_session_cloud(self, *args: object, **kwargs: object) -> object:
        assert args == (HOUSEHOLD_ID, CONTEXT_ID)
        assert kwargs["disclosure_version"] == "phase1-disclosure-v1"
        assert callable(getattr(kwargs["presenter"], "present_disclosure", None))
        assert kwargs["now"] == NOW
        self.events.append("consent")
        if self.failure is not None:
            raise self.failure
        return self.result


class _Clock:
    def now(self) -> datetime:
        return NOW


def _presentations() -> tuple[tuple[GuestConsentPurpose, UUID], ...]:
    return tuple((purpose, uuid4()) for purpose in PURPOSES)


class _ReachyPresentationCollector:
    def __init__(
        self,
        results: tuple[object, ...],
        *,
        failure: BaseException | None = None,
    ) -> None:
        self.results = results
        self.failure = failure
        self.calls: list[tuple[UUID, UUID, UUID, GuestConsentPurpose, str]] = []

    async def collect_presentation(
        self,
        *,
        household_id: UUID,
        device_id: UUID,
        context_session_id: UUID,
        purpose: GuestConsentPurpose,
        disclosure_version: str,
    ) -> object:
        index = len(self.calls)
        self.calls.append(
            (household_id, device_id, context_session_id, purpose, disclosure_version)
        )
        if self.failure is not None:
            raise self.failure
        return self.results[index]


class _ReachyResponseCollector:
    def __init__(
        self,
        result: object = "yes",
        *,
        failure: BaseException | None = None,
    ) -> None:
        self.result = result
        self.failure = failure
        self.calls: list[tuple[UUID, UUID, UUID, GuestDisclosureChallenge, str]] = []

    async def collect_response(
        self,
        *,
        household_id: UUID,
        device_id: UUID,
        context_session_id: UUID,
        challenge: GuestDisclosureChallenge,
        disclosure_version: str,
    ) -> object:
        self.calls.append(
            (
                household_id,
                device_id,
                context_session_id,
                challenge,
                disclosure_version,
            )
        )
        if self.failure is not None:
            raise self.failure
        return self.result


def _challenge_for(
    purpose: GuestConsentPurpose,
    presentation_id: UUID,
) -> GuestDisclosureChallenge:
    return GuestDisclosureChallenge(
        id=uuid4(),
        household_id=HOUSEHOLD_ID,
        session_id=CONTEXT_ID,
        purpose=purpose,
        disclosure_version="phase1-disclosure-v1",
        state="open",
        issued_at=NOW,
        expires_at=NOW + timedelta(minutes=2),
        consumed_at=None,
        presentation_receipt_id=presentation_id,
        commitment_key_id="receipt-v1",
        challenge_hmac=b"c" * 32,
    )


@pytest.mark.asyncio
async def test_reachy_ceremony_adapter_binds_presentations_to_the_exact_responder() -> None:
    presentations = _presentations()
    collector = _ReachyPresentationCollector(tuple(presentations))
    response_collector = _ReachyResponseCollector()
    adapter = ReachyGuestDisclosureCeremonyAdapter(
        presentation_collector=collector,
        response_collector=response_collector,
    )

    ceremony = await adapter.collect(
        household_id=HOUSEHOLD_ID,
        device_id=DEVICE_ID,
        context_session_id=CONTEXT_ID,
        disclosure_version="phase1-disclosure-v1",
    )

    assert type(ceremony) is GuestCloudDisclosureCeremony
    observed: list[tuple[GuestConsentPurpose, UUID]] = []
    for purpose in PURPOSES:
        presentation_id = await ceremony.presenter.present_disclosure(
            household_id=HOUSEHOLD_ID,
            session_id=CONTEXT_ID,
            purpose=purpose,
            disclosure_version="phase1-disclosure-v1",
        )
        observed.append(
            (
                purpose,
                presentation_id,
            )
        )
        assert (
            await ceremony.responder.respond_to_challenge(_challenge_for(purpose, presentation_id))
            == "yes"
        )
    assert tuple(observed) == presentations
    assert collector.calls == [
        (HOUSEHOLD_ID, DEVICE_ID, CONTEXT_ID, purpose, "phase1-disclosure-v1")
        for purpose in PURPOSES
    ]
    assert [call[3].purpose for call in response_collector.calls] == list(PURPOSES)
    with pytest.raises(
        PermissionError,
        match="^installed_guest_cloud_admission_unavailable$",
    ):
        await ceremony.presenter.present_disclosure(
            household_id=HOUSEHOLD_ID,
            session_id=CONTEXT_ID,
            purpose="cloud_tts",
            disclosure_version="phase1-disclosure-v1",
        )
    assert len(collector.calls) == 3
    assert repr(adapter) == "ReachyGuestDisclosureCeremonyAdapter()"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("field", "invalid"),
    (
        ("household_id", UUID(int=0)),
        ("device_id", UUID(int=0)),
        ("context_session_id", UUID(int=0)),
        ("disclosure_version", "phase2-disclosure-v1"),
    ),
)
async def test_reachy_ceremony_adapter_rejects_untrusted_scope_before_collection(
    field: str,
    invalid: object,
) -> None:
    collector = _ReachyPresentationCollector(tuple(_presentations()))
    adapter = ReachyGuestDisclosureCeremonyAdapter(
        presentation_collector=collector,
        response_collector=_ReachyResponseCollector(),
    )
    values: dict[str, Any] = {
        "household_id": HOUSEHOLD_ID,
        "device_id": DEVICE_ID,
        "context_session_id": CONTEXT_ID,
        "disclosure_version": "phase1-disclosure-v1",
    }
    values[field] = invalid

    with pytest.raises(
        PermissionError,
        match="^installed_guest_cloud_admission_unavailable$",
    ):
        await adapter.collect(**values)

    assert collector.calls == []


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("field", "invalid"),
    (
        ("household_id", UUID("eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee")),
        ("session_id", UUID("eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee")),
        ("purpose", "cloud_reasoning"),
        ("disclosure_version", "phase2-disclosure-v1"),
    ),
)
async def test_bound_reachy_presenter_rejects_scope_or_order_and_becomes_terminal(
    field: str,
    invalid: object,
) -> None:
    collector = _ReachyPresentationCollector(tuple(_presentations()))
    ceremony = await ReachyGuestDisclosureCeremonyAdapter(
        presentation_collector=collector,
        response_collector=_ReachyResponseCollector(),
    ).collect(
        household_id=HOUSEHOLD_ID,
        device_id=DEVICE_ID,
        context_session_id=CONTEXT_ID,
        disclosure_version="phase1-disclosure-v1",
    )
    values: dict[str, Any] = {
        "household_id": HOUSEHOLD_ID,
        "session_id": CONTEXT_ID,
        "purpose": "cloud_stt",
        "disclosure_version": "phase1-disclosure-v1",
    }
    values[field] = invalid

    with pytest.raises(
        PermissionError,
        match="^installed_guest_cloud_admission_unavailable$",
    ):
        await ceremony.presenter.present_disclosure(**values)
    with pytest.raises(
        PermissionError,
        match="^installed_guest_cloud_admission_unavailable$",
    ):
        await ceremony.presenter.present_disclosure(
            household_id=HOUSEHOLD_ID,
            session_id=CONTEXT_ID,
            purpose="cloud_stt",
            disclosure_version="phase1-disclosure-v1",
        )

    assert collector.calls == []


@pytest.mark.asyncio
async def test_bound_reachy_presenter_rejects_duplicate_receipt_and_becomes_terminal() -> None:
    duplicate_id = uuid4()
    collector = _ReachyPresentationCollector(
        (
            ("cloud_stt", duplicate_id),
            ("cloud_reasoning", duplicate_id),
            ("cloud_tts", uuid4()),
        )
    )
    ceremony = await ReachyGuestDisclosureCeremonyAdapter(
        presentation_collector=collector,
        response_collector=_ReachyResponseCollector(),
    ).collect(
        household_id=HOUSEHOLD_ID,
        device_id=DEVICE_ID,
        context_session_id=CONTEXT_ID,
        disclosure_version="phase1-disclosure-v1",
    )

    first_id = await ceremony.presenter.present_disclosure(
        household_id=HOUSEHOLD_ID,
        session_id=CONTEXT_ID,
        purpose="cloud_stt",
        disclosure_version="phase1-disclosure-v1",
    )
    assert first_id == duplicate_id
    assert (
        await ceremony.responder.respond_to_challenge(_challenge_for("cloud_stt", first_id))
        == "yes"
    )
    with pytest.raises(
        PermissionError,
        match="^installed_guest_cloud_admission_unavailable$",
    ):
        await ceremony.presenter.present_disclosure(
            household_id=HOUSEHOLD_ID,
            session_id=CONTEXT_ID,
            purpose="cloud_reasoning",
            disclosure_version="phase1-disclosure-v1",
        )
    with pytest.raises(
        PermissionError,
        match="^installed_guest_cloud_admission_unavailable$",
    ):
        await ceremony.presenter.present_disclosure(
            household_id=HOUSEHOLD_ID,
            session_id=CONTEXT_ID,
            purpose="cloud_reasoning",
            disclosure_version="phase1-disclosure-v1",
        )

    assert len(collector.calls) == 2


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "mutation",
    (
        {"household_id": UUID("eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee")},
        {"session_id": UUID("eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee")},
        {"purpose": "cloud_reasoning"},
        {"disclosure_version": "other-v1"},
        {"presentation_receipt_id": UUID("eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee")},
        {"state": "accepted"},
    ),
)
async def test_bound_reachy_responder_rejects_mismatched_challenge_and_latches(
    mutation: dict[str, object],
) -> None:
    presentations = _presentations()
    response_collector = _ReachyResponseCollector()
    ceremony = await ReachyGuestDisclosureCeremonyAdapter(
        presentation_collector=_ReachyPresentationCollector(tuple(presentations)),
        response_collector=response_collector,
    ).collect(
        household_id=HOUSEHOLD_ID,
        device_id=DEVICE_ID,
        context_session_id=CONTEXT_ID,
        disclosure_version="phase1-disclosure-v1",
    )
    presentation_id = await ceremony.presenter.present_disclosure(
        household_id=HOUSEHOLD_ID,
        session_id=CONTEXT_ID,
        purpose="cloud_stt",
        disclosure_version="phase1-disclosure-v1",
    )
    challenge = _challenge_for("cloud_stt", presentation_id).model_copy(update=mutation)

    with pytest.raises(
        PermissionError,
        match="^installed_guest_cloud_admission_unavailable$",
    ):
        await ceremony.responder.respond_to_challenge(challenge)
    with pytest.raises(
        PermissionError,
        match="^installed_guest_cloud_admission_unavailable$",
    ):
        await ceremony.responder.respond_to_challenge(_challenge_for("cloud_stt", presentation_id))

    assert response_collector.calls == []


@pytest.mark.asyncio
@pytest.mark.parametrize("result", ("no", "silence", object()))
async def test_bound_reachy_responder_declines_or_rejects_then_blocks_later_purposes(
    result: object,
) -> None:
    presentations = _presentations()
    response_collector = _ReachyResponseCollector(result)
    ceremony = await ReachyGuestDisclosureCeremonyAdapter(
        presentation_collector=_ReachyPresentationCollector(tuple(presentations)),
        response_collector=response_collector,
    ).collect(
        household_id=HOUSEHOLD_ID,
        device_id=DEVICE_ID,
        context_session_id=CONTEXT_ID,
        disclosure_version="phase1-disclosure-v1",
    )
    presentation_id = await ceremony.presenter.present_disclosure(
        household_id=HOUSEHOLD_ID,
        session_id=CONTEXT_ID,
        purpose="cloud_stt",
        disclosure_version="phase1-disclosure-v1",
    )

    if result == "no":
        assert (
            await ceremony.responder.respond_to_challenge(
                _challenge_for("cloud_stt", presentation_id)
            )
            == "no"
        )
    else:
        with pytest.raises(
            PermissionError,
            match="^installed_guest_cloud_admission_unavailable$",
        ):
            await ceremony.responder.respond_to_challenge(
                _challenge_for("cloud_stt", presentation_id)
            )
    with pytest.raises(
        PermissionError,
        match="^installed_guest_cloud_admission_unavailable$",
    ):
        await ceremony.presenter.present_disclosure(
            household_id=HOUSEHOLD_ID,
            session_id=CONTEXT_ID,
            purpose="cloud_reasoning",
            disclosure_version="phase1-disclosure-v1",
        )


@pytest.mark.asyncio
async def test_bound_reachy_responder_requires_presentation_first() -> None:
    response_collector = _ReachyResponseCollector()
    ceremony = await ReachyGuestDisclosureCeremonyAdapter(
        presentation_collector=_ReachyPresentationCollector(tuple(_presentations())),
        response_collector=response_collector,
    ).collect(
        household_id=HOUSEHOLD_ID,
        device_id=DEVICE_ID,
        context_session_id=CONTEXT_ID,
        disclosure_version="phase1-disclosure-v1",
    )

    with pytest.raises(
        PermissionError,
        match="^installed_guest_cloud_admission_unavailable$",
    ):
        await ceremony.responder.respond_to_challenge(_challenge_for("cloud_stt", uuid4()))

    assert response_collector.calls == []


@pytest.mark.parametrize("dependency", ("presentation_collector", "response_collector"))
def test_reachy_ceremony_adapter_rejects_invalid_dependencies(dependency: str) -> None:
    values: dict[str, object] = {
        "presentation_collector": _ReachyPresentationCollector(tuple(_presentations())),
        "response_collector": _ReachyResponseCollector(),
    }
    values[dependency] = object()

    with pytest.raises(
        TypeError,
        match="^installed Reachy disclosure ceremony dependency required$",
    ):
        ReachyGuestDisclosureCeremonyAdapter(**values)


@pytest.mark.asyncio
async def test_reachy_ceremony_adapter_sanitizes_invalid_or_failed_collection() -> None:
    for collector in (
        _ReachyPresentationCollector((object(),)),
        _ReachyPresentationCollector(
            (object(),),
            failure=OSError("private Reachy address"),
        ),
    ):
        adapter = ReachyGuestDisclosureCeremonyAdapter(
            presentation_collector=collector,
            response_collector=_ReachyResponseCollector(),
        )

        ceremony = await adapter.collect(
            household_id=HOUSEHOLD_ID,
            device_id=DEVICE_ID,
            context_session_id=CONTEXT_ID,
            disclosure_version="phase1-disclosure-v1",
        )

        with pytest.raises(PermissionError) as captured:
            await ceremony.presenter.present_disclosure(
                household_id=HOUSEHOLD_ID,
                session_id=CONTEXT_ID,
                purpose="cloud_stt",
                disclosure_version="phase1-disclosure-v1",
            )

        assert str(captured.value) == "installed_guest_cloud_admission_unavailable"
        assert captured.value.__cause__ is None
        assert "private" not in repr(captured.value)
        with pytest.raises(
            PermissionError,
            match="^installed_guest_cloud_admission_unavailable$",
        ):
            await ceremony.presenter.present_disclosure(
                household_id=HOUSEHOLD_ID,
                session_id=CONTEXT_ID,
                purpose="cloud_stt",
                disclosure_version="phase1-disclosure-v1",
            )
        assert len(collector.calls) == 1


@pytest.mark.asyncio
async def test_reachy_ceremony_adapter_preserves_cancellation_and_process_control() -> None:
    for failure in (asyncio.CancelledError(), SystemExit(7)):
        collector = _ReachyPresentationCollector(
            (object(),),
            failure=failure,
        )
        adapter = ReachyGuestDisclosureCeremonyAdapter(
            presentation_collector=collector,
            response_collector=_ReachyResponseCollector(),
        )

        ceremony = await adapter.collect(
            household_id=HOUSEHOLD_ID,
            device_id=DEVICE_ID,
            context_session_id=CONTEXT_ID,
            disclosure_version="phase1-disclosure-v1",
        )
        with pytest.raises(type(failure)):
            await ceremony.presenter.present_disclosure(
                household_id=HOUSEHOLD_ID,
                session_id=CONTEXT_ID,
                purpose="cloud_stt",
                disclosure_version="phase1-disclosure-v1",
            )
        with pytest.raises(
            PermissionError,
            match="^installed_guest_cloud_admission_unavailable$",
        ):
            await ceremony.presenter.present_disclosure(
                household_id=HOUSEHOLD_ID,
                session_id=CONTEXT_ID,
                purpose="cloud_stt",
                disclosure_version="phase1-disclosure-v1",
            )
        assert len(collector.calls) == 1


def _consent_result(
    presentations: tuple[tuple[GuestConsentPurpose, UUID], ...],
) -> GuestCloudConsentBootstrapResult:
    challenges: list[GuestDisclosureChallenge] = []
    receipts: list[GuestSessionConsentReceipt] = []
    for purpose, presentation_id in presentations:
        challenge_id = uuid4()
        challenge = GuestDisclosureChallenge(
            id=challenge_id,
            household_id=HOUSEHOLD_ID,
            session_id=CONTEXT_ID,
            purpose=purpose,
            disclosure_version="phase1-disclosure-v1",
            state="open",
            issued_at=NOW,
            expires_at=NOW + timedelta(minutes=2),
            consumed_at=None,
            presentation_receipt_id=presentation_id,
            commitment_key_id="receipt-v1",
            challenge_hmac=b"c" * 32,
        )
        challenges.append(challenge)
        receipts.append(
            GuestSessionConsentReceipt(
                id=uuid4(),
                household_id=HOUSEHOLD_ID,
                session_id=CONTEXT_ID,
                challenge_id=challenge_id,
                presentation_receipt_id=presentation_id,
                purpose=purpose,
                disclosure_version="phase1-disclosure-v1",
                granted=True,
                issued_at=NOW,
                expires_at=NOW + timedelta(minutes=5),
                revoked_at=None,
                commitment_key_id="receipt-v1",
                receipt_hmac=b"r" * 32,
            )
        )
    return GuestCloudConsentBootstrapResult(tuple(challenges), tuple(receipts))


def _service(
    *,
    events: list[str],
    sessions: _Sessions,
    collector_failure: BaseException | None = None,
    consent_failure: BaseException | None = None,
    consent_result: GuestCloudConsentBootstrapResult | None = None,
) -> InstalledGuestLiveAdmissionService:
    presentations = _presentations()
    return InstalledGuestLiveAdmissionService(
        context_resolver=_Resolver(events),
        session_factory=_SessionFactory(events, sessions),
        disclosure_collector=_Collector(
            events,
            presentations,
            failure=collector_failure,
        ),
        guest_cloud_consents=_Consents(
            events,
            consent_result or _consent_result(presentations),
            failure=consent_failure,
        ),
        clock=_Clock(),
    )


@pytest.mark.asyncio
async def test_admission_uses_only_provider_free_context_before_returning() -> None:
    events: list[str] = []
    sessions = _Sessions(events)
    admission = await _service(events=events, sessions=sessions).admit()

    assert events == ["resolve", "session_factory", "open_context", "collect", "consent"]
    assert admission.sessions is sessions
    assert type(admission.evidence) is InstalledGuestLiveAdmissionEvidence
    evidence = admission.evidence
    assert evidence.household_id == HOUSEHOLD_ID
    assert evidence.device_id == DEVICE_ID
    assert evidence.context_session_id == CONTEXT_ID
    assert evidence.owner_generation == 7
    assert evidence.disclosure_version == "phase1-disclosure-v1"
    assert len(evidence.consent_receipt_ids) == 3


@pytest.mark.asyncio
@pytest.mark.parametrize("failure_at", ("collector", "consent"))
async def test_admission_failure_cancels_ceremony_and_is_content_free(
    failure_at: str,
) -> None:
    events: list[str] = []
    sessions = _Sessions(events)
    service = _service(
        events=events,
        sessions=sessions,
        collector_failure=(OSError("private-edge-address") if failure_at == "collector" else None),
        consent_failure=(OSError("private-database-path") if failure_at == "consent" else None),
    )

    with pytest.raises(PermissionError) as captured:
        await service.admit()

    assert str(captured.value) == "installed_guest_cloud_admission_unavailable"
    assert "private" not in repr(captured.value)
    assert events[-1] == "abort_context"
    assert "finish" not in events


@pytest.mark.asyncio
async def test_admission_preserves_cancellation_while_observing_session_cleanup() -> None:
    events: list[str] = []
    sessions = _Sessions(events)
    service = _service(
        events=events,
        sessions=sessions,
        collector_failure=asyncio.CancelledError(),
    )

    with pytest.raises(asyncio.CancelledError):
        await service.admit()

    assert events[-1] == "abort_context"


@pytest.mark.asyncio
async def test_admission_preserves_process_control_exceptions_after_cleanup() -> None:
    events: list[str] = []
    sessions = _Sessions(events)
    service = _service(
        events=events,
        sessions=sessions,
        collector_failure=SystemExit(9),
    )

    with pytest.raises(SystemExit, match="9"):
        await service.admit()

    assert events[-1] == "abort_context"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "context_result",
    (
        object(),
        GuestVoiceContextAdmission(UUID(int=99), DEVICE_ID, CONTEXT_ID),
        GuestVoiceContextAdmission(HOUSEHOLD_ID, UUID(int=99), CONTEXT_ID),
        GuestVoiceContextAdmission(HOUSEHOLD_ID, DEVICE_ID, UUID(int=99)),
    ),
)
async def test_admission_rejects_malformed_context_and_attempts_abort(
    context_result: object,
) -> None:
    events: list[str] = []
    sessions = _Sessions(events, context_result=context_result)

    with pytest.raises(
        PermissionError,
        match="^installed_guest_cloud_admission_unavailable$",
    ):
        await _service(events=events, sessions=sessions).admit()

    assert events == ["resolve", "session_factory", "open_context", "abort_context"]


@pytest.mark.asyncio
async def test_admission_cleanup_failure_never_replaces_or_leaks_primary_failure() -> None:
    events: list[str] = []
    sessions = _Sessions(
        events,
        cleanup_error=OSError("private-cleanup-path"),
    )
    service = _service(
        events=events,
        sessions=sessions,
        collector_failure=ValueError("private-input"),
    )

    with pytest.raises(PermissionError) as captured:
        await service.admit()

    assert str(captured.value) == "installed_guest_cloud_admission_unavailable"
    assert "private" not in repr(captured.value)
    assert events[-1] == "abort_context"


@pytest.mark.asyncio
@pytest.mark.parametrize("abort_result", (False, True, object()))
async def test_admission_rejects_invalid_abort_result_and_preserves_primary(
    abort_result: object,
) -> None:
    events: list[str] = []
    sessions = _Sessions(events, abort_result=abort_result)
    failure = asyncio.CancelledError("caller cancelled")
    with pytest.raises(asyncio.CancelledError) as captured:
        await _service(events=events, sessions=sessions, collector_failure=failure).admit()
    assert captured.value is failure
    assert "installed guest cloud admission cleanup failed" in failure.__notes__
    assert events[-1] == "abort_context"


@pytest.mark.asyncio
async def test_admission_observes_abort_to_completion_under_repeated_cancellation() -> None:
    started, release = asyncio.Event(), asyncio.Event()
    events: list[str] = []

    class GatedSessions(_Sessions):
        async def abort_context(self) -> None:
            self.events.append("abort_started")
            started.set()
            await release.wait()
            self.events.append("abort_finished")

    failure = asyncio.CancelledError("primary cancellation")
    service = _service(events=events, sessions=GatedSessions(events), collector_failure=failure)
    task = asyncio.create_task(service.admit())
    try:
        await asyncio.wait_for(started.wait(), 2)
        task.cancel("second cancellation")
        await asyncio.sleep(0)
        assert not task.done()
        release.set()
        with pytest.raises(asyncio.CancelledError) as captured:
            await task
        assert captured.value is failure
        assert events[-1] == "abort_finished"
    finally:
        release.set()
        if not task.done():
            task.cancel()
        await asyncio.gather(task, return_exceptions=True)


@pytest.mark.parametrize("field", ("household_id", "device_id", "context_session_id"))
@pytest.mark.parametrize("value", (UUID(int=0), "00000000-0000-0000-0000-000000000001", 1))
def test_context_admission_requires_exact_nonzero_uuid(field: str, value: object) -> None:
    fields: dict[str, Any] = {
        "household_id": HOUSEHOLD_ID,
        "device_id": DEVICE_ID,
        "context_session_id": CONTEXT_ID,
    }
    fields[field] = value
    with pytest.raises(ValueError, match="live_voice_context_admission_invalid"):
        GuestVoiceContextAdmission(**fields)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "method", ("open_context", "abort_context", "open", "finish", "cancel", "close_context")
)
async def test_admission_requires_both_context_and_turn_session_ports(method: str) -> None:
    events: list[str] = []
    sessions = _Sessions(events)
    setattr(sessions, method, None)
    with pytest.raises(PermissionError, match="installed_guest_cloud_admission_unavailable"):
        await _service(events=events, sessions=sessions).admit()
    assert events == ["resolve", "session_factory"]


@pytest.mark.asyncio
async def test_admission_rejects_revoked_consent_evidence_and_cancels_context() -> None:
    events: list[str] = []
    sessions = _Sessions(events)
    presentations = _presentations()
    valid = _consent_result(presentations)
    revoked = valid.receipts[0].model_copy(update={"revoked_at": NOW})
    result = GuestCloudConsentBootstrapResult(
        valid.challenges,
        (revoked, valid.receipts[1], valid.receipts[2]),
    )
    service = InstalledGuestLiveAdmissionService(
        context_resolver=_Resolver(events),
        session_factory=_SessionFactory(events, sessions),
        disclosure_collector=_Collector(events, presentations),
        guest_cloud_consents=_Consents(events, result),
        clock=_Clock(),
    )

    with pytest.raises(
        PermissionError,
        match="^installed_guest_cloud_admission_unavailable$",
    ):
        await service.admit()

    assert events[-1] == "abort_context"
    assert "finish" not in events


@pytest.mark.asyncio
async def test_admission_timeout_is_content_free_and_cancels_open_session(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class BlockingCollector(_Collector):
        async def collect(self, **kwargs: object) -> GuestCloudDisclosureCeremony:
            del kwargs
            self.events.append("collect")
            await asyncio.Event().wait()
            raise AssertionError("unreachable")

    events: list[str] = []
    sessions = _Sessions(events)
    presentations = _presentations()
    monkeypatch.setattr(installed_live_cloud, "_ADMISSION_TIMEOUT_SECONDS", 0.01)
    service = InstalledGuestLiveAdmissionService(
        context_resolver=_Resolver(events),
        session_factory=_SessionFactory(events, sessions),
        disclosure_collector=BlockingCollector(events, presentations),
        guest_cloud_consents=_Consents(events, _consent_result(presentations)),
        clock=_Clock(),
    )

    with pytest.raises(PermissionError) as captured:
        await service.admit()

    assert str(captured.value) == "installed_guest_cloud_admission_unavailable"
    assert events[-1] == "abort_context"


@pytest.mark.parametrize(
    "dependency",
    (
        "context_resolver",
        "session_factory",
        "disclosure_collector",
        "guest_cloud_consents",
        "clock",
    ),
)
def test_admission_rejects_missing_dependencies(dependency: str) -> None:
    events: list[str] = []
    sessions = _Sessions(events)
    values: dict[str, Any] = {
        "context_resolver": _Resolver(events),
        "session_factory": _SessionFactory(events, sessions),
        "disclosure_collector": _Collector(events, _presentations()),
        "guest_cloud_consents": _Consents(events, _consent_result(_presentations())),
        "clock": _Clock(),
    }
    values[dependency] = object()

    with pytest.raises(TypeError, match="^installed guest cloud admission dependency required$"):
        InstalledGuestLiveAdmissionService(**values)


def test_admission_rejects_async_session_factories() -> None:
    class AsyncFactory:
        async def __call__(self, *_args: object) -> object:
            return object()

    events: list[str] = []
    sessions = _Sessions(events)
    values: dict[str, Any] = {
        "context_resolver": _Resolver(events),
        "session_factory": _SessionFactory(events, sessions),
        "disclosure_collector": _Collector(events, _presentations()),
        "guest_cloud_consents": _Consents(events, _consent_result(_presentations())),
        "clock": _Clock(),
    }
    for dependency in ("session_factory",):
        rejected = dict(values)
        rejected[dependency] = AsyncFactory()
        with pytest.raises(
            TypeError,
            match="^installed guest cloud admission dependency required$",
        ):
            InstalledGuestLiveAdmissionService(**rejected)
