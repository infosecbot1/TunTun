# Owner lockout: exact prior-authority retirement design

Source-only implementation design for approved Option A, 2026-09-23. Read with
`docs/superpowers/specs/2026-09-23-owner-lockout-authority-proposal.md` and
`.superpowers/sdd/first-owner-lockout-recovery-resolution.md`. No implementation,
test execution, installed database, credential, native, network or Git operation
was performed. Paths below are repository-relative; `core/` abbreviates
`apps/core/src/tuntun_core/`, and `migrations/` abbreviates `apps/core/migrations/`.

## Decision and smallest connected change

Preserve `current_owner_authority.owner_generation`, `subjects.version` and
`subjects.authority_generation`. Use explicit durable retirement of the exact
owner's prior administrative authority. Add a narrow
`owner_admin_recovery_epochs(household_id, owner_subject_id,
owner_admin_recovery_generation)` row: generation `g` advances to `g+1` only in
the successful replacement transaction. This is the recovery run's credential
replacement generation, not a new owner identity or subject generation.

The replacement remains a canonical `WebAuthnCredentialRecord`, with unchanged
owner/profile generations and its own `credential_version=1`. Each retired
canonical passkey gets `revoked_at` and `credential_version+1`. The new run/receipt
binds the replacement to `g+1`; normal login needs no new global credential epoch
because all predecessor credentials are explicitly revoked and all their sessions
are explicitly revoked in the same writer. `credential_version` is a per-row
version, not a household-wide generation; do not overload it with `g+1`.

Use the existing credential/session/challenge lifecycle columns wherever they
already deny use. Add `authentication_grants.revoked_at` so both unused grants
and already-consumed grants can be retired. Add nullable
`authority_retired_at` to `prepared_mutations` and `action_proposals` so pending
work can be denied without rewriting its actual execution history. These three
columns plus the recovery run/epoch/receipt persistence are a smaller connected
change than adding a new epoch to every credential, grant, session, challenge,
presence payload, prepared action, contract and signature.

The counter is not a substitute for these tombstones or their consumers. A run
CAS alone cannot revoke an ordinary historical grant. Conversely, explicit
revocation alone does not distinguish two concurrent recovery runs or guard a
producer that snapshots outside SQL and inserts only after retirement. The narrow
counter supplies those fences; it need not be propagated through every stored
ordinary credential and session.

### Why existing identity generations cannot do this job

- `core/adapters/sqlcipher/identity_repositories.py:766`:
  `require_current_owner_guardian_generation` requires owner generation to equal
  the owner's subject authority generation. `core/adapters/sqlcipher/memory_projection.py:282`
  has the same equality in `current_memory_owner_generation`.
- `core/bootstrap/container.py:1661`: production route subject authority delegates
  to that equality for owner profiles. Bumping only owner generation breaks
  guardian/memory/route authority after an otherwise successful replacement.
- `core/services/auth/local.py:2112`: `_require_local_credential_current` compares
  `auth_credentials.authority_generation` to the subject generation. Bumping both
  identity generations invalidates the retained PIN and unused recovery codes.
  Rebasing those rows would mutate authority outside the narrow replacement and
  still would not preserve guardian-derived records automatically.
- Adult local credentials actually use their own subject's authority generation
  and capability checks (`local.py:927`, `:1070`, `:1198`, `:2112`, `:2380`), not
  the current owner's generation. Canonical WebAuthn rows permit
  `adult_self_consent` and `profile_persona`
  (`migrations/versions/0010_production_webauthn.py:40`), while production owner
  login explicitly requires `owner_admin` (`owner_passkeys.py:1129`). Source
  searches found no independent adult WebAuthn login consumer in the current
  core; therefore preserving adult rows is necessary, but an unimplemented adult
  WebAuthn login cannot be claimed tested. Preserve non-owner profiles and their
  own credential/authority epochs; verify existing adult local-auth consumers.
- The WebAuthn user handle includes household, subject, owner generation and
  profile version (`owner_passkeys.py:2294`). Preserving those maintains the same
  user handle; the replacement has a new credential ID and public key.

## Exact scope and transaction selectors

Let `H,S` be the verified current household and owner subject, `R` the immutable
recovery run, and `N` the verified candidate credential. Every selector below is
bounded by `H,S`; never scope retirement by only RP/origin, current generation,
browser session, or the credential used to obtain one old session. Include stale
but not yet retired rows as well as current rows. A corrupt/future-dated authority
row must fail validation or be retired, not silently disappear through `created_at<=now`.

| Authority | Exact retirement set and durable operation |
| --- | --- |
| Canonical WebAuthn owner passkeys | All `webauthn_credentials` with `household_id=H AND subject_id=S AND capability='owner_admin' AND revoked_at IS NULL`, across every RP/origin and old generation. Set `revoked_at`, increment each `credential_version`. Candidate is inserted after this sweep, or explicitly excluded by verified UUID. |
| Legacy local owner passkeys | `auth_credentials` for `H,S`, `capability='owner_admin' AND factor='passkey'`, active or unrevoked. Set `active=0,revoked_at=now`. Do not touch PIN, recovery factors or non-admin capabilities. |
| Owner sessions | Every `admin_sessions` row for `H,S` with `revoked_at IS NULL`, regardless of loopback/LAN mode, generation or credential source. Set `revoked_at`, increment `session_version`. Include sessions created from legacy local auth without `webauthn_session_authorities`. |
| Browser proof authority | Every `loopback_session_proofs` row referencing any `admin_sessions` row for `H,S`, including an already revoked session. Set `revoked_at`. Retain replay tombstones in `loopback_dpop_replays`; deleting them is unnecessary and can erase replay evidence. |
| LAN authority | Every `lan_admin_sessions` row whose `admin_session_id` belongs to `H,S`. Set `revoked_at,revocation_reason='owner_lockout_recovery'`. Leave `lan_origin_commissioning` and the installation's origin generation unchanged. |
| Session/credential join | Retain `webauthn_session_authorities` as historical rows. Its old credential/version and session joins now deny; do not delete history or try to rebind old sessions to the replacement. |
| Canonical WebAuthn challenges | All unconsumed challenges for `H` with `subject_id=S` and owner-admin capability, plus owner-admin `purpose='login'` rows whose subject is necessarily NULL, and any row linked to a retired owner session. Close login/step-up/registration/restore purposes across RPs. Consume `R`'s dedicated challenge through its exact own method and close other pending recovery runs; do not promote ordinary registration challenges. |
| Local authentication challenges | All `authentication_challenges` for `H,S` still open: set terminal denied/expired using the established convention and a separate retirement audit. They must never finish the KDF-to-grant race after retirement. |
| Grants, including already consumed grants | All `authentication_grants` for `H,S` that lack a retirement timestamp, including passkey, PIN, confirmation, ordinary recovery, and grants referenced by outstanding claims. Set `revoked_at`; preserve `consumed_at` exactly. Consume `R`'s precise recovery grant for the replacement first, then revoke it too so the result cannot be reused. Retain signed binding and prior issuance/consumption evidence. |
| Local presence proofs | All open `local_presence_receipts` for `H,S`. Close with the established `consumed_at` tombstone, with retirement audit cause distinct from a successful factor verification. `R`'s factor receipt was actually consumed in the factor transaction and retains that timestamp. |
| Prepared mutations | All open/external-pending `prepared_mutations` joined through owner sessions for `H,S`; set `authority_retired_at`. Preserve state, grant/claim linkage, receipt IDs and ciphertext until normal lifecycle cleanup. |
| Associated action authority | All pending `action_proposals` for `H,S` backed by a retired admin session, plus proposals referenced by retired owner grants or prepared mutations; set `authority_retired_at`. For a pending external claim, retiring its grant and proposal denies every subsequent pending-to-sent transition. Preserve authenticated claim state/history. |

The last selector should also cover ordinary owner-authored pending proposals
without an `admin_session_id` when they can use the retiring owner's grants. Do
not sweep unrelated adult/child proposal rows merely because they share `H`.
Completed receipts and completed configuration changes are historical outcomes,
not new unconsumed grants; retain their evidence. A historical verifier may still
verify an already completed receipt, but must not turn it into permission for a
new action after retirement.

Existing useful seams and their limits:

- `core/adapters/sqlcipher/owner_auth_repositories.py:46`: register the new
  recovery/retirement repository in the same UoW facade map.
- `SqlWebAuthnCredentialRepository.insert_in_uow`,
  `find_active_by_credential_id_hash_in_uow`, and `revoke_in_uow` are at
  `:495`, `:504`, `:605`. The existing subject list at `:526` is across RPs but
  includes other capabilities and filters future rows; it is not by itself the
  exact retirement selector.
- `SqlAdminSessionRepository.require_principal_in_uow` at `:1438` checks owner,
  profile and revoked session. `SqlLanAdminSessionRepository.require_current_in_uow`
  at `:1568` checks both LAN and admin rows. The current LAN revoker at `:1619`
  takes an origin generation, so it is too broad for this owner-only operation.
- `core/services/auth/owner_passkeys.py:1742` revokes only sessions linked to one
  WebAuthn credential. It misses legacy sessions, detached proof rows and LAN
  metadata; use the household/owner session selector above.
- Do not call `ActionAuthoritySubjectRevocationHandler` or
  `_revoke_local_auth_authorities` (`core/services/auth/local.py:198`, `:2266`).
  They revoke every local credential, including the PIN and unused codes.
  `_revoke_webauthn_authorities_if_installed` at `:2302` also sweeps every capability.
- The ordinary last-passkey guard at `owner_passkeys.py:1767` stays unchanged.
  The dedicated transaction replaces before committing absence of old passkeys;
  it is not a new flag on the ordinary revoke endpoint.

## Consumer changes required with the tombstones

`authentication_grants.consumed_at` cannot represent retirement. In
`core/services/auth/local.py:720`, `require_consumed_context_in_uow` intentionally
accepts consumed grants for pending external actions; merely setting consumed_at
on outstanding grants leaves this authority alive. Read and reject `revoked_at`
in the shared grant loader/validator and both consume paths (`:684`, `:720`),
including the post-revocation self-delete special path (`:750`) unless it is
strictly returning a previously completed historical result. Add
`AND revoked_at IS NULL` to consumption CAS (`:2226`). Update the parallel
credential step-up loader/consumer at `owner_passkeys.py:1864` and `:1896`.

Reject `authority_retired_at` in every prepare/execute authority path, including
`SqlPreparedMutationRepository.lock_for_execution_by_scope`,
`require_for_session`, and external/executed transition methods
(`owner_auth_repositories.py:1174`, `:1236`, `:1252`, `:1318`). Add the live
proposal retirement check to
`ActionProposalService.require_pending_current_in_uow`
(`core/services/actions/proposals.py:567`); its current check only validates the
subject generation, which this recovery deliberately preserves. Keep separate
read-only historical receipt access; it must not require reviving a retired session
or grant. `OwnerMutationCoordinator._execute_locked` has replay branches before
its later session checks (`core/api/mutations.py:367`), so it is not enough to
change only route authentication.

Other actual grant readers must distinguish live authority from history:

- `ActionExecutionClaimAuthorityService.require_claim_authority_in_uow`
  (`core/services/actions/claims.py:226`) already calls the consumed-context
  checker; also require `revoked_at IS NULL` in its direct temporal query at
  `:343` for a consistently fail-closed live-authority check.
- `core/adapters/sqlcipher/memory_repository.py:47` checks a transaction-bound
  child write proof with a direct grant join at `:80`. Require an unrevoked grant
  and unretired action there as defense at the actual mutation boundary.
- `core/services/providers/qwen_activation.py:599` reconstructs a **completed**
  provider-configure receipt chain, with succeeded claim/executed proposal checks
  at `:679`. Do not rewrite its old grant consumption time or completed outcome.
  Any path using an old consumed grant to issue a new provider action must deny;
  historical receipt verification alone is not such an issuance. Recovery must
  not produce any provider activation receipt.
- Approval snapshots/history deliberately read consumed timestamps as historical
  evidence (`owner_approval_snapshots.py:49`, `owner_approval_history.py:831`).
  Preserve those values and expose an accurate retirement closure if needed.

`_expire_stale_prepared` (`owner_auth_repositories.py:767`) is not the retirement
API: it requires real elapsed expiry, rejects claim/receipt-bearing rows, and
tombstones wrapped DEKs. Do not fabricate expiry or erase in-flight history.
`SqlActionApprovalClosureWriter.close_pending_actor_requests_in_tx`
(`approval_action_history.py:33`) hardcodes `cause='subject_revoked'` at `:107`.
Reuse its authenticated closure mechanics only with a truthful dedicated
`owner_authority_recovered` cause and matching contract/projection support;
the subject has not been revoked.

## One writer transaction and race boundaries

Recommended small repository surface in `services/auth/persistence.py` and a
bound SQL facade, called only by `OwnerLockoutRecoveryCoordinator`:

1. `snapshot_prior_owner_authority_in_uow(H, S) -> OwnerAuthorityRetirementSnapshot`.
   Return immutable validated identifiers, stable authority versions, scoped
   linkage, retirement status and a domain-separated commitment; no secret
   verifiers, private keys or raw browser tokens. Include all families above,
   candidate exclusion, factor-run artifacts, generation `g`, and installation
   identity. Sort deterministically. Bound sizes and fail on excess or corruption;
   never silently retire only the first page.
2. `require_exact_snapshot_in_uow(snapshot, run_id)` and
   `require_no_inflight_owner_claims_in_uow(H,S)`. Use the same selectors as the
   retirement updates. Reject new rows, switched owner/profile/factor versions,
   ambiguous linkage, duplicate candidate ID/hash, or a concurrent recovery CAS.
3. `retire_prior_owner_authority_in_uow(snapshot, run_id, now)` executes exact
   scoped updates and validates affected rows. No own transaction/commit and no
   call to destructive subject-revocation handlers.
4. `advance_recovery_generation_in_uow(H,S,expected=g,new=g+1)` requires rowcount 1.
   Run and retirement receipt writes belong to the same caller UoW.

The final writer, after real attestation verification and three-factor production,
does the following under one `BEGIN IMMEDIATE`:

1. Read the clock **after** acquiring the writer; validate current installation,
   current non-revoked owner, unchanged identity epochs, run state and `g`, exact
   candidate challenge/credential/RP/UV/proof-key binding, deadlines, factor
   consumption evidence, and exact retirement snapshot.
2. Assert no `sent` or `ambiguous` external claim bound to the owner, joining
   both proposals and grants as needed. Unknown/invalid state fails closed.
3. Consume the exact recovery grant via `LocalAuthenticationService.consume_in_uow`
   while it is still live; require `recovery_verified`/`recovery` and the dedicated
   exact lockout action, not arbitrary recovery binding. Consume `R`'s exact
   purpose-separated replacement challenge.
4. Retire the old sets, insert the verified canonical candidate, retire the
   consumed one-use recovery grant as well, and advance `g→g+1`. The candidate
   must be the only unrevoked owner-admin canonical credential in the scope.
5. Verify postconditions with the same full selectors: no live old passkey,
   session, proof, grant, challenge or executable prepared authority remains;
   PIN and unused recovery verifiers and identity rows are unchanged. Persist the
   exact replacement and retirement receipt, update run to replacement committed,
   append audit, then commit once. Failure rolls back this entire replacement.

`core/adapters/sqlcipher/unit_of_work.py:80` owns `BEGIN IMMEDIATE`; the async
factory serializes access and keeps native transaction outcomes
(`async_unit_of_work.py:82`, `:123`, `:271`). Use that existing writer; do not open
nested UoWs through methods that internally start transactions. Factor production
may have committed earlier (`RecoveryService.consume`, `auth/recovery.py:112`);
those consumptions stay consumed after a final replacement failure. An uncertain
commit must read `R`'s persisted candidate and receipt after the original UoW has
fully released; never mint a second credential or invent an unused code.

### Why the external-claim predicate closes the send race

`ActionMutationCoordinator.complete_post_commit` reads and validates the consumed grant and
pending proposal at `core/services/actions/executor.py:717`, then durably marks a
claim `sent` and commits at `:800`, before calling the provider at `:818`.
It remains sent/ambiguous until settlement. Therefore:

- If that writer wins first, lockout observes sent/ambiguous and refuses to
  commit replacement until the existing action is truthfully resolved.
- If lockout wins first, the later action writer rejects its retired grant and
  proposal before transitioning pending to sent.
- Pending claims can remain historically pending with a retirement tombstone on
  their authority; they cannot resume. Do not call `dispose_subject_revoked`
  (`action_claim_repositories.py:306`), whose signed states falsely say the
  subject was revoked. A future explicit recovery-cancellation state is possible
  but unnecessary for this first safe transaction slice.

This avoids a new in-memory cancellation/drain system for the initial slice. It
does mean an unresolved ambiguous external action can block recovery completion.
Report the real pending condition and retain the run; do not retry the external
effect, erase the claim, or claim it was cancelled. A timeout is not a proof of
settlement. The first-owner drill has no such external action and still exercises
the same predicate. Tests must prove the exact mark-sent/commit-to-execute window.

### Producers which straddle retirement

- Login assertion reads outside SQL and verifies cryptography, then its final
  writer rechecks current owner, challenge and credential CAS
  (`owner_passkeys.py:225`, `:245`). Retirement closing challenges plus credential
  revoked/version CAS denies a previously verified old assertion.
- Normal registration/step-up final writers recheck the exact session and close
  or consume their challenge (`owner_passkeys.py:796`, `:899`). Revoking *all*
  owner sessions and pending registration challenges prevents a second passkey
  from arriving after the replacement.
- Login options currently load the owner before their insertion writer
  (`owner_passkeys.py:165`, `:198`) and do not have a session. Capture `g` with
  the owner read and require the same `g` in the insertion transaction; otherwise
  an old options producer can insert after the retirement sweep. Keep ordinary
  options subject-null; do not invent an admin session for this fence.
- Local PIN/confirmation verification re-reads the open challenge and exact
  credential after KDF (`local.py:845`). Closing the challenge in the writer
  handles the race without changing PIN/codes' subject generation. Newly started
  post-replacement challenges are permitted under their ordinary factor policy.
- Presence issuance signs before insertion (`local_presence.py:465`, `:496`).
  Capture the narrow `g` before that out-of-writer work for owner-scoped issuance
  and recheck it in `_insert_presence_receipt` (`:858`). Consume already-issued
  receipts through the existing stored-row check (`:891`). Recovery-specific
  production must additionally recheck its run's frozen `g` and exact binding.
- `RecoveryService.consume` validates its current PIN grant, consumes presence,
  compares exact recovery candidate and issues the grant in one writer
  (`auth/recovery.py:112`). The new narrow factor recorder must require the run's
  `g` in this same transaction. That prevents a stale second recovery run from
  producing replacement authority after the first wins.
- A changed retirement set cannot silently be enlarged after PIN/presence/code
  authority was bound to it. Fail that attempt. Resume only the identical frozen
  binding when still valid; a changed binding requires new genuine factors.
  Consumption audit remains truthful. Stable proof-key identity and credential
  version belong in the set; routine nonce/sign-count changes are not themselves
  new authority, but any conservative snapshot mismatch is a safe failure.

## Migration constraints

Add a new linear migration after the actual head coordinated with first-owner
work (source currently ends at `0023_search_status_lifecycle`). Never edit an old
applied revision to install these semantics. Initialize a narrow epoch only for
the exact existing owner; it is migration metadata, not recovered-access evidence.
Fresh first-owner initialization creates its own row in its admitted writer.
An absent epoch/schema after this revision must fail closed, not silently mean 1.
Use bounded positive signed-64-bit generations; overflow denies replacement.

Nullable retirement timestamps on existing grants/preparations/proposals can be
added without rewriting signed binding payloads. Preserve incoming FKs and
`0015_owner_action_sessions` immutable session-binding triggers. If adding run-ID
FKs to those rows creates a run↔grant construction cycle, keep authoritative
run-to-artifact receipt membership in the new retirement receipt table and use
the timestamp as the row tombstone; do not weaken FKs to evade the cycle.

Purpose-separated WebAuthn replacement requires the new purpose in the contract,
row parser, HMAC snapshot and SQL purpose-shape constraint:
`auth/persistence.py:14`, `owner_auth_repositories.py:218`,
`owner_passkeys.py:2227`, and migrations `0010_production_webauthn.py:119,130,155`.
The shape must permit the exact recovery run/grant/candidate/proof binding without
an existing admin session. `0013_restore_webauthn_challenge_compat` already owns a
challenge-table compatibility rebuild; preserve its restore shape and all current
indexes/uniques. A new purpose must not simply masquerade as ordinary registration.
The alternative of storing the dedicated challenge in the recovery run remains
valid if it has the same sealed exact snapshot and one-time consumption and the
coordinator still uses the real WebAuthn verifier; keep only one authoritative
challenge source.

The new recovery writer requires all authority tables at its declared migration
head. Unlike older staged subject-revocation helpers, it must not skip an absent
table and report full retirement. Migration tests must check integrity/FKs,
preserved old rows/constraints, real row denial after upgrade, and refusal to
downgrade past committed recovery/retirement evidence.

## Bounded offline TDD sequence

1. Add a fixture-backed transaction test with owner passkeys at two RPs and old
   generations, same-owner non-admin credential, adult local/WebAuthn rows, child
   guardian records, local/LAN/legacy sessions, proof rows, open local/WebAuthn
   challenges (including subject-null login), one pending registration, unused
   and consumed grants, presence receipts, open preparation, pending action claim,
   retained PIN and at least two unused codes. Assert complete targeted retirement,
   one canonical candidate, `g+1`, unchanged identity epochs and unaffected rows.
2. Roll back at each update/insert/audit/receipt boundary and verify no partial
   retirement/candidate/generation bump. Separate the factor transaction so one
   genuinely consumed code stays consumed after final failure. Inject uncertain
   commit and verify same-run reconciliation returns one candidate/receipt.
3. Prove old unused **and already-consumed** grants deny through real local auth,
   credential step-up, action claim authority, child-memory write and pending
   proposal checks. Preserve historical completed receipts and the existing
   ordinary recovery-is-not-passkey regression.
4. Interleave a stale login assertion, normal registration attestation, login
   options producer, local KDF verification, presence issuer and second recovery
   run around the final writer. Each prior snapshot either commits first and is
   in the exact retirement set, or loses and denies; no authority inserts after
   the winner using an old epoch/session/challenge.
5. Pause an external claim after `mark_sent` commits and before provider execute.
   Lockout finalization must deny with the original run/factor evidence intact.
   Conversely pause it while pending, commit lockout, and prove provider execute
   is never called. Repeat with ambiguous state and restart/reconciliation.
6. Connect real fixture attestation and ordinary new-passkey login. Prove old
   credential/session/proof denial, required UV/RP/proof-key checks, and a durable
   qualification receipt only from the replacement's normal login writer.

Existing reusable source fixtures (inspection only; nothing executed here):

- `tests/integration/storage/test_production_owner_passkeys.py:234`
  `_seed_owner_and_passkey`; `:397` session/grant seed; `:496` WebAuthn session
  authority; `:1077` extra passkeys; `:1124` registration race hook; `:1307`
  real P-256 `_assertion`; `:1342` UV fixture `_registration_attestation`;
  `:1380` login/DPOP test; `:730` subject-revocation fixture is useful for row
  coverage but its broad production revoker must not be reused for lockout.
- `tests/integration/storage/test_owner_recovery_runtime.py:125`
  `prepare_factors`, `:195` composed runtime fixture, `:264` one-time recovery
  and non-passkey assertion. Keep native inspection, Keychain and OS prompts as
  test doubles. These fixtures exercise source behavior, never production drill
  provenance or real recovery qualification.
- `tests/integration/storage/test_owner_auth_persistence.py:247`
  `_seed_owner_auth_rows`, `:698` in-flight claim helper, `:779` external-pending
  preparation, `:1233` loopback/LAN transactional revocation. Retain the existing
  registration last-owner and deadline/race regressions.

The first implementation slice is the exact retirement repository, additive
retirement columns and all live consumers that make those columns effective,
with the predicate for in-flight claims. The next slice connects it to the
candidate/factor/run coordinator and genuine fixture login. A green test of only
bulk UPDATE counts is not sufficient evidence that prior authority is denied.
