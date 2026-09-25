# Owned search route removal — regression checkpoint plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to execute the regression checkpoint. Steps use checkbox syntax for tracking.

**Goal:** Establish runnable genuine-owner regressions for the adopted owned route-removal repair before production implementation.

**Architecture:** Preserve the real migrated SQLCipher and signed route producers. Move both ordinary lifecycle cases from unowned turn-ID cleanup to the actual handoff-created cleanup task, retain sent-route preservation coverage, and add four native entry/unknown-commit faults. The full repair remains required; a RED checkpoint is not feature completion.

**Tech Stack:** Existing Python environment, pytest-asyncio, SQLAlchemy/SQLCipher and actual AsyncUnitOfWork.

## Global constraints

- Adopt `docs/superpowers/specs/2026-09-23-search-owned-route-removal-design.md` without narrowing its scope.
- This plan releases only the two named test files. No production/fixture API changes are released.
- Existing linked worktree: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.
- Preserve all pre-existing edits; no Git writes, dependencies, network, installed state, credentials, capture, Reachy or VPN operations.
- Exactly one named native runtime owner. All parallel preparations are source-only.
- Do not import or collect other held test drafts.
- No fake outcomes, candidates, cleanup ownership, replacement originals or foreign-task native recovery.
- Keep cancellation identity and genuine source/accounting/index/outbox assertions.
- Full native release is not equivalent to a known commit outcome.
- Seven expected RED cases prove only absence of the required owned entry point. Their deeper assertions must execute after implementation; initial RED is not fault-path evidence.
- Remaining empty/authority/stale-source/SQL rollback/cancellation/acknowledgement coverage stays mandatory in the full implementation plan.

## Task 1: Install and verify the exact regression checkpoint

**Files:**
- Modify: `tests/integration/search/test_search_route_persistence.py`.
- Create: `tests/integration/search/test_search_owned_route_entry_faults.py`.

**Interfaces:**
- Consumes unchanged `_real_route(database, route_clock, catalog, budget_evidence)`, `_snapshot(database)`, `_cursor(owner)`, and native transaction APIs.
- Requires proposed production `SearchRouteTurnLifecycle.close_owned_turn(*, handoff, record, cleanup, reason) -> None`.
- Produces the two lifecycle functions named in Appendix A (three parametrized executions), its exact helper functions, and the four native fault functions in Appendix B.
- Later production implementation must satisfy these assertions without weakening genuine ownership, source proof, failure retention or expected terminal-completion-unavailable behavior.

- [ ] **Step 1: Preserve and verify the current files.** Read both appendices completely. Confirm the four fault names are absent and that the persistence file still has the two original lifecycle functions. Preserve a before-relative snapshot through apply_patch; do not stage or reset anything.
- [ ] **Step 2: Apply exact test code.** Add Appendix A imports and shared helpers to the persistence module. Replace only its two lifecycle functions with the two Appendix A replacements; preserve all other functions and `_real_route`. Concatenate Appendix B's five Python blocks, in order, into the new fault module. The appended preparation prose is explanatory, not executable code.
- [ ] **Step 3: Check syntax and formatting without importing other drafts.**

```sh
.venv/bin/ruff check tests/integration/search/test_search_route_persistence.py tests/integration/search/test_search_owned_route_entry_faults.py
.venv/bin/ruff format tests/integration/search/test_search_route_persistence.py tests/integration/search/test_search_owned_route_entry_faults.py
```

Formatting-only adaptation is allowed. Correct import ordering and report any real test-code mismatch; never weaken assertions.

- [ ] **Step 4: Run this exact RED selection.**

```sh
.venv/bin/pytest -q tests/integration/search/test_search_route_persistence.py tests/integration/search/test_search_owned_route_entry_faults.py --tb=short -m 'not live_cloud and not reachy_hardware'
```

Expected: eleven collected executions; seven failures at `mandatory owned route lifecycle is missing` and four unaffected passes. Existing full persistence baseline was seven executions, two failing and five passing; replacing its three lifecycle executions leaves four unaffected cases. No timeout, collection/import failure, leaked native owner or unintended failure counts as expected RED.

- [ ] **Step 5: Independently review the test-only diff and record the real results.** An independent task reviewer reports both specification and code-quality verdicts. Root checks preserved assertions and exact failure locations, records terminal command handles and final hashes. If implementation has not begun, keep this checkpoint explicitly RED; do not mark the owned removal or full Phase 1 complete.
- [ ] **Step 6: Hand off to the full owned-removal implementation.** Preserve these exact tests for GREEN and deeper fault-path execution. The source-only production code plans remain unreleased until assembled/self-reviewed. No commit or branch-finishing operation is authorized.

## Self-review

This deliberately executes the first regression checkpoint, not the full adopted repair. Both genuine unsent cases, sent preservation and the four specifically enumerated native faults have complete code below. No production changes are hidden in this checkpoint. Current production lacks the mandatory method, so every changed/new path checks it before creating a cleanup task. All unaffected persistence tests stay intact. Additional adopted-spec tests are explicitly obligations of the full implementation, not waived by this checkpoint.

## Appendix A — exact persistence helpers and replacements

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


## Appendix B — exact native fault module

# Owned route entry and ambiguous-commit fault tests

2026-09-23. Source-only exact test preparation. This document is the only file
written; no Python, tests, statics, Git writes, network or external runtime ran.
The adopted contract is
`docs/superpowers/specs/2026-09-23-search-owned-route-removal-design.md`.
Field/method names follow the current bridge map: `slot.route_removal`,
`slot.route_removal_ack`, and the actual mandatory `close_owned_turn` method.
The adopted tuple-capture spec takes precedence over older bytes-codec text.

This packet covers four failures only. It is candidate code for a dedicated
integration module named by the implementation plan; it is not collected here.
It imports the unchanged `_real_route` signed native producer and real migrated
fixtures. No positive outcome, claim, candidate, cursor or cleanup owner is
constructed by the test.

## Imports and common genuine-owner harness

These cases deliberately let the actual `_request` task enter the early owned
route branch while the producer remains active. After the route failure/recovery
returns, the real producer calls `failed` once. One factory attempt then proves
that early failure is not retried by the later scope loop.

```python
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from types import SimpleNamespace
from uuid import UUID

import pytest
from sqlalchemy.engine import Connection
from tuntun_core.adapters.sqlcipher import async_unit_of_work as async_uow_module
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
from tuntun_core.services.search.route_authorization import (
    SearchRouteRevocationEffects,
    SearchRouteRevocationOutbox,
    SearchRouteTurnLifecycle,
    SqlSearchRouteAuthorizations,
)
from tuntun_core.services.search.source_gate import SourceGate
from tuntun_core.services.search.workflow import InMemoryCitationRegistryManager

from tests.fixtures.search_status_owned import _cursor
from tests.integration.search.test_search_route_persistence import _real_route
from tests.integration.search.test_search_status_budget_writes import (
    _snapshot,
    database,
    route_clock,
)

pytest_plugins = ("tests.fixtures.budget",)
pytestmark = pytest.mark.asyncio
__all__ = ["database", "route_clock"]
_WAIT_SECONDS = 10


class _EntryFault(RuntimeError):
    def add_note(self, note):
        raise AssertionError("cleanup must bypass an overridden note hook")


async def _wait_event(event):
    async with asyncio.timeout(_WAIT_SECONDS):
        await event.wait()


async def _quiesce_producer_once(case):
    assert case.cleanup is not None
    assert not case.producer_handoff_started
    case.producer_handoff_started = True
    with pytest.raises(asyncio.CancelledError) as caught:
        try:
            raise case.body_primary
        except asyncio.CancelledError as primary:
            await case.owner.handoff.failed(case.owner.record, primary)
            raise
    assert caught.value is case.body_primary


def _request_cleanup(case):
    assert case.cleanup is None
    case.cleanup = case.owner.handoff._request(case.owner.record, "cancel")
    assert case.cleanup.owner is not None
    assert case.cleanup.owner is not asyncio.current_task()
    return case.cleanup


def _assert_cleanup_error(case, primary):
    cleanup = case.cleanup
    assert cleanup is not None and cleanup.owner is not None
    assert cleanup.owner.done() and not cleanup.owner.cancelled()
    assert cleanup.settlement.done()
    result = cleanup.settlement.result()
    assert result is cleanup.owner.result() and result.error is primary
    assert case.route_errors == [primary]
    assert case.route_tasks == [cleanup.owner]
    assert case.factory_tasks == [cleanup.owner]
    assert getattr(case.body_primary, "__notes__", ()) == [
        "additional search cleanup failure: _EntryFault"
    ]
    assert case.owner.record.status is case.slot
    assert not case.slot.retired and case.slot.finish_permit is None
    assert case.slot.acknowledged_cause_generation == 0
    assert cleanup.acknowledged_cause_generation == 0
    assert cleanup.applied_scopes == set()
    assert _cursor(case.owner) == case.cursor
    assert case.network_calls == []


async def _probe_pending_in_actual_owner(case, cleanup):
    handoff, record, slot = case.owner.handoff, case.owner.record, case.slot
    assert asyncio.current_task() is cleanup.owner
    attempt = slot.route_removal
    assert attempt is not None and attempt.original is case.originals[0]
    assert attempt.owner is cleanup.owner
    retained = (record.lease, record.cleanup, record.producer_quiescent, record.phase)
    assert retained[0] is not None and retained[1] is cleanup
    assert not slot.finish_attempted and slot.finish_permit is None
    assert handoff.status._pending(slot) is attempt.settlement
    # These calls run in the authorized cleanup task. A foreign-owner rejection
    # cannot pass the pending-attempt/one-shot-finish assertions accidentally.
    assert handoff.finish(record, "CLEANUP_FAILED") is None
    assert not slot.finish_attempted and slot.finish_permit is None
    assert (record.lease, record.cleanup, record.producer_quiescent, record.phase) == retained
    count = len(case.factory_tasks)
    with pytest.raises(PermissionError):
        await case.owned_close(
            handoff=handoff, record=record, cleanup=cleanup, reason="cancel"
        )
    assert len(case.factory_tasks) == count
    assert slot.route_removal is attempt and attempt.original is case.originals[0]
    assert (record.lease, record.cleanup, record.producer_quiescent, record.phase) == retained
    assert not slot.finish_attempted and not slot.retired
    case.pending_probes.append((attempt, asyncio.current_task()))


@asynccontextmanager
async def _entry_case(database, route_clock, catalog, budget_evidence, monkeypatch):
    async with _real_route(database, route_clock, catalog, budget_evidence) as (
        owner, route, adapter, signals
    ):
        slot = owner.record.status
        assert slot is not None
        lifecycle = SearchRouteTurnLifecycle(
            uow_factory=database.factory,
            revocation_effects=SearchRouteRevocationEffects(SearchRouteRevocationOutbox()),
            clock=route_clock.now,
        )
        owned_close = getattr(lifecycle, "close_owned_turn", None)
        assert callable(owned_close), "mandatory owned route lifecycle is missing"
        assert hasattr(slot, "route_removal") and slot.route_removal is None
        case = SimpleNamespace(
            owner=owner, route=route, lifecycle=lifecycle, owned_close=owned_close,
            slot=slot, cursor=_cursor(owner), signals=signals,
            original_factory=owner.handoff._uow_factory,
            originals=[], factory_tasks=[], preparations=[], factory_fault=None,
            route_errors=[], route_tasks=[], route_finished=asyncio.Event(),
            cleanup=None, producer_handoff_started=False,
            body_primary=asyncio.CancelledError("original body cancellation"),
            probe_unknown=False, pending_probes=[], network_calls=[],
        )

        class NoNetwork:
            async def resolve(self, hostname, port):
                case.network_calls.append("resolve")
                raise AssertionError("entry-fault cleanup must not resolve a public source")

            async def head(self, *args, **kwargs):
                case.network_calls.append("head")
                raise AssertionError("entry-fault cleanup must not issue a request")

        network = NoNetwork()
        owner.handoff.citations = InMemoryCitationRegistryManager(
            source_gate=SourceGate(network), head_transport=network, clock=route_clock
        )
        owner.handoff.routes = lifecycle

        def observe_factory():
            cleanup = owner.record.cleanup
            assert cleanup is not None and asyncio.current_task() is cleanup.owner
            attempt = slot.route_removal
            assert attempt is not None and attempt.original is None
            case.factory_tasks.append(asyncio.current_task())
            case.preparations.append(attempt)
            if case.factory_fault is not None:
                raise case.factory_fault
            original = case.original_factory()
            assert type(original) is AsyncUnitOfWork
            assert original.transaction_outcome is None
            assert original.terminal_release_complete is False
            case.originals.append(original)
            return original

        async def observe_route(handoff, record, cleanup, *, reason):
            assert handoff is owner.handoff and record is owner.record
            assert cleanup is record.cleanup and asyncio.current_task() is cleanup.owner
            assert handoff.routes is lifecycle and reason == "cancel"
            case.route_tasks.append(asyncio.current_task())
            try:
                await owned_close(handoff=handoff, record=record, cleanup=cleanup, reason=reason)
            except BaseException as error:
                case.route_errors.append(error)
                if case.probe_unknown:
                    await _probe_pending_in_actual_owner(case, cleanup)
                raise
            finally:
                case.route_finished.set()

        with monkeypatch.context() as patch:
            patch.setattr(owner.handoff, "_uow_factory", observe_factory)
            patch.setattr(lifecycle, "close_owned_turn", observe_route)
            try:
                yield case
            finally:
                # Test-specific native fault contexts and recovery gates unwind
                # before this harness. Never call failed() twice or adopt an UoW.
                if case.cleanup is not None and not case.producer_handoff_started:
                    await _quiesce_producer_once(case)
                if case.cleanup is not None:
                    assert case.cleanup.owner.done()
                # Fixture teardown cannot supply native recovery evidence.
                assert all(original.terminal_release_complete for original in case.originals)
```

## 1. Factory failure before any original

```python
async def test_owned_route_factory_failure_abandons_only_unnoted_attempt(
    database, route_clock, catalog, budget_evidence, monkeypatch
):
    async with _entry_case(database, route_clock, catalog, budget_evidence, monkeypatch) as case:
        before = await _snapshot(database)
        primary = _EntryFault("private factory failure")
        case.factory_fault = primary
        _request_cleanup(case)
        await _wait_event(case.route_finished)
        await _quiesce_producer_once(case)
        _assert_cleanup_error(case, primary)
        assert case.originals == []
        assert len(case.preparations) == 1
        attempt = case.preparations[0]
        assert attempt.original is None and attempt.settlement.done()
        assert not attempt.bound and not attempt.claimed and attempt.candidate is None
        assert case.slot.route_removal is None
        assert case.slot.route_removal_ack == (attempt.token, "no_transaction")
        assert case.owner.record.lease is None and case.owner.record.cleanup is None
        assert case.signals == []
        assert await _snapshot(database) == before
```

## 2. Native constructor failure before sync allocation

This replaces only the native construction call with an exception. It returns
no fake sync UoW or outcome. The real async original acquires/releases the real
factory lock and invokes its actual owner callbacks.

```python
async def test_owned_route_constructor_failure_observes_native_no_transaction(
    database, route_clock, catalog, budget_evidence, monkeypatch
):
    async with _entry_case(database, route_clock, catalog, budget_evidence, monkeypatch) as case:
        before = await _snapshot(database)
        primary = _EntryFault("private constructor failure")
        constructors = []

        def fail_constructor(engine):
            cleanup = case.owner.record.cleanup
            assert cleanup is not None and asyncio.current_task() is cleanup.owner
            assert engine is database.engine and len(case.originals) == 1
            original = case.originals[0]
            assert case.slot.route_removal.original is original
            assert database.factory._transaction_lock.locked()
            assert database.factory._active_owner is cleanup.owner
            assert original._owns_lock and original._owner_claimed and original._sync is None
            constructors.append(asyncio.current_task())
            raise primary

        with monkeypatch.context() as patch:
            patch.setattr(async_uow_module, "UnitOfWork", fail_constructor)
            cleanup = _request_cleanup(case)
            await _wait_event(case.route_finished)
            await _quiesce_producer_once(case)
            _assert_cleanup_error(case, primary)
            assert constructors == [cleanup.owner]
            assert len(case.originals) == 1
            original = case.originals[0]
            assert original.transaction_outcome is None
            assert original.terminal_release_complete is True
            assert original._task_owner is None and original._sync is None
            assert not original._owns_lock and not original._owner_claimed
            assert not database.factory._transaction_lock.locked()
            assert database.factory._active_owner is None
            attempt = case.preparations[0]
            assert attempt.entry_settled and not attempt.bound
            assert attempt.transaction_id is None and attempt.settlement.done()
            assert case.slot.route_removal is None
            assert case.slot.route_removal_ack == (attempt.token, "no_transaction")
        assert case.signals == []
        assert await _snapshot(database) == before
```

## 3. Real partial BEGIN, failed native exit, original-task recovery

`UnitOfWork.__enter__` first performs its real BEGIN, then raises. Its first
native exit is faulted before rollback/close, leaving a real active transaction
and lock. The lifecycle's own `aclose` call is observed and paused in its actual
cleanup task. The producer only restores the injected hooks and opens the gate;
the same cleanup task invokes native `aclose`, native rollback/close and the
lifecycle acknowledgement. No outer task calls original `aclose` or ack.

```python
async def test_owned_route_partial_entry_recovers_before_owner_returns(
    database, route_clock, catalog, budget_evidence, monkeypatch
):
    async with _entry_case(database, route_clock, catalog, budget_evidence, monkeypatch) as case:
        before = await _snapshot(database)
        primary = _EntryFault("private failure after real BEGIN")
        secondary = RuntimeError("private first native exit failure")
        entered, exit_calls, recovered, probe_errors = [], [], [], []
        paused, resume = asyncio.Event(), asyncio.Event()
        native_enter, native_exit, native_aclose = (
            UnitOfWork.__enter__, UnitOfWork.__exit__, AsyncUnitOfWork.aclose
        )

        def enter_then_fail(unit):
            native_enter(unit)
            assert unit.active and unit.connection is not None
            entered.append(unit)
            raise primary

        def fail_first_exit(unit, exc_type, exc, traceback):
            if entered and unit is entered[0]:
                exit_calls.append(unit)
                if len(exit_calls) == 1:
                    raise secondary
            return native_exit(unit, exc_type, exc, traceback)

        async def owned_recovery(original):
            if not any(original is item for item in case.originals):
                return await native_aclose(original)
            if original.terminal_release_complete:
                return await native_aclose(original)
            cleanup = case.owner.record.cleanup
            assert cleanup is not None and asyncio.current_task() is cleanup.owner
            assert original is case.originals[0] and original._sync is entered[0]
            active = original.transaction_outcome
            assert active is not None and active.state == "active" and not active.exit_complete
            attempt = case.slot.route_removal
            assert attempt is not None and attempt.original is original
            assert attempt.entry_settled and not attempt.bound
            assert attempt.transaction_id == active.transaction_id
            assert not attempt.claimed and attempt.candidate is None
            assert database.factory._transaction_lock.locked()
            try:
                await _probe_pending_in_actual_owner(case, cleanup)
            except BaseException as error:
                # Let the actual owner complete recovery even if a test-only
                # observation fails; the producer asserts this list is empty.
                probe_errors.append(error)
            paused.set()
            await resume.wait()
            await native_aclose(original)
            recovered.append((original, asyncio.current_task(), active.transaction_id))

        with monkeypatch.context() as patch:
            patch.setattr(UnitOfWork, "__enter__", enter_then_fail)
            patch.setattr(UnitOfWork, "__exit__", fail_first_exit)
            patch.setattr(AsyncUnitOfWork, "aclose", owned_recovery)
            cleanup = _request_cleanup(case)
            try:
                await _wait_event(paused)
                assert len(case.originals) == len(entered) == len(exit_calls) == 1
                assert case.slot.route_removal.original is case.originals[0]
                assert not case.originals[0].terminal_release_complete
                assert case.owner.record.cleanup is cleanup
                assert not case.slot.finish_attempted
            finally:
                # Restoration/unblocking only; no native recovery or new task.
                patch.setattr(UnitOfWork, "__enter__", native_enter)
                patch.setattr(UnitOfWork, "__exit__", native_exit)
                resume.set()
            await _wait_event(case.route_finished)
            await _quiesce_producer_once(case)
            _assert_cleanup_error(case, primary)
            assert probe_errors == []
            assert len(recovered) == 1 and len(case.pending_probes) == 1
            original, recovery_task, identity = recovered[0]
            assert original is case.originals[0] and recovery_task is cleanup.owner
            assert type(identity) is UUID and identity.int != 0
            outcome = original.transaction_outcome
            assert outcome is not None and outcome.transaction_id == identity
            assert outcome.state == "rolled_back" and outcome.exit_complete is True
            assert original.terminal_release_complete is True and original._sync is None
            assert original._task_owner is None and not database.factory._transaction_lock.locked()
            attempt = case.preparations[0]
            assert attempt.settlement.done() and case.slot.route_removal is None
            assert case.slot.route_removal_ack == (attempt.token, "rolled_back")
            assert any("cleanup failure" in note for note in primary.__notes__)
            assert all("private first native exit failure" not in note for note in primary.__notes__)
        assert case.signals == []
        assert await _snapshot(database) == before
```

## 4. Real driver commit followed by failure retains unknown ownership

The real driver commits the genuine removal/outbox and then raises. Native
outcome logic therefore records `unknown`, including after its own full close.
Strict SQL evidence may establish that writes landed, but it must not replace
the original's unknown outcome or advance its in-memory cursor.

```python
async def test_owned_route_unknown_commit_retains_original_without_finish_or_replay(
    database, route_clock, catalog, budget_evidence, monkeypatch
):
    async with _entry_case(database, route_clock, catalog, budget_evidence, monkeypatch) as case:
        primary = _EntryFault("private original commit delivery failure")
        native_commit = Connection.commit
        committed = []
        case.probe_unknown = True
        lease = case.owner.record.lease
        producer_signal = case.owner.record.producer_quiescent

        def commit_then_fail(connection):
            if case.originals:
                original = case.originals[0]
                if original._sync is not None and connection is original._sync.connection:
                    native_commit(connection)
                    committed.append(connection)
                    raise primary
            return native_commit(connection)

        with monkeypatch.context() as patch:
            patch.setattr(Connection, "commit", commit_then_fail)
            cleanup = _request_cleanup(case)
            await _wait_event(case.route_finished)
            await _quiesce_producer_once(case)
            _assert_cleanup_error(case, primary)
        assert len(committed) == len(case.originals) == len(case.pending_probes) == 1
        original = case.originals[0]
        outcome = original.transaction_outcome
        assert outcome is not None and outcome.state == "unknown" and outcome.exit_complete
        assert original.terminal_release_complete is True
        assert original._sync is None and original._task_owner is None
        assert not database.factory._transaction_lock.locked()
        attempt = case.slot.route_removal
        assert attempt is case.preparations[0]
        assert attempt.original is original and attempt.owner is cleanup.owner
        assert attempt.transaction_id == outcome.transaction_id
        assert attempt.entry_settled and attempt.bound and attempt.claimed
        assert attempt.candidate is not None and attempt.settlement.done()
        assert case.slot.route_removal_ack is None
        assert case.owner.handoff.status._pending(case.slot) is attempt.settlement
        assert case.owner.record.lease is lease and case.owner.record.cleanup is cleanup
        assert case.owner.record.producer_quiescent is producer_signal and producer_signal.done()
        assert not case.slot.finish_attempted and case.slot.finish_permit is None
        assert not case.slot.retired and _cursor(case.owner) == case.cursor

        async with database.factory() as read_original:
            events = await SearchRouteRevocationOutbox().pending_in_uow(read_original)
            assert len(events) == 1
            assert events[0].revoked_route_authorization_ids == (case.route.route_authorization_id,)

            def read(tx):
                assert tx.exec_driver_sql(
                    "SELECT 1 FROM runtime_settings WHERE key=?",
                    (SqlSearchRouteAuthorizations._key(case.route.route_authorization_id),),
                ).fetchone() is None
                assert tx.exec_driver_sql(
                    "SELECT state,transport_phase FROM budget_reservations WHERE id=?",
                    (str(case.route.budget_reservation_id),),
                ).one() == ("released", "finished")
                selected = case.owner.repository.select_in_uow(
                    tx, household_id=case.route.household_id
                )
                assert selected is not None and selected.operation_key == case.cursor[0]
                assert selected.revision == 4 and selected.phase == "closing"
                assert selected.route_authorization_id is None

            await read_original.run_sync(read)
        # SQL verification cannot acknowledge, replace or repair the original.
        assert case.slot.route_removal is attempt and attempt.original is original
        assert original.transaction_outcome == outcome and outcome.state == "unknown"
        assert _cursor(case.owner) == case.cursor
        assert len(case.factory_tasks) == 1
```

## Source adaptation and limits

- Native constructor fault is adapted from
  `test_transaction_outcomes.py::test_preallocation_failure_releases_only_authority_it_claimed`.
- The real BEGIN/failed-exit hook is adapted from
  `test_async_transactions.py::test_entry_failure_retains_live_writer_when_cleanup_cannot_close`.
  Its recovery moves into the actual route cleanup task's own `aclose` call.
- Commit-then-raise uses the real driver seam already exercised in
  `test_search_status_route_shell.py::test_route_unknown_commit_and_incomplete_exit_remain_fenced`.
  This packet does not perform that older test's test-task recovery/ack pattern.
- Pending probes run in the actual cleanup task and compare record, signal,
  attempt and original identities. Recursive owned invocation is a negative
  pending guard probe; it cannot call the factory a second time.
- No helper calls native `aclose` from the producer or fixture task. All four
  cases establish complete native release before `_real_route` teardown can
  idempotently close retained references. Unknown remains semantically retained
  even though its native resources are fully released. `_owner` may release its
  test lifetime lease after the already-done task; it supplies no SQL/outcome/
  status acknowledgement or finish proof.
- No assertion is relaxed into a positive fake to satisfy this preparation.
  Future runtime owners must report fixture/implementation differences and
  preserve exact original-error, native-release and retained-owner evidence.

