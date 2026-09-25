# Original transaction outcome contract — independent source review

2026-09-23. Scope: the bounded internal observation prerequisite only, not full
Search Status Task 3 or production implementation acceptance.

**Verdict: changes requested — one Important finding; no Critical or Minor findings.**

This review read the entire contract, transaction protocols, sync adapter,
async adapter through `__aexit__`, and accepted blueprint section 10. Evidence
is source inspection only. No imports, runtime, tests, SQL, network, Git writes,
or production/test edits were performed. The proposed API does not yet exist.

## Important I1 — define recovery after result-source release has begun

Contract references: `transaction-outcome-contract.md:74–83,127–128`.
Source references: `apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py:252–275,410–429`.

The contract requires both actual SQL close and owner/writer-lock/result-source
release before `exit_complete=True`. It additionally promises that a release
failure can recover through an existing owned retry. That promise is not true
for every release stage in the inspected adapter. `_release_terminal_ownership`
sets `_sync=None` and `_terminal_closed=True` before releasing ownership; after
writer-lock release it sets `_owns_lock=False` and `_task_owner=None`, then calls
`_release_result_sources_after_unlock`. If this final stage raises before all
four retention collections have been cleared, a later `aclose()` enters the
`sync is None` branch, but `_release_terminal_ownership` skips that stage because
it is nested under `if self._owns_lock`. The retry has also lost the original
task-ownership guard. Successful return from this retry therefore cannot prove
the promised complete release.

The new cache must not convert this successful no-op retry into
`exit_complete=True`; leaving it false forever would instead violate the
contract's stated recovery path. A failure at `_release_owner()` is a different
case: `_owns_lock` and `_task_owner` remain set, so that existing path can retry.
Testing only that earlier stage would miss the mismatch.

Required correction before implementation: specify an explicit bounded pending
result-source-release stage independent of `_owns_lock`, preserve the original
task's recovery authority until this stage completes, and allow same-owner
`aclose()` to finish that stage without re-releasing the writer lock or factory
owner. Publish the cached complete-exit snapshot only after all stages succeed.
Keep source-reference drops after writer-lock release as required by the current
ordering. This small recovery-bookkeeping change should be explicitly included
in the contract rather than described as an already-existing recovery path.
Alternatively narrow the advertised recovery guarantee and leave unsupported
failures unresolved, but that weakens the currently selected contract.

Add a source-release-stage failure case to matrix item 12: inject one failure
after SQL close and writer-lock release but before all source-retention clearing
completes; observe unchanged ID/state and exit false; require same-owner retry,
then exact completion without a second owner/lock release. Assert the retained
collections are actually cleared and a different task cannot perform that
pending recovery. These are future acceptance requirements, not executed proof.

Root's proposed amendment (reported during this review) adopts a bounded,
idempotent post-unlock result-release stage and retains original task ownership
until it succeeds. That is compatible with the inspected task-affinity and
source-retention rules: it extends the existing same-owner recovery guard over
pending cleanup, does not place a task in `TransactionOutcome`, and still drops
record/captured source references only after writer-lock release. Successful
completion must clear that temporary owner reference. Pre-effect failure
injection gives a concrete retry proof without pretending arbitrary partially
effective external callbacks are retry-safe. I1 remains open against the input
hash reviewed here until the amended text is inspected; no other concrete
finding was identified.

## Other audited decisions fit the bounded prerequisite

- **Commit ambiguity and rollback proof:** contract `55–64,110–111` correctly
  distinguishes a successful terminal operation from `_finished`, inactivity,
  close, row absence, or exception type. Sync `127–136` leaves `_finished` false
  after commit failure but sets it true even after rollback failure; sync
  `138–160` can subsequently roll back and close. Keeping a prior ambiguous
  commit unknown across those later calls is necessary and matches blueprint
  `904–907,929–934`. The transient unknown state can resolve on the same first
  successful terminal call using its captured prior active state; once that
  call fails, later successful calls must not resolve the original ambiguity.
- **Cancellation:** async `147–192` waits for the original worker and can raise
  cancellation after worker success or mask a worker failure with cancellation.
  Recording the outcome in the original sync UoW, and preserving that value
  after facade exit, fits both branches. Existing signal delivery at `390–403`
  remains independent; replacing that behavior is not authorized by this
  observation contract. Matrix `119–126` covers the key distinction.
- **Close ordering:** sync `79–86,138–169` distinguishes failed close from actual
  close and retains a retryable connection. Contract `65–68` fits that behavior.
  Async completion must remain false through factory-owner release, writer-lock
  release, and result-source release, even though `_terminal_closed` is already
  true at source `264`. That flag is not sufficient completion evidence.
- **Exact identity and bounded retention:** contract `33–51,74–84` binds one
  internally generated identity to the actual sync UoW, retains only the latest
  immutable content-free value, and caches before `_sync` clearance. This fits
  blueprint `873–895,904–907` without introducing an operation-history registry,
  task, connection, result, or callback into the observation. The existing
  quarantine policy is outside this new value's memory bound and remains intact.
- **Acknowledgement boundary:** the separate protocol at contract `38–44`
  preserves structural users of current `protocols.py:12–39`. As the contract
  states, the value is observation, not an authority token. Future bridge code
  must require the exact claimed source/identity, known terminal state and
  complete exit before one-shot acknowledgement; an unknown outcome with
  complete exit still requires blueprint `907`'s owned verification and cannot
  authorize retry from row absence. No bridge is implemented or approved here.
- **Existing behavior:** sync BEGIN retries (`69–77`), cleanup-error preservation
  (`138–181`), async deferred cancellation/cleanup error handling (`147–192,
  277–300,410–445`), and signal/result quarantine remain the governing behavior.
  The contract's state observation does not authorize new SQL retries, skipped
  cleanup, fabricated rollback, or acknowledgement before actual exit.

## Reviewed input hashes

SHA-256:

```text
ece2efc31fb03f50e2f709a1404e4377f75a3436d12fa604fe9a0b0eff7b0111  .superpowers/sdd/transaction-outcome-contract.md
4dd0c2102ae7330f5f3be5b109c554f4e24a7f400f294eda05b808b00e665db3  apps/core/src/tuntun_core/services/transactions/protocols.py
3fce834e8c7bc59244868482c0dac1d6ace38a5fa512dd1db02d7b5cc0e72f2b  apps/core/src/tuntun_core/adapters/sqlcipher/unit_of_work.py
a59eecb52a5d548ce048fea2185f806096b91ed5f6d7abf6bac6b3ab1e106da2  apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py
b5f415f9fedf9ba5ef679c3960484ee139447a752b7049b3f287a01d85bece10  .superpowers/sdd/search-status-task3-repository-blueprint.md
```

## Amended-contract disposition — I1 closed

2026-09-23. Re-read the complete amended contract; this follow-up assesses only
the correction to I1, not production implementation or runtime acceptance.

Amended contract SHA-256:
`7dcb23158a9af1b8988b2c9a4e5d2a3770290b873860a8c7e15b38e06ca7ed36`.

**Approve the amended bounded contract. No open review findings.** This
disposition supersedes the initial changes-requested verdict for the amended
hash only; the initial finding and original evidence remain above for traceability.

Amended `transaction-outcome-contract.md:81–88` now explicitly requires a bounded
post-unlock completion flag independent of `_owns_lock`, retention of the
original `_task_owner` until successful source release, same-task recovery,
and idempotent clearing only after SQL close and writer-lock release. It limits
owner-release retry to confirmed pre-effect failure and does not infer release
from an ambiguous callback failure. Thus it specifies the missing stage rather
than relying on the current adapter's skipped retry path. Lines `74–79,89–92`
continue to require actual complete release before `exit_complete=True`, preserve
state/identity, and remove sync/task retention after successful exit.

Matrix item 12 at `135–140` separately exercises post-lock source-release failure,
pending state, original task ownership, rejection of cross-task completion, and
repeat close after success. This addresses the acceptance gap identified in I1.
Implementation verification should observe actual retention clearing and avoid
a second lock/owner release as specified by the stage semantics; no such runtime
proof is claimed in this review.

The amendment is compatible with prior task-affinity and retention behavior:
only pending owned cleanup retains its original task; source references are
still released after the writer lock; the observation remains content-free and
bounded. No source or test changes were made for this follow-up.
