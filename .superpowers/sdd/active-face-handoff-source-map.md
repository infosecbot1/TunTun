# Active-face handoff: concrete source map for the next task

2026-09-20. Root read-only follow-up while the durable liveness prerequisite is
being implemented. This refines the existing readiness audit; it is not an
implemented coordinator or production acceptance claim.

## Existing boundaries to reuse

- `packages/contracts/src/tuntun_contracts/reachy.py:89`: exact signed
  `CameraWindowGrant`, actions `identity.enroll|identity.observe`, paired purposes,
  <=10 seconds, <=20 frames, <=1 MiB per frame, <=10 MiB aggregate, <=2 fps.
  It has session/turn/device/household/optional subject IDs, but no explicit
  process/privacy/transport generation. No wire change is needed merely to bind
  existing process-local authorities to one admitted attempt.
- `packages/contracts/src/tuntun_contracts/reachy_media.py:314`: `CameraWindow.open`
  verifies the grant commitment and caps. `consume` validates exact scope,
  sequence, receipt-time rate, count and byte bounds. It currently accepts equality
  at expiry; the active-face coordinator must impose its own required half-open
  validity before inference/publication rather than silently broadening time.
- `adapters/reachy/session.py:214`: `PersistentCameraGrantClaims` uses exact
  operation `reachy.camera.grant`. `ReachySession.grant_camera` owns durable
  one-time claiming and keeps a generation/ticket-protected active window. Its
  privacy/cancel/completion/expiry/disconnect methods close the window. Do not
  claim the same grant independently a second time inside face observation.
- `adapters/reachy/current_session.py:57`: `CurrentReachySessionChannel` owns the
  authenticated device/session and publication generation, but its public
  `current_session()` returns only an opaque session. A typed snapshot/revalidation
  adapter is needed; caller booleans or arbitrary supplied generations are not
  authority. Preserve readiness withdrawal, drain and same-object/generation
  revalidation, including disconnect/reconnect across awaits.
- `services/sessions/manager.py:107`: `active_context_lease(turn_id)` checks the
  live turn, household/context session and coordinator acceptance. It yields an
  `ActiveSessionContext` and releases its lease in `finally`. The coordinator
  must revalidate after awaited inference; retaining a lease alone is not proof
  that the turn still accepts results. Check shutdown/privacy lease interactions
  before holding this lease across detached inference.
  `_wait_for_context_leases` at line 403 waits for all retained leases, so the
  observation task must participate in coordinator cancellation and release its
  lease promptly; it must not synchronously wait for native worker shutdown.
- `services/privacy/authority_store.py:159`: `state_snapshot()` provides process
  epoch, closed state and generation from the native authority word. Capture it
  from the authoritative store, require open, and exact-recheck before publishing.
  Reopening does not validate an earlier attempt's privacy snapshot.

## Enrolled-template and inference gap

`services/identity/face_enrollment.py:26` implements `BoundedFrameHandle`, not the
older plan's `EphemeralFrame`. It owns and clears a bytearray, but contains no
trusted ingress time, frame sequence, grant binding, transport generation or
liveness challenge. Add a narrow local ingress envelope from the authenticated
media receiver, not arbitrary UI fields. Existing `ControlHandler.media(frame)`
is a transport seam; no current face receiver/admission path was found.

`adapters/identity/face_yunet_sface.py:20` defines a backend receiving only frame
views and an activated model; there is no enrolled-template input. Its adapter
requires exactly five handles, model registry activation, bounded worker execution,
consensus and terminal cleanup. Keep those guarantees when adding the actual
template-bound matching seam. A matcher returning an arbitrary subject plus a
`liveness_accepted` boolean is not the missing authority adapter.

`adapters/sqlcipher/identity_repositories.py:1373` has approved enrollment/template
write and revocation paths, but not the bounded current-household matcher read.
The new reader must join enrolled template/profile/enrollment state and validate
current face consent (including guardian generation) through the existing consent
service in the same UoW. Return encrypted bounded template projections only;
recheck authorization/version after detached work. Supply no observer write port.

`adapters/identity/face_template_crypto.py` currently only encrypts. Its record
context is household + `biometric_templates` + template UUID + `face-template` +
schema `1.0`. The encrypted projection stores data nonce then wrap nonce in the
24-byte envelope. Reuse `EncryptedRecord`/`RecordCipher` for a matching, bounded
decryption operation and wipe working templates at worker completion, including
late cancellation cleanup. Do not silently substitute a plaintext fake template
repository in the claimed end-to-end integration test.

`RecordCipher.decrypt` currently returns immutable Python bytes. Do not claim
universal in-process zeroization by merely copying those bytes into a bytearray;
test and document managed-buffer lifetime/retention accurately, and keep all
plaintext confined to the bounded local worker with no durable/export path.

The existing SQL enrollment fixture at
`tests/integration/identity/test_enrollment_sql.py` seeds real scoped profiles,
HMAC-valid face consent (including child/guardian binding), enrollment and template
state with synthetic keys. Reuse its patterns for enrolled-success and revocation
coverage. Migration `0003_biometric_template_enrollment_binding` already links the
preallocated template/enrollment; preserve 0015 and existing migration tests.

## Liveness association and personalization handoff

The accepted Task 4 says `observe(grant, frames)` consumes the Task 3 governed
liveness result. Its detailed implementation brief still needs to make explicit
how the durable challenge is created before capture/presentation and how the
admitted frame batch proves association with that exact challenge/attempt. Reuse
the durable service being completed now; don't create a fresh challenge after
collecting an unbound batch or trust a caller-provided liveness boolean. A bounded
internal attempt descriptor can carry this association without a new public API.
Any subject chosen by the matcher must be one of that attempt's authorized enrolled
templates and compatible with explicit enrollment/subject restrictions; uncertainty
and mismatches stay Guest.

`services/personalized_turn_context.py:93` requires
`IdentityContextPort.require_current_for_turn(turn_id)`. Its consumer accepts only
an exact `IdentityDecision` with VERIFIED status, UUID subject, and future expiry.
`ProfileService.get_persona_projection` reloads active/scoped profile and current
personalization consent. A new bounded ephemeral identity projection should supply
that existing interface, invalidating on turn/session end, privacy/transport
generation change, consent/profile revocation and expiry. Prove an enrolled
synthetic observation reaches this real persona selection, then prove each stale
or unknown attempt reaches Guest. Installed `_GuestOnlyIdentity` remains in place
until real model and physical acceptance; no action-auth grant is produced.

## Next implementation plan must cover

1. One trusted grant/attempt/frame admission owner and exact challenge association.
2. Real consent-valid encrypted enrolled-template read/decrypt/match scope.
3. Post-await authority revalidation, wiping and ephemeral current-turn handoff.
4. Registry/schema negative-reachability tests for the six forbidden passive and
   candidate discriminators from saved Task 4, using actual exported registries.

Do not claim these are implemented based on this map. All source paths beginning
with `adapters/` or `services/` are under `apps/core/src/tuntun_core/`.

## September 20 follow-up: concrete transport and fixture corrections

Read-only agents `active_face_admission_contract` and `active_face_absence_inventory`
checked the actual callers after the durable prerequisite was accepted.

- The published authenticated WSS object is **CoreReachySession**, not the separate
  **ReachySession** that owns CameraWindow. `session.py:578` bounds binary prefix
  and length, then passes bare bytes to a shared handler. The receiver must pass
  owner-minted authenticated source identity and trusted receipt time to the new
  internal ingress. `wss_server.py:949` has the authenticated identity at composition.
  Existing ReachySession.grant_camera is not already connected to this path.
- CurrentReachySessionChannel readiness withdrawal/drain (`current_session.py:80`)
  does not currently advance its generation; republishing the same object can
  restore readiness (`:119`). The new snapshot API needs irreversible revocation on
  these transitions, not a plain view of the existing integer generation.
- Use short SessionManager context leases to copy/recheck scope, releasing them
  before capture waits or inference. Track cancellable orchestration through the
  existing manager/coordinator. Never call blocking worker.shutdown during stop;
  do not claim worker-held plaintext is wiped before native work has actually ended.
- Prepare server-owned challenge/binding before frames, claim camera once through
  ReachySession, revalidate after each await, and let trusted ingress mint envelopes
  linked to the registered attempt. Ordered landmark steps must come from that same
  admitted batch; no caller-supplied liveness boolean/evidence is authority.
- No current grant issuer/presenter, camera-header decoder, or Edge camera-grant/
  face-challenge control handler exists. Internal admission is feasible without a
  new public protocol. Physical capture/presentation needs a separate concrete
  protocol decision; ingress order alone does not establish sensor capture time.
  The signed FramePurpose `reachy.camera_grant.v1` is already reserved in
  `packages/contracts/src/tuntun_contracts/reachy_wire.py:44` and the accepted Reachy
  transport plan. The missing part is its executable closed payload/handler and
  frame-header/challenge association, not permission to invent another purpose or
  extend the frozen CameraWindowGrant fields. Reuse that reserved purpose when the
  actual capture/presentation contract is finalized.
- **Fixture warning:** `tests.identity_support.migrated_sqlcipher_engine` uses
  ordinary sqlite+pysqlite and manually selected migrations. Reuse seed patterns
  but not that fixture for real encrypted/migration-head evidence. Use storage
  `migrated_database` or privacy `migrated_sqlcipher_database`, both real SQLCipher
  with Alembic upgrade to head.
- Actual absence surfaces: ActionRegistry.default, ActionProposalDraft schema,
  ACTION_RESOURCE_TYPE_BY_NAME, consent enums/DTO schemas, Settings schema/defaults,
  all four offline intent partitions, composed owner routes/OpenAPI plus the full
  OWNER_API_V1_ROUTES contract, and fresh migrated sqlite_master contents.
  There is no actual feature manifest to inspect. Capabilities explicitly report
  feature_manifest_available=False; test that truth without fabricating a manifest.

## September20 accepted prerequisites and remaining consumption boundary

The authorized encrypted template reader/scoped codec prerequisite is accepted;
see enrolled-face-templates-checkpoint.md (root878 final cases, v2 review approved).
The available-surface absence tests are also accepted under
identity-absence-review-report-v2.md. Do not reimplement those completed portions.
Template-bound matching, trusted frame/challenge admission and actual persona
handoff remain missing. Reader revalidation retains original observed_at/expires_at
and checks trusted post-lock time; its return is not a lease past expiry. Future
matching/consumption must sample fresh time after intervening awaits and before use,
alongside the existing current-turn/session/privacy/consent revalidation requirements.

## September20 accepted current-session prerequisite and new exact gaps

The channel snapshot prerequisite is accepted; see
`current-session-snapshot-checkpoint.md` (independent Spec/Quality approval, root187
scoped transport cases). The new `snapshot()`/`revalidate()` uses channel-owned
object identity, permanently invalidated across readiness withdrawal and same-object
republish. Existing exchange generations and final Stop during drain are preserved.
Reuse this API in later ingress/admission instead of adding a caller generation.

`enrolled-matcher-contract-map.md` establishes that production template encoding,
embedding comparison and calibrated thresholds are absent. The existing adapter's
backend-authored UUID/liveness result is not actual template-bound matching.
`face-worker-ownership-diagnostic.md` confirms cancellation can clear a frame while
the native worker still reads its view. `face-worker-ownership-design.md` describes
owned job submission and activation lease closure, but changing original-buffer
cancellation retention awaits the user's explicit choice. No repair/activation is
claimed; keep those decisions separate from the accepted snapshot prerequisite.
