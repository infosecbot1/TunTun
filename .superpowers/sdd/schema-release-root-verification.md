# Release typing and Search Status schema — root verification

2026-09-23. Bounded source/offline evidence only. Full Phase1 remains ACTIVE.
Root retained sole Python/SQL throughout. All listed handles are TERMINAL.
No Git writes, installs, network, installed databases, real secrets/providers,
listeners, browser/native capture, VPN/Reachy or commissioning were used.
Only existing .venv and synthetic scratch encrypted databases were executed.

## Final combined verification

After exact reviewed source adoption and formatting, root started93499/ad55a7,
polled the same handle through258003/c8ac61, and observed terminald541cb:
EXIT0, **705 passed,1 warning in87.62s**.

Exact command:
```text
.venv/bin/python -m pytest tests/integration/search/test_search_status_schema.py tests/integration/storage/test_migrations.py tests/integration/storage/test_owner_approval_evidence_migration.py tests/unit/test_package_smoke.py tests/integration/deploy/test_core_macos_lifecycle.py::test_storage_migration_graph_accepts_packaged_current_authoritative_head tests/integration/deploy/test_core_macos_lifecycle.py::test_storage_migration_graph_rejects_non_linear_edge tests/integration/deploy/test_core_macos_lifecycle.py::test_storage_migration_graph_derives_newer_linear_authoritative_heads tests/integration/deploy/test_core_macos_lifecycle.py::test_clean_install_accepts_real_packaged_migration_graph_gate tests/integration/deploy/test_core_macos_lifecycle.py::test_upgrade_accepts_real_packaged_migration_graph_gate tests/acceptance/test_family_trial.py tests/acceptance/test_report_gate.py tests/acceptance/test_p1r0_approval.py tests/acceptance/test_release_action_approval.py tests/acceptance/test_release_ceremony_family_actions.py tests/unit/test_release_async.py tests/acceptance/test_release_async_callers.py tests/integration/storage/test_release_partial_runtime_lifetime.py tests/integration/storage/test_release_evidence_async_lifetime.py tests/integration/storage/test_release_receipt_async_lifetime.py -q -m 'not live_cloud and not reachy_hardware' --tb=short
```

The single warning is the existing LangChain pending-deprecation warning for
allowed_objects. It is neither suppressed nor represented as eliminated.
The 705 is one actual collected run, not addition of overlapping earlier runs.
Earlier root gates remain distinct: release189/0b2af4; schema/package/graph310/
d2539c; historical/current migrations206/27a903. All exit0, one warning each.

Final7 release and final8 schema/package hashes were captured2a6ad2/51d03d
before the combined run and independently rechecked identical afterward.
See release-script-typing-accepted.sha256 and search-status-schema-accepted.sha256.
Their acceptance scopes/limits are recorded in the two corresponding reports.

## Static checks and nonzero dependency gate

Release7 Ruff/check and format85509f exit0. Schema6 Python paths Ruff/check and
format3485b7 exit0. New migration strict mypy e39193 exit0, one source file;
existing unused platform-module configuration notes remain informational.
Root formatter changes to migration/schema test/package unit test have exact
captured before-images; e39193 compares full ASTs ignoring location fields:
all3 unchanged. Their complete format diff is08a64677. Root earlier release
format diff71673e58 was separately source-reviewed as semantics-neutral.
Scoped Git diff --check8196d0 passed; index stayed empty, HEADf779ee8 unchanged.

Source-aware script gate is explicitly NONZERO: root92575/665499 exit1:
1 error in1file,11requested, scripts/run_acceptance.py:16 missing jsonschema
stubs [import-untyped]. Original18 local source errors are absent. No dependency
install, ignore, stub, py.typed or checker-config workaround was added.

Exact command:
```text
.venv/bin/mypy apps/core/src/tuntun_core/services/budget/guard.py apps/core/src/tuntun_core/services/budget/reconciler.py apps/core/src/tuntun_core/adapters/sqlcipher/identity_repositories.py apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/services/identity/subject_revocation_handlers.py scripts/record_family_stage.py scripts/run_acceptance.py scripts/release_ceremony_composition.py scripts/approve_family_review.py scripts/approve_p1r0.py scripts/security_gate.py
```

The earlier bare5script command failed46errors7bfdc8 because editable workspace
sources were treated as installed untyped packages when core source paths were
omitted. Its failure remains disclosed, not relabeled green. Source-aware context
matches the original417b6d baseline and source-root checking used by Makefile;
the held jsonschema error is not waived by that command correction.

## Genuine failure history

Release original40155/b3f3f8:13fail176pass. Old historically partial identity
SQLite fixture lacked approval_evidence_format. Full-head SQLCipher test fixture
replacement v1 yielded39pass1fail70159/6dae0e: helper-generated latency section
still used plainSQLite. V2 maps all3 release sections to the same encrypted
scratch database; existing authorization/negative/async/cleanup checks retained.

Schema test applied first from552e677a with sole accepted _HEAD rename.
89972/f090d6 exit1 at set(_TABLES)<=names: exactly4 absent status tables, after
real SQLCipher predecessor/backup harness worked. Not a setup/import failure.
Package/deploy tests applied before source wiring:25361/662f19 exit1,2fail:
missing0022 force-include KeyError and real graph0022 vs expected0023 assertion.
No future repository persistence test was collected while imports are absent.

## Explicit incomplete delivery gates

Existing .venv has no hatchling: e39193 importlib.util.find_spec returnedFalse.
No wheel was built, installed or claimed verified. Source-wiring smoke assertions
and real source-tree migration tests do not substitute for a built-wheel test.
The existing Makefile recipe was edited, NOT run; it includes held install steps.
jsonschema dependency resolution, built-wheel proof, full SearchStatus repository/
installation/producer/recovery/consumer integration, GateB audit policy, remaining
Phase1 integrations, installed/home commissioning and timed qualification remain.
