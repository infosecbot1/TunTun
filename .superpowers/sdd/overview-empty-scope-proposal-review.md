# Overview empty scope — independent proposal review

**Spec: ACCEPT. Quality: ACCEPT for the one existing singleton.** No concrete source/API/custody blocker found. This is source-only proposal acceptance, not execution or acceptance of the separate lifecycle/performance work.

Read the complete proposal, freshly pinned at `b0893c38417c5624474b36f52b17715302f69d617ca4da890f4e62ab57be74d5`, the exact original `test_zero_subject_scope_is_successful_empty_snapshot`, actual selector, existing `guest_identity_base` branch and common custody/finalizer. The original remains the raw `migrated_database` singleton in the lifecycle successor; no source was changed by this review.

## Existing empty phase is a genuine same-owner route

The existing `lockout_case` uses its accepted issued-install preparation/dispatch, creates one custody record and observed engine, and builds its one accounting factory/full identity composition. For exactly `guest_identity_base`, it skips `_seed_lockout_owner`, which is the household/subject/current-owner seed. It then verifies `custody["originals"] == []`, exact identity/factory associations and real authority/authentication/mutation-scope factory binding before yielding. The early return occurs before the identity-base credential insertion, ownership reconciliation and later recovery/action seeding. This path supplies no household or owner alias and creates no fake principal or grant.

The branch does not bypass the enclosing finally: the existing `_close_fixture(custody, primary)` still checks tracked workers and delegates the actual native/original/factory/engine/file release proofs to `close_owner_custody`. The proposed test adds no engine/factory/owner, local close, reopen, transfer, cleanup flag or shared fixture change. Fresh hashes of support and custody remain `06f6850f` and `329785fb`, respectively; no whole-58 pin audit was performed during the independently tracked performance work.

## Original input and oracle preserved

- A fresh `household_id = uuid4()` remains, with no row seeded for it. The selected phase preserves empty identity/operation tables; it does not substitute a known owner household.
- The actual call remains `select_owner_overview(connection, household_id, support.auth._NOW)`. In particular the original observation expression is unchanged, not replaced by fixture time or a clock mutation. Its source is the exact UTC September 5, 2026 noon value.
- The real selector scopes subject/operation SQL by that absent household and validates exact UUID/UTC input. It requires no household row or owner authorization for this low-level data read. Returning an empty snapshot therefore proves the original selector behavior, **not authentication, family qualification or an authorized owner view**.
- The real reconstruction and exact `assert result == OverviewSnapshot((), 0, None)` remain. Reconstruction now occurs after actual read rollback/exit rather than inside the raw connection window, without changing the detached selector data or equality oracle.

There is one canonical tracked worker. `_canonical_sql` opens the real owned original, calls the real selector, rolls back, exits and verifies the real transaction/release before returning `((), 0, None)`. Only built-in detached tuple/scalar data crosses the boundary; no Row, cursor, connection or callback escapes. Neither helper nests another tracked worker, changes a deadline or manufactures a transaction outcome.

## Application boundary

The module already supplies every referenced import and plugin. Replace only this complete decorated definition: no import/helper/alias/production/finalizer change is needed. Preserve the external-dispatch four-case definition, its legacy alias/dependencies, the pure reconstruction singleton, and shared metadata support; this singleton authorizes no retirement. ROOT should independently reconstruct the one-block successor and obtain actual accepted finite execution, without a manufactured missing-helper RED or legacy native comparison.

The separate lifecycle timeout and timestamp performance repair remain unresolved by this verdict. No whole-module, broader goal, installed/home or full-search/Gate B claim follows. Review actions were read-only shell/source/hash inspection and this Markdown report only; no Python/import/static/runtime/native/Git/network operation or source edit occurred.
