# Action-history memory acceptance — exact one-case custody proposal

Source-only proposal. Scope is exactly
`test_actual_local_memory_action_records_receipt_bound_acceptance`, one definition /
one case. No Python/import/static/native/Git/network/installed action was performed.

## Verdict and bounded reuse decision

**Feasible without new authority, lifecycle or shared support.** Reuse the existing
accepted `_accepted_owner_memory_harness` from approval views through one explicitly
reviewed test-only import. There is no import cycle: approval views does not import
action history. Both modules use the existing owner-lockout plugin. The helper
returns a harness bound to the caller's exact factory/custody; it does not finalize
or transfer ownership.

This is narrower than copying roughly 266 lines or extracting a new shared helper.
The reuse is no longer “unreviewed”: this proposal makes the import, assumptions
and sole caller explicit. Do not move or edit the accepted views helper.

The helper proves repository-facade/commit-signal registration and closed authority
binding before its first service-owned original, and the real lifecycle/public
owner graph is ready before this target's prepare/verify/execute. Genuine consent
legitimately precedes the pure owner-runtime constructor; that constructor registers
no new facade/signal or factory. No stronger ordering is invented.

## Exact file change

Modify only `tests/integration/actions/test_owner_approval_action_history.py`,
current SHA-256
`90a48efb957e95309594196fae67f8dfa59209db48ae50c0ab83f4c3a0234f41`.

### Imports and plugin

Remove these now-sole-unused imports:

```python
from tests.integration.storage.conftest import migrated_database as migrated_database
from tests.integration.storage.test_owner_memory_mutations import _owner_memory_runtime
```

Retain `_prepare` and `_verify` in their existing owner-memory-mutators import.
Add exactly:

```python
from tests import owner_lockout_support as lockout_support
from tests.fixtures.owner_lockout_custody import require_owner_observation
from tests.integration.storage.test_owner_approval_views import (
    _accepted_owner_memory_harness,
)

pytest_plugins = ("tests.owner_lockout_support",)
```

Formatter-only import merging is allowed. Keep every other import, fixture and
helper unchanged: `head_sqlcipher_engine`, `action_history`, `_events`,
`_grant_consumed`, `_event_data`, `_decision` and `_prepare_external` retain other
live callers or neighboring coverage.

### Complete target replacement

```python
@pytest.mark.asyncio
@pytest.mark.parametrize(
    "lockout_case", ["guest_identity_services_only_inputs"], indirect=True
)
async def test_actual_local_memory_action_records_receipt_bound_acceptance(lockout_case):
    case = lockout_case

    async def exercise():
        h = await _accepted_owner_memory_harness(case)
        intent, idempotency, prepared = await _prepare(h)
        grant = await _verify(h, prepared, idempotency)
        receipt = await h.owner.mutations.execute(
            h.context, intent, idempotency, grant.step_up_grant_id
        )
        rows = await lockout_support._canonical_sql(
            case.factory,
            lambda tx: _event_data(tx, receipt.proposal_id),
        )
        decision = _decision(rows)
        assert decision.cause == "accepted_action" and decision.decision == "approved"
        assert decision.decision_action_id == receipt.proposal_id
        assert decision.receipt_id == receipt.receipt_id
        assert decision.claim_id is None and decision.enrollment_id is None
        assert decision.grant_id == grant.step_up_grant_id
        consumed_at = await lockout_support._canonical_sql(
            case.factory,
            lambda tx: tx.exec_driver_sql(
                "SELECT consumed_at FROM authentication_grants WHERE id=?",
                (str(grant.step_up_grant_id),),
            ).scalar_one(),
        )
        assert decision.grant_consumed_at == parse_utc_storage(consumed_at)

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
```

The live original contains exactly these six assertion statements (two compound)
through consumed time. It contains no scripted audit controls; none are added.

## Preservation/proof matrix

| Obligation | Preserved proof |
| --- | --- |
| Sole owner | Helper requires `case.custody["factory"] is case.factory`, zero originals at entry and open registration; fixture alone closes custody. |
| Real graph | It builds accounting, full identity with exact `case.scope_authority`, action memory, lifecycle provider and public owner mutation runtime on that factory. |
| Genuine authority | Real P256 owner/passkey, admin session, WebAuthn session authority, child row and current durable-memory consent remain unchanged. |
| Provenance | Original provider route, AssistantTurn, response commitment, reviewed FK-off receipt insertion/restoration and real proposal stager remain. |
| Public path | Literal `_prepare`, `_verify` and `h.owner.mutations.execute`; no lower writer/repository substitute. |
| SQL reads | Event rows and consumed timestamp use two distinct owner-managed rollback originals, corresponding to the original independent connection reads; callbacks return only closed tuples/scalars. |
| Six oracles | Cause/decision, action ID, receipt ID, absent claim/enrollment, grant ID and exact persisted consumed time remain in order. |
| Cleanup | No local close/dispose/task clearing/timeout change; canonical exercise settles before fixture finalization, then `require_owner_observation` proves the global sticky-error/original/native-connection state remains accepted. Fixture finalization separately owns terminal factory/engine shutdown. |
| Neighbors | Every other top-level body is byte-identical; legacy action-history fixture/raw-engine helpers remain for callers. |

## Why existing primitives suffice

The imported helper is the accepted adaptation of legacy `_owner_memory_runtime`:
same real owner mutation API and same `_prepare`/`_verify`, but sole accepted
factory/custody and reviewed provider-receipt window. No new helper API, fixture
phase, engine/factory, authority, cleanup policy or production code is needed.

Do not use `lockout_case[child_memory_consumer]`: it has a local audit source,
pending child action and consumed grant but does not expose this original public
owner mutation graph/provenance.

## Independent review and ROOT-only gates

1. Read the accepted helper at `test_owner_approval_views.py:93–358`; prove its
   import acyclic, plugin-compatible, sole-factory and non-finalizing. Pin source.
2. Structural comparison: only the obsolete imports, new support/helper import,
   plugin declaration and target body may differ. All other top-level bodies stay
   exact; target retains six assertions and one case.
3. Ruff check/format the one file. Verify no `_owner_memory_runtime` or
   `migrated_database` reference remains and no other live import was removed.
4. ROOT runs exactly the target singleton first, then exactly seven cases total:
   the target, the two cases of approval views'
   `test_actual_child_decision_uses_consumed_grant_and_is_immutable_after_closure`,
   and four already accepted owner-custody controls selected by ROOT. Do not run or
   claim the full legacy action-history module. Require terminal exit, final
   `require_owner_observation`, release proof and source pins. Timeout, cleanup
   note, earlier denial, lower-writer-only pass or nonpersisted consumed time fails.

## Boundary

One offline synthetic SQL witness only. The signed historical provider receipt
remains the deliberately orphaned fixture boundary, not provider dispatch. No
HTTP, installed/home, network, hardware, Keychain, new product authority,
production API or physical-readiness claim follows.
