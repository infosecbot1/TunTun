# Event-storage ordinary read/mutation proposal

Source-only exact replacement proposal for the five ordinary read/mutation definitions and all 39 of their existing source-expanded cases. This is not implementation or execution authorization. ROOT alone may apply Python/import/static/native changes and run verification.

## Pins and capability decision

- Current `tests/integration/storage/test_owner_approval_event_storage.py` SHA256: `ea07b15c4bff15ea884be101a485a4ae2be5083cf6aaae2c68b4386cf0b5207a`.
- Frozen original `/private/tmp/tuntun-event-storage-opening.4EtHjf/before.py` SHA256: `6a464e96f93cdd7d8acc11503a003f0e184f9120d835884398c207e25bac08e7`.
- Remaining-design SHA256: `fa9923a3511dbc8cd73279ac1d74beefdc1e4a60710ad34611b2939e6df6368c`.
- Accepted full-production provider `tests/integration/storage/test_owner_approval_evidence_producers.py` SHA256: `7b3bc4fa730e7f0313a2bb136205eafa464b3cb6a331bef3a8337064a3617b36`.
- Ownership/canonical sources remain pinned at `tests/fixtures/owner_lockout_custody.py` SHA256 `329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97` and `tests/owner_lockout_support.py` SHA256 `17f33038a19355005a14e558b9919acc3f9529a259861ff662f33c0466edeabc`.
- Existing capability is sufficient. Each case composes one genuine full action-memory production with `support._accepted_action_memory_production(case)` inside one `lockout_support._canonical_await(case.factory, exercise())`, uses the existing accepted stage/put/stored/sealed paths, allocates every direct reader/mutator with `owner_original(production.factory)`, and ends with `require_owner_observation(case.custody)`.
- No new factory, owner/lifecycle primitive, repository facade, authority, production seed, cleanup rule, retry, timeout, observer, or cancellation behavior is proposed. No import or plugin change is needed.

## Exact 39-case inventory

| Definition | Original matrix, in original decorator order | Cases |
| --- | --- | ---: |
| `test_original_pair_read_returns_authenticated_original_without_writes` | namespace(action,memory) x synchronous(False,True) | 4 |
| `test_original_pair_canonical_legacy_none_and_rollback` | namespace(action,memory) x reader(require_existing_decision_in_uow,require_initial_request_in_uow) | 4 |
| `test_initial_request_rejects_any_event_and_preserves_original_state` | namespace(action,memory) x damage(prior_decision,closure_only,bad_decision,bad_closure,crosslink,marker_mismatch,missing_request) | 14 |
| `test_initial_event_state_allows_executed_parent_before_first_decision` | none | 1 |
| `test_original_pair_fails_closed_and_preserves_rollback_bytes` | namespace(action,memory) x damage(missing_decision,closure_only,bad_decision,bad_closure,crosslink,source_drift,marker0_with_evidence,missing_request) | 16 |
| **Total** | | **39** |

The added indirect `lockout_case` decorator has one accepted value and therefore does not multiply these counts. Preserve the displayed original parameter decorators and value order exactly.

## Exact local accepted source-scalar counterpart

Keep `_pair_source_scalars` and `_stored_pair_source_scalars` byte-for-byte unchanged. Immediately after the legacy `_stored_pair_source_scalars` helper, add only this local accepted counterpart:

```python
async def _accepted_stored_pair_source_scalars(harness, key):
    async with owner_original(harness.factory) as uow:
        try:
            scalars = await uow.run_sync(lambda tx: _pair_source_scalars(tx, key))
        finally:
            await uow.rollback()
    outcome = uow.transaction_outcome
    assert outcome is not None and outcome.state == "rolled_back"
    assert outcome.exit_complete and uow.terminal_release_complete
    return tuple(scalars)
```

This preserves the exact `_pair_source_scalars(tx, key)` native callback and unconditional `finally` rollback. `_pair_source_scalars` already materializes `tuple(row)` inside the callback; the final `tuple(scalars)` makes the returned boundary explicitly detached after owned exit and release proof. No SQLAlchemy row, cursor, transaction, connection, UoW, repository, or model escapes the native callback or owned context.

## Exact replacement: authenticated original-pair read

Replace the complete original definition and decorators with:

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("namespace", ("action", "memory"))
@pytest.mark.parametrize("synchronous", (False, True))
async def test_original_pair_read_returns_authenticated_original_without_writes(
    lockout_case, namespace, synchronous
):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        request, sealed = await _accepted_event_stage(production, namespace)
        decision = _decision(request, sealed)
        await _accepted_event_put(production, decision)
        await _accepted_event_put(production, _closure(request, sealed), kind="closure")
        before = await _accepted_event_stored(production, request.key)
        async with owner_original(production.factory) as uow:
            try:
                repo = _repo()
                if synchronous:
                    # Returning the pair through run_sync would violate its real facade.
                    equal = await uow.run_sync(
                        lambda tx: (
                            repo.require_existing_decision_in_tx(
                                tx, key=request.key, household_id=request.household_id
                            )
                            == (request, decision)
                        )
                    )
                    assert equal is True
                else:
                    assert await repo.require_existing_decision_in_uow(
                        uow, key=request.key, household_id=request.household_id
                    ) == (request, decision)
                assert await uow.run_sync(lambda tx: _rows(tx, request.key)) == before
            finally:
                await uow.rollback()
        assert await _accepted_event_stored(production, request.key) == before

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
```

The synchronous native callback still returns only the equality `bool`, never the authenticated request/decision models. Both synchronous and asynchronous branches retain the authenticated pair equality, same-transaction exact-row readback, unconditional rollback, and separate full post-rollback byte comparison.

## Exact replacement: canonical legacy none and rollback

Replace the complete original definition and decorators with:

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("namespace", ("action", "memory"))
@pytest.mark.parametrize(
    "reader", ("require_existing_decision_in_uow", "require_initial_request_in_uow")
)
async def test_original_pair_canonical_legacy_none_and_rollback(
    lockout_case, namespace, reader
):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        request, _ = await _accepted_event_stage(production, namespace)
        original = await support._accepted_action_sealed(
            production, namespace, request.key.request_id
        )
        source_before = await _accepted_stored_pair_source_scalars(production, request.key)
        assert source_before[0] == 1
        async with owner_original(production.factory) as uow:
            try:

                def legacy(tx):
                    tx.exec_driver_sql(
                        f"DELETE FROM {namespace}_approval_request_evidence WHERE request_id=?",
                        (str(request.key.request_id),),
                    )
                    identity = "id" if namespace == "action" else "proposal_id"
                    tx.exec_driver_sql(
                        f"UPDATE {namespace}_proposals SET approval_evidence_format=0 "
                        f"WHERE {identity}=?",
                        (str(request.key.request_id),),
                    )

                await uow.run_sync(legacy)
                assert await uow.run_sync(
                    lambda tx: _pair_source_scalars(tx, request.key)
                ) == (
                    0,
                    source_before[1],
                )
                assert (
                    await getattr(_repo(), reader)(
                        uow, key=request.key, household_id=request.household_id
                    )
                    is None
                )
            finally:
                await uow.rollback()
        assert (
            await support._accepted_action_sealed(
                production, namespace, request.key.request_id
            )
            == original
        )
        assert (
            await _accepted_stored_pair_source_scalars(production, request.key)
            == source_before
        )

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
```

The local `legacy` helper is unchanged: it performs the real request-evidence deletion followed by the real format-marker update in the same transaction and returns `None` implicitly. The exact in-transaction `(0, source_before[1])` oracle and selected repository reader's `None` result remain before rollback. Full authenticated request bytes and full detached source scalars are compared again after rollback.

## Exact replacement: initial request rejects every damaged event state

Replace the complete original definition and decorators with:

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("namespace", ("action", "memory"))
@pytest.mark.parametrize(
    "damage",
    (
        "prior_decision",
        "closure_only",
        "bad_decision",
        "bad_closure",
        "crosslink",
        "marker_mismatch",
        "missing_request",
    ),
)
async def test_initial_request_rejects_any_event_and_preserves_original_state(
    lockout_case, namespace, damage
):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        request, sealed = await _accepted_event_stage(production, namespace)
        request_before = await support._accepted_action_sealed(
            production, namespace, request.key.request_id
        )
        source_before = await _accepted_stored_pair_source_scalars(production, request.key)
        async with owner_original(production.factory) as uow:
            try:

                def install(tx):
                    if damage == "missing_request":
                        tx.exec_driver_sql(
                            f"DELETE FROM {namespace}_approval_request_evidence "
                            "WHERE request_id=?",
                            (str(request.key.request_id),),
                        )
                        return
                    if damage == "marker_mismatch":
                        identity = "id" if namespace == "action" else "proposal_id"
                        tx.exec_driver_sql(
                            f"UPDATE {namespace}_proposals SET approval_evidence_format=0 "
                            f"WHERE {identity}=?",
                            (str(request.key.request_id),),
                        )
                        return
                    closure = damage in {"closure_only", "bad_closure"}
                    kind = "closure" if closure else "decision"
                    value = _closure(request, sealed) if closure else _decision(request, sealed)
                    if damage == "crosslink":
                        value = replace(
                            value,
                            request_commitment=support._signer()
                            .seal_request(replace(request, turn_id=uuid4()))
                            .commitment,
                        )
                    event = getattr(support._signer(), f"seal_{kind}")(value)
                    if damage in {"bad_decision", "bad_closure"}:
                        event = replace(event, payload=event.payload + b" ")
                    _insert_raw(tx, request.key, kind, event)

                await uow.run_sync(install)
                events = await uow.run_sync(lambda tx: _rows(tx, request.key))
                source = await uow.run_sync(
                    lambda tx: _pair_source_scalars(tx, request.key)
                )
                with pytest.raises(INVALID):
                    await _repo().require_initial_request_in_uow(
                        uow, key=request.key, household_id=request.household_id
                    )
                assert await uow.run_sync(lambda tx: _rows(tx, request.key)) == events
                assert (
                    await uow.run_sync(lambda tx: _pair_source_scalars(tx, request.key))
                    == source
                )
                if damage in {"prior_decision", "closure_only"}:
                    # Staging's generic request read deliberately remains event-tolerant.
                    assert (
                        await _repo().require_existing_request_in_uow(
                            uow, key=request.key, household_id=request.household_id
                        )
                        == request
                    )
            finally:
                await uow.rollback()
        assert await _accepted_event_stored(production, request.key) == ()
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

All seven real damage branches remain unchanged in meaning and order: physical request deletion, physical source-marker mutation, raw decision/closure insertion, payload corruption, and commitment cross-linking. The `pytest.raises(INVALID)` still encloses only the genuine repository read. Both same-transaction event bytes and source scalars are re-read after the failure, the event-tolerant generic request control remains only for `prior_decision` and `closure_only`, and the three full post-rollback checks remain.

## Exact replacement: executed parent before first decision

Replace the complete original definition and decorator with:

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_initial_event_state_allows_executed_parent_before_first_decision(lockout_case):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        request, _ = await _accepted_event_stage(production)
        async with owner_original(production.factory) as uow:
            try:
                await uow.run_sync(
                    lambda tx: (
                        tx.exec_driver_sql(
                            "UPDATE action_proposals SET status='executed',"
                            "execution_receipt_id=? WHERE id=?",
                            (str(uuid4()), str(request.key.request_id)),
                        ).rowcount
                    )
                )
                assert (
                    await _repo().require_initial_request_in_uow(
                        uow, key=request.key, household_id=request.household_id
                    )
                    == request
                )
            finally:
                await uow.rollback()

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
```

The real parent status/receipt mutation, the initial-request read, and rollback remain in one actual caller-owned transaction. The SQL text and fresh receipt UUID are preserved; no execution receipt row or fake execution authority is added.

## Exact replacement: original pair fails closed and preserves rollback bytes

Replace the complete original definition and decorators with:

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("namespace", ("action", "memory"))
@pytest.mark.parametrize(
    "damage",
    (
        "missing_decision",
        "closure_only",
        "bad_decision",
        "bad_closure",
        "crosslink",
        "source_drift",
        "marker0_with_evidence",
        "missing_request",
    ),
)
async def test_original_pair_fails_closed_and_preserves_rollback_bytes(
    lockout_case, namespace, damage
):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        request, sealed = await _accepted_event_stage(production, namespace)
        decision = _decision(request, sealed)
        await _accepted_event_put(production, decision)
        before = await _accepted_event_stored(production, request.key)
        request_before = await support._accepted_action_sealed(
            production, namespace, request.key.request_id
        )
        source_before = await _accepted_stored_pair_source_scalars(production, request.key)
        async with owner_original(production.factory) as uow:
            try:

                def corrupt(tx):
                    identity = "id" if namespace == "action" else "proposal_id"
                    if damage in {
                        "missing_decision",
                        "closure_only",
                        "bad_decision",
                        "crosslink",
                    }:
                        tx.exec_driver_sql(
                            f"DELETE FROM {namespace}_approval_event_evidence "
                            "WHERE request_id=?",
                            (str(request.key.request_id),),
                        )
                    if damage in {"closure_only", "bad_closure"}:
                        closure = support._signer().seal_closure(_closure(request, sealed))
                        if damage == "bad_closure":
                            closure = replace(closure, payload=closure.payload + b" ")
                        _insert_raw(tx, request.key, "closure", closure)
                    elif damage in {"bad_decision", "crosslink"}:
                        value = decision
                        if damage == "crosslink":
                            other = replace(request, turn_id=uuid4())
                            value = replace(
                                decision,
                                request_commitment=support._signer()
                                .seal_request(other)
                                .commitment,
                            )
                        signed = support._signer().seal_decision(value)
                        if damage == "bad_decision":
                            signed = replace(signed, payload=signed.payload + b" ")
                        _insert_raw(tx, request.key, "decision", signed)
                    elif damage == "source_drift":
                        column, value = (
                            ("policy_version", "other-policy")
                            if namespace == "action"
                            else ("sensitivity", "household")
                        )
                        tx.exec_driver_sql(
                            f"UPDATE {namespace}_proposals SET {column}=? WHERE {identity}=?",
                            (value, str(request.key.request_id)),
                        )
                    elif damage == "marker0_with_evidence":
                        tx.exec_driver_sql(
                            f"UPDATE {namespace}_proposals SET approval_evidence_format=0 "
                            f"WHERE {identity}=?",
                            (str(request.key.request_id),),
                        )
                    elif damage == "missing_request":
                        tx.exec_driver_sql(
                            f"DELETE FROM {namespace}_approval_request_evidence "
                            "WHERE request_id=?",
                            (str(request.key.request_id),),
                        )

                await uow.run_sync(corrupt)
                damaged = await uow.run_sync(lambda tx: _rows(tx, request.key))
                damaged_source = await uow.run_sync(
                    lambda tx: _pair_source_scalars(tx, request.key)
                )
                if damage in {"source_drift", "marker0_with_evidence"}:
                    assert damaged_source != source_before
                else:
                    assert damaged_source == source_before
                with pytest.raises(INVALID):
                    await _repo().require_existing_decision_in_uow(
                        uow, key=request.key, household_id=request.household_id
                    )
                assert await uow.run_sync(lambda tx: _rows(tx, request.key)) == damaged
                assert (
                    await uow.run_sync(lambda tx: _pair_source_scalars(tx, request.key))
                    == damaged_source
                )
            finally:
                await uow.rollback()
        assert await _accepted_event_stored(production, request.key) == before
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

All eight real corruption branches remain: decision removal, closure replacement/insertion, malformed closure, malformed decision, cross-linked signed decision, action/memory source drift, marker-zero with retained evidence, and request-envelope deletion. The branch-specific source-change oracle, exact `INVALID` scope, both same-transaction damaged-state readbacks, rollback, and all three full post-rollback byte/scalar comparisons remain.

## Concise preservation inventory and scope guard

- **Matrices and order:** exactly 4 + 4 + 14 + 1 + 16 = 39 source cases; every original namespace, synchronous, reader, and damage tuple is retained in its original order.
- **SQL and real state mutation:** every original `DELETE`, `UPDATE`, raw event insertion, source drift, marker mutation, executed-parent mutation, and UUID construction remains. No SQL is replaced by a mock, fake row, or new helper abstraction.
- **Transaction topology:** each accepted stage/put/stored/sealed operation retains its already accepted transaction boundary. Each test-local mutation/read sequence remains within one actual owned original, with its original same-transaction readbacks and unconditional `finally` rollback. No original is allocated on the controller or handed to another task.
- **Read and exception semantics:** authenticated pair equality, legacy `None`, all `INVALID` scopes, event-tolerant controls, source-change polarity, and initial-request success are unchanged. The synchronous `require_existing_decision_in_tx` callback returns only a `bool`; detached row/source tuples and safe scalar row counts are the only other synchronous results.
- **Post-state bytes:** every original event-row, authenticated request-envelope, and source-scalar post-rollback comparison remains, including the empty-event oracle for the 14-case initial-request matrix and exact committed-decision bytes for the 16-case fail-closed matrix.
- **Unchanged shared code:** preserve `_pair_source_scalars`, legacy `_stored_pair_source_scalars`, `_rows`, `_insert_raw`, constructors, repository factory, existing accepted helpers, imports, and all unrelated definitions byte-for-byte.
- **Explicit exclusions:** no observer/listener/thread-count work, cancellation/task-settlement work, `monkeypatch`, new timeout, new cleanup policy, fake authority/backing grant/claim/receipt, new production factory, source/import/static/native/Git edit, or execution claim belongs to this proposal.
