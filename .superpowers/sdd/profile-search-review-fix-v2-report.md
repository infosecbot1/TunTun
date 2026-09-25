# Profile-search review correction v2 — frozen author handoff

2026-09-23. Narrow correction under root adjudication SHA256
3e536b477eb3ee306f4bcc2e6cdcdae6e13dcba39ebff9fe02be9e3daf3f5e6c.
This is an author verification handoff, not independent acceptance or full Phase 1 completion.

## Provenance and immutable evidence

Original implementation report, dirty-before diff, and 20-path manifest remain unchanged:
- profile-search-cleanup-implementation-report.md: 1e8246686a523c83b992a132ebfb2649e0161835b496362e6d69f0adf18f12a5
- profile-search-cleanup-review.diff: e66193574d9dbee327b624d086984c907a6484499fa0f79ad2366c8d7fe805c5
- profile-search-cleanup-current.sha256: a72f491f5a0dc5aa14f601de8be3ac2833099c8d1c85533fb40063214e9d900c

The v1 correction artifacts also remain immutable historical inputs:
- profile-search-review-fix-report.md: 93b496784898485507f3ee14cf6f7477e2fea8c0ead3e983f228fcc7b6d97dfd
- profile-search-review-fix.diff: e986bfce2b44e6bb9e1182190e32ed548bead0a16fa106820bfad9dcc083d7b2
- profile-search-review-fix-final20.sha256: 3be6621b625701ea020469991885cadded2c165e8232177e761626a8da3ce200

V1's statement that98481 was running describes its capture time. This separate report records that handle's terminal outcome; v1 was not overwritten. All six original/v1 artifact hashes were rechecked a524bc.

The four correction-before files remain under profile-search-review-fix-before/, copied with apply_patch and authenticated with cmp before correction74248f. Their SHA256 values are recorded in the immutable v1 report. The additional test-only v2 baseline was copied with apply_patch to:
profile-search-review-fix-v2-before/tests/integration/data_lifecycle/test_profile_search_integrity.py
and authenticated cmp fe1847 before editing. Its SHA256 is
faceebf4ca46e99c2896bb31d617989026cd78108ca02b1129373ee1067327d4.

## Final frozen package

The cumulative correction-only v2 delta is against the original four correction-before files, NOT against HEAD and NOT merely against v1:
- profile-search-review-fix-v2.diff: 74457293dd01e66be49331b73efd3c498172d740cd7c12e20eff2d4688290d91
- profile-search-review-fix-v2-final20.sha256: 003aa2f592d5177713fb54c8bbd9bd04d06d215df2dc79cb24c955f00f7d83cd

The four correction paths are:
- apps/core/src/tuntun_core/services/search/route_authorization.py
- apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py
- tests/integration/data_lifecycle/test_export_delete.py
- tests/integration/data_lifecycle/test_profile_search_integrity.py

Only the last test module changed between v1 and v2, under root's explicit test-only reopen. Production and full-service cases stayed frozen. All20 final source hashes verify24ead7. The full delta was self-reviewed c80cb3.

## Production correction retained from v1

The coordinator invokes the authentic provider finalizer FIRST in the existing destruction UoW. It catches only an exact RuntimeError whose exact sole argument is provider_route_authority_metadata_corrupt. The public read-only graph-integrity helper delegates to the same shared graph reader, which permits healthy retained target routes. Demonstrated search corruption yields the approved pending classification; a healthy graph uses bare raise to preserve the original exception. Other exception types, subclasses, different arguments, accounting/settlement errors and quarantine are not translated. No nested UoW, guard/finalizer rewrite or successful-finalization substitute was introduced.

The shared graph now examines bound calls for EVERY current canonical search route, not only routes found through receipts or markers. A surviving call requires the exact consume marker and call binding. This closes the reproduced unrelated current-route blind spot where both receipt and marker were absent. Truly unused routes with no call remain supported. Terminal calls with no current route remain accounting evidence; no historical source ownership is invented.

## Actual RED, setup defect, GREEN

The complete command strings and initial source scope are preserved in the v1 report.

Initial focused service run34783 terminala2c4a3 exit1:24 failed,2 passed,100 deselected,22.75s. Twelve request_id mutations in FK-protected provider_calls failed during SETUP; those are explicitly NOT behavioral RED. Eight malformed-route cases exposed the wrong generic RuntimeError; two target marker/receipt-absent cases exposed wrong PermissionError; two unrelated marker/receipt-absent cases falsely completed. Both genuine non-search controls passed.

The setup was corrected by mutating the canonical persisted route JSON request_id, preserving SQL FK constraints while still producing a real call-binding mismatch. The next command was:
```text
.venv/bin/python -m pytest tests/integration/data_lifecycle/test_export_delete.py tests/integration/data_lifecycle/test_profile_search_integrity.py -q -k 'metadata_failure_uses_pending_contract or diagnosis_preserves_real_non_search or bound_search_call_without_marker' --tb=line
```
15540 terminal2fc16a exit1:26 genuine behavioral failures,2 passing controls,116 deselected,2 warnings,23.11s. Twenty wrong generic RuntimeErrors, two wrong PermissionErrors, two unrelated false completions and two standalone graph DID NOT RAISE cases. No setup failures.
After the production correction, same selection with --tb=short ran68444 terminal72e3d0 exit0:28 passed,116 deselected,2 warnings,24.50s.

The24 service-corruption cases cross target/unrelated and cascade/non-cascade with malformed route or call mismatch and complete/missing marker/missing marker+receipt sources. They use actual reserve/consume/signed finish/settlement/receipt construction and real full ProfileDeletionService calls. They require the exact pending class and receipt_integrity code, an open job, complete destruction-UoW snapshot rollback (including all runtime_settings, provider/accounting state), and explicitly preserve the accepted separate session-clearing precommit.

The two negative controls genuinely reserve a non-search llm call through the same guard, record redaction evidence and a canonical provider envelope, and call ProviderCallRepository.begin. Corrupting that envelope preserves the original exact generic RuntimeError despite healthy target/unrelated search data. No fake finalizer is used.

## Affected gate and authorized v2 test correction

The18-module affected command is recorded in full in the v1 report. Its handle98481 is TERMINAL004515 exit1:1 failed,413 passed,6 warnings in176.26s. The only failure was:
test_target_route_without_receipt_is_found_independently[True].

That existing test creates a genuinely settled call then removes its consume marker; its old evidence_retained expectation conflicted with the now-proven graph-integrity requirement. Root verified the fixture and authorized test-only v2 correction, not production relaxation:
- remove_marker=True now requires exact profile_search_receipt_integrity.
- valid-marker False retains exact profile_search_evidence_retained.
- two additional target/unrelated controls use actual BudgetGuard.reserve and SqlSearchRouteAuthorizations.persist_issued_in_uow WITHOUT consume. They assert exactly one retained route, one reserved budget and no call, consume marker or ledger. Target returns exact evidence_retained; unrelated passes. Both retain byte-exact snapshots and scoped read-only SQL tracing.
These controls exercise existing valid unused-route behavior, not claimed new behavioral RED.

Per root's efficiency amendment, the author did NOT duplicate the complete18-module gate after v2. Root will independently run it against final v2. The413-pass v1 result is partial historical evidence, NOT an all-pass claim for final v2.

## Fresh final-v2 verification

```text
.venv/bin/python -m pytest tests/integration/data_lifecycle/test_profile_search_integrity.py tests/integration/data_lifecycle/test_export_delete.py::test_profile_search_metadata_failure_uses_pending_contract tests/integration/data_lifecycle/test_export_delete.py::test_profile_search_diagnosis_preserves_real_non_search_metadata_failure -q --tb=short
```
61439 terminald67a2f exit0:46 passed,2 warnings in24.35s. This is the entire20-case integrity module plus26 full-service/control cases.

Ruff check4 paths a1f0ee: all checks passed.
Ruff format --check4 paths3db6f9:4 already formatted.
```text
.venv/bin/mypy apps/core/src/tuntun_core/services/search/route_authorization.py apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py
```
327d74 exit0: no issues in2 source files, existing unused LocalAuthentication override note.

Warnings are the existing LangChain pending deprecation and provider_routes assertion-rewrite warning; the affected gate additionally had four known multiprocessing-fork warnings from archive process-kill tests. No setup/import/collection failure occurred in final focused verification. No future Search Status, release-script, acceptance or lifetime suite was collected.

## Final integrity, scope and runtime return

Frozen guard/reconciler/identity/handler/support hashes rechecked unchanged036b3d:
- guard.py: 0e7e5e9701a73365f1241e33c285c79fc87f5405a75d63474fe4fed2bcdd48b5
- reconciler.py: 6b5af4d03205cd6bd875905e9a76f8740c39b59b1b7b14bc2b0d21b59b415cc1
- identity_repositories.py: e9bc99be0288b532cc5d96931cd2ba6584e60140db9cd1a58c8f8d3195ca3251
- subject_revocation_handlers.py: b2354df57b916958c42a295f0a4f5135ae519dbc303586626253fc26e513bca7
- tests/identity_support.py: 25188ec22ee00933bded5948a5e43dcdc91e073c6c75b38281b2325e86b30b97

HEAD remains f779ee813929fdcf142d4adc681d2704c83f3a09 (6db58e); index empty526363. No Git writes. All source/copy/delta/report/manifest writes used apply_patch. Only existing .venv and synthetic scratch SQLCipher were used. No external access, installs, installed DB, credentials/Keychain, browser/listeners, provider/robot/native/commissioning action occurred. Disjoint typing sources were not changed or collected.

All owned runtime handles are terminal. The sole Python/SQL lane is explicitly returned to root with this final handoff. Production and v2 source/artifacts are frozen; any further edit requires coordinated reopen. Independent reviewer/root adjudication and root final18-module verification remain outstanding. No self-acceptance or full Phase1 claim.
