# Owner lockout reservation and candidate producer — source proposal

2026-09-24. Source inspection only. No Python import, Python execution, test run,
production edit, Git operation, installation access, native authentication,
network/device operation or cleanup was performed. This document stays within the
adopted retirement/persistence design. All APIs labelled proposed are absent today.
Paths are repository-relative; `C/` means `apps/core/src/tuntun_core/`.

## Recommendation

The next self-contained component is **the internal reservation bundle producer**:
produce real WebAuthn registration options, a canonical `owner_recovery` challenge,
one authenticated `reserved` run and its authenticated retirement snapshot in the
same existing writer. It issues no credential, factor grant, session or qualification.
Follow it with an actual attestation verifier and the authenticated
`reserved/revision=1 -> candidate_verified/revision=2` transition.

Keep this internal until candidate proof, the same-writer RecoveryService recorder,
producer fences, ordinary login evidence/DPoP qualification and exposure prerequisites
are connected. This is sequencing of already adopted work, not a new public flow.

The reservation producer can accept an internally supplied expected `OwnerLockoutScope`
and call the existing closed-enrollment lease to authenticate it. It must not accept
browser-authored installation scope as authority. A later convenience method that
derives the scope from the lease is useful but not required to implement this narrow
component: the existing `require_scope_in_uow` already validates every scope field
against authenticated installation records and the current database.

## Current source and constraints

- `C/services/auth/owner_lockout_records.py:125` already defines the complete strict
  reservation; the actual field is `enrollment_closure_id`, and
  `original_setup_request_id` is strictly `None`. Use this implemented intact-owned
  installation scope, rather than copying obsolete setup-closure field names from
  the original proposal.
- `OwnerLockoutRun.phase_shape` fixes revision 1/2/3/4/5 for reserved/candidate/factors/
  replacement/login. `parse_run_columns` authenticates all columns and phase links.
  `OwnerLockoutCandidateV1.canonical_record` already supplies the final credential.
- `C/adapters/sqlcipher/owner_lockout_repositories.py:1024` already computes the
  bounded complete retirement snapshot and preserved-state commitment. It reserves
  capacity for exactly six run-owned artifacts. Call it **before inserting this run's
  challenge**; otherwise the challenge enters its own frozen prior-authority set and
  final `require_exact_prior_authority_in_uow` correctly rejects the overlap.
- Repository methods to insert a reservation, lookup an idempotency request and stage
  a candidate do not exist. The private insert allowlist currently permits only
  retirement receipts; explicitly extend it for runs and retirement snapshots, with
  exact column allowlists. Do not expose an unrestricted table-name insert helper.
- `C/services/auth/owner_lockout_challenge.py:44` `require_pending` requires a candidate
  and final binding. It cannot validate a reserved run. Factor its common exact
  canonical-challenge checks into proposed `require_reserved(...) -> ActionBinding`;
  `require_pending` must reuse that and add candidate/hash/final-binding checks.
- Migration `0026_owner_lockout_transaction` already admits `owner_recovery`, all run
  phases, exact challenge links, snapshot table and unfinished-owner uniqueness.
  This producer needs no migration and no second challenge table.
- `tests/owner_lockout_support.py:2140` onward currently hand-builds and inserts a
  `candidate_verified` run. Its challenge JSON contains only `challenge`, and its
  `auth.owner-lockout.fixture-attestation.v1` commitment is not actual attestation
  evidence. This is valid lower-committer test support, but not producer acceptance.
- `C/services/auth/webauthn.py:134,202` provides the actual registration-options and
  registration-verification implementations. `VerifiedWebAuthnRegistration` is data,
  not a browser-acceptable trust token. The coordinator must call the real verifier;
  no endpoint accepts that dataclass or a `verified=True` input.
- `C/deploy/owner_lockout_scope.py:94` binds scope validation to the exact retained
  original UoW and authenticated closed enrollment. Keep factory identity binding
  and original-UoW terminal custody, as in `OwnerLockoutReplacementCommitter`.
- `OwnerLockoutFinishProofVerifier` has an explicitly finish-only signature domain.
  It must not authorize reservation/candidate operations by relabelling their data
  as a finish intent.

## Proposed narrow APIs

```python
# Internal service, with exact factory, clock, ClosedEnrollmentAuthority,
# real WebAuthnCeremonyVerifier, relying party, record authenticator and
# canonical challenge binding root/key composed once.
async def reserve(
    self,
    *,
    expected_scope: OwnerLockoutScope,  # trusted internal hint, reauthenticated
    idempotency_key: UUID,
    recovery_public_jwk: bytes,        # canonical public-only P-256 JWK
) -> OwnerLockoutReservedOptions: ...

# Private SQL facade; no commit, nested UoW or external verification.
async def find_reservation_request_in_uow(
    self, *, installation_epoch_id: UUID, idempotency_key: UUID,
) -> OwnerLockoutRun | None: ...

async def insert_reserved_in_uow(
    self, run: OwnerLockoutRun, snapshot: RetirementSnapshot,
    challenge: WebAuthnChallengeRecord, *, now: datetime,
) -> OwnerLockoutRun: ...

# Canonical repository: exact ID lookup is useful before a candidate has a hash.
async def find_open_by_id_in_uow(
    self, purpose: WebAuthnChallengePurpose, challenge_id: UUID,
    *, now: datetime,
) -> WebAuthnChallengeRecord: ...

# Candidate coordinator receives browser attestation, not candidate evidence.
async def verify_candidate(
    self, run_id: UUID, attestation: PasskeyRegistrationApi,
    proof: RecoveryRequestProof,
) -> OwnerLockoutRunView: ...

# Only the service that called real verify_registration uses this internal hook.
async def stage_candidate_in_uow(
    self, before: OwnerLockoutRun, challenge: WebAuthnChallengeRecord,
    candidate: OwnerLockoutCandidateV1, *, now: datetime,
) -> OwnerLockoutRun: ...
```

`OwnerLockoutReservedOptions` needs just the existing run view and
`public_key_options_json_b64`/`expires_at`; optionally the exact reservation commitment
required by candidate proof. Do not return installation internals or retired-member
details to the browser. The trusted internal producer may return the full run to
lower integration code; public projection is a separate exposure concern.

The lookup is deliberately by installation and idempotency UUID *without filtering
by the supplied key*. This permits detection of a changed proof key for the same
request. Read at most two rows and deny ambiguity; then authenticate the loaded run
and compare exact scope/key/RP/origin. The schema's narrower three-column unique key
does not itself reject a reused request UUID under a different key after an earlier
run is terminal. A different browser key is not a request replay. Do not add a schema
change merely to enforce this service-level denial.

## Reservation sequence and exact frozen data

1. Validate exact nonzero UUID request and canonical public JWK. Select RP/origin
   from trusted configured loopback relying party; do not take these from the browser.
2. Acquire the existing closed-enrollment lease and retain/bind the exact original
   factory UoW before entering it. Read clock after writer acquisition. Authenticate
   `expected_scope` through the lease. Read the unique positive current recovery
   epoch and reject `>= MAX_GENERATION` (the records use the JSON safe-integer ceiling,
   which is narrower than SQLite's integer ceiling).
3. Lookup request replay before minting IDs or taking a new snapshot. An exact live
   reservation returns its original canonical challenge/options; do not change any
   bytes, deadline or revision. A progressed exact run returns its actual state;
   it does not restart registration. A terminal run does not become a new run.
   Changed key/scope/RP/origin denies. Authenticate its challenge before returning
   options. The unfinished-owner unique index excludes a second different run.
4. Mint the run UUID, reserved credential UUID, canonical challenge UUID and the
   prepare action's proposal/turn/session UUIDs once. The action's `session_id` is a
   binding correlation UUID; it is not an `admin_sessions` row.
5. Compute the retirement snapshot before inserting run-owned authority. Build the
   reservation with `g`, `g+1`, exact scope, configured RP/origin, current owner handle,
   public recovery key and its SHA-256, IDs, snapshot commitment/counts, and
   `[created_at, created_at + 120 seconds)`.
6. Generate a fresh 32-byte challenge and real options with
   `WebAuthnCeremonyVerifier.registration_options`, required UV and the canonical
   SHA-256 owner handle. Options generation is pure local formatting; it may be
   performed here under the writer because no authenticator/native operation occurs.
   Alternatively perform it outside SQL after a scope/epoch capture and repeat the
   exact scope/epoch check before insertion. Actual browser ceremony and attestation
   verification always happen outside the writer.
7. Build and seal the prepare binding and canonical challenge, insert challenge,
   run, snapshot in FK order, authenticate readback of all three, commit once.
   No canonical credential or factor authority is written.
8. On failure, preserve original-UoW custody. Readback after terminal release uses
   the same lease/scope and exact original IDs/key/request. Exact fully authenticated
   three-row bundle proves commit. Partial state or unresolved outcome stays unresolved.
   Do not resample a challenge or start a new request to bypass ambiguity.

The challenge binding uses
`authenticator.parameter_commitment(reservation.canonical())`, exactly as the current
`OwnerLockoutChallengeVerifier` expects. At candidate stage derive the final binding
from that authenticated prepare binding, changing **only** `action_name` and
`parameter_commitment`. Minting new proposal/turn/session IDs at candidate time breaks
the existing committer's prepare/final equality check.

Use real `registration_options` output in the one canonical challenge record. The
canonical challenge snapshot HMAC binds options, challenge bytes/hash, prepare binding,
all scope columns and dates. Do not add run-local challenge bytes as another authority.
The reservation references the challenge UUID; the later candidate records its hash.

Normal challenge slot accounting must precede freezing the snapshot if it may expire
or remove old rows. Prefer an extracted shared quota check with no cleanup in this
narrow producer. Calling `_reserve_webauthn_challenge_slot` after freezing the snapshot
can remove old members that the run has just committed to retire. Never delete the
newly referenced challenge or old qualification evidence.

## Complete narrow construction sketch

This is source-only code for the pure reservation-bundle constructor. Its inputs
are generated/authenticated by steps 1–5; it deliberately does not own a transaction,
issue authority, accept browser candidate fields, or produce installed success.
All helpers/types referenced below exist today. The constructor needs only normal
imports; it introduces no schema, transport or new cryptographic format.

```python
import base64
import hashlib
from datetime import datetime, timedelta
from uuid import UUID

from tuntun_contracts.actions import ActionBinding
from tuntun_contracts.base import canonical_bytes
from tuntun_core.services.auth.owner_lockout_records import (
    MAX_GENERATION,
    OwnerLockoutRecordAuthenticator,
    OwnerLockoutReservationV1,
    OwnerLockoutRun,
    OwnerLockoutScope,
    RetirementCounts,
    RetirementIntent,
    RetirementSnapshot,
    parse_run_columns,
    parse_snapshot_columns,
    run_columns,
)
from tuntun_core.services.auth.owner_passkeys import (
    _binding_hmac,
    _seal_webauthn_challenge,
)
from tuntun_core.services.auth.persistence import WebAuthnChallengeRecord
from tuntun_core.services.auth.webauthn import (
    WebAuthnCeremonyVerifier,
    WebAuthnRelyingParty,
)
from tuntun_core.services.storage_time import utc_storage


def build_reserved_bundle(
    *,
    scope: OwnerLockoutScope,
    snapshot: RetirementSnapshot,
    authenticator: OwnerLockoutRecordAuthenticator,
    relying_party: WebAuthnRelyingParty,
    recovery_public_jwk: bytes,
    run_id: UUID,
    idempotency_key: UUID,
    reserved_credential_id: UUID,
    challenge_id: UUID,
    proposal_id: UUID,
    turn_id: UUID,
    binding_session_id: UUID,
    challenge_bytes: bytes,
    now: datetime,
    binding_root: bytes,
    binding_key_id: str,
) -> tuple[OwnerLockoutRun, WebAuthnChallengeRecord, dict[str, object]]:
    identifiers = (
        run_id, idempotency_key, reserved_credential_id, challenge_id,
        proposal_id, turn_id, binding_session_id,
    )
    if any(type(value) is not UUID or value.int == 0 for value in identifiers):
        raise TypeError("owner_lockout_exact_identifiers_required")
    if len(set(identifiers)) != len(identifiers):
        raise ValueError("owner_lockout_reserved_identifiers_collide")
    if type(scope) is not OwnerLockoutScope or type(snapshot) is not RetirementSnapshot:
        raise TypeError("owner_lockout_exact_reservation_scope_required")
    if snapshot.run_id != str(run_id) or snapshot.scope != scope:
        raise PermissionError("owner_lockout_snapshot_link_mismatch")
    generation = snapshot.recovery_generation
    if not 1 <= generation < MAX_GENERATION:
        raise PermissionError("owner_lockout_recovery_generation_overflow")
    if type(challenge_bytes) is not bytes or len(challenge_bytes) != 32:
        raise TypeError("owner_lockout_exact_challenge_required")
    if type(recovery_public_jwk) is not bytes:
        raise TypeError("owner_lockout_exact_recovery_key_required")
    if type(binding_root) is not bytes or len(binding_root) != 32:
        raise ValueError("owner_lockout_challenge_root_required")
    if type(binding_key_id) is not str or not 1 <= len(binding_key_id) <= 128:
        raise ValueError("owner_lockout_challenge_key_id_required")
    if type(relying_party) is not WebAuthnRelyingParty or relying_party.origin not in {
        "http://localhost:8787", "http://127.0.0.1:8787",
    }:
        raise PermissionError("owner_lockout_loopback_relying_party_required")
    user_handle = hashlib.sha256(
        (
            f"{scope.household_id}:{scope.owner_subject_id}:"
            f"{scope.owner_generation}:{scope.profile_version}"
        ).encode("ascii")
    ).digest()
    expires = now + timedelta(seconds=120)
    reservation = OwnerLockoutReservationV1(
        **scope.model_dump(mode="python"),
        schema_version="tuntun.owner-lockout.reservation.v1",
        run_id=str(run_id),
        idempotency_key=str(idempotency_key),
        recovery_generation_before=generation,
        recovery_generation_after=generation + 1,
        browser_proof_public_key_p256_jwk_json=recovery_public_jwk.decode("utf-8"),
        browser_proof_key_sha256=hashlib.sha256(recovery_public_jwk).hexdigest(),
        reserved_credential_id=str(reserved_credential_id),
        registration_challenge_id=str(challenge_id),
        rp_id=relying_party.rp_id,
        origin=relying_party.origin,
        capability="owner_admin",
        user_handle_b64=base64.b64encode(user_handle).decode("ascii"),
        retirement_intent=RetirementIntent(
            snapshot_run_id=str(run_id),
            snapshot_commitment=authenticator.commitment(
                "auth.owner-lockout.retirement-snapshot.v1", snapshot.canonical()
            ),
            counts=RetirementCounts.from_members(snapshot.members),
        ),
        created_at=utc_storage(now),
        expires_at=utc_storage(expires),
    )
    prepare = ActionBinding(
        household_id=UUID(scope.household_id),
        subject_id=UUID(scope.owner_subject_id),
        proposal_id=proposal_id,
        turn_id=turn_id,
        session_id=binding_session_id,
        idempotency_key=idempotency_key,
        action_name="credential.owner_lockout.prepare",
        resource_type="credential",
        resource_id=reserved_credential_id,
        parameter_commitment=authenticator.parameter_commitment(reservation.canonical()),
        policy_version="phase1-v1",
    )
    options = WebAuthnCeremonyVerifier(relying_party).registration_options(
        challenge=challenge_bytes,
        user_handle=user_handle,
        user_name=scope.owner_subject_id,
        user_display_name="Tuntun Owner",
    )
    # Empty excludes are valid WebAuthn options. Collision checks at candidate
    # staging and finish remain mandatory for ID bytes/hash, UUID and public key.
    challenge = _seal_webauthn_challenge(
        binding_root,
        WebAuthnChallengeRecord(
            id=challenge_id,
            purpose="owner_recovery",
            challenge_bytes=challenge_bytes,
            challenge_sha256=hashlib.sha256(challenge_bytes).digest(),
            public_key_options_json=options.public_key_options_json.encode("utf-8"),
            binding_json=canonical_bytes(prepare),
            binding_hmac_key_id=binding_key_id,
            binding_hmac=_binding_hmac(binding_root, prepare),
            snapshot_hmac_key_id=binding_key_id,
            snapshot_hmac=bytes(32),
            household_id=UUID(scope.household_id),
            subject_id=UUID(scope.owner_subject_id),
            credential_id=reserved_credential_id,
            prepared_mutation_id=None,
            auth_grant_id=None,
            admin_session_id=None,
            idempotency_key=idempotency_key,
            access_mode="loopback",
            rp_id=relying_party.rp_id,
            origin=relying_party.origin,
            capability="owner_admin",
            owner_generation=scope.owner_generation,
            profile_version=scope.profile_version,
            session_version=None,
            issued_at=now,
            expires_at=expires,
            consumed_at=None,
        ),
    )
    run = OwnerLockoutRun(
        reservation=reservation,
        candidate=None,
        binding=None,
        factors=None,
        replacement=None,
        state="reserved",
        revision=1,
        updated_at=reservation.created_at,
        closed_at=None,
        close_reason=None,
    )
    values = run_columns(run)
    values["integrity_key_id"], values["integrity_hmac"] = authenticator.seal(
        "auth.owner-lockout.run.v1", values
    )
    parse_run_columns(values, authenticator)
    snapshot_values = {
        "run_id": str(run_id),
        "members_json": snapshot.canonical(),
        "member_count": len(snapshot.members),
    }
    snapshot_values["integrity_key_id"], snapshot_values["integrity_hmac"] = (
        authenticator.seal("auth.owner-lockout.retirement-snapshot.v1", snapshot_values)
    )
    parse_snapshot_columns(snapshot_values, run, authenticator)
    return run, challenge, snapshot_values
```

The returned snapshot columns are an implementation convenience, not permission to
skip revalidation. `insert_reserved_in_uow` must independently recompute the snapshot
in that same writer, compare equality, authenticate the run/snapshot/challenge and
check current scope/epoch before three inserts. The outer caller must have just
authenticated the closed-enrollment scope via its bound lease.

The full new insertion primitive is the following bounded algorithm, reusing existing
repository functions. This is its complete behavioral contract; no broad generic
upsert, phase bypass or hidden side effect is necessary:

```text
insert_reserved_in_uow(run, supplied_snapshot, challenge, now):
  require exact record types, run.state == reserved, run.revision == 1
  require run.updated_at == run.reservation.created_at
  require created_at <= now < expires_at
  require_current_scope_in_uow(run, committed=False)
  fresh = snapshot_prior_owner_authority_in_uow(
      run.scope, run_id=run.run_id,
      recovery_generation=run.recovery_generation_before)
  require fresh == supplied_snapshot
  seal run_columns(run), then parse_run_columns(the_sealed_columns)
  seal fresh snapshot columns, then parse_snapshot_columns(..., run, authenticator)
  challenges.require_reserved(challenge, run, authenticator, now=now)
  require no existing credential with reserved UUID
  require no other canonical challenge reserving the same credential UUID
  insert canonical challenge through uow.webauthn_challenges.insert_in_uow
  insert exact sealed run columns through explicit table/column allowlist
  insert exact sealed snapshot columns through explicit table/column allowlist
  require await load_in_uow(run.run_id) == run
  load canonical open challenge by ID and require byte-exact record equality
  return run  # caller commits once; this primitive never commits
```

On normal request replay, call the lookup and return the previously authenticated
bundle before this insertion primitive. Do not recompute a fresh prior snapshot
over an already-inserted run challenge and treat the result as a legitimate update.

## Reserved challenge verification

Proposed `require_reserved` must verify the same snapshot HMAC and canonical prepare
binding HMAC as `require_pending`, then all of these exact fields:

- Canonical `WebAuthnChallengeRecord` type, purpose `owner_recovery`, UUIDs for
  challenge/reserved credential/household/owner/idempotency match reservation.
- RP, origin, owner_admin capability, loopback mode, unchanged owner/profile
  generations, challenge SHA-256 and exact reservation issue/expiry times.
- `prepared_mutation_id`, `auth_grant_id`, `admin_session_id`, `session_version`,
  `consumed_at` are all NULL; `issued_at <= now < expires_at`.
- Binding action `credential.owner_lockout.prepare`, exact subject/household,
  idempotency UUID, resource type `credential`, reserved credential UUID, configured
  policy version; parameter commitment equals reservation canonical bytes.
- Parse/validate actual options against challenge/RP/user handle/required UV. The
  constructor already uses real options; the reader must at least authenticate the
  complete options bytes through the existing snapshot HMAC. Do not accept a matching
  client-provided options blob instead of the stored challenge.

`require_pending` then adds candidate challenge SHA-256, candidate deadline, and exact
prepare/final action-binding equality. No relaxation of existing finish checks.

## Actual attestation and candidate transition

Candidate verification has two UoWs with the real cryptographic call between them:

1. Load/authenticate exact reserved run, snapshot and canonical open challenge; check
   closed scope and current epoch; validate recovery-key request proof. Release the
   first original UoW fully before cryptography. Retain immutable run/challenge data.
2. Call `WebAuthnCeremonyVerifier.verify_registration(attestation=actual_request,
   expected_challenge=stored.challenge_bytes,
   expected_user_handle=base64.b64decode(run.reservation.user_handle_b64))` outside SQL.
   Require UV; the actual verifier already rejects missing UP/UV, wrong challenge,
   origin/RP, algorithm or credential-ID mismatch.
3. Under a new bound original writer, read time after acquisition; authenticate the
   current row and require it equals the observed revision-1 run, authenticate closed
   scope and epoch, reload the same canonical challenge and require exact equality.
   Revalidate request proof freshness. Never consume the challenge at this stage.
4. Build `OwnerLockoutCandidateV1` exclusively from the real verifier output,
   reservation/challenge, current writer time and canonical attestation request
   commitment. Expiry stays the original reservation/challenge expiry.
5. Derive final binding from `require_reserved`'s authenticated prepare binding by
   changing only name to `credential.owner_lockout.replace` and parameter commitment
   to `replacement_parameters(reservation, candidate)`. Use full `ActionBinding`
   validation for the result. Reuse all other IDs exactly.
6. Reject collision with any canonical credential by reserved UUID, credential bytes,
   credential hash or public COSE bytes, exactly as finish does today. Also reject a
   collision with another run reservation if applicable; never depend on only active
   or same-RP credential lookup.
7. Construct the complete `candidate_verified` run with revision 2 and no factors or
   replacement; seal and `parse_run_columns` it; CAS original `id`, `state`, `revision`,
   `integrity_key_id`, `integrity_hmac`, as `record_replacement_in_uow` does. Read back
   through `load_in_uow`. Commit once. No credential/session/grant insertion.

Use a dedicated HMAC purpose such as
`auth.owner-lockout.attestation-request.v1` over `canonical_bytes(attestation)` for
`candidate.attestation_request_commitment`. The proof payload should contain a public,
domain-separated SHA-256 of those same canonical request bytes, run UUID and immutable
reservation commitment plus recovery-key digest and issue time; its signature domain
must be candidate-specific. This is the adopted recovery-key binding of candidate
operations, not a new authority. Implement/review it before making the browser method
reachable. A finish-domain proof or ordinary admin-session DPoP proof is not accepted.

Request replay after a candidate has been frozen compares the authentic attestation
request commitment and immutable reservation/challenge linkage and returns the stored
candidate. Do not regenerate `verified_at`, candidate bytes, action IDs or deadlines.
The same request may be reverified outside SQL when appropriate, but the persisted
verifier output remains immutable. A different attestation request, even if it happens
to describe a key with matching metadata, is a substitution and denies. Phase-specific
readback follows the committer's original-terminal-release discipline.

## Authentic offline inputs and assertions

Use `tests/owner_lockout_support.py`'s existing installed-fixture custody and
`snapshot_probe` branch to obtain the real head database, services/current owner,
authenticated closure and prior-authority rows before any run seed. A new producer
acceptance fixture should stop at that point and compose the internal producer with
the exact same factory, keys, fake clock and `ClosedEnrollmentAuthority(...,
execution_provenance="offline_fixture")`. Do not call the default fixture and then
delete its seeded run to manufacture a clean start.

The exact reusable synthetic inputs are:

| Input | Authentic offline value / source |
| --- | --- |
| Household | `00000000-0000-4000-8000-000000009201` |
| Owner | `00000000-0000-4000-8000-000000009202` |
| Owner/profile/subject generations | `1 / 1 / 1`, read and verified from the fixture |
| Narrow epoch | `1`, read from `owner_admin_recovery_epochs`; replacement target `2` |
| Fake base clock | `2026-09-20T00:00:00.000000Z`; use the actual fixture clock, which advances during setup |
| Installation / closure | Existing authenticated `issued_install` intent and actual closure `str(old.id)`; never invent these IDs |
| RP / origin | `localhost` / `http://localhost:8787` |
| Recovery proof key | `ec.derive_private_key(73, ec.SECP256R1())`; `owner_lockout_support._public_jwk` gives canonical public JWK |
| New passkey | `ec.derive_private_key(79, ec.SECP256R1())`; actual P-256/COSE output |
| New credential bytes | `b"replacement synthetic canonical credential"` |
| Challenge test vector | `bytes(range(32))`, supplied through an injected random-byte source only in this offline test |
| User handle | SHA-256 ASCII `"00000000-0000-4000-8000-000000009201:00000000-0000-4000-8000-000000009202:1:1"` |
| PIN | Existing `PIN = "runtime owner pin 753951"` |
| Recovery code | Existing `RECOVERY_CODE = "runtime recovery code 246810"` |
| Preserved unused code | `"unused synthetic recovery code 864209"` |

For deterministic new UUIDs, use distinct nonzero UUIDs with suffixes `009301` through
`009307`, all in the existing fixture's `00000000-0000-4000-8000-...` format, for run,
idempotency, reserved credential, challenge, proposal, turn and binding-session in that
order. These are server randomness fixtures, not browser authority.

Build real attestation by calling the existing
`tests/integration/storage/test_production_owner_passkeys.py::_registration_attestation`
with the new key, exact options-decoded challenge and new credential bytes. The helper
already creates:

```text
clientDataJSON:
  type = webauthn.create
  challenge = base64url(exact canonical challenge bytes), no padding
  origin = http://localhost:8787
  crossOrigin = false

authData:
  SHA256(b"localhost") || 0x45 || uint32be(0) || 16 zero AAGUID bytes
  || uint16be(len(credential_id)) || credential_id || real EC2/ES256/P-256 COSE key

attestationObject = CBOR({fmt: "none", attStmt: {}, authData: authData})
PasskeyRegistrationApi uses standard canonical base64 and transports=("internal",).
```

The flags `0x45` mean UP + UV + attested credential data. `fmt="none"` is the real
configured attestation policy, not a claim of hardware/vendor attestation. The real
verifier must receive this fixture; do not monkeypatch it to return
`VerifiedWebAuthnRegistration`. Tests that only instantiate a candidate record do
not prove this producer.

Minimum independent checks for the narrow reservation slice:

1. Exactly one reserved run, its snapshot and canonical challenge persist; real
   options decode to the stored challenge, configured RP, exact user handle and UV
   required. No credential, grant, proof/session or qualification is added; epoch,
   current owner, PIN and recovery verifiers remain unchanged.
2. Snapshot was taken before the new challenge: none of the six eventual run-owned
   locators is in its frozen members. Its commitments/counts pass the existing
   `load_in_uow`/snapshot reader without a bypass.
3. Same request/scope/key returns identical run/options/deadline and no writes;
   changed key, scope, RP/origin or reused request under another key denies.
4. Missing/invalid/overflowed epoch, invalid or changed installation closure,
   malformed/noncanonical JWK, empty/foreign current owner and retirement-capacity
   exhaustion deny before any inserted bundle. No missing epoch is initialized here.
5. Failure after challenge insert, run insert or snapshot insert rolls back all
   three. Concurrent distinct requests for the same owner yield one unfinished run;
   repeated exact request converges on the authentic original bundle.
6. Scope/epoch change in an optional out-of-writer options window denies insertion.
   Readback after commit uncertainty waits for original terminal release; a different
   database/source, partial bundle or modified HMAC cannot be accepted as success.

Then candidate-stage acceptance adds real valid attestation -> revision 2; missing UV,
wrong challenge/origin/RP/credential ID, unrelated request proof, modified options,
expired ceremony, retired challenge, epoch change during verification and candidate
collision -> no transition. Exact retry preserves the frozen candidate. The canonical
challenge remains unconsumed until the existing committer consumes it.

Finally connect the actual PIN/presence/RecoveryService recorder and existing finish
proof/committer. The end-to-end test must reach `factors_consumed` through the recorder
inside the real factor writer, not through `_fixture_factor_update`; finish must
insert precisely the verifier-produced candidate and retire prior authority. This
proposal does not imply the current seeded-committer fixture already proves that path.

## Boundaries retained

The superseding persistence-design login addendum remains intact: recovery operations
stay bound to the immutable recovery proof key; ordinary post-replacement login uses
its own fresh key, and real first DPoP qualifies stored login evidence. Reservation or
attestation staging cannot create or imply that qualification. Existing identity and
guardian generations are unchanged; ordinary registration guards and last-key policy
remain intact. No public endpoint, listener, installed ceremony or family-write gate
is opened by this internal component.
