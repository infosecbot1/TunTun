# Overview malformed projections — independent proposal review

**Spec: ACCEPT. Quality: ACCEPT for the three definitions / seventeen original cases.** No concrete source/API/custody blocker found. This is proposal acceptance only; no application, collection, runtime or terminal cleanup success is inferred.

The complete proposal was read and freshly pinned at `9210ed90709af3705138e6b0379fab4dbd1ad1080faea59edcc5c37793f037ad`. All three complete originals were compared against current `tests/integration/storage/test_owner_overview_snapshots.py`, still `9959977bb5d341b9a65127fee5d4568e01ebb77fb5ed4831bc7e6f423feb5354` / 50,610 characters. Actual accepted metadata fixture, canonical worker/SQL helpers, custody entry/release helpers, unchanged `_prepared_pair`, real descriptor, selector/projections and worker result snapshotting were inspected. Current dependency pins match the proposal; result-boundary source additionally hashes to `dee0e2a762904c6dde8947ed8708a45a2984cca4749e24f7a8d9aa30d5694c21`.

## Original oracles are retained

| Definition | Cases | Independent preservation check |
| --- | ---: | --- |
| `test_corrupt_subject_metadata_fails_closed_and_restores_constraints` | 1 | Complete original ON/update/selector raises/rollback/finally/OFF window is byte-identical beneath the changed outer connection context. |
| `test_subject_projection_rejects_malformed_metadata` | 6 | Original matrix decorator, complete dictionary query expression, field assignment and actual `_subject` rejection are unchanged. |
| `test_operation_projection_rejects_broken_bindings_and_state` | 10 | Original matrix decorator, complete dictionary query expression, field assignment and actual `_operation_expiry` rejection are unchanged; real setup remains sequence 1 and one commit before the read. |

Thus the expansion is exactly `1+6+10=17`, without a new matrix. The one-value indirect fixture mark does not multiply it. The uppercase UUID, guest class, string active value, invalid/future timestamps and original revoked-time expression are retained. The operation cases retain both missing joined IDs, local origin, five distinct `uuid4()` mismatch expressions, unknown state and invalid expiry. Broad `ValueError` in the two projection tests remains the original oracle; no easier permission failure or snapshot-reconstruction validation replaces the real projection calls.

The stored-corruption singleton still reaches the actual selector on persisted `active=2` and requires `integer_invalid`. It contains no await or FK toggle. Its original rollback occurs before the finally reset; the original has no post-reset PRAGMA assertion, and the proposal neither claims one nor adds a substitute check.

## Same-connection window and accepted custody

The first test correctly uses the existing `owner_sync_connection(rt.base.custody)` route, as already selected for adjacent corruption tests. It is explicitly a separate observed synchronous connection, **not an async original**. Entry requires prior originals/native/connection resources released. It opens the same custody engine without an explicit BEGIN in its default mode, preserves the entire connection-local constraint window, then performs the existing rollback/close/release checks. There is no await, task handoff, exposed raw driver handle, new factory/engine/owner, private transaction flag reset or invented `TransactionOutcome`.

This distinction is necessary: the async original becomes finished on rollback and cannot run the later reset through its supported interface. Moving the reset to another original would lose the original connection-local restoration sequence. The proposal instead keeps the established same-connection test route and unchanged fixture finalization. A setup, selector, restoration or close failure must remain a real failure; the proposal supplies no manual cleanup or retained-state reset.

The reused `persona_metadata_runtime` seeds a synthetic current admin session against the exact existing identity-base factory, current owner and real active credential, and executes the real current-owner check. Its session is metadata test input, not WebAuthn issuance, a family grant or a replacement recovery session. The owner is active and in the same scoped household; its class/timestamps satisfy the unmodified base projection, so the six field substitutions still target their intended validation branches.

## Closed data and real writer setup

Both projection callbacks perform `dict(...mappings().one())` while their owned read original is active. Their queries select only persisted textual IDs/timestamps/statuses, integer flags and nullable scalar fields; no encrypted payload, SQLAlchemy Row/RowMapping, result, cursor or connection crosses `run_sync`. The actual worker boundary recursively snapshots exact built-in dictionaries and scalar members. Each `_canonical_sql` then rolls back, exits and proves actual release before returning the detached dictionary. Only afterward does the test mutate one dictionary field and call its real projection validator.

There is exactly one tracked `_canonical_await` exercise in each projection test. `_canonical_sql` does not create a nested worker. The ten-case exercise first opens its real setup original, binds the actual `SqlActionProposalRepository` descriptor to that original, invokes unchanged `_prepared_pair`, explicitly commits and exits before opening the distinct read original. The additional commit/exit/release assertions strengthen ownership observation without replacing the original denial. No factory registry is reopened and no fake facade, raw proposal INSERT or authorization-success stand-in is introduced. Actual proposal/prepared writers and their current-admin/current-owner checks remain in the path.

## Bounded application gate

Only these three complete definitions are proposed; all imports already exist. Both newly accepted neighboring corruption definitions, prior subject-six tests, shared `_prepared_pair`, legacy alias/helpers, production sources and fixture/finalizer implementations remain untouched. ROOT should verify whole-file reconstruction and actual accepted execution on the frozen successor. This ownership migration introduces no production behavior and calls for no manufactured missing-helper RED or prohibited legacy execution. Focused seventeen and any containing compatibility selection must not be added together when they overlap.

Other lifecycle/dispatch/HTTP consumers, shared legacy retirement, full controlled-search/Gate B, installed/home verification and broader goal completion remain outside this verdict. Review activity was source/artifact/hash reading, pure JavaScript text comparison and this Markdown report only; no Python/import/static/runtime/native/Git/network operation or source edit occurred.
