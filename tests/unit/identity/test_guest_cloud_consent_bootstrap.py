from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any, cast
from uuid import UUID

import pytest
from tuntun_core.domain.profile import GuestDisclosureChallenge
from tuntun_core.services.identity.consent import ConsentDenied, GuestSessionConsentService
from tuntun_core.services.identity.guest_cloud_consent import GuestCloudConsentBootstrapService

HOUSEHOLD_ID = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
SESSION_ID = UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")
PRESENTATION_ID = UUID("cccccccc-cccc-4ccc-8ccc-cccccccccccc")
CHALLENGE_ID = UUID("dddddddd-dddd-4ddd-8ddd-dddddddddddd")
OTHER_ID = UUID("eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee")
NOW = datetime(2026, 9, 9, 12, tzinfo=UTC)


class _Clock:
    def now(self) -> datetime:
        return NOW


class _Presenter:
    async def present_disclosure(self, **kwargs: object) -> UUID:
        del kwargs
        return PRESENTATION_ID


class _Responder:
    def __init__(self) -> None:
        self.calls: list[GuestDisclosureChallenge] = []

    async def respond_to_challenge(self, challenge: GuestDisclosureChallenge) -> str:
        self.calls.append(challenge)
        return "yes"


def _challenge() -> GuestDisclosureChallenge:
    return GuestDisclosureChallenge(
        id=CHALLENGE_ID,
        household_id=HOUSEHOLD_ID,
        session_id=SESSION_ID,
        purpose="cloud_stt",
        disclosure_version="phase1-disclosure-v1",
        state="open",
        issued_at=NOW,
        expires_at=NOW + timedelta(minutes=2),
        consumed_at=None,
        presentation_receipt_id=PRESENTATION_ID,
        commitment_key_id="receipt-v1",
        challenge_hmac=b"c" * 32,
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "mutation",
    (
        {"id": UUID(int=0)},
        {"household_id": OTHER_ID},
        {"session_id": OTHER_ID},
        {"purpose": "cloud_tts"},
        {"disclosure_version": "other-v1"},
        {"presentation_receipt_id": OTHER_ID},
        {"state": "accepted"},
        {"issued_at": NOW + timedelta(microseconds=1)},
        {"expires_at": NOW},
        {"consumed_at": NOW},
    ),
)
async def test_bootstrap_rejects_malformed_issued_challenge_before_listening(
    monkeypatch: pytest.MonkeyPatch,
    mutation: dict[str, object],
) -> None:
    guest_consents = GuestSessionConsentService(
        cast(Any, object()),
        cast(Any, object()),
        cast(Any, object()),
    )
    malformed = _challenge().model_copy(update=mutation)

    async def issue_challenge(*args: object, **kwargs: object) -> GuestDisclosureChallenge:
        del args, kwargs
        return malformed

    monkeypatch.setattr(guest_consents, "issue_challenge", issue_challenge)
    responder = _Responder()
    service = GuestCloudConsentBootstrapService(
        guest_consents=guest_consents,
        clock=_Clock(),
    )

    with pytest.raises(ConsentDenied, match="^guest_disclosure_challenge_mismatch$"):
        await service.accept_session_cloud(
            HOUSEHOLD_ID,
            SESSION_ID,
            disclosure_version="phase1-disclosure-v1",
            presenter=_Presenter(),
            responder=responder,
            now=NOW,
        )

    assert responder.calls == []
