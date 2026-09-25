# Event-storage boundary batch: design and exact proposal

Status: source-only proposal; ROOT review/application and native verification remain required. Depends on the opening-three proposal being applied unchanged. No production, helper, ownership, registry, factory, timeout, or shared-export changes.

## Bounded batch

| Original definition | Existing matrix | Cases |
| --- | --- | ---: |
| test_conflicting_first_decision_cannot_rewrite_bytes | change: grant, time, consumed_time, actor, outcome, reference | 6 |
| test_decision_survives_closure_but_new_decision_after_closure_is_denied | namespace: action, memory | 2 |
| test_decision_request_time_boundaries | namespace: action, memory; boundary: before, created, last, expires, after | 10 |
| test_direct_original_grant_can_precede_request_and_closure_can_follow_expiry | none | 1 |
| test_closure_creation_boundary | offset: -1, 0, 1 | 3 |
| Total | One indirect accepted case per existing combination | 22 |

Together with opening13: eight definitions / 35 cases. Correct source baseline is 26 definitions / 149 cases; remaining18 definitions /114 cases.

## Failure-path feasibility and preservation

Existing capabilities suffice. Reuse precisely the proposed `_accepted_event_stage`, `_accepted_event_put`, and `_accepted_event_stored`; no helper edits or additional imports. Each test gets one genuine action-memory graph from the same accepted case/factory, inside one unchanged-deadline canonical exercise.

The rejected-write boundary is significant but already supported: `_accepted_event_put(commit=True)`, like original `_put`, does not add explicit rollback in its finally. On a repository rejection, control leaves the owned original context with that actual exception. `owner_original` forwards the exception to the original `__aexit__`; AsyncUnitOfWork._finish_exit invokes sync.__exit__, whose _terminate rolls back an unfinished begun transaction and closes the native terminal. The existing custody helper preserves primary errors, retains cleanup diagnostics, verifies original release, then rethrows. Thus the original surrounding `pytest.raises(INVALID)` still encloses helper invocation and context exit; it is NOT moved into the UoW or replaced with a synthetic rejection. Successful-path assertions after the helper context are naturally skipped on exceptions, exactly as Python control flow dictates. Do not claim these assertions execute on rejected writes. Subsequent accepted reads and the final observation retain custody proof gates.

No transaction is merged: each put/read retains its own original UoW. Positive commits, retries, rejected attempts, and separate rollback reads remain in original order. No added explicit failed-write rollback, retries, cleanup adapter, fake authority, exception widening, or new lifecycle capability is proposed.

All nine original test assert statements and five syntactic pytest.raises scopes remain. The three-invalid-closure loop, eager UUID creation in the change dictionary, original decision/closure signing, byte tuple comparisons, other-request positive closure control, microsecond boundaries, pre-request direct grant time, and post-expiry closure time are unchanged. There are no raw SQL changes in this batch. Models and sealed values remain local to the canonical exercise; native repository put callbacks return None and read callbacks return detached row tuples under the already proposed helpers.

## Source pins

- tests/integration/storage/test_owner_approval_event_storage.py: 6a464e96f93cdd7d8acc11503a003f0e184f9120d835884398c207e25bac08e7
- tests/fixtures/owner_lockout_custody.py: 329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97
- apps/core/src/tuntun_core/adapters/sqlcipher/unit_of_work.py: b00ee41d8c2a8ba6f8cdd7fde7a3d1e400a38e84b6ba75f1de139c940821dec0
- apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py: 6a0fb07c17dc1297c222b8e721dae92d2bb173c622d546642bab6e29bc6e8963
- apps/core/src/tuntun_core/adapters/sqlcipher/approval_evidence.py: 6717ada64e6dd5f66886085158e9a856f2333909cec30b4cc7cbcbff9fb70cd4
- .superpowers/sdd/approval-event-storage-opening-design.md: d86cde078a6ad176cb4cfc31462d4438d5bf3a5313d61a3b7ac3d42346e06872

## Complete replacements

Use the opening proposal's imports, pytest plugin declaration, and helpers unchanged. Replace only the following five definitions:

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize(
    "change", ("grant", "time", "consumed_time", "actor", "outcome", "reference")
)
async def test_conflicting_first_decision_cannot_rewrite_bytes(lockout_case, change):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        request, sealed = await _accepted_event_stage(production, "memory")
        original = _decision(request, sealed)
        await _accepted_event_put(production, original)
        before = await _accepted_event_stored(production, request.key)
        updates = {
            "grant": {"grant_id": uuid4()},
            "time": {"reviewed_at": original.reviewed_at + timedelta(seconds=1)},
            "consumed_time": {
                "grant_consumed_at": original.grant_consumed_at - timedelta(microseconds=1)
            },
            "actor": {"actor_subject_id": uuid4()},
            "outcome": {"decision": "rejected"},
            "reference": {"decision_action_id": uuid4()},
        }[change]
        with pytest.raises(INVALID):
            await _accepted_event_put(production, replace(original, **updates))
        assert await _accepted_event_stored(production, request.key) == before

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("namespace", ("action", "memory"))
async def test_decision_survives_closure_but_new_decision_after_closure_is_denied(
    lockout_case, namespace
):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        request, sealed = await _accepted_event_stage(production, namespace)
        decision = _decision(request, sealed)
        closure = _closure(request, sealed)
        await _accepted_event_put(production, decision)
        await _accepted_event_put(production, closure, kind="closure")
        before = await _accepted_event_stored(production, request.key)
        assert {_open_row(row) for row in before} == {decision, closure}
        await _accepted_event_put(production, decision)
        for invalid in (
            replace(closure, closed_at=decision.reviewed_at - timedelta(microseconds=1)),
            replace(closure, closed_at=closure.closed_at - timedelta(microseconds=1)),
            replace(closure, request_commitment=replace(sealed.commitment, value_b64="A" * 43 + "=")),
        ):
            with pytest.raises(INVALID):
                await _accepted_event_put(production, invalid, kind="closure")
            assert await _accepted_event_stored(production, request.key) == before
        other, other_sealed = await _accepted_event_stage(production, namespace)
        await _accepted_event_put(production, _closure(other, other_sealed), kind="closure")
        before_other = await _accepted_event_stored(production, other.key)
        with pytest.raises(INVALID):
            await _accepted_event_put(production, _decision(other, other_sealed))
        assert await _accepted_event_stored(production, other.key) == before_other

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("namespace", ("action", "memory"))
@pytest.mark.parametrize("boundary", ("before", "created", "last", "expires", "after"))
async def test_decision_request_time_boundaries(lockout_case, namespace, boundary):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        request, sealed = await _accepted_event_stage(production, namespace)
        stamp = {
            "before": request.created_at - timedelta(microseconds=1),
            "created": request.created_at,
            "last": request.expires_at - timedelta(microseconds=1),
            "expires": request.expires_at,
            "after": request.expires_at + timedelta(microseconds=1),
        }[boundary]
        value = replace(_decision(request, sealed), reviewed_at=stamp, grant_consumed_at=stamp)
        if boundary in {"created", "last"}:
            await _accepted_event_put(production, value)
            assert _open_row((await _accepted_event_stored(production, request.key))[0]) == value
        else:
            with pytest.raises(INVALID):
                await _accepted_event_put(production, value)
            assert await _accepted_event_stored(production, request.key) == ()

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_direct_original_grant_can_precede_request_and_closure_can_follow_expiry(lockout_case):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        request, sealed = await _accepted_event_stage(production, "memory")
        value = replace(
            _decision(request, sealed, direct=True),
            grant_consumed_at=request.created_at - timedelta(days=1),
        )
        await _accepted_event_put(production, value)
        late = _closure(request, sealed, at=request.expires_at + timedelta(days=1))
        await _accepted_event_put(production, late, kind="closure")
        assert {_open_row(row) for row in await _accepted_event_stored(production, request.key)} == {value, late}

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("offset", (-1, 0, 1))
async def test_closure_creation_boundary(lockout_case, offset):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        request, sealed = await _accepted_event_stage(production)
        value = _closure(request, sealed, at=request.created_at + timedelta(microseconds=offset))
        if offset < 0:
            with pytest.raises(INVALID):
                await _accepted_event_put(production, value, kind="closure")
            assert await _accepted_event_stored(production, request.key) == ()
        else:
            await _accepted_event_put(production, value, kind="closure")
            assert _open_row((await _accepted_event_stored(production, request.key))[0]) == value

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
```

## Review and execution boundary

Source-text comparison only: unchanged original decorator order (after the one added indirect fixture decorator), payload construction, UUID expressions, exception scopes, asserts, helper call order, and default commit values. No Python parsing/imports, static checks, native tests, or source edits were performed. ROOT should independently check exactness and run the original 22 combinations after approval; no passing or runtime-cost claim is made.

