# Task3D event-storage test-plan review

## Spec judgment

Substantially compliant authoring plan; minor explicit coverage gaps below.
No concrete invalid positive fixture, chronology error, or inappropriate new
storage authority found. Production release is not blocked by a design conflict.
This does not approve unimplemented repository methods or count unexecuted tests
as RED/GREEN.

## Quality judgment

Approved for the authoring checkpoint, with the two minor additions below before
the final component gate. No Critical or Important findings.

## Strengths

- `tests/integration/storage/test_owner_approval_event_storage.py:38` stages real
  requests and authenticates their actual stored envelopes; synthetic event IDs
  are correctly limited to storage tests, not claimed as production transitions.
- Lines 208–235 preserve a prior decision through closure, deny a first decision
  after closure, and reject earlier incoming closure chronology. Lines 261–269
  correctly allow direct grant consumption before source creation and retain a
  post-deadline closure without inventing a human decision.
- Lines 376–413 authenticate corrupt same/opposite slots using real purpose MACs
  and retain existing immutability/FK constraints. Permitted raw inserts stay in
  rollback-only owned UoWs.
- Lines 462–502 own the cancellation task inside a protecting try/finally, always
  release the blocked real worker, cancel/join owned work, and verify unrelated
  committed evidence survives. No sleep-based race or fake successful callback.
- Lines 509–541 prove caller-owned source/request/event transaction behavior;
  lines 547–563 distinguish schema rejection from repository validation.

## Minor findings

**M1 — Incoming request corruption lacks the explicitly required cross-linked
request positive/negative pair.** At
`tests/integration/storage/test_owner_approval_event_storage.py:326`, the request
matrix covers marker0, missing, malformed bytes, and source drift, but not a
well-signed request envelope belonging to a second real staged request inserted
under the first source's legal outer key. The event corruption matrix tests an
event's inner key, which is a different link. Add rollback-only delete/reinsert
of the second real request envelope beneath the first valid source FK, then
assert insertion/retry denies and leaves both sources' committed bytes intact.
No disabled constraints or forged unsigned payload is necessary.

**M2 — First-event retry edges are not all isolated.** At
`tests/integration/storage/test_owner_approval_event_storage.py:188`, the conflict
matrix changes review time but not only original `grant_consumed_at`; at line175
different valid closure is tested strictly later but not at the exact retained
first-closure time. Add a memory decision whose only changed consumed timestamp
still satisfies `consumed <= reviewed` and must conflict; add same-time closure
with another valid cause/actor and require byte-preserving no-op. These distinguish
full decision identity from review-time identity and enforce the adopted
“at or after” first-closure boundary without broadening storage policy.

## Named risk checks

- Domain construction versus repository tests: actual
  `services/actions/approval_evidence.py:264–305` permits these positive three-cause
  inputs and intentionally leaves request-aware enrollment checks to storage.
  The direct consumed-before-created case respects the model's consumed<=review
  rule. The purpose strings in `_damaged` match actual signing at line515.
- Memory drift fixture: `tests/integration/memory/test_sql_memory.py:672–693`
  supplies personal sensitivity; changing it to household is real drift, and
  repository `adapters/sqlcipher/approval_evidence.py:194–214` checks the exact raw
  signed sensitivity, not merely its shared display band.
- Worker observation: `adapters/sqlcipher/async_unit_of_work.py:83,345–363` exposes
  the real replaceable instance method and validates synchronous worker results.
  The counting wrapper delegates to it, and the async API expected result is None.
- Schema: migration0022's version1/kind constraints, parent cascades and immutable
  UPDATE trigger agree with the raw test insert/delete approach. Synthetic event
  reference UUIDs require no nonexistent restrictive support FK.

## Cannot verify / qualifications

No imports, collection, SQL, tests or statics were executed. Future production
event methods, service-port conformance, real coordinator/memory/invalidation
hooks, consumed-context authority, and full-history verification remain outside
this authoring review. Formatting/fixture execution failures must be separated
from behavioral RED. No runtime warning output exists to grade at this stage.
The initial combined read was truncated inside the roundtrip/conflict section;
that cutoff section alone was reread with line numbers. Other source reads were
the bounded named checks above. No source/test files were changed by this review.
