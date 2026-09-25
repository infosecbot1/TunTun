"""Genuine producer equality witness and native completion tests.

Native SQL, actual producer permits and actual finish ownership are mandatory.
Adjacent household replacement is exercised in ROOT's coordinated integration
module; this module does not claim probe candidates as durable proof.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import subprocess
import sys
from dataclasses import fields, is_dataclass
from pathlib import Path

import pytest
from sqlalchemy.engine import Connection
from tuntun_contracts.base import canonical_bytes
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
from tuntun_core.services.search import receipts
from tuntun_core.services.search.operation_handoff import _OperationHandoff
from tuntun_core.services.search.status_writes import _WorkerFacet
from tuntun_testing.fake_clock import FakeClock

from tests.fixtures.search_capture_fault_probe import _database_roots
from tests.fixtures.search_status_owned import _cursor
from tests.integration.search.test_search_status_budget_writes import (
    _DATABASE_CUSTODY,
    _NOW,
    _database_at,
    _snapshot,
    database,
    route_clock,
)
from tests.integration.search.test_search_status_receipt_integrity import (
    _inject_one_persisted_fault,
)
from tests.integration.search.test_search_status_receipt_signing import (
    _DECISIONS,
    _MARKER,
    _draft,
    _prepare,
    _record,
    _stores,
    _validated,
)
from tests.integration.search.test_search_status_validation_transitions import _lifetime

pytest_plugins = ("tests.fixtures.budget",)
pytestmark = pytest.mark.asyncio
__all__ = ["database", "route_clock"]
_PENDING_ROOTS = []
_MODULE = "tests.integration.search.test_search_status_receipt_witness"


class _DeliveryLost(RuntimeError):
    pass


async def _prepared(database, owner, decision):
    route, sources = await _validated(database, owner)
    store, _, _, originals = _stores(database, owner)
    draft = _draft(route, owner.clock.now(), decision)
    permit, prepared = await _prepare(owner, store, draft, sources, originals)
    return store, originals, draft, permit, prepared


def _assert_minimized(witness):
    assert {field.name for field in fields(witness)} == {
        "issuer_id",
        "process_epoch",
        "owner_nonce",
        "key",
        "turn_id",
        "context_session_id",
        "binding_revision",
        "sources",
        "phase",
        "fingerprint",
    }
    assert type(witness.fingerprint) is bytes and len(witness.fingerprint) == 32
    assert _MARKER not in repr(witness)
    forbidden = {"_receipt_input", "answer", "excerpts", "root", "original", "task", "lease"}
    pending = [witness]
    while pending:
        value = pending.pop()
        if is_dataclass(value):
            assert not forbidden.intersection(field.name for field in fields(value))
            pending.extend(getattr(value, field.name) for field in fields(value))
        else:
            assert not isinstance(value, (AsyncUnitOfWork, asyncio.Task))
            if type(value) is bytes:
                assert len(value) == 32


@pytest.mark.parametrize("decision", _DECISIONS)
async def test_witness_origin_promotion_and_retention(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    decision,
):
    async with _lifetime(database, route_clock, catalog, budget_evidence) as owner:
        store, originals, draft, permit, prepared = await _prepared(database, owner, decision)
        slot = owner.record.status
        assert slot.receipt_witness is None and slot.attempt.receipt_witness is None
        stage = _WorkerFacet._record_inserted_receipt
        ack = _OperationHandoff.status_acknowledge
        staged, promoted = [], []

        def observe_stage(facet, ownership, tx, *, canonical_receipt):
            assert ownership is permit and slot.receipt_witness is None
            assert slot.attempt.claimed and slot.attempt.candidate is not None
            raw = tx.exec_driver_sql(
                "SELECT value_json FROM runtime_settings WHERE key=?",
                (receipts.search_receipt_key_for_turn(draft.route.turn_id),),
            ).scalar_one()
            assert raw.encode() == canonical_receipt == canonical_bytes(prepared.expected_receipt)
            stage(facet, ownership, tx, canonical_receipt=canonical_receipt)
            staged.append(slot.attempt.receipt_witness)
            assert slot.receipt_witness is None

        def observe_ack(handoff, record, ownership):
            if ownership is permit:
                assert slot.receipt_witness is None
                assert originals[-1].transaction_outcome.state == "committed"
                assert originals[-1].transaction_outcome.exit_complete
            result = ack(handoff, record, ownership)
            if ownership is permit:
                promoted.append(slot.receipt_witness)
            return result

        with monkeypatch.context() as patch:
            patch.setattr(_WorkerFacet, "_record_inserted_receipt", observe_stage)
            patch.setattr(_OperationHandoff, "status_acknowledge", observe_ack)
            receipt = await _record(store, owner, draft, permit)
        witness = slot.receipt_witness
        assert staged == promoted == [witness]
        assert (
            witness.fingerprint
            == hashlib.sha256(
                b"tuntun.search.receipt.live-equality.v1\x00" + canonical_bytes(receipt)
            ).digest()
        )
        assert witness.binding_revision == permit._expected_revision + 1
        assert witness.sources == permit._sources and witness.key == permit._key
        _assert_minimized(witness)
        completion = owner.handoff.finish(owner.record, "SUCCEEDED")
        assert completion is not None and slot.receipt_witness is witness
        assert slot.acknowledged is None and completion._receipt_input is None
        await owner.handoff._complete_receipt(owner.record, completion)
        assert slot.retired and slot.cursor is slot.start is slot.finish_permit is None
        assert slot.receipt_witness is slot.acknowledged is slot.finish_owner_ref is None
        previous = slot.completed_predecessor
        assert previous.receipt is witness and previous.cursor.cleanup_complete
        assert previous.cursor.revision == witness.binding_revision + 1
        assert previous.cursor.sources == witness.sources
        _assert_minimized(previous.receipt)


@pytest.mark.parametrize("decision", _DECISIONS)
async def test_real_receipt_rollback_does_not_promote_and_exact_retry_can_produce(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    decision,
):
    async with _lifetime(database, route_clock, catalog, budget_evidence) as owner:
        store, originals, draft, permit, prepared = await _prepared(database, owner, decision)
        before, cursor = await _snapshot(database), _cursor(owner)
        run = AsyncUnitOfWork.run_sync

        async def lose(original, callback):
            await run(original, callback)
            assert owner.record.status.attempt.receipt_witness is not None
            raise _DeliveryLost("after genuine worker")

        with monkeypatch.context() as patch:
            patch.setattr(AsyncUnitOfWork, "run_sync", lose)
            with pytest.raises(_DeliveryLost):
                await _record(store, owner, draft, permit)
        slot = owner.record.status
        assert originals[-1].transaction_outcome.state == "rolled_back"
        assert originals[-1].transaction_outcome.exit_complete
        assert slot.receipt_witness is None and slot.attempt is None
        assert _cursor(owner) == cursor and await _snapshot(database) == before
        assert owner.handoff._status_receipt_attempt(owner.record) == (permit, "rolled_back")
        receipt = await store._resume_receipt(handoff=owner.handoff, record=owner.record)
        assert canonical_bytes(receipt) == canonical_bytes(prepared.expected_receipt)
        assert slot.receipt_witness is not None


@pytest.mark.parametrize("scenario", ("unknown", "missing_hook"))
async def test_unresolved_receipt_witness_is_held_until_child_exit(tmp_path, scenario):
    root = tmp_path.resolve()
    with subprocess.Popen(
        [sys.executable, "-m", _MODULE, scenario, str(root)],
        cwd=Path(__file__).resolve().parents[3],
        env=os.environ.copy(),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    ) as child:
        try:
            stdout, stderr = child.communicate(timeout=60)
        except subprocess.TimeoutExpired:
            child.kill()
            stdout, stderr = child.communicate()
            pytest.fail(f"receipt witness child timeout\n{stdout}\n{stderr}")
        assert child.returncode == 0, f"{stdout}\n{stderr}"
    lines = [line for line in stdout.splitlines() if line.startswith("{")]
    assert len(lines) == 1
    assert json.loads(lines[0]) == {
        "scenario": scenario,
        "original_held": True,
        "witness_promoted": False,
        "finalizer_rejected": True,
    }


async def _pending_child(scenario, root):
    from tests.fixtures.budget import budget_evidence, catalog

    database_context = _database_at(root)
    database = await database_context.__aenter__()
    (custody,) = [item for item in _DATABASE_CUSTODY if item["factory"] is database.factory]
    engine, pool = database.engine, database.engine.pool
    factory, lease = database.factory, database.process_lease
    _PENDING_ROOTS.append((database_context, database, custody, engine, pool, factory, lease))
    _database_roots(database, custody, engine, pool, factory, lease)
    clock = FakeClock(_NOW)
    owner_context = _lifetime(
        database, clock, catalog.__wrapped__(), budget_evidence.__wrapped__(clock)
    )
    owner = await owner_context.__aenter__()
    _PENDING_ROOTS.append((owner_context, owner))
    store, originals, draft, permit, prepared = await _prepared(database, owner, _DECISIONS[0])
    _PENDING_ROOTS.append((store, originals, draft, permit, prepared))
    cursor, commit = _cursor(owner), Connection.commit

    def ambiguous(connection):
        commit(connection)
        raise _DeliveryLost("real driver commit delivery")

    with pytest.MonkeyPatch.context() as patch:
        if scenario == "unknown":
            patch.setattr(Connection, "commit", ambiguous)
        else:
            assert scenario == "missing_hook"
            # Remove the actual producer hook; never fabricate a proof.
            patch.setattr(_WorkerFacet, "_record_inserted_receipt", lambda *a, **kw: None)
        with pytest.raises(_DeliveryLost if scenario == "unknown" else PermissionError):
            await _record(store, owner, draft, permit)
    slot, original = owner.record.status, originals[-1]
    attempt = slot.attempt
    assert attempt.original is original and attempt.candidate is not None
    assert original.transaction_outcome.state == (
        "unknown" if scenario == "unknown" else "committed"
    )
    assert original.transaction_outcome.exit_complete and original.terminal_release_complete
    pending = attempt.receipt_witness
    assert (pending is not None) == (scenario == "unknown")
    assert slot.receipt_witness is None and slot.completed_predecessor is None
    assert _cursor(owner) == cursor
    if scenario == "unknown":
        assert owner.handoff.status_acknowledge(owner.record, permit) == "unresolved"
    else:
        with pytest.raises(PermissionError):
            owner.handoff.status_acknowledge(owner.record, permit)
    with pytest.raises(PermissionError):
        owner.handoff.status_retry(owner.record, permit)
    with pytest.raises(PermissionError):
        await store._resume_receipt(handoff=owner.handoff, record=owner.record)
    assert owner.handoff.finish(owner.record, "SUCCEEDED") is None
    assert slot.attempt is attempt and attempt.receipt_witness is pending
    with pytest.raises(RuntimeError) as held:
        await owner_context.__aexit__(None, None, None)
    assert held.value.args == ("search_capture_fixture_status_original_pending",)
    assert any(error is held.value for error in database.additional_cleanup_errors)
    with pytest.raises(RuntimeError) as finalizer:
        await database_context.__aexit__(None, None, None)
    assert finalizer.value is held.value
    _database_roots(database, custody, engine, pool, factory, lease)
    assert slot.attempt is attempt and attempt.original is original
    assert slot.receipt_witness is None and attempt.receipt_witness is pending
    assert not slot.retired and owner.record.lease is not None
    _PENDING_ROOTS.append((attempt, original, held.value, finalizer.value))
    # Retain original, bridge, lease, capture and database through normal exit.


@pytest.mark.parametrize("decision", _DECISIONS)
@pytest.mark.parametrize("fault", ("source_set_hmac", "result_hmac", "missing_receipt"))
async def test_completion_rejects_changed_receipt_without_repair(
    database,
    route_clock,
    catalog,
    budget_evidence,
    decision,
    fault,
):
    async with _lifetime(database, route_clock, catalog, budget_evidence) as owner:
        store, _, draft, permit, prepared = await _prepared(database, owner, decision)
        await _record(store, owner, draft, permit)
        witness = owner.record.status.receipt_witness
        await _inject_one_persisted_fault(database, owner, permit, prepared, fault)
        changed = await _snapshot(database)
        completion = owner.handoff.finish(owner.record, "SUCCEEDED")
        assert completion is not None
        with pytest.raises(PermissionError):
            await owner.handoff._complete_receipt(owner.record, completion)
        slot = owner.record.status
        assert not slot.retired and slot.completed_predecessor is None
        assert slot.receipt_witness is witness
        assert slot.acknowledgment == "rolled_back"
        assert await _snapshot(database) == changed


async def test_foreign_finisher_cannot_use_genuine_witness(
    database,
    route_clock,
    catalog,
    budget_evidence,
):
    async with _lifetime(database, route_clock, catalog, budget_evidence) as owner:
        store, _, draft, permit, _ = await _prepared(database, owner, _DECISIONS[0])
        await _record(store, owner, draft, permit)
        completion = owner.handoff.finish(owner.record, "SUCCEEDED")
        assert completion is not None
        witness, before = owner.record.status.receipt_witness, await _snapshot(database)
        with pytest.raises(PermissionError):
            await asyncio.create_task(owner.handoff._complete_receipt(owner.record, completion))
        assert owner.record.status.receipt_witness is witness
        assert await _snapshot(database) == before
        await owner.handoff._complete_receipt(owner.record, completion)
        assert owner.record.status.retired


@pytest.mark.parametrize("decision", _DECISIONS)
async def test_completion_rollback_keeps_exact_witness_for_same_finisher_retry(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    decision,
):
    async with _lifetime(database, route_clock, catalog, budget_evidence) as owner:
        store, _, draft, receipt_permit, _ = await _prepared(database, owner, decision)
        await _record(store, owner, draft, receipt_permit)
        slot = owner.record.status
        witness, before, cursor = slot.receipt_witness, await _snapshot(database), _cursor(owner)
        completion = owner.handoff.finish(owner.record, "SUCCEEDED")
        assert completion is not None
        run = AsyncUnitOfWork.run_sync

        async def lose(original, callback):
            await run(original, callback)
            assert slot.attempt.candidate.cleanup_complete
            assert slot.receipt_witness is witness and slot.completed_predecessor is None
            raise _DeliveryLost("after actual completion CAS")

        with monkeypatch.context() as patch:
            patch.setattr(AsyncUnitOfWork, "run_sync", lose)
            with pytest.raises(_DeliveryLost):
                await owner.handoff._complete_receipt(owner.record, completion)
        assert slot.acknowledgment == "rolled_back" and slot.attempt is None
        assert slot.receipt_witness is witness and slot.completed_predecessor is None
        assert _cursor(owner) == cursor and await _snapshot(database) == before
        assert owner.record.lease is None and slot.finish_permit is completion
        owner.handoff.status_retry(owner.record, completion)
        await owner.handoff._complete_receipt(owner.record, completion)
        assert slot.retired and slot.completed_predecessor.receipt is witness


if __name__ == "__main__":
    selected, root_path = sys.argv[1:]
    assert selected in {"unknown", "missing_hook"}
    root = Path(root_path)
    assert root.is_absolute() and root.is_dir()
    asyncio.run(_pending_child(selected, root))
    print(
        json.dumps(
            {
                "scenario": selected,
                "original_held": True,
                "witness_promoted": False,
                "finalizer_rejected": True,
            }
        )
    )
