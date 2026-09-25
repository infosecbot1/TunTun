# Exact proposal: first four sequential owner-approval views definitions

Status: source-only proposal, not applied or executed. Scope is exactly four existing definitions / five cases. Base module SHA-256: `0fb4bcca2ba15471a5d87743f4c3a2fe8f9af7dd31865e4c51289169ee661a5e`.

Replace only the four definitions below, including their decorators. No imports, helpers, production code, fixture controls or other tests change. Existing imports already provide every referenced name. Each singleton fixture parameter has one value, so the original two-case `reject` matrix remains exactly two cases. The other three definitions remain singletons.

## Ownership and authority reasoning

Each exercise first calls the accepted `_accepted_owner_memory_harness(case)`, unchanged. That helper seeds through custody, requires the exact bound factory/authority, installs accounting/identity/action facades and commit signals before its first original, grants real consent, installs the real lifecycle action provider and composes the real owner services, and uses the accepted FK-off receipt path plus public proposal staging. The four bodies add no facade/signal registration, factory creation, scope-authority creation, installation transition, local factory close or engine/path cleanup. They run sequentially inside the existing `_canonical_await` worker; fixture custody remains the sole closer. No concurrent-original observation exception is needed.

`_prepare` and `_verify` remain the original imported helpers: public handle issue, preparation, real passkey challenge and signed assertion verification with `OwnerMemoryHarness.sign_count` initially zero. Execution/retry stays on the real `h.owner.mutations` graph. Its existing owner mutation coordinator uses `AtomicMutationScope` bound to the same factory; the composed action runtime/identity scope already exists. The bodies do not request closed-enrollment lockout operations or replace consent/authority checks. This is a source-grounded existing-capability proposal, not a claim of unperformed native success.

The pending resolver retains its unconditional rollback. Both explicit closure intervals retain commit on success and rollback/re-raise on failure, with added post-exit outcome/release assertions. The exact closure callbacks both return `None` by their production definitions (`ApprovalClosureHistory.preserve_first_closure_in_tx`, `SqlActionApprovalClosureWriter.close_pending_actor_requests_in_tx`); they return no cursor, SQL row or connection. The consumed-time sync read returns only its original scalar. Both inactive/corrupt SQL intervals remain separately committed, preserving rowcount and original SQL/argument order. No new helper is needed.

The SQL listener is installed only after harness setup and removed immediately after the original reader call, before resolver execution. Its original no-body/no-write assertions remain literal. Every original test assertion, error type/scope, transaction ordering, clock progression, signer, closure argument and real service call is retained; only the identified lifetime wrappers/staging helpers change, with additional release proof assertions.

## Exact replacement 1: pending child hint (one case)

```python
@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
async def test_real_pending_child_hint_is_body_free_and_new_handle_resolves(
    lockout_case: Any,
) -> None:
    case = lockout_case

    async def exercise() -> None:
        h = await _accepted_owner_memory_harness(case)
        statements: list[str] = []

        def before_cursor_execute(
            _conn: Any,
            _cursor: Any,
            statement: str,
            _parameters: Any,
            _context: Any,
            _executemany: bool,
        ) -> None:
            statements.append(statement.lower())

        event.listen(h.database.engine, "before_cursor_execute", before_cursor_execute)
        try:
            view = await _reader(h).approvals(h.context, ApprovalFilter())
        finally:
            event.remove(h.database.engine, "before_cursor_execute", before_cursor_execute)

        assert len(view.items) == 1
        item = view.items[0]
        assert item.kind == "memory"
        assert item.state == "pending"
        assert item.summary == "approval.memory.guardian_review"
        assert item.consent_health == "ok"
        assert item.requires_step_up is True
        assert item.approval_id.startswith("appr_r1_")
        assert len(item.approval_id) == 114
        target = _cipher(h).open_request(h.context, item.approval_id, now=h.clock.now())
        assert target.key == ApprovalRequestKey("memory", h.proposal_id, 1)
        assert target.target_id == h.child_id and target.pending_at_issuance is True
        assert target.expires_at == min(
            h.clock.now() + timedelta(minutes=5),
            h.context.principal.idle_expires_at,
            h.context.principal.absolute_expires_at,
            item.expires_at,
        )
        # The GET preflight is metadata-only.  Mutation resolution remains the
        # whole-draft/authority boundary and must accept this still-current hint.
        async with owner_original(h.factory) as uow:
            try:
                resolved = await h.owner.memory_approvals.resolve_in_uow(
                    uow, h.context, item.approval_id
                )
                assert resolved.proposal.proposal_id == h.proposal_id
            finally:
                await uow.rollback()
        outcome = uow.transaction_outcome
        assert outcome is not None and outcome.state == "rolled_back"
        assert outcome.exit_complete and uow.terminal_release_complete
        sql = "\n".join(statements)
        assert "encrypted_content" not in sql
        assert "content_json" not in sql
        assert not any(word in sql for word in (" insert ", " update ", " delete ", " replace "))

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
```

## Exact replacement 2: child decision/closure immutability (two cases)

```python
@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
@pytest.mark.parametrize("reject", (False, True))
async def test_actual_child_decision_uses_consumed_grant_and_is_immutable_after_closure(
    lockout_case: Any,
    monkeypatch: pytest.MonkeyPatch,
    reject: bool,
) -> None:
    case = lockout_case

    async def exercise() -> None:
        h = await _accepted_owner_memory_harness(case)
        current = h.clock.now()
        monkeypatch.setattr(h.clock, "now", lambda: current)
        intent, key, prepared = await _prepare(
            h,
            intent_type=MemoryRejectIntent if reject else MemoryApproveIntent,
        )
        issued_at = current
        current += timedelta(seconds=1)
        grant = await _verify(h, prepared, key)
        current += timedelta(seconds=1)
        receipt = await h.owner.mutations.execute(
            h.context,
            intent,
            key,
            grant.step_up_grant_id,
        )
        with owner_sync_connection(h.custody) as tx:
            consumed = tx.exec_driver_sql(
                "SELECT consumed_at FROM authentication_grants WHERE id=?",
                (str(grant.step_up_grant_id),),
            ).scalar_one()
        page = await _reader(h).approvals(h.context, ApprovalFilter())
        (item,) = page.items
        expected_state = "rejected" if reject else "approved"
        assert item.state == expected_state
        selected = await _reader(h).approvals(
            h.context,
            ApprovalFilter(state=expected_state),
        )
        assert len(selected.items) == 1 and selected.items[0].state == expected_state
        other = await _reader(h).approvals(
            h.context,
            ApprovalFilter(state="approved" if reject else "rejected"),
        )
        assert other.items == ()
        assert item.reviewed_at is not None
        assert (
            item.reviewed_at.isoformat(timespec="microseconds").replace("+00:00", "Z") == consumed
        )
        assert issued_at < item.reviewed_at == current
        assert item.requires_step_up is False
        assert item.expires_at is not None
        target = _cipher(h).open_request(h.context, item.approval_id, now=h.clock.now())
        assert target.pending_at_issuance is False
        assert target.expires_at == min(
            h.clock.now() + timedelta(minutes=5),
            h.context.principal.idle_expires_at,
            h.context.principal.absolute_expires_at,
        )

        current += timedelta(seconds=1)
        retry_at = current
        assert (
            await h.owner.mutations.execute(
                h.context,
                intent,
                key,
                grant.step_up_grant_id,
            )
            == receipt
        )

        # A later closure cannot rewrite an authenticated human decision.
        current += timedelta(seconds=1)
        closure_at = current
        writer = ApprovalClosureHistory(
            evidence=ApprovalEvidenceRepository(commitments=evidence._signer()),
            commitments=evidence._signer(),
        )
        async with owner_original(h.factory) as uow:
            try:
                await uow.run_sync(
                    lambda tx: writer.preserve_first_closure_in_tx(
                        tx,
                        namespace="memory",
                        request_id=h.proposal_id,
                        request_version=1,
                        household_id=h.context.principal.household_id,
                        cause="consent_revoked",
                        actor_subject_id=h.context.principal.subject_id,
                        closed_at=closure_at,
                    )
                )
                await uow.commit()
            except BaseException:
                await uow.rollback()
                raise
        outcome = uow.transaction_outcome
        assert outcome is not None and outcome.state == "committed"
        assert outcome.exit_complete and uow.terminal_release_complete
        again = await _reader(h).approvals(h.context, ApprovalFilter())
        assert item.reviewed_at < retry_at < closure_at
        assert again.items[0].state == item.state
        assert again.items[0].reviewed_at == item.reviewed_at

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
```

## Exact replacement 3: expired/closed independent actions (one case)

```python
@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
async def test_expired_closed_and_independent_memory_actions_are_not_folded_incorrectly(
    lockout_case: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    case = lockout_case

    async def exercise() -> None:
        h = await _accepted_owner_memory_harness(case)
        delete = await _accepted_stage_action(h, "memory.delete")
        export = await _accepted_stage_action(h, "memory.export")
        producer = _accepted_producer(h)
        closer = SqlActionApprovalClosureWriter(
            evidence=ApprovalEvidenceRepository(commitments=evidence._signer()),
            commitments=evidence._signer(),
        )
        async with owner_original(h.factory) as uow:
            try:
                await uow.run_sync(
                    lambda tx: closer.close_pending_actor_requests_in_tx(
                        tx,
                        household_id=producer.household,
                        actor_subject_id=producer.actor,
                        through_generation=h.context.principal.owner_generation,
                        closed_at=h.clock.now(),
                    )
                )
                await uow.commit()
            except BaseException:
                await uow.rollback()
                raise
        outcome = uow.transaction_outcome
        assert outcome is not None and outcome.state == "committed"
        assert outcome.exit_complete and uow.terminal_release_complete
        cancel = await _accepted_stage_action(h, "identity_enrollment")
        budget = await _accepted_stage_action(h, "budget")
        later = h.clock.now() + timedelta(minutes=6)
        monkeypatch.setattr(h.clock, "now", lambda: later)
        page = await _reader(h).approvals(h.context, ApprovalFilter(limit=100))
        by_target = {
            _cipher(h)
            .open_request(h.context, item.approval_id, now=h.clock.now())
            .key.request_id: item
            for item in page.items
        }
        assert delete.proposal_id in by_target and export.proposal_id in by_target
        assert by_target[delete.proposal_id].kind == by_target[export.proposal_id].kind == "memory"
        assert cancel.proposal_id in by_target and budget.proposal_id in by_target
        states = {item.state for item in page.items}
        assert {"expired", "closed"} <= states
        assert all(
            item.reviewed_at is None for item in page.items if item.state in {"expired", "closed"}
        )
        for state in ("expired", "closed"):
            selected = await _reader(h).approvals(
                h.context,
                ApprovalFilter(state=state, limit=100),
            )
            assert selected.items and {item.state for item in selected.items} == {state}

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
```

## Exact replacement 4: inactive history/corrupt metadata (one case)

```python
@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
async def test_inactive_history_stays_visible_but_corrupt_current_metadata_fails_page(
    lockout_case: Any,
) -> None:
    case = lockout_case

    async def exercise() -> None:
        h = await _accepted_owner_memory_harness(case)
        with owner_sync_connection(h.custody, commit=True) as tx:
            changed = tx.exec_driver_sql(
                "UPDATE subjects SET active=0 WHERE id=?", (str(h.child_id),)
            ).rowcount
            assert changed == 1
        page = await _reader(h).approvals(h.context, ApprovalFilter())
        (historical,) = page.items
        assert historical.summary != "approval.memory.guardian_review"
        assert historical.consent_health == "unavailable"
        assert historical.requires_step_up is False

        with owner_sync_connection(h.custody, commit=True) as tx:
            tx.exec_driver_sql("UPDATE subjects SET active=1 WHERE id=?", (str(h.child_id),))
            tx.exec_driver_sql(
                "UPDATE memory_proposal_child_authorities SET commitment_json='{}' "
                "WHERE proposal_id=?",
                (str(h.proposal_id),),
            )
        with pytest.raises((PermissionError, ValueError)):
            await _reader(h).approvals(h.context, ApprovalFilter())

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
```

## ROOT verification gates (not executed here)

Before applying, independently review these exact replacements against the frozen source and current helpers. On application, verify four changed definitions / five cases only; all remaining definitions/helpers/imports unchanged; exact original assertions, four direct SQL calls with arguments/order and original closure callback expressions retained; original `reject` matrix and expected raises scope retained; exactly one canonical exercise per definition and three direct `owner_original` intervals across the four source definitions. Preserve both rollback-on-failure branches and unconditional resolver rollback. Check no direct factory/engine lifetime, added registration, second factory, raw receipt access or new cleanup primitive in replacements. Confirm formatter-only changes separately.

Run ROOT's bounded native selection for these five cases plus the two already-accepted view cases and relevant existing composition controls; record exact node IDs/count, output, source pin and limitations. The unchanged canonical timeout remains ten seconds per exercise; an actual timeout or new authority failure is a stop-and-diagnose result, not permission to alter authority or budgets. No static/native pass is claimed by this proposal.

Referenced unchanged source pins: `test_owner_memory_mutations.py` `9e01c23028f2983c57786ed9d627ec76c4f3091cb83f4059e45666eabd891a7b`; custody `329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97`; lockout support `17f33038a19355005a14e558b9919acc3f9529a259861ff662f33c0466edeabc`.

Only shell source/search/hash reads and this Markdown proposal were performed. No source edits, Python/import/static/native/test/Git execution, installed access or network access.
