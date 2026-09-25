# Observer and enabled-FK snapshot implementation proposal

**Goal:** Preserve the final two observer definitions and enabled-FK definition under existing accepted custody: **3 definitions / 3 cases**.

**Architecture:** Existing full-True composition, public staging, owned originals and scalar callbacks remain. The recorded engine is used only as the listener registration/removal target. ROOT alone applies/verifies/executes; this Markdown does not request or authorize another worker, source edit or run.

**Skill use:** Read writing-plans directly and applied complete-code, exact-file, dependency and self-review requirements. ROOT's bounded Markdown-only instructions override generic plan execution/commit prompts. No Python/imports/statics/native/Git or source changes performed.

## Global constraints and pins

Target source: `tests/integration/storage/test_owner_approval_snapshots.py`. Snapshot source at fresh capture: `0b49547bfd669e465f2af60ec67d367f31a26aa93abed79afa9c9443f9babf4e` (ROOT's concurrent historical application advanced prior `a3529c1a`; these three original bodies were freshly read). Historical helper proposal: `79dd6ffcbe150fb82043292bae434efa02b28bde07bfa02ad5292b6a628dcb08`. Final-eight design: `54be82e2cd845409b15d8bfd17e175af6aecf952b166608224b514421c3e4dc6`.

No new imports, module helpers, plugin declarations, cleanup manager or ownership capability. Existing `event`, `IntegrityError`, `owner_original`, `lockout_support`, accepted composition/stage/read and `require_owner_observation` are sufficient. Historical storage helpers and `_source_request_bytes` remain unchanged.

One canonical exercise per case. Existing ten-second cap remains unchanged. Preserve129 actual public stages, exact SQL observer intervals/oracles and actual enabled-FK failure; no clone substitution, worker subdivision, timeout increase or reduced limit.

## Complete exact replacements

- [ ] ROOT independently reviews the three complete bodies below against original source.
- [ ] ROOT applies only these replacements after its accepted review gates.
- [ ] ROOT performs its authorized exact-preservation/static checks and three-case execution; no execution is performed by this proposal.

```python
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_129_authenticated_ids_use_bounded_parameterized_support_batches(lockout_case):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        # Real staging supplies coherent authenticated metadata for this smaller
        # batching witness; capacity tests above use bounded bulk scalar fixtures.
        ids = {(await _accepted_snapshot_stage_action(production)).proposal_id for _ in range(129)}
        statements = []

        def observe(connection, cursor, statement, parameters, context, executemany):
            del connection, cursor, context, executemany
            statements.append((statement, parameters))

        async with owner_original(production.factory) as uow:
            try:
                first = await uow.run_sync(
                    lambda tx: load_approval_evidence_data(
                        tx, production.household, production.clock.now()
                    )
                )
                selection = approval_history_support_selection(
                    approval_history_snapshot_from_data(first), keys=_keys()
                )
                assert set(selection[3]) == ids
                event.listen(case.custody["engine"], "before_cursor_execute", observe)
                try:
                    supports = await uow.run_sync(lambda tx: load_approval_support_data(tx, selection))
                finally:
                    event.remove(case.custody["engine"], "before_cursor_execute", observe)
                assert supports == ()
                selects = [
                    (sql, args)
                    for sql, args in statements
                    if sql.lstrip().lower().startswith("select ")
                ]
                assert 2 <= len(selects) < 129  # Detect per-proposal N+1.
                identifiers = {str(value) for value in ids}
                for sql, parameters in selects:
                    assert not any(identifier in sql for identifier in identifiers)
                    values = parameters.values() if isinstance(parameters, dict) else parameters
                    assert sum(str(value) in identifiers for value in values) <= 128
            finally:
                await uow.rollback()
        outcome = uow.transaction_outcome
        assert outcome is not None and outcome.state == "rolled_back"
        assert outcome.exit_complete and uow.terminal_release_complete

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_sql_observer_positive_controls_then_body_free_read(lockout_case):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        action = await _accepted_snapshot_stage_action(production)
        statements = []
        before = await lockout_support._canonical_sql(
            production.factory,
            lambda tx: _source_request_bytes(tx, action.proposal_id),
        )

        def observe(connection, cursor, statement, parameters, context, executemany):
            del connection, cursor, context, executemany
            statements.append((statement.lower(), parameters))

        event.listen(case.custody["engine"], "before_cursor_execute", observe)
        try:
            async with owner_original(production.factory) as uow:
                try:

                    def controls(tx):
                        tx.exec_driver_sql(
                            "SELECT draft_ciphertext FROM action_proposals WHERE id=?",
                            (str(action.proposal_id),),
                        ).fetchall()
                        tx.exec_driver_sql(
                            "UPDATE action_proposals SET status='expired' WHERE id=?",
                            (str(action.proposal_id),),
                        )
                        assert (
                            tx.exec_driver_sql(
                                "SELECT status FROM action_proposals WHERE id=?",
                                (str(action.proposal_id),),
                            ).scalar_one()
                            == "expired"
                        )

                    await uow.run_sync(controls)
                finally:
                    await uow.rollback()
            outcome = uow.transaction_outcome
            assert outcome is not None and outcome.state == "rolled_back"
            assert outcome.exit_complete and uow.terminal_release_complete
            assert any("draft_ciphertext" in sql for sql, _ in statements)
            assert any(sql.lstrip().startswith("update ") for sql, _ in statements)
            after = await lockout_support._canonical_sql(
                production.factory,
                lambda tx: _source_request_bytes(tx, action.proposal_id),
            )
            assert after == before
            statements.clear()
            await _accepted_snapshot_read(production)
            reads = [sql for sql, _ in statements if sql.lstrip().startswith("select ")]
            assert reads
            for sql, _ in statements:
                assert not sql.lstrip().startswith(("insert ", "update ", "delete ", "replace "))
                assert str(action.proposal_id) not in sql
                assert "select *" not in sql
                for forbidden in (
                    "draft_ciphertext",
                    "draft_nonce",
                    "wrapped_dek",
                    "content_json",
                    "display_ciphertext",
                    "template_ciphertext",
                ):
                    assert forbidden not in sql
        finally:
            event.remove(case.custody["engine"], "before_cursor_execute", observe)

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_selected_enrollment_cannot_have_dangling_subject_under_enabled_foreign_keys(
    lockout_case,
):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        action = await _accepted_snapshot_stage_action(production, "identity_enrollment")

        def seed_enrollment(connection):
            consent = _consent(connection, production)
            grant = _grant(connection, production)
            enrollment = _enrollment(
                connection, production, consent, grant, identifier=action.resource_id
            )
            return enrollment

        enrollment = await lockout_support._canonical_sql(
            production.factory, seed_enrollment, commit=True
        )
        await _accepted_snapshot_read(production)
        with pytest.raises(IntegrityError):
            async with owner_original(production.factory) as uow:
                try:

                    def violate(tx):
                        tx.exec_driver_sql(
                            "UPDATE enrollment_sessions SET subject_id=? WHERE id=?",
                            (str(uuid4()), str(enrollment)),
                        )

                    await uow.run_sync(violate)
                finally:
                    await uow.rollback()
        outcome = uow.transaction_outcome
        assert outcome is not None and outcome.state == "rolled_back"
        assert outcome.exit_complete and uow.terminal_release_complete
        await _accepted_snapshot_read(production)

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)

```

## Spec and preservation self-review

### 129 actual stages and bound parameters

The set comprehension still performs129 distinct actual public stages, each with genuine accepted local source receipt attachment; no bulk fixture/signature clone is substituted. The original real evidence load, authenticated support selection, exact ID-set assertion, and support load remain on one explicit owned read original.

The listener is installed on `case.custody["engine"]` only after selection and immediately before actual support SQL. It is removed in the original immediate finally before evaluating statements. All original checks remain: supports empty;2 <= SELECT count <129; no literal selected IDs in SQL; at most128 ID-valued bind parameters per SELECT. SQL/parameters are the actual observed values, unfiltered except the original SELECT extraction. Reader finally rollback and owned terminal proof follow.

### SQL positive controls and body-free read

The original complete source/evidence before and after snapshots use unchanged `_source_request_bytes` through default rollback owned readers. The listener's interval begins after the before snapshot and spans original ciphertext SELECT, status UPDATE, actual scalar expired assertion, actual rollback, positive observer checks, complete byte equality, statement-list clear and final real full snapshot read. Its original outer finally removes it.

Original assertions are unchanged in meaning: ciphertext/UPDATE positive observations, full byte preservation, reads exist, no mutation statements, no literal action ID, no SELECT *, and all six forbidden body columns absent. The byte-equality expression becomes `after == before` only because the detached tuple is returned from an owned callback. No statements introduced by genuine ownership bookkeeping are hidden or filtered to force a pass.

### Enabled-FK failure and positive reads

Stage the original pending identity-enrollment-cancel action; committed setup preserves consent, grant and enrollment helper order, exact target resource UUID and all unchanged storage helper values. Return only enrollment UUID from setup.

Both original positive real full reads remain. Actual invalid-subject UPDATE uses the original SQL and fresh random UUID inside its synchronous callback. The IntegrityError scope encloses an explicit owned original and its finally rollback/exit, matching the original combined raises/engine.begin ordering. It cannot be satisfied by a fake check or alternate denial. Added outcome proof requires rollback and terminal release before final positive read.

No pragma or FK setting changes, fake related row, new session/owner/factory, expected-provider error, actual enrollment execution or live authentication claim is introduced.

## Listener cleanup semantics and design caveat

Both original `event.listen` then try/finally `event.remove` intervals are preserved exactly, including registration before entering the protected body. Removal errors are **not swallowed**. This proposal deliberately preserves ordinary Python exception chaining if a body error and removal error coincide: removal is the raised exception and the body error remains its context. It does not add sticky listener-state custody, a new cleanup helper, removal retry, no-op listener or alternate finalizer. Existing native worker/original settlement remains unchanged.

This is a precise refinement of the final-eight design's general primary/secondary diagnostic sentence: that design suggested stronger explicit diagnostic retention; ROOT's latest bounded instruction excludes new cleanup capabilities. The exact proposal retains the original exception behavior instead. If ROOT requires explicit body-primary/secondary custody recording for listener removal, that small error-path requirement must be specified and reviewed before application; do not infer it is already present in this code.

On successful return both exact listener removals have completed. `case.custody["engine"]` appears only in event.listen/remove calls, never in connect/begin/dispose or an engine proxy. Original observer functions discard connection/cursor/context/executemany and record only SQL and scalar parameter values. Native callback Rows/results are fully consumed locally.

## Verification limits

Text/source review is complete; no Python/static/runtime checks are claimed. Original assert statements and listener control-flow intervals were preserved; terminal-state checks were added to each explicit owned original. The129-stage case may reach the existing10-second deadline; this proposal neither predicts duration nor changes it. ROOT must treat a genuine deadline/cleanup result as evidence and retain all original counts/oracles when deciding next work.

The bulk5 group, historical cases and all shared helpers remain untouched. No larger native lifecycle capability was introduced.

