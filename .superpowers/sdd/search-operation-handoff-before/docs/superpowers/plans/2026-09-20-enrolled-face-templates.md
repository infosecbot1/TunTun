# Authorized Enrolled-Face Templates Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development. Follow TDD and a fresh task review. Do not commit or install; existing user constraints take precedence.

**Goal:** Supply the accepted active-face coordinator with bounded, currently authorized encrypted enrolled templates and a scoped managed-buffer decryption boundary.

**Architecture:** A read-only facade joins approved templates with existing profile/enrollment authority in the shared SQLCipher UoW. The reader verifies current HMAC-valid face consent and guardian authority, produces a short-lived encrypted snapshot, and revalidates the complete set after detached work. The existing codec gains synchronous context-bound managed decryption for future use wholly inside the bounded matcher worker.

**Tech Stack:** Existing Python3.12, SQLCipher/SQLAlchemy UoW, ConsentService, RecordCipher, pytest.

**Design source:** Accepted identity-memory execution Task4, with actual source seams recorded in active-face-handoff-source-map.md. This reconciles internal read/decrypt interfaces only; no new public ceremony or protocol is introduced.

## Dependency order toward full Task 4

1. Authorized encrypted template reads and scoped decryption (this executable task).
2. Trusted attempt/current-session/media ingress, durable pre-capture liveness association and bounded matching.
3. Ephemeral current-turn handoff with real persona projection, revocation/cancellation coverage, actual registry/schema absence tests.
4. Separately specified physical capture/presentation protocol and governed model/physical acceptance before activation.

The list retains the full final-state requirement; completion of item1 does not complete Task4.

## Task 1: Authorized encrypted template read and revalidation

- [x] Revalidate the authoritative worktree and clean scoped baseline (24 tests).
- [x] Add real head-migrated encrypted SQLCipher round-trip test and observe RED.
- [x] Implement bounded read-only projection, current consent/guardian checks and nonrenewing revalidation.
- [x] Extend scoped codec decryption with honest managed-buffer cleanup guarantees.
- [x] Cover scope, expiry, revocation, resource bounds, registration and no-write invariants.
- [x] Run focused/adjacent checks and independent spec/quality review.
- [x] Root verifies actual final source and records scope-accurate acceptance.

Exact files, typed interfaces, state rules, test cases and commands are in the
implementation requirements below. No staging or commits.

## Detailed implementation requirements

# Authorized enrolled-face template read prerequisite

Read this first. Implement the enrolled-template read/decrypt dependency explicitly
required by accepted identity-memory execution Task 4. This is a prerequisite to
the active observation coordinator, not a replacement for it or an activation claim.

## Constraints and scope

- Face evidence personalizes only; it never grants action authorization.
- Production remains blocked_owner_acceptance. No camera, model asset, provider,
  Keychain, real database/key, network, dependency install, staging or commit.
- Use existing .venv and real temporary head-migrated SQLCipher only.
- Preserve all pre-existing dirty files. No migration or installed runtime change;
  current schema head remains 0015_owner_action_sessions.
- No unknown/candidate storage, passive discovery, observer write port, plaintext
  persistence/export/logging, new public route, or new physical capture protocol.
- Reader and revalidation share the application's existing AsyncUnitOfWorkFactory.
  Sample trusted time after UoW acquisition. No transaction across inference.
- Keep code split by contracts/orchestration, SQL projection, bootstrap, and codec.
Do not extend container.py. Identity repository changes are forbidden except the
two read-transport methods permitted by the narrow integration amendment below.

Create:
- apps/core/src/tuntun_core/services/identity/enrolled_face_templates.py
- apps/core/src/tuntun_core/adapters/sqlcipher/enrolled_face_templates.py
- apps/core/src/tuntun_core/bootstrap/enrolled_face_templates.py
- tests/integration/storage/test_enrolled_face_templates.py

Modify only:
- apps/core/src/tuntun_core/adapters/identity/face_template_crypto.py
- tests/security/test_face_template_crypto.py
- docs/privacy/biometric-model-governance.md (accurate prerequisite/lifetime note)

Report: .superpowers/sdd/enrolled-face-templates-report.md.
Root may add separate tests/docs concurrently; do not edit other files.

## Exact public internal interfaces

```python
class EnrolledFaceTemplatesDenied(PermissionError): ...

class EnrolledFaceTemplateReader:
    async def snapshot(
        self, *, household_id: UUID, model_version: str,
        subject_id: UUID | None = None,
    ) -> EnrolledFaceTemplateSnapshot: ...

    async def revalidate(
        self, snapshot: EnrolledFaceTemplateSnapshot,
    ) -> EnrolledFaceTemplateSnapshot: ...

def build_enrolled_face_template_reader(
    *, async_uow_factory: AsyncUnitOfWorkFactory,
    consents: ConsentReadPort, clock: ClockPort,
) -> EnrolledFaceTemplateReader: ...

# On existing codec, scoped synchronous context manager, not a raw bytes getter:
def decrypted_face_template(
    self, encrypted: FaceTemplateCiphertext, *,
    household_id: UUID, template_id: UUID,
) -> AbstractContextManager[bytearray]: ...
```

Define frozen exact typed EnrolledFaceTemplateSnapshot with household_id,
model_version, subject_id restriction, observed_at, expires_at, and templates (tuple).
Each returned authorized template must provide template_id, enrollment_session_id,
subject_id, encrypted: FaceTemplateCiphertext, and the immutable authorization
metadata needed to compare the entire selected set on revalidation: profile
version/authority generation/class/guardian identity+generation, the exact current
ConsentReceipt, template created/expiry timestamps, and enrollment creation/closure,
state/modality/consent/preallocated-template linkage. Avoid retaining profile
display-label/persona blobs. Add typed projection records as needed in this service
module; all values crossing run_sync must be owned scalar tuples/mappings, never
custom dataclass/ORM objects. Reconstruct typed records outside the worker.

Repository facade name: enrolled_face_templates. Its only operation is a bounded
read, e.g. list_for_scope(household_id, model_version, subject_id, now); expose no
insert/update/delete/decrypt method. The builder registers this facade on the exact
supplied factory before first use and passes the same factory/clock/consent service
to the reader. Require existing profiles and consent_receipts facades, and valid
callable consents.require_current_in_uow / clock.now, without invoking them during
construction. Duplicate/late registration denies through the existing factory.
Do not create a new UoW factory or new consent service.

## Read and authorization semantics

MAX_ENROLLED_FACE_TEMPLATES = 64 (at most 4 MiB plaintext at the existing 65536-byte
template bound); use LIMIT 65 and deny overflow, never truncate. Strict bound is
an internal resource ceiling, not a new household profile-count rule.
SNAPSHOT_SECONDS = 10. Model version is exact bounded nonempty str <=128 chars,
household/optional subject are exact UUIDs. Return an empty tuple if no eligible
enrollment exists; do not invent a Guest profile or materialize unknown evidence.

Read only current face templates joined to subjects and enrollment_sessions:
- requested household and optional exact subject; exact requested model version;
- template modality face, not revoked, created_at <= trusted now, nonexpired with
  half-open expiry if expires_at exists;
- subject active and not revoked;
- enrollment state approved, modality face, same subject, same consent receipt,
  exact enrollment ID and synthetic_template_id == template ID;
- enrollment closed_at must exist and satisfy created_at <= closed_at <= now.
  Approval ceremony expiry does NOT expire an approved adult template.
- Child (k2/n1) templates require a non-null unexpired hard template expiry; adult
  template expiry may be null. Do not use _enrollment_from_row's derived
  biometric_hard_expires_at as independent evidence; it is derived from template.
- Parse canonical UUIDs, UTC times, booleans and exact scalar types. Invalid selected
  metadata denies the whole read; no coercive str(object)/bytes(object).

Bound bytes before driver materializes them: select length/type metadata and bounded
CASE expressions (or a two-stage in-UoW metadata then exact bounded fetch). Enforce
FaceTemplateCiphertext limits: ciphertext17..65552, nonce24, wrapped DEK48,
root-key ID bounded canonical ASCII <=128. Use both SQL prefetch bounds and exact
Python validation; invalid relevant rows deny instead of silently disappearing.
The set is sorted deterministically by template ID and has unique IDs.

For every selected subject, call the real injected ConsentService
require_current_in_uow on this SAME UoW for ConsentPurpose.FACE. Require exact
receipt household/subject/purpose/granted, current validity, receipt ID == both
template and enrollment consent linkage, and membership in the profile's current
consent_receipt_ids. Existing service authenticates receipt HMAC and guardian
binding. Reload subject through profiles.get_scoped to obtain exact current
version/generation/class and compare to the SQL projection. For a child, also call
profiles.require_current_owner_guardian_generation and require equality with the
child's recorded guardian generation. No observer reuses an enrollment-era consent
without current verification. Do not catch cancellation/control-flow exceptions.
Controlled EnrolledFaceTemplatesDenied can wrap ordinary invalid-data/consent
denials, but don't swallow programming, resource or unrelated storage failures.

Snapshot expires_at is min(observed_at+10sec, all non-null template and consent
expiry times). Read-only transactions roll back/close; no audit, receipt, new row,
commit, cache or plaintext is created by snapshot/revalidate.

Revalidate rejects non-exact/wrong-shaped snapshot and expiry first using trusted
post-lock time; never trusts caller now. Reload the ENTIRE same bounded authorized
set in one fresh UoW and compare all template ciphertext/envelope/authorization
metadata, scope/model and IDs against the original. Added/removed/changed templates,
profile versions/generations, guardian authority, current consent, changed model or
expired/revoked state deny with controlled code. Do not silently refresh or renew
the original deadline. Successful revalidation returns the original valid snapshot
(or an exactly equivalent value retaining original times), not a new authority.
No nested UoW entry; share an internal in-UoW read helper for snapshot/revalidate.

## Scoped decryption

Extend SqlCipherFaceTemplateCodec with decrypted_face_template. Reconstruct and
validate the exact FaceTemplateCiphertext even if a frozen instance was bypassed;
reject wrong ID types and out-of-bound envelopes before calling RecordCipher.
Use EncryptedRecord with the first12 nonce bytes for data and last12 for DEK wrap,
and exactly the existing enrollment context: household, biometric_templates,
template UUID, face-template, schema1.0. Unknown root and context/authentication
failure deny normally. Never change existing encrypt behavior or record schema.

Keep the immutable bytes returned by RecordCipher.decrypt local; copy into an owned
bytearray, drop the local immutable reference promptly, yield only that buffer, and
overwrite it in finally on success or exception. Validate nonempty <=65536 plaintext
before yielding. This is a managed-buffer lifetime guarantee only: cryptography
creates immutable/native temporaries, so do NOT claim universal memory zeroization.
The future matcher must invoke this context wholly within bounded worker execution;
this slice must not add event-loop decryption, detached worker copies or a new cache.

## TDD and acceptance

Root baseline: 24 passed in test_face_template_crypto.py + test_enrollment_sql.py,
with one existing LangChain warning. Both modified code/test files were clean at HEAD.

First add a real encrypted SQLCipher round-trip test before implementation:
use tests/integration/storage/conftest.py::migrated_database (typed MigratedDatabase),
real existing identity facades/ConsentService and synthetic keys, seed an approved
child face enrollment with actual SqlCipherFaceTemplateCodec encryption and HMAC-valid
consent, then build reader BEFORE any factory use. snapshot exact household/model,
assert one ciphertext projection/no plaintext, decrypt with context manager and prove
returned bytearray is wiped on exit, and revalidate unchanged snapshot successfully.
Observe RED from missing reader/codec operation, then implement and observe GREEN.

Do NOT use tests.identity_support.migrated_sqlcipher_engine as real encrypted-store
proof: it uses sqlite+pysqlite and selected migrations despite its name. Its helper
_seed_child_face_consent in tests/integration/identity/test_enrollment_sql.py is useful
as a seed pattern against the real migrated engine. Prefer the existing actual
enrollment lifecycle (request/capture/calibrating/write/approve), or accurately seed
all relational fields without pretending fixture booleans are current consent.

Add focused cases before covering new behavior:
1. Other household, explicit wrong subject, wrong model, unapproved/revoked/expired
   template yield no eligible match; no subject/row write and no plaintext retained.
2. Missing/replaced/revoked/bad-HMAC consent and inactive/revoked/changed guardian deny;
   exact current consent and profile generation recorded.
3. Revalidation catches added/removed/changed authorized template, profile
   version/generation, consent/guardian revocation, ciphertext and expiry; exact
   10sec and earlier consent/template expiry deny; never renew.
4. 64 exact bounded templates allowed, 65 deny; oversize blob rejected before passing
   an oversized value across worker boundary. Use small synthetic inputs only.
5. Builder no-I/O, same factory, pre-use required facades and duplicate/late denial.
6. Fresh clock after lock wait; read and revalidate are separate non-nested UoWs.
7. Codec exact context/unknown key/invalid envelope/size rejects, successful and
   exceptional managed buffer wiping; no plaintext result or logging on denial.
8. Revision0015 unchanged; public reader has no write methods; row/audit counts do
   not change during reader/codec operations.

Use only defensive contract assertions, no exploit scripts or offensive probes.
Run focused tests while iterating; once ready run both new/changed tests plus
test_enrollment_sql.py, test_face_enrollment.py, test_face_retention.py and
test_durable_face_liveness.py. Then Ruff/format, strict mypy changed production,
compile, diff check. No installs. Report all exact commands, TDD outputs and limits.

## Completion boundary

Report only this read/decrypt prerequisite. ActiveFaceIdentityService, trusted media
ingress, liveness association, matching, ephemeral persona handoff and actual
capture/presentation/model/physical acceptance remain later tasks. Root will review
actual source and run fresh broader verification. Keep production inactive.

## Narrow integration amendment: immutable identity read transport

The first real64-subject test exposed the existing AsyncUoW captured-source4096
ceiling inside consent_receipts.latest. Root independently reproduced the focused
failure: 1 failed, 1 existing warning in1.62s. The existing profiles.get path runs
twice per subject (reader plus the mandatory real ConsentService), and latest also
returns a mutable dictionary across run_sync. The boundary retains mutable source
graphs until unlock; scalar tuple results need no terminal source retention.

Additionally permit a minimal change in
apps/core/src/tuntun_core/adapters/sqlcipher/identity_repositories.py:
only SqlProfileRepository.get and SqlConsentReceiptRepository.latest may switch
their worker return to owned scalar tuple-of-key/value pairs, reconstructing the
mapping outside run_sync before invoking the existing exact parser. A tiny shared
_row_to_items helper is allowed. Preserve existing SQL, parsers, denial behavior,
and all authorization semantics. Do not change generic transaction retention caps,
factory/scope implementation, omit current consent calls, or add cache/proxy UoWs.
This file was clean before the amendment, so review its scoped delta against HEAD.

The existing failing real64/65 boundary case is the RED for this integration repair.
Verify it plus identity/consent/revocation and generic transaction regressions; include
the additional source delta and rationale in the implementation report and review.
