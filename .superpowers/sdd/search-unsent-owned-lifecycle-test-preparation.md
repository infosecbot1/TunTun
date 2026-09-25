# Genuine owned lifecycle test preparation

2026-09-23. Source-only preparation for the two parametrized unsent cases and
the sent-preservation case in `test_search_route_persistence.py`. This document
is the only file written. No Python, tests, statics, network or Git writes were
run. Root owns design adoption and implementation/runtime release.

## Scope and insertion

Keep `_real_route` unchanged: it already creates the real admitted owner, signed
budget reservation, sealed route persistence, acknowledged revision 3 and real
revocation signal sink. Replace only the two lifecycle test functions currently
at lines 505 and 613 (three parametrized executions). Add the helpers below to
the same test module. The code targets the adopted mandatory
`close_owned_turn(*, handoff, record, cleanup, reason)` API, using keyword calls.
It does not assume names for the new preparation/capture/removal bridge methods.
The adopted design is
`docs/superpowers/specs/2026-09-23-search-owned-route-removal-design.md`.

Add these imports (retain all existing imports):

```python
import asyncio

from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
from tuntun_core.services.search.source_gate import SourceGate
from tuntun_core.services.search.status_writes import _SourceIds
from tuntun_core.services.search.workflow import InMemoryCitationRegistryManager

from tests.fixtures.search_status_owned import _cursor
from tests.integration.search.test_search_status_budget_writes import _snapshot
```

## Exact shared preparation and owned driver

The method observer stays on the actual lifecycle instance, so the production
`handoff.routes is self` check remains real. The factory observer delegates to
the existing handoff factory and returns the exact original, with no proxy or
replacement outcome. Repository and bridge dependencies remain those of `_owner`.
The lifecycle's historical factory is not replaced with a new status dependency.

The initial request and `failed` execute without yielding between them, except
for an optional synchronous wrong-owner rejection. Thus `producer_quiescent` is
already settled when `_clean` runs, and this bounded case exercises exactly one
owned route invocation. The earlier pre-quiescence branch belongs in separate
ordering tests. The wrong-owner probe calls the actual bound implementation,
bypassing only this test's observer; it must reject before an original is made.

```python
async def _lifecycle_baseline(database, owner, route):
    key, revision, phase, validation, complete, sources = _cursor(owner)
    assert (revision, phase, validation, complete) == (3, "reserved", False, False)
    assert sources == _SourceIds(
        reservation_id=route.budget_reservation_id,
        route_authorization_id=route.route_authorization_id,
    )

    def read(tx):
        current = tx.exec_driver_sql(
            "SELECT * FROM search_status_current WHERE household_id=?",
            (route.household_id.bytes,),
        ).mappings().one()
        household = tx.exec_driver_sql(
            "SELECT * FROM search_status_household WHERE household_id=?",
            (route.household_id.bytes,),
        ).mappings().one()
        selected = owner.repository.select_in_uow(tx, household_id=route.household_id)
        assert selected is not None
        assert selected.operation_key == key and selected.revision == 3
        assert selected.phase == "reserved" and selected.validation_entered is False
        assert selected.route_authorization_id == route.route_authorization_id
        assert selected.reservation_id == route.budget_reservation_id
        assert current["cleanup_complete"] == 0
        # Return only native-safe primitives, not SQLAlchemy row objects.
        return (
            tuple(current.items()),
            tuple(household.items()),
            None if selected.provider_call_id is None else selected.provider_call_id.bytes,
            None if selected.cost_ledger_id is None else selected.cost_ledger_id.bytes,
        )

    async with database.factory() as original:
        current, household, call_id, ledger_id = await original.run_sync(read)
    return key, dict(current), dict(household), call_id, ledger_id


def _cleanup_completion_state(slot, cleanup):
    return (
        slot.causes,
        slot.cause_generation,
        slot.acknowledged_cause_generation,
        frozenset(cleanup.causes),
        cleanup.cause_generation,
        cleanup.acknowledged_cause_generation,
        tuple(cleanup.scopes.items()),
        frozenset(cleanup.applied_scopes),
        slot.retired,
        slot.finish_permit,
        slot.finish_attempted,
    )


async def _close_through_actual_cleanup(
    database, owner, route, route_clock, monkeypatch, *, removed_sources=None, wrong_owner=False
):
    handoff, record = owner.handoff, owner.record
    slot = record.status
    assert slot is not None and slot.cursor is not None
    before_cursor = _cursor(owner)
    lifecycle = SearchRouteTurnLifecycle(
        uow_factory=database.factory,
        revocation_effects=SearchRouteRevocationEffects(SearchRouteRevocationOutbox()),
        clock=route_clock.now,
    )
    owned_close = getattr(lifecycle, "close_owned_turn", None)
    assert callable(owned_close), "mandatory owned route lifecycle is missing"

    network_calls = []

    class NoNetwork:
        async def resolve(self, hostname, port):
            network_calls.append(("resolve", hostname, port))
            raise AssertionError("lifecycle cleanup must not resolve a public source")

        async def head(self, *args, **kwargs):
            network_calls.append(("head",))
            raise AssertionError("lifecycle cleanup must not issue a network request")

    network = NoNetwork()
    citations = InMemoryCitationRegistryManager(
        source_gate=SourceGate(network), head_transport=network, clock=route_clock
    )
    citations.registry_for(
        session_id=route.session_id,
        turn_id=route.turn_id,
        provider_review_version=route.provider_review_version,
        policy_version=route.policy_version,
    )
    handoff.routes = lifecycle
    handoff.citations = citations
    native_factory = handoff._uow_factory
    originals, allocation_tasks, returns = [], [], []

    def observe_original():
        assert asyncio.current_task() is cleanup.owner
        original = native_factory()
        assert type(original) is AsyncUnitOfWork
        assert original.transaction_outcome is None
        assert original.terminal_release_complete is False
        originals.append(original)
        allocation_tasks.append(asyncio.current_task())
        return original

    async def observe_owned(handoff, record, cleanup, *, reason):
        assert handoff is owner.handoff and record is owner.record
        assert cleanup is record.cleanup
        assert asyncio.current_task() is cleanup.owner
        assert handoff.routes is lifecycle and reason == "cancel"
        before = _cleanup_completion_state(slot, cleanup)
        await owned_close(handoff=handoff, record=record, cleanup=cleanup, reason=reason)
        # No await occurs between method return and these observations. Outer
        # _clean may apply its scope later; route removal must not do that.
        assert _cleanup_completion_state(slot, cleanup) == before
        assert slot.acknowledged_cause_generation == 0
        assert cleanup.acknowledged_cause_generation == 0
        assert cleanup.applied_scopes == set()
        assert not slot.retired and slot.finish_permit is None
        assert not slot.finish_attempted
        assert len(originals) == 1
        returned_outcome = originals[0].transaction_outcome
        assert returned_outcome is not None and returned_outcome.state == "committed"
        assert returned_outcome.exit_complete is True
        assert originals[0].terminal_release_complete is True
        assert originals[0]._task_owner is None and originals[0]._sync is None
        expected = (
            before_cursor[0],
            4,
            "closing",
            False,
            False,
            removed_sources,
        ) if removed_sources is not None else before_cursor
        assert _cursor(owner) == expected
        returns.append(_cursor(owner))

    monkeypatch.setattr(handoff, "_uow_factory", observe_original)
    monkeypatch.setattr(lifecycle, "close_owned_turn", observe_owned)
    cleanup = handoff._request(record, "cancel")
    assert cleanup.owner is not None and cleanup.owner is not asyncio.current_task()
    primary = asyncio.CancelledError("original search body cancellation")
    producer_handoff_started = False
    try:
        if wrong_owner:
            with pytest.raises(PermissionError, match="^search_cleanup_owner$"):
                await owned_close(
                    handoff=handoff, record=record, cleanup=cleanup, reason="cancel"
                )
            assert originals == [] and returns == []
            assert _cursor(owner) == before_cursor
        with pytest.raises(asyncio.CancelledError) as raised:
            try:
                raise primary
            except asyncio.CancelledError as error:
                producer_handoff_started = True
                await handoff.failed(record, error)
                raise
        assert raised.value is primary
        assert getattr(primary, "__notes__", ()) == [
            "additional search cleanup failure: PermissionError"
        ]
        assert cleanup.owner.done() and not cleanup.owner.cancelled()
        assert cleanup.settlement.done()
        result = cleanup.settlement.result()
        assert result is cleanup.owner.result()
        assert type(result.error) is PermissionError
        assert str(result.error) == "search_status_pending_recovery"
        assert len(returns) == len(originals) == 1
        assert allocation_tasks == [cleanup.owner]
        outcome = originals[0].transaction_outcome
        assert outcome is not None and type(outcome.transaction_id) is UUID
        assert outcome.transaction_id.int != 0
        assert outcome.state == "committed" and outcome.exit_complete is True
        assert originals[0].terminal_release_complete is True
        assert originals[0]._task_owner is None and originals[0]._sync is None
        assert not originals[0]._owns_lock and not originals[0]._owner_claimed
        assert cleanup.cause_generation == slot.cause_generation == 1
        assert cleanup.acknowledged_cause_generation == slot.acknowledged_cause_generation == 0
        assert record.lease is None and record.cleanup is None
        assert record.closing and not slot.retired and slot.finish_permit is None
        assert slot.cursor is not None and slot.cursor.cleanup_complete is False
        assert handoff.finish(record, "CLOSED") is None
        assert network_calls == []
    finally:
        # Only an assertion before the first failed() invocation may hand the
        # producer off here. A prior failed() may retain unresolved ownership;
        # never suspend twice or manufacture another cleanup/recovery owner.
        if not producer_handoff_started and record.lease is not None:
            producer_handoff_started = True
            await handoff.failed(record, primary)
        assert cleanup.owner.done(), "actual cleanup owner must be joined before fixture exit"
```

## Exact unsent replacement (two executions)

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("consumed", (False, True))
async def test_turn_lifecycle_releases_real_unsent_route_and_preserves_status_integrity(
    database, route_clock, catalog, budget_evidence, consumed, monkeypatch
):
    async with _real_route(database, route_clock, catalog, budget_evidence) as (
        owner, authorized_route, adapter, signals
    ):
        repo = SqlSearchRouteAuthorizations()
        unrelated = ("unrelated.fixture", str(uuid4()), str(uuid4()))
        async with database.factory() as original:
            if consumed:
                await repo.consume_once_in_uow(
                    original, authorized_route.route_authorization_id, route_clock.now()
                )

            def unrelated_marker(tx):
                now = utc_storage(route_clock.now())
                tx.exec_driver_sql(
                    "INSERT INTO idempotency_receipts(id,operation,scope,idempotency_key,state,"
                    "first_seen_at,last_seen_at,expires_at) VALUES(?,?,?,?,'consumed',?,?,?)",
                    (str(uuid4()), *unrelated, now, now, utc_storage(authorized_route.expires_at)),
                )

            await original.run_sync(unrelated_marker)
            await original.commit()
        key, before_current, before_household, call_id, ledger_id = await _lifecycle_baseline(
            database, owner, authorized_route
        )
        assert (call_id is not None) is consumed
        assert ledger_id is None
        removed_sources = _SourceIds(
            reservation_id=authorized_route.budget_reservation_id,
            provider_call_id=None if call_id is None else UUID(bytes=call_id),
            cost_ledger_id=None if ledger_id is None else UUID(bytes=ledger_id),
        )
        await _close_through_actual_cleanup(
            database, owner, authorized_route, route_clock, monkeypatch,
            removed_sources=removed_sources, wrong_owner=not consumed,
        )
        assert signals == ["search_route_revocation"]
        async with database.factory() as original:
            events = await SearchRouteRevocationOutbox().pending_in_uow(original)
            assert len(events) == 1 and events[0].subject_id == authorized_route.subject_id
            assert events[0].purpose == "web_search"
            assert events[0].revoked_route_authorization_ids == (
                authorized_route.route_authorization_id,
            )

            def read(tx):
                assert tx.exec_driver_sql(
                    "SELECT 1 FROM runtime_settings WHERE key=?",
                    (repo._key(authorized_route.route_authorization_id),),
                ).fetchone() is None
                assert tx.exec_driver_sql(
                    "SELECT state,transport_phase FROM budget_reservations WHERE id=?",
                    (str(authorized_route.budget_reservation_id),),
                ).one() == ("released", "finished")
                assert tx.exec_driver_sql(
                    "SELECT count(*) FROM idempotency_receipts "
                    "WHERE operation='search.route.consume' AND scope=? AND idempotency_key=?",
                    (str(authorized_route.route_authorization_id), str(authorized_route.attempt_id)),
                ).scalar_one() == 0
                assert tx.exec_driver_sql(
                    "SELECT count(*) FROM idempotency_receipts "
                    "WHERE operation=? AND scope=? AND idempotency_key=?", unrelated,
                ).scalar_one() == 1
                if consumed:
                    assert tx.exec_driver_sql(
                        "SELECT outcome,transport_phase FROM provider_calls WHERE attempt_id=?",
                        (str(authorized_route.attempt_id),),
                    ).one() == ("cancelled", "finished")
                else:
                    assert tx.exec_driver_sql(
                        "SELECT count(*) FROM provider_calls WHERE attempt_id=?",
                        (str(authorized_route.attempt_id),),
                    ).scalar_one() == 0
                assert tx.exec_driver_sql(
                    "SELECT count(*) FROM search_status_route_index WHERE route_authorization_id=?",
                    (authorized_route.route_authorization_id.bytes,),
                ).scalar_one() == 0
                current = dict(tx.exec_driver_sql(
                    "SELECT * FROM search_status_current WHERE household_id=?",
                    (authorized_route.household_id.bytes,),
                ).mappings().one())
                expected = dict(before_current)
                expected.update(
                    revision=4, phase="closing", route_authorization_id=None,
                    transitioned_at=utc_storage(route_clock.now()),
                )
                assert current == expected
                assert current["reservation_id"] == authorized_route.budget_reservation_id.bytes
                assert current["context_session_id"] == authorized_route.session_id.bytes
                assert current["validation_entered"] == current["cleanup_complete"] == 0
                assert dict(tx.exec_driver_sql(
                    "SELECT * FROM search_status_household WHERE household_id=?",
                    (authorized_route.household_id.bytes,),
                ).mappings().one()) == before_household
                # Exercise the strict surviving-current/accounting proof; do
                # not substitute raw row reads or catch a source-proof failure.
                selected = owner.repository.select_in_uow(
                    tx, household_id=authorized_route.household_id
                )
                assert selected is not None
                assert selected.operation_key == key and selected.revision == 4
                assert selected.phase == "closing" and selected.validation_entered is False
                assert selected.route_authorization_id is None
                assert selected.reservation_id == authorized_route.budget_reservation_id
                assert selected.provider_call_id == removed_sources.provider_call_id
                assert selected.cost_ledger_id == removed_sources.cost_ledger_id
                assert selected.turn_id == authorized_route.turn_id
                assert selected.search_receipt_id is None

            await original.run_sync(read)
```

## Exact sent-preservation replacement

This uses real route consumption and `BudgetGuard.mark_sent`. The pre/post
snapshot comparison proves that the sole persistent addition is the one real
reconciliation outbox record; canonical source, index, current, watermark,
consume marker, budget and call rows remain byte-for-byte unchanged. The strict
repository select runs both before and after and must keep working.

```python
@pytest.mark.asyncio
async def test_turn_lifecycle_reconciles_real_in_flight_route_without_unsent_release(
    database, route_clock, catalog, budget_evidence, monkeypatch
):
    async with _real_route(database, route_clock, catalog, budget_evidence) as (
        owner, authorized_route, adapter, signals
    ):
        repo = SqlSearchRouteAuthorizations()
        async with database.factory() as original:
            await repo.consume_once_in_uow(
                original, authorized_route.route_authorization_id, route_clock.now()
            )
            await original.commit()
        await owner.guard.mark_sent(
            authorized_route.budget_reservation_id, authorized_route.attempt_id
        )
        key, before_current, before_household, call_id, ledger_id = await _lifecycle_baseline(
            database, owner, authorized_route
        )
        assert call_id is not None and ledger_id is None
        before = dict(await _snapshot(database))
        await _close_through_actual_cleanup(
            database, owner, authorized_route, route_clock, monkeypatch
        )
        assert signals == ["search_route_revocation"]
        async with database.factory() as original:
            events = await SearchRouteRevocationOutbox().pending_in_uow(original)
            assert len(events) == 1 and events[0].subject_id == authorized_route.subject_id
            assert events[0].purpose == "web_search"
            assert events[0].revoked_route_authorization_ids == ()
            assert await repo.require_issued_in_uow(
                original, authorized_route.route_authorization_id
            ) == authorized_route

            def read(tx):
                assert tx.exec_driver_sql(
                    "SELECT state,transport_phase FROM budget_reservations WHERE id=?",
                    (str(authorized_route.budget_reservation_id),),
                ).one() == ("sent", "marked_sent")
                assert tx.exec_driver_sql(
                    "SELECT count(*) FROM search_status_route_index WHERE route_authorization_id=?",
                    (authorized_route.route_authorization_id.bytes,),
                ).scalar_one() == 1
                assert dict(tx.exec_driver_sql(
                    "SELECT * FROM search_status_current WHERE household_id=?",
                    (authorized_route.household_id.bytes,),
                ).mappings().one()) == before_current
                assert dict(tx.exec_driver_sql(
                    "SELECT * FROM search_status_household WHERE household_id=?",
                    (authorized_route.household_id.bytes,),
                ).mappings().one()) == before_household
                selected = owner.repository.select_in_uow(
                    tx, household_id=authorized_route.household_id
                )
                assert selected is not None
                assert selected.operation_key == key and selected.revision == 3
                assert selected.phase == "reserved" and selected.validation_entered is False
                assert selected.route_authorization_id == authorized_route.route_authorization_id
                assert selected.reservation_id == authorized_route.budget_reservation_id
                assert selected.provider_call_id == UUID(bytes=call_id)
                assert selected.cost_ledger_id is None
                assert selected.search_receipt_id is None

            await original.run_sync(read)
        after = dict(await _snapshot(database))
        outbox_key = SearchRouteRevocationOutbox._key(events[0].event_id)
        added = tuple(row for row in after["runtime_settings"] if row[0] == outbox_key)
        assert len(added) == 1
        after["runtime_settings"] = tuple(
            row for row in after["runtime_settings"] if row[0] != outbox_key
        )
        assert after == before
```

## Deliberate boundaries and source checks

- `failed` preserves the exact original cancellation and records only the cleanup
  failure type. Settlement must specifically report `search_status_pending_recovery`;
  a swallowed owner/factory/source error cannot masquerade as expected Gate B.
- The immediate delegate observation forbids removal from acknowledging causes,
  applying scopes, retiring the slot or minting finish proof. The outer handoff
  may subsequently apply its resource scope; this is not an assertion about the
  final `applied_scopes` set.
- No new `_Cleanup`, fake lifecycle completion, outcome, permit, terminal source,
  status cursor or private ownership fields are manufactured. No cleanup coroutine
  is driven manually. No test task repairs the cleanup owner's original.
- The consumed case's real provider-call ID comes from the strict SQL baseline,
  not the older acknowledged cursor created before consumption. Primitive bytes
  cross the native worker boundary; the expected post-removal `_SourceIds` and
  final strict selection retain that proved call ID. The sent cursor stays
  unchanged even though its selected accounting also proves the later call ID.
- Confirmed current `_snapshot_in_uow` at
  `test_search_status_budget_writes.py:207` enumerates every non-`sqlite_%` table
  through `sqlite_master`, selects every column and deterministically orders
  all rows. `_snapshot` at line 222 executes this in a real native original.
  Sent preservation therefore includes source/index/current, household pointer,
  all finance/marker tables and any other application table; only the exact new
  outbox settings key is removed from the comparison.
- Confirmed current `SourceGate.__init__` at `source_gate.py:181` requires a
  callable `resolve`, and the actual citation manager constructor at
  `workflow.py:556` requires an exact `SourceGate`, callable `head`, and clock
  `now`/`monotonic`. The proposed network-rejecting objects meet these real
  constructor contracts; no manager or gate is replaced with a cleanup stub.
- `_real_route` fixture cleanup may later close the already-fully-released native
  originals retained by `_owner`; the proposed assertions prove they have no task
  owner or sync UoW before that fixture teardown.
- Preparation is not runtime evidence. Root should use the exact three existing
  selectors for RED/GREEN when implementation is authorized and inspect failures
  rather than weakening ownership, strict select or Gate B assertions.
