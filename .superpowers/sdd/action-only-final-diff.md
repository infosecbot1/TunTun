# Action-only final source review package

Baseline9701 original snapshot; final source includes formatter only after all18 green (eb70c5,11.49s). Final Ruff and format-check pass; final82 pending. Preserve separate importRED85207c and actual generationREDc4a0a0->GREENa36e69. No commits/production/fixture changes. Plan action-only-plan.md.

```diff
--- /private/tmp/tuntun-action-only.yrBXAQ/original.py	2026-09-25 02:38:06
+++ tests/integration/storage/test_owner_approval_evidence_producers.py	2026-09-25 02:38:58
@@ -35,7 +35,10 @@
 from tuntun_core.services.budget.evidence import BudgetEvidenceService
 from tuntun_core.services.identity.runtime import PrivateCommitmentService
 from tuntun_core.services.policy.action_registry import ActionRegistry
+from tuntun_core.services.storage_time import utc_storage
 
+from tests import owner_lockout_support as lockout_support
+from tests.fixtures.owner_lockout_custody import owner_original
 from tests.identity_support import (
     build_test_task1_accounting_factory,
     task1_test_identity_keys,
@@ -71,7 +74,9 @@
 )
 from tests.integration.memory.test_sql_memory import memory_database as memory_database
 
+pytest_plugins = ("tests.owner_lockout_support",)
 
+
 @pytest_asyncio.fixture
 async def production(head_sqlcipher_engine):
     engine = head_sqlcipher_engine
@@ -222,6 +227,111 @@
     return data
 
 
+async def _accepted_action_production(case):
+    assert case.phase == "action_evidence"
+    assert case.custody["factory"] is case.factory
+    assert case.evidence.authentication is case.authentication
+    case.authentication.require_uow_factory(case.factory)
+    device, session = uuid4(), uuid4()
+
+    def seed(tx):
+        now = utc_storage(case.clock.now())
+        # Preserve the original action fixture's generation-seven authority.
+        tx.exec_driver_sql(
+            "UPDATE subjects SET authority_generation=7 WHERE id=? AND household_id=?",
+            (str(case.owner_subject_id), str(case.household_id)),
+        )
+        tx.exec_driver_sql(
+            "UPDATE current_owner_authority SET owner_generation=7 "
+            "WHERE household_id=? AND subject_id=?",
+            (str(case.household_id), str(case.owner_subject_id)),
+        )
+        assert (
+            tx.exec_driver_sql(
+                "SELECT authority_generation FROM subjects WHERE id=? AND household_id=?",
+                (str(case.owner_subject_id), str(case.household_id)),
+            ).scalar_one()
+            == 7
+        )
+        assert (
+            tx.exec_driver_sql(
+                "SELECT owner_generation FROM current_owner_authority "
+                "WHERE household_id=? AND subject_id=?",
+                (str(case.household_id), str(case.owner_subject_id)),
+            ).scalar_one()
+            == 7
+        )
+        tx.exec_driver_sql(
+            "INSERT INTO devices "
+            "(id,household_id,kind,certificate_fingerprint,signing_public_key,"
+            "signing_key_id,last_sequence,paired_at,revoked_at) "
+            "VALUES (?,?,?,?,?,?,0,?,NULL)",
+            (
+                str(device),
+                str(case.household_id),
+                "reachy-mini",
+                f"fixture-{device}",
+                b"p" * 32,
+                "reachy-signing-test-v1",
+                now,
+            ),
+        )
+        tx.exec_driver_sql(
+            "INSERT INTO sessions "
+            "(id,household_id,device_id,state,speaker_subject_id,opened_at,"
+            "last_activity_at,closed_at) VALUES (?,?,?,?,?,?,?,NULL)",
+            (
+                str(session),
+                str(case.household_id),
+                str(device),
+                "active",
+                str(case.owner_subject_id),
+                now,
+                now,
+            ),
+        )
+
+    await lockout_support._canonical_sql(case.factory, seed, commit=True)
+    return SimpleNamespace(
+        runtime=case.evidence,
+        factory=case.factory,
+        keys=case.keys,
+        clock=case.clock,
+        household=case.household_id,
+        actor=case.owner_subject_id,
+        session=session,
+    )
+
+
+async def _accepted_action_attach(harness, draft, context):
+    async with owner_original(harness.factory) as uow:
+        receipt = await harness.runtime.local_action_sources.issue_in_uow(
+            uow, context, origin="local"
+        )
+        await uow.commit()
+    outcome = uow.transaction_outcome
+    assert outcome is not None and outcome.state == "committed"
+    assert outcome.exit_complete and uow.terminal_release_complete
+    harness.runtime.action_provenance.attach_local(
+        draft, context, source_receipt_id=receipt, origin="local"
+    )
+    return receipt
+
+
+async def _accepted_action_sealed(harness, namespace, request_id):
+    repo = ApprovalEvidenceRepository(commitments=_signer())
+    async with owner_original(harness.factory) as uow:
+        data = await repo.load_request_data_in_uow(
+            uow, ApprovalRequestKey(namespace, request_id, 1)
+        )
+        await uow.rollback()
+    outcome = uow.transaction_outcome
+    assert outcome is not None and outcome.state == "rolled_back"
+    assert outcome.exit_complete and uow.terminal_release_complete
+    assert data is not None
+    return data
+
+
 def _open(data):
     payload, key_id, mac = data
     return _signer().open_request(
@@ -243,43 +353,50 @@
 
 
 @pytest.mark.asyncio
+@pytest.mark.parametrize("lockout_case", ["action_evidence"], indirect=True)
 @pytest.mark.parametrize(
     "kind", ("memory.approve", "identity_enrollment", "budget", "provider", "sensitive_change")
 )
 async def test_real_production_five_kinds_capture_selected_rule_and_scope(
-    production, kind, monkeypatch
+    lockout_case: SimpleNamespace, kind, monkeypatch
 ):
-    target = uuid4()
-    context = _context_for(production, actorless=kind == "sensitive_change")
-    draft = _action(production, kind, target=target)
-    selected = ActionRegistry.default().get(draft.action_name)
-    calls = []
-    original = ActionRegistry.get
+    case = lockout_case
 
-    def counted(self, name):
-        calls.append(name)
-        return original(self, name)
+    async def exercise():
+        production = await _accepted_action_production(case)
+        target = uuid4()
+        context = _context_for(production, actorless=kind == "sensitive_change")
+        draft = _action(production, kind, target=target)
+        selected = ActionRegistry.default().get(draft.action_name)
+        calls = []
+        original = ActionRegistry.get
 
-    await _attach(production, draft, context)
-    monkeypatch.setattr(ActionRegistry, "get", counted)
-    staged = await production.runtime.action_proposals.stage(draft, context)
-    assert calls == [draft.action_name]
-    value = _open(await _sealed(production, "action", draft.proposal_id))
-    assert value.kind == ("memory" if kind.startswith("memory.") else kind)
-    assert value.policy_digest == approval_rule_digest(selected)
-    assert value.risk == selected.risk.value
-    assert value.required_assurance.value == staged.validated.required_assurance
-    assert value.actor_subject_id == context.actor_subject_id
-    assert value.actor_authority_generation == (None if context.actor_subject_id is None else 7)
-    assert value.target_subject_id == (
-        target if kind in {"memory.approve", "identity_enrollment"} else None
-    )
-    assert value.resource_id == draft.resource_id
-    assert value.created_at == staged.created_at and value.expires_at == draft.expires_at
-    assert value.sensitivity == "unavailable" and value.storage_impact == "unavailable"
-    assert value.memory_target_version is None and value.memory_source_sensitivity is None
+        def counted(self, name):
+            calls.append(name)
+            return original(self, name)
 
+        await _accepted_action_attach(production, draft, context)
+        monkeypatch.setattr(ActionRegistry, "get", counted)
+        staged = await production.runtime.action_proposals.stage(draft, context)
+        assert calls == [draft.action_name]
+        value = _open(await _accepted_action_sealed(production, "action", draft.proposal_id))
+        assert value.kind == ("memory" if kind.startswith("memory.") else kind)
+        assert value.policy_digest == approval_rule_digest(selected)
+        assert value.risk == selected.risk.value
+        assert value.required_assurance.value == staged.validated.required_assurance
+        assert value.actor_subject_id == context.actor_subject_id
+        assert value.actor_authority_generation == (None if context.actor_subject_id is None else 7)
+        assert value.target_subject_id == (
+            target if kind in {"memory.approve", "identity_enrollment"} else None
+        )
+        assert value.resource_id == draft.resource_id
+        assert value.created_at == staged.created_at and value.expires_at == draft.expires_at
+        assert value.sensitivity == "unavailable" and value.storage_impact == "unavailable"
+        assert value.memory_target_version is None and value.memory_source_sensitivity is None
 
+    await lockout_support._canonical_await(case.factory, exercise())
+
+
 @pytest.mark.asyncio
 @pytest.mark.parametrize("operation", ("create", "replace", "delete"))
 async def test_real_underlying_memory_records_exact_facts_and_full_draft(production, operation):
@@ -360,19 +477,28 @@
 
 
 @pytest.mark.asyncio
+@pytest.mark.parametrize("lockout_case", ["action_evidence"], indirect=True)
 @pytest.mark.parametrize(
     "action", ("memory.approve", "memory.edit_approve", "memory.reject", "memory.expire")
 )
-async def test_actual_reference_actions_capture_exact_original_key(production, action):
-    context = _context_for(production)
-    draft = _action(production, action)
-    await _attach(production, draft, context)
-    await production.runtime.action_proposals.stage(draft, context)
-    value = _open(await _sealed(production, "action", draft.proposal_id))
-    assert value.memory_request == ApprovalRequestKey("memory", draft.proposal_id_ref, 1)
-    assert value.memory_link_kind == "reference" and value.memory_draft_commitment is None
+async def test_actual_reference_actions_capture_exact_original_key(
+    lockout_case: SimpleNamespace, action
+):
+    case = lockout_case
 
+    async def exercise():
+        production = await _accepted_action_production(case)
+        context = _context_for(production)
+        draft = _action(production, action)
+        await _accepted_action_attach(production, draft, context)
+        await production.runtime.action_proposals.stage(draft, context)
+        value = _open(await _accepted_action_sealed(production, "action", draft.proposal_id))
+        assert value.memory_request == ApprovalRequestKey("memory", draft.proposal_id_ref, 1)
+        assert value.memory_link_kind == "reference" and value.memory_draft_commitment is None
 
+    await lockout_support._canonical_await(case.factory, exercise())
+
+
 @pytest.mark.asyncio
 async def test_intended_stage_and_independent_underlying_writer_agree(production):
     context = _context_for(production)
@@ -545,28 +671,38 @@
 
 
 @pytest.mark.asyncio
+@pytest.mark.parametrize("lockout_case", ["action_evidence"], indirect=True)
 async def test_actual_action_staging_preserves_sql_authority_generation_above_jcs_count_range(
-    production,
+    lockout_case: SimpleNamespace,
 ):
-    generation = 2**53
-    with production.engine.begin() as tx:
-        tx.exec_driver_sql(
-            "UPDATE subjects SET authority_generation=? WHERE id=?",
-            (generation, str(production.actor)),
-        )
-    context = _context_for(production)
-    draft = _action(production, "budget")
-    await _attach(production, draft, context)
-    staged = await production.runtime.action_proposals.stage(draft, context)
-    assert staged.subject_authority_generation == generation
-    sealed = await _sealed(production, "action", draft.proposal_id)
-    evidence = _open(sealed)
-    assert evidence.actor_authority_generation == generation
-    assert json.loads(sealed[0])["payload"]["actor_authority_generation"] == str(generation)
-    await production.runtime.action_proposals.stage(draft, context)
-    assert await _sealed(production, "action", draft.proposal_id) == sealed
+    case = lockout_case
 
+    async def exercise():
+        production = await _accepted_action_production(case)
+        generation = 2**53
 
+        def update_generation(tx):
+            tx.exec_driver_sql(
+                "UPDATE subjects SET authority_generation=? WHERE id=?",
+                (generation, str(production.actor)),
+            )
+
+        await lockout_support._canonical_sql(production.factory, update_generation, commit=True)
+        context = _context_for(production)
+        draft = _action(production, "budget")
+        await _accepted_action_attach(production, draft, context)
+        staged = await production.runtime.action_proposals.stage(draft, context)
+        assert staged.subject_authority_generation == generation
+        sealed = await _accepted_action_sealed(production, "action", draft.proposal_id)
+        evidence = _open(sealed)
+        assert evidence.actor_authority_generation == generation
+        assert json.loads(sealed[0])["payload"]["actor_authority_generation"] == str(generation)
+        await production.runtime.action_proposals.stage(draft, context)
+        assert await _accepted_action_sealed(production, "action", draft.proposal_id) == sealed
+
+    await lockout_support._canonical_await(case.factory, exercise())
+
+
 @pytest.mark.asyncio
 @pytest.mark.parametrize("namespace", ("action", "memory"))
 async def test_cancellation_after_actual_evidence_write_rolls_back_request(
@@ -621,45 +757,57 @@
 
 
 @pytest.mark.asyncio
+@pytest.mark.parametrize("lockout_case", ["action_evidence"], indirect=True)
 async def test_async_existing_request_authenticates_after_primitive_worker_transfer(
-    production, monkeypatch
+    lockout_case: SimpleNamespace, monkeypatch
 ):
-    context = _context_for(production)
-    draft = _action(production, "budget")
-    await _attach(production, draft, context)
-    await production.runtime.action_proposals.stage(draft, context)
-    calls = []
-    original = ApprovalEvidenceCommitments.open_request
+    case = lockout_case
 
-    def observed(self, value):
-        calls.append(threading.get_ident())
-        return original(self, value)
+    async def exercise():
+        production = await _accepted_action_production(case)
+        context = _context_for(production)
+        draft = _action(production, "budget")
+        await _accepted_action_attach(production, draft, context)
+        await production.runtime.action_proposals.stage(draft, context)
+        calls = []
+        original = ApprovalEvidenceCommitments.open_request
 
-    monkeypatch.setattr(ApprovalEvidenceCommitments, "open_request", observed)
-    async with production.factory() as uow:
-        runs = []
-        run_sync = uow.run_sync
+        def observed(self, value):
+            calls.append(threading.get_ident())
+            return original(self, value)
 
-        async def transfer(operation):
-            data = await run_sync(operation)
-            assert type(data) is tuple and type(data[0]) is dict
-            assert all(type(value) in (str, int, bytes, type(None)) for value in data[0].values())
-            assert type(data[1]) is tuple
-            runs.append(data)
-            return data
+        monkeypatch.setattr(ApprovalEvidenceCommitments, "open_request", observed)
+        async with owner_original(production.factory) as uow:
+            runs = []
+            run_sync = uow.run_sync
 
-        monkeypatch.setattr(uow, "run_sync", transfer)
-        repository = production.runtime.action_proposals._approval_evidence
-        result = await repository.require_existing_request_in_uow(
-            uow,
-            key=ApprovalRequestKey("action", draft.proposal_id, 1),
-            household_id=production.household,
-        )
-        assert result.key.request_id == draft.proposal_id
-        assert len(runs) == 1 and calls == [threading.get_ident()]
-        await uow.rollback()
+            async def transfer(operation):
+                data = await run_sync(operation)
+                assert type(data) is tuple and type(data[0]) is dict
+                assert all(
+                    type(value) in (str, int, bytes, type(None)) for value in data[0].values()
+                )
+                assert type(data[1]) is tuple
+                runs.append(data)
+                return data
 
+            monkeypatch.setattr(uow, "run_sync", transfer)
+            repository = production.runtime.action_proposals._approval_evidence
+            result = await repository.require_existing_request_in_uow(
+                uow,
+                key=ApprovalRequestKey("action", draft.proposal_id, 1),
+                household_id=production.household,
+            )
+            assert result.key.request_id == draft.proposal_id
+            assert len(runs) == 1 and calls == [threading.get_ident()]
+            await uow.rollback()
+        outcome = uow.transaction_outcome
+        assert outcome is not None and outcome.state == "rolled_back"
+        assert outcome.exit_complete and uow.terminal_release_complete
 
+    await lockout_support._canonical_await(case.factory, exercise())
+
+
 @pytest.mark.asyncio
 async def test_actual_child_authority_insert_rolls_back_with_failed_evidence(child_runtime):
     output, output_context = await _actual_provider_output(child_runtime)
@@ -689,109 +837,155 @@
 
 
 @pytest.mark.asyncio
-async def test_actual_child_decision_shape_retains_existing_passkey_floor(production):
-    context = _context_for(production)
-    draft = _action(production, "memory.approve")
-    evidence = ChildMemoryDecisionEvidence(
-        original_kind="preference",
-        subject_authority_generation=1,
-        guardian_id=production.actor,
-        guardian_generation=1,
-        child_consent_receipt_id=uuid4(),
-        proposal_authority_commitment=_commitment(),
-        result_memory_id=uuid4(),
-        target_valid_until=None,
-    )
-    draft = MemoryActionDraft.model_validate(
-        draft.model_dump(mode="python") | {"child_decision_evidence": evidence}
-    )
-    await _attach(production, draft, context)
-    await production.runtime.action_proposals.stage(draft, context)
-    value = _open(await _sealed(production, "action", draft.proposal_id))
-    assert value.required_assurance is AssuranceLevel.PASSKEY_VERIFIED
-    assert value.policy_digest == approval_rule_digest(
-        ActionRegistry.default().get("memory.approve")
-    )
-    # This checks the existing typed-draft floor, not current guardian decision authority.
+@pytest.mark.parametrize("lockout_case", ["action_evidence"], indirect=True)
+async def test_actual_child_decision_shape_retains_existing_passkey_floor(lockout_case):
+    case = lockout_case
 
+    async def exercise():
+        production = await _accepted_action_production(case)
+        context = _context_for(production)
+        draft = _action(production, "memory.approve")
+        evidence = ChildMemoryDecisionEvidence(
+            original_kind="preference",
+            subject_authority_generation=1,
+            guardian_id=production.actor,
+            guardian_generation=1,
+            child_consent_receipt_id=uuid4(),
+            proposal_authority_commitment=_commitment(),
+            result_memory_id=uuid4(),
+            target_valid_until=None,
+        )
+        draft = MemoryActionDraft.model_validate(
+            draft.model_dump(mode="python") | {"child_decision_evidence": evidence}
+        )
+        await _accepted_action_attach(production, draft, context)
+        await production.runtime.action_proposals.stage(draft, context)
+        value = _open(await _accepted_action_sealed(production, "action", draft.proposal_id))
+        assert value.required_assurance is AssuranceLevel.PASSKEY_VERIFIED
+        assert value.policy_digest == approval_rule_digest(
+            ActionRegistry.default().get("memory.approve")
+        )
+        # This checks the existing typed-draft floor, not current guardian decision authority.
 
+    await lockout_support._canonical_await(case.factory, exercise())
+
+
 @pytest.mark.asyncio
-async def test_repository_rejects_subclassed_request_keys_before_lookup(production):
-    class DerivedKey(ApprovalRequestKey):
-        pass
+@pytest.mark.parametrize("lockout_case", ["action_evidence"], indirect=True)
+async def test_repository_rejects_subclassed_request_keys_before_lookup(lockout_case):
+    case = lockout_case
 
-    repository = ApprovalEvidenceRepository(commitments=_signer())
-    async with production.factory() as uow:
-        with pytest.raises((TypeError, ValueError)):
-            await repository.load_request_data_in_uow(uow, DerivedKey("action", uuid4(), 1))
-        await uow.rollback()
+    async def exercise():
+        production = await _accepted_action_production(case)
 
+        class DerivedKey(ApprovalRequestKey):
+            pass
 
+        repository = ApprovalEvidenceRepository(commitments=_signer())
+        async with owner_original(production.factory) as uow:
+            with pytest.raises((TypeError, ValueError)):
+                await repository.load_request_data_in_uow(uow, DerivedKey("action", uuid4(), 1))
+            await uow.rollback()
+
+    await lockout_support._canonical_await(case.factory, exercise())
+
+
 @pytest.mark.asyncio
-async def test_intended_memory_scope_mismatch_rolls_back_action_source(production):
-    context = _context_for(production)
-    nested = _memory(production, context)
-    nested = MemoryProposalDraft.model_validate(
-        nested.model_dump(mode="python") | {"household_id": uuid4()}
-    )
-    draft = _action(production, "memory.propose", nested=nested)
-    await _attach(production, draft, context)
-    with pytest.raises(ValueError, match="memory intention scope mismatch"):
-        await production.runtime.action_proposals.stage(draft, context)
-    with production.engine.connect() as tx:
-        assert tx.exec_driver_sql("SELECT COUNT(*) FROM action_proposals").scalar_one() == 0
-        assert (
-            tx.exec_driver_sql("SELECT COUNT(*) FROM action_approval_request_evidence").scalar_one()
-            == 0
+@pytest.mark.parametrize("lockout_case", ["action_evidence"], indirect=True)
+async def test_intended_memory_scope_mismatch_rolls_back_action_source(lockout_case):
+    case = lockout_case
+
+    async def exercise():
+        production = await _accepted_action_production(case)
+        context = _context_for(production)
+        nested = _memory(production, context)
+        nested = MemoryProposalDraft.model_validate(
+            nested.model_dump(mode="python") | {"household_id": uuid4()}
         )
+        draft = _action(production, "memory.propose", nested=nested)
+        await _accepted_action_attach(production, draft, context)
+        with pytest.raises(ValueError, match="memory intention scope mismatch"):
+            await production.runtime.action_proposals.stage(draft, context)
 
+        def assert_rolled_back(tx):
+            assert tx.exec_driver_sql("SELECT COUNT(*) FROM action_proposals").scalar_one() == 0
+            assert (
+                tx.exec_driver_sql(
+                    "SELECT COUNT(*) FROM action_approval_request_evidence"
+                ).scalar_one()
+                == 0
+            )
 
+        await lockout_support._canonical_sql(production.factory, assert_rolled_back)
+
+    await lockout_support._canonical_await(case.factory, exercise())
+
+
 @pytest.mark.asyncio
+@pytest.mark.parametrize("lockout_case", ["action_evidence"], indirect=True)
 @pytest.mark.parametrize("change", ("reference", "version", "generation"))
-async def test_actual_action_retry_retains_original_link_and_actor_generation(production, change):
-    context = _context_for(production)
-    draft = _action(production, "memory.approve")
-    receipt = await _attach(production, draft, context)
-    await production.runtime.action_proposals.stage(draft, context)
-    original = await _sealed(production, "action", draft.proposal_id)
-    data = draft.model_dump(mode="python")
-    if change == "reference":
-        reference = uuid4()
-        data.update(proposal_id_ref=reference, resource_id=reference)
-    elif change == "version":
-        data["expected_version"] = 2
-    else:
-        with production.engine.begin() as tx:
-            tx.exec_driver_sql(
-                "UPDATE subjects SET authority_generation=authority_generation+1 WHERE id=?",
-                (str(production.actor),),
+async def test_actual_action_retry_retains_original_link_and_actor_generation(lockout_case, change):
+    case = lockout_case
+
+    async def exercise():
+        production = await _accepted_action_production(case)
+        context = _context_for(production)
+        draft = _action(production, "memory.approve")
+        receipt = await _accepted_action_attach(production, draft, context)
+        await production.runtime.action_proposals.stage(draft, context)
+        original = await _accepted_action_sealed(production, "action", draft.proposal_id)
+        data = draft.model_dump(mode="python")
+        if change == "reference":
+            reference = uuid4()
+            data.update(proposal_id_ref=reference, resource_id=reference)
+        elif change == "version":
+            data["expected_version"] = 2
+        else:
+
+            def advance_generation(tx):
+                tx.exec_driver_sql(
+                    "UPDATE subjects SET authority_generation=authority_generation+1 WHERE id=?",
+                    (str(production.actor),),
+                )
+
+            await lockout_support._canonical_sql(
+                production.factory, advance_generation, commit=True
             )
-    changed = MemoryActionDraft.model_validate(data)
-    production.runtime.action_provenance.attach_local(
-        changed, context, source_receipt_id=receipt, origin="local"
-    )
-    with pytest.raises((PermissionError, ValueError, IntegrityError)):
-        await production.runtime.action_proposals.stage(changed, context)
-    assert await _sealed(production, "action", draft.proposal_id) == original
+        changed = MemoryActionDraft.model_validate(data)
+        production.runtime.action_provenance.attach_local(
+            changed, context, source_receipt_id=receipt, origin="local"
+        )
+        with pytest.raises((PermissionError, ValueError, IntegrityError)):
+            await production.runtime.action_proposals.stage(changed, context)
+        assert await _accepted_action_sealed(production, "action", draft.proposal_id) == original
 
+    await lockout_support._canonical_await(case.factory, exercise())
 
+
 @pytest.mark.asyncio
-async def test_identical_repository_retry_and_conflicting_signed_value(production):
-    context = _context_for(production)
-    draft = _action(production, "budget")
-    await _attach(production, draft, context)
-    await production.runtime.action_proposals.stage(draft, context)
-    original = await _sealed(production, "action", draft.proposal_id)
-    value = _open(original)
-    repo = ApprovalEvidenceRepository(commitments=_signer())
-    async with production.factory() as uow:
-        await repo.put_request_in_uow(uow, value)
-        with pytest.raises(ValueError, match="invalid approval request storage"):
-            await repo.put_request_in_uow(uow, replace(value, sensitivity="high"))
-        await uow.rollback()
-    assert await _sealed(production, "action", draft.proposal_id) == original
+@pytest.mark.parametrize("lockout_case", ["action_evidence"], indirect=True)
+async def test_identical_repository_retry_and_conflicting_signed_value(lockout_case):
+    case = lockout_case
 
+    async def exercise():
+        production = await _accepted_action_production(case)
+        context = _context_for(production)
+        draft = _action(production, "budget")
+        await _accepted_action_attach(production, draft, context)
+        await production.runtime.action_proposals.stage(draft, context)
+        original = await _accepted_action_sealed(production, "action", draft.proposal_id)
+        value = _open(original)
+        repo = ApprovalEvidenceRepository(commitments=_signer())
+        async with owner_original(production.factory) as uow:
+            await repo.put_request_in_uow(uow, value)
+            with pytest.raises(ValueError, match="invalid approval request storage"):
+                await repo.put_request_in_uow(uow, replace(value, sensitivity="high"))
+            await uow.rollback()
+        assert await _accepted_action_sealed(production, "action", draft.proposal_id) == original
 
+    await lockout_support._canonical_await(case.factory, exercise())
+
+
 @pytest.mark.asyncio
 async def test_actual_action_stage_persists_request_evidence(head_sqlcipher_engine):
     engine = head_sqlcipher_engine
```

## Mechanical formatting delta after all18

```diff
--- /private/tmp/tuntun-action-only.yrBXAQ/before-format.py	2026-09-25 02:39:04
+++ tests/integration/storage/test_owner_approval_evidence_producers.py	2026-09-25 02:38:58
@@ -246,15 +246,21 @@
             "WHERE household_id=? AND subject_id=?",
             (str(case.household_id), str(case.owner_subject_id)),
         )
-        assert tx.exec_driver_sql(
-            "SELECT authority_generation FROM subjects WHERE id=? AND household_id=?",
-            (str(case.owner_subject_id), str(case.household_id)),
-        ).scalar_one() == 7
-        assert tx.exec_driver_sql(
-            "SELECT owner_generation FROM current_owner_authority "
-            "WHERE household_id=? AND subject_id=?",
-            (str(case.household_id), str(case.owner_subject_id)),
-        ).scalar_one() == 7
+        assert (
+            tx.exec_driver_sql(
+                "SELECT authority_generation FROM subjects WHERE id=? AND household_id=?",
+                (str(case.owner_subject_id), str(case.household_id)),
+            ).scalar_one()
+            == 7
+        )
+        assert (
+            tx.exec_driver_sql(
+                "SELECT owner_generation FROM current_owner_authority "
+                "WHERE household_id=? AND subject_id=?",
+                (str(case.household_id), str(case.owner_subject_id)),
+            ).scalar_one()
+            == 7
+        )
         tx.exec_driver_sql(
             "INSERT INTO devices "
             "(id,household_id,kind,certificate_fingerprint,signing_public_key,"
@@ -325,6 +331,7 @@
     assert data is not None
     return data
 
+
 def _open(data):
     payload, key_id, mac = data
     return _signer().open_request(
@@ -777,7 +784,9 @@
             async def transfer(operation):
                 data = await run_sync(operation)
                 assert type(data) is tuple and type(data[0]) is dict
-                assert all(type(value) in (str, int, bytes, type(None)) for value in data[0].values())
+                assert all(
+                    type(value) in (str, int, bytes, type(None)) for value in data[0].values()
+                )
                 assert type(data[1]) is tuple
                 runs.append(data)
                 return data
@@ -901,8 +910,9 @@
         def assert_rolled_back(tx):
             assert tx.exec_driver_sql("SELECT COUNT(*) FROM action_proposals").scalar_one() == 0
             assert (
-                tx.exec_driver_sql("SELECT COUNT(*) FROM action_approval_request_evidence")
-                .scalar_one()
+                tx.exec_driver_sql(
+                    "SELECT COUNT(*) FROM action_approval_request_evidence"
+                ).scalar_one()
                 == 0
             )
 
@@ -938,7 +948,9 @@
                     (str(production.actor),),
                 )
 
-            await lockout_support._canonical_sql(production.factory, advance_generation, commit=True)
+            await lockout_support._canonical_sql(
+                production.factory, advance_generation, commit=True
+            )
         changed = MemoryActionDraft.model_validate(data)
         production.runtime.action_provenance.attach_local(
             changed, context, source_receipt_id=receipt, origin="local"
```

