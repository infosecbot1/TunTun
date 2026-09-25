# Controlled-search revocation — exact single-definition proposal

> ROOT alone applies Python and executes Python/import/runtime/native/statics. This author read source and wrote Markdown only; no execution or native acceptance claim.

**Goal:** migrate exactly `test_subject_revocation_cancels_matching_live_controlled_search_after_commit`, one original singleton case, onto existing `lockout_case[identity_base]`. Preserve actual budget/route/persistence, two live tasks, subject cascade, real periodic drain/heartbeat, all original assertions and one-second waits. Strengthen only task-finalization coverage to include task creation/startup waits; no factory close in the test.

**Target:** `tests/integration/identity/test_subject_revocation_handlers.py`. Replace only this entire decorated definition up to the next test decorator. Do not change `_provider_revocation_rows`, `_tracked_controlled_first_pass`, any other helper, fixture or production code.

## Exact import dependencies

Merge once with ROOT's other disjoint changes:

```python
from tests import owner_lockout_support as lockout_support
from tests.fixtures.owner_lockout_custody import owner_original, require_owner_observation
```

The second line replaces the existing import of `require_owner_observation`; retain that symbol for other tests. Keep existing `pytest_plugins = ("tests.owner_lockout_support",)` unchanged. Do **not** eagerly import `_canonical_await`/`_canonical_sql`; this proposal resolves both through the module alias inside test execution, following ROOT's current import-cycle guidance. Existing imports already provide asyncio, UUID, cast, AuthContext, budget request/usage types, `singapore_month_key`, `SqlSearchRouteAuthorizations`, `SearchFirstPassTaskCanceller` and `utc_storage`.

## Complete replacement

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
async def test_subject_revocation_cancels_matching_live_controlled_search_after_commit(
    lockout_case,
) -> None:
    case = lockout_case
    assert case.phase == "identity_base"
    uow_factory = case.factory
    budget_guard = case.budget_guard
    container = case.identity
    clock = case.clock
    assert case.custody["factory"] is uow_factory
    assert container.uow_factory is uow_factory
    assert container.identity_services is case.services
    assert container.budget_guard is budget_guard

    async def exercise() -> None:
        target_subject_id = UUID("00000000-0000-4000-8000-000000000761")
        other_subject_id = UUID("00000000-0000-4000-8000-000000000762")
        household_id = UUID("00000000-0000-4000-8000-000000000763")
        session_id = UUID("00000000-0000-4000-8000-000000000764")
        turn_id = UUID("00000000-0000-4000-8000-000000000765")
        consent_id = UUID("00000000-0000-4000-8000-000000000766")
        request_id = UUID("00000000-0000-4000-8000-000000000768")
        attempt_id = UUID("00000000-0000-4000-8000-000000000769")
        route_authorization_id = UUID("00000000-0000-4000-8000-00000000076a")
        now = clock.now()

        def seed_household(connection):
            assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1
            connection.exec_driver_sql(
                "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
                "VALUES (?,?,?,?)",
                (
                    str(household_id),
                    b"controlled-search-revocation-household",
                    "Asia/Singapore",
                    utc_storage(now),
                ),
            )

        await lockout_support._canonical_sql(uow_factory, seed_household, commit=True)
        reservation = await budget_guard.reserve(
            BudgetReservationRequest(
                household_id=household_id,
                turn_id=turn_id,
                request_id=request_id,
                attempt_id=attempt_id,
                provider="openai",
                model="gpt-5.6-sol",
                category="web_search",
                usage_ceiling=WebSearchUsageUnits(
                    category="web_search",
                    input_tokens=2_000,
                    output_tokens=1_000,
                    web_search_calls=1,
                ),
                month_key=singapore_month_key(now),
            )
        )
        reservation_id = reservation.reservation_id
        route = _search_route_authorization(
            route_authorization_id=route_authorization_id,
            household_id=household_id,
            subject_id=target_subject_id,
            session_id=session_id,
            turn_id=turn_id,
            consent_id=consent_id,
            request_id=request_id,
            attempt_id=attempt_id,
            reservation_id=reservation_id,
            now=now,
            pricing_version=reservation.pricing_version,
        )
        routes = SqlSearchRouteAuthorizations()
        async with owner_original(uow_factory) as uow:
            await routes.persist_issued_in_uow(uow, route)
            await uow.commit()
        async with owner_original(uow_factory) as uow:
            consumed_route, consumption = await routes.consume_for_adapter_in_uow(
                uow,
                route_authorization_id,
                clock.now(),
            )
            assert consumed_route == route
            await uow.commit()
        await budget_guard.mark_sent(reservation_id, attempt_id)

        active_tasks = SearchFirstPassTaskCanceller()
        container.search_active_tasks.register("controlled-openai-search", active_tasks)
        target_started = asyncio.Event()
        other_started = asyncio.Event()
        created_tasks: list[asyncio.Task[None]] = []
        try:
            target_task = asyncio.create_task(
                _tracked_controlled_first_pass(active_tasks, target_subject_id, target_started)
            )
            created_tasks.append(target_task)
            other_task = asyncio.create_task(
                _tracked_controlled_first_pass(active_tasks, other_subject_id, other_started)
            )
            created_tasks.append(other_task)
            await asyncio.wait_for(target_started.wait(), timeout=1)
            await asyncio.wait_for(other_started.wait(), timeout=1)

            current = _subject_revocation_profile(
                subject_id=target_subject_id,
                household_id=household_id,
                authority_generation=1,
                now=now,
            )
            revoked = _subject_revocation_profile(
                subject_id=target_subject_id,
                household_id=household_id,
                authority_generation=2,
                now=now,
                active=False,
                revoked_at=now,
            )
            async with owner_original(uow_factory) as uow:
                await uow.profiles.insert(revoked)
                await container.subject_revocation_cascade.apply_in_uow(
                    uow,
                    current,
                    revoked,
                    cast(AuthContext, object()),
                    now,
                )
                assert not target_task.done()
                assert not other_task.done()
                await uow.commit()
            assert not target_task.done()
            assert not other_task.done()

            assert await container.revocation_worker.run_one_periodic_drain() == 1
            with pytest.raises(asyncio.CancelledError):
                await asyncio.wait_for(target_task, timeout=1)
            assert not other_task.done()
            assert active_tasks.cancel_subject(target_subject_id, "web_search") == 0
            assert active_tasks.cancel_subject(other_subject_id, "web_search") == 1

            def read_provider_revocation(connection):
                call = connection.exec_driver_sql(
                    "SELECT outcome,transport_phase,finished_at FROM provider_calls WHERE id=?",
                    (str(consumption.provider_call_id),),
                ).one()
                stored_reservation = connection.exec_driver_sql(
                    "SELECT state,transport_phase,charged_micros_sgd,settled_at "
                    "FROM budget_reservations WHERE id=?",
                    (str(reservation_id),),
                ).one()
                return tuple(call), tuple(stored_reservation)

            provider_rows = await lockout_support._canonical_sql(
                uow_factory, read_provider_revocation
            )
            assert provider_rows == (
                ("ambiguous", "finished", utc_storage(clock.now())),
                (
                    "settled",
                    "finished",
                    reservation.amount_micros_sgd,
                    utc_storage(clock.now()),
                ),
            )

            def assert_cost_ledger(connection):
                assert (
                    connection.exec_driver_sql(
                        "SELECT COUNT(*) FROM cost_ledger WHERE reservation_id=?",
                        (str(reservation_id),),
                    ).scalar_one()
                    == 1
                )

            await lockout_support._canonical_sql(uow_factory, assert_cost_ledger)
            assert await container.revocation_worker.run_one_periodic_drain() == 0
            assert active_tasks.cancel_subject(target_subject_id, "web_search") == 0
        finally:
            for task in created_tasks:
                if not task.done():
                    task.cancel()
            await asyncio.gather(*created_tasks, return_exceptions=True)

    await lockout_support._canonical_await(uow_factory, exercise())
```

## Preservation and dependency risks

- This is one outer tracked canonical exercise. Real budget methods and production drain/heartbeat own their existing internal operations; no task-group/worker replacement is introduced. The two live controlled tasks remain actual tasks invoking the unchanged helper, which parks on an unresolved Future and unregisters in its own `finally`. They do not open SQL resources.
- `created_tasks` records each created task immediately. The cleanup `try` begins before either creation and both original one-second startup waits; all successfully created tasks are cancelled if needed and gathered on success, assertion error, timeout or cancellation. This retains the original successful-path cancellation order while fixing the narrower old cleanup coverage. It adds no factory closer, ownership transfer or quarantine operation.
- All original assertions remain: actual foreign keys on, consumed route equality, both tasks live before/after commit, drain counts 1 then 0, awaited target cancellation, other live until explicitly cancelled, exact cancellation counts, exact call/reservation settlement tuple and exactly one cost-ledger row. The default absent-search/action-handler composition, budget authority and accepted factory must remain the fixture's actual objects.
- Issue and consume remain **two** owned committed originals, followed by real `mark_sent`; no helper merging them into one transaction is used. The actual cascade inserts/enqueues within its committed original. Commit signaling only wakes the real worker; the test still performs no background periodic-loop startup and cannot claim cancellation before the explicit drain.
- Seed/cost callbacks return `None`; provider read converts both Rows to tuples inside the synchronous callback. Returned nested tuples contain only text, integers and `None`. No SQLAlchemy Row, task, route, reservation, factory or service is returned through `run_sync`.
- Fixed household/subject/session/turn/consent IDs, usage units, request/attempt IDs, returned pricing/reservation amounts and timestamps are unchanged relative to `case.clock`. The additional accepted owner/credential is left untouched and irrelevant to the exact-scoped reads. The handler's original `cast(AuthContext, object())` remains a direct cascade test input, not a fabricated authenticated family grant.
- The real heartbeat implementation may create internal operation/tick tasks and cancels/gathers them as before. Keep original waits and production heartbeat unchanged; ROOT must diagnose any bounded runtime failure rather than patching timing or replacing drains. No source proposal proves completion within the existing canonical supervisor bound.
- The synthetic route/provider accounting and parked controlled tasks are test inputs. No real provider network search, installed state, live device, new authentication or family qualification is claimed. `_provider_revocation_rows` remains unchanged for other legacy tests.

## ROOT-only handoff

- [ ] Independently review the exact definition and coordinated module-qualified import spelling before application.
- [ ] Preserve the original source and replace only this definition plus needed shared imports; keep malformed-constructor tests and helper bodies unchanged.
- [ ] Verify only this original node through ROOT's existing accepted bounded native-alone procedure, recording actual terminal result and cleanup. No legacy lifecycle or broader module run is part of this proposal.
- [ ] Review final source/static results and exact original oracles. The plan is unexecuted; no GREEN, cleanup, full-suite/home or full Phase 1 completion is asserted.
