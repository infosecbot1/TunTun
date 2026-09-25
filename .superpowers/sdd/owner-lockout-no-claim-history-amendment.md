# Owner-lockout: exact-original no-claim historical replay amendment

2026-09-24. Writing-plans source-only amendment to the existing internal Task 2 composition, not a new authority policy or public API. ROOT alone applies and runs. Only this Markdown is authored; no Python/import/runtime/tests/Git/network operations occurred.

## Minimal decision

Return the **already validated original grant UUID** from `AcceptedActionApprovalHistory.require_accepted_action_in_uow`; retain `None` for the existing authenticated legacy/no-pair path. Its current eight production call sites may continue ignoring that value except the completed no-claim branch that needs the distinction. That branch uses the existing durable-acceptance verifier only when the returned UUID equals the requested grant. Missing history and a genuinely different requested grant retain ordinary live consumption. Corruption propagates; there is no exception-based fallback.

The main historical rule remains unchanged: a receipt alone does not authorize a retired grant, no grant is consumed merely to retrieve its authenticated historical result, and a different grant is not exempted from live authorization. No stored schema, lifecycle marker, HMAC input, producer, authority token or recovery exposure changes.

## Source evidence and exact dependencies

- Frozen main `a7e728f05258bc6acd72e1dfbde9088e5c4732a5cf3aca70c87b91980f85c5da`, lines 479–495; audit `owner-lockout-live-guards-assembly-audit.md` `bea5968b7e02c87e3a9c764f31491da3a145969809e2b9faeb8c1095f387fb3c`.
- `services/actions/approval_evidence.py:249–299`: `ApprovalDecisionEvidence` is frozen/slotted; `grant_id` is mandatory UUID, revalidated with `_exact(..., UUID)` by `__post_init__`. Accepted-action shape requires approved decision, exact action key and exactly one claim/receipt locator.
- `services/actions/approval_history.py:139–180`: concrete checker validates the exact staged/request scope, exact decision type, decision shape, grant filter when supplied, workflow IDs, time window, sealed request commitment and workflow before returning. The new return is placed **after all of these**, never immediately after storage retrieval.
- `services/actions/approval_evidence_port.py:42` and SQL adapter `adapters/sqlcipher/approval_evidence.py:70–91` already return authenticated `(request, decision) | None`. `_existing_decision` only returns `None` for the adapter's checked legacy path; required format-one missing/corrupt evidence raises. No adapter or evidence-port change is needed.
- Repository-wide source search found one production implementation and its protocol; three scripted unit doubles are in `tests/unit/actions/test_approval_history_coordinator.py:222`, `test_coordinator.py:205`, and `test_external_coordinator.py:264`. They currently return `None` and may retain that legacy/test-double behavior. No double is changed to mint a positive grant result.
- Production calls are all in `services/actions/executor.py`: durable acceptance, completion admission, completed-claim replay, completed-no-claim replay, unreceipted claim replay, local duplicate acceptance, external finalization and ambiguous-cleanup history validation. Only completed-no-claim consumes the new return. All other semantics and ignored-return call sites remain unchanged.

Inspected current beforeimages (all beneath `apps/core/src/tuntun_core/` unless prefixed `tests/`):

| File | SHA-256 |
| --- | --- |
| `services/actions/approval_history.py` | `1e131023159abe6c30dd9287b161418b24b1b41632ad88b9f14ecfddaf9c1475` |
| `services/actions/executor.py` | `5bab7a72fe5b39bde9bc06e5b630cfad8757780fe7fe89ebfe81f75a5cd7c36b` |
| `tests/unit/actions/test_approval_history.py` | `b2c69cbc433060eaf6ee0a05a2e455ae1aaf277fc960d414048ee5ddfb659dd9` |
| `tests/unit/actions/test_approval_history_coordinator.py` | `0a0a43fbe13c822a0ebeee4f2afbcc67d9a871686f57393b76b548fb43ff464b` |

If ROOT has already assembled adjacent claim/guard changes, apply only these named method hunks to current source; do not replace the whole executor or revert neighboring work.

## 1. Complete narrow production hunks

In `apps/core/src/tuntun_core/services/actions/approval_history.py`, change **both** the protocol declaration and concrete method's return annotation. The exact protocol hunk is:

```diff
     async def require_accepted_action_in_uow(
         self,
         uow: AsyncUnitOfWorkProtocol,
         *,
         proposal: StagedActionProposal,
         claim_id: UUID | None,
         receipt_id: UUID | None,
         grant_id: UUID | None = None,
-    ) -> None: ...
+    ) -> UUID | None: ...
```

The concrete method hunk is:

```diff
     async def require_accepted_action_in_uow(
         self,
         uow: AsyncUnitOfWorkProtocol,
         *,
         proposal: StagedActionProposal,
         claim_id: UUID | None,
         receipt_id: UUID | None,
         grant_id: UUID | None = None,
-    ) -> None:
+    ) -> UUID | None:
```

In the concrete method only:

```diff
         if pair is None:
-            return
+            return None
@@
         self._require_commitment(decision.request_commitment, expected)
         self._require_workflow(request.action, claim_id, receipt_id, decision.enrollment_id)
+        return decision.grant_id
```

No current validator or error branch is removed. UUID is already imported. The optional `grant_id` argument remains an exact-match **validator**, not a selection predicate or fallback hint.

In `apps/core/src/tuntun_core/services/actions/executor.py::ActionMutationCoordinator.execute_in_uow`, replace only the no-claim completed-receipt block immediately after the nested existing-claim branch's `return exact`, currently lines 960–973, with this complete block:

```python
            original_grant_id = await self._history.require_accepted_action_in_uow(
                uow, proposal=proposal, claim_id=None, receipt_id=exact.receipt_id
            )
            if original_grant_id == grant_id:
                await self.require_durable_acceptance_in_uow(
                    uow,
                    proposal_id=proposal_id,
                    grant_id=grant_id,
                    claim_id=None,
                    provider_name=None,
                    receipt=exact,
                )
            else:
                _require_exact_auth_context(
                    await self._authentication.consume_in_uow(
                        uow,
                        grant_id,
                        proposal.validated.binding,
                    ),
                    grant_id=grant_id,
                    binding=proposal.validated.binding,
                )
            return exact
```

`grant_id` is already exact-UUID-checked at method entry. The concrete history return is exact UUID or None; the exact original branch revalidates durable receipt/proposal/no-claim/history with the supplied grant inside the same original UoW. `None` cannot match that UUID. Different returned UUID follows the existing live consume path. A valid decision for another grant is not corruption: the first history call intentionally omits the optional grant filter so that distinction can be made **after** authenticating the existing decision. No exception is caught.

Do not change `require_durable_acceptance_in_uow`'s `None` return or its historical legacy compatibility. No other caller needs the grant result, and there is no new SQL or nested UoW.

## 2. Existing history-checker assertions

In `tests/unit/actions/test_approval_history.py::test_only_storage_canonical_legacy_none_skips_without_write`, replace only the `else` (replay) branch with:

```python
    else:
        original_grant_id = await service.require_accepted_action_in_uow(
            uow,
            proposal=proposal,
            claim_id=None,
            receipt_id=uuid4(),
            grant_id=uuid4(),
        )
        assert original_grant_id is None
```

In `test_replay_preserves_original_grant_and_time_without_retry_auth_api`, assign the result of the first existing successful call to `original_grant_id`, then immediately add:

```python
    assert type(original_grant_id) is UUID
    assert original_grant_id == original.grant_id
```

Keep all existing storage-call, original identity, no-write, wrong supplied grant and forbidden retry-auth assertions. Both current `external` parameters remain. Existing semantic and storage-authentication rejection tests remain unchanged; returning a value must not move past their errors.

## 3. Existing coordinator replay case: real history checker, four branches

In `tests/unit/actions/test_approval_history_coordinator.py`, add imports:

```python
from dataclasses import replace

from tuntun_core.services.actions.approval_history import (
    AcceptedActionApprovalHistory,
    AcceptedActionApprovalHistoryPort,
)
from tests.unit.actions import test_approval_history as history_support
```

Change only `_coordinator`'s `history: _History` annotation to `history: AcceptedActionApprovalHistoryPort`; its body and all existing scripted callers remain unchanged. Their None-returning methods are compatible with `UUID | None` and deliberately are not treated as positive authority.

Add this exact required-read method to the existing `_Receipts` double after `get_optional_by_proposal`. It models a receipt read, not history authority, and is required to reach the real durable-acceptance branch:

```python
    async def get_by_proposal(self, proposal_id: UUID) -> ActionReceipt:
        self.events.add("receipt.get_required")
        assert type(self.existing) is ActionReceipt
        assert self.existing.proposal_id == proposal_id
        return self.existing
```

Replace the existing `test_local_receipt_replay_requires_original_before_fresh_grant_consumption` body/decorators with the following complete four-branch version. This extends that named replay contract, not the global retirement matrix:

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("history_case", ("original", "different", "legacy", "corrupt"))
async def test_local_receipt_replay_requires_original_before_fresh_grant_consumption(
    history_case,
) -> None:
    events = _Events()
    pending = history_support._proposal()
    receipt_id = uuid4()
    proposal = replace(pending, status="executed", execution_receipt_id=receipt_id)
    original_auth = history_support._auth(pending)
    receipt = ActionReceipt.model_validate({
        **_receipt(proposal, receipt_id=receipt_id).model_dump(mode="python"),
        "occurred_at": original_auth.consumed_at,
    }, strict=True)
    auth = original_auth if history_case == "original" else history_support._auth(proposal)
    if history_case != "original":
        assert auth.grant_id != original_auth.grant_id
    uow = _Uow(events, receipt=receipt, claims=[None, None] if history_case == "original" else [None])
    request = None if history_case == "legacy" else history_support.evidence_support.request()
    storage = history_support._Storage(uow, request)
    history = AcceptedActionApprovalHistory(
        evidence=storage, commitments=history_support.evidence_support.signer()
    )
    if history_case != "legacy":
        # Genuine production semantic producer creates the exact decision;
        # storage is this existing unit-only scripted port, not a SQL claim.
        await history.record_accepted_action_in_uow(
            uow,
            proposal=pending,
            auth=original_auth,
            claim_id=None,
            receipt_id=receipt_id,
            enrollment_id=None,
        )
        assert len(storage.writes) == 1
        original = storage.writes[0]
        assert original.grant_id == original_auth.grant_id
        storage.original = original
        if history_case == "corrupt":
            # Still a shape-valid decision, but the authenticated workflow
            # locator no longer matches this exact receipt.
            storage.original = replace(original, receipt_id=uuid4())
    retained_original, retained_writes = storage.original, tuple(storage.writes)
    executor = _Executor(
        events, LocalActionExecution(_receipt(proposal), None),
        uow=uow, proposal=proposal, auth=auth,
    )
    coordinator, authentication, receipt_audits, claim_audits, audit = _coordinator(
        events=events, proposal=proposal, auth=auth, executor=executor,
        history=history, uow=uow,
    )

    if history_case == "corrupt":
        with pytest.raises(PermissionError, match="^approval_original_decision_mismatch$"):
            await coordinator.execute_in_uow(uow, proposal.proposal_id, auth.grant_id)
    else:
        result = await coordinator.execute_in_uow(uow, proposal.proposal_id, auth.grant_id)
        assert result is receipt

    prefix = ["proposal.reload", "receipt.get", "receipt.validate", "claim.get"]
    if history_case == "original":
        assert events.values == prefix + [
            "proposal.reload", "receipt.get_required", "receipt.validate", "claim.get",
        ]
        assert storage.calls == ["initial", "pair", "pair"]
        assert authentication.calls == 0
    elif history_case in {"different", "legacy"}:
        assert events.values == prefix + ["auth.consume"]
        assert storage.calls == (["pair"] if history_case == "legacy" else ["initial", "pair"])
        assert authentication.calls == 1
    else:
        assert events.values == prefix
        assert storage.calls == ["initial", "pair"]
        assert authentication.calls == 0
    assert uow.action_execution_claims.values == []
    assert storage.original is retained_original and tuple(storage.writes) == retained_writes
    assert executor.prepare_calls == 0
    assert receipt_audits.calls == claim_audits.calls == audit.calls == 0
    assert uow.action_receipts.add_calls == uow.action_proposals.mark_calls == uow.commit_count == 0
```

Positive reachability is explicit: original-grant replay must execute the actual durable-acceptance method, requiring a second exact proposal/receipt/no-claim read and a second real history validation. Absent/different history consumes once; corrupt history never reaches consumption or execution. The test uses actual production history producer/checker and request commitment verification but **scripted unit storage/authentication/UoW ports**, so it does not claim real SQL authentication, native custody, issued grants or completed recovery. Existing integration tests remain the SQL evidence boundary; no unsafe new native fixture is introduced here.

## 4. Finite verification and preserved callers

ROOT's focused RED/GREEN selection is exactly these existing names (four replay parameters replace the former single coordinator case):

```text
tests/unit/actions/test_approval_history.py::test_only_storage_canonical_legacy_none_skips_without_write[replay]
tests/unit/actions/test_approval_history.py::test_replay_preserves_original_grant_and_time_without_retry_auth_api
tests/unit/actions/test_approval_history.py::test_storage_authentication_failure_is_not_legacy[replay]
tests/unit/actions/test_approval_history.py::test_replay_rejects_wrong_original_semantics
tests/unit/actions/test_approval_history_coordinator.py::test_local_receipt_replay_requires_original_before_fresh_grant_consumption
```

This is twelve focused collected cases: 1 legacy return + 2 exact returns + 1 storage failure + 4 existing semantic rejections + 4 coordinator branches. Before the amendment, the genuine positive return assertions fail and the original-grant coordinator branch consumes instead of reaching durable acceptance; setup/collection failure is not this behavioral RED.

Retain the existing three scripted history implementations and their broader unit modules for ROOT's normal affected regression group; their ignored/None returns do not need rewriting. Existing SQL compatibility selectors, when ROOT's qualified runtime permits, remain unchanged:

```text
tests/integration/actions/test_owner_approval_action_history.py::test_actual_local_memory_action_records_receipt_bound_acceptance
tests/integration/actions/test_owner_approval_action_history.py::test_format_one_replay_requires_original_decision
tests/integration/actions/test_owner_approval_final_boundaries.py::test_real_prepared_replay_preserves_authenticated_marker_zero_legacy
tests/integration/actions/test_owner_approval_final_boundaries.py::test_real_prepared_replay_rejects_validly_signed_wrong_original_grant
```

Those retained selectors keep their existing custody/qualification conditions; listing them authorizes no unqualified native run. They are not new cases or substitutes for the four focused branch assertions. Main claim-bound replay, pending-claim guards, API metadata reconciliation and accepted receipt-completion behavior remain unchanged. The amendment closes only the internal no-claim discriminator identified by the assembly audit; implementation, review and execution evidence remain ROOT-owned.
