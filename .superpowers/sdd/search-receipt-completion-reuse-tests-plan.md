# Genuine receipt successor SQL tests implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans after ROOT's test-staging release. This is PLAN ONLY; only this Markdown artifact was written.

**Goal:** Define 29 finite genuine SQL cases covering adjacent receipt completion/reuse, exact B-start rollback, retained-source corruption, lost live proof and UNKNOWN B custody.

**Architecture:** Reuse `_receipt_owner`, its same `SearchCaptureSeries`, and `_receipt_cursor`'s real signed receipt producer. Finish through actual `handoff.finish` and `_complete_receipt`; start B through its genuine capture, original factory, bind, repository worker, commit/full exit and acknowledgment. Negative SQL edits damage only an already genuine scratch operation; no test seeds successful authority.

**Tech Stack:** Python pytest asyncio, existing scratch SQLCipher fixture and native originals, fixed subprocess child for sticky UNKNOWN custody.

## Scope and dependencies

Worktree: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.

Plan ownership is only this file. Implementation creates `tests/integration/search/test_search_status_receipt_reuse.py` and applies the two observation-only helper migrations below. ROOT alone stages code, runs runtime, reviews and integrates. No imports/runtime/tests/collection/lint/format/Git/network/install/native/installed DB/auth/robot/VPN/delete/cleanup occurred during planning.

Binding design/core review and reviewed witness/repository/native-shell/answer-migration plans apply. Required APIs are the planned `slot.completed_predecessor`, `start._predecessor`, `handoff._complete_receipt`, actual repository completion and start replacement. They are dependencies, never implemented/faked by this module. Completion/close native fault matrices, cause interleavings and completion-pending real-B denial are disjoint coverage owned by the native-fault planner. UNKNOWN here is specifically B's **start** commit.

The existing `_Resources` hooks are mechanics-only. These direct finish tests rely on `_receipt_cursor` having genuinely finished/settled receipt transport resources; they do not claim real ordinary route cleanup. Actual lifecycle ordinary-close2 covers that separately. `_receipt_cursor` starts its own operation, so the full A/B receipt case never prestarts B. Its setup-original drainage completes before any start/completion fault is installed.

Retired-slot checks use cleared slot fields; `_pending(retired_slot)` is forbidden because `_current` intentionally rejects retired slots. Start-only tests assert B remains `starting`; later standard fixture body/session release is teardown, not B durable completion or recovery evidence.

## Source identities and anchors

```text
13004cdc19a8902d36324409a1283728e096c703b995f8d6535b21236bf45932  .superpowers/sdd/search-receipt-completion-reuse-tests-brief.md
501837f9799cf4ab21452e9542c1ae7725e8369944a7c9c6914313c2ad530e41  tests/integration/search/test_search_status_bridge_transactions.py
ec8a488ebf0e058d3433c3bee4d7d2595cadd67b68063a42c203f3173fa33759  tests/fixtures/search_subject_capture.py
2d2aaf4acc28efd112ac40a46aeb7d485ce22c60038fe78a3a0535df61d989ba  tests/integration/search/test_search_status_budget_writes.py
1159b4728447d550401a0a9cad9d95b9ad66eadb664fa86d8406571032abe6c8  tests/integration/search/test_search_status_receipt_integrity.py
b63675ddc092b447dab0da4e9939d7f8c5cef75eb5438676b1caa105d68cf89a  tests/integration/search/test_search_durable_subject_projections.py
e99f421ba75bdb73aaec94173b6d684bb3ff6d1858df6af560a0cb0251b5e708  tests/fixtures/search_capture_fault_probe.py
```

Anchors: bridge-transactions166–225 `_receipt_owner`,228–244 rejected random-household helper (unused),347–354 before-entry check,404–507 receipt-entry audit,631–756 genuine signing producer; capture-series619–925 constructor/open/prepare/finish/custody; budget fixture85–168 real database finalizer,284–302 deterministic table snapshot; integrity99–140 canonical one-bit commitment mutation; durable-subject70–102 `_damage_link`; route-writes295–310 passive SQL observation; SQL schema `0023_search_status_lifecycle.py` current/index/household constraints and `0025_search_operation_subject_binding.py` immutable-sidecar triggers.

The new module has no beforeimage. Revalidate that it remains absent before test staging; if another task created it, reconcile ownership. Existing helpers retain the hashes above except the explicitly migrated two observation helpers below. ROOT's already staged witness test module is independent and is not a dependency imported here.

## ROOT correction after independent review 078cd1b2

The same-household B producer retains A's historical route index. Household-only `.one()` observations must therefore select the genuine operation key. This is an approved minor test-helper change, not a production design change. Save exact beforeimages first:

```text
a4f1a062fc07d8e140cacbb64b9b789103cd38fefafdcc2a33b2af513b388515  tests/integration/search/test_search_status_validation_transitions.py
3e15c6d597b5acd933a7e81a808283adec45cc89496d68e50fd5d55cdc128c51  tests/integration/search/test_search_status_receipt_signing.py
```

Replace only `_projections` in the validation-transitions helper with:

```python
def _projections(db, key):
    current = db.exec_driver_sql(
        "SELECT operation_id,admission_sequence,revision,phase,validation_entered,"
        "reservation_id,route_authorization_id,receipt_id,cleanup_complete "
        "FROM search_status_current WHERE household_id=?",
        (key.household_id.bytes,),
    ).one()
    index = db.exec_driver_sql(
        "SELECT operation_id,admission_sequence,revision,phase,validation_entered,"
        "reservation_id,route_authorization_id,receipt_id "
        "FROM search_status_route_index WHERE household_id=? "
        "AND admission_sequence=? AND operation_id=?",
        (key.household_id.bytes, key.admission_sequence, key.operation_id.bytes),
    ).one()
    assert tuple(current[:8]) == tuple(index)
    assert current[8] == 0
    return tuple(current), tuple(index)
```

Its sole call changes from `_projections(db, permit._key.household_id)` to `_projections(db, permit._key)`. Preserve the original native transition, writes, equality assertions, entry audit and ownership. In `_assert_bound.read` in receipt-signing, replace only the index assignment with:

```python
        index = db.exec_driver_sql(
            f"SELECT {columns} FROM search_status_route_index WHERE household_id=? "
            "AND admission_sequence=? AND operation_id=?",
            (
                household.bytes,
                permit._key.admission_sequence,
                permit._key.operation_id.bytes,
            ),
        ).one()
```

Keep its existing signature, current-row observation and signed-source verification unchanged. Narrow inverses of precisely these three edits must reconstruct both beforeimage hashes. No genuine writer, candidate, receipt or custody result is replaced. Review and qualify the unchanged single-operation helper controls alongside the new full A/B test.

## Task 1: Stage this complete new module

- [ ] ROOT reads/reviews the full code below, stages the new test file and the three approved observation edits above, and obtains expected behavior RED before production changes. Missing completion/witness behavior is meaningful RED; import/setup/child-launch failures are not.
- [ ] Create `tests/integration/search/test_search_status_receipt_reuse.py` with the complete contents below. The child uses an explicit qualified module constant because pytest may import a test under a short `__name__`; fixture function `catalog` is imported only inside child setup.

```python
"""Genuine adjacent receipt successor SQL; no probe completion or historical adoption."""

from __future__ import annotations

import asyncio
import base64
import json
import os
import subprocess
import sys
from datetime import timedelta
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy.engine import Connection
from sqlalchemy.exc import IntegrityError
from tuntun_contracts.base import canonical_bytes, canonical_mapping_bytes
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
from tuntun_core.adapters.sqlcipher.search_status_repository import SearchStatusWriteConflict
from tuntun_core.services.search import receipts
from tuntun_core.services.search.route_authorization import (
    parse_persisted_search_route_authorization,
)
from tuntun_core.services.sessions.manager import SessionAdmission
from tuntun_core.services.storage_time import utc_storage

from tests.fixtures.search_capture_fault_probe import _database_roots
from tests.fixtures.search_subject_capture import _CAPTURE_SERIES_CUSTODY
from tests.integration.search.test_search_durable_subject_projections import _damage_link
from tests.integration.search.test_search_status_bridge_transactions import (
    _assert_receipt_original,
    _receipt_cursor,
    _receipt_owner,
)
from tests.integration.search.test_search_status_budget_writes import (
    _DATABASE_CUSTODY,
    _database_at,
    _snapshot_in_uow,
    database,
)
from tests.integration.search.test_search_status_route_writes import _sql, _writes

pytest_plugins = ("tests.fixtures.budget",)
pytestmark = pytest.mark.asyncio
__all__ = ["database"]
_MODULE = "tests.integration.search.test_search_status_receipt_reuse"
_PENDING_ROOTS = []
_START_FAULTS = ("delete_current", "insert_subject", "insert_current", "update_pointer", "delivery")
_DAMAGE = (
    "missing_current", "current_revision", "missing_index", "index_revision",
    "pointer_absent", "pointer_changed", "watermark_ahead", "missing_receipt",
    "missing_route", "subject_missing", "subject_mac", "phase_mismatch",
    "session_mismatch", "transition_future",
)


class _LostStartDelivery(RuntimeError):
    pass


async def _read(dependencies, callback):
    original = dependencies.original_factory()
    _assert_receipt_original(dependencies, original)
    async with original:
        result = await original.run_sync(callback)
        await original.rollback()
    assert original.terminal_release_complete and original.transaction_outcome.exit_complete
    assert original.transaction_outcome.state == "rolled_back"
    return result


async def _mutate(dependencies, callback):
    original = dependencies.original_factory()
    _assert_receipt_original(dependencies, original)
    async with original:
        assert await original.run_sync(callback) is None
        await original.commit()
    assert original.terminal_release_complete and original.transaction_outcome.exit_complete
    assert original.transaction_outcome.state == "committed"


async def _snapshot(dependencies):
    return await _read(dependencies, _snapshot_in_uow)


def _retired(slot):
    assert slot.retired and slot.finish_attempted
    assert slot.cursor is slot.start is slot.finish_permit is slot.finish_owner_ref is None
    assert slot.attempt is slot.body_task is slot.acknowledged is None
    assert slot.route_removal is slot.route_removal_ack is None
    assert slot.receipt_witness is None and slot.acknowledgment == "committed"


async def _finish_receipt(database, handoff, bridge, dependencies, catalog, *, record=None):
    turn = dependencies.turn
    assert turn is not None and turn.context is not None
    if record is None:
        record = handoff.begin(turn.admission.turn_id, provider_context=turn.context)
        turn.record = record
    else:
        assert turn.record is record and record.status.cursor is None
    candidate = await _receipt_cursor(
        database, handoff, bridge, record, catalog, dependencies=dependencies
    )
    assert candidate.revision == 6 and record.status.cursor.revision == 6
    witness = record.status.receipt_witness
    assert witness is not None and witness.sources == candidate.sources
    lease = record.lease
    assert lease is not None and not lease._finished
    offset = len(dependencies.originals)
    completion = handoff.finish(record, "SUCCEEDED")
    assert completion is not None and lease._finished and record.lease is None
    await handoff._complete_receipt(record, completion)
    assert len(dependencies.originals) == offset + 1
    original = dependencies.originals[-1]
    assert original.transaction_outcome.state == "committed"
    assert original.transaction_outcome.exit_complete and original.terminal_release_complete
    _retired(record.status)
    predecessor = record.status.completed_predecessor
    assert predecessor.receipt is witness and predecessor.cursor.revision == 7
    assert predecessor.cursor.cleanup_complete and predecessor.cursor.sources == candidate.sources
    def read_completed(tx):
        return (
            tuple(tx.exec_driver_sql(
                "SELECT operation_id,admission_sequence,revision,phase,validation_entered,"
                "cleanup_complete,context_session_id,receipt_id FROM search_status_current WHERE household_id=?",
                (candidate.key.household_id.bytes,),
            ).one()),
            tuple(tx.exec_driver_sql(
                "SELECT revision,phase,validation_entered,receipt_id FROM search_status_route_index WHERE operation_id=?",
                (candidate.key.operation_id.bytes,),
            ).one()),
        )
    current, indexed = await _read(dependencies, read_completed)
    assert current == (candidate.key.operation_id.bytes, candidate.key.admission_sequence,
                       7, "answered", 1, 1, None, candidate.sources.receipt_id.bytes)
    assert indexed == (7, "answered", 1, candidate.sources.receipt_id.bytes)
    return record, predecessor


async def _next(handoff, dependencies, household):
    previous = dependencies.turn
    assert previous is not None and previous.record is not None
    await dependencies.series.finish_turn(previous, record=previous.record)
    assert previous.session_finished and previous.finish_task.done()
    assert previous.finish_task.result() is None
    assert dependencies.series.sessions.active is None
    return await _open(handoff, dependencies, household)


async def _open(handoff, dependencies, household):
    turn = await dependencies.series.open_turn(
        SessionAdmission(household, uuid4(), context_session_id=uuid4(), one_turn_context=False)
    )
    dependencies.turn = turn
    await dependencies.series.prepare_context(turn)
    assert turn.subject is not None and turn.context is not None
    record = handoff.begin(turn.admission.turn_id, provider_context=turn.context)
    turn.record = record
    assert record.status.cursor is None and record.status.start is not None
    return record, handoff.status_start(record)


async def _start(handoff, dependencies, record, token):
    assert record.status.start is token and record.status.attempt.permit is token
    original = dependencies.original_factory()
    _assert_receipt_original(dependencies, original)
    bound = False
    try:
        async with original:
            handoff.status_bind_transaction(record, token, original)
            bound = True

            def write(tx):
                dependencies.repository.start_in_uow(
                    tx, household_id=token._household_id, operation_id=token._operation_id,
                    turn_id=token._turn_id, context_session_id=token._context_session_id,
                    admitted_at=token._admitted_at, ownership=token,
                )

            assert await original.run_sync(write) is None
            assert record.status.cursor is None
            await original.commit()
            assert record.status.cursor is None
    finally:
        if bound:
            acknowledgment = handoff.status_acknowledge(record, token)
    assert acknowledgment == "committed"
    assert original.terminal_release_complete and original.transaction_outcome.exit_complete
    assert original.transaction_outcome.state == "committed"
    assert record.status.attempt is None and record.status.cursor is not None


async def _retained(dependencies, proof):
    key, sources = proof.cursor.key, proof.cursor.sources

    def read(tx):
        queries = (
            ("index", "SELECT * FROM search_status_route_index WHERE operation_id=?", (key.operation_id.bytes,)),
            ("subject", "SELECT * FROM search_operation_subject_bindings WHERE operation_id=?", (key.operation_id.bytes,)),
            ("reservation", "SELECT * FROM budget_reservations WHERE id=?", (str(sources.reservation_id),)),
            ("call", "SELECT * FROM provider_calls WHERE id=?", (str(sources.provider_call_id),)),
            ("ledger", "SELECT * FROM cost_ledger WHERE id=?", (str(sources.cost_ledger_id),)),
            ("consume", "SELECT * FROM idempotency_receipts WHERE operation='search.route.consume' AND scope=?", (str(sources.route_authorization_id),)),
            ("receipt", "SELECT * FROM runtime_settings WHERE key=?", (f"search.receipt.{proof.receipt.turn_id}",)),
            ("route", "SELECT * FROM runtime_settings WHERE key=?", (f"search.route.authorization.{sources.route_authorization_id}",)),
            ("turn_binding", "SELECT * FROM runtime_settings WHERE key=?", (f"budget.turn.{sources.reservation_id}",)),
        )
        return tuple((name, tuple(tx.exec_driver_sql(sql, params).one())) for name, sql, params in queries)

    return await _read(dependencies, read)


async def _assert_started(dependencies, record, token, sequence):
    cursor, turn = record.status.cursor, dependencies.turn
    assert cursor.key.household_id == token._household_id
    assert cursor.key.operation_id == token._operation_id
    assert cursor.key.admission_sequence == sequence and cursor.revision == 0
    assert cursor.phase == "starting" and not cursor.validation_entered and not cursor.cleanup_complete
    assert all(getattr(cursor.sources, field) is None for field in (
        "reservation_id", "route_authorization_id", "receipt_id", "provider_call_id",
        "cost_ledger_id", "decision_audit_receipt_id",
    ))

    def read(tx):
        row = dict(tx.exec_driver_sql(
            "SELECT * FROM search_status_current WHERE household_id=?", (token._household_id.bytes,)
        ).mappings().one())
        pointer = tuple(tx.exec_driver_sql(
            "SELECT last_sequence,current_operation_id,current_sequence FROM search_status_household WHERE household_id=?",
            (token._household_id.bytes,),
        ).one())
        subject = dependencies.repository._subject_bindings.require(
            tx, key=cursor.key, turn_id=token._turn_id, admitted_at=token._admitted_at
        )
        assert subject.subject_id == turn.subject.subject_id
        assert subject.generation == turn.subject.subject_authority_generation
        assert subject.process_epoch == dependencies.series.bridge.process_epoch
        assert subject.key == cursor.key and subject.turn_id == token._turn_id
        return row, pointer

    row, pointer = await _read(dependencies, read)
    assert pointer == (sequence, token._operation_id.bytes, sequence)
    assert row["operation_id"] == token._operation_id.bytes
    assert row["turn_id"] == token._turn_id.bytes
    assert row["context_session_id"] == token._context_session_id.bytes
    assert (row["revision"], row["phase"], row["validation_entered"], row["cleanup_complete"]) == (0, "starting", 0, 0)
    assert all(row[name] is None for name in (
        "reservation_id", "route_authorization_id", "receipt_id", "decision_audit_receipt_id"
    ))
    assert record.lease is not None and not record.lease._finished


def _only_start_changed(before, after, operation):
    left, right = dict(before), dict(after)
    assert left.keys() == right.keys()
    for table in left:
        if table not in {"search_status_current", "search_status_household", "search_operation_subject_bindings"}:
            assert left[table] == right[table], table
    subjects = right["search_operation_subject_bindings"]
    assert len(subjects) == len(left["search_operation_subject_bindings"]) + 1
    assert tuple(row for row in subjects if row[0] != operation.bytes) == left["search_operation_subject_bindings"]
    assert sum(row[0] == operation.bytes for row in subjects) == 1
    assert len(left["search_status_current"]) == len(right["search_status_current"]) == 1
    assert len(left["search_status_household"]) == len(right["search_status_household"]) == 1


async def test_adjacent_start_preserves_all_a_evidence(database, catalog):
    async with _receipt_owner(database) as (handoff, bridge, admission, deps):
        a, proof = await _finish_receipt(database, handoff, bridge, deps, catalog)
        retained = await _retained(deps, proof)
        b, token = await _next(handoff, deps, admission.household_id)
        assert token._predecessor is proof and a.status.completed_predecessor is None
        before = await _snapshot(deps)  # Genuine B subject setup is already complete.
        await _start(handoff, deps, b, token)
        await _assert_started(deps, b, token, proof.cursor.key.admission_sequence + 1)
        _only_start_changed(before, await _snapshot(deps), token._operation_id)
        assert await _retained(deps, proof) == retained
        assert b.status.start is token and token._predecessor is proof
        assert handoff.status is bridge is deps.series.bridge
        assert handoff._status_repository is deps.repository


async def test_same_graph_a_and_b_each_finish_real_receipt(database, catalog):
    async with _receipt_owner(database) as (handoff, bridge, admission, deps):
        a, first = await _finish_receipt(database, handoff, bridge, deps, catalog)
        retained = await _retained(deps, first)
        b, token = await _next(handoff, deps, admission.household_id)
        assert token._predecessor is first and a.status.completed_predecessor is None
        # _receipt_cursor performs B's first start; do not call _start here.
        b, second = await _finish_receipt(database, handoff, bridge, deps, catalog, record=b)
        assert second is not first and second.cursor.key.household_id == first.cursor.key.household_id
        assert second.cursor.key.admission_sequence == first.cursor.key.admission_sequence + 1
        assert second.cursor.key.operation_id != first.cursor.key.operation_id
        assert second.receipt.turn_id != first.receipt.turn_id
        assert await _retained(deps, first) == retained
        assert len(deps.entry_audits) == 2
        _retired(a.status)
        _retired(b.status)
        snapshot = dict(await _snapshot(deps))
        assert len(snapshot["search_status_current"]) == 1
        assert len(snapshot["search_status_route_index"]) == 2
        assert len(snapshot["search_operation_subject_bindings"]) == 2
        assert len(snapshot["provider_calls"]) == len(snapshot["cost_ledger"]) == 2


async def _trigger(deps, kind, proof, token, *, install):
    def change(tx):
        if not install:
            tx.exec_driver_sql("DROP TRIGGER receipt_reuse_start_fault")
            return
        a, b = proof.cursor.key.operation_id.hex, token._operation_id.hex
        household = token._household_id.hex
        event, table, condition = {
            "delete_current": ("DELETE", "search_status_current", f"OLD.operation_id=X'{a}'"),
            "insert_subject": ("INSERT", "search_operation_subject_bindings", f"NEW.operation_id=X'{b}'"),
            "insert_current": ("INSERT", "search_status_current", f"NEW.operation_id=X'{b}'"),
            "update_pointer": ("UPDATE", "search_status_household", f"OLD.household_id=X'{household}' AND OLD.current_operation_id=X'{a}' AND NEW.current_operation_id=X'{b}'"),
        }[kind]
        tx.exec_driver_sql(
            f"CREATE TRIGGER receipt_reuse_start_fault BEFORE {event} ON {table} "
            f"WHEN {condition} BEGIN SELECT RAISE(IGNORE); END"
        )
    await _mutate(deps, change)


@pytest.mark.parametrize("fault", _START_FAULTS)
async def test_start_rollback_retries_exact_token_and_predecessor(database, catalog, monkeypatch, fault):
    async with _receipt_owner(database) as (handoff, bridge, admission, deps):
        a, proof = await _finish_receipt(database, handoff, bridge, deps, catalog)
        b, token = await _next(handoff, deps, admission.household_id)
        assert token._predecessor is proof and a.status.completed_predecessor is None
        if fault != "delivery":
            await _trigger(deps, fault, proof, token, install=True)
        before = await _snapshot(deps)
        lost = _LostStartDelivery("after actual B start worker")
        run = AsyncUnitOfWork.run_sync

        async def lose(original, callback):
            assert b.status.attempt.original is original and b.status.attempt.permit is token
            result = await run(original, callback)
            assert result is None and b.status.attempt.candidate is not None
            raise lost

        with monkeypatch.context() as patch:
            if fault == "delivery":
                patch.setattr(AsyncUnitOfWork, "run_sync", lose)
            expected = _LostStartDelivery if fault == "delivery" else PermissionError
            with pytest.raises(expected) as caught:
                await _start(handoff, deps, b, token)
        original = deps.originals[-1]
        if fault == "delivery":
            assert caught.value is lost
        elif fault == "insert_subject":
            assert type(caught.value) is PermissionError
            assert caught.value.args == ("search_operation_subject_unavailable",)
        else:
            assert type(caught.value) is SearchStatusWriteConflict
            assert caught.value.args == ("write_predicate_mismatch",)
        assert original.transaction_outcome.state == "rolled_back"
        assert original.transaction_outcome.exit_complete and original.terminal_release_complete
        assert b.status.cursor is None and b.status.attempt is None
        assert b.status.acknowledged is token and b.status.acknowledgment == "rolled_back"
        assert token._predecessor is proof and b.status.start is token
        assert await _snapshot(deps) == before
        if fault != "delivery":
            await _trigger(deps, fault, proof, token, install=False)
        handoff.status_retry(b, token)
        assert b.status.attempt.permit is token and token._predecessor is proof
        await _start(handoff, deps, b, token)
        await _assert_started(deps, b, token, proof.cursor.key.admission_sequence + 1)
        _only_start_changed(before, await _snapshot(deps), token._operation_id)


async def _tamper(deps, proof, field):
    def corrupt(tx):
        receipt_key = f"search.receipt.{proof.receipt.turn_id}"
        raw = tx.exec_driver_sql("SELECT value_json FROM runtime_settings WHERE key=?", (receipt_key,)).scalar_one()
        original = json.loads(raw)
        changed = json.loads(raw)
        digest = base64.b64decode(changed[field]["value_b64"], validate=True)
        assert len(digest) == 32
        changed[field]["value_b64"] = base64.b64encode(bytes([digest[0] ^ 1]) + digest[1:]).decode("ascii")
        encoded = canonical_mapping_bytes(changed)
        parsed = receipts.parse_persisted_search_receipt(encoded.decode())
        assert canonical_bytes(parsed) == encoded != raw.encode()
        restored = json.loads(encoded)
        restored[field]["value_b64"] = original[field]["value_b64"]
        assert restored == original
        assert tx.exec_driver_sql("UPDATE runtime_settings SET value_json=? WHERE key=?", (encoded.decode(), receipt_key)).rowcount == 1
        route_raw = tx.exec_driver_sql("SELECT value_json FROM runtime_settings WHERE key=?", (f"search.route.authorization.{proof.cursor.sources.route_authorization_id}",)).scalar_one()
        route = parse_persisted_search_route_authorization(route_raw)
        structural = receipts.verify_persisted_search_receipt_in_uow(
            tx, route=route, budget_evidence=deps.evidence, now=deps.series.clock.now()
        )
        assert structural is not None and structural.receipt_id == proof.cursor.sources.receipt_id
        assert structural.provider_call_id == proof.cursor.sources.provider_call_id
        assert structural.cost_ledger_id == proof.cursor.sources.cost_ledger_id
    await _mutate(deps, corrupt)


async def _reject_start(database, handoff, deps, record, token):
    before = await _snapshot(deps)
    pinned = token._predecessor
    with _sql(database) as statements, pytest.raises(PermissionError) as caught:
        await _start(handoff, deps, record, token)
    original = deps.originals[-1]
    assert _writes(statements) == []  # Rejection precedes even A's DELETE.
    assert original.transaction_outcome.state == "rolled_back"
    assert original.transaction_outcome.exit_complete and original.terminal_release_complete
    assert record.status.cursor is None and record.status.attempt is None
    assert record.status.start is record.status.acknowledged is token
    assert record.status.acknowledgment == "rolled_back" and not record.status.retired
    assert token._predecessor is pinned
    assert await _snapshot(deps) == before
    return caught.value


@pytest.mark.parametrize("field", ("source_set_commitment", "result_commitment"))
async def test_start_rejects_canonical_changed_receipt(database, catalog, field):
    async with _receipt_owner(database) as (handoff, bridge, admission, deps):
        a, proof = await _finish_receipt(database, handoff, bridge, deps, catalog)
        b, token = await _next(handoff, deps, admission.household_id)
        assert token._predecessor is proof
        await _tamper(deps, proof, field)
        error = await _reject_start(database, handoff, deps, b, token)
        assert error.args == ("source_binding",)
        assert token._predecessor is proof and a.status.completed_predecessor is None


async def _damage(deps, proof, damage):
    key, source = proof.cursor.key, proof.cursor.sources
    def corrupt(tx):
        params = (key.operation_id.bytes,)
        if damage in {"subject_missing", "subject_mac"}:
            _damage_link(tx, key.operation_id, "missing" if damage == "subject_missing" else "mac")
            return
        if damage == "phase_mismatch":
            for table in ("search_status_current", "search_status_route_index"):
                assert tx.exec_driver_sql(f"UPDATE {table} SET phase='rejected' WHERE operation_id=?", params).rowcount == 1
            return
        if damage == "session_mismatch":
            setting = f"search.route.authorization.{source.route_authorization_id}"
            raw = tx.exec_driver_sql("SELECT value_json FROM runtime_settings WHERE key=?", (setting,)).scalar_one()
            value = json.loads(raw)
            value["session_id"] = str(uuid4())
            encoded = canonical_mapping_bytes(value)
            parsed = parse_persisted_search_route_authorization(encoded.decode())
            assert canonical_bytes(parsed) == encoded
            assert parsed.session_id != proof.receipt.context_session_id
            assert tx.exec_driver_sql("UPDATE runtime_settings SET value_json=? WHERE key=?", (encoded.decode(), setting)).rowcount == 1
            return
        query, parameters = {
            "missing_current": ("DELETE FROM search_status_current WHERE operation_id=?", params),
            "current_revision": ("UPDATE search_status_current SET revision=revision+1 WHERE operation_id=?", params),
            "missing_index": ("DELETE FROM search_status_route_index WHERE operation_id=?", params),
            "index_revision": ("UPDATE search_status_route_index SET revision=revision+1 WHERE operation_id=?", params),
            "pointer_absent": ("UPDATE search_status_household SET current_operation_id=NULL,current_sequence=NULL WHERE household_id=?", (key.household_id.bytes,)),
            "pointer_changed": ("UPDATE search_status_household SET current_operation_id=? WHERE household_id=?", (uuid4().bytes, key.household_id.bytes)),
            "watermark_ahead": ("UPDATE search_status_household SET last_sequence=last_sequence+1 WHERE household_id=?", (key.household_id.bytes,)),
            "missing_receipt": ("DELETE FROM runtime_settings WHERE key=?", (f"search.receipt.{proof.receipt.turn_id}",)),
            "missing_route": ("DELETE FROM runtime_settings WHERE key=?", (f"search.route.authorization.{source.route_authorization_id}",)),
            "transition_future": ("UPDATE search_status_current SET transitioned_at=? WHERE operation_id=?", (utc_storage(deps.series.clock.now() + timedelta(seconds=60)), key.operation_id.bytes)),
        }[damage]
        assert tx.exec_driver_sql(query, parameters).rowcount == 1
    await _mutate(deps, corrupt)


@pytest.mark.parametrize("damage", _DAMAGE)
async def test_start_rejects_changed_predecessor_proofs(database, catalog, damage):
    async with _receipt_owner(database) as (handoff, bridge, admission, deps):
        a, proof = await _finish_receipt(database, handoff, bridge, deps, catalog)
        b, token = await _next(handoff, deps, admission.household_id)
        assert token._predecessor is proof
        await _damage(deps, proof, damage)
        error = await _reject_start(database, handoff, deps, b, token)
        if damage in {"subject_missing", "subject_mac"}:
            assert error.args == ("search_operation_subject_unavailable",)
        elif damage == "watermark_ahead":
            assert type(error) is SearchStatusWriteConflict
            assert error.args == ("completed_predecessor_mismatch",)
        assert token._predecessor is proof and a.status.completed_predecessor is None


@pytest.mark.parametrize("constraint", ("terminal_session", "terminal_validation", "watermark_delete"))
async def test_schema_blocks_impossible_predecessor_corruption(database, catalog, constraint):
    async with _receipt_owner(database) as (handoff, bridge, admission, deps):
        a, proof = await _finish_receipt(database, handoff, bridge, deps, catalog)
        b, token = await _next(handoff, deps, admission.household_id)
        before = await _snapshot(deps)
        def invalid(tx):
            key = proof.cursor.key
            sql, args = {
                "terminal_session": ("UPDATE search_status_current SET context_session_id=? WHERE operation_id=?", (uuid4().bytes, key.operation_id.bytes)),
                "terminal_validation": ("UPDATE search_status_current SET validation_entered=0 WHERE operation_id=?", (key.operation_id.bytes,)),
                "watermark_delete": ("DELETE FROM search_status_household WHERE household_id=?", (key.household_id.bytes,)),
            }[constraint]
            tx.exec_driver_sql(sql, args)
        with pytest.raises(IntegrityError):
            await _mutate(deps, invalid)
        original = deps.originals[-1]
        assert original.transaction_outcome.state == "rolled_back"
        assert original.transaction_outcome.exit_complete and original.terminal_release_complete
        assert await _snapshot(deps) == before
        # The invalid SQL never landed: this is constraint evidence, not fingerprint detection.
        assert b.status.attempt.permit is token and token._predecessor is proof
        await _start(handoff, deps, b, token)
        await _assert_started(deps, b, token, proof.cursor.key.admission_sequence + 1)


async def test_interleaved_households_do_not_reconstruct_discarded_a_proof(database, catalog):
    async with _receipt_owner(database) as (handoff, bridge, admission, deps):
        a, first = await _finish_receipt(database, handoff, bridge, deps, catalog)
        retained = await _retained(deps, first)
        y = uuid4()
        assert y != admission.household_id
        b, token_b = await _next(handoff, deps, y)
        assert token_b._predecessor is None and a.status.completed_predecessor is None
        b, second = await _finish_receipt(database, handoff, bridge, deps, catalog, record=b)
        assert second.cursor.key.household_id == y and second.cursor.key.admission_sequence == 1
        c, token_c = await _next(handoff, deps, admission.household_id)
        assert token_c._predecessor is None and b.status.completed_predecessor is None
        error = await _reject_start(database, handoff, deps, c, token_c)
        assert type(error) is SearchStatusWriteConflict and error.args == ("current_operation_exists",)
        assert await _retained(deps, first) == retained


async def test_fresh_graph_same_epoch_has_no_live_predecessor(database, catalog):
    async with _receipt_owner(database) as (handoff, bridge, admission, deps):
        a, proof = await _finish_receipt(database, handoff, bridge, deps, catalog)
        household, completed_at = admission.household_id, bridge.clock.now()
        retained = await _retained(deps, proof)
    assert deps.series.closed and deps.turn.session_finished
    async with _receipt_owner(database, open_first=False) as (fresh, new_bridge, unused, new_deps):
        assert new_bridge is not bridge and new_bridge.process_epoch == bridge.process_epoch
        new_bridge.clock.advance(completed_at - new_bridge.clock.now() + timedelta(seconds=1))
        assert new_bridge.clock.now() > completed_at
        assert new_bridge._slot is None and new_bridge._subject_source is new_deps.series.source
        b, token = await _open(fresh, new_deps, household)
        assert token._predecessor is None and new_deps.turn.subject is not deps.turn.subject
        error = await _reject_start(database, fresh, new_deps, b, token)
        assert type(error) is SearchStatusWriteConflict and error.args == ("current_operation_exists",)
        assert await _retained(new_deps, proof) == retained
    # Fresh/lost-live-proof only: no claim of actual process-restart commissioning.


async def test_unknown_b_start_holds_exact_pin_until_child_exit(tmp_path):
    environment = os.environ.copy()
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    environment["PYTHONPATH"] = os.pathsep.join(str(Path(item).resolve()) for item in sys.path)
    with subprocess.Popen(
        [sys.executable, "-B", "-m", _MODULE, "unknown_start", str(tmp_path.resolve())],
        cwd=Path(__file__).resolve().parents[3], env=environment,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=False,
    ) as child:
        try:
            stdout, stderr = child.communicate(timeout=60)
        except subprocess.TimeoutExpired:
            child.kill()
            stdout, stderr = child.communicate(timeout=5)
            pytest.fail(f"B-start child timed out\n{stdout}\n{stderr}")
        assert child.poll() == child.returncode == 0, f"{stdout}\n{stderr}"
        lines = [line for line in stdout.splitlines() if line.startswith("{")]
        assert len(lines) == 1
        assert json.loads(lines[0]) == {
            "scenario": "unknown_start", "pid": child.pid, "pgid": os.getpgrp(),
            "pin_held": True, "finalizer_rejected": True,
        }
    assert (tmp_path / "owned-budget" / "status-budget.db").is_file()


async def _unknown_child(root):
    from tests.fixtures.budget import catalog

    db_context = _database_at(root)
    database = await db_context.__aenter__()
    custody, = [item for item in _DATABASE_CUSTODY if item["factory"] is database.factory]
    engine, pool, factory, lease = database.engine, database.engine.pool, database.factory, database.process_lease
    owner_context = _receipt_owner(database)
    handoff, bridge, admission, deps = await owner_context.__aenter__()
    _PENDING_ROOTS.append((db_context, database, custody, engine, pool, factory, lease,
                           owner_context, handoff, bridge, deps))
    _database_roots(database, custody, engine, pool, factory, lease)
    a, proof = await _finish_receipt(database, handoff, bridge, deps, catalog.__wrapped__())
    b, token = await _next(handoff, deps, admission.household_id)
    assert token._predecessor is proof and a.status.completed_predecessor is None
    before = await _snapshot(deps)
    commit = Connection.commit
    lost = _LostStartDelivery("real B driver commit delivery")
    committed = []

    def unknown(connection):
        commit(connection)
        committed.append(connection)
        raise lost

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(Connection, "commit", unknown)
        with pytest.raises(_LostStartDelivery) as caught:
            await _start(handoff, deps, b, token)
    assert caught.value is lost and len(committed) == 1
    original, slot = deps.originals[-1], b.status
    attempt = slot.attempt
    assert original.transaction_outcome.state == "unknown"
    assert original.transaction_outcome.exit_complete and original.terminal_release_complete
    assert slot.cursor is None and slot.start is token and not slot.retired
    assert attempt.permit is token and attempt.original is original and attempt.claimed
    assert attempt.candidate is not None and attempt.candidate.key.operation_id == token._operation_id
    assert attempt.transaction_id == original.transaction_outcome.transaction_id
    _only_start_changed(before, await _snapshot(deps), token._operation_id)
    row = await _read(deps, lambda tx: tuple(tx.exec_driver_sql(
        "SELECT operation_id,admission_sequence,revision,phase,cleanup_complete FROM search_status_current WHERE household_id=?",
        (token._household_id.bytes,),
    ).one()))
    assert row == (token._operation_id.bytes, proof.cursor.key.admission_sequence + 1, 0, "starting", 0)
    # Visible SQL does not resolve the original's UNKNOWN outcome or advance its cursor.
    assert handoff.status_acknowledge(b, token) == "unresolved"
    assert bridge._pending(slot) is attempt.settlement
    with pytest.raises(PermissionError):
        handoff.status_retry(b, token)
    with pytest.raises(PermissionError, match="^search_operation_already_used$"):
        handoff.begin(b.admission.turn_id, provider_context=deps.turn.context)
    with pytest.raises(RuntimeError, match="^search_capture_series_turn_open$"):
        await deps.series.open_turn(SessionAdmission(admission.household_id, uuid4(), context_session_id=uuid4(), one_turn_context=False))
    assert slot.attempt is attempt and token._predecessor is proof
    assert b.lease is not None and not b.lease._finished
    _PENDING_ROOTS.append((a, proof, b, token, attempt, original, lost, committed))
    with pytest.raises(RuntimeError) as held:
        await owner_context.__aexit__(None, None, None)
    assert held.value.args == ("search_capture_fixture_status_original_pending",)
    turn, series = deps.turn, deps.series
    assert not turn.body_released and not turn.session_finished and turn.finish_task is None
    assert series.current is turn and series.sessions.active is turn.admission
    assert series.bridge is bridge and series.source is bridge._subject_source
    assert not series.closed and any(item is series for item in _CAPTURE_SERIES_CUSTODY)
    assert turn.cleanup_errors == database.additional_cleanup_errors == [held.value]
    assert slot.attempt is attempt and attempt.original is original
    assert token._predecessor is proof and slot.cursor is None
    assert database.additional_cleanup_tasks == [series.turns[0].finish_task]
    assert series.turns[0].finish_task.done() and series.turns[0].finish_task.result() is None
    with pytest.raises(RuntimeError) as finalizer:
        await db_context.__aexit__(None, None, None)
    assert finalizer.value is held.value
    _database_roots(database, custody, engine, pool, factory, lease)
    assert token._predecessor is proof and slot.attempt is attempt
    assert attempt.original is original and slot.cursor is None and not slot.retired
    _PENDING_ROOTS.append((turn, series, held.value, finalizer.value))


if __name__ == "__main__":
    selected, path = sys.argv[1:]
    assert selected == "unknown_start"
    root = Path(path)
    assert root.is_absolute() and root.is_dir()
    asyncio.run(_unknown_child(root))
    print(json.dumps({
        "scenario": selected, "pid": os.getpid(), "pgid": os.getpgrp(),
        "pin_held": True, "finalizer_rejected": True,
    }))
```

## Task 2: Finite qualification and classification

- [ ] ROOT uses its established native terminal/custody runner with the exact payload below; no collection/runtime is authorized to this planning worker:

```sh
.venv/bin/python -m pytest tests/integration/search/test_search_status_receipt_reuse.py -q
```

Nine named test functions expand to exactly29 cases:

| Selector suffix in the new module | Cases |
| --- | ---: |
| `test_adjacent_start_preserves_all_a_evidence` | 1 |
| `test_same_graph_a_and_b_each_finish_real_receipt` | 1 |
| `test_start_rollback_retries_exact_token_and_predecessor[delete_current/insert_subject/insert_current/update_pointer/delivery]` | 5 |
| `test_start_rejects_canonical_changed_receipt[source_set_commitment/result_commitment]` | 2 |
| `test_start_rejects_changed_predecessor_proofs` with the exact14 `_DAMAGE` IDs | 14 |
| `test_schema_blocks_impossible_predecessor_corruption[terminal_session/terminal_validation/watermark_delete]` | 3 |
| `test_interleaved_households_do_not_reconstruct_discarded_a_proof` | 1 |
| `test_fresh_graph_same_epoch_has_no_live_predecessor` | 1 |
| `test_unknown_b_start_holds_exact_pin_until_child_exit` | 1 |

- [ ] Meaningful RED must identify missing witness/completion/replacement behavior, not imports, schema/setup or subprocess module naming. Core production remains unchanged while ROOT stages the initial tests.
- [ ] After coherent implementation, expect28 normal cases with actual original full exit and fixture drainage, and1 normally exiting held child whose actual owner/database finalizers refuse the same retained start original. Preserve exact child stderr and custody evidence in ROOT's terminal record.
- [ ] Keep structural constraint failures distinct: terminal-session/validation/missing-watermark changes are rejected by real schema and then valid B start succeeds. They are not labeled fingerprint catches. Actual subject damage uses existing scratch-only `_damage_link` and creates no positive MAC; source/result bit-flips stay canonical and pass the old structural receipt verifier before the new witness comparison rejects them.
- [ ] Review the new file against this exact module; verify helper files remain unchanged except the three approved observation edits above. No broadened randomized matrix, generic fake UoW, replaced cleanup owner, extra graph in positive adjacency or default existing-test migration belongs to this task.

## Concrete boundaries and remaining risks

The fresh graph case intentionally uses the same held database/epoch with a new genuinely configured bridge and capture source. Advancing its clock before capture avoids a false future-time rejection. It proves lost live witness behavior, not actual process-restart commissioning or a new epoch's process binding.

The matrix covers the existing answered genuine helper; both receipt decisions are already separately required in witness/normal-answer/ordinary-close acceptance. This module does not alter `_receipt_cursor` to manufacture a rejected candidate. SQL mutation baselines are after B's real subject setup, so independent session/profile creation is not mistaken for a repository side effect.

UNKNOWN pins are never retried, cleared or refreshed. The child retains actual graph, capture, task/lease, original, token/proof and database roots through normal process exit. No test `aclose`, blanket drain or fake terminal outcome repairs that case. Native completion/cause faults and pending completion blocking B remain the separate planner's required partition; this file alone is not coherent completion acceptance.
