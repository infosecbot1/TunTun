# Home-PTT terminal protocol: adversarial source self-review

Decision: **not ready for implementation acceptance**. This is an explicitly
labeled author self-review, not the independent acceptance gate: this reviewer
also authored protocol `360889a6…`. ROOT acknowledged that distinction. Major
direction approval remains pending; no implementation or execution is authorized.

Scope is the exact proposed home-only protocol, the existing one-turn Guest/PTT
graph, and its six persistent timer-recovery cases. No production defect or
installed/home-play readiness is established here.

## Blocking specification gap

### P1 — The terminal hold is not yet specified to survive Python signal unwinding

Protocol lines 207–225 require a synchronous, non-returning hold that never
enters Runner shutdown. Lines 319–322 allow unexpected worker signals to produce
an abnormal nonpassing result, but nonpassing alone does not preserve that
stronger ownership requirement.

The pinned real CPython 3.12 `asyncio/runners.py:150–157` cancels the main task on
the first SIGINT and **raises `KeyboardInterrupt` on the next SIGINT**. That
Python exception can interrupt the terminal descriptor wait and unwind the
owning coroutine; `Runner.__exit__` then calls `close`, cancels/drains tasks and
closes the loop (`runners.py:62–81`). A synchronous wait and a guardian deadline
do not by themselves prevent this. The normal cancellation path must remain
real; blanket suppression throughout the test is not an acceptable repair.

Before implementation, specify the exact terminal-state signal/exception policy
and hold descriptor ownership. It must prevent first/repeated SIGINT, an
interrupted/failed wait, and a failed terminal write from escaping the held
owner stack. The hold must not compete with the watchdog, which is already the
sole G→W reader. Define what happens if protection cannot be established before
entering the wait; do not merely catch an error outside the phase or patch
Runner. The solution may terminate abnormally without fabricated release, but
must not run the prohibited retained-owner teardown first.

Required qualification: real `asyncio.run`, a genuinely retained selected
original, first/repeated SIGINT after terminal entry, failed report, and wait
failure. External sentinels must establish no owner-task completion, Runner
shutdown, observer restoration or later native opening before confirmed process
termination. This must also exercise the report-failure path where G never
receives `terminal_unresolved` and contains W by its independent deadline.

## Required exactness before an implementation plan is accepted

### A1 — Complete the selected owner-to-gate map, not a universal task framework

The two proposed pre-entry guards (`AsyncUnitOfWork.__aenter__` and factory
`run_exclusive_sync`) are appropriate but are not an inventory of every selected
native lifetime. For example, real container startup performs raw
`engine.connect()` schema reads at `bootstrap/container.py:4245–4264`; those
intervals do not enter either guard. V2 requires their observation, but the
protocol does not identify the concrete before-allocation/after-cleanup gate
for each interval or establish which task owns it. This is a specification
coverage gap, not a claim that a raw-SQL child escape has been observed.

For the first `guest-empty` selector, provide a short source-anchored table for
setup/shared seed, activation, separate installed probe, timer seed, managed
turn/startup, independent readbacks and teardown. For each: actual calling
task/thread, exact selected engine/factory/original/native/Core identities,
partial-construction capture, genuine cleanup owner, and the last same-owner
gate before exit. Cover raw startup reads and started offline-ASR/media tasks;
do not substitute an unstarted owner-console model. Associate originals with
their entered `_task_owner`, never their constructor or native submission task.

In particular, `AsyncUnitOfWork._terminal_call:165` creates a real helper task
which only submits/drains the executor operation. The original owner was bound
by `__aenter__:330`; holding the helper merely because the native operation
failed would prevent the original owner's permitted recovery. Publisher
invocations have a separate owner and quarantine path at lines 693–761. The
implementation contract must make those distinctions explicit.

For the task wrapper, specify registration before any guarded native entry,
task-construction failure, cancellation before the wrapper's first step, and
exceptional completion. Preserve one genuine task, context/name/result and exact
cancellation; do not claim an unstarted coroutine's `finally` ran. Direct-Task
fallback denial before selected SQL entry remains an honest containment case,
not coverage of production fallback success. Any legitimate selected fallback
requiring SQL is the already-declared review checkpoint, not a global Task patch.

### A2 — Specify case-local evidence transitions and deadline origins

The frame schema is bounded and useful, but the accepting state machine is not
yet exact. Specify required phases/observation checkpoints for each allowlisted
case, permitted repeats/nesting, unique monotonically assigned phase IDs,
parent-open checks, exactly-once release, and the required relation between
`pytest_finished.phases` and the observed phase graph. A legal-schema trace with
all three pytest stages passed, zero phases and exit zero must not pass merely
because its set of observed unreleased phases is empty. Likewise, a skipped
observation hook must fail; zero counts cannot prove an unobserved resource did
not exist. Source digests and true in-worker release checks remain necessary;
pipe frames are not independent proof of SQL cleanup.

Define absolute monotonic deadline origins and cleanup budget reservation:
15-second arm, 150-second armed case including teardown, 1-second normal
watchdog join, 5-second kill/reap, D's **whole** 175 seconds and ROOT's separate
180 seconds must not become sequential unbounded extensions. The monitored
512-MiB/2-MiB/128-KiB limits remain thresholds with overshoot, not hard quotas.
Protocol overflow/report failure must not force the final evidence write to
violate its own bound or be mistaken for complete evidence. Missing final status
or reap acknowledgement remains incomplete, even if the process probably died.

## Preservation and qualification requirements

### Six timer cases: direction correct; preserve these exact oracles

The protocol correctly postpones terminal failure until same-task recovery is
exhausted. Preserve the full cross-product of `native_close`/`source_release`
with cleanup failure/read failure/cancellation (`timer_isolation.py:309–314`):

- Same original and actual owning task; one factory creation/read, exactly two
  injected native/source failures, one owner close attempt before recovery.
- Exact cancellation identity or existing sanitized `PermissionError`, with
  privacy assertions and incomplete rolled-back transaction outcome intact.
- Distinct retention: native-close retains live sync/lock/factory owner;
  source-release has released those but still retains original task authority.
- Core lease held, no downstream container/access/factory/engine cleanup and no
  provider/disclosure/Edge work; repeated stop rejects without extra retries.
- Independent snapshot releases only its own native interval while the parent
  original remains retained; SQL/audit state stays unchanged.
- Existing owner-task `finally` removes the fault, releases/joins only the known
  cancellation helper, closes that original, then stops the runtime. Preserve
  final factory shutdown, complete outcomes, task absence and stop idempotence.

These are requirements from the actual body at lines 494–626, not new evidence
that the six cases ran. The terminal guard must not latch on their intermediate
retention, submit recovery from another task, add retries, or “repair” counts.
If final recovery fails, stop on the same owning task before its real Runner
exits. Keep the separate missing-positive-ownership/unavailable-row route and
all private-layout, authority/currentness, Guest/PTT, audio/receipt and budget
oracles from V2.

### Parent/guardian death and reap: distinctions are sound, unqualified

No additional supervisor layer is justified by this review. Preserve the
proposed D/G/W split and actual handle/fork-PID authority. Its result distinctions
are appropriate: W is confirmed reaped only by G's real `waitpid`; D observing
G's death and killing its still-owned group does **not** confirm W reap. D death
does not manufacture a D-observed G reap. Group signalling must precede any
reaping/polling that releases the leader identity, and no signal follows a
successful child reap.

Required real-process qualification includes D/G loss before arm, during a
held owner, and around W exit/reap/status-write boundaries; malformed/closed/full
channels; kill failure; delayed reap; and watchdog failure/join outcomes. A dead
watchdog thread being joinable is not alone proof it completed its normal stop
protocol. The watchdog's scheduling/GIL limitation and simultaneous-supervisor
loss remain explicit containment uncertainty, not cleanup success. Preserve
the exact private run directory and all DB/WAL/SHM/log/status artifacts on every
path; no automatic deletion or installed-state inspection is justified.

## Checkpoint and exact pins

The smallest next step is to amend this one home-only specification to resolve
the terminal-signal blocker and make A1/A2 concrete, then obtain the pending
major approval and a **different author's** exact review. The existing six-file
ceiling and first positive `[empty]` selector remain a sensible scope ceiling,
not evidence that implementation will fit or work. No general lifecycle
framework, owner-console work, unsafe legacy native RED or installed action is
needed for this design checkpoint.

Fresh read-only SHA-256 checks for this review:

```text
360889a658b7d2ff1b3295284d8937e622efbd5217282712d6a62755d60d8d00  .superpowers/sdd/home-ptt-isolated-worker-terminal-protocol-design.md
24cc5ce91ca6034463108ed748566f67c004daa4b3fd9017c58140ed71ad549b  .superpowers/sdd/home-ptt-harness-repair-design-v2.md
6a0fb07c17dc1297c222b8e721dae92d2bb173c622d546642bab6e29bc6e8963  apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py
97a759a0efb31500761145254d2749c6c61dde025f018c209ab032e527845cf3  tests/integration/test_installed_guest_ptt_timer_isolation.py
3cdccb5e8ab851c8a92b08af1f12390ac3d8f2994a1e73a66eefa04bc1a85ee0  tests/integration/test_installed_guest_ptt_offline.py
820dd62834bb628d76ebec809a959cc70f97622a7a79c9ab26e0cfcf302d0752  apps/core/src/tuntun_core/bootstrap/container.py
16c3f487830e53847588dbe22369cd21335d7724f2b841ee91bfee579097eb4c  apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py
739e0ecbb335cfec821a39f9e225583b5911bb6e3894ef93782005f852c54263  CPython 3.12 asyncio/runners.py
```

Interpreter source path:
`/Users/smishra9/.local/share/uv/python/cpython-3.12-macos-aarch64-none/lib/python3.12/asyncio/runners.py`.
Only shell source reads/read-only hashes and this Markdown patch were performed.
No source change, Python/import/static/native/test/Git/network/installed action.
