# Enrolled matcher contract map — 2026-09-20

Status: bounded read-only investigation. This is not an implementation or an
acceptance claim. It covers only encrypted enrolled-template consumption and the
existing face matcher/model boundary. Session, media ingress, challenge association,
and persona publication remain owned by the root task.

## Bottom line

There is **no current production serialized face-template format, decoder, embedding
extractor, comparison implementation, or calibrated match threshold** to bind to the
new reader.

The current enrollment service accepts any non-empty `bytearray` up to 65,536 bytes
from `FaceEnrollmentMatcherPort.require_quality_consensus`, encrypts it, and records
only the separately supplied model version. The unit fake uses the literal bytes
`b"normalized-template"`; the real-SQLCipher reader fixture uses
`b"synthetic-face-template"`. Neither is a production encoding.

The existing `YuNetSFaceAdapter` is also not an enrolled matcher. Its backend receives
five frame views plus a lightweight `{model_id, revision}` value and returns complete
`IdentityEvidence` objects, including caller/backend-authored subject UUIDs and a
liveness boolean. It never receives or decrypts an enrolled template.

Therefore:

- Internal reader/decrypt/worker orchestration can proceed behind a narrow opaque
  matcher seam and can be proven with a clearly test-only deterministic backend.
- It must not be described as actual YuNet/SFace matching, production-ready matching,
  or end-to-end model acceptance.
- Actual matching cannot be implemented honestly without a reviewed model/runtime
  backend plus a canonical template and comparison/calibration contract. Inventing
  those in Task 4 would be an owner/model approval decision, not integration work.

## Evidence and current contracts

### Enrollment stores opaque bytes, not a defined embedding

- `apps/core/src/tuntun_core/services/identity/face_enrollment.py:175-182` defines the
  enrollment matcher only as observations followed by `require_quality_consensus(...)
  -> object`.
- `face_enrollment.py:373-384` accepts the returned object only if it is an exact
  `bytearray`, bounds it to `1..65_536`, encrypts it, and wipes that application
  buffer. There is no magic, schema version, dimension, dtype, byte order,
  normalization rule, or checksum validation.
- `face_enrollment.py:398-404` persists the opaque ciphertext with
  `model_version = activated.model_id + ":" + activated.revision`; the template bytes
  do not self-identify their format.
- `tests/unit/identity/test_face_enrollment.py:134-158` supplies
  `bytearray(b"normalized-template")` from the fake matcher.
- `tests/integration/storage/test_enrolled_face_templates.py:44,86-110` encrypts
  `bytearray(b"synthetic-face-template")` directly. The integration test proves
  SQLCipher/context round-trip and authorization, not encoding or comparison.

No `FaceTemplateEncoder` implementation or equivalent production encoder/decoder was
found in the bounded identity adapter/service/test surface.

### The accepted reader and codec are sufficient transport boundaries

- `apps/core/src/tuntun_core/services/identity/enrolled_face_templates.py:76-83`
  returns an exact household/model/optional-subject snapshot plus at most 64
  authorized encrypted templates.
- `enrolled_face_templates.py:143-174` samples trusted time and caps the snapshot at
  ten seconds, shortened by consent or template expiry.
- `enrolled_face_templates.py:176-195` reloads and exactly compares the authorized
  set; it rejects at `now >= expires_at` and returns the original deadline rather
  than renewing it.
- `apps/core/src/tuntun_core/adapters/identity/face_template_crypto.py:42-91`
  authenticates household/table/template/purpose/schema context, yields one managed
  `bytearray`, and overwrites that buffer on context exit. The decrypt call itself
  necessarily creates immutable/native temporaries, so this is not universal
  zeroization.
- `tests/integration/storage/test_enrolled_face_templates.py:334-353` already proves
  authorized encrypted round-trip and managed-buffer wiping on real SQLCipher.

The missing matcher must consume this exact snapshot. It must not add a plaintext
repository, cache, export, or observer write port.

### The current observation adapter is not a safe binding point

- `apps/core/src/tuntun_core/adapters/identity/face_yunet_sface.py:24-29` lets the
  backend return `Sequence[IdentityEvidence]`; thus the backend is currently trusted
  to author both `subject_id` and `liveness_accepted`.
- `face_yunet_sface.py:64-89` supplies no enrolled templates to the backend.
- `face_yunet_sface.py:110-128` calls the registry, then discards the returned owned
  activation object and passes only a new local `{model_id, revision}` dataclass to
  the backend. There is no model-file/runtime handle left in the call.
- `face_yunet_sface.py:93-100` clears frame owners in the coroutine's `finally`. On
  cancellation, the single worker thread can still be using the previously created
  memoryviews; the existing worker keeps its slot until native completion but does
  not own or delay cleanup of input arguments.
- `apps/core/src/tuntun_core/adapters/identity/worker.py:25-51` cleans only a late
  *result* supplied through its `cleanup=` callback. It has no owned-input/job cleanup
  contract.

Consequently, adding templates to the current `FaceBackendPort.observe` signature is
not sufficient. It would retain fake-ID authority, lose the governed activation
lease, and leave cancellation-time input ownership ambiguous.

### Governed model availability and ownership

- `apps/core/src/tuntun_core/services/models/registry.py:723-777` states that
  activation returns a caller-owned lease; `require_activated` enforces registered
  model ID and approved purpose, then verifies installed manifest-bound files.
- `registry.py:492-609` shows that the returned `ActivatedModel` owns verified file
  descriptors and must be closed. `load_with` verifies runtime reads and returns a
  signed receipt, but there is no face runtime/inference session implementation in
  the inspected surface.
- The current face adapter and enrollment service do not close the activation
  returned by `require_activated`.
- `models/blocked/face-yunet-sface.yaml:1-19` is candidate metadata only:
  `blocked_owner_acceptance`, runtime not installed, artifact hashes missing owner
  review, and `production_ready: false`.
- `tests/security/test_face_model_governance.py:9-20` requires that face remain absent
  from the production manifest.

So no production call can presently obtain a real accepted face activation from the
application registry. Synthetic registry objects in tests are valid only as contract
fakes and must not be counted as model acceptance.

## Precise viable internal integration seam

The smallest honest seam is an internal enrolled matcher whose public inputs contain
no caller-selected profile ID, model revision, liveness flag, or time:

```python
class AuthorizedEnrolledFaceMatcherPort(Protocol):
    async def match(
        self,
        *,
        household_id: UUID,
        subject_id: UUID | None,
        frames: Sequence[BoundedFrameHandle],
    ) -> EnrolledFaceMatch | None: ...

@dataclass(frozen=True, slots=True)
class EnrolledFaceMatch:
    subject_id: UUID
    template_id: UUID
    confidence_micros: int
    quality_micros: int
    model_version: str
    observed_at: datetime
    expires_at: datetime
```

Required implementation order and authority rules:

1. Acquire the constant `face-yunet-sface` through
   `registry.require_activated(..., "face_personalization")`; do not accept a caller
   model object or revision. The acquisition remains a caller-owned lease until the
   bounded job has really ended.
2. Derive the exact authoritative version from that lease and request
   `reader.snapshot(household_id=..., model_version=..., subject_id=...)`.
3. Submit one owned synchronous job to the single bounded worker. That job, not the
   awaiting coroutine, owns the activation lease, frame handles/views, every codec
   context, backend runtime/native arrays, and scalar comparison outputs until its
   `finally` completes. Admission/submit failure must close the not-started job;
   cancellation must leave the worker job alive with its slot until cleanup ends.
4. Inside that job only, enter each
   `codec.decrypted_face_template(...household_id, template_id...)` context and pass
   opaque template bytes to the eventual reviewed backend. Backend output may name
   only a bounded template ordinal plus scalar quality/similarity values. It may not
   return a UUID, profile, consent object, liveness decision, or `IdentityEvidence`.
5. Resolve any per-frame consensus over template ordinals. Map the winning ordinal to
   `snapshot.templates[ordinal].subject_id/template_id` in trusted code. Thus every
   returned subject is necessarily one of the authorized encrypted snapshot rows.
6. After worker completion, call `reader.revalidate(original_snapshot)`. Use the
   original expiry, sample/check fresh trusted time immediately before consuming the
   result, and discard on any change/expiry. Any later await by the active-face
   coordinator requires its own authority revalidation.
7. Return matcher evidence without a liveness boolean. The root-owned coordinator
   must combine it with the separately trusted, exact-challenge liveness result and
   its session/privacy/turn authorities. Only that layer may construct final
   `IdentityEvidence`.

The current `BoundedIdentityWorker.run` lacks the owned-job lifecycle needed by step
3. That is a concrete implementation prerequisite, not a model-format decision.

The eventual backend can keep templates opaque to the service layer, so orchestration
does not need to invent SFace bytes. However, until that backend exists, the port must
remain uninstalled and production composition must remain Guest-only.

## Tests possible without real assets

These tests can prove the integration plumbing using a deliberately named test-only
deterministic backend. They cannot prove SFace accuracy or production readiness.

1. **Real encrypted enrollment-to-known-match path.** Use the real SQLCipher
   `migrated_database`, real consent/enrollment ceremony, real template repository,
   `SqlCipherFaceTemplateCodec`, and accepted reader. A deterministic enrollment fake
   returns a test-only bytearray; the deterministic match fake derives the same opaque
   bytes from known frames and returns only template ordinal `0` and scalar scores.
   Assert the final UUID comes from `snapshot.templates[0]`, ciphertext differs from
   plaintext, no plaintext appears on the snapshot, reader revalidation succeeds,
   and row counts do not change during matching.
2. **Backend cannot forge identity.** Give the backend no UUIDs and no snapshot
   objects, only ordered opaque template views. Assert its bounded ordinal is mapped
   by trusted code; out-of-range ordinals fail closed.
3. **Unknown and ambiguous remain Guest.** Deterministic non-match, below-threshold,
   and tied/two-template outputs return `None`/Guest and perform no writes.
4. **Exact model binding.** A snapshot encrypted under another model version, a
   caller-authored revision, missing registry verifier, wrong purpose, closed/unverified
   activation, or registry version change fails before plaintext comparison. Track
   that the owned activation closes exactly once on success and failure.
5. **Post-await authority loss.** Revoke consent/template/profile authority, replace
   ciphertext, or advance the clock to the original deadline while the worker is
   blocked. Matching may finish internally, but revalidation must discard it.
6. **Worker-contained plaintext and cancellation.** Instrument codec-managed buffers.
   Assert decrypt is entered on the identity worker thread, buffers never reach the
   event-loop test double, and all are zeroed on success, backend exception, malformed
   template, and late completion after cancellation. Assert frames/model/runtime are
   not cleared/closed while the worker is still reading them, then are cleared/closed
   before its slot is released.
7. **Malformed opaque template.** The synthetic decoder rejects wrong header/length
   in-worker and all managed buffers are wiped. This proves lifecycle behavior only;
   it must be labeled a test format, not the production SFace format.

Do not replace the real encrypted reader with a plaintext fake in test 1, do not use
`tests.identity_support.migrated_sqlcipher_engine` as SQLCipher evidence, and do not
count a fake registry as owner/model acceptance.

## Decisions still required before actual matching

These are genuinely unspecified and cannot be safely inferred from current source:

1. **Template wire format:** SFace feature dimension, scalar dtype, byte order,
   normalization, version/magic/length fields, validation rules, maximum exact size,
   and compatibility/re-enrollment policy across model revisions.
2. **Comparison/calibration contract:** metric, score direction and conversion to
   micros, acceptance threshold, ambiguity/tie margin, per-frame aggregation, face
   alignment/crop rules, and how quality gates were calibrated. Current three-of-five
   consensus operates on already-authored subject IDs and does not answer these.
3. **Actual runtime and model acceptance:** reviewed YuNet/SFace artifact hashes,
   license/provenance/redistribution decision, installed runtime/backend, signed loader
   receipt/session ownership, calibration/presentation-attack evidence, and explicit
   owner acceptance. The present blocked metadata is not an activatable registry
   entry.
4. **Physical input contract (separate root scope):** executable camera-grant payload,
   frame header/challenge association, image encoding/color/layout, and trusted
   capture-time semantics remain unspecified. Synthetic matcher tests do not resolve
   them.

Until 1–3 are accepted, the next executable scope may implement and test only the
encrypted-reader/owned-worker/authorized-ordinal orchestration seam. It must remain
uncomposed in production and must not be reported as an actual enrolled SFace match.
