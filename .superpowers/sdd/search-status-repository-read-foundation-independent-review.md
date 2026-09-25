# Search Status repository installation/read foundation — independent review

2026-09-23. SOURCE-ONLY review of the frozen dirty-before/final delta. Disposition:
**WITH FIXES: Critical 0, Important 1, Minor 0.** This is review of the staged
installation/read foundation, not acceptance of full Task 3 or production activation.

## Authority, scope and evidence

Reviewed the exact implementation brief, accepted blueprint sections 2–6 and
section 10 selection/state/closed-event rules, design acceptance, coverage test
supplement, actual `0023_search_status_lifecycle` migration, actual synchronous
accounting/receipt verifier interfaces and implementation report. Read the complete
898-line repository and 2,079-line persistence test, its exact before-image delta,
and supporting canonical parser, UTC storage, operation-key and UoW source.
No applicable `AGENTS.md` was found in the ancestor paths or scoped tree search.
Used the requesting-code-review review criteria and verification-before-completion
evidence discipline. No subagents were created.

The review used shell reads, search, diff/cmp and SHA-256 hashing only. No Python,
imports, collection, tests, SQL, Node, dependencies, process discovery, Git writes,
external access, installed data, credentials or application execution occurred.
Only this review file was written, using apply_patch.

Independently checked frozen SHA-256 values:

| Artifact | SHA-256 |
| --- | --- |
| implementation brief | `2dc5bee2e48aa11e55cf939610203dddee776f3ff0c4a8ff2f31c05a896a263f` |
| repository source | `78134f4dfd9531679eed9630324f9fd33acd3d14d8e3a8054e3445465639fe7c` |
| final persistence test | `2a57305e4924db03290afd44adcf05d67c2bb4d2d936f164591af3fbcde7ab1c` |
| test before-image | `0f1c4bd8b50c5949cc2474291b3c0a4471555fcce42e5c78ad61da9f1fddea5a` |
| scoped patch | `417f679f91cc97b34e71d2df8c8365901e0890d68ac5c8b7185d35be863e4a2b` |
| final author report read | `01fc54e27a59a988c37e77cfe57f31177d713776e6204b901a9934701ec820a3` |

The patch was compared with a freshly generated concatenation of the new module
against `/dev/null` and the exact before-image-to-final test diff; it matches.
This review does not substitute an unrelated HEAD delta for the assigned changes.

## Strengths and contract checks

- Installation (`search_status_repository.py:226`) stays in the caller UoW.
  Fresh coverage rejects committed index/current/watermark remnants. Independent
  route and receipt streams use fixed 256-row binary keyset pages with the empty
  initial cursor and full-prefix candidates. Canonical full keys and the existing
  bounded parsers authenticate every candidate; there is no UUID-shaped filtering
  that hides malformed suffixes.
- The route pass verifies authentic accounting and inserts only legacy revision-0,
  null-discriminated annotations. The receipt pass independently authenticates and
  binds existing receipts. The reverse scan reopens exact source relationships;
  counts supplement the bidirectional checks. The first reverse page has no BLOB
  lower-bound predicate, so malformed text keys cannot disappear below its cursor.
- The complete marker is written only after complete verification. Complete-marker
  startup validates without repairing or relabeling; recorded installation counts
  are not treated as lifetime totals. Installer INSERT/UPDATE calls intentionally
  retain raw write failures so caller rollback can be exercised.
- Selection (`:361`) samples its clock once, validates coverage and household/current
  pointer agreement, orders new candidates by bounded admission sequence before
  considering legacy issue time/UUID bytes, and verifies duplicate current/index
  metadata. Empty retained watermarks remain intact. The exact selected receipt key
  must agree even with a null pointer; selection never binds a late receipt or
  splices an older answer into newer evidence.
- `_status_row`, `_accounting`, `_receipt` and `_prove` validate exact primitives,
  canonical stored times, closed phases and real source bindings before constructing
  frozen/slotted evidence. Actual verifier functions preserve financial provenance
  and the success-only receipt contract. Outstanding and conservative accounting
  without receipts are supported without invoking the success-only receipt path.
- Current/index issue-time agreement is reopened; retained active annotations cannot
  silently lose their current owner; validation requires succeeded settled accounting
  and its real time. Answered/rejected require the matching verified receipt outcome.
  Gate B-dependent terminal states remain typed pending recovery under the enforced
  null audit slot. No fake mutation/ownership API or startup activation is introduced.
- The exact test delta preserves the prepared behavioral assertions and authentic
  reserve/route/consume/call/settlement/receipt producers. `_select` checks exact data
  shape inside the worker, transports explicit primitive tuples, and reconstructs
  evidence outside `run_sync`; it does not weaken the UoW or key contract. The two
  257-source tests retain real page-boundary SQL failures and rollback assertions.
  The eight final metadata corrections have corresponding negative source cases;
  they are correctly described as corruption tests, not positive new-writer proof.

## Findings

### Critical

None identified in this scope.

### Important I1 — deferred SQL read failures escape the closed source boundary

**Location:** `apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py:134–140`.
Concrete consumers include coverage at line 440, prefix pages at 470–475, reverse
inventory at 306–314, household inventory at 345–350, and exact-key lookup at 507.
The current execute-failure test is
`tests/integration/search/test_search_status_persistence.py:1885`.

`_read` catches `SQLAlchemyError` only while `exec_driver_sql` constructs and returns
its `CursorResult`. All result consumption (`fetchone`, `fetchall`, `first`, `all`)
occurs after that `try` has exited. The actual UoW returns the connection's live
`CursorResult` directly (`unit_of_work.py:147–152`), so it does not materialize or
translate those later failures on this module's behalf. A database error while
stepping/fetching a result therefore escapes as a raw SQLAlchemy exception instead
of `SearchStatusSourceUnavailable('accounting_unavailable')`. This affects both
selection and installer reads, including complete-marker validation. The existing
test renames the coverage table and fails at execution; it cannot detect this path.

**Contract basis:** brief “Read selection requirements” requires content-free typed
translation of source errors; blueprint section 3 forbids raw parser/SQL exception
bodies. The implementation report also claims read-side SQL errors are translated.
Deferred read failure violates that boundary even though the transaction still
fails closed and no affirmative evidence is returned. No runtime reproduction is
claimed by this source-only review.

**Bounded correction:** execute and consume each read result within the same
`SQLAlchemyError` translation boundary, using small read-one/read-many helpers or
an equivalently narrow internal mechanism. Preserve bounded page limits. Do not
blanket-wrap installer writes: its injected INSERT/UPDATE failures must continue
to reach caller-owned rollback unchanged. A public selection wrapper may protect
that method, but installer read consumption needs protection too.

**Focused RED/GREEN obligation:** with the genuine synthetic fixture and original
UoW, inject a failure that occurs only after successful SQL execution, during result
consumption. Exercise the coverage mapped result, an exact-key/single-row read, and
a paged installer read (preferably after tentative index work). Require exactly the
closed unavailable reason, no raw SQL/error payload, unchanged read state and
rollback of tentative installation. A narrow delegating result fault-injection seam
is appropriate; it must not replace financial/source producers or invent positive
new-operation proof. Retain the existing raw installer write-failure assertions.

### Minor

None identified. No speculative style changes are requested.

## Runtime attribution and acceptance limits

The final author report records persistence handle 43450 exiting 0 with 58 cases
in 195.55 seconds, affected accounting/receipt/route handle 1075 exiting 0 with
126 cases in 42.90 seconds, and passing Ruff/format/source-aware mypy. These are
**author-reported runtime results**, not independently executed or observed tests
by this reviewer. The report transparently records the brief mypy/test overlap and
subsequent terminal outcomes; this reviewer did not claim or use that runtime lane.

Positive actual new-operation integration remains deferred as explicitly authorized:
real start/CAS/private permits/source writers, original-UoW acknowledgement, removal
and recovery owners, Gate B, bootstrap and consumer integration are still required.
That staged evidence gap is not mislabeled as a defect in this read-foundation brief,
nor waived for full Task 3 acceptance. No fabricated new-operation happy path is
requested. Root reported its separate combined test gate in progress during review;
this report makes no claim about that gate's result.

**Assessment:** accept the installation/read foundation only after I1 is corrected
and its focused deferred-fetch regression is observed RED/GREEN, followed by the
proportionate final checks and frozen-delta rereview. No other Critical, Important
or Minor finding was identified in the assigned source delta. This review does not
authorize production activation, migration execution, writer integration shortcuts,
or a full Task 3 / home / Phase 1 completion claim.
