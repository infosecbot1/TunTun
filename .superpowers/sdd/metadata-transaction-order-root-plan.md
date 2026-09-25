# Metadata transaction-order migration implementation plan

> For agentic workers: use subagent-driven-development with independent spec and
> quality review. Standing ROOT-only implementation/runtime restrictions override
> delegated edits/tests/commits. Source-only agents may write Markdown proposals.

**Goal:** Move the existing transaction-order/authority-mismatch/rollback case to
accepted same-owner async custody while preserving every original behavioral oracle.

**Architecture:** Existing identity_base + persona_metadata_runtime supplies the
real factory, authority and owned engine. Keep real reader construction/clock/
authority unchanged and run the original measured listener/read/assertion block
inside one tracked canonical worker. No new fixture, production API or cleanup.

**Tech stack:** Existing Python3.12 .venv, pytest, SQLAlchemy events, SQLCipher.

## Global constraints

Previous goal turn = PROGRESS: corrected capture66, actual native teardown and
independent audit closed. Current44 source hashes match af33ff; old results are
historical baseline evidence, not newly executed tests.
Existing linked worktree verified abdaa5/cbff85, branch ce99ed. Preserve dirty
work; no Git writes/install. Space f2ada2 =2,586,520KiB above512MiB floor.
ROOT alone edits Python and executes Python/import/pytest/statics/native.
Existing 180s process-group supervisor,512MiB floor,max2 groups,native alone;
existing .venv/no-bytecode/no-pytest-cache/unique scratch.
Only genuine issued_install+lockout_case native custody; no new owner/factory/
reopen/transfer/manual native cleanup/quarantine clear. No network/listener/
installedDB/credentials/nativeauth/VPN/robot changes. Do not select old runtime
or whole legacy module. Minor internal design is already delegated by user;
no product-policy or major GateB decision is inferred or asked again.

## Design decision

Use the accepted fixture plus the existing canonical worker. A new production
wrapper would add no needed behavior; deleting the legacy fixture would remove
unmigrated coverage. Neither is included. No visual/product choice arises.

The complete old test is the preexisting behavioral specification. This task
changes test ownership, not production behavior; no new production code precedes
a test. Do not manufacture RED by launching prohibited legacy native custody.
Record any real accepted failure and diagnose without weakening the oracle.

## Task 1: Exact existing-case replacement

Modify only tests/integration/storage/test_owner_metadata_views.py, original
83e113b74c2001df4786e2a649922015143c538a8cca9f0b4c8746ab4373721e.
Beforeimage /private/tmp/tuntun-metadata-order.AxWiNe/test_owner_metadata_views.before.py
hash6233cf matches. Consume actual accepted fixture and _canonical_await; produce
the same named singleton with explicit identity_base parameter. No import change.
Complete proposal2ab4b5d2 ROOT-read70cd60 is reproduced below.

```python
@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
async def test_clock_after_entry_exact_authority_and_exception_rollback(
    persona_metadata_runtime: Any,
) -> None:
    rt = persona_metadata_runtime
    entered, rollbacks = [], []

    def begin(conn: Any) -> None:
        entered.append(True)

    def rollback(conn: Any) -> None:
        rollbacks.append(True)

    class CheckedClock:
        def now(self) -> datetime:
            assert entered
            return rt.clock.now()

        def monotonic(self) -> float:
            return 0.0

    class DriftingAuthority:
        async def require_current_in_uow(self, uow: Any, context: Any, now: datetime) -> Any:
            await rt.service.require_current_in_uow(uow, context, now)
            return OwnerRequestContext(
                principal=context.principal.model_copy(update={"session_version": 2})
            )

    assert importlib.util.find_spec(MODULE) is not None, "owner metadata reader is required"
    reader = importlib.import_module(MODULE).SqlOwnerMetadataReader(
        household_id=rt.household,
        async_uow_factory=rt.factory,
        clock=CheckedClock(),
        keys=rt.keys,
        authority=DriftingAuthority(),
    )
    engine = rt.base.custody["engine"]

    async def exercise() -> None:
        sa.event.listen(engine, "begin", begin)
        sa.event.listen(engine, "rollback", rollback)
        rt.statements.clear()
        try:
            with pytest.raises(PermissionError, match="owner_read_authority_mismatch"):
                await reader.profile(rt.context, rt.owner)
        finally:
            sa.event.remove(engine, "begin", begin)
            sa.event.remove(engine, "rollback", rollback)
        assert len(rollbacks) == 1 and _metadata_sql(rt) == []

    await _canonical_await(rt.factory, exercise())
```

- [x] Read original test/fixture/reader/canonical helper and current checkpoints.
- [x] Record exact beforeimage and verify previously closed source pins.
- [x] Read independent proposal review; resolve spec/quality findings.
- [x] Apply only complete decorated replacement and prove full-file equality.
- [x] ROOT singleton via supervisor at /private/tmp/tuntun-metadata-order.AxWiNe/focus;
  exact selector 'tests/integration/storage/test_owner_metadata_views.py::test_clock_after_entry_exact_authority_and_exception_rollback', expect1 actual case+fixture teardown, not a model.
- [x] Ruff/format and whole unchanged-neighbor/normalized original-body AST proof.
- [x] Independent applied review and final metadata21 (11 exact selectors), not
  whole modules; expect19 database-backed+2 non-native. Focus overlaps21.
- [x] Fresh44 pins/unchanged full-builder inventory, independent execution audit,
  four checkpoints. Do not turn singleton progress into full goal completion.

Command suffix for focus:
.venv/bin/python -B -m pytest -q --tb=short -p no:cacheprovider
--basetemp=/private/tmp/tuntun-metadata-order.AxWiNe/focus 'tests/integration/storage/test_owner_metadata_views.py::test_clock_after_entry_exact_authority_and_exception_rollback'
Prepend the existing ROOT boundedBase supervisor exactly. Final uses /final and
the saved metadataOrderFinalNodes manifest (prior metadata20 + this singleton).

The clock still checks actual begin before reading time; actual authority is
called before changing only session_version=2; exact PermissionError,
one real rollback and no metadata SQL remain. Remove both listeners in finally
before fixture shutdown. The owned reader session is synthetic fixture data,
not WebAuthn issuance/recovery/family qualification. Inventory stays37 outstanding
full-builder expressions; a fixture consumer is not that separate inventory.
