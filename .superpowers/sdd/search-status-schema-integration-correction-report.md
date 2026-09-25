# Search Status schema integration correction — frozen source preparation

2026-09-23. NOT APPLIED BY THIS AUTHOR / NOT RUN / NOT PASS.
Root owns sole runtime. This is artifact preparation, not schema acceptance,
wheel verification, Task3 completion or Phase1 acceptance.

## Authority and source inspection

Read complete correction brief0b1951 and verified SHA256708393:
f3c5115dab2e5d3bf316c6b8325f3db69f653ef18a457d22dacab6f0b9c97709.

The brief supersedes only the proposed migration filename/revision naming:
apps/core/migrations/versions/0023_search_status_lifecycle.py and
revision0023_search_status_lifecycle, with unchanged predecessor0022.
The production graph verifier is NOT weakened.

Read the entire original migration patchddbe0b, entire original schema-test
patch c729e3/0298b3, and caller patch/report cc8348. Read blueprint section2
a25071, CLI graph verifier e35b9f, full hatch_build.py, pyproject and package
smoke module5efc8d, entire Makefile5d1a34 and relevant deploy graph testsac1254.

Observed source facts:
- _verify_linear_migration_graph requires sorted numeric sequential prefix,
  filename stem equal to revision, and exact predecessor linking. New0023
  follows existing0022 without changing that verifier.
- Wheel force-include ends at0021. The custom hatch hook adds canonical resource
  files only, not omitted0022 migration assets.
- Makefile migration asset-presence assertions and final version expectation
  end at0021. Package unit checks and current-authoritative deploy expectation
  also end there.
- Blueprint section2 requires exactly four status tables, one incomplete marker
  (1,1,1,"incomplete",0,NULL,NULL), no source installation or projection rows,
  enforced-NULL audit reference, and no Gate B policy change.

Source provenance hashes014bd0:
- blueprint: b5f415f9fedf9ba5ef679c3960484ee139447a752b7049b3f287a01d85bece10
- hatch_build.py: 688d0ed3abeda626095b83e6bc6f354ee2e11dc5f4f5fb20a4f5e971b13e7842
- storage_probe.py: b140b1fbd1a65f15fe145bfb05544efc19c11b6b7fd489b3601d2c36b12ec78e

## Immutable original artifacts

Original artifacts were not edited; hashes remain014bd0:
- search-status-schema-migration-prepared.patch:
  211b4efb7a576ef91bda83cf5c02d775d0a84069b22a92c5d55c87ad5ebfe95a
- search-status-schema-tests-prepared.patch:
  552e677ad6bde605d3d2fa995fcd9f326d32015b5c9e46f019074e03fc91e357
- search-status-schema-callers-prepared.patch:
  a7fa4d7028e87d2dc8f135ca0706a7c22665303a57fee49eb84d53d707a8dad9
- search-status-schema-callers-preparation-report.md:
  8df2d624b22a4c13eb26b218a75f00d1bceb775b930b7d41d16023dbcecf41f7

The existing storage before-images still match actual sources, cmp682415/82eb51:
- test_migrations.py: 4e181fcbe134cbcce1a1f319dc9794666a5bc4c7b8fb7c72dfc13230783387e4
- test_owner_approval_evidence_migration.py:
  63880a3e0ccb6c9a947b4f7a7435fa35d4cd584232cb197174b335ce6ef837f1

## Exact package before-images

Before generating package patches, copied the exact four dirty files with
apply_patch beneath search-status-schema-package-before/ at the same relative
paths. Authenticated actual-file/copy equality with cmp:
4968e6,6864d2,ab91af,d6c8cc respectively.

| Relative source and before-copy path suffix | SHA256 |
| --- | --- |
| apps/core/pyproject.toml | c280755c029b805abbd2d73b0c9abb105706448fc5dc8f43811d1d576cb0d8bd |
| Makefile | baba6b7972bf9f423cfab50c87a9a4063e5da3c11ee4491a057e00ab940bd228 |
| tests/unit/test_package_smoke.py | a232bbe555b8e7d929e711b228c74b309b0cccebaef7b7e132edefacf36c136e |
| tests/integration/deploy/test_core_macos_lifecycle.py | b0e18905eba484a67cd076f11c478f7b01de65baafde97fc963002856440fb40 |

Hashes recorded708393/014bd0. Author cmp3623fc/800f37/5068c3/bf3d64 showed
all four actual files unchanged at the end of patch preparation, BEFORE the
subsequent intentional root test-only adoption recorded below. The before-images
remain immutable; they are not assertions about post-adoption test contents.

## Frozen patch artifacts

All names below are under .superpowers/sdd/. Each is an apply_patch payload;
resolve relative target paths against the existing live-cloud-production-composition
worktree, NOT the outer workspace.

| Artifact | SHA256 |
| --- | --- |
| search-status-schema-migration-v2.patch | af5291d3048888a55120814e57b3197c7282a8291456dcf60a3c7894eb954bfc |
| search-status-schema-tests-v2.patch | 8fd360eed4f3fcadadb09cb3aad6d45fe235f8bdb487ff79eaa8bde36fcf17ea |
| search-status-schema-callers-v2.patch | b597bd32e0c7107d0f5a7af9ec7e32e557d42d39f28d1647f5c883cabb2e0b7e |
| search-status-schema-package-tests-prepared.patch | f4be95375eed1ef7c44f6cab0f0ec5dde647b66dedea15a02f761b4a18d58034 |
| search-status-schema-package-prepared.patch | fd6063dbe6061008e3d311821701ed729a8e87a19e73e34fceee3c86abab7bd1 |

First three hashesf66b67; final package hashes13a223. Early intermediate package
artifact hashes shownf66b67 are superseded ONLY for those two new package
artifacts by13a223. No original artifact was revised.

## Complete token-only proofs

All three v2 payloads were compared in full as text after undoing exactly the
authorized substitutions. No Python/source import/AST/runtime was used.

1. Migration payload: exactly one filename substitution in Add File,
   search_status_lifecycle.py→0023_search_status_lifecycle.py, plus exactly one
   revision literal search_status_lifecycle_v1→0023_search_status_lifecycle.
   Reversing both reproduces the complete original patch byte-for-byte as text,
   including its framing/newlines. The204-line schema body otherwise stays
   unchanged: all constraints/indexes/columns/default marker/downgrade and parent.
2. Schema-test payload: exactly one _HEAD literal substitution. Reversal
   reproduces the complete original patch. No selection, fixture, assertion or
   setup changes. _PREVIOUS stays0022.
3. Caller payload: exactly17 occurrences of the new-head token are renamed;
   reversal reproduces the complete original two-file patch. These are16
   current-head uses plus the new-head parent-link assertion. Historical0022
   links/constants, explicit001x boundaries, five historical _HEAD upgrade pins,
   exact64-table count and all experimental-search semantics remain unchanged.

During preparation root explicitly adopted the actual schema test itself from
the original test payload with the same sole _HEAD rename. Its complete text
equals the decoded v2 test payload. Actual test hash014bd0:
9b6dcd148a8cb48cf3733829f6b02e251d811d09b7e57ebd45b2477460847230.
This is authorized root state, not an author edit or unexplained drift. Do not
apply its Add File payload again while that exact root-adopted file exists.
The new migration target remains absent at author check183d35.

## Package/deploy test payload

Only tests/unit/test_package_smoke.py and the current-authoritative-head
assertion in tests/integration/deploy/test_core_macos_lifecycle.py are targeted.

Package tests retain all prior assertions and add:
- Exact force-include source→wheel mappings for0022 and0023.
- Presence of both explicit packaged-file assertions in the wheel smoke.
- Expected final migration revision0023.
- Exact set equality for all four search_status_ tables in the wheel database.
- Exact seven-column initial incomplete marker, including both NULL counts.
- Explicit zero-row checks for household/current/route-index tables.

These are source-wiring assertions about the smoke recipe, not proof that a
wheel was built or its migrations executed. The deploy test still calls the
unchanged production graph verifier and updates only current head0021→0023.
Historical nonlinear fixture and synthetic0012 graph tests stay unchanged.

After reading the frozen package/test payloads9f710f and independently checking
both test before-images cmp1b1883/82f1dc, root explicitly adopted ONLY the package/
deploy TEST payload f4be9537. That intentional actual-test change is owned by
root, not this author; do not apply the two-file test patch again. Root reported
release gate49330 still running and planned the package/deploy RED afterward.
No runtime result is claimed here. Actual pyproject, Makefile, migration and
storage caller source payloads remain unadopted at that root checkpoint.

## Package/source payload

Only apps/core/pyproject.toml and Makefile are targeted:
- Add exactly two wheel force-include entries for existing0022 and new0023.
- Extend existing asset-presence assertions after0021 with0022 and0023.
- Replace only the final current-version expectation with0023.
- After the existing child_memory_approval_locators schema assertion, add exact
  four-table set equality, complete incomplete-coverage row and three empty-table
  counts. SQL queries retain parameter-free fixed test-owned names.
- Preserve existing metadata/version checks, old migration file checks,
  consent/guardian/enrollment/memory/backup/authentication/action checks, crypto
  round trip, model/CLI output and resource-bundle checks.

Only Makefile line100 changes. No recipe environment/dependency/build/install
steps are added, deleted or changed. The existing recipe contains uv/build/venv/
install operations; it was NOT executed and is NOT authorized by this handoff.
Root's later real wheel proof must use the approved offline existing-tool route.

Complete undo of the four named Makefile text substitutions equals its original
before-image; undo of the two added pyproject entries equals its original
before-image. Both package payloads also reconstruct their explicitly prepared
in-memory target text from all context hunks exactly. These are source-text
scope/context checks only, NOT apply_patch adoption, parsing, lint or runtime
verification. No source-formatting success is claimed.

## Later adoption and holds

Root must independently review these frozen artifacts, recheck graph and exact
before hashes, and apply TEST payloads before migration/package source payloads.
The missing-schema and missing-package-wiring RED observations must be genuine
behavior/assertion failures rather than setup/import errors. Root communicated
its own missing-schema test run; this author neither polled that runtime nor
claims its result. Root later adopts migration+caller+package source and runs
the complete new schema, historical/current migration and relevant deploy/package
gates. Real wheel artifact verification remains a distinct offline gate.

All six authored artifacts and four before-copies used apply_patch. No actual
migration/test/config/Makefile target was edited by this author. No Python/SQL/
import/pytest/Ruff/mypy/Node/application CLI, Git write, network/install/download,
installedDB/credentials/Keychain, provider/browser/hardware or child agent was
used. Only source-reading shell tools, cmp/hash and orchestration text handling
were used. Root retains sole runtime; profile-search and original schema/caller
artifacts remain frozen.

No blocker within the bounded artifact scope. Independent review, runtime
verification, real offline wheel proof, repository/source installation,
producer and cleanup wiring, Gate B, owner reader/UI and Phase1 work remain.
NOT RUN / NOT PASS.
