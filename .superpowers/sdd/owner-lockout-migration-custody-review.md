# Independent synchronous migration-fixture custody review

2026-09-24. Source-only bounded review. No Python/imports, test execution, collection, lint, Git, network, native operation or production edits. Only this review artifact is authored. ROOT owns runtime and application decisions.

## Disposition

**Accepted at source level for this narrow synchronous fixture correction; no P1/P2 finding.** The staged helper closes the earlier missing pre-connect native inventory and hidden Alembic-engine paths for this module. This does not accept the separate shared async/retention appendix, certify native runtime behavior, authorize a broader gate or establish owner-lockout product completion.

## Exact source and delta

- Actual `tests/integration/storage/test_owner_lockout_migration.py`: `e476889a927737c6b615b104f0f4f2912368e0e593796b366d6eed019a168f28` (1,084 lines).
- Exact formatted predecessor: `a00caaa13448a1bb8a8184bc4d11abd5f3cb53b565877f429d0c0f03c4df0b90`.
- Before/after package `.superpowers/sdd/owner-lockout-migration-custody-source.json`: `af4160b4323d33a732be99523bb4286f9fcc953bacf19066072e5bc6f1d0e9cd`.
- Scope note `.superpowers/sdd/owner-lockout-migration-custody-staging.md`: `f6b9e67f73d44d8bea8cb74b5da7f44d0e0ccb64acf9a72bb2ef151d042ed9d0`.

Independently hashed both package strings using `jq -j`/`shasum`, compared the packaged after-string to the actual file with `cmp`, and read the complete exact before/after diff. The earlier staging package holds the unformatted draft (`b649e449`), so it was not falsely treated as the byte-exact formatted predecessor.

The exact delta is custody imports/types, replacing path-only `UNCLOSED` with the per-path strong root, adding `_MigrationCustody`/`_owned_connection`/`migrate`, replacing `connected` and the `previous_path` finalizer, and routing all nine prior direct migration invocations through `migrate`. The existing row/schema/constraint/preservation/downgrade assertions and all test names/parametrizations are unchanged. No production migration or schema logic changes are included. ROOT's reported AST/style checks are separate evidence; this reviewer did not run them.

## Native custody and cleanup checks

1. **Root precedes native allocation.** `previous_path:462` installs `_MigrationCustody` before its first `migrate` or direct open. `_owned_connection:127–136` first refuses any held predecessor and installs early capture. On the SQLAlchemy branch, the actual engine and original pool are rooted before `engine.connect()`; a returned wrapper is rooted before yielding. The direct branch uses the actual `open_sqlcipher`.

2. **Capture precedes initialization failure.** The callback roots the exact native before inspecting its guard and then retains the exact guard; it also chains any enclosing capture rather than silently replacing it. Actual `connection.py:384–390,482–560` invokes `_native_capture` at guard binding, before keyed read/WAL/integrity and before the SQLAlchemy creator can return. A subsequent initialization error therefore cannot bypass this root as it bypassed the former `connect`-event observer. ContextVar restoration occurs in the final cleanup path; strong custody survives restoration.

3. **Partial wrapper/initialization objects remain reachable.** Any creation or body `BaseException` is retained in `primaries` before re-raise (`150–155`), with its traceback. Actual SQLAlchemy `engine/base.py:130–179,3272–3295` constructs `Connection` on that stack and may fail before returning it. This keeps a partially constructed wrapper/creator frame reachable even when assignment to `connection` never happened. Already captured native/guard references are independently rooted. The helper does not claim that a failed constructor returned an ordinary closable wrapper.

4. **Real release, not a close-event approximation.** `require_native_release:104–113` demands each native's `_path_guard is None`, every captured reservation released, registry-release and parent-close flags affirmative, and no remaining path-registry entry. These correspond to actual qualified-close and initialization-failure-close ordering (`connection.py:293–309,412–446`). It therefore accepts genuine successful initialization-failure cleanup, even though that path bypasses public `close`, and refuses native-close, registry-release or parent-descriptor failure. It does not assign those fields, clear the registry or manufacture an outcome.

5. **NullPool cannot hide an unsafe close.** SQLAlchemy's pool `_close_connection` can log/suppress an ordinary DBAPI close exception; its record can subsequently drop that handle. `NullPool.dispose()` does not itself close a held native. Here the explicit strong native/guard roots and the post-close release gate remain authoritative. Engine disposal is attempted only after that gate and recorded only after it returns. Returned wrappers must also report closed before overall release succeeds. Any close/guard/disposal failure becomes a sticky cleanup error and inhibits the next observer and final deletion.

6. **Primary and cleanup remain distinct.** A body/initialization exception is saved and re-raised; the finally records cleanup errors and annotates an existing primary instead of replacing it. With no body primary, a cleanup failure raises. Expected migration refusals may retain historical exception evidence without poisoning subsequent observations when actual cleanup fully succeeds; unresolved cleanup is separately sticky. The fixture accurately treats pytest call and teardown failures as separate reports rather than claiming its yield finalizer receives every test-call exception.

7. **Exact private-path deletion is gated.** `previous_path:473–486` calls the complete release check before unlinking only its DB, WAL and SHM paths. The custody entry is removed only in the successful cleanup `else`. On incomplete native/guard/wrapper/engine release, or a sticky cleanup error, there is no unlink and the exact resources/errors remain rooted. A partial filesystem unlink failure retains the custody/error rather than reporting successful cleanup. No broad directory deletion, unresolved path variable, hidden parent deleting fixture or asynchronous shutdown assumption is introduced.

## Real migration route and scope

All upgrades/downgrades now call `migrate`: previous-schema setup, head setup, legacy-preservation upgrade, the safe downgrade/re-upgrade sequence, blocker setup/refusal, and invalid-owner upgrade. The only `command.upgrade`/`command.downgrade` references remaining select the operation inside this helper. All direct raw opens are inside `_owned_connection`; `connected` keeps its genuine FK/cipher assertions.

`migrate:185–192` gives Alembic the real SQLAlchemy connection via the existing `sqlalchemy_connection` attribute. Actual `apps/core/migrations/env.py:48–62` validates that exact qualified native and path, then calls the unchanged `_run_on_connection`. Its real explicit BEGIN IMMEDIATE, transactional-DDL and commit/rollback behavior remain at `env.py:14–39`. The hidden-engine branch at `64–69` is no longer used by this module's migration calls. No synthetic migration connection, async factory, ownership replacement or database-authority shortcut is introduced.

The helper is synchronous. It makes no unsupported ten-second native deadline or cross-thread close claim; the parent process bound remains ROOT's runtime responsibility. This source acceptance allows ROOT to consider the previously planned finite migration gate, subject to the gate's other prerequisites and custody policy. It supplies no new selectors, no current runtime result and no acceptance of Tasks 1–3, normal-login qualification, family enablement or installed operation.
