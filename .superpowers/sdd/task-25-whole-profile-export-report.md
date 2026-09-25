# Task 25 Whole-Profile Export Report

## September 20 verified recovery result

Recovered the retained implementation and completed defensive review repairs. Changes
remain unstaged and uncommitted, as required by the brief.

- Retained the exact verified child-consent receipt across detached policy calls and
  compared its complete durable evidence, guardian identity/generation and fresh expiry
  in the SQL body/authorization gate.
- Replaced the final per-record await loop with one batch SQL snapshot that checks all
  selected records and profile/owner authority after policy awaits. Pinned initial owner
  generation to reject a same-owner authority change during export.
- Corrected consent counts to latest-per-purpose current receipts, including renewal,
  revocation, expiry and future-dated latest-receipt cases.
- Added the supported `private_beta_child_trial` purpose to the closed document schema.
- All nine detailed source lists fetch cap+1 and fail with a content-free overflow error
  before private decryption or archive writing. Bounds remain 16/32/64 as specified.
- Documented scope, local-key-only delivery, redactions and limits in
  `docs/privacy/data-lifecycle.md`.

New red/green evidence: all nine authority regressions failed before the repair and pass
afterward; four consent-history regressions failed then passed; the child-trial purpose
failed before its allowlist correction and all nine canonical purposes pass; each of the
three representative 16/32/64 source overflow cases failed before cap+1 checks and all
six exact-cap/cap+1 cases pass. Overflow cases assert no display/persona decryption,
memory-body query, archive creation or published result.

Final root verification on the combined repaired tree:

```sh
.venv/bin/python -m pytest tests/unit/data_lifecycle tests/unit/identity/test_profiles.py tests/integration/data_lifecycle tests/integration/memory/test_sql_memory.py tests/security/test_deletion_completeness.py tests/security/test_backup_encryption.py tests/contract/test_dependency_direction.py -q --tb=short
```

Result: **423 passed, 5 warnings in 588.04 seconds**. Warnings were the existing LangGraph
deprecation and multiprocessing-fork deprecations in four crash-recovery tests. Ruff
check/format passed all 11 changed Python files; strict mypy passed all five changed
production modules; compilation and `git diff --check` passed. Independent final review
reported no remaining P0–P2 findings in these repairs.

The new test files are `test_profile_export_authority_gate.py` and
`test_profile_export_source_bounds.py` under `tests/integration/data_lifecycle/`, alongside
the previously untracked `tests/unit/data_lifecycle/test_profile_export_document.py`.
Existing export/delete, SQL-memory, and profile-crypto tests remain in the verified set.

This proves the offline backend slice, not full Task 25 or Phase 1 completion. Production
profile CLI/API and passkey-preparation composition, external data-only recipients,
recovery/identity integration, physical Keychain/Reachy drills and release evidence remain.

## Progress Checkpoint

- Read the task brief and authoritative Task 25 / C08 plan slices.
- Preserved the existing red unit test in `tests/unit/identity/test_profiles.py` for `ProfileCrypto.open_display_label`.
- Red evidence from parent/root: focused test failed on missing `ProfileCrypto.open_display_label` with `AttributeError`.
- Green evidence: `UV_CACHE_DIR=/private/tmp/uv-cache-task25 uv run pytest tests/unit/identity/test_profiles.py::test_profile_crypto_opens_display_label_with_distinct_context_binding -q` passed, 1 test / 1 warning.
- Added a new integration red test expectation for `tuntun.profile-export.v1`, closed nested sections, and the `owner_export_copy_not_revocable` warning.
- Red evidence: `UV_CACHE_DIR=/private/tmp/uv-cache-task25 uv run pytest tests/integration/data_lifecycle/test_export_delete.py::test_profile_export_publishes_one_no_store_ttbk_without_secret_plaintext -q` failed at the metadata-only `_profile_export_document` validator with `profile_export_document_unapproved_field`, as expected.
- Green evidence: the same focused whole-profile TTBK test now passes after replacing the flat metadata validator with a closed nested projection and adding safe result warning metadata.
- Schema audit correction applied in the test/service shape: top-level `schema_version`, `exported_at`, `profile`, `persona`, `consents`, `memories`; operational summaries and the non-revocable-copy warning are nested under `profile.account_state`.
- SQL source red evidence: `UV_CACHE_DIR=/private/tmp/uv-cache-task25 uv run pytest tests/integration/data_lifecycle/test_export_delete.py::test_profile_export_coordinator_replay_recovers_sql_result_after_restart -q` failed on the old flat SQL profile export document with `profile_export_document_unapproved_field`.
- SQL source green evidence: the same SQL-backed coordinator test now passes after `SqlProfileExportSource` emits the nested document and the production lifecycle provider injects Task1 profile crypto.
- Authorized memory body red evidence: `UV_CACHE_DIR=/private/tmp/uv-cache-task25 uv run pytest tests/integration/data_lifecycle/test_export_delete.py::test_sql_profile_export_ttbk_includes_authorized_memory_body -q` failed because `SqlProfileExportSource` had no `memory_queries` injection/path.
- Authorized memory body green evidence: the same SQLCipher-backed TTBK test now passes with a real inserted memory record; the exported encrypted document contains the inserted `memory_id` and authorized body from `LocalMemoryQueryService.query_for_profile_export`.
- Cross-adult privacy red evidence: `UV_CACHE_DIR=/private/tmp/uv-cache-task25 uv run pytest tests/integration/data_lifecycle/test_export_delete.py::test_sql_profile_export_omits_unauthorized_memory_body_before_deserialize -q` failed while inaccessible private memory still emitted per-record redacted metadata.
- Cross-adult privacy green evidence: focused profile export tests now pass with inaccessible adult-private rows represented only as `redacted_record_count`, while the private memory ID/body sentinel is absent from the decrypted export and archive payload.
- Consent receipt history red evidence: `UV_CACHE_DIR=/private/tmp/uv-cache-task25 uv run pytest tests/integration/data_lifecycle/test_export_delete.py::test_sql_profile_export_ttbk_includes_authorized_memory_body -q` failed because `consents.receipts` was empty after inserting a safe consent receipt.
- Consent receipt history green evidence: the same SQLCipher-backed TTBK test now passes with the bounded receipt DTO (`receipt_id`, actor/guardian fields, purpose, granted, policy/disclosure versions, created/expires) and without HMAC/commitment key fields.
- Fail-closed SQL composition red evidence: `UV_CACHE_DIR=/private/tmp/uv-cache-task25 uv run pytest tests/integration/data_lifecycle/test_export_delete.py::test_sql_profile_export_source_requires_memory_queries_and_clock -q` failed because `SqlProfileExportSource(memory_queries=None, clock=...)` did not raise.
- Fail-closed SQL composition green evidence: `UV_CACHE_DIR=/private/tmp/uv-cache-task25 uv run pytest tests/integration/data_lifecycle/test_export_delete.py::test_sql_profile_export_source_requires_memory_queries_and_clock tests/integration/data_lifecycle/test_export_delete.py::test_sql_profile_export_ttbk_includes_authorized_memory_body -q` passed after requiring the canonical memory query service and an explicit clock; active consent expiry now uses the export timestamp instead of the action grant timestamp.
- Metadata fidelity red evidence: the extended `test_sql_profile_export_ttbk_includes_authorized_memory_body` failed with `KeyError: 'enrollment_sessions'` after adding real SQL enrollment, biometric, credential, challenge, admin-session, timer, and memory-proposal rows plus forbidden sentinel values.
- Metadata fidelity green evidence: `UV_CACHE_DIR=/private/tmp/uv-cache-task25 uv run pytest tests/integration/data_lifecycle/test_export_delete.py::test_sql_profile_export_ttbk_includes_authorized_memory_body -q` now passes. The decrypted TTBK document includes bounded safe metadata arrays and closed unavailable/count summaries while excluding biometric material, credential/challenge secrets, timer label commitments, and proposal content.
- Child/guardian memory red evidence: `UV_CACHE_DIR=/private/tmp/uv-cache-task25 uv run pytest tests/integration/data_lifecycle/test_export_delete.py::test_sql_profile_export_child_memory_requires_current_guardian_consent -q` failed because absent child durable-memory consent raised out of profile export instead of producing content-free redaction.
- Child/guardian memory green evidence: the same test now passes; absent consent yields no memory records plus `redacted_record_count=1`, while current guardian consent allows the `guardian_child` body through the canonical query path.
- Focused profile-export cluster evidence: `UV_CACHE_DIR=/private/tmp/uv-cache-task25 uv run pytest tests/unit/data_lifecycle/test_profile_export_document.py tests/integration/data_lifecycle/test_export_delete.py -k 'profile_export' -q` passed: 36 passed, 36 deselected, 1 unrelated LangGraph warning.

## Changed So Far

- `apps/core/src/tuntun_core/adapters/sqlcipher/profile_crypto.py`
- `apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py`
- `apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py`
- `apps/core/src/tuntun_core/bootstrap/action_memory.py`
- `apps/core/src/tuntun_core/services/data_lifecycle/export.py`
- `tests/integration/data_lifecycle/test_export_delete.py`
- `tests/unit/data_lifecycle/test_profile_export_document.py` (root-added adversarial validator suite; left unstaged)
- `.superpowers/sdd/task-25-whole-profile-export-report.md`

## Final Verification Evidence

- `UV_CACHE_DIR=/private/tmp/uv-cache-task25 uv run pytest tests/unit/data_lifecycle/test_profile_export_document.py tests/integration/data_lifecycle/test_export_delete.py -k 'profile_export' -q` -> 36 passed, 36 deselected, 1 unrelated LangGraph warning.
- `UV_CACHE_DIR=/private/tmp/uv-cache-task25 uv run pytest tests/unit/identity/test_profiles.py -q` -> 61 passed, 1 unrelated LangGraph warning.
- `UV_CACHE_DIR=/private/tmp/uv-cache-task25 uv run pytest tests/unit/data_lifecycle/test_retention.py tests/integration/data_lifecycle/test_export_delete.py tests/security/test_deletion_completeness.py -q` -> 70 passed, 1 unrelated LangGraph warning.
- `UV_CACHE_DIR=/private/tmp/uv-cache-task25 uv run ruff check apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py apps/core/src/tuntun_core/adapters/sqlcipher/profile_crypto.py apps/core/src/tuntun_core/bootstrap/action_memory.py apps/core/src/tuntun_core/services/data_lifecycle/export.py tests/integration/data_lifecycle/test_export_delete.py tests/unit/data_lifecycle/test_profile_export_document.py tests/unit/identity/test_profiles.py` -> All checks passed.
- `UV_CACHE_DIR=/private/tmp/uv-cache-task25 uv run mypy apps/core/src/tuntun_core/adapters/sqlcipher/profile_crypto.py apps/core/src/tuntun_core/services/data_lifecycle/export.py apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py apps/core/src/tuntun_core/bootstrap/action_memory.py` -> Success, no issues in 5 source files.
- `UV_CACHE_DIR=/private/tmp/uv-cache-task25 uv run python -m py_compile apps/core/src/tuntun_core/adapters/sqlcipher/profile_crypto.py apps/core/src/tuntun_core/services/data_lifecycle/export.py apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py apps/core/src/tuntun_core/bootstrap/action_memory.py` -> exit 0.
- `git diff --check` -> exit 0.

## Schema and Redaction Decisions

- The profile export document is closed to `schema_version`, `exported_at`, `profile`, `persona`, `consents`, and `memories`, with the four existing manifest sections preserved.
- `profile.account_state` carries bounded, content-minimized operational metadata arrays for enrollment sessions, biometric templates, credentials, authentication challenges, admin sessions, and timers, plus count-only unavailable summaries for provider/audit/backup links.
- `memories` carries authorized records, safe proposal lifecycle metadata without proposal content, aggregate `redacted_record_count`, and count-only unavailable summaries for revisions and embeddings.
- Cross-adult private inaccessible memories emit no per-record ID/kind/audience/sensitivity metadata; only the aggregate redacted count is exposed.
- Child guardian memory export uses the canonical memory query/consent path. Missing child durable-memory consent results in content-free aggregate redaction; current consent allows guardian-child bodies.
- The non-revocable owner-export warning is explicit and closed as `owner_export_copy_not_revocable` with text `Owner-exported profile copies cannot be remotely revoked.`

## Residual Gaps / Notes

- This remains the offline backend slice only: no CLI/API/UI/fresh-Mac recipient work, no Keychain/hardware/network/provider/GitHub/signing-key work.
- Closed unavailable/count summaries are used where this slice does not safely link durable revisions, embeddings, provider, audit, or managed-backup records.
- Changes are intentionally unstaged and uncommitted.

## Post-Review P1 Revalidation Update

### Changed Files

- `apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py`
- `apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py`
- `tests/integration/data_lifecycle/test_export_delete.py`
- `tests/integration/memory/test_sql_memory.py`

No CLI files were touched in this update.

### Red Evidence

- `UV_CACHE_DIR=/private/tmp/tuntun-uv-cache uv run pytest tests/integration/data_lifecycle/test_export_delete.py::test_sql_profile_export_revalidates_owner_authority_before_display_decrypt tests/integration/data_lifecycle/test_export_delete.py::test_sql_profile_export_redacts_authorized_schema_invalid_memory_body tests/integration/data_lifecycle/test_export_delete.py::test_sql_profile_export_final_body_revalidation_rechecks_child_consent tests/integration/data_lifecycle/test_export_delete.py::test_profile_export_memory_body_authorization_uses_detached_child_consent -q`
  - Failed as expected before the fix:
    - display label decrypt ran after owner authority drift;
    - schema-invalid but JSON-valid memory content raised `ValidationError`;
    - child consent revoked after first body authorization still emitted the body;
    - profile-export child consent path still awaited the active memory SQL UOW.

### Green / Verification Evidence

- `UV_CACHE_DIR=/private/tmp/tuntun-uv-cache uv run pytest tests/integration/data_lifecycle/test_export_delete.py::test_sql_profile_export_revalidates_owner_authority_before_display_decrypt tests/integration/data_lifecycle/test_export_delete.py::test_sql_profile_export_redacts_authorized_schema_invalid_memory_body tests/integration/data_lifecycle/test_export_delete.py::test_sql_profile_export_final_body_revalidation_rechecks_child_consent tests/integration/data_lifecycle/test_export_delete.py::test_profile_export_memory_body_authorization_uses_detached_child_consent -q` -> 4 passed, 1 unrelated LangGraph warning.
- `UV_CACHE_DIR=/private/tmp/tuntun-uv-cache uv run pytest tests/integration/data_lifecycle/test_export_delete.py -q` -> 71 passed, 1 unrelated LangGraph warning.
- `UV_CACHE_DIR=/private/tmp/tuntun-uv-cache uv run pytest tests/integration/memory/test_sql_memory.py -q` -> 33 passed, 1 unrelated LangGraph warning.
- `UV_CACHE_DIR=/private/tmp/tuntun-uv-cache uv run pytest tests/unit/data_lifecycle/test_profile_export_document.py tests/integration/data_lifecycle/test_export_delete.py -k 'profile_export or memory_export_requires_guardian' tests/integration/memory/test_sql_memory.py -q` -> 56 passed, 68 deselected, 1 unrelated LangGraph warning.
- `UV_CACHE_DIR=/private/tmp/tuntun-uv-cache uv run ruff check apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py tests/integration/data_lifecycle/test_export_delete.py tests/integration/memory/test_sql_memory.py` -> All checks passed.
- `UV_CACHE_DIR=/private/tmp/tuntun-uv-cache uv run ruff format --check apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py tests/integration/data_lifecycle/test_export_delete.py tests/integration/memory/test_sql_memory.py` -> 4 files already formatted.
- `UV_CACHE_DIR=/private/tmp/tuntun-uv-cache uv run mypy --strict apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py` -> Success, no issues in 2 source files.
- `UV_CACHE_DIR=/private/tmp/tuntun-uv-cache uv run python -m compileall -q apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py` -> exit 0.
- `git diff --check` -> exit 0.

### Security Decisions

- `LocalMemoryQueryService.query_for_profile_export`, `_read_profile_export_record_body`, and `authorize_record_body` now split memory authorization into short SQL metadata/revalidation UOWs, roll back before awaiting child consent, then reopen a short UOW for exact row revalidation/body read.
- Child durable-memory consent for these profile-export/body paths is obtained through detached consent APIs (`require_current_hmac_valid` or `require_current`), so the memory SQL transaction is not held open across the consent await.
- Authorized-but-schema-invalid memory bodies are redacted by returning `None` from the body read after exact metadata revalidation; unauthorized bodies still are not parsed.
- `SqlProfileExportSource` revalidates profile version/active state/current owner authority before display/persona decryption, again before memory body reads, and again before final body publication.
- Body-bearing memory records are reauthorized immediately before document return using exact record id/version/kind/audience/sensitivity/valid_until plus current actor/target/child-consent policy. Drift after the earlier successful authorization now increments `redacted_record_count` and omits the body.

### Residual Risk

- Verification stayed focused on Task 25 profile-export/memory paths and static checks for the touched production files; broader unrelated dirty files in the worktree were not modified or exhaustively reverified in this post-review update.
