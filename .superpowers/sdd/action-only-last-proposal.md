# Action-only last five definitions — implementation proposal

> ROOT owns Python application and runtime verification. This artifact is source-only; it authorizes no new native lifetime, factory, cleanup route, or production change.

**Goal:** Migrate exactly five definitions / seven cases in `tests/integration/storage/test_owner_approval_evidence_producers.py` to the existing accepted `action_evidence` fixture, preserving their original assertions and real signed paths.

**Architecture:** Each definition has one tracked exercise. ROOT's accepted-only view and source/evidence helpers use the same accepted factory; direct repository operations use `owner_original`, and SQL callbacks return only `None` after scalar assertions/writes. Actual `action_proposals.stage` still owns its existing commit/implicit exception rollback behavior.

## Exact dependencies and scope

ROOT supplies these accepted-only helpers without altering the legacy `production`, `_attach`, or `_sealed` helpers:

- `async _accepted_action_production(case)`: called **inside** the sole tracked exercise. Returns the supplied view with `runtime is case.evidence`, exact `factory`, `keys`, `clock`, `household`, `actor`, and `session`; preserves the original generation-7 subject/current-owner pointer plus synthetic device/active-session inputs. It must not itself invoke `_canonical_await`.
- `async _accepted_action_attach(harness, draft, context)`: actual `local_action_sources.issue_in_uow` in an owned original, explicit commit, then actual `action_provenance.attach_local`; returns the genuine source receipt ID. No substitute provenance or allow collaborator.
- `async _accepted_action_sealed(harness, namespace, request_id)`: actual approval-evidence repository load through an owned original, explicit rollback, original non-null assertion, returns the sealed primitive `(bytes, str, str)` tuple. These accepted helpers preserve terminal outcome checks supplied by the first-four proposal.

The five replacements retain existing module symbols: `pytest`, `uuid4`, `replace`, `IntegrityError`, `ChildMemoryDecisionEvidence`, `MemoryActionDraft`, `MemoryProposalDraft`, `AssuranceLevel`, `ApprovalRequestKey`, `ApprovalEvidenceRepository`, `approval_rule_digest`, `ActionRegistry`, `_context_for`, `_action`, `_memory`, `_commitment`, `_signer`, and `_open`. The existing signer and accepted fixture both use `task1_test_identity_keys()`; `_open` remains the original actual signature verifier.

ROOT's import/plugin delta must expose:

```python
from tests.fixtures.owner_lockout_custody import owner_original
from tests.owner_lockout_support import _canonical_await, _canonical_sql

pytest_plugins = ("tests.owner_lockout_support",)
```

Merge these into existing imports/plugin declarations rather than replacing unrelated declarations. The fixture-selection marker is local to each definition below; there is no module-wide switch. Replace only complete decorated definitions, ending at the next top-level declaration. All other test bodies, shared helpers, imports needed by legacy callers, and mixed action/memory parameters remain unchanged.

## Replacement 1 — child decision floor (one case)

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["action_evidence"], indirect=True)
async def test_actual_child_decision_shape_retains_existing_passkey_floor(lockout_case):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_production(case)
        context = _context_for(production)
        draft = _action(production, "memory.approve")
        evidence = ChildMemoryDecisionEvidence(
            original_kind="preference",
            subject_authority_generation=1,
            guardian_id=production.actor,
            guardian_generation=1,
            child_consent_receipt_id=uuid4(),
            proposal_authority_commitment=_commitment(),
            result_memory_id=uuid4(),
            target_valid_until=None,
        )
        draft = MemoryActionDraft.model_validate(
            draft.model_dump(mode="python") | {"child_decision_evidence": evidence}
        )
        await _accepted_action_attach(production, draft, context)
        await production.runtime.action_proposals.stage(draft, context)
        value = _open(await _accepted_action_sealed(production, "action", draft.proposal_id))
        assert value.required_assurance is AssuranceLevel.PASSKEY_VERIFIED
        assert value.policy_digest == approval_rule_digest(
            ActionRegistry.default().get("memory.approve")
        )
        # This checks the existing typed-draft floor, not current guardian decision authority.

    await _canonical_await(case.factory, exercise())
```

## Replacement 2 — subclassed request key (one case)

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["action_evidence"], indirect=True)
async def test_repository_rejects_subclassed_request_keys_before_lookup(lockout_case):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_production(case)

        class DerivedKey(ApprovalRequestKey):
            pass

        repository = ApprovalEvidenceRepository(commitments=_signer())
        async with owner_original(production.factory) as uow:
            with pytest.raises((TypeError, ValueError)):
                await repository.load_request_data_in_uow(uow, DerivedKey("action", uuid4(), 1))
            await uow.rollback()

    await _canonical_await(case.factory, exercise())
```

## Replacement 3 — intended memory scope mismatch (one case)

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["action_evidence"], indirect=True)
async def test_intended_memory_scope_mismatch_rolls_back_action_source(lockout_case):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_production(case)
        context = _context_for(production)
        nested = _memory(production, context)
        nested = MemoryProposalDraft.model_validate(
            nested.model_dump(mode="python") | {"household_id": uuid4()}
        )
        draft = _action(production, "memory.propose", nested=nested)
        await _accepted_action_attach(production, draft, context)
        with pytest.raises(ValueError, match="memory intention scope mismatch"):
            await production.runtime.action_proposals.stage(draft, context)

        def assert_rolled_back(tx):
            assert tx.exec_driver_sql("SELECT COUNT(*) FROM action_proposals").scalar_one() == 0
            assert (
                tx.exec_driver_sql("SELECT COUNT(*) FROM action_approval_request_evidence")
                .scalar_one()
                == 0
            )

        await _canonical_sql(production.factory, assert_rolled_back)

    await _canonical_await(case.factory, exercise())
```

## Replacement 4 — retry substitutions (three original cases)

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["action_evidence"], indirect=True)
@pytest.mark.parametrize("change", ("reference", "version", "generation"))
async def test_actual_action_retry_retains_original_link_and_actor_generation(lockout_case, change):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_production(case)
        context = _context_for(production)
        draft = _action(production, "memory.approve")
        receipt = await _accepted_action_attach(production, draft, context)
        await production.runtime.action_proposals.stage(draft, context)
        original = await _accepted_action_sealed(production, "action", draft.proposal_id)
        data = draft.model_dump(mode="python")
        if change == "reference":
            reference = uuid4()
            data.update(proposal_id_ref=reference, resource_id=reference)
        elif change == "version":
            data["expected_version"] = 2
        else:

            def advance_generation(tx):
                tx.exec_driver_sql(
                    "UPDATE subjects SET authority_generation=authority_generation+1 WHERE id=?",
                    (str(production.actor),),
                )

            await _canonical_sql(production.factory, advance_generation, commit=True)
        changed = MemoryActionDraft.model_validate(data)
        production.runtime.action_provenance.attach_local(
            changed, context, source_receipt_id=receipt, origin="local"
        )
        with pytest.raises((PermissionError, ValueError, IntegrityError)):
            await production.runtime.action_proposals.stage(changed, context)
        assert await _accepted_action_sealed(production, "action", draft.proposal_id) == original

    await _canonical_await(case.factory, exercise())
```

## Replacement 5 — identical/conflicting signed repository retry (one case)

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["action_evidence"], indirect=True)
async def test_identical_repository_retry_and_conflicting_signed_value(lockout_case):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_production(case)
        context = _context_for(production)
        draft = _action(production, "budget")
        await _accepted_action_attach(production, draft, context)
        await production.runtime.action_proposals.stage(draft, context)
        original = await _accepted_action_sealed(production, "action", draft.proposal_id)
        value = _open(original)
        repo = ApprovalEvidenceRepository(commitments=_signer())
        async with owner_original(production.factory) as uow:
            await repo.put_request_in_uow(uow, value)
            with pytest.raises(ValueError, match="invalid approval request storage"):
                await repo.put_request_in_uow(uow, replace(value, sensitivity="high"))
            await uow.rollback()
        assert await _accepted_action_sealed(production, "action", draft.proposal_id) == original

    await _canonical_await(case.factory, exercise())
```

## Application and verification handoff

- [ ] ROOT applies only these five decorated replacements after its genuine RED checkpoint and shared accepted-only dependencies.
- [ ] ROOT independently compares all original assertions, child disclaimer, the exact three retry parameter values, and the source-receipt/first-stage/retry ordering.
- [ ] ROOT verifies the selected seven cases in its existing authorized runtime procedure; no runtime outcome is asserted here.

Source check: the scope-mismatch and changed-retry paths still call real `ActionProposalService.stage`, so exceptions still unwind that service's actual transaction rather than using a manually simulated rollback. The subclass and identical/conflicting repository tests retain their original explicit rollback. Local SQL callbacks return `None`; actual repository sealed data is a primitive tuple. No service/domain object, SQLAlchemy row, open original, engine or factory crosses the worker-result boundary. Every exercise returns `None` and has exactly one `_canonical_await` at its outer boundary.
