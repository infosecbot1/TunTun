# Mac commissioning durable authority — design input, 2026-09-23

Scope: one architectural boundary; source-only preparation, not an implementation plan.
Read both prerequisite audits in full; no runtime/state/credential/network access, Python, tests, static checks, package operations, or Git.
`C/` = `apps/core/src/tuntun_core/`; `E/` = `apps/edge/src/tuntun_edge/`; `P/` = `packages/contracts/src/tuntun_contracts/`.

## Decision

Use installed SQLCipher for owner-request consumption, commissioning attempts,
current/revoked tuples, and projection intents. Keep Mac private material in Keychain
with durable handles; publish the operator file as a checked projection. A separate
file ledger splits grant consumption from staging; memory loses replay identity.
An outbox alone leaves stale acceptance while readers trust a file without checking SQL.

## Existing APIs to reuse, and the exact transaction

- Fixed installed access: `C/bootstrap/installed_live_cloud_production.py:231`
  `_build_installed_access` supplies engine, `AsyncUnitOfWorkFactory`, clock, and
  `SecretProviderTask1IdentityKeyProvider.current_keys()`; factor common storage/key
  assembly without inheriting POC identity, prompt, or provider behavior.
  Reuse canonical builders (`C/bootstrap/container.py:4295`, `C/bootstrap/action_memory.py:579`)
  or composed instances: one factory/auth/action stack and the existing household/root.
- `C/adapters/sqlcipher/unit_of_work.py:87` uses `BEGIN IMMEDIATE`;
  `AsyncUnitOfWork.run_sync` is the existing serialized SQL boundary. Register new
  facades on that factory; conditional updates require exact row count/revision/digests.
- Obtain an existing current household/current-owner loopback session through the
  real passkey path (`C/services/auth/local.py:625`), then call
  `uow.admin_sessions.require_principal_in_uow(principal, now)` in the spending
  transaction: `C/adapters/sqlcipher/owner_auth_repositories.py:1438` already checks
  owner generation/profile/principal/revocation/expiries. Presence also admits adults.
- Add closed commission/recommission/revoke drafts, resource mapping, owner-only
  passkey policy, provider registration, and parameter mapping together;
  `P/actions.py:44` and `C/services/policy/action_registry.py` are closed today.
  `C/services/actions/parameter_binding.py:196` binds the full canonical parameters
  using `keys.action_parameters`; do not manufacture a free-standing ActionBinding.
- After both hosts' live evidence is complete, use
  `build_local_presence_service` (`C/bootstrap/local_presence.py:16`), real
  `MacOSLocalConsoleInspector.observe`, and `LocalPresenceService.issue/verify`.
  Keep its 60-second lifetime (`C/services/auth/local_presence.py:417`).
  In ONE caller-owned UoW: revalidate principal and expected device/head; invoke
  `action_mutations.execute_in_uow(uow, proposal_id, grant_id)` (`executor.py:904`) to
  consume the exact grant and obtain the registered external action claim; consume
  the verified presence via `consume_verified_in_uow` (`local_presence.py:541`);
  insert consumed request/attempt/key intents/audit; commit. Revoke targets the existing
  attempt instead: no new keys or generation; target_generation equals expected_generation.
  The registered external provider resumes that exact claim/request after commit.
  Those files are under `C/services/actions/` and `C/services/auth/`; do not double-spend grants.

## New durable records: concrete fields and invariants

- `reachy_commissioning_requests`: `request_id`, `household_id`, `device_id`,
  `operation`, `commissioning_uuid`, `owner_subject_id`, `owner_generation`, `profile_version`,
  `admin_session_id`, `session_version`, `proposal_id`, `claim_id`, `grant_id`, `presence_receipt_id`, `action_binding_json`, `request_json`,
  `request_sha256`, `expected_current_attempt_id`, `expected_endpoint_sha256`,
  `expected_generation`, `target_generation`, `session_nonce_sha256`,
  `ssh_authority_sha256`, `evidence_transcript_json`, `evidence_transcript_sha256`,
  `qualification_policy_version`, `authorized_at`, `consumed_at`, `status`, `revision`.
  Unique proposal/claim/grant/presence/nonce; one reserved/prepared/issued attempt per device.
  `status = consumed|completed|aborted|revoked`; no reusable authorized bearer flag.
  Bounded canonical collector evidence binds nonce, operation, request, generations,
  SSH principal/host pin/executable, and both hosts' route/topology/runtime/physical
  observations. Store no private physical code or caller-supplied assurance boolean.
- `reachy_commissioning_attempts`: `attempt_id` (= commissioning UUID), `request_id`,
  household/device/generation, `predecessor_attempt_id`, `phase`, `revision`,
  `core_public_json`, `reachy_public_json`, `issued_client_json`, `endpoint_json`
  plus each canonical SHA-256; `ca_certificate_pem`, `server_certificate_pem`,
  `ca_key_handle`, `server_key_handle`, `agreement_key_handle`, `hmac_root_handle`,
  their key IDs/public-or-root digests, `client_not_before/after`, `server_not_before/after`,
  `edge_publication_state_sha256`, `edge_publication_receipt_json`,
  `accepted_capability_json`, `activated_at`, `revoked_at`, `revocation_reason`.
  `phase = reserved|prepared|issued|current|aborted|revoked`. All staged outputs are
  immutable once returned. A failed unpublished attempt remains a tombstone; a new
  approved attempt can use Edge's still-next generation with a NEW UUID/random key
  handles, never resurrect its old tuple. An activated/revoked generation is not reused.
- `reachy_commissioning_heads`: household/device PK, `current_attempt_id`,
  `blocked_by_request_id`, `revision`, `desired_operator_sha256`,
  `applied_operator_sha256`, `projection_revision`. An accepted file must match this
  exact current non-revoked attempt; pending clear/revoke denies admission immediately.
  Update foundation `devices` certificate/signing identity in the activation UoW
  (`C/adapters/sqlcipher/foundation_0001.py:90`); that row alone is never admission.
- `reachy_commissioning_effects`: `effect_id`, `attempt_id`, `kind`, `target_revision`,
  `expected_digest`, `desired_digest`, `payload_json`, `key_service`, `key_account`,
  `state`, `created_at`, `completed_at`. Closed kinds: key-create/key-delete,
  operator-clear/operator-publish/session-invalidate; unique effect per target revision.
  Preserve certificate/pairing tombstones after deletion. Persist complete `PairingKeyBinding`
  tuples and `active_from/accept_until`, not independent freely combinable epochs
  (`C/adapters/reachy/pairing.py:55,77,103`). Recommission has zero old-tuple overlap.

## Stage transitions and crash/restart semantics

1. Authorization reserves one exact attempt and records key intents before touching
   Keychain. Recommission/revoke also blocks old admission and queues operator clear.
   `MacOSKeychainSecretProvider.create_if_absent/get` (`C/adapters/keychain/macos.py:233`)
   persists volatile key candidates after commit; readback matches intent digests.
   Reconcile uncertain writes by handle. A lost candidate with no persisted key aborts
   its unpublished attempt; conflicting bytes deny. Never overwrite a current handle.
2. `begin_generation` validates the consumed request/session/target and returns only
   the persisted public response. Resolve the household CA; create it only for an
   authorized initial setup, never silently replace it. Generate Mac server/X25519 keys;
   `complete_generation` validates exact prepared bytes, CSR signature/public digest,
   separate signing key, and X25519/HKDF-derived 32-byte root digest, then atomically
   persists issued response/full endpoint as `issued`. Exact calls replay; changed input denies. Preserve
   HKDF context/INFO semantics from `E/transport/commissioning.py:_frame_hmac_context_bytes`.
3. Edge installs its leaf and atomically publishes its state before activation
   (`E/transport/commissioning.py:commission_local/recommission_local`). The authenticated
   helper supplies a bounded receipt from the actual local-store reread, binding state
   digest, endpoint, request/attempt, and challenge; an activation boolean is insufficient.
4. Activation rechecks the exact issued tuple, predecessor/head revision, publication
   receipt, and unrevoked request authority. ONE UoW revokes old endpoint/key tuples,
   switches head and foundation device identity, persists pairing/acceptance data,
   and queues the exact operator projection plus session invalidation. Exact replay
   is idempotent; older/different endpoints deny. Return success after required effects
   reconcile; failure after commit is recoverable and never deletes new current keys.
5. Projection writes use owner-only/no-symlink atomic replace/fsync and exact revision
   checks under a single publisher lock. Reuse the strict file parsing/traversal in
   `C/services/reachy/operator.py:72`; switch actual installed CLI consumers to a
   durable-authority-gated reader. File digest/current attempt must agree with SQL in
   a serialized read. Stale files deny; respect Core's stricter 32-KiB cap.
6. On unknown UoW outcome, wait for original terminal release and reread by immutable
   request/attempt identity (`C/services/transactions/protocols.py:15`); an exception is not
   rollback evidence. On restart, exact Edge-visible `issued` state resumes
   activation (`E/transport/commissioning.py:resume_current_activation`); no new grant
   consumption or generation minting. Reconnect uses a fresh transport challenge
   bound to the original attempt, peer identity, and completed public transcript.
   Session expiry does not renew approval: recovery only completes persisted effects;
   new material requires the original live session; owner revocation cancels unactivated authority.
7. Abort is allowed only for an exact unpublished attempt; ambiguous publication
   leaves it inaccessible pending reconciliation. `prepare_revoke_generation` durably
   blocks the exact current tuple; Edge publishes revoked state; `revoke_generation`
   atomically tombstones it and queues clear/deletion. Duplicate revoke is harmless;
   cleanup never deletes current/visible pending keys; abort leaves old acceptance withdrawn.

## Installed consumption and remaining precise inputs

Add attended commands to `C/cli/commands/reachy.py:44`, using fixed-path Mac composition
and a bounded issuer receiver on the pinned A0.5 spawn lease. The receiver
closes over the consumed request; messages cannot select arbitrary household/keys/assurance.
Preserve separate Reachy-local TTY, fresh physical code, and live collectors; SSH carries
only public exchange. Wire `E/bootstrap/commissioning.py:75` to the real adapter in the
same slice. Recovery and installed WSS certificate/pairing/time-sequence consumers use
this authority; persist time sequences by exact endpoint/client/signer/health generation.

SQL/IPC schemas/journals/publication receipts/crypto helpers/live collectors are missing code.
The accepted plan (`docs/superpowers/plans/2026-08-27-tuntun-phase1-conversation-reachy-execution.md:16173`)
fixes bounded rotation but no numeric overlap maximum or CA/leaf validity interval: source-map those
policy values before issuance. No positive overlap is needed for recommissioning.
Native synchronized/no-step health bounds remain separate; wall-clock time is insufficient.
Replacing dual-local ceremony, accepting declared hardware assurance, or issuing new
credentials after owner revocation would change trust policy; this proposal does none
of those. It makes no hardware-readiness claim.
