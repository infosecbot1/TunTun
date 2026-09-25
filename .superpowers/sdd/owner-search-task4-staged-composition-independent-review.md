# Owner Search Task 4 staged composition independent review

### Spec Compliance

- ✅ **Source-only staged-patch compliant and suitable for promotion to the future
  Task 4 Step 1 application gate.** The patch is limited to the five required test
  modules and contains the specified composition/runtime additions plus exactly the
  five required fixture migrations
  (`owner-search-task4-staged-composition-tests.patch:1`, `:199`, `:273`, `:306`,
  `:339`). This verdict approves only the staged patch artifact; it is not actual
  Task 4, Task 3, full Search, runtime, or release acceptance.
- ✅ Exact composition dependencies are asserted by both equality and identity,
  including the installed `keys`, sole production authority, catalog, household,
  factory, and clock; catalog input identity and the single construction are also
  explicit (`owner-search-task4-staged-composition-tests.patch:57-59`, `:81-84`,
  `:99-112`). The fixed constructor contract independently checked at
  `apps/core/src/tuntun_core/adapters/sqlcipher/owner_search_views.py:68-78` matches
  those names.
- ✅ The future RED is behavioral rather than an import/attribute scaffold failure:
  both future composition symbols use `raising=False`, and `_Search.search` exists
  before the binding assertions execute
  (`owner-search-task4-staged-composition-tests.patch:62-84`, `:87-91`).
- ✅ Split authority and malformed provider defaults must fail before `_Search`
  construction (`owner-search-task4-staged-composition-tests.patch:134-156`,
  `:158-200`). The real catalog builder strictly revalidates the exact document at
  `apps/core/src/tuntun_core/bootstrap/owner_search_catalog.py:19-30`, so the
  deliberately fieldless rejection oracle yields `ValidationError` after binding
  without becoming a sixth fixture migration.
- ✅ The concrete runtime binding is checked without a pre-binding `AttributeError`,
  is distinct from the provider reader, returns the exact empty domain view for the
  valid unmatched query, and performs exactly one rollback
  (`owner-search-task4-staged-composition-tests.patch:247-263`). Search is removed
  from the unavailable tuple while search-status and audit remain fail-closed
  (`owner-search-task4-staged-composition-tests.patch:265-271`).
- ✅ The five baseline fieldless fixtures are exactly the five named occurrences at
  `tests/unit/api/test_owner_read_composition.py:143`,
  `tests/integration/storage/test_owner_read_runtime.py:59`,
  `tests/integration/storage/test_owner_profile_results.py:70`,
  `tests/integration/storage/test_owner_profile_mutations.py:73`, and
  `tests/integration/storage/test_owner_memory_mutations.py:97`; each replacement
  uses the required strict OpenAI-present/Qwen-absent payload
  (`owner-search-task4-staged-composition-tests.patch:23-50`, `:216-243`,
  `:277-304`, `:310-337`, `:343-370`).
- ✅ The patch has no hunk near the malformed FACE-consent witness at
  `tests/integration/storage/test_owner_read_runtime.py:725-729` or the Overview
  partial-read 503 witness at `tests/integration/storage/test_owner_read_runtime.py:767-779`.
- ⚠️ **Cannot verify from source-only review:** runtime RED/GREEN, collection,
  formatting, typing, and Task 3 acceptance. All such commands remain **NOT RUN** as
  required. The current Task 3 source was consulted only for the concrete named
  constructor/rollback contract risk
  (`apps/core/src/tuntun_core/adapters/sqlcipher/owner_search_views.py:68-78`,
  `apps/core/src/tuntun_core/adapters/sqlcipher/owner_search_views.py:153-217`), not
  reviewed or accepted as an implementation.

### Strengths

- The catalog spy delegates to the real validator while retaining exact input and
  output identities, so the test detects substituted defaults, duplicate catalog
  construction, or a different catalog passed to the reader
  (`owner-search-task4-staged-composition-tests.patch:81-84`, `:99-108`).
- `getattr(..., "__self__", None)` cleanly distinguishes the current unavailable
  callable from the future bound reader without creating an incidental RED
  (`owner-search-task4-staged-composition-tests.patch:110-113`, `:247-249`).
- The healthy runtime oracle is specific: `QZXVJ9371` is DTO-valid
  (`apps/core/src/tuntun_core/api/owner_admin_dtos.py:95-97`, `:145-147`), does not
  match the seeded `Owner`, `Shalini é 🌻`, or `Shalini` labels
  (`tests/integration/storage/test_owner_read_runtime.py:219-255`;
  `tests/integration/data_lifecycle/test_export_delete.py:976-1028`), and creating/
  failed backups have null labels (`tests/integration/storage/test_owner_read_runtime.py:360-389`,
  `:478-491`).

### Issues

#### Critical (Must Fix)

- None.

#### Important (Should Fix)

- None.

#### Minor (Nice to Have)

- None.

### Evidence integrity

- Reviewed staged patch SHA-256:
  `082accdb681d45bc33b7db5dfda14a3475087955ddc5e40107cc35a7401d7838`.
- Implementer report: `.superpowers/sdd/owner-search-task4-staged-composition-report.md`;
  SHA-256 `cdaecf33d7e8ed0b825dd0f6d6e805ab2f59d344578dbaa44d3423108bc32563`.
- Exact five baseline SHA-256 values:
  - `tests/unit/api/test_owner_read_composition.py` —
    `1bb8542eab38f1bc4e360845e55e51908dc4389d3be01cd68e1b06e0fbfd49a1`
  - `tests/integration/storage/test_owner_read_runtime.py` —
    `e444792a20aa3137e4cff46008c51f136057afc597011ae2cf3f261eb5697a04`
  - `tests/integration/storage/test_owner_profile_results.py` —
    `6fbd2f3173b60909a6646dff13c0404e6c18fda00b655fbd0ba07f5b6fc061a1`
  - `tests/integration/storage/test_owner_profile_mutations.py` —
    `0afd77ba8e3d15446c859a19be75f64a817ea5d3f25fb4d328507e8ebd7d01c9`
  - `tests/integration/storage/test_owner_memory_mutations.py` —
    `9cb52aa185fede9f9ea991e70817e0672054df77b07c439fda75e00751b112cb`

### Assessment

**Task quality:** Approved for source-only staged-patch promotion.

**Reasoning:** The payload matches the Step 1 scope, verifies the exact composition
identities and behavioral RED boundary, migrates only the five required fixtures,
and preserves the named fail-closed witnesses. Actual application and runtime remain
held behind fresh baseline hashes, accepted Task 3, explicit Task 4 release, and the
specified gates.
