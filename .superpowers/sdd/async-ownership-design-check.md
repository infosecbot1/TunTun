# Async ownership design check

2026-09-20. Bounded source inspection of the two ownership/caller audits and the
relevant gate, composition, receipt bridge, approval flow and factory code. No
production edits, tests, real database access, secrets, network, providers,
hardware or git mutations.

## Recommended smallest coherent interface

Keep `verify_evidence_set` and `VerificationDependencies` synchronous. Keep the
public approval, assembly and publication entry points async. Introduce:

- `composition.async_release_verification_dependencies(...)` returning an
  `AsyncEvidenceVerification` owner, with construction permitted to be async.
- `verify_evidence_set_async(paths, schemas, registry, version, commit, now,
  dependencies)` accepting that owner and submitting the **whole existing raw
  evidence gate** to its serial worker. No caller-supplied verified-result path.
- Owner `aclose()` and synchronous `close()` for composition lifecycle. Closing
  admits no further verification, drains already-admitted work, closes its owned
  subgroup on the worker, and joins the worker. Concurrent closes observe the
  same terminal close operation, including its failure.

Construct a separate internal composition subgroup entirely on the evidence
worker, then call its existing synchronous dependency builder there. Register
only the async owner in the outer composition; subgroup verifiers and runtimes
must never also enter the outer composition's aggregate lists. This gives the
worker a concrete cleanup target and handles partially completed construction.
If initialization fails, clean the partially built subgroup on that worker before
surfacing the failure. Do not close the entire outer composition on this worker:
its approval-flow runtime belongs to the caller's async loop.

The default assembly/publication resolver should select the async helper;
injected sync/awaitable evidence callables retain their existing test/library
contract. P1R0 should explicitly await the helper. Default publication composition
must construct the real dependency owner and a real persisted P1R0 receipt
verifier/service, and close its composition in `finally`.

### Plain dependencies passed to an async entry point

Explicitly reject plain `VerificationDependencies` at the new async helper.
This preserves the async function shape but tightens its dependency contract;
document it and update production callers and relevant tests. An async caller
with a custom injected gate still retains that separate extension point.

Transparent adoption is not a small compatibility shim. It needs atomic claims
on every member, proof factories and Runners are unbound, rejection of partial
ownership, and transfer out of the original composition's cleanup lists. A
Runner being absent does not prove its factory was never used directly. Never
reset `_loop`, move an existing Runner, or add a one-off worker per invocation.
If full source compatibility for direct calls with already-created plain
dependencies is a hard requirement, that is the only unresolved design choice;
it requires a larger ownership-transfer API. No such requirement was established
by this bounded inspection.

## Shared worker and retained receipt Runner

Use one internal serial-worker primitive, reused by the evidence owner and the
persisted release-action receipt bridge. A practical minimal surface is sync
`call(fn, ...)`, async `acall(fn, ...)`, and sync/async terminal close with a
worker-owned cleanup callback. The state machine is `OPEN -> CLOSING -> CLOSED`
(plus recorded terminal failure), protected by a threading lock around admission
and close scheduling. One worker thread runs admitted operations in order.

For the persisted receipt verifier, both `verify_owner` and async `verify` submit
to this same worker from the first invocation. Only its worker creates, runs or
closes the retained `asyncio.Runner`. Retain the active-loop rejection on the
synchronous facade. Thus existing synchronous lower CLI contracts still work,
and later async use/close never migrates a previously created Runner. Fresh UOW
reads remain unchanged on every verification. Do not cache successful authority.

An evidence worker may synchronously call a receipt verifier with its own worker;
this is safe serialization provided cleanup never calls back into the enclosing
worker. Family consent and latency Runners that remain locally synchronous stay
on the evidence worker for that subgroup's entire lifetime. Standalone lower
CLI composition stays synchronous. Detect/reject same-worker blocking reentry
instead of deadlocking.

## Cancellation and concurrency traps

1. Store each submitted future/task strongly. Repeatedly shield until terminal
   completion, remembering caller cancellation. Retrieve the terminal result or
   exception even when cancellation will be the public outcome. One shield or
   bare `to_thread` is insufficient. Do not cancel the underlying concurrent
   future when an asyncio wrapper is cancelled.
2. Check for already-pending caller cancellation before admission; after draining
   check cancellation again before returning evidence success. Cancellation that
   races successful completion must not permit proposal creation, passkey use,
   consumption or signing. Apply equivalent guarantees to receipt verification
   and shutdown. Keep temporary evidence files alive until the await drains.
3. Closing needs one shared, strongly held close operation. Mark `CLOSING` before
   queuing cleanup, and queue it after all admitted jobs under the same lock.
   Repeated cancellation while awaiting close must neither release ownership nor
   schedule duplicate closure. Shutdown/join must finish before close returns.
4. A single worker prevents overlapping Runner use, but it does not alone prevent
   two concurrent approvals from sharing one dependency owner. Reject overlapping
   evidence-verification requests explicitly if exclusive per-approval ownership
   is the selected contract. Do not silently queue a cancelled request into later
   authority-bearing work.
5. On cancellation, drain the admitted job before closing its group. The async
   caller's `finally` must then await owned cleanup before exiting its loop. An
   independently callable helper's guarantee is only as broad as the owner it
   holds: specify whether cancellation closes the group or the caller must use
   its context/finally. Production callers must establish that lifetime directly.
6. Cleanup must attempt every owned resource despite individual failures, retain
   errors, and never turn denial into success. If cancellation and cleanup failure
   coincide, preserve cancellation as the public control-flow outcome while
   attaching/reporting cleanup failure; do not silently discard the failure.

## Composition owner-loop cleanup

Add composition `aclose()` and invoke it inside the approval/assembly/publication
coroutine, before their `asyncio.run` exits. It drains async evidence owners and
receipt workers through their own close APIs, then closes caller-loop flow
runtimes on that same loop. Synchronous `close()` remains for lower CLIs and
unused resources, and should be harmless after successful async closure.

Remove `_ReleaseRuntime.aclose`'s wrong-loop suppression. Factory shutdown must
succeed before engine disposal and before `runtime.closed` becomes true. A
wrong-loop error must remain visible and must not dispose an engine still used
by an open factory. Verifier-owned factories should have their complete runtime
closed on the retained owner loop, or hand composition an explicit record that
factory shutdown succeeded before engine-only disposal. Do not call factory
`aclose()` again from another loop even if it is already closed: `_require_loop`
runs before the factory's closed fast path.

Keep runtime ownership explicit: subgroup-owned, receipt-worker-owned, caller-
loop-owned, or unused. Do not infer it from construction thread alone. A runtime
already bound to another live loop must be rejected or closed by its recorded
owner; the outer sweep cannot rescue it using a fresh `asyncio.run`.

Runner closure belongs in `finally` even when dependency shutdown raises, with
both failures retained. Do not set a success-like closed flag before factory
shutdown. Attempt remaining independent resources, while reporting incomplete
factory cleanup honestly. Flow runtime cleanup may be enforced in the one-shot
flow's async `finally` as additional protection, but composition `aclose()` is
still needed for unused flow runtimes and construction/early-gate failures.

## Blocking concern

No architectural blocker to the explicit async owner design. The material
compatibility decision is intentional rejection of plain/pre-bound dependencies
at the new async default gate. The implementation must also make an explicit
choice about cancellation plus cleanup-error reporting; neither is solved by a
thread pool alone.
