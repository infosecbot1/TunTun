from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import pytest
from tuntun_contracts.base import Commitment
from tuntun_core.domain.profile import ConsentPurpose, ProfileClass
from tuntun_core.services.identity.consent import ConsentDenied
from tuntun_core.services.search.route_authorization import SearchConsentAuthorizer, SearchDenied

NOW = datetime(2026, 8, 27, 12, 0, tzinfo=UTC)


class ConsentRepo:
    def __init__(self) -> None:
        self.lookup_calls = 0

    async def require_current(self, subject_id, purpose, now):
        self.lookup_calls += 1
        assert purpose is ConsentPurpose.WEB_SEARCH
        assert subject_id == UUID(int=55)
        assert now == NOW
        return UUID(int=56), 1


def commitment() -> Commitment:
    return Commitment(
        algorithm="HMAC-SHA-256",
        key_id="fixture-v1",
        value_b64="A" * 43 + "=",
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("profile_class", "identity_state"),
    [
        (ProfileClass.K2, "identified"),
        (ProfileClass.N1, "identified"),
        (ProfileClass.GUEST, "guest"),
        (ProfileClass.GUEST, "anonymous_restricted"),
        (ProfileClass.GUEST, "uncertain"),
        (ProfileClass.GUEST, "conflicting"),
        (ProfileClass.GUEST, "stale_profile"),
    ],
)
async def test_search_authorizer_classifies_child_guest_before_consent(
    profile_class: ProfileClass,
    identity_state: str,
) -> None:
    repo = ConsentRepo()
    authorizer = SearchConsentAuthorizer(repo, clock=lambda: NOW)
    with pytest.raises(SearchDenied, match="actor_ineligible"):
        await authorizer.require_adult_web_search(
            profile_class=profile_class,
            identity_state=identity_state,
            subject_id=UUID(int=55),
        )
    assert repo.lookup_calls == 0


@pytest.mark.asyncio
async def test_adult_subject_uses_canonical_web_search_consent() -> None:
    repo = ConsentRepo()
    receipt_id, generation = await SearchConsentAuthorizer(
        repo,
        clock=lambda: NOW,
    ).require_adult_web_search(
        profile_class=ProfileClass.ADULT,
        identity_state="identified",
        subject_id=UUID(int=55),
    )
    assert (receipt_id, generation) == (UUID(int=56), 1)
    assert repo.lookup_calls == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("identity_state", ["forged", "IDENTIFIED", "", None, object()])
async def test_search_authorizer_only_allows_exact_identified_identity_state(
    identity_state: Any,
) -> None:
    repo = ConsentRepo()
    authorizer = SearchConsentAuthorizer(repo, clock=lambda: NOW)

    with pytest.raises(SearchDenied, match="actor_ineligible"):
        await authorizer.require_adult_web_search(
            profile_class=ProfileClass.ADULT,
            identity_state=identity_state,
            subject_id=UUID(int=55),
        )

    assert repo.lookup_calls == 0


@pytest.mark.asyncio
@pytest.mark.parametrize("profile_class", [ProfileClass.K2, ProfileClass.N1])
async def test_guardian_cannot_create_child_search_consent(
    profile_class: ProfileClass,
) -> None:
    with pytest.raises(ConsentDenied, match="web_search_adult_self_consent_required"):
        SearchConsentAuthorizer.require_grant_actor(
            profile_class=profile_class,
            subject_id=UUID(int=11),
            actor_id=UUID(int=22),
            purpose=ConsentPurpose.WEB_SEARCH,
        )
