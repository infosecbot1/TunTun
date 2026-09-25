# Task review: child-memory record-time canonical UTC correction

### Spec Compliance

- ✅ Spec compliant for the diff-verifiable scope. `apps/core/migrations/versions/0020_child_memory_record_auth.py:36`-`51` retains the 27-character, six-microsecond UTC shape, explicitly constrains years to `0001`-`9999`, rejects failed parses with `COALESCE(..., 0)`, and uses a normalized whole-second round trip to reject invalid calendar and clock values. `tests/integration/storage/test_child_memory_record_authority_migration.py:583`-`610` exercises invalid year/month/day/non-leap-day/hour/minute/second inputs for both `approved_at` and `valid_until`; lines `613`-`639` preserve valid extreme years, leap day, and exact microseconds; lines `642`-`666` preserve nullable, past, and future `valid_until` values without imposing an ordering/lifetime rule. The incremental diff changes no revision identifier, relationship, trigger, deletion, downgrade, or backfill code.
- ⚠️ Cannot verify from diff: the brief additionally requires the application replacement path to retain already-past and NULL target deadlines (`.superpowers/sdd/child-memory-record-time-fix-brief.md:25`-`26`). The new positive test at `tests/integration/storage/test_child_memory_record_authority_migration.py:642`-`666` verifies direct encrypted-schema insertion and storage, not replacement behavior. The report says the unchanged child-decision regression passed and claims replacement retention (`.superpowers/sdd/child-memory-record-time-fix-report.md:53`-`64`, `88`-`92`), but that unchanged test is outside this diff. The controller should confirm that the existing replacement test explicitly covers both past and NULL target deadlines; add one focused case only if it does not.

### Strengths

- `apps/core/migrations/versions/0020_child_memory_record_auth.py:37`-`51` is a minimal correction inside the existing helper: it avoids a new migration or cross-migration abstraction and keeps microseconds out of SQLite date arithmetic, so the stored canonical value remains byte-for-byte intact.
- `apps/core/migrations/versions/0020_child_memory_record_auth.py:48`-`49` handles both subtle SQLite failure modes: the explicit year domain excludes year zero, while `COALESCE` converts parse failure from SQL NULL into a false CHECK predicate.
- `tests/integration/storage/test_child_memory_record_authority_migration.py:583`-`639` uses the real encrypted migration fixture and symmetric parameterization across both timestamp fields, with negative domain cases paired with leap-day/extreme-year positive controls.
- `tests/integration/storage/test_child_memory_record_authority_migration.py:642`-`666` directly demonstrates that the correction does not accidentally create `valid_until > approved_at` or non-NULL lifetime policy.

### Issues

#### Critical (Must Fix)

- None.

#### Important (Should Fix)

- None.

#### Minor (Nice to Have)

- `.superpowers/sdd/child-memory-record-time-fix-report.md:48`, `60`, `63`-`64`: both GREEN runs contain a `LangChainPendingDeprecationWarning`. The report identifies it as pre-existing, so it does not indicate a defect in this correction, but non-pristine test output can conceal newly introduced warnings. Resolve the dependency migration or add a narrowly justified warning filter in the owning test configuration when that warning is next touched.

### Assessment

**Task quality:** Approved

**Reasoning:** The validation is compact, NULL-safe, and covers the required canonical calendar/clock domain for both fields without changing retention policy or unrelated schema behavior. Approval is subject only to the controller's diff-external confirmation that the existing replacement test covers past and NULL deadlines; the sole code-quality issue is pre-existing warning noise.

**Review check:** Read the supplied incremental diff once and did not rederive it with Git, inspect changed files separately, or rerun the reported 182-case suite; no additional diagnostic was needed because the code and reported focused results resolved the implementation questions.
