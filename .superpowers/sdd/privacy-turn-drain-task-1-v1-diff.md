# privacy-turn-drain incremental review task-1-v1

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
