# Owner identity reads — independent final integrated review

Date: 2026-09-20. Review scope: the twelve owned Python files in
`owner-reads-final-integration-review.diff`, against the complete owner identity
reads design, implementation plan, and enrollment projection design input.
Base/head supplied for this uncommitted slice is
`f779ee813929fdcf142d4adc681d2704c83f3a09`; the cumulative package uses exact
pre-task backups for the three existing files and `/dev/null` for nine additions,
so unrelated earlier work is excluded.

## Strengths

- **One production authority and dependency graph.** The existing runtime creates
  its auth ports once, passes the same household/factory/clock/keys/ports to the
  read builder, and retains the exact returned bundle
  (`apps/core/src/tuntun_core/bootstrap/owner_mutations.py:103`). The builder
  rejects incomplete or split authority across all five auth slots before
  constructing the source (`apps/core/src/tuntun_core/bootstrap/owner_read_views.py:34`).
  Its passkey wrapper enforces installed household scope; the sole existing
  passkey-service change calls current session/credential authority before
  credential projection in the same transaction
  (`apps/core/src/tuntun_core/services/auth/owner_passkeys.py:1001`).

- **Metadata reads authorize before accessing scoped metadata.** Exact input
  validation precedes UoW entry. Time is sampled after entry, production authority
  is required, exact returned context and half-open validity are checked, then
  SQL and label projection occur
  (`apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_views.py:116`).
  Successful metadata reads explicitly roll back; the existing async/sync UoW
  exit path also cleans up exceptional reads. Real SQL tests observe authority
  rejection before metadata SQL and exception rollback.

- **Bounded keyset pagination integrates correctly with the async boundary.**
  The query preserves supplied filters, uses household scope and stable
  `(created_at,id)` ordering, and selects at most `limit+1`
  (`apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_snapshots.py:155`).
  Every selected row is shape/scope/order checked inside the worker. Validated
  immutable field tuples cross the boundary, avoiding the existing 64-record
  retention limit without changing that shared guard. All selected visibility
  checks precede any label decryption; only returned rows are decrypted
  (`apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_views.py:196`).
  The real limit-100 integration case selects 101 rows and verifies complete
  traversal with no lookahead decrypt
  (`tests/integration/storage/test_owner_metadata_views.py:295`).

- **Cursor privacy and authorization scopes match the reader.** The fixed
  version/time/UUID payload is entirely AEAD encrypted under the separately
  derived cursor key. Canonical token validation and stable principal, household,
  key identity, order and exact-filter AAD are enforced
  (`apps/core/src/tuntun_core/adapters/sqlcipher/owner_profile_cursor.py:93`, `:142`).
  Mutable idle expiry is deliberately excluded from AAD, while the reader checks
  current authority on every use. Invalid cursors fail before profile SQL and
  label decoding. The implementation makes no cross-request snapshot promise.

- **Labels retain current-version and Unicode fidelity through all layers.**
  The reader opens only the stored exact current profile version and constructs
  normal DTOs (`apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_views.py:128`).
  The narrowly scoped label/list validators preserve raw labels while delegating
  remaining normalization and strict validation to existing contracts
  (`apps/core/src/tuntun_core/api/profile_consent_dtos.py:136`, `:184`).
  Python, JSON, nested-list, export/delete reuse, real persona replace/clear,
  and HTTP detail/list assertions collectively cover the cross-task seam.

- **Enrollment reports historical workflow without reading payloads or current
  reminders.** The exact scoped template join and integrity flags retain binding
  evidence (`apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_snapshots.py:239`).
  Approval projection checks linkage and time rules, suppresses both schedule
  values after revocation, and derives child reminders from that enrollment's
  close time (`apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_views.py:236`).
  Real later approvals, expiry and revocation tests support the intended
  historical interpretation; DTO validation rejects malformed workflow times.

- **HTTP publication remains guarded.** The integration test obtains all four
  supported readers from the real runtime, checks all fifteen explicit unavailable
  operations, performs synthetic cryptographic login through in-process ASGI,
  checks exact labels, nonce rotation/no-store, sanitized unsupported 503, and
  revocation before final publication
  (`tests/integration/storage/test_owner_read_runtime.py:142`, `:439`, `:449`).
  Narrow inspection of the existing route helpers confirmed revalidation occurs
  after awaited source/result checks
  (`apps/core/src/tuntun_core/api/owner_reads.py:276`, `:292`, `:334`).

## Issues

### Critical

None found in the reviewed slice.

### Important

None found in the reviewed slice. No unresolved cross-task implementation gap
was identified beyond the explicitly retained delivery limitations below.

### Minor

1. `tests/integration/storage/test_owner_metadata_views.py:614`: carry forward
   the task-review coverage improvement for explicitly setting the subject
   reminder to NULL after approval and rereading the historical enrollment.
   The later-approval and arbitrary-reminder cases already pass through this
   behavior, and the production query does not select the reminder. This is a
   small missing test case from the design's minimum list, not an identified
   implementation defect or acceptance blocker.
2. `.superpowers/sdd/owner-reads-task-3-report.md:139`, `:162`, and the other task reports
   disclose inherited LangGraph deprecation and mypy unused-override diagnostics.
   These remain unrelated tooling cleanup; they do not justify suppression,
   dependency installation, or unrelated source changes in this slice.

## Verification evidence and limits

Read the complete design, plan, enrollment projection input, changed production
implementations and new tests, cumulative change scope, and all four task review
outcomes. Narrow existing-interface inspections addressed normalization/JSON
validation, context constraints, storage-time canonicalization, UoW exceptional
cleanup, enrollment DTO/storage constraints, and route publication ordering.
This did not expand into a review of the 127 earlier dirty paths.

Independently checked SHA-256 for all twelve current Python files; every value
matches its frozen task-report hash. Task gates report 54 cursor tests, 211
reader-plus-regression tests, 226 composition-plus-regression tests, and 50
label-contract tests. Those overlapping counts are evidence from their reported
runs, not additive or independently rerun totals. No duplicate broad suite or
focused behavioral probe was run by this reviewer because inspection left no
concrete unanswered behavior requiring one.

Root supplied completed frozen-source verification evidence after the source
review (terminal sessions 6388 and 82162, both exit 0):

- The planned seventeen-module matrix plus three existing async-boundary
  regression nodes completed with **510 passed, 1 inherited LangGraph warning
  in 291.07s**.
- Fresh Ruff check passed all twelve owned files; format reported twelve
  formatted files; compileall exited 0. Strict mypy passed all seven production
  modules with only the existing unused `LocalAuthentication` override note.
- All twelve post-run hashes match the run-start and frozen task-report hashes.
  Root's preservation audit found 124 of the 127 earlier dirty files byte-identical;
  only the three explicitly authorized source overlaps changed. The 138 current
  changed paths comprise the 127 prior paths, nine new Python files, and two
  design/plan documents, with no unexpected changes. HEAD remains the stated
  commit, index is empty, and diff-check exited 0.

These are root-executed verification results, not reviewer-executed tests. The
durable root record is `.superpowers/sdd/owner-reads-root-verification.md`.
The final Task 3 gate is also Approved, completing all four task gates.

## Assessment

**Integrated slice acceptance: Approved.** The implementation coherently connects the
four intended sources and preserves the authority, confidentiality, boundedness,
exact-label and route guarantees across task boundaries, with the completed
510-test root regression and static/preservation checks supporting acceptance.
The two documented minor items do not block this assessment.

This is not merge, release, installed-console, Group 1, full Phase 1, or project
completion approval. Fifteen sources remain unavailable; inactive/revoked
visibility remains an unanswered policy decision; child days=365 remains an
explicit DTO compatibility gap; installed transport and real hardware/user
ceremonies are not demonstrated by synthetic SQLCipher and in-process ASGI.
No production data, secrets, hardware, listener, network, installation or git
write was used. Review-only filesystem mutation is this report.
