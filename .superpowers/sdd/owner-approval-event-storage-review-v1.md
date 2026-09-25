# Task3D event-storage independent review v1

## Verdict

- Spec compliance: **Approved**, conditional only on the prescribed full SQL gate
  reaching terminal success on the frozen three-file packet.
- Code quality: **Approved**, with the same pending-gate qualification.

No Critical, Important, or Minor source/test finding was identified in the
before-relative packet.

## Review findings

None.

## Evidence reviewed

- Read the complete Task3D brief and author report, including the test-authoring,
  callable RED, focused GREEN, static-gate, and live full-gate appendices.
- Read the complete 990-line before-relative packet and the frozen current source
  with line numbers. Root reported that all three frozen hashes match the author
  packet; this review did not independently rerun tests, imports, or SQL.
- Checked the actual migration0022 table shape: each namespace has a composite
  `(request_id, request_version, record_kind)` primary key, request-envelope FK,
  finite decision/closure kind check, bounded payload/key/MAC grammar, and the
  retained no-update trigger.

## Spec assessment

The implementation satisfies the storage-only boundary:

- `ApprovalEventEvidencePort` extends the unchanged request-only protocol with
  exactly the four adopted event methods; it introduces no factory, clock,
  authority, reader, or commit/rollback surface
  (`approval_evidence_port.py:31-44`).
- Both synchronous methods require the exact frozen event type. Both asynchronous
  wrappers perform exactly one `run_sync` call and return the worker's `None`
  result without opening or completing a transaction
  (`approval_evidence.py:282-311`).
- `_event_slots` revalidates the incoming model before using its key, loads the
  real owning source and request, authenticates and source-matches that request,
  and checks the incoming request commitment before reading or acting on event
  slots (`approval_evidence.py:342-353`). No format0 upgrade, request generation,
  or missing-request fallback exists.
- Every present decision and closure row is opened with its correct purpose and
  rechecked against the authenticated owning request. Unknown kind/version,
  duplicate logical slots, malformed envelope, wrong key/MAC/purpose, or invalid
  decision/closure chronology fails before either slot can be inserted or replayed
  (`approval_evidence.py:354-378`). This includes corruption in the opposite slot.
- A decision slot is insert-only and permits only exact model equality on retry.
  A closure-only history blocks a new decision; an existing exact decision may be
  replayed even after its later closure, as required (`approval_evidence.py:282-290`).
- The first closure is immutable. Incoming linkage and request-relative time are
  validated before no-op handling; an earlier closure or a closure predating an
  original decision fails, while a same/later valid invalidation preserves the
  first stored bytes (`approval_evidence.py:292-301, 376-377`).
- Request-relative bounds are exact and clock-free. Decisions require
  `created_at <= reviewed_at < expires_at`; closures require
  `closed_at >= created_at`. The domain model retains grant-before-review and
  accepted-action equality, while direct memory can retain a pre-creation grant
  (`approval_evidence.py:313-340`).
- Enrollment-aware storage requires a local accepted `identity.enroll` decision
  with nonnull result ID and receipt, and rejects enrollment IDs on all other
  requests. Direct memory requires its signed actor to equal the signed target
  (`approval_evidence.py:328-340`). It does not claim that the actual enrollment
  result producer exists.
- Inserts use the caller's transaction and the existing immutable schema; there
  is no `OR REPLACE`, `OR IGNORE`, update, deletion, nested UoW, detached task, or
  commit/rollback ownership in production (`approval_evidence.py:380-395`).

## Test-quality assessment

The synthetic SQLCipher suite provides meaningful storage evidence rather than
substituting for semantic writers:

- Real staged and authenticated action/memory requests cover local/external
  accepted actions, action-backed/direct memory approval and rejection,
  enrollment storage shape, all closure causes, exact retry, and conflicting
  immutable fields (`test_owner_approval_event_storage.py:158-236`).
- Decision creation/deadline equality, direct pre-creation grant time, closure
  creation boundary, post-expiry closure, exact owner/key/version/commitment and
  request-aware enrollment/direct-target cases are explicit
  (`test_owner_approval_event_storage.py:268-373`).
- Format0, missing/malformed request, source drift, and a genuine second signed
  request cross-link are exercised in rollback-only real UoWs. Both insertion and
  retry forms retain exact original source/request/event bytes after rollback
  (`test_owner_approval_event_storage.py:376-511`).
- Both namespaces, both slots, and same/opposite-slot retries cover bad MAC, key,
  purpose, canonical encoding, outer kind, inner owner/key, request commitment,
  and time. The corrupt row is preserved unchanged during each denied operation
  (`test_owner_approval_event_storage.py:514-595`).
- One-real-`run_sync`, synchronous post-insert failure, actual async cancellation
  with deterministic worker release/drain, caller-owned joint commit/rollback,
  schema rejection and the real immutable trigger have direct witnesses
  (`test_owner_approval_event_storage.py:598-802`).

The tests deliberately use pending source fixtures and synthetic grant/claim/
receipt/result identifiers only as storage values. Their comments and report do
not misrepresent these as actual transition authority or producer acceptance.

## Cannot verify / acceptance qualification

- The author report states that the prescribed combined SQL gate (handle `47602`)
  was still live. This review does not waive that gate; root must require its exact
  terminal output on the unchanged frozen packet before component acceptance.
- The report records focused 31-case GREEN, Ruff/format success, and strict mypy
  success, but I did not rerun them under the explicit review constraint.
- Actual coordinator, memory-decision, enrollment-result, and invalidation writers
  are intentionally outside Task3D. This review does not verify their transition
  authority, original grant/support facts, or call-site timing.
- The storage component does not prove the later two-stage history selector,
  current-owner/consent admission, GET projection, or installed composition.
