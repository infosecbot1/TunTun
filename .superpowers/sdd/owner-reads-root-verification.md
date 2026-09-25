# Owner identity reads — root final verification

2026-09-20. Internal four-source read slice. Full Phase1 remains incomplete. Existing .venv and synthetic temporary databases only; no network, real secrets/data/providers/Keychain/hardware/listener or git writes.

## Fresh combined regression

```sh
.venv/bin/python -m pytest -q tests/unit/api/test_owner_profile_cursor.py tests/unit/api/test_owner_read_composition.py tests/unit/api/test_owner_profile_composition.py tests/unit/api/test_profile_action_mapper.py tests/contract/test_owner_profile_read_label_fidelity.py tests/contract/test_owner_profile_consent_dtos.py tests/contract/test_owner_api_contract.py tests/contract/test_owner_api_openapi.py tests/contract/test_dependency_direction.py tests/integration/storage/test_owner_metadata_views.py tests/integration/storage/test_owner_read_runtime.py tests/integration/storage/test_owner_profile_mutations.py tests/integration/storage/test_owner_profile_results.py tests/integration/storage/test_profile_persona_version_coherence.py tests/integration/storage/test_production_owner_passkeys.py tests/integration/api/test_owner_app_composition.py tests/integration/api/test_owner_profile_routes.py tests/integration/storage/test_async_transactions.py::test_supported_composites_are_rebuilt_with_owned_mutable_members tests/integration/storage/test_async_transactions.py::test_record_source_retention_dedupes_across_calls_and_fails_closed_at_bound tests/integration/storage/test_async_transactions.py::test_clean_exported_enum_preserves_singleton_identity
```

Terminal exit0: **510 passed,1 inherited LangChainPendingDeprecationWarning in291.07s (0:04:51)**. No failures or skips. The warning is existing langgraph.checkpoint.base allowed_objects future-default noise; no suppression or dependency change. Session6388 terminally completed.

Root started at all12 recorded hashes while Task3 final report was finishing. That report confirmed the same hashes; all12 hashes after terminal test exit remain byte-identical to test start. This run therefore verifies the final frozen implementation/tests.

## Fresh static gates

All12 owned Python source/test files: Ruff check passed; format --check12 already formatted; compileall -q exit0. Strict mypy --strict --follow-imports=silent with MYPYPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/testing/src:packages/privacy_atomic/src succeeded on all7 owned production modules. Only preexisting unused LocalAuthentication configuration note. Mypy session82162 terminal exit0. Whole dirty-worktree git diff --check exit0.

## Preservation

127 pre-task dirty/untracked hashes:124 byte-identical; only the3 authorized existing overlaps differ:

- apps/core/src/tuntun_core/bootstrap/owner_mutations.py
- apps/core/src/tuntun_core/services/auth/owner_passkeys.py
- apps/core/src/tuntun_core/api/profile_consent_dtos.py

Current138 dirty/untracked paths:127 prior plus9 new Python files and2 design/plan documents, all expected. Exact-backup review packages isolate these edits from prior dirty work. HEAD remains f779ee813929fdcf142d4adc681d2704c83f3a09; git diff --cached --quiet exit0. No staging/commit/merge/push/reset/clean.

## Task-gate and cross-task closure

All4 independent task reviews are Spec Compliant / Quality Approved. Root read all reports/source changes. Task2 cross-task caveats resolve through Task1 crypto review/tests, Task3 exact-source/auth/HTTP final-authority-gate review/tests, Task4 strict Python/JSON/nested exact-label review/tests, and this combined run. Task3 reader/Unicode caveats resolve through Task2/4 and real-source tests. Installed acceptance remains explicitly outside this slice.

Known nonblocking findings: inherited warning/mypy note and optional explicit postapproval subject-reminder transition toNULL regression. Existing state-matrix tests already change that reminder to an arbitrary value; real-service later approvals preserve earlier schedules; SQL never selects the subject reminder. Final integrated review separately adjudicates these.

## Frozen hashes

```text
ab0aada3b6111005e610c5ceafd3dc7da4154083bde03579cc2186b6d46edffb  apps/core/src/tuntun_core/adapters/sqlcipher/owner_profile_cursor.py
bba9a3b247e777e6c4ded5fd7c4f4fb3eada5508de727d7812369b5e7a357c09  tests/unit/api/test_owner_profile_cursor.py
d5b51576b3aad44e3e1873ba0b63eb3d15d6299463564ee185e6f0d0ac9af300  apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_views.py
f2be8f44f2c4324c21a872997cfbebd2bc8bcde4e6e030730386b3cb47eb757f  apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_snapshots.py
9a86f611db2cfebaf027e69d223b75c08976948ef64c525434fe18e1c8dcccdb  tests/integration/storage/test_owner_metadata_views.py
6c7439913c0b77949d2036ac13574bb37008e7a70f92df089bcb87b7354d3349  apps/core/src/tuntun_core/bootstrap/owner_read_views.py
d6f874f6dc166d66cf5b8f44184230bf93b92eb2fb7e515006da152940b51198  apps/core/src/tuntun_core/bootstrap/owner_mutations.py
cd25aab4bcf39c3e1ffdc5892fd5f4f64316d01e2dae41f63403639923742a8b  apps/core/src/tuntun_core/services/auth/owner_passkeys.py
e33736d4f0ef503190e01e253429bbc930344012cebd7226dd371aac85662257  tests/unit/api/test_owner_read_composition.py
164fd778cdfb1df735c377be8e1e56b14e3914e386214df95ef7d6de0e96d01d  tests/integration/storage/test_owner_read_runtime.py
ac733db51bd2ece2fe4032102bba6e6319135f07c73f3e915c530c5a87e7eb69  apps/core/src/tuntun_core/api/profile_consent_dtos.py
8a1c75bdd743358569a3a512a2fb2b27517e0947fef645725aaa0a2ff7c8e5e7  tests/contract/test_owner_profile_read_label_fidelity.py
```

## Scope limits

Four concrete internal sources (passkeys,profile detail,profile list,enrollment detail);15 explicitly unavailable sources. Inactive/revoked visibility unanswered/unavailable; child365-day schedule conflict explicitly unavailable. No historical ciphertext-version guessing, real passkey ceremony, installed owner console, allGroup1 policy completion, wholePhase1 completion or release claim.
