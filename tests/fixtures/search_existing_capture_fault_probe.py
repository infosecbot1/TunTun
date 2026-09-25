"""Existing-adult setup holds are retained until exact normal child-process exit."""

from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path

import pytest
from tuntun_contracts.identity import PersonaProjection
from tuntun_core.adapters.sqlcipher.identity_repositories import SqlProfileRepository
from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
from tuntun_core.domain.profile import ProfileClass
from tuntun_testing.fake_clock import FakeClock

from tests.fixtures import search_subject_capture as support
from tests.fixtures.budget import budget_evidence, catalog
from tests.fixtures.search_capture_fault_probe import _database_roots
from tests.identity_support import task1_test_identity_keys
from tests.integration.search.test_search_existing_subject_capture_fixture import (
    _capture_inputs,
    _existing_adult_case,
)
from tests.integration.search.test_search_status_budget_writes import (
    _DATABASE_CUSTODY,
    _NOW,
    _database_at,
    _snapshot,
)

# Both context managers and their actual roots remain reachable after their
# genuine finalizers have run. Only normal child exit contains these sticky holds.
_PROBE_ROOTS: list[object] = []


def _retained_setup(f, admission, originals, custody_before, error):
    retained = [
        item
        for item in support._CAPTURE_FIXTURE_CUSTODY
        if not any(item is prior for prior in custody_before)
    ]
    assert len(retained) == 1
    capture = retained[0]
    assert capture.database is f.database and capture.clock is f.clock
    assert capture.bridge is f.bridge and capture.tracker is f.tracker
    assert capture.admission == admission and capture.originals is originals
    assert capture.source_privacy is f.privacy and capture.tracker.authority is f.privacy
    assert capture.sessions._coordinator.operations is f.tracker
    assert capture.sessions._coordinator.privacy_authority is f.privacy
    assert capture.setup_error is error and not capture.setup_complete
    assert not capture.body_released and not capture.session_finished
    assert capture.finish_task is None and capture.record is None
    assert capture.context is None and capture.subject is None
    assert capture.cleanup_errors == f.database.additional_cleanup_tasks == []
    assert len(f.database.additional_cleanup_errors) == 1
    assert f.database.additional_cleanup_errors[0] is error
    assert len(capture.setup_originals) == 1
    assert capture.setup_originals[0].terminal_release_complete
    assert capture.setup_originals[0].transaction_outcome.state == "rolled_back"
    assert originals == []
    assert not f.database.factory._transaction_lock.locked()
    assert f.database.factory._active_owner is None
    assert not f.database.factory.terminal_cleanup_quarantined
    assert f.workflow._handoff.current is None and f.bridge._slot is None
    assert f.bridge._subject_preparation is None
    return capture


async def _wrong_label(f, admission, prepare):
    originals, reads = [], []
    custody_before = tuple(support._CAPTURE_FIXTURE_CUSTODY)
    read_scoped = SqlProfileRepository.get_scoped

    async def observe_read(repository, household_id, subject_id):
        current = await read_scoped(repository, household_id, subject_id)
        reads.append((repository, household_id, subject_id, current))
        return current

    inputs = _capture_inputs(f, admission, originals)
    inputs["expected_display_label"] = "Deliberately wrong existing-adult label"
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(SqlProfileRepository, "get_scoped", observe_read)
        with pytest.raises(AssertionError) as caught:
            await prepare(**inputs)
    error = caught.value
    capture = _retained_setup(f, admission, originals, custody_before, error)
    assert type(error) is AssertionError
    assert len(reads) == 1
    repository, household_id, subject_id, current = reads[0]
    assert repository._uow is capture.setup_originals[0]
    assert (household_id, subject_id) == (f.adult.household_id, f.adult.id)
    assert current.id == f.adult.id and current.household_id == admission.household_id
    assert current.profile_class is ProfileClass.ADULT
    assert current.active and current.revoked_at is None
    assert len(current.current_consent_receipt_ids) == 2
    keys = task1_test_identity_keys()
    crypto = ProfileCrypto(keys.profile.root_key, key_id=keys.profile.key_id)
    label = crypto.open_display_label(
        current.household_id, current.id, current.version, current.encrypted_display_label
    )
    assert label == "Synthetic adult" and label != inputs["expected_display_label"]
    assert capture.adult is None
    assert capture.sessions.active is None
    assert capture.sessions.inflight_operation_count == 0
    assert f.tracker._turns == {}
    assert capture.source is capture.provider is f.bridge._subject_source is None
    _PROBE_ROOTS.append((reads, current))
    return capture, error


async def _projection_error(f, admission, prepare):
    sentinel = RuntimeError("existing_adult_projection_failed_after_real_read")
    originals, projections = [], []
    custody_before = tuple(support._CAPTURE_FIXTURE_CUSTODY)
    profiles = f.identity_services.profiles
    projection = profiles.get_persona_projection

    async def fail_after_projection(household_id, subject_id, now):
        actual = await projection(household_id, subject_id, now)
        projections.append((household_id, subject_id, now, actual))
        raise sentinel

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(profiles, "get_persona_projection", fail_after_projection)
        with pytest.raises(RuntimeError) as caught:
            await prepare(**_capture_inputs(f, admission, originals))
    assert caught.value is sentinel
    capture = _retained_setup(f, admission, originals, custody_before, sentinel)
    assert len(projections) == 1
    household_id, subject_id, observed_at, actual = projections[0]
    assert (household_id, subject_id) == (f.adult.household_id, f.adult.id)
    assert observed_at == f.clock.now()
    assert type(actual) is PersonaProjection and actual.role == "adult"
    assert capture.adult.id == f.adult.id
    assert len(capture.adult.current_consent_receipt_ids) == 2
    assert capture.sessions.active is capture.admission
    assert capture.sessions.active == admission
    assert capture.sessions.inflight_operation_count == 0
    binding = f.tracker.require_active_turn(
        household_id=admission.household_id, turn_id=admission.turn_id
    )
    assert f.tracker._turns[admission.turn_id].binding is binding
    assert capture.source is f.bridge._subject_source and capture.provider is not None
    assert capture.source._profiles is profiles
    assert capture.source._consent_evidence is f.identity_services.consent_evidence
    assert capture.source._context_producer is capture.provider
    assert capture.source._identity.calls == 1
    assert capture.provider._search_subjects is capture.source
    _PROBE_ROOTS.append((projections, projection, sentinel))
    return capture, sentinel


async def _probe(scenario, root):
    prepare = getattr(support, "prepare_existing_search_subject_capture", None)
    assert callable(prepare), "existing-adult capture preparation API is required"
    context = _database_at(root)
    database = await context.__aenter__()
    assert database.path == root.resolve() / "owned-budget" / "status-budget.db"
    matching = [item for item in _DATABASE_CUSTODY if item["factory"] is database.factory]
    assert len(matching) == 1
    custody = matching[0]
    engine, pool = database.engine, database.engine.pool
    factory, lease = database.factory, database.process_lease
    _PROBE_ROOTS.append((context, database, custody, engine, pool, factory, lease))
    _database_roots(database, custody, engine, pool, factory, lease)
    assert database.additional_cleanup_errors == database.additional_cleanup_tasks == []
    clock = FakeClock(_NOW)
    case_context = _existing_adult_case(
        database, clock, catalog.__wrapped__(), budget_evidence.__wrapped__(clock)
    )
    f, admission = await case_context.__aenter__()
    _PROBE_ROOTS.append((case_context, f, admission))
    before = await _snapshot(database)
    tables = dict(before)
    assert len(tables["subjects"]) == 1
    assert tables["subjects"][0][0:2] == (str(f.adult.id), str(admission.household_id))
    assert tables["search_status_current"] == tables["search_status_route_index"] == ()
    if scenario == "wrong_label":
        capture, error = await _wrong_label(f, admission, prepare)
    else:
        assert scenario == "projection_error"
        capture, error = await _projection_error(f, admission, prepare)
    _PROBE_ROOTS.append((capture, error))
    assert await _snapshot(database) == before
    _database_roots(database, custody, engine, pool, factory, lease)

    # The old answer workflow never owned the new helper's session. Drive its
    # actual finalizer, then verify that it has not cleared the sticky setup hold.
    case_exit = await case_context.__aexit__(None, None, None)
    assert case_exit is False
    assert f.workflow._handoff.current is None
    assert any(item is capture for item in support._CAPTURE_FIXTURE_CUSTODY)
    assert capture.setup_error is error and not capture.setup_complete
    assert capture.finish_task is None and not capture.session_finished
    assert database.additional_cleanup_errors == [error]
    assert database.additional_cleanup_errors[0] is error
    assert await _snapshot(database) == before
    registration_closed = factory._registration_closed
    # Only the real database finalizer is in this exception scope. Assertions
    # about exact error identity and retained roots cannot satisfy it themselves.
    with pytest.raises(type(error)) as caught:
        await context.__aexit__(None, None, None)
    assert caught.value is error
    _database_roots(database, custody, engine, pool, factory, lease)
    assert factory._registration_closed is registration_closed
    assert database.additional_cleanup_errors[0] is capture.setup_error is error
    assert database.additional_cleanup_tasks == []
    assert any(item is capture for item in support._CAPTURE_FIXTURE_CUSTODY)
    assert capture.finish_task is None and not capture.body_released
    assert not capture.setup_complete and not capture.session_finished
    if scenario == "wrong_label":
        assert capture.sessions.active is None
    else:
        assert capture.sessions.active is capture.admission
    assert await _snapshot(database) == before


def main():
    scenario, raw_root = sys.argv[1:]
    root = Path(raw_root)
    assert root.is_absolute() and root.is_dir()
    asyncio.run(_probe(scenario, root))
    # Diagnostic only: the parent independently reaps this exact PID and checks
    # normal exit before claiming that the deliberately retained roots ended.
    print(json.dumps({"scenario": scenario, "pid": os.getpid(), "pgid": os.getpgrp()}), flush=True)


if __name__ == "__main__":
    main()
