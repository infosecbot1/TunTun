# Owned search route SQL atomicity and unowned-guard test preparation

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> `superpowers:subagent-driven-development` or `superpowers:executing-plans`.
> These tests are RED before the repository/bridge implementation and must be
> observed failing for the intended missing behavior before production changes.

**Goal:** Prove every owned current-route destructive stage is atomic through the
actual cleanup owner and prove every old unowned helper caller fails closed before
search financial mutation.

**Architecture:** Extend the genuine migrated SQLCipher fixture in
`tests/integration/search/test_search_owned_route_entry_faults.py`. The seven
writer faults use `_entry_case`, `_request_cleanup`, `_wait_event`,
`_quiesce_producer_once`, `_real_route`, and the full-table `_snapshot`. Each
fault is a real SQLite trigger; SQLAlchemy's `handle_error` event independently
proves the intended statement reached SQLite. Guard tests use the same real
signed route producer and compare full snapshots around public entry points.

**Tech stack:** pytest/pytest-asyncio, SQLAlchemy events, SQLite triggers,
SQLCipher migrations, native `AsyncUnitOfWork` outcome/release observation.

## Global constraints

- Modify no fake outcome, claim, candidate, transaction, or native release flag.
- Fault cleanup always starts through the real `_request` cleanup task and is
  joined through `_wait_event` plus `_quiesce_producer_once`.
- Never call `aclose`, acknowledge, or recover the faulted original from the
  outer test task. `_entry_case` only verifies release during teardown.
- Use a consumed genuine route for all seven stages so provider-call close,
  reservation release, and exact marker deletion are real prerequisites.
- Every stage proves the full database snapshot unchanged, native rollback and
  full release, cursor unchanged, no outbox signal, and exact cleanup-owner task.
- Error assertions derive their note from the real error type; they do not
  hardcode `_EntryFault` for SQLAlchemy failures.
- Guard tests use real migrated databases and signed producers. Missing-index and
  incomplete-coverage rows are negative corruption fixtures only, never positive
  legacy/historical authority.
- This packet adds no worker/cancellation/result-loss cases beyond SQL/guard scope.

---

## 1. Imports and generic cleanup assertion

**File:** `tests/integration/search/test_search_owned_route_entry_faults.py`

Add these imports to the installed genuine entry-fault module:

```python
from typing import Literal
from threading import get_ident
from uuid import uuid4

from sqlalchemy import event
from tuntun_contracts.base import Commitment
from tuntun_core.services.privacy.route_receipts import (
    PrivacyRouteReceiptDraft,
    PrivacyRouteReceiptRepository,
)
from tuntun_core.services.search.route_authorization import (
    SearchRouteRevocationEffects,
    SearchRouteRevocationOutbox,
    SearchRouteTurnLifecycle,
    SqlSearchRouteAuthorizations,
    release_and_delete_proven_unsent_search_routes_in_transaction,
)
```

Keep the existing route-authorization imports only once. Replace the one
hardcoded note assertion in `_assert_cleanup_error` with the actual error class:

```python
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
        f"additional search cleanup failure: {type(primary).__name__}"
    ]
    assert case.owner.record.status is case.slot
    assert not case.slot.retired and case.slot.finish_permit is None
    assert case.slot.acknowledged_cause_generation == 0
    assert cleanup.acknowledged_cause_generation == 0
    assert cleanup.applied_scopes == set()
    assert _cursor(case.owner) == case.cursor
    assert case.network_calls == []
```

This preserves the existing entry-fault assertions for `_EntryFault` while also
accepting the genuine SQLAlchemy exception type raised by SQLite.

---

## 2. Seven real destructive-stage triggers

Add the closed stage literal and trigger installer. The trigger is installed in
its own committed setup transaction, before the actual cleanup owner begins.

```python
_OwnedSqlStage = Literal[
    "provider_call_close",
    "reservation_release",
    "marker_delete",
    "index_delete",
    "canonical_delete",
    "current_cas",
    "outbox_insert",
]


async def _install_owned_sql_fault(database, case, stage: _OwnedSqlStage):
    route = case.route
    trigger = f"owned_route_fault_{stage}"
    tag = f"injected owned route {stage}"

    def install(tx):
        marker = tx.exec_driver_sql(
            "SELECT id FROM idempotency_receipts "
            "WHERE operation='search.route.consume' AND scope=? "
            "AND idempotency_key=? AND state='consumed'",
            (str(route.route_authorization_id), str(route.attempt_id)),
        ).one()
        marker_id = str(marker[0])
        if stage == "provider_call_close":
            sql = (
                f"CREATE TRIGGER {trigger} BEFORE UPDATE OF outcome,transport_phase,finished_at "
                "ON provider_calls "
                f"WHEN OLD.authorization_id='{route.route_authorization_id}' "
                "AND NEW.outcome='cancelled' AND NEW.transport_phase='finished' "
                f"BEGIN SELECT RAISE(ABORT,'{tag}'); END"
            )
            fragment = "UPDATE provider_calls SET outcome='cancelled'"
        elif stage == "reservation_release":
            sql = (
                f"CREATE TRIGGER {trigger} BEFORE UPDATE OF state,transport_phase,reconciled_at "
                "ON budget_reservations "
                f"WHEN OLD.id='{route.budget_reservation_id}' "
                "AND NEW.state='released' AND NEW.transport_phase='finished' "
                f"BEGIN SELECT RAISE(ABORT,'{tag}'); END"
            )
            fragment = "UPDATE budget_reservations SET state='released'"
        elif stage == "marker_delete":
            sql = (
                f"CREATE TRIGGER {trigger} BEFORE DELETE ON idempotency_receipts "
                f"WHEN OLD.id='{marker_id}' "
                "AND OLD.operation='search.route.consume' "
                f"AND OLD.scope='{route.route_authorization_id}' "
                f"AND OLD.idempotency_key='{route.attempt_id}' AND OLD.state='consumed' "
                f"BEGIN SELECT RAISE(ABORT,'{tag}'); END"
            )
            fragment = "DELETE FROM idempotency_receipts WHERE id=?"
        elif stage == "index_delete":
            sql = (
                f"CREATE TRIGGER {trigger} BEFORE DELETE ON search_status_route_index "
                f"WHEN OLD.route_authorization_id=X'{route.route_authorization_id.bytes.hex()}' "
                f"BEGIN SELECT RAISE(ABORT,'{tag}'); END"
            )
            fragment = "DELETE FROM search_status_route_index"
        elif stage == "canonical_delete":
            sql = (
                f"CREATE TRIGGER {trigger} BEFORE DELETE ON runtime_settings "
                "WHEN OLD.key="
                f"'search.route.authorization.{route.route_authorization_id}' "
                f"BEGIN SELECT RAISE(ABORT,'{tag}'); END"
            )
            fragment = "DELETE FROM runtime_settings WHERE key=?"
        elif stage == "current_cas":
            sql = (
                f"CREATE TRIGGER {trigger} BEFORE UPDATE OF "
                "route_authorization_id,phase,revision,transitioned_at "
                "ON search_status_current "
                f"WHEN OLD.household_id=X'{route.household_id.bytes.hex()}' "
                "AND NEW.route_authorization_id IS NULL AND NEW.phase='closing' "
                f"BEGIN SELECT RAISE(ABORT,'{tag}'); END"
            )
            fragment = "UPDATE search_status_current SET route_authorization_id=NULL"
        else:
            assert stage == "outbox_insert"
            sql = (
                f"CREATE TRIGGER {trigger} BEFORE INSERT ON runtime_settings "
                "WHEN NEW.key LIKE 'search.route.revocation.%' "
                f"BEGIN SELECT RAISE(ABORT,'{tag}'); END"
            )
            fragment = "INSERT INTO runtime_settings"
        tx.exec_driver_sql(sql)
        return trigger, tag, fragment

    async with database.factory() as original:
        result = await original.run_sync(install)
        await original.commit()
    return result


async def _drop_owned_sql_fault(database, trigger):
    async with database.factory() as original:
        await original.run_sync(
            lambda tx: tx.exec_driver_sql(f"DROP TRIGGER IF EXISTS {trigger}")
        )
        await original.commit()
```

The dynamic values are canonical UUIDs or hex UUID bytes created by the genuine
fixture. No test-controlled arbitrary string enters the trigger SQL.

Add one parametrized test containing the complete native and persistence proof:

```python
@pytest.mark.parametrize(
    "stage",
    (
        "provider_call_close",
        "reservation_release",
        "marker_delete",
        "index_delete",
        "canonical_delete",
        "current_cas",
        "outbox_insert",
    ),
)
async def test_owned_route_sql_fault_rolls_back_every_destructive_stage(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    stage,
):
    async with _entry_case(
        database, route_clock, catalog, budget_evidence, monkeypatch
    ) as case:
        async with database.factory() as original:
            route, claim = await SqlSearchRouteAuthorizations().consume_for_adapter_in_uow(
                original,
                case.route.route_authorization_id,
                route_clock.now(),
            )
            assert route == case.route
            assert claim.route_authorization_id == case.route.route_authorization_id
            await original.commit()

        before = await _snapshot(database)
        trigger, tag, fragment = await _install_owned_sql_fault(database, case, stage)
        handled = []

        def observe_handle_error(context):
            if tag in str(context.original_exception):
                handled.append(
                    (
                        context.statement,
                        context.original_exception,
                        get_ident(),
                    )
                )

        event.listen(database.engine, "handle_error", observe_handle_error)
        try:
            cleanup = _request_cleanup(case)
            await _wait_event(case.route_finished)
            await _quiesce_producer_once(case)
        finally:
            event.remove(database.engine, "handle_error", observe_handle_error)

        assert len(case.route_errors) == 1
        primary = case.route_errors[0]
        _assert_cleanup_error(case, primary)
        assert len(handled) == 1
        statement, original_error, worker_thread = handled[0]
        assert type(statement) is str and fragment in statement
        assert tag in str(original_error)
        assert worker_thread != get_ident()
        assert case.route_tasks == [cleanup.owner]

        assert len(case.originals) == 1
        faulted = case.originals[0]
        outcome = faulted.transaction_outcome
        assert outcome is not None
        assert outcome.state == "rolled_back" and outcome.exit_complete is True
        assert faulted.terminal_release_complete is True
        assert faulted._sync is None and faulted._task_owner is None
        assert not faulted._owns_lock and not faulted._owner_claimed
        assert not database.factory._transaction_lock.locked()
        assert database.factory._active_owner is None

        attempt = case.preparations[0]
        assert attempt.original is None and attempt.capture is None
        assert attempt.candidate is None and attempt.ownership is None
        assert attempt.transaction_id == outcome.transaction_id
        assert attempt.entry_settled and attempt.bound and attempt.claimed
        assert attempt.settlement.done()
        assert case.slot.route_removal is None
        assert case.slot.route_removal_ack == (attempt.token, "rolled_back")
        assert _cursor(case.owner) == case.cursor
        assert case.signals == []
        assert await _snapshot(database) == before

        await _drop_owned_sql_fault(database, trigger)
```

The `claim` local is deliberately retained by the test setup: it proves the
provider call and marker were produced by the real consume path. The test does
not write either row itself. The trigger is dropped only after rollback/native
release/snapshot assertions, so a premature retry cannot pass silently.

**Exact RED selector:**

```text
tests/integration/search/test_search_owned_route_entry_faults.py::test_owned_route_sql_fault_rolls_back_every_destructive_stage
```

Expected pre-implementation result: seven failures at the first missing owned
repository writer behavior, with no timeout and no test-created outcome.

---

## 3. Genuine second-route producer and write observer

The mixed-set test needs two independently admitted, signed, indexed current
routes sharing one subject. Do not duplicate `_real_route`, because it registers
the module commit signal. Add this helper beside `_real_route`'s import:

```python
@asynccontextmanager
async def _another_real_route(
    database,
    route_clock,
    catalog,
    budget_evidence,
    *,
    subject_id,
):
    from tests.fixtures.search_status_owned import _owner
    from tests.integration.search.test_search_status_route_writes import (
        _adapter,
        _assert_bound,
        _changed,
        _persist,
        _reserved_route,
        _seal,
    )

    with _owner(database, route_clock, catalog, budget_evidence) as owner:
        route = _changed(await _reserved_route(database, owner), subject_id=subject_id)
        permit = _seal(owner, route)
        adapter, originals = _adapter(database, owner)
        try:
            await _persist(adapter, owner, route, permit)
            await _assert_bound(database, owner, route, permit)
            yield owner, route
        finally:
            for original in (*originals, *owner.originals):
                await original.aclose()
```

This uses the same real admission, budget reservation, sealed status permit,
canonical route persistence, and index/current assertions as `_real_route`.
Changing the subject goes through `_changed`, which performs strict model
revalidation before the permit is sealed.

Add a statement observer that records only destructive search-route statements:

```python
@asynccontextmanager
async def _route_mutation_observer(database):
    statements = []

    def observe(connection, cursor, statement, parameters, context, executemany):
        normalized = " ".join(statement.upper().split())
        destructive = (
            normalized.startswith("UPDATE PROVIDER_CALLS"),
            normalized.startswith("UPDATE BUDGET_RESERVATIONS"),
            normalized.startswith("DELETE FROM IDEMPOTENCY_RECEIPTS"),
            normalized.startswith("DELETE FROM SEARCH_STATUS_ROUTE_INDEX"),
            normalized.startswith("UPDATE SEARCH_STATUS_CURRENT"),
            normalized.startswith("DELETE FROM RUNTIME_SETTINGS")
            and "SEARCH.ROUTE.AUTHORIZATION." in repr(parameters).upper(),
            normalized.startswith("INSERT INTO RUNTIME_SETTINGS")
            and "SEARCH.ROUTE.REVOCATION." in repr(parameters).upper(),
        )
        if any(destructive):
            statements.append((normalized, parameters))

    event.listen(database.engine, "before_cursor_execute", observe)
    try:
        yield statements
    finally:
        event.remove(database.engine, "before_cursor_execute", observe)
```

The observer is evidence for the guard position; the full snapshot remains the
durable rollback proof.

---

## 4. Old unowned indexed-route callers fail closed

Add the three direct caller cases. Each starts from one genuine current indexed
route and asserts the whole-set guard rejects before a financial or route-source
write. The lifecycle owns its UoW, while the helper and subject-purpose adapter
use an explicit UoW which the test rolls back after the expected rejection.

```python
@pytest.mark.parametrize(
    "caller",
    ("direct_helper", "turn_lifecycle", "subject_purpose"),
)
async def test_unowned_indexed_route_callers_fail_closed_without_mutation(
    database,
    route_clock,
    catalog,
    budget_evidence,
    caller,
):
    async with _real_route(database, route_clock, catalog, budget_evidence) as (
        owner,
        route,
        adapter,
        signals,
    ):
        before = await _snapshot(database)
        cursor = _cursor(owner)

        async with _route_mutation_observer(database) as writes:
            if caller == "turn_lifecycle":
                lifecycle = SearchRouteTurnLifecycle(
                    uow_factory=database.factory,
                    revocation_effects=SearchRouteRevocationEffects(
                        SearchRouteRevocationOutbox()
                    ),
                    clock=route_clock.now,
                )
                with pytest.raises(
                    PermissionError,
                    match="^search_route_removal_owner_required$",
                ):
                    await lifecycle.close_turn(turn_id=route.turn_id, reason="cancel")
            else:
                async with database.factory() as original:
                    with pytest.raises(
                        PermissionError,
                        match="^search_route_removal_owner_required$",
                    ):
                        if caller == "direct_helper":
                            await original.run_sync(
                                lambda tx: (
                                    release_and_delete_proven_unsent_search_routes_in_transaction(
                                        tx,
                                        now=route_clock.now(),
                                        turn_id=route.turn_id,
                                    )
                                )
                            )
                        else:
                            assert caller == "subject_purpose"
                            await SqlSearchRouteAuthorizations().invalidate_subject_purpose_in_uow(
                                original,
                                route.subject_id,
                                "web_search",
                                route_clock.now(),
                            )
                    await original.rollback()

        assert writes == []
        assert await _snapshot(database) == before
        assert _cursor(owner) == cursor
        assert signals == []
```

**Exact RED selector:**

```text
tests/integration/search/test_search_owned_route_entry_faults.py::test_unowned_indexed_route_callers_fail_closed_without_mutation
```

Expected pre-implementation result: all three old callers still remove the
route, so the expected owner rejection is absent.

---

## 5. Whole-set mixed consumed/unconsumed barrier

This case consumes one of two genuine indexed routes sharing the selected
subject and leaves the other genuinely unconsumed. It checks both owner cursors,
the whole database, and an in-transaction SQL observer.

```python
async def test_unowned_mixed_selected_set_rejects_before_first_financial_mutation(
    database,
    route_clock,
    catalog,
    budget_evidence,
):
    async with _real_route(database, route_clock, catalog, budget_evidence) as (
        first_owner,
        first_route,
        adapter,
        signals,
    ):
        async with _another_real_route(
            database,
            route_clock,
            catalog,
            budget_evidence,
            subject_id=first_route.subject_id,
        ) as (second_owner, second_route):
            consumed = min(
                (first_route, second_route),
                key=lambda route: str(route.route_authorization_id),
            )
            async with database.factory() as original:
                route, claim = await SqlSearchRouteAuthorizations().consume_for_adapter_in_uow(
                    original,
                    consumed.route_authorization_id,
                    route_clock.now(),
                )
                assert route == consumed
                assert claim.route_authorization_id == consumed.route_authorization_id
                await original.commit()

            before = await _snapshot(database)
            cursors = (_cursor(first_owner), _cursor(second_owner))
            async with _route_mutation_observer(database) as writes:
                async with database.factory() as original:
                    with pytest.raises(
                        PermissionError,
                        match="^search_route_removal_owner_required$",
                    ):
                        await original.run_sync(
                            lambda tx: (
                                release_and_delete_proven_unsent_search_routes_in_transaction(
                                    tx,
                                    now=route_clock.now(),
                                    subject_id=first_route.subject_id,
                                    purpose="web_search",
                                )
                            )
                        )
                    await original.rollback()

            assert writes == []
            assert await _snapshot(database) == before
            assert (_cursor(first_owner), _cursor(second_owner)) == cursors
            assert signals == []
```

**Exact RED selector:**

```text
tests/integration/search/test_search_owned_route_entry_faults.py::test_unowned_mixed_selected_set_rejects_before_first_financial_mutation
```

Expected pre-implementation result: the old helper reaches at least one
reservation/provider/marker/source mutation instead of rejecting at the
whole-set read barrier. The explicit SQL observer prevents a rollback from
hiding that ordering defect.

---

## 6. Missing-index and incomplete-coverage corruption reject read-only

These are negative corruption fixtures. They never authorize deletion and are
created only after `_real_route` has produced a valid signed current route.

```python
@pytest.mark.parametrize("corruption", ("missing_index", "incomplete_coverage"))
async def test_unowned_route_guard_rejects_incomplete_status_proof_without_mutation(
    database,
    route_clock,
    catalog,
    budget_evidence,
    corruption,
):
    async with _real_route(database, route_clock, catalog, budget_evidence) as (
        owner,
        route,
        adapter,
        signals,
    ):
        async with database.factory() as original:
            if corruption == "missing_index":
                result = await original.run_sync(
                    lambda tx: tx.exec_driver_sql(
                        "DELETE FROM search_status_route_index "
                        "WHERE route_authorization_id=?",
                        (route.route_authorization_id.bytes,),
                    )
                )
                assert result.rowcount == 1
            else:
                result = await original.run_sync(
                    lambda tx: tx.exec_driver_sql(
                        "UPDATE search_status_coverage SET state='incomplete',"
                        "installed_route_count=NULL,installed_receipt_count=NULL "
                        "WHERE singleton=1 AND state='complete'"
                    )
                )
                assert result.rowcount == 1
            await original.commit()

        before = await _snapshot(database)
        cursor = _cursor(owner)
        async with _route_mutation_observer(database) as writes:
            async with database.factory() as original:
                with pytest.raises(
                    PermissionError,
                    match="^search_route_cleanup_integrity$",
                ):
                    await original.run_sync(
                        lambda tx: (
                            release_and_delete_proven_unsent_search_routes_in_transaction(
                                tx,
                                now=route_clock.now(),
                                turn_id=route.turn_id,
                            )
                        )
                    )
                await original.rollback()

        assert writes == []
        assert await _snapshot(database) == before
        assert _cursor(owner) == cursor
        assert signals == []
```

**Exact RED selector:**

```text
tests/integration/search/test_search_owned_route_entry_faults.py::test_unowned_route_guard_rejects_incomplete_status_proof_without_mutation
```

Expected pre-implementation result: missing index and incomplete coverage do not
yet form a fail-closed barrier in the generic helper.

---

## 7. Privacy revoke rolls earlier genuine deletes back

Use two independently HMAC-signed privacy receipts for the real indexed route's
turn. Two legacy privacy rows are genuinely deleted before the route helper is
called; the owner guard then aborts the UoW, and the full snapshot plus active
loads prove both deletes rolled back.

```python
def _privacy_route_draft(route, index):
    request_id = uuid4()
    return PrivacyRouteReceiptDraft(
        receipt_id=uuid4(),
        request_id=request_id,
        attempt_id=uuid4(),
        purpose="cloud_reasoning",
        budget_category="llm",
        household_id=route.household_id,
        subject_id=route.subject_id,
        session_id=route.session_id,
        turn_id=route.turn_id,
        correlation_id=request_id,
        identity_mode="verified_subject",
        identity_confidence_band="high",
        language_mode="en",
        removed_categories=(f"route_test_{index}",),
        maximum_outbound_sensitivity="household",
        provider="openai",
        model="gpt-5.6-sol",
        request_commitment=Commitment(
            algorithm="HMAC-SHA-256",
            key_id="privacy-route-request-v1",
            value_b64="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
        ),
        max_input_bytes=32_000,
        max_input_units=8_000,
        prompt_bundle_sha256="a" * 64,
        policy_version="policy-v1",
        model_manifest_sha256="b" * 64,
        store=False,
        memory_item_count=0,
        memory_item_types=(),
        consent_receipt_ids=(uuid4(),),
        redaction_receipt_id=uuid4(),
        budget_reservation_id=route.budget_reservation_id,
        outcome="authorized",
        retention_actions=("provider_store_false", "local_commitments_only"),
        expires_at=route.expires_at,
    )


async def test_privacy_revoke_rolls_back_real_earlier_deletes_on_indexed_route_guard(
    database,
    route_clock,
    catalog,
    budget_evidence,
):
    async with _real_route(database, route_clock, catalog, budget_evidence) as (
        owner,
        route,
        adapter,
        signals,
    ):
        repository = PrivacyRouteReceiptRepository(
            database.factory,
            clock=route_clock,
            receipt_hmac_root=bytes(range(32)),
            receipt_hmac_key_id="privacy-route-hmac-v1",
        )
        recorded = []
        for index in range(2):
            recorded.append(
                await repository.record_once(_privacy_route_draft(route, index))
            )
        receipts = tuple(recorded)
        legacy_keys = {
            f"privacy.receipt.{receipt.receipt_id}" for receipt in receipts
        }
        before = await _snapshot(database)
        cursor = _cursor(owner)
        observed_deletes = []

        def observe(connection, cursor, statement, parameters, context, executemany):
            normalized = " ".join(statement.upper().split())
            if normalized == "DELETE FROM RUNTIME_SETTINGS WHERE KEY=?":
                key = parameters[0]
                if key in legacy_keys:
                    observed_deletes.append(key)

        event.listen(database.engine, "before_cursor_execute", observe)
        try:
            with pytest.raises(
                PermissionError,
                match="^search_route_removal_owner_required$",
            ):
                await repository.revoke_turn(route.turn_id)
        finally:
            event.remove(database.engine, "before_cursor_execute", observe)

        assert observed_deletes == sorted(legacy_keys)
        assert await _snapshot(database) == before
        assert _cursor(owner) == cursor
        assert signals == []
        for receipt in receipts:
            assert await repository.load(receipt.receipt_id) == receipt
            async with database.factory() as original:
                assert (
                    await repository.require_active_in_uow(
                        original,
                        receipt.receipt_id,
                        route.turn_id,
                    )
                    == receipt
                )
                await original.rollback()
```

**Exact RED selector:**

```text
tests/integration/search/test_search_owned_route_entry_faults.py::test_privacy_revoke_rolls_back_real_earlier_deletes_on_indexed_route_guard
```

Expected pre-implementation result: `revoke_turn` commits the privacy deletes and
old route removal instead of raising the owner guard. The observer proves the
privacy deletes were actually reached; the post-implementation snapshot proves
transaction rollback, not a claim that those earlier statements never ran.

---

## 8. Exact focused execution order

After merging these proposals into the test module, run only these RED selectors
before production changes:

```text
tests/integration/search/test_search_owned_route_entry_faults.py::test_owned_route_sql_fault_rolls_back_every_destructive_stage
tests/integration/search/test_search_owned_route_entry_faults.py::test_unowned_indexed_route_callers_fail_closed_without_mutation
tests/integration/search/test_search_owned_route_entry_faults.py::test_unowned_mixed_selected_set_rejects_before_first_financial_mutation
tests/integration/search/test_search_owned_route_entry_faults.py::test_unowned_route_guard_rejects_incomplete_status_proof_without_mutation
tests/integration/search/test_search_owned_route_entry_faults.py::test_privacy_revoke_rolls_back_real_earlier_deletes_on_indexed_route_guard
```

Then rerun the same selectors GREEN, followed by the adopted native and consumer
gates. This source-only packet did not execute them and does not claim runtime
results.
