# Owner-lockout Task 3 assembly audit

2026-09-24. Source-only inventory against frozen main `docs/superpowers/plans/2026-09-24-owner-lockout-transaction.md`, SHA-256 `a7e728f05258bc6acd72e1dfbde9088e5c4732a5cf3aca70c87b91980f85c5da`, and accepted record/capacity appendix `149507aa2f013cd09cb7586816b73f3ae7dcf9388d6263332887a375fde5e9a5`. No Python edits/imports, runtime, tests, Git, network, installed operations, or new test matrix. ROOT owns assembly and verification. This is not approval of an unobserved production afterimage.

## Assembly disposition

The final Task 3 blocks match the inspected record/proof, authentication, presence, audit, WebAuthn repository and original-cleanup APIs. They are not independently complete pasted files: combine the separate blocks below and include the earlier signed reader/facade recipe. Three existing-source prerequisites are still absent at this checkpoint: `LocalAuthenticationService.require_uow_factory`, the two `owner_recovery` purpose inventories, and optional lockout facade registration plus canonical epoch initialization. These are already approved work, not new design choices.

Paths below are relative to `apps/core/src/tuntun_core/`. Ranges in the table refer to the frozen main; existing-source anchors refer to the source pins below.

| Destination | Exact main code blocks | Assembly boundary |
| --- | --- | --- |
| New `services/auth/owner_lockout_ports.py` | 2062–2157 | All neutral repository/claims/receipt/UoW/factory/lease/authority protocols. Keep `IdentityUnitOfWork` inheritance; ordinary identity ports are required by actual local authentication. |
| Existing `services/auth/local.py`, `LocalAuthenticationService` | 2170–2172 | Add the identity-only factory assertion; no mutation of ordinary consume semantics. |
| New `services/auth/owner_lockout_challenge.py` | 2441–2520 | Complete challenge verifier, reusing the existing binding and challenge-snapshot HMAC functions. |
| New `adapters/sqlcipher/owner_lockout_repositories.py` | 2719–2787; 2939–3207; 3226–3369; 3386–3933 | One module: target/current-owner/epoch helpers; eleven-family selectors/member/CAS helpers; factor verifier; evidence helpers and **one** complete `SqlOwnerLockoutRepository`. Do not duplicate the earlier interface sketch as a second class. |
| New `deploy/owner_lockout_scope.py` | Signed reader 559–584; adapter 2807–2922 | Signed reader followed by the concrete closed-enrollment lease/authority. Consolidate its additional reader imports listed below. |
| New `services/auth/owner_lockout.py` | 3951–4173 | Complete neutral internal committer, including `_readback` and actual original-outcome checks, plus accepted overflow amendment below. |
| Existing `adapters/sqlcipher/owner_auth_repositories.py` | Optional facade recipe 1608–1635; epoch call 2794 | Extend existing factory function; initialize epoch only after successful owner-admin ownership closure. Preserve existing ordinary facades. |

Main 2212–2236, 2255–2423 and 4193–4245 are tests, not production module fragments. Main 2537–2630 and 2649–2708 are the already-assembled record linkage readers: retain current `owner_lockout_records.py`, do not append duplicate definitions. Schema 0026, retention changes, required `_GrantState.revoked_at`, and accepted no-claim changes are existing work, not assembly replacement targets.

## Required current-source integrations

1. `services/auth/local.py`: no `require_uow_factory` currently exists. Add exactly the main assertion to the existing class:

   ```python
   def require_uow_factory(self, factory: object) -> None:
       if factory is not self._uow_factory:
           raise TypeError("owner_lockout_authentication_factory_mismatch")
   ```

   Both `OwnerLockoutFactorVerifier.require_uow_factory` and the committer constructor call it. Their actual `consume_in_uow(uow, UUID, ActionBinding)` dependency at current 686 remains compatible with the extended identity protocol. `binding_hmac_material` at 1386 returns `(key_id, digest)`; `recovery_grant_binding_material` at 1389 returns `(key_id, payload, digest)`, exactly matching factor-verifier comparisons. Do not interchange the tuple orders.

2. `services/auth/persistence.py:34` still defines only login/registration/step_up/restore in `WebAuthnChallengePurpose`. `adapters/sqlcipher/owner_auth_repositories.py:176` has the same four `_WEBAUTHN_PURPOSES`. Add `owner_recovery` to **both** as already required by Task 1. Current `find_open_by_challenge_hash_in_uow` and `consume_by_challenge_hash_in_uow` validate the latter closed set before querying; adding only the SQL schema does not make the graph usable. Preserve existing snapshot-HMAC serialization.

3. Replace only existing `owner_auth_repository_facades` at `owner_auth_repositories.py:47` with the optional all-three-dependency recipe. Preserve the five existing entries and reject a partial dependency set. The `owner_lockout` entry uses existing `_FacadeFactory` at 40 to bind a real per-original `SqlOwnerLockoutRepository(uow, authenticator, challenges, factors)` on the caller side. No worker result validator registration is needed for this async facade. Do not introduce default keys or alter ordinary bootstrap callers at `bootstrap/container.py:4340,4358`.

4. In `_insert_webauthn_credential` at `owner_auth_repositories.py:364`, insert `initialize_owner_recovery_epoch_in_tx(tx, record.household_id, record.subject_id)` after the `if not closed: raise` check (current 408) **inside** the owner-admin branch, before `return record`. The actual admission helper requires the existing closure to accept the matching canonical owner; it must not initialize non-admin paths. Import the helper and new repository/verifier types into this adapter. The new repository must not import `owner_auth_repositories`, avoiding a registration cycle; its challenge/credential reads go through the bound UoW ports.

5. Register dependencies on the same real factory before its first `__call__`. Current `AsyncUnitOfWorkFactory.__call__` at 674 closes registration; `register_repository_facades` at 509 rejects late or duplicate entries. A factory built through current task-1 composition already has ordinary owner-auth facades: isolated composition must register only `{"owner_lockout": ...}` from the optional recipe, not re-register all five ordinary names. Preserve the existing authenticated action-claim and action-receipt facades in that graph: `require_no_inflight_owner_claims_in_uow` and completed-history checks deliberately consume their real MAC-authenticated interfaces, not merely SQL state. The approved fixture's `_compose_action_surfaces` registers those before its first original; no new production/public container registration is required.

## Import consolidation and direction

Each new module gets one initial future import, one consolidated import region, and the definitions from its listed blocks. Do not append a second `from __future__` in the middle of a file.

- `owner_lockout_ports.py`: `datetime`, `TracebackType`, `Literal/Protocol/Self`, `UUID`; `ActionReceipt`, `ActionExecutionClaim`, all six record types listed in the block; challenge/credential repository ports and challenge record; `IdentityUnitOfWork`; `TransactionOutcome`. Do not import concrete SQL/deploy classes.
- `owner_lockout_challenge.py`: `hashlib`, `hmac`, `datetime`, `UUID`; `ActionBinding`, `canonical_bytes`, `parse_bounded_json_value`; run/authenticator, `WebAuthnChallengeRecord`, storage-time helpers; existing `owner_passkeys._binding_hmac` and `_challenge_snapshot_hmac`. The latter functions at current 2254/2209 retain their real domains and accept the proposed values. The verifier is a consumer, not an attestation/options producer.
- `owner_lockout_repositories.py`: standard `base64`, `hmac`, `json`, `Mapping`, `datetime`, `Path`, `UUID/uuid4`; contract `AuditDraft`, `canonical_bytes/canonical_mapping_bytes`, `commit_private`; existing `ownership_row_in_tx`, `_require_restore_database_in_tx`, `ActionReceiptValidator`, `AuditLedger/compute_chain_values`, `LocalAuthenticationService/_recovery_grant_binding_from_blob`, presence authority/receipt/payload helper, `_recovery_audit_draft`, neutral `OwnershipIntent`, storage-time helpers and `UnitOfWorkProtocol`; challenge verifier and the **union** of records imports from all four blocks (`MAX_GENERATION`, scope, authenticator, member, authenticated projection, run/view, replacement/qualification records, receipt/snapshot/selection, all named parsers, `run_columns/run_view`, capacity/pending-time/scope derivation). No concrete commitment service or secret-provider construction belongs here.
- `owner_lockout_scope.py`: union the adapter imports with signed-reader prerequisites: `InstalledOwnershipContext` and `require_intent_binding` from `deploy.installation_ownership`; `INTENT_DOMAIN`, `READY_DOMAIN`, `verify_record`, `LockedOwnershipStore` from `deploy.ownership_store`; `OwnershipIntent`, `OwnershipReady`, `OwnershipFence` from `services.identity.installation_ownership`. Retain `_PositiveLease`, `installed_ownership_context`, `ReleaseLayout`, concrete async original/factory, `preserve`, SQL closed projection, record scope/derivation, `Literal` and `TracebackType` as used. `OwnershipFence` is a neutral identity record (re-exported by the store), not a new local model. No publication or restore-reconciliation operation is added.
- `owner_lockout.py`: consolidate main imports and add only `MAX_GENERATION` for the accepted preflight. Keep `ClockPort`, `AuditPort`, local `_note`, ports/proof/record consumers in this service; no SQL/deploy imports. Current `AsyncAuditLedger.append` delegates onto the supplied original's `run_sync`, not an independently allocated writer.

## Accepted capacity amendment: exact placement

Apply appendix `149507...` Task 5, not its earlier held ordering. In `OwnerLockoutReplacementCommitter._mutate`, immediately after:

```python
        snapshot = await repository.require_exact_prior_authority_in_uow(run, now=now)
```

and **before** `require_no_inflight_owner_claims_in_uow` and both final consumes, insert:

```python
        for member in snapshot.before:
            if member.kind in {"webauthn_credentials", "admin_sessions"} and (
                type(member.authority_version) is not int
                or member.authority_version >= MAX_GENERATION
            ):
                raise PermissionError("owner_lockout_authority_version_overflow")
```

Here `snapshot` is the actual returned `RetirementSelection`, not a new unverified snapshot. Preserve repeated factor/challenge verification inside exact selection, preserved-state checks, `_retirement_updates` defensive overflow guards, receipt-version validation and canonical `MAX_GENERATION`. This changes no SQL signed-int64 limits. Existing `snapshot_prior_owner_authority_in_uow` capacity check stays before returning a reservable snapshot; no reservation/Task 4 producer is introduced.

## Cross-file compatibility and original-custody constraints

- Current `OwnerLockoutCandidateV1.canonical_record` at records 208 expects the **reservation**, not scope; both final insertion and committed credential checks in the final block already pass it. Current `OwnerLockoutRun.run_id`, `recovery_grant_id`, `recovery_generation_before`, `finish_proof_scope` and parser signatures match the final block. Keep mandatory `allowed_run_owned_locators` on receipt parsing. Scope IDs remain canonical strings until the explicit UUID conversions at existing UUID-taking ports.
- The actual presence receipt at `local_presence.py:502` has exactly the supplied constructor fields, and `LocalPresenceKeychainAuthority.verify` at 553 accepts the planned keyword arguments. `AuditLedger(key_id, key, clock)`, `compute_chain_values(previous_hash, draft, key_id, key)`, and `_recovery_audit_draft` at `recovery.py:444` match the planned calls. Compose factor verifier with configured receipt, binding, audit-chain, and audit-payload keys separately; record commitments do not substitute for any of them.
- New repository worker results are packed scalar tuples, rowcounts or `None`; typed records are constructed/parsed afterward. Existing challenge/credential frozen records have required fields and retain their current worker transfer behavior. Do not relax `repository_facade` for new records or return SQL rows/cursors through `run_sync`.
- Actual `AsyncUnitOfWork.aclose` at 438 is available and enforces the current original task when entered. Actual `quarantine_original_uow` at 610 checks genuine original/factory/task/native failure. `_PositiveLease` at deploy 53 already registers strongly before acquisition and suppresses lock release when denied. Preserve main's lexical same-task close, three bounded attempts, exact original outcome/full-exit checks, strong retention before diagnostic validation, and no readback until the original is released. `terminal_cleanup_quarantined` includes publisher quarantine; it must not be bypassed.
- Signed-reader helpers and actual target checks exist: `ownership_row_in_tx` validates current ownership projection; `_require_restore_database_in_tx` requires the genuine active sync UoW/native guard and exact main database. Keep these inside the original worker operation. Resolve installed context and signed files on the caller side while holding the existing lease. No native key lookup inside SQL, fake close outcome, guard clearing, or replacement owner is needed for assembly.
- The approved never-entered readback-bind test cleanup is fixture custody work, not a reason to fabricate `transaction_outcome` or mark an allocated original released. Retain the accepted shared helper/fixture amendments rather than copying the frozen main's earlier teardown recipes.

No additional concrete constructor/API mismatch was found in the inspected final blocks. This does not assert lint/type/runtime success; ROOT's actual afterimage checks remain responsible for normal annotations/narrowing and integration failures. Preserve current marker-transfer amendment (private step-up marker required, public caller-loop defaults retained) when assembling adjacent Task 1/2 work. No Task 4 exposure or new policy gate is added.

## Source pins

| Inspected source | SHA-256 |
| --- | --- |
| `services/auth/owner_lockout_records.py` | `ceb067e35ddc56a023995a3be467f77a59b6864f8c7d9bb8b788c7971954595a` |
| `services/auth/owner_lockout_proof.py` | `47e68933620829a4d0629b26ac0130261c1a94d86fa506f4cdae8d88a5093ff9` |
| `services/auth/local.py` | `7c4019368029324c208f020432eb45c7eb169b73f58931294a6ab4c75a74806c` |
| `services/auth/owner_passkeys.py` | `7223c6ce3235a876d74259bd0ab9b91211e161d9c7893fbff51a4a3efcf6dd1f` |
| `services/auth/persistence.py` | `2877a71997973e128536453c2dbc310b0dad206462bb8f218c95834c6efba534` |
| `adapters/sqlcipher/owner_auth_repositories.py` | `6f26a6cec1f1d8193e1dbfa081ebe73a37403ce6587f92b02f757a8f1a675a97` |
| `adapters/sqlcipher/async_unit_of_work.py` | `6a0fb07c17dc1297c222b8e721dae92d2bb173c622d546642bab6e29bc6e8963` |
| `deploy/installation_ownership.py` | `4c2da77602c84f99d1f03b304cc6d780628c18ddfdfe3531ab83ccfc100d3817` |
| `deploy/ownership_store.py` | `9a3f136219bdf9b65da34448e27a8a37c2932f2f0529e303dcb6758a295ff396` |
| `adapters/sqlcipher/restore_ownership.py` | `bb2fee5fb294d48b03e4e0395de015f11efcb650dee48ee1e950848989426d97` |
| `services/auth/local_presence.py` | `495ef2fc1efd29d3f63738f98ef33f99d40a687a78a0ba17fc2dbaf6ad9b9edb` |
| `services/auth/recovery.py` | `1e6da9fa2934e015695898d8661003fb64e58f59e508182aae57f357439c9ce3` |
| `services/audit/ledger.py` | `93bafaeae4052d9948db6d09d8d51c2e84f94bf3fb953ec34ac693af13687dbc` |
