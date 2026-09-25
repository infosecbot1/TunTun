# Owner-lockout Task 2 live guards: current-source assembly audit

2026-09-24. Source-only mapping of frozen main `a7e728f05258bc6acd72e1dfbde9088e5c4732a5cf3aca70c87b91980f85c5da`, Task 2 lines 351–501, to current APIs. Only this report is authored. No Python/imports, tests, runtime, Git, network, installed-state operations or production changes occurred.

## Assembly result

The grant, prepared-mutation, proposal, direct child-memory and direct pending-to-sent guard placements still match the current APIs. Preserve the separately applied 0026 schema and challenge retention (`owner_passkeys.py` `7223c6ce`); neither needs reimplementation. No search receipt-completion source change is required by these placements.

One concrete interface mismatch needs resolution in the already planned **completed no-claim replay** branch: successful return from the existing historical helper does not necessarily prove an original grant, because that helper also accepts absent historical evidence. This is an assembly issue in the proposed bypass, not a new finding that the currently deployed branch already bypasses live consumption. Exact details below. The other branches need no new policy choice or matrix.

## Marker-reading prerequisites, not source drift

Task 1 main lines 277–317 already supplies these dependent changes. Current schema has the columns, but the following current records/readers do not yet carry them. Do not insert attribute guards without composing these existing planned prerequisites:

- `services/auth/persistence.py`: add the already specified strict `retirement_time_from_row`; append `PreparedMutationRecord.authority_retired_at=None` to the record at line 27. SQL absence must fail, not use a dataclass default or `row.get(..., None)` fallback.
- `services/auth/local.py`: `_GrantState` line 131, `_grant_from_row` 1788, `_load_grant` SELECT 1543 and the already-verified grant SELECT in `_require_open_challenge` 1139. Both SELECT families feed the same strict parser. Replay reporting is not another fresh grant producer.
- `services/auth/owner_passkeys.py`: `_CredentialStepUpGrant` 111, `_require_credential_step_up_grant` SELECT 1919 and `_credential_step_up_grant_from_row` 1954.
- `adapters/sqlcipher/owner_auth_repositories.py::_prepared_from_row` 641: carry the parsed marker. Current prepared loaders use `SELECT *`; no replacement SELECT inventory is needed there.
- `services/actions/proposals.py`: `StagedActionProposal` 197 and `PersistedActionProposal` 213; propagate through `_to_staged` 636 and the already planned strict UTC validation. `adapters/sqlcipher/action_repositories.py::_proposal_from_row` 186 must pass the marker. Current packed scalar row codec 300 onward already carries TEXT/NULL without a new codec field inventory.

These are unapplied planned record/reader changes, not evidence of drift caused by accepted receipt work. HMAC inputs, encrypted drafts, source provenance, consumed timestamps and raw/history reads remain unchanged.

## Exact live guard placements

All source paths in this section are relative to `apps/core/src/tuntun_core/`.

| Current target and anchor | Minimal planned placement | Preserve unchanged |
| --- | --- | --- |
| `services/auth/local.py::LocalAuthenticationService._load_grant`, 1540–1564 | After recovery/ordinary integrity validation, immediately before `return grant`, reject non-null `grant.revoked_at` with `auth_grant_revoked`. | Existing absent-row `None`, integrity error precedence, recovery binding handling, all ordinary/self-delete consumed-context call paths. |
| `services/auth/local.py::_consume_current_grant`, 2226–2244 | Append `AND revoked_at IS NULL` to the exact UPDATE WHERE. | Existing `_require_grant_subject_current`, parameter tuple, consumed-at assignment and rowcount behavior. |
| `services/auth/owner_passkeys.py::_require_credential_step_up_grant`, 1903–1951 | After `_require_credential_grant_integrity` returns and before consumed/expiry checks, reject non-null marker with `auth_grant_revoked`. | Exact grant type, assurance/source check, current-owner binding, expiry and resource predicates. Retention helper at 1429 onward is separate and must remain intact. |
| `services/auth/owner_passkeys.py::_consume_credential_step_up_grant`, 1871–1900 | Append `AND revoked_at IS NULL` to UPDATE WHERE after subject generation. | Existing exact verifier call, tuple and already-consumed rowcount error. |
| `adapters/sqlcipher/owner_auth_repositories.py::_require_prepared_active`, 1066 | Insert retirement denial between `_require_prepared_started` and expiry comparison. | Started-time error and existing expiration behavior. Do not turn `_lock` into a live loader. |
| Same file, `mark_external_pending_in_uow`, UPDATE at 1308–1311 | Append `AND authority_retired_at IS NULL` to open→external_pending CAS. | Exact current `_require_prepared_active`, same-state binding/claim checks, no timestamp rewriting. |
| Same file, `mark_executed_in_uow`, UPDATE at 1369–1372 | Append `AND (state='external_pending' OR authority_retired_at IS NULL)` to CAS. | Executed exact receipt replay; external_pending uses `_require_prepared_started`, not `_require_prepared_active`; `_require_receipt_bound` and execution order remain required. UPDATE never assigns/clears retirement marker. |
| `services/actions/proposals.py::ActionProposalService.stage_in_uow`, 429–446 | In existing-row branch, after the authenticated retry/evidence checks and before `return loaded`, reject only `loaded.status == 'pending' and loaded.authority_retired_at is not None`. | Existing `_open_persisted`, retry conflict, original approval evidence validation; completed history still returns through its prior path. |
| Same file, `require_pending_current_in_uow`, 567–589 | After `_open_persisted` and exact binding check, before live subject checks, reject non-null `proposal.authority_retired_at`. The main literal guard can go immediately after `self._bindings.require_exact`. | Raw `reload_validated_in_uow` stays historical; no blanket retirement check in `_open_persisted` or `_to_staged`. |
| `services/actions/claims.py::_consumed_grant_temporal_boundary_matches`, 343–361 | Append `AND revoked_at IS NULL` to exact-grant SELECT at 349. | Genuine stored consumption-time comparison and consumed-before-expiry semantics; no “current clock” expiry rewrite. |
| `adapters/sqlcipher/memory_repository.py::_require_child_write_proof`, SQL at 85–98 | Add `AND grants.revoked_at IS NULL` and `AND actions.authority_retired_at IS NULL` to the same joined SELECT. | Same-transaction `_ChildMemoryWriteProof` identity, consumed time, action/parameter binding, consent/guardian checks, create/replace callers. No higher-layer-only substitute. |
| `adapters/sqlcipher/action_claim_repositories.py::SqlActionExecutionClaimRepository.mark_sent`, 245–254 | After current-state validation (`pending`) and before constructing `updated`, use the main's exact `self._authority.require_claim_authority_in_uow(self._uow, proposal_id=current.proposal_id, grant_id=current.grant_id, now=now)` and exact type/IDs check. | Existing `sent` idempotent return precedes the new live check; `_replace_exact` remains the same writer/CAS. No nested UoW or provider call. |

`ActionExecutionClaimAuthority` is already imported at `action_claim_repositories.py:10–19`; `_authority` is already constructor-required and validated at 160–170. The required service method already exists and binds consumed grant/proposal checks to the same original. No new collaborator or weak fallback is necessary.

`adapters/sqlcipher/action_repositories.py::mark_executed` 425–458 intentionally remains a receipt-backed reconciliation mutation: keep its existing receipt match and do not add a blanket marker-null SQL predicate. Apart from strict marker propagation in its parser, Task 2 does not require changing that repository. Higher-level authenticated receipt/claim/history checks remain essential.

## Executor branch map and concrete no-claim incompatibility

Current `services/actions/executor.py::ActionMutationCoordinator.execute_in_uow` starts at 904; its exact APIs match the main plan in the following places:

1. **Existing completed receipt with authenticated claim, same grant**: lines 927–950 authenticate the claim and history, then currently call live `require_consumed_context_in_uow`. Replace only the same-grant block with the main `require_durable_acceptance_in_uow` call using `exact_claim.claim_id`, `exact_claim.provider_name`, `grant_id` and `exact`. Keep the different-grant `consume_in_uow` branch (951–961) intact. The claim already supplies an authenticated original grant identity. The durable helper at 619–684 verifies exact persisted receipt/proposal state and matching succeeded claim before history validation.
2. **Existing claim with no receipt**: after history check at 993–995 and before `return PreparedExternalExecution`, insert both main live checks: exact consumed auth context and `require_pending_current_in_uow`. Keep existing mismatched-grant, succeeded-without-receipt and subject-revocation state failures before this insertion. Do not make a retained pending claim sufficient authority by itself.
3. **No existing claim/receipt**: current ordinary consume and pending-current checks at 1002 onward remain unchanged; they acquire the new lower marker guards through their existing calls.
4. **Completed receipt with no claim**: current lines 963–975 first check accepted history with `receipt_id=exact.receipt_id`, then always perform ordinary `consume_in_uow`. Main lines 490–493 require an exact-original-grant historical bypass while preserving ordinary consumption for a different grant. The current interfaces do not expose that distinction as a return value.

Concrete evidence for item 4:

- `services/actions/approval_history.py::AcceptedActionApprovalHistoryPort.require_accepted_action_in_uow` (42–50) returns `None`; concrete method (139–180) also returns `None` when `require_existing_decision_in_uow` returns no pair (154–157). That legacy absence path is intentional existing behavior, not authenticated proof that a supplied grant was the accepted original.
- When a pair exists, optional `grant_id` mismatch is combined with other authenticated decision/request/workflow mismatches into the same `approval_original_decision_mismatch` at 163–180. Catching that broad error cannot distinguish “different otherwise valid grant” from invalid history.
- `require_durable_acceptance_in_uow(..., claim_id=None, provider_name=None, ...)` passes supplied `grant_id` to that helper, but has no separate positive evidence-presence result. Therefore unconditional return after its success would bypass live consumption for evidence-absent historical rows; broad PermissionError fallback would conflate history failure with the intended different-grant branch.

**Assembly action:** resolve only this original planned exact-original/no-claim discriminator against authenticated existing evidence before applying that branch. Keep absence and genuine different-grant behavior on their current live-consumption route; corrupted/mismatched historical evidence must still fail. Do not infer identity from receipt existence, unverified SQL, consumed time or a swallowed PermissionError. This audit does not invent a new approval API or modify policy; it identifies where literal insertion of the main snippet is insufficient with the current `None`-returning contract. The other mapped guards can be assembled independently of that discriminator without claiming completed Task 2 acceptance.

## Preservation boundaries and application order

- `complete_post_commit` already calls both live methods (executor 719–731) and dispatches subject disposal only for exact `current_subject_authority_required` (733). Leave that dispatch unchanged: new retirement reasons propagate instead of fabricating subject revocation. Its succeeded-history path and authority-lost self-delete recovery remain separate.
- `api/mutations.py` already invokes durable acceptance for executed replay (409), receipted external_pending recovery (443), and post-commit metadata reconciliation (581). Preserve those entire branches and their exact receipt/binding checks; no generic retirement check is added there. Prepared repository changes above preserve their marker while admitting only authenticated historical reconciliation.
- Do not add liveness guards to accepted approval-history reads or completed Qwen configuration validation. No search receipt/native cleanup implementation file is in this guard edit set, and no new acceptance matrix is requested.
- ROOT should compose the existing Task 1 marker readers before or atomically with their guards, then the exact SQL boundary checks, then the executor branch edits. Apply narrow function/SQL hunks to current files, preserving unrelated changes and the retention helper. Without Git inspection this report does not classify or discard any pre-existing edit as disposable.

## Current source hashes

All entries are beneath `apps/core/src/tuntun_core/`; line anchors above are for these exact bytes. Re-read overlapping hunks if ROOT has advanced a file before application.

| File | SHA-256 |
| --- | --- |
| `services/auth/local.py` | `3824d724b6e515b90769018d41d580faf015903f54c5d9f88adb9f7bf10bac04` |
| `services/auth/owner_passkeys.py` | `7223c6ce3235a876d74259bd0ab9b91211e161d9c7893fbff51a4a3efcf6dd1f` |
| `services/auth/persistence.py` | `c01ab3baf180e4b809c019d748216240a8f7a545a7181aa7457e0914e0569442` |
| `adapters/sqlcipher/owner_auth_repositories.py` | `6f26a6cec1f1d8193e1dbfa081ebe73a37403ce6587f92b02f757a8f1a675a97` |
| `adapters/sqlcipher/action_repositories.py` | `d3c0a607fad8284c689d498aacfaed694f599fc9cd0f19c1009863cd46484b34` |
| `adapters/sqlcipher/action_claim_repositories.py` | `3e2fad92f3da4b9a1a1947d408946c087bec97c80fe804faec6947e3a1ca6f93` |
| `adapters/sqlcipher/memory_repository.py` | `3d4cedaabd7952167068a2e7ad7ade8188f796f9a90a8c7b1aa8c9002aa3c907` |
| `services/actions/proposals.py` | `8dcc5079e2b53fa053ca3bf905bce77e8aa885aa16e9c6ffff682118a77a9f8c` |
| `services/actions/claims.py` | `79ff6f24278e809dd1f00f4b5f825176b764dbaecdcd2cd20bb4c8e0877af634` |
| `services/actions/executor.py` | `5bab7a72fe5b39bde9bc06e5b630cfad8757780fe7fe89ebfe81f75a5cd7c36b` |
| `services/actions/approval_history.py` | `1e131023159abe6c30dd9287b161418b24b1b41632ad88b9f14ecfddaf9c1475` |
| `api/mutations.py` | `d9d9d4dbb9aefd7a2232d372b3a783c9e2f4c35dc1acdfba406fd8044f596144` |

No runtime correctness or full Tasks 1–3 acceptance is inferred. Main public/Task 4 exposure remains excluded; this is a bounded assembly map, not a new design gate.
