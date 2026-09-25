# Installed attended Mac commissioning entrypoint — source design input

2026-09-23. Design only, not adopted implementation or hardware acceptance.
Read the durable-authority input, root corrections, and certificate-policy input.
Only source inspection and this report; no execution/tests/statics/installed access.
`C/` = `apps/core/src/tuntun_core/`; `P/` = `packages/contracts/src/tuntun_contracts/`.

## Concrete composition and a real dependency

Add `C/bootstrap/installed_reachy_commissioning.py` as the fixed installed builder
and `C/services/reachy/commissioning.py` as its attended coordinator. Factor the
storage/key/access portion of `bootstrap/installed_live_cloud_production.py`
`_build_installed_access`; use the existing household, SQLCipher factory, current
identity key bundle, clock, action runtime, authentication, and local-presence service.
Never instantiate POC identities or accept household/key roots from command arguments.

`bootstrap/owner_mutations.py:75` already builds a production owner-auth/mutation
runtime using the supplied installed action runtime and `keys.action_parameters`.
Its `:118-126` builds `ProductionOwnerPasskeyAuthService`; `:185` builds the real
`MutationCoordinator`. Extend/factor these builders, rather than building parallel
authentication or treating an arbitrary `ActionBinding` as approval.

There is a genuine installed owner-console prerequisite: source search under
`apps/core/src` finds `create_owner_app` only at its definition/export in
`api/owner_app.py:110`. The app and authenticated routes exist, but an installed
caller is not demonstrated. `cli/main.py` has no owner-login command. Installing
the commissioning command alone cannot create an authenticated owner session.
Wire the loopback owner app/browser passkey ceremony into installed lifecycle using
its `OwnerApiSecurityMiddleware`, exact RP origin, nonce/token boundary and static
bundle. This is missing composition work, not evidence that an installed owner
console currently works. Do not put bearer tokens in arguments, descriptors or logs.
Root reports an outstanding ownerHTTP Uvicorn/Click adoption/install choice.
Implement this source composition offline against the actual `create_owner_app`
boundary; installed execution remains blocked on that existing choice. Do not
invent native passkey/session authority or an alternate listener to bypass it.
That installation hold does not prevent implementing the producer source.

The CLI starts an attended, locally console-verified commissioning session and
opens its request in that owner console. The browser owns login and action approval;
the installed coordinator owns the same session/request capability and returns only
request status to CLI over a bounded local channel. A request ID is a locator, not
authority. Bind browser approval to the pending console session's nonce and owner
principal; never allow an unrelated browser request to borrow CLI presence.
The implementation must carry console observations from the real interactive CLI
process: a background web-service process is not itself an attended console.

## Exact closed-action additions

Proposed names: `reachy.commission`, `reachy.recommission`, `reachy.revoke`.
Use `resource_type="reachy"`, mandatory `resource_id=device_id` (existing mapping
already uses `reachy` for status/gesture). In `P/actions.py`, add a closed
`ReachyCommissioningActionDraft`, its discriminated-union member and all three
`ACTION_RESOURCE_TYPE_BY_NAME` entries together. Reject operation/name mismatch,
missing device ID, invalid nullable predecessor fields and invalid generations.
Commission requires no current predecessor; recommission requires exact current
attempt/digest and next generation; revoke targets the existing generation.

Update `config/policies/default.yaml`: each action `risk: high`,
`assurance: passkey_verified`, `allowed_profiles: [owner]`, mutation mode.
`services/policy/action_registry.py:39-52,78-80` requires exact union/resource/policy
coverage. Update any packaged policy copy/build packaging consistently.

Add all names to `services/actions/provider_registry.py`'s
`PHASE1_EXTERNAL_POST_COMMIT_ACTIONS`. Register one concrete commissioning provider
with `replay_policy="idempotent_resume"` before registry sealing in
`bootstrap/action_memory.py`. The provider receives/reloads an existing claim and
reserved request; it cannot authorize or mint a different request. Availability
requires the durable coordinator and exchange adapter, not a placeholder provider.

Add `reachy_commissioning_parameters` to `services/actions/parameter_binding.py` and
a `ReachyCommissioningActionMapper` alongside `api/profile_action_mapper.py`.
Use the existing action-parameter commitment and proposal provenance/source path.
Canonical parameter object binds operation, household/device, request/attempt UUID,
expected head revision/current attempt/endpoint digest, expected/target generation,
console-session nonce digest, pinned SSH authority digest, exact requested endpoint,
qualification policy version and bounded live-evidence transcript digest.
Explicit nulls are committed. The request digest covers those canonical parameters
without including its own digest. Evidence/private physical code must not appear
in display text; display device, operation, endpoint and replacement/revoke effect.
Fresh output public keys/certificates join the durable attempt later; do not pretend
the owner approved arbitrary later endpoints because they approved a device name.

Add closed intent/prepare/execute DTOs, mapper dispatch, and owner routes to
`api/owner_app.py` and its dependency set. Reuse `api/mutations.py:242-325`:
`prepare` revalidates principal, commits intent, maps draft/context, stages proposal,
and stores encrypted display plus prepared/session versions. Reuse its exact
prepared execution semantics, extending the caller-owned atomic operation for
commissioning reservation/presence; do not separately call generic execution first.

## Attended approval and spending order

1. `cli/commands/reachy.py` adds real `pair`, `recommission`, `revoke` entrypoints;
   retain accepted `rotate-cert` surface by explicitly mapping it to attended
   recommissioning, not unattended renewal. Host input selects only a candidate;
   pinned SSH/numeric endpoint/live collector checks decide usable authority.
2. Real console observation, fixed installed household/current head, and bounded
   exchange session are collected. The Reachy-local TTY/one-time physical ceremony
   remains separate. Collect both hosts' exact evidence before final approval;
   bind its digest and challenge to the mapped request, not a caller hardware flag.
3. Owner browser uses `/api/v1/auth/login/passkey/options` and `/verify`
   (`api/routes/owner_auth.py:244-255`). Login verifies current owner credentials;
   it is not commissioning approval. Keep its loopback token/proof nonce in the
   authenticated session boundary. Prepare the exact commissioning intent through
   the new route and `MutationCoordinator`, returning its persisted binding.
4. `/api/v1/auth/step-up/passkey/options` and `/verify` (`:279-290`) bind the new
   passkey assertion to the prepared mutation/idempotency key. Reuse
   `ProductionOwnerPasskeyAuthService` and prepared-action revalidation in
   `services/auth/local.py:467-554`. No PIN/confirmation fallback for these actions.
5. After approval, issue/verify real local presence against that exact binding using
   `bootstrap/local_presence.py` and `MacOSLocalConsoleInspector`. Keep the existing
   60-second receipt lifetime; recollect if the ceremony took too long.
6. One caller-owned UoW revalidates current owner/admin session, prepared mutation,
   expected head and immutable request/evidence; invokes
   `action_mutations.execute_in_uow` (`services/actions/executor.py:904`) once;
   consumes verified presence (`services/auth/local_presence.py:541`); persists the
   prepared/claim linkage, consumed request, attempt and effect intents; commits.
   Presence alone admits adults (`local_presence.py:948`), so it cannot replace
   current-owner/passkey policy. Any failure rolls back the entire reservation.
7. Post-commit provider resumes the exact request through the pinned exchange
   helper and durable issuer. No SQL writer lock covers SSH, collectors, Keychain,
   leaf PEM or operator-file I/O. Root's receipt/recovery/activation design governs
   effects and unknown transaction outcomes; retries never consume another grant.

## First-owner bootstrap is not covered by current-owner auth

Master plan `2026-08-27-tuntun-phase1-anchor.md:1095` explicitly permits first pairing
before Task 20 only when no owner credential/device exists, the API is loopback-only,
the Mac console is non-SSH/non-remote interactive, and the Reachy-displayed one-time
code is confirmed. It permanently disables after the first owner passkey.
`ProductionOwnerPasskeyAuthService:165` loads a current owner for login;
`LocalCredentialBootstrapService` (`services/auth/local.py:1584`) explicitly says
offline/test-only. Neither is a production implementation of this pairing path.
Native deployment bootstrap owner approval is installation authority, not this
Reachy bootstrap ceremony. No existing production coverage is established here.

Implement a separate narrow initial-pair authorization branch with durable
single-use bootstrap reservation and permanent disabled latch. It atomically
checks no owner credential/device and latch state, binds the actual loopback
listener observation, console and Reachy physical evidence to the exact request,
then joins the same durable issuer protocol. First owner-passkey enrollment must
permanently close the latch in its own transaction; deleting credentials must
never reopen it. Race between enrollment and bootstrap reservation must deny or
cancel pending bootstrap authority before issuance/activation. Do not fabricate
an owner/session/passkey grant to reuse the current-owner path.
If that branch is deferred, report first-owner commissioning as unfinished Phase1
scope; a current-owner-only command is not the full accepted producer.

## Installed consumers, ownership and remaining choices

Replace direct operator-file admission at `cli/commands/reachy.py:107,125` AND
`deploy/runtime_control.py:408` with root's durable-authority-gated reader.
Snapshot files outside UoW, then exact-compare digest/generation/head before use.
`api/owner_app.py`, browser approval UI, installed listener/lifecycle composition,
new commissioning routes/mapper and bootstrap latch are substantive producer work.
The exchange helper owns remote protocol/framing; root owns durable schema,
CA/leaf storage and crypto/time policy. These interfaces must land together.

Major missing policy choices remain certificate validity/backdating and native
trusted-time health rules identified by the separate certificate audit. Installing
the owner console and implementing accepted bootstrap are engineering dependencies,
not grounds for asking to waive passkeys/physical presence. Route naming, local
channel framing, DTO placement and builder factoring are normal implementation
details; changing dual-local ceremony, allowing file-only approval, or dropping
first-owner coverage would be a material scope/trust change.
