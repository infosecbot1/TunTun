# Owner-lockout retained-action unit collaborator adaptations

## Disposition

Accepted as bounded unit-test adaptations; no actionable P1/P2 finding. The new collaborator methods model the actual retained-claim rechecks without treating those reads as fresh grant consumption or weakening the existing no-new-effects oracle. This source-only review adds no cases or production changes.

Inspected identities:

- `tests/unit/actions/test_approval_history_coordinator.py`: `3bae99701902fe60745d611c4e1fdd9e77866dfcf1d37c1963ae16a3c4cabfda`.
- `tests/unit/actions/test_coordinator.py`: `dd13974d499ebc9d46dca481ff33cf65f7ded0c639e10b4f0b5749b4954dc52a`.
- `apps/core/src/tuntun_core/services/actions/executor.py`: `08f226823c9840dd2bfcb100d557b63c0c9f604343f89d8aa59705e7e8a3a12c`.

ROOT reports no immediate pre-adaptation whole-file beforeimage. Accordingly, this review covers the actual methods, adapted assertions and surrounding negative oracles; it does **not** claim whole-file equivalence or independently reconstructed exact-diff completeness.

## Actual branch correspondence

`ActionMutationCoordinator.execute_in_uow` checks a retained claim's exact grant identity and allowed state, then authenticates accepted history (`executor.py:989–1004`). Only after successful history does it require the existing consumed authentication context and a current pending proposal (`1005–1014`), returning the same claim with `claim_created=False`. It does not call fresh `consume_in_uow`, execute/prepare a new effect, append a receipt/history/audit, or commit on this branch.

In `test_approval_history_coordinator.py:164–186`, the added `require_consumed_context_in_uow` checks exact UoW identity, original grant id and binding identity, increments a **separate** recheck counter and emits `auth.require_consumed`. The pre-existing consumption counter/event remains separate. The existing pending/sent/ambiguous × allowed/denied parametrizations at 666–721 retain all six cases:

- Allowed history requires the exact sequence `proposal.reload`, `receipt.get`, `claim.get`, `history.require`, `auth.require_consumed`, `proposal.current`, exactly one consumed-context recheck, and the unchanged `PreparedExternalExecution(..., claim_created=False)` result.
- Denying history retains the exact history error and ends the event sequence at `history.require`, with **zero** consumed-context rechecks. Because the proposal-current event is also absent, the ordering assertion prevents either live recheck from preceding or following a denied history.
- Both branches retain zero fresh consumptions, executor preparations, receipt writes, proposal execution marks, receipt/claim audits, ledger appends and commits. The scripted history must still be fully exhausted. Additional events or side effects are not allowed by a permissive subset assertion.

In `test_coordinator.py:136–160`, consumed-context calls have their own list; the method validates the original grant and binding before returning the existing unit `AuthContext`. In the pending-claim positive at 495–544, `existing.grant_id=auth.grant_id` makes the scripted collaborator truthful to the claim being resumed, rather than returning an unrelated authentication context. The exact call-list assertion includes the original UoW, grant and binding; the pending-proposal recheck also has an exact call-list assertion. Zero fresh consumption and zero executor preparation remain required. The existing unrelated-grant negative at 548–583 still passes a different id, requires `action_execution_claim_conflict`, and retains its zero-consume/current-proposal/prepare assertions. The production identity conflict precedes history and rechecks; no bypass was added to make this negative pass.

## Evidence scope

These are scripted unit collaborators, not authentic grant-production or native SQL retirement evidence. They restore the expected read-only collaborator contract and preserve ordering/effect assertions; native guard proof remains separate.

ROOT's saved `owner-lockout-action-recheck-result1.json` reports terminal exit 0, 161 passed and one warning in 2.68 seconds. This reviewer read that saved output but ran no imports, Python, tests, statics, native operations or Git commands. The result is bounded to ROOT's selected four modules, not broader owner-lockout completion.
