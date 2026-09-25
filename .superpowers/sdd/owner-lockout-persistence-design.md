# Owner lockout persistence and normal-login qualification — 2026-09-23

Source-only design input for approved Option A in
`docs/superpowers/specs/2026-09-23-owner-lockout-authority-proposal.md`.
No production/test source edits, execution, Git operations, installed-state access,
native ceremonies or credential operations were performed. Names explicitly marked
proposed below are new APIs/schema, not claims about current implementation.
`C/` denotes `apps/core/src/tuntun_core/`.

The final addendum, **Ordinary login uses its own fresh proof key**, supersedes the
original post-replacement key-equality requirement and qualification timing below.
All factor, immutable recovery-run, replacement and retirement requirements remain.

## Recommended boundary and ordering

Use one durable recovery run and one immutable qualification receipt. Keep ordinary
owner registration/session guards. Reuse the real `RecoveryService`, WebAuthn verifier,
canonical credential repository and normal login writer. A recovery grant remains
`recovery_verified`; neither the run nor its result is an owner session.

The required order is:

1. Reserve one exact run and a purpose-separated registration challenge for the
   already-current owner and exact qualified installation. Reserve the new internal
   credential UUID, but do not insert a credential.
2. Verify actual replacement attestation outside SQL, then freeze its exact public
   credential material into that run under the writer. The candidate is still unusable.
3. Build the dedicated action binding from this frozen candidate and exact retirement
   intent. Produce the PIN grant and native local-presence receipt against this exact
   binding. Call the existing `RecoveryService.consume` with the unused code.
4. Record factor consumption in the same writer transaction that actually consumes
   PIN/code/presence and issues the recovery grant. A narrow typed recorder closes the
   gap in the current `RecoveryService` API; it does not verify factors itself.
5. In a separate final writer, consume that recovery grant, consume the still-valid
   candidate challenge, insert via `uow.webauthn_credentials.insert_in_uow`, execute the
   retirement lane's exact atomic retirement, and record `replacement_committed`.
6. Perform ordinary login with the new credential. Inside the existing login writer,
   after current-owner/counter/challenge checks and session/proof insertion, record
   the qualification receipt before the same commit. No browser completion input.

The initial drill really replaces the first passkey and consumes one code. PIN and
remaining codes stay unchanged. Installation setup/first-pair closure stays closed.
The replacement workflow never calls `CurrentOwnerAuthorityRepository.install_in_uow`
or the first-owner initializer.

Alternatives considered: a second transaction to remember an issued recovery grant
requires more reconciliation logic and permits factor consumption to race cancellation;
a new factor verifier duplicates established authority. The same-UoW recorder is the
smallest coherent extension of the current factor service.

## Source facts that constrain this design

- `C/services/auth/recovery.py:94` currently exposes
  `async consume(self, pin_grant_id: UUID, recovery_code: str,
  presence_receipt: LocalPresenceReceipt, binding: ActionBinding) -> AuthGrant`.
  It performs KDF and presence verification outside SQL, then consumes all three
  factors and appends audit in its own writer. The grant expires in 120 seconds.
  Its current binding validator only requires an exact `ActionBinding` with subject.
- `C/services/auth/local.py:682` exposes
  `async consume_in_uow(self, uow: IdentityUnitOfWork, grant_id: UUID,
  binding: object) -> AuthContext`. It authenticates the grant, checks exact binding,
  current owner/subject and deadline, then consumes it. Recovery grants remain
  distinct from passkey authority. `require_consumed_context_in_uow` starts at :720.
- `C/services/auth/owner_passkeys.py:215` `_verify_login_passkey_assertion` verifies
  WebAuthn outside SQL. Its final writer at :245 checks current owner/credential,
  consumes the login challenge, updates the signature counter, inserts the canonical
  `AdminSessionPrincipal`, `webauthn_session_authorities` and loopback proof, then commits.
  Public dispatch is `verify_passkey_assertion(request: PasskeyAssertionRequest)`;
  options dispatch is `create_passkey_options(request: PasskeyOptionsRequest)`.
- `C/services/auth/persistence.py` defines
  `WebAuthnCredentialRepositoryPort.insert_in_uow(record: WebAuthnCredentialRecord)
  -> WebAuthnCredentialRecord`, `find_active_by_credential_id_hash_in_uow(hash, *, now)`,
  `update_sign_count_in_uow(credential_id, *, current_sign_count, new_sign_count, now)`,
  and challenge `insert_in_uow`, `find_open_by_challenge_hash_in_uow(purpose, hash, *, now)`
  and `consume_by_challenge_hash_in_uow(purpose, hash, *, now)`.
- `C/services/auth/owner_passkeys.py:839` ordinary registration requires an existing
  `OwnerRequestContext` and fresh passkey-add grant. Its canonical record construction
  at :877 and repository insertion at :914 are reusable patterns, not authority to
  call this ordinary route without a session.
- Migration `0010_production_webauthn` requires ordinary `registration` challenges to
  have admin-session ID, session version and auth-grant ID. Its purpose is bounded to
  16 characters. A fake session or ordinary registration shape cannot represent
  lockout. Migration `0013_restore_webauthn_challenge_compat` also preserves purpose
  constraints and must remain valid when rebuilding this table.
- Migration head is `0023_search_status_lifecycle`. New revision placement must be
  coordinated with first-owner/commissioning work; do not claim an already-existing
  next revision number. Wheel assets are explicitly listed in `apps/core/pyproject.toml`.
- `C/services/identity/profiles.py:180` `create(command: CreateProfile, auth: AuthContext)`
  is the real family-profile writer, shared by `create_in_uow`. It accepts only adult,
  K2 and N1 and already requires fresh passkey/current-owner guardian authority.
  `C/services/identity/enrollment.py:357` `_request_in_active_uow(uow, command, auth)`
  is shared by direct and coordinator enrollment requests and writes the enrollment.
  Neither currently checks lockout qualification.
- No implemented installation ownership/genesis/setup receipt was found. The proposed
  authenticated installation continuity/closure contract is specified in
  `.superpowers/sdd/first-owner-durable-closure-design-input.md`; recovery must depend
  on that trusted record, not invent eligibility from counts or a client boolean.

## Identity and factory scope

Preserve `current_owner_authority.owner_generation`, `subjects.authority_generation`
and `subjects.version` during replacement. They are authority snapshots, not a counter
that recovery may advance to revoke sessions. Advancing them would invalidate retained
PIN/codes and/or guardian authority. The retirement lane introduces the separate
`owner_admin_recovery_epochs(household_id, owner_subject_id,
owner_admin_recovery_generation, ...)` and atomically CASes `g -> g+1`.

Every run captures both `g` and expected `g+1`. Other identity transitions invalidate
an unfinished run. A later recovery generation invalidates an earlier qualification.
Exact retirement fields, writer and old-authority rejection checks are owned by
`.superpowers/sdd/owner-lockout-retirement-design.md`; this document does not redefine
its retirement selection or authorization policy.

Compose the coordinator, recovery recorder, run repository, login qualifier and family
guard from the *same exact* `AsyncUnitOfWorkFactory`, clock, installation authority and
commitment keys used by the real owner service. Mirror
`ProductionOwnerPasskeyAuthService.require_uow_factory(factory)` (:360), which checks
object identity, rather than equality or an engine path. Repository facades are
registered before factory first use; `AsyncUnitOfWorkFactory.register_repository_facades`
rejects late registration. Existing `owner_auth_repository_facades()` supplies the
canonical credential/challenge repositories. All `_in_uow` hooks use the caller UoW,
perform no nested transaction and never commit it.

Factory identity is a composition property, not a durable installation ID. Durable
installation scope comes from authenticated genesis/closure/installed authority.
Reopening another factory for the same file does not by itself prove either scope.

## Exact proposed durable schema

Use two new tables below plus the retirement lane's epoch/retirement records. Public
credential and integrity metadata only: never PIN, code, browser private key, bearer
token, native OS credential, or plaintext recovery material. Recovery transport's
token hashes, nonce and replay entries belong to its separate proof store and are
linked to this exact run and public key, not to `admin_sessions`.

### `owner_lockout_runs`

The following is the complete column set; snapshots are strict versioned canonical
JSON blobs with their exact fields specified below.

| Column | Shape / purpose |
| --- | --- |
| `id` | Canonical UUID TEXT primary key; server-minted recovery run ID. |
| `idempotency_key` | Canonical UUID TEXT; immutable caller request identity. |
| `installation_epoch_id` | Canonical UUID TEXT from authenticated installation scope. |
| `household_id`, `owner_subject_id` | Canonical UUID TEXT, household/subject FK with no deletion cascade. |
| `owner_generation`, `profile_version`, `subject_authority_generation` | Strict INTEGER >= 1 snapshots, unchanged by recovery. |
| `recovery_generation_before`, `recovery_generation_after` | Strict INTEGER >= 1; after = before + 1. |
| `browser_proof_key_sha256` | BLOB exactly 32 bytes; immutable canonical public-JWK digest. |
| `reserved_credential_id` | Canonical UUID TEXT UNIQUE; no early FK because candidate is not inserted yet. |
| `registration_challenge_id` | Canonical UUID TEXT UNIQUE, FK `webauthn_challenges.id`. |
| `reservation_json` | BLOB, canonical strict `OwnerLockoutReservationV1`, 1..32768 bytes, immutable. |
| `candidate_json` | NULL or BLOB, strict `OwnerLockoutCandidateV1`, 1..32768 bytes, assigned once. |
| `binding_json` | NULL or BLOB, canonical exact `ActionBinding`, 1..8192 bytes, assigned with candidate. |
| `recovery_grant_id` | NULL or canonical UUID TEXT UNIQUE, FK `authentication_grants.id`. |
| `factor_evidence_json` | NULL or BLOB, strict `OwnerLockoutFactorEvidenceV1`, 1..16384 bytes, assigned once. |
| `replacement_evidence_json` | NULL or BLOB, strict `OwnerLockoutReplacementEvidenceV1`, 1..16384 bytes, assigned once. |
| `state` | Exact TEXT enum below. |
| `revision` | Strict INTEGER >= 1, increments once per state transition. |
| `created_at`, `expires_at`, `updated_at` | Strict canonical UTC TEXT length 27; created < expires, created <= updated. |
| `closed_at` | NULL or strict UTC TEXT; only for cancelled/expired/invalidated precommit runs. |
| `close_reason` | NULL or bounded enum `user_cancelled`, `deadline_elapsed`, `authority_changed`, `superseded`. |
| `integrity_key_id` | TEXT length 1..128, expected configured key ID. |
| `integrity_hmac` | BLOB exactly 32 bytes. |

Required indexes/uniqueness:

- `UNIQUE(installation_epoch_id, browser_proof_key_sha256, idempotency_key)` prevents
  one request identity being rebound to another candidate or owner.
- Partial `UNIQUE(installation_epoch_id, household_id, owner_subject_id)` where state
  is `reserved`, `candidate_verified`, `factors_consumed` or `replacement_committed`.
  Only one unfinished run per owner; unresolved replacement blocks starting another.
- `(installation_epoch_id, household_id, owner_subject_id, recovery_generation_after,
  state)` for login/guard lookup; `reserved_credential_id` unique handles exact credential lookup.
- `(state, expires_at, id)` for bounded precommit expiry; no periodic expiry of committed replacement.
- Challenge ID and recovery grant ID unique constraints above prevent cross-run reuse.

Do not cascade-delete history on subject deletion. Reject inserts with prefilled
post-reservation snapshots. State-specific SQL CHECKs require candidate/binding
NULL in `reserved`; candidate/binding present from `candidate_verified` onward;
factor evidence/grant present in `factors_consumed` and committed states; replacement
evidence present only in the two committed states. Closed states may retain the exact
snapshots reached, but cannot have replacement evidence. Require NULL groups together
and enforce timestamp ordering; strict parse/HMAC validation supplies semantic checks
that SQL cannot express. Close reason/closed_at are present together only in closed states.

`OwnerLockoutReservationV1` exact fields:

- `schema_version`, `run_id`, `idempotency_key`, `installation_epoch_id`,
  `installation_identity_commitment`, `database_genesis_id`, `setup_closure_receipt_id`,
  `original_setup_request_id` (nullable only for a trusted already-owned non-onboarding
  scope), `qualified_source_identity_commitment`, `execution_provenance`.
- `household_id`, `owner_subject_id`, `owner_generation`, `profile_version`,
  `subject_authority_generation`, `recovery_generation_before`, `recovery_generation_after`.
- `browser_proof_public_key_p256_jwk_json` (canonical public-only JWK),
  `browser_proof_key_sha256`, `reserved_credential_id`, `registration_challenge_id`,
  `rp_id`, `origin`, `capability="owner_admin"`, `user_handle_b64`.
- `retirement_intent` (the retirement lane's exact immutable versioned set commitment,
  member locator/snapshot reference and per-kind counts), `created_at`, `expires_at`.

The installation producer authenticates `execution_provenance` and source identity;
the browser supplies neither. Source fixtures use a separate isolated fixture target/
trust root. `offline_fixture` evidence cannot qualify an attended installation.
No production migration fabricates an original setup request or a qualification.

At options time the actual credential is not yet known. Seal the `owner_recovery`
challenge with a reservation-only `ActionBinding` for the same reserved run/credential,
with `action_name="credential.owner_lockout.prepare"` and a parameter commitment over
the reservation. This is ceremony intent, not an executable credential-replacement
grant or policy action. It is never given to PIN/presence/recovery-factor production.
After verified attestation, the distinct final `credential.owner_lockout.replace`
binding includes the actual candidate. The final writer authenticates both and their
exact common reservation linkage; it does not rewrite the original challenge binding.
The RecoveryService recorder rejects the prepare name and every action/binding that
does not equal a candidate-verified run's final replacement binding.

`OwnerLockoutCandidateV1` exact fields:

- `schema_version`, `run_id`, `reservation_commitment`, `credential_id_bytes_b64`,
  `credential_id_sha256`, `public_key_cose_b64`, `public_key_sha256`, `user_handle_b64`,
  `initial_sign_count`, `transports`, `aaguid`, `attestation_format`, `device_type`,
  `backed_up`, `rp_id`, `origin`, `capability="owner_admin"`, `credential_version=1`,
  `registration_challenge_id`, `registration_challenge_sha256`,
  `attestation_request_commitment`, `verified_at`, `expires_at`.

Public material here is *candidate evidence*, not a second credential registry. Only
the canonical credential row becomes usable at replacement commit. Bound transports,
COSE bytes, user handle and metadata must be the verifier's exact output, not a later
browser replacement. Before any factor is issued, construct `binding_json` with
`action_name="credential.owner_lockout.replace"`, `resource_type="credential"`,
`resource_id=reserved_credential_id`, actor/current subject and exact household.
Its private parameter commitment covers the entire reservation and candidate,
including run, installation, source, proof key, retirement set, generations and expiry.
Proposal/turn/session/idempotency identifiers are reserved once; they do not represent
an admin session. Reject all substituted or arbitrary action names at this boundary.

`OwnerLockoutFactorEvidenceV1` exact fields:

- `schema_version`, `run_id`, `binding_commitment`, `pin_grant_id`,
  `pin_credential_id`, `pin_credential_version`, `presence_receipt_id`,
  `recovery_code_credential_id`, `recovery_code_credential_version`,
  `recovery_challenge_id`, `recovery_grant_id`, `code_consumed_audit_event_id`,
  `grant_issued_audit_event_id`, `consumed_at`, `recovery_grant_expires_at`.

These IDs/version facts come from the existing consumed rows and actual AuditDrafts,
not from the browser. Capture audit event IDs before append; the existing
`AsyncAuditLedger.append(uow, draft, *, receipt_id=None) -> AuditReceipt` can also
return durable receipt metadata when the final implementation needs it. Do not
pretend that `AuditPort.append -> object` currently exposes such a contract.

`OwnerLockoutReplacementEvidenceV1` exact fields:

- `schema_version`, `run_id`, `binding_commitment`, `replacement_credential_id`,
  `replacement_credential_id_sha256`, `replacement_public_key_sha256`,
  `replacement_credential_version`, `recovery_generation_after`,
  `retirement_receipt_id`, `retirement_receipt_commitment`, `replacement_audit_event_id`,
  `setup_closure_receipt_id`, `committed_at`.

### `owner_lockout_qualifications`

Complete columns: `id` (canonical UUID PK), `run_id` (UNIQUE FK runs.id),
`installation_epoch_id`, `household_id`, `owner_subject_id` (same shapes as run),
`recovery_generation` (strict INTEGER >= 1), `replacement_credential_id` (FK canonical
credentials), `login_challenge_id` (UNIQUE FK canonical challenges),
`login_admin_session_id` (UNIQUE FK admin sessions), `qualified_at` (strict UTC),
`receipt_json` (canonical BLOB 1..32768 bytes), `integrity_key_id` (1..128 TEXT),
`integrity_hmac` (32-byte BLOB). No update/delete API and no cascading deletes.

Add `UNIQUE(installation_epoch_id, household_id, owner_subject_id, recovery_generation)`
and index `(installation_epoch_id, household_id, owner_subject_id, qualified_at)`.
The first uniqueness expresses one committed recovery per generation; races converge
on the already-recorded exact receipt or deny conflicting evidence.

`OwnerLockoutQualificationV1` exact fields: `schema_version`, `receipt_id`, `run_id`,
`installation_epoch_id`, `installation_identity_commitment`, `database_genesis_id`,
`setup_closure_receipt_id`, `original_setup_request_id`,
`qualified_source_identity_commitment`, `execution_provenance`, `household_id`,
`owner_subject_id`, `owner_generation`, `profile_version`, `subject_authority_generation`,
`recovery_generation`, `replacement_credential_id`, `replacement_credential_id_sha256`,
`replacement_public_key_sha256`, `replacement_credential_version`, `rp_id`, `origin`,
`browser_proof_key_sha256`, `binding_commitment`, `factor_evidence_commitment`,
`replacement_evidence_commitment`, `retirement_receipt_id`,
`retirement_receipt_commitment`, `login_challenge_id`, `login_admin_session_id`,
`login_audit_event_id`, `qualified_at`.

The qualification is historical proof of a real login; expiration/revocation of that
particular session does not erase the completed drill. The family guard still requires
its *current* ordinary passkey-authorized action, current identity/installation scope
and current recovery generation. It must not require the historical login session to
remain live forever. If the replacement credential is later deliberately retired,
historical drill evidence is retained; any changed authority scope must satisfy the
guard's exact current-scope policy, with no automatic re-signing of old evidence.

### Integrity and migration behavior

Authenticate every column of the run, including state/revision, nullable phase blobs,
IDs and timestamps, with a purpose-separated HMAC over strict canonical bytes. Verify
the previous row before each conditional transition, and compare-and-swap
`WHERE id=? AND revision=? AND state=?`; regenerate the HMAC only from verified old
data plus authorized transition output. Separately authenticate each immutable
qualification including all its query-column projections. Unknown key IDs,
noncanonical bytes, extra fields, inconsistent projections and invalid dates deny.

Follow existing authenticated-record patterns in
`C/adapters/sqlcipher/child_memory_decisions.py:52–104`, strict migration shape checks
in `0020_child_memory_record_auth`, and challenge snapshot HMACs in
`C/services/auth/owner_passkeys.py:2192–2245`. Reuse configured commitment infrastructure
with new purpose strings; neither an ordinary SHA-256 digest nor a UI boolean is
authority. SQLCipher encryption does not replace record authentication.

Migration creates empty tables and extends challenge purpose to `owner_recovery`.
The new purpose requires binding/snapshot integrity, exact subject and reserved
credential IDs, idempotency key, owner generation/profile version, owner_admin,
loopback, and NULL prepared_mutation/admin_session/session_version/auth_grant fields.
The run's later recovery-grant FK carries the grant; do not mutate the sealed challenge
after issue. Update the parser/purpose Literal and snapshot validator to accept only
this explicit shape. Ordinary purpose constraints remain intact. Never backfill a
qualification from existing audit, passkeys, grants or profiles.

Correct HMACs do not detect rollback of a whole correctly authenticated database.
The installation continuity/restore authority must invalidate or reconcile recovery
scope before exposure after restore. Missing/conflicting continuity denies the gate;
do not represent this schema as a universal whole-Mac rollback detector.

## State, expiry, cancellation and replay

| State | Durable fact and legal next states |
| --- | --- |
| `reserved` | Exact scope/options reserved; no factor consumed. To `candidate_verified`, `cancelled`, `expired`, `invalidated`. |
| `candidate_verified` | Actual verifier output and exact factor binding frozen. To `factors_consumed`, `cancelled`, `expired`, `invalidated`. |
| `factors_consumed` | Existing RecoveryService committed one PIN/code/presence use and one grant. To `replacement_committed`, `cancelled`, `expired`, `invalidated`; factors never restored. |
| `replacement_committed` | New canonical credential and exact prior retirement committed atomically. Only to `replacement_login_verified`; cancellation is no longer meaningful. |
| `replacement_login_verified` | Immutable qualification committed by actual ordinary-login writer. Terminal historical state. |
| `cancelled`, `expired`, `invalidated` | Terminal precommit state; no replacement/qualification and no reopening. |

Reserve/options expiry is at most the current WebAuthn ceremony's 120 seconds.
Freeze the candidate once; its final deadline is no later than the original challenge
and run expiry. The final writer also requires the still-valid recovery grant, current
owner/installation/retirement epoch and exact retirement-set revalidation. This means
the human factor portion must complete within the same bounded ceremony. Do not
refresh the challenge or deadline after factors were approved. If the UI needs a
longer future ceremony window, make that a separate explicit policy decision.

After a replacement commits, challenge/grant expiry no longer cancels the credential.
Ordinary new login may happen later; it uses a newly issued normal login challenge and
all normal freshness checks. The pending qualification remains linked to the committed
run, survives restart and blocks overlapping replacement runs until reconciled.

Same idempotency key + byte-identical scope returns the existing run. Changed scope,
candidate, key, RP, generation or retirement commitment denies. Candidate retry may
return the frozen evidence only for the identical candidate; no second registration
ceremony under the same run. A terminal cancelled/expired run cannot mint another
grant or replacement. A new run uses a new unused code if the old code was consumed.

Cancellation requires the exact recovery browser proof or the approved local run
channel, then CASes a precommit state under the writer, terminalizes its challenge and
revokes any issued recovery grant through the retirement lane's canonical revocation
seam. It does not erase consumption/audit or undo a committed credential. Cancellation
and factor/replacement completion are serialized; exactly one transition wins.
Cleanup of expired rows records state and revokes authority; it does not delete history.

## Existing RecoveryService participation, not duplicated verification

Proposed constructor dependency `OwnerLockoutRecoveryRecorder` is a narrow typed
collaborator, composed once with the exact factory. Keep public `consume(...)` above.
For the dedicated action only, the service requires this collaborator; absence denies
that action, while existing ordinary recovery tests keep their behavior.

Proposed methods:

```text
require_factor_consumption_in_uow(
    uow, *, binding: ActionBinding, pin_grant_id: UUID,
    presence_receipt_id: UUID, now: datetime
) -> OwnerLockoutFactorReservation

record_factor_consumption_in_uow(
    uow, *, reservation: OwnerLockoutFactorReservation,
    evidence: OwnerLockoutFactorEvidenceV1, now: datetime
) -> None
```

Call the first after external KDF/presence verification and on entry to the existing
factor writer, before consuming PIN/presence. It rechecks exact `candidate_verified`
run, binding, scope, candidate/challenge deadline and current retirement epoch. Retain
all existing RecoveryService factor/current-owner checks. Call the second after the
existing code consumption/grant creation/audit appends and before its single commit.
It assigns the grant/evidence and transitions to `factors_consumed`. Any recorder or
audit failure rolls back *that whole factor writer*. No verified receipt invented by
the coordinator can bypass `RecoveryService.consume`.

An optional readonly preflight can reject invalid runs before KDF, but the writer
check remains mandatory. The recorder receives actual factor identifiers from the
service, including the exact code candidate and PIN credential; it never receives a
plaintext PIN/code and never compares factor hashes itself.

## Replacement and ambiguous-commit reconciliation

Proposed coordinator API is deliberately small:

```text
reserve(request: OwnerLockoutReserveRequest) -> OwnerLockoutRunView
verify_candidate(run_id: UUID, request: OwnerLockoutCandidateRequest,
                 proof: RecoveryRequestProof) -> OwnerLockoutRunView
consume_factors(run_id: UUID, pin_grant_id: UUID, recovery_code: str,
                presence_receipt: LocalPresenceReceipt) -> OwnerLockoutRunView
finish(run_id: UUID, proof: RecoveryRequestProof) -> OwnerLockoutRunView
status(run_id: UUID, proof: RecoveryRequestProof) -> OwnerLockoutRunView
cancel(run_id: UUID, proof: RecoveryRequestProof) -> OwnerLockoutRunView
```

The local CLI may own `consume_factors`; its input is always loaded from the trusted
frozen run. Browser requests cannot supply candidate replacements during finish.
All side-effecting calls reconcile the original run before attempting another phase.

Finish checks run HMAC and exact current scope, consumes grant with the existing
`LocalAuthenticationService.consume_in_uow`, requires exact `RECOVERY_VERIFIED` plus
`assurance_source="recovery"`, consumes the `owner_recovery` challenge, compares its
sealed snapshot, inserts the canonical verifier-produced credential, invokes the
retirement writer and its postconditions, and records replacement/audit in one commit.
The retirement writer advances only the narrow recovery epoch. Every failure before
that commit leaves no replacement; any already-committed factor consumption remains.
Apply the retirement lane's fail-closed admission when an owner-bound external claim
is already sent or ambiguous. Do not claim cancellation can undo an external effect.
The existing same run can remain pending while authority is unresolved, but its
immutable challenge/factor deadlines still apply; no deadline extension or new factor
grant is manufactured to conceal expiry.

`UnitOfWork.commit` sets outcome `unknown` before native commit (:154); an exception
or cancellation is not rollback evidence. The async facade exposes
`transaction_outcome`, `transaction_outcome.exit_complete` and
`terminal_release_complete`. Wait for original terminal release before using another
UoW for readback; no competing reconciliation while the writer still owns the factory.

For *each* reservation/candidate/factor/replacement/login transaction:

- A matching authenticated next-state record with all immutable bindings and real
  corresponding canonical effects means that phase committed. Return its status;
  never mint a second grant, credential, retirement or qualification.
- Affirmative rollback plus an unchanged valid earlier state permits retry of that
  exact phase only while its original evidence is current and unconsumed. An expired
  factor ceremony must close, not reset.
- Unknown/unavailable/conflicting readback stays unresolved. Absence on a different,
  restored or unverified database is not rollback proof. No new run escapes uncertainty.
- Partial canonical effects, inconsistent retirement receipt or altered candidate
  indicate integrity failure; leave qualification closed and do not self-repair by
  creating another owner or credential.

Do not persist a `commit_unknown` state in a second transaction that could overwrite
a successful first commit. Uncertainty is the caller's reconciliation condition;
authenticated durable phase/effect evidence decides the result. Lost normal-login
response may leave qualification committed and token undisclosed. Perform a fresh
ordinary login with the new credential; never reconstruct or replay a bearer token.

## Qualification in the real ordinary-login writer

Inject proposed `OwnerLockoutLoginQualifier` into the real owner passkey service,
with `require_uow_factory(factory)` exact identity binding. Proposed method:

```text
record_replacement_login_in_uow(
    uow, *, credential: WebAuthnCredentialRecord,
    challenge: WebAuthnChallengeRecord, principal: AdminSessionPrincipal,
    proof_public_key_p256_jwk_json: bytes, now: datetime
) -> OwnerLockoutQualificationV1 | None
```

Call immediately after `_insert_loopback_proof` and before the existing login commit.
For ordinary credentials unrelated to a pending committed run, return None. For an
exact matching pending run, verify the run/retirement record and:

- Match canonical replacement UUID/hash/COSE hash/version, required owner_admin
  capability, RP/origin and deterministic user handle, as well as owner/subject/profile
  and installation/source continuity and current `recovery_generation_after`.
- Match the actual canonical proof public key to the run's frozen key. There is no
  client `run_completed` or qualification flag. Existing login inputs remain ordinary
  assertion/proof key; the server finds the run by exact credential identity.
- Require the actual consumed login challenge and newly inserted credential-linked
  session/proof from this writer. The retirement lane must have made every precommit
  login challenge unusable; this assertion therefore belongs to a fresh post-replacement
  normal login, not the registration ceremony or stale challenge.
- Require the retirement lane's exact authenticated receipt and all its old-authority
  rejection postconditions. A row merely saying `replacement_committed` is insufficient.
- Append actual login qualification audit, insert the immutable qualification and CAS
  the run to `replacement_login_verified`. All happen in the same transaction as
  login challenge consumption, counter update and canonical session creation.

Mismatch on a pending run fails closed for qualification. Do not silently mark a
different proof-key login qualified. Keep the pending run/status available so the
original bound browser can perform the qualifying normal login. A deliberate change
of browser binding would require a separately authenticated, scoped operation; this
design does not invent one.

The ordinary login transaction associates the proof public key with the session;
`verify_once(LoopbackProofRequest) -> LoopbackProofVerification` later verifies actual
DPoP possession, rotates nonce and checks current session authority. An authenticated
status call through that real path is useful end-to-end acceptance evidence, but a UI
status response never writes the qualification. Login retry after an already committed
qualification leaves its immutable receipt unchanged.

## Independent family guard in real writer paths

Proposed required port:

```text
require_lockout_recovery_qualified_in_uow(
    uow, *, household_id: UUID, owner_subject_id: UUID, now: datetime
) -> OwnerLockoutQualificationV1
```

Inject it as a required production dependency into `ProfileService` and
`EnrollmentService`. Call it in `ProfileService.create` after current owner/guardian
validation and before `uow.profiles.insert`, and in
`EnrollmentService._request_in_active_uow` before `uow.enrollments.create`. This covers
both direct/service and prepared/coordinator paths in the actual mutation UoW.
Preserve all existing fresh passkey, guardian, consent, privacy and action-ownership
checks. Do not replace them with the recovery guard.

Read the current authoritative installation closure/current-owner/recovery generation
and authenticate the exact qualification receipt and its referenced run/retirement
chain. For onboarding require the real original setup request/closure and attended
installed provenance. Missing, stale, synthetic, cross-owner, cross-installation,
conflicting or corrupted evidence denies. Neither optional None nor an always-allow
test double may enter production composition. No route/UI feature flag supplies proof.
The first-owner initializer remains separate from ordinary `ProfileService.create`.

## Reuse of existing offline integration fixtures and required coverage

Root owns all later runtime/testing. These are source-inspected reuse points, not tests
executed during this report:

- `tests/integration/storage/conftest.py::migrated_database` provides fresh encrypted
  migrated storage. Use the real migration chain and exact `AsyncUnitOfWorkFactory`.
- `tests/integration/storage/test_owner_recovery_runtime.py::RecoveryRuntime`,
  `recovery_runtime`, `prepare_factors`, `factor_state` and
  `tests/identity_support.py::build_test_task1_accounting_factory`,
  `task1_test_identity_keys` already compose actual RecoveryService/LocalAuthentication/
  LocalPresence/audit against the same factory. Adapt/extract helpers to use the
  new exact action binding and run; do not directly insert a recovery grant or
  qualification in the positive integration acceptance.
- `tests/integration/storage/test_production_owner_passkeys.py::_registration_attestation`
  constructs genuine CBOR/COSE attestation with UP+UV, and `_assertion` creates real
  P-256 signatures. `_assertion` currently hardcodes `_CREDENTIAL_ID`; parameterize a
  shared fixture helper so replacement assertions use the newly attested exact ID.
  `_proof_public_key_b64`, `_cose_p256_public_key` and `_user_handle` supply real formats.
  `_user_handle` currently hardcodes `:1:1`; generalize only in test support for cases
  with other unchanged owner/profile generations.
- Reuse the real login calls from
  `test_production_passkey_login_issues_dpop_bound_session_and_rejects_replay`, the
  stale/deadline race patterns `_RegistrationOptionsRace` and
  `_RegistrationVerificationClockAdvance`, factory binding test at :508 and
  `tests/integration/storage/test_async_transactions.py` cancellation/commit failure
  injection patterns. Exercise a later real DPoP protected request as session proof.
- Keep `test_composed_recovery_is_atomic_single_use_and_not_passkey_authority` and
  ordinary registration/session negatives unchanged in meaning.

New acceptance must call reserve -> actual fixture attestation -> real factor
producers/RecoveryService -> canonical replacement -> old-authority denial -> actual
normal assertion/login -> protected DPoP request -> real family writer. Old passkey
private keys are unavailable to the positive recovery phase. Test fixtures must never
be counted as an attended installed drill outside their isolated target/trust scope.

Cover every phase rollback/crash/lost response and restart, factor rollback vs later
replacement rollback, cancellation racing factor/final writer, simultaneous finish,
exact same-run retries, late candidate substitution, changed owner/profile/subject/
recovery generation, changed key/RP/origin/install/source identity, expired grant or
challenge after external verification, source/readback database substitution, tampered
rows with still-valid SQL shapes, missing/forged retirement receipt, old passkey/session/
grant/proof rejection, successful login with unrelated key not qualifying, committed
login with lost token response, multiple normal logins not rewriting the receipt,
and restart/restore retaining closure without synthesizing qualification.

For both family writers, call the real public/coordinator and `_in_uow` entry paths
with otherwise valid fresh passkey/consent/current owner: no receipt, factor-only,
replacement-only, synthetic production receipt, wrong run/owner/install/generation
must fail before insertion; valid exact qualified scope succeeds and rollback leaves
no family rows. New migrations need malformed/null/state-shape/index/uniqueness tests,
single-head and package-asset checks. Broader retirement coverage is in that lane.

## Source review conclusion

This is a runnable transaction design once the approved first-owner installation
identity/closure contract and retirement writer are composed. The exact owner identity
and setup closure remain intact. There is no factor-verification duplicate, parallel
usable credential table, recovery-created session, browser-authored qualification or
family-write bypass. Production source still lacks these new pieces; this document
does not mark boundary 8 complete or authorize executing recovery on the real Mac.

## Addendum — ordinary login uses its own fresh proof key

Source review found a concrete conflict in the original qualification proposal:
`apps/admin/src/api/owner-console-client.ts:637–672` always calls `createProofKey()`
inside `loginWithPasskey`, passes that fresh public JWK with the ordinary assertion
(:654–660), then retains that new private key in memory (:669). Requiring this key to
equal the recovery run's frozen browser key would reject the default flow and strand
qualification after tab loss. The adopted authority proposal binds the *replacement
request* to its recovery browser key; it does not require ordinary future login to
reuse that key.

**Resolution:** preserve the original recovery proof-key binding permanently for
candidate/factor/replacement/status/cancellation operations. Permit ordinary login
with the exact committed replacement passkey to establish its own fresh session key.
There is no recovery-key rebinding, replacement retry, new credential or extra factor
authority. Qualification requires the ordinary signed WebAuthn assertion from the
exact new credential **and** actual possession of the fresh ordinary session key.

The source makes these two events distinct. `_verify_login_passkey_assertion`
(`C/services/auth/owner_passkeys.py:215–295`) verifies the passkey assertion and stores
the provided public proof key, but does not verify a signature by that proof key.
`verify_once` (:304–340) does verify its signature, nonce, token, method, URL, body,
freshness and replay; it then rechecks current principal and credential-linked session
authority before committing. Simply hashing the public key at login is not possession.

Use the existing two real transactions without changing the normal login protocol:

1. The ordinary login writer's proposed hook records a private authenticated
   **login evidence row**, after its session/credential/proof insertion and before
   its commit. Match the exact replacement credential/hash/version, run, retirement
   receipt and current installation/owner/recovery scope. Record the *new ordinary*
   session proof key; do not compare it to the recovery key. Leave the run in
   `replacement_committed` and the family guard closed.
2. In `verify_once`, after DPoP verification, replay/nonce transition, current principal
   and `_require_webauthn_session_authority`, and before the same commit, a narrow
   qualifier loads that exact session's authenticated login evidence, matches the
   verified key/token/session and rechecks run/retirement/current scope. It appends
   qualification audit, inserts the immutable qualification and CASes the run to
   `replacement_login_verified`. An ordinary protected status/credential read is
   enough to exercise this path; the browser never supplies a success flag.

The minimal additional table is `owner_lockout_login_evidence` with exact columns:
`admin_session_id` (UUID PK/FK admin_sessions), `run_id` (UUID FK runs),
`login_challenge_id` (UUID UNIQUE/FK webauthn_challenges),
`session_proof_key_sha256` (32-byte BLOB), `authenticated_at` (strict UTC TEXT),
`evidence_json` (strict canonical BLOB 1..16384), `integrity_key_id` (1..128 TEXT),
`integrity_hmac` (32-byte BLOB); add index `(run_id, authenticated_at)`.
Its immutable evidence schema contains `schema_version`, `run_id`, `admin_session_id`,
`login_challenge_id`, `replacement_credential_id`, `replacement_credential_id_sha256`,
`replacement_credential_version`, `recovery_generation`, `session_proof_key_sha256`,
`run_replacement_evidence_commitment`, `authenticated_at`. Authenticate all projections
and snapshot fields. Existing canonical session authority and run supply the remaining
scope; compare them inside each hook. This is evidence, never a new session authority.

Each successful ordinary login while the run is pending may create its own immutable
session evidence; do not overwrite an earlier session's row or require an old token.
The unique qualification per run is finalized by the first currently valid session
with successful DPoP. Another valid session observes the same terminal receipt.
An expired/revoked or stale session cannot finalize it. A rollback of the proof writer
rolls back qualification together with nonce/replay changes. Retain referenced evidence;
unused expired-session evidence may be pruned using existing bounded session retention.

For the final receipt, replace the ambiguous `browser_proof_key_sha256` with both
`recovery_proof_key_sha256` (immutable original run key) and
`login_proof_key_sha256` (the actually verified normal-session key). Add
`login_proof_jti_sha256` and `login_proof_verified_at`; `qualified_at` is this successful
proof transaction's time. The linked `login_admin_session_id` and `login_challenge_id`
identify the exact login evidence. No raw token, proof signature or private key is kept.

This supersedes earlier text requiring post-replacement key equality, final qualification
inside the assertion transaction, and calling the first protected request optional.
It also supersedes the two-table count: this choice adds one small login-evidence table.
All existing factor checks, exact replacement/candidate binding, atomic retirement,
setup closure, current scope and independent family writer guard remain unchanged.

After loss of the original tab at any point *after replacement commit*, a new tab uses
the existing ordinary passkey login, a new proof key and its first protected request.
The server discovers the pending run from the exact replacement credential/session;
knowledge of the recovery run ID or possession of its obsolete browser key is not
required. If an earlier login or proof response was lost, another normal login still
works and either finishes pending qualification or observes the existing receipt.
Recovery status access under the original key does not gate normal owner access.

Add source acceptance for the unmodified `loginWithPasskey` key-generation behavior,
tab loss immediately after replacement and after login-but-before-proof, new ordinary
key qualification, no qualification before DPoP, incorrect/replayed/new-key proofs,
old recovery key unable to authenticate the new session, wrong replacement credential,
revoked session, changed owner/install/recovery scope and lost proof-commit response.
The real family writer must remain closed before proof commit and open afterward only
with all its existing fresh action-bound passkey/consent/current-owner checks satisfied.
This addendum is source-only; no runtime or production/test code was changed.
