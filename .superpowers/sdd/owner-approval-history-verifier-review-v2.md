# Task3C2 corrective independent review

**Spec: Compliant. Quality: Approved.** This closes the bounded v1 findings on
the frozen bytes below; unchanged portions retain the v1 review's scope and
future-integration qualifications. No new Critical or Important issue found.

## Finding disposition

- **I1 closed.** `owner_approval_history.py`, `_decision_source`, now requires
  accepted event actor equal the signed staged actor before either interface can
  succeed. The new test pair covers absent/present grant support and the retained
  action-backed memory actor mismatch. Exact nullable equality is preserved.
  Qualification: in the with-grant variant, selection rejects support-table input
  independently, so that assertion is **not** evidence of actor validation. The
  no-support selection case and both full-verifier cases are the relevant proof.
- **I2 closed.** `_undecided_source` now enforces pending all-null transition
  metadata, expired exact datetime/actor and creation<=transition<=observation,
  and at/after-deadline transition when no closure exists. The former incorrect
  elapsed-expiry positive now uses EXPIRES. Added tests cover early/future/missing
  transition, malformed pending, and genuine signed pre-deadline closure. Original
  grant time remains distinct and has no invented freshness rule.
- **I3 closed.** `_verify_support` iterates every cancellation associated with a
  retained enrollment rather than selecting one. The paired coherent two-cancel
  fixture and conflicting-target cases in both orders test the final verifier,
  where retained enrollment support belongs; no false selection claim is made.
- **I4 closed.** A retained claim for an executed external source must be succeeded
  and reference the exact source receipt. Existing forward receipt consistency
  remains. Five invalid retained states are covered, paired with matching
  succeeded and independently absent claim positives. Pending/expired revocation
  paths and late receipt semantics remain unchanged.
- **M1 closed.** Prepared created_at must now be <=snapshot observed_at; the
  existing preparation-before-source positive remains allowed. The new negative
  isolates future creation while keeping local expiry ordering valid.
- **M2 addressed within pure scope.** Added actual signed memory.propose
  intended-stage/full-draft commitment agreement and mismatch pair. Actor and
  multi-cancel regression coverage above is now present. The generic signed-kind
  test remains useful only as signed display passthrough, and the corrective
  report explicitly retracts any producer-family interpretation. Real family
  producer/SQL tests remain later components, not evidence supplied by this test.

## Touched-branch review

The production delta is narrow: actor equality, undecided-memory shape/time,
executed-claim reverse consistency, prepared observation bound, and replacing
first-cancel lookup with an all-cancel loop. No change to signed request grammar,
canonical codec, pure key ownership, support selection tuple, missing-optional
support policy, public contracts, SQL or current authorization was introduced.
The added exact-type assertion narrows the already checked datetime for mypy;
it is not an alternative runtime acceptance path.

## Exact verified hashes

Read-only shasum results from review call `842f5a` matched all five:

```text
781ddfaa83642b485972b77facfde64c3ce9b8465798ac8776652223bdd875c4  apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_history.py
71d3302758e10e185dad9e039f7a2bc6d72ad9e8f68ee0cae398419c814cbc35  tests/unit/api/test_owner_approval_history_verifier.py
7e37c810a9c2cea80465055087a5e10942af82e59dfd86cc58ff8462c902d6fa  apps/core/src/tuntun_core/services/actions/approval_evidence.py
3ad6f1cbbbac718812a01bd4670dc2afa33d6c38bfe1cca44947f22f82626409  tests/unit/actions/test_approval_evidence.py
3d5cf0143532bd490099633d7a4b0d52ff746dd848d9f076ab167e0caad8757b  tests/unit/api/test_owner_approval_history_snapshot.py
```

## Evidence and caveats

Read the complete v1-to-v2 packet delta using the root-authorized no-index diff
(call `fb9d2d`, expected exit1), supplemented by the fully read v1 packet and
the complete appended corrective report. No test/import/SQL execution or source
edits by this reviewer. Only this report was written.

The updated author report now records final-byte489pass, five-file Ruff/format
and two-source strict success, all terminal; it supersedes the dispatch-time
pending-author-gates status. Per-finding RED/GREEN provenance is recorded there.
The existing unused LocalAuthentication mypy configuration note remains a known
informational qualification. Root's independent current-byte verification still
needs its own terminal acceptance record; this review does not substitute for it.

Cannot verify in this pure increment: real event writers/consumed authority,
two-stage SQL query completeness, private-body-free SQL, owner/consent fences,
projection/tokens/route/installed assembly, or Phase1 readiness. The Task5 authored
snapshot tests and their current corrective ownership were not modified here.

## Final test-only precision correction

**Spec Compliant / Quality Approved retained.** Read the exact reconstructed-v2
test-to-current delta in call `b84aef` (expected no-index exit1); no unrelated
source reopened, no imports/tests/SQL run.

- `test_reached_expiry_scalar_grant_still_has_exact_scope_and_actor` now uses
  decided_at=EXPIRES and proves the unmutated source/evidence/grant succeeds before
  changing grant scope. This removes the incidental early-expiry denial that
  previously masked the intended grant check.
- Actor mismatch selection now receives only stage-one source/evidence rows,
  while full verification independently receives optional grant support. This
  resolves the qualification in the I1 disposition above: selection failure can
  no longer be explained merely by a forbidden support-table input.
- The retained action-backed memory actor mismatch now also asserts stage-one
  rejection using its support-free row set. Both interfaces are directly covered.

Read-only hashes in call `893907` verify the new current verifier test:
`55c2741686e829de8347402d15d112de01db9d98948d8b0069cab90739f061cd`.
Production history remains `781ddfaa83642b485972b77facfde64c3ce9b8465798ac8776652223bdd875c4`;
domain remains `7e37c810a9c2cea80465055087a5e10942af82e59dfd86cc58ff8462c902d6fa`.
The earlier test hash is historical v2, not the current acceptance manifest.

Parent reports author's final489pass/Ruff/format terminal; root fresh pure56220
and strict99014 were live at dispatch, root Ruff067c07/format33e070 terminalpass.
This rereview does not claim terminal status for those pending root handles.
