# Current-authority observation producer: design options

Date: 2026-09-21. Bounded design analysis; no implementation or policy change.
Baseline: the existing live-provenance, effect-contract, and observation-test maps.
This note deliberately does not repeat their inventories or decide household binding.

## Recommendation and alternatives

1. **Shared current-token observation store with hooks at existing event owners
   (recommended).** One process-local store is bound to the actual authority object.
   It stores one current immutable snapshot and bounded operation scope handles.
   Authority construction/close supplies authority evidence; the central component
   reconciler supplies issuance and validated acceptance; the worker registers global
   operation identities and optionally records accounting completion separately.
   This covers immediate, adopted, retry, and startup observations without database
   schema changes or duplicate ACK ownership.
2. **Supervisor/worker-only aggregation.** Fewer central changes, but two ACK event
   owners, a startup special case, loss of immediate receipt metadata unless added
   separately, and risk of publishing adopted acceptance only after durable commit.
   Viable but more branches to keep correct; do not infer issuance from task creation.
3. **Read-time reconstruction from jobs and finish registry.** Reject: no startup
   close timestamp, discarded immediate ACKs, evictable finish registry, old-process
   recovery jobs, and no global per-component timeline. It cannot meet the task.

## Concrete internal model

Use frozen dataclasses (names are suggestions, not public DTO changes):

- `AuthorityToken`: the exact `PrivacyAuthorityObservation`, plus store ownership
  by one authority instance. Object ownership must not be replaced by UUID equality.
- `EventStamp`: increasing process-local sequence, optional aware UTC observation
  time, optional native-domain monotonic time, and optional sanitized clock fault.
- `AuthorityEvidence`: token, origin (`initial_closed`, `activation_close`, or
  `observed_open`), stamp, optional native close tick and tick-failure code. An initial
  closed observation is explicitly not a prior activation or historical revocation.
- `OperationHandle`: captured token, bounded opaque handle identity, operation
  origin (`activation`, `startup_recovery`, `periodic_recovery`), and exact job/sweep
  ID. Component request identity remains the existing exact request dataclass.
- `ComponentEvidence`: component name, request identity, first issuance stamp,
  first centrally validated acceptance stamp, downstream receipt ID, and evidence
  origin. Never add a physical-verification field populated by ACKs.
- `CurrentPrivacyObservation`: authority evidence, ordered bounded component
  evidence, timeline fault flag, last accepted event stamp, and optional separate
  global-accounting-complete stamp. Public projection is a separate function.

Retain only current-token evidence. Retries keep first valid issuance/acceptance for
the selected operation, not a growing history. If aggregation across operations is
needed, retain a winning *pair* of issuance and acceptance from the same request;
never combine one attempt's stop time with a different attempt's receipt. Bound
registered handles and release them on token replacement/terminal attempts. A late
callback carries its already captured handle; lookup of the current token at callback
time must never rebind old work to new authority.

## Placement and ownership

### Authority and startup

`PrivacyAuthorityStore.__init__` creates the native CLOSED generation-1 word.
Composition currently obtains it from the reconciliation boundary before constructing
the shared reconciler/worker/supervisor (`container.py:2993-3037`). A store attached
there can record only **first observed CLOSED**, not native construction time. If
the product needs a construction observation, create/inject the observer alongside
the authority and notify directly after native initialization; do not backdate a
later composition sample. No sweep success supplies the missing construction time.

Prefer an optional nonthrowing observer on the actual authority for close/open
events, with initialization support, because it covers all direct authority calls.
The observation callback runs after the native CAS, never before it. If layering
requires keeping authority clock-free, the observer owns the injected wall clock.
It must do no I/O, await, external callbacks, or blocking locks; clock/observation
failure cannot alter the authority decision or activation result.

At minimum, a supervisor hook belongs immediately after `close_and_capture()` and
before `closed_monotonic is None` or any later monotonic early return
(`supervisor.py:139-159`). A supervisor-only hook must be documented as incomplete
for direct closes. Do not run both hooks as independent close producers.

The post-CAS error path in `authority_store.py:205-220` loads the native word after
the exception. This is evidence of the resulting CLOSED token, not proof of an
exact wall-clock CAS instant. Preserve the closed generation even with missing tick.
When a current token cannot be verified, discard the timeline rather than attach
the failure to an unrelated generation. Native exhaustion may repeat a raw token;
do not claim each repeated close is a new generation or overwrite its original
authority evidence. A stale callback remains unable to replace the current snapshot.

### Component requests and acknowledgements

In `PrivacyComponentReconciler.reconcile`, acquire a registered exact operation
handle, record issuance immediately before invoking the selected async port, and
record acceptance only after `require_component_receipt_matches_request` returns
(`component_reconciliation.py:248-260`). Issuance means the runtime invoked the
adapter, not proof of network delivery. Record nothing on generic/wrong-generation/
incomplete-Reachy results. Observer faults must not convert a valid ACK into failure.

This central completion executes once in the underlying task whether the supervisor
collects immediately or the worker later adopts it. No second ACK publication on
durable `mark_component` is needed. Cancellation before port invocation publishes
no issuance; cancellation after invocation can retain issuance without acceptance.

Supervisor registers the exact deterministic activation job ID for the captured
close token before launching components. Worker retry of that job may reuse the
existing current-process registration; loading an old SQL job must never create
current authority provenance merely because its generation or ID happens to match.

Global sweeps use `receipt.receipt_id` as the component `job_id`, not the activation's
deterministic job ID (`worker.py:919-933`). Register their exact handle when the worker
creates/reuses its `(source, epoch, generation, raw_word)` attempt and before starting
operations. Current scope is checked at each evidence publication and again at read.
Adopted global Reachy tasks retain the original handle through retries. Do not
unregister their scope merely because the waiter timed out while the task remains
alive. Token replacement makes their eventual completion inert.

Each validated current-scope ACK is legitimate component acceptance even when a
different component/accounting operation fails. The all-work event, if retained,
belongs only after the existing final `require_current(scope)` and successful batch
validation (`worker.py:996-1011`). It never implies physical verification. Old job
transport/budget work may use a current reconciliation scope for safety while its
component identity remains historical; that distinction must remain explicit.

### Reopen, reclose, and reading

On successful reopen, retire the closed snapshot. A reader samples authority token,
copies the immutable matching snapshot, then samples authority again; mismatch
returns unavailable/retries within a small bounded limit. It must not mutate the
source or recover state from SQL. Publication requires the handle's exact closed
token to equal current authority and the store's current token. Reclose replaces
the snapshot and clears component evidence before accepting new work. Object-bound
ownership defeats replacement-authority ABA even with reused process epoch.

## Clock semantics and the hard limitation

Use the injected wall clock, native authority monotonic domain where available, and
sequence ordering. UTC stamps mean **when this process observed the event**. A
post-CAS wall sample cannot prove the exact UTC instant of the CAS; a request stamp
cannot prove remote dispatch; an ACK stamp cannot prove physical completion.

Reject naive/non-datetime/nonfinite clock values. If a later wall sample precedes an
earlier accepted event, retain truthful internal event order and mark its wall
timeline unavailable. Do not clamp to the prior wall value, borrow `created_at`,
or use GET time. Previously valid authority evidence can remain available; later
positive stages whose required timestamp is unavailable must not be fabricated.
Do not silently derive absolute UTC from monotonic offset: that is a different,
estimated-clock contract. No generic per-effect UTC deadline is justified by the
supervisor's 500 ms response budget.

If the initial authority UTC sample fails, the current DTO cannot represent a
truthful full seven-row active/degraded timeline because every row requires
`authority_revoked_at`. Preserve internal CLOSED evidence and use the existing
unavailable read outcome; do not label functioning CLOSED authority failed merely
because its telemetry clock failed. A later successful sample can establish a new
*observation* time, never reconstruct the lost transition time.

## Test seams and focused cases

Inject a clock with independent UTC/native-monotonic controls and a collector exposing
immutable snapshots. Reuse real reconciler plus gated component ports from the mapped
tests; scripted reconciler doubles alone cannot validate the event boundary.

1. Initial CLOSED generation 1 before startup: origin is initial observation; no
   activation, ACK, durable history, deadline, or physical state is synthesized.
2. Native post-CAS tick/return faults and supervisor monotonic faults: CLOSED token
   survives and no observation exception changes the existing last-resort result.
3. Immediate ACK versus adopted late ACK: one issuance and one validated acceptance
   at central completion, including completion before a failed SQL marker/queue offer.
4. Generic, foreign generation, incomplete Reachy, and raised receipts never accept.
5. Startup/periodic partial accounting failure preserves valid component evidence,
   but not all-work success; successful sweep still has no physical verification.
6. Reopen/reclose while adapter is gated: old completion cannot write current state.
   Include replacement authority with identical injected epoch and generation.
7. Historical durable job ID/generation collision cannot self-register current proof.
8. UTC rollback, naive values, raising clock, missing native tick: no fabricated
   chronology, source remains bounded, and authority policy/results remain unchanged.
9. Repeated global retry/adoption and source changes retain correct request pairs,
   no duplicate ACK event, and bounded handles. Disabled composition creates no source.
10. Force authority change between snapshot reads; never return mixed generations.

## Decisions for the parent task

The internal store, event placement, immutable stamps, bounded scope handles,
central ACK ownership, nonthrowing diagnostics, and rollback-as-unavailable behavior
are routine implementation choices within the stated authorization.

One genuinely material public-semantic choice remains if not already settled in
the parent conversation: whether `authority_revoked_at` is permitted to mean the
process's observation of committed/initial CLOSED authority, including generation 1,
rather than an exact historical revocation instant. Under the latter interpretation,
startup cannot yield that required field from these sources. Selecting fallback
unavailable is truthful without redefining it. The same distinction applies to
`updated_at`: recommended meaning is last accepted process-local observation, not
GET time. Parent must reconcile this with its accepted product mapping; this note
does not silently change DTO semantics. Seven-effect aggregation and absent-phase
row wording remain outside this one-problem assignment.

No tests run; no production/test files changed. Analysis is based on the cited
source and preexisting maps, not runtime validation.

## Clarification: construction is an actual closed-authority establishment event

The earlier materiality discussion was too strong if read as saying startup can
*never* supply a legitimate event timestamp. There are two technically different
cases: instrumenting authority construction itself, and attaching an observer to
an authority that was constructed earlier. Only the latter necessarily lacks the
construction event time.

Exact source evidence:

- `packages/privacy_atomic/src/tuntun_privacy_atomic/_native.c:67-81` defines
  `Word_init`; line 77 executes
  `atomic_init(&self->word, (generation << 2) | CLOSED)`, then line 78 marks the
  object initialized. This establishes a real CLOSED native word; it does not
  merely observe a default Python flag or synthesize a generation during GET.
  Reinitialization is rejected at lines 71-73.
- `services/privacy/authority_store.py:134-143` defaults generation to 1 and
  constructs that native word at line 138. `require_open` at lines 172-175 denies
  authority whenever its native word is CLOSED. Thus construction establishes
  the same canonical denial source that later operations consult, before the
  completed authority object is handed to composition.
- `_native.c:96-114` implements subsequent close by incrementing generation and
  CASing CLOSED (except exhausted handling). It does **not** require the old word
  to be OPEN. Consequently an open-to-closed edge is not a prerequisite even for
  the actual later close implementation.
- `_native.c:117-129` performs `Word_close_raw` at line 119 and samples
  `CLOCK_MONOTONIC` at line 121. Even the existing native close tick is an
  immediately-after-commit timestamp, not a clock read atomically simultaneous
  with the CAS. An injected UTC sample immediately after construction or close
  is the same class of event instrumentation, subject to clock health and the
  sampling interval; neither requires exact nanosecond UTC coincidence.
- `docs/superpowers/specs/2026-08-27-tuntun-six-phase-ui-ux-design.md:409`
  specifies canonical generation change and atomic increment for `privacy.on`.
  Line 421 defines `authority_revoked` as inability to authorize new work under
  the prior generation. Line 423 makes canonical authority commit sufficient
  for the authority state, independently of external ACKs. These passages do
  not explicitly require an earlier OPEN state.
- The same spec lists `authority_revoked_at` at line 629 without defining exact
  timestamp sampling precision, a historical retention requirement, or startup
  exclusion. The present DTO at `operational_dtos.py:189-237` requires aware UTC,
  chronological stages, state/evidence agreement, and deadline ordering; it does
  not require proof of an earlier OPEN state or define how construction maps.

Conclusion: native initialization is unequivocally a real establishment of
canonical CLOSED authority and can be captured prospectively with an immediately
sampled UTC event timestamp. It is not literally an increment/CAS from a prior
generation, and the quoted normative text does not expressly name initialization
as `privacy.on` or call it a revocation transaction. Conversely, the sources do
not expressly prohibit representing this initial authority establishment with the
existing authority timestamp. Treating it as automatically forbidden or requiring
exact historical transition time overstates the contract.

The parent can adjudicate whether construction-bound event instrumentation is
the intended technical implementation of current-authority status under its
existing authorization, rather than a major product choice. Preserve an internal
`initial_closed` origin to distinguish establishment from subsequent closes,
capture it before publishing the authority object, and do not emit an activation
receipt, increment generation, or claim fan-out occurred merely to create evidence.
An observer attached later still cannot recover the construction timestamp.
Missing/rolled-back clock samples still require the existing truthful fallback.
No implementation, tests, authority policies, or public fields changed for this
clarification.
