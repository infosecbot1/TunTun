# Corrupt event-slot batch: design and exact replacement

Source-only proposal for one definition / 36 cases. No new imports, helpers, shared exports, owner, factory, lifecycle, production behavior, or timeout changes. Reuse the applied event helpers and custody imports.

## Design and exactness

Original matrix remains namespace(action,memory) × slot(decision,closure) × damage(mac,key,purpose,noncanonical,outer_kind,inner_owner,inner_key,request_commitment,time): 2 × 2 × 9 = 36. One existing guest-services indirect case does not multiply this count.

Existing owner_original is sufficient. Construct the genuine full action-memory production graph once inside the existing canonical worker, publicly stage the original action/memory request, then preserve the actual signed bad-event construction. Keep one owned original spanning raw insertion, initial row capture, both ordered repository attempts (decision then closure), readback after each rejection, and explicit finally rollback. The original raises scope stays around only the repository operation, not setup, readback, or exit. Post-rollback empty-event control uses the existing accepted stored helper in its own rolled-back read transaction.

Do not use _accepted_event_put inside this corruption transaction: doing so would allocate another original and change both ownership and transaction semantics. Do not split into canonical SQL calls. The direct repository methods already operate on the genuine owned original and their run_sync callbacks return None.

_damaged and _insert_raw remain byte-for-byte unchanged. Inspected _damaged retains the original A×43 plus equals invalid MAC, unknown-key-v1 key, opposite-purpose real commitment, and indent=2 noncanonical JSON sealed with the genuine commitment service. Inspected _insert_raw retains the six-column INSERT and exact request ID/version/kind/payload/key/MAC ordering. All UUID generation, inner-key decision-action alignment, timestamp subtraction, outer-kind logic, signer selection and damage selection remain unchanged.

Both original assert statements remain: loop-body exact bytes after each rejected candidate, and empty event rows after rollback. One syntactic raises scope is executed twice in the unchanged loop, covering same-slot retry and other-slot rejection for every case. Native insert callback returns None; row callbacks return detached tuples. Models remain inside the canonical exercise rather than native callback return values.

## Source pins

- tests/integration/storage/test_owner_approval_event_storage.py: d2a20f544575cba011159a508661182fd05164bc164cc9ecfbed37f5113cdfbc (current source read; ROOT may concurrently migrate other definitions).
- tests/fixtures/owner_lockout_custody.py: 329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97.
- Frozen original also inspected: /private/tmp/tuntun-event-storage-opening.4EtHjf/before.py (previously pinned 6a464e96f93cdd7d8acc11503a003f0e184f9120d835884398c207e25bac08e7).

## Complete replacement

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("namespace", ("action", "memory"))
@pytest.mark.parametrize("slot", ("decision", "closure"))
@pytest.mark.parametrize(
    "damage",
    (
        "mac",
        "key",
        "purpose",
        "noncanonical",
        "outer_kind",
        "inner_owner",
        "inner_key",
        "request_commitment",
        "time",
    ),
)
async def test_corrupt_present_slot_blocks_other_slot_and_same_slot_retry(
    lockout_case, namespace, slot, damage
):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        request, sealed = await _accepted_event_stage(production, namespace)
        decision, closure = _decision(request, sealed), _closure(request, sealed)
        value = decision if slot == "decision" else closure
        if damage == "inner_owner":
            value = replace(value, household_id=uuid4())
        elif damage == "inner_key":
            altered_key = replace(value.key, request_id=uuid4())
            updates = {"key": altered_key}
            if slot == "decision" and namespace == "action":
                updates["decision_action_id"] = altered_key.request_id
            value = replace(value, **updates)
        elif damage == "request_commitment":
            value = replace(
                value, request_commitment=replace(sealed.commitment, value_b64="A" * 43 + "=")
            )
        elif damage == "time":
            stamp = request.created_at - timedelta(microseconds=1)
            value = replace(
                value,
                **(
                    {"reviewed_at": stamp, "grant_consumed_at": stamp}
                    if slot == "decision"
                    else {"closed_at": stamp}
                ),
            )
        signed = getattr(support._signer(), f"seal_{slot}")(value)
        outer = "closure" if slot == "decision" else "decision"
        if damage != "outer_kind":
            outer = slot
        if damage in {"mac", "key", "purpose", "noncanonical"}:
            signed = _damaged(signed, damage, slot)
        async with owner_original(production.factory) as uow:
            try:
                await uow.run_sync(lambda tx: _insert_raw(tx, request.key, outer, signed))
                before = await uow.run_sync(lambda tx: _rows(tx, request.key))
                for method, candidate in (("decision", decision), ("closure", closure)):
                    with pytest.raises(INVALID):
                        await getattr(_repo(), f"put_{method}_in_uow")(uow, candidate)
                    assert await uow.run_sync(lambda tx: _rows(tx, request.key)) == before
            finally:
                await uow.rollback()
        assert await _accepted_event_stored(production, request.key) == ()

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
```

## Verification boundary

Only shell/JavaScript source inspection and this Markdown edit were performed. No Python, imports, static checks, native tests, Git operations, or source edits. ROOT review and approved 36-case execution remain outstanding. This proposal makes no passing or runtime-cost claim.

