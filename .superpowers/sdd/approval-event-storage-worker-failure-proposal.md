# Event-storage worker/failure batch: complete exact replacements

ROOT-approved minor existing-capability route from remaining design fa9923a3511dbc8cd73279ac1d74beefdc1e4a60710ad34611b2939e6df6368c. Two definitions / six cases only; cancellation is excluded. This document does not change live source.

Reuse existing imports, plugin registration, and all helpers unchanged. No new imports/helpers. Each replacement uses one accepted guest-services case, genuine full action-memory composition, and one unchanged-budget canonical exercise.

Source pins:
- Frozen original: /private/tmp/tuntun-event-storage-opening.4EtHjf/before.py, SHA256 6a464e96f93cdd7d8acc11503a003f0e184f9120d835884398c207e25bac08e7.
- Current event module: tests/integration/storage/test_owner_approval_event_storage.py, SHA256 68af05889211754af8e736055565537a248b0c4f5988be1107a181c68d8ebf5c.

## Exact replacements

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("kind", ("decision", "closure"))
async def test_async_storage_uses_one_real_run_sync_and_returns_none(lockout_case, monkeypatch, kind):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        request, sealed = await _accepted_event_stage(production)
        value = _decision(request, sealed) if kind == "decision" else _closure(request, sealed)
        async with owner_original(production.factory) as uow:
            original = uow.run_sync
            results = []

            async def observed(callback):
                result = await original(callback)
                results.append(result)
                return result

            monkeypatch.setattr(uow, "run_sync", observed)
            try:
                assert await getattr(_repo(), f"put_{kind}_in_uow")(uow, value) is None
                assert results == [None]
            finally:
                await uow.rollback()
        assert await _accepted_event_stored(production, request.key) == ()

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("namespace", ("action", "memory"))
@pytest.mark.parametrize("kind", ("decision", "closure"))
async def test_post_insert_failure_rolls_back_event_and_preserves_unrelated_request(
    lockout_case, namespace, kind
):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        request, sealed = await _accepted_event_stage(production, namespace)
        other, other_sealed = await _accepted_event_stage(production, namespace)
        unrelated = _closure(other, other_sealed)
        await _accepted_event_put(production, unrelated, kind="closure")
        preserved = await _accepted_event_stored(production, other.key)
        value = _decision(request, sealed) if kind == "decision" else _closure(request, sealed)
        async with owner_original(production.factory) as uow:
            try:

                def fail(tx):
                    assert getattr(_repo(), f"put_{kind}_in_tx")(tx, value) is None
                    assert len(_rows(tx, request.key)) == 1
                    raise RuntimeError("deliberate post-insert failure")

                with pytest.raises(RuntimeError, match="deliberate post-insert failure"):
                    await uow.run_sync(fail)
            finally:
                await uow.rollback()
        assert await _accepted_event_stored(production, request.key) == ()
        assert await _accepted_event_stored(production, other.key) == preserved

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
```

## Preservation report

- Original matrices unchanged: kind(decision,closure)=2 and namespace(action,memory) × kind(decision,closure)=4. One indirect case introduces no multiplier.
- All seven original assert statements retained: three in observer test and four in failed-insert test.
- Observer patches only the exact owned original instance, captures its real run_sync, awaits that callable once, records its actual None result, and checks results == [None] before finally rollback. No extra observed query/helper is inserted; post-rollback read uses a separate accepted original.
- Failed-insert test retains both public stages, committed unrelated closure and initial byte capture before the failed transaction. Its synchronous callback performs the actual put, verifies None, verifies the inserted row exists, then raises the identical RuntimeError. The same pytest.raises type/message encloses only run_sync. Finally rollback and both post-rollback controls remain in original order.
- Only ownership/staging/read/put routes change. Existing callbacks return None or raise; no unsafe native result is introduced. Legacy helpers and shared exports remain unchanged. No new worker task, factory, lifecycle, production behavior, timeout or cancellation logic.
- Source-text inspection only; no Python/imports/statics/native/Git/source edits. ROOT must independently check exactness and execute approved six cases; no pass claim.

