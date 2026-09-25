# Profile-search review correction — source frozen, final gates running

2026-09-23. Narrow correction under root adjudication3e536b477eb3ee306f4bcc2e6cdcdae6e13dcba39ebff9fe02be9e3daf3f5e6c (read ab1d6c). No self-acceptance or full Phase1 claim. This report and the correction artifacts are separate from the immutable original implementation evidence.

## Scope, baseline, and frozen correction

Only the four reopened paths were edited:
- apps/core/src/tuntun_core/services/search/route_authorization.py
- apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py
- tests/integration/data_lifecycle/test_export_delete.py
- tests/integration/data_lifecycle/test_profile_search_integrity.py

Their exact original frozen files were copied via apply_patch into profile-search-review-fix-before/ and authenticated with cmp before edits (74248f). Before hashes:
```text
096c4507e0d30438038f593e4aa606b643300333dfe4f97d70e439f1fc9d4c73  apps/core/src/tuntun_core/services/search/route_authorization.py
cedf2a9cdeceba1f236a5004c915d651c9131d9f6ae0a49bd0c1b19cea540573  apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py
936b1352aea8411bc85372afd372b5dbed9de3950d702e87541756f5ccf3ff9a  tests/integration/data_lifecycle/test_export_delete.py
941093bbafcf87b7125e7c0f45568856728ef587d8d95f9673c7a61423025893  tests/integration/data_lifecycle/test_profile_search_integrity.py
```

Correction-only delta profile-search-review-fix.diff:
e986bfce2b44e6bb9e1182190e32ed548bead0a16fa106820bfad9dcc083d7b2.
Final full20 source manifest profile-search-review-fix-final20.sha256:
3be6621b625701ea020469991885cadded2c165e8232177e761626a8da3ce200.
Both hashes were recorded911cdb. No further source edits without coordinated reopen.

## What changed

The coordinator still invokes the authentic provider finalizer first. It catches only exact RuntimeError with the one exact argument provider_route_authority_metadata_corrupt, then invokes require_profile_search_graph_integrity_in_transaction in that same active UoW. This read-only helper delegates to the existing shared graph reader and permits healthy retained target routes. A demonstrated search fault raises the approved pending classification; if the graph is healthy, bare raise preserves the original exception unchanged. Different runtime errors, accounting/settlement failures, and quarantine remain separate. No finalizer or guard change, no nested UoW, no successful-finalization substitute.

The shared graph now also examines bound calls for every current canonical search route, independently of receipt/marker discovery. A surviving bound call requires its exact consume marker and exact call binding. This closes a reproduced unrelated-route blind spot when both marker and receipt were absent. Unconsumed routes with no call remain supported; terminal calls without any current route remain preserved accounting evidence, without inferred historical ownership.

## Real test setup and evidence

New full-service metadata cases use the existing authentic reserve/consume/signed provider finish/settlement/receipt chain, then bounded SQL fixture corruption. They cross target/unrelated ownership with cascade/non-cascade destruction. Covered shapes: malformed SQL-valid route JSON with full evidence or neither marker nor receipt; canonical route/call request mismatch with full evidence, no marker, or neither marker nor receipt; and a valid bound call lacking marker and receipt.

Every service failure requires exact ManagedBackupReconciliationPending and exact profile_search_receipt_integrity, retains an open job and the entire destruction-UoW snapshot (settings, profiles, owners, provider calls, reservations, ledger, outbox/effects/idempotency), and explicitly checks the accepted session clearing precommit.

The two negative controls use real non-search llm reservations from the same guard, a real persisted redaction receipt, canonical provider envelope, and ProviderCallRepository.begin. Corrupting that non-search envelope must retain exact RuntimeError(provider_route_authority_metadata_corrupt) while the valid target/unrelated search graph remains unchanged. No finalizer was replaced or mocked.

Two standalone SQL graph cases remove both marker and receipt with a valid versus mismatched current-route call binding. They use the existing scoped SQL no-DML trace and complete source snapshot assertions.

## TDD commands and outcomes

Initial full-service command:
```text
.venv/bin/python -m pytest tests/integration/data_lifecycle/test_export_delete.py -q -k 'metadata_failure_uses_pending_contract or diagnosis_preserves_real_non_search' --tb=short
```

34783 terminala2c4a3 exit1:24 failed,2 passed,100 deselected,one warning,22.75s. Eight malformed-route cases reproduced the actual generic RuntimeError. Twelve initial call-mismatch fixture mutations failed a real FK constraint during setup; these are NOT intended RED. Two target marker/receipt-absent cases raised the wrong PermissionError and two unrelated cases falsely completed. Both real non-search controls passed.

The fixture correction changes canonical route JSON's request_id, leaving FK-protected call rows/schema intact and preserving the intended binding mismatch. After adding the two standalone SQL cases:
```text
.venv/bin/python -m pytest tests/integration/data_lifecycle/test_export_delete.py tests/integration/data_lifecycle/test_profile_search_integrity.py -q -k 'metadata_failure_uses_pending_contract or diagnosis_preserves_real_non_search or bound_search_call_without_marker' --tb=line
```

15540 terminal2fc16a exit1:26 genuine behavioral failures,2 passing controls,116 deselected,2 warnings,23.11s. Twenty cases raised the actual generic RuntimeError from the frozen finalizer; two target missing-marker cases raised wrong PermissionError; two unrelated missing-marker cases and two standalone graph cases failed DID NOT RAISE. No remaining setup failures.

After the narrow production correction, the same command using --tb=short ran68444 terminal72e3d0 exit0:28 passed,116 deselected,2 warnings,24.50s.

## Static and affected verification

Ruff check and Ruff format --check on the four explicit reopened paths passed6206b0 (4 already formatted). Mypy:
```text
.venv/bin/mypy apps/core/src/tuntun_core/services/search/route_authorization.py apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py
```
58881 terminal5e3f0d exit0: no issues in2 source files; existing unused LocalAuthentication override note. One overlong test SQL literal was wrapped before freeze and the final affected run; no behavior changed during formatting.

Affected frozen-source command,98481 still running:
```text
.venv/bin/python -m pytest tests/unit/data_lifecycle/test_profile_deletion_source_integrity.py tests/integration/data_lifecycle/test_export_delete.py tests/integration/data_lifecycle/test_profile_search_integrity.py tests/integration/data_lifecycle/test_profile_search_transaction.py tests/integration/data_lifecycle/test_profile_search_pending_reconciliation.py tests/integration/data_lifecycle/test_delete_backup_no_resurrection.py tests/e2e/test_privacy_interrupt.py tests/security/test_deletion_completeness.py tests/integration/search/test_search_revocation_accounting.py tests/integration/search/test_search_revocation_successful_replay.py tests/integration/search/test_search_receipts.py tests/integration/search/test_search_revocation.py tests/integration/search/test_search_route_persistence.py tests/unit/privacy/test_route_receipts.py tests/integration/identity/test_subject_revocation_handlers.py tests/integration/identity/test_production_container_wiring.py tests/unit/budget/test_settlement.py tests/integration/budget/test_expiry_reconciliation.py -q -m 'not live_cloud and not reachy_hardware' --tb=short
```

This covers fresh/full-service, source-integrity, transaction, pending, exact fresh/adopted archive content, privacy/security deletion, ordinary search cleanup, authenticated revocation accounting and successful replay, identity composition, and settlement/reconciliation gates. Original614/108 pass results remain historical pre-correction evidence, not proof of this correction. No future Search Status, release-script, acceptance, or lifetime suite was collected.

## Holds and return

All source/artifact writes and before-copies used apply_patch; only existing .venv and synthetic scratch SQLCipher were used. Root and other workers remain source-only while98481 runs. No Git writes, external access, installed state, credentials/Keychain, listeners, provider/robot/native/commissioning work occurred. Frozen accounting dependencies and all original implementation artifacts remain untouched. Final terminal outcome, integrity recheck, and explicit runtime return will be appended after98481 terminates. Independent same-reviewer/root adjudication remains required.
