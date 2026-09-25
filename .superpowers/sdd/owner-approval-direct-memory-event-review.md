# Direct memory authenticated decisions — independent six-path review

## Spec Compliance

- ✅ **The inspected six-file implementation is spec compliant.** The public
  `decide` signature and its single owned UoW remain intact, while authentication
  and history are mandatory constructor dependencies. The constructor rejects a
  non-exact `LocalAuthenticationService`; production supplies the identical
  installed identity-authentication instance and constructs direct and child
  histories over the same approval repository/commitments
  (`apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py:104-132`,
  `apps/core/src/tuntun_core/bootstrap/action_memory.py:678-704`).
- ✅ Caller-owned command and auth models are strictly reconstructed before the
  first await, compared with the originals, then rebound to local values. The
  admission callback retains the existing exact proposal/body, active non-child
  subject, child-authority absence, target, pending status, action/parameter,
  elevated binding, and source-version checks
  (`local_memory.py:357-411`). Caller mutation across awaits therefore cannot
  change the values subsequently used by verification or persistence.
- ✅ The direct flow uses one real UoW in the required order: first admission,
  actual `require_consumed_context_in_uow`, exact returned-context reconstruction
  and equality, the existing authenticated initial-request/empty-event-slot read,
  full-row/current-authority re-admission, transition, semantic history write, and
  commit (`local_memory.py:413-478`). It does not consume again, open a nested
  decision scope, or impose grant freshness.
- ✅ The ROOT INTEGRITY CORRECTION applies before every terminal transition,
  including expiry. The unchanged real repository's
  `require_initial_request_in_uow` validates the current source plus format-1
  request MAC and both event slots, while canonical format 0 requires an absent
  envelope and returns `None`. The expiry branch follows this read and the second
  full-row admission, changes only the source status, and creates no human event
  (`local_memory.py:431-448`; focused unchanged dependency check in
  `apps/core/src/tuntun_core/adapters/sqlcipher/approval_evidence.py:76-83,250-263`).
- ✅ Approve/reject sample the review time only after real authentication and
  re-admission. Source/result writes and `direct_memory_decision` persistence occur
  in the same synchronous transaction callback, with the original exact consumed
  grant ID/time and no invented action, claim, receipt, or enrollment ID
  (`local_memory.py:437-478`). Grant consumption is allowed before request creation;
  only `consumed <= reviewed` and the signed request review interval are enforced.
- ✅ The pure writer validates exact memory key, UUID/string/time grammar before
  storage access; revalidates the selected request; enforces exact key, household,
  direct actor/target, and request interval; preserves canonical format-0 no-op;
  derives its commitment from the authenticated request; and delegates immutable
  first-event policy to the real event repository
  (`apps/core/src/tuntun_core/services/memory/direct_approval_history.py:34-111`).
- ✅ The real integration matrix covers the two genuine connected REDs, real
  start/verify/consume, grant-before-request and post-consumption expiry, all direct
  decision/operation shapes, current-authority and context drift, one-UoW/no-
  reconsume observation, source change and cancellation across the real verifier,
  format-1 corruption/closure rollback, event-insert and post-persist cancellation
  rollback, terminal retry immutability, repository replay/conflict, and shared
  production graph identity
  (`tests/integration/memory/test_direct_memory_approval_history.py:276-446,
  :449-748, :751-1047, :1050-1303`).
- ✅ The migrated existing fixture keeps `_auth` synthetic for lower/negative
  paths and gives legitimate direct positives a separate actual
  start/verify/consume helper. The changed positive tests own and close their
  factories, while unchanged early-denial/lower-layer cases retain their original
  meaning (`tests/integration/memory/test_sql_memory.py:111-142,698-728,
  :984-1529, :1928-2005, :2228-2297`).

## Strengths

- The integrity correction reuses the already frozen event port rather than adding
  a parallel evidence path, optional dependency, or special expiry verifier. This
  keeps format-0 compatibility and format-1 fail-closed behavior centralized.
- Transaction ordering is unusually clear: every await is followed by a complete
  source/current-authority re-admission before mutation, and every source/result/
  event write shares the caller's original transaction. Failure and cancellation
  tests inspect real interim writes and then prove rollback.
- The tests distinguish the previously committed grant-consumption fixture from
  decision-transaction rollback. They also reach the actual repository for valid
  consumed-time-only replay conflict rather than letting a test double reject the
  value first (`test_direct_memory_approval_history.py:1227-1290`).
- The production composition witness checks object identity across installed auth,
  direct history, and accepted child history, not merely equal key bytes
  (`test_direct_memory_approval_history.py:1293-1303`).

## Issues

### Critical (Must Fix)

- None.

### Important (Should Fix)

- None.

### Minor (Nice to Have)

- None in the inspected implementation.

## Evidence qualifications and cross-scope limits

- The supplied packet hash was independently verified as
  `34fc3fc61f31caa4eb4902dc1d2de3a89823b8091006a34fb9c647b0aac45887`.
  Baselines are the preserved existing-three images and recorded absence for the
  new three paths, not HEAD.
- Controller status reports genuine connected RED then GREEN, expiry-integrity
  three-case RED then GREEN, and a frozen focused direct/existing-memory result of
  `100 passed, 2 warnings in 52.76s`. This review did not execute those tests and
  does not describe them as independent reviewer evidence.
- At review time the author report still contained its earlier pure and
  authoring-only sections rather than the requested final six-path append. The
  companion module gate, six-file Ruff/format, strict typing, final six hashes,
  warning text/disposition, beforecopy preservation, and root consuming run were
  still pending or unavailable here. These are acceptance-bookkeeping and
  verification prerequisites, not an observed source defect; approval below is
  conditional only on those frozen-byte gates completing as reported.
- Subject/profile/consent closure writers, the future owner approval reader, whole
  Phase 1 readiness, installation, and home-play qualification are outside this
  six-file increment and cannot be inferred from it.

## Review checks

- Read the full implementation brief including ROOT INTEGRITY CORRECTION, the
  current full-source release, author report, controller status supplement, and
  the exact preserved-baseline review packet once.
- Per the bounded instruction, no tests, Python imports, collection, SQL, Git,
  network, live-system action, or source/test edit was performed. One focused
  read-only dependency check inspected only the named initial-request/event-slot
  repository risk.

## Assessment

**Spec verdict:** Approved for the frozen six-path direct-memory increment, subject
to terminal acceptance bookkeeping and frozen-byte gates listed above.

**Quality verdict:** Approved. No Critical, Important, or Minor implementation
finding was identified.

**Task quality:** Approved.

**Reasoning:** The implementation uses the mandatory real authentication boundary,
reconstructed local values, one UoW, authenticated initial history and a second
full admission before mutation. It records only truthful human decisions, keeps
expiry eventless, permits consumed historical grants without adding freshness,
and composes direct and child evidence over the same installed key/repository graph.
The tests exercise the security and atomicity boundaries with real storage and
authentication rather than permissive substitutes. Remaining items are final
controller verification and reporting, not requested code changes.

## Final formatting-delta rereview

The final `test_sql_memory.py` SHA-256 is
`4411d38e8fba5c271649e5076b3e7ebf0005c01aa790756e399aa9db53fbaef3`.
Root reconstructed and hash-verified the exact previously reviewed
`da843a57e1d26adbbdd2b2b4be3b81f75b27f600db85ff461198d093fbdede97`
bytes from the original packet/beforecopy. The complete delta between those two
images is only Ruff's collapse of two `_auth("memory.approve",
proposal_id=...)` calls onto one line in the missing-target and mismatched-target
negative fixtures (`tests/integration/memory/test_sql_memory.py:1479-1509`). No
value, control flow, assertion, fixture ownership, authentication, or cleanup
behavior changed.

The appended author report now records the previously pending evidence: focused
`100 passed` with both warnings fully qualified; companion `269 passed` with the
inherited LangChain warning; pure `37 passed`; six-file Ruff/format pass; strict
three-source typing pass with the inherited unused-override configuration note;
exactly two constructor sites; six final hashes; and no live author handles. These
results are author evidence, not an independent rerun. Root's consuming SQL gate
`67823` remained live at this rereview and is therefore not claimed terminal here.

**Scoped final-delta verdict:** Approved. The original Spec, Quality, Task-quality,
and no-Critical/no-Important/no-Minor verdicts are unchanged. Final acceptance
still belongs to root after its consuming gate and preservation checks complete.
