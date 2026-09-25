# Exact proposal: remaining sequential owner-approval views group A

Status: source-only proposal; no application or execution. Scope: exactly seven existing definitions / eight cases from inventory group A, after the separate opening-four proposal. New document only; no imports, shared helpers, fixtures, production code or other test definitions change.

The seven originals were read from module SHA-256 `0fb4bcca2ba15471a5d87743f4c3a2fe8f9af7dd31865e4c51289169ee661a5e`. ROOT is independently applying the nonoverlapping opening-four batch. Before applying this proposal, re-pin the resulting module and verify these seven original definitions and accepted helpers are unchanged; do not overwrite the opening batch. Source blocks below were mechanically transcribed from the read originals with only the listed wrappers and additional post-exit proof assertions.

Post-draft source read: ROOT's module had advanced to `b440aacc942467a3f42129d4f805d6ef6f10b441e3d7c6a08ae1a19387a1d919`; all seven original function blocks were still present verbatim. This confirms nonoverlap at that point, not a static/runtime result or permission to overwrite intervening changes.

## Invariants and bounded capability assessment

- Each definition uses the existing one-value `guest_identity_services_only_inputs` indirect fixture and runs one exercise through unchanged `lockout_support._canonical_await`. The original `change=("guardian", "authority_generation")` matrix remains two cases; all other definitions remain singletons. The fixture remains the sole terminal closer; no timeout change, extra task, original overlap, new factory, engine/path cleanup, authority construction or installation transition is proposed.
- Each exercise first calls the unchanged accepted `_accepted_owner_memory_harness`. That helper performs the already-accepted custody seed, exact bound-factory authority checks, pre-original facade/signal registration, genuine owner/passkey/session/child/consent composition and receipt-backed public preference staging. No replacement below registers anything after registration closes, alters this graph or uses legacy `_owner_memory_runtime`, `_producer` or `_stage_preference`.
- Four direct resolver originals become `owner_original(h.factory)`: status, guardian/authority, schema and consent. Keep the original resolver `pytest.raises(PermissionError)` inside the original and its unconditional `finally: await uow.rollback()`. The schema resolver must still succeed for the previously issued version-one handle. Added assertions require rolled-back outcome, actual exit and terminal release after each interval.
- Original SQL literals/arguments/order and rowcount assertions remain unchanged: seven direct `exec_driver_sql` source calls across this batch. Guardian-subject insertion remains the same `_insert_lifecycle_subject` call and defaults in the same transaction as guardian reassignment. Mutation intervals use existing `owner_sync_connection(..., commit=True)`; snapshots use its noncommitting form. No SQLAlchemy row/cursor/native connection escapes an owned interval; the relational snapshot is materialized as the original tuple of tuples inside it.
- Both large-generation tests retain exactly `2**53 + 1`, their different authority/guardian columns and distinct consent-health assertions. The immutable captured-operation conflict retains `replace`, target UUID, target version one and proposal-version-one predicate. The status case retains genuine `_decide_child` (public preparation, signed WebAuthn verification, real owner mutation execution), not a direct status update.
- Consent revocation keeps the original signed action-bound command/auth helper, real `ConsentService.revoke`, cascade and audit path, `revoked.granted is False`, clock switch to `revoked.created_at`, historical hint/health assertions and denied resolver. Inspection of `ConsentService.revoke` shows its existing scope open, current-receipt/guardian checks, `_receipt_timestamp_after`, append, cascade, audit and commit; no newly required closed-enrollment lockout operation is introduced. Do not fake an enrollment fence or bypass a real authority check if runtime disagrees.

### Schema-failure preservation

The version-two UPDATE remains alone in a separately owned committing connection, wrapped by the original `pytest.raises(IntegrityError)` scope. An exception prevents the helper's success-path commit; the helper retains the primary, closes the actual connection and proves native release. Its failure branch does **not** call an explicit `rollback()`; SQLAlchemy connection closure ends the uncommitted transaction, and the unchanged complete before/after relational snapshot is the test's database-state oracle. Do not claim an explicit rollback call that is absent, swallow cleanup proof failures, weaken the snapshot, or change the failure to a handcrafted error. The genuine schema rejection plus before/after equality must be observed in ROOT's native run.

Both malformed model negatives remain literal: forged version-two `ApprovalRequestKey.__post_init__` and sealing the version-two `ApprovalHandleTarget` raise `ValueError`. The original valid version-one handle then resolves in an owned original and rolls back. This is an existing-helper ownership adaptation, not a new cleanup prerequisite.

No case in this seven-definition batch requires the overlapping-original or paused-reader sync-read decisions identified for inventory group C. No nonmechanical expansion is proposed; if any actual authority, release or canonical deadline failure arises, stop and diagnose within scope.

## Exact replacement 1: Status-changed stale hint (one case)

```python
@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
async def test_stale_issued_hint_is_denied_by_actual_resolver_after_status_change(
    lockout_case: Any,
) -> None:
    case = lockout_case

    async def exercise() -> None:
        h = await _accepted_owner_memory_harness(case)
        first = await _reader(h).approvals(h.context, ApprovalFilter())
        handle = first.items[0].approval_id
        await _decide_child(h)
        async with owner_original(h.factory) as uow:
            try:
                with pytest.raises(PermissionError):
                    await h.owner.memory_approvals.resolve_in_uow(uow, h.context, handle)
            finally:
                await uow.rollback()
        outcome = uow.transaction_outcome
        assert outcome is not None and outcome.state == "rolled_back"
        assert outcome.exit_complete and uow.terminal_release_complete

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
```

## Exact replacement 2: Guardian/authority-changed stale hint (two cases)

```python
@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
@pytest.mark.parametrize(
    "change",
    ("guardian", "authority_generation"),
)
async def test_stale_issued_hint_is_denied_after_guardian_or_authority_change(
    lockout_case: Any,
    change: str,
) -> None:
    case = lockout_case

    async def exercise() -> None:
        h = await _accepted_owner_memory_harness(case)
        first = await _reader(h).approvals(h.context, ApprovalFilter())
        handle = first.items[0].approval_id
        with owner_sync_connection(h.custody, commit=True) as tx:
            if change == "guardian":
                other = uuid4()
                _insert_lifecycle_subject(
                    tx,
                    household_id=h.context.principal.household_id,
                    subject_id=other,
                )
                changed = tx.exec_driver_sql(
                    "UPDATE subjects SET guardian_id=? WHERE id=?",
                    (str(other), str(h.child_id)),
                ).rowcount
            else:
                changed = tx.exec_driver_sql(
                    "UPDATE subjects SET authority_generation=authority_generation+1 WHERE id=?",
                    (str(h.child_id),),
                ).rowcount
            assert changed == 1
        historical = await _reader(h).approvals(h.context, ApprovalFilter())
        assert historical.items[0].summary != "approval.memory.guardian_review"
        assert historical.items[0].requires_step_up is False
        async with owner_original(h.factory) as uow:
            try:
                with pytest.raises(PermissionError):
                    await h.owner.memory_approvals.resolve_in_uow(uow, h.context, handle)
            finally:
                await uow.rollback()
        outcome = uow.transaction_outcome
        assert outcome is not None and outcome.state == "rolled_back"
        assert outcome.exit_complete and uow.terminal_release_complete

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
```

## Exact replacement 3: Immutable captured-operation conflict (one case)

```python
@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
async def test_immutable_captured_operation_conflict_fails_whole_page(
    lockout_case: Any,
) -> None:
    case = lockout_case

    async def exercise() -> None:
        h = await _accepted_owner_memory_harness(case)
        target = uuid4()
        with owner_sync_connection(h.custody, commit=True) as tx:
            changed = tx.exec_driver_sql(
                "UPDATE memory_proposal_child_authorities "
                "SET operation='replace',target_memory_id=?,target_memory_version=1 "
                "WHERE proposal_id=? AND proposal_version=1",
                (str(target), str(h.proposal_id)),
            ).rowcount
            assert changed == 1
        with pytest.raises((PermissionError, ValueError)):
            await _reader(h).approvals(h.context, ApprovalFilter())

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
```

## Exact replacement 4: Large current authority generation (one case)

```python
@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
async def test_large_valid_current_authority_generation_is_ordinary_history(
    lockout_case: Any,
) -> None:
    case = lockout_case

    async def exercise() -> None:
        h = await _accepted_owner_memory_harness(case)
        large_generation = 2**53 + 1
        with owner_sync_connection(h.custody, commit=True) as tx:
            changed = tx.exec_driver_sql(
                "UPDATE subjects SET authority_generation=? WHERE id=?",
                (large_generation, str(h.child_id)),
            ).rowcount
            assert changed == 1
        page = await _reader(h).approvals(h.context, ApprovalFilter())
        (historical,) = page.items
        assert historical.summary != "approval.memory.guardian_review"
        assert historical.requires_step_up is False

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
```

## Exact replacement 5: Large raw guardian generation (one case)

```python
@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
async def test_large_raw_guardian_generation_is_ordinary_without_consent_hint(
    lockout_case: Any,
) -> None:
    case = lockout_case

    async def exercise() -> None:
        h = await _accepted_owner_memory_harness(case)
        large_generation = 2**53 + 1
        with owner_sync_connection(h.custody, commit=True) as tx:
            changed = tx.exec_driver_sql(
                "UPDATE subjects SET guardian_generation=? WHERE id=?",
                (large_generation, str(h.child_id)),
            ).rowcount
            assert changed == 1
        page = await _reader(h).approvals(h.context, ApprovalFilter())
        (historical,) = page.items
        assert historical.summary != "approval.memory.guardian_review"
        assert historical.consent_health == "unavailable"
        assert historical.requires_step_up is False

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
```

## Exact replacement 6: Schema version-two rejection/version-one preservation (one case)

```python
@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
async def test_current_schema_rejects_version_two_and_preserves_version_one_handle(
    lockout_case: Any,
) -> None:
    case = lockout_case

    async def exercise() -> None:
        h = await _accepted_owner_memory_harness(case)
        first = await _reader(h).approvals(h.context, ApprovalFilter())
        handle = first.items[0].approval_id

        def relational_snapshot() -> tuple[tuple[Any, ...], ...]:
            with owner_sync_connection(h.custody) as tx:
                return tuple(
                    tuple(row)
                    for row in tx.exec_driver_sql(
                        "SELECT 'proposal',proposal_version FROM memory_proposals "
                        "WHERE proposal_id=? UNION ALL "
                        "SELECT 'authority',proposal_version "
                        "FROM memory_proposal_child_authorities WHERE proposal_id=? UNION ALL "
                        "SELECT 'evidence',request_version "
                        "FROM memory_approval_request_evidence WHERE request_id=? "
                        "ORDER BY 1",
                        (str(h.proposal_id), str(h.proposal_id), str(h.proposal_id)),
                    ).all()
                )

        before = relational_snapshot()
        assert before == (("authority", 1), ("evidence", 1), ("proposal", 1))
        with pytest.raises(IntegrityError), owner_sync_connection(h.custody, commit=True) as tx:
            tx.exec_driver_sql(
                "UPDATE memory_proposals SET proposal_version=2 WHERE proposal_id=?",
                (str(h.proposal_id),),
            )
        assert relational_snapshot() == before

        invalid_key = object.__new__(ApprovalRequestKey)
        object.__setattr__(invalid_key, "namespace", "memory")
        object.__setattr__(invalid_key, "request_id", h.proposal_id)
        object.__setattr__(invalid_key, "version", 2)
        with pytest.raises(ValueError):
            invalid_key.__post_init__()
        invalid_target = object.__new__(ApprovalHandleTarget)
        object.__setattr__(invalid_target, "key", invalid_key)
        object.__setattr__(invalid_target, "target_id", h.child_id)
        object.__setattr__(invalid_target, "pending_at_issuance", True)
        object.__setattr__(
            invalid_target,
            "expires_at",
            min(
                h.clock.now() + timedelta(minutes=1),
                h.context.principal.idle_expires_at,
                h.context.principal.absolute_expires_at,
            ),
        )
        with pytest.raises(ValueError):
            _cipher(h).seal_request(h.context, invalid_target)

        async with owner_original(h.factory) as uow:
            try:
                current = await h.owner.memory_approvals.resolve_in_uow(uow, h.context, handle)
                assert current.proposal.proposal_id == h.proposal_id
            finally:
                await uow.rollback()
        outcome = uow.transaction_outcome
        assert outcome is not None and outcome.state == "rolled_back"
        assert outcome.exit_complete and uow.terminal_release_complete

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
```

## Exact replacement 7: Real consent revocation (one case)

```python
@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
async def test_consent_revocation_removes_hint_and_actual_resolver_authority(
    lockout_case: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    case = lockout_case

    async def exercise() -> None:
        h = await _accepted_owner_memory_harness(case)
        initial = await _reader(h).approvals(h.context, ApprovalFilter())
        handle = initial.items[0].approval_id
        principal = h.context.principal
        command = consent_support._runtime_revoke_command(
            h.keys,
            household_id=principal.household_id,
            guardian_id=principal.subject_id,
            child_id=h.child_id,
            current=h.consent,
        )
        revoked = await h.identity.identity_services.consents.revoke(
            command,
            consent_support._runtime_auth(command, h.clock.now()),
        )
        assert revoked.granted is False
        monkeypatch.setattr(h.clock, "now", lambda: revoked.created_at)

        page = await _reader(h).approvals(h.context, ApprovalFilter())
        (historical,) = page.items
        assert historical.summary != "approval.memory.guardian_review"
        assert historical.consent_health == "needs_attention"
        assert historical.requires_step_up is False
        async with owner_original(h.factory) as uow:
            try:
                with pytest.raises(PermissionError):
                    await h.owner.memory_approvals.resolve_in_uow(uow, h.context, handle)
            finally:
                await uow.rollback()
        outcome = uow.transaction_outcome
        assert outcome is not None and outcome.state == "rolled_back"
        assert outcome.exit_complete and uow.terminal_release_complete

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
```

## ROOT verification gates (not performed here)

Reconfirm unchanged target originals before applying onto the accepted opening batch. Independently review seven complete replacements / eight cases; existing `change` values/order; literal original assertions and all expected-error types/scopes; seven direct SQL calls/arguments/order; real child-decision and consent-revocation helpers; complete schema snapshot; four direct owned resolver intervals with unconditional rollback; seven canonical exercises and no new helper/import/lifecycle controls. Verify all other definitions and accepted helper bodies unchanged, and preserve formatting-only changes distinctly.

A bounded native selection should include all eight proposed cases, the previously accepted view cases (including the opening batch once accepted), and the relevant existing composition controls. Record exact IDs/counts, source hashes, terminal result and limits. Keep the canonical ten-second wait unchanged. No static, collection or runtime success is claimed here.

Unchanged support pins read for this proposal family: `tests/fixtures/owner_lockout_custody.py` `329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97`; `tests/owner_lockout_support.py` `17f33038a19355005a14e558b9919acc3f9529a259861ff662f33c0466edeabc`; `test_owner_memory_mutations.py` `9e01c23028f2983c57786ed9d627ec76c4f3091cb83f4059e45666eabd891a7b`.

Only shell/JavaScript source reads/transcription and this Markdown write were performed. No Python/import/static/native/test/Git execution, application/source edit, installed access or network access.
