# Family consent receipt verifier loop and lifetime audit

Scope: static inspection of the production family-consent verifier, its composition and caller lifetime, and nearby verifier patterns. No dynamic probes, migrations, test runs, production database access, native tooling, secret access, or runtime changes were performed. This report does not duplicate the child-trial storage/service authority audit.

## Finding and concrete impact

`scripts/release_ceremony_composition.py:149–224` stores one consent service but creates and closes an `asyncio.Runner` inside every `verify()` invocation (line 188). Both reads within the first call share a loop. A subsequent call creates a different loop while reusing the service.

The dependency is the real `ConsentService`: `_release_runtime()` builds a factory with `build_task1_sqlcipher_uow_factory`, builds the identity container around that factory, and returns `identity.identity_services.consents` in `_ReleaseRuntime` (`release_ceremony_composition.py:856–911`). The container passes the identity factory to `ConsentService` (`apps/core/src/tuntun_core/bootstrap/container.py:3618`). `ConsentService.require_current()` opens that factory for each read (`apps/core/src/tuntun_core/services/identity/consent.py:361–370`).

`AsyncUnitOfWorkFactory._require_loop()` permanently captures its first running loop and rejects any other loop (`apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py:563–571`). Both `__call__()` (line 582) and `aclose()` (line 653) check this invariant. The factory owns a single-worker executor, transaction lock and shutdown task (lines 449–476); replacing or resetting its loop binding is not a correct repair.

Consequently, a valid first verification can succeed, but every later call reaches the old factory on a new loop and fails closed as `PermissionError("family consent receipt rejected")`. This is a source-derived conclusion, not a measured reproduction.

## Multiplicity is part of normal use

- `_verify_consent_receipts()` calls the same verifier once per child and continues through the list (`scripts/record_family_stage.py:1020–1041`). Each verification makes two service reads. Recording supports up to 16 children (`_valid_child_consents`, line 508).
- `assemble_family_trial()` passes the same verifier into preflight `_verify_trial_payload()` (lines 788–798), signs, then passes it again into final `verify_trial()` (lines 804–813). A successful assembly with N children therefore needs 2N verifier calls and 4N real consent reads. **Even one-child assembly requires reuse.** With today's loop behavior it can pass preflight, sign in memory, and then reject the final check; `_cmd_assemble` writes the output only after assembly returns.
- `_cmd_assemble` creates one consent verifier for the operation (line 1323); `_cmd_verify` creates one for the full trial (line 1384). Both close the composition in `finally` (lines 1350–1351 and 1390–1391).
- Production acceptance composition also supplies `family_consent_receipt_verifier()` to the evidence verifier (`release_ceremony_composition.py:625`). This audit makes no additional assumptions about acceptance call multiplicity.
- Local stage recording validates child structures but does not reopen these receipts (`record_family_stage.py:490–504`); the loop repair belongs in the receipt-verifier/composition lifetime, not the recorder.

## Ownership and present cleanup defect

`family_consent_receipt_verifier()` creates a dedicated runtime, appends it to `_runtimes`, and returns an unregistered verifier (`release_ceremony_composition.py:498–501`). That verifier has no `close()`.

`ReleaseCeremonyComposition.close()` first closes `_verifiers`, then creates a new loop with `asyncio.run(_close_all())` and calls every remaining runtime's `aclose()` (lines 300–312). `_ReleaseRuntime.aclose()` catches the cross-loop factory error, disposes its engine anyway, and marks itself closed (lines 135–146). After successful family reads, the original Runner is already closed, so cleanup cannot reach the factory's owner loop. The executor shutdown in `AsyncUnitOfWorkFactory._shutdown()` (lines 644–651) has not occurred; engine disposal does not substitute for that shutdown. This report does not assert a particular externally observed thread leak, only the skipped shutdown path established by the source.

## Neighboring patterns to follow narrowly

`PersistedReleaseActionReceiptVerifier` stores a lazy Runner and a closed flag (`scripts/release_action_approval.py:158–159`), reuses the Runner (`264–271`), closes its factory while still on that Runner (`240–248`, `273–279`), and rejects synchronous `close()` within an active event loop (`251–262`). Its composition path registers it in `_verifiers` (`release_ceremony_composition.py:800–823`). `PersistedLatencyDeviationReceiptVerifier` uses the same model (`scripts/approve_latency_deviation.py:194–245`).

Those verifiers own their factory shutdown, while composition subsequently disposes the runtime engine. For the new family verifier, explicitly closing the **entire dedicated runtime** on its Runner is a small improvement in local ownership: composition's later pass sees `runtime.closed` and does not need the cross-loop exception suppression at all for this path.

`_ProductionLatencyActionFlow` also closes runtime before Runner (`release_ceremony_composition.py:969–980`), though it is intentionally one-use. The other release flow and global runtime cleanup are outside this repair.

Do not mechanically copy neighboring `_close_runner()` exception handling: its final Runner close is after a `try/finally`, and therefore can be skipped if dependency shutdown raises. The family implementation should put Runner closure in a genuine cleanup `finally` while preserving the original failure.

## Smallest correct repair

1. Give `_PersistedFamilyConsentReceiptVerifier` one lazy Runner and a terminal closed state, retained across all synchronous calls. Keep the existing receipt checks and both reads intact; do not cache a successful receipt.
2. Give the verifier explicit ownership of the dedicated runtime created for it. A concrete, local option is constructor input `_ReleaseRuntime` plus `Clock`, deriving `runtime.consents` internally. This avoids inferring ownership by reaching through `ConsentService` private fields. An explicitly required runtime async closer is an equivalent boundary if retaining the service constructor argument is useful; it must not be an optional cleanup that production wiring can omit.
3. Add synchronous idempotent `close()`: on the retained Runner, await `runtime.aclose()` before closing that Runner. If never used, create a temporary Runner for shutdown: factory `aclose()` itself binds an unbound factory. Mark the verifier terminal and reject subsequent verification. Ensure Runner closure happens even when shutdown raises. Normal shutdown must complete factory shutdown before engine disposal; `_ReleaseRuntime.aclose()` already sequences these operations when called on the right loop.
4. Append the verifier to `ReleaseCeremonyComposition._verifiers` before returning it. Retain existing `_runtimes` registration; the runtime's idempotent `closed` guard makes its later composition cleanup harmless. This preserves the surrounding composition structure without changing other runtime owners.
5. Reject invocation of synchronous verification or close from an already-running event loop before constructing a coroutine or attempting `Runner.run()`. The public family port is synchronous (`record_family_stage.py:151–161`) and the CLI paths are synchronous; no new async family API or thread/concurrency abstraction is required. In particular, do not attempt nested `asyncio.run()`.

The ownership contract is sequential calls from the ceremony's synchronous execution context. No concurrent Runner use, no sharing this factory with another independently run loop, no disposal before worker shutdown, and no task created through a separate setup loop on the same verifier factory. A prior `PermissionError` must not close or replace the Runner; later valid reads on that verifier still use its original loop until explicit cleanup.

Changing just `with asyncio.Runner()` to a cached Runner is insufficient: it repairs reuse while introducing a retained loop with no owner-driven shutdown. Creating a new runtime/service per child is unnecessary and does not address the existing factory cleanup contract. Do not relax the factory loop guard or expand this into a release-runtime rewrite.

## Exact synthetic SQL-backed test boundary

The appropriate regression location is `tests/acceptance/test_release_ceremony_family_actions.py`, with narrowly factored fixture support if useful. Its current successful family-consent test (lines 48–100) uses `_CurrentConsentService`, which returns a supplied `ConsentReceipt` and has no real factory or loop binding. That test cannot establish production lifetime correctness. Its negative test (lines 104–145) has the same dependency limitation.

Use an isolated temporary database with real schema, real SQL repositories/facades, real `AsyncUnitOfWorkFactory`, the actual identity container and `ConsentService`, and production composition's `family_consent_receipt_verifier()` where practical. The existing fixture named `migrated_sqlcipher_engine` is **plain SQLite** (`tests/identity_support.py:3687–3695`), created at `tmp_path / "identity.sqlite3"` with `sqlite+pysqlite`. It does not require a native SQLCipher connection. Its migration sequence must include the parent task's new durable child-trial migration; do not edit away production constraints to make this test pass.

Use only deterministic synthetic identity keys (`task1_test_identity_keys`, `tests/identity_support.py:148–169`), temporary file-backed secret configuration if exercising the loader, and synthetic UUIDs/households/profiles. Seed guardian/child profile authority and signed persisted consent using real service grant machinery where the parent service-authority fixtures provide it; if fixture-level SQL insertion is necessary, use the production `HmacReceiptSigner` and exact receipt fields, persist the actual current pointer, and let the unmodified service validate the result. A fabricated success-returning consent service, patched `require_current`, bypassed HMAC validator, in-memory fake repository, or reset `_loop` does not satisfy the boundary.

Setup through real async services must use a separate setup factory that is closed on its setup loop, followed by reopening production composition with a fresh factory over the same temporary database. Do not call `asyncio.run()` on the verifier's own factory during setup and accidentally pre-bind it. File-backed SQLite allows production composition's separate engine/factory instances to see the fixture rows.

Focused proposed tests:

1. **Real reuse:** valid receipts for at least two children under current guardian authority; verify child A, child B, then child A again with the same production verifier. All calls must complete. This proves both multiple-child and repeated-stage use through the real service and factory.
2. **Single-child assembly repeats verification:** use valid signed synthetic stage/review/trial fixtures and one SQL-backed child receipt, invoke `assemble_family_trial()` with one shared real consent verifier, and require final success. With two children, the same test also covers iteration and replay together. Existing independent owner-review fixtures may be reused; do not fake the successful consent dependency. If full real review setup is disproportionately broad, retain a direct same-verifier two-pass SQL test and the statically established assembly multiplicity, identifying that narrower scope honestly.
3. **Re-read after prior success:** after one success, change the synthetic persisted consent through real revocation/replacement machinery on a separate well-owned factory, or update synthetic guardian generation as supported by fixtures, then require the same verifier to deny the old receipt. This shows retained Runner reuse does not cache consent or suppress authority failure. Keep additional service-specific authority coverage in the parent's service tests.
4. **Composition shutdown after successful reads:** record the actual factory owner loop, call `composition.close()`, and assert factory shutdown completed, runtime closed, Runner loop closed, and engine disposal followed factory close. Narrow wrapping/spying on cleanup methods is acceptable if it delegates to the real implementation; never replace the consent success path. Repeated composition/verifier close must be harmless, and verification after close must deny without new SQL reads or a new Runner.
5. **Unused and denied lifecycle:** close a constructed verifier before any reads and confirm its real factory shuts down; separately deny an invalid/missing receipt, then close and confirm cleanup still completes. Include a denied verification followed by a valid one if preserving lifetime after denial is otherwise untested.
6. **Active-loop guard:** from a test-owned running loop, synchronous verification and synchronous close reject clearly without unawaited-coroutine warnings. After leaving that loop, normal cleanup still succeeds. This is a synchronous API boundary test, not a request to add async support.

Tests should use fixed aware timestamps and the actual action-policy version. Validate shutdown completion directly instead of relying on absence of an exception: today's `_ReleaseRuntime.aclose()` suppresses the specific loop mismatch, so a mere `composition.close()` success assertion is a false-positive oracle.

## Limits

No code was changed besides this audit report. No tests were executed. Current schema support and full current-guardian authority for `PRIVATE_BETA_CHILD_TRIAL` remain the parent task's separate work; until that work lands, a SQL fixture must expose the real failure rather than substituting fake consent success.
