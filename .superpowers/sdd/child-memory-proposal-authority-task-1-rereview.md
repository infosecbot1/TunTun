# Task 1 rereview — child memory proposal authority

## Spec Compliance

**Approved for the bounded pending-proposal capture increment.** The frozen
23-file task-1-v3 package satisfies the original task and amended fix brief at
the reviewed source boundaries. Both prior Important findings are resolved.
This is not approval of the whole memory feature or the final integrated gate.

The implementation retains the real production stager and caller-owned UoW,
captures current child/guardian/receipt authority, authenticates the complete
draft/context/snapshot, and inserts proposal plus evidence together. Production
reuses `PrivateCommitmentService(keys.action_parameters)` at
`apps/core/src/tuntun_core/bootstrap/action_memory.py:572` and supplies its
authority wrapper and real consent service at `:670`. The exact purpose and
canonical payload are in
`apps/core/src/tuntun_core/services/memory/child_authority.py:11` and `:53`;
verification checks algorithm/key identity and constant-time digest equality at
`:74`. No new key, dependency, approval bypass, or record-authority table appears.

Revision 0019 follows 0018, adds only the proposal-authority table and supporting
proposal identity index, and constrains the specified field/FK relationships
(`apps/core/migrations/versions/0019_child_memory_proposal_auth.py:6`, `:17`).
Populated downgrade fails before evidence removal (`:89`). Packaging and current
head assertions advance; the historical 0018 graph relationship remains in
`tests/integration/storage/test_migrations.py:267`.

## Strengths

- Staging validates the exact current subject, eligible guardian, typed current
  receipt, allowed child draft, and replacement metadata. The new and retry
  paths share one transaction, and retry never rewrites historical evidence
  (`apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py:153`, `:199`,
  `:270`, `:793`, `:906`, `:1020`).
- Legacy direct decisions and repository mutations reject child subjects and
  inspect actual stored targets before mutation. There is no allow-child flag
  (`apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py:290`;
  `apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py:148`,
  `:162`, `:349`, `:391`, `:424`). The compatibility changes explicitly seed
  legacy child data; adult setup and accepted expiry assertions remain intact
  in the baseline-relative diff.
- The fix-wave tests prove the intended comparisons rather than relying on
  generic denial: current consent is independently accepted, exact error
  boundaries are asserted, and complete proposal/authority/record snapshots
  are compared. Replacement tests additionally observe target SQL to enforce
  metadata-only access.

## Prior finding dispositions

1. **Important: historical/current child-class equality — resolved.** Original
   HMAC verification still precedes comparison; only current-authority equality
   excludes historical class, capture time and commitment
   (`apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py:1020`, `:1033`).
   Both K2/N1 transitions preserve every original stored field
   (`tests/integration/memory/test_child_memory_proposal_authority.py:489`),
   while changed historical class without a matching commitment is rejected
   (`:1105`). Current adult classification cannot use ordinary retry when
   stored child authority exists (`local_memory.py:220`); the child-to-adult
   denial and ordinary adult preservation regressions are at `:515` and `:536`
   in the integration test.

2. **Important: missing integration boundary evidence — resolved.** The added
   evidence covers each previously identified omission:
   - unchanged retry after advancing time with exact row preservation (`:593`);
   - receipt replacement, guardian generation and guardian ID changes through
     real `ConsentService.grant` and independent currentness verification
     (`:386`, `:448`);
   - isolated child authority-generation drift with still-valid original
     consent (`:615`);
   - wrong-household/ineligible guardian staging denials (`:987`);
   - matching/missing/deleted/wrong-child/wrong-household/stale replacement
     targets, metadata-only SQL, and complete unchanged rows on denial (`:756`);
   - production authority parsing and HMAC inside the worker, immutable JSON
     transport, strict post-UoW reconstruction, and the actual immutable
     `MemoryProposal` staging result (`:638`);
   - no record or authentication grant created by the real stager (`:562`);
   - exception after both inserts and automatic caller-UoW rollback (`:1192`);
   - complete before/after adult and legacy-child record/proposal preservation,
     no backfill, and both downgrade cases
     (`tests/integration/storage/test_child_memory_proposal_authority_migration.py:72`,
     `:196`, `:216`).

   The worker evidence follows the amended requirement: the internal authority
   BaseModel is consumed inside the worker, not newly allowlisted as a return
   contract. The earlier mutable capture-summary helper is not the claimed
   envelope-boundary proof; the new test exercises the production parser itself.
   Synthetic consumed `AuthContext` values are confined to consent fixture
   setup; this does not verify WebAuthn, grant consumption, or child approval.

3. **Minor: inherited output noise — acknowledged, nonblocking.** The appended
   report explicitly retains the LangChain pending-deprecation warning and
   unused mypy override note. No pristine-output claim is made.

## Findings

### Critical

None found within this bounded review.

### Important

None remaining within this bounded review.

### Minor

No new actionable finding. The inherited warning/typing-note observation above
remains a separate baseline concern.

## Evidence, checks and limits

- Read the original brief, amended fix brief, bounded design, prior review,
  full appended implementation report, and complete frozen task-1-v3 diff.
  Recovered truncated initial output with bounded rereads; no changed production
  file was read wholesale and no HEAD diff was regenerated.
- Named outside-diff risk check: whether expired/revoked consent negatives
  merely fail HMAC after fixture mutation. Inspection of
  `apps/core/src/tuntun_core/services/identity/consent.py:372` confirms receipt
  granted/time checks precede HMAC verification, so those cases exercise the
  intended current-consent boundary.
- The final implementer covering run reports 176 passing cases. The controller
  reports final 19-file Ruff/format success, strict typing success for four
  source files, and all 23 frozen hashes unchanged. These runs overlap; no
  additive pass total is inferred. No covered suite was rerun for this review.
- The controller's combined 340-case run returned **339 passed and one offline
  guest SESSION_TIMEOUT**. The unchanged guest test then passed in isolation
  (one case, 3.68s), and the controller reports the same original prefix through
  that node passed (143 cases, 49.33s) without concurrent SQL-suite execution.
  The combined run remains failed evidence; contention is a hypothesis, not a
  demonstrated cause. Root's separate diagnostic and integrated gate own that
  remaining assessment. It is not a demonstrated defect in this bounded source.
- Preservation of all 206 prior dirty paths, unchanged Git/index state, complete
  cross-task async/guest regression acceptance, and final integrated acceptance
  remain controller responsibilities. The report establishes RED for the class
  defect and adult retry defect; it cannot establish test-before-guard chronology
  for every original negative guard retrospectively.
- Follow-on action-backed child approval, record authority, recall/export
  enforcement, reapproval, browser support, and installed/home readiness remain
  unverified and outside this verdict. Household-all staging is not child-safe
  approval. Pending capture authenticates persistence, not provider provenance.
- No source/test, Git, dependency, installed-state, credential, provider, robot,
  recording, network, or other real-system mutation was performed. The only
  authored file is this rereview report, created with `apply_patch`.

## Task quality

**Approved.** The prior defects and required evidence gaps have been addressed
without broadening production policy or the worker boundary. Approval is limited
to Task 1 pending capture; the controller must complete the separate integrated
acceptance and preservation gate.
