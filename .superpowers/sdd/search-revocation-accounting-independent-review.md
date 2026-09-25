Spec verdict: Needs fixes. Task-quality verdict: Needs fixes.

This is an independent source review of the bounded accounting repair, not a
Phase 1, merge, profile-cleanup, or Search Status approval. Findings: 0 Critical,
2 Important, 0 Minor. Both Important findings concern corrupted-source rejection
before the first successful finalization, not the normal authentic happy path.

## Reviewed evidence and strengths

- Read all 5,103 lines of the frozen diff. Independently checked SHA-256:
  implementation brief `e0a24759977eb5c3b6fd49583fd8a76609540c3d8b3ab843534f461a48f8362e`,
  implementation report `9804ebfe10c794c4c91c3c4efdd2abe209b70475b9df06e27917cf6a7434c784`,
  diff `c03051ccf36a2796c6f56747f1b2e350e5a0e35481c75a12acf74e24b7ceb6ea`.
  Also read the referenced original accounting RED and accounting requirements
  in Task 2 of the production blueprint.
- The change exposes the existing settlement body rather than creating another
  pricing engine. Normal settlement and the reconciler call the same seam. Its
  existing pricing authentication, strict successful-usage verification, totals,
  cap/overrun calculation, reservation CAS, ledger insertion row-count check and
  freeze writing remain present. The revocation path leaves started/sent rows
  for that writer to close atomically.
- Weak standalone budget SQL writers and the handler's detached bound-facade
  fallback are removed. Both provider adapters call one finalizer. No route is
  deleted by this repair. An already-settled reservation with missing or
  contradictory ledger evidence is rejected instead of backfilled. The
  finished-call/sent-reservation case legitimately uses first settlement; it is
  distinct from historical settled-reservation repair.
- Replay compares one call, one ledger and the reservation, authenticates
  pricing, preserves strict successful receipt verification, and compares
  historical amounts, evidence, timestamps, versions and conservative shape.
  It does not calculate historical cap flags from current totals.
- Direct quarantine handling rolls back and exits the owned UoW before opening
  the guard freeze UoW. Commit is outside the caught finalization block, so an
  unknown commit outcome is not reclassified as a known rollback followed by
  quarantine. The bound facade only raises the request/reason to its owner.
- Production constructs one configured guard before registering facades and
  building identity workers, then passes that same object into Core. The full
  identity builder checks the actual guard/factory and facade binding. The
  approved services-only composition retains real identity services and does
  not expose provider workers. Mechanical caller changes explicitly supply
  each factory's guard; the reviewed hunks preserve their assertions.
- Added tests use authentic reservations, route consumption and real guard
  writes. Ledger failure is injected at SQL INSERT, not through a fake
  successful settlement callback. Source assertions cover both sent phases,
  rollback, pricing quarantine, bound quarantine ownership, idempotent ledger
  replay, missing/tampered ledger, release replay and first-release corrupt
  charge/request rejection. Runtime results remain author claims.

## Critical findings

None.

## Important findings

1. First conservative settlement does not verify the call-to-reservation binding.

   Location: `apps/core/src/tuntun_core/adapters/sqlcipher/identity_repositories.py:2396`
   (call at line 2402), with the unchanged writer context in
   `apps/core/src/tuntun_core/services/budget/guard.py:459` and line 494.

   The new finalizer verifies route-to-call request/attempt/reservation/provider/
   model/category fields, but then invokes the writer without comparing the
   call's request/provider/model/category to the reservation. For conservative
   started or non-success work, that writer authenticates the reservation's
   snapshot and selects the call by reservation/attempt, but never performs the
   missing comparison. Successful usage does perform it through the receipt
   verifier; initial release and terminal replay also explicitly compare it.

   The composite foreign key protects ordinary writes, so this is a corrupted
   or legacy-source boundary, not a claim that normal route creation produces
   this mismatch. With an authentic reservation left intact but a corrupted
   call and canonical retained route agreeing on a different request ID, the
   first conservative revocation can close/book and return success. The new
   terminal replay subsequently rejects the very same call/reservation pair.
   This misses obligation 2's explicit binding check before invoking settlement
   and the fail-closed treatment of contradictory accounting sources.

   Bounded correction: explicitly require the complete call/reservation identity
   tuple before the writer can mutate, preferably in the shared authenticated
   guard boundary (with the finalizer invoking that verified boundary). Add a
   real-source regression for coherent route/call request corruption against an
   unchanged authentic reservation, asserting no call/reservation/ledger writes.
   Use the existing corruption-fixture approach; do not relax production FKs.

2. Initial unsent release accepts pricing evidence that its replay rejects.

   Location: `apps/core/src/tuntun_core/adapters/sqlcipher/identity_repositories.py:2387`
   and line 2483; replay check at
   `apps/core/src/tuntun_core/services/budget/guard.py:847`.

   The first-release predicate checks transport, binding, absent charge/time/
   usage fields and no ledger, but never authenticates the reservation pricing
   snapshot. A claim_begun reservation with a damaged price hash or commitment
   can therefore be released and reported successful. With no subsequent
   mutation, replay immediately raises `budget_pricing_snapshot_invalid` and
   requests quarantine because `require_released_in_transaction` authenticates
   that evidence. A completed first revocation need not replay, so the first
   successful result can also bypass that quarantine permanently.

   The brief explicitly permits retaining the old unsent-release mechanism;
   this finding is about the inconsistency introduced by pairing it with the
   stronger new terminal proof and the review requirement to assess first-
   release evidence. It does not call for charging unsent work or changing the
   release policy.

   Bounded correction: authenticate the same pricing evidence before initial
   release (using a narrow guard/source-domain verifier) and surface its exact
   quarantine request/reason through the same outer-owner rollback/freeze
   path. Add claim_begun pricing-corruption coverage asserting that the first
   attempt rolls back source/accounting rows and only then records the freeze.

## Minor findings

None.

## Focused context checks and limits

Additional source reads were limited to concrete cross-file risks:

- Writer integrity where the rename hunk omitted its body: read the existing
  settlement body and complete first-release helper. This confirmed preserved
  accounting machinery and exposed the two findings above.
- Whether existing evidence validation already closes the binding gap: read
  `BudgetEvidenceService.require_pricing_snapshot` and
  `require_provider_usage_receipt`. The former binds the reservation internally;
  only the latter checks the call/reservation tuple, and it is absent on
  conservative non-success paths. Read the exact provider-call composite FK in
  `foundation_0001.py` to establish the ordinary-write protection and limit
  finding 1 to corrupt/legacy source data. Checked the route purpose contract
  to confirm the finalizer's purpose/category mapping covers that contract.
- Nested ownership, immutable registration and commit-error handling: read the
  relevant AsyncUnitOfWork rollback/commit/exit and factory registration methods.
  The patch does not change their safeguards; direct freeze follows successful
  rollback plus context exit. Bound freeze remains the real owner's duty.
- Services-only script compatibility: checked both scripts' actual `identity`
  attribute uses. They consume the preserved `identity_services` fields, not
  removed worker fields.
- Successful historical replay evidence: inspected the names and new assertions
  in the frozen settlement/search tests. New replay tests cover conservative
  ambiguous and released states; the new successful-terminal verifier has no
  dedicated successful replay test in this snapshot.

## Unresolved evidence and cross-task items

- Root reports two changed ordinary-test files were omitted from this diff:
  `tests/integration/search/test_search_receipts.py` and
  `tests/integration/search/test_search_revocation.py`. Their separately frozen
  supplemental diff was not available when this report was written. Scope
  completeness and assertion preservation for those changes remain pending.
- The author still owns the Python/SQL lane. Its report leaves the accepted
  ordinary four-module gate and returned A/B caller-module runtime gates open.
  This reviewer executed no runtime, imports, tests, static checks, SQL, Node,
  network, devices or Git mutations. Author-reported focused counts and Ruff/
  mypy success were not independently rerun here; known LangChain deprecation
  warnings and unrelated script-inclusive mypy errors remain as disclosed.
- In addition to regressions for the two findings, recommend focused runtime
  proof for authentic succeeded exact-usage and succeeded conservative-receipt
  replay; then tamper receipt/binding data and verify rejection without source
  rewrites, with quarantine where required. Verify an unchanged valid replay
  still succeeds after unrelated monthly totals change. These close evidence
  gaps in the new verifier; no further implementation defect is asserted by
  the absence of these tests alone.
- `tests/identity_support.py` has no exact pre-accounting dirty copy. Its final
  artifact section is an older-reference comparison, not an exact task diff.
  The synthetic real guard/catalog helper, fixtures and explicit fake handler
  wiring were reviewed as source. Attribution of every change in that file
  cannot be independently established from this artifact. The fake's explicit
  atomic summary is test-only and does not replace the authentic integration
  proof, but its history must not be represented as byte-exact task provenance.
- Profile destruction injection/cleanup, Search Status, backups and full
  production/home readiness remain outside this repair and this verdict.
