# Genuine setup evidence: next connected slice

2026-09-24. Source-only recommendation; no Python/runtime, native/installed, Git,
network or production edits. `C/` means `apps/core/src/tuntun_core/`. This preserves
the complete family goal while separating its supported authority branches.

## First finish the existing-installation family guard

**Do not wait for a new onboarding producer to wire both real family writers.**
`owner-lockout-persistence-design.md:191` explicitly permits
`original_setup_request_id=None` for a trusted already-owned non-onboarding scope;
`:521–524` requires genuine original-setup/attended provenance **for onboarding**.
The current `installed_intact` closed scope is the former, not a claim of the latter.

Its existing positive chain is concrete:

- `C/deploy/owner_lockout_scope.py:183–208`: signed canonical intent and ready,
  current account/home/target key binding, exact enrolled fence.
- `C/deploy/installation_ownership.py:182–235`: UID/effective UID, OS-derived home,
  current installed approval and signing-key identity; `require_intent_binding`.
- `C/adapters/sqlcipher/owner_lockout_repositories.py:151–170`: restore/database
  validation, exact `closed_enrolled` SQL intent/digest/closure/household/owner,
  then active current owner and generations.
- `C/deploy/owner_lockout_scope.py:98–129`: original-bound lease reconstructs the
  complete scope using trusted composition provenance and compares full equality.
- Adopted `docs/superpowers/plans/2026-09-24-owner-lockout-transaction.md:2009–2018`
  defines `installed_intact` versus isolated `offline_fixture`; future onboarding
  request evidence is explicitly separate.

Finish the current reader, required guard, and `ProfileService.create` plus
`EnrollmentService._request_in_active_uow` fences using this authenticated branch.
Wire pre-writer lease custody through direct identity AND prepared/action scopes as
mapped in `owner-lockout-family-composition-delta.md`. No optional guard or always-allow
production substitute. Unsupported onboarding fails closed; fixtures cannot qualify
an attended installation. A positive existing-installation result does not claim
initial setup has been implemented. This needs no new major policy choice.

## What already produces installation provenance, and what does not

The real fresh-install chain is `Installer.install_verified`
(`C/deploy/lifecycle.py`) -> `ProductionLifecycleOps.prepare_installation_ownership`
-> `C/deploy/installation_ownership.py:296 prepare_installation_ownership` -> registered
`storage sqlcipher-init` (`C/cli/commands/storage_probe.py:149`) ->
`initialize_installed_ownership` (`:433`) -> `seed_genesis_in_tx` in
`C/adapters/sqlcipher/installation_ownership.py`. It persists signed intent/ready
outside replaceable snapshots and exact eligible SQL genesis. Reuse that chain;
generic migrations and row absence cannot produce fresh eligibility.

The ordinary owner credential writer
`C/adapters/sqlcipher/owner_auth_repositories.py:_insert_webauthn_credential`
closes SQL ownership using **credential ID** and initializes recovery generation.
`InstallationOwnershipReconciler` copies this terminal identity into the permanent
external enrollment fence. Neither action observes native setup admission, original
CLI/browser request, or first-owner registration. It is not a setup receipt producer.

There is no current first-owner ceremony entry point: `C/cli/main.py` registers no
owner/setup command; `C/api/owner_app.py` registers no setup routes; ordinary
`ProductionOwnerPasskeyAuthService.create_passkey_registration_options` and
`verify_passkey_registration` require an existing owner session and exact step-up.
`LocalCredentialBootstrapService` is explicitly offline/test-only.

## Minimal genuine producer and consumer, after existing family wiring

Implement the approved Option A initial-owner ceremony as one connected source
slice, using the already reviewed CLI/browser design input. A new table/UUID or a
helper that accepts `attended=True` would not satisfy this slice. No installed
listener adoption is required to implement and exercise the real source chain
in-process. Option A was approved in
`docs/superpowers/specs/2026-09-23-first-owner-admission-proposal.md:102–111`.

1. **Reserve and bind the real original request.** Add `C/cli/commands/owner.py`,
   registered from `cli/main.py`, calling a small `C/bootstrap/first_owner.py`
   builder and `C/services/auth/first_owner.py` coordinator. The builder obtains
   actual `ReleaseLayout.for_home(owner_home())`, signed installation context and
   one exact factory/key bundle; it needs no existing owner, Reachy or provider.
   Reserve request/household/subject/credential IDs under eligible installation
   authority without inserting a placeholder household/owner. CLI and browser
   bind one exact non-exportable browser proof key and compare the full binding
   fingerprint before native admission. No browser/CLI `attended` input.
2. **Produce native admission against that request.** Reuse concrete
   `AsyncMacOSLocalConsoleInspector` wrapping `MacOSLocalConsoleInspector` and
   `MacOSLocalUserPresenceVerifier` (`C/services/auth/local_presence.py`). Before/
   after prompt comparison, cancellation, fresh LAContext and no late success are
   already implemented. Add a purpose-specific request-bound admission producer;
   the existing `LocalPresenceService.issue` requires an owner/adult and cannot be
   used by inventing one. The producer binds installed UID/home/target identity,
   request/key/intended IDs/challenge commitments and captured times, then seals
   admission with a distinct receipt purpose. Recheck installation and request
   state after awaited native work. Existing missing Quartz lock-key interpretation
   still needs a source-qualified fail-closed treatment for setup; do not call an
   unavailable observation unlocked.
3. **Verify real WebAuthn and commit once.** Reuse
   `C/services/auth/webauthn.py:WebAuthnCeremonyVerifier.registration_options` and
   `verify_registration`, fixed existing `http://127.0.0.1:8787` RP, required UV.
   Verify attestation outside SQL. Before final original entry acquire installation
   custody and persist an exact original-request exclusion marker. In the writer
   recheck exact eligible genesis, request/proof/admission/challenge freshness,
   consume them, insert intended household and encrypted OWNER profile using the
   canonical repository, call
   `CurrentOwnerAuthorityRepository.install_in_uow` (currently no production caller),
   then canonical `webauthn_credentials.insert_in_uow`. Its existing closure/epoch
   hook remains mandatory. Insert the genuine immutable setup closure receipt and
   permanent first-pair closure in this same transaction; commit once.
4. **Reconcile original outcome, then expose completion.** Keep exact original
   custody through affirmative release, as current recovery operations do. On lost
   response/unknown commit authenticate the original request's SQL receipt and
   exact canonical effects; never allocate another owner. Publish an authenticated
   setup-completed witness after committed readback, outside SQL; any publication
   or cleanup failure leaves denial/reconciliation, not a successful setup response.
5. **Consume evidence in recovery and family.** Extend the closed-installation
   scope source with a distinct authenticated onboarding branch. It reads the
   immutable request/closure/witness, verifies complete installation/current owner
   binding in the same original, and carries the genuine original setup request
   and closure receipt identity into new recovery reservations/qualifications.
   Family guard then demands both that source evidence and actual committed
   recovery/login/DPoP qualification. Setup completion alone never opens family.

Public source attachment is the actual `C/api/owner_app.py` dependency/route registry
and `apps/admin/src/admin-root.tsx`, with new `first_owner_dtos.py`, strict loopback
setup routes and `first-owner-client.ts`/setup panel. CLI alone creates/admit requests;
browser routes only bind/options/finish/read exact outcome with proof. Reuse direct
peer/Host/Origin/cookie/proxy boundaries. Keep installed runtime/listener adoption
held; no alternative listener is necessary for source or in-process tests.

## Smallest schema and provenance implications

The actual current head is `0026_owner_lockout_transaction`; old design-input
references to head 0023 are stale. Add a new migration after the actual current
head, update `adapters/sqlcipher/models.py`, explicit wheel assets in
`apps/core/pyproject.toml`, and migration/head fixtures. Never backfill positive
requests, admission, setup closure or attendance from existing rows.

- A bounded **setup request** row needs independent UUID, installation/genesis and
  exact intent/source commitments, intended IDs, browser public key/digest, request
  nonce/proof replay state, canonical registration challenge/options, canonical
  request binding, admission evidence, state/revision and bounded UTC deadlines.
  Seal all authority projections with distinct domains; public locator is not
  authority. No raw OS credentials, private browser key or bearer token is stored.
- The existing `webauthn_challenges` schema has NOT NULL `household_id` referencing
  a real household (`0026:323–324`). Thus setup options cannot use it before the
  approved atomic first-household creation. Store this purpose-specific challenge
  in the authenticated setup request and consume it there. Reuse the existing
  WebAuthn verifier and canonical credential table; do not weaken the ordinary
  challenge FK or seed owner state merely to fit it.
- One immutable **setup closure receipt** per request/installation includes its
  own receipt ID, original request ID, exact installation/source/genesis identity,
  household/owner and initial generations, first credential ID/hash/public-key
  commitment, RP/origin, verified request/admission/attestation commitments,
  closed time, real audit event and first-pair closure identity. Separate UUIDs
  remain separate; none is synthesized from another ID.
- Extend the permanent installation projection with an immutable onboarding
  request/receipt link at closure, and preserve it under all deletion/restore
  paths. Add purpose-separated immutable prepared/completed setup records to the
  ownership store only with explicit allowed names/domains and original-request
  reconciliation. `ownership_store.py` currently permits only intent/ready/closed;
  it cannot store these records unchanged. Do not overwrite its existing fence
  semantics or interpret a prepared exclusion marker as a completed receipt.
- Preserve existing lockout v1 canonical bytes, schemas and HMACs. Introduce a
  versioned onboarding scope/record representation (or a strict discriminated
  evidence extension) whose setup IDs are required; keep existing v1 non-onboarding
  records exact. The scope producer must select the authenticated branch. Never
  interpret a missing/corrupt setup receipt on an onboarding-marked installation
  as permission to fall back to `installed_intact` with null setup ID. Fixture
  provenance remains isolated across either branch.

First-pair cancellation is a real implementation dependency, not a new policy
decision. Source search still finds no SQL first-pair request/attempt issuer or
closure repository; `adapters/reachy/commissioning.py` manages A05 local deployment
state and is not that authority. The accepted first-owner boundary 6 requires
permanent closure and cancellation of every unactivated attempt while preserving
already activated exact pairing. Wire the closure through canonical owner insertion
and the actual bootstrap issuer transitions when implementing that producer; do not
claim a no-op callback has closed unknown external authorization. Its absence does
not block today's existing-installation family guard.

## Finite genuine tests for this slice

1. Start from `issued_install`'s real signed fresh genesis/ready in a temporary
   SQLCipher DB, **without seeded household, owner, credential or setup receipt**.
   Exercise actual CLI request -> proof binding -> concrete native adapter with
   fake OS/LA loaders -> real fixture attestation -> original writer -> closure
   reader. Retain `offline_fixture` provenance and report no actual attendance.
2. Deny wrong installation/account/key/request/proof and late/cancelled native
   result; invalid initial native state never prompts. Existing async and console
   tests supply deferred-callback seams. No native prompt or system observation.
3. Fault after challenge consume/owner insert/credential insert/receipt insert;
   all SQL effects roll back together. Lost successful commit response reconciles
   the identical original request/receipt, and incomplete native close retains
   custody before any readback. Concurrent distinct requests have one winner.
4. Prove deletion/restart/controlled restore cannot clear the original setup link
   or external exclusion; corrupt/missing setup receipt with onboarding markers
   denies. Separately preserve the authenticated existing-installation branch.
5. Continue from this actual producer through existing reservation -> factors ->
   replacement -> ordinary login -> actual DPoP -> both real family writers. No
   family write before DPoP commit; genuine positive still requires fresh exact
   action/passkey/guardian/consent/privacy authority. First-pair tests must cover
   enrollment-vs-reserve/issue/activate order once those real issuer paths exist.

Reuse the real `_registration_attestation` helper in
`tests/integration/storage/test_production_owner_passkeys.py`, native-adapter tests,
installation lifecycle fixtures and existing lockout cryptography. Their direct
`_seed_owner_and_passkey` / `_seed_lockout_owner` helpers are explicitly unsuitable
as positive first-owner producer evidence.

These are missing source capabilities under approved Option A, not a fresh trust
choice. No deployment-credential bridge, new hardware/remote oracle, RP change,
new listener, fixture promotion or blanket stop is needed. Current mandatory family
guard work can continue independently while this genuine onboarding chain is built.
