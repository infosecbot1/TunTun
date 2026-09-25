# Search Status schema callers — independent source review

2026-09-23. Reviewer: `/root/search_status_schema_independent_review`.

## Verdict

- **Spec: PASS for the exact two-file caller-preparation brief.** Current-head
  updates and historical 0022 boundaries are correctly separated; the patch
  preserves exact table/trigger assertions and adds only the four status tables.
- **Quality: CHANGES REQUIRED before integrated schema/caller adoption.** The
  reviewed schema identity conflicts with the actual release graph verifier.
  This is a cross-component source finding, not an unauthorized edit request to
  the caller-preparation author.
- Findings: **C0 / I1 / M0**. A separately identified pre-existing stale deploy
  assertion is recorded below as an adoption inventory obligation.

No patch was applied or executed. No production/test source was edited. No
Python/import, SQL, Node, tests, static checker, application CLI, Git write,
network/install, installed database, credential, browser or device access was
performed. Only this new report was written, using `apply_patch`; root retains
sole runtime. No child agents were used.

## I1 — Reconcile the schema identity with the real release graph gate

The caller patch changes the expected Alembic head to
`search_status_lifecycle_v1` (patch lines 41–45), matching the prepared migration
file `search_status_lifecycle.py` and its declared revision (migration patch
lines 2, 8–9). That matches the accepted blueprint but conflicts with existing
production release verification:

- `apps/core/src/tuntun_core/cli/commands/storage_probe.py:608–624` walks sorted
  migration filenames and requires both `revision.startswith(f"{index:04d}_")`
  and `path.stem == revision`. With the actual 0001–0022 chain, this candidate is
  index 23, so it violates the `0023_` requirement **and** its own filename stem
  differs from its revision.
- The real command invokes that verifier at `storage_probe.py:588`, before any
  optional installed-database check. Alembic accepting a connected revision is
  not sufficient for this additional release invariant.
- `tests/integration/deploy/test_core_macos_lifecycle.py:878–897` and `900–925`
  use this actual graph verifier during synthetic clean-install and upgrade
  flows. The caller patch's `ScriptDirectory.get_heads()` test and direct
  `_verify_installed_migration_state()` calls do not exercise that filename/
  revision gate.

**Impact:** adopting this schema/caller pair unchanged would make the packaged
graph fail the existing release check even if the focused Alembic/schema tests
pass. This is established from explicit source conditions, not an observed
runtime failure; no gate was run in this review.

**Required disposition:** root must reconcile the accepted migration identity
with the existing release contract before adoption and release the exact
affected artifact/caller paths. Prefer preserving the existing strict numeric
filename/revision convention rather than bypassing its checks. Do not silently
rename only one artifact, waive the release verifier, or treat the current
two-file author as authorized to change production policy. Add or update the
actual packaged-graph gate coverage and verify it in the authorized runtime
lane together with the schema and migration regressions.

This new cross-component finding limits the adoption recommendation in my
earlier `search-status-schema-independent-review.md` (SHA
`a55d7df9e8e7170a024b0011d05b8bd623c7ae49f77f7af3453494a3ffdb7577`). Its bounded
DDL/test-shape review still stands, but it must not be interpreted as integrated
release compatibility; that recommendation is held pending I1.

## Exact input and before-image verification

Read the entire 51-line brief, 218-line caller patch and 150-line preparation
report. Read the complete 483-line owner-approval module; inspected every hunk
and surrounding affected function, all table/trigger constants, all relevant
head occurrences and exact-set consumers in the 4570-line migration module.
This is not a claim to re-audit all unrelated tests in that large module.
`cmp` and full hashes prove each captured-before file equals its current source,
so these source reads also authenticate the corresponding before-image content.

| Input | SHA-256 |
| --- | --- |
| Caller brief | `424f2031a53f4148b3cc5bb7e03ca086c6496cea3d649572931a392bd7a356b4` |
| Caller patch | `a7fa4d7028e87d2dc8f135ca0706a7c22665303a57fee49eb84d53d707a8dad9` |
| Caller preparation report | `8df2d624b22a4c13eb26b218a75f00d1bceb775b930b7d41d16023dbcecf41f7` |
| `test_migrations.py`, current AND captured-before | `4e181fcbe134cbcce1a1f319dc9794666a5bc4c7b8fb7c72dfc13230783387e4` |
| `test_owner_approval_evidence_migration.py`, current AND captured-before | `63880a3e0ccb6c9a947b4f7a7435fa35d4cd584232cb197174b335ce6ef837f1` |
| Previously reviewed migration patch, unchanged | `211b4efb7a576ef91bda83cf5c02d775d0a84069b22a92c5d55c87ad5ebfe95a` |
| Previously reviewed schema-test patch, unchanged | `552e677ad6bde605d3d2fa995fcd9f326d32015b5c9e46f019074e03fc91e357` |
| Existing `storage_probe.py` examined for I1 | `b140b1fbd1a65f15fe145bfb05544efc19c11b6b7fd489b3601d2c36b12ec78e` |
| Existing `services/identity/capability_state.py` | `8f03fc05a22c054773eff40c0a8863e4919eaf122590c77de2a7b875f15bfe60` |

The captured files are under
`.superpowers/sdd/search-status-schema-callers-before/tests/integration/storage/`.
Fresh `cmp` checks remained equal after inspection. Actual migration and schema
test targets remained absent; the caller file contents remain unapplied.

## Caller changes that are correct

1. **Exact table inventory:** patch lines 7–12 add only coverage, household,
   current and route-index tables, matching the reviewed migration. The existing
   ten table groups contain 60 distinct names (17+17+5+4+2+4+1+6+1+3); all four
   additions are distinct from them. The union and exact `64` assertion at
   patch lines 20–26 are appropriate. Foundation `17`, both trigger constants,
   and equality consumers at current source lines 1766 and 2037 remain intact.
2. **Graph links:** patch lines 34–48 update the head test name and current head,
   add its parent 0022 assertion, and preserve the existing 0022→0021 and older
   links. This is correct Alembic graph coverage but does not close I1.
3. **All 17 existing 0022 occurrences accounted for:** current source lines
   294, 402, 434, 485, 1780, 1782, 1802, 1826, 1844, 1869, 1871, 1897, 1933,
   1960, 2040 and 2117 are deliberately current-head checks. Their surrounding
   tests upgrade to `head`, including rollback tests that must retain the exact
   starting head. The historical occurrence at 295 is preserved. The only added
   0022 occurrence is the new head's parent assertion; no intermediate target is
   silently advanced.
4. **Historical owner-approval boundary:** `_PREVIOUS=0021` and `_HEAD=0022` at
   source lines 16–17 are untouched. All five moving-head upgrades at 202, 252,
   277, 437 and 467 are pinned to that `_HEAD` (patch lines 172–217). They serve
   the historical schema fixture, round trip and exact create/drop-failure
   injection. Fixture payloads, assertions, downgrade targets, failure points,
   row/schema snapshots and source-contract limits remain unchanged.
5. **Experimental search remains separate:** patch lines 77–150 change only
   the expected main revision. Existing absent/present, namespace, unexpected
   table/view and missing-table assertions remain unchanged. I inspected
   `storage_probe.py:637–691` and `capability_state.py:22–59`; the feature's exact
   names/prefixes do not include `search_status_*`. Ordinary status tables are
   therefore not reclassified as experimental feature activation by this patch.

No production migration, future persistence predecessor/import, fixture
authority, failure guard, foundation schema or unrelated target is changed by
the caller artifact. The prepared source remains within its release boundary.

## Additional pre-existing inventory gap and remaining gates

The expanded read-only caller trace found
`tests/integration/deploy/test_core_macos_lifecycle.py:672–678` still expecting
`0021_child_memory_locators` from the real packaged graph verifier. This already
disagrees with the current accepted 0022 chain, predating the proposed patch.
Do not count it as introduced by the two-file caller change or silently edit it
under that author's scope. Include its exact current-head assertion in a
separately released follow-up inventory when resolving I1, while retaining the
nonlinear/malformed graph rejection tests and real install/upgrade gate calls.

No application/import/collection, genuine missing-schema RED, migration
GREEN, static-check or deploy-gate result was observed here. Actual adoption
must recheck graph and before hashes, obtain the designated source/runtime
handoff, observe the schema test's intended RED first, and run the corrected
schema plus affected migration/deploy gates. The full repository, producer,
Gate B, owner-consumer and Phase 1 obligations remain unchanged.
