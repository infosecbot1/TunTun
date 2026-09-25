# Commissioning transaction integration — source findings, 2026-09-23

Design input only. Read the durable-authority input, its root review, and Mac-entrypoint input.
Source inspection only; no runtime, tests, statics, Git, installed storage, credentials, network, or device access.
`C/` = `apps/core/src/tuntun_core/`; `P/` = `packages/contracts/src/tuntun_contracts/`.
Line references describe the inspected source, not promised implementation.

## First-owner enrollment is a missing production path

- `C/services/auth/owner_passkeys.py:722` registration-options requires an existing
  step-up grant (:730), current owner admin session (:735), and exact
  `credential.passkey.add` binding (:744–756); it spends that grant at :819–833.
  `verify_passkey_registration(request, context)` (:839) verifies attestation outside
  SQL (:869), then revalidates the principal, consumes the registration challenge,
  checks the credential limit, inserts the credential, and commits (:899–915).
  This is additional-credential enrollment; it cannot enroll the first owner.
- Login itself loads a current owner at :165. `C/services/identity/current_owner.py:79`
  exposes `install_in_uow(uow, household_id, subject_id, *, owner_generation, changed_at)`
  but source search found no production caller. It requires an existing active owner
  subject. No first household/owner/passkey commit was found in the production tree.
- `tests/integration/storage/test_production_owner_passkeys.py:234–297` directly seeds
  household, owner subject, current-owner authority, and WebAuthn credential; it is
  fixture evidence, not an enrollment producer. `LocalCredentialBootstrapService`
  (`C/services/auth/local.py:1584`) explicitly remains offline/test-only.
- Accepted authority: master anchor plan :1095 permits first **Reachy pairing** only
  with no owner credential/device, actual loopback-only API, physical non-remote Mac
  console, and one-time Reachy-displayed code; the first owner passkey permanently
  disables it. Task 20 (:1374–1376) requires WebAuthn registration and localhost RP.
  Program assurance spec `2026-08-27-tuntun-program-assurance-delivery-i-s.md:445–449`
  separately requires local first-owner registration/recovery before family enrollment.
  These sources do not define the admission capability for the first owner enrollment.
- Deployment authority is not that missing capability: `C/deploy/native_bootstrap.py:1357–1384`
  matches an already enrolled external owner credential to installation target/key
  trust; :1391 accepts pinned native descriptors. It does not install household
  owner authority or authorize arbitrary household WebAuthn credentials. Reusing its
  credential as household ownership needs an explicit designed trust bridge.
  Implementing local enrollment is accepted scope; silently choosing that bridge is not.

## Exact bootstrap closure and reservation integration

- Add a durable monotonic installation bootstrap latch, with revision, disabled-at/
  reason, and optional active bootstrap request. It must survive owner credential,
  profile, and device deletion; do not FK-cascade it from those records. Missing or
  inconsistent latch denies. Only the clean-install path creates eligible initial state.
  Migration must never infer eligibility merely from an empty *active* credential set;
  include historical/revoked owner credentials and devices, and fail closed where
  prior enrollment history is unavailable. Restore must not recreate eligibility.
- Existing canonical SQL insertion seam is
  `C/adapters/sqlcipher/owner_auth_repositories.py:_insert_webauthn_credential(tx, record)`
  (:363), called by `SqlWebAuthnCredentialRepository.insert_in_uow(record)` (:495).
  For `owner_admin`, call a synchronous commissioning-repository
  `disable_bootstrap_in_tx(tx, *, household_id, credential_id, now)` after the insert
  and before returning. It latches disabled and invalidates all unactivated bootstrap
  requests/attempts with cleanup intents in the SAME transaction. Enrollment failure
  rolls all of that back. The new first-enrollment producer must use this same seam
  in its atomic household/owner/challenge/passkey commit; adding the hook alone is incomplete.
- New commissioning repository `reserve_bootstrap_in_uow(uow, request, evidence, now)`
  checks latch revision, no owner credential/device, exact install/household, nonce,
  loopback listener evidence, console observation, Reachy physical proof, and expected
  head; consumes proof and reserves the attempt/intents together under BEGIN IMMEDIATE.
  This branch has no owner/session/grant/claim IDs; model a closed authority-kind union
  with conditional SQL constraints, rather than fake owner data or nullable mixing.
- Do not call owner `LocalPresenceService.issue` for bootstrap: its SQL insert requires
  an existing owner/adult subject (:833–844, :932–949). Reuse the physical console
  inspector, but persist a separately purpose-bound bootstrap evidence record against
  request/nonce/install/device. Do not manufacture an `ActionBinding` with a fake owner.
- Enrollment and reservation serialize through the same SQL writer. Every issuer
  transition that can expose fresh material and activation rechecks latch/request
  revision. Signing/file/SSH work happens outside SQL, then immutable output is stored
  only after revalidation. If enrollment wins, unfinished bootstrap cannot issue or
  activate; if issuance wins first, enrollment cancels its still-unactivated authority.
  A device already activated before enrollment retains its exact paired authority.

## Current-owner atomic spend: extend the existing owner coordinator

- Preserve `MutationCoordinator.execute(context, intent, idempotency_key, step_up_grant_id)`
  (`C/api/mutations.py:346`) and its session/idempotency lock. The actual fresh-claim
  transaction is :376–522, especially `execute_in_uow` :473, prepared pending linkage
  :504, and commit :521. Add an explicit closed commissioning acceptance participant
  at this boundary, with verified evidence supplied by the installed coordinator.
  Route input contains locators, never an arbitrary acceptance callback or principal.
- Before `execute_in_uow`, require the stored prepared proposal, exact request digest,
  expected head, evidence nonce, binding, and eligible operation. Use existing
  `_require_current`: `C/bootstrap/owner_mutations.py:62–72` delegates to
  `ProductionOwnerPasskeyAuthService.require_current_in_uow` (:386–408), which checks
  BOTH admin session/current owner and WebAuthn credential/RP session authority.
  Calling only `uow.admin_sessions.require_principal_in_uow` loses the latter check.
- After the exact `PreparedExternalExecution` returns, before :504/521, consume the
  verified presence, insert request/attempt/effect/audit rows, and bind prepared ID,
  proposal, exact grant, claim/provider, owner/profile/session versions, request and
  evidence digests. Require a newly created claim for a new reservation; an existing
  claim requires its exact already-reserved request, never filling in a missing row.
  Any failure rolls back grant consumption, claim/history/audit, presence, and reservation.
- `C/services/actions/executor.py:1003–1053` already spends the grant and records claim
  acceptance; do not independently call `authentication.consume_in_uow`. Its generic
  completed-receipt path can consume a DIFFERENT grant (:939–958); commissioning must
  retain the owner coordinator's exact-grant replay guard (:391–417), not expose that
  generic replay behavior as commissioning retry.
- `external_pending` retries (:418–466) require the exact reservation/claim linkage and
  resume it without fresh presence or another reservation. Completed retries preserve
  durable receipt validation. Owner session expiry must not prevent readback/effect-only
  reconciliation; unreceipted generic completion currently requires live authority
  (:460). Keep issuer recovery separate from authorizing fresh issuance after expiry.
- `complete_post_commit(claim_id)` holds its claim lock and invokes provider
  `execute(proposal.validated, auth)` (:686, :822); no claim ID is passed to that method.
  The provider must load the reserved request by proposal, authenticate the stored
  claim/grant/provider tuple, and deny missing or changed reservation BEFORE effects.
  Calling the generic executor outside this owner route must never create issuer authority.

## Smallest coherent production change set and construction order

1. Add migration `0024_reachy_commissioning.py` after current head `0023_search_status_lifecycle`,
   plus the explicit wheel force-include in `apps/core/pyproject.toml:55–80`.
   Add `C/adapters/sqlcipher/reachy_commissioning.py` for latch, request/attempt/head/
   effect facades and synchronous latch closure. Modify `owner_auth_repositories.py`
   at the credential seam. Define typed rows/ports in `C/services/reachy/commissioning_authority.py`.
2. Add owner request/acceptance coordinator in `C/services/reachy/commissioning.py`;
   add first-pair branch there, with its distinct durable authority kind. Add the actual
   first-owner enrollment service/route once its local admission contract is specified;
   it must use existing WebAuthn verification and the shared credential insertion seam.
3. Modify `P/actions.py`, both `config/policies/default.yaml` and packaged
   `C/_policy_assets/default.yaml`, `C/services/actions/parameter_binding.py`, and
   `provider_registry.py` together. Add the concrete external provider, with
   `idempotent_resume` registration/ready check analogous to
   `C/bootstrap/action_memory.py:282–310`; avoid constructing it from the owner API runtime.
4. Add `C/api/reachy_commissioning.py`, `reachy_action_mapper.py`, closed DTOs and routes;
   modify `api/mutations.py`, `memory_action_mapper.py:276` exact-type dispatch,
   `owner_app.py:24–87`, `owner_dto_registry.py`, and `route_contract.py` together.
   `bootstrap/owner_mutations.py` injects an API adapter around the lower-level acceptance
   service; the service must not import API context/mapper types back into bootstrap.
5. Add `bootstrap/installed_reachy_commissioning.py`; factor only fixed storage/key
   assembly from `installed_live_cloud_production.py:228–280`. Register identity/auth,
   commissioning, action facades BEFORE any UoW call, then build issuer/effects/provider,
   then owner runtime/app, then attended CLI/exchange session. Update actual
   `cli/commands/reachy.py`, browser client/approval view, Edge bootstrap adapter,
   and installed operator consumers (`services/reachy/operator.py`, `deploy/runtime_control.py`).
   The listener's existing adoption/install hold remains; no alternate listener is authorized.
   This transaction set must land with root's durable issuer/crypto/publication implementation;
   tables plus a provider that cannot resume the exchange are not a producer.

## Specific cycles, races, and offline evidence to add later

- `LocalPresenceService.verify` (:497–539) can open a denial-audit UoW and touch Keychain;
  run issue/verify before the writer transaction; only :541 consumption belongs inside.
  Nested `AtomicMutationScope` raises (`mutation_scope.py:60–70`); a second direct
  factory UoW can instead wait on the writer held by its caller. Never open either in
  an `*_in_uow` hook, or spawn a different task to operate its UoW (owner guard :215–221).
- Factory facade registration closes on FIRST `__call__`, not first successful entry
  (`async_unit_of_work.py:499–517,603–606`). Startup household lookup before composition
  makes later registration fail. Reuse one factory; no separate bootstrap DB handle.
- Do not have the provider wait for CLI acknowledgement while CLI waits for owner
  execution completion; start the exchange session before execution and let provider
  own bounded progress. Do not reacquire the same claim lock inside provider execution.
- Snapshot keys/files/console/SSH outside SQL; compare immutable digest + revision inside.
  Enrollment cancellation wins at every transition; unknown commit outcome waits for
  original terminal release then rereads request identity, never assumes rollback.
- Reuse offline fixtures: real WebAuthn synthesis in `test_production_owner_passkeys.py`
  (:161 service, :234 synthetic seed), `test_owner_profile_mutations.py:128` in-process
  owner composition/HTTP flow, `test_owner_mutation_coordinator.py:811,928,1042,1145`
  external/replay/expiry cases, `test_external_execution.py:196,249,797` commit failure
  and before-I/O durable observations, `tests/security/test_local_presence.py:238,828,1030`
  signed receipt/replay/race cases, and `test_transaction_outcomes.py:151` ambiguous commit.
  New tests must interleave first enrollment vs reserve/issue/activate, assert latch
  survival after credential deletion, and prove missing reservation denies provider I/O.
  Update migration head/packaging assertions; no test was run for this source report.
