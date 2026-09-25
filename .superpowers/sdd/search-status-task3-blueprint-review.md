# Task 3 repository blueprint — final bounded design rereview

2026-09-23. This current disposition applies to corrected blueprint SHA-256
`b5f415f9fedf9ba5ef679c3960484ee139447a752b7049b3f287a01d85bece10`.
The review checked closure of the I2 residual recorded in review SHA-256
`77afe98f16c943d09e992ee31d39c0eabf204827dbff9512c3540ec1eca28333`,
including consistency of the changed permit variants and shared preconditions.
Earlier reviews below are superseded historical records with their own hashes
and line references.

## Current verdicts and findings

- **Spec Compliance: PASS at blueprint/design level.** I1, I2 and I3 are closed
  within the reviewed scope; the complete Task 3 obligations and genuine
  Gate B/Task 4 dependency remain explicit.
- **Design/Implementation Readiness: PASS for the bounded foundation design.**
  No further correction is required for the reviewed ownership, state-relation
  and replay issues. This verdict grants no source, migration or runtime release
  and is not implementation acceptance or complete Task 3 acceptance.

Open findings in this bounded rereview: **Critical 0 / Important 0 / Minor 0**.

## I2 residual closure evidence

The following exact line references are to the corrected blueprint identified
above:

- **Legacy ordinary removal is now an explicit supported variant.** Lines
  **883–889** distinguish lifecycle and startup permits from live admitted-body
  tuples. Lines **973–989** replace the universal operation/current prerequisites
  with discriminated predicates: legacy index-only removal has no operation,
  current summary or cleanup flag and cannot mutate them. The ordinary
  close/revocation event at **1014** requires authentic same-transaction
  proven-unsent/released evidence and no receipt/sent/settled contradiction.
  Lines **1075–1085** specify the exact null-discriminated index/revision DELETE,
  exact canonical route removal, row counts, transaction rollback and unchanged
  selection rules. This closes the missing legacy event without creating a
  fictitious operation or permitting a generic index deletion.
- **Startup now has its own complete permitted recovery path.** Lines
  **1007–1008** explicitly authorize the real process-lease recovery owner to
  move active pending rows into closing and to preserve already-terminal
  receipt/audit outcomes during pending cleanup. They retain the captured
  key/revision/current-pointer fence, source proof and cleanup_complete=false.
  Lines **1053–1065** connect acknowledged close revision to the existing
  interruption-finalization and owned-restart completion entries, without
  reconstructing a live `_Cleanup`, body task or lease. Missing Gate B authority
  leaves the operation pending and readiness withdrawn. A genuine terminal
  receipt keeps its outcome rather than becoming a new interruption.
- **Shared ownership rules remain intact.** These narrowly stated variants
  retain issuer/claim/commit fencing (**889**) and do not permit new admission,
  binds or refreshed stale-producer authority (**984–989**). Original-UoW
  unknown-commit handling remains applicable (**1065**). The distinct profile
  removal variant remains source/revision fenced and preserves accounting,
  watermark and audit retention (**983–985,1015**).
- **Required acceptance cases now target both omissions.** Lines **1154–1156**
  cover actual legacy ordinary removal, rollback and fallback/empty selection;
  restart from each active phase; and receipt-backed pending terminal cleanup,
  with stale/missing-proof rejection and the audit-dependent cases kept gated.
  These are proposed tests, not test results.

No additional outside-source inspection was needed: the actual async-UoW,
handoff and startup-owner evidence from the prior rereview remains applicable.
The separately investigated existing profile provider-finalizer/accounting gap
is outside this I2 closure review; this PASS does not certify that path or waive
the blueprint's complete retained-accounting proof and integration requirements.

Only this review artifact was updated. No runtime, SQL, imports, tests,
source/schema/migration changes, Git/network operations or child agents.

## Superseded rereview — c0a5e6d8 input only

2026-09-23. Current review applies to the complete corrected blueprint SHA-256
`c0a5e6d8d715a8b9776a18cba523d3d76274d93ecfcce2c30583f9f5107898aa`.
Source-only: no runtime, imports, tests, SQL execution, source/schema/migration
changes, Git/network operations or child agents. Only this review was updated.
The original review is preserved below as a superseded historical record; its
line citations belong to its original input hash, not this corrected version.

## Current verdicts

- **Spec Compliance: FAIL — one bounded Important finding remains.** I1 and I3
  are resolved at design level. I2 is substantially corrected, but the newly
  exhaustive event relation omits two required lifecycle/recovery cases.
- **Design/Implementation Readiness: NOT READY for source release.** Add the
  missing legacy-removal and restart-owner entries and their explicit
  preconditions. The ownership bridge, schema and retained-source design need
  no conceptual redesign for these corrections. Gate B/Task 4 and actual
  production integration/testing remain separate full-Task-3 acceptance gates.

Current findings: **Critical 0 / Important 1 / Minor 0**. This is design review,
not implementation or runtime acceptance.

## I2 remains open: the exhaustive event relation omits legacy removal and restart close

All citations in this current rereview refer to the corrected
`search-status-task3-repository-blueprint.md` unless a source path is given.

At **966–972**, every first mutation requires an exact operation/sequence,
current-pointer/current/index agreement, and a listed phase/event/source
combination; all unlisted combinations reject. The table at **978–997** is
therefore the operative contract, rather than an illustrative list. Two required
cases do not fit it:

1. **Ordinary removal of an installed legacy proven-unsent route.** The
   `remove_route_source` row at **995** enumerates only instrumented phases and
   requires current-summary CAS, closing and body-close ownership. A genuine
   legacy row has null operation/sequence/phase and no corresponding current
   summary (**216–218,314–320**). A discriminated legacy source fence is defined
   at **1035–1042**, but that value shape supplies no allowed event branch and
   no exception to the universal new-operation preconditions. The separate
   profile-deletion row at **996** does not authorize ordinary unsent cleanup.
   Consequently the closed relation cannot implement the promised legacy
   removal/fallback behavior at **615–620,764–765** without inventing an exception.

   **Bounded correction:** Add an explicit ordinary legacy source-removal branch:
   actual lifecycle owner, exact legacy route/index revision and real
   proven-unsent/released proof; same-transaction source/index removal with no
   invented operation, phase, sequence or current-summary update. Delimit which
   common predicates apply to each discriminated source-fence variant. Include
   an installed-legacy ordinary-close/revocation case that proves atomic removal
   and fallback/verified empty independently of profile deletion.

2. **Restart owner entering closing from a persisted active phase.** At
   **904,909–911**, startup has its own process-lease-backed pending-row fences.
   However `close_requested` at **988–990** names only the exact live `_Cleanup`
   owner; `interruption_finalized` at **992** permits the restart owner only
   from `closing`. A crash in `starting`, `deciding`, `reserved`, `first_pass` or
   `validating` leaves no old-process `_Cleanup` identity. The table supplies no
   allowed startup-owned edge into closing. This remains an avoidable gap even
   after the real Gate B failure/interruption source is approved.

   **Bounded correction:** Add an explicit restart-owner active-to-closing rule
   using the already specified held process lease, quiesced admission, exact
   pending key/revision and verified source state. Preserve validation, sources
   and accounting; create no new admission/provider work or live body lease.
   Keep actual terminal audit/source requirements unchanged. Exercise restart
   from an active phase, not only an already-closing row; without Gate B it must
   remain pending, and with its approved actual source it must reach the required
   terminal/completion state through listed events.

**Named-risk source check:**
`apps/core/src/tuntun_core/bootstrap/lifecycle.py:106–145,247–294` establishes
startup recovery under the process lease, budget reconciliation and old-session
cancellation; it does not restore a live search `_Cleanup`.
`apps/core/src/tuntun_core/services/search/operation_handoff.py:224–248,306–342`
creates `_Cleanup` for the current process record and runs its body through the
existing lease. Using that identity for restart would require an unrequested
reconstruction; the blueprint already names the correct separate startup owner.

## Resolved findings and actual-source compatibility

- **I1 resolved at design level:** Corrected signatures/writer rows
  (**346–395,609–613**) carry captured key/revision and private ownership.
  Issuance verifies the actual body task and current handoff, worker-time claim
  is serialized with close revocation, and callback completion remains distinct
  from original commit/exit acknowledgement (**873–927**). First receipts for
  completed non-current new routes are explicitly rejected (**1044–1059**);
  replay verifies existing sources without reconstruction.
- **I3 resolved at design level:** Start authority originates once at real begin;
  its immutable tuple and committed key control retry versus verification.
  Replaced/removed rows never fall through to allocation, retired/process-old
  permits reject, and retained-index UUID conflicts are checked
  (**551–569,892–904,929–953**). No durable tombstone/history archive is added.
- **I2 substantially corrected:** Event/phase/source rules now reject illegal
  regressions, distinguish denied reservations, gate validation on successful
  first-pass accounting, make receipt binding the sole answered/rejected entry,
  preserve terminal receipt truth, and freeze completed rows
  (**955–1033**). The two missing owner/source variants above are the remaining
  completeness issue, not a request for another general state-machine design.
- **Queued and unknown-commit handoff fits actual UoW ownership:**
  `adapters/sqlcipher/async_unit_of_work.py:147–192,202–208,345–363,390–445`
  waits for terminal worker operations, enforces the original task owner, and
  can raise cancellation after commit. The corrected rules (**895–900,
  922–927,1063–1084**) correctly require claim at execution, original-UoW
  commit/exit resolution, no exception-implies-rollback assumption, and transfer
  of the exact resulting cursor to the closer. A closer must observe the
  acknowledged result, not invoke another task's UoW or refresh an old callback.
- **Actual handoff integration is now required, not presumed present:**
  `services/search/operation_handoff.py:125–178,224–248,306–342` confirms the
  begin/suspend/resume/close/finish seams. `services/privacy/operation_lifetime.py:
  76–106,531–536` confirms loop-affine lease ownership; worker claims correctly
  use the bounded private slot instead. The required changes to unconditional
  finish and replacement fencing are explicitly called out at **902–920,
  1024–1033**. `services/search/workflow.py:810–821,928–937` confirms the existing
  synchronous finish/catch paths must participate in that integration; they are
  not existing proof that the new durable obligation already completes.

The earlier positive schema/null, coverage, fallback, accounting, lifecycle
classification, read-only GET and five-second consumer-fence assessments remain
unchanged after rereading the corrected blueprint. The real audit-source gate
must not be bypassed, and a foundation PASS still cannot close Task 3.

## Superseded first review — original input only

2026-09-22. Source-only review; no source, migration, runtime, SQL, tests, imports,
Git writes, external operations or child agents. Only this report was written.

Reviewed complete input: `search-status-task3-repository-blueprint.md`, SHA-256
`711e2bae583a2dbbc32881647144d3a84d02bc469bc2d1034970dbf1b25c0479`.
Line citations prefixed **Blueprint** refer to that exact input under
`.superpowers/sdd/`. Governing requirements were checked against the original
blueprint brief, complete persistence preflight, relevant design sections and
Task 2 public key/phase contract. The root-adopted settled-lifecycle supplement
is treated as existing policy, not a pending retention decision.

## Verdicts

- **Spec Compliance: FAIL — bounded corrections required.** The blueprint
  preserves the full Task 3 delivery scope and most required invariants, but its
  concrete mutation contracts do not yet enforce exact revision fencing for
  every durable transition, or define sufficient transition/admission replay
  preconditions. These are implementation-design gaps independent of Gate B.
- **Design/Implementation Readiness: NOT READY for source release.** Resolve
  Important findings I1–I3 in the blueprint before implementing the repository
  and writer hooks. The bounded SQL/index/evidence architecture can be retained;
  this review does not require a new retained archive or audit policy. Full Task
  3 acceptance separately remains dependent on approved Gate B/Task 4 and the
  actual lifecycle, recovery and consumer integration evidence.

Critical findings: none identified. Important findings: three. Minor findings:
none requiring a separate correction.

## Important findings

### I1. Atomic binds lack the caller's immutable revision fence

**Blueprint:363–378, 552–568, 595–598; governing
`search-status-design-draft.md:61`.** Reservation and route binds receive an
operation key but no expected durable revision. Receipt binding receives only
route/receipt/outcome/time, with neither an operation identity token nor an
expected index/current revision. The exact revision predicate is specified only
for `transition_in_uow`; the writer table requires exact keys for the first two
binds and lookup through the owned route for the third.

An operation key remains the same while that operation moves from deciding to
closing. A delayed first reservation/route bind can therefore pass the described
key check after the cleanup owner has changed the revision. Looking up the
current revision inside the bind would serialize the write but would not detect
that the caller's authority is stale. Similarly, a receipt transaction has real
source proof without necessarily having current lifecycle write ownership.
Blueprint:597 explicitly permits older retained-route updates, but the retained
annotation has no cleanup-completion field; source existence alone cannot
distinguish an authorized first receipt from a callback after owned completion.

**Bounded correction:** Specify expected durable revision and immutable binding
identity at every first-binding seam, passed from the owning operation before
the relevant await. Require key/revision, permissible state, pointer/index
agreement and whole-transaction rollback on conflict. For retained new routes,
use their exact operation/index identity and expected revision; define separately
how an authentic legacy receipt is bound without manufacturing an operation.
Define exact replay as verification of the already committed identical binding,
with no new insert/phase change or recreation after legitimate removal. State
when an older-route first receipt is actually permitted; it cannot bypass the
cleanup-complete freeze at Blueprint:581–589. Add same-operation stale-revision
tests across closing/removal/receipt commit, not only A-versus-B keys.

**Outside-source inspection for this named risk:**
`apps/core/src/tuntun_core/services/search/route_authorization.py:1112–1145`
has an existing identical-route early return;
`apps/core/src/tuntun_core/services/search/receipts.py:166–199,467–488` verifies
route/settlement and inserts or reopens the immutable receipt before committing.
Neither existing source operation supplies the missing status revision fence.
The blueprint correctly requires hooking replay branches, but must also specify
the ownership token those hooks validate.

### I2. The repository's allowed transition/precondition relation is undefined

**Blueprint:178–193, 561–589, 595–598; governing
`search-status-design-draft.md:65–80`.** The schema restricts phase literals and
some terminal shapes. The algorithm then says to “validate allowed producer
transition,” while the following prose says active phases advance from actual
events and explicitly leaves handoff-disposition mapping to later work. There
is no closed relation of prior phase, requested phase, required source state,
validation marker and cleanup state. Nor is it specified which bind itself
changes phase and how its resulting revision reaches the next owner.

For example, the shape constraints admit `reserved` without a reservation,
`validating` without a route, and a nonterminal return to `starting` with the
validation bit still true. These need not become bugs if implementation adds
correct checks, but the proposed checks do not yet say what must reject them.
The gap also matters for receipt-versus-closing races and terminal failed versus
interrupted outcomes: “actual event” and successful CAS are not an executable
state precondition. Task 2 intentionally supplies literals rather than durable
transition authority (`search-status-task2-publication-blueprint.md:330–337`).

**Bounded correction:** Add the minimal closed transition/precondition table
for foundation events and all binds, including allowed equal-phase transitions,
monotonic validation, receipt terminalization, closing, cleanup completion,
source removal, terminal freeze and exact replay. Mark audit-dependent entries
explicitly unavailable until the approved source exists. Name the owning
producer for every permitted event and specify commit/revision handoff in the
receipt/close race. The table may preserve the later workflow mapping boundary,
but must define what this repository accepts and rejects without asking its
implementer to invent that mapping. Add negative transition/precondition cases
to the test matrix. No additional outside source was needed for this finding.

### I3. Start replay protection stops when the old current row is replaced

**Blueprint:535–550, 199–227, 759–763; governing
`search-status-design-draft.md:49,61`.** The concrete start algorithm compares
replay arguments only when the same operation is still current. Otherwise a
replaceable terminal current row allows a fresh sequence and insertion of the
supplied operation UUID. Current-table uniqueness does not cover operation IDs
in the retained route index, and there is no specified admission-owner fence
for a start invocation whose original row was replaced or legitimately removed.

Example: A started and completed, then B replaced A and completed cleanup. An
old invocation of `start_in_uow` with A's original arguments now encounters B,
passes B's replacement gate, and can install A as a new starting operation with
a higher sequence under the written algorithm. That is resurrection, not exact
replay. If A retains an indexed route, its UUID can also denote two different
sequences across these two tables until a later binding detects a conflict.
The existing stale-A test covers reserve/route/phase callbacks, not start.

**Bounded correction:** Specify and enforce how the existing admitted-operation
owner authorizes a fresh start versus an exact current replay, including after
commit acknowledgement is delayed. Do not obtain a fresh admission by refreshing
the household pointer on an old callback. Check retained indexed operation-ID
conflicts, and define the in-process ownership/retry rule for operations whose
bounded row is no longer available. Do not solve this by inventing a retained
UUID tombstone/archive or using future audit metadata before approval. Add replay
after A→B replacement and after legitimate source/projection removal, asserting
no sequence increment, current-row replacement, or new source insertion. No
additional outside source was needed for this finding.

## Checked obligations without an additional finding

- **SQL NULL and bounded representation:** The explicit new-index `phase IS
  NOT NULL`, integer `typeof` guards, legacy null branch and paired household
  pointer checks prevent the identified three-valued CHECK escape
  (Blueprint:139–157,214–240). Terminal current rows minimize session linkage.
  Pointer/current equality remains an explicit transactional repository
  invariant rather than a claimed foreign-key guarantee (247–262). This is a
  static assessment, not an executed constraint test.
- **Authentic selection and fallback:** Complete coverage, independent route and
  receipt inventory, bidirectional source checking, rollback of every page, and
  typed corruption versus verified empty are specified (473–531). Retained
  new-route annotations preserve sequence/validation after current replacement;
  legacy ordering remains canonical issue time plus UUID bytes (608–636).
  Removing a newer legitimate source can reveal an older retained source without
  attaching its receipt to a different selected operation. Tests must still
  prove the owned projection/pointer removal transaction as promised in 768,771.
- **Accounting versus successful receipt verification:** Blueprint:424–452
  correctly separates successful SearchReceipt proof from conservative
  failed/cancelled/ambiguous settlement. Named-risk source check of
  `services/budget/guard.py:438–625` confirms the latter writes the full reserved
  charge with null usage/receipt/accounting basis, authenticated reservation
  pricing and real ledger state; successful calls require their usage evidence.
  No weakening of receipt success proof or zero-for-unknown rule is proposed.
- **Lifecycle and coverage deletion:** Blueprint:675–708,771 incorporates
  ordinary close/revocation preservation and distinct exact profile-dependent
  deletion plus managed-backup proof. The adjudication supplement:194–301
  confirms this is existing policy. Keeping accounting/audit retention and the
  household watermark is correct. The named lifecycle paths and tests remain
  required integration work, not a second policy approval.
- **Restart ordering:** Blueprint:640–666 places status recovery after restart
  budget cleanup and session cancellation and before startup readiness. Named
  ordering-risk inspection of `bootstrap/lifecycle.py:247–294,398–408` confirms
  those seams. `services/budget/reconciler.py:123–156,366–372` confirms restart
  drain processes open attempts by restart creation cutoff; the later ordinary
  drain uses expiry. No additional ordering defect was established. Missing
  audit authority must withdraw readiness rather than falsely terminalize work.
- **Authority/read boundary:** Gate B/Task 4 is a genuine retained-audit-source
  dependency (Blueprint:242–245,660–674,802–814), not permission for an alternate
  sidecar or current-owner attribution. SearchReceipt IDs remain distinct from
  AuditReceipt IDs. GET remains read-only and the owner integration retains the
  independent generation/time fence; a foundation PASS is explicitly not full
  Task 3 acceptance.

No runtime verification or implementation acceptance is claimed. After I1–I3
are made concrete, review the corrected interfaces/state rules before releasing
the scoped source writer; execute the designated regression/fixture matrix only
in its separately owned runtime lane.
