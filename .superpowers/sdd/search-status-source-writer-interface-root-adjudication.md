# Actual source-writer interfaces — root adjudication

2026-09-23. SOURCE-DESIGN refinement only. Full Task 3 and Phase1 remain active.
No production implementation/runtime, Gate B decision, installed/home acceptance
or release follows from this document.

Root fully read original report2adb3680 and corrected report
`ef2465afd086f65873f654f7d48db5d145ef266e003d161ecbe004f35df28ac1`
(350 lines, final read9ed56a), plus actual guard.reserve, receipt construction,
SearchBudgetService, mode-policy failure release, two-pass validation/receipt
branches and contract SearchFirstPassResult. Existing private bridge and
repository blueprints remain controlling.

## Decisions adopted for subsequent implementation

- Explicit real handoff/record arguments on loop-side async producers. They
  remain in the original task and never enter worker closures/results. No new
  owner service, lease, generic callback broker or identity DTO is introduced.
- Mandatory repository worker-facet injection and source-writer composition.
  Non-search reserve keeps its behavior; ordinary reserve cannot bypass owned
  web-search writes. Every production and post-install fixture caller named in
  the report must be migrated, not excluded from validation.
- Capture reservation UUID and immutable prepared financial input before the
  actual owner issues its bind token. Same-token rollback retry retains the
  original UUID, request/attempt, source-created time, expiry and signed pricing
  input. No automatic retry policy is introduced. Live transaction constraints
  remain checked; immutable source time is not permission to bypass current
  authorization, expiry or month constraints. Implementation must preserve
  ordinary non-search semantics and test boundary/drift cases explicitly.
- Shared synchronous financial/route/receipt source kernels are real production
  factoring, not test-only APIs. Only the genuine predecessor0022 fixture may
  use them directly to construct historical sources before migration/barrier.
  Keep original signing, usage, settlement and canonical-source verification;
  no copied legacy writer, fake proof, legacy flag or post-barrier bypass.
- Real source claim precedes the first write. Canonical source insertion and
  exact repository bind/CAS/candidate capture share one callback/original UoW.
  The existing actual original-task owner commits/exits/acknowledges. Preserve
  primary exceptions and unresolved state; callback return is not commit proof.
- First route/receipt write and already-committed exact verification are
  distinct paths. Equal source cannot backfill a missing index; cancelled
  committed route delivery cannot trigger budget release merely from an
  exception. No stale write receives a refreshed revision.
- Validation IDs come from genuine read-only accounting verification after
  successful first-pass result checks, not SearchFirstPassResult or pre-send
  BudgetAccountingContext. Preserve the acknowledged first-pass key/revision
  across that read; mint only from the same still-current owner, then reverify
  exact source IDs in the mutation callback. Enter the validation loop only
  after commit/exit/ack. Both receipt branches retain the acknowledged full
  reservation/route/call/ledger tuple and add only deterministic receipt UUID.
- A known-committed start is never rebound/reclaimed for allocation. The
  proposed later actual-owner `_status_committed_start` and repository
  `verify_started_in_uow` are separate read-only seams, with real current-owner,
  exact original-token/committed-key checks and post-read owner revalidation.
  Terminal-null session must not masquerade as the original admission tuple.
  Replaced/removed/retired/foreign start rejects. No extra history, facet claim
  mode or new public issuer. These seams are NOT yet implemented or accepted.

## Concrete correction made during root review

The original report said receipt call/ledger IDs were added only if already
known. Actual bridge event shape requires the complete acknowledged tuple, and
SearchFirstPassResult has no such IDs. Root requested the explicit verifier
preflight, unchanged first-pass fence, second same-transaction source verification
and both-branch propagation. The corrected report contains those sequences and
tests. This changes the next implementation action; it is not a policy change.

## Execution handoff and remaining proof

The next ready source-less repository test draft is
`tests/integration/search/test_search_status_mutations.py`, SHA
`b1f4265dd0a313d46341bf67903909202492a2f262e1af27440c2f1d5ec7b73f`.
Its source-only preparation report14205c05 is fully root-read; 46 cases are
source-counted, not collected/passed. It proves neither source bindings nor
committed-start replay today. Do not collect it until callable dependencies and
sole-runtime release exist. Preserve accepted read/installer behavior while
adding actual mutation methods and mandatory real facet to its fixture factory.

Actual implementation needs genuine RED/GREEN, independent spec/quality review,
scoped dirty-before deltas, relevant existing caller suites and proportional
root verification. Bridge itself is still implementing its own mechanics gate;
it alone owns runtime. No producer implementation or bridge API expansion is
released merely by this design adjudication. Complete actual writers, lifecycle/
restart, mandatory workflow/owner/API/UI, Gate B and installed/home/release gates
remain required. All standing Git/install/external/installed/policy holds remain.
