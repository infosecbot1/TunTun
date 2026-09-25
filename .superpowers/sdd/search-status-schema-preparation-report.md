# Search Status schema patch preparation

2026-09-23. **SOURCE PREPARED ONLY — NOT EXECUTED / NOT PASS.**

No migration or collected test target was created. No Python/import, Alembic,
SQL, test, Ruff, mypy, Node, network, installation, installed database, device,
credential or Git-write operation was run. The main profile author retains sole
runtime ownership. All three output artifacts were written with apply_patch.

## Artifacts and absent targets

Worktree:
`/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`

Each `.patch` contains one apply_patch Add File payload. Resolve its relative
target against this worktree, not the outer workspace. The test artifact was
authored first; the migration artifact is a prepared candidate, not adopted
production code or evidence of a completed RED/GREEN cycle.

| Artifact | Target, still absent | Prepared source lines | SHA-256 |
| --- | --- | ---: | --- |
| `search-status-schema-tests-prepared.patch` | `tests/integration/search/test_search_status_schema.py` | 765 | `552e677ad6bde605d3d2fa995fcd9f326d32015b5c9e46f019074e03fc91e357` |
| `search-status-schema-migration-prepared.patch` | `apps/core/migrations/versions/search_status_lifecycle.py` | 204 | `211b4efb7a576ef91bda83cf5c02d775d0a84069b22a92c5d55c87ad5ebfe95a` |

Target absence was checked before authorship and again in source result 809949.
There is no historical RED, collected-case total or runtime-success claim.
Neither frozen future repository tests nor any existing caller was edited.

## Authoritative design and graph

Read the full preparation brief, accepted repository blueprint (all 1160 lines),
design acceptance, blueprint brief and persistence preflight. The accepted
blueprint hash remains
`b5f415f9fedf9ba5ef679c3960484ee139447a752b7049b3f287a01d85bece10`.

The static revision/down_revision scan in 3501c6, repeated immediately before
migration-patch authorship in a7cf6d, shows one linear 0001–0022 chain. The
accepted sole predecessor is `0022_owner_approval_evidence`, parent
`0021_child_memory_locators`; its freshly checked SHA-256 is
`9eed68e335539cb88039dcae9b945bd904829fc5b14a4841226df30b7bc6c72d`.
The candidate revision is exactly `search_status_lifecycle_v1` over that parent.
Actual adoption must recheck the graph and obtain sole migration-writer/runtime
ownership; this preparation does not reserve a later changed graph.

## Selected real harness and source inspection

- `tests/integration/storage/test_owner_approval_evidence_migration.py` is the
  local precedent for predecessor setup, synthetic seed rows, raw SQLCipher
  shape assertions, exact schema/row preservation, round-trip downgrade and
  transactional migration failure injection. Read completely. Its hash is
  `63880a3e0ccb6c9a947b4f7a7435fa35d4cd584232cb197174b335ce6ef837f1`.
- `apps/core/migrations/env.py` uses the actual qualified SQLCipher connection,
  BEGIN IMMEDIATE and transactional DDL. Read completely; hash
  `abeb8267c5fe509a69e66501d96e4f028a7bd1d4c2cce33b7e9855e1b18f8886`.
- `apps/core/src/tuntun_core/adapters/sqlcipher/migrations.py` was fully read
  across e82225 and 6ea451. Its existing `upgrade_encrypted` is used by the
  predecessor-to-head smoke test, including its real encrypted pre-migration
  backup. No second migration mechanism is introduced. Hash:
  `b852a9e9984dd895b83ff5805d7b7e19699c852fe588131c1954f5e88152b08d`.
- `tests/integration/storage/test_migrations.py` supplied the actual encrypted
  backup example, Config setup and relevant current-head assertions. The source
  was inspected in selected ranges, not represented as a complete 4570-line read.
- Read `tests/conftest.py`, `tests/integration/storage/conftest.py` and the
  existing `tests/integration/search/test_search_consent_migration.py` to avoid
  inventing fixture availability. The new file owns its own narrow scratch
  fixture; it does not import a sibling conftest or future repository module.
- Inspected adjacent accepted migrations 0021/0022, foundation migration 0001,
  the frozen `runtime_settings` schema, and `open_sqlcipher` connection setup
  (`isolation_level=None`, `foreign_keys=ON`).

The fixture creates a private tmp directory, upgrades its synthetic SQLCipher
database to the exact predecessor, and inserts preserved `runtime_settings`
rows under actual route, receipt, revocation, budget-binding and unrelated
prefixes. Their payloads are explicitly synthetic/non-authentic JSON: they
prove that schema migration does not parse, rewrite, bless or backfill retained
source data, not that repository source authentication works. Existing source
indexes and UPDATE/DELETE tripwire triggers are preserved by exact schema
snapshots. No installed/user data is opened.

One module-scoped scratch head database supports the constraint cases; each
test opens a real SQLCipher connection with an explicit BEGIN and rolls it
back/closes it. Migration/backup/rollback/round-trip tests create their own
private databases. There is no process, async factory or provider setup.

## Prepared schema

The migration follows blueprint section 2 exactly:

- Four tables, two named partial descending-order indexes, one explicit
  incomplete coverage marker with both installation counts NULL; no projection
  rows, backfill, legacy installation or source rewrite.
- All 16 UUID columns carry the exact BLOB/nonzero/16-byte constraint, including
  explicit nullable wrappers. All three timestamp columns require text length
  and byte length 27; canonical calendar round-trip remains repository work.
- Exact integer stored-class and bounds/version checks; paired household
  pointer shape; phase, validation, cleanup, context-session minimization and
  receipt→route→reservation dependencies.
- Exact new/legacy NULL discrimination, particularly `phase IS NOT NULL` in
  the new-index branch; legacy operation/sequence/phase/validation stay NULL.
- The specified unique constraints and sole current→household RESTRICT FK;
  no fabricated source FK and no index→current cascade.
- Audit receipt UUID slot remains enforced NULL. It neither chooses Gate B
  policy nor creates audit evidence.
- Downgrade drops only these two indexes and four tables, in dependency-safe
  order; pre-existing tables are not deleted or rebuilt.

Only two small shape helpers avoid repeating the 16 UUID and three time
predicates. No framework, metadata registry or current application model edit.

## Prepared test matrix

There are 22 test functions with parametrized field/value cases, not a claimed
collected test count. Source review covers:

| Obligation | Prepared evidence |
| --- | --- |
| Predecessor upgrade / first genuine RED | Exact missing-table assertion after the real existing encrypted upgrade harness; expected new revision only after that assertion. |
| Initial state / no backfill | Exact single incomplete marker, three empty projection/index tables, unchanged full persisted source rows and pre-existing sqlite_master entries. |
| Backup / reverse migration | Encrypted backup reopens at predecessor with exact rows/schema; downgrade removes only own schema; re-upgrade is incomplete and empty again. |
| Transactional DDL | Inject after real create/drop of route-index table; compare complete schema, source rows and revision after the failed transaction. |
| Exact shape | PRAGMA table_info, index_list/index_info/index_xinfo and foreign_key_list verify every column/type/nullability, primary/unique key, partial-index order and sole FK. |
| All UUID fields | Wrong type, short/long/empty/nil BLOB, required NULL; inspect exact per-column check to avoid a nullable audit field passing solely through its separate enforced-NULL constraint. |
| All timestamp fields | Reject wrong stored type/length, multibyte and hidden-NUL suffix; accept shape-only invalid calendar text to avoid claiming nonexistent SQL calendar validation. |
| Integer fields | Negative, noninteger real, nonnumeric text, BLOB and invalid NULL storage; coverage version/baseline and binary flags additionally reject unsupported integer values. |
| Coverage state | Complete requires both nonnegative integer counts; incomplete requires both NULL; malformed discriminator rejection assertions and valid singleton/complete examples are included. |
| Household pointer | Reject unpaired pointer/sequence and zero/greater-than-watermark current sequence; allow empty zero watermark and paired positive shape. |
| Current state | Phase allow-list, validating marker, answer/rejection receipt requirement, receipt→route→reservation, cleanup terminal restriction, and audit slot. |
| Context minimization | Every active phase accepts non-NULL session and rejects NULL; every terminal phase accepts NULL session and rejects non-NULL, from otherwise valid SQL shape. |
| New/legacy index | Reject each missing new discriminator including phase=NULL; reject every non-NULL legacy annotation; include multiple valid legacy rows and new/answered/rejected representatives. |
| Uniqueness / FK behavior | Conflicting current/index IDs and household sequence reject; orphan current and parent delete reject; retained route index survives current/household removal because there is intentionally no such FK. |
| Storage versus input admission | Numeric text and Python bool can bind as stored integer, and INTEGER PRIMARY KEY may allocate singleton=1 for a bound NULL. Tests assert the resulting stored shape, not a fictional prebinding Python-type gate. |

The accepted schema's SQL checks are not authorization, source authenticity,
pointer/current equality proof, transition ownership or the repository's exact
Python primitive checks. The tests explicitly do not substitute for those.

## Separate adoption and genuine RED/GREEN sequence

1. Root authorizes actual two-path adoption and a sole runtime/migration writer;
   recheck unchanged graph/head/hash and absent target paths.
2. Apply only the test payload first. Execute from the worktree using the
   existing `.venv`:

   `.venv/bin/python -m pytest tests/integration/search/test_search_status_schema.py::test_upgrade_creates_only_incomplete_schema_and_preserves_sources -q -m 'not live_cloud and not reachy_hardware' --tb=short`

   Require genuine missing-schema assertion failure, not fixture/import/setup
   failure. No such command ran during this preparation.
3. Apply the reviewed migration payload and independently released narrow
   existing-test caller updates below. Run the full named new schema module,
   inspect its terminal outcome, then the relevant existing migration tests.
   Ruff/format/static checks also remain unexecuted and required after adoption.
4. Independent review/root acceptance must distinguish schema completion from
   source installation/repository/producer integration. Do not collect the
   prepared future persistence module while its repository imports are absent.

## Existing caller follow-up inventory (not edited or included in patches)

Root requested this inventory; those paths require a separate exact release.

`tests/integration/storage/test_migrations.py`:

- Lines 122–137: add the four new table names to EXPECTED_HEAD_TABLES and update
  its exact count from 60 to 64; retain the frozen foundation EXPECTED_TABLES.
- Lines 288–295: current-head test name and get_heads expectation need the new
  revision plus its explicit 0022 parent assertion. Preserve every historical
  0022→0021 and older link assertion.
- Current-head tuple assertions at 402, 434, 485, 2040 and 2117 must follow the
  adopted new head; these tests deliberately migrate to head.
- Migration-state verifier calls/expected database_head at 1780/1782, 1802,
  1826, 1844, 1869/1871, 1897, 1933 and 1960 likewise need the new main head.
  Existing experimental-search namespace tests describe a distinct feature;
  do not turn ordinary Search Status into experimental-search activation.
- EXPECTED_HEAD_TABLES consumers at 1766 and 2037 should remain exact; do not
  weaken them to subset assertions to hide the new schema.

`tests/integration/storage/test_owner_approval_evidence_migration.py`:

- Keep `_HEAD = "0022_owner_approval_evidence"` and predecessor0021: these are
  historical migration targets, not main-head constants to replace.
- Source inspection found `command.upgrade(..., "head")` at 202, 252, 277, 437
  and 467 while the round-trip test at 255 requires historical `_HEAD`. After
  adding a later migration, explicitly pin those historical setup/upgrade
  invocations to `_HEAD` under separately released ownership; do not change the
  historical constant to the new head. Root was notified with exact locations.

Prepared repository persistence predecessor0022 remains unchanged. No caller
update was attempted here. Exact line numbers are current source observations,
not authorization or proof that every future broad-suite caller is covered.

## Remaining full-scope work

Actual schema adoption and verification are pending. Even a later schema PASS
does not finish Task 3 or Phase 1: authentic repository and exhaustive source
installation, allocation/CAS, actual reservation/route/receipt/removal ownership,
private permit/UoW acknowledgement fences, restart/cleanup production wiring,
Gate B/Task 4 source policy and actual failure/decision audit, owner reader/API/UI,
and the full real synthetic writer/consumer/recovery matrix remain required.
