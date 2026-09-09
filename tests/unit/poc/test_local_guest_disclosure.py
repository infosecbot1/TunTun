from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from typing import cast
from uuid import UUID

import pytest
from tuntun_core.adapters.poc.local_guest_disclosure import (
    LocalGuestDisclosureCollector,
)
from tuntun_core.bootstrap.installed_live_cloud import GuestCloudDisclosureCeremony
from tuntun_core.domain.profile import GuestConsentPurpose, GuestDisclosureChallenge

HOUSEHOLD_ID = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
DEVICE_ID = UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")
SESSION_ID = UUID("cccccccc-cccc-4ccc-8ccc-cccccccccccc")
PRESENTATION_IDS = (
    UUID("11111111-1111-4111-8111-111111111111"),
    UUID("22222222-2222-4222-8222-222222222222"),
    UUID("33333333-3333-4333-8333-333333333333"),
)
PURPOSES: tuple[GuestConsentPurpose, ...] = (
    "cloud_stt",
    "cloud_reasoning",
    "cloud_tts",
)
NOW = datetime(2026, 9, 9, 12, tzinfo=UTC)


class _Prompt:
    def __init__(
        self,
        decisions: tuple[str, ...] = ("yes", "yes", "yes"),
        *,
        presentation_result: object = None,
    ) -> None:
        self.decisions = iter(decisions)
        self.presentation_result = presentation_result
        self.events: list[tuple[str, GuestConsentPurpose, str]] = []

    async def present(self, *, purpose: GuestConsentPurpose, text: str) -> object:
        self.events.append(("present", purpose, text))
        return self.presentation_result

    async def decide(self, *, purpose: GuestConsentPurpose, text: str) -> str:
        self.events.append(("decide", purpose, text))
        return next(self.decisions)


class _Presentations:
    def __init__(self, ids: tuple[UUID, ...] = PRESENTATION_IDS) -> None:
        self._ids = iter(ids)
        self.calls: list[
            tuple[UUID, UUID, UUID, GuestConsentPurpose, str]
        ] = []

    async def record_presentation(
        self,
        *,
        household_id: UUID,
        device_id: UUID,
        context_session_id: UUID,
        purpose: GuestConsentPurpose,
        disclosure_version: str,
    ) -> UUID:
        self.calls.append(
            (
                household_id,
                device_id,
                context_session_id,
                purpose,
                disclosure_version,
            )
        )
        return next(self._ids)


def _challenge(
    purpose: GuestConsentPurpose,
    presentation_id: UUID,
    *,
    household_id: UUID = HOUSEHOLD_ID,
    session_id: UUID = SESSION_ID,
) -> GuestDisclosureChallenge:
    return GuestDisclosureChallenge(
        id=UUID("dddddddd-dddd-4ddd-8ddd-dddddddddddd"),
        household_id=household_id,
        session_id=session_id,
        purpose=purpose,
        disclosure_version="phase1-disclosure-v1",
        state="open",
        issued_at=NOW,
        expires_at=NOW + timedelta(minutes=2),
        consumed_at=None,
        presentation_receipt_id=presentation_id,
        commitment_key_id="guest-consent-v1",
        challenge_hmac=b"h" * 32,
    )


@pytest.mark.asyncio
async def test_local_ceremony_interleaves_three_bilingual_disclosures_and_decisions() -> None:
    prompt = _Prompt()
    presentations = _Presentations()
    collector = LocalGuestDisclosureCollector(prompt, presentations)

    ceremony = await collector.collect(
        household_id=HOUSEHOLD_ID,
        device_id=DEVICE_ID,
        context_session_id=SESSION_ID,
        disclosure_version="phase1-disclosure-v1",
    )

    assert type(ceremony) is GuestCloudDisclosureCeremony
    for purpose, expected_id in zip(PURPOSES, PRESENTATION_IDS, strict=True):
        presentation_id = await ceremony.presenter.present_disclosure(
            household_id=HOUSEHOLD_ID,
            session_id=SESSION_ID,
            purpose=purpose,
            disclosure_version="phase1-disclosure-v1",
        )
        assert presentation_id == expected_id
        assert await ceremony.responder.respond_to_challenge(
            _challenge(purpose, presentation_id)
        ) == "yes"

    assert [(kind, purpose) for kind, purpose, _text in prompt.events] == [
        (kind, purpose)
        for purpose in PURPOSES
        for kind in ("present", "decide")
    ]
    for _kind, _purpose, text in prompt.events:
        assert "OpenAI" in text
        assert any("\u0900" <= character <= "\u097f" for character in text)
    tts_text = " ".join(text for _kind, purpose, text in prompt.events if purpose == "cloud_tts")
    assert "AI-generated voice" in tts_text
    assert [call[3] for call in presentations.calls] == list(PURPOSES)
    assert all(
        call[:3] == (HOUSEHOLD_ID, DEVICE_ID, SESSION_ID)
        and call[4] == "phase1-disclosure-v1"
        for call in presentations.calls
    )


@pytest.mark.asyncio
async def test_local_ceremony_decline_is_exact_and_terminal() -> None:
    prompt = _Prompt(("no",))
    collector = LocalGuestDisclosureCollector(prompt, _Presentations())
    ceremony = await collector.collect(
        household_id=HOUSEHOLD_ID,
        device_id=DEVICE_ID,
        context_session_id=SESSION_ID,
        disclosure_version="phase1-disclosure-v1",
    )
    presentation_id = await ceremony.presenter.present_disclosure(
        household_id=HOUSEHOLD_ID,
        session_id=SESSION_ID,
        purpose="cloud_stt",
        disclosure_version="phase1-disclosure-v1",
    )

    assert await ceremony.responder.respond_to_challenge(
        _challenge("cloud_stt", presentation_id)
    ) == "no"
    with pytest.raises(PermissionError, match="local_guest_disclosure_unavailable"):
        await ceremony.presenter.present_disclosure(
            household_id=HOUSEHOLD_ID,
            session_id=SESSION_ID,
            purpose="cloud_reasoning",
            disclosure_version="phase1-disclosure-v1",
        )


@pytest.mark.asyncio
async def test_local_ceremony_rejects_substituted_challenge_before_prompting() -> None:
    prompt = _Prompt()
    collector = LocalGuestDisclosureCollector(prompt, _Presentations())
    ceremony = await collector.collect(
        household_id=HOUSEHOLD_ID,
        device_id=DEVICE_ID,
        context_session_id=SESSION_ID,
        disclosure_version="phase1-disclosure-v1",
    )
    presentation_id = await ceremony.presenter.present_disclosure(
        household_id=HOUSEHOLD_ID,
        session_id=SESSION_ID,
        purpose="cloud_stt",
        disclosure_version="phase1-disclosure-v1",
    )

    with pytest.raises(PermissionError, match="local_guest_disclosure_unavailable"):
        await ceremony.responder.respond_to_challenge(
            _challenge(
                "cloud_stt",
                presentation_id,
                session_id=UUID("eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee"),
            )
        )

    assert [event[0] for event in prompt.events] == ["present"]


@pytest.mark.asyncio
async def test_local_collector_is_one_session_one_use() -> None:
    collector = LocalGuestDisclosureCollector(_Prompt(), _Presentations())
    await collector.collect(
        household_id=HOUSEHOLD_ID,
        device_id=DEVICE_ID,
        context_session_id=SESSION_ID,
        disclosure_version="phase1-disclosure-v1",
    )

    with pytest.raises(PermissionError, match="local_guest_disclosure_unavailable"):
        await collector.collect(
            household_id=HOUSEHOLD_ID,
            device_id=DEVICE_ID,
            context_session_id=SESSION_ID,
            disclosure_version="phase1-disclosure-v1",
        )


def test_local_collector_rejects_non_async_prompt_port() -> None:
    class InvalidPrompt:
        def present(self, **_kwargs: object) -> None:
            return None

        def decide(self, **_kwargs: object) -> str:
            return "yes"

    with pytest.raises(TypeError, match="local guest disclosure prompt required"):
        LocalGuestDisclosureCollector(InvalidPrompt(), _Presentations())


def test_local_collector_rejects_missing_durable_presentation_writer() -> None:
    with pytest.raises(
        TypeError,
        match="local guest disclosure presentation writer required",
    ):
        LocalGuestDisclosureCollector(_Prompt(), object())


@pytest.mark.asyncio
async def test_local_ceremony_requires_prompt_to_acknowledge_presentation_exactly() -> None:
    prompt = _Prompt(presentation_result=True)
    presentations = _Presentations()
    collector = LocalGuestDisclosureCollector(prompt, presentations)
    ceremony = await collector.collect(
        household_id=HOUSEHOLD_ID,
        device_id=DEVICE_ID,
        context_session_id=SESSION_ID,
        disclosure_version="phase1-disclosure-v1",
    )

    with pytest.raises(PermissionError, match="local_guest_disclosure_unavailable"):
        await ceremony.presenter.present_disclosure(
            household_id=HOUSEHOLD_ID,
            session_id=SESSION_ID,
            purpose="cloud_stt",
            disclosure_version="phase1-disclosure-v1",
        )

    assert [event[0] for event in prompt.events] == ["present"]
    assert presentations.calls == []


@pytest.mark.asyncio
async def test_local_ceremony_preserves_cancellation_and_terminalizes() -> None:
    class CancellingPrompt(_Prompt):
        async def present(self, *, purpose: GuestConsentPurpose, text: str) -> None:
            self.events.append(("present", purpose, text))
            raise asyncio.CancelledError

    prompt = CancellingPrompt()
    presentations = _Presentations()
    collector = LocalGuestDisclosureCollector(prompt, presentations)
    ceremony = await collector.collect(
        household_id=HOUSEHOLD_ID,
        device_id=DEVICE_ID,
        context_session_id=SESSION_ID,
        disclosure_version="phase1-disclosure-v1",
    )

    with pytest.raises(asyncio.CancelledError):
        await ceremony.presenter.present_disclosure(
            household_id=HOUSEHOLD_ID,
            session_id=SESSION_ID,
            purpose="cloud_stt",
            disclosure_version="phase1-disclosure-v1",
        )
    with pytest.raises(PermissionError, match="local_guest_disclosure_unavailable"):
        await ceremony.presenter.present_disclosure(
            household_id=HOUSEHOLD_ID,
            session_id=SESSION_ID,
            purpose="cloud_stt",
            disclosure_version="phase1-disclosure-v1",
        )
    assert presentations.calls == []


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("field", "value"),
    (
        ("household_id", UUID(int=0)),
        ("device_id", UUID(int=0)),
        ("context_session_id", UUID(int=0)),
        ("disclosure_version", cast(str, object())),
    ),
)
async def test_local_collector_rejects_noncanonical_scope(
    field: str,
    value: object,
) -> None:
    values: dict[str, object] = {
        "household_id": HOUSEHOLD_ID,
        "device_id": DEVICE_ID,
        "context_session_id": SESSION_ID,
        "disclosure_version": "phase1-disclosure-v1",
    }
    values[field] = value

    with pytest.raises(PermissionError, match="local_guest_disclosure_unavailable"):
        await LocalGuestDisclosureCollector(_Prompt(), _Presentations()).collect(  # type: ignore[arg-type]
            **values
        )


@pytest.mark.asyncio
async def test_local_ceremony_rejects_undurable_or_replayed_presentation_id() -> None:
    presentations = _Presentations((PRESENTATION_IDS[0], PRESENTATION_IDS[0]))
    collector = LocalGuestDisclosureCollector(_Prompt(), presentations)
    ceremony = await collector.collect(
        household_id=HOUSEHOLD_ID,
        device_id=DEVICE_ID,
        context_session_id=SESSION_ID,
        disclosure_version="phase1-disclosure-v1",
    )
    presentation_id = await ceremony.presenter.present_disclosure(
        household_id=HOUSEHOLD_ID,
        session_id=SESSION_ID,
        purpose="cloud_stt",
        disclosure_version="phase1-disclosure-v1",
    )
    assert await ceremony.responder.respond_to_challenge(
        _challenge("cloud_stt", presentation_id)
    ) == "yes"

    with pytest.raises(PermissionError, match="local_guest_disclosure_unavailable"):
        await ceremony.presenter.present_disclosure(
            household_id=HOUSEHOLD_ID,
            session_id=SESSION_ID,
            purpose="cloud_reasoning",
            disclosure_version="phase1-disclosure-v1",
        )
