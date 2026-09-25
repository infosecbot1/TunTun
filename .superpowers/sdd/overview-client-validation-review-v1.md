# Overview client validation — independent review v1

## Verdicts

- **Spec compliance: compliant implementation; one minor test-isolation deviation.**
- **Code quality: approved with a minor nit.** No Critical or Important findings.
- **Whole bounded increment: integration-ready subject to root's independent
  full-admin/typecheck/lint/build and dirty-baseline preservation gates.** The two
  source/test files and formal design/plan form a coherent, narrowly scoped repair.
  This neither implements backend Overview GET nor changes the accepted owner-read
  count or establishes full Phase 1 completion.

## Findings

### Critical

None.

### Important

None.

### Minor

**M1 — Upper-active-count fixture also invalidates total count.**
`apps/admin/src/api/owner-console-client.test.ts:972` supplies both active=17 and
total=17. The brief/plan asks other individual fields to remain valid; total=17
means this row can reject solely on the total bound. Use total=16 for the active
maximum+1 fixture, retaining the separate total=17 and active>total cases. Note
that the active upper bound is logically redundant with total<=16 and active<=total,
so no wire fixture can isolate that predicate while preserving both invariants;
do not claim such independent predicate coverage. This is not a production defect:
the implementation explicitly checks the correct active bound.

## Evidence and scope

Read the full task brief, formal design, formal implementation plan, implementation
report and exact before-image review packet. Did not use HEAD as the dirty-change
baseline. Current source hashes match the report:

- client: `d2ae2d30b8ebd5f0ff72a3d3bf76c9ff735042b9dc0a642b12bf579e30e3496e`
- tests: `5d0c7d77d85c84a14d9f941f3befe3fa042ea6def574a749a623c38c7e9ec285`

The production diff changes only the overview predicate after its existing exact
five-key check (`owner-console-client.ts:1537–1560`). Strict bounded checks precede
the numeric relation, so Number(...) does not introduce input coercion. Health is
an exact value comparison. Bounds, relation and zero acceptance match unchanged
`apps/core/src/tuntun_core/api/profile_consent_dtos.py:122–133`.

Named unchanged-helper check: inspected `isAwareRfc3339Timestamp` at client:1730
and its regex at :1478 to verify aware numeric offsets, calendar validity and
fractional-second handling; inspected `isBoundedSafeInteger` at :1785 to confirm
nonnumber rejection before the Number comparison. The before-image/packet confirms
these helpers were not changed. No helper repair or broadened review proposed.

New tests use real authenticated client reads and canonical synthetic responses.
They cover count bounds/types, active>total, exact health, malformed/unaware/
impossible timestamps and exact-key failures; positives retain zero/max counts,
all health values, Z and positive/negative offsets, leap day and fractional seconds.
Fractional/unsafe numbers correctly expect the earlier canonical-JSON error rather
than forcing the overview decoder error. Existing session/auth/no-store/canonical
handling is outside the changed predicate and unchanged by this packet.

Author-reported evidence: behavioral negative-count RED (15605, exit1), full client
68-test GREEN (59881, exit0), TypeScript (17228, exit0), scoped lint (99069, exit0),
no warnings reported. These are author evidence, not independent reruns here.
No concrete remaining uncertainty justified duplicate test execution. Root's
independent wider gates were running separately; this review does not assert their
outcome. No source/tests/schema/helper/dependency/backend edits performed.

## Final M1 closure rereview

M1 is closed. Current test line 972 uses active=17,total=16. The separate total
upper-bound and active>total fixtures remain. The updated author report correctly
acknowledges that active<=total must also fail here; it does not claim impossible
independent-predicate coverage.

Verified final client SHA256 unchanged:
`d2ae2d30b8ebd5f0ff72a3d3bf76c9ff735042b9dc0a642b12bf579e30e3496e`.
Verified final test SHA256:
`30cbb7d3451f05f23f40efac689646fa746d93ae1b018a7e227fa74fa17778e3`.
A read-only in-memory reverse substitution of that single fixture from total=16
back to total=17 exactly reproduces the reviewed v1 test hash
`5d0c7d77d85c84a14d9f941f3befe3fa042ea6def574a749a623c38c7e9ec285`.
This confirms the entire v1→final source delta is the stated one-line correction;
no HEAD-relative diff or duplicate tests were used.

Updated author evidence: final client 68 passed (82965, terminal ca344c, exit0,
4.38s); scoped lint passed (83157, terminal efaa79, exit0), no warnings reported.
These remain author-reported runs; root independently owns the fresh final admin
gate and preservation checks.

**Final verdicts: SpecCompliant; QualityApproved; bounded four-path increment
approved on review, with no outstanding Critical/Important/Minor findings.**
Final integration acceptance remains conditional only on root's independent
verification/preservation gates. Scope limitations above remain: no backend
Overview availability, schema/helper/auth changes, or full Phase 1 completion.
