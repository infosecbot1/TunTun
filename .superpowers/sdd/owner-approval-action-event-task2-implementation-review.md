# Owner approval action-event Task2 — independent implementation review

## Review boundary

Reviewed the complete Task2 release brief, the internal carrier and Task2 sections
of the implementation brief, both controlling root adjudications, the author report,
the complete 1,641-line eight-path beforecopy-relative packet, and the complete
ninth-path assembly packet. I traced named risks against the frozen current executor,
semantic history service, carrier, receipt validator, production composition, and
all authored/changed tests. I did not import modules, run tests, run SQL, or modify
source/test files.

The eight original frozen hashes in the author report and the ninth test hash
`4bd875dae4324f53f97d25a163dd9f6b1f8efc3328dca4a2edb7143b95595131`
are the reviewed increment. The original broad gate reached 151 passes plus the
now-corrected stale assembly expectation; the two affected assembly tests then
passed. Final acceptance remains conditional on root's fresh broader gate.

## Verdicts

- **Spec compliance: Approved with minor test-evidence correction recommended.**
  The mandatory production behavior is present. No Critical or Important defect was
  found. M1 is a missing explicit required legacy-replay witness, not a reproduced
  source failure.
- **Task quality: Approved with minor correction recommended.** The implementation
  is narrow, typed, transaction-owned, and preserves existing public results and
  primary-error behavior. M2 is stale test-file status prose.

These verdicts apply only to Task2. They do not accept the separate Task3 identity
SQL execution, Task4 actor-revocation closure, approval GET/home, or the complete
action-event increment.

## Findings

### M1 — Required canonical format-0 replay is not directly witnessed

`tests/integration/actions/test_owner_approval_action_history.py:317-350`

The `legacy` branch changes the retained proposal to format 0, performs one initial
execution, and proves that no event is backfilled. That single call does exercise
the initial record skip and the completion/finalizer requires, but it does not call
the coordinator again through the existing-receipt replay branch. The Task2 brief
explicitly requires “Format 0 executes/replays with zero event backfill.” Existing
format-1 tests cover receipt replay, and Task1 separately covers the semantic
format-0 skip, so source behavior is strongly supported; nevertheless, Task2 lacks
the direct composition witness that a second valid grant replays the format-0
receipt with no event insertion and no provider reinvocation.

Recommended correction: extend the existing `legacy` case (or add one narrow case)
to issue a distinct valid retry grant, call `coordinator.execute` again, require the
same receipt, zero retained events, and unchanged provider-call count. No production
change is indicated by this finding.

### M2 — Executed integration module still labels itself authoring-only

`tests/integration/actions/test_owner_approval_action_history.py:1-4`

The module docstring says that no collection or runtime result is claimed, but the
author report records the module's focused 16-test GREEN and its inclusion in the
broad gate. This stale status text can mislead later reviewers about whether the
real SQL witnesses have executed. Remove or update the two status lines; test
behavior is unaffected.

## Production compliance evidence

### Mandatory collaborator and unchanged public boundary

- `ActionMutationCoordinator` requires `history` with no default or optional
  fallback and stores it directly (`executor.py:570-592`). All eleven current
  production/test constructor sites supply the collaborator. Production and the
  external SQL fixture construct the real `AcceptedActionApprovalHistory` from the
  existing approval repository and commitments (`action_memory.py:664-675` and
  `test_external_execution.py:597-624`).
- `_ActionUnitOfWorkPort` extends the real async UoW protocol rather than widening
  history calls to `Any`. The coordinator still returns only `ActionReceipt` or
  `PreparedExternalExecution`; `LocalActionExecution` never escapes the internal
  executor/coordinator boundary (`executor.py:594-606`, `826-831`, `976-993`).

### Initial execution, local record, and carrier validation

- After existing receipt/claim handling, the initial authenticated request/event
  preflight occurs at `executor.py:924`, before grant consumption at `:925-933`,
  current-proposal admission, policy/provider execution, receipt persistence, audit,
  or commit. The real closure tests prove zero consumption and dispatch for both a
  valid opposite slot and malformed evidence
  (`test_owner_approval_action_history.py:108-163`).
- Local execution stores and revalidates the exact receipt, marks the proposal
  executed, records the signed decision, and only then appends the receipt audit
  (`executor.py:976-993`). Record failure therefore remains in the caller-owned UoW
  and prevents return/commit; the ordering module asserts the complete sequence and
  denial boundary (`test_approval_history_coordinator.py:452-541`).
- `ActionExecutor` accepts either an exact carrier or an existing plain provider
  receipt, revalidates mutated carriers, then deep-validates the receipt through
  `ActionReceiptValidator` (`executor.py:369-396`; `receipts.py:16-61`). Exact
  `identity.enroll` requires an `IdentityActionDraft` plus non-null exact UUID;
  every other local action requires null enrollment. The coordinator itself accepts
  only an exact, revalidated carrier. Thus no permissive plain-receipt coordinator
  path or public carrier result remains.

### External original record, replay, finalization, and cleanup

- A newly created pending claim is reloaded with exact claim/proposal/provider/grant
  fields and state, then recorded before prepared audit/return
  (`executor.py:942-970`). A race-returned non-new claim is required rather than
  recorded (`:971-974`). The real SQL witness authenticates the original grant/time,
  claim, actor, and request and proves the bytes are unchanged across resume,
  completion, and retry (`test_owner_approval_action_history.py:214-247`). Initial
  rollback/cancellation witnesses prove decision, claim, and grant changes remain
  atomic (`:250-312`).
- Existing local receipts and succeeded external receipts authenticate the original
  decision before retry-grant consumption (`executor.py:837-894`). Retained
  pending/sent/ambiguous claims authenticate the exact claim-bound decision before
  returning a prepared continuation and perform no new consumption (`:895-923`).
- `complete_post_commit` locks the exact claim, reloads the exact proposal, and
  authenticates the immutable claim-bound decision before any state fast-return,
  authority disposal, commit, or provider I/O (`executor.py:608-739`). The external
  finalizer locks and binds the exact claim/proposal/original auth and re-requires
  history before receipt validation/storage or state mutation (`:1047-1121`). It
  never records or replaces the event.
- Fresh ambiguous cleanup likewise locks and binds the claim, re-requires original
  history before its succeeded fast-return or ambiguity write, and catches cleanup
  failure only to annotate the original primary exception (`executor.py:1123-1177`).
  Unit and real SQL tests cover missing/bad history, provider failure and
  cancellation, no cleanup write, and preservation of the primary/cause
  (`test_external_coordinator.py:801-854` and
  `test_owner_approval_action_history.py:166-211`).

### Composition

- Production registers the already-accepted `IdentityLocalActionProvider` before
  later registry consumers, with the actual production enrollment service and
  action receipt factory (`action_memory.py:698-703`). The assembly correction adds
  both action names to the exact provider set and proves provider type, database-local
  registration, enrollment-service identity, and receipt-factory identity
  (`test_production_container_wiring.py:1480-1509`). Existing memory/lifecycle/
  backup assembly assertions remain intact.

## Known cross-task integration limitation (not a Task2 finding)

Root's first explicitly separate Task3 real identity-history execution reached the
actual `EnrollmentService.request_in_uow` and failed because the production action
coordinator's `AtomicMutationScope` does not activate the enrollment service's
instance-local `SqlIdentityMutationScope`. This is genuine evidence that the newly
registered identity provider is not yet executable through the full production
graph. The Task2 brief deliberately left actual generated-enrollment/rollback SQL
integration to Task3, so I do not reclassify it as a defect in Task2's required
history placements or assembly identity checks. It is, however, a blocking Task3
composition issue that must be repaired and retested before the overall
action-event increment can be accepted; the assembly test alone is not execution
evidence.

## Gate and cannot-verify qualifications

- Author evidence: genuine missing-event production RED; corrected behavioral
  ordering/carrier RED; focused unit and SQL GREEN; strict two-source typing and
  eight-path Ruff/format GREEN. The first broad gate was 151 passed with one stale
  expected-provider-set failure, not a production failure. The authorized ninth
  correction's two affected assembly tests passed with one inherited warning.
- I did not rerun those commands. Root still owns the fresh post-correction broad
  gate, so final Task2 acceptance should remain conditioned on its terminal result
  and frozen-hash verification.
- The inherited LangGraph and strict-mypy configuration notes are reported and not
  suppressed. They are not introduced defects in this increment.
- This review cannot verify the currently mutable/future Task3 scope repair, real
  generated enrollment association, actor-revocation closures, or any public GET/UI
  behavior.

## M1/M2 corrective rereview

Reviewed the complete test-only corrective packet and appended author evidence at
frozen test SHA-256
`90a48efb957e95309594196fae67f8dfa59209db48ae50c0ab83f4c3a0234f41`.
No production or other Task2 path changed.

- **M1 closed.** In the canonical format-0 branch,
  `test_owner_approval_action_history.py:341-352` now performs the initial execution,
  requires exactly one provider call and zero event rows, obtains a distinct real
  confirmed retry grant, proves it starts unconsumed, replays through the retained
  receipt, requires the exact same receipt, proves the retry grant was consumed,
  proves the provider was not invoked again, and again requires zero event rows.
  This is the direct existing-receipt replay/no-backfill witness requested by the
  original finding; it does not manufacture authority or weaken assertions.
- **M2 closed.** The stale authoring-only/runtime disclaimer was removed. The module
  now has a single accurate behavioral description at line 1.

Author evidence for the corrected bytes is terminal: the complete 16-test module
passed (session 16434 -> 3cc1b7), and scoped Ruff/format passed. Root's prior fresh
post-assembly broader gate passed 153 tests, and the final two production-source
strict check passed; the subsequent correction is test-only and its complete module
was rerun.

**Final rereview verdict: Spec Compliance Approved; Task Quality Approved. No open
Critical, Important, or Minor Task2 findings.** The separately documented Task3
identity mutation-scope integration blocker remains unchanged and outside this
Task2 corrective verdict.
