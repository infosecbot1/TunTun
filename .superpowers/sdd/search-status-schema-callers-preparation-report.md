# Search Status schema current-head callers — source preparation

2026-09-23. SOURCE PREPARED ONLY — NOT APPLIED / NOT RUN / NOT PASS.
No migration, production source or actual test target was edited.

## Scope and provenance

Prepared under search-status-schema-callers-preparation-brief.md, fully read
abb51c. Read the complete parent schema preparation report and migration patch
a018b9. Their frozen hashes rechecked af6070:
- schema migration patch: 211b4efb7a576ef91bda83cf5c02d775d0a84069b22a92c5d55c87ad5ebfe95a
- schema tests patch: 552e677ad6bde605d3d2fa995fcd9f326d32015b5c9e46f019074e03fc91e357
- schema preparation report: ee9096998d78d4007301f1e393e0983a9b677191762efb66115399df6e8a78c1

Inspected every current-head caller hunk in test_migrations.py, including
table/trigger constants, complete revision links, surrounding upgrade/downgrade
test assertions and lifecycle-state experimental namespace checks
(d07a48,1ef85d,3e254d). Read the complete owner-approval historical module881dff.
A combined output had truncated the migration middle range; that selected range
was reread completely3e254d. This is not a claimed full semantic read of the
entire large test_migrations.py.

Captured exact dirty before-images via apply_patch, then authenticated each
against its actual file using cmp BEFORE patch generation (af0102,482865):
- search-status-schema-callers-before/tests/integration/storage/test_migrations.py
  SHA256 4e181fcbe134cbcce1a1f319dc9794666a5bc4c7b8fb7c72dfc13230783387e4
- search-status-schema-callers-before/tests/integration/storage/test_owner_approval_evidence_migration.py
  SHA256 63880a3e0ccb6c9a947b4f7a7435fa35d4cd584232cb197174b335ce6ef837f1

The actual files and copies both produced those identical hashes af6070.
After preparation, actual files still exactly match the copies
(cmp a18343,5b344f). Unrelated dirty work was preserved.

## Frozen output

search-status-schema-callers-prepared.patch
SHA256 a7fa4d7028e87d2dc8f135ca0706a7c22665303a57fee49eb84d53d707a8dad9
(hash59f040).

This artifact contains one apply_patch payload with two relative Update File
targets. Resolve both against:
 /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition

Targets:
- tests/integration/storage/test_migrations.py (16 context hunks)
- tests/integration/storage/test_owner_approval_evidence_migration.py (5 context hunks)

The patch has NOT been applied, including not to a test checkout. A source-text
only reconstruction of its context hunks matched the explicitly planned
in-memory text for both files; this is neither Python parsing nor apply_patch
adoption/runtime verification.

## Exact changes and every 0022 occurrence

Line numbers below refer to authenticated before-images, not shifted patch output.

test_migrations.py contains17 occurrences of 0022_owner_approval_evidence.
Sixteen are current-head expectations and change to search_status_lifecycle_v1:

| Before line | Why changed |
| --- | --- |
| 294 | Sole current release graph get_heads expectation. |
| 402 | Existing0010 schema compatibility test deliberately upgraded to head. |
| 434 | Legacy verifier preservation test deliberately upgraded to head. |
| 485 | Failed old-verifier downgrade must retain the entire starting current head. |
| 1780 | Exact installed-main-head verifier argument after upgrade to head. |
| 1782 | Its exact expected database_head; search_feature remains absent. |
| 1802 | Expected main head while testing arbitrary actual main-head rejection. |
| 1826 | Expected main head while rejecting arbitrary experimental namespace. |
| 1844 | Expected main head while rejecting experimental tables without namespace. |
| 1869 | Main-head verifier argument alongside exact experimental namespace. |
| 1871 | Its expected database_head; experimental search_feature remains present. |
| 1897 | Main-head argument for missing experimental feature table rejection. |
| 1933 | Main-head argument for unexpected experimental feature table rejection. |
| 1960 | Main-head argument for unexpected experimental feature view rejection. |
| 2040 | Failed downgrade-to-base must atomically retain exact current head. |
| 2117 | Enrollment binding re-upgrade deliberately targets current head. |

The17th existing occurrence at295 is PRESERVED: the historical
get_revision("0022_owner_approval_evidence").down_revision ==0021 assertion.
Every older link remains unchanged. The patch ADDS one new0022 occurrence:
the explicit new head's down_revision ==0022 assertion immediately before that
historical link. The graph test is renamed from single_owner_approval_evidence_head
to single_search_status_lifecycle_head. No arbitrary/intermediate predecessor
expectations are changed.

test_owner_approval_evidence_migration.py has one0022 occurrence, line17:
_HEAD = "0022_owner_approval_evidence". It is PRESERVED.
Its line16 _PREVIOUS = "0021_child_memory_locators" is also preserved.
All five historical upgrades formerly using the moving "head" are pinned to
that existing _HEAD:

| Before line | Historical purpose retained |
| --- | --- |
| 202 | Fixture providing authentic0022 schema for stored-value/FK/trigger tests. |
| 252 | Initial0021→0022 legacy-preservation round-trip upgrade. |
| 277 | Re-upgrade to0022 after historical downgrade. |
| 437 | Exact0022 starting schema for injected downgrade-failure rollback. |
| 467 | Exact0022 target for injected upgrade-failure rollback. |

The _HEAD comparison at255, _PREVIOUS setup190 and all downgrade targets,
source rows, SQL assertions, failure-injection points, schema/row snapshots,
evidence constraint and fixture data remain unchanged. No current-head constant
is substituted into these historical migration tests.

The parent prepared migration's down_revision=0022, the prepared future
persistence predecessor0022 and all production/source imports remain untouched.
No other0022 occurrence exists in either target before-image (inventory48e840
and explicit text inventory during patch preparation).

## Exact table and invariant preservation

A dedicated SEARCH_STATUS_TABLES set adds exactly:
- search_status_coverage
- search_status_household
- search_status_current
- search_status_route_index

EXPECTED_HEAD_TABLES unions that set; its exact count changes60→64.
EXPECTED_TABLES remains17; every foundation table and foundation assertion is
unchanged. EXPECTED_TRIGGERS and EXPECTED_HEAD_TRIGGERS remain byte-identical.
Both exact EXPECTED_HEAD_TABLES consumers at1766/2037 remain equality checks,
not subsets. All other rows, constraints, failure/recovery/pathguard assertions
are outside the prepared changes. Existing command.upgrade(...,"head") calls in
test_migrations.py remain unchanged because they intentionally exercise current
head. The ordinary status schema does NOT activate experimental search:
the absent/present semantics and experimental namespace/table/view checks remain
unchanged.

## Adoption gate and limits

No scope conflict found in the named targets. This artifact is coupled to
later reviewed migration adoption; do not apply it alone to a graph whose head
is still0022. Recheck both exact before hashes and the migration graph before
adoption. Root must first adopt only the prepared schema test and observe the
genuine missing-schema RED, not an import/setup failure; then separately release
and adopt the migration plus these caller updates, and run the named new schema
and affected migration suites/statics.

No Python/import/pytest/Alembic/SQL/Ruff/mypy/Node or application CLI was executed.
No database was opened. No Git writes, network/install/download, installedDB,
Keychain/credentials/device, provider activity or child agent occurred.
Only source-reading shell tools, cmp/hash and orchestration text handling were
used. Every artifact/copy write used apply_patch.

Root retains sole runtime; this source preparation did not acquire or poll its
runtime handle. Profile-search sources/artifacts and the parent schema artifacts
remain frozen. The caller patch and this report are frozen for independent
source review. NOT RUN / NOT PASS; not a migration-writer release, schema
acceptance, Task3 completion or Phase1 acceptance.
