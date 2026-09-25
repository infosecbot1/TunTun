# Remaining owner-lockout Task 1/Task 2 guard assembly

Source-only checkpoint, 2026-09-24. Basis: frozen main `a7e728f05258bc6acd72e1dfbde9088e5c4732a5cf3aca70c87b91980f85c5da`, especially 281–502; live-guards assembly audit `bea5968b`; marker-transfer audit `27264755`. This checklist does not execute tests, qualify native custody, or accept connected Tasks 1–3. Only this Markdown file is written.

## Disposition

The remaining live guards match current interfaces. Apply the record/parser prerequisites with the guards, then the two remaining executor branches. The known worker-transfer correction is mandatory: the private credential grant's nullable marker has **no default**. No generic facade-validator relaxation is needed. The original no-claim discriminator gap is now resolved in current source and is not an outstanding patch.

Keep separately completed work: strict `retirement_time_from_row`, local `_GrantState`/SELECT/parser/live/CAS changes, neutral lockout records, retention cleanup, and completed-no-claim authenticated original-grant handling. Do not reapply a frozen whole-file body over those changes. Local auth still needs the separately specified factory identity method when assembling the internal finish graph; its live-grant work is nevertheless complete.

All source paths below are relative to `apps/core/src/tuntun_core/`. Anchors identify functions, not stable post-format line numbers.

## Exact unapplied patches

### 1. Task 1 record and reader prerequisites

- [ ] `services/auth/persistence.py::PreparedMutationRecord`: append `authority_retired_at: datetime | None = None`. The strict retirement parser at lines 15–30 already exists; retain it rather than duplicating it. Add `"owner_recovery"` to `WebAuthnChallengePurpose`.
- [ ] `services/auth/owner_passkeys.py::_CredentialStepUpGrant`: append required `revoked_at: datetime | None` after `consumed_at`, **without `= None`**. `_preflight_credential_grant` returns the actual record through `uow.run_sync`; `repository_facade` rejects default-bearing returned dataclasses. Its sole constructor is `_credential_step_up_grant_from_row`: explicitly supply `retirement_time_from_row(row, "revoked_at")` and import that existing persistence helper. Add `revoked_at` to `_require_credential_step_up_grant`'s SELECT. Do not change grant HMAC projections.
- [ ] `adapters/sqlcipher/owner_auth_repositories.py::_prepared_from_row`: import the helper and explicitly supply `authority_retired_at=retirement_time_from_row(row, "authority_retired_at")`. Existing `SELECT *` loaders already return the column. Add `"owner_recovery"` to `_WEBAUTHN_PURPOSES`.
- [ ] `services/actions/proposals.py`: append defaulted `authority_retired_at` to both `StagedActionProposal` and `PersistedActionProposal`. Extend the existing persisted proposal `__post_init__` timestamp validation to reject a non-null marker unless `_is_utc_datetime(marker)`; keep the original created/expires ordering check. `_to_staged` must explicitly copy `row.authority_retired_at`.
- [ ] `adapters/sqlcipher/action_repositories.py::_proposal_from_row`: explicitly supply the strict parsed marker and import the helper. Keep `_pack_action_proposal_values` unchanged: its existing scalar TEXT/NULL representation carries the new SQL column.

The public prepared/persisted/staged record defaults remain appropriate: SQL adapters cross workers with scalar dictionaries/packed bytes and construct those records on the caller loop. Fresh source constructors continue to mean unretired; SQL absence never becomes an implicit `None`. `replace(...)` preserves markers. Do not apply the private grant's required-field correction indiscriminately to those public records.

### 2. Canonical step-up and prepared mutation boundaries

- [ ] `owner_passkeys.py::_require_credential_step_up_grant`: after `_require_credential_grant_integrity` and before consumed/expiry checks, reject non-null `grant.revoked_at` with `PermissionError("auth_grant_revoked")`. Preserve exact assurance/source/current-owner/resource checks and error precedence before this new guard.
- [ ] `_consume_credential_step_up_grant`: append `AND revoked_at IS NULL` to the existing `id/consumed_at/subject_authority_generation` UPDATE predicate. Keep its tuple and consumed timestamp behavior unchanged.
- [ ] `owner_auth_repositories.py::_require_prepared_active`: order remains `_require_prepared_started`, then non-null retirement denial `owner_authority_retired`, then expiry. Raw/history loaders must remain readable.
- [ ] `mark_external_pending_in_uow`: append `AND authority_retired_at IS NULL` to the open→external_pending UPDATE. Preserve the existing active check and exact same-state claim/binding checks.
- [ ] `mark_executed_in_uow`: append `AND (state='external_pending' OR authority_retired_at IS NULL)` to its UPDATE. Preserve executed exact-receipt replay, external_pending's started-only check, `_require_receipt_bound`, and the existing active check for open rows. Do not assign/clear the marker, erase DEKs, or manufacture expiry.

### 3. Proposal, claim and child-memory lower boundaries

- [ ] `ActionProposalService.stage_in_uow`: in the existing-row path, after `_open_persisted`, exact retry and existing approval evidence checks, deny only `loaded.status == "pending" and loaded.authority_retired_at is not None` before returning it.
- [ ] `ActionProposalService.require_pending_current_in_uow`: after `_open_persisted` and `_bindings.require_exact`, before subject liveness, deny non-null marker with `owner_authority_retired`. Preserve pending/expiry checks. Do not put this guard in `_open_persisted`, raw reload, or `_to_staged`.
- [ ] `services/actions/claims.py::_consumed_grant_temporal_boundary_matches`: append `AND revoked_at IS NULL` to the exact-grant SELECT. Stored consumed-time equality and consumed-before-expiry remain unchanged; no current-clock reinterpretation.
- [ ] `adapters/sqlcipher/action_claim_repositories.py::SqlActionExecutionClaimRepository.mark_sent`: after pending-state validation and before `replace`/`_replace_exact`, call the already-required `_authority.require_claim_authority_in_uow(self._uow, proposal_id=current.proposal_id, grant_id=current.grant_id, now=now)`. Require exact `ActionExecutionClaimAuthority` type and matching proposal/grant IDs, otherwise `action_execution_claim_authority_mismatch`. The type is already imported and collaborator already constructor-required. Preserve the earlier idempotent `sent` return; no nested writer/provider call.
- [ ] `adapters/sqlcipher/memory_repository.py::_require_child_write_proof`: append `AND grants.revoked_at IS NULL` and `AND actions.authority_retired_at IS NULL` to its actual joined SQL. Preserve same-transaction proof identity, exact binding, passkey, consumption-time and guardian/consent checks. This covers direct create/replace, not merely the route.

`action_repositories.py::mark_executed` requires no new blanket marker-null predicate: authenticated durable receipt reconciliation must remain possible and preserve the marker. Its only required Task 1 change is strict parser propagation.

### 4. Remaining executor branches

- [ ] `services/actions/executor.py::ActionMutationCoordinator.execute_in_uow`, completed receipt + succeeded exact claim + same supplied grant: replace only the live `require_consumed_context_in_uow` block with `await self.require_durable_acceptance_in_uow(uow, proposal_id=proposal_id, grant_id=grant_id, claim_id=exact_claim.claim_id, provider_name=exact_claim.provider_name, receipt=exact)`. Preserve preceding exact receipt/claim/history checks and the different-grant live `consume_in_uow` branch.
- [ ] Existing unreceipted claim: after accepted history and before returning `PreparedExternalExecution`, require exact consumed context for `proposal.validated.binding` using `_require_exact_auth_context`, then `await self._proposals.require_pending_current_in_uow(uow, proposal_id, proposal.validated.binding)`. Keep earlier different-grant conflict, succeeded-without-receipt, and subject-revoked terminal-state errors.

Do not change the already implemented no-claim branch: authenticated history returns original UUID only after genuine accepted evidence; same UUID invokes durable acceptance; legacy absence/different UUID uses live consumption; corrupt evidence raises without fallback. Keep `complete_post_commit`'s existing live guards and exact `current_subject_authority_required` disposal dispatch. New retirement errors propagate. Preserve API mutation historical reconciliation and completed Qwen validation.

## Adjacent facade/protocol assembly, not a new guard design

These existing Task 3 seams are necessary for ROOT's connected graph but are not reasons to reopen completed records or infer public exposure:

- [ ] Create the dedicated neutral `services/auth/owner_lockout_ports.py` from main 2052–2166, with the full repository, claims, receipts, UoW/factory and closed-lease/authority protocols. `IdentityUnitOfWork` alone lacks WebAuthn/lockout/claim/receipt attributes; the explicit extension also declares transaction outcome, terminal release and `aclose`. Do not use casts to nonexistent generic-UoW fields or broaden the generic worker interface.
- [ ] Add the exact `LocalAuthenticationService.require_uow_factory(factory)` identity assertion at main 2167–2175: mismatched object raises `TypeError("owner_lockout_authentication_factory_mismatch")`. It is currently absent. Do not modify ordinary consumption assurance rules.
- [ ] Extend `owner_auth_repository_facades` per main 1608–1644 with optional authenticator/challenge/factor dependencies: all absent preserves its existing five facades, partial supplied set errors, exact types required, and only the complete set adds `owner_lockout` via the actual `SqlOwnerLockoutRepository`. Current no-argument function does not yet accept those fixture/composition keywords. Add adapter imports only when those real modules exist; no default key or fabricated verifier.
- [ ] Keep the existing Task 3 canonical-close bridge (main 2796–2800) with the graph: after genuine `close_ownership_in_tx` returns true, initialize the narrow recovery epoch on the same original. Preserve the specified adapter direction; `owner_lockout_repository` must not import `owner_auth_repositories` and form a cycle.

Adding `owner_recovery` to a purpose Literal/set alone supplies no recovery authority. The separate actual challenge verifier must still authenticate configured key IDs, binding/snapshot HMAC and exact sessionless run reservation. No Task 4 producer or public endpoint is introduced here.

## Existing finite consumers to use — no new matrix

The names below are existing approved plan consumers, not a claim that all have been staged or run. Main references mean the frozen main's transaction-test body.

| Patch boundary | Existing consumer evidence |
| --- | --- |
| Canonical private grant SELECT/parser/live/CAS | Canonical appendix `test_retired_grant_rejected_by_independent_canonical_step_up_consumers` (unused and consumed); its two other canonical login/registration cases retain genuine challenge producer controls. |
| Local guard preservation | Accepted local-grant five-case appendix and its four retained compatibility selectors; no duplicate cases here. |
| Proposal marker transport/live checks and direct pending→sent | Main `test_retirement_wins_denies_real_pending_claim_and_proposal_consumers`; `test_rolled_back_sent_transition_preserves_pending_claim_then_retirement_wins`. Actual proposal lock/reload must carry the marker, not merely inspect raw SQL. |
| Claims service consumed-grant guard and pending retry | Main `test_coordinator_pending_retry_rechecks_real_retired_authority`; `test_retirement_commits_before_waiting_completion_opens_its_writer`; direct mark-sent case above. |
| Direct memory SQL | Remaining-consumer appendix `test_direct_child_memory_writer_denies_retired_old_owner_proof`. Its genuine old loopback test remains an existing revocation control, not a new patch target. |
| Prepared marker/liveness/CAS | Main `test_genuine_prepared_work_is_fenced_without_restoring_retired_authority` (prepared_open/prepared_pending). |
| Historical prepared/proposal reconciliation without marker loss | Main `test_completed_external_pending_reconciles_only_metadata_after_retirement`, `test_retired_prepared_reconciliation_rejects_receipt_mac_without_metadata_write`, `test_retired_prepared_history_rejects_different_grant_without_writes`. |
| Completed exact-claim executor branch | Main `test_completed_exact_action_replays_after_retirement_without_live_grant_or_writes` and `test_retired_completed_replay_still_requires_authentic_receipt`. |
| Existing sent/history semantics | Main `test_authenticated_prior_sent_or_ambiguous_claim_blocks_finish_without_writes` and `test_durable_sent_wins_before_finish_and_ambiguous_remains_blocking`. |
| Purpose/marker schema prerequisites | Migration appendix `test_all_challenge_purposes_and_null_safe_recovery_shape` and `test_retirement_markers_preserve_consumption_and_accept_after_expiry`; these do not substitute for actual consumer parsing. |
| Facade/factory/closed-scope graph | Main genuine internal finish fixture and `test_internal_finish_retires_actual_old_authority_and_preserves_owner_factors`; already scoped closed-source/factory/target/original negative appendix. |

Preservation/rollback appendix remains the existing all-family rollback and unrelated-row control. No new universal matrix, separate proof-module rerun, or Task 4 prerequisite is added by this checklist.

## Inspected state and limits

Current source pins (SHA-256 prefixes): persistence `2877a719`, owner_passkeys `7223c6ce`, local `7c401936`, proposals `8dcc5079`, claims `79ff6f24`, executor `e76b2d2d`, approval_history `d5cfde78`, owner_auth_repositories `6f26a6ce`, action_repositories `d3c0a607`, action_claim_repositories `3e2fad92`, memory_repository `3d4cedaa`. `owner_lockout_ports.py` was absent at inspection. ROOT may advance these concurrently; reread affected hunks before patching.

No further concrete cross-API incompatibility was found for the mapped Task 1/2 guards. Required assembly adjustments are the private-grant no-default rule and the explicit adjacent protocol/facade/factory bridge described above. Runtime acceptance and original/factory/native cleanup qualification remain ROOT's existing bounded gates; this source audit performs none of them.
