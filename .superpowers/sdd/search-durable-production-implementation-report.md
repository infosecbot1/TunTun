# Durable production subject binding — source checkpoint

Date: 2026-09-24

Status: source implementation complete; ROOT runtime gate pending.

## Implemented

- Added migration `0025_search_operation_subject_binding` after
  `0024_installation_ownership`, with the immutable authenticated sidecar,
  target index, ownership-preserving delete trigger, and evidence-safe downgrade.
- Added the private SQLCipher subject-binding codec/repository. It freezes the
  configured budget-evidence root/key ID, authenticates every persisted field,
  parses exact storage types, and optionally proves the canonical route subject.
- Wired `SqlSearchStatusRepository` to require a real captured subject after the
  unchanged process guard, insert the sidecar before `search_status_current` in
  the original transaction, and include the sidecar in operation-ID collision
  detection.
- Added mandatory sidecar authentication to `_household`, `_index`,
  `_validate_index_owner`, `_prove`, route binding, and both route-removal
  inventories. Legacy index rows remain keyless and are not backfilled.
- Required an empty sidecar for fresh legacy-index installation. No erase method,
  terminal-current writer, restart takeover, optional bypass, or process-binding
  change was added.
- Registered migration 0025 in the wheel, updated only the current schema head,
  and extended physical Makefile line 100 with the migration asset/head/table
  assertions while retaining its literal tab and final continuation.

## TDD evidence and runtime status

- RED was supplied by ROOT immediately before dispatch:
  `ROOT4c10a2/session33021`, one failure and one warning in 1.21 seconds, with
  `DID NOT RAISE` at the intended selection projection. I did not rerun it.
- GREEN and all other runtime gates are intentionally unrun. The dispatch reserves
  imports, formatting, linting, migrations, tests, fixture conversion, and full
  acceptance to ROOT after this source checkpoint.
- The stricter production paths are expected to fail against unconverted fixtures;
  I did not weaken them or fabricate subject/capture evidence to accommodate those
  fixtures.

## Source hashes

Before checkpoint (new files were absent):

- `526527e9718a6bd0b128715e98d854a25467ae19be22077a044b3cdddd999808`  `Makefile`
- `38a803c96990f18fee684f000aae6ad85f2bda0486ab4c7089b088c9febee887`  `apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py`
- `a3fb8d5b11cb82230da373d66ddc118b5bde668dda30e12198acb948560a88bb`  `apps/core/pyproject.toml`
- `dc1dd912c0372028f6678247aefebc700a05fc529e7e6955bfd0a9fe2dfd07cb`  `tests/integration/search/test_search_status_schema.py`

After source edits:

- `c74adcda7b4aeca3ac8379d214bdd312a11234aeece7b90256d29a8f5a15b034`  `apps/core/migrations/versions/0025_search_operation_subject_binding.py`
- `b41e7690504ddb5dd7187870969804b5f6a015046e96ec35f67aa9aff82e861b`  `apps/core/src/tuntun_core/adapters/sqlcipher/search_subject_bindings.py`
- `aba4d6a781e5c77e13a995bb6c1781a0ab52d30aca8a3cd3f73d4bcea456bdf0`  `apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py`
- `b8643b0e32fc152a7ef48a9336faacb2addfa7365a97c389339bbe92564b3af3`  `apps/core/pyproject.toml`
- `474110a54996574ed856e5ac1f4f139bc13ec14789e8c39b70b2d7d3907244c6`  `Makefile`
- `066ff41761a4271ee89f65ff55321f5af685a7a16ecc5b6f17b3f489d64d2980`  `tests/integration/search/test_search_status_schema.py`

## Self-review

- Confirmed `require_start_process` remains in its original location and is still
  called exactly once before the new mandatory-subject denial.
- Confirmed sidecar insertion follows household creation when needed and
  immediately precedes current-row insertion, so sidecar/current/watermark and
  candidate acknowledgment retain the original transaction boundary.
- Confirmed all seven required reader/binder insertion points are present and the
  two inventory helpers are instance methods.
- Confirmed the existing owned-route removal path never deletes or rewrites the
  sidecar; the migration trigger rejects deletion while a current or index owner
  remains.
- Confirmed Makefile changes are confined to physical line 100 and preserve the
  existing four-member `search_status_` prefix assertion.
- Confirmed `_HEAD` and historical 0023 expectations remain unchanged; only
  `_CURRENT_HEAD` moved to 0025.
- Performed only read-only source inspection, a beforeimage diff, status checks,
  and SHA-256 calculation. No import, formatter, linter, migration, test, recipe,
  install, network, native-auth, or Git-write command was run.

## Concerns / mismatches

- No design ambiguity or source mismatch encountered.
- Full-slice acceptance remains pending ROOT's comprehensive production/migration
  tests and positive fixture conversion. This checkpoint makes no green or release
  claim.
- No Git commit was created.

## Follow-up source checkpoint: schema preservation and strict typing

ROOT supplied fresh post-implementation evidence before this fix:

- Genuine baseline `b465ba`: 30 passed.
- Broader run `ebbf4d`: 350 passed, 1 failed. The sole failure was the existing
  schema-preservation comparison treating the six intentional 0025 sidecar
  objects as historical-schema drift.
- Strict run `f1afdf`: exactly two redundant-cast findings in the codec's inline
  exact-type predicates.

Applied only the authorized source changes:

- Removed `cast(bytes, value)` from the `len` predicate and `cast(int, value)`
  from the positive-range predicate. The casts after `_require` remain because
  the custom guard does not provide type narrowing to the checker.
- Kept the existing `_source_rows` equality, historical filtered-schema equality,
  backup equality, and full historical 0023 assertions. The head-upgrade filter
  now permits only objects whose `tbl_name` is exactly
  `search_operation_subject_bindings`.
- Added an exact six-object `(type, name, tbl_name)` assertion for the sidecar:
  its table, two SQLite autoindexes, target index, and two triggers. Added an
  explicit zero-row assertion for the new table. No prefix or unrelated-schema
  filtering was introduced.

Follow-up hashes:

- Before: `c2630bc8a3c52b7ad10c28cd79bf1d27a3efc7a1fec8d7b2c9183d8278b695c6`
  `apps/core/src/tuntun_core/adapters/sqlcipher/search_subject_bindings.py`
- After: `c7014a60fa27ab58140985b9f58b7a85971c647176da07e61d7a04205606da05`
  `apps/core/src/tuntun_core/adapters/sqlcipher/search_subject_bindings.py`
- Before: `066ff41761a4271ee89f65ff55321f5af685a7a16ecc5b6f17b3f489d64d2980`
  `tests/integration/search/test_search_status_schema.py`
- After: `95a4fd31b4f0f86b979b38815c6bddda565d212d22ece68aa45eb044b4d8eb7f`
  `tests/integration/search/test_search_status_schema.py`

No runtime, import, formatter, linter, migration, recipe, or test command was run
for this follow-up. ROOT owns the covering schema test and strict reruns. No green
claim is made from these source edits, and no other source path was changed.
