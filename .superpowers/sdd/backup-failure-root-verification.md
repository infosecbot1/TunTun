# Backup failure persistence — root final evidence

## Baseline and diagnosis

- Linked worktree feat/live-cloud-production-composition, HEAD f779ee813929fdcf142d4adc681d2704c83f3a09, empty index.164 dirty source paths frozen in backup-failure-baseline.sha256. Exact overlap copies: backup-failure-sql-before.py, backup-failure-migrations-tests-before.py and backup-failure-before/ relative tree for Task4.
- Read-only probe used real QualifiedSQLCipherConnection, private synthetic keys and Alembic0016. Initial mark_failed fails CHECK (SQLCipher19) and leaves creating/unavailable. Complete and owned-restore mark_failed return rejected CursorResult and rollback. Real BackupService snapshot exception is masked by storage failure. No probe source changes; private temp fixture removed.
- Root baseline command `.venv/bin/python -m pytest -q tests/integration/data_lifecycle/test_backup_restore.py tests/integration/data_lifecycle/test_delete_backup_no_resurrection.py`:26 passed,5 warnings,7.74s,exit0. One inherited LangChain warning; four synthetic fault cases used test-local multiprocessing forks and emitted inherited multi-threaded fork deprecations. Future selections exclude those and post-deletion begin-create crash case; no real systems were involved. This baseline predates changes, not final verification.

## Root integrated verification

Primary command (after Tasks1–3 final changes):

```text
.venv/bin/python -m pytest -q tests/integration/storage/test_failed_backup_creation_migration.py tests/integration/storage/test_migrations.py tests/integration/storage/test_async_transactions.py tests/integration/storage/test_transactions.py tests/unit/data_lifecycle/test_failed_backup_creation.py tests/integration/data_lifecycle/test_backup_failure_persistence.py tests/integration/data_lifecycle/test_backup_restore.py tests/integration/data_lifecycle/test_delete_backup_no_resurrection.py tests/unit/data_lifecycle/test_backup_format.py tests/unit/data_lifecycle/test_retention.py tests/unit/test_backup_cli.py tests/security/test_backup_encryption.py tests/property/test_backup_parser_fuzz.py -k 'not process_kill_boundaries and not after_begin_create_crash'
```

Result:409 passed,5 explicitly excluded synthetic fork cases,1 inherited LangChain pending-deprecation warning,50.65s,exit0. Selected files were checked for external-process/network/listener calls before execution; the known five deletion cases are excluded.

First-home regression against the new migration head plus package-smoke metadata:

```text
.venv/bin/python -m pytest -q tests/integration/test_installed_guest_ptt_offline.py tests/unit/test_package_smoke.py
```

Result:8 passed,1 inherited warning,4.39s,exit0. Together the two selections contain417 distinct passing tests. This reruns the real offline installed conversation; it is still not physical/actual-installed readiness or an actual wheel build.

Strict mypy with MYPYPATH and `--strict --follow-imports=silent` passed all3 changed production/migration modules. Only inherited unused LocalAuthentication override note. Root initially found formatter-only drift in2 new Task1 files; formatted them, reran20 migration/domain tests successfully, and reviewer approved semantic-identicalv2.

Final root compatibility command:

```text
.venv/bin/python -m pytest -q tests/integration/deploy/test_core_macos_lifecycle.py::test_storage_migration_graph_accepts_packaged_current_authoritative_head tests/security/test_identity_negative_reachability.py::test_head_migrated_sqlcipher_schema_excludes_unknown_candidates tests/integration/storage/test_durable_face_liveness.py tests/integration/storage/test_owner_action_sessions.py tests/integration/storage/test_enrolled_face_templates.py tests/integration/storage/test_child_trial_consent.py
```

Result:93 passed,1 inherited warning,39.20s,exit0. Across the three final non-overlapping root selections:510 distinct tests passed;5 synthetic-fork tests deliberately excluded in primary selection. No test failures or skips. The same inherited LangChain warning appears once per invocation, not three distinct defects.

Final Ruff check and format check pass all15 changed Python source/test/migration files. Git diff whitespace check passes. All17 changed source/build/test files match backup-failure-final.sha256.152/164 prior dirty paths are byte-identical; the12 authorized overlaps contain only exact incremental repair/packaging/head-fixture changes (reviewed against captured copies). Seven newly dirty paths produce171 expected dirty paths; no unexpected/missing paths. HEAD f779ee813929fdcf142d4adc681d2704c83f3a09 and empty index unchanged.

All4 independent task reviews Approved, no findings. Fresh final integrated review backup_failure_final_review Approved, no actionable findings; independently matched17 hashes/HEAD/index and checked Alembic transaction ownership, complete-only SQL mutations/replay, deletion recovery exception, CLI serialization/list consumers. Review report: backup-failure-final-integration-review.md.

## Implementation boundaries

Task1 migration/schema;Task2 domain/errors;Task3 catalog/deletion;Task4 package metadata/head fixtures are accepted as a bounded offline slice. Owner backup HTTP/list/browser source remains deferred; see backup-owner-contract-audit.md. No installation, wheel-build recipe, hardware, keys or actual provider checks are claimed. No old stuck-row automatic repair or repeated-cancellation durability claim. Full goal remains active and incomplete.
