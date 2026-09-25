# privacy-turn-drain incremental review final-v1

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## apps/core/src/tuntun_core/services/sessions/turn_coordinator.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-turn-drain-review-before/apps/core/src/tuntun_core/services/sessions/turn_coordinator.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/sessions/turn_coordinator.py
index c1aaf82..599a692 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-turn-drain-review-before/apps/core/src/tuntun_core/services/sessions/turn_coordinator.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/sessions/turn_coordinator.py
@@ -132,28 +132,24 @@ async def route_post_wake(
         return CloudCandidate(turn_id=turn.turn_id, wav_bytes=turn.wav_bytes)
     if challenge is not None and not _matches_active_consent_challenge(match, challenge):
         raise PermissionError(_CONSENT_RESPONSE_REQUIRED)
     if turn.action_context is None:
         raise RuntimeError("offline_action_context_required")
     outcome = await offline_actions.execute(match, turn.action_context)
     return OfflineCompleted(turn_id=turn.turn_id, local_outcome=outcome)
 
 
 def _matches_active_consent_challenge(match: OfflineMatch, challenge: ConsentChallenge) -> bool:
-    return (
-        match.challenge_id == challenge.challenge_id
-        and match.intent
-        in {
-            f"{challenge.purpose}_consent_yes",
-            f"{challenge.purpose}_consent_no",
-        }
-    )
+    return match.challenge_id == challenge.challenge_id and match.intent in {
+        f"{challenge.purpose}_consent_yes",
+        f"{challenge.purpose}_consent_no",
+    }
 
 
 class OwnerRecoveryPort(Protocol):
     async def require_fresh_local_owner(
         self,
         proof: object,
         *,
         action: str,
         turn_id: UUID,
     ) -> None: ...
@@ -522,70 +518,75 @@ class TurnCoordinator:
 
             for task in tasks:
                 task.cancel()
             task_join = self._retain_background(
                 self._spawn_owned(
                     lambda: self._join_tracked(turn_id, tasks),
                     name=f"tracked_task_join:{turn_id}",
                 )
             )
 
-            reconciliation: asyncio.Task[tuple[Any, ...]] | None = None
-            reconciliation_error: BaseException | None = None
-            if self._live_reconciliation_tasks(turn_id):
-                reconciliation_error = SafetyBlockedError(
-                    "turn_safety_blocked:prior_reconciliation_live"
-                )
-            else:
-                try:
-                    request = self._reconciliation_request(turn_id, reason)
-                    reconciliation = self._retain_reconciliation(
-                        turn_id,
-                        self._retain_background(
-                            self._spawn_owned(
-                                lambda: self._budget.reconcile_turn(request),
-                                name=f"budget_reconciliation:{turn_id}",
-                            )
-                        ),
-                    )
-                except BaseException as error:
-                    reconciliation_error = error
-
             try:
                 safety_verified, safety_failures = await asyncio.shield(safety)
                 failure_codes = (*failure_codes, *safety_failures)
             except BaseException as error:
                 safety_verified = False
                 failure_codes = (*failure_codes, f"reachy_safety:{type(error).__name__}")
 
+            join_failed = False
             try:
                 stubborn_tasks = await asyncio.shield(task_join)
             except BaseException as error:
+                join_failed = True
                 stubborn_tasks = tasks
                 failure_codes = (*failure_codes, f"tracked_tasks:{type(error).__name__}")
 
+            reconciliation: asyncio.Task[tuple[Any, ...]] | None = None
+            reconciliation_error: BaseException | None = None
+            if not join_failed and not stubborn_tasks:
+                if self._live_reconciliation_tasks(turn_id):
+                    reconciliation_error = SafetyBlockedError(
+                        "turn_safety_blocked:prior_reconciliation_live"
+                    )
+                else:
+                    try:
+                        request = self._reconciliation_request(turn_id, reason)
+                        reconciliation = self._retain_reconciliation(
+                            turn_id,
+                            self._retain_background(
+                                self._spawn_owned(
+                                    lambda: self._budget.reconcile_turn(request),
+                                    name=f"budget_reconciliation:{turn_id}",
+                                )
+                            ),
+                        )
+                    except BaseException as error:
+                        reconciliation_error = error
+
             if reconciliation is not None:
                 done, pending = await asyncio.wait(
                     {reconciliation},
                     timeout=self._reconciliation_timeout,
                 )
                 if pending:
                     reconciliation.cancel()
                     reconciliation_error = TimeoutError("budget_reconciliation_timeout")
                 else:
                     try:
                         reconciliation.result()
                     except BaseException as error:
                         reconciliation_error = error
 
             if not safety_verified:
                 raise SafetyBlockedError("turn_safety_blocked:owner_recovery_required")
+            if join_failed:
+                raise SafetyBlockedError("turn_safety_blocked:tracked_task_restart_required")
             if stubborn_tasks:
                 failure_codes = (*failure_codes, "tracked_tasks:timeout")
                 raise SafetyBlockedError("turn_safety_blocked:tracked_task_restart_required")
             if reconciliation_error is not None:
                 failure_codes = (
                     *failure_codes,
                     f"reconciliation:{type(reconciliation_error).__name__}",
                 )
                 if isinstance(reconciliation_error, TimeoutError):
                     raise SafetyBlockedError(

## tests/integration/test_turn_cancellation.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-turn-drain-review-before/tests/integration/test_turn_cancellation.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_turn_cancellation.py
index 1fd01dd..3f46510 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-turn-drain-review-before/tests/integration/test_turn_cancellation.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_turn_cancellation.py
@@ -26,20 +26,36 @@ class _BudgetFake:
         self.reconciliations: list[BudgetReconciliationRequest] = []
 
     async def reconcile_turn(
         self,
         request: BudgetReconciliationRequest,
     ) -> tuple[()]:
         self.reconciliations.append(request)
         return ()
 
 
+class _DrainObservingBudget(_BudgetFake):
+    def __init__(self, work_drained: asyncio.Event) -> None:
+        super().__init__()
+        self._work_drained = work_drained
+        self.invoked = asyncio.Event()
+        self.observed_scan_drained: list[bool] = []
+
+    async def reconcile_turn(
+        self,
+        request: BudgetReconciliationRequest,
+    ) -> tuple[()]:
+        self.observed_scan_drained.append(self._work_drained.is_set())
+        self.invoked.set()
+        return await super().reconcile_turn(request)
+
+
 class _ReachyFake:
     def __init__(self) -> None:
         self.stopped_turns: list[UUID | None] = []
 
     async def stop_all(self, turn_id: UUID | None) -> SafetyReceipt:
         self.stopped_turns.append(turn_id)
         return SafetyReceipt(
             turn_id=turn_id,
             playback_stopped=True,
             motion_stopped=True,
@@ -425,20 +441,145 @@ async def test_physical_stop_invokes_reachy_before_cancelling_tracked_work() ->
     await coordinator.start(turn_id)
     task = asyncio.create_task(tracked_work())
     coordinator.track_task(turn_id, task)
     await asyncio.sleep(0)
 
     await coordinator.cancel(turn_id, "physical_stop")
 
     assert order[:2] == ["reachy_stop_entered", "tracked_task_cancelled"]
 
 
+@pytest.mark.asyncio
+async def test_budget_reconciliation_starts_only_after_registered_work_drains(
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    cleanup_entered = asyncio.Event()
+    allow_cleanup_finish = asyncio.Event()
+    work_drained = asyncio.Event()
+    join_stage_entered = asyncio.Event()
+    reconciliation_spawned = asyncio.Event()
+    budget = _DrainObservingBudget(work_drained)
+    coordinator = _coordinator(budget=budget)
+    turn_id = uuid4()
+    await coordinator.start(turn_id)
+
+    async def registered_work() -> None:
+        try:
+            await asyncio.Event().wait()
+        except asyncio.CancelledError:
+            cleanup_entered.set()
+            await allow_cleanup_finish.wait()
+        finally:
+            work_drained.set()
+
+    task = asyncio.create_task(registered_work())
+    coordinator.track_task(turn_id, task)
+    original_join = coordinator._join_tracked
+    original_spawn = coordinator._spawn_owned
+
+    async def observe_join_stage(
+        observed_turn_id: UUID,
+        tasks: tuple[asyncio.Task[Any], ...],
+    ) -> tuple[asyncio.Task[Any], ...]:
+        join_stage_entered.set()
+        return await original_join(observed_turn_id, tasks)
+
+    def observe_spawn(
+        factory: Any,
+        *,
+        name: str,
+    ) -> asyncio.Task[Any]:
+        spawned = original_spawn(factory, name=name)
+        if name.startswith("budget_reconciliation:"):
+            reconciliation_spawned.set()
+        return spawned
+
+    monkeypatch.setattr(coordinator, "_join_tracked", observe_join_stage)
+    monkeypatch.setattr(coordinator, "_spawn_owned", observe_spawn)
+    cancellation = asyncio.create_task(coordinator.cancel(turn_id, "privacy"))
+    try:
+        await asyncio.wait_for(cleanup_entered.wait(), timeout=1)
+        await asyncio.wait_for(join_stage_entered.wait(), timeout=1)
+        if reconciliation_spawned.is_set():
+            await asyncio.wait_for(budget.invoked.wait(), timeout=1)
+        allow_cleanup_finish.set()
+        await asyncio.wait_for(task, timeout=1)
+        await asyncio.wait_for(cancellation, timeout=1)
+    finally:
+        allow_cleanup_finish.set()
+        await asyncio.wait_for(
+            asyncio.gather(task, cancellation, return_exceptions=True),
+            timeout=1,
+        )
+
+    assert budget.observed_scan_drained == [True]
+    assert coordinator.state is CoordinatorState.IDLE
+    assert coordinator.active_turn_id() is None
+
+
+@pytest.mark.asyncio
+async def test_failed_empty_join_blocks_release_without_budget_scan(
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    budget = _BudgetFake()
+    coordinator = _coordinator(budget=budget)
+    turn_id = uuid4()
+    await coordinator.start(turn_id)
+
+    async def fail_join(
+        observed_turn_id: UUID,
+        tasks: tuple[asyncio.Task[Any], ...],
+    ) -> tuple[asyncio.Task[Any], ...]:
+        del observed_turn_id, tasks
+        raise RuntimeError("injected join observation failure")
+
+    monkeypatch.setattr(coordinator, "_join_tracked", fail_join)
+
+    with pytest.raises(SafetyBlockedError, match="tracked_task_restart_required"):
+        await coordinator.cancel(turn_id, "privacy")
+
+    assert coordinator.state is CoordinatorState.SAFETY_BLOCKED
+    assert coordinator.active_turn_id() == turn_id
+    assert budget.reconciliations == []
+
+
+@pytest.mark.asyncio
+async def test_failed_physical_safety_still_reconciles_after_successful_drain() -> None:
+    work_drained = asyncio.Event()
+    budget = _DrainObservingBudget(work_drained)
+    coordinator = TurnCoordinator(
+        budget=budget,
+        reachy=_SafetyCaseReachy("raise"),
+        clock=FakeClock(datetime(2026, 8, 27, tzinfo=UTC)),
+        safety_retry_limit=1,
+    )
+    turn_id = uuid4()
+    await coordinator.start(turn_id)
+
+    async def registered_work() -> None:
+        try:
+            await asyncio.Event().wait()
+        finally:
+            work_drained.set()
+
+    task = asyncio.create_task(registered_work())
+    coordinator.track_task(turn_id, task)
+
+    with pytest.raises(SafetyBlockedError, match="owner_recovery_required"):
+        await coordinator.cancel(turn_id, "privacy")
+
+    await asyncio.wait_for(asyncio.gather(task, return_exceptions=True), timeout=1)
+    assert budget.observed_scan_drained == [True]
+    assert coordinator.state is CoordinatorState.SAFETY_BLOCKED
+    assert coordinator.active_turn_id() == turn_id
+
+
 @pytest.mark.asyncio
 async def test_late_work_registration_is_rejected_after_cancel_publication() -> None:
     reachy = _GatedReachy()
     coordinator = _coordinator(reachy=reachy)
     turn_id = uuid4()
     await coordinator.start(turn_id)
 
     cancellation = asyncio.create_task(coordinator.cancel(turn_id, "privacy"))
     await asyncio.wait_for(reachy.entered.wait(), timeout=1)
     late_task = asyncio.create_task(asyncio.sleep(0))
@@ -558,40 +699,43 @@ async def test_tracked_task_timeout_remains_blocked_until_task_is_terminal() ->
     release = asyncio.Event()
 
     async def cancellation_resistant_work() -> None:
         try:
             await release.wait()
         except asyncio.CancelledError:
             await release.wait()
 
     proof = object()
     owner = _OwnerRecoveryFake(proof)
+    budget = _BudgetFake()
     coordinator = TurnCoordinator(
-        budget=_BudgetFake(),
+        budget=budget,
         reachy=_ReachyFake(),
         clock=FakeClock(datetime(2026, 8, 27, tzinfo=UTC)),
         owner_recovery=owner,
         tracked_join_timeout=0.02,
     )
     turn_id = uuid4()
     await coordinator.start(turn_id)
     task = asyncio.create_task(cancellation_resistant_work())
     coordinator.track_task(turn_id, task)
 
     with pytest.raises(SafetyBlockedError, match="tracked_task_restart_required"):
         await coordinator.cancel(turn_id, "privacy")
     assert coordinator.requires_process_restart is False
     assert coordinator.active_turn_id() == turn_id
+    assert budget.reconciliations == []
 
     release.set()
     await asyncio.wait_for(asyncio.gather(task, return_exceptions=True), timeout=1)
     await coordinator.recover_safety_block(turn_id, proof)
+    assert len(budget.reconciliations) == 1
     assert coordinator.state is CoordinatorState.IDLE
 
 
 @pytest.mark.asyncio
 async def test_reconciliation_timeout_is_observed_and_retried_by_recovery() -> None:
     budget = _HangingOnceBudget()
     proof = object()
     coordinator = TurnCoordinator(
         budget=budget,
         reachy=_ReachyFake(),

## tests/integration/budget/test_turn_cancellation_drain.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-turn-drain-review-before/tests/integration/budget/test_turn_cancellation_drain.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/budget/test_turn_cancellation_drain.py
index e69de29..bd2765a 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-turn-drain-review-before/tests/integration/budget/test_turn_cancellation_drain.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/budget/test_turn_cancellation_drain.py
@@ -0,0 +1,221 @@
+from __future__ import annotations
+
+import asyncio
+from collections.abc import Callable, Coroutine
+from typing import Any
+from uuid import UUID, uuid4
+
+import pytest
+from tuntun_contracts.base import canonical_bytes
+from tuntun_contracts.budget import (
+    BudgetReconciliationRequest,
+    BudgetReservation,
+    BudgetReservationRequest,
+    BudgetSettlement,
+    LlmUsageUnits,
+)
+from tuntun_contracts.reachy import SafetyReceipt
+from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
+from tuntun_core.services.budget.guard import BudgetGuard, BudgetTurnBindingV1
+from tuntun_core.services.budget.month import singapore_month_key
+from tuntun_core.services.sessions.turn_coordinator import CoordinatorState, TurnCoordinator
+
+pytest_plugins = ("tests.fixtures.provider_routes", "tests.fixtures.budget")
+
+
+class _SyntheticReachy:
+    """Only the physical port is synthetic; this test cannot qualify robot safety."""
+
+    async def stop_all(self, turn_id: UUID | None) -> SafetyReceipt:
+        return SafetyReceipt(
+            turn_id=turn_id,
+            playback_stopped=True,
+            motion_stopped=True,
+            buffers_cleared=True,
+        )
+
+
+class _ObservedBudget:
+    def __init__(self, guard: BudgetGuard, work: asyncio.Task[None]) -> None:
+        self.guard = guard
+        self.work = work
+        self.scan_observed_terminal: list[bool] = []
+        self.requests: list[BudgetReconciliationRequest] = []
+        self.scan_completed = asyncio.Event()
+
+    async def reconcile_turn(
+        self, request: BudgetReconciliationRequest
+    ) -> tuple[BudgetSettlement, ...]:
+        self.scan_observed_terminal.append(self.work.done())
+        self.requests.append(request)
+        result = await self.guard.reconcile_turn(request)
+        self.scan_completed.set()
+        return result
+
+
+async def _durable_state(
+    factory: AsyncUnitOfWorkFactory, reservation_id: UUID
+) -> tuple[tuple[Any, ...], str, int, int]:
+    async with factory() as uow:
+
+        def read(db: Any) -> tuple[tuple[Any, ...], str, int, int]:
+            row = db.exec_driver_sql(
+                "SELECT state,transport_phase,gateway_ordering_version,"
+                "charged_micros_sgd,reconciled_at FROM budget_reservations WHERE id=?",
+                (str(reservation_id),),
+            ).one()
+            binding = db.exec_driver_sql(
+                "SELECT value_json FROM runtime_settings WHERE key=?",
+                (f"budget.turn.{reservation_id}",),
+            ).scalar_one()
+            calls = db.exec_driver_sql("SELECT count(*) FROM provider_calls").scalar_one()
+            charges = db.exec_driver_sql("SELECT count(*) FROM cost_ledger").scalar_one()
+            return tuple(row), binding, calls, charges
+
+        state = await uow.run_sync(read)
+        await uow.rollback()
+    return state
+
+
+async def _event(event: asyncio.Event) -> None:
+    async with asyncio.timeout(5.0):
+        await event.wait()
+
+
+@pytest.mark.asyncio
+async def test_cancellation_discovers_real_reservation_committed_during_tracked_cleanup(
+    route_uow_factory,
+    route_clock,
+    catalog,
+    provider_reviews,
+    budget_evidence,
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    guard = BudgetGuard(
+        route_uow_factory,
+        route_clock,
+        catalog,
+        provider_reviews,
+        budget_evidence,
+        hard_limit=150_000_000,
+        soft_limit=100_000_000,
+    )
+    turn_id = uuid4()
+    request = BudgetReservationRequest(
+        household_id=uuid4(),
+        turn_id=turn_id,
+        request_id=uuid4(),
+        attempt_id=uuid4(),
+        provider="openai",
+        model="gpt-5.6-sol",
+        category="llm",
+        usage_ceiling=LlmUsageUnits(category="llm", input_tokens=2, output_tokens=2),
+        month_key=singapore_month_key(route_clock.now()),
+    )
+    work_entered = asyncio.Event()
+    cleanup_entered = asyncio.Event()
+    allow_reserve = asyncio.Event()
+    allow_cleanup_finish = asyncio.Event()
+    reservation_committed = asyncio.Event()
+    join_entered = asyncio.Event()
+    reservations: list[BudgetReservation] = []
+
+    async def admitted_work() -> None:
+        work_entered.set()
+        try:
+            await asyncio.Event().wait()
+        except asyncio.CancelledError:
+            cleanup_entered.set()
+            await allow_reserve.wait()
+            reservations.append(await guard.reserve(request))
+            reservation_committed.set()
+            await allow_cleanup_finish.wait()
+
+    work = asyncio.create_task(admitted_work(), name="late_reservation_cleanup")
+    observed_budget = _ObservedBudget(guard, work)
+    coordinator = TurnCoordinator(
+        budget=observed_budget,
+        reachy=_SyntheticReachy(),
+        clock=route_clock,
+        tracked_join_timeout=5.0,
+    )
+    original_spawn = coordinator._spawn_owned
+    original_join = coordinator._join_tracked
+    created_before_drain: list[bool] = []
+
+    def observe_spawn(
+        factory: Callable[[], Coroutine[Any, Any, Any]], *, name: str
+    ) -> asyncio.Task[Any]:
+        if name.startswith("budget_reconciliation:"):
+            created_before_drain.append(not work.done())
+        return original_spawn(factory, name=name)
+
+    async def observe_join(
+        joined_turn_id: UUID, tasks: tuple[asyncio.Task[Any], ...]
+    ) -> tuple[asyncio.Task[Any], ...]:
+        join_entered.set()
+        return await original_join(joined_turn_id, tasks)
+
+    monkeypatch.setattr(coordinator, "_spawn_owned", observe_spawn)
+    monkeypatch.setattr(coordinator, "_join_tracked", observe_join)
+    cancellation: asyncio.Task[None] | None = None
+    try:
+        await _event(work_entered)
+        await coordinator.start(turn_id)
+        coordinator.track_task(turn_id, work)
+        cancellation = asyncio.create_task(coordinator.cancel(turn_id, "privacy"))
+        await _event(join_entered)
+        await _event(cleanup_entered)
+        # In the old barrier, synchronous creation precedes the join task's first
+        # execution. Make that premature real scan finish before reserving. The
+        # fixed barrier has no scan yet and can independently release cleanup.
+        if created_before_drain:
+            await _event(observed_budget.scan_completed)
+        allow_reserve.set()
+        await _event(reservation_committed)
+        reservation = reservations[0]
+        assert reservation.outcome in {"allow", "allow_soft_warning"}
+        expected_binding = canonical_bytes(
+            BudgetTurnBindingV1(
+                household_id=request.household_id,
+                turn_id=turn_id,
+                request_id=request.request_id,
+                attempt_id=request.attempt_id,
+            )
+        ).decode("utf-8")
+        before = await _durable_state(route_uow_factory, reservation.reservation_id)
+        assert before == (("reserved", "not_claimed", 1, None, None), expected_binding, 0, 0)
+        assert not work.done()
+        allow_cleanup_finish.set()
+        async with asyncio.timeout(10.0):
+            await asyncio.gather(work, cancellation)
+        after = await _durable_state(route_uow_factory, reservation.reservation_id)
+        # Check both actual scan ordering and durable outcome in the RED output.
+        assert (observed_budget.scan_observed_terminal, after[0][:2]) == (
+            [True],
+            ("released", "finished"),
+        )
+        assert created_before_drain == [False]
+        assert after[0][2:4] == (1, None)
+        assert after[0][4] is not None
+        assert after[1:] == (expected_binding, 0, 0)
+        assert len(observed_budget.requests) == 1
+        assert observed_budget.requests[0] == BudgetReconciliationRequest(
+            turn_id=turn_id, proofs=()
+        )
+        assert coordinator.state is CoordinatorState.IDLE
+        assert coordinator.active_turn_id() is None
+        assert coordinator.tracked_attempts(turn_id) == frozenset()
+        assert (
+            await guard.reconcile_turn(BudgetReconciliationRequest(turn_id=turn_id, proofs=()))
+            == ()
+        )
+        assert await _durable_state(route_uow_factory, reservation.reservation_id) == after
+    finally:
+        allow_reserve.set()
+        allow_cleanup_finish.set()
+        if cancellation is None:
+            work.cancel()
+        cleanup_tasks = [work] if cancellation is None else [work, cancellation]
+        async with asyncio.timeout(10.0):
+            await asyncio.gather(*cleanup_tasks, return_exceptions=True)

## docs/superpowers/specs/2026-09-21-turn-cancellation-drain-design.md

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-turn-drain-review-before/docs/superpowers/specs/2026-09-21-turn-cancellation-drain-design.md b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/specs/2026-09-21-turn-cancellation-drain-design.md
index e69de29..509d7d8 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-turn-drain-review-before/docs/superpowers/specs/2026-09-21-turn-cancellation-drain-design.md
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/specs/2026-09-21-turn-cancellation-drain-design.md
@@ -0,0 +1,73 @@
+# Turn cancellation: drain before budget reconciliation
+
+## Intent and authority
+
+Repair two reproduced async cancellation bugs as an internal, preapproved small
+design change. Keep the existing public API and owners. No Git writes, installs,
+downloads, live network, robot, VPN, provider, recording, installed database,
+Keychain or credential access. Use existing offline dependencies and private test
+databases only. All unrelated work is preserved.
+
+## Evidence and alternatives
+
+The real cancellation barrier starts budget reconciliation before registered
+tasks drain (root diagnostic 80558). Late reservation commits can be missed.
+Its join-exception handler also mistakes an empty original task tuple for a
+successful drain (root diagnostic chunk f70b30).
+
+Chosen: move existing reconciliation creation after verified registered-task
+drain and retain an explicit join-failure flag. This keeps ownership, proof cache,
+timeouts and recovery semantics. Scanning twice does not establish quiescence and
+adds duplicate work. Replacing cancellation with a new global barrier would be a
+larger change and would obscure this independently reproduced defect; actual
+global operation-lifetime tracking remains required subsequent work.
+
+## Required behavior
+
+1. Initiate the real Reachy stop attempt before cancelling registered tasks.
+2. Keep safety and tracked-task join running concurrently under their existing
+   retained owners; preserve the current safety-then-join observation order.
+3. Create/invoke budget reconciliation only after join returns successfully with
+   no pending tasks. An exception is never a successful join, even for no tasks.
+4. Stubborn or failed joins perform no budget scan and cannot release the turn.
+   Retain tasks and latch failure using the existing recovery machinery.
+5. After successful drain, accounting may still run if Reachy safety failed;
+   preserve physical-safety failure precedence and never qualify physical safety
+   using an accounting result.
+6. Preserve exact cached reconciliation proofs across owner recovery, task names,
+   task-factory fallback, shielded cancellation ownership, late-registration
+   rejection, reconciliation timeout/retention and live-task recovery veto.
+7. The reconciliation timeout starts after drain. Do not reduce any configured
+   timeout to compensate for removal of the old overlap.
+8. Real BudgetGuard must discover a late actual reservation from its canonical
+   durable turn binding with empty in-memory proofs, release the proven-unsent
+   reservation, and create neither a provider call nor a cost charge.
+
+## Tests and limits
+
+Use deterministic event gates, not arbitrary timing sleeps. Fault-injected joins
+exercise the real barrier. A separate private migrated SQLCipher integration test
+uses real BudgetGuard reserve/reconcile and real AsyncUnitOfWorkFactory; only
+physical Reachy is synthetic. Hold admitted cleanup before reserve so the old
+premature scan demonstrably completes before the real reservation commit. Release
+cleanup from the observed join stage, independently of an early budget call, so
+the repaired path cannot deadlock. Check the intermediate durable reservation and
+binding, then final release and harmless empty-proof replay. Release gates and
+boundedly join all tasks on every test exit.
+
+This proves only the coordinator's registered-task scope. PTT, search, detached
+operations, global privacy quiescence/all-open accounting, production composition,
+privacy GET and home qualification are not established by this repair.
+
+## Acceptance
+
+- [ ] Deterministic ordering and failed-empty-join regressions fail before source repair.
+- [ ] Real late-reservation regression fails before source repair and passes afterward.
+- [ ] Existing cancellation behavior, stubborn-task recovery and proof identity pass.
+- [ ] Focused and adjacent tests, Ruff, format and strict source mypy pass with warnings disclosed.
+- [ ] Independent task/final reviews accepted; original dirty paths preserved and no Git writes.
+
+Self-review: bounded internal repair, no unresolved design choice or public
+contract change; all requirements map to the implementation plan. User's small-
+change preapproval replaces an additional approval pause; Git prohibition replaces
+the skill's commit steps. No visual design question applies.

## docs/superpowers/plans/2026-09-21-turn-cancellation-drain.md

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-turn-drain-review-before/docs/superpowers/plans/2026-09-21-turn-cancellation-drain.md b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/plans/2026-09-21-turn-cancellation-drain.md
index e69de29..a31ec09 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-turn-drain-review-before/docs/superpowers/plans/2026-09-21-turn-cancellation-drain.md
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/plans/2026-09-21-turn-cancellation-drain.md
@@ -0,0 +1,128 @@
+# Turn Cancellation Drain Implementation Plan
+
+> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.
+
+**Goal:** Ensure cancellation reconciles only after registered work drains and never accepts a failed empty join.
+
+**Architecture:** Keep the existing TurnCoordinator and BudgetGuard. Move reconciliation creation behind successful join, with an explicit failure flag. Use independent real-SQL regression evidence for late durable reservation discovery.
+
+**Tech Stack:** Existing Python asyncio, pytest, SQLCipher, Ruff and mypy.
+
+## Global Constraints
+
+- No Git writes, installs, downloads, live network, robot, VPN, provider, recording, installed database, Keychain or credential access.
+- Use existing offline dependencies and private test databases only. All unrelated work is preserved.
+- Initiate the real Reachy stop attempt before cancelling registered tasks.
+- Create/invoke budget reconciliation only after join returns successfully with no pending tasks. An exception is never a successful join, even for no tasks.
+- Preserve exact cached reconciliation proofs across owner recovery, task names, task-factory fallback, shielded cancellation ownership, late-registration rejection, reconciliation timeout/retention and live-task recovery veto.
+- The reconciliation timeout starts after drain. Do not reduce any configured timeout to compensate for removal of the old overlap.
+- This proves only the coordinator's registered-task scope.
+
+## Execution and ownership
+
+Worktree: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.
+Baseline prefix `privacy-turn-drain` captured 373 dirty paths before edits.
+Task 1 implementer owns the coordinator and existing cancellation tests. Root owns
+Task 2 new SQL test, docs and checkpoint. Prepare tests concurrently; source is
+gated on both tasks' behavioral RED. Do not edit another owner's files.
+
+### Task 1: Reorder existing barrier and fail closed on join errors
+
+**Files:**
+- Modify: `apps/core/src/tuntun_core/services/sessions/turn_coordinator.py`
+- Test: `tests/integration/test_turn_cancellation.py`
+
+**Interfaces:**
+- Consumes unchanged `_join_tracked(turn_id, tasks)`, `_reconciliation_request(turn_id, reason)`, budget `reconcile_turn(request)` and Reachy `stop_all(turn_id)`.
+- Produces unchanged public cancellation/recovery API; only ordering and join-error qualification change.
+
+- [ ] **Step 1: Add tests and observe RED before source edits.** Add an event-gated registered cleanup and budget observer that records whether work is terminal when invoked. Observe the real join stage with a delegating test wrapper; release cleanup from that stage rather than waiting for a budget call. Assert scan after drain. Inject `_join_tracked` raising RuntimeError with empty tasks and assert SafetyBlockedError, active turn retained, zero budget requests. Strengthen the stubborn-task test to require zero requests before terminal recovery and one after it. Also assert failed physical safety still allows accounting after a successful drain. Essential assertions:
+
+```python
+assert observed_scan_drained == [True]
+assert coordinator.state is CoordinatorState.SAFETY_BLOCKED
+assert coordinator.active_turn_id() == turn_id
+assert budget.reconciliations == []
+```
+
+Run `.venv/bin/pytest tests/integration/test_turn_cancellation.py -q --tb=short`.
+Expected new ordering/no-scan/empty-join assertions fail on old source. Report RED
+and wait for root's Task 2 RED before editing production.
+
+- [ ] **Step 2: Apply the bounded source repair.** Keep Reachy initiation and join creation unchanged. Move the whole existing `reconciliation` creation/live-veto/request block below the safety and task-join observations. Add explicit join state and use it to gate both creation and final qualification:
+
+```python
+join_failed = False
+try:
+    stubborn_tasks = await asyncio.shield(task_join)
+except BaseException as error:
+    join_failed = True
+    stubborn_tasks = tasks
+    failure_codes = (*failure_codes, f"tracked_tasks:{type(error).__name__}")
+
+reconciliation: asyncio.Task[tuple[Any, ...]] | None = None
+reconciliation_error: BaseException | None = None
+if not join_failed and not stubborn_tasks:
+    if self._live_reconciliation_tasks(turn_id):
+        reconciliation_error = SafetyBlockedError(
+            "turn_safety_blocked:prior_reconciliation_live"
+        )
+    else:
+        try:
+            request = self._reconciliation_request(turn_id, reason)
+            reconciliation = self._retain_reconciliation(
+                turn_id,
+                self._retain_background(
+                    self._spawn_owned(
+                        lambda: self._budget.reconcile_turn(request),
+                        name=f"budget_reconciliation:{turn_id}",
+                    )
+                ),
+            )
+        except BaseException as error:
+            reconciliation_error = error
+```
+
+Retain the existing bounded reconciliation observation and final safety check.
+After that safety check, add `if join_failed: raise SafetyBlockedError("turn_safety_blocked:tracked_task_restart_required")`
+before the existing stubborn timeout branch, which retains its timeout failure
+code. No other production function needs alteration.
+
+- [ ] **Step 3: Verify, self-review and freeze.** Run all existing cancellation tests and `tests/integration/budget/test_expiry_reconciliation.py`, Ruff check/format on both files and strict mypy on the coordinator. Record commands, exact RED/GREEN, warnings and changed paths in `.superpowers/sdd/privacy-turn-drain-task-1-report.md`. No commits. Freeze source and notify root for independent review.
+
+### Task 2: Prove late real reservation cannot escape cancellation
+
+**Files:**
+- Create: `tests/integration/budget/test_turn_cancellation_drain.py`
+
+**Interfaces:**
+- Consumes unchanged actual `BudgetGuard`, `BudgetReservationRequest`, `BudgetReconciliationRequest`, `TurnCoordinator`, `AsyncUnitOfWorkFactory`; fixture plugins `tests.fixtures.provider_routes` and `tests.fixtures.budget`.
+- Produces an offline durable integration regression, no production API.
+
+- [ ] **Step 1: Construct the real fixture and deterministic RED.** Compose actual BudgetGuard with route UoW/clock/catalog/reviews/evidence and limits 150000000/100000000. Reserve an actual OpenAI gpt-5.6-sol llm request with 2 input/2 output tokens, fresh UUIDs and Singapore month. Do not seed SQL rows or register invented attempt proofs. Registered work catches cancellation and waits before actual reserve, then waits after commit before terminal cleanup. A delegating budget observer records `work.done()` and calls actual `guard.reconcile_turn`. A synchronous `_spawn_owned` observer records early reconciliation creation; a delegating join wrapper signals join entry. At join entry, only if early creation was observed, await its completed real scan before opening reserve gate. Both paths then open the gate, inspect actual reserved/not_claimed row and exact canonical binding, release cleanup and join. This deterministic scheduler branch does not change final assertions:
+
+```python
+assert scan_observed_terminal == [True]
+assert reservation_state == ("released", "finished")
+assert provider_call_count == 0
+assert cost_ledger_count == 0
+assert coordinator.state is CoordinatorState.IDLE
+assert coordinator.active_turn_id() is None
+assert await guard.reconcile_turn(BudgetReconciliationRequest(turn_id=turn_id, proofs=())) == ()
+```
+
+Release every event and boundedly join every task in `finally`. Timeouts only guard
+deadlocks; no arbitrary sleeps. Run `.venv/bin/pytest tests/integration/budget/test_turn_cancellation_drain.py -q --tb=short` before authorizing Task 1 source edits. Expected old code scans before task terminal and leaves the late reservation reserved.
+
+- [ ] **Step 2: Verify GREEN and freeze.** On repaired source rerun the new test, Ruff check/format; document exact durable states and no-leak cleanup in `.superpowers/sdd/privacy-turn-drain-task-2-report.md`. Obtain independent spec/quality review of this test.
+
+## Integration acceptance
+
+- [ ] Run combined cancellation, real late-reservation, expiry/restart reconciliation, sessions, provider attempt and privacy-budget regression slices selected from actual call sites; disclose warnings. Check Ruff/format on all three touched code/test files and strict mypy on coordinator.
+- [ ] Independent Task 1 and Task 2 reviews plus fresh final increment review pass. Compare final source/test hashes to tested and reviewed packets, audit 373-path preservation, unchanged HEAD and empty index, then update checkpoint/progress/handoff. Keep full Phase 1/home goal active.
+
+Plan self-review: all eight spec behaviors covered by Tasks 1/2 and integration;
+unchanged API names verified against current source. No approval pause for this
+preapproved small repair; no Git commit or environment setup steps authorized.
+Source check before Task 2 implementation corrected its terminal phase assertion:
+BudgetGuard release transitions `not_claimed` to `finished`; no behavior change.
