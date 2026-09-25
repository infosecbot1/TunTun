# Owner lockout entrypoint and factor composition — 2026-09-23

Source-only design supplement to the approved
`docs/superpowers/specs/2026-09-23-owner-lockout-authority-proposal.md` and
`.superpowers/sdd/first-owner-lockout-recovery-resolution.md`. No implementation,
tests, native operations, credentials, installed state, listener or network access
was performed. The installed owner-HTTP/per-listener composition remains a separate
major-design hold; this document does not select or adopt that runtime design.

Paths beginning `services/`, `bootstrap/`, `api/`, `cli/`, or `deploy/` below are
relative to `apps/core/src/tuntun_core/`. Proposed APIs are explicitly identified.
Persistence, retirement and generation details are owned by the parallel persistence
design; approved-Mac account checks and native cancellation are ROOT's lane.

## Finding and selected source integration

The existing low-level factor APIs can verify the current owner's PIN without a
session. The ordinary owner HTTP PIN route and ordinary passkey-add APIs cannot:
they require an existing owner principal/prepared action. The recovery coordinator
must call the low-level factor service directly and expose separate recovery routes.

Use a browser candidate ceremony followed by a local CLI factor ceremony. The
browser first proves possession of a fresh, memory-only proof key and creates a
candidate passkey through the existing RP's required-UV WebAuthn ceremony. The
candidate is validated and frozen without inserting an active credential. The CLI
then loads that exact run and gathers all three recovery factors against its exact
binding. It performs replacement through the coordinator. The browser returns to
ordinary passkey login afterward. Neither an old session nor an old passkey occurs
in this dependency chain.

Creating the actual candidate before factors resolves a real circularity: an
attested credential ID/public key does not exist until `navigator.credentials.create`
returns. A generic recovery grant collected before this point cannot bind that
actual new key. The pre-factor options/candidate steps grant no owner authority;
an authenticator-local candidate may exist even if subsequent recovery fails.

Alternative session-bound step-up/add reuse is ineligible for total lockout.
Alternative browser factor submission would require an additional trusted native
bridge and is unnecessary: the local CLI can call the existing services directly.

## Available APIs and exact constraints

| Need | Existing API / evidence | Correct use in recovery |
|---|---|---|
| PIN challenge | `LocalAuthenticationService.start(AuthenticationRequest)`; `services/auth/local.py:337–406`; contracts `policy.py:67–95` | `AuthenticationRequest(subject_id=current_owner_id, binding=exact_run_binding, requested_assurance=PIN_VERIFIED)`. No principal argument. |
| PIN verification | `LocalAuthenticationService.verify(AuthenticationResponse)`; `local.py:408–426` | `AuthenticationResponse(challenge_id=issued_id, response=hidden_pin, occurred_at=trusted_clock.now())`; do not use `verify_owner_pin` or `verify_owner_prepared_action`. |
| PIN currentness/throttle | `local.py:1080–1102,845–925,1930–1977` | Existing canonical credential/currentness checks, bounded KDF and persisted failure throttling remain authoritative. Unknown dedicated action names resolve to `owner_admin` capability at `local.py:2380–2385`. |
| Native observation | `MacOSLocalConsoleInspector.observe()`; `local_presence.py:191–201` | Runs before/after console sampling around native authentication. ROOT's approved-account/cancellation adapter must produce the trusted observation; no HTTP-supplied booleans. |
| Presence receipt | `LocalPresenceService.issue(console, binding)`, `verify(receipt, binding)`, `consume_verified_in_uow(uow, receipt)`; `local_presence.py:448–590` | Same exact action binding; service signs/persists it. Issuance itself is not a factor-completion or recovery receipt. |
| Combined factors | `RecoveryService.consume(pin_grant_id, recovery_code, presence_receipt, binding) -> AuthGrant`; `recovery.py:96–183` | Reuses actual current PIN grant, unused code and signed presence. PIN/code/presence consumption and recovery-grant issuance already share one writer transaction. |
| Current recovery-code owner | `recovery.py:246–322` | Joins active owner subject to `current_owner_authority`, checks canonical `auth_credentials` capability and authority generation; no restore-only `owner_recovery_factors` record. |
| WebAuthn options | `WebAuthnCeremonyVerifier.registration_options(challenge, user_handle, user_name, user_display_name, exclude_credential_ids=())`; `webauthn.py:134–174` | Configured RP; required UV, ES256, attestation `none`; exclude existing credential IDs. No owner session needed by this verifier. |
| WebAuthn validation | `verify_registration(attestation: PasskeyRegistrationApi, expected_challenge, expected_user_handle)`; `webauthn.py:202–261` | Outside writer transaction; origin/challenge/RP/UP/UV/key validation; persist verified candidate fields and integrity commitment, not just a browser success flag. |
| Browser proof crypto | `LoopbackDpopVerifier(proof_public_key_p256_jwk_json=...).verify(LoopbackProofRequest, expected_nonce_sha256=..., now=...)`; `dpop.py:33–102` | Reuse the pure verifier with a separate recovery-run token/nonce/replay store. Never invoke owner-session `verify_once` for the recovery token. |
| Final grant use | `LocalAuthenticationService.consume_in_uow(uow, recovery_grant_id, binding)`; `local.py:684–718` | Rechecks exact binding, current subject and owner, expiry and single use inside the replacement transaction. Require `RECOVERY_VERIFIED` and source `recovery` explicitly. |
| Normal login | `ProductionOwnerPasskeyAuthService.create_passkey_options(PasskeyOptionsRequest())`, `verify_passkey_assertion(PasskeyAssertionRequest(...))`; `owner_passkeys.py:157–300,420,514` | Existing required-UV assertion/sign-counter/current-owner/session/proof-key path after replacement, with the durable qualification hook described below. |

`AuthenticationRequest` has no admin-session field. `ActionBinding.session_id` is
still required by the shared contract (`packages/contracts/src/tuntun_contracts/actions.py:883–894`);
use the recovery run UUID as its purpose-specific correlation identity, never create
an `admin_sessions` row to satisfy it. `start`, `verify`, and `consume_in_uow` do not
require that field to reference an admin session.

The current time bounds are PIN challenge 120 seconds, PIN grant 120 seconds,
presence receipt 60 seconds, recovery grant 120 seconds and ordinary WebAuthn
ceremony 120 seconds (`local.py:51–52`, `local_presence.py:29`, `recovery.py:20`,
`owner_passkeys.py:68`). Preserve them; issue presence after the PIN work and right
before factor consumption. The final replacement deadline must not exceed any
applicable recorded factor/candidate/run deadline. An expired run starts a new
ceremony; it cannot extend an already consumed factor.

The recovery-code implementation has bounded KDF concurrency but does not persist
failed-code attempt counts (`recovery.py:208–225,246–253`). Do not describe it as
already providing a complete recovery-code rate limiter. The new entrypoint needs
bounded pending runs and attempts; preserve the existing PIN throttle and reuse or
factor the existing WebAuthn admission limits (`owner_passkeys.py:1259–1268,1356+`).

## Proposed connected coordinator contract

Use one `OwnerLockoutRecoveryCoordinator` with a durable run repository and two
restricted adapters: browser protocol and local CLI. The internal functions below
are proposed additions, not methods that already exist:

1. `begin_browser_run(public_key, idempotency_key) -> RecoveryRunBootstrap` validates
   the canonical public JWK and selects the one active current owner from the exact
   installation. It persists run identity, installation/current-owner epochs,
   replacement credential UUID, configured RP/origin, proof-key bytes/hash, bounded
   deadline, and retirement intent. It returns only run ID, recovery-only random
   token/nonce and expiry. No grant, session or factor proof is issued.
2. `registration_options(run_proof) -> PasskeyOptionsView` verifies real possession
   of that proof key and consumes its current nonce. It creates one integrity-sealed
   `owner_recovery` WebAuthn challenge linked to the run. This purpose is new: current
   `WebAuthnChallengePurpose` and SQL facade allow only login/registration/step_up/
   restore (`services/auth/persistence.py:14`, `owner_auth_repositories.py:175`).
   Add the dedicated purpose and its migration/validation shape; do not route through
   ordinary `registration`, whose invariant requires an admin session/grant.
3. `verify_candidate(run_proof, attestation) -> CandidateReady` validates the exact
   challenge and attestation outside SQL, then freezes one exact candidate in the
   run transaction. Store credential bytes/hash, COSE key/hash, reserved internal UUID,
   expected handle, RP/origin, metadata and binding commitment. A repeated exact
   candidate is an idempotent lookup; another credential/key is rejected. The frozen
   intent includes the exact retirement set from the persistence design.
4. `recover_locally(run_id, secret_input, trusted_presence_adapter) -> RecoveryState`
   is callable only by the concrete CLI adapter, not any HTTP route. Load the frozen
   run and display its current owner/installation, candidate fingerprint and full
   authority-retirement consequence. Prepare the exact server-owned binding; then
   invoke the PIN/presence/recovery APIs above and finalize that run.
5. `status(run_proof)` and `local_status(run_id)` reconcile the original run;
   `cancel` records terminal state only under the matching run authority and writer
   serialization. Status never creates another grant/candidate. Browser output
   exposes coarse state and safe identifiers, not factor secrets or recovery grants.
6. `finalize_replacement(run_id)` is an internal continuation of local recovery
   with no browser-supplied grant/binding. It consumes the recorded recovery grant,
   inserts the frozen canonical `WebAuthnCredentialRecord`, consumes the dedicated
   challenge and performs the agreed complete prior-authority retirement atomically.
   No owner session is returned. Unknown commit means reconcile this run.

The exact binding uses action `credential.owner_lockout.replace`, resource type
`credential`, and resource ID equal to the reserved replacement credential UUID.
Its parameter commitment binds run ID, owner/household/installation and all epochs,
canonical browser proof key, candidate credential/key/metadata, RP/origin/handle,
and the exact retirement commitment. The browser and CLI cannot supply an arbitrary
action name or substitute binding JSON. Ordinary policy stays fail closed for this
action; the dedicated coordinator is the only consumer of this distinct authority.

The parallel persistence design preserves owner/profile/subject authority
generations and advances its dedicated recovery generation. Therefore derive the
candidate user handle with the same algorithm as `owner_passkeys.py:2294–2299`:
SHA-256 of ASCII `household_id:subject_id:owner_generation:profile_version`, truncated
to the existing `_USER_HANDLE_BYTES`. Factor this pure derivation for both callers;
do not fabricate an `AdminSessionPrincipal` to access it. If generation strategy
changes later, the run must bind both precommit and target values and use the final
credential's handle in options before the authenticator creates the passkey.

`RecoveryService.consume` currently owns its transaction, so calling it and only
later recording `factors_consumed` is insufficient: cancellation could win before
the factor commit, or a lost reply could hide the issued grant. Follow the parallel
persistence design's narrow constructor-bound typed recorder. For the dedicated
action it validates the exact live candidate/run/binding inside the existing factor
writer before consuming PIN/presence, and records factor/grant/audit identifiers
and `factors_consumed` before that same commit. Absence of this recorder denies the
dedicated action; ordinary recovery behavior and the public `consume` signature
remain intact. The recorder is trusted composition, never a request-provided hook.

The factor writer commits before replacement. If later finalization fails, the
unused-code inventory must continue to show the code as spent. The persisted grant
and run support reconciliation without another PIN verification/code consumption.
Do not fake a new unused factor, retry `consume` after an unknown result, or equate
`factors_consumed` with recovery success.

## Browser and real CLI entrypoints

Add these routes to the existing owner application through a dedicated
`OwnerLockoutRecoveryPorts` dependency and `register_owner_recovery_routes`:

| Proposed route | Authority |
|---|---|
| `POST /api/v1/auth/recovery/owner-passkey/runs` | Exact loopback transport, no cookie, bounded unauthenticated admission; public-key input only. |
| `POST /api/v1/auth/recovery/owner-passkey/runs/{run_id}/options` | Matching recovery token plus signed exact URL/method/body/nonce. |
| `POST /api/v1/auth/recovery/owner-passkey/runs/{run_id}/candidate` | Same proof with fresh nonce; `PasskeyRegistrationApi` only. |
| `GET /api/v1/auth/recovery/owner-passkey/runs/{run_id}` | Same proof with fresh nonce; coarse status. |
| `POST /api/v1/auth/recovery/owner-passkey/runs/{run_id}/cancel` | Same proof with fresh nonce; durable compare-and-transition. |

All use the exact existing `OwnerApiSecurityMiddleware` boundary and
`require_loopback_owner_access` / `reject_loopback_cookies`; none use `owner_context`
because that creates a circular dependency on a passkey-authenticated admin session
(`api/owner_auth.py:309–395`). Recovery proof verification returns a distinct run
context, never `AdminSessionPrincipal`/`OwnerRequestContext`.

Use a distinct authorization scheme and random recovery-only token namespace with
token hash, nonce hash, proof-key identity, seen JTI hashes, expiry and run version
in recovery storage. Reuse pure DPoP cryptography, with exact recovery URL/body/token
bindings, not `loopback_session_proofs`. Rotate nonce atomically and publish a fresh
nonce after accepted proof even on downstream rejection. A recovered token cannot
authorize normal owner routes; an old owner token cannot authorize recovery routes.
The public-key string alone is not possession evidence. The signed options and
candidate requests are required before local factors become eligible.

Add a recovery control to the unauthenticated branch in
`apps/admin/src/admin-root.tsx:89–130`, and a dedicated memory-only recovery client
alongside `createAdminApiClient`. It clears any prior in-memory session, creates a
non-extractable P-256 private proof key, calls the above protocol, decodes WebAuthn
creation options, invokes `navigator.credentials.create`, and submits canonical
attestation fields. It displays the run-specific CLI instruction and status. PIN
and unused recovery code never traverse the browser or its persistence. Browser
loss/cancellation cannot infer rollback; use original-run status. If proof nonce/key
state is lost, local CLI reconciliation remains possible; do not silently rebind a
new proof key or repeat recovery. A committed replacement can still log in normally.

The actual packaged executable is `tuntunctl`, from `apps/core/pyproject.toml:33`.
`cli/main.py:15,87` imports and mounts `recovery_app`. Register a real
`@recovery_app.command("owner-passkey")` in `cli/commands/recovery.py`, giving the
operator `tuntunctl recovery owner-passkey --run-id <uuid>` and a read-only
`--status` form. The existing `verify-ceremony` only ensures a Keychain seed
(`recovery.py:37–43`); `bootstrap-restore` is the separate offline restore path.
Neither is intact-install lockout recovery. The CLI uses bounded hidden local
secret input, the approved-Mac native adapter and the installed identity service
builder. Secrets must never appear in argv, environment, URLs, output or logs.

After `replacement_committed`, clear recovery client state and use the existing
`loginWithPasskey()` path (`owner-console-client.ts:637–675`). The normal login
writer calls an injected `ReplacementLoginQualificationPort.record_in_uow` after
assertion/current-owner/counter validation and canonical session/proof insertion,
before commit (`owner_passkeys.py:245–292`). The hook finds the exact committed run
by replacement credential/version, rechecks installation/owner/retirement evidence,
and records `replacement_login_verified`. It never creates normal login authority.
An authenticated status/read afterward exercises the newly bound proof key; neither
its browser success flag nor the earlier factors may author qualification evidence.

## Composition order and circularity avoidance

1. Obtain the already-qualified installation identity, exact RP/origin, trusted
   clock, supplied Task1 keys and shared SQLCipher UoW factory. This is a source
   builder input contract, not permission to read installed state during this work.
2. Register existing identity and owner-auth repository facades using
   `build_task1_sqlcipher_uow_factory` (`bootstrap/container.py:4094–4107`) and add
   the recovery run/proof facades and migration. Build the run repository,
   retirement collaborator and qualification repository first; none depends on a
   coordinator or owner principal.
3. Build the existing audit ledger, `LocalAuthenticationService`,
   `LocalPresenceService` and `RecoveryService`, with the constructor-bound run
   recorder. Existing order is `container.py:4139–4151,4215–4239`; values are exposed
   in `Task1IdentityMutationServices` at `container.py:4263–4275` and
   `services/identity/runtime.py:175`. Never create different authentication/binding
   keys for CLI and browser paths.
4. Build the coordinator from those factor services, run/proof repositories,
   WebAuthn verifier with the exact RP, canonical credential/challenge repositories,
   retirement collaborator, and audit/commitment services. The native presence
   adapter belongs only in the local CLI adapter; constructing browser routes cannot
   trigger a native prompt.
5. Build ordinary `ProductionOwnerPasskeyAuthService` with the same UoW/clock/RP and
   local authentication plus the qualification hook. Existing constructor and
   builder are `owner_passkeys.py:128–155,1321–1353`. The hook depends on repositories,
   not the coordinator, avoiding `coordinator -> owner auth -> coordinator`.
6. Expose recovery ports in `OwnerAppDependencies`, store them on the inner app and
   register the recovery routes before the static fallback (`api/owner_app.py:23–84`).
   Keep normal auth/credential routes intact. Add generated DTO/route classification
   and the real admin UI/client calls; do not stop at an uncalled service class.
7. Register the CLI command through the existing Typer and use the same source
   builder to resolve the coordinator. CLI and browser processes share durable run
   state, never process-local callbacks as their only connection.

The installed runtime is not already connected: `production_installed_phase1_application`
at `container.py:3828–3846` constructs a health-only FastAPI app; it does not call
`create_owner_app`. `deploy/runtime_control.py:511–519` gives that app to both
declared listeners. Owner HTTP adoption and per-listener composition are explicitly
still held. Source routes, browser code, CLI registration and service composition
can be reviewable without selecting that separate runtime design, but no report may
claim installed recovery or an attended drill until that hold is resolved.

## Called normal-login wire defects that must be repaired

The existing browser implementation cannot currently be treated as proven usable
against the server. This is a called path: `apps/admin/src/main.tsx:3–8` mounts
`AdminRoot`, which calls `createAdminApiClient()` at `admin-root.tsx:17–23`.

- `owner-console-client.ts:1218–1225` encodes all API assertion fields as unpadded
  base64url, while `api/auth_dtos.py:31–38,56–74` and `webauthn.py:381–389` require
  canonical padded standard base64. `publicJson` at `owner-console-client.ts:398–417`
  sends the JSON unchanged.
- `owner-console-client.ts:1147–1149` exports the whole WebCrypto JWK and base64url
  encodes it. The server requires standard base64 (`auth_dtos.py:103–110`,
  `owner_passkeys.py:2157–2164`) and exactly four public keys `crv,kty,x,y`
  (`dpop.py:106–126`); export metadata such as `ext`/`key_ops` is rejected.
- `owner-console-client.ts:1152–1181` emits a JWT-style proof, signs header plus
  payload and uses `bht`. The server accepts `tuntun-dpop-v1`, canonical sorted
  payload keys including `v:1` and `body_sha256`, and a signature over payload bytes
  alone (`dpop.py:63–102,139–167`). `clientFromSession` selects this default signer
  at `owner-console-client.ts:368–395`; `client.ts:1542–1562,1639–1654` passes its
  output unchanged in the `DPoP` header.

Minimal source repair makes the accepted server contract authoritative: standard
base64 for outer API binary/JWK fields, four-key public JWK projection, and canonical
proof bytes with ordered keys `ath,body_sha256,htm,htu,iat,jti,nonce,v`; sign those
bytes and return the server prefix plus base64url payload/signature. Retain base64url
for inner JWK coordinates, native WebAuthn option values, proof segments and hashes.
No RP/origin/canonical request/nonce/replay/UV validation is relaxed.

Existing client test `owner-console-client.test.ts:472–533` injects
`signProof: async () => "proof.signature"` and mocks successful login; it cannot
prove wire compatibility. `admin-root.test.tsx:192–201` does likewise. Server tests
`tests/security/test_loopback_dpop.py:44–73,123–139` define the accepted format and
support raw WebCrypto signatures; `tests/integration/storage/test_production_owner_passkeys.py:219–231,1380–1455`
exercise the strict JWK and production session path. A browser-default-signer to
real-server-verifier fixture is the needed regression, with bound-field tampering
and a real asserted credential fixture. No tests were run in this subtask.

## Bounded acceptance for subsequent implementation

The connected source test must start with the registered CLI/owner-app adapters and
no old owner session, use real fixture WebAuthn attestation and PIN challenge APIs,
prove browser-key possession, consume genuine fixture code/presence through the
composed service, commit the canonical replacement and complete ordinary assertion
login. Separate checks must preserve rejection of recovery grants at ordinary
session opening and passkey-add, deny swapped run/key/candidate/RP/generation and
stale/cancelled factors, reconcile unknown commits, and show no qualification
before verified normal login. Native account/cancellation and retirement coverage
follow their parallel designs. Source acceptance is not installed/physical evidence.
