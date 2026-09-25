# Event-storage caller transaction and constraint proposal

Source-only exact replacement proposal for seven cases across three definitions. This is not implementation or execution authorization.

## Pins and feasibility

- Current `tests/integration/storage/test_owner_approval_event_storage.py` SHA256: `68af05889211754af8e736055565537a248b0c4f5988be1107a181c68d8ebf5c`.
- Frozen original `/private/tmp/tuntun-event-storage-opening.4EtHjf/before.py` SHA256: `6a464e96f93cdd7d8acc11503a003f0e184f9120d835884398c207e25bac08e7`.
- Existing source capability is sufficient; no new production lifecycle, transaction, or cleanup capability is needed.
- All three replacements use `support._accepted_action_memory_production(case)`, run their exercise through `lockout_support._canonical_await(case.factory, exercise())`, and finish with `require_owner_observation(case.custody)`.
- Every directly allocated UoW is created inside the canonical worker with `owner_original(production.factory)`. No original is allocated by the controller or transferred between tasks.
- The caller-transaction replacement deliberately does **not** use `_accepted_event_stage`: that helper stages and commits before returning, which would split the source request and event across transactions. It keeps the real `service.stage_in_uow`, request load, event insertion, in-transaction row assertion, and optional commit in one exact caller-owned original. The accepted action attachment remains before that transaction, matching the original prerequisite ordering.
- The schema replacement may use `_accepted_event_stage`, and the immutability replacement may use `_accepted_event_stage`, `_accepted_event_put`, and `_accepted_event_stored`, because those helpers preserve the original setup/read/write boundaries. Neither failed-write replacement disables foreign keys, check constraints, or triggers. The original `IntegrityError` scopes and explicit rollback boundaries remain intact.

## Exact replacement: caller transaction

Replace the complete original definition and decorators with:

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("namespace", ("action", "memory"))
@pytest.mark.parametrize("commit", (False, True))
async def test_source_request_and_event_share_exact_caller_transaction(
    lockout_case, namespace, commit
):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        context = support._context_for(production)
        draft = (
            support._action(production, "budget")
            if namespace == "action"
            else support._memory(production, context)
        )
        if namespace == "action":
            await support._accepted_action_attach(production, draft, context)
        service = (
            production.runtime.action_proposals
            if namespace == "action"
            else production.runtime.memory_proposals
        )
        async with owner_original(production.factory) as uow:
            try:
                await service.stage_in_uow(uow, draft, context)
                key = ApprovalRequestKey(namespace, draft.proposal_id, 1)
                raw = await _repo().load_request_data_in_uow(uow, key)
                assert raw is not None
                sealed = SealedApprovalEvidence(
                    raw[0], CommitmentValue("HMAC-SHA-256", raw[1], raw[2])
                )
                request = support._signer().open_request(sealed)
                await _repo().put_decision_in_uow(uow, _decision(request, sealed))
                assert len(await uow.run_sync(lambda tx: _rows(tx, key))) == 1
                if commit:
                    await uow.commit()
            finally:
                if not commit:
                    await uow.rollback()
        async with owner_original(production.factory) as uow:
            try:
                for table, identity in (
                    (f"{namespace}_proposals", "id" if namespace == "action" else "proposal_id"),
                    (f"{namespace}_approval_request_evidence", "request_id"),
                    (f"{namespace}_approval_event_evidence", "request_id"),
                ):
                    count = await uow.run_sync(
                        lambda tx, table=table, identity=identity: tx.exec_driver_sql(
                            f"SELECT count(*) FROM {table} WHERE {identity}=?",
                            (str(draft.proposal_id),),
                        ).scalar_one()
                    )
                    assert count == int(commit)
            finally:
                await uow.rollback()

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
```

This retains the original parameter order and four-case matrix, the same real action/memory draft construction, the same action-only attach ordering, the same service selection, and the same three-table SQL/count oracle. For `commit=False`, the first original is explicitly rolled back exactly where the original rolled back; for `commit=True`, it is explicitly committed and is not given a replacement rollback. The second read original is always rolled back.

## Exact replacement: unsupported outer slots

Replace the complete original definition and decorators with:

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("column,value", (("request_version", 2), ("record_kind", "unknown")))
async def test_schema_rejects_unsupported_outer_slots_without_disabling_constraints(
    lockout_case, column, value
):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        request, sealed = await _accepted_event_stage(production)
        signed = support._signer().seal_decision(_decision(request, sealed))
        values = [
            str(request.key.request_id),
            1,
            "decision",
            signed.payload,
            signed.commitment.key_id,
            signed.commitment.value_b64,
        ]
        values[1 if column == "request_version" else 2] = value
        async with owner_original(production.factory) as uow:
            try:
                with pytest.raises(IntegrityError):
                    await uow.run_sync(
                        lambda tx: (
                            tx.exec_driver_sql(
                                "INSERT INTO action_approval_event_evidence "
                                "(request_id,request_version,record_kind,payload,key_id,mac) "
                                "VALUES (?,?,?,?,?,?)",
                                tuple(values),
                            ).rowcount
                        )
                    )
                assert await uow.run_sync(lambda tx: _rows(tx, request.key)) == ()
            finally:
                await uow.rollback()

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
```

This retains the original two-value matrix, signed payload construction, positional mutation of only the selected outer slot, exact `INSERT`, `IntegrityError` boundary around only the real `run_sync` write, same-transaction empty-row assertion, and final rollback. No PRAGMA or schema mutation is introduced, so the live constraints stay enabled.

## Exact replacement: real immutability trigger

Replace the complete original definition and decorators with:

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_real_event_immutability_trigger_is_preserved(lockout_case):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        request, sealed = await _accepted_event_stage(production)
        await _accepted_event_put(production, _decision(request, sealed))
        before = await _accepted_event_stored(production, request.key)
        async with owner_original(production.factory) as uow:
            try:
                with pytest.raises(IntegrityError, match="approval evidence immutable"):
                    await uow.run_sync(
                        lambda tx: (
                            tx.exec_driver_sql(
                                "UPDATE action_approval_event_evidence SET mac=mac "
                                "WHERE request_id=?",
                                (str(request.key.request_id),),
                            ).rowcount
                        )
                    )
            finally:
                await uow.rollback()
        assert await _accepted_event_stored(production, request.key) == before

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
```

This retains the original committed real decision, pre-update byte snapshot, exact no-op `UPDATE`, exact trigger-message match, `IntegrityError` scope, rollback after the failed write, and post-rollback byte-equality oracle. The accepted helpers add ownership/release proof without replacing or disabling the real trigger.

## Scope guard

No imports or helpers need to change for these replacements: `IntegrityError`, `owner_original`, `require_owner_observation`, `lockout_support`, and `support` are already imported by the pinned current module, and all three accepted event helpers already exist above these definitions. Preserve every unrelated definition and helper byte-for-byte.
