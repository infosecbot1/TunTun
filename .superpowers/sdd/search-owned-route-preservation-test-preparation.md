# Genuine owned route preservation supplemental test plan

> **For agentic workers:** Apply under the already assigned implementation/runtime
> owner using `superpowers:executing-plans`. This packet is source-only preparation;
> it does not authorize a second runtime owner or additional agents.

**Goal:** Prove preservation of authentic settled, answered, and rejected current
routes through one real owned cleanup, including the terminal current row's null
session and the canonical route's original admitted session.

**Architecture:** Use `answer_fixture` and `_ReceiptFactory` for the real signed
start/reservation/route/provider settlement/validation/receipt producers. Stop at
an acknowledged producer boundary, request cleanup synchronously, then immediately
raise the exact sentinel so `ControlledSearchWorkflow.answer` itself invokes
`handoff.failed` and quiesces its producer before the scheduled cleanup runs.
Observe the actual native original, real bridge acknowledgement, and unchanged
strict source/accounting graph. Only the genuine reconciliation outbox may grow.

**Tech stack:** Existing migrated SQLCipher/native async UoW, pytest-asyncio,
existing search answer fixture and real source proof.

## Constraints and evidence

- Prepared 2026-09-23 from the adopted owned-route spec and repository, bridge,
  and shell packets `search-unsent-owned-*-code-plan.md` /
  `search-unsent-owned-shell-preparation.md`.
- This author ran no Python, tests, static checks, Git, installs, network calls,
  external runtime, or native database. Only this Markdown file is written.
- This supplements existing sent-route preservation and owned entry-fault tests.
  It does not replace those assertions or widen historical/consent/Gate B scope.
- No fabricated positive authority, receipt, candidate, native outcome, cursor,
  financial row, or cleanup task. Observers delegate real production methods.
- `TwoPassSearchOrchestrator._enter_validation` is the settled boundary: its
  actual transaction/exit/ack completes and returns r5 `validating`, with real
  successful settled accounting and no receipt. This specifically covers
  validation=true preservation without constructing finance SQL.
- `ControlledSearchReceiptStore.record` is the terminal boundary: delegate first,
  then observe r6 `answered` or `rejected`, the real receipt and null current
  session. `_ReceiptFactory` covers both no-sources and bad-citation rejection.
- Do not let `workflow.answer` return successfully and subsequently reopen it;
  that has already called one-shot finish. The wrappers below raise before that.
- Await baseline proof/snapshot *before* requesting cleanup. There is no await
  between `_request(record, "error")` and raising the sentinel. `failed()` then
  quiesces the producer synchronously before waiting for cleanup, so `_clean`
  takes its per-scope path once. The route observer rejects a second invocation.
- Immediate owned-return assertions run without an intervening await. Database
  verification follows inside that observer, before it returns to outer `_clean`.
- The lifecycle's legacy factory is a raising trap. Owned cleanup must allocate
  the exact native original from the handoff factory, as required by the design.

## Task: install the complete supplemental module

**Create:** `tests/integration/search/test_search_owned_route_preservation.py`.

**Consumes:** Existing `answer_fixture`, `_ReceiptFactory`, `_cursor`,
`_cleanup_completion_state`, `_snapshot`, genuine proof functions, and the
assembled mandatory owned-route implementation. No existing fixture edit is
needed. The `SimpleNamespace` below only packages real handoff/record references
for the existing read-only `_cursor` helper; it does not create an owner.

- [ ] Copy this complete module exactly, resolving an actual implementation API
  spelling difference only against the adopted spec and final bridge code.

```python
"""Authentic settled and receipt-bound current route preservation."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from uuid import UUID

import pytest
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
from tuntun_core.services.search.receipts import (
    ControlledSearchReceiptStore,
    verify_persisted_search_receipt_in_uow,
    verify_search_accounting_in_uow,
)
from tuntun_core.services.search.route_authorization import (
    SearchRouteRevocationEffects,
    SearchRouteRevocationOutbox,
    SearchRouteTurnLifecycle,
    SqlSearchRouteAuthorizations,
)
from tuntun_core.services.search.source_gate import SourceGate
from tuntun_core.services.search.two_pass import TwoPassSearchOrchestrator
from tuntun_core.services.search.workflow import InMemoryCitationRegistryManager
from tuntun_core.workflows.conversation import ControlledSearchPlannedBranch

from tests.fixtures.search_answer_path import _provider_context, answer_fixture
from tests.fixtures.search_status_owned import _cursor
from tests.integration.search.test_openai_search_adapter import provider_response
from tests.integration.search.test_search_route_persistence import (
    _cleanup_completion_state,
)
from tests.integration.search.test_search_status_answer_path import _ReceiptFactory
from tests.integration.search.test_search_status_budget_writes import (
    _snapshot,
    database,
    route_clock,
)

pytest_plugins = ("tests.fixtures.budget",)
pytestmark = pytest.mark.asyncio
__all__ = ["database", "route_clock"]


class _PreservationBoundary(RuntimeError):
    pass


def _assert_native_release(original):
    assert type(original) is AsyncUnitOfWork
    outcome = original.transaction_outcome
    assert outcome is not None
    assert type(outcome.transaction_id) is UUID and outcome.transaction_id.int != 0
    assert outcome.state == "committed" and outcome.exit_complete is True
    assert original.terminal_release_complete is True
    assert original._task_owner is None and original._sync is None
    assert not original._owns_lock and not original._owner_claimed
    return outcome.transaction_id


async def _assert_strict_preserved_graph(case):
    f, route = case.fixture, case.route
    cursor = case.cursor
    sources = cursor.sources
    assert route.session_id == f.admission.context_session_id
    assert route.session_id == case.record.status.start._context_session_id

    def read(db):
        accounting = verify_search_accounting_in_uow(
            db,
            reservation_id=route.budget_reservation_id,
            household_id=route.household_id,
            turn_id=route.turn_id,
            route=route,
            budget_evidence=f.evidence,
            now=f.clock.now(),
        )
        assert (
            accounting.reservation_state,
            accounting.transport_phase,
            accounting.provider_call_outcome,
        ) == ("settled", "finished", "succeeded")
        assert accounting.settled_at is not None
        assert accounting.charged_micros_sgd is not None
        assert accounting.provider_call_id is not None
        assert accounting.cost_ledger_id is not None
        assert accounting.provider_call_id == sources.provider_call_id
        assert accounting.cost_ledger_id == sources.cost_ledger_id
        receipt = verify_persisted_search_receipt_in_uow(
            db, route=route, budget_evidence=f.evidence, now=f.clock.now()
        )
        if case.phase == "validating":
            assert receipt is None and sources.receipt_id is None
            assert case.receipts == []
        else:
            assert receipt is not None and len(case.receipts) == 1
            assert receipt.receipt_id == sources.receipt_id
            assert receipt.receipt_id == case.receipts[0].receipt_id
            expected = (
                "answered_with_citations"
                if case.phase == "answered"
                else "no_accepted_public_sources"
            )
            assert receipt.outcome == case.receipts[0].decision_code == expected
            assert receipt.route_authorization_id == route.route_authorization_id
            assert receipt.provider_call_id == accounting.provider_call_id
            assert receipt.cost_ledger_id == accounting.cost_ledger_id

        selected = f.repository.select_in_uow(db, household_id=route.household_id)
        assert selected is not None
        assert selected.operation_key == cursor.key
        assert (selected.revision, selected.phase, selected.validation_entered) == (
            case.revision, case.phase, True
        )
        assert selected.turn_id == route.turn_id
        assert selected.route_authorization_id == route.route_authorization_id
        assert selected.reservation_id == route.budget_reservation_id
        assert selected.provider_call_id == sources.provider_call_id
        assert selected.cost_ledger_id == sources.cost_ledger_id
        assert selected.search_receipt_id == sources.receipt_id
        assert selected.decision_audit_receipt_id is None

        current = db.exec_driver_sql(
            "SELECT context_session_id,revision,phase,validation_entered,"
            "cleanup_complete,receipt_id FROM search_status_current "
            "WHERE household_id=?",
            (route.household_id.bytes,),
        ).one()
        expected_session = route.session_id.bytes if case.phase == "validating" else None
        expected_receipt = None if sources.receipt_id is None else sources.receipt_id.bytes
        assert tuple(current) == (
            expected_session, case.revision, case.phase, 1, 0, expected_receipt
        )
        index = db.exec_driver_sql(
            "SELECT operation_id,admission_sequence,revision,phase,"
            "validation_entered,receipt_id FROM search_status_route_index "
            "WHERE household_id=? AND route_authorization_id=?",
            (route.household_id.bytes, route.route_authorization_id.bytes),
        ).one()
        assert tuple(index) == (
            cursor.key.operation_id.bytes,
            cursor.key.admission_sequence,
            case.revision,
            case.phase,
            1,
            expected_receipt,
        )

    async with f.database.factory() as original:
        stored_route = await SqlSearchRouteAuthorizations().require_issued_in_uow(
            original, route.route_authorization_id
        )
        assert stored_route == route
        assert stored_route.session_id == f.admission.context_session_id
        await original.run_sync(read)
        await original.rollback()


async def _assert_only_reconciliation_added(case):
    async with case.fixture.database.factory() as original:
        events = await SearchRouteRevocationOutbox().pending_in_uow(original)
        await original.rollback()
    assert len(events) == 1
    event = events[0]
    assert event.subject_id == case.route.subject_id
    assert event.purpose == "web_search"
    assert event.revoked_route_authorization_ids == ()
    assert event.occurred_at == case.fixture.clock.now()
    outbox_key = SearchRouteRevocationOutbox._key(event.event_id)
    after = dict(await _snapshot(case.fixture.database))
    assert all(row[0] != outbox_key for row in case.before["runtime_settings"])
    added = tuple(row for row in after["runtime_settings"] if row[0] == outbox_key)
    assert len(added) == 1
    after["runtime_settings"] = tuple(
        row for row in after["runtime_settings"] if row[0] != outbox_key
    )
    assert after == case.before
    assert case.signals == ["search_route_revocation"]


async def _arm_and_stop(case, monkeypatch):
    f, record = case.fixture, case.record
    handoff, slot = f.workflow._handoff, record.status
    assert slot is not None and slot.cursor is not None
    assert not case.armed and not record.closing
    assert record.cleanup is None and record.lease is not None
    assert record.producer_quiescent is not None and not record.producer_quiescent.done()
    assert slot.attempt is None and slot.acknowledgment == "committed"
    assert slot.route_removal is None
    assert not slot.finish_attempted and slot.finish_permit is None and not slot.retired
    assert (slot.cursor.revision, slot.cursor.phase, slot.cursor.validation_entered) == (
        case.revision, case.phase, True
    )
    assert not slot.cursor.cleanup_complete
    case.cursor = slot.cursor
    case.cursor_value = _cursor(case.owner)
    await _assert_strict_preserved_graph(case)
    async with f.database.factory() as original:
        assert await SearchRouteRevocationOutbox().pending_in_uow(original) == ()
        await original.rollback()
    case.before = dict(await _snapshot(f.database))

    def forbidden_legacy_factory():
        raise AssertionError("owned cleanup must use its handoff native factory")

    lifecycle = SearchRouteTurnLifecycle(
        uow_factory=forbidden_legacy_factory,
        revocation_effects=SearchRouteRevocationEffects(SearchRouteRevocationOutbox()),
        clock=f.clock.now,
    )
    real_close = lifecycle.close_owned_turn
    native_factory = handoff._uow_factory
    real_ack = handoff._status_ack_route_original

    class NoNetwork:
        async def resolve(self, hostname, port):
            case.network_calls.append("resolve")
            raise AssertionError("preservation cleanup must not resolve sources")

        async def head(self, *args, **kwargs):
            case.network_calls.append("head")
            raise AssertionError("preservation cleanup must not send requests")

    network = NoNetwork()
    handoff.citations = InMemoryCitationRegistryManager(
        source_gate=SourceGate(network), head_transport=network, clock=f.clock
    )
    handoff.routes = lifecycle

    def observe_factory():
        cleanup = record.cleanup
        assert cleanup is case.cleanup and asyncio.current_task() is cleanup.owner
        attempt = slot.route_removal
        assert attempt is not None and attempt.original is None
        assert attempt.owner is cleanup.owner
        original = native_factory()
        assert type(original) is AsyncUnitOfWork
        assert original.transaction_outcome is None
        assert original.terminal_release_complete is False
        case.originals.append(original)
        case.factory_tasks.append(asyncio.current_task())
        return original

    def observe_ack(actual_record, cleanup, token):
        assert actual_record is record and cleanup is case.cleanup
        assert asyncio.current_task() is cleanup.owner
        attempt = slot.route_removal
        assert attempt is not None and attempt.token is token
        assert attempt.original is case.originals[0]
        assert attempt.owner is cleanup.owner
        assert attempt.bound and attempt.entry_settled and attempt.sealed and attempt.claimed
        assert attempt.capture_started and attempt.capture_stored
        assert attempt.capture is not None and attempt.capture[0] == "preserved"
        assert attempt.candidate == "preserved_sent"
        assert attempt.ownership is not None
        assert attempt.ownership._cause_generation is None
        assert attempt.ownership._causes is None
        assert attempt.ownership._context_session_id == f.admission.context_session_id
        assert attempt.transaction_id == _assert_native_release(attempt.original)
        result = real_ack(actual_record, cleanup, token)
        assert result == "committed"
        assert slot.route_removal_ack == (token, "committed")
        assert slot.route_removal is None and attempt.settlement.done()
        case.acknowledgments.append(result)
        return result

    async def observe_close(handoff, record, cleanup, *, reason):
        assert handoff is f.workflow._handoff and record is case.record
        assert cleanup is record.cleanup is case.cleanup
        assert asyncio.current_task() is cleanup.owner
        assert handoff.routes is lifecycle and reason == "error"
        assert not case.route_tasks, "a preserved route must not be closed twice"
        case.route_tasks.append(asyncio.current_task())
        before_completion = _cleanup_completion_state(slot, cleanup)
        await real_close(handoff=handoff, record=record, cleanup=cleanup, reason=reason)
        # These observations precede every await and outer _clean continuation.
        assert _cleanup_completion_state(slot, cleanup) == before_completion
        assert slot.cursor is case.cursor
        assert _cursor(case.owner) == case.cursor_value
        assert slot.route_removal is None and slot.attempt is None
        assert slot.acknowledged_cause_generation == cleanup.acknowledged_cause_generation == 0
        assert cleanup.applied_scopes == set()
        assert not slot.finish_attempted and slot.finish_permit is None
        assert not slot.retired and not slot.cursor.cleanup_complete
        assert len(case.originals) == 1
        _assert_native_release(case.originals[0])
        assert not f.database.factory._transaction_lock.locked()
        assert f.database.factory._active_owner is None
        case.immediate_returns.append(case.cursor_value)
        await _assert_strict_preserved_graph(case)
        await _assert_only_reconciliation_added(case)

    monkeypatch.setattr(handoff, "_uow_factory", observe_factory)
    monkeypatch.setattr(handoff, "_status_ack_route_original", observe_ack)
    monkeypatch.setattr(lifecycle, "close_owned_turn", observe_close)
    case.armed = True
    case.cleanup = handoff._request(record, "error")
    assert case.cleanup.owner is not None
    assert case.cleanup.owner is not asyncio.current_task()
    # No yield after _request: actual answer() except quiesces the producer.
    raise case.primary


@pytest.mark.parametrize(
    ("boundary", "branch", "phase", "revision"),
    (
        pytest.param("settled", "answer", "validating", 5, id="settled"),
        pytest.param("receipt", "answer", "answered", 6, id="answered"),
        pytest.param("receipt", "no_sources", "rejected", 6, id="rejected-no-sources"),
        pytest.param("receipt", "bad_citation", "rejected", 6, id="rejected-bad-citation"),
    ),
)
async def test_owned_cleanup_preserves_genuine_settled_and_terminal_routes(
    database, route_clock, catalog, budget_evidence, monkeypatch,
    boundary, branch, phase, revision,
):
    provider_calls = []

    async def invoke(payload):
        provider_calls.append("bounded_local_response")
        return provider_response()

    async with answer_fixture(
        database, route_clock, catalog, budget_evidence,
        invoke=invoke, orchestrators=lambda f: _ReceiptFactory(f, branch),
    ) as fixture:
        plan = await fixture.workflow.decide(fixture.admission.turn_id, _provider_context())
        assert type(plan) is ControlledSearchPlannedBranch
        handoff, record = fixture.workflow._handoff, fixture.workflow._handoff.current
        case = SimpleNamespace(
            fixture=fixture, record=record, route=plan.route,
            owner=SimpleNamespace(handoff=handoff, record=record),
            phase=phase, revision=revision, armed=False, cleanup=None,
            primary=_PreservationBoundary("stop at real acknowledged producer boundary"),
            receipts=[], originals=[], factory_tasks=[], route_tasks=[],
            acknowledgments=[], immediate_returns=[], signals=[], network_calls=[],
        )

        class SignalSink:
            def offer_nowait(self):
                case.signals.append("search_route_revocation")

        database.factory.register_commit_signal("search_route_revocation", SignalSink())
        real_validation = TwoPassSearchOrchestrator._enter_validation
        real_receipt = ControlledSearchReceiptStore.record

        async def after_validation(orchestrator, **kwargs):
            result = await real_validation(orchestrator, **kwargs)
            assert kwargs["handoff"] is handoff and kwargs["record"] is record
            assert result == (record.status.cursor.key, 5)
            if boundary == "settled":
                await _arm_and_stop(case, monkeypatch)
            return result

        async def after_receipt(store, draft, **kwargs):
            assert boundary == "receipt", "settled stop must precede receipt production"
            assert kwargs["handoff"] is handoff and kwargs["record"] is record
            receipt = await real_receipt(store, draft, **kwargs)
            case.receipts.append(receipt)
            await _arm_and_stop(case, monkeypatch)
            raise AssertionError("boundary sentinel must propagate")

        monkeypatch.setattr(TwoPassSearchOrchestrator, "_enter_validation", after_validation)
        monkeypatch.setattr(ControlledSearchReceiptStore, "record", after_receipt)
        async with asyncio.timeout(10):
            with pytest.raises(_PreservationBoundary) as stopped:
                await fixture.workflow.answer(fixture.admission.turn_id, plan)
        assert stopped.value is case.primary
        assert case.armed and case.cleanup is not None
        cleanup, slot = case.cleanup, record.status
        assert cleanup.owner.done() and not cleanup.owner.cancelled()
        assert cleanup.settlement.done()
        result = cleanup.settlement.result()
        assert result is cleanup.owner.result()
        assert type(result.error) is PermissionError
        assert str(result.error) == "search_status_pending_recovery"
        assert getattr(case.primary, "__notes__", ()) == [
            "additional search cleanup failure: PermissionError"
        ]
        assert case.factory_tasks == case.route_tasks == [cleanup.owner]
        assert case.acknowledgments == ["committed"]
        assert case.immediate_returns == [case.cursor_value]
        assert len(case.originals) == 1
        _assert_native_release(case.originals[0])
        assert slot.cursor is case.cursor and _cursor(case.owner) == case.cursor_value
        assert slot.route_removal is None
        assert slot.acknowledged_cause_generation == cleanup.acknowledged_cause_generation == 0
        assert not slot.retired and not slot.cursor.cleanup_complete
        assert slot.finish_permit is None
        # Outer finish records CLOSED before discovering Gate B is still pending.
        # The settlement above, not this coarse phase, is the completion result.
        assert record.phase == "CLOSED" and record.closing
        assert record.lease is None and record.cleanup is None
        assert case.network_calls == []
        assert provider_calls == ["bounded_local_response"]
        await _assert_strict_preserved_graph(case)
        await _assert_only_reconciliation_added(case)
```

## Exact execution selectors (assigned runtime owner only)

- [ ] Execute all four cases using the workspace's already established pytest
  invocation/environment; no new dependencies or alternate database runtime:

```text
tests/integration/search/test_search_owned_route_preservation.py::test_owned_cleanup_preserves_genuine_settled_and_terminal_routes[settled]
tests/integration/search/test_search_owned_route_preservation.py::test_owned_cleanup_preserves_genuine_settled_and_terminal_routes[answered]
tests/integration/search/test_search_owned_route_preservation.py::test_owned_cleanup_preserves_genuine_settled_and_terminal_routes[rejected-no-sources]
tests/integration/search/test_search_owned_route_preservation.py::test_owned_cleanup_preserves_genuine_settled_and_terminal_routes[rejected-bad-citation]
```

The ordinary command shape is:

```sh
pytest -q tests/integration/search/test_search_owned_route_preservation.py
```

Expected after assembly: four passes. An implementation that equates terminal
`current.context_session_id` with the admitted UUID must fail both answered and
rejected cases. A validation=true-as-unsent bug must fail settled preservation.
A missing mandatory method should fail directly; do not turn it into a skip or
fallback. A cleanup error is not accepted merely because the sentinel survives:
the exact pending-recovery result, successful owned return, committed native
outcome, full release, acknowledged preservation candidate and snapshot equality
are independently required.

- [ ] Keep existing sent regression in the owner's run set:

```text
tests/integration/search/test_search_route_persistence.py::test_turn_lifecycle_reconciles_real_in_flight_route_without_unsent_release
```

- [ ] Report actual command, pass/fail counts and any failure traceback. This
  source preparation claims no observed RED/GREEN or runtime correctness.

## Bounded self-review and limitations

The proposed code observes the genuine acknowledgement's retained candidate
before it clears; it never supplies a candidate. It checks strict accounting and
receipt proof before and after, and the complete database snapshot permits exactly
one genuine outbox row. Thus route bytes, receipt bytes, index/current/watermark,
consumed marker, budget/call/cost evidence and all other persistent rows must remain
unchanged. The cursor object itself must be retained by identity.

No finish/cause/scope mutation is allowed at the owned-return boundary. Outer
cleanup can later apply its scope and attempt finish (recording its coarse CLOSED
phase), but its actual settlement remains pending recovery
because Gate B is outside this design. The module makes no success claim for
terminal completion or real provider/network behavior: its provider leaf is the
existing bounded local response and its cleanup citation manager is real and empty.

This packet depends on the planned `slot.route_removal`, `route_removal_ack`,
`_status_ack_route_original` and attempt field spellings. The source tree inspected
during preparation did not yet contain the full assembled bridge/repository
implementation. Source-only preparation cannot establish collection/type-check
compatibility or run results; the assigned implementation/runtime owner must do so.
