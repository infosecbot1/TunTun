# Event-storage observer proposal

Source-only exact replacement proposal for the two remaining observer definitions and all three of their existing source-expanded cases. This is not implementation or execution authorization. ROOT alone may apply Python/import/static/native changes and run verification.

## Pins and dependency

- Current `tests/integration/storage/test_owner_approval_event_storage.py` SHA256: `ea07b15c4bff15ea884be101a485a4ae2be5083cf6aaae2c68b4386cf0b5207a`.
- Exact helper dependency proposal `.superpowers/sdd/approval-event-storage-reads-proposal.md` SHA256: `38f622ea1beb5f91b72777c5e30017eddbac61a55b0fda1aac2a41d3c0b68797`. Its proposed `_accepted_stored_pair_source_scalars` must be present when the second replacement is applied; ROOT is applying that dependency separately.
- Frozen original `/private/tmp/tuntun-event-storage-opening.4EtHjf/before.py` SHA256: `6a464e96f93cdd7d8acc11503a003f0e184f9120d835884398c207e25bac08e7`.
- Accepted full-production provider `tests/integration/storage/test_owner_approval_evidence_producers.py` SHA256: `7b3bc4fa730e7f0313a2bb136205eafa464b3cb6a331bef3a8337064a3617b36`.
- Ownership/canonical sources remain pinned at `tests/fixtures/owner_lockout_custody.py` SHA256 `329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97` and `tests/owner_lockout_support.py` SHA256 `17f33038a19355005a14e558b9919acc3f9529a259861ff662f33c0466edeabc`.

## Capability and interval decision

Existing capability is sufficient. Each case creates one genuine full action-memory production with `support._accepted_action_memory_production(case)` inside one `lockout_support._canonical_await(case.factory, exercise())`, uses the existing accepted stage/put/stored or source-scalar helpers, allocates the directly observed reader with `owner_original(production.factory)`, and ends with `require_owner_observation(case.custody)`.

The SQL observer attaches only to the actual owner engine, `case.custody["engine"]`, and only for the original interval from immediately before the repository read through the original `finally`. It is not attached to a proxy or production convenience object. The caller thread identity, signer-opening records, SQL statements, and exact observed original `run_sync` instance are all created inside the canonical exercise. The watcher remains attached to that one allocated original only.

Preserve the original cleanup statement order exactly: `event.remove(...)` first and `await uow.rollback()` second. Do not nest them or add a secondary cleanup wrapper. Therefore, if listener removal raises, Python skips the following explicit rollback exactly as in the original; that removal error remains the primary exception passed through `owner_original`, whose already accepted exit/close policy applies. This proposal adds no stronger cleanup or exception-chaining policy.

No new factory, owner/lifecycle primitive, repository facade, authority, engine, observer abstraction, helper, retry, timeout, cleanup rule, or cancellation behavior is proposed. The local `from sqlalchemy import event` remains local, so no import change is needed.

## Exact three-case inventory

| Definition | Original matrix | Cases |
| --- | --- | ---: |
| `test_original_pair_async_uses_one_primitive_worker_and_opens_outside_worker` | none | 1 |
| `test_initial_request_clean_format1_requires_no_event_and_never_writes` | namespace(action,memory) | 2 |
| **Total** | | **3** |

The added indirect `lockout_case` decorator has one accepted value and therefore does not multiply these counts. Preserve the displayed original `namespace` values and order exactly.

## Exact replacement: one primitive worker and caller-thread opens

Replace the complete original definition and decorator with:

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_original_pair_async_uses_one_primitive_worker_and_opens_outside_worker(
    lockout_case, monkeypatch
):
    from sqlalchemy import event

    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        request, sealed = await _accepted_event_stage(production)
        decision = _decision(request, sealed)
        await _accepted_event_put(production, decision)
        await _accepted_event_put(production, _closure(request, sealed), kind="closure")
        repo = _repo()
        signer_type = type(support._signer())
        caller = threading.get_ident()
        opens = []
        statements = []

        def trace(connection, cursor, statement, parameters, context, executemany):
            statements.append(statement)

        for kind in ("request", "decision", "closure"):
            original = getattr(signer_type, f"open_{kind}")

            def observed(self, sealed_value, *, _original=original, _kind=kind):
                opens.append((_kind, threading.get_ident()))
                return _original(self, sealed_value)

            monkeypatch.setattr(signer_type, f"open_{kind}", observed)
        async with owner_original(production.factory) as uow:
            original_run_sync = uow.run_sync
            calls = []

            async def watched(callback):
                calls.append(callback)
                return await original_run_sync(callback)

            monkeypatch.setattr(uow, "run_sync", watched)
            event.listen(case.custody["engine"], "before_cursor_execute", trace)
            try:
                assert await repo.require_existing_decision_in_uow(
                    uow, key=request.key, household_id=request.household_id
                ) == (request, decision)
                assert len(calls) == 1
                assert {kind for kind, _ in opens} == {"request", "decision", "closure"}
                assert all(thread == caller for _, thread in opens)
                assert statements
                assert all(sql.lstrip().upper().startswith("SELECT") for sql in statements)
            finally:
                event.remove(case.custody["engine"], "before_cursor_execute", trace)
                await uow.rollback()

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
```

This retains the exact repository pair equality, one-call oracle, complete signer-kind set, caller-thread oracle, nonempty SQL oracle, and SELECT-only oracle in their original order. Staging and the two committed event writes now use the accepted paths before the directly observed original is allocated. The one `run_sync` watcher still delegates to the exact saved method of that original; neither staging nor post-read checks add calls to the watched original. The signer hooks still invoke the exact methods captured before each patch.

## Exact replacement: clean format-1 initial request

Replace the complete original definition and decorators with:

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("namespace", ("action", "memory"))
async def test_initial_request_clean_format1_requires_no_event_and_never_writes(
    lockout_case, namespace, monkeypatch
):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        request, _ = await _accepted_event_stage(production, namespace)
        request_before = await support._accepted_action_sealed(
            production, namespace, request.key.request_id
        )
        source_before = await _accepted_stored_pair_source_scalars(production, request.key)
        caller = threading.get_ident()
        opens = []
        signer_type = type(support._signer())
        original_open = signer_type.open_request

        def observed_open(self, value):
            opens.append(threading.get_ident())
            return original_open(self, value)

        monkeypatch.setattr(signer_type, "open_request", observed_open)
        async with owner_original(production.factory) as uow:
            calls = []
            original_run_sync = uow.run_sync

            async def watched(callback):
                calls.append(callback)
                return await original_run_sync(callback)

            monkeypatch.setattr(uow, "run_sync", watched)
            try:
                assert (
                    await _repo().require_initial_request_in_uow(
                        uow, key=request.key, household_id=request.household_id
                    )
                    == request
                )
                assert len(calls) == 1
                assert opens == [caller]
                assert await uow.run_sync(lambda tx: _rows(tx, request.key)) == ()
            finally:
                await uow.rollback()
        assert (
            await support._accepted_action_sealed(
                production, namespace, request.key.request_id
            )
            == request_before
        )
        assert (
            await _accepted_stored_pair_source_scalars(production, request.key)
            == source_before
        )

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
```

This preserves the authenticated request equality, the original one-call assertion before the explicit empty-event query, exactly one request opening on the canonical caller thread, unconditional rollback, and both full post-rollback byte/scalar comparisons. The explicit `_rows` query remains on the same watched original and still occurs after `len(calls) == 1`; therefore it does not weaken or reinterpret the production reader's one-primitive-call oracle.

## Application boundary

Apply only the two complete definition replacements above after the pinned source-scalar dependency is available. Do not alter any other test, helper, import, decorator value order, query, assertion, listener interval, or rollback order. This document makes no source-edit, collection, static-analysis, native-test, or execution claim.
