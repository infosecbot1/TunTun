# First-owner CLI/browser design input — 2026-09-23

Source-only recommendation for root's implementation specification, not implemented behavior.
The approved `docs/superpowers/specs/2026-09-23-first-owner-admission-proposal.md`
was read first. All eight boundaries remain binding. No runtime or network was used.
Paths below are relative to this worktree unless explicitly stated otherwise.

## Evidence and exact origin

- `apps/core/src/tuntun_core/cli/main.py`: real `tuntunctl` Typer dispatcher;
  no first-owner setup command currently exists.
- `api/owner_app.py:24–110` under the same Core source root: strict dependency
  composition, real route registration, immutable static bundle, outer transport boundary.
- `api/middleware.py:118–163`: loopback Host must be literal `127.0.0.1`, with
  exact configured Origin; middleware also checks the direct peer and proxy headers.
- `services/auth/webauthn.py:38–42`: accepted RP tuples include both literal
  `127.0.0.1` and `localhost`; this does not authorize changing an existing tuple.
- Normative anchor design `docs/superpowers/specs/2026-08-27-tuntun-phase1-anchor-design.md:240–241`
  says default bind `127.0.0.1:8787` and exact proof URL `http://127.0.0.1:8787`.
- Therefore use origin `http://127.0.0.1:8787`, RP ID `127.0.0.1`, Host
  `127.0.0.1:8787`, direct peer/listener `127.0.0.1`; do not expand accepted Hosts.
- `bootstrap/owner_mutations.py:75–140` accepts a caller-supplied RP and composes
  existing-owner services. It neither establishes the initial owner nor chooses an RP.
- `apps/admin/src/api/client.ts:1801`: existing client requires literal loopback.
- `apps/admin/src/api/owner-console-client.ts:1135`: P-256 private proof keys are
  non-exportable and kept in closure memory; public JWK export already exists.
- `apps/admin/src/admin-root.tsx:98`: unauthenticated UI currently offers passkey
  login only. Setup must enter this actual root, not an unattached component.
- `services/auth/owner_passkeys.py:722,839`: ordinary registration requires an
  existing owner session plus exact fresh `credential.passkey.add` authority.
- `services/auth/webauthn.py:135–176`: real registration options already require UV,
  supported ES256, and the exact RP; retain the existing verifier policy.

## Concrete call chain and source ownership

Add `cli/commands/owner.py`, registering `owner_app` in `cli/main.py`:
`tuntunctl owner setup` takes no bearer, subject, household, RP, host, path or proof flag.
It calls a concrete `bootstrap/first_owner.py` builder, then the shared
`services/auth/first_owner.py` coordinator through its installed-context interface.
The builder validates the exact approved installed account/installation before any setup
admission and builds only database/auth/setup dependencies. It must not require an
already installed current owner, active Reachy, provider configuration or model loading.
Do not call `bootstrap/installed_live_cloud.py` as the pre-owner bootstrap path.

The CLI and HTTP process use the same SQLCipher request repository and installation
identity; the CLI directly invokes the local service, not a privileged HTTP admission
endpoint. Only the physical CLI can create/admit a setup request. Browser routes can
attach a public proof key, obtain admitted options, and complete that exact request.
No new IPC listener, shell callback, cross-origin redirect, environment capability,
temporary bearer file or browser extension is needed for this rendezvous.

Add strict `api/first_owner_dtos.py`, `api/first_owner.py` ports and
`api/routes/first_owner.py`; register the latter from `OwnerApiApplication`.
Add an exact `FirstOwnerPorts` dependency to `OwnerAppDependencies`; absence denies.
Do not route these through `owner_context`, which cannot exist before an owner.
Keep them under `OwnerApiSecurityMiddleware`, cookie rejection, bounded strict JSON,
exact Origin, no CORS, no redirects, generic failures and `Cache-Control: no-store`.
Setup proof authority must never satisfy normal `OwnerRequestContext` or action grants.
Register route/DTO metadata in `api/route_contract.py` and `api/owner_dto_registry.py`;
regenerate the existing admin API schema/types through the project's root-owned process.

## Rendezvous and proof binding

1. CLI reads never-owned eligibility and reserves the intended household/subject IDs
   in one durable pending setup request. A completed/missing/ambiguous history denies.
   Labels, if requested, are bounded interactive input, never command arguments.
2. Request contains installation identity, request ID, random 32-byte setup nonce,
   intended IDs, exact RP/origin, issue/expiry and a closed state/version.
   CLI prints only a public request locator and fixed `http://127.0.0.1:8787/` URL.
   The locator is not authority: possession alone cannot admit or complete anything.
3. User enters that locator into the setup panel. A bounded POST inspection resolves
   only this request's public binding, not a list of pending identities or requests.
4. Browser creates one memory-only non-exportable P-256 key and signs a purpose-bound
   candidate over the request nonce, intended IDs, installation and exact RP/origin.
   The service verifies possession before recording the public key and its digest.
5. Browser and CLI show the same full binding fingerprint (including proof-key digest).
   User confirms the browser fingerprint in the CLI; no automatically selected first
   candidate can gain admission. Mismatch cancels this request instead of rebinding it.
6. Only now the CLI invokes concrete `MacOSLocalConsoleInspector` with a setup-specific
   `MacOSLocalUserPresenceVerifier` reason. Require the approved account, console match,
   unlocked graphic/login session, no SSH/remote/screen-sharing and fresh OS success.
   The current inspector compares current/console users; the builder must additionally
   prove the current OS account equals the approved installed account.
7. The CLI admits only the frozen request/key/identity binding using the dedicated
   purpose-separated setup observation receipt. Recheck eligibility/state/version
   after authentication. No browser-supplied booleans or ordinary owner grant suffice.
8. Browser proves possession for options, completion and outcome reads using that
   same key. Freeze request ID, binding digest, exact method/URL/body digest, nonce,
   bounded issue time and unique proof ID; rotate/consume server nonces atomically.
   Use a distinct setup proof purpose/type, not an owner session token shortcut.
9. `navigator.credentials.create` uses decoded server registration options and required
   UV; return existing `PasskeyRegistrationApi` shape and an exact setup proof.
10. Verify attestation outside the writer; the final transaction rechecks all bindings,
    consumes challenge/observation, creates exact owner state, inserts the canonical
    credential, installs current owner and permanently closes setup and first pairing.
    Root's state/transaction lane defines this authority operation, not the UI.
11. Completion returns a minimal committed result, not a generic action grant or
    provider/device/family permission. Then use ordinary real passkey login for the
    new credential; OS authentication never substitutes for that login afterward.
12. Lost response reconciles the original request. Browser refresh discards proof keys;
    CLI may report the committed outcome but cannot resume with a substitute key or
    create another owner. A committed owner can use normal passkey login.

Suggested public POST routes under `/api/v1/setup/first-owner`:
`/inspect` (public locator), `/bind` (exact public binding and possession proof),
`/options`, `/complete`, `/outcome` (each bound to the registered key and next nonce).
No HTTP create/admit route. No identifiers, nonce or bearer in URL/query/hash.
Suggested DTOs: `FirstOwnerInspectRequest/View`, `FirstOwnerBindRequest/View`,
`FirstOwnerOptionsRequest/View`, `FirstOwnerCompleteRequest`, `FirstOwnerOutcomeView`.
All frozen/extra-forbid; exact schema versions, UUIDs, bounded canonical public JWK,
nonce/digest encodings, positive version and aware expiry. Capability is fixed
`owner_admin`, never a caller-selected enum; identity/RP fields must match the request.
Suggested initial bounds for root's spec: pending request at most five minutes;
OS admission at most 60 seconds; registration expiry is the earlier request/admission
deadline, so a slow ceremony requires a fresh exact CLI observation, not extension.
Public request locators and proof bytes must be omitted from routine logs despite
being insufficient alone; log closed event/reason codes and committed record IDs only.

## Actual client/UI integration

Use `apps/admin/src/api/first-owner-client.ts` from `admin-root.tsx` and a real
`apps/admin/src/first-owner-setup.tsx` panel. Do not make ordinary `loginWithPasskey`
silently fall back to setup. User explicitly chooses initial setup from unauthenticated UI.
Factor only shared byte encoding/P-256 helpers into `api/loopback-proof.ts` if needed;
both clients must call them. Preserve distinct setup/owner proof domains and validators.
Add registration-options decoding (`challenge`, `user.id`, excluded credential IDs)
and attestation encoding; existing client currently implements assertion login.
Use `credentials: omit`, `cache: no-store`, `redirect: error`, no-referrer; retain
per-attempt revision checks so late promises cannot resurrect cancelled setup state.
Clear key/nonces/attestation references on cancellation, expiry, unmount, logout and
privacy closure; no localStorage/sessionStorage/IndexedDB/service-worker persistence.
No private-key export, console logging, telemetry, copied URL capability or replay cache.

## Recovery policy and the family guard

Existing policy is anchor plan:1377: high-entropy codes shown once, Argon2id hashes,
and local PIN + unused code + physical local presence, consumed atomically.
`owner_passkeys.py:1006–1034` already rotates codes after current-owner passkey step-up
via `LocalAuthenticationService.replace_owner_credentials`; use this producer after
normal new-owner login, along with the existing PIN action, not setup authority.
Display `OneTimeRecoveryCodesView` once in an ephemeral component; hide/destroy it on
navigation, completion or privacy closure. Lost display needs authorized rotation,
never reread. Do not expose codes through a status/read endpoint or idempotent response cache.
Backup private recovery-key export is a separate existing passkey/local-presence policy;
do not conflate it with one-time authentication codes or mark it complete automatically.

`services/auth/recovery.py:94–180` is the real PIN/code/presence verification producer;
`local.py:684` consumes its integrity-bound recovery grant and rechecks current owner.
There is no persistent first-owner lockout-recovery completion guard in the inspected
enrollment/profile paths. A client checkbox or successful passkey registration is no proof.
Root should define one narrow recovery qualification recorder consuming the exact
existing recovery result/grant, tied to initial owner, owner generation and setup request,
and producing durable evidence only after the chosen real lockout drill succeeds.
This is proof recording around existing recovery, not a second factor verifier.
`open_local_admin_session` currently requires passkey; do not silently admit recovery
grants there. The actual lockout-success outcome needs an explicit called coordinator
before claiming the drill complete; until then the family guard stays closed.
Require that guard in the writer path of `services/identity/profiles.py:174` before
creating any family profile, and `services/identity/enrollment.py:355` before starting
biometric enrollment. Both direct and coordinated entry points must enforce it.
Existing guardian, fresh passkey, consent and privacy checks remain independently required.
Restore has a separate pre-existing localhost RP in `services/data_lifecycle/recovery.py`;
do not rewrite it or call first-owner setup from restore as part of this slice.

## Held runtime intersection and offline acceptance

`bootstrap/container.py:3828` installed factory currently returns only readiness routes.
`deploy/runtime_control.py:469–518` serves the same app on admin and edge listeners.
Do not mount first-owner routes there without the held owner HTTP runtime design:
that decision must choose safe per-listener composition, lifecycle ownership and static
asset delivery. Never put setup on the LAN edge application or create a second listener.
FastAPI, httpx, WebAuthn and macOS adapters are declared dependencies; no new dependency
is needed for the source seams. No runtime adoption, install or listener is authorized here.
Acceptance must exercise real registered CLI, root UI, routes, service and repositories
in-process. A standalone service/DTO/helper cannot count as completed first-owner setup;
installed end-to-end usability remains explicitly held until runtime adoption is resolved.

Proposed offline tests (root owns execution; none run during this source review):
- `tests/unit/test_first_owner_cli.py`: actual Typer dispatch, fixed URL/no secret flags,
  exact installed builder calls, wrong account/remote/locked/auth unavailable denial.
- `tests/integration/api/test_first_owner_routes.py`: real `create_owner_app` with
  `httpx.ASGITransport`; peer/Host/Origin/proxy/cookie/LAN/replay/substitution failures.
- `tests/integration/identity/test_first_owner_cli_browser.py`: CLI + in-process HTTP
  share synthetic installed eligibility/SQLCipher; no seeded owner or simulated grant;
  real verifier with fixture attestation, same key/nonce/IDs, commit and lost-response races.
- `apps/admin/src/api/first-owner-client.test.ts`: fake fetch/WebCrypto/WebAuthn only;
  non-exportability, exact proof bindings, cancelled promises, no durable storage/bearers.
- `apps/admin/src/first-owner-setup.test.tsx` and `admin-root.test.tsx`: real root entry,
  fingerprint comparison instructions, explicit setup, one-time display, honest progress.
- `tests/security/test_first_owner_recovery_gate.py`: actual profile/enrollment paths
  denied before qualified recovery, stale/substituted evidence denied, existing factors
  and grant-consumption seam exercised, recovery completion never reopens first pairing.
- Preserve `test_owner_api_boundary.py`, `test_owner_auth_routes.py`,
  `test_production_owner_passkeys.py`, `test_recovery.py`, `test_enrollment_authorization.py`
  and existing admin login/proof tests. New checks create no sockets/native prompts.
