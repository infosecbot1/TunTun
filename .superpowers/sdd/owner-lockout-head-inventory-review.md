# Independent owner-lockout head/inventory plan review

## Disposition

No P1 or P2 findings in the bounded seven-file appendix. Accept the source plan
for ROOT's narrow staging with the separately accepted complete 0026 migration;
this is not approval of the entire main transaction plan or a runtime result.
The proposal's dedicated migration-preservation selector remains a required
dependency of its final gate, not optional evidence.

Reviewed the complete 470-line
`.superpowers/sdd/owner-lockout-head-inventory-plan.md`, SHA-256
`51ef1d9f966ffb53911957be3549a5188e3105041e998ab41db7453f3f82e518`,
against actual current source and frozen main transaction plan
`a7e728f05258bc6acd72e1dfbde9088e5c4732a5cf3aca70c87b91980f85c5da`.
This reviewer did not author the head/inventory appendix.

Only this review artifact was written. No Python execution, imports, tests,
collection, lint, Git, package build/install, network, native or installed-state
operation was performed. No application source or main plan was changed.

## Exact scope and beforeimages

All seven declared source hashes match the files read:

| File | SHA-256 |
| --- | --- |
| `tests/integration/storage/test_migrations.py` | `82671f8fbd2baf897ac99427c1a1698a5ceccff643387935a0452dcbce774fee` |
| `tests/unit/test_package_smoke.py` | `9ce36e64eea68718903b7c998abc855ef5911738f482e0afe3d69b8d65893770` |
| `tests/integration/search/test_search_status_schema.py` | `348637fc4535fc91b3f0afca27b4d7719bd9fa2658190ebb5078fb8b1d0c7243` |
| `tests/integration/timers/test_timer_migration.py` | `dd0de95971a1a2e08f13b27ba0f3157ea1e1246b0c752a1328c91d8867202a4f` |
| `tests/integration/deploy/test_core_macos_lifecycle.py` | `3360148f682cc348155d4c9c377d811026818a6b5b698086896712878dccbfce` |
| `apps/core/pyproject.toml` | `b8643b0e32fc152a7ef48a9336faacb2addfa7365a97c389339bbe92564b3af3` |
| `Makefile` | `474110a54996574ed856e5ac1f4f139bc13ec14789e8c39b70b2d7d3907244c6` |

The proposed replacements have matching source anchors. The eight named
migration-state-verifier functions contain exactly ten current-head literal
occurrences: two in each successful result check and one in each of the six
negative functions. Their deliberately corrupt main/search namespaces and
expected rejection remain unchanged. Timer and deploy each need only their one
current-head expected value. The package fixture's inherited 0024 expectation
is stale against existing 0025; it is not evidence of a new 0026 defect.

## Inventory and history checks

| Revision | Exact tables including `alembic_version` | Exact triggers |
| --- | ---: | ---: |
| 0023 | 64 | 10 |
| 0024 | 65 | 13 |
| 0025 | 66 | 15 |
| 0026 | 72 | 22 |

The existing storage table families total 64 before installation ownership.
0024 adds only `installation_ownership` and its three named triggers. Actual
`0025_search_operation_subject_binding.py` adds the subject-binding table and
the two exact subject-binding triggers. The frozen 0026 `_create_lockout_tables`
at main-plan lines 5979–6090 adds exactly the six names in the appendix; the
three immutable-table UPDATE/DELETE pairs plus one login-evidence UPDATE trigger
give seven additions. The main plan's final clarification places that last
trigger once, not twice.

The storage graph assertion correctly adds 0026 → 0025 → 0024 while retaining
0024 → 0023 and all older explicit edges. Historical assertions do not subtract
from a changing head: the injected downgrade-failure test still starts at 0023
and now compares independently defined 0023 sets. The ownership downgrade test
is explicitly renamed and pinned to 0024, still requests 0023, still expects the
actual forbidden-downgrade error and retained unavailable ownership row, and
now checks exact 0024 tables/triggers. Foundation-to-base exercise still runs
before its final head upgrade. Enrollment's 0023 → 0002 history remains intact;
only its final head expectation changes.

Search `_HEAD=0023`, `_PREVIOUS=0022`, `schema_path`, and the explicit search
downgrade/reupgrade test are untouched. No historical migration source, old
release fixture, explicit downgrade target, or broad revision substitution is
part of this patch.

## Search preservation oracle

The replacement at appendix lines 206–320 is a necessary, scoped reconciliation:
`upgrade_encrypted` really upgrades to the latest main head, so the former exact
all-unrelated-SQL comparison cannot remain byte-identical for 0026's intentional
legacy changes.

The rewrite retains meaningful independent protections:

- Exact set of table names, exact new head, actual nonempty pre-migration source
  bytes, exact incomplete-coverage singleton, empty search projections/sidecar,
  and the exact existing 0025 sidecar object inventory.
- Exact ordered `sqlite_master` rows outside newly added tables and exactly six
  named changed objects: four legacy table definitions and two rebuilt challenge
  indexes. It does not broadly exclude existing legacy indexes or triggers.
- Exact `table_xinfo` preservation for old columns, exact one-column nullable
  TEXT/defaultless append for each marker, NULL markers, unchanged challenge
  columns, foreign keys, index uniqueness/column order/partialness, and old-column
  row projections. All comparisons occur before handle cleanup.
- Exact original backup schema/source bytes and original 0022 backup revision,
  plus final `foreign_key_check` on the upgraded database.

The search fixture intentionally seeds runtime-settings source bytes, not an
owner or legacy authentication rows. Therefore all six new lockout tables are
correctly empty in this fixture, including the epoch table; this does not
contradict 0026 seeding epochs for existing current owners. Its changed-auth-table
row comparisons alone are empty-row controls, not populated authentication-data
preservation evidence.

That last limitation is explicitly covered by the required companion selector
`test_upgrade_preserves_all_legacy_rows_fks_indexes_and_triggers`, read in
`.superpowers/sdd/owner-lockout-migration-test-plan.md` SHA-256
`23ffb875dafa4dc955a27530ee9d8087efa18576ad0c60d5c62784f9e022e856`.
Its `seed_legacy` populates the current owner, unused/consumed grants, sessions,
proposal, preparation, credential, and all four old challenge purposes before
0025 → 0026. Its snapshot compares original-column rows, FKs, index shapes and
all original trigger SQL; its positive expected epoch row distinguishes a real
seeded owner from this empty search fixture. The search reconciliation does not
claim to replace the dedicated suite's constraint/state-shape tests. Structural
comparison is not a claim of byte-identical CHECK SQL for the deliberately
changed table definitions.

## Packaging and finite verification

Actual `apps/core/pyproject.toml:82` already includes 0025. Actual `Makefile:100`
already checks its packaged file, head, subject-binding table and empty rows.
The plan retains each contribution, adds the 0026 force-include once, appends its
file assertion once, changes only that smoke command's head, and adds six-table,
three-marker and empty-run/qualification assertions. `prepared_columns` and
`lifecycle_tables` are already defined before the insertion point. Existing
package metadata, prior migration assets, search coverage, source/resource and
encryption assertions remain intact. No wheel invocation is authorized here.

Count precisely: the four runtime commands contain **20 explicit selector paths
which expand to 22 cases**, not 22 distinct selector paths:

| Gate | Selector paths | Cases from source |
| --- | ---: | ---: |
| Source/package/graph | 3 | 3 |
| Storage current/historical | 5 | 5 |
| Migration-state verifier | 8 | 10 |
| Search/timer/dedicated preservation | 4 | 4 |
| Total | 20 | 22 |

Only the unexpected-search-table verifier has three parameter values; other
listed bodies have no parametrization. This is a source-derived count, not an
actual collection claim. ROOT must record actual collection and terminal results.
The newly renamed ownership selector and not-yet-created dedicated migration
selector correctly require the planned source staging. Groups are finite and
use the declared 180-second parent bound. The deploy selector reads the migration
graph, not installed lifecycle/native state. A missing 0026 file is a schema/head
dependency failure, not behavioral recovery RED.

Narrow acceptance ends at these seven-file inventory/package test edits. The
main migration, consumer behavior, canonical-consumer appendix, ordinary new-login
qualification, family gates and overall recovery acceptance remain separate.
