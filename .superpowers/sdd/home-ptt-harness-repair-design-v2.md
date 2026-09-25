# Home PTT harness repair v2: phase-local limits

## Decision

Source-only revision of the rejected v1, incorporating review
`4d63ba546af0d5e3a9aee1f59713821a4d6632021da8fe8a3429d2ad757ed971`.
**Existing primitives support the private-layout repair and stronger phase-local
observation, but cannot express the required unrecovered-release boundary before
real `asyncio.run` teardown. This is not a complete executable repair proposal.**

Do not implement v1's global ledger, permanent failure latch, native-open denial
or `Runner.__exit__` patch. Do not ask for approval of v1 or present the local
pieces below as sufficient permission to run the native fixture. The missing
prerequisite is an ownership-preserving terminal-failure/process-lifecycle
capability, not another resource assertion. No production defect is established
by this limitation of the test harness.

Scope remains the existing supervised adult Guest/PTT one-turn graph for
`tuntunctl talk --mode live-cloud --transport ssh --activation ptt --turns 1`.
It does not require owner-console work, positive enrollment, a replacement
transport, new product authority, or completion of unrelated Phase 1 work.

## Why an in-coroutine assertion is not the missing boundary

The following source chain is decisive:

- `bootstrap/installed_live_cloud_production.py:326` creates a separate real
  installed evidence-probe coroutine. It calls actual `access.close()` before
  returning; cleanup failure becomes or annotates the primary error.
- `_run_without_active_loop` at line 361 calls real `asyncio.run(factory())`.
  A wrapper outside this function observes the failure only after Runner exit.
- The checked CPython 3.12 `asyncio/runners.py:63` calls `Runner.close()` from
  `__exit__` on both success and exception. `close` cancels pending tasks, drains
  them, shuts down async generators/default executor, and closes the loop in
  `finally`. Raising a proof error inside the coroutine does not bypass this.
- `AsyncUnitOfWork.aclose` at `adapters/sqlcipher/async_unit_of_work.py:438`
  requires the original bound loop and entered owning task while an owner is
  retained. Source-release failure can retain that task even after native close
  and writer-lock release. Neither task completion nor an empty native registry
  alone proves terminal release.
- Factory `aclose` at line 771 rejects existing quarantine and cannot close an
  active transaction from its owner. Its genuine shutdown task may wait for the
  transaction lock. The factory has a separate `ThreadPoolExecutor`; Runner's
  default-executor shutdown is not its ownership proof.

Consequently, recording an unreleased original and then raising from the phase
would retain an object reference while allowing its owner task to finish and its
loop to be torn down. That is the specifically prohibited outcome, not a safe
nonpassing test. A fixture finalizer on a fresh loop cannot repair it.

| State before the phase would exit | Permissible local transition |
| --- | --- |
| Ordinary functional assertion failed, but genuine owner cleanup and all release postconditions succeeded | Preserve the primary and re-raise; normal Runner exit is safe. |
| Deliberately retained timer original, with injected fault still active | Stay in the same coroutine/task, make the existing containment assertions, then remove the fault and perform its existing recovery. This is not terminal fixture failure. |
| Recovery completed and all final postconditions succeeded | Return the expected negative-test result, or re-raise its original unexpected primary; normal Runner exit is safe. |
| Native/original/factory/lease/task release remains unproved, or an owner task has ended with retained ownership | **No compliant exit transition is supplied by the existing helpers.** Neither return, raise, generic cancellation nor foreign cleanup resolves it. |

A timeout is not a substitute: cancellation can enter the same failing cleanup,
and factory shutdown may intentionally drain its genuine task. A synchronous
`owned_connection` has no async owner loop, but retention after exhausted close
attempts still does not qualify the enclosing worker to proceed to another
native phase. Observer/diagnostic failure without enough authentic release
evidence must not be interpreted optimistically as successful release.

## Existing primitives: useful, but not a terminal-process controller

`native_terminal.py:194` registers the exact `NativeTerminal` before connection
open, captures the actual native handle/guard, retries genuine close on its
creating thread, preserves the primary and retains incomplete originals. Reuse
that custody for fixture-authored raw SQL. It does not keep an asyncio owner or
loop alive, define worker termination, or authorize subsequent phases.

`tests/fixtures/owner_lockout_custody.py:414` demonstrates exact-original,
same-task close and final outcome checks. Its `owner_original` and
`close_owner_custody` retain errors/references when proof fails; neither owns the
caller's Runner. The latter also assumes a particular one-factory fixture,
performs engine disposal and DB/WAL/SHM removal, and is not a PTT finalizer to
reuse wholesale. Its “search process” check validates a Core process binding,
not an operating-system child/supervisor or retained-loop exit protocol.

`tests/owner_lockout_support.py:216` tracks real worker tasks. `_settle_worker`
signals/releases the worker, joins it and checks its originals, but raises or
annotates the primary if unresolved. It does not stop the caller from leaving
`asyncio.run`. Copying that control flow does not solve this boundary.

## Bounded local pieces that remain source-supported

These are the smaller repair's useful pieces, conditional on resolving the
terminal-failure prerequisite. They introduce observations, not release or
denial authority.

1. Create a resolved private account home and real
   `ReleaseLayout.for_home(private_home)`. Create `ApplicationPaths` at its exact
   `layout.root`, retaining real private-directory/database checks. Patch only
   `container_module.owner_home` to this home, alongside the existing private
   identity/Keychain seams. Do not alter `ProductionContainer._build_shared`'s
   root/data/database equality, authority construction or Core lease. Move the
   outer primary-preserving fixture scope before migration/engine creation.
2. Use `owned_connection` plus a fixture-owned retention list for fixture SQL
   migration, schema/cipher checks, provider-review/timer seed writes,
   consent-time reads, timer snapshots and final detached readback. Supply
   Alembic's supported `sqlalchemy_connection`; let migration
   `_run_on_connection` keep its actual transaction ownership. Preserve explicit
   commit/rollback behavior of every replaced `engine.begin` interval.
3. Keep shared `_seed_installed_scope` unchanged. It owns an internal
   `engine.begin`, so observe that exact interval's wrapper/native allocations
   and require their release afterward; do not open a second wrapper around it.
   Chain the existing native capture callback instead of replacing its custody.
4. Keep separate records for setup, each installed access, timer seed, and each
   short readback. At the exact `installed.create_sqlcipher_engine` and
   `installed.AsyncUnitOfWorkFactory` construction seams, retain returned real
   identities before later access assembly can fail. Constructor-return
   observation covers late assembly failure, not a constructor that itself
   fails partway. If partial factory construction must be covered, adapt the
   existing root-before-`__init__` observation restricted to this phase and exact
   engine; it supplies a reference, not invented cleanup of partial state.
5. Associate a factory with its actual `_loop` only after lazy binding, and an
   original with actual `_task_owner` after entry. Record selected originals
   through the existing real factory call, without changing their class,
   facades, entry/exit, `run_sync`, terminal calls or cleanup. Constructor task,
   allocation task and class-name/count observations are not ownership proof.
6. Record exact Core registration/custody baseline and delta for the phase;
   include acquisition/construction failures before a container is returned.
   Assert the production release path's actual registration/descriptor outcome,
   not just `require_held()` failure or a successful successor lease.
7. Keep each phase's release proof inside its actual coroutine, after its
   existing production cleanup and before return/re-raise. Require originals'
   terminal/outcome completion; factories closed with their genuine shutdown
   tasks done; no active owners/locks/quarantine; exact Core release; closed
   phase-owned native terminals; and no residual phase tasks. An independent
   snapshot proves release of its own short connection while a timer original
   is intentionally retained; it must not run a global “all originals closed”
   assertion at that intermediate point.

The real composition includes additional startup inspection/originals, raw
schema reads, and the started offline-ASR status lifecycle. Include their actual
observed allocations/tasks in the selected phase; do not bypass those services
or apply an unstarted owner-console “no task was ever created” rule. Merely
retaining a partial runtime/container receiver is not proof of its components'
ownership or release.

### Each lifetime remains distinct

| Phase | Existing owner and final gate placement |
| --- | --- |
| Migration/setup and shared scope seed | Calling thread owns synchronous connections; prove each interval and setup-engine disposal before activation. |
| Activation | Existing `activate()` task closes its installed access; add terminal/factory proof there, not only after its `asyncio.run`. |
| Installed evidence probe | Preserve real probe/access cleanup and separate loop. A delegating observation at access construction/close may examine same-task release; an outer probe wrapper cannot supply the missing pre-Runner terminal-failure transition. |
| Timer seed | Existing `seed()` task owns timer originals and its factory; prove release inside that coroutine, then finish synchronous session-close SQL and dispose its outer engine. |
| Managed Guest/PTT turn or blocked attempt | Real runtime/container/Core graph owns shutdown; prove its complete phase before the existing main coroutine exits. Do not reuse activation/probe factories here. |
| Snapshot/consent/final readback | Short independent same-thread native owners; detach returned data and prove their own release before leaving each interval. |

The complete-turn failure fallback currently cancels every task in
`asyncio.all_tasks() - preexisting_tasks` (`test_installed_guest_ptt_offline.py`
around lines 1186–1222). A task census is useful evidence, not authority to cancel
every discovered owner. Before retaining this fallback, route cleanup through
actual runtime/media owners and their genuine task joins. A remaining task may
only be treated as a cancellable fixture-owned child when its ownership and
terminal-resource protocol are established. Unknown or unreleased owners enter
the unresolved prerequisite below; never cancel/gather them solely to make the
census empty. This is also required on an assertion's failure path.

## Preserve the existing retained-timer recovery exactly

The six persistent-cleanup cases in
`test_installed_guest_ptt_timer_isolation.py:312` must retain their sequence in
`exercise_and_recover_in_original_task`, not use a generic finalizer:

1. Inject native-close or source-release failure, preserving the actual primary
   (cleanup failure, read failure or cancellation) and original object identity.
2. Assert `cleanup_incomplete`, exact retained preflight/owner, no downstream
   container/access/factory/engine cleanup, Core lease still held, unchanged
   timer SQL/audits, no provider/disclosure/Edge activity, and original retry
   counts. Preserve the distinct native-close and source-release postconditions.
3. Permit the independent timer snapshot while the original remains retained.
   Repeated runtime stop must reject without extra native close attempts.
4. In the **same owning task's existing `finally`**, remove the injected fault,
   release/join the known cancellation helper, close the same original, then
   stop the same runtime and prove all final release/shutdown results. Preserve
   exact error identity, privacy, call-count and stop-idempotence assertions.

Only final unresolved cleanup is terminal failure. Do not permanently latch
failure at step 2, add early retries that invalidate call-count oracles, hide a
retained original after catching its error, or close it from an observer task.
If step 4 unexpectedly cannot prove release, the current `asyncio.run` call has
the same unresolved exit problem as the probe. Calling the test “failed” does
not itself solve it.

## Missing positive ownership is a real negative route

Retain migration 0024's singleton revision-zero `unavailable` row and absent
`intent.json`, `ready.json`, and closed ownership record. Run real startup
reconciliation: `ownership_reconciliation.py:126–141` returns no restoration
operation for unavailable SQL with no positive files. Assert that state after
startup and final readback; allow its legitimate private lock directory/file.
Do not fabricate positive enrollment, suppress reconciliation, synthesize a
closed fence, or import `issued_install`/family qualification to make PTT pass.
Guest-session consent remains the separately composed real SQL authority;
`execution_provenance="installed_intact"` is not evidence of enrolled ownership.

Preserve packaged resource bytes, all policy/currentness rechecks, separate
consent before credentials/client/HTTP, budget and SQL authority, actual SDK
MockTransport requests, one-turn audio/framing and final safety receipt/ACK,
timer/history isolation, EOF/startup-timeout regressions and network/subprocess
denial before effects. The fixed fixture clock and historical rehearsal never
attest current installed evidence or current wall-clock FX/price validity.

## Exact major prerequisite, not an implementation hidden in an adapter

Required capability: **a selected native-test worker can report terminal
unresolved custody without completing its resource-owning task or entering
automatic loop/task teardown, and an external owner can terminate that worker
under an explicit nonpassing process-result contract.** Existing object custody
is reusable, but that process/task/loop lifecycle is not supplied by it.

A complete separate design must settle all of these before implementation:

- Which selected phases run in an isolated worker; how real synchronous
  installed probe calls and each existing real `asyncio.run` reach the failure
  boundary on the same owning task, without generic Runner monkeypatching or
  substituting production storage/graph behavior.
- An explicit distinction between active work, expected same-task transient
  retention/recovery, proven release, and terminal unresolved custody. Who owns
  the still-running loop/task/executor/lease in the terminal state, including
  partially constructed factories and workers already stuck in actual shutdown.
- A content-free out-of-band failure/retention report, bounded supervisor wait,
  exact worker identity, termination responsibility and confirmed process-death
  result. Forced termination is **not** successful native cleanup or a passing
  PTT result. No following selector or phase may run in that worker.
- Cancellation/signals, async generators, default and SQL factory executors,
  native threads, child-task ownership and observer restoration. A normal
  `finally` must not restore patches or invoke teardown that abandons retained
  originals; a failed report must not fall through to ordinary Runner exit.
- Failure-injection evidence that a still-retained original cannot trigger
  foreign close, registry clearing, fake terminal fields, blanket pending-task
  cancellation or loop close; plus evidence that ordinary and recovered cases
  still perform real cleanup and normal `asyncio.run` return.

This identifies the prerequisite, not an approved proposal for its mechanism.
“Await forever until killed,” raising `SystemExit`, calling `os._exit`, a timeout
alone, and stopping `Runner.close` are not already-authorized implementations.
ROOT's bounded command supervision does not by itself define this in-process
failure transition. If the required safety contract is retained, this new
lifecycle capability is major and needs a separate exact design/decision. V2
does not relax the contract to obtain a smaller implementation.

## Evidence and handoff

No source edits, Python/import/static/test/native/Git execution, installed-state
access or network/hardware/provider actions were performed for this revision.
No rehearsal selector is newly cleared by it. Safe source-only work can refine
the local pieces; native fixture/failure-injection execution remains held until
the terminal-failure design is complete and independently reviewed. Installed
read-only permission, VPN/Reachy availability, current installed resource and
credential checks, and attended physical/provider consent remain separate
external gates; solving this harness would not discharge them.

SHA-256 pins read for this revision (paths relative to this worktree unless
absolute):

```text
3cdccb5e8ab851c8a92b08af1f12390ac3d8f2994a1e73a66eefa04bc1a85ee0  tests/integration/test_installed_guest_ptt_offline.py
97a759a0efb31500761145254d2749c6c61dde025f018c209ab032e527845cf3  tests/integration/test_installed_guest_ptt_timer_isolation.py
16c3f487830e53847588dbe22369cd21335d7724f2b841ee91bfee579097eb4c  apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py
820dd62834bb628d76ebec809a959cc70f97622a7a79c9ab26e0cfcf302d0752  apps/core/src/tuntun_core/bootstrap/container.py
6a0fb07c17dc1297c222b8e721dae92d2bb173c622d546642bab6e29bc6e8963  apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py
cbe3b60c4081544db6fa2c3095a1427b44e86948daa693109fc3bdcbc9f96687  apps/core/src/tuntun_core/adapters/sqlcipher/native_terminal.py
329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97  tests/fixtures/owner_lockout_custody.py
17f33038a19355005a14e558b9919acc3f9529a259861ff662f33c0466edeabc  tests/owner_lockout_support.py
3296d5614e1c4bad48a8f5d159aaf028075f6cba9a4ef1952c05d20eabb8779c  apps/core/src/tuntun_core/adapters/sqlcipher/ownership_reconciliation.py
739e0ecbb335cfec821a39f9e225583b5911bb6e3894ef93782005f852c54263  /Users/smishra9/.local/share/uv/python/cpython-3.12-macos-aarch64-none/lib/python3.12/asyncio/runners.py
```
