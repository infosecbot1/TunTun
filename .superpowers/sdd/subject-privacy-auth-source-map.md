# Subject-privacy authentication source map

Date: 2026-09-21. Scope: source-only audit for the next Phase 1 consent slice. No tests, live-state access, installs, network, Git writes, credentials, or implementation changes. This document is evidence and a proposed seam, not acceptance or authorization to change authority rules.

## Findings

The production WebAuthn crypto verifier and the atomic consent mutation machinery are reusable. The production WebAuthn login, enrollment, prepared mutation, and session machinery are owner-specific. A subject route cannot reuse those principals by renaming them.

There is no runtime `subject_consent` credential capability. It names the UI ceremony; runtime occurrences of that string are the consent receipt-signing purpose. The closed credential capability type is `owner_admin | adult_self_consent | profile_persona` (`api/auth_dtos.py:12`, `services/auth/local.py:45`, `adapters/sqlcipher/owner_auth_repositories.py:176`). Schema support for the latter two names does not establish a production issuance path.

Only `ProductionOwnerPasskeyAuthService.verify_passkey_registration` constructs and inserts a production `WebAuthnCredentialRecord` (`services/auth/owner_passkeys.py:849-889`). Its prerequisite `_require_passkey_add_binding` rejects every capability other than `owner_admin` (`1191-1214`). No runtime `register_adult_credential`, `create_adult_invitation`, or credential invitation repository/table was found. Thus a source-only audit cannot claim any adult subject credentials have been issued, and there is no implemented production path that issues them.

Adult bootstrap needs a trusted connection between the participating person and the named subject. Existing native local presence establishes console/user presence, but does not independently establish that connection. General guardian consent additionally needs a closed credential-capability decision: the normative own-only adult capability cannot silently acquire child consent authority.

All source paths below are relative to `apps/core/src/tuntun_core/` unless stated otherwise.

## Credential and challenge persistence

`services/auth/persistence.py` defines:

- `WebAuthnCredentialRecord` (`90-112`): internal UUID, household, subject, capability, credential ID bytes/hash, COSE public key, user handle, counter, transports, RP/origin, owner generation, profile version, credential version, attestation/device metadata, created/used/revoked times.
- `WebAuthnChallengeRecord` (`59-86`): challenge/options and snapshot HMAC; optional action binding/HMAC; subject, credential, prepared mutation, grant, admin session and idempotency IDs; RP/origin, capability, owner/profile/session generations; lifetime/consumption.
- `WebAuthnChallengeRepositoryPort` (`224-241`): insert, find-open-by-hash, consume-by-hash in the caller's unit of work.
- `WebAuthnCredentialRepositoryPort` (`244-283`): insert, find-active-by-hash, list/count active credentials for one subject, counter compare-and-set, revoke.

Concrete `SqlWebAuthnChallengeRepository` and `SqlWebAuthnCredentialRepository` are in `adapters/sqlcipher/owner_auth_repositories.py:402-635`; `owner_auth_repository_facades():45-53` installs them. Their SQL behavior is reusable, but active lookup/list does not itself authorize a principal or capability: it checks creation time/revocation and leaves subject/profile/owner authority to the service. Counter update is conditional on the old counter and nonrevocation (`594-604`); revoke increments credential version (`619-622`). Challenge consume conditionally updates only an open, in-time row (`463-487`).

The persistence shape is not yet subject-ready:

- Migration `apps/core/migrations/versions/0010_production_webauthn.py:14-55` requires every credential's `owner_generation` to be non-null and at least 1. `WebAuthnCredentialRecord.owner_generation` is likewise a required integer. This differs from the normative adult registration example, which stores `owner_generation=None`.
- The current challenge schema, including the compatibility rewrite in migration `0013_restore_webauthn_challenge_compat.py:46-131`, restricts purposes to login/registration/step_up/restore; login and step-up require `owner_admin`, registration requires an admin session and an existing authentication grant, and all rows require a positive owner generation.
- `PreparedMutationRecord` is bound to `admin_session_id`, owner/profile/session generations and owner access mode (`services/auth/persistence.py:27-46`). It is a useful one-use preparation pattern, not an existing subject ceremony record.
- `IdentityUnitOfWork` exposes identity repositories and owner session/prepared ports (`services/transactions/identity_uow.py:408-433`) but does not explicitly declare the WebAuthn facades. A new subject composition should declare its actual credential/challenge/session ports rather than depend on an owner facade cast.

The earlier `auth_credentials` table is distinct from `webauthn_credentials`. Migration `0004_authentication.py:14-52` stores secret verifier digests, not public keys; its closed capability names and `factor='passkey'` do not make it a WebAuthn credential store. `LocalAuthenticationService` explicitly describes itself as not WebAuthn (`services/auth/local.py:236-244`); its nonhuman bootstrap factor uses an HMAC secret verifier (`1237-1276`). `LocalCredentialBootstrapService` is explicitly offline/test-only and unwired to production (`1559-1579`). It must not become a substitute enrollment path.

## Principal-neutral crypto versus owner authority

`services/auth/webauthn.py` is the bounded crypto reuse seam:

- `WebAuthnRelyingParty` (`50-61`) admits exact Phase 1 origin/RP pairs.
- `WebAuthnCeremonyVerifier.registration_options` (`134-174`) and `authentication_options` (`176-200`) create fresh-challenge options with required user verification and ES256 registration.
- `StoredWebAuthnCredential` (`78-100`) is public-key/counter/user-handle data, without an owner principal.
- `verify_registration` (`202-262`) returns `VerifiedWebAuthnRegistration`; `verify_assertion` (`264-331`) returns `VerifiedWebAuthnAssertion`. Assertion verification checks credential ID, stored challenge, origin/RP, user presence/verification, user handle and signature/counter. These are cryptographic facts, not permission to perform a consent action.

A new service can therefore verify a previously authorized subject credential independently of an owner session. No current production login facade does that:

- `_create_login_passkey_options` loads the single current owner and seals an owner challenge (`services/auth/owner_passkeys.py:157-206`).
- `_verify_login_passkey_assertion` verifies crypto outside the transaction, then rechecks the current owner, consumes the challenge, updates the counter and creates `AdminSessionPrincipal` plus owner WebAuthn session authority (`213-301`).
- `_require_login_binding` requires both challenge and credential `owner_admin` (`1101-1120`); `_require_step_up_binding` requires owner subject/session/generations and owner capability (`1122-1148`).
- `_require_current_owner_credential` joins the current-owner pointer and active owner profile/version (`1813-1835`).
- `SqlAdminSessionRepository.require_principal_in_uow` joins the owner pointer, active owner profile/version, and session expiry (`adapters/sqlcipher/owner_auth_repositories.py:1438-1471`). `AdminSessionPrincipal` (`packages/contracts/src/tuntun_contracts/policy.py:173-191`) is an owner principal, not a generic subject session.

The no-context owner login method does not mean login is subject-neutral. It deliberately produces only an owner principal. The subject zone must not accept that bearer or infer adult identity from the selected profile.

## Exact enrollment authority and the unresolved proof

The normative design already separates invitation from adult participation. `docs/superpowers/plans/2026-08-27-tuntun-phase1-identity-memory-execution.md:4676-4714` specifies:

1. Exact owner passkey authorization creates a one-use, ten-minute invitation for one adult and `adult_self_consent` or `profile_persona`.
2. `register_adult_credential(invitation_id, subject_id, physical_presence, capability)` requires the presence subject to equal that adult and verified local console participation. Owner presence alone must fail (normative test at `4494-4497`).
3. Registration verifies WebAuthn, locks and validates the invitation, loads the current active profile, issues a subject credential, and consumes the invitation atomically.

None of these adult enrollment entry points or invitation persistence objects exists in runtime source. The new path needs a concrete trusted producer of adult-specific enrollment evidence; the browser must not choose or assert the principal facts.

Actual reusable native support is `LocalPresenceService` (`services/auth/local_presence.py:383`), backed by `MacOSLocalConsoleInspector` and `MacOSLocalUserPresenceVerifier` (`95-210`). It issues signed 60-second, action-bound receipts and consumes them once. However, `LocalConsoleObservation` has only `interactive`, `remote`, `ssh_connection`, `os_user_confirmed`, and `login_session_id` (`72-78`). `LocalPresenceService.issue` copies the supplied binding's subject into its signed receipt (`423-470`), and its database check establishes only that the named profile is an active owner/adult (`932-949`). It does not independently authenticate which Tuntun adult is physically participating.

Consequently, adding `subject_id` to a request or copying the invitation's subject into a native receipt does not implement the stated adult-subject proof. An approved enrollment protocol must specify the trusted human-to-subject binding and how owner-only participation is rejected. The source map does not invent or approve that protocol.

## Guardian capability conflict and runtime relation limits

The normative foundation closes capabilities to three values and says `adult_self_consent` is limited to own grant/revoke, while `profile_persona` cannot authorize consent (`docs/superpowers/plans/2026-08-27-tuntun-phase1-identity-memory-execution.md:4464-4468`). The UI design requires a guardian-owned subject passkey and a current child/guardian generation (`docs/superpowers/specs/2026-08-27-tuntun-six-phase-ui-ux-design.md:138-146`).

No closed non-owner capability currently satisfies both requirements for guardian consent. `owner_admin` remains exact-current-owner authority; `profile_persona` is not consent; broadening `adult_self_consent` to another subject would contradict its prose rule. The illustrative foundation code checks actor identity in `binding.subject_id`, but does not explicitly compare a consent resource target; that example is not authority to disregard the stronger own-only rule.

Current child profile creation is also narrower than the general U10 vision: `ProfileService._guardian_generation_for_create` requires the guardian to be the creating actor and calls `require_current_owner_guardian_generation` (`services/identity/profiles.py:527-553`). The SQL repository requires a current owner pointer, active owner profile, and matching authority/owner generations (`adapters/sqlcipher/identity_repositories.py:705-734`). This explains the current owner-as-guardian runtime; it does not establish a general guardian enrollment path.

The eventual guardian design needs an explicit approved capability mapping. A proposed fourth narrowly scoped `guardian_consent` capability would be a change to the closed normative contract, not ordinary glue and not an already approved source fact. Any approved mapping must still independently verify the actor's credential, exact child, current relation/generation, household, purpose and prepared action. Owner bearer substitution is not an alternative.

## Available generation, privacy and status facts

- `Profile` supplies active/revoked state, profile version, subject authority generation, guardian ID/generation and current receipt pointers (`domain/profile.py:201-228`; schema `0002_profiles_consent_enrollment.py:14-61`). Scoped reads are `ProfileRepositoryPort.get_scoped/get_optional_scoped` (`services/transactions/identity_uow.py:42-47`) and `SqlProfileRepository` (`adapters/sqlcipher/identity_repositories.py:639-670`).
- `ConsentService.assess_latest_in_uow` (`services/identity/consent.py:590`) provides the canonical six-state assessment. Receipt facts include exact actor, guardian, purpose, policy/disclosure versions, signed timestamps and validity (`domain/profile.py:95-110`). The existing owner status projection intentionally omits subject decision authority and disclosure bodies.
- Consent replacement checks the expected latest receipt and atomically updates receipt pointers (`adapters/sqlcipher/identity_repositories.py:489-546`); revoke appends the new receipt and cascade/audit in the same unit of work (`services/identity/consent.py:479-502`). There is no generic persisted policy/disclosure/consent epoch authority in these consent objects. Search derives a per-purpose consent generation from ordered receipt count (`bootstrap/container.py:1730-1749`) and rechecks it (`services/search/route_authorization.py:1028-1039`). A subject ceremony should define its authoritative invalidation snapshot explicitly; it must not claim an already implemented universal generation mechanism.
- `PrivacyAuthorityStore.state_snapshot()` returns `PrivacyAuthorityObservation(process_epoch, closed, generation, raw_word)`; `is_closed`, `current_generation` and `require_open` exist (`services/privacy/authority_store.py:95-99,131-180`). This is process-local native authority, so both epoch and generation matter across process lifetimes. It is injectable to the new subject session/ceremony facade. `ConsentService` does not currently take this dependency; existing grant consumption alone does not terminate a subject session on Privacy Shield.
- No subject session type/repository or production subject-privacy route was found. A new principal must bind actor, credential/version, active profile/version/authority, own-only scope, session lifetime, and privacy snapshot, without granting owner access. The required five-minute idle / ten-minute absolute, no-store, no browser persistence and terminal invalidation rules remain normative U10 requirements (`docs/superpowers/plans/2026-08-27-tuntun-six-phase-ui-execution.md:1029`).

## Verified assertion to atomic consent mutation

There is a complete reusable transaction pattern, but it is not yet a subject-facing service:

1. Owner passkey step-up preflights the challenge, prepared action and credential, verifies outside SQLCipher, then rechecks authority/preparation, consumes the exact sealed challenge, updates the counter and inserts the grant in one transaction (`services/auth/owner_passkeys.py:488-590`). `_require_challenge_integrity` and `_require_same_challenge` verify the stored binding/snapshot and replay boundary (`1054-1100,1216-1222`). Extract/adapt this pattern behind a subject-specific contract; do not call the owner service with a fabricated owner context.
2. `_insert_passkey_grant` (`services/auth/owner_passkeys.py:2069-2129`) writes a verified `authentication_challenges` row plus a 120-second `authentication_grants` row with exact canonical binding/HMAC and current subject authority generation. This private SQL writer is not a public trusted `VerifiedWebAuthnAssertion` minting interface; a new subject issuer must establish all its own authority predicates before using an extracted equivalent.
3. `LocalAuthenticationService.consume_in_uow(uow, grant_id, binding)` (`services/auth/local.py:659-693`) checks stored binding integrity (`1515-1537`), active subject generation, time, exact binding and unconsumed state, then uses a conditional consume update (`2201-2219`). It does not commit. It returns `AuthContext` with a passkey source and actor. Use this method, not the separately committing `consume()` helper.
4. `IdentityMutationCoordinator.revoke_consent(command, grant_id)` (`services/identity/consent.py:1166-1180`) opens `AtomicMutationScope`, consumes the grant, calls canonical consent revoke, then commits. `ConsentService.revoke_in_uow` is also available when the subject facade owns the same atomic scope (`505-515`). `AtomicMutationScope` forbids nested/copied task authority (`services/transactions/mutation_scope.py:46-76`). This permits subject session/ceremony terminal-state writes and current authority rechecks to be included in the consent transaction rather than separately racing it.
5. `RevokeConsent` (`domain/profile.py:84-92`) binds subject, actor, exact purpose/latest receipt, policy/disclosure versions, guardian generation and `ActionBinding`. `consent_parameters` (`services/actions/parameter_binding.py:146-156`) commits these mutable facts. `ConsentService` checks exact parameters, passkey source/binding/freshness, actor match, active subject/household, adult-self or guardian relation, latest grant/version, then appends a signed revoke receipt and cascade/audit (`services/identity/consent.py:304-332,423-515,788-819`).

The current grant persistence/consumer tracks subject authority, not a complete subject session or original WebAuthn credential-version snapshot. A new subject decision facade must recheck the authenticated credential/session, profile version, privacy epoch/generation and exact preparation inside its owned mutation scope; the existing consumer is not a replacement for those predicates.

Production composition already builds `LocalAuthenticationService`, `ConsentService` and `IdentityMutationCoordinator` with matching binding keys and shared unit-of-work/mutation scope (`bootstrap/container.py:3623-3685`). Reuse that composition. Do not create an `AuthContext` directly from browser claims or a bare assertion result.

## Bounded next seam and authority decisions

The smallest consent operation remains adult self-revocation of one exact current receipt in a separate local subject-privacy surface. It requires no operation invitation after the actor has a valid subject credential. That qualification is material: it does not solve first credential enrollment.

After the enrollment authority decision, a bounded implementation can add a subject credential/session/challenge/prepared-revoke facade, generated route types, the minimal app, and migrations/ports necessary for subject records. Keep crypto in `WebAuthnCeremonyVerifier`, exact consent reconstruction in the server facade, and receipt/cascade/audit in `ConsentService`. Use the existing grant consumer and atomic scope with explicit subject session/ceremony rechecks and terminal-state transition in the same transaction. Tests must use real WebAuthn and SQLCipher to prove the boundary, not offline seeded local secret credentials as production evidence.

The precise decisions that precede truthful implementation are:

1. Approve the trusted adult enrollment protocol that binds the native participant to the named subject and rejects owner-only completion. Existing console evidence alone is insufficient to satisfy the normative subject-specific requirement.
2. Approve the credential/storage model for non-owner subjects, including nullable/non-owner generation semantics and purpose-separated subject challenges/sessions. These are architectural implementation decisions once enrollment authority is closed; do not fabricate a current owner generation for an adult.
3. For general guardian flows, reconcile the closed capability contract explicitly, preserving own-only `adult_self_consent`, current-owner-only `owner_admin`, and persona-only `profile_persona`. A dedicated guardian consent capability is a proposal requiring that reconciliation.
4. For later grant/refuse, identify the authoritative approved purpose-specific disclosure text/version source and immutable one-use invitation provenance. Existing revoke can preserve its exact current receipt's policy/disclosure versions; it does not require inventing new grant disclosures.

These are authority/provenance decisions and missing implementation boundaries, not a need to change the core self/current-guardian consent rule. This audit makes no implementation or acceptance claim.
