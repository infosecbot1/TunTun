# Exact ordinary snapshot batch — five definitions / nine cases

Complete Markdown-only proposal against snapshot source `c6bd6da06cd46ba55f0b34bf0be2ceabb3224419bf1b742e28400fb0c022a493`, containing the already applied opening wrappers. ROOT approved this minor test-only route. No application, Python/imports, static checks, collection or native execution was performed for this proposal.

## Scope and dependencies

Replace exactly the five decorated definitions below, at source L486, L493, L512, L540 and L872. Keep the original kind/corruption parametrizations unchanged; add the same single-value accepted fixture parametrization used by the opening cases. Count remains 3 + 1 + 3 + 1 + 1 = **9 cases**.

**No imports, plugin declarations or helper edits are needed.** Reuse existing module imports/plugin/module async mark and the already applied `_accepted_snapshot_stage_action`, `_accepted_snapshot_read`. Reuse existing `_accepted_action_memory_production`, `lockout_support._canonical_await`, `lockout_support._canonical_sql` and `require_owner_observation` unchanged.

## Complete exact replacements

```python
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("kind", ["budget", "provider", "identity_enrollment"])
async def test_stage_one_does_not_filter_supported_action_kinds(lockout_case, kind):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        action = await _accepted_snapshot_stage_action(production, kind)
        first, _, _, verified = await _accepted_snapshot_read(production)
        assert _rows(first, "action")[0]["request_id"] == action.proposal_id
        assert len(verified.requests) == 1

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_elapsed_request_and_inactive_actor_are_not_silently_dropped(lockout_case):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        action = await _accepted_snapshot_stage_action(production)
        # Coherent positive control before retained-state change.
        await _accepted_snapshot_read(production)

        def mutate(connection):
            connection.exec_driver_sql(
                "UPDATE subjects SET active=0 WHERE id=?", (str(production.actor),)
            )
            connection.exec_driver_sql(
                "UPDATE action_proposals SET status='expired' WHERE id=?",
                (str(action.proposal_id),),
            )

        await lockout_support._canonical_sql(production.factory, mutate, commit=True)
        first, _, _, verified = await _accepted_snapshot_read(
            production, observed_at=action.expires_at + timedelta(seconds=1)
        )
        assert _rows(first, "action")[0]["status"] == "expired"
        assert len(verified.requests) == 1

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("corruption", ["missing", "legacy", "cross_link"])
async def test_reachable_evidence_corruption_denies_whole_snapshot(lockout_case, corruption):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        first_action = await _accepted_snapshot_stage_action(production)
        second_action = await _accepted_snapshot_stage_action(production)
        await _accepted_snapshot_read(production)

        def mutate(connection):
            if corruption == "legacy":
                connection.exec_driver_sql(
                    "UPDATE action_proposals SET approval_evidence_format=0 WHERE id=?",
                    (str(first_action.proposal_id),),
                )
            else:
                # DELETE is legal; immutable-evidence UPDATE triggers remain enabled.
                connection.exec_driver_sql(
                    "DELETE FROM action_approval_request_evidence WHERE request_id=?",
                    (str(first_action.proposal_id),),
                )
                if corruption == "cross_link":
                    connection.exec_driver_sql(
                        "INSERT INTO action_approval_request_evidence "
                        "(request_id,request_version,payload,key_id,mac) "
                        "SELECT ?,request_version,payload,key_id,mac "
                        "FROM action_approval_request_evidence WHERE request_id=?",
                        (str(first_action.proposal_id), str(second_action.proposal_id)),
                    )

        await lockout_support._canonical_sql(production.factory, mutate, commit=True)
        with pytest.raises(ValueError):
            await _accepted_snapshot_read(production)

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_noncanonical_source_uuid_is_not_coerced(lockout_case):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        action = await _accepted_snapshot_stage_action(production)
        await _accepted_snapshot_read(production)

        def mutate(connection):
            connection.exec_driver_sql(
                "UPDATE action_proposals SET turn_id=? WHERE id=?",
                ("AAAAAAAA-AAAA-4AAA-8AAA-AAAAAAAAAAAA", str(action.proposal_id)),
            )

        await lockout_support._canonical_sql(production.factory, mutate, commit=True)
        with pytest.raises(ValueError):
            await _accepted_snapshot_read(production)

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_source_timestamp_storage_cannot_hide_invalid_calendar_time(lockout_case):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        action = await _accepted_snapshot_stage_action(production)
        await _accepted_snapshot_read(production)
        # The SQL GLOB admits the shape; strict canonical datetime parsing must reject
        # the impossible month. Keep created < expires lexically for source CHECKs.

        def mutate(connection):
            connection.exec_driver_sql(
                "UPDATE action_proposals SET created_at=? WHERE id=?",
                ("1900-99-01T00:00:00.000000Z", str(action.proposal_id)),
            )

        await lockout_support._canonical_sql(production.factory, mutate, commit=True)
        with pytest.raises(ValueError):
            await _accepted_snapshot_read(production)

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)

```

## Source preservation and transaction checks

- Original two decorators' complete values and order within each original matrix are retained: budget/provider/identity_enrollment; missing/legacy/cross_link. The added one-value fixture axis changes ownership selection only.
- Both explicit kind-test assertions and both elapsed-test assertions are unchanged. Each of the three rejecting definitions retains its original `pytest.raises(ValueError)` around the real full reader. No exception precheck, narrowed filter, replacement denial or new passing oracle is introduced.
- Original real staging order is unchanged: one real action for ordinary cases, first then second real action for cross-request corruption. Staging continues through actual local source receipt attachment/public stage; reads retain actual signatures and authenticated support selection/verification.
- Every original positive full read remains before its mutation. Elapsed read still uses `action.expires_at + timedelta(seconds=1)`; the composed clock remains untouched.
- Four existing `engine.begin()` blocks become four local synchronous `mutate(connection)` callbacks to the existing `_canonical_sql(..., commit=True)`. Callback bodies retain exact original statement order, SQL strings, parameter tuples and condition branches. The callbacks return None.
- Elapsed mutation atomically updates the original actor inactive before marking the original action expired. Legacy corruption changes the original marker only. Missing corruption deletes exactly the original first request evidence. Crosslink deletes the first request evidence then copies the second signed payload/key/mac to the first request ID using the original INSERT-SELECT. Immutable UPDATE triggers remain enabled.
- UUID corruption preserves exact uppercase `AAAAAAAA-AAAA-4AAA-8AAA-AAAAAAAAAAAA`; time corruption preserves exact impossible month `1900-99-01T00:00:00.000000Z`. Neither substitutes a different corruption or changes source CHECK/FK policy.
- Mutation callback is awaited outside the expected-ValueError context, so an INSERT/UPDATE failure cannot substitute for the intended read denial. Each mutation commits and releases before the rejecting/final read, as the original synchronous engine transaction did. The existing owned reader finally rolls back on success or verification failure.
- Each case composes once in one tracked canonical exercise; `_canonical_sql` is an owned original on that worker, not another canonical worker. The existing full-True identity/action-memory graph, generation-seven seed and installation scope are unchanged. End observation follows worker settlement.
- No Row/Result/connection escapes native callbacks; no observer, FK window, grant/provider/enrollment support, task cancellation, second seed, extra factory/lease/custody owner or manual cleanup is introduced. The kind named identity_enrollment remains only the original pending cancellation action; it does not execute enrollment/cancellation authority.
- Both accepted opening definitions and all 14 deferred definitions / 20 cases remain untouched. Shared legacy helpers/imports remain available to their existing consumers.

## Pinned dependencies and claim limits

- Snapshot source: `c6bd6da06cd46ba55f0b34bf0be2ceabb3224419bf1b742e28400fb0c022a493`.
- Producer source: `7b3bc4fa730e7f0313a2bb136205eafa464b3cb6a331bef3a8337064a3617b36`.
- Accepted support: `17f33038a19355005a14e558b9919acc3f9529a259861ff662f33c0466edeabc`.
- Existing custody: `329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97`.

No larger authority/custody boundary is required by the proposed source. Exact independent review, application, authorized static verification and genuine nine-case execution remain ROOT work.

