# Child-trial consent migration audit

Read-only audit at `f779ee813929fdcf142d4adc681d2704c83f3a09` (2026-09-20).
No migration or test was executed.

## Verdict and one design blocker

The proposed `0016` technique is appropriate: rewrite only the
`consent_receipts` `CREATE TABLE` text, increment `schema_version`, restore
`writable_schema`, and validate the database. A batch rebuild is the wrong tool for
this change because two already-populated child tables point at this parent.

One point must be resolved before implementation. The repair map requires the
**exact** expected old/new schema text, but the two precedents do not provide that:
`0014` checks two substrings and uses unrestricted `replace`
(`apps/core/migrations/versions/0014_argon2id_human_credentials.py:75-98`), while
`0015` checks fragment counts and replaces one occurrence
(`apps/core/migrations/versions/0015_owner_action_sessions.py:79-102`). Moreover,
the packaged dependency bounds allow multiple SQLAlchemy/Alembic versions
(`apps/core/pyproject.toml:5-16`), even though the current lock selects Alembic
1.19.1 and SQLAlchemy 2.0.52 (`uv.lock:15-27,1257-1265`). A byte-for-byte full-DDL
guard can therefore reject a legitimate older database unless the supported
production `0015` DDL is frozen.

Before coding, capture the `sqlite_master.sql` emitted by every supported shipped
`0015` artifact and encode an explicit allowlist of exact legacy strings (and their
exact upgraded counterparts), or formally narrow the requirement to an exact
semantic inventory. Do not call a mere `substring in current_sql` check “exact.”
The rest of the design is not blocked.

## Facts verified from the current tree

- `0002` defines 14 receipt columns, four outgoing subject/household FKs, the
  `(household_id, subject_id, purpose, created_at)` unique constraint, and all
  current checks (`0002_profiles_consent_enrollment.py:77-128`). The closed purpose
  check contains eight values (`:96-100`). No later migration changes this parent.
- The named parent index is
  `ix_consent_subject_purpose_time(subject_id,purpose,created_at)` (`0002:354-358`).
  The primary key and four-column unique constraint also create SQLite autoindexes;
  preserving only the named index is not a complete assertion.
- The incoming references are exactly
  `enrollment_sessions.consent_receipt_id -> consent_receipts.id`
  (`0002:223-247`) and
  `biometric_templates.consent_receipt_id -> consent_receipts.id` (`0002:248-272`).
  `0003` subsequently batch-rebuilds both child tables while adding enrollment
  binding fields (`0003_biometric_template_enrollment_binding.py:12-38`), so
  preservation tests must snapshot the actual `0015` child schemas/FKs, not infer
  them only from `0002`.
- The existing general guardian-pair check is **not** sufficient for the new
  purpose (`0002:117-120`). With a non-null guardian and NULL
  `guardian_generation`, its second disjunct evaluates to SQL NULL, and SQLite
  accepts a CHECK whose result is NULL. The two durable-memory checks have the same
  NULL hole (`0002:108-115`). This repair should not silently broaden into changing
  those historical checks, but the new child-trial check must close the hole for
  its own rows.
- Production migration execution is transactionally suitable. SQLCipher opens in
  DB-API autocommit mode with foreign keys enabled (`connection.py:473-510`), while
  both the normal upgrade wrapper (`migrations.py:527-539`) and Alembic environment
  (`migrations/env.py:14-39`) establish one explicit `BEGIN IMMEDIATE`; Alembic is
  configured with `transaction_per_migration=True` and `transactional_ddl=True`.
  Thus `UPDATE sqlite_master`, `schema_version`, and the Alembic revision update
  roll back together on an integrity failure. That is an important property to
  test, not an excuse to omit the test.
- `tests/identity_support.py` is not an encrypted Alembic migration fixture despite
  the `migrated_sqlcipher_engine` name. It uses a plain `sqlite+pysqlite` engine and
  manually invokes selected migrations inside `engine.begin()`
  (`tests/identity_support.py:3628-3695`). It must apply `0016` after `0015` and its
  companion teardown must downgrade `0016` before `0015` (`:3658-3684`), but it
  cannot prove SQLCipher/Alembic rollback behavior. Keep those proofs in
  `tests/integration/storage/test_migrations.py`, whose fixture runs real encrypted
  `command.upgrade(..., "head")` (`tests/integration/storage/conftest.py:23-39`).

## Exact bounded rewrite contract

Use frozen constants, never import `0002` or live metadata. For each allowed legacy
DDL, derive exactly one upgraded DDL by replacing one exact purpose CHECK with the
nine-value version and inserting exactly one new CHECK. The new expression should
be equivalent to:

```sql
CHECK (
  purpose!='private_beta_child_trial' OR
  (guardian_id IS NOT NULL
   AND guardian_generation IS NOT NULL
   AND guardian_generation >= 1
   AND actor_id=guardian_id)
)
```

`guardian_generation IS NOT NULL` is mandatory; `>= 1` alone passes NULL under
SQLite CHECK semantics. `guardian_id IS NOT NULL` also makes `actor_id=guardian_id`
two-valued because `actor_id` is already NOT NULL. Do not add an expiry requirement:
the proposed authority contract explicitly permits a non-expiring receipt.

The helper should, before mutation:

1. Require a string schema and exact match to one allowlisted expected DDL.
2. Require the old purpose fragment exactly once and the new purpose/check fragments
   zero times (inverse requirements on downgrade).
3. On downgrade, first refuse if
   `SELECT 1 FROM consent_receipts WHERE purpose=? LIMIT 1` returns any row; do not
   filter on `granted`, expiry, or current pointers.

During mutation, use `replace(..., ..., 1)`, require the result differs, update only
the one `type='table' AND name='consent_receipts'` row, require one affected row,
re-read it and require exact equality to the computed DDL, then increment
`PRAGMA schema_version` by exactly one. `PRAGMA writable_schema=OFF` belongs in
`finally`; after the `finally`, require it reads back as `0`. Only then accept exact
`PRAGMA integrity_check == (("ok",),)` and an empty `PRAGMA foreign_key_check`.
All exceptions should be stable `RuntimeError`s specific to schema shape, downgrade
refusal, integrity, or FK failure.

## Required migration tests

Keep this matrix in `tests/integration/storage/test_migrations.py`; it is sufficient
without a broad migration-suite rewrite.

1. **Graph and exact success path.** Assert the only head is `0016`, its predecessor
   is `0015`, upgrade a real SQLCipher DB from `0015`, and assert revision `0016`.
   Compare the entire pre/post table SQL against the one allowed transformation;
   assert the old fragment is absent, each new fragment occurs once, and
   `schema_version == old + 1`.
2. **NULL and malformed guardian matrix.** Seed valid household, guardian, and
   subject rows, then direct-insert child-trial receipts. Accept both granted and
   revoked rows with guardian generation `1` and both NULL/non-NULL expiry. Reject,
   independently: guardian NULL, generation NULL with guardian non-NULL, generation
   `0`, negative generation, and `actor_id != guardian_id`. The explicit
   guardian-non-NULL/generation-NULL case is the regression test for SQLite's NULL
   behavior. Do not assert that SQL can identify K2/N1 or the current guardian.
3. **No rebuild / preservation.** Before upgrade, seed one ordinary receipt and
   child rows in both `enrollment_sessions` and `biometric_templates`. Snapshot and
   compare after upgrade: all row values/counts; `consent_receipts` table rootpage;
   `PRAGMA table_info`; all outgoing FKs; all `PRAGMA index_list` rows and per-index
   columns/rootpages (named plus autoindexes); both child tables' exact SQL and FK
   edges; and their rows. Assert the named index remains exactly
   `(subject_id,purpose,created_at)`.
4. **Clean downgrade/re-upgrade.** With no ninth-purpose history, downgrade to
   `0015`, require exact original DDL, revision, `schema_version + 1`, preserved rows,
   indexes, rootpages, incoming/outgoing FKs, `integrity_check == ok`, and empty
   `foreign_key_check`; then re-upgrade and repeat. This proves reversibility without
   reconstructing the table.
5. **Lossless downgrade refusal.** Parameterize `granted` as `1` and `0`, create one
   child-trial row at `0016`, and attempt downgrade to `0015`. Assert the stable
   refusal, revision remains `0016`, schema text and `schema_version` are unchanged,
   the row remains byte-for-byte, and `writable_schema == 0`. Include the revoked row
   even when it is absent from the subject's current-pointer blob.
6. **Upgrade guard is pre-mutation.** At `0015`, use `writable_schema` only in the
   fixture to make each of these separate shapes: altered purpose list, already
   nine-value list without the new check, and duplicate legacy purpose fragment.
   Upgrade must refuse with the schema-shape error and leave exact SQL, revision,
   `schema_version`, rows, and `writable_schema` unchanged/off.
7. **Downgrade guard is pre-mutation.** At `0016` with no ninth-purpose rows, alter
   or remove only the new guardian check in the fixture. Downgrade must refuse and
   preserve exact schema/revision/version. This catches a dangerous implementation
   that blindly replaces whatever fragments happen to be present.
8. **Post-rewrite rollback.** On a real SQLCipher DB at `0015`, arrange a committed
   FK violation in fixture setup with FK enforcement temporarily disabled, restore
   enforcement, then upgrade. The migration should rewrite, fail its final
   `foreign_key_check`, and the outer `BEGIN IMMEDIATE` must roll back both schema
   text and `schema_version`; revision remains `0015` and `writable_schema` is off.
   A second focused fault-injection test should raise on the integrity helper after
   the schema update to prove the same rollback path independently of SQLite's
   diagnostic contents.
9. **Finally-path cleanup.** A small helper-level fault test should raise once on
   the `UPDATE sqlite_master` call and once on the `PRAGMA schema_version=...` call;
   in both cases record that `PRAGMA writable_schema=OFF` was attempted in `finally`.
   The real-connection rollback test above then proves durable state, while this
   bounded test proves the connection-local cleanup path.

Every successful upgrade/downgrade case should explicitly assert
`PRAGMA integrity_check` and `PRAGMA foreign_key_check`; do not merely trust that the
migration called them.

## Failure and rollback risks to retain in the execution plan

- A full table rebuild can rewrite or temporarily retarget the two incoming FKs and
  change parent/index rootpages. The preservation/rootpage test makes the selected
  no-rebuild technique observable.
- Direct `sqlite_master` editing bypasses normal DDL validation. A fragment-only
  guard can modify an unexpected schema; a successful UPDATE without a one-row
  check can do nothing; failure after UPDATE is safe only because the explicit outer
  transaction rolls back. Each has a test above.
- `writable_schema` is connection-local state, not a durable safety net. It must be
  disabled in `finally` even when UPDATE or `schema_version` fails. Reopening a
  connection and seeing `0` is insufficient by itself, hence the helper-level
  cleanup test.
- `integrity_check` is not a substitute for `foreign_key_check`; the latter is what
  proves both incoming references still resolve. Conversely, checking only FKs does
  not validate CHECK/index/table structure.
- An exact full-DDL guard tied accidentally to the current developer dependency
  versions can strand an otherwise valid shipped database. Resolve the allowlist
  blocker above from packaged production artifacts, not from a freshly generated
  developer DB alone.
- The historical guardian constraints still have their own NULL hole. Fixing them
  in this migration would be a separate data audit and schema-policy change; ensure
  tests prove the new child-trial clause is independently non-NULL-safe rather than
  relying on those older expressions.
