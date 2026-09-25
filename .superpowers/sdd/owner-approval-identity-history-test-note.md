# Identity action history — authored/static checkpoint

Owned only new `tests/integration/actions/test_owner_approval_identity_history.py`
and this note. No production/existing tests/fixtures were edited. No imports,
collection, pytest, SQL or biometric/provider/live operations were executed.
This is NOT behavioral RED/GREEN or Task3 acceptance. Shared graph/SQL lane stays
with Task1; future first execution must distinguish fixture errors from RED.

## Real path and deliberate fixture seam

Read the complete identity test brief, Task3/composition requirements, result-hook
report, provider root acceptance and relevant actual callable contracts.
The production owner profile mapper does not expose an enrollment intent. Root
explicitly approved a test-only `_IdentityMapper` using existing generic
`MutationCoordinator`; this neither adds nor proves an installed HTTP intent.
It maps only a fixed enrollment intent and supplies actual typed draft/commitment/
local provenance. It never substitutes current authority or an enrollment result.

The fixture reuses `_owner_memory_runtime` for private migrated SQLCipher,
synthetic keys, real owner passkey/session authority and active child/guardian.
That helper owns factory cleanup in finally. Its unrelated initial child-memory
consent/request setup is retained, not claimed as enrollment authorization proof.
`test_owner_consent_views._receipt` seeds a genuinely HMAC-signed FACE consent;
both mapper and actual EnrollmentService call real current-consent admission.
This setup does not claim to test the consent-grant ceremony.

The generic coordinator receives real proposals, real prepared display cipher,
real owner session service, AtomicMutationScope and production action coordinator.
It creates the prepared row itself; no fake prepared row is inserted.
`test_owner_memory_mutations._verify` uses the existing real P256/WebAuthn ceremony
with actual bound passkey options/assertion and monotonic sign_count. Enrollment
authorization is not a manufactured AuthContext or always-success auth fake.

## Three authored witnesses

1. Prepare and issue real passkey grant; first prove no enrollment/event/consumption.
   Execute actual coordinator. A delegating observer of actual
   `SqlEnrollmentRepository.create` retains its returned exact EnrollmentSession
   without replacing the UUID/result. Open the signed event using real commitments;
   compare its ID with both that returned ID and committed enrollment row, original
   grant, exact consumed time, actor, receipt and request/action identity.
2. Prepare/issue normally, then call actual action coordinator inside a caller-owned
   AtomicMutationScope with a TEMP event-insert ABORT trigger. Assert generated row,
   consumed grant, exact receipt and executed proposal exist before rollback while
   event insertion fails. Snapshot the whole actual audit chain to preserve requested
   audit alongside other same-transaction effects. Finally rollback unconditionally,
   compare all original rows/audit bytes and prove temporary trigger absent on a
   subsequent factory UoW. The inherited fixture always closes the real factory.
   This is action-coordinator atomicity, not an outer prepared-state failure test.
3. Execute two legitimate same-child enrollments via separate real prepared/P256
   actions; require distinct actual IDs/grants. First run complete C2 history verify
   on the real unmodified graph. Inside one rollback-owned UoW, detach the first
   enrollment's auth_receipt_id to the second actual grant (schema-valid UPDATE).
   Run real stage1 authentication/selection and stage2 support loader; require BOTH
   signed IDs selected and exact wrong association visible, then strict verifier
   rejection. Restore exact enrollment tuples and original event bytes after exit.
   History-query observer requires SELECT-only fixed columns, no draft/display
   ciphertext/wrapped DEK or SELECT-star; listener removal is finally-protected.

No low-level event put, enrollment ID fabrication, trigger/FK disabling, broad
task scans or fake current-authority service. Captured observed_at is sampled
outside worker and shared by both selection stages. Existing C2/selector APIs
are sufficient for the association witness; its initial positive verification
must pass before any corruption rejection can be credited.

## Current API gaps / execution limits

Provider/carrier is accepted, but production runtime registration and central
accepted-action history/result propagation are not yet integrated. Those are the
expected missing behavior and remain root-owned upcoming Task2/3 source work.
The tests deliberately do not register a replacement provider or call event puts
to conceal that gap. No additional public API or fixture production seam is needed
by inspection. Any first-run fixture/API mismatch must be reported, not bypassed.

## Static evidence and freeze

Commands (exact owned test only):

```sh
.venv/bin/ruff format tests/integration/actions/test_owner_approval_identity_history.py
.venv/bin/ruff check tests/integration/actions/test_owner_approval_identity_history.py
.venv/bin/ruff format --check tests/integration/actions/test_owner_approval_identity_history.py
shasum -a 256 tests/integration/actions/test_owner_approval_identity_history.py
```

Initial static response bb975d exit0: `1 file reformatted`, `All checks passed!`.
Final response fe5278 exit0 after adding history-query observation:
`1 file reformatted`; `All checks passed!`; `1 file already formatted`.
Final test SHA256:
`c164639d06e2ba19d32e3195940ac397990a982561adf2d233756de9a140da98`.
All command responses terminal; no session/nested execution handle exists.
Files frozen for root main-read and eventual explicit runtime release.
