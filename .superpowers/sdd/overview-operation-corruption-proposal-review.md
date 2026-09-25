# Overview operation corruption — independent proposal review

**Spec: ACCEPT. Quality: ACCEPT for the two definitions / three original cases and ROOT's recorded test-only route decisions.** No concrete source/API blocker found. The proposal is not applied or runtime-accepted by this review.

Reviewed the complete decision-prose successor `overview-operation-corruption-proposal.md`, SHA-256 `979e6804cf1c6da50b8afa0c227fcf43cb624ad147c3d30294cee9fb89ee9d79`, both complete originals and unchanged `_prepared_pair` in target `556277dbf0e7174b3cd4df5631c55839c03b175ea191a415d4b6cb9dda870e0a`. Also inspected the actual custody allocation/release helpers, synchronous/async UoW entry and terminal interfaces, engine/NullPool, admin-session seed, facade binding, real proposal/prepared writers and their current-owner checks. All listed dependency hashes freshly matched the proposal.

## Exact original windows

Independent text comparison confirms **both entire corruption/rollback/restoration/readback windows are byte-identical**, changing only the outer `with rt.engine.connect()` to `with owner_sync_connection(rt.base.custody)`. Neither window contains an `await`.

- Dangling join retains both original `missing` values, FK OFF before BEGIN, the actual selected-row deletion, real selector `ValueError` matching `operation_binding_invalid`, nested rollback/FK-ON finally blocks, restored exact-one row count and final FK=1 assertion on the same connection.
- Foreign disagreement retains the positive excluded-pending-count-zero read before corruption. The same connection captures original trigger SQL, begins the transaction, drops only the exact trigger, changes the proposal household, observes the real selector failure, rolls back and verifies the original foreign household, exact trigger SQL equality and FK=1. The trigger is restored by actual rollback, not manual recreation.

Setup transaction ordering is preserved. Dangling setup commits one real proposal/preparation before opening the corruption connection. Foreign setup separately commits household, explicit owner-profile and current-owner pointer, then the exact existing admin-session seed, then real proposal/preparation; a distinct rollback-only real selector read proves exclusion before the corruption scope. UUID allocation order, household/subject/class arguments, principal copy, SQL literals/values and absolute times remain unchanged. No earlier FK/authority error is substituted for the intended selector denial.

## Synchronous route is distinct, not a fabricated async outcome

The actual async UoW begins IMMEDIATE before returning and becomes unusable for further SQL after rollback. Therefore it cannot express the original OFF-before-BEGIN and post-rollback same-connection readbacks through its supported interface. ROOT's recorded choice correctly retains an **existing observed synchronous connection** as a separate phase after all async setup/read workers settle.

`owner_sync_connection` checks actual original/native/connection/registry release before opening the exact custody engine. Its default mode does not issue BEGIN. Allocation observation roots the connection construction and qualified native/path guard; it is not a second engine/factory/custody or a factory reopen. The complete corruption window stays on that one lexical physical connection in the test task. The helper performs its existing rollback/close and release checks; the accepted fixture remains the sole factory/engine/file finalizer.

This synchronous phase is **not** an `AsyncUnitOfWork`, does not run on its executor and has no invented `TransactionOutcome`. No private UoW connection/flags, raw driver handle, task transfer, new owner, fabricated close proof, extra manual cleanup or quarantine clearing appears. If BEGIN/rollback/restoration or helper close fails, the test must fail and retain the evidence; ordinary connection closure is not proof that the original restoration assertions succeeded.

The foreign `_seed_admin_session(..., custody=...)` uses its already implemented observed synchronous branch, after the earlier setup workers settle. Its INSERT OR IGNORE shape/timestamp and separate commit are identical to the original seed. It creates no new credential/grant or qualified authority claim.

## Real writer binding and detached results

`action_repository_facades()["action_proposals"].bind(uow)` constructs the actual `SqlActionProposalRepository` against the actual entered original. The same descriptor operation is normally used by async entry. Attaching it to these two setup originals leaves global registration closed, changes no factory registry, and preserves the entire `_prepared_pair` helper. The existing prepared-mutation facade remains real.

Both writers still call their actual in-transaction current-admin/current-owner checks. The foreign subject, current-owner pointer and copied session reproduce the original generation/profile/session fields and valid clock window, rather than bypassing those checks. Existing `_persisted` encryption/provenance generation and the helper's admin/generation-1 replacement remain unchanged. This is synthetic persisted fixture material through real writers, not a successful user action authorization or newly qualified family principal.

After explicit commit and original exit, workers return only existing domain records; selector callbacks return detached data and SQL seed callbacks return `None`. No original, connection, Row or cursor crosses a worker return. `_canonical_await` settles each worker before the following synchronous phase, and the custody helper independently checks all observed originals/resources. There is no nested worker.

## Bounded handoff

The only proposed source changes are the existing helper import and two complete test replacements, with source expansion two plus one = three. Prior accepted subject-six tests, legacy aliases, all other tests/helpers and production/fixture code remain outside scope. Whole-file preservation, actual exact-case execution and terminal cleanup evidence are still required from ROOT before applied/runtime acceptance. No whole snapshot/action/HTTP migration, shared-fixture retirement, controlled-search/Gate B or installed/home/Phase 1 result follows.

Review activity was read-only shell/source/hash inspection, pure JavaScript comparisons and this Markdown report. No Python/import/static/runtime/native/Git/network or source edit was performed.
