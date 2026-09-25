# Revocation parking feasibility — source-only, no adoption

2026-09-23. Owns only this new report. Read the complete preflight refinement,
root triage and lifecycle-owner refinement reports, and accepted bridge contract
sections 2–6 and 8 plus acceptance. Inspected the source named below using text
reads only. No runtime, imports, SQL execution, tests, statics, Git, external
operations, process discovery or children. Concurrent B2+C implementation may
move source; hashes are observed inputs, not a frozen or verified release.

## Finding and concrete major choice

A reversible pause is possible in principle within the existing bridge/lifetime,
but **not with the existing call surfaces or only a parking flag**. The minimum
credible choice is a two-stage lifecycle admission protocol: temporarily park
new production, drain admitted transaction entries outside a mutation original,
then hold the actual mutation original while validating current authorization,
close synchronously on its owning loop, and perform the atomic mutation. No
cleanup/body join occurs inside that original. This uses the factory's existing
writer serialization rather than a new global authority registry.

That choice changes the accepted close-before-mutation-entry rule. It also
requires complete async producer checkpoints, tracking entry before its first
await, a lifecycle batch on this same bridge, authentic live subject ownership,
and continuation treatment for real provider settlement tasks. These are actual
missing primitives, not refinements already supplied by B2+C or existing reports.
The complete design is therefore conditionally feasible, not implementable as a
narrow D patch under the currently accepted contract. The full consent/privacy/
subject/recovery objective remains open, including the missing privacy issuer.

The smallest conservative parking scope available before subject identification
is this bridge's entire search admission/production stream. It temporarily
delays unrelated search as well as the target. That is explicit broader local
serialization and needs a major design decision. It does not authorize closing
unrelated bodies, reduce supported revocation targets, or serialize every
identity writer outside its existing database transaction. Avoiding even this
temporary broader pause requires moving authentic subject-scope capture ahead
of search admission; no such primitive exists in the inspected admission API.

## Why the existing seams cannot provide it

* `operation_handoff.py:136–279,303–399`: `begin`, `answer`, status issuers,
  `status_retry`, `check`, `publish_plan` and `finish` are synchronous. None can
  await parking. `workflow.py:886–908,1197–1219` catches `BaseException` after
  begin/resume and calls `failed`; `failed:399` calls `_request`. `_request:450`
  calls bridge `_close`, sets closing, clears plan and schedules existing
  cleanup. Bridge `_close:893` changes causes/generation and revokes unclaimed
  attempts permanently. Raising a busy/park exception from an issuer/check is
  consequently an irreversible failure path, not reversible parking.
* `status_writes.py:724–790,939` binds the original only after it is active.
  `_pending` sees only `attempt.original is not None`. Production entry awaits
  precede that bind: workflow start/decision, budget `_reserve_search`, container
  `persist_issued`. There is an interval with an original queued/entering and no
  bridge-bound original. Checking `_pending == None` cannot prove drain.
* `async_unit_of_work.py:318–355,464–490` assigns the actual owner, awaits the
  factory transaction lock, then enters its sync UoW on the worker. The factory
  has one transaction lock and one worker; `unit_of_work.py:78–115` uses
  `BEGIN IMMEDIATE`. An original can hold the writer while its event-loop owner
  awaits permission to bind. A gate added at post-entry bind would deadlock a
  lifecycle owner waiting for that original, or let lifecycle entry precede ack.
* `SqlIdentityMutationScope` (`identity/runtime.py:185–254`) stores its context
  only after awaited entry returns. It exposes no original-retention/entry
  reservation hook. `_build_task1_identity_services` (`container.py:3998`)
  wraps the real async factory. Coordinator `_run` (`consent.py:1169`) enters,
  consumes, invokes revoke, then commits; consent appends before cascade.
  `_scope.open()` alone therefore cannot implement the required retained native
  original/partial-entry acknowledgment semantics without owner plumbing.
* `SessionAdmission` (`sessions/manager.py:30`) has no subject/purpose. Handoff
  admits and writes start/decision before `workflow._decide:1104` awaits genuine
  authority preparation. The returned context carries subject/generation, but
  the handoff never retains an issuer-authenticated scope witness. A public
  context, route list, or turn UUID cannot become cancellation authority.
* Status issuance is not complete production coverage. `workflow._answer:1221`
  authorizes a consumed route, then runs `two_pass.py:155–247`; first-pass send,
  source validation, citation issuance and reasoning precede receipt recording.
  `provider_execution.py:477–553` independently binds scope, marks sent in an
  original, dispatches and settles. Its `_complete_scope_binding` and
  `_shield_terminal` use existing child tasks. `active_tasks.py:41–124` tracks
  subject cancellation only during first-pass adapter execution; it is neither
  admission coverage nor ownership for the rest of the body. Receipt `record`
  and provider transactions in the observed source have their own factory
  entry. A pause limited to bridge status tokens misses them.

## Concrete protocol required for feasibility

These are required semantics, not adopted names, code or test drafts.

1. A genuine lifecycle outer owner completes a nonconsuming authorization read
   and its full original exit. This limits unauthorized parking requests but
   grants **no irreversible close authority**. It reserves one same-bridge
   lifecycle cell with exact task/preparation/factory identity and a fresh
   settlement signal. Under the bridge's short lock it installs a reversible
   admission barrier. Do not call `_request`, `_close`, `suspend_body`, set a
   cause/closing flag, clear plan, revoke a token, cancel a task or release a
   lease. A second lifecycle invocation waits outside all originals on this
   cell, then performs fresh preparation; no retained queue/history is needed.

2. Every production boundary first awaits an owner-side admission checkpoint
   outside a UoW. Waiting is ordinary suspension, not an exception. With no
   barrier, that checkpoint and synchronous issuance/entry reservation form one
   non-awaiting loop segment. The reservation retains the exact actual original
   and owner **before** `__aenter__` can suspend. The short bridge lock can mark
   it but may not read arbitrary properties, call lease APIs, await or run SQL.
   Existing synchronous issuer methods remain private and callable only after
   this checkpoint; they must not discover a normal park by throwing into
   producer error cleanup. Do not return a sentinel permit from existing APIs.

3. Installation records which entry reservations already exist. Allow precisely
   those admitted originals to enter, bind, claim, finish their existing SQL,
   exit and acknowledge using their original task; they never re-acquire the
   admission gate. This includes bound-but-unclaimed work and partial/queued
   entry, not only claimed writers. Await only their original settlement signals
   outside any new mutation original. Existing factory queuing can drain safely
   because the lifecycle task has not acquired the writer. No whole body/cleanup
   task or operation lease is joined. Prevent the old owner from starting its
   next production original after acknowledgment.

4. Issued but genuinely not-entry-reserved work can remain parked with its
   unchanged token/input; it is not a drain dependency. Normal rejection of
   the revocation resumes it with the same cursor/token after checking ordinary
   ownership. Authorized close permanently revokes it. The lifecycle cell must
   therefore coexist with the old slot's unused attempt; it cannot overwrite
   that attempt or treat it as an active original. A simultaneous entry either
   reserves before barrier installation and drains, or sees the barrier and
   waits before entry. This is the required linearization, currently absent.

5. After old originals exit/ack, the lifecycle owner opens and retains its one
   native mutation original, under the retained barrier. Inside it read all
   current grant/target/consent/source predicates without writes; capture the
   complete removal target vector and seal the batch. Keep the real writer
   transaction active. Existing `BEGIN IMMEDIATE` prevents another database
   writer from changing grant consumption/generations/guardian/receipt rows
   between this read and the synchronous close. Other authority writers do not
   need a new global gate; they retain ordinary factory/database serialization.
   This argument assumes the same authoritative database and authentic factory
   composition; an in-memory authority change must retain its own independent
   close semantics and cannot be inferred stable from this SQL lock.

6. On the original's actual loop task, validate the still-active native original,
   exact batch and authentic matched live scope. Refresh the applicable trusted
   time predicates immediately before close, using the existing grant issue/
   expiry and consent effective-timestamp rules. No await lies between the last
   such check and synchronous close. The worker does not call loop-owned close;
   primitive data returning to the owner is evidence only within this retained
   same-original invocation, never a transferable close capability. All final
   authorization failures up to this point follow step 8 and leave the body
   open. Claim the full batch before any associated database write. Then use
   the unchanged current-grant conditional consumption, consent replacement,
   route/accounting/index/current mutation, audits and outbox in this original.
   Do not consume or commit a grant in a preliminary transaction.

7. Close the authenticated matching body synchronously, attach the batch before
   cleanup can run, and **wake parked matching body continuations into the real
   closed state immediately**. Close does not wait for their task or cleanup.
   The existing cleanup waits for this batch before opening new removal
   originals. Body failure handling must be allowed to suspend its lease/set
   `producer_quiescent` and reach cleanup waiting without acquiring the batch
   gate. The lifecycle task commits/exits/acks the entire vector before releasing
   the batch. Cleanup then continues. This prevents the cycle batch-owner waits
   body -> body waits gate -> cleanup waits batch. Never hold the barrier as a
   mutex a body must acquire to report quiescence. An existing independently
   authorized close remains immediate and also wakes parked bodies, even while
   the candidate revocation is still being validated.

8. If mutation-time authorization fails, roll back the still-read-only original,
   finish its native exit, settle/release this exact cell and wake waiters. No
   closing flag/cause/lease/token has changed because of this request. Waiters
   loop and recheck ordinary owner/current admission and authorization after
   waking; they do not reuse authority data made stale by another writer. A
   rejected fresh revocation never grants token refresh/retry authority. Its
   own API can return the genuine authorization error after release.

The new async checkpoints belong before `workflow.begin` and `answer` resume,
each status/source original (including retry/read continuation entry), budget
reservation, route persistence/consumption, provider admission/dispatch, source
validation/next reasoning production, receipt/terminal/completion issuance and
publication/finish. Checkpoints after an intervening await must recheck the
gate before the next effect. Synchronous `publish_plan`/`finish` cannot themselves
park; their async workflow owners must checkpoint first. Pure validation checks
may remain synchronous if they do not use park as a failure condition.

Provider settlement/release is a required exception **by real continuation
ownership**, not an event-name bypass. Already admitted network work may need
settlement after the barrier or after authorized close, in its existing shielded
task. Let that settlement open its necessary accounting original, with a private
continuation tied to the admitted operation and actual existing task/original;
it cannot start another provider request, receipt or route. Lifecycle must not
join the network/settlement task while holding the writer. If it is currently
entering an original, track/drain that entry; if it finishes network later, its
new settlement queues behind the mutation original and executes after release.
Sent routes remain verified non-removals. Current handoff has no plumbing for
these child continuations; adding it is mandatory, and must preserve existing
`OperationAttachments`/task ownership rather than mint a new task or lease.

## Scope coverage, cancellation, and finite state

The conservative entire-bridge barrier covers route-less producers during
authority preparation. Precise eventual close still requires authentic scope:
retain a private witness from the actual authority provider, household/turn/
session and subject/generation checked against the admission, before any
subject-dependent production. Capture authority-preparation entry and register
the witness before declaring that entry settled. A route-less producer that has
not yet selected a subject remains parked before selection, and after successful
revocation must obtain fresh authority before proceeding. It is not closed by
guessing its subject. Pending plans and captured authority must be included in
the match; an uninstrumented retained plan cannot resume past the barrier.
Moving this capture earlier or integrating it with the real provider is an
explicit prerequisite; accepting a caller-created `SearchTurnAuthorityContext`
as authority would not satisfy it. No cap or exclusion on live targets follows.

Waiters capture the current cell/signal under the same lock that installs or
releases the barrier, await it without holding the lock, then loop. Release
clears that exact cell and completes its signal on the loop; it cannot complete
a newer cell's signal. A future already completed before the await is safe.
Waiters use cancellation shielding for the shared signal so cancellation of one
waiter cannot cancel the barrier or strand others. Real cancellation of a body
keeps its current fail/close meaning; parking itself does not synthesize it.

Cancellation of the revocation owner before entry releases only its own barrier.
During entry or read validation the same owner completes native cleanup first,
then releases only on known no-entry/not-started-with-full-exit or affirmative
rollback/full-exit. It must not call body `failed` merely because its own request
was cancelled. The private cell/original must be retained before attempted entry
to cover partial failure. Once authorized close occurred, later cancellation or
database rollback cannot reopen the body; that is a failure after valid close,
not a failed final-auth check. Unknown outcome, incomplete exit, missing
candidate after commit, or failed vector ack remains pending, with no fabricated
rollback and no body revocation if close had never occurred. Availability may
therefore remain blocked on recovery; unconditional cancellation-unpark is not
safe. No secondary task may adopt an entered original's exit responsibility.

Use one lifecycle cell and existing exact slot/operation continuation state,
not a map of authority grants or task history. The complete batch needs O(N)
exact target/candidate retention for N routes in the one mutation original;
paging is not a route cap and not multiple commits. Existing single-attempt
state needs explicit entry-reservation and continuation coverage extensions.
An unrelated original already holding the factory writer may delay entry, but
must never wait on this lifecycle barrier to finish. Generic factory-level
blocking without owner classification would create exactly that lock cycle.

## Minimum contract changes and remaining proof

1. Amend accepted bridge sections 6/8: reversible admission fence and drain
   before entry; irreversible authorized close after current checks within the
   retained mutation original; no cleanup await inside it. This is the principal
   major design choice. Keeping both irreversible pre-entry close and strictly
   current later authorization is impossible without a shared authority-writer
   serialization primitive or a changed snapshot-authority policy. Parking
   alone cannot make a past grant observation current.
2. Admit temporary bridge-wide search delay before authentic subject selection,
   or adopt earlier authentic scope capture. Add async outer checkpoints and
   pre-entry reservation to every producer; do not convert existing sync issuer
   exceptions into normal backpressure. Preserve independent actual close.
3. Adopt the same-bridge one-original lifecycle batch and atomic vector ack,
   including legacy/current/retained-index/route-less variants and genuine
   empty batches. Give identity mutation scope a real native-original ownership
   seam and required composition threading. Current identity construction does
   not receive the bridge. Complete lifecycle ownership is not provided merely
   by current body `_WorkerFacet.claim`.
4. Ground subject/consent/profile/delete-resume/privacy/restart entry authority
   separately. Fresh grant coordinator can be refactored as above; an already
   entered unprepared caller cannot drain retroactively. Precommitted standalone
   `AuthContext` compatibility remains a separate authentic-continuation choice.
   Privacy `revoke_turn:420` still deletes from a UUID-only transaction; this
   inspection creates no genuine issuer for it. Actual subject/profile/recovery
   callers remain required. Existing consent/guardian/HMAC/time policy is not
   weakened or extended by this feasibility result.

Required proof includes: every pre-entry race and partial-entry outcome; zero
failed-close on normal parking; known failed final auth restores progress and
all unchanged body state; cancellation isolation of shared waiters; independent
close during parking; no body/cleanup/settlement gate cycle; already-sent and
late-settlement accounting; delayed provider dispatch stopped before network;
route-less authority preparation and pending-plan coverage; same task/original
and copied-object rejection; expiry immediately before close; atomic grant/
consent/removal with many pages and no target truncation; unknown retains pending
state; every actual caller and required composition path. None was executed.

Security consequence: irreversible close relies on current checks protected by
the actual writer original, not a stale read snapshot. Availability consequence:
temporary wider search parking, potential expiry while waiting, and retained
pending barriers on unknown/incomplete outcomes. This is one concrete major
choice to present for decision, with its missing primitives stated explicitly;
it is not adoption, implementation authorization, I2 completion or release proof.

## Observed SHA-256 inputs

Paths below `apps/core/src/tuntun_core/` are abbreviated after that prefix.

```text
ae4caf2b74c78d1baea2657fee4daedba2202651b0f0905ace6ebac91677952f .superpowers/sdd/search-status-private-bridge-execution-contract.md
af2d4070f6fda8d2de91e2d038a5c6caf746931943e940f2fee5818c5cbc0545 .superpowers/sdd/search-status-revocation-preflight-root-triage.md
004f1a6eb7269c86ca911e157de5380609f2671bcd50f7604e0196128e92d329 .superpowers/sdd/search-status-revocation-preflight-refinement-report.md
c17e3fc74704a2c43163331dc3f4e20701e76b473804dc5805b3d6bfe9b2dba5 .superpowers/sdd/search-status-lifecycle-owner-refinement-report.md
de4bf6bc77db1669f2b4dbd340ead315289a1b1927abae447d51aee492c75009 services/search/operation_handoff.py
b11abe9a092bb43cd9fb5bc41d7abd98308fd3775cfb7e8f061e11bae27e521a services/search/status_writes.py
60f20269de06694ed419f2f40267bff365ebed0e074845c7e653a723f781ebea services/search/workflow.py
614ad0c631bef4f98dba24b37ec10b96f552e15630b8f738abef7bca1eb6a43c services/search/provider_execution.py
da864415dd64ded226ae06962b9060486290e522461cb401b7bcb95008ed78ef services/search/active_tasks.py
3557a007a1216f61e901e806928e3a6b0bbbbfdef7ccec442f33a252b1826a8f services/search/two_pass.py
36efc2bbed9f592d3cfc1c85f4ca288ecfc638aa5ee1b5d4a43177fe626d7d05 services/search/consent_budget.py
77733f5b7a44e08e7c7ac7d3df85656cd9c5411240fc11adf48f9a8b916be161 services/search/mode_policy.py
5433ab318e4cee33811437e9a9d149cc14b1c05f36c23b52f47a885da065dcba services/search/route_authorization.py
68c16335e9f9aa1e4afdf6b3e1915a5370beb278300eca3fdedad2bdce2983a5 services/search/receipts.py
253910309db7b3caf22471219865b04dc5bf3efc671671d3d6eedab121dcfc17 services/identity/consent.py
6f25300bcbc40aa83e9fab84151aa5287c967d2a37437524880a2e83c75cc296 services/identity/runtime.py
3824d724b6e515b90769018d41d580faf015903f54c5d9f88adb9f7bf10bac04 services/auth/local.py
8952782d5d847b85bd75a5c21b906807bd10419750257cf799f8b5c0dc9cc700 adapters/sqlcipher/async_unit_of_work.py
7d9befdf92b9ba3e89403d31294f5fe2919e0750686e741106e0e57970ab77c9 adapters/sqlcipher/unit_of_work.py
775f3de48b9afe8a93aecef53af5d2ea9a811b6ac9e16eefcd91342e7f35ff4a bootstrap/container.py
948947986f587554d976ecf250d420eefb868cf59962375586a3244fb57d088d services/sessions/manager.py
382f226cfd4f60876a69166e6d5c75cf380c9fcf79464fa2f546c29db9138bb1 services/budget/guard.py
d3c51a0cccee85416a479aab6256eb7bfbaf7f021aec91a85abb1ac3a221de9d services/privacy/operation_lifetime.py
5ed57b0f24dcba0ae2c96317b74ce0056c8c43b959f102f782a5140c9dfa4d5e services/privacy/route_receipts.py
```
