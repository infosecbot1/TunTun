"""Transferred receipt signing continuation regressions.

Baselines use genuine source and finance; signer equality is verified by actual
owned writes and continuations. Runtime evidence is recorded in the implementation
report, not inferred from this source. This is not full C acceptance.
"""

from __future__ import annotations

import json
from contextlib import contextmanager, suppress
from dataclasses import replace
from datetime import timedelta
from uuid import uuid5

import pytest
from sqlalchemy import event
from sqlalchemy.exc import DBAPIError
from tuntun_contracts.base import canonical_bytes, canonical_mapping_bytes
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.search import NormalizedSearchExcerpt, SearchAnswer
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
from tuntun_core.services.search import receipts
from tuntun_core.services.search.operation_handoff import _OperationHandoff
from tuntun_core.services.search.route_authorization import SqlSearchRouteAuthorizations
from tuntun_core.services.search.status_writes import _WorkerFacet

from tests.fixtures.search_status_owned import _cursor
from tests.integration.search.test_search_status_budget_writes import (
    _snapshot,
    database,
    route_clock,
)
from tests.integration.search.test_search_status_route_writes import _sql, _writes
from tests.integration.search.test_search_status_validation_transitions import (
    _advance_accounting,
    _attempt,
    _lifetime,
    _route,
    _validation_sources,
)

pytest_plugins = ("tests.fixtures.budget",)
pytestmark = pytest.mark.asyncio
__all__ = ["database", "route_clock"]

_DECISIONS = ("answered_with_citations", "no_accepted_public_sources")
_ROOT_A = b"a" * 32
_ROOT_B = b"b" * 32
_KEY_ID = "receipt-signing-v1"
_MARKER = "SYNTHETIC-RECEIPT-PRIVATE-MARKER"


def _commit(label):
    return commit_private(
        b"c" * 32,
        "receipt-fixture-v1",
        "search.fixture.v1",
        canonical_mapping_bytes({"label": label}),
    )


def _draft(route, now, decision):
    excerpts = ()
    if decision == "answered_with_citations":
        excerpts = tuple(
            NormalizedSearchExcerpt(
                schema_version="1.0",
                citation_id=f"synthetic-citation-{index:02d}",
                source_commitment=_commit(f"source-{index}"),
                domain_commitment=_commit(f"domain-{index}"),
                normalized_text=f"{_MARKER} excerpt {index}",
                observed_at=now,
                valid_until=now + timedelta(minutes=5),
            )
            for index in range(2)
        )
    return receipts.SearchReceiptDraft(
        route=route,
        excerpts=excerpts,
        answer=SearchAnswer(
            schema_version="1.0",
            answer_text=f"{_MARKER} answer",
            citation_ids=tuple(item.citation_id for item in excerpts),
        ),
        decision_code=decision,
        first_pass_response_commitment=_commit("first-pass"),
    )


async def _validated(database, owner, *, setup_factory=None, original_factory=None):
    route, claim = await _route(
        database, owner, setup_factory=setup_factory, original_factory=original_factory
    )
    assert owner.record.phase == "ANSWERING" and owner.record.plan is None
    owner.handoff.check(owner.record)
    first = owner.handoff.status_mutation(
        owner.record, event="first_pass_entered", sources=_cursor(owner)[5]
    )
    await _attempt(database, owner, first, phase="first_pass", validation=False)
    await _advance_accounting(database, owner, route, claim, original_factory=original_factory)
    sources = await _validation_sources(database, owner, route, original_factory=original_factory)
    validation = owner.handoff.status_mutation(
        owner.record, event="validation_entered", sources=sources
    )
    await _attempt(database, owner, validation, phase="validating", validation=True)
    assert _cursor(owner) == (validation._key, 5, "validating", True, False, sources)
    # Separate original settlement time from receipt preparation time.
    owner.clock.advance(timedelta(seconds=1))
    return route, sources


def _stores(database, owner):
    originals = []

    def factory():
        original = database.factory()
        originals.append(original)
        owner.originals.append(original)
        return original

    common = dict(
        uow_factory=factory,
        routes=SqlSearchRouteAuthorizations(),
        clock=owner.clock,
        budget_evidence=owner.evidence,
        status=owner.status,
        status_repository=owner.repository,
        commitment_key_id=_KEY_ID,
    )
    a = receipts.ControlledSearchReceiptStore(**common, commitment_root=_ROOT_A)
    b = receipts.ControlledSearchReceiptStore(**common, commitment_root=_ROOT_B)
    a2 = receipts.ControlledSearchReceiptStore(**common, commitment_root=_ROOT_A)
    assert a is not a2 and a is not b
    return a, b, a2, originals


async def _prepare(owner, store, draft, sources, originals):
    fence = _cursor(owner)
    owner.handoff.check(owner.record)
    payload = await store._prepare_input(draft, validation_sources=sources)
    assert originals[-1].transaction_outcome.exit_complete
    assert originals[-1].transaction_outcome.state == "rolled_back"
    assert _cursor(owner) == fence
    owner.handoff.check(owner.record)
    prepared = receipts._receipt_from_input(payload)
    envelope = json.loads(payload)
    assert set(envelope) == {
        "version",
        "draft",
        "captured_now",
        "provider_call_id",
        "expected_receipt",
    }
    assert envelope["version"] == "receipt-input-v1"
    assert receipts._receipt_input(prepared) == payload
    assert prepared.captured_now == owner.clock.now()
    assert prepared.provider_call_id == sources.provider_call_id
    expected = prepared.expected_receipt
    assert expected.occurred_at < prepared.captured_now
    assert expected.budget_settlement_ids == (sources.cost_ledger_id,)
    full = replace(
        sources, receipt_id=uuid5(draft.route.route_authorization_id, "tuntun.search-receipt.v1")
    )
    permit = owner.handoff.status_receipt(owner.record, sources=full, receipt_input=payload)
    assert (permit._key, permit._expected_revision) == fence[:2]
    assert permit._receipt_input == payload and permit._sources == full
    assert permit._context_session_id == owner.record.admission.context_session_id
    # Raw bytes intentionally contain the draft. Privacy is required of private
    # value representations, not the impossible proposition repr(bytes) hides it.
    for private_value in (draft, prepared, permit):
        assert _MARKER not in repr(private_value)
    return permit, prepared


async def _record(store, owner, draft, permit):
    return await store.record(draft, handoff=owner.handoff, record=owner.record, ownership=permit)


async def _resume(store, owner):
    return await store._resume_receipt(handoff=owner.handoff, record=owner.record)


def _outcome(owner, originals, permit, state):
    original = originals[-1]
    assert original.transaction_outcome.state == state
    assert original.transaction_outcome.exit_complete
    retained, actual = owner.handoff._status_receipt_attempt(owner.record)
    assert retained is permit and actual == state
    assert owner.record.phase == "ANSWERING" and owner.record.plan is None
    owner.handoff.check(owner.record)


def _receipt_inserts(statements):
    return [
        statement
        for statement, params in statements
        if statement.startswith("INSERT")
        and "RUNTIME_SETTINGS" in statement
        and any(type(value) is str and value.startswith("search.receipt.") for value in params)
    ]


async def _assert_bound(database, owner, permit, prepared, result, *, original_factory=None):
    expected = prepared.expected_receipt
    assert canonical_bytes(result) == canonical_bytes(expected)
    phase = "answered" if expected.decision_code == "answered_with_citations" else "rejected"
    assert _cursor(owner) == (
        permit._key,
        permit._expected_revision + 1,
        phase,
        True,
        False,
        permit._sources,
    )
    repository, household = owner.repository, permit._key.household_id
    route = prepared.draft.route

    def read(db):
        selected = repository.select_in_uow(db, household_id=household)
        assert selected.operation_key == permit._key
        assert (selected.revision, selected.phase, selected.validation_entered) == (
            permit._expected_revision + 1,
            phase,
            True,
        )
        assert (
            selected.reservation_id,
            selected.route_authorization_id,
            selected.provider_call_id,
            selected.cost_ledger_id,
            selected.search_receipt_id,
            selected.decision_audit_receipt_id,
        ) == (
            permit._sources.reservation_id,
            permit._sources.route_authorization_id,
            permit._sources.provider_call_id,
            permit._sources.cost_ledger_id,
            permit._sources.receipt_id,
            None,
        )
        columns = (
            "operation_id,admission_sequence,revision,phase,validation_entered,"
            "reservation_id,route_authorization_id,receipt_id"
        )
        current = db.exec_driver_sql(
            f"SELECT {columns},context_session_id,cleanup_complete FROM search_status_current "
            "WHERE household_id=?",
            (household.bytes,),
        ).one()
        index = db.exec_driver_sql(
            f"SELECT {columns} FROM search_status_route_index WHERE household_id=? "
            "AND admission_sequence=? AND operation_id=?",
            (
                household.bytes,
                permit._key.admission_sequence,
                permit._key.operation_id.bytes,
            ),
        ).one()
        assert tuple(current[:8]) == tuple(index)
        assert tuple(current[:8]) == (
            permit._key.operation_id.bytes,
            permit._key.admission_sequence,
            permit._expected_revision + 1,
            phase,
            1,
            permit._sources.reservation_id.bytes,
            route.route_authorization_id.bytes,
            expected.receipt_id.bytes,
        )
        assert current[8:] == (None, 0)
        raw = db.exec_driver_sql(
            "SELECT value_json FROM runtime_settings WHERE key=?",
            (receipts.search_receipt_key_for_turn(route.turn_id),),
        ).scalar_one()
        persisted = receipts.parse_persisted_search_receipt(raw)
        assert raw.encode() == canonical_bytes(expected) == canonical_bytes(persisted)
        return raw

    async with (database.factory if original_factory is None else original_factory)() as original:
        raw = await original.run_sync(read)
        await original.rollback()
    assert permit._context_session_id == owner.record.admission.context_session_id
    assert permit._context_session_id is not None
    return raw


@contextmanager
def _observe_boundaries(monkeypatch, originals):
    calls = {name: [] for name in ("prepare", "clock", "sign", "claim", "bind", "ack", "lookup")}
    prepare = receipts.ControlledSearchReceiptStore._prepare_input
    trusted_now = receipts._trusted_now
    sign = receipts.commit_private
    claim = _WorkerFacet.claim
    bind = _OperationHandoff.status_bind_transaction
    ack = _OperationHandoff.status_acknowledge
    lookup = _OperationHandoff._status_receipt_attempt

    async def preparing(self, *args, **kwargs):
        calls["prepare"].append(self)
        return await prepare(self, *args, **kwargs)

    def clock(*args, **kwargs):
        calls["clock"].append(True)
        return trusted_now(*args, **kwargs)

    def signing(root, key_id, purpose, body):
        value = sign(root, key_id, purpose, body)
        calls["sign"].append((root, key_id, purpose))
        return value

    def claiming(self, *args, **kwargs):
        calls["claim"].append(True)
        return claim(self, *args, **kwargs)

    def binding(self, *args, **kwargs):
        calls["bind"].append(True)
        return bind(self, *args, **kwargs)

    def acknowledging(self, *args, **kwargs):
        result = ack(self, *args, **kwargs)
        calls["ack"].append(result)
        return result

    def looking_up(self, *args, **kwargs):
        result = lookup(self, *args, **kwargs)
        calls["lookup"].append(
            (result, len(originals), originals[-1].transaction_outcome.exit_complete)
        )
        return result

    with monkeypatch.context() as patch:
        patch.setattr(receipts.ControlledSearchReceiptStore, "_prepare_input", preparing)
        patch.setattr(receipts, "_trusted_now", clock)
        patch.setattr(receipts, "commit_private", signing)
        patch.setattr(_WorkerFacet, "claim", claiming)
        patch.setattr(_OperationHandoff, "status_bind_transaction", binding)
        patch.setattr(_OperationHandoff, "status_acknowledge", acknowledging)
        patch.setattr(_OperationHandoff, "_status_receipt_attempt", looking_up)
        yield calls


def _assert_rebuilt(calls, root, *, read_only=False):
    assert calls["prepare"] == [] and calls["clock"] == []
    purposes = {
        purpose for actual, key, purpose in calls["sign"] if actual == root and key == _KEY_ID
    }
    assert {"search.receipt.source-set.v1", "search.receipt.result.v1"} <= purposes
    if read_only:
        assert calls["claim"] == calls["bind"] == calls["ack"] == []
    else:
        assert len(calls["claim"]) == len(calls["bind"]) == 1
        assert calls["ack"][-1] in {"rolled_back", "committed"}


@contextmanager
def _sql_failure_after_insert(database, turn_id, expected):
    observed = []

    def inject(connection, cursor, statement, parameters, context, executemany):
        if not " ".join(statement.upper().split()).startswith("UPDATE SEARCH_STATUS_CURRENT"):
            return
        raw = connection.exec_driver_sql(
            "SELECT value_json FROM runtime_settings WHERE key=?",
            (receipts.search_receipt_key_for_turn(turn_id),),
        ).scalar_one()
        assert raw.encode() == canonical_bytes(expected)
        observed.append(raw)
        connection.exec_driver_sql(
            "CREATE TRIGGER held_receipt_fault BEFORE UPDATE ON search_status_current "
            "BEGIN SELECT RAISE(ABORT, 'held receipt bind fault'); END"
        )

    event.listen(database.engine, "before_cursor_execute", inject)
    primary = None
    try:
        yield observed
    except BaseException as error:
        primary = error
        raise
    finally:
        try:
            event.remove(database.engine, "before_cursor_execute", inject)
        except BaseException:
            if primary is None:
                raise
            with suppress(BaseException):
                BaseException.add_note(primary, "Receipt SQL observer removal also failed.")


class _LostDelivery(RuntimeError):
    pass


@contextmanager
def _lose_after_native_exit(monkeypatch, originals):
    exited = AsyncUnitOfWork.__aexit__
    observed = []

    async def forward(original, exc_type, error, traceback):
        result = await exited(original, exc_type, error, traceback)
        if error is None and any(original is item for item in originals):
            assert original.transaction_outcome.state == "committed"
            assert original.transaction_outcome.exit_complete
            observed.append(original)
            raise _LostDelivery("receipt delivery lost after original commit and exit")
        return result

    with monkeypatch.context() as patch:
        patch.setattr(AsyncUnitOfWork, "__aexit__", forward)
        yield observed


@pytest.mark.parametrize("decision", _DECISIONS)
@pytest.mark.parametrize("recovery_store", ("A", "A2"))
async def test_initial_other_root_rejects_then_same_token_original_root_succeeds(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    decision,
    recovery_store,
):
    async with _lifetime(database, route_clock, catalog, budget_evidence) as owner:
        route, sources = await _validated(database, owner)
        a, b, a2, originals = _stores(database, owner)
        draft = _draft(route, owner.clock.now(), decision)
        permit, prepared = await _prepare(owner, a, draft, sources, originals)
        before, prior = await _snapshot(database), _cursor(owner)
        with (
            _sql(database) as sql,
            _observe_boundaries(monkeypatch, originals) as calls,
            pytest.raises(PermissionError),
        ):
            await _record(b, owner, draft, permit)
        _assert_rebuilt(calls, _ROOT_B)
        assert _writes(sql) == []
        _outcome(owner, originals, permit, "rolled_back")
        assert await _snapshot(database) == before and _cursor(owner) == prior
        owner.clock.advance(timedelta(minutes=11))
        with _sql(database) as sql, _observe_boundaries(monkeypatch, originals) as calls:
            result = await _resume(a if recovery_store == "A" else a2, owner)
        _assert_rebuilt(calls, _ROOT_A)
        assert len(_receipt_inserts(sql)) == 1
        _outcome(owner, originals, permit, "committed")
        assert receipts._receipt_from_input(permit._receipt_input) == prepared
        await _assert_bound(database, owner, permit, prepared, result)


@pytest.mark.parametrize("decision", _DECISIONS)
@pytest.mark.parametrize("recovery_store", ("A", "A2"))
async def test_real_source_insert_rolls_back_then_root_mismatch_and_exact_recovery(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    decision,
    recovery_store,
):
    async with _lifetime(database, route_clock, catalog, budget_evidence) as owner:
        route, sources = await _validated(database, owner)
        a, b, a2, originals = _stores(database, owner)
        draft = _draft(route, owner.clock.now(), decision)
        permit, prepared = await _prepare(owner, a, draft, sources, originals)
        before, prior = await _snapshot(database), _cursor(owner)
        with (
            _sql_failure_after_insert(database, route.turn_id, prepared.expected_receipt) as seen,
            pytest.raises(DBAPIError),
        ):
            await _record(a, owner, draft, permit)
        assert seen == [canonical_bytes(prepared.expected_receipt).decode()]
        _outcome(owner, originals, permit, "rolled_back")
        assert await _snapshot(database) == before and _cursor(owner) == prior
        owner.clock.advance(timedelta(minutes=11))
        with (
            _sql(database) as sql,
            _observe_boundaries(monkeypatch, originals) as calls,
            pytest.raises(PermissionError),
        ):
            await _resume(b, owner)
        _assert_rebuilt(calls, _ROOT_B)
        assert _writes(sql) == []
        _outcome(owner, originals, permit, "rolled_back")
        assert await _snapshot(database) == before and _cursor(owner) == prior
        with _sql(database) as sql, _observe_boundaries(monkeypatch, originals) as calls:
            result = await _resume(a if recovery_store == "A" else a2, owner)
        _assert_rebuilt(calls, _ROOT_A)
        assert len(_receipt_inserts(sql)) == 1
        _outcome(owner, originals, permit, "committed")
        assert receipts._receipt_from_input(permit._receipt_input) == prepared
        await _assert_bound(database, owner, permit, prepared, result)


@pytest.mark.parametrize("decision", _DECISIONS)
@pytest.mark.parametrize("recovery_store", ("A", "A2"))
async def test_lost_committed_delivery_requires_rebuild_and_read_only_exact_recovery(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    decision,
    recovery_store,
):
    async with _lifetime(database, route_clock, catalog, budget_evidence) as owner:
        route, sources = await _validated(database, owner)
        a, b, a2, originals = _stores(database, owner)
        draft = _draft(route, owner.clock.now(), decision)
        permit, prepared = await _prepare(owner, a, draft, sources, originals)
        with _lose_after_native_exit(monkeypatch, originals) as seen, pytest.raises(_LostDelivery):
            await _record(a, owner, draft, permit)
        assert seen == [originals[-1]]
        _outcome(owner, originals, permit, "committed")
        # Obtain the independent persisted canonical result only through a read.
        persisted = await a.load_for_turn(route.turn_id)
        await _assert_bound(database, owner, permit, prepared, persisted)
        before, prior = await _snapshot(database), _cursor(owner)
        owner.clock.advance(timedelta(minutes=11))
        for store, root, rejects in (
            (b, _ROOT_B, True),
            (a if recovery_store == "A" else a2, _ROOT_A, False),
        ):
            count = len(originals)
            with _sql(database) as sql, _observe_boundaries(monkeypatch, originals) as calls:
                if rejects:
                    with pytest.raises(PermissionError):
                        await _resume(store, owner)
                else:
                    result = await _resume(store, owner)
                    assert canonical_bytes(result) == canonical_bytes(persisted)
            _assert_rebuilt(calls, root, read_only=True)
            assert _writes(sql) == []
            assert len(originals) == count + 1
            assert originals[-1].transaction_outcome.state == "rolled_back"
            assert originals[-1].transaction_outcome.exit_complete
            assert calls["lookup"][0] == ((permit, "committed"), count, True)
            if not rejects:
                assert calls["lookup"][-1] == ((permit, "committed"), count + 1, True)
            assert await _snapshot(database) == before and _cursor(owner) == prior
            assert owner.handoff._status_receipt_attempt(owner.record) == (permit, "committed")
        assert receipts._receipt_from_input(permit._receipt_input) == prepared
        await _assert_bound(database, owner, permit, prepared, result)


@pytest.mark.parametrize(
    "decision,change",
    (
        ("answered_with_citations", "answer"),
        ("answered_with_citations", "order"),
        ("no_accepted_public_sources", "answer"),
    ),
)
async def test_valid_changed_draft_same_route_rejects_before_insert(
    database,
    route_clock,
    catalog,
    budget_evidence,
    decision,
    change,
):
    async with _lifetime(database, route_clock, catalog, budget_evidence) as owner:
        route, sources = await _validated(database, owner)
        a, _, _, originals = _stores(database, owner)
        draft = _draft(route, owner.clock.now(), decision)
        permit, prepared = await _prepare(owner, a, draft, sources, originals)
        if change == "order":
            changed = replace(draft, excerpts=tuple(reversed(draft.excerpts)))
        else:
            answer = SearchAnswer.model_validate(
                {
                    **draft.answer.model_dump(),
                    "answer_text": f"{_MARKER} changed valid answer",
                }
            )
            changed = replace(draft, answer=answer)
        receipts._require_controlled_result_shape(changed, prepared.captured_now)
        assert changed != draft and changed.route == draft.route
        assert uuid5(changed.route.route_authorization_id, "tuntun.search-receipt.v1") == (
            prepared.expected_receipt.receipt_id
        )
        before, prior, count = await _snapshot(database), _cursor(owner), len(originals)
        with _sql(database) as sql, pytest.raises(PermissionError):
            await _record(a, owner, changed, permit)
        assert _writes(sql) == [] and len(originals) == count
        assert await _snapshot(database) == before and _cursor(owner) == prior
        # Invalid replacement did not consume the authentic unclaimed original.
        result = await _record(a, owner, draft, permit)
        _outcome(owner, originals, permit, "committed")
        await _assert_bound(database, owner, permit, prepared, result)
