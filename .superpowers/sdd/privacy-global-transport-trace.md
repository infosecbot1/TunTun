# Closed-global transport and operation trace — root input

2026-09-21, read-only investigation during search final review. No implementation,
native reopening, deployment, recording, provider, network or hardware action.
This is an incomplete design input; it does not establish global privacy readiness.

## Current source facts

1. `workers/privacy_post_response_worker.py:518` invokes
   `transport.reconcile_open_once(job, idempotency_key=...)`; line852 invokes
   `transport.reconcile_all_open_once(authority_generation=..., idempotency_key=...)`.
   Searching all Python sources under apps for these method names finds the four
   worker transport/budget calls only, no production definition. Tests supply
   `_PrivacyEffectReconciler`/other synthetic ports. There is no currently located
   concrete transport implementation behind this worker contract.
2. `bootstrap/container.py:2947` accepts external adapter objects, requires them
   non-null and composes the worker. `ProductionContainer.build` defaults
   privacy_post_response_enabled toFalse at2262 and accepts separate transport/
   budget objects at2265–2266. This is injectable composition, not proof of an
   installed concrete adapter. Do not enable it with fake successful effects.
3. `services/sessions/manager.py:278` owns a retained, shielded cancellation
   operation. `_cancel_and_finalize` at307 awaits the existing coordinator barrier,
   context leases and end callbacks, then synchronizes release. A transport adapter
   should integrate existing ownership rather than directly cancelling arbitrary
   Tasks or adding a parallel cleanup owner. Exact contract still requires design.
4. `services/sessions/turn_coordinator.py:485` seals operations and publishes one
   cancellation barrier under its lock, then waits outside the lock. It refuses
   automatic recovery from SAFETY_BLOCKED. PTT cleanup registers against the exact
   current binding at528; `_seal_operations` at553 captures its existing owner.
5. In `_run_cancellation_barrier`, tracked-task completion and actual operation
   drain precede budget reconciliation (roughly711–751). Missing/stubborn/failed
   proof blocks release; actual reconciliation has its own existing terminal
   ownership. Current1.0s join and2.0s reconciliation defaults are not to be enlarged
   to make integration witnesses pass.
6. `PrivacyOperationTracker` provides only exact per-turn seal/drain/retirement.
   It exposes no current closed-global snapshot/drain API. Native closure prevents
   fresh permits, but an empty active-turn lookup or successful route scan is not
   itself a proof covering already-started, suspended or retained work.
7. `services/privacy/authority_store.py:177` captures a closed observation;
   `reopen_after_verified_owner` at191 checks process epoch and CASes the exact raw
   word. A source-wide search under apps finds only these definitions, not a
   composed verified-owner caller. New automatic reopen/reset is not authorized.
8. `bootstrap/lifecycle.py:554` gates readiness on worker recovery/backlog/health;
   startup and shutdown call actual worker recovery/drain. It cannot manufacture
   missing transport/budget semantics merely by observing a healthy worker flag.

## Next concrete hypothesis and witness

The missing connection is a real closed-authority drain/reconciliation proof,
not another registration of the enclosing session Task. Test the existing worker
with actual shared authority/tracker/manager/coordinator and a real search or PTT
producer held at an independent gate. Capture the native closed observation, begin
the existing cancellation owner, and show that transport completion/budget scan
cannot be credited while that producer or retained cleanup remains live. Release
the gate independently; verify exact binding retirement and final native scope.
Reopen/reclose or another generation must invalidate an old proof, never authorize
fresh work through a stale observation. Use synthetic native/physical boundaries
and private migrated SQL only; no real machine/network/robot checks.

Before a formal design, trace the installed service's exact active PTT stop owner,
the worker's concurrent effect/retry/lease handling, authority changes during a
pending drain, and how a global all-open budget sweep consumes that same proof.
Do not assume that concurrent worker transport and budget effects establish an
ordering between them. Durable budget scope is being investigated separately.
Any user-visible recovery or new owner authority remains a separate major choice;
ordinary internal coverage wiring must preserve the current gate and deadline.
