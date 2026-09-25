"""Existing-interface regression: one persona must not observe a second identity."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path
from uuid import uuid4

import pytest
from tuntun_contracts.identity import IdentityDecision, IdentityStatus
from tuntun_core.bootstrap.container import _ProductionSearchTurnAuthorityProvider
from tuntun_core.services.context_builder import ContextBuilder
from tuntun_core.services.persona_builder import PersonaBuilder
from tuntun_core.services.personalized_turn_context import (
    PersonalizedTurnContextProvider,
    SessionLanguageRegistry,
    TranscribedTurn,
)
from tuntun_core.services.sessions.manager import SessionManager
from tuntun_core.services.sessions.turn_coordinator import TurnCoordinator

from tests.fixtures.search_answer_path import answer_fixture
from tests.integration.api.test_guest_bootstrap import _Budget, _Reachy
from tests.integration.search.test_search_status_budget_writes import database, route_clock

pytest_plugins = ("tests.fixtures.budget",)
pytestmark = pytest.mark.asyncio
__all__ = ["database", "route_clock"]


class _NoDispatch:
    def __init__(self, fixture):
        pass

    def build_for(self, **kwargs):
        raise AssertionError("baseline cannot dispatch provider execution")


class _Identity:
    def __init__(self, subject, now):
        self.subject, self.now, self.calls = subject, now, 0

    async def require_current_for_turn(self, turn):
        self.calls += 1
        return IdentityDecision(
            status=IdentityStatus.VERIFIED,
            subject_id=self.subject,
            reason_code="synthetic-context-race",
            expires_at=self.now + timedelta(seconds=30),
        )


async def test_personalization_and_search_do_not_observe_two_identities(
    database, route_clock, catalog, budget_evidence
):
    async def forbidden(payload):
        raise AssertionError("baseline cannot call a provider")

    async with answer_fixture(
        database,
        route_clock,
        catalog,
        budget_evidence,
        invoke=forbidden,
        orchestrators=_NoDispatch,
        subject_mode="unprepared",
    ) as f:
        assert f.capture is None and f.provider_context is None
        assert f.bridge._subject_source is None and f.bridge._subject_preparation is None
        # The shared SQL fixture admits an unused turn. Retire only that genuine
        # empty binding before the real manager admits this regression's turn.
        assert f.workflow._handoff.current is None and f.bridge._slot is None
        fixture_binding = f.tracker.require_active_turn(
            household_id=f.admission.household_id, turn_id=f.admission.turn_id
        )
        f.tracker.seal_turn(fixture_binding).require_drained()
        f.tracker.retire_turn(fixture_binding)
        sessions = SessionManager(
            TurnCoordinator(
                _Budget(),
                _Reachy(),
                f.clock,
                privacy_authority=f.privacy,
                operations=f.tracker,
            )
        )
        admission = await sessions.open(f.adult.household_id, uuid4(), context_session_id=uuid4())
        identity = _Identity(f.adult.id, f.clock.now())
        profiles = f.identity_services.profiles
        authority = _ProductionSearchTurnAuthorityProvider(
            sessions=sessions,
            identity=identity,
            profiles=profiles,
            uow_factory=database.factory,
            privacy_authority=f.privacy,
            consent_evidence=f.identity_services.consent_evidence,
            clock=f.clock,
            status=f.bridge,
        )
        f.bridge._configure_subject_source(authority)
        provider = PersonalizedTurnContextProvider(
            sessions,
            identity,
            profiles,
            SessionLanguageRegistry(),
            ContextBuilder(PersonaBuilder.from_directory(Path("prompts"))),
            f.clock,
            search_subjects=authority,
        )
        sessions.register_session_ended_handler(provider.on_session_ended)
        try:
            context = await provider.prepare(
                admission.turn_id, TranscribedTurn("current synthetic weather", "en")
            )
            assert identity.calls == 1
            identity.subject = uuid4()
            result = failure = None
            try:
                result = await authority.prepare(
                    turn_id=admission.turn_id, provider_context=context
                )
            except Exception as error:
                failure = error
            assert identity.calls == 1, "search reread identity after persona A was constructed"
            assert failure is None
            assert result.subject_id == f.adult.id
        finally:
            await sessions.finish(admission.turn_id)
