# Overview operation-corruption three cases — source feasibility and conditional proposal

## Recorded ROOT decision: not a normal async-original migration

**ROOT-approved minor test-only route adaptations; independent spec/quality review and application/runtime acceptance remain pending.** No source application, Python/import/test/native/static execution, Git/network action or manual cleanup occurred. Scope is only:

- `test_selector_rejects_dangling_operation_join`: two original `missing` values, proposal/session.
- `test_selector_excludes_fully_linked_foreign_operation_and_rejects_disagreement`: one original case.

Target `tests/integration/storage/test_owner_overview_snapshots.py` is **556277dbf0e7174b3cd4df5631c55839c03b175ea191a415d4b6cb9dda870e0a**, 49,324 characters, with the five subject-only definitions already migrated. This proposal does not edit them, the legacy fixture alias, any other test, shared `_prepared_pair`, or production/fixture code.

### Why a normal owned async original cannot preserve these windows

`UnitOfWork.__enter__` (unit_of_work.py:86) opens its connection and performs **BEGIN IMMEDIATE before returning**. Thus every `owner_original`/async `run_sync` starts inside a transaction; SQLite foreign-key enforcement cannot be switched off there. A direct replacement of the original `PRAGMA foreign_keys=OFF` block would leave enforcement on and reach an FK failure instead of the intended real dangling-join selector rejection.

Calling the real `UnitOfWork.rollback` (line178) sets `_finished=True`; `_active_connection` (line130) then rejects later SQL. Async `run_sync` likewise requires its original to remain active. The API does not provide “rollback but retain original for another BEGIN and readback.” The trigger case also deliberately rolls back the transaction **before** reading the restored row and trigger on the same connection. Changing to savepoints, verifying on a reopened async original, weakening the FK/error oracle, touching `tx.connection`/`uow._sync`, issuing transaction-control SQL behind the UOW's outcome model, or resetting its flags is not an approved solution.

This is a concrete API seam, not an authorization failure in the selector. There is no complete same-`AsyncUnitOfWork` proposal for these exact sequences using its supported interface.

## Existing custody route that can preserve the original physical-connection sequence

`tests/fixtures/owner_lockout_custody.py:376::owner_sync_connection(custody, commit=False)` is already an existing test custody helper, not a new owner or factory:

1. It calls `require_owner_observation(custody)` before opening anything. That demands all observed async originals terminally released, all earlier native reservations/registry entries released, and no retained custody error. The proposed async seed/read workers finish before this connection is opened.
2. It calls `custody["engine"].connect()` on the exact installed, observed engine. With default `commit=False`, it does **not** execute BEGIN on entry. Its one yielded SQLAlchemy Connection therefore supports the original FK-OFF-before-BEGIN sequence.
3. Existing `_observe_owner_allocations` roots that connection construction before raw native acquisition, captures the actual qualified native/path guard before later bind checkpoints, and associates it with this same custody. The existing engine uses `NullPool`; no second engine/factory, different installation, reopened factory, new custody record or independent runtime owner is introduced.
4. The test runs its entire original corruption/rollback/restoration block within that one lexical connection, without an `await`, task transfer, exposed driver/raw handle or returned cursor/Row. The same physical connection performs OFF→commit→BEGIN→corruption→ROLLBACK→ON→commit→row/FK checks, or trigger-SQL capture→BEGIN→drop/change→ROLLBACK→row/trigger/FK checks.
5. On normal return, the existing helper rolls back the remaining read transaction before closing. On errors it retains the primary exception, performs its existing close and then rechecks genuine connection/native/path/registry release. Failures are recorded in custody diagnostics/errors; no test-owned close flags, fabricated receipt, quarantine reset, retry/dispose/delete or manual extra cleanup is supplied.
6. The outer accepted fixture alone still closes the factory/engine/files. The helper closes only its own observed Connection using the already existing supported helper implementation.

**Invariant difference:** the corruption phase is intentionally a separate **synchronous observed connection**, just as the original test had a raw connection after async seed originals. It is *not* an async UOW and has no invented TransactionOutcome. It runs synchronously in the test task, not on the factory executor. That is a minor test-route adaptation for ROOT to decide, not an assertion that the entire case is now async-only. No concurrency is introduced. The original rollback/FK/trigger assertions stay stronger than substituting an earlier failure; existing custody independently proves eventual native release.

The original foreign admin-session seed can use its already implemented `custody=` route, `support.auth._seed_admin_session(engine, principal, custody=...)` (test_production_owner_passkeys.py:507). That preserves its exact INSERT OR IGNORE values/timestamp and separate transaction while using the same existing observed connection helper; it adds no credential/login/grant. Do not silently replace it with a differently shaped session repository call.

ROOT has now selected this route for these three cases after reading the complete proposal `8399fdccc82fb16523c83edd0f053bfd159e9a21e431dda389dea9dc261343b5` (`41c716`), actual owner-sync/capture/release gates (`0b1e19`, `84a34f`), and actual admin-session seed/UOW entry/terminal rollback (`3648dc`). The approval is specifically to use the existing observed synchronous connection **after all genuine async originals settle**, retaining the same-physical-connection corruption/restoration sequence with no await inside that scope. It grants no new owner/factory, raw-handle access, manual cleanup, shared-helper change or alternative transaction model. The same-async-original limitation above remains a factual distinction, not a pending request to weaken the test.

## Real action-writer setup, without reopened registration

The existing `_prepared_pair` constructs real signed/encrypted synthetic proposal material and calls `uow.action_proposals.insert` plus the actual `uow.prepared_mutations.insert_once_in_uow`. Its body/UUID allocation order/crypto/provenance/record fields remains untouched.

For these two setup originals only, bind the real existing descriptor to that **actual original**:

```python
uow.action_proposals = action_repository_facades()["action_proposals"].bind(uow)
```

The actual descriptor constructs `SqlActionProposalRepository(uow)`; this is the same per-original binding operation that `AsyncUnitOfWork.__aenter__` normally performs. No fake facade, proxy original, registry reopening, raw proposal INSERT substitute, factory change or action authorization success is manufactured. ROOT separately inspected the actual facade binding (`67ed4a`) and approved this per-original attachment together with the synchronous route, preserving unchanged `_prepared_pair` and its current real writer. Existing prepared-mutation facade and actual writer validation remain. Synthetic foreign household/owner/session are the **original test data**, not an additional native/runtime owner or newly qualified family principal.

## Exact import-only adjustment

Keep all other imports and both fixture aliases intact; add only the existing helper:

```diff
-from tests.fixtures.owner_lockout_custody import owner_original
+from tests.fixtures.owner_lockout_custody import owner_original, owner_sync_connection
```

## Complete decorated replacements, pending independent review

```python
@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
@pytest.mark.parametrize("missing", ["proposal", "session"])
async def test_selector_rejects_dangling_operation_join(
    persona_metadata_runtime: Any, missing: str
) -> None:
    rt = persona_metadata_runtime

    async def seed():
        async with owner_original(rt.factory) as uow:
            uow.action_proposals = action_repository_facades()["action_proposals"].bind(uow)
            proposal, prepared = await _prepared_pair(rt, uow, 1)
            await uow.commit()
        assert uow.transaction_outcome.state == "committed"
        assert uow.transaction_outcome.exit_complete and uow.terminal_release_complete
        return proposal, prepared

    proposal, prepared = await _canonical_await(rt.factory, seed())
    with owner_sync_connection(rt.base.custody) as connection:
        connection.exec_driver_sql("PRAGMA foreign_keys=OFF")
        connection.commit()
        connection.exec_driver_sql("BEGIN IMMEDIATE")
        try:
            if missing == "proposal":
                connection.exec_driver_sql(
                    "DELETE FROM action_proposals WHERE id=?", (str(proposal.proposal_id),)
                )
            else:
                connection.exec_driver_sql(
                    "DELETE FROM admin_sessions WHERE id=?",
                    (str(prepared.admin_session_id),),
                )
            with pytest.raises(ValueError, match="operation_binding_invalid"):
                select_owner_overview(connection, rt.household, rt.clock.now())
        finally:
            try:
                connection.exec_driver_sql("ROLLBACK")
                connection.rollback()
            finally:
                connection.exec_driver_sql("PRAGMA foreign_keys=ON")
                connection.commit()
        table = "action_proposals" if missing == "proposal" else "admin_sessions"
        row_id = proposal.proposal_id if missing == "proposal" else prepared.admin_session_id
        assert (
            connection.exec_driver_sql(
                f"SELECT count(*) FROM {table} WHERE id=?", (str(row_id),)
            ).scalar_one()
            == 1
        )
        assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1
```

```python
@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
async def test_selector_excludes_fully_linked_foreign_operation_and_rejects_disagreement(
    persona_metadata_runtime: Any,
) -> None:
    rt = persona_metadata_runtime
    foreign_household, foreign_owner, foreign_session = uuid4(), uuid4(), uuid4()

    def insert_household(connection):
        connection.exec_driver_sql(
            "INSERT INTO households "
            "(id,display_label_ciphertext,timezone,created_at) VALUES (?,?,?,?)",
            (
                str(foreign_household),
                b"overview-foreign-operation",
                "Asia/Singapore",
                utc_storage(rt.clock.now()),
            ),
        )

    await _canonical_await(rt.factory, _canonical_sql(rt.factory, insert_household, commit=True))
    await _canonical_await(
        rt.factory,
        support._accepted_profile(
            rt, household=foreign_household, subject=foreign_owner, profile_class="owner"
        ),
    )

    def insert_owner(connection):
        connection.exec_driver_sql(
            "INSERT INTO current_owner_authority "
            "(household_id,subject_id,owner_generation,changed_at) VALUES (?,?,1,?)",
            (str(foreign_household), str(foreign_owner), utc_storage(rt.clock.now())),
        )

    await _canonical_await(rt.factory, _canonical_sql(rt.factory, insert_owner, commit=True))
    foreign_principal = rt.context.principal.model_copy(
        update={
            "admin_session_id": foreign_session,
            "household_id": foreign_household,
            "subject_id": foreign_owner,
        }
    )
    support.auth._seed_admin_session(
        rt.base.custody["engine"], foreign_principal, custody=rt.base.custody
    )
    foreign_runtime = SimpleNamespace(
        household=foreign_household,
        owner=foreign_owner,
        context=SimpleNamespace(principal=foreign_principal),
        clock=rt.clock,
    )

    async def seed_and_exclude():
        async with owner_original(rt.factory) as uow:
            uow.action_proposals = action_repository_facades()["action_proposals"].bind(uow)
            foreign_proposal, _ = await _prepared_pair(foreign_runtime, uow, 1)
            await uow.commit()
        assert uow.transaction_outcome.state == "committed"
        assert uow.transaction_outcome.exit_complete and uow.terminal_release_complete
        async with owner_original(rt.factory) as uow:
            excluded = await uow.run_sync(
                lambda tx: select_owner_overview(tx, rt.household, rt.clock.now())
            )
            await uow.rollback()
        assert overview_snapshot_from_data(excluded).pending_operation_count == 0
        return foreign_proposal

    foreign_proposal = await _canonical_await(rt.factory, seed_and_exclude())

    with owner_sync_connection(rt.base.custody) as connection:
        original_trigger_sql = connection.exec_driver_sql(
            "SELECT sql FROM sqlite_master WHERE type='trigger' "
            "AND name='action_proposals_session_binding_immutable'"
        ).scalar_one()
        connection.commit()
        connection.exec_driver_sql("BEGIN IMMEDIATE")
        try:
            connection.exec_driver_sql("DROP TRIGGER action_proposals_session_binding_immutable")
            connection.exec_driver_sql(
                "UPDATE action_proposals SET household_id=? WHERE id=?",
                (str(rt.household), str(foreign_proposal.proposal_id)),
            )
            with pytest.raises(ValueError, match="operation_binding_invalid"):
                select_owner_overview(connection, rt.household, rt.clock.now())
        finally:
            connection.exec_driver_sql("ROLLBACK")
            connection.rollback()
        assert connection.exec_driver_sql(
            "SELECT household_id FROM action_proposals WHERE id=?",
            (str(foreign_proposal.proposal_id),),
        ).scalar_one() == str(foreign_household)
        assert (
            connection.exec_driver_sql(
                "SELECT sql FROM sqlite_master WHERE type='trigger' "
                "AND name='action_proposals_session_binding_immutable'"
            ).scalar_one()
            == original_trigger_sql
        )
        assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1
```

## Preservation and failure boundaries

Independent JavaScript source comparison confirmed **both complete original corruption/restore/check windows are byte-identical** after only replacing the outer `with rt.engine.connect()` with `with owner_sync_connection(rt.base.custody)`. No literal SQL, nested finally, target ID, expected ValueError/match, restored count1, foreign-household value, trigger SQL equality or FK=1 assertion is changed.

Dangling setup retains one actual proposal/preparation commit before the corruption connection. Foreign setup retains the three separate household/profile/current-owner commits, separate exact admin-session seed commit, one actual foreign proposal/preparation commit, and one distinct rollback-only real selector read proving excluded pending count0 **before** the trigger corruption. The foreign trigger still is dropped only within the transaction and restored by real rollback, not recreated manually. Profile seeding uses the existing SQL-only `support._accepted_profile` with exactly the original household/subject/class arguments.

The proposed owner-original callbacks return only safe domain records/detached selector data; SQL seed callbacks return `None`. Synchronous restoration scalars/trigger text remain lexical; no connection/raw native/Row crosses a worker return. Both tests share the existing identity-base clock/keys/factory/custody; no clock mutation or authority stand-in is needed. All other source, including prior accepted subject6, remains outside the replacement spans.

If an original `BEGIN`, PRAGMA, rollback, trigger assertion or custody close fails, preserve the failure and installation state. Do not claim helper-level close makes an unproved rollback/restoration valid. Native execution must remain ROOT-only and serialized; a failed ownership/terminal proof must not be followed by cleanup improvisation or reuse.

## Exact dependencies read and pinned

| Dependency | SHA-256 |
| --- | --- |
| target snapshot module | `556277dbf0e7174b3cd4df5631c55839c03b175ea191a415d4b6cb9dda870e0a` |
| accepted metadata helper module | `279000366f39aea141c50f7c8c97b6d3337d24fa7b2f6634ea61a24d89af5f1d` |
| owner custody helper | `329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97` |
| lockout support | `06f6850fa97450e1c852e9872b4bb430363299ef4923c2ad462d8eeb093ae5c8` |
| exact existing admin-session seed | `0a6d6f3372dea539c67ca03a3fd283da043c621be6357de152f4edec7db388c3` |
| UnitOfWork | `b00ee41d8c2a8ba6f8cdd7fde7a3d1e400a38e84b6ba75f1de139c940821dec0` |
| AsyncUnitOfWork | `6a0fb07c17dc1297c222b8e721dae92d2bb173c622d546642bab6e29bc6e8963` |
| engine/NullPool | `57b8e37817621e6234162b7bc99c49fc56a4530b08dfd1f7b2b62a50458b1f46` |

ROOT-only application gate: retain the two recorded route decisions, obtain independent review, prove baseline/whole-file reconstruction with only one import and two definitions changed, obtain actual exact three-case accepted execution and terminal evidence under unchanged supervision, then choose a frozen compatibility selection. This decision-only successor leaves all four code blocks unchanged from `8399fdcc`; approval of the adaptations is not independent code review or runtime acceptance. This is neither a whole snapshot-module migration nor acceptance of other operation/dispatch/HTTP cases. No broader fixture retirement, full-search/Gate B/home/Phase1 claim follows.
