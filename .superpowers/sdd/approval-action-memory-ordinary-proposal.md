# Full action-memory producer ordinary 27 — exact source-only proposal

**Unapplied.** ROOT alone applies Python and runs imports/statics/tests/native work. This proposal depends on ROOT's complete `approval-action-memory-base-proposal.md` (`621227eb` source-read reference), defining `guest_identity_services_only_inputs`. Apply coherently only after independent review of that base, this helper/eight definitions and the separate cancellation-two proposal. Do not run a partial/missing-helper selection for RED.

Baseline: `tests/integration/storage/test_owner_approval_evidence_producers.py`, SHA256 `e033346f60bd761632d523a793e001430c6972bc2bafc8d617dab0d66c8668c0`.

## Scope and declared changes

Only two imports, one new local helper and eight complete decorated definitions below change. Keep all legacy fixtures/helpers (including `production`, `_attach`, `_sealed`, `_ActionClock`, `_NOW`), existing accepted helpers/tests, the child-runtime test and cancellation definition unchanged in this ordinary patch. The latter is replaced only by its separately reviewed proposal. Existing importing modules remain unaffected.

The actual unchanged full identity builder receives `action_authorities_installed=True`; the actual full action-memory builder receives its real services and original budget-evidence root/id. There is one existing accepted base factory; no replacement engine/owner/authority/lease/closer. All registration finishes before first original. Preserve the five original owner seed SQL statements, one commit, UUID order, generation 7 and original opaque label bytes. Do not opportunistically encrypt the 32-byte owner label.

Explicit clock changes: initial source time moves from `_ActionClock`'s Sep4 21:30Z to the existing fixture clock's Sep5 12:00Z; all seed timestamps use captured T. Retry advances that real clock one second and proves original T; expiry advances to the exact draft expiry. `_action`/`_memory` relative expiries stay unchanged. Keep the original source-mismatch timestamp literal untouched. Preserve all policy, fields, SQL corruption, denial types, original transaction boundaries and true public-stage commits.

## 1. Necessary imports only

```diff
*** Begin Patch
*** Update File: tests/integration/storage/test_owner_approval_evidence_producers.py
@@
 from tuntun_core.adapters.sqlcipher.approval_evidence import ApprovalEvidenceRepository
+from tuntun_core.adapters.sqlcipher.identity_repositories import (
+    task1_revocation_accounting_repository_facades,
+)
 from tuntun_core.adapters.sqlcipher.memory_repository import SqlMemoryRepository
@@
 from tests.identity_support import (
+    build_test_budget_guard,
     build_test_task1_accounting_factory,
     task1_test_identity_keys,
 )
*** End Patch
```

## 2. Insert immediately before `_accepted_action_attach`

This async helper is called inside each test's sole canonical exercise. It performs all composition before its first await, then seeds on one actual owned original. It never invokes the allocation-owning accounting factory helper. Normal identity runtime-clock wrapping remains exactly the builder's behavior; the same `case.clock` is the underlying clock for accounting/identity/action/memory.

```python
async def _accepted_action_memory_production(case):
    assert case.phase == "guest_identity_services_only_inputs"
    assert case.custody["factory"] is case.factory
    assert case.custody["originals"] == []
    assert not case.factory._registration_closed
    assert case.factory._commit_signals == {}
    before_facades = set(case.factory._repository_facades)
    assert not {
        "provider_calls",
        "owner_lockout",
        "action_proposals",
        "action_receipts",
        "action_execution_claims",
        "action_results",
    } & before_facades
    case.scope_authority.require_uow_factory(case.factory)

    household_id, subject_id, device_id, session_id = uuid4(), uuid4(), uuid4(), uuid4()
    initial_time = case.clock.now()
    guard = build_test_budget_guard(case.factory, case.clock, case.keys)
    assert guard._uow_factory is case.factory
    case.factory.register_repository_facades(
        task1_revocation_accounting_repository_facades(case.clock.now, guard)
    )
    assert set(case.factory._repository_facades) - before_facades == {"provider_calls"}
    identity = build_task1_identity_container(
        case.factory,
        case.clock,
        case.keys,
        owner_lockout_authority=case.scope_authority,
        budget_guard=guard,
        action_authorities_installed=True,
    )
    assert identity.uow_factory is case.factory
    assert identity.budget_guard is guard
    services = identity.identity_services
    services.authentication.require_uow_factory(case.factory)
    services.enrollment_mutations.mutation_scope.require_uow_factory(case.factory)
    assert set(case.factory._repository_facades) - before_facades == {
        "provider_calls",
        "owner_lockout",
    }
    assert set(case.factory._commit_signals) == {
        "subject_revocation",
        "search_route_revocation",
    }
    before_action_facades = set(case.factory._repository_facades)
    runtime = build_sqlcipher_action_memory_runtime(
        case.factory,
        case.clock,
        case.keys,
        identity_services=services,
        budget_evidence=BudgetEvidenceService(bytes(range(32)), "budget-evidence-v1", case.clock),
    )
    assert set(case.factory._repository_facades) - before_action_facades == {
        "action_proposals",
        "action_receipts",
        "action_execution_claims",
        "action_results",
    }
    assert runtime.memory_proposals._authentication is services.authentication
    assert runtime.child_memory_consents is services.consents
    assert runtime.action_mutations._scope is services.enrollment_mutations.mutation_scope
    assert case.custody["originals"] == []
    assert not case.factory._registration_closed

    def seed(connection):
        connection.exec_driver_sql(
            "INSERT INTO households (id,display_label_ciphertext,timezone,created_at) "
            "VALUES (?,?,?,?)",
            (
                str(household_id),
                b"encrypted-household",
                "Asia/Singapore",
                utc_storage(initial_time),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO devices "
            "(id,household_id,kind,certificate_fingerprint,signing_public_key,"
            "signing_key_id,last_sequence,paired_at,revoked_at) "
            "VALUES (?,?,?,?,?,?,0,?,NULL)",
            (
                str(device_id),
                str(household_id),
                "reachy-mini",
                f"fixture-{device_id}",
                b"p" * 32,
                "reachy-signing-test-v1",
                utc_storage(initial_time),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO sessions "
            "(id,household_id,device_id,state,speaker_subject_id,opened_at,"
            "last_activity_at,closed_at) VALUES (?,?,?,?,?,?,?,NULL)",
            (
                str(session_id),
                str(household_id),
                str(device_id),
                "active",
                str(subject_id),
                utc_storage(initial_time),
                utc_storage(initial_time),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO subjects "
            "(id,household_id,guardian_id,guardian_generation,profile_class,"
            "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
            "active,authority_generation,version,next_reenrollment_reminder_at,"
            "created_at,updated_at,revoked_at) "
            "VALUES (?,?,NULL,0,'owner',?,NULL,?,1,?,1,NULL,?,?,NULL)",
            (
                str(subject_id),
                str(household_id),
                b"encrypted-owner-label-fixture-v1",
                b"[]",
                7,
                utc_storage(initial_time),
                utc_storage(initial_time),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO current_owner_authority "
            "(household_id,subject_id,owner_generation,changed_at) VALUES (?,?,?,?)",
            (
                str(household_id),
                str(subject_id),
                7,
                utc_storage(initial_time),
            ),
        )

    await lockout_support._canonical_sql(case.factory, seed, commit=True)
    return SimpleNamespace(
        factory=case.factory,
        identity=identity,
        runtime=runtime,
        keys=case.keys,
        clock=case.clock,
        household=household_id,
        actor=subject_id,
        session=session_id,
        initial_time=initial_time,
    )
```

## 3. Replace the eight complete decorated definitions

### Memory facts — three cases

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("operation", ("create", "replace", "delete"))
async def test_real_underlying_memory_records_exact_facts_and_full_draft(lockout_case, operation):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        context = _context_for(production)
        draft = _memory(production, context, operation)
        if operation != "create":
            await production.runtime.memory_proposals._repository.create(
                _approved_memory(
                    memory_id=draft.target_memory_id,
                    household_id=production.household,
                    subject_id=production.actor,
                )
            )
        result = await production.runtime.memory_proposals.stage(draft, context)
        assert result.status == "pending"
        sealed = await _accepted_action_sealed(production, "memory", draft.proposal_id)
        value = _open(sealed)
        metadata = json.loads(sealed[0])["payload"]
        assert not {"content", "reason", "audience", "draft", "source_receipt_ids"} & metadata.keys()
        assert value.key == ApprovalRequestKey("memory", draft.proposal_id, 1)
        assert value.action == f"memory.{operation}" and value.actor_subject_id == production.actor
        assert (
            value.resource_id == draft.target_memory_id
            and value.target_subject_id == production.actor
        )
        assert value.required_assurance is None and value.policy_digest is None
        assert value.risk == value.storage_impact == "unavailable"
        assert value.sensitivity == "moderate" and value.direct_target_count == 1
        assert value.memory_target_version == draft.expected_version
        assert value.memory_source_sensitivity == draft.sensitivity.value
        assert value.memory_draft_commitment == _signer().commit_memory_draft(draft)

    await lockout_support._canonical_await(case.factory, exercise())
```

### Retained metadata drift — three cases

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("operation", ("create", "replace", "delete"))
async def test_retained_memory_metadata_drift_is_rejected(lockout_case, operation):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        context = _context_for(production)
        draft = _memory(production, context, operation)
        if operation != "create":
            await production.runtime.memory_proposals._repository.create(
                _approved_memory(
                    memory_id=draft.target_memory_id,
                    household_id=production.household,
                    subject_id=production.actor,
                )
            )
        await production.runtime.memory_proposals.stage(draft, context)
        repository = ApprovalEvidenceRepository(commitments=_signer())
        async with owner_original(production.factory) as uow:
            try:
                if operation == "create":
                    await uow.run_sync(
                        lambda tx: (
                            tx.exec_driver_sql(
                                "UPDATE memory_proposals SET sensitivity='household' "
                                "WHERE proposal_id=?",
                                (str(draft.proposal_id),),
                            ).rowcount
                        )
                    )
                else:
                    await uow.run_sync(
                        lambda tx: (
                            tx.exec_driver_sql(
                                "UPDATE memory_proposals SET expected_memory_version=? "
                                "WHERE proposal_id=?",
                                (draft.expected_version + 1, str(draft.proposal_id)),
                            ).rowcount
                        )
                    )
                with pytest.raises(ValueError):
                    await repository.require_existing_request_in_uow(
                        uow,
                        key=ApprovalRequestKey("memory", draft.proposal_id, 1),
                        household_id=production.household,
                    )
            finally:
                await uow.rollback()

    await lockout_support._canonical_await(case.factory, exercise())
```

### Independent action intention versus memory producer — one case

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_intended_stage_and_independent_underlying_writer_agree(lockout_case):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        context = _context_for(production)
        nested = _memory(production, context)
        action = _action(production, "memory.propose", nested=nested)
        await _accepted_action_attach(production, action, context)
        await production.runtime.action_proposals.stage(action, context)
        intention = _open(await _accepted_action_sealed(production, "action", action.proposal_id))
        assert intention.memory_link_kind == "intended_stage"
        assert intention.memory_request == ApprovalRequestKey("memory", nested.proposal_id, 1)

        def require_no_memory_proposal(tx):
            assert tx.exec_driver_sql("SELECT COUNT(*) FROM memory_proposals").scalar_one() == 0

        await lockout_support._canonical_sql(production.factory, require_no_memory_proposal)
        await production.runtime.memory_proposals.stage(nested, context)
        underlying = _open(await _accepted_action_sealed(production, "memory", nested.proposal_id))
        assert intention.memory_draft_commitment == underlying.memory_draft_commitment
        for update in (
            {"reason": "different"},
            {"expires_at": nested.expires_at + timedelta(seconds=1)},
            {"session_id": uuid4()},
            {"subject_id": uuid4()},
        ):
            changed = MemoryProposalDraft.model_validate(nested.model_dump(mode="python") | update)
            assert _signer().commit_memory_draft(changed) != underlying.memory_draft_commitment

    await lockout_support._canonical_await(case.factory, exercise())
```

### Exact full-production sharing — one case

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_production_composition_shares_exact_signer_repository_and_factory(lockout_case):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        action = production.runtime.action_proposals
        memory = production.runtime.memory_proposals
        assert type(action._approval_evidence) is ApprovalEvidenceRepository
        assert action._approval_evidence is memory._approval_evidence
        assert action._approval_commitments is memory._approval_commitments
        assert action._approval_evidence._commitments is action._approval_commitments
        assert action._uow_factory is memory._uow_factory is production.factory
        assert (
            action._approval_commitments._commitments
            is production.runtime.action_parameter_commitments
        )
        context = _context_for(production)
        assert (
            action._approval_commitments.commit_memory_draft(_memory(production, context)).key_id
            == task1_test_identity_keys().action_parameters.key_id
        )

    await lockout_support._canonical_await(case.factory, exercise())
```

### Retry bytes and original time — two cases

The independent context is restored after canonical exercise/settlement and before the accepted fixture finalizer; no shared-monkeypatch undo. Only the existing real ActionRegistry delegate is patched, after first stage and the same one-second advance.

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("namespace", ("action", "memory"))
async def test_retry_preserves_signed_bytes_and_original_time(lockout_case, namespace, monkeypatch):
    case = lockout_case

    with monkeypatch.context() as patch:

        async def exercise():
            production = await _accepted_action_memory_production(case)
            context = _context_for(production)
            draft = (
                _action(production, "budget")
                if namespace == "action"
                else _memory(production, context)
            )
            service = (
                production.runtime.action_proposals
                if namespace == "action"
                else production.runtime.memory_proposals
            )
            if namespace == "action":
                await _accepted_action_attach(production, draft, context)
            await service.stage(draft, context)
            original_bytes = await _accepted_action_sealed(production, namespace, draft.proposal_id)
            production.clock.advance(timedelta(seconds=1))
            if namespace == "action":
                original_get = ActionRegistry.get

                def changed_risk(self, name):
                    rule = original_get(self, name)
                    return replace(rule, risk=RiskTier.LOW) if rule is not None else None

                patch.setattr(ActionRegistry, "get", changed_risk)
            await service.stage(draft, context)
            assert (
                await _accepted_action_sealed(production, namespace, draft.proposal_id)
                == original_bytes
            )
            assert _open(original_bytes).created_at == production.initial_time

        await lockout_support._canonical_await(case.factory, exercise())
```

### Retry marker integrity and no backfill — ten cases

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("namespace", ("action", "memory"))
@pytest.mark.parametrize(
    "state", ("legacy", "zero_with_evidence", "one_without_evidence", "bad_mac", "source_mismatch")
)
async def test_retry_marker_integrity_and_legacy_no_backfill(lockout_case, namespace, state):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        context = _context_for(production)
        draft = (
            _action(production, "budget") if namespace == "action" else _memory(production, context)
        )
        service = (
            production.runtime.action_proposals
            if namespace == "action"
            else production.runtime.memory_proposals
        )
        if namespace == "action":
            await _accepted_action_attach(production, draft, context)
        await service.stage(draft, context)
        table = f"{namespace}_approval_request_evidence"

        def corrupt(tx):
            if state in {"legacy", "one_without_evidence"}:
                tx.exec_driver_sql(f"DELETE FROM {table}")
            if state in {"legacy", "zero_with_evidence"}:
                tx.exec_driver_sql(f"UPDATE {namespace}_proposals SET approval_evidence_format=0")
            if state == "bad_mac":
                tx.exec_driver_sql(f"DROP TRIGGER {table}_no_update")
                tx.exec_driver_sql(f"UPDATE {table} SET mac=?", ("A" * 43 + "=",))
            if state == "source_mismatch":
                tx.exec_driver_sql(
                    f"UPDATE {namespace}_proposals SET created_at=?",
                    ("2026-09-04T11:59:59.000000Z",),
                )

        await lockout_support._canonical_sql(production.factory, corrupt, commit=True)
        if state == "legacy":
            await service.stage(draft, context)

            def require_no_backfill(tx):
                assert tx.exec_driver_sql(f"SELECT COUNT(*) FROM {table}").scalar_one() == 0
                assert (
                    tx.exec_driver_sql(
                        f"SELECT approval_evidence_format FROM {namespace}_proposals"
                    ).scalar_one()
                    == 0
                )

            await lockout_support._canonical_sql(production.factory, require_no_backfill)
        else:
            with pytest.raises((ValueError, PermissionError)):
                await service.stage(draft, context)

    await lockout_support._canonical_await(case.factory, exercise())
```

### Genuine staging rollback — six cases

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("namespace", ("action", "memory"))
@pytest.mark.parametrize("failure", ("evidence_insert", "marker_update", "caller_rollback"))
async def test_actual_staging_failure_rolls_back_entire_request(lockout_case, namespace, failure):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        context = _context_for(production)
        draft = (
            _action(production, "budget") if namespace == "action" else _memory(production, context)
        )
        service = (
            production.runtime.action_proposals
            if namespace == "action"
            else production.runtime.memory_proposals
        )
        if namespace == "action":
            await _accepted_action_attach(production, draft, context)

        def install_failure(tx):
            audit_before = tx.exec_driver_sql("SELECT COUNT(*) FROM audit_receipts").scalar_one()
            if failure != "caller_rollback":
                table = (
                    f"{namespace}_approval_request_evidence"
                    if failure == "evidence_insert"
                    else f"{namespace}_proposals"
                )
                operation = (
                    "INSERT" if failure == "evidence_insert" else "UPDATE OF approval_evidence_format"
                )
                tx.exec_driver_sql(
                    f"CREATE TRIGGER poison BEFORE {operation} ON {table} "
                    "BEGIN SELECT RAISE(ABORT,'poison evidence'); END"
                )
            return audit_before

        audit_before = await lockout_support._canonical_sql(
            production.factory, install_failure, commit=True
        )
        if failure == "caller_rollback":
            async with owner_original(production.factory) as uow:
                await service.stage_in_uow(uow, draft, context)
                await uow.rollback()
        else:
            with pytest.raises(IntegrityError, match="poison evidence"):
                await service.stage(draft, context)

        def require_rolled_back(tx):
            for table in (f"{namespace}_proposals", f"{namespace}_approval_request_evidence"):
                assert tx.exec_driver_sql(f"SELECT COUNT(*) FROM {table}").scalar_one() == 0
            assert (
                tx.exec_driver_sql("SELECT COUNT(*) FROM audit_receipts").scalar_one() == audit_before
            )

        await lockout_support._canonical_sql(production.factory, require_rolled_back)

    await lockout_support._canonical_await(case.factory, exercise())
```

### Exact memory expiry boundary — one case

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_expired_memory_return_inserts_neither_source_nor_evidence(lockout_case):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        context = _context_for(production)
        draft = _memory(production, context)
        production.clock.advance(draft.expires_at - production.clock.now())
        assert production.clock.now() == draft.expires_at
        result = await production.runtime.memory_proposals.stage(draft, context)
        assert result.status == "expired"

        def require_no_proposal(tx):
            for table in ("memory_proposals", "memory_approval_request_evidence"):
                assert tx.exec_driver_sql(f"SELECT COUNT(*) FROM {table}").scalar_one() == 0

        await lockout_support._canonical_sql(production.factory, require_no_proposal)

    await lockout_support._canonical_await(case.factory, exercise())
```

## Preservation/verification map

- Parameter counts are exactly **3 + 3 + 1 + 1 + 2 + 10 + 6 + 1 = 27**, with one new indirect selection each. Cancellation remains the separate original two cases, not included in this count.
- Every real public stage and real repository create remains public. Only the original caller-rollback branch uses `stage_in_uow`; no service-owned commit is replaced by caller commit. The metadata-drift branch still always rolls back its same corruption/read original in `finally`.
- Action source issuance still commits before action staging. Intention's zero-memory read happens after actual action commit and before independent memory stage. Evidence reads still use one original and rollback through existing accepted helper. Trigger setup and corruption remain separately committed originals. Failure's audit-before read shares its original trigger-setup transaction, and the later two-table/audit read shares one rolled-back read original.
- SQL callbacks return only None, exact scalar rowcounts or the scalar audit count; no live row/result, UoW, factory, service or callback crosses `run_sync`. Existing `require_existing_request_in_uow` performs its own actual bounded evidence load on the same original.
- Original matrices, literal poison text/MAC/time values, exact/broad exception boundaries, redacted metadata, commitment fields, key identities and four changed-draft variants remain. Only clock assertions use the declared T/+1/exact-expiry mapping. The additional exact-expiry assertion proves rather than relaxes the original boundary.
- No local close, native owner/lease, implicit facade replacement, family-grant seed, installed-closure claim or shared legacy consumer migration. Full runtime construction is real; child/family/execution/revocation operations are not newly claimed.

ROOT's first finite witness is the composition singleton plus the first three memory-facts cases (4 cases). Follow with the remaining exact ordinary selectors and independently reviewed cancellation selection, then prior twenty accepted cases and the existing services-only branch regression. No assertion about execution duration, runtime success or full-module completion is made here.

### Source-only reconstruction evidence

JavaScript text reconstruction applied the two literal import additions, inserted the helper before `_accepted_action_attach`, and replaced precisely the eight decorated target spans against the frozen source. The expected ordinary-only module is **55,365 characters**, from **45,353**. All **24** other top-level named function bodies compared byte-identically (trailing inter-definition blank separators excluded), including the legacy fixture/helpers, existing accepted tests, child-runtime definition and untouched cancellation definition. This is textual proof, not AST/import/format verification.

The helper's complete five-statement seed body is byte-identical to `_seed_owner_authority`'s transaction body after only replacing `utc_storage(initial_time)` back with `utc_storage(_NOW)` and its two literal 7 arguments back with `_OWNER_GENERATION`. Its UUID order is explicit; its only seed await is one `_canonical_sql(..., commit=True)`. No new helper direct factory call, close or engine access exists.

Per-target original → proposed assertion counts are **11→11, 0→0, 5→5, 7→7, 2→2, 2→2, 2→2, 2→3**; the sole added target assertion is exact expiry equality. Per-target SQL call counts and exception-context counts are unchanged. There are exactly eight canonical parent calls, one per ordinary definition. Source inspection verified the real coordinator stores its scope as `_scope` (not a guessed `_mutation_scope` attribute).

ROOT must still reconstruct the coherent base + ordinary + cancellation successor, independently review semantics, and perform all Python parsing/formatting/execution. This report does not claim those checks occurred.
