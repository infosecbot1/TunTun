# Capture support review fix — genuine failure custody

ROOT authorizes two new test-only paths; no helper/production change unless a
demonstrated defect is first reported. Important review finding: current seven
tests cover successful finish/early closed-authority rejection, but not shared
sticky setup/cleanup errors or retained pending finish task. Removing those holds
could still pass all seven and allow uncertain teardown. Fix this coverage gap.

## Exact paths / process ownership

- tests/fixtures/search_capture_fault_probe.py: bounded child probe using actual
  _database_at private SQLCipher/lease/custody, the new capture helper and real
  SessionManager. No fake original, database, factory, completion token or lease.
- tests/integration/search/test_search_subject_capture_fixture_faults.py: one
  parametrized parent test over setup_error, pending_original, wait_cancel,
  wait_timeout, task_construction. Launch with current sys.executable and exact
  temporary root, repository cwd and existing local import paths. No shell,
  dependency operations or network. subprocess timeout <=45s; child remains in
  parent process group so ROOT180s process-group bound contains all descendants.

ROOT retains all runtime; return source checkpoint before execution. Use apply_patch.
Append your report to .superpowers/sdd/search-capture-support-task-report.md.
Preserve ROOT-owned helper/support tests; all24 process files remain unchanged.

## Why isolated child probes

Real _database_at checks additional_cleanup_errors BEFORE factory shutdown, pool
disposal, scratch unlink or lease release. These errors are deliberately sticky;
no recovery/reset protocol exists. A negative test must not clear these lists or
discard custody to make its ordinary fixture finalizer succeed. Each child keeps
its actual uncertain roots until process exit; the parent proves that exact child
is terminal. This is process-lifetime containment, not in-process cleanup proof.
No explicit destructive cleanup or installed state is permitted.

In each child create actual _database_at(root) with the passed private root,
capture its matching _DATABASE_CUSTODY entry before tests, and preserve its original
pool/factory/lease. Explicitly attempt the context manager's __aexit__(None,None,None)
after the scenario. It must raise the EXACT first shared error, with matching
database custody still present, shutdowns still empty, pool object unchanged,
factory not closing/closed, database file present and original process lease held.
Do not merely assert a helper list and call that database protection. Never clear
an error or manufacture a task to pass this check.

## Five required scenarios

1. Setup failure AFTER custody acquisition: inject one sentinel exception at the
   synthetic persona projection boundary after real adult SQL seed/session open.
   Real production prepare must propagate it unchanged. Assert setup_error and
   shared database error are that same sentinel and exact capture roots remain.
   No claim that failure itself proves cleanup; database finalizer must hold.
2. Pending original: prepare genuine capture, retain and enter a real original
   writer in the caller's originals list, call close and observe exact
   search_capture_fixture_original_pending. Assert no finish task/body release,
   unchanged admission and same error in both custody lists. Finish that actual
   original by rollback/exit, then retry actual capture close. It may finish, but
   the first shared error stays sticky and database finalizer still holds.
3. Wait cancellation: hold the actual sessions.active_context_lease(turn_id)
   before close. Passively observe that exact manager's _wait_for_context_leases
   using an Event then delegate unchanged; the real coordinator safety barrier
   completes normally and the actual internal finish operation then awaits this
   genuinely held context lease. Do not gate Reachy or alter safety timeouts.
   Thus the ACTUAL SessionManager finish task is pending at an explicit event.
   Cancel only the capture-close waiter, not
   that finish task; preserve an actual primary body sentinel through the cleanup
   error path. Assert actual task identity in both custody locations, not done/not
   cancelled while gated, exact error identity shared, and retained capture. Exit
   the actual context lease and retry genuine close using the SAME task (single registration).
   Its success must not erase the earlier shared error or permit DB teardown.
4. Wait timeout: same actual context-lease-held finish task, exercise the actual helper's10s
   wait (no fake completed/pending wait return). Verify pending error, retention,
   then release/retry and sticky DB protection as above. Use synchronization, not
   arbitrary sleeps. The child has sufficient finite timeout for this10s wait.
5. Task-construction failure: inject a sentinel only when create_task receives
   the helper's newly created finish_session coroutine; delegate unrelated task
   construction unchanged. Assert coroutine is genuinely closed after failure,
   no fabricated finish task/registration, exact shared error and retained custody,
   unchanged primary body exception. Remove only the injection, retry real close,
   and prove error stickiness/database hold remains.

Each scenario must check all assertions outside the expected-error handler where
appropriate. Custom SQL/domain objects stay inside original worker callbacks;
only safe plain data crosses run_sync. Subprocess success is normal terminal exit
after assertions, never os._exit or a replacement cleanup receipt. Keep diagnostic
output bounded/content-free; preserve unexpected errors and child stderr instead
of hiding failures or broadly suppressing warnings.

## Gate and review

ROOT runs just the five-case module with -s for child diagnostics, existing .venv,
no pytest cache/bytecode, df>=512MiB and180s group bound. Then the combined support
and existing compatibility selection, scoped Ruff/format, final source hashes and
independent re-review. No full durable/Phase1 acceptance, Git writes/dependencies,
installed/native-auth/provider/listener/robot/VPN action or deletion.
