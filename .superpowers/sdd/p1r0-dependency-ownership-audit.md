# P1R0 verification dependency ownership audit

2026-09-20. Source-only audit of the current dirty worktree at HEAD
`f779ee813929fdcf142d4adc681d2704c83f3a09`, following
`p1r0-verifier-loop-boundary-audit.md`. No code/test edits, test execution,
real database access, secrets, providers, hardware, or release ceremony.
Line references below identify the inspected working-tree source, including the
existing family-consent repair. Dynamic reproduction is separate root-agent work.

## Concrete evidence dependency graph

`ReleaseCeremonyComposition.release_verification_dependencies`
(`scripts/release_ceremony_composition.py:673`) creates a fresh graph on each
call. Its runtime-bearing members are separate runtimes/factories even when they
refer to the same configured database. Construction appends runtimes and verifiers
to the composition for later shutdown; it does not bind their factories to an
event loop yet.

| Dependency | Construction and gate use | Owner and repeated reads |
| --- | --- | --- |
| `AcceptanceEvidenceVerifier` | Composition:687; `release_evidence_gate.py:215` | Synchronous signature verification over a frozen registry/time (`acceptance_evidence_signing.py:106`). No Runner, SQL factory, or close method. Candidate hashes, paths, roots, measurements digest and qualification digest are value/configuration inputs, not additional async runtimes. |
| `PersistedLatencyDeviationReceiptVerifier` | Composition:478 and :693; gate:239; `verify_soak_evidence.py:145` | Own retained, lazily created Runner (`approve_latency_deviation.py:230`). `verify_owner` explicitly rejects an active event loop (:257). For each required latency deviation, a fresh UOW reopens proposal, claim, receipt and consumed-auth chain (:294). A valid bundle has three runs and can invoke it for multiple over-limit runs (`verify_soak_evidence.py:251`, :291). No successful-authority cache. |
| `PersistedReleaseActionReceiptVerifier`, action `release.family_stage.review` | Composition:557, :862 and :696; gate:258 | Own retained Runner (`release_action_approval.py:264`). Synchronous `verify_owner` explicitly rejects an active loop (:176). `record_family_stage.py:721` reopens one adult-only review or two reviews when children are enrolled (:632); each fresh UOW reopens the full authority chain (`release_action_approval.py:281`). No successful-authority cache. |
| `_PersistedFamilyConsentReceiptVerifier` | Composition:570 and :699; gate:266 | Own retained Runner, no async verification API (composition:168). Rejects an active loop before constructing a coroutine (:193). For each child, runs two fresh `ConsentService.require_current` transactions on the same Runner, at stage start and current verification time (:214-233); all children and subsequent verification calls share this Runner. `record_family_stage.py:1031` loops over children. |

The gate is wholly synchronous and sequential: input/security validation,
acceptance, soak, family, then result construction
(`scripts/release_evidence_gate.py:158`, :199, :215, :239, :258, :292).
It owns no resource closure. Trial verification rejects malformed/local evidence
before persisted authorization; reviews precede consent reads
(`record_family_stage.py:721-739`). With all production dependencies installed,
latency may reject first when a deviation is required; otherwise family-review
authorization rejects before child consent is reached. An isolated family-consent
reproduction with substitute review dependencies does not alone demonstrate the
full production dependency graph.

`ConsentService.require_current` opens and rolls back a fresh UOW
(`apps/core/src/tuntun_core/services/identity/consent.py:361`). It reads the current
subject, current latest receipt, HMAC and current guardian/generation (:379-451).
The family verifier also requires equal start/current receipts and exact receipt,
subject, guardian, purpose, policy and expiry (composition:236-255). Preserve both
reads for every child and every verification pass. Do not replace these reads with
cached success or historical-only lookup.

## Loop and thread constraints actually visible in source

`AsyncUnitOfWorkFactory` constructs a private one-thread storage executor
(`apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py:448-476`).
The factory binds permanently to the first running loop used by `__call__`,
`run_exclusive_sync`, or `aclose` (:563-571, :582, :600, :653).
Even an already-closed factory checks loop identity before its closed fast path.
Transactions also require their owning asyncio task (:202-208); executor storage
operations remain separate from the thread running a verifier's Runner.
SQLCipher uses `NullPool` (`adapters/sqlcipher/engine.py:14`) and
`check_same_thread=False` (`adapters/sqlcipher/connection.py:484`); neither removes
factory loop/task ownership.

The release verifiers do not record or enforce a permanent OS thread ID, nor do
they serialize concurrent `Runner.run`/`close` calls. The demonstrated source
contract is one retained loop and synchronous entry outside another running loop,
not proof that arbitrary thread migration or concurrent access is safe. Existing
tests include sequential sync verification followed by async close using a thread
bridge (`tests/acceptance/test_release_action_approval.py:269`); this audit did not
run that test, and it is not a cancellation/concurrency proof. A repair should
choose explicit serialized ownership; keeping Runner creation/use/close on one
owned worker avoids making cross-thread Runner migration a new assumption.

## Existing close paths and risks

`ReleaseCeremonyComposition.close` requires a synchronous caller, pops verifiers
in reverse construction order and calls `close`; only afterward does a new
`asyncio.run` loop drain `_runtimes` (composition:366-384).

- Family consent closes the complete runtime on its own retained Runner before
  closing that Runner (composition:257-281). An unused verifier creates a Runner
  for orderly shutdown. Repeated close is a no-op; verification after close denies.
- Latency and general release-action verifiers close their factories on their own
  retained Runner, then close it (`approve_latency_deviation.py:197-245`;
  `release_action_approval.py:231-279`). Engine disposal is left to the composition's
  later runtime pass. Their `aclose` methods use bare `asyncio.to_thread` whenever
  a Runner exists, so they are not non-abandoning cleanup primitives.
- `_ReleaseRuntime.aclose` suppresses the specific wrong-loop factory exception,
  disposes the engine, and sets `runtime.closed` (composition:154-165). For a
  factory already closed on its proper Runner, the later wrong-loop exception is
  just redundant closure. For a factory still open and bound elsewhere, it skips
  factory shutdown. `runtime.closed` therefore does not prove `factory._closed`
  or executor shutdown.
- Composition stops draining when a verifier close raises; that verifier has
  already been popped. Latency/general verifier `_close_dependencies` sets its
  closed flag before awaiting factory closure, and `_close_runner` only reaches
  `runner.close()` if that await succeeds. These are source-observed failure-path
  limitations; no injected cleanup-failure scenario was executed in this audit.

Existing family SQLCipher tests exercise reuse, mutation after success,
idempotent/unused close, disposal after factory shutdown, closed owner loop, and
active-loop rejection (`tests/integration/storage/test_family_consent_release_runtime.py:256`,
:291, :407, :449, :469). Their source does not cover a gate worker cancelled while
using the Runner. Preserve these existing invariants in the repair.

## Async approval runtime ownership

`_cmd_approve` constructs dependencies and approval service synchronously, calls
`asyncio.run(approve_p1r0(...))`, then closes the composition in outer `finally`
(`scripts/approve_p1r0.py:325-363`). Inside that async function, the synchronous
gate runs at :185; only its success permits the owner action at :214.

`p1r0_approval_service` creates two additional, distinct runtimes
(composition:616-637):

1. `_ProductionReleaseActionFlow` executes P1R0 directly on the caller's approval
   loop (:1193-1202). Its factory first binds at :1222. It issues/stages the local
   proposal, starts/verifies passkey authentication and consumes the action on that
   same loop (:1222-1309). The flow has no `aclose` and no `finally` closing this
   runtime. The later composition runtime sweep is on a different loop. In source,
   this makes an open, used flow factory take the suppression path above. Actual
   resource retention consequences have not been measured here.
2. A separate `PersistedReleaseActionReceiptVerifier` handles persisted P1R0
   receipt reopening. Its async `verify` runs `_run_verify_on_runner` via bare
   `asyncio.to_thread` (`release_action_approval.py:199-229`) and retains its Runner
   between calls. Success reopens three times: service `approve` (:139), explicit
   pre-sign check (:234), then signed-envelope `verify_p1r0` (:262;
   `scripts/verify_p1r0.py:243`). Closing this runtime must wait for any submitted
   receipt worker operation too, not merely the newly repaired evidence gate.

The receipt bridge and flow-runtime cleanup gaps pre-exist this audit. They must
be either addressed in the reviewed lifecycle scope or called out explicitly as
remaining limitations; a new gate worker alone cannot establish complete P1R0
cancellation/cleanup safety. Never close the entire composition from the gate
worker: it also contains these approval resources with different owners.

## Existing non-abandoning patterns

The closest storage-local examples are `AsyncUnitOfWork._terminal_call` (:147),
`AsyncUnitOfWorkFactory.run_exclusive_sync` (:600), and factory `aclose` (:653),
all in `async_unit_of_work.py`. They retain a task/future, repeatedly shield until
done, record cancellation instead of abandoning the operation, retrieve its
terminal outcome, then re-raise cancellation. The exclusive operation releases
its lock only after terminal completion. These are examples, not a general
ready-made thread/Runner lifetime abstraction.

`BoundedIdentityWorker.run` (`adapters/identity/worker.py:30`) instead propagates
cancellation while work can continue and installs a late-result cleanup callback;
its separate synchronous `shutdown` joins the executor (:57). It is not a drop-in
non-abandoning await helper. Neither bare `to_thread` nor one `shield` await alone
provides the required caller lifetime. Do not rely on eventual CLI loop/executor
teardown as the ownership contract of an independently callable async function.

## Narrow coherent repair choices

These are source-informed designs, not implemented or dynamically validated.

**Preserve the async entry point:** give the entire synchronous evidence graph a
single explicitly owned serial worker boundary. Its jobs must include complete
verification and orderly closure, with Runner operations confined to the chosen
owner. Construct/adopt only unbound dependencies or reject incompatible prior
ownership; retained dependencies must keep the same owner for later fresh reads.
Do not concurrently share a graph between approvals. Drain submitted work and its
closure despite repeated caller cancellation, then propagate cancellation before
any owner action or signing. Closing only the evidence-owned resources requires
explicit ownership in composition; the current untyped aggregate lists are not a
safe implicit resource group. The separate async approval flow must close on its
own loop before that loop exits, and its receipt bridge needs the same no-abandon
guarantee if full P1R0 lifecycle safety is in scope.

**Use a synchronous outer orchestrator:** always verify the raw evidence with
synchronous dependencies before entering a private async approval phase. This
avoids a new gate worker and preserves verifier ownership on the orchestration
thread. It changes the existing async `approve_p1r0` API and callers, and still
needs correct owner-loop closure for the async flow and cancellation handling for
the existing async receipt bridge. A CLI-only precheck that leaves the async
function's direct synchronous gate unchanged does not fix the API. A public
caller-supplied `VerifiedEvidenceSet` bypass is not an acceptable substitute.

A fully async gate with async latency, review and consent protocols plus consistent
async lifecycle ownership is coherent but touches the whole transitive graph. It
is broader than this boundary repair; merely adding an async family-consent
method leaves latency and review failures intact.

## Required lifecycle and authorization proof

- Every persisted read and factory close stays on the factory's original loop;
  no `_loop` resets, discarded/recreated per-call Runners, or successful-authority
  caching. No overlapping Runner run/close, and a declared thread-owner policy.
- Full gate success over the exact raw evidence precedes proposal creation,
  passkey use, action consumption and signing. Denial, gate exception or observed
  cancellation cannot advance to those operations, including cancellation that
  races successful worker completion.
- On success, denial, exception and repeated cancellation, every admitted worker
  reaches terminal completion before its Runner/factory/engine is closed or
  released. Retrieve worker errors even when cancellation is the public outcome.
  Cleanup failures remain visible and must not prevent attempting remaining owned
  cleanup or turn a denial into success.
- Factories close before their engines are disposed and before owning loops
  close. Check factory closure, no active transaction owner, executor completion
  and Runner/loop closure, not just `runtime.closed`. Unused resources close too.
- Synthetic SQLCipher regressions should cover adult-only review, required latency
  deviations, several children and repeated verification, persisted mutation after
  success, and cancellation before submission/during a held read/during closure.
  Include repeated cancellation and worker/cleanup failure. Capture owner loop and
  thread identities plus ordering markers; assert no owner action/signature after
  failed or cancelled evidence verification. Use real composition ownership in
  at least the relevant lifecycle tests, not only synchronous fake verifiers.
