from __future__ import annotations

import inspect
import json
from datetime import timedelta
from types import SimpleNamespace
from uuid import uuid4

import pytest
from tuntun_contracts.memory import MemoryReadContext
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
from tuntun_core.adapters.sqlcipher.local_memory import LocalMemoryQueryService
from tuntun_core.api.identity_memory_dtos import MemoryFilter
from tuntun_core.domain.profile import ConsentPurpose
from tuntun_core.services.actions.proposals import ActionProposalService
from tuntun_core.services.storage_time import utc_storage

from tests.integration.memory.test_owner_memory_projection import _resign_receipt
from tests.integration.storage import test_child_trial_consent as consent_support
from tests.integration.storage.test_owner_memory_mutations import _owner_memory_runtime
from tests.integration.storage.test_owner_memory_snapshots import _stage_direct_deletes
from tests.integration.storage.test_owner_memory_views import (
    _approve_prepared,
    _content_cases,
    _create_adult_content,
    _handle,
    _observe_reads,
    _pending_runtime,
    _reader,
    _renew_synthetic_owner_session,
    _seed_successor_owner,
    owner_memory_reader_runtime,
)

__all__ = ["owner_memory_reader_runtime"]


def _after_phase(monkeypatch, phase, change):
    """Inject a committed change after a real reader transaction fully closes."""
    original = AsyncUnitOfWork.__aexit__
    completed = []
    injecting = False

    async def after(self, exc_type, exc, traceback):
        nonlocal injecting
        result = await original(self, exc_type, exc, traceback)
        if injecting:
            return result
        completed.append(self)
        if len(completed) == phase:
            injecting = True
            try:
                changed = change()
                if inspect.isawaitable(changed):
                    await changed
            finally:
                injecting = False
        return result

    monkeypatch.setattr(AsyncUnitOfWork, "__aexit__", after)
    return completed


@pytest.mark.asyncio
@pytest.mark.parametrize("operation,phase", (("detail", 1), ("detail", 2), ("list", 1)))
@pytest.mark.parametrize(
    "change",
    (
        "session",
        "session_version",
        "owner",
        "owner_handover",
        "subject",
        "subject_revoked",
        "subject_generation",
        "guardian_generation",
        "signed_corruption",
        "version",
        "delete",
    ),
)
async def test_detail_rechecks_committed_authority_and_exact_row_between_phases(
    owner_memory_reader_runtime, monkeypatch, operation, phase, change
):
    h, memory_id = owner_memory_reader_runtime
    reader, handle = _reader(h), _handle(h, memory_id)
    if change == "signed_corruption":
        # Private damaged-storage test: permit corruption of the real binding.
        with h.database.engine.begin() as db:
            db.exec_driver_sql("DROP TRIGGER memory_record_child_authorities_no_update")
    changes = {
        "session": (
            "UPDATE admin_sessions SET revoked_at=? WHERE id=?",
            (utc_storage(h.clock.now()), str(h.context.principal.admin_session_id)),
        ),
        "session_version": (
            "UPDATE admin_sessions SET session_version=2 WHERE id=?",
            (str(h.context.principal.admin_session_id),),
        ),
        "owner": (
            "UPDATE current_owner_authority SET owner_generation=2 WHERE household_id=?",
            (str(h.context.principal.household_id),),
        ),
        "subject": ("UPDATE subjects SET active=0 WHERE id=?", (str(h.child_id),)),
        "subject_revoked": (
            "UPDATE subjects SET active=0,revoked_at=? WHERE id=?",
            (utc_storage(h.clock.now()), str(h.child_id)),
        ),
        "subject_generation": (
            "UPDATE subjects SET authority_generation=2 WHERE id=?",
            (str(h.child_id),),
        ),
        "guardian_generation": (
            "UPDATE subjects SET guardian_generation=2 WHERE id=?",
            (str(h.child_id),),
        ),
        "signed_corruption": (
            "UPDATE memory_record_child_authorities SET "
            "commitment_json=json_set(commitment_json,'$.key_id','substituted-key') "
            "WHERE memory_id=?",
            (str(memory_id),),
        ),
        "version": ("UPDATE memory_records SET version=2 WHERE memory_id=?", (str(memory_id),)),
        "delete": (
            "UPDATE memory_records SET deleted_at=?,deleted_by_subject_id=?,"
            "deleted_proposal_id=? WHERE memory_id=?",
            (
                utc_storage(h.clock.now()),
                str(h.context.principal.subject_id),
                str(uuid4()),
                str(memory_id),
            ),
        ),
    }

    def mutate():
        if change == "owner_handover":
            _seed_successor_owner(h)
            return
        with h.database.engine.begin() as db:
            db.exec_driver_sql(*changes[change])

    completed = _after_phase(monkeypatch, phase, mutate)
    with _observe_reads(h) as observed, pytest.raises(PermissionError) as failure:
        if operation == "detail":
            await reader.memory(h.context, handle)
        else:
            await reader.memories(h.context, MemoryFilter(profile_id=h.child_id))
    assert len(completed) >= phase + 1, repr(failure.value.__cause__)
    assert observed.rollbacks == len(completed)
    assert len(observed.body_selects) == (0 if phase == 1 else 1)
    # The injection itself is the only permitted write; read phases never refresh.
    assert len(observed.writes) > 1 if change == "owner_handover" else len(observed.writes) == 1


@pytest.mark.asyncio
async def test_list_final_selection_reconsiders_previously_hidden_candidate(
    owner_memory_reader_runtime, monkeypatch
):
    h, _memory_id = owner_memory_reader_runtime
    reader = _reader(h)
    with h.database.engine.begin() as db:
        db.exec_driver_sql("UPDATE subjects SET active=0 WHERE id=?", (str(h.child_id),))

    def restore():
        with h.database.engine.begin() as db:
            db.exec_driver_sql("UPDATE subjects SET active=1 WHERE id=?", (str(h.child_id),))

    completed = _after_phase(monkeypatch, 1, restore)
    with _observe_reads(h) as observed, pytest.raises(PermissionError):
        await reader.memories(h.context, MemoryFilter(profile_id=h.child_id))
    assert len(completed) == 2
    assert observed.body_selects == []
    assert len(observed.writes) == 1


def _temporal_adult_record(h, case):
    now, memory_id = h.clock.now(), uuid4()
    created = now + timedelta(seconds=1) if case == "future_none" else now - timedelta(days=1)
    updated = now + timedelta(seconds=1) if case == "future_updated" else created
    expiry = now + timedelta(seconds=1) if case == "expiry_nonmatching" else None
    with h.database.engine.begin() as db:
        db.exec_driver_sql(
            "INSERT INTO memory_records (memory_id,household_id,subject_id,version,kind,audience,"
            "sensitivity,content_json,approved_proposal_id,source_receipt_ids_json,valid_until,"
            "created_at,updated_at) "
            "VALUES(?,?,?,1,'preference','subject_private','personal',?,?,'[]',?,?,?)",
            (
                str(memory_id),
                str(h.context.principal.household_id),
                str(h.context.principal.subject_id),
                json.dumps(
                    {
                        "kind": "preference",
                        "category": "voice",
                        "key": "length",
                        "value": "complete",
                        "strength_micros": 1000000,
                    }
                ),
                str(uuid4()),
                None if expiry is None else utc_storage(expiry),
                utc_storage(created),
                utc_storage(updated),
            ),
        )
    return memory_id


@pytest.mark.asyncio
@pytest.mark.parametrize("case", ("future_none", "future_updated", "expiry_nonmatching"))
async def test_final_scan_tracks_time_boundaries_of_none_and_nonmatching_rows(
    owner_memory_reader_runtime, monkeypatch, case
):
    h, _child_memory_id = owner_memory_reader_runtime
    memory_id = _temporal_adult_record(h, case)
    reader = _reader(h)
    original = LocalMemoryQueryService.authorize_metadata_in_uow
    observed_target = []
    start = h.clock.now()

    async def cross_time(self, uow, metadata, context, *, purpose, now):
        decision = await original(self, uow, metadata, context, purpose=purpose, now=now)
        if metadata.memory_id == memory_id:
            observed_target.append(decision)
            if len(observed_target) == 2:
                monkeypatch.setattr(h.clock, "now", lambda: start + timedelta(seconds=2))
        return decision

    monkeypatch.setattr(LocalMemoryQueryService, "authorize_metadata_in_uow", cross_time)
    filters = MemoryFilter(
        profile_id=h.context.principal.subject_id,
        states=("expired",) if case == "expiry_nonmatching" else (),
    )
    with _observe_reads(h) as observed, pytest.raises(PermissionError):
        await reader.memories(h.context, filters)
    assert len(observed_target) == 2
    assert observed.body_selects == observed.writes == []


@pytest.mark.asyncio
@pytest.mark.parametrize("change", ("lookahead_version", "lookahead_delete", "lookahead_pending"))
async def test_list_final_selection_compares_eligible_lookahead(
    owner_memory_reader_runtime, monkeypatch, change
):
    h, _child_memory_id = owner_memory_reader_runtime
    ids = tuple(
        sorted(
            [await _create_adult_content(h, _content_cases(h)["preference"]) for _ in range(3)],
            key=str,
        )
    )
    proposal_id = uuid4()
    if change == "lookahead_pending":
        await _stage_direct_deletes(
            h, ids[1], proposal_ids=(proposal_id,), target_subject_id=h.context.principal.subject_id
        )
        with h.database.engine.begin() as db:
            db.exec_driver_sql(
                "UPDATE action_proposals SET status='expired' WHERE id=?", (str(proposal_id),)
            )
    reader = _reader(h)

    def mutate():
        with h.database.engine.begin() as db:
            if change == "lookahead_version":
                db.exec_driver_sql(
                    "UPDATE memory_records SET version=2 WHERE memory_id=?", (str(ids[1]),)
                )
            elif change == "lookahead_delete":
                db.exec_driver_sql(
                    "UPDATE memory_records SET deleted_at=?,deleted_by_subject_id=?,"
                    "deleted_proposal_id=? WHERE memory_id=?",
                    (
                        utc_storage(h.clock.now()),
                        str(h.context.principal.subject_id),
                        str(uuid4()),
                        str(ids[1]),
                    ),
                )
            else:
                db.exec_driver_sql(
                    "UPDATE action_proposals SET status='pending' WHERE id=?", (str(proposal_id),)
                )

    completed = _after_phase(monkeypatch, 1, mutate)
    with _observe_reads(h) as observed, pytest.raises(PermissionError):
        await reader.memories(
            h.context, MemoryFilter(profile_id=h.context.principal.subject_id, limit=1)
        )
    assert len(completed) == 2
    assert observed.body_selects == [] and len(observed.writes) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("phase", (1, 2))
@pytest.mark.parametrize("change", ("create", "count", "erasure"))
async def test_detail_final_snapshot_compares_exact_pending_facts(
    migrated_database, monkeypatch, phase, change
):
    async with _pending_runtime(migrated_database, 2 if change == "count" else 1) as (
        h,
        memory_id,
        proposal_ids,
    ):
        if change == "create":
            with h.database.engine.begin() as db:
                db.exec_driver_sql(
                    "UPDATE action_proposals SET status='expired' WHERE id=?",
                    (str(proposal_ids[0]),),
                )
        reader, handle = _reader(h), _handle(h, memory_id)

        def mutate():
            with h.database.engine.begin() as db:
                db.exec_driver_sql(
                    "UPDATE action_proposals SET status=? WHERE id=?",
                    ("pending" if change == "create" else "expired", str(proposal_ids[0])),
                )

        completed = _after_phase(monkeypatch, phase, mutate)
        with _observe_reads(h) as observed, pytest.raises(PermissionError):
            await reader.memory(h.context, handle)
        assert len(completed) >= phase + 1
        assert len(observed.body_selects) <= 1
        assert len(observed.writes) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("change", ("create", "count", "erasure"))
async def test_list_final_selection_compares_exact_pending_facts(
    migrated_database, monkeypatch, change
):
    async with _pending_runtime(migrated_database, 2 if change == "count" else 1) as (
        h,
        _memory_id,
        proposal_ids,
    ):
        if change == "create":
            with h.database.engine.begin() as db:
                db.exec_driver_sql(
                    "UPDATE action_proposals SET status='expired' WHERE id=?",
                    (str(proposal_ids[0]),),
                )
        reader = _reader(h)

        def mutate():
            with h.database.engine.begin() as db:
                db.exec_driver_sql(
                    "UPDATE action_proposals SET status=? WHERE id=?",
                    ("pending" if change == "create" else "expired", str(proposal_ids[0])),
                )

        completed = _after_phase(monkeypatch, 1, mutate)
        with _observe_reads(h) as observed, pytest.raises(PermissionError):
            await reader.memories(h.context, MemoryFilter(profile_id=h.child_id))
        assert len(completed) == 2
        assert observed.body_selects == [] and len(observed.writes) == 1


async def _change_opaque_child_authority(h, change):
    if change in {"receipt", "revoke"}:
        later = h.clock.now() + timedelta(seconds=1)
        h.clock.now = lambda: later
        if change == "revoke":
            command = consent_support._runtime_revoke_command(
                h.keys,
                household_id=h.context.principal.household_id,
                guardian_id=h.consent.guardian_id,
                child_id=h.child_id,
                current=h.consent,
            )
            receipt = await h.identity.identity_services.consents.revoke(
                command, consent_support._runtime_auth(command, later)
            )
            assert not receipt.granted
            return
        command = consent_support._runtime_grant_command(
            h.keys,
            household_id=h.context.principal.household_id,
            guardian_id=h.consent.guardian_id,
            child_id=h.child_id,
            purpose=ConsentPurpose.CHILD_DURABLE_MEMORY,
            expected_latest_receipt_id=h.consent.id,
        )
        receipt = await h.identity.identity_services.consents.grant(
            command, consent_support._runtime_auth(command, later)
        )
        assert receipt.id != h.consent.id
        assert (
            await h.identity.identity_services.consents.require_current(
                h.child_id, ConsentPurpose.CHILD_DURABLE_MEMORY, later
            )
            == receipt
        )
        return
    with h.database.engine.begin() as db:
        if change == "subject_generation":
            db.exec_driver_sql(
                "UPDATE subjects SET authority_generation=2 WHERE id=?", (str(h.child_id),)
            )
        elif change == "guardian_generation":
            db.exec_driver_sql(
                "UPDATE subjects SET guardian_generation=2 WHERE id=?", (str(h.child_id),)
            )
        elif change == "guardian":
            db.exec_driver_sql(
                "UPDATE subjects SET guardian_id=?,guardian_generation=2 WHERE id=?",
                (str(h.context.principal.subject_id), str(h.child_id)),
            )
        else:
            assert change == "adult_class"
            db.exec_driver_sql(
                "UPDATE subjects SET profile_class='adult',guardian_id=NULL,"
                "guardian_generation=0,authority_generation=2 WHERE id=?",
                (str(h.child_id),),
            )


async def _canonical_decision(h, memory_id):
    async with h.factory() as uow:
        metadata = await h.actions.memory_queries.load_metadata_in_uow(uow, memory_id)
        result = await h.actions.memory_queries.authorize_metadata_in_uow(
            uow,
            metadata,
            MemoryReadContext(
                household_id=h.context.principal.household_id,
                actor_subject_id=h.context.principal.subject_id,
            ),
            purpose="owner_browser",
            now=h.clock.now(),
        )
        await uow.rollback()
        return result


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "change",
    ("receipt", "revoke", "subject_generation", "guardian_generation", "guardian", "adult_class"),
)
async def test_fixture_proves_authority_change_preserves_opaque_visibility(
    migrated_database, change
):
    async with _owner_memory_runtime(migrated_database) as h:
        memory_id = await _approve_prepared(h)
        _seed_successor_owner(h)
        before = await _canonical_decision(h, memory_id)
        assert before.visibility == "opaque" and before.consent.state == "current"
        await _change_opaque_child_authority(h, change)
        after = await _canonical_decision(h, memory_id)
        assert after.visibility == "opaque" and after.consent.state == "blocked"
        assert after != before


@pytest.mark.asyncio
@pytest.mark.parametrize("operation", ("detail", "list"))
@pytest.mark.parametrize(
    "change",
    ("receipt", "revoke", "subject_generation", "guardian_generation", "guardian", "adult_class"),
)
async def test_final_snapshot_rejects_changed_authority_with_same_visibility(
    migrated_database, monkeypatch, operation, change
):
    async with _owner_memory_runtime(migrated_database) as h:
        memory_id = await _approve_prepared(h)
        _seed_successor_owner(h)
        reader, handle = _reader(h), _handle(h, memory_id)
        before = await _canonical_decision(h, memory_id)
        assert before.visibility == "opaque" and before.consent.state == "current"
        completed = _after_phase(monkeypatch, 1, lambda: _change_opaque_child_authority(h, change))
        with _observe_reads(h) as observed, pytest.raises(PermissionError):
            if operation == "detail":
                await reader.memory(h.context, handle)
            else:
                await reader.memories(h.context, MemoryFilter(profile_id=h.child_id))
        assert len(completed) == 2 and observed.body_selects == []
        assert observed.writes  # Only the explicit committed authority mutation.


@pytest.mark.asyncio
@pytest.mark.parametrize("phase", (1, 2))
@pytest.mark.parametrize("expiry", ("idle_expires_at", "absolute_expires_at"))
async def test_detail_session_expiry_between_phases_is_uniform_unavailable(
    owner_memory_reader_runtime, monkeypatch, phase, expiry
):
    h, memory_id = owner_memory_reader_runtime
    reader, handle = _reader(h), _handle(h, memory_id)
    boundary = getattr(h.context.principal, expiry)
    completed = _after_phase(
        monkeypatch, phase, lambda: monkeypatch.setattr(h.clock, "now", lambda: boundary)
    )
    with _observe_reads(h) as observed, pytest.raises(PermissionError):
        await reader.memory(h.context, handle)
    assert len(completed) == phase + 1
    assert len(observed.body_selects) == (0 if phase == 1 else 1)
    assert observed.writes == []


@pytest.mark.asyncio
@pytest.mark.parametrize("expiry", ("idle_expires_at", "absolute_expires_at"))
async def test_final_detail_rechecks_fresh_clock_after_last_authority_await(
    owner_memory_reader_runtime, monkeypatch, expiry
):
    h, memory_id = owner_memory_reader_runtime
    reader, handle = _reader(h), _handle(h, memory_id)
    authority_type = type(h.owner.auth.sessions)
    original = authority_type.require_current_in_uow
    phases, calls, changed = [], {}, []

    async def advance_after_real_authority(self, uow, context, now):
        result = await original(self, uow, context, now)
        if uow not in phases:
            phases.append(uow)
        calls[uow] = calls.get(uow, 0) + 1
        if len(phases) == 3 and calls[uow] == 2:
            boundary = getattr(context.principal, expiry)
            monkeypatch.setattr(h.clock, "now", lambda: boundary)
            changed.append(True)
        return result

    monkeypatch.setattr(authority_type, "require_current_in_uow", advance_after_real_authority)
    with _observe_reads(h) as observed, pytest.raises(PermissionError):
        await reader.memory(h.context, handle)
    assert changed == [True] and len(phases) == 3
    assert len(observed.body_selects) == 1 and observed.writes == []


@pytest.mark.asyncio
@pytest.mark.parametrize("phase", (1, 3))
@pytest.mark.parametrize(
    "field,value", (("owner_generation", True), ("profile_version", 0), ("session_version", 1.0))
)
async def test_detail_revalidates_actual_context_after_authority_await(
    owner_memory_reader_runtime, monkeypatch, phase, field, value
):
    h, memory_id = owner_memory_reader_runtime
    reader, handle = _reader(h), _handle(h, memory_id)
    authority_type = type(h.owner.auth.sessions)
    original = authority_type.require_current_in_uow
    phases, changed = [], []

    async def mutate_after_real_authority(self, uow, context, now):
        result = await original(self, uow, context, now)
        if uow not in phases:
            phases.append(uow)
        if len(phases) == phase and not changed:
            object.__setattr__(result.principal, field, value)
            changed.append(True)
        return result

    monkeypatch.setattr(authority_type, "require_current_in_uow", mutate_after_real_authority)
    with _observe_reads(h) as observed, pytest.raises(PermissionError):
        await reader.memory(h.context, handle)
    assert changed == [True]
    assert len(observed.body_selects) == (0 if phase == 1 else 1)
    assert observed.writes == []


@pytest.mark.asyncio
@pytest.mark.parametrize("operation", ("detail", "list"))
@pytest.mark.parametrize("case", ("expiry", "future_creation"))
async def test_final_phase_captures_pending_temporal_boundaries_after_actual_reload(
    owner_memory_reader_runtime, monkeypatch, operation, case
):
    h, memory_id = owner_memory_reader_runtime
    proposal_id, start = uuid4(), h.clock.now()
    await _stage_direct_deletes(
        h,
        memory_id,
        proposal_ids=(proposal_id,),
        expires_in=timedelta(seconds=1 if case == "expiry" else 30),
    )
    if case == "future_creation":
        with h.database.engine.begin() as db:
            db.exec_driver_sql(
                "UPDATE action_proposals SET created_at=? WHERE id=?",
                (utc_storage(start + timedelta(seconds=1)), str(proposal_id)),
            )
    reader, handle = _reader(h), _handle(h, memory_id)
    original = ActionProposalService.reload_validated_in_uow
    reloads = []

    async def cross_after_authenticated_envelope(self, uow, target_id):
        result = await original(self, uow, target_id)
        if target_id == proposal_id:
            reloads.append(result)
            if len(reloads) == 2:
                monkeypatch.setattr(h.clock, "now", lambda: start + timedelta(seconds=2))
        return result

    monkeypatch.setattr(
        ActionProposalService, "reload_validated_in_uow", cross_after_authenticated_envelope
    )
    with _observe_reads(h) as observed, pytest.raises(PermissionError):
        if operation == "detail":
            await reader.memory(h.context, handle)
        else:
            # The future creation currently fails this projected state filter.
            await reader.memories(
                h.context, MemoryFilter(profile_id=h.child_id, states=("pending_delete",))
            )
    assert len(reloads) == 2
    assert len(observed.body_selects) == (1 if operation == "detail" else 0)
    assert observed.writes == []


@pytest.mark.asyncio
@pytest.mark.parametrize("phase", (1, 2))
async def test_list_rechecks_session_window_after_each_selection(
    owner_memory_reader_runtime, monkeypatch, phase
):
    h, _memory_id = owner_memory_reader_runtime
    reader = _reader(h)
    authority_type = type(h.owner.auth.sessions)
    original = authority_type.require_current_in_uow
    phases, calls, crossed = [], {}, []

    async def expire_after_real_authority(self, uow, context, now):
        result = await original(self, uow, context, now)
        if uow not in phases:
            phases.append(uow)
        calls[uow] = calls.get(uow, 0) + 1
        if len(phases) == phase and calls[uow] == 2:
            monkeypatch.setattr(h.clock, "now", lambda: context.principal.idle_expires_at)
            crossed.append(True)
        return result

    monkeypatch.setattr(authority_type, "require_current_in_uow", expire_after_real_authority)
    with _observe_reads(h) as observed, pytest.raises(PermissionError):
        await reader.memories(h.context, MemoryFilter(profile_id=h.child_id))
    assert crossed == [True] and len(phases) == phase
    assert observed.body_selects == observed.writes == []


@pytest.mark.asyncio
@pytest.mark.parametrize("operation", ("detail", "list"))
@pytest.mark.parametrize("case", ("expiry", "future_creation"))
async def test_final_phase_consumes_exact_consent_time_boundary(
    owner_memory_reader_runtime, monkeypatch, operation, case
):
    h, memory_id = owner_memory_reader_runtime
    if case == "expiry":
        start = h.consent.expires_at - timedelta(seconds=1)
        _renew_synthetic_owner_session(h, start)
    else:
        start = h.clock.now()
        future = start + timedelta(seconds=1)
        # Keep the real writer's child binding unchanged; the canonical fixture
        # authenticates only the synthetic receipt's changed temporal fields.
        _resign_receipt(
            SimpleNamespace(
                engine=h.database.engine,
                household_id=h.context.principal.household_id,
                child_id=h.child_id,
                guardian_id=h.consent.guardian_id,
                current_consent_id=h.consent.id,
            ),
            created_at=future,
            expires_at=h.consent.expires_at,
        )
    decision = await _canonical_decision(h, memory_id)
    assert decision.visibility == ("body" if case == "expiry" else "opaque")
    assert decision.consent.state == ("current" if case == "expiry" else "blocked")
    assert decision.next_change_at == start + timedelta(seconds=1)
    reader, handle = _reader(h), _handle(h, memory_id)
    original = LocalMemoryQueryService.authorize_metadata_in_uow
    decisions = []

    async def cross_after_real_consent(self, uow, metadata, context, *, purpose, now):
        result = await original(self, uow, metadata, context, purpose=purpose, now=now)
        if metadata.memory_id == memory_id:
            decisions.append(result)
            if len(decisions) == (3 if operation == "detail" and case == "expiry" else 2):
                monkeypatch.setattr(h.clock, "now", lambda: start + timedelta(seconds=2))
        return result

    monkeypatch.setattr(
        LocalMemoryQueryService, "authorize_metadata_in_uow", cross_after_real_consent
    )
    with _observe_reads(h) as observed, pytest.raises(PermissionError):
        if operation == "detail":
            await reader.memory(h.context, handle)
        else:
            # This row currently fails the filter, then crosses into eligibility.
            await reader.memories(
                h.context,
                MemoryFilter(
                    profile_id=h.child_id,
                    consent_health=("blocked" if case == "expiry" else "current",),
                ),
            )
    assert len(decisions) == (3 if operation == "detail" and case == "expiry" else 2)
    assert len(observed.body_selects) == (1 if operation == "detail" and case == "expiry" else 0)
    assert observed.writes == []


@pytest.mark.asyncio
async def test_interrupted_selection_never_returns_accumulated_partial_page(
    owner_memory_reader_runtime, monkeypatch
):
    h, _child_id = owner_memory_reader_runtime
    await _create_adult_content(h, _content_cases(h)["preference"])
    reader = _reader(h)
    original = LocalMemoryQueryService.authorize_metadata_in_uow
    assessed = []

    async def interrupted(self, uow, metadata, context, *, purpose, now):
        decision = await original(self, uow, metadata, context, purpose=purpose, now=now)
        assessed.append(decision)
        if len(assessed) == 2:
            raise RuntimeError("synthetic selection budget interrupted")
        return decision

    monkeypatch.setattr(LocalMemoryQueryService, "authorize_metadata_in_uow", interrupted)
    with _observe_reads(h) as observed, pytest.raises(PermissionError):
        await reader.memories(h.context, MemoryFilter())
    assert len(assessed) == 2 and observed.rollbacks == 1
    assert observed.body_selects == observed.writes == []
