"""Qualify answer-fixture capture without claiming durable resource cleanup."""

from __future__ import annotations

from dataclasses import replace

import pytest
from tuntun_core.bootstrap.container import _ProductionSearchTurnAuthorityProvider
from tuntun_core.services.search.workflow import SearchTurnAuthorityContext

from tests.fixtures.search_answer_path import answer_fixture
from tests.integration.search.test_search_existing_subject_capture_fixture import _NoDispatch
from tests.integration.search.test_search_status_budget_writes import (
    _snapshot,
    database,
    route_clock,
)
from tests.integration.search.test_search_subject_capture_fixture import _assert_terminal_capture

pytest_plugins = ("tests.fixtures.budget",)
pytestmark = pytest.mark.asyncio
__all__ = ["database", "route_clock"]


async def _forbidden(payload):
    raise AssertionError("answer capture qualification cannot dispatch")


async def test_answer_capture_uses_existing_encrypted_adult_and_exact_source(
    database, route_clock, catalog, budget_evidence
):
    async with answer_fixture(
        database,
        route_clock,
        catalog,
        budget_evidence,
        invoke=_forbidden,
        orchestrators=_NoDispatch,
        subject_mode="captured",
    ) as f:
        before = await _snapshot(database)
        capture = f.capture
        assert capture is not None and capture.setup_complete
        assert f.subject_mode == "captured"
        assert capture.adult is f.adult
        assert type(capture.source) is _ProductionSearchTurnAuthorityProvider
        assert capture.source is f.bridge._subject_source
        assert f.workflow._authority_provider is capture.source
        assert capture.source._profiles is f.identity_services.profiles
        assert capture.source._consent_evidence is f.identity_services.consent_evidence
        assert capture.source_privacy is f.privacy is f.tracker.authority
        assert f.sessions is capture.sessions
        assert f.sessions.active is f.admission
        assert f.admission.one_turn_context is False
        assert f.provider_context is capture.context
        assert f.originals is capture.originals
        assert f.bridge._subject_for_context(f.admission.turn_id, f.provider_context) is f.subject
        preparation = f.bridge._subject_preparation
        with pytest.raises(PermissionError):
            f.bridge._subject_for_context(f.admission.turn_id, replace(f.provider_context))
        assert f.bridge._subject_preparation is preparation
        assert f.subject.subject_id == f.adult.id
        assert f.subject.subject_authority_generation == f.adult.authority_generation
        async with database.factory() as original:
            rows = await original.run_sync(
                lambda tx: tuple(
                    tuple(row)
                    for row in tx.exec_driver_sql(
                        "SELECT id,household_id,encrypted_display_label FROM subjects"
                    ).fetchall()
                )
            )
            await original.rollback()
        assert original.terminal_release_complete
        assert rows == (
            (str(f.adult.id), str(f.adult.household_id), f.adult.encrypted_display_label),
        )
        authority = await capture.source.prepare(
            turn_id=f.admission.turn_id, provider_context=f.provider_context
        )
        assert type(authority) is SearchTurnAuthorityContext
        assert authority.subject_id == f.adult.id
        assert authority.subject_authority_generation == f.subject.subject_authority_generation
        assert authority.reasoning.consent_receipt_ids
        assert f.workflow._handoff.current is None and f.bridge._slot is None
        assert await _snapshot(database) == before
    _assert_terminal_capture(database, capture)
    assert capture.record is None
    assert await _snapshot(database) == before


@pytest.mark.parametrize("explicit", [False, True])
async def test_answer_unprepared_mode_does_not_preinstall_or_replace_a_source(
    database, route_clock, catalog, budget_evidence, explicit
):
    options = {"subject_mode": "unprepared"} if explicit else {}
    async with answer_fixture(
        database,
        route_clock,
        catalog,
        budget_evidence,
        invoke=_forbidden,
        orchestrators=_NoDispatch,
        **options,
    ) as f:
        before = await _snapshot(database)
        assert f.subject_mode == "unprepared"
        assert f.capture is None and f.provider_context is None
        assert f.bridge._subject_source is f.bridge._subject_preparation is None
        assert f.workflow._handoff.current is None and f.bridge._slot is None
        assert f.originals == []
        binding = f.tracker.require_active_turn(
            household_id=f.admission.household_id, turn_id=f.admission.turn_id
        )
        # The unused admission has no manager/capture to close. Its actual
        # drain proves this test may retire only that empty admission.
        f.tracker.seal_turn(binding).require_drained()
        f.tracker.retire_turn(binding)
        assert f.tracker._turns == {}
    assert f.capture is None and f.provider_context is None
    assert f.bridge._subject_source is f.bridge._subject_preparation is None
    assert database.additional_cleanup_tasks == database.additional_cleanup_errors == []
    assert await _snapshot(database) == before
