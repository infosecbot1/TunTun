# Durable Face Liveness Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development. Complete the scoped task with test-first implementation and independent review. Do not commit; current user constraints override historical commit steps.

**Goal:** Complete the existing Task 3 restart-safe SQLCipher challenge and transactional audit prerequisite without activating face identity.

**Architecture:** A binding-aware receipt facade owns UUID/step derivation and authenticates metadata independently of caller binding. The existing liveness service uses the same shared UoW/clock and preserves failure consumption; an internal factory registers the adapter before the UoW's first use.

**Tech Stack:** Python 3.12, existing SQLCipher/SQLAlchemy async UoW, existing HMAC commitments and audit ledger, pytest.

**Design source:** Already accepted identity-memory execution Task 3, especially the explicit durable-adapter paragraph and the biometric governance requirement. This plan reconciles internal seams with current source; it does not add a new product authority, ceremony, migration, or activation.

## Task 1: Complete durable challenge lifecycle and internal composition

- [x] Verify current baseline and preserve dirty source snapshots.
- [x] Add real SQLCipher restart/consume acceptance and observe RED.
- [x] Implement the scoped binding/derivation, transactional repository, service integration and factory.
- [x] Complete the specified defensive contract/rollback/concurrency acceptance tests.
- [x] Run focused and adjacent validation and static checks.
- [x] Obtain spec/quality review and resolve findings; root verifies final source.
- [x] Record scope-accurate completion, leaving changes uncommitted.

Accepted evidence: `.superpowers/sdd/durable-face-liveness-checkpoint.md` and
`durable-face-liveness-review-report.md`. Root's final selection passed 647 tests;
the review is Spec Compliant / Quality Approved with one tracked pre-existing
dependency-warning Minor and no blocking findings. Production remains inactive.

## Detailed task requirements

Read this first. Execute the remaining durable portion of accepted identity-memory
execution Task 3 (lines 3017–3332), not a new face product design. The source of
truth is the saved requirement that `identity_challenges` uses existing foundation
`idempotency_receipts`, authenticates deterministic steps and complete binding,
survives restart, and audits start/consume in the same transaction. The governed
face foundation and its latest transaction repair are already accepted.

## Global constraints

- Face and voice evidence personalize only. They never authorize actions.
- Production face activation remains `blocked_owner_acceptance`.
- Two distinct ordered steps from `blink`, `left`, `right`; maximum 10 seconds,
  with half-open success validity (`issued_at <= now < expires_at`).
- No new migration, schema, candidate storage, raw observations, frame/media,
  binding JSON, or unknown-person persistence. Keep migration chain through 0015.
- Exact receipt operation is `identity.face_liveness` (no version suffix).
- Use the existing application SQLCipher UoW factory and its shared transaction
  lock. CPU classification stays outside SQL. No nested factory entry.
- Use existing installed `.venv` and synthetic temporary databases/keys only.
  No network/install, model assets, camera, providers, Keychain, real data, service
  activation, staging or commits. Preserve every unrelated dirty file.

## Scoped files and interfaces

Modify `apps/core/src/tuntun_core/services/identity/face_liveness.py` and
`tests/unit/identity/test_face_liveness.py`; preserve the accepted exclusive-UoW
regression while adapting the test repository to the new internal interface.
Create:

- `apps/core/src/tuntun_core/adapters/sqlcipher/face_liveness_crypto.py`: typed
  scalar row/descriptor validation and purpose-separated commitments/derivation.
- `apps/core/src/tuntun_core/adapters/sqlcipher/face_liveness.py`: async repository
  facade, exact SELECT/INSERT/CAS transitions and same-UoW audit append.
- `apps/core/src/tuntun_core/bootstrap/face_liveness.py`: internal-only factory.
- `tests/integration/storage/test_durable_face_liveness.py`: real temporary SQLCipher
  integration and composition tests.

Update `docs/privacy/biometric-model-governance.md` only after completion, accurately
describing the durable prerequisite without claiming activation or Task 18 done.
Do not edit the large container/runtime/migrations or attach to installed services.

The public service operations stay `start(binding, *, now)` and
`verify(challenge_id, binding, observations, now)`; caller `now` remains ignored.
Change the service constructor to `(uow_factory, landmark_model, clock)`: remove
the independent service step generator. Repository creation owns challenge UUID
and keyed deterministic steps. This is an internal seam; search showed only unit
tests constructing the prior service. The test repository may own SequenceSteps.

```python
class FaceChallengeBindingMismatch(PermissionError):
    """Authenticated challenge metadata does not match the supplied binding."""

# Required repository methods:
async def create(*, kind: str, binding: ActionBinding,
                 issued_at: datetime, expires_at: datetime) -> FaceChallenge: ...
async def get_open_snapshot(challenge_id: UUID, binding: ActionBinding,
                            now: datetime) -> FaceChallengeSnapshot: ...
async def lock_open(challenge_id: UUID, binding: ActionBinding,
                    now: datetime) -> FaceChallenge: ...
async def consume_success(challenge_id: UUID, binding: ActionBinding,
                          now: datetime, *,
                          expected_snapshot_commitment: bytes) -> None: ...
async def consume_failed(challenge_id: UUID, reason: str,
                         now: datetime) -> None: ...

def build_face_liveness_service(*,
    async_uow_factory: AsyncUnitOfWorkFactory,
    clock: ClockPort,
    keys: Task1IdentityKeyBundle,
    landmark_model: LandmarkClassifierPort,
) -> FaceLivenessService: ...
```

The factory validates dependencies, builds the crypto/audit dependencies from
`keys.receipt`, `keys.audit_payload`, and `keys.audit_chain`, registers exactly the
`identity_challenges` facade on the supplied factory before its first use, and
returns the service sharing that factory/clock. It performs no I/O or activation.
Missing/late/duplicate registration fails closed; do not create a second factory.

## Row and cryptographic design

Use existing `commit_private`/canonical helpers with distinct versioned purposes
for binding scope, steps, immutable snapshot and row envelope. Receipt key IDs
must be bounded canonical ASCII; roots exact 32 bytes. Only the current key is
available: same-key restart works, unknown/rotated keys deny (no silent fallback).

Persist a UUID challenge as both `id` and `idempotency_key`. Store
`scope = 'face_liveness_v1:' + binding_digest.hex()` (81 ASCII characters), where
the digest commits every field of the complete canonical `ActionBinding`, including
parameter commitment and original action idempotency key. Never store raw subject,
household, binding JSON, or steps in scope. Use `first_seen_at` for issue time,
`expires_at` for the immutable <=10-second deadline, and `last_seen_at` equal to
issue time while open or consumption time while terminal. States are exactly
`open`, `succeeded`, `failed`.

Derive steps from a separate keyed commitment over the immutable descriptor
(challenge ID, exact operation, scope, key ID, issued/expiry times). Choose one of
the six ordered distinct pairs deterministically; bounded rejection over digest
bytes (<252, then modulo6) avoids bias, and no suitable byte fails closed.
The immutable snapshot commitment covers that descriptor plus derived steps.
`result_hmac_key_id/b64` authenticate the complete row envelope, including state,
last-seen time, all persisted identifiers/operation/scope/times, and derived steps.
Use constant-time comparisons and exact canonical encodings/types/lengths.

Read by primary challenge ID plus exact operation. Validate owned scalar results,
full row shape, canonical UUID/base64/UTC text, state/time invariants and MAC before
comparing the supplied binding scope. Reconstruct `FaceChallenge.binding` from the
caller only AFTER full binding equality is authenticated. No in-memory binding
map, invented binding, lookup across operations, arbitrary SQL object transfer, or
automatic insertion/upsert on read. Missing/corrupt/unknown-key rows fail closed.

Valid-but-mismatched binding raises `FaceChallengeBindingMismatch` only after row
authentication. The service closes the read UoW, then consumes the authenticated
original metadata as failed in a new UoW, retaining existing mismatch behavior.
Metadata-only failure consumption must not need or invent the original binding.
Unknown/corrupt row errors do not cause failure writes or inference. A mismatch
during final re-lock is consumed/audited as `face_challenge_changed` in that same
UoW; consumed rows are never transitioned again.

## Transaction and service behavior

Creation samples trusted issue time after UoW lock acquisition, inserts open row,
appends started audit, then service commits. Snapshot time is likewise sampled
inside the read transaction. After leaving the read transaction, reject mismatch
or expiry before classification; preserve binding-before-expiry error priority.
Classification stays bounded by the existing observation validator and outside
the transaction. Final time is sampled after final UoW entry. Re-lock and compare
immutable snapshot; enforce complete binding, ordered steps and half-open expiry.

Success and failure transition by a CAS matching the complete authenticated old
row (including open state/MAC/key/times/scope/IDs/operation); exactly one row must
change. Success additionally requires the expected immutable snapshot and current
binding, with `issued <= now < expires`. Failure permits expired rows but not
`now < issued`; use an allowlist of existing failure reason codes. Recompute and
store terminal MAC and time. No reopening, renewal, consumed replay or upsert.

Append the corresponding controlled start/success/failure `AuditDraft` through
`AsyncAuditLedger.append` on the SAME UoW after mutation, before service commit.
An audit or commit failure must roll back both row and audit. Public fields contain
controlled codes and an opaque challenge correlation/pseudonym only; private audit
payload commitment uses the audit-payload key. No observations, steps, person IDs,
raw binding or error text in the public audit. Cancellation/scalar control flow
must propagate, with no second transaction or best-effort success.

## Required TDD and acceptance

1. Add the real-storage restart test first using existing
   `tests/integration/storage/conftest.py::migrated_database` and
   `tests/identity_support.py::task1_test_identity_keys`. A minimal classifier
   returns the supplied bounded step tuple. Construct service via the new factory,
   start; shut down factory; construct a NEW factory and service with same keys;
   verify using original returned steps; assert accepted evidence, one succeeded
   receipt and exactly two audit rows. A second verification denies consumed.
   Observe RED before implementation (missing factory/repository).
2. Add passing implementation in the scoped files. Adapt the existing unit fake
   to repository-owned steps/binding-aware lookup and keep all prior coverage,
   particularly the non-nested failure transaction cases.
3. Add independent acceptance tests before their covering code as needed:
   complete-binding mismatch denies before inference, consumes original valid row,
   and records one failure audit; initial/final boundary expiry; concurrent verify
   permits exactly one success/audit; reordered steps consume failure; unchanged
   challenge steps/snapshot across new factory; fresh trusted time after lock wait;
   rollback on audit failure during start and terminal consumption; malformed or
   wrong-key metadata denies without inference/transition; no foreign-operation
   row access; no renewal/reopening of consumed row; static retention assertion
   that public audit/store metadata contains no supplied observations/raw binding.
   Use isolated synthetic DB/fixtures and defensive contract assertions only.
4. Validate the builder uses the supplied factory, allows no registration after
   factory use, and does not call clock/landmarks or external dependencies during
   construction. Schema revision/table inventory must stay unchanged.
5. Run full focused/adjacent tests once, then Ruff/format, strict mypy on all
   changed production modules, compile and diff check. No dependency install.

Exact core validation command:
`.venv/bin/python -m pytest tests/unit/identity/test_face_liveness.py
tests/integration/storage/test_durable_face_liveness.py tests/unit/identity/test_face_consensus.py
tests/unit/identity/test_face_enrollment.py tests/security/test_face_retention.py
tests/security/test_face_template_crypto.py tests/security/test_face_model_governance.py
tests/security/test_face_presentation_attacks.py tests/acceptance/test_face_calibration.py
-q --tb=short`.

## Report and boundaries

Write full implementation/TDD/results/self-review to
`.superpowers/sdd/durable-face-liveness-report.md`. Return status and short results.
Do not mark whole Task 3/18/Phase 1 complete. Active-grant/context admission,
enrolled-template reads, current-turn handoff and real model/physical acceptance
remain subsequent work. Root will review the actual scoped diff and rerun tests.
Pre-task source/test/governance snapshots are in
`/private/tmp/tuntun-durable-liveness-before.TZRKZU` for cumulative dirty preservation.
