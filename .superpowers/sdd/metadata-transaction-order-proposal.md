# Metadata transaction-order singleton: exact accepted migration

Source-only proposal for ROOT's review/application. Replace only the complete definition below in `tests/integration/storage/test_owner_metadata_views.py`; add its shown test-local indirect decorator. No imports, shared helpers/fixtures, production services or neighboring definitions change.

## Source boundary

Fresh target SHA-256: `83e113b74c2001df4786e2a649922015143c538a8cca9f0b4c8746ab4373721e`.

The original span starts at line 1062 with `async def test_clock_after_entry_exact_authority_and_exception_rollback(runtime: Runtime) -> None:` and ends with `assert len(rollbacks) == 1 and _metadata_sql(rt) == []`, immediately before the existing `state,field,value` parameterization. The new decorator belongs only to this replacement, not the module or neighboring test.

Inspected unchanged dependencies:

- Existing `persona_metadata_runtime = consent_support.metadata_runtime` alias and `_canonical_await`, `importlib`, `sa`, `Any`, `datetime`, `OwnerRequestContext` imports already exist in the target.
- `tests/integration/storage/test_owner_consent_views.py`: `fba3da7c94aabbf59c5cb8b2fdf468e67f9513585333c270af20b9206519b4d2`.
- Real `apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_views.py`: `d5b51576b3aad44e3e1873ba0b63eb3d15d6299463564ee185e6f0d0ac9af300`.
- Accepted `tests/owner_lockout_support.py`: `06f6850fa97450e1c852e9872b4bb430363299ef4923c2ad462d8eeb093ae5c8`.

## Complete decorated replacement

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

## Original → replacement preservation map

| Original | Replacement and preserved meaning |
| --- | --- |
| Legacy `runtime: Runtime` / `rt = runtime` | Existing accepted `persona_metadata_runtime` with explicit `identity_base`; uses the same fixture-owned factory/clock/keys/actual current-authority service. No new runtime helper or seed. |
| `entered, rollbacks`, both event callback bodies | Verbatim. Events come from the actual owned engine, not manually invoked callbacks. |
| Complete `CheckedClock` body | Verbatim: `assert entered` precedes `rt.clock.now()`; monotonic remains exactly `0.0`. No clock replacement or advance. |
| Complete `DriftingAuthority` body | Verbatim: delegate the real current-authority call with the original UoW/context/time, then return a context changing only `session_version` to `2`. No fake success or altered denial cause. |
| `type(rt.reader)(...)` and original constructor arguments | Load the same real `SqlOwnerMetadataReader` through the already imported module. The accepted fixture has no `.reader`. Preserve all five arguments exactly; the existing legacy fixture's module-availability assertion is retained locally. Constructor performs no SQL or facade registration. |
| `rt.engine` in event registration/removal | Exact existing owner engine `rt.base.custody["engine"]`; reference only, no new owner, engine/factory constructor or engine-shaped proxy. |
| Listener registration → statement clear → try/read → finally/remove → final assertion | Same ordered block inside one canonical worker, after fixture setup. Both listeners are removed in the original `finally` boundary even when the reader raises unexpectedly. No SQL diagnostic or setup transaction is inserted into the measured interval. |
| Exact `PermissionError` match and reader call | Verbatim `owner_read_authority_mismatch`, `reader.profile(rt.context, rt.owner)`; the mismatch still follows successful actual authority validation and precedes profile SQL. |
| `assert len(rollbacks) == 1 and _metadata_sql(rt) == []` | Verbatim, after listeners are removed. No weakened count, filtered rollback list or broader privacy claim. |
| Test owns only two listener removals | Still true. Accepted fixture alone closes factory/engine/native files; local canonical wrapper only tracks and settles the exercise. The exercise returns `None`, not a Row/original/native handle. |

All nested clock/authority/event bodies retain their original lexical references to `rt`, `entered` and `rollbacks`. The sole new local coroutine closes over those same objects plus the real reader/owned engine. The accepted fixture has finished its own synthetic-session canonical setup before this coroutine starts, so no nested canonical worker is introduced. No profile/label/consent/enrollment seed is required because this read stops before profile projection.

Read-only JavaScript string reconstruction independently derived the fenced replacement from the current original using only the transformations above: exact equality, original 1,453 characters → replacement 1,851 characters (trailing separators excluded). This is source preservation evidence, not Python execution or a test result.

The synthetic persisted reader session remains explicit test data linked to the actual accepted fixture credential, checked by the real production authority. It is not a WebAuthn issuance, recovery qualification or family mutation proof.

## Finite check and limits

ROOT's initial accepted selector is exactly:

```text
tests/integration/storage/test_owner_metadata_views.py::test_clock_after_entry_exact_authority_and_exception_rollback
```

Source expansion is one `identity_base` case. Do not select the entire legacy module or run its old fixture to manufacture RED. Preserve any genuine migrated failure before correction; actual SQLAlchemy begin/rollback timing remains unverified until ROOT executes. A later proportionate gate may append this disjoint selector to the frozen metadata20 list (11 selectors/21 cases), without adding preliminary or historical results.

Whole-file preservation must show only this decorated replacement; all other definitions/imports/inter-definition source remain unchanged except a separately reviewed mechanical formatter successor. This is one async fixture-consumer migration, not removal of a full-builder call or permission to delete the legacy runtime. No search capture/handoff, Gate B decision, home/VPN, native ownership or product-policy change is needed.

Author performed only read-only source/hash inspection and this Markdown write. No Python/import/runtime/native/Git/network/source edit or cleanup; no passing result claimed.
