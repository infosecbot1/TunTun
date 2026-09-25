# Search Status schema source preparation — bounded release

2026-09-23. Prepare deployable source/test patch artifacts ONLY. Do not create
the actual migration or collected test file, import/run anything, or change head.
The source adoption/runtime step follows independently after current profile
correction acceptance and an explicit sole-runtime/migration-author handoff.

Root reread accepted blueprint b5f415f9 schema/ownership sections5f6e56/80400a
and design acceptance ae366c. Concrete schema was adopted by
search-status-task3-design-acceptance.md; its enforced-null audit reference
does not choose Gate B policy. Current full revision/down_revision graph80400a
is linear0001 through0022_owner_approval_evidence; its parent0021 and actual
head file SHA9eed68e335539cb88039dcae9b945bd904829fc5b14a4841226df30b7bc6c72d
were rechecked ae366c. No second migration writer is authorized.

## Required outputs and exclusive ownership

Own only these new artifacts under .superpowers/sdd/:
- search-status-schema-migration-prepared.patch
- search-status-schema-tests-prepared.patch
- search-status-schema-preparation-report.md

Patches target two currently absent paths:
apps/core/migrations/versions/search_status_lifecycle.py
tests/integration/search/test_search_status_schema.py

No actual source/test/migration changes yet. Write artifact files using
apply_patch; preserve every other dirty file. No Git writes/network/installs/
Python/import/tests/Ruff/mypy/SQL/Node/installedDB/native/browser/robot/VPN/
Keychain/credentials/ceremony or child agents. Shell reads/hash/diff allowed.

## Scope and acceptance

Read entire accepted search-status-task3-repository-blueprint.md plus
search-status-task3-design-acceptance.md. Source-inspect current migration graph
and adjacent approved migrations, migrations.py/conftest/existing migration
tests to use the real scratch SQLCipher migration harness without invented APIs.
Do not modify the frozen future repository persistence tests. Their absent
repository imports must not be collected to test this narrower schema.

Migration exact revision search_status_lifecycle_v1, parent actual accepted
0022 only while graph unchanged. Implement exact four-table schema +2partial
indexes +one incomplete coverage row from blueprint section2, including EVERY
UUID BLOB nonzero16-byte constraint, timestamp27-byte shape, exact integer
checks, null-discriminated new/legacy route shape, state/phase/cleanup/source
constraints, uniqueness and specified FK. No source rewrite/backfill, data
installation, audit sidecar, retention expansion or implicit complete marker.
Follow local downgrade convention; only reverse your schema, never delete or
rebuild pre-existing source/accounting tables. Do not add unnecessary helpers
or framework. SQL constraints shape data; repository proof is still required.

Prepare focused real scratch migration tests FIRST, separate patch. They must
run without any future repository module/imports and first fail genuinely on
missing schema before migration adoption. Cover predecessor->newhead and initial
incomplete marker/no projection rows; no rewrite/backfill of persisted existing
source rows; table/index/FK/uniqueness shape; invalid UUID types/length/zero,
timestamp byte shape, negative/noninteger sequence/revision, coverage null
shapes, phase/validation/cleanup restrictions, terminal vs active context-session,
receipt->route->reservation dependencies, enforced-null audit slot, and mandatory
new-vs-legacy NULL predicates including new phase=NULL SQL-CHECK loophole.
Include valid starting/terminal and legacy/new index representatives so tests
do not simply reject everything. Test only documented SQL shape constraints:
calendar roundtrip, exact Python bool/int admission, authenticated sources,
atomic repository ownership and phase transitions belong to repository/writers.
Do not expect SQLite affinity to preserve the prebinding Python storage class.

Report exact selected source fixtures/harness, targets absent, predecessor hash,
test matrix and patch hashes. State NOT EXECUTED / NOT PASS. No historical RED
claim; main runtime owner will first apply tests, observe genuine missing-schema
RED, then apply migration, run gates/review after separate source release.
This work does not complete Task3: authentic repository/source installation,
producer fencing, actual startup/cleanup, GateB/Task4, owner reads/UI all remain.

