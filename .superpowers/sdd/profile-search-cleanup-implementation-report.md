# Profile search cleanup implementation — author verification complete

2026-09-23. Bounded SOURCE/OFFLINE implementation only. Source inventory is frozen for root review; all runtime gates are terminal and the sole Python/SQL lane is explicitly returned to root. This is not self-acceptance, full Phase 1, installed-state, or commissioning approval.

## Authority and preserved baseline

Released brief SHA-256 9d38ad1147d9cb73cf6c53b25cf82f7ac7f10851f9cb312076f53cc194502247 was read first. Tasks 2/3 and the explicit interface gap were read, together with the composition preflight and TDD/verification skills.
Accounting acceptance is 0e34ab0a327c50a0d2b47ab5b60a27fd30934c684bac43c79dd22d7c1da5aeb3; accepted dependency manifest is 489afcbbb2a41458a130538ae038de7768f018c4076f0b250c837d602adafeec. The frozen guard/reconciler/identity/handler/identity-support hashes matched the released brief (acf24f). No frozen accounting dependency was edited.

All 19 originally transferred source/test files were copied using apply_patch into profile-search-cleanup-before/ and authenticated using cmp before the first edit. The separately transferred pending module f1d1076582094217557ff655904fa010d3293898d8cc9f52442b8decdaf2cb7a was likewise preserved and compared before use (ac3134). The before tree is immutable; no Git-index baseline reconstruction was used.

Exact dirty-before patch: profile-search-cleanup-review.diff, SHA e66193574d9dbee327b624d086984c907a6484499fa0f79ad2366c8d7fe805c5.
Current 20-file source inventory: profile-search-cleanup-current.sha256, SHA a72f491f5a0dc5aa14f601de8be3ac2833099c8d1c85533fb40063214e9d900c. Some transferred prepared modules are unchanged; the manifest includes them for verification.

## Implemented behavior and composition

- Public canonical receipt key/parser delegate to the existing validation.
- Required exact BudgetGuard dependency is checked against the destroyer's factory and clock. Production passes core.budget_guard; builders and test callers pass their existing guard. Three closure scenarios now return the original guard; the bare-factory tombstone case creates its real guard before the first UoW.
- All four active/revoked, cascade/non-cascade branches coordinate authentic provider finalization, exact source destruction, and global graph validation within the same UoW. Accounting quarantine unwinds destruction before the authentic guard persists its freeze.
- The profile-only helper validates receipt ownership independently of consume markers, validates exact marker/call bindings independently of receipts, fences every exact DELETE, and returns sorted route IDs. It preserves terminal call/reservation/ledger and audit evidence. Ordinary cleanup is unchanged.
- SqlProfileDeletionSourceIntegrity opens one separate read UoW and always explicitly rolls back. It shares the synchronous validator with destruction. ProfileDeletionService requires this port and calls it first for pending reconciliation, before sessions/action results/backups/WAL/archive/completion.
- Full service tests exercise answered/rejected completion and authenticated replay in cascade and non-cascade paths, real audit receipt+sealed-segment preservation, consumed proven-unsent ordering, both in-flight transport phases and later worker drain, exact route/receipt/marker DELETE misses, ledger insertion/terminal verification/settlement failures, and active unassignable graph rollback.
- Prepared archive cases verify exact target keys absent and exact accounting rows preserved in verified fresh/adopted archives. Pending module exercises actual SQL jobs with actual source integrity before downstream effects. No history inference, migration, expiry purge, or backup production change was introduced.

Session revocation intentionally commits before destruction. Full-service failure tests explicitly preserve this accepted boundary while asserting the complete destruction-UoW snapshot (profile/job/source/accounting) remains unchanged. They do not claim session clearing rolls back.

## Actual RED, setup failures, and focused GREEN

All commands use existing .venv/bin/python, synthetic scratch SQLCipher, and no network/install/browser/listener/native/Keychain/robot access. Runtime remained solely owned here; no child runtime or delegation occurred.

Initial command:
```text
.venv/bin/python -m pytest tests/unit/data_lifecycle/test_profile_deletion_source_integrity.py tests/integration/data_lifecycle/test_profile_search_integrity.py tests/integration/data_lifecycle/test_profile_search_transaction.py -q -m 'not live_cloud and not reachy_hardware' --tb=short
```
Session11973 terminal24fd9a exit1: 27 failed, 8 passed, 2 warnings. Minimal required interfaces were present. Eight service failures proved missing first integrity invocation; six transaction failures proved retained settled sources, absent in-flight ledger and absent ledger-error rollback. Twelve graph failures initially hit the no-query stub's read-trace assertion. One prepared malformed-JSON fixture failed during setup due SQL json_valid constraint, not intended behavior.

The malformed fixture now uses '{}' (valid JSON, invalid receipt schema), with assertions unchanged. After giving the graph stub an observed SELECT/rollback, session36304 terminal94ef18 exit1: 11 intended graph failures (DID NOT RAISE), 5 passed, 2 warnings. This separates intended RED from setup/trace failures.

An intermediate eager import of the lifecycle exception created an import cycle (38175, exit1); moving the narrow exception import into the profile-only helper resolved it. Session48283 terminalfbc0f8 exit0: 35 passed, 2 warnings, same three-module command.

Wider lifecycle/archives/e2e/security/composition:
```text
.venv/bin/python -m pytest tests/integration/data_lifecycle/test_export_delete.py tests/integration/data_lifecycle/test_delete_backup_no_resurrection.py tests/e2e/test_privacy_interrupt.py tests/security/test_deletion_completeness.py tests/integration/identity/test_production_container_wiring.py -q -m 'not live_cloud and not reachy_hardware' --tb=short
```
10970 terminal979715 exit1: 147 passed, 2 test-adaptation unpack failures, 5 warnings. Both missing guard handoff unpacks were corrected without changing assertions. All archive cases passed, including the four process-kill boundaries and adopted archive.

Additional service cases command:
```text
.venv/bin/python -m pytest tests/integration/data_lifecycle/test_export_delete.py -q -k 'authentic_search or profile_search or damaged_selected_request or cancellation_after_closure' --tb=short
```
77197 exit1: 8 passed, 6 failures because newly authored snapshot assertions wrongly expected session precommit to roll back; corrected assertions explicitly assert session clearing and all other unchanged state. A formatting stdout/stderr capture mistake transiently inserted Ruff's 'Fixed N errors' diagnostic into four files, causing61791 import failure; those diagnostic lines were removed via apply_patch. No substantive behavior was changed for either setup correction.87651 terminald8b0a2 exit0: 16 passed, 79 deselected, one warning. Newly added active-orphan/binding cases66497 terminale8037d exit0: 5 passed, 95 deselected, one warning.

Separately transferred pending module:
```text
.venv/bin/python -m pytest tests/integration/data_lifecycle/test_profile_search_pending_reconciliation.py -q --tb=short
```
73922 terminal35f5bb exit0: 8 passed, one warning. These arrived after implementation and passed on their first runtime; no historical RED is claimed. Same-turn mixed ownership uses genuine second settlement with receipt creation omitted, without suppressing settlement.

## Final gates

Combined affected suite, session49386 terminal bead08, exit0: **614 passed, 6 known warnings in 319.23s**, no failures or skips:
```text
.venv/bin/python -m pytest tests/unit/data_lifecycle/test_profile_deletion_source_integrity.py tests/integration/data_lifecycle tests/e2e/test_privacy_interrupt.py tests/security/test_deletion_completeness.py tests/integration/search/test_search_revocation_accounting.py tests/integration/search/test_search_revocation_successful_replay.py tests/integration/search/test_search_receipts.py tests/integration/search/test_search_revocation.py tests/integration/search/test_search_route_persistence.py tests/unit/privacy/test_route_receipts.py tests/integration/identity/test_subject_revocation_handlers.py tests/integration/identity/test_production_container_wiring.py tests/unit/budget/test_settlement.py tests/integration/budget/test_expiry_reconciliation.py tests/integration/test_owner_provider_budget_http.py tests/integration/storage/test_owner_profile_results.py tests/integration/storage/test_owner_profile_mutations.py tests/integration/storage/test_owner_read_runtime.py tests/integration/storage/test_owner_memory_mutations.py -q -m 'not live_cloud and not reachy_hardware' --tb=short
```

Ruff check + format check for the exact 20-file manifest:884ffa exit0, all checks passed, 20 files already formatted.
Mypy for the six production paths:21368 terminal2473bf exit0, no issues in six files; existing unused LocalAuthentication override note.
Final source20 checksum verification71d0fd passed. The final two formatting-only string-wrapping edits occurred after combined collection began, so the exact frozen export/archive files were independently rerun:

```text
.venv/bin/python -m pytest tests/integration/data_lifecycle/test_export_delete.py tests/integration/data_lifecycle/test_delete_backup_no_resurrection.py -q -m 'not live_cloud and not reachy_hardware' --tb=short
```

Session88862 terminal0fef48 exit0: **108 passed, 5 known warnings in 49.51s**, no failures or skips.

All owned process handles are terminal (11973,36304,38175,48283,10970,77197,61791,87651,21368,66497,73922,49386,88862). No background runtime remains owned by this task. The Python/SQL lane is explicitly returned to root; no further source writes will occur without coordinated reopen.

Known warnings so far: LangChain allowed_objects pending-deprecation; pytest already-imported provider_routes assertion rewrite in combined fixture runs; existing multiprocessing fork-from-multithreaded-process warning in the deliberate process-kill archive tests. No skips/setup errors are being represented as successful behavioral proof.


## Additional exact command record

Graph behavioral RED after setup correction:
```text
.venv/bin/python -m pytest tests/integration/data_lifecycle/test_profile_search_integrity.py -q -m 'not live_cloud and not reachy_hardware' --tb=short
```

Active unassignable graph / guard binding check:
```text
.venv/bin/python -m pytest tests/integration/data_lifecycle/test_export_delete.py -q -k 'unassignable_graph or requires_same_factory' --tb=short
```

Production typing:
```text
.venv/bin/mypy apps/core/src/tuntun_core/services/search/receipts.py apps/core/src/tuntun_core/services/search/route_authorization.py apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py apps/core/src/tuntun_core/services/data_lifecycle/deletion.py apps/core/src/tuntun_core/bootstrap/action_memory.py apps/core/src/tuntun_core/bootstrap/container.py
```

Ruff check and Ruff format --check were each invoked with all 20 literal paths recorded by profile-search-cleanup-current.sha256 (884ffa). Its hash and the exact review-diff hash remain the frozen values above. Original container before-hash a5a5dfc4af5c2dbb2c69d1c6149030f3556f34b0ed5192e9e8794b0562267213 was rechecked72a017; HEAD remains f779ee813929fdcf142d4adc681d2704c83f3a09 and index remains empty. Pending preparation report15e3467f5e48107d2a904427e47080a8c808e47dc54e5490c557f8f310e8ce3e was read and authenticated.

## Self-review and remaining boundary

Self-review checked the four branch coordinators, finalizer-before-route-loss ordering, no nested UoW, exact receipt/marker/route row-count fences, global receipt/marker discovery, retained-target rejection, same guard/factory/clock composition, and unchanged ordinary/accounting files. No migration, historical repair, expiry purge, installed state, Git write, or external commissioning occurred.

One error-code classification was explicitly raised to root for independent review: on active destruction, the accepted accounting finalizer can raise provider_route_authority_metadata_corrupt for a malformed bound search route/call before the shared graph validator is reached. This rolls back and prevents pending/complete; the read-only pending adapter reports the approved source-integrity code for that malformed graph. Source has not been reopened to translate that accounting error or alter the frozen dependency. Root must assess that classification against the brief; this report does not self-accept it.

Independent root verification and spec/quality review remain required. Full Phase 1 and Search Status persistence remain active/held as previously scoped.
