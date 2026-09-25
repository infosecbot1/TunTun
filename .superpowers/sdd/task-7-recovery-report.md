# Task 7 recovery/local-presence implementation report

## Status

Implemented the missing dedicated local recovery ceremony slice. The new `RecoveryService` consumes the existing `auth_credentials.factor='recovery'` rows rather than adding a recovery-code table, and remains local/offline only. Follow-up review also closed the assurance-lattice gap: `recovery_verified` is exact-factor only and cannot satisfy ordinary confirmed/PIN/passkey policy requirements.

## RED captured

- `UV_CACHE_DIR=/private/tmp/tuntun-task7-recovery-uv-cache uv run pytest tests/security/test_recovery.py -q`
  - Initial RED: `ModuleNotFoundError: No module named 'tuntun_core.services.auth.recovery'`.

## Implementation summary

- Added `tuntun_core.services.auth.recovery.RecoveryService` as a locally constructible production boundary.
- Recovery preflight validates a PIN grant and bounded-loads active owner recovery credentials, rejecting corruption above 32 active credentials.
- Recovery code verification uses the LocalAuthenticationService bounded Argon admission port and a one-time no-rehash comparison path, scanning every bounded candidate without a latest-code shortcut.
- Final locked UoW consumes the PIN grant, consumes the signed local-presence receipt, samples final trusted time after factor consumption, revalidates exact current recovery credential/owner/profile snapshot, revokes the matched recovery credential, creates a distinct internal verified recovery challenge, issues one `recovery_verified` grant with a 120-second TTL, and appends recovery code-consumed/grant-issued audit evidence before commit.
- Recovery grants store a signed recovery-specific binding envelope in `authentication_grants.binding_json` containing the action binding, owner generation, profile version, and subject authority generation. Generic grant consume and consumed-context reload paths verify this envelope/HMAC and revalidate current owner/profile/subject authority before returning recovery authority.
- Public generic `LocalAuthenticationService.start()` still rejects `recovery_verified`; owner-passkey and Qwen passkey-only grant readers now reject recovery grants before parsing their wrapped `binding_json`.
- Added a shared policy assurance predicate so `recovery_verified` satisfies only `recovery_verified`; normal guest→identified→confirmed→PIN→passkey monotonic behavior remains unchanged.
- Updated direct policy decisions, pending external action-claim authority, and claim-audit authority checks to use that shared predicate instead of treating recovery as the top of the ordinal assurance ladder.

## Invariants covered

- Recovery requires all three factors: PIN-verified grant, signed local-presence receipt, and matching active recovery credential.
- All factors are bound to the same `ActionBinding`, household, current owner subject, owner generation, profile version, and subject authority generation.
- Invalid/missing recovery code leaves PIN grant, presence receipt, and recovery credentials unconsumed.
- Recovery issuance and both recovery audit events use a trusted-time sample taken after PIN/presence consumption; TTL is based on that final sample.
- Recovery grant is exact-bound, single-use, <=120 seconds, and cannot be replayed after owner/profile generation drift.
- Consumed recovery grants also fail after owner/profile drift in action/external-claim reload paths.
- Post-revocation self-delete consumed-context path categorically rejects recovery grants because recovery owner/profile currentness cannot be revalidated after revocation.
- Concurrent attempts produce exactly one winner.
- Recovery-specific audit payloads are content-minimized and do not include recovery code material.
- Recovery grants cannot substitute for passkey or lower ordinary factors in policy decisions, external action execution claims, or claim-audit authority; passkey likewise cannot satisfy a dedicated recovery requirement.

## Direct-consumer audit

- `LocalAuthenticationService._load_grant()` and verified-challenge idempotency handling parse normal grants as plain `ActionBinding` and recovery grants as signed recovery envelopes.
- `LocalAuthenticationService.consume_in_uow()` and `require_consumed_context_in_uow()` both revalidate recovery owner/profile/current authority.
- `owner_passkeys._require_credential_step_up_grant()` now rejects non-passkey grants before parsing passkey action bindings.
- `SqlQwenOwnerPasskeyActivationReceiptStore._require_action_receipt_chain()` now rejects non-passkey grants before parsing passkey action bindings.
- `PolicyEngine`, `ActionExecutionClaimAuthorityService`, and `ActionClaimAuditService` now share the exact-factor recovery assurance predicate.
- Other production `authentication_grants.binding_json` readers found by `rg` either use the updated local-auth loader/prefilters above or are unrelated challenge/presence/webauthn storage.

## Verification

- `UV_CACHE_DIR=/private/tmp/tuntun-task7-recovery-uv-cache uv run pytest tests/security/test_recovery.py -q` → 21 passed, 1 warning.
- `UV_CACHE_DIR=/private/tmp/tuntun-task7-recovery-uv-cache uv run pytest tests/security/test_local_presence.py tests/integration/identity/test_local_authentication.py -q` → 75 passed, 1 warning.
- `UV_CACHE_DIR=/private/tmp/tuntun-task7-recovery-uv-cache uv run pytest tests/security/test_qwen_endpoint_pricing.py -k 'sql_activation_store_rejects_recovery_grant_before_binding_parse or sql_activation_store_rejects_unconsumed_or_stale_passkey_grant or qwen_material_verifier_reopens_action_bound_owner_passkey_receipt' -q` → 7 passed, 69 deselected, 1 warning.
- `UV_CACHE_DIR=/private/tmp/tuntun-task7-recovery-uv-cache uv run pytest tests/integration/storage/test_production_owner_passkeys.py -k 'passkey_step_up_assertion_creates_locally_consumable_action_grant or passkey_registration_options_reject_mismatched_step_up_grant_binding or owner_can_set_and_rotate_pin_only_with_exact_passkey_grant' -q` → 3 passed, 28 deselected, 1 warning.
- `UV_CACHE_DIR=/private/tmp/tuntun-task7-recovery-uv-cache uv run pytest tests/unit/policy/test_risk_matrix.py -k 'recovery_assurance_does_not_satisfy_ordinary_or_passkey_policy or assurance_satisfies_keeps_recovery_exact_only or timer_create_steps_up_then_allows_exact_confirmation or requested_risk_can_only_raise_required_assurance' -q` → 13 passed, 25 deselected, 1 warning.
- `UV_CACHE_DIR=/private/tmp/tuntun-task7-recovery-uv-cache uv run pytest tests/unit/actions/test_claim_audit.py -k 'recovery_assurance_for_non_recovery_requirement or insufficient_assurance or prepared_claim_audit_binds' -q` → 4 passed, 17 deselected, 1 warning.
- `UV_CACHE_DIR=/private/tmp/tuntun-task7-recovery-uv-cache uv run pytest tests/integration/actions/test_action_repository.py -k 'recovery_assurance_for_pending_non_recovery_proposal or action_execution_claim_repository_authenticates_idempotent_claim' -q` → 2 passed, 30 deselected, 1 warning.
- `UV_CACHE_DIR=/private/tmp/tuntun-task7-recovery-uv-cache uv run ruff format ...` over all touched files → 14 files left unchanged.
- `UV_CACHE_DIR=/private/tmp/tuntun-task7-recovery-uv-cache uv run ruff check ...` over all touched files → All checks passed.

## Residuals / scope decisions

- No HTTP route was added; the existing architecture did not require one to make the service locally constructible.
- No migration was added; current schema supports recovery credentials, internal recovery challenges, wrapped grant bindings, and recovery audits.
- No Keychain, hardware, network/provider, cloud, signing, or real secret access was used.
- The broad Task1 identity services container was not expanded in this slice; `RecoveryService` is exported and constructible from existing UoW, clock, local authentication, local presence, and audit ports.
