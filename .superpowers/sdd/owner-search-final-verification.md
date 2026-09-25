# Owner Search final verification and acceptance evidence

2026-09-22. ACCEPTED SOURCE/OFFLINE after v2 follow-up closure. See owner-search-source-acceptance.md for authoritative final status. Required browser/a11y remains held; no full Search/home/Phase1 acceptance.
All Tasks1–4 source implementations accepted; Task5 source/offline accepted with required browser gate held. Final offline runtime gates below run against frozen inputs. No production edit is authorized while consumed.

## Scope and provenance

Authoritative requirements: owner-search-design-draft.md (0f4cf92d973ac72cdc5ee2a395a6b60715cc6b706e25d4833d8d6007c22c2be0), owner-search-plan-draft.md (87b436cf9804a4734f2d74e7fc2b35c32c5a56982ee312e0a861ab29ce2f4dbb), and released owner-search-task6-final-gate-brief.md.
Uncommitted twenty-path before-relative packet: owner-search-final-review.diff SHA095c22dc6bb94d233414dd3f3430af1ad1a4cb8e56d5623794f4609c50cea92d. Seven new files /dev/null; thirteen modified files use exact post-approval owner-search-before/ copies. No whole dirty-worktree diff substitution.
Forty-one frozen inputs: owner-search-final-inputs.sha256 SHA38305e8f50f217a31ad0dbb7bd2f94d7d6c401ea43f01fe8dcc4b23bdbb63cd2. Includes20 Search paths and21 read-only contracts/consumers/gates. Initial ef5eab and postTask4 check546d47 all exact. Postfinal checks pending.
HEAD f779ee813929fdcf142d4adc681d2704c83f3a09 unchanged, no staging/commit/branch/PR/cleanup authorization.
All thirteen preserved Search before-copies reverified57902b against manifestcef9fe9e. Design0f4cf92d/plan87b436cf rehashed924f86 unchanged; index read16913d empty.

## Accepted component evidence

- Task1 real authenticated connectedRED: owner-search-task1-root-verification.md; original test returned503 vs200 (root20c782; author56cc18), never a missing-import/setup failure. Original node preserved in Task4 before-copy SHA7d49b84ba6d3cf3cf29f65f6a856ce5c4c1d3689722b1bd431518e604d3e8cfa.
- Task2 pure projection/catalog: owner-search-task2-root-verification.md; original25passed and statics plus review. Direct valid17-profile/257-backup unknown/empty-query overflow follow-up now implemented84c091e8, independently reviewedee25a1ad C0/I0/M0 and included in root204pass. Read owner-search-task2-overflow-independent-review.md; M2 CLOSED. Production unchanged.
- Task3 SQL reader: owner-search-task3-root-verification.md, owner-search-task3-implementation-report.md, owner-search-task3-independent-review.md. Actual two-node behaviorRED, typedfingerprint bool/int and postexitUTC RED corrections. Final54-case reader and175 regressions; root204pass2c3f04, Ruff and fresh strictpass; reviewfd14c2e2 C0/I0/M1 noise. Four frozen hashes unchanged.
- Task4 composition/HTTP: owner-search-task4-root-verification.md, owner-search-task4-implementation-report.md, owner-search-task4-independent-review.md. Original connected503→200 (author2f392d→40bdb5), final416pass4aca2c, root181pass66b5cd28.47s and Ruff/format/strict34f04c, reviewfbc67dff C0/I0/M1 existingnoise fully read080ba3. All seven hashes unchanged; source accepted.
- Task5 UI: owner-search-task5-root-verification.md, owner-search-task5-implementation-report.md, owner-search-task5-independent-review.md. Actual28failed114passed behaviorRED; finalroot212passed512baa, TS11682e, lint e1397e, freshVite2dfd5b. Review632ed67d C0/I0/M0. Raw decomposed labels and all24localizedroute targets plus keywarning oracle covered. Five source hashes frozen. Required browser/Playwright/a11y gate NOT RUN, held; source/offline acceptance only.

## First final offline commands — terminal; follow-up below

Root sole Python/SQL. Exact21-module union including dependencydirection, no deselections:

```bash
.venv/bin/python -m pytest tests/unit/api/test_owner_search_projection.py tests/contract/test_owner_search_catalog.py tests/integration/storage/test_owner_search_views.py tests/integration/test_owner_search_http.py tests/unit/api/test_owner_read_composition.py tests/unit/api/test_owner_profile_composition.py tests/integration/storage/test_owner_read_runtime.py tests/integration/storage/test_owner_profile_results.py tests/integration/storage/test_owner_profile_mutations.py tests/integration/storage/test_owner_memory_mutations.py tests/integration/test_owner_approval_http.py tests/integration/test_owner_overview_http.py tests/integration/test_owner_offline_http.py tests/integration/test_owner_privacy_http.py tests/integration/test_owner_reachy_access_http.py tests/integration/test_owner_provider_budget_http.py tests/integration/api/test_owner_app_composition.py tests/contract/test_owner_admin_dtos.py tests/integration/storage/test_owner_metadata_views.py tests/integration/storage/test_owner_backup_views.py tests/contract/test_dependency_direction.py -q --tb=short
```

Start5ee823, handle34525 TERMINAL237643 exit0:539passed1warning294.54s. No restart. Details in terminal supplement below.
Node Step2 explicitly delegated to /root/owner_search_final_node_gate; now all terminal and Node returned to root. Full report029c072f1d5bc2afa07a70250ffb3a0a5471207689f02f149940bde0487161d4 read3ddbf0. Vitest13119a exit0:212passed/3files9.19s; TS9b7097 and ESLint3a2dca exit0/no output; Viteac67e4 exit0/46modules920ms in fresh /private/tmp/tuntun-owner-search-final-build.2cAXkN (07c5ad). Expected external-output notice retained. Five Task5 hashes match before/after. No source edits. Backend and frontend share no mutable test storage.
Ruff15-path, format15-path, strict6-source freshcache and OpenAPI --check final gates terminal/pass; see supplement.

## Warning/minor inventory for final review

Existing LangChainPendingDeprecationWarning from installed langgraph/checkpoint/base/__init__.py:17; existing unused LocalAuthentication mypy configuration note; Vite's expected external fresh output directory not automatically emptied notice. Preserve all. No suppression/dependency upgrade/config scope expansion. Task2 directoverflow M2 has been fixed and independently reviewed; no outstanding behavioral finding currently known.

## Required held gate and full-goal boundary

Task5 Playwright browser/a11y check remains required, NOT RUN and NOT waived. No browser/listener/network/install/provider/nativecapture/device/VPN/credential/realDB authority is inferred. No installed or home readiness claim. Search status and audit remain separate unavailable ports; other Phase1 identity/consent/recovery/transport/commissioning/release requirements remain. Full goal stays ACTIVE, not blocked or complete.
Exact required future command, only after separate boundary release, from apps/admin:
`node ../../node_modules/@playwright/test/cli.js test ../../tests/e2e/admin-a11y-localization.spec.ts`.
Required case covers320px/Hindi/200%/forcedcolors/reducedmotion/keyboard/mixed-script/nooverflow/axe. This command has NOT RUN.

## Independent whole-increment review

Complete review503a8e3e5628f66fafad8fd8102f413d0fae355c4b8a5e4dcad34156db06a19a fully root-read2a9e18. Source and offline approved C0/I0/M1, browser explicitly held. Reviewer read all3980 packetlines, all design/plan requirements, independently checked41hashes and named inherited auth/UoW/token/parser/HTTP/client contracts. M1 is the returned-row fault coverage below. Root verified it and released test-only follow-up to /root/owner_search_scope_order_followup with sole Python/SQL; root/source reviewers remain source-only. No production changes authorized, old539-case evidence preserved. No wholefeature acceptance until follow-up and required browser boundary are resolved.

## First full offline gate terminal supplement

All commands below completed before any follow-up test edit. Python34525→237643 exit0:539passed,1 existing warning294.54s. All41 frozen inputs rechecked2d9ade exact. Root no live runtime; all Node commands terminal per separate report. This is complete evidence for the frozen539-case snapshot, not a claim about later amended test bytes.

```bash
.venv/bin/python scripts/generate_openapi.py --check
.venv/bin/ruff format --check apps/core/src/tuntun_core/services/owner_search.py apps/core/src/tuntun_core/bootstrap/owner_search_catalog.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_search_views.py tests/unit/api/test_owner_search_projection.py tests/contract/test_owner_search_catalog.py tests/integration/storage/test_owner_search_views.py tests/integration/test_owner_search_http.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_snapshots.py apps/core/src/tuntun_core/bootstrap/owner_read_views.py tests/unit/api/test_owner_read_composition.py tests/integration/storage/test_owner_read_runtime.py tests/integration/storage/test_owner_profile_results.py tests/integration/storage/test_owner_profile_mutations.py tests/integration/storage/test_owner_memory_mutations.py
.venv/bin/ruff check apps/core/src/tuntun_core/services/owner_search.py apps/core/src/tuntun_core/bootstrap/owner_search_catalog.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_search_views.py tests/unit/api/test_owner_search_projection.py tests/contract/test_owner_search_catalog.py tests/integration/storage/test_owner_search_views.py tests/integration/test_owner_search_http.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_snapshots.py apps/core/src/tuntun_core/bootstrap/owner_read_views.py tests/unit/api/test_owner_read_composition.py tests/integration/storage/test_owner_read_runtime.py tests/integration/storage/test_owner_profile_results.py tests/integration/storage/test_owner_profile_mutations.py tests/integration/storage/test_owner_memory_mutations.py
mktemp -d /private/tmp/tuntun-owner-search-final-mypy.XXXXXX
MYPY_CACHE_DIR=/private/tmp/tuntun-owner-search-final-mypy.DSnm3N .venv/bin/mypy --strict apps/core/src/tuntun_core/services/owner_search.py apps/core/src/tuntun_core/bootstrap/owner_search_catalog.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_search_views.py apps/core/src/tuntun_core/bootstrap/owner_read_views.py
shasum -a 256 -c .superpowers/sdd/owner-search-final-inputs.sha256
```

OpenAPI40c3a3/99190→24259c exit0/nooutput, generated files unchanged. Format4555d5 exit0/15alreadyformatted; Ruff03f7b1 exit0. Freshcache dd22e3; strict233c3b/39373→301c97 exit0/sixsources with existing unused LocalAuthentication note. Ruff command paths above are the same15-file set; execution order was the Task6 brief ordering, not the file-map listing order.

Final reviewer has preliminarily identified direct malformed-cursor scope/order guard coverage as a Minor. Root source checkb1950e/e0784a/d7637c confirms design:380 explicitly requires whole-search scope/order failure and implementations contain the guards, while current tests assert real SQL scope/order but do not inject malformed returned cursors. Root will adjudicate complete review then close the test-proof gap with a bounded test-only follow-up. No production change currently indicated; no full increment acceptance yet.

## Follow-up frozen v2 source review

Root fully read follow-up implementation report9efd89, full one-file diff094ad2 and independent reviewcc1ff1. Reviewc31af8b28ca658f835dc29a86dd7eb5bd9feefdff1acc0e9d65f454a628f795b is Spec/Quality APPROVED C0/I0/M0. Source-proof M1 CLOSED:12 profiles/backups×scope/duplicate/reversed×no-match/normalized-empty cases use real scratch rows, actual reader/auth/UoW, exact guard cause, underlying cursor close, rollback/actualexit and restored-read recovery. No production defect/fix. Initial control-character fixture failure is disclosed, not claimed as productionRED.

Exact test beforecopy1cb8a616e17ad9bc67749f421265045003b903f046ae0f2e7cb1435d7f53ac12 preserved. Final test118106bc62a8b0ad8ae495cf80e0e3e0e04c6ce97f0ffaeaf409ae0a6ea6f56a. Follow-up diff4d553d2ac027a766447fcc866531442a611dcc6de7444b255b4b11f3ab8058bf.

Final-v2 full input manifest owner-search-final-v2-inputs.sha256 SHA db6bd5769130882113fb063c718b18e5b02e9ae1526c682ba4687d5c997e0793; whole twenty-path packet owner-search-final-v2-review.diff SHA73cce62aa2e9e89a3a87c99e8c1393cf04aca6129a9d130fa8cce1d4e6b778ea. Root rechecked all41 inputs3c6475; only the intentionally amended test differs from v1, all40 other paths unchanged. Both v1 evidence artifacts remain preserved. The final union40969 is still pending under fixer's sole runtime ownership; root independent focused12 will follow explicit terminal release. Runtime acceptance remains open until those results.

## Final v2 terminal closure — supersedes pending text above

Author40969→ff23e8 exit0:551passed1inheritedwarning236.59s; reporteb54fa1b fully read1bfe79. Author explicitly released all runtime. Root focused command `.venv/bin/python -m pytest tests/integration/storage/test_owner_search_views.py::test_returned_search_rows_reject_scope_and_order_before_filtering -q --tb=short` b7ae33/33437→8fd276 exit0:12passed1warning5.79s. Root Ruffcd1936 and formatd190b0 pass amended test. All41 v2 hashes59431d match after terminal checks; HEAD8334e9 unchanged and index3f9ceb empty. M1 source/runtime proof closed, independent follow-up C0/I0/M0. All root/author/Node handles TERMINAL; no more polling. Source/offline increment accepted; required browser remains held. See owner-search-source-acceptance.md.
