# Approval evidence schema component — Task2B implementation authority

Root authorizes this independently reviewable schema gate within promoted
docs/superpowers/plans/2026-09-21-owner-approval-read.md. Read this whole brief first.
It does not complete Task2: called transactional producer integration remains next.

## Exact ownership

Create:
- apps/core/migrations/versions/0022_owner_approval_evidence.py
- tests/integration/storage/test_owner_approval_evidence_migration.py

Modify only bounded schema expectations/head assertions:
- tests/integration/storage/test_migrations.py

Existing test file exact beforecopy is under
.superpowers/sdd/owner-approval-read-before/tests/integration/storage/test_migrations.py.
The new paths were absent; Alembic ScriptDirectory freshly reports only
0021_child_memory_locators. Reserve0022 for this task.

Workdir: /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition
Use apply_patch; existing venv/SQLCipher/private synthetic test DBs only.
No Git/install/download/network/listeners/browser/realDB/Keychain/credential/
Reachy/VPN/provider/native/process scans. No other source/test/migration edit.
All existing production files remain frozen. No import/use of in-progress
services/actions/approval_evidence.py or its test; schema fixtures use fixed
synthetic bounded payload bytes and cannot claim signature verification.

Root checked all five Task1 contract modules: no DB/migration fixtures or Alembic
runtime use; Task1 edits client and isolated lifecycle tests only. Pure Task2A
does not depend on Alembic. You may run this bounded gate concurrently, but no
broad suite/generator run or production import change without root coordination.

## Required schema

## Realizable DDL (four tables)

Add checked INTEGER source markers default0 to action_proposals and memory_proposals; require typeof='integer' and value IN(0,1). Create `action_approval_request_evidence(request_id TEXT PRIMARY KEY REFERENCES action_proposals(id) ON DELETE CASCADE, request_version INTEGER NOT NULL CHECK(typeof(request_version)='integer' AND request_version=1), payload BLOB NOT NULL, key_id TEXT NOT NULL, mac TEXT NOT NULL, UNIQUE(request_id,request_version))`.

Create `memory_approval_request_evidence` with the same payload/key/MAC columns and PRIMARY KEY(request_id,request_version), CHECK exact integer version=1 under the current source constraint, and FOREIGN KEY(request_id,request_version) REFERENCES memory_proposals(proposal_id,proposal_version) ON DELETE CASCADE. The parent unique index already exists from migration0019. Do not add an unused action-version source column.

Create `action_approval_event_evidence` and `memory_approval_event_evidence`, each with request_id, request_version, record_kind TEXT CHECK(record_kind IN('decision','closure')), payload/key_id/mac and PRIMARY KEY(request_id,request_version,record_kind); composite FK to its corresponding request evidence table ON DELETE CASCADE. This enforces exactly one immutable decision slot regardless of approved/rejected subtype and one separate closure slot. Enforce payload typeof blob and length1..8192, key_id text length8..128, MAC text length44, canonical UUID-length/type checks in every table; parser/repository additionally enforce canonical UUID/base64, signed column equality and timestamp rules. No invented SQL guarantee that JSON-in-BLOB timestamps are independently checked by SQLite.

Add no-update triggers for all four evidence tables; deletion remains allowed for cascade. Migration downgrades drop evidence triggers/events/requests before checked marker columns, preserving source data and unrelated triggers/indexes. Markers are written only by the repository, not caller-visible defaults. Test raw marker/evidence mismatches, real previous-head default0 rows, exact memory-version FK, action version1 check, event-slot uniqueness, tamper, source deletion cascade and actual profile soft-closure separately. Source absent means no reconstructed history. No new production purge subsystem.



## Tests-first execution

1. Add failing tests against private previous-head DB/schema. Observe missing
   evidence tables/columns or exact expected-head assertion as RED, not missing
   Python imports. Then implement the migration.
2. Use the existing0021 migration/tests as structural references, not imports of
   mutable test helpers. Seed minimal valid household/subject/session/action and
   memory parent rows through existing stable fixture patterns. Do not weaken
   their source constraints.
3. Upgrade previous head with real preexisting parent rows: preserve every parent
   value/unrelated trigger/index; marker defaults0; all evidence tables startempty,
   no signatures/backfill. New evidence inserts require real parents and version1.
4. Verify four tables, stored representation checks (SQLite affinity matters),
   size1..8192, key/MAC bounds/canonical forms, request/event uniqueness, unknown
   record kinds, wrong/missing parents, composite memory version FK and exact
   action version1. SQL does not authenticate payload JSON/signatures/timestamps;
   those checks belong to repository/parser. State this honestly.
5. Each table rejects UPDATE. One decision slot cannot contain both approved and
   rejected payloads. Independent closure slot allowed. Parent DELETE cascades
   request and events without restrictive grant/claim/actor/support FKs. This is
   explicit private-fixture schema compatibility, not a production purge worker.
6. Downgrade populated schema to0021: remove only this migration's evidence/
   triggers/markers and preserve parent data/unrelated indexes/triggers. Reupgrade
   restores empty evidence with legacy markers0. Upgrade/downgrade failures must
   retain existing atomicity expectations.
7. Update test_migrations head chain with newhead->0021 while retaining oldchain
   assertions. Add four exact expected tables and four no-update triggers, update
   count accordingly; bounded expected-version fixtures now refer0022 wherever
   they explicitly validate head. Do not blanket-change historical0021 assertions.
8. Tests using open_sqlcipher autocommit must use actual SQLBEGIN/ROLLBACK where
   rollback matters; SQLAlchemy Connection.begin alone is not a physical BEGIN
   for that fixture. Do not suppress constraints or remove parentdata to make
   cleanup pass. Dispose factories/connections before migration/downgrade.

Run focused iterations, then once final:
```sh
.venv/bin/pytest tests/integration/storage/test_owner_approval_evidence_migration.py tests/integration/storage/test_migrations.py tests/integration/storage/test_child_memory_approval_locator_migration.py -q --tb=short
.venv/bin/ruff check apps/core/migrations/versions/0022_owner_approval_evidence.py tests/integration/storage/test_owner_approval_evidence_migration.py tests/integration/storage/test_migrations.py
.venv/bin/ruff format --check apps/core/migrations/versions/0022_owner_approval_evidence.py tests/integration/storage/test_owner_approval_evidence_migration.py tests/integration/storage/test_migrations.py
.venv/bin/mypy --strict apps/core/migrations/versions/0022_owner_approval_evidence.py
```

Write .superpowers/sdd/owner-approval-evidence-schema-task-report.md with exact
RED/GREEN/final command/results/warnings, current3 hashes, source preservation,
self-review/concerns, terminal handles. Return short status. Root independently
reviews exact before-relative changes and fresh covering evidence. No deployment,
new called producer, approval endpoint or full Phase1 acceptance claim.

