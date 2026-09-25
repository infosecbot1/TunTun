# Action-only first four — complete accepted-custody proposal

> ROOT alone edits Python and runs any Python/import/test/static/native operation. This is a bounded source/Markdown proposal; no source application or execution performed by this author.

**Goal:** migrate only the first four rank-one definitions in `post-guest-next-frontier.md`: five kinds (5), reference actions (4), large SQL generation (1), primitive worker transfer (1). Exactly four definitions/11 original cases.

**Architecture:** select existing `lockout_case[action_evidence]`; call ROOT's async `_accepted_action_production(case)` inside the single tracked exercise. Keep real `case.evidence` action services, signer/source validation and original draft/context helpers. Use explicit owned originals for source attachment and sealed reads, canonical committed SQL for the one large-generation update, and one owned original around the actual primitive-transfer observation. No memory runtime, family scope, native owner, new factory/engine, close/reopen or qualified grant is introduced.

## Exact dependencies and shared helper contract

Target: `tests/integration/storage/test_owner_approval_evidence_producers.py`. `SimpleNamespace`, threading/json, existing signer/repository/domain types and all original draft helpers are already imported. Add the following imports and fixture plugin once, coordinated with ROOT's other five proposals:

```python
from tests.fixtures.owner_lockout_custody import owner_original
from tests.owner_lockout_support import _canonical_await, _canonical_sql

pytest_plugins = ("tests.owner_lockout_support",)
```

ROOT supplies `_accepted_action_production(case)` as agreed. It must select `case.phase == "action_evidence"`, retain exact `case.factory`, `case.evidence`, keys and clock, use the existing accepted household/current owner, preserve actor generation 7 and matching owner pointer, and seed the original synthetic device/active session through canonical committed SQL. Its returned namespace exposes `runtime`, `factory`, `keys`, `clock`, `household`, `actor`, `session`. No `.engine` is required. Call it **inside** each exercise, before provenance attachment or monkeypatch observation, not through an additional tracked worker.

Keep legacy `production`, `_attach`, `_sealed`, `_signer`, `_open`, `_context_for`, `_action`, `_memory` and every neighboring test unchanged. `_signer` constructs the actual `ApprovalEvidenceCommitments` over the same deterministic `task1_test_identity_keys().action_parameters` used by the accepted fixture. It is the original independent verification path, not a fake success object. The staging writer remains the actual composed service with its actual factory-bound repository and source validator.

## Complete accepted-only helpers

Insert these two new module-level helpers immediately after existing `_sealed` and before `_open`. Their existing counterparts remain for legacy consumers. ROOT agreed these exact names for reuse by the other five action-only definitions.

```python
async def _accepted_action_attach(harness, draft, context):
    async with owner_original(harness.factory) as uow:
        receipt = await harness.runtime.local_action_sources.issue_in_uow(
            uow, context, origin="local"
        )
        await uow.commit()
    outcome = uow.transaction_outcome
    assert outcome is not None and outcome.state == "committed"
    assert outcome.exit_complete and uow.terminal_release_complete
    harness.runtime.action_provenance.attach_local(
        draft, context, source_receipt_id=receipt, origin="local"
    )
    return receipt


async def _accepted_action_sealed(harness, namespace, request_id):
    repo = ApprovalEvidenceRepository(commitments=_signer())
    async with owner_original(harness.factory) as uow:
        data = await repo.load_request_data_in_uow(
            uow, ApprovalRequestKey(namespace, request_id, 1)
        )
        await uow.rollback()
    outcome = uow.transaction_outcome
    assert outcome is not None and outcome.state == "rolled_back"
    assert outcome.exit_complete and uow.terminal_release_complete
    assert data is not None
    return data
```

The repository returns the original exact sealed tuple `(bytes, str, str)`; no Row escapes. Attachment still commits the real audit-backed local source before attaching its real receipt to draft provenance. No source receipt, signature, grant or successful validation is manufactured.

## Complete replacement 1 — all five kinds

Replace only this complete decorated definition, ending before the next top-level decorator/definition:

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["action_evidence"], indirect=True)
@pytest.mark.parametrize(
    "kind", ("memory.approve", "identity_enrollment", "budget", "provider", "sensitive_change")
)
async def test_real_production_five_kinds_capture_selected_rule_and_scope(
    lockout_case: SimpleNamespace, kind, monkeypatch
):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_production(case)
        target = uuid4()
        context = _context_for(production, actorless=kind == "sensitive_change")
        draft = _action(production, kind, target=target)
        selected = ActionRegistry.default().get(draft.action_name)
        calls = []
        original = ActionRegistry.get

        def counted(self, name):
            calls.append(name)
            return original(self, name)

        await _accepted_action_attach(production, draft, context)
        monkeypatch.setattr(ActionRegistry, "get", counted)
        staged = await production.runtime.action_proposals.stage(draft, context)
        assert calls == [draft.action_name]
        value = _open(await _accepted_action_sealed(production, "action", draft.proposal_id))
        assert value.kind == ("memory" if kind.startswith("memory.") else kind)
        assert value.policy_digest == approval_rule_digest(selected)
        assert value.risk == selected.risk.value
        assert value.required_assurance.value == staged.validated.required_assurance
        assert value.actor_subject_id == context.actor_subject_id
        assert value.actor_authority_generation == (None if context.actor_subject_id is None else 7)
        assert value.target_subject_id == (
            target if kind in {"memory.approve", "identity_enrollment"} else None
        )
        assert value.resource_id == draft.resource_id
        assert value.created_at == staged.created_at and value.expires_at == draft.expires_at
        assert value.sensitivity == "unavailable" and value.storage_impact == "unavailable"
        assert value.memory_target_version is None and value.memory_source_sensitivity is None

    await _canonical_await(case.factory, exercise())
```

Registry observation starts only after setup/source attachment, as before. It delegates the actual registry method and retains the literal one-selection assertion; actorless sensitivity and actor generation 7 are not weakened.

## Complete replacement 2 — exact reference request keys

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["action_evidence"], indirect=True)
@pytest.mark.parametrize(
    "action", ("memory.approve", "memory.edit_approve", "memory.reject", "memory.expire")
)
async def test_actual_reference_actions_capture_exact_original_key(
    lockout_case: SimpleNamespace, action
):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_production(case)
        context = _context_for(production)
        draft = _action(production, action)
        await _accepted_action_attach(production, draft, context)
        await production.runtime.action_proposals.stage(draft, context)
        value = _open(await _accepted_action_sealed(production, "action", draft.proposal_id))
        assert value.memory_request == ApprovalRequestKey("memory", draft.proposal_id_ref, 1)
        assert value.memory_link_kind == "reference" and value.memory_draft_commitment is None

    await _canonical_await(case.factory, exercise())
```

These four reference drafts remain action staging only; no memory record or approval execution is added.

## Complete replacement 3 — SQL generation above JCS count range

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["action_evidence"], indirect=True)
async def test_actual_action_staging_preserves_sql_authority_generation_above_jcs_count_range(
    lockout_case: SimpleNamespace,
):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_production(case)
        generation = 2**53

        def update_generation(tx):
            tx.exec_driver_sql(
                "UPDATE subjects SET authority_generation=? WHERE id=?",
                (generation, str(production.actor)),
            )

        await _canonical_sql(production.factory, update_generation, commit=True)
        context = _context_for(production)
        draft = _action(production, "budget")
        await _accepted_action_attach(production, draft, context)
        staged = await production.runtime.action_proposals.stage(draft, context)
        assert staged.subject_authority_generation == generation
        sealed = await _accepted_action_sealed(production, "action", draft.proposal_id)
        evidence = _open(sealed)
        assert evidence.actor_authority_generation == generation
        assert json.loads(sealed[0])["payload"]["actor_authority_generation"] == str(generation)
        await production.runtime.action_proposals.stage(draft, context)
        assert await _accepted_action_sealed(production, "action", draft.proposal_id) == sealed

    await _canonical_await(case.factory, exercise())
```

Keep the original targeted subject-only update after shared generation-7 setup; do not rewrite this to update unrelated authority rows or change `2**53`. The callback consumes its SQL result locally and returns `None`. Exact retained sealed bytes after actual retry remain the oracle.

## Complete replacement 4 — primitive worker transfer, caller-thread authentication

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["action_evidence"], indirect=True)
async def test_async_existing_request_authenticates_after_primitive_worker_transfer(
    lockout_case: SimpleNamespace, monkeypatch
):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_production(case)
        context = _context_for(production)
        draft = _action(production, "budget")
        await _accepted_action_attach(production, draft, context)
        await production.runtime.action_proposals.stage(draft, context)
        calls = []
        original = ApprovalEvidenceCommitments.open_request

        def observed(self, value):
            calls.append(threading.get_ident())
            return original(self, value)

        monkeypatch.setattr(ApprovalEvidenceCommitments, "open_request", observed)
        async with owner_original(production.factory) as uow:
            runs = []
            run_sync = uow.run_sync

            async def transfer(operation):
                data = await run_sync(operation)
                assert type(data) is tuple and type(data[0]) is dict
                assert all(type(value) in (str, int, bytes, type(None)) for value in data[0].values())
                assert type(data[1]) is tuple
                runs.append(data)
                return data

            monkeypatch.setattr(uow, "run_sync", transfer)
            repository = production.runtime.action_proposals._approval_evidence
            result = await repository.require_existing_request_in_uow(
                uow,
                key=ApprovalRequestKey("action", draft.proposal_id, 1),
                household_id=production.household,
            )
            assert result.key.request_id == draft.proposal_id
            assert len(runs) == 1 and calls == [threading.get_ident()]
            await uow.rollback()
        outcome = uow.transaction_outcome
        assert outcome is not None and outcome.state == "rolled_back"
        assert outcome.exit_complete and uow.terminal_release_complete

    await _canonical_await(case.factory, exercise())
```

The actual repository `require_existing_request_in_uow` calls `uow.run_sync` once for `_snapshot`, then `_checked` authenticates on the awaiting caller thread. The observer delegates the actual original bound `run_sync`; the class observer delegates actual `open_request`. The existing tuple/dict/exact-primitive shape and exactly-one-transfer/caller-thread assertions are unchanged. The tracked exercise is an async task on the same event-loop thread, not an alternate native database owner. No worker-thread assertion is replaced with a mocked identity or preverified request.

## ROOT-only validation and boundaries

- [ ] Review these four complete blocks and the shared helper/view contract together with ROOT's exact `_accepted_action_production` implementation.
- [ ] Apply exactly four definitions/11 original cases and two accepted-only helpers plus coordinated imports/plugin; preserve all legacy fixtures/helpers and mixed action/memory tests. This batch removes no direct full-builder expression because the legacy shared fixture remains live.
- [ ] Run only the selected original nodes through ROOT's existing bounded accepted supervisor. There is no legacy runtime RED or new matrix authorized here.
- [ ] Preserve generation 7/actorless `None`, original request versions/reference links, `2**53` decimal-string serialization and retained bytes, plus actual primitive transfer/caller-thread checks without relaxation. Record terminal cleanup and actual exits.
- [ ] Perform source preservation/final statics/pins through ROOT. Source review does not claim actual staging or native tests pass, general action-memory composition, qualified family authority, WebAuthn, live device, installed-home or full-goal completion.
