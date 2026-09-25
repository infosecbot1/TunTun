# Cleanup failure/cancellation: independent proposal review

**SPEC ACCEPT; QUALITY ACCEPT for revised proposal `9bd25842…`.** The initial
`d6aa7342…` proposal had the P2 source-contract finding recorded below; its
bounded correction has now been read and accepted. No false-success path was
found in the expected-error/settlement separation. This is source-only review
against frozen views `28a5309c…`, not model, static, native or implementation
approval.

## Initial P2 — Wrong-message RuntimeError classified as expected O (resolved)

At proposal lines 104–109, both rollback/exit branches defer **every** operation
`RuntimeError` to the outcome oracle. The original oracle at line 128 expects
`RuntimeError` matching `f"{failure} gate"`, not any RuntimeError. With no
controller error, a wrong-message RuntimeError O and a settlement/proof error S,
the reducer skips O and chooses S as primary. O is retained diagnostically, but
the declared unexpected-O-before-S identity/secondary-note contract is lost.
This remains a failed test; it is not a claim of hidden successful cleanup.

Narrow correction: recognize the expected rollback/exit O by both RuntimeError
type and the actual locally injected literal before excluding it from primary
selection. An intentionally narrow sentinel classifier such as
`isinstance(error, RuntimeError) and error.args == (f"{failure} gate",)` is suitable
without a shared helper/import or lifecycle change. Keep the post-settlement
original `pytest.raises(..., match=...)` oracle unchanged.

Do **not** describe that classifier, or a substring check of `str(error)` alone,
as equivalent to pytest's matcher. Local `_pytest/raises.py:496` performs regex
search over `stringify_exception`; `_pytest/_code/code.py:465–488` joins the
exception string **and its notes**. Exact args deliberately recognizes only the
local literal sentinel, not a foreign RuntimeError whose note happens to match.
Document this narrower classification explicitly. Add wrong-message RuntimeError
O+S, C+wrong-message O+S and wrong-args O with a matching note model cases: O must
win without C, C must win with C, and actual S must remain retained/noted in
either case. Controller/settlement RuntimeErrors, even with matching gate text,
must never satisfy the expected **operation** outcome.

## Preserved source behavior

Read-only JavaScript comparison confirms the full rollback/exit delegate and
patch prefix is literal-original (1,392 characters), as are the ordered
`rollback`, `exit`, `cancel` matrix, argument-free `task.cancel()` and original
RuntimeError matcher. No failure injection moved to a controller or settlement
helper.

- **Rollback:** production `SqlOwnerApprovalReader.approvals` enters its real
  original at `owner_approval_views.py:404` and calls explicit async rollback at
  line 493. The injected async method raises before that rollback executes.
  Context exit still calls the genuine saved `AsyncUnitOfWork.__aexit__`, on
  the reader task. Its `_finish_exit` delegates to the sync original's
  `__exit__`; `UnitOfWork._terminate:189` invokes its own unaffected synchronous
  rollback when unfinished, then genuine terminal close. Thus the async
  rollback patch does not disable the real exit cleanup path. Source supports
  the delegation, not a claim that this future run's native cleanup succeeded.
- **Exit:** genuine saved exit returns before the exact `"exit gate"` error.
  **Cancel:** the original argument-free cancellation occurs while patched exit
  waits on release; its rescue delegates genuine exit on that same reader task,
  retains the exact original cleanup-note text, and raises the actual
  cancellation object. Both `entered.set()` sites remain unchanged.
- Reader completion is observed nonpropagatingly before normal settlement;
  release is set on all controller paths before the single settlement attempt.
  Only C reaches the helper. Done-only O capture and separate S capture retain
  actual objects. Expected errors cannot suppress C/S or manufacture a model
  return; successful return still fails the original `pytest.raises` oracle.
- Only the cancel branch starts a probe, after reader outcome/release checks.
  The registered probe creates/rolls back/closes its own `owner_original` on its
  own task. The still-installed cancel exit wrapper sees release already set
  and delegates normally. `wait_for(probe_task, 2)` preserves the acquisition
  wait while ensuring its cancellation target is registered. Its separate
  C/O/S reducer admits no expected error and settlement remains exactly once.
- Existing two-second waits and the outer canonical helper stay unchanged. The
  canonical ten-second wait plus genuine helper cleanup is not a new hard
  total-lifecycle bound. No pending gather, foreign original close, extra
  cleanup task, registry clearing, authority or shared-helper change is proposed.

## Nonblocking documentation correction

The model bullet at line 216 says “named cancellation,” but both the original
and exact proposed code use **argument-free** `task.cancel()`. Correct the prose;
do not add a cancellation message. Model the actual empty cancellation args on
the normal cancel path. This is distinct from the separately reviewed pre-exit
test, whose original cancellation is named.

## Required actual-model prerequisites

After the reducer correction, extract the proposed actual delegate wrappers,
controllers/reducers and actual `_tracked_worker`/`_settle_worker`; do not test a
lookalike controller or simply hand it prebuilt expected exceptions. Use real
tasks/events and real argument-free `Task.cancel`. Identify synthetic UoW/native
and release-proof seams explicitly.

1. Exercise all three branches with ordering/task-identity records: rollback
   failure then same-reader real-exit delegation; real exit then injected exit
   failure; cancellation during the release wait then same-reader rescue. A
   simplified fake original may model those calls but must not be reported as
   real SQL/native rollback, close or release proof. Preserve no-publication by
   verifying that an unexpected successful reader return fails the actual
   outcome oracle.
2. Exercise rescue-exit success and failure with the actual cancellation object
   and exact cleanup-note text. No cancellation by the controller on rollback
   or exit paths; one argument-free request on the intended cancel path, reader
   done before normal settlement. For real external controller cancellation,
   distinguish nonpropagation during completion observation from later helper
   cancellation of an unfinished reader.
3. Controller failure before/after explicit cancellation, unexpected O including
   wrong-message RuntimeError, no error/return, S proof/interruption failures,
   and C+O+S combinations must retain primary identity, secondary objects/notes,
   custody errors and failed registrations. A missing child has zero settlement;
   each allocated child has one settlement and already-released gates. A still
   pending child must not be result-inspected.
4. Cancel-only probe success, timeout, cancellation, operation error and
   release/settlement failure need separate task-local ownership assertions.
   Do not conflate the cancellation object first propagated by `wait_for` with
   a potentially distinct object from a later cancelled-task `result()` call.
   Label injected TimeoutError/interruption seams separately from real timeout
   or repeated-cancellation scheduling evidence.
5. Any model-only drain follows retained-state assertions and must not remove
   failed registrations or fabricate cleanup. Native fixture teardown, real
   ownership/release and full canonical-timeout behavior remain separate gates.

No model/native result is available in this review. The source-derived model
still needs review before any later application or native selection. No broader
lifecycle redesign is requested.

## Revised proposal acceptance

Read the complete revised proposal, SHA-256
`9bd25842649c3703f4f2e62b399e2a3c4c3eff71dd00525900f8df639f8e6388`.
Its rollback/exit expected-O predicate now requires `isinstance(error,
RuntimeError)` **and** `error.args == (f"{failure} gate",)`. The final original
pytest matcher remains unchanged. Consequently a wrong-args/message operation
error, even with a matching note, is reduced as unexpected O before S; C still
takes precedence. The prose correctly identifies this as a deliberately narrower
literal-sentinel classifier, not equivalence to pytest's note-aware regex match.

The cancellation prose now correctly says argument-free cancellation, and model
requirements explicitly include wrong-args plus matching-note O and wrong-message
O+S identity/secondary retention. The wrapper behavior, original failure timing,
reader/probe ownership, final outcome oracles and separate model qualifications
above remain applicable. This resolves the source finding and documentation
slip only; no executable result or application/native permission is inferred.

## Read-only pins

```text
d6aa7342e362dffba609fc8086617b4ebc7c6c2fdbbe8e829ff7abcc74c2e13f  .superpowers/sdd/approval-views-cleanup-failure-cancellation-proposal.md
9bd25842649c3703f4f2e62b399e2a3c4c3eff71dd00525900f8df639f8e6388  .superpowers/sdd/approval-views-cleanup-failure-cancellation-proposal.md (revised)
28a5309cec3ad56b6e14884edcc19a3e6758fa6d042b2cca6c511ca4b7e2e785  tests/integration/storage/test_owner_approval_views.py
17f33038a19355005a14e558b9919acc3f9529a259861ff662f33c0466edeabc  tests/owner_lockout_support.py
329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97  tests/fixtures/owner_lockout_custody.py
63b00a84c8548df7b25f1bef03796c67987ff1f93e9269a69445a877dcc0e473  apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_views.py
6a0fb07c17dc1297c222b8e721dae92d2bb173c622d546642bab6e29bc6e8963  apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py
b00ee41d8c2a8ba6f8cdd7fde7a3d1e400a38e84b6ba75f1de139c940821dec0  apps/core/src/tuntun_core/adapters/sqlcipher/unit_of_work.py
22e1d3740ad3abaa4edf886334510768a67de59509124f60592d14c54248dc5c  .venv/lib/python3.12/site-packages/_pytest/raises.py
dd65e749e715745d53814ee845057a6f745f7ba5ee5cf356c6c29d6c10dea78d  .venv/lib/python3.12/site-packages/_pytest/_code/code.py
```

Only shell/JavaScript source/text/hash reads and this Markdown write; no source
edit, Python/import/static/model/native/test/Git/network/installed execution.
