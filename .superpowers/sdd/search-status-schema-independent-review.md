# Search Status schema — independent prepared-source review

2026-09-23. Reviewer: `/root/search_status_schema_independent_review`.

## Verdicts and boundary

- **Spec: PASS, prepared-source scope only.** The migration candidate implements
  the accepted section 2 schema without adding source installation, backfill,
  audit authority or producer/repository behavior.
- **Quality: PASS, source review only.** No actionable critical, important or
  minor defect identified in the reviewed migration/test artifacts.
- Findings: **C0 / I0 / M0**. This is not runtime, static-check, adoption, Task 3,
  home-readiness or Phase 1 acceptance.

Both actual target paths remained absent at the review's final read-only check.
Neither patch payload was applied. I ran no Python/import, SQL, tests, Ruff,
mypy, Node, network, installation, installed-database, credential, native,
browser, device or Git-write action. Only this report was written, via
`apply_patch`; no child agents were started.

## Reviewed immutable inputs

| Artifact | SHA-256 |
| --- | --- |
| `search-status-schema-preparation-brief.md` | `7933ec180acd1dad3ef913a2eab8670c0842d85dfe04571ee6f1a8345fa7abf3` |
| `search-status-task3-repository-blueprint.md` | `b5f415f9fedf9ba5ef679c3960484ee139447a752b7049b3f287a01d85bece10` |
| `search-status-schema-preparation-report.md` | `ee9096998d78d4007301f1e393e0983a9b677191762efb66115399df6e8a78c1` |
| `search-status-schema-migration-prepared.patch` | `211b4efb7a576ef91bda83cf5c02d775d0a84069b22a92c5d55c87ad5ebfe95a` |
| `search-status-schema-tests-prepared.patch` | `552e677ad6bde605d3d2fa995fcd9f326d32015b5c9e46f019074e03fc91e357` |

Read the complete 73-line brief, complete design acceptance, complete 197-line
preparation report, all 204 migration-source lines and all 765 test-source
lines. Read blueprint sections 1–2 and relevant evidence/boundary material in
sections 3, 7–9. This was not a claim to re-review the complete repository or
private ownership design. All citations below refer to numbered **patch artifact
lines**; target-source lines are two less because each payload starts at line 3.

Fresh source scan shows a single linear revision chain from `0001_foundation`
through `0022_owner_approval_evidence`. The current head source hashes to
`9eed68e335539cb88039dcae9b945bd904829fc5b14a4841226df30b7bc6c72d`, with parent
`0021_child_memory_locators`. Candidate revision/parent at migration lines 8–9
match the accepted graph. Adoption must freshly recheck it; this review does not
reserve the graph or authorize a competing migration writer.

## Specification evidence

| Requirement | Independently inspected evidence |
| --- | --- |
| Four tables, two partial indexes, initial incomplete singleton | Migration lines 30–79, 80–144, 145–197 create only the named schema; lines 58–63 insert `(1,1,1,'incomplete',0,NULL,NULL)`. No retained source is queried, rewritten, copied or classified. |
| Every UUID representation | Lines 14–19 define exact BLOB/16-byte/nonzero shape and explicit nullable wrapper; all 16 UUID columns are covered at 70–71, 97–104 and 159–164. Required columns separately have `nullable=False`. |
| Every timestamp representation | Lines 22–27 require text, character length 27 and BLOB byte length 27; calls at 105–106 and 165 cover all three timestamps. Calendar round-trip is explicitly not attributed to SQL. |
| Integer, coverage and household shapes | Lines 40–55 enforce singleton/version/baseline integer values and complete/incomplete count nullability; lines 72–77 enforce integer nonnegative watermark and paired, positive, bounded current sequence. Current/index sequence, revision and flags are constrained at 107–116 and 166–177. |
| Current phase/source/cleanup/minimization | Lines 109–135 enforce the exact phase allow-list, validating/terminal receipt requirements, receipt→route→reservation dependencies, terminal-only cleanup and active-versus-terminal context-session shape. Audit slot remains enforced NULL at 136–137. |
| New versus legacy index discrimination | Lines 168–183 retain legacy NULL annotations and require every new discriminator, specifically `phase IS NOT NULL` at 174. Validation and answered/rejected receipt requirements match the accepted DDL. |
| Keys, FK and order | Column uniqueness plus lines 138–143 and 184 match the specified keys and sole RESTRICT current→household FK. Lines 186–197 match both partial predicates and descending order. No source FK or index→current cascade is fabricated. |
| Scoped reverse migration | Lines 200–206 remove only the two new indexes and four new tables, with current removed before household. No pre-existing source/accounting table is deleted or rebuilt. |

The enforced-null audit field does not select Gate B policy. Bounded pointer
equality, authenticated accounting/source relationships, legitimate phase
transitions, coverage installation and real producer ownership remain mandatory
repository/integration obligations, not properties established by this DDL.

## Test quality and intended failure evidence

- Tests use actual Alembic `Config`/`command`, `open_sqlcipher` and
  `upgrade_encrypted`, not a fake connection or future repository import (lines
  9–15, 90–102, 193–249). I inspected the actual migration environment,
  `upgrade_encrypted` path and connection setup: supplied SQLCipher connection,
  explicit transaction ownership, encrypted backup, real `BEGIN IMMEDIATE`,
  `foreign_keys=ON` and DB-API autocommit support the selected harness. The
  adjacent owner-approval migration tests provide the same local Config and
  Operations fault-injection precedent.
- The first designated RED candidate constructs exact predecessor data, calls
  the real encrypted upgrade, then asserts the four tables exist **before**
  checking the new revision (252–273). Before migration adoption, the unchanged
  graph resolves to the predecessor, making missing schema the intended
  assertion failure. Source inspection cannot prove the observed runtime
  failure; fixture/import errors must not be counted as the required RED.
- Synthetic valid JSON uses actual route/receipt/revocation/budget prefixes but
  explicitly claims no authentic source contract (200–218). Full persisted
  `runtime_settings` rows and existing schema are compared; UPDATE/DELETE
  tripwires and a fixture index are retained (219–227, 274–287). The empty
  projection tables and incomplete marker prevent claiming installation.
- The round-trip and injected create/drop failures compare schema, source rows
  and revision using the real harness (292–327, 728–767). Failure injection runs
  after the actual table operation and requires its specific error text.
- Column types/nullability/primary keys, all declared unique keys, sole FK,
  partial-index names, key directions and predicates are explicitly inspected
  (330–412). All 16 UUID fields have both rejection cases and exact CHECK
  inspection (415–459); the latter prevents the reserved audit field's separate
  NULL-only rule from falsely proving its UUID-shape predicate.
- Timestamp cases exercise stored type, length, multibyte characters and hidden
  NUL suffixes, with a positive shape-only invalid-calendar case (462–483).
  Integer tests reject invalid stored classes/bounds/nulls; positive affinity
  cases deliberately avoid inventing a prebinding Python bool/int constraint or
  denying SQLite INTEGER PRIMARY KEY allocation (486–568).
- Coverage and pointer cases use otherwise valid candidate rows (501–548).
  Current receipt/route/reservation dependency failures are isolated in the
  starting shape; phase/context tests first insert valid rows for all eleven
  phases and then reject only the opposite context shape (571–616).
- Each new-index discriminator has its own invalid change, including `phase=None`
  with the other branch conditions valid (619–635). Legacy non-NULL annotations
  are independently rejected (638–646). Positive examples admit multiple legacy
  rows plus new reserved/answered/rejected rows (649–673), so rejection alone is
  not mistaken for a working representation.
- Unique-binding tests require `UNIQUE` failures; FK tests require `FOREIGN KEY`
  failures and then demonstrate retained index independence after current and
  household deletion (676–725). UUID tests require CHECK/NOT NULL rather than
  accepting an unrelated FK failure. Each constraint case gets an explicit
  transaction with rollback/close, limiting cross-test contamination (240–249).

## Cannot verify / required next gates

1. No collected count, actual missing-schema RED, GREEN result, SQLAlchemy DDL
   rendering, transactional rollback outcome, backup outcome, formatting or
   static-check success was observed here. Apply tests first and observe the
   named genuine RED only after the separately authorized runtime handoff; then
   adopt the migration and run the complete focused module and required gates.
2. Existing migration-head callers still require separately released changes.
   The preparation report's inventory at lines 163–186 is not waived: preserve
   historical 0022 `_HEAD` in owner-approval tests while pinning their relevant
   historical upgrades; update actual main-head/table expectations in
   `test_migrations.py`. Source review of this patch pair cannot establish those
   callers' final compatibility or exhaust every later broad-suite dependency.
3. Authentic repository installation, source authentication, CAS/allocation,
   exact writer/cleanup/commit fences, restart and profile-removal integration,
   Gate B/Task 4, owner reader/API/UI and the full production-shaped matrix are
   outside these artifacts and remain required. Neither these tests nor this
   source verdict proves those obligations.

Recommendation: this patch pair is suitable for the separately controlled
adoption/RED/GREEN step, with the above boundaries preserved. No source edit is
requested by this review.
