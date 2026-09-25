# Native/restore integration reconciliation

## ROOT post-native-acceptance addendum

Standalone NativeTerminal is now accepted with a separately retained rejected-native
and rejected-guard pair. Future `owned_connection` returned-native mismatch handling
must use `original.retain_rejected(returned_native)` before rejecting an actual
QualifiedSQLCipherConnection that differs from valid capture, just as accepted
UnitOfWork does. Do not replay the historical draft check that only raises and then
allows no-captured-native/wrapper completion to count as terminal. The rejected
handle is never promoted into captured native/thread state or closed on an unproven
worker; actual owner cleanup plus the exact guard stages is required. Include the
corresponding short-scope rejection regression when that scope is implemented.
This addendum changes only future implementation requirements, not production code.

Source-only bounded review. Foundation Task 1 is accepted; standalone native Task 1 is still an execution/review dependency, not accepted by this report. Only this Markdown file was written. No runtime, tests, imports, formatters, native operations, installed data, network or Git writes were used. Paths below are relative to this worktree. Line references describe the inspected source/plans, not a proposed acceptance state.

## Recommendation

Do not execute publisher Tasks 2 and 3 independently or directly paste them into current source. Their smallest **publicly connected managed-restore** increment is one dependency-closed slice: accepted standalone native primitive; appendix factory original-UoW quarantine; appendix restore helper plus historical negative-schema check; publisher holder/invocation/short scopes; actual managed publisher guards; and the BackupService reconciliation gate. Exercise the real managed archive/service/switcher/factory/lease path. No new architecture, owner authority, terminal boolean, reset or unquarantine is needed.

This is an increment toward the existing plan, not completion of restoration continuity. The synchronous CLI/probe branch and fresh-Mac branch remain explicitly unaccepted until their own wrappers and associated caller handling are connected. A factory-only synthetic callback test is useful unit evidence, but cannot substitute for the required actual publisher regression.

The source-only positive producer may be the smaller next development increment instead; its qualification is below. That choice is implementation sequencing, not a new policy choice.

## Exact dependency/order corrections

1. **Task 2 assumes modules and quarantine that do not yet exist.** Publisher plan lines 430–483 modify planned `adapters/sqlcipher/restore_ownership.py`; current source has no such module. Its lines 520–522 also assume `terminal_cleanup_quarantined`, original-UoW quarantine and private failure classification. Current `apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py:469–497`, `576–582`, `674–693` have none of those terminal-quarantine fields/checks. Compose appendix sections 1, 2 and 4 together with the publisher additions; do not import an absent helper or temporarily replace its post-publication SQL projection with successful callback return. Appendix lines 149–157 require the section-4 legacy helper even if the first managed fixture uses current schema.

2. **The terminal primitive must be accepted first, but the invocation and cleanup guards must land together.** Publisher plan lines 178–315 supply `PublisherInvocation`/`owned_connection`; lines 426–595 wire the admitted worker and retained lease; lines 597–641 protect the actual destructive branches. Current managed publisher is `apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py:4069–4085`; its wrapper close is at 4199, rollback starts at 4124, destructive finally starts at 4159. Installing only the scope can expose an error while the old exception path still unlinks the original's live files. Installing only factory quarantine happens after the worker returns, too late to suppress worker-side deletion. `pending` must be assigned in the worker before observer invocation, before `_replace_database_sync` enters its exception cleanup; factory quarantine follows worker drain without releasing admission.

3. **The old “unchanged publication body” sentence is superseded only at the pending-native exception guard.** Appendix lines 358–360 and main plan `docs/superpowers/plans/2026-09-23-installation-ownership-continuity.md:1109` conflict literally with publisher lines 607–616. Apply the latter narrow exception: first statement of current `_replace_database_sync`'s inner exception at 4124 checks pending, disables both destructive-finally flags and re-raises. Preserve all other identities, digests, rename rules and finalization. Preparation at 4096 occurs before staging and naturally aborts before any target replacement if its terminal fails. Descriptor cleanup at 4167–4169 remains safe.

4. **The shared helper changes its callback arity globally.** Publisher plan line 461 makes `publish(completion, publisher_lease)` mandatory. Its line 569 mentions appendix closures, but later main-plan startup `already_finalized` at 2381 and appendix direct-helper tests `already_published` at 1001/1103 are also callers. Every callback introduced in a given increment must accept the second argument; no callback-only fallback or TypeError retry. Fresh-Mac's callback accepts but does not manufacture a native publication invocation. Startup's no-op callback also accepts and ignores the holder. The actual publish runs on `run_exclusive_sync`'s single worker, whose current cancellation drain/result handling at `async_unit_of_work.py:638–660` must remain unchanged.

5. **Configured path must precede ownership acquisition.** Current switcher constructor permits `database_path=None` at `data_lifecycle.py:4060–4067`, and discovers it only inside exclusive SQL at 4088/4186–4194. The new helper needs the installation path before factory admission. Include the existing main-plan constructor/composition correction at 2420–2442 in the managed slice; pass known paths in actual composition and real-switcher fixtures, then remove the now-unused switcher discovery method. This does not require changing the distinct `SqlDatabaseMaintenance._database_path_sync` at 4029. If discovery is intentionally retained temporarily, it cannot be used to determine the new lease location after SQL admission.

6. **The service handler is part of the same managed increment.** Current `apps/core/src/tuntun_core/services/data_lifecycle/backup.py:878–887` always calls `catalog.mark_failed`. Publisher quarantine holds the factory lock, so the real SQL catalog can wait indefinitely. Apply appendix lines 393–404 at that actual handler, with its local import and unchanged original exception. A synthetic `_Catalog` assertion alone is not implementation of this gate. SQL projection cannot be reached when the publisher lease is retained, even if a callback swallows a failure (publisher lines 461–474).

7. **The synchronous restore branch needs its wrapper and probe together.** Current `apps/core/src/tuntun_core/cli/commands/storage_probe.py:244` is the entire publication function; `_restore_verified_sqlcipher_backup_locked` does not exist yet. First compose the existing main-plan factoring/wrapper at 1148–1152 with `restore_with_sql_closure` at 2054–2088, using publisher plan's worker-owned replacement at 579–595. Then use the short native scope in `apps/core/src/tuntun_core/adapters/sqlcipher/probe.py:34–53` and the pending guard before CLI cleanup at 293–325. Source and staging verification currently occur at 260 and 270. Patching the standalone probe first does retain its native, but `_publisher` is absent in current CLI execution, so `publisher_cleanup_pending()` alone cannot protect staging deletion. Do not claim that partial patch qualifies direct restore.

8. **Connected test path and imports are inconsistent.** Publisher plan lines 41, 844 and 931 name `tests/integration/data_lifecycle/test_installation_restore_ownership.py`, but appendix line 616 creates `tests/integration/data_lifecycle/test_restore_ownership_projection.py`, which owns `_managed_pipeline` and `_Catalog` at 654–695. Use the latter existing planned module consistently and call `projection.restore_requires_reconciliation(...)`, matching its import at 635; publisher test line 889 currently calls an otherwise unimported bare name. Add `QualifiedSQLCipherConnection`, `PublisherLease` and `PublisherInvocation` explicitly for the combined test. Do not duplicate the fixture into a second nominally connected suite.

## Two concrete code corrections

These are the only replacement code bodies needed by this reconciliation; all other implementation bodies remain in the referenced plans.

### Preserve pending checkpoint error identity

Current `data_lifecycle.py:4201–4202` translates every `SqlAlchemyOperationalError`. Publisher plan line 605 says to keep that translation, but also requires preserving the original pending native error. Keep the ordinary translation while allowing the already-established pending-native branch to propagate the exact primary. Replace `_checkpoint_sqlcipher_wal` with:

```python
def _checkpoint_sqlcipher_wal(engine: Engine) -> None:
    try:
        with owned_connection(engine) as connection:
            row = connection.exec_driver_sql("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
    except SqlAlchemyOperationalError as error:
        if publisher_cleanup_pending():
            raise
        raise PermissionError("restore_active_sqlcipher_connections") from error
    if row is not None and len(row) >= 1 and row[0] != 0:
        raise PermissionError("restore_active_sqlcipher_connections")
```

This distinction matters when an original operation/wrapper failure is already an SQLAlchemy operational error and its terminal also remains pending. The retained invocation keeps the original primary and the outward exception remains that same object. Ordinary checkpoint busy/error behavior remains unchanged.

### Make connected regression cleanup finite even when an early assertion fails

Publisher test lines 888–890 assert exception identity/classification before assigning `invocation`; its finally at 913–928 relies on that assignment. A defect in either assertion can therefore call `factory.aclose()` on a quarantined factory and leave the real native/lease/executor live. Against pre-integration source, the failed-close native exists in `state` even though no invocation exists. The test currently has no cleanup of that exact native on RED.

Replace that complete finally block with the following. The test-only old-source fallback is valid specifically because this regression patches only `_close_sqlcipher_base`; SQLAlchemy's wrapper close completes and swallows that DBAPI error. It is not a general production substitute for wrapper-terminal evidence. Do not reuse the fallback for tests injecting pre-release wrapper failures.

```python
    finally:
        monkeypatch.setattr(
            QualifiedSQLCipherConnection, "_close_sqlcipher_base", real_close
        )
        # Recover issued state even if an earlier assertion failed before assignment.
        invocation = factory.__dict__.get("_publisher_quarantine")
        loop = asyncio.get_running_loop()
        if invocation is not None:
            assert type(invocation) is PublisherInvocation
            original = invocation.pending
            assert original is not None
            await loop.run_in_executor(factory._executor, original.close_once)
            assert original.complete
            await loop.run_in_executor(factory._executor, engine.dispose)
            factory._executor.shutdown(wait=True, cancel_futures=False)
            invocation.lease.context.__exit__(None, None, None)
            assert factory._publisher_quarantine is invocation
            with pytest.raises(RuntimeError, match="quarantined"):
                factory()
        else:
            native = state["native"]
            if native is not None:
                assert type(native) is QualifiedSQLCipherConnection
                await loop.run_in_executor(factory._executor, native.close)
                assert native._path_guard is None
            await loop.run_in_executor(factory._executor, engine.dispose)
            await factory.aclose()
```

The production quarantine/holder remains sticky after test-only physical cleanup. No rows, files, sidecars, registry entries or terminal flags are reset to produce green.

## Smallest managed connected increment and finite evidence

After standalone acceptance, prepare one brief selecting these existing bodies:

- Production: `native_terminal.py` deferred additions; `async_unit_of_work.py` appendix section 1 plus publisher wiring; new `restore_ownership.py` appendix sections 2/4 plus publisher holder and ordering; `data_lifecycle.py` configured-path/managed wrapper/checkpoint/cleanup guard; `services/data_lifecycle/backup.py` reconciliation gate; and actual database-path composition in `bootstrap/container.py` plus the backup provider builder identified by main plan 2433–2442.
- Tests: start the single `test_restore_ownership_projection.py` with its genuine managed fixture and selected managed tests. Add the corrected native-close/observer-failure case. Retain success-after-closure, projection failure, cancellation during real work, transient/persistent original-UoW close and commit-not-acknowledged cases because the new helper exposes all those branches. Historical-schema code comes with its frozen-head/malformed-shape cases. Update existing real-switcher constructions to supply their target paths.
- Before runtime, write missing bounded publisher-specific rejection/cancellation cases: wrong task/factory, fabricated or unfailed original, completed original, and cancellation while exact worker remains live. Appendix tests at 823–833/1121–1135 exercise **UoW** quarantine, not the distinct publisher validation at publisher-plan 499–517. They are not interchangeable evidence.
- Use the already-approved temporary/synthetic runtime policy only after ROOT assigns runtime. No command is executed or newly authorized here. A `-k managed_native_close_pending` gate alone is insufficient for the new helper's success and projection cleanup behavior; select the connected managed/legacy cases and existing transaction/backup restore compatibility checks in the execution brief.

Keep the synchronous CLI/probe and fresh-Mac wrappers out of that slice if minimizing its file set. Their existing unqualified behavior remains unfinished work; do not present the managed slice as complete restore continuity. When fresh-Mac is integrated, its switcher and `StagedRestore.activate` reconciliation handling must land together (appendix 406–516). When CLI is integrated, use the actual synchronous wrapper on the original factory worker and test both source and staging verification failures, not only managed publication.

## Positive producer boundary requested by ROOT

The deferred positive readback at publisher-plan 392–424 depends on accepted standalone `UnitOfWork`/`NativeTerminal`, **not** `PublisherInvocation`, `owned_connection`, factory publisher quarantine or `restore_ownership.py`. Thus claim/intent/genesis/readback helper source, registered-init tests with explicit temporary/synthetic seams, and exact parent terminal-receipt tests can be developed independently after standalone acceptance. They do not authorize installed execution or complete the continuity project (main plan 32).

Actual Installer producer wiring has a narrower negative dependency that cannot be omitted: failed-install permanent fencing before destructive cleanup. Current `apps/core/src/tuntun_core/deploy/lifecycle.py:793–812` removes database/roots without that fence. Main plan 1059/1065 explicitly requires `ownership:close`; 1159–1186 provides mandatory fencing independent of journal skip. A producer that publishes intent/ready but enables current cleanup unchanged does not implement the agreed lifecycle. Either include the already-planned failed-install fencing dependency when enabling the Installer path, or leave that wiring held while developing isolated producer components. Full old-release restore/projection need not be imported merely to test positive readback; old-release rollback remains separately unaccepted until its own negative gates are complete.

There is also the concrete retention mismatch ROOT identified: main plan 954–966 requires migration retention to assign original references before any fallible append, while `_PositiveLease.retain_unreleased` at 1359–1365 constructs/concatenates a tuple first. The deferred `_pending_native` addition only protects readback. Correct the migration callback's preassignment/deny retention before executing positive producer failure cases; no positive return may follow its cleanup error. This is a local lifetime correction, not authority expansion. ROOT is reviewing the rollback controller and owns the precise bounded split.

No true major policy choice was discovered. Remaining decisions are the order of the already-authorized source increments and the exact runtime brief, with all installed/owner/Phase-1 acceptance still held.
