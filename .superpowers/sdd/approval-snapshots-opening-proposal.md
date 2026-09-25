# Exact two-case opening snapshot proposal

Markdown-only proposal; no source application, imports, static checks, collection or native execution. Scope is exactly the first two snapshot definitions, preserving their original one-case cardinality each. The independent direct-memory composition witness is untouched.

## Source pins

- `tests/integration/storage/test_owner_approval_snapshots.py`: `5a6fbbcb6c8b976d710376b1c416b910908063896c7d6b6a7b50a239ea2dc356`.
- `tests/integration/storage/test_owner_approval_evidence_producers.py`: `7b3bc4fa730e7f0313a2bb136205eafa464b3cb6a331bef3a8337064a3617b36`.
- `tests/owner_lockout_support.py`: `17f33038a19355005a14e558b9919acc3f9529a259861ff662f33c0466edeabc`.
- `tests/fixtures/owner_lockout_custody.py`: `329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97`.

## Exact import and plugin additions

In the snapshot module, add:

```python
from tests import owner_lockout_support as lockout_support
from tests.fixtures.owner_lockout_custody import (
    owner_original,
    require_owner_observation,
)
from tests.integration.storage.test_owner_approval_evidence_producers import (
    _accepted_action_attach,
    _accepted_action_memory_production,
)
```

Keep its existing `pytestmark = pytest.mark.asyncio`, and immediately after it add:

```python
pytest_plugins = ("tests.owner_lockout_support",)
```

Retain every existing import, fixture export and shared legacy helper unchanged. The plugin declaration makes the existing accepted fixture available when this module is selected alone; it defines no new fixture phase.

## Complete accepted-only helper additions

Insert after the existing `_read` helper. The stage helper preserves the original action kind, context/draft construction, real provenance issuance/attachment and public staging. Only the existing accepted attachment ownership entry point changes.

The reader keeps both native callbacks on one original. Signed selection and verification remain outside the primitive callbacks. Its actual rollback remains in finally, including read/verification failure. Return moves after owned context exit and terminal-state assertions, so no verified result escapes before actual release.

```python
async def _accepted_snapshot_stage_action(runtime, kind="sensitive_change"):
    context = _context_for(runtime)
    draft = _action(runtime, kind)
    await _accepted_action_attach(runtime, draft, context)
    await runtime.runtime.action_proposals.stage(draft, context)
    return draft



async def _accepted_snapshot_read(runtime, *, observed_at=None, verify=True):
    """Authenticate between workers, reuse one UoW, rollback even on failure."""
    observed_at = runtime.clock.now() if observed_at is None else observed_at
    async with owner_original(runtime.factory) as uow:
        try:
            first = await uow.run_sync(
                lambda tx: load_approval_evidence_data(tx, runtime.household, observed_at)
            )
            initial = approval_history_snapshot_from_data(first)
            selection = approval_history_support_selection(initial, keys=_keys())
            supports = await uow.run_sync(lambda tx: load_approval_support_data(tx, selection))
            combined = (first[0], first[1], first[2] + supports)
            snapshot = approval_history_snapshot_from_data(combined)
            verified = verify_approval_history(snapshot, keys=_keys()) if verify else snapshot
        finally:
            await uow.rollback()

    outcome = uow.transaction_outcome
    assert outcome is not None and outcome.state == "rolled_back"
    assert outcome.exit_complete and uow.terminal_release_complete
    return first, selection, supports, verified

```

The original `_stage_memory` is reused unchanged: it creates `_context_for`, calls actual `_memory`, awaits the public `runtime.memory_proposals.stage`, and returns the actual draft. It opens no factory/engine itself, so it needs no copied ownership wrapper. Similarly `_keys` and `_rows` retain their original real key selection and scalar processing.

## Exact replacements

Replace only the two original definitions at original L389 and L399 with:

```python
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_empty_household_two_stage_snapshot_is_exact_and_rollback_only(lockout_case):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        observed_at = production.clock.now()
        first, selection, supports, verified = await _accepted_snapshot_read(
            production, observed_at=observed_at
        )
        assert first == (production.household, observed_at, ())
        assert selection == (production.household, observed_at, 0, (), (), (), (), (), ())
        assert supports == ()
        assert verified.requests == ()
        assert verified.decisions == ()

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_called_action_and_memory_stage_transfer_exact_typed_scalars(lockout_case):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        action = await _accepted_snapshot_stage_action(production)
        memory = await _stage_memory(production)
        observed_at = production.clock.now()
        first, selection, supports, verified = await _accepted_snapshot_read(
            production, observed_at=observed_at
        )
        assert first[:2] == (production.household, observed_at)
        assert {name for name, _ in first[2]} == {"action", "memory", "request_evidence"}
        assert len(_rows(first, "request_evidence")) == 2
        (action_row,) = _rows(first, "action")
        (memory_row,) = _rows(first, "memory")
        assert action_row["request_id"] == action.proposal_id
        assert memory_row["request_id"] == memory.proposal_id
        assert type(action_row["request_id"]) is UUID
        assert type(memory_row["version"]) is int
        assert type(action_row["created_at"]) is datetime
        assert action_row["created_at"].utcoffset() == timedelta(0)
        assert type(action_row["parameter_commitment_hmac"]) is bytes
        assert memory_row["expected_memory_version"] is None
        assert selection[:3] == (production.household, observed_at, 2)
        assert selection[3] == (action.proposal_id,)
        assert supports == ()
        assert {request.key.request_id for request in verified.requests} == {
            action.proposal_id,
            memory.proposal_id,
        }

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)

```

## Preservation and boundary review

- Exactly 2 definitions / 2 cases. The one indirect fixture value does not introduce a matrix. Existing async module mark remains.
- Real accepted `guest_identity_services_only_inputs` is selected before composition. Existing `_accepted_action_memory_production` constructs accounting, full identity with `action_authorities_installed=True`, and full action-memory on the sole existing factory, with exact identity/scope/facade/signal assertions and its already reviewed generation-seven household/subject/device/session seed. No original is allocated before registration completes. No legacy fixture is instantiated by these two replacements.
- Each test has one tracked canonical exercise. Seed, real local action source receipt, public action/memory stage and owned reader all use that same registered factory under existing custody. No nested canonical worker, engine proxy, registry reopening, owner/lease/finalizer addition or native connection escape is proposed.
- Empty test preserves all five original assertions: exact first data tuple, exact zero selection tuple, empty supports, empty verified requests and empty verified decisions. Seeded household/session metadata does not fabricate approval rows.
- Mixed test preserves all 15 original assert statements, including two signed request-evidence rows, exact UUID/int/datetime/UTC/bytes/None types, original selection cardinality/id tuple, no support rows, and the exact set of verified request IDs. It stages the original default `sensitive_change` action, followed by original create-memory draft. No different action, authority, provenance or asserted baseline is substituted.
- `load_approval_evidence_data` and `load_approval_support_data` still run exactly once each in this reader, in order, through actual `uow.run_sync`. Between them, actual `approval_history_snapshot_from_data` and `approval_history_support_selection` authenticate source evidence using the original deterministic signing material. The second snapshot and actual `verify_approval_history` remain unchanged, including the optional `verify=False` helper behavior.
- The callbacks return the production typed scalar data only. Native Rows/Results/connection/original objects do not cross the callback boundary. The composed graph and converted snapshot remain on the async exercise; the test returns no runtime handle to a second worker.
- Original read finally rollback remains unconditional. Added outcome asserts prove `rolled_back`, actual exit completion and terminal release on successful return. `owner_original` retains its existing same-owner cleanup and diagnostics on failure; the proposal does not modify that policy. The canonical wrapper settles the worker, then explicit `require_owner_observation` checks native/path/connection terminal state.
- Clock adaptation is the already reviewed accepted helper's case clock. These two originals use runtime clock/relative expiry exclusively, with no fixed Sep4 assertion. No clock is rewound or replaced after composition. There is no child clock, signed orphan receipt window, FK disabling, real consumed grant, enrolled family or provider-dispatch claim in this batch.
- All other 19 snapshot definitions / 29 source cases continue using untouched legacy production/helpers. No changes to external direct-memory, event-storage, revocation, views, HTTP or passkey tests are proposed.

No larger authority or custody boundary was found in these two original cases. ROOT still needs exact review, its authorized static checks and the two actual native results before claiming application or acceptance.
