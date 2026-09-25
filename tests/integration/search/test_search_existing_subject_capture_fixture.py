"""Qualify existing-adult capture separately from answer-fixture activation."""

from __future__ import annotations

import sys
from contextlib import asynccontextmanager
from dataclasses import replace
from uuid import uuid4

import pytest
from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
from tuntun_core.bootstrap.container import _ProductionSearchTurnAuthorityProvider
from tuntun_core.domain.profile import ConsentPurpose, ProfileClass
from tuntun_core.services.personalized_turn_context import ProviderTurnContext
from tuntun_core.services.search.workflow import SearchTurnAuthorityContext
from tuntun_core.services.sessions.manager import SessionAdmission

from tests.fixtures import search_subject_capture as capture_fixture
from tests.fixtures.search_answer_path import answer_fixture
from tests.identity_support import task1_test_identity_keys
from tests.integration.search.test_search_status_budget_writes import (
    _snapshot,
    database,
    route_clock,
)
from tests.integration.search.test_search_subject_capture_fixture import _assert_terminal_capture

pytest_plugins = ("tests.fixtures.budget",)
pytestmark = pytest.mark.asyncio
__all__ = ["database", "route_clock"]


class _NoDispatch:
    def __init__(self, fixture):
        self.fixture = fixture

    def build_for(self, **kwargs):
        raise AssertionError("existing-adult capture cannot construct provider execution")


@asynccontextmanager
async def _existing_adult_case(database, route_clock, catalog, budget_evidence):
    async def forbidden(payload):
        raise AssertionError("existing-adult capture cannot dispatch a provider request")

    async with answer_fixture(
        database,
        route_clock,
        catalog,
        budget_evidence,
        invoke=forbidden,
        orchestrators=_NoDispatch,
    ) as f:
        # This default remains unprepared. Retire exactly its genuine unused
        # tracker admission before the capture helper opens its own session.
        assert f.workflow._handoff.current is None and f.bridge._slot is None
        assert f.bridge._subject_source is None and f.bridge._subject_preparation is None
        unused = f.tracker.require_active_turn(
            household_id=f.admission.household_id, turn_id=f.admission.turn_id
        )
        f.tracker.seal_turn(unused).require_drained()
        f.tracker.retire_turn(unused)
        admission = SessionAdmission(
            household_id=f.adult.household_id,
            turn_id=uuid4(),
            context_session_id=uuid4(),
            one_turn_context=False,
        )
        yield f, admission


def _capture_inputs(f, admission, originals):
    return dict(
        database=f.database,
        clock=f.clock,
        bridge=f.bridge,
        tracker=f.tracker,
        admission=admission,
        originals=originals,
        subject_id=f.adult.id,
        profile_source=f.identity_services.profiles,
        consent_evidence=f.identity_services.consent_evidence,
        expected_display_label="Synthetic adult",
    )


async def test_prepare_existing_adult_rereads_current_profile_and_keeps_exact_capture_roots(
    database, route_clock, catalog, budget_evidence
):
    prepare = getattr(capture_fixture, "prepare_existing_search_subject_capture", None)
    assert callable(prepare), "existing-adult capture preparation API is required"
    async with _existing_adult_case(database, route_clock, catalog, budget_evidence) as (
        f,
        admission,
    ):
        before = await _snapshot(database)
        process_binding = f.bridge._process_binding
        originals = []
        original = database.factory()
        originals.append(original)
        async with original:
            current = await original.profiles.get_scoped(f.adult.household_id, f.adult.id)
            await original.rollback()
        assert original.terminal_release_complete
        assert original.transaction_outcome.state == "rolled_back"
        assert f.adult.current_consent_receipt_ids == ()
        assert len(current.current_consent_receipt_ids) == 2 and current != f.adult

        capture = await prepare(**_capture_inputs(f, admission, originals))
        try:
            assert type(capture) is capture_fixture.CapturedSearchSubject
            assert capture.database is database and capture.clock is f.clock
            assert capture.bridge is f.bridge and capture.tracker is f.tracker
            assert capture.originals is originals
            assert capture.source_privacy is f.privacy and f.tracker.authority is f.privacy
            assert capture.sessions._coordinator.privacy_authority is f.privacy
            assert capture.sessions._coordinator.operations is f.tracker
            assert capture.admission == admission == capture.sessions.active
            assert capture.adult == current and capture.adult is not f.adult
            assert capture.adult.active and capture.adult.revoked_at is None
            assert capture.adult.profile_class is ProfileClass.ADULT
            keys = task1_test_identity_keys()
            crypto = ProfileCrypto(keys.profile.root_key, key_id=keys.profile.key_id)
            assert (
                crypto.open_display_label(
                    current.household_id,
                    current.id,
                    current.version,
                    capture.adult.encrypted_display_label,
                )
                == "Synthetic adult"
            )
            assert type(capture.source) is _ProductionSearchTurnAuthorityProvider
            assert f.bridge._subject_source is capture.source
            assert capture.source._sessions is capture.sessions
            assert capture.source._uow_factory is database.factory
            assert capture.source._profiles is f.identity_services.profiles
            assert capture.source._consent_evidence is f.identity_services.consent_evidence
            assert capture.source._privacy_authority is f.privacy
            assert capture.source._status is f.bridge
            assert capture.source._context_producer is capture.provider
            assert capture.provider._profiles is f.identity_services.profiles
            assert capture.provider._search_subjects is capture.source
            assert type(capture.context) is ProviderTurnContext
            assert f.bridge._subject_preparation.context is capture.context
            assert (
                f.bridge._subject_for_context(admission.turn_id, capture.context) is capture.subject
            )
            assert capture.subject.subject_id == current.id
            assert capture.subject.household_id == current.household_id
            assert capture.subject.turn_id == admission.turn_id
            assert capture.subject.context_session_id == admission.context_session_id
            assert capture.subject.subject_authority_generation == current.authority_generation
            assert capture.subject.profile_class is ProfileClass.ADULT
            assert capture.source._identity.calls == 1
            with pytest.raises(PermissionError):
                f.bridge._subject_for_context(admission.turn_id, replace(capture.context))
            assert f.bridge._process_binding is process_binding
            assert process_binding._lease is database.process_lease
            assert process_binding._factory is database.factory
            assert process_binding._database == database.path
            assert process_binding._epoch == database.process_epoch
            assert capture.setup_complete and not capture.session_finished
            assert any(item is capture for item in capture_fixture._CAPTURE_FIXTURE_CUSTODY)
            assert capture.setup_originals
            assert all(item.terminal_release_complete for item in capture.setup_originals)
            assert all(
                item.transaction_outcome.state == "rolled_back" for item in capture.setup_originals
            )
            assert capture.record is None and capture.finish_task is None
            snapshot = dict(await _snapshot(database))
            assert len(snapshot["subjects"]) == 1
            assert snapshot["subjects"][0][0:2] == (str(current.id), str(current.household_id))
            assert snapshot["search_status_current"] == snapshot["search_status_route_index"] == ()
            assert await _snapshot(database) == before
        finally:
            await capture_fixture.close_search_subject_capture(
                capture, record=capture.record, primary=sys.exception()
            )
        _assert_terminal_capture(database, capture)
        assert await _snapshot(database) == before


async def test_existing_adult_source_prepares_real_authority_with_persisted_consent(
    database, route_clock, catalog, budget_evidence
):
    existing_capture = getattr(capture_fixture, "existing_search_subject_capture", None)
    assert callable(existing_capture), "existing-adult capture context-manager API is required"
    async with _existing_adult_case(database, route_clock, catalog, budget_evidence) as (
        f,
        admission,
    ):
        before = await _snapshot(database)
        cloud = await f.identity_services.consents.require_current_hmac_valid(
            f.adult.household_id, f.adult.id, ConsentPurpose.CLOUD_REASONING, f.clock.now()
        )
        assert cloud.granted and cloud.purpose is ConsentPurpose.CLOUD_REASONING
        async with existing_capture(**_capture_inputs(f, admission, [])) as capture:
            authority = await capture.source.prepare(
                turn_id=admission.turn_id, provider_context=capture.context
            )
            assert type(authority) is SearchTurnAuthorityContext
            assert authority.subject_id == capture.subject.subject_id == cloud.subject_id
            assert authority.household_id == admission.household_id == cloud.household_id
            assert authority.turn_id == admission.turn_id
            assert authority.session_id == admission.context_session_id
            assert authority.subject_authority_generation == capture.adult.authority_generation
            assert authority.profile_class is ProfileClass.ADULT
            assert authority.identity_state == "identified"
            assert authority.privacy_generation == f.privacy.current_generation
            assert authority.reasoning.consent_receipt_ids == (cloud.id,)
            assert cloud.id in capture.adult.current_consent_receipt_ids
            assert authority.reasoning.subject_id == cloud.subject_id
            assert authority.reasoning.household_id == cloud.household_id
            assert authority.reasoning.session_id == admission.context_session_id
            assert authority.reasoning.turn_id == admission.turn_id
            assert authority.reasoning.privacy_receipt_id == f.privacy.receipt_id_for(
                f.privacy.current_generation
            )
            assert (
                f.bridge._subject_for_context(admission.turn_id, capture.context) is capture.subject
            )
            assert capture.source._identity.calls == 1
            assert capture.source._consent_evidence is f.identity_services.consent_evidence
            assert f.workflow._handoff.current is None and f.bridge._slot is None
            assert await _snapshot(database) == before
        _assert_terminal_capture(database, capture)
        assert await _snapshot(database) == before


async def test_existing_adult_capture_preserves_primary_error_through_actual_session_finish(
    database, route_clock, catalog, budget_evidence
):
    existing_capture = getattr(capture_fixture, "existing_search_subject_capture", None)
    assert callable(existing_capture), "existing-adult capture context-manager API is required"
    async with _existing_adult_case(database, route_clock, catalog, budget_evidence) as (
        f,
        admission,
    ):
        before = await _snapshot(database)
        primary = RuntimeError("deliberate existing-adult capture body failure")
        with pytest.raises(RuntimeError) as caught:
            async with existing_capture(**_capture_inputs(f, admission, [])) as capture:
                assert capture.sessions.active == admission
                raise primary
        assert caught.value is primary
        _assert_terminal_capture(database, capture)
        assert not capture.provider._languages.contains(admission.context_session_id)
        assert f.workflow._handoff.current is None and f.bridge._slot is None
        assert await _snapshot(database) == before


async def test_existing_adult_capture_rejects_closed_passed_privacy_without_writes_or_custody(
    database, route_clock, catalog, budget_evidence
):
    prepare = getattr(capture_fixture, "prepare_existing_search_subject_capture", None)
    assert callable(prepare), "existing-adult capture preparation API is required"
    async with _existing_adult_case(database, route_clock, catalog, budget_evidence) as (
        f,
        admission,
    ):
        f.privacy.close_and_capture()
        before, observation = await _snapshot(database), f.privacy.state_snapshot()
        custody_before = tuple(capture_fixture._CAPTURE_FIXTURE_CUSTODY)
        process_binding = f.bridge._process_binding
        originals = []
        with pytest.raises(PermissionError, match="^privacy_authority_closed$"):
            await prepare(**_capture_inputs(f, admission, originals))
        assert f.privacy.is_closed and f.privacy.state_snapshot() == observation
        assert f.tracker.authority is f.privacy
        assert tuple(capture_fixture._CAPTURE_FIXTURE_CUSTODY) == custody_before
        assert f.bridge._process_binding is process_binding
        assert f.bridge._subject_source is None and f.bridge._subject_preparation is None
        assert f.bridge._slot is None and f.workflow._handoff.current is None
        assert originals == []
        assert database.additional_cleanup_tasks == database.additional_cleanup_errors == []
        assert not database.factory._transaction_lock.locked()
        assert database.factory._active_owner is None
        assert not database.factory.terminal_cleanup_quarantined
        database.process_lease.require_held()
        assert await _snapshot(database) == before
