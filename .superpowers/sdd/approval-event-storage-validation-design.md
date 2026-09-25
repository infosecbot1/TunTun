# Event-storage validation batch: exact proposal

Source-only, pending ROOT approval/application. Four original definitions / 21 source cases. Reuses the already applied opening helpers unchanged; no imports, helper definitions, plugin, shared exports, production changes, or new lifecycle capabilities.

## Scope and ownership design

| Definition | Original matrix | Cases |
| --- | --- | ---: |
| test_incoming_event_revalidates_exact_owner_and_frozen_fields | change: household, key, version, commitment, forged_time | 5 |
| test_request_aware_enrollment_and_direct_target_rules | mode: missing_enrollment, external_enrollment, spurious_enrollment, direct_actor | 4 |
| test_events_require_actual_format1_source_and_authenticated_request | namespace(action,memory) × damage(marker0,missing_request,bad_request,source_drift) | 8 |
| test_second_real_request_envelope_cannot_be_cross_linked_under_first_source | namespace(action,memory) × retry(False,True) | 4 |

One existing accepted guest-services case and one canonical exercise per combination; original deadline unchanged. Genuine full action-memory composition, staging, signer and repository remain. Enrollment retains original absent consent-row setup and reenrollment_days=30 via the applied event helper.

The four explicit original UoW blocks use existing owner_original(production.factory), preserving their full scopes and explicit finally rollback. In particular, corrupt/cross_link executes before the original raises scope; the same original remains active during the real repository rejection and same-transaction readback. Splitting these operations into separate _canonical_sql calls would change semantics and is NOT proposed. Existing owned-original capability is sufficient; it is already the route used inside _canonical_sql, not a new owner or factory.

The first definition's rejected helper write still exits through _accepted_event_put context behavior before its separate original count query. Its forged nested key is never used for final count lookup. The second retains external-enrollment and direct-actor invalid constructions and exact event-empty readback.

All four pytest.raises scopes enclose only their original operations. In the two mutation tests the raises scopes remain inside the original UoW, not around setup, reads, or rollback. Each actual corruption transaction remains rollback-only. The post-rollback signed request bytes, exact event bytes, source-row tuples, real immutability-trigger behavior and two-request positive control remain. Raw DELETE/UPDATE/INSERT/SELECT strings, argument values/order, retry raw-event insertion, public-stage order and commit order are unchanged. Preserve all nine original assert statements (including loop-body asserts) exactly.

Native callback returns remain safe: corrupt/cross_link/_insert_raw return None; scalar count returns an integer; _rows and sources materialize detached tuples. No SQLAlchemy Row, cursor, connection, model or repository is returned from those callbacks. No observer or enabled-FK lifecycle is added.

## Source pins

- Frozen original: /private/tmp/tuntun-event-storage-opening.4EtHjf/before.py SHA256 6a464e96f93cdd7d8acc11503a003f0e184f9120d835884398c207e25bac08e7
- Current event module with accepted helpers: tests/integration/storage/test_owner_approval_event_storage.py SHA256 9bf6f928226f236a32bf0200b9e2d296c275367e18f738b68d381f948ed6fd40
- Existing custody source previously read for owner_original failure/exit/release semantics: tests/fixtures/owner_lockout_custody.py SHA256 329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97
- Canonical SQL implementation inspected at tests/owner_lockout_support.py:935. No change requested.

## Exact replacements

No new imports/helpers. Replace only these four definitions:

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("change", ("household", "key", "version", "commitment", "forged_time"))
async def test_incoming_event_revalidates_exact_owner_and_frozen_fields(lockout_case, change):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        request, sealed = await _accepted_event_stage(production)
        value = _decision(request, sealed)
        if change == "household":
            value = replace(value, household_id=uuid4())
        elif change == "key":
            other_id = uuid4()
            value = replace(
                value, key=replace(value.key, request_id=other_id), decision_action_id=other_id
            )
        elif change == "version":
            object.__setattr__(value.key, "version", 2)
        elif change == "commitment":
            value = replace(
                value, request_commitment=replace(sealed.commitment, value_b64="A" * 43 + "=")
            )
        else:
            object.__setattr__(value, "reviewed_at", "not-a-time")
        with pytest.raises(INVALID):
            await _accepted_event_put(production, value)
        # Use original UUID directly: deliberately forged nested key is no longer valid.
        async with owner_original(production.factory) as uow:
            try:
                count = await uow.run_sync(
                    lambda tx: tx.exec_driver_sql(
                        "SELECT count(*) FROM action_approval_event_evidence"
                    ).scalar_one()
                )
                assert count == 0
            finally:
                await uow.rollback()

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize(
    "mode", ("missing_enrollment", "external_enrollment", "spurious_enrollment", "direct_actor")
)
async def test_request_aware_enrollment_and_direct_target_rules(lockout_case, mode):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        request, sealed = await _accepted_event_stage(
            production,
            "memory" if mode == "direct_actor" else "action",
            enrollment=mode in {"missing_enrollment", "external_enrollment"},
        )
        value = _decision(
            request, sealed, external=mode == "external_enrollment", direct=mode == "direct_actor"
        )
        if mode == "missing_enrollment":
            value = replace(value, enrollment_id=None)
        elif mode == "spurious_enrollment":
            value = replace(value, enrollment_id=uuid4())
        elif mode == "direct_actor":
            value = replace(value, actor_subject_id=uuid4())
        with pytest.raises(INVALID):
            await _accepted_event_put(production, value)
        assert await _accepted_event_stored(production, request.key) == ()

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("namespace", ("action", "memory"))
@pytest.mark.parametrize("damage", ("marker0", "missing_request", "bad_request", "source_drift"))
async def test_events_require_actual_format1_source_and_authenticated_request(
    lockout_case, namespace, damage
):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        request, sealed = await _accepted_event_stage(production, namespace)
        async with owner_original(production.factory) as uow:
            try:

                def corrupt(tx):
                    identity = "id" if namespace == "action" else "proposal_id"
                    if damage in {"marker0", "missing_request", "bad_request"}:
                        tx.exec_driver_sql(
                            f"DELETE FROM {namespace}_approval_request_evidence WHERE request_id=?",
                            (str(request.key.request_id),),
                        )
                    if damage == "marker0":
                        tx.exec_driver_sql(
                            f"UPDATE {namespace}_proposals SET approval_evidence_format=0 "
                            f"WHERE {identity}=?",
                            (str(request.key.request_id),),
                        )
                    elif damage == "bad_request":
                        tx.exec_driver_sql(
                            f"INSERT INTO {namespace}_approval_request_evidence "
                            "(request_id,request_version,payload,key_id,mac) VALUES (?,?,?,?,?)",
                            (
                                str(request.key.request_id),
                                1,
                                sealed.payload + b" ",
                                sealed.commitment.key_id,
                                sealed.commitment.value_b64,
                            ),
                        )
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

                await uow.run_sync(corrupt)
                with pytest.raises(INVALID):
                    await _repo().put_decision_in_uow(uow, _decision(request, sealed))
                assert await uow.run_sync(lambda tx: _rows(tx, request.key)) == ()
            finally:
                await uow.rollback()
        # Corruption was rollback-only; request bytes and the live immutability trigger survive.
        assert await support._accepted_action_sealed(production, namespace, request.key.request_id) == (
            sealed.payload,
            sealed.commitment.key_id,
            sealed.commitment.value_b64,
        )

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("namespace", ("action", "memory"))
@pytest.mark.parametrize("retry", (False, True))
async def test_second_real_request_envelope_cannot_be_cross_linked_under_first_source(
    lockout_case, namespace, retry
):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        first, first_sealed = await _accepted_event_stage(production, namespace)
        second, second_sealed = await _accepted_event_stage(production, namespace)
        first_decision = _decision(first, first_sealed)
        await _accepted_event_put(production, first_decision)
        await _accepted_event_put(production, _decision(second, second_sealed))
        original_events = (
            await _accepted_event_stored(production, first.key),
            await _accepted_event_stored(production, second.key),
        )
        source_identity = "id" if namespace == "action" else "proposal_id"
        ids = (str(first.key.request_id), str(second.key.request_id))

        def sources(tx):
            return tuple(
                tuple(row)
                for row in tx.exec_driver_sql(
                    f"SELECT * FROM {namespace}_proposals WHERE {source_identity} IN (?,?) "
                    f"ORDER BY {source_identity}",
                    ids,
                ).fetchall()
            )

        async with owner_original(production.factory) as uow:
            try:
                original_sources = await uow.run_sync(sources)

                def cross_link(tx):
                    tx.exec_driver_sql(
                        f"DELETE FROM {namespace}_approval_request_evidence WHERE request_id=?",
                        (ids[0],),
                    )
                    # Legal outer source FK, but payload/MAC genuinely belong to the second request.
                    tx.exec_driver_sql(
                        f"INSERT INTO {namespace}_approval_request_evidence "
                        "(request_id,request_version,payload,key_id,mac) VALUES (?,?,?,?,?)",
                        (
                            ids[0],
                            1,
                            second_sealed.payload,
                            second_sealed.commitment.key_id,
                            second_sealed.commitment.value_b64,
                        ),
                    )
                    if retry:
                        _insert_raw(
                            tx, first.key, "decision", support._signer().seal_decision(first_decision)
                        )

                await uow.run_sync(cross_link)
                before = await uow.run_sync(lambda tx: _rows(tx, first.key))
                with pytest.raises(INVALID):
                    await _repo().put_decision_in_uow(uow, first_decision)
                assert await uow.run_sync(lambda tx: _rows(tx, first.key)) == before
                assert await uow.run_sync(sources) == original_sources
            finally:
                await uow.rollback()
        for request, sealed, events in zip(
            (first, second), (first_sealed, second_sealed), original_events, strict=True
        ):
            assert await support._accepted_action_sealed(production, namespace, request.key.request_id) == (
                sealed.payload,
                sealed.commitment.key_id,
                sealed.commitment.value_b64,
            )
            assert await _accepted_event_stored(production, request.key) == events
        async with owner_original(production.factory) as uow:
            try:
                assert await uow.run_sync(sources) == original_sources
            finally:
                await uow.rollback()

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
```

## Preservation and handoff

Source-text inspection only; no Python/import/static/native/Git operations or source edits. ROOT should check exactness and then execute the original 21 combinations only after approval. No test outcome or runtime adequacy is claimed.
