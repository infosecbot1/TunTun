# Independent event-storage cancellation design review

Verdict: **SPEC feasible using existing capabilities; QUALITY requires a local error-retention revision before accepting the exact controller.** No shared lifecycle change or additional authority is justified. This is design review only, not approval of an exact replacement definition or a runtime result.

## Scope and source

Read the full cancellation design, original two-case test, accepted event helpers, `_tracked_worker`, `_settle_worker`, `_canonical_await`, `_close_fixture`, original allocation/release bookkeeping, `owner_original`/`close_owner_original`, and production async terminal call, rollback and exit implementation. The review used shell source reads and this Markdown patch only; no Python, imports, static checks, tests, native execution, Git operation or source edit.

## SPEC

The proposed ownership topology is valid: the canonical controller owns staging and read originals; the separately tracked operation creates, enters, exits and closes its own genuine original. Both use the same accepted factory. Settlement proves release for the actual operation task before unregistering it. Existing fixture retention catches an unsettled child without transferring its native ownership to another task.

Keep the original `kind=(decision,closure)` matrix, staging order and unrelated committed byte snapshot. Keep the real repository class-method patch, actual insert before notification, thread-safe `entered.set`, native `release.wait(10)`, and controller `wait_for(entered.wait(), 10)`. The explicit operation `finally: await uow.rollback()` remains within its own `owner_original`. On ordinary success, target rows must equal `()` and unrelated rows must equal the captured bytes, in that order, after settlement, expected cancellation observation and gather. Accepted helpers add release proof without inventing production approval/history authority.

Settlement before the expected-cancellation assertion is appropriate: it avoids an unbounded child join ahead of the existing bounded custody gate. Only gathering a completed child also avoids bypassing that gate on unresolved work. No extra wrapper task, factory, executor, native owner, timeout value, retry or shared cleanup mechanism is needed.

The explicit cancel and `_settle_worker`'s second cancel occur before the controller next yields. Both target the operation while the actual paused call is pending. Production `_terminal_call` shields its native-call task, remembers cancellation and drains the call before propagating it; the operation then rolls back and exits on its own task. The second cancel does not introduce a new owner or a new cancellation mechanism. This source argument is not runtime verification.

## QUALITY findings

1. **[P2] Protect the final gather from replacing the existing primary.** Design lines 32–34 run an unguarded `await asyncio.gather(...)` in `finally`. A completed input task does not make this await intrinsically non-suspending: gather may need its scheduled completion callback. Cancellation at that await can replace the controller exception already saved in `primary`, a settlement failure, or an unexpected operation/assertion failure. `return_exceptions=True` handles child exceptions, not cancellation of the awaiting controller. The design's retained-primary claim therefore stops before its last await. Locally guard this gather and preserve the already selected error object, recording a later gather interruption as secondary; retain a first gather interruption as primary when no earlier error exists. Keep the single settlement call and done-only gather. No new cleanup task or shared helper behavior is required.

2. **[P2] Resolve simultaneous operation failure and release-proof failure explicitly.** `_settle_worker` reads `worker.exception()` at support line 232 but does not raise or return it, then checks release at line 233. When the operation has a non-cancellation primary and release also fails, the proposed controller still passes `primary=None`; settlement raises its release error and skips the completed-task assertion. Gather retrieves the operation failure as a discarded value. Custody does retain the task and cleanup errors, so this cannot falsely pass and the operation exception remains reachable; however, the actual operation primary is no longer the surfaced error. `owner_original` deliberately retains that primary object through exit/close/release errors. Before exact proposal, preserve that object's identity in the controller when no earlier controller failure exists, while retaining the settlement failure in custody/diagnostics. This requires only local completed-task error inspection and explicit precedence, not an extra wait or lifecycle change.

On entered-wait failure, the current design correctly retains the controller error through settlement and releases the native pause first; finding 1 covers its remaining gather boundary. On successful settlement, a non-cancellation task error fails the test and a normal task return fails `pytest.raises`. On settlement timeout/interruption, registration and custody errors remain, so fixture teardown fails closed. Outer canonical cancellation can leave a retained child rather than guarantee eventual reclamation; the design explicitly acknowledges this existing limitation, and this review does not request descendant-cleanup expansion.

## Next gate

Revise only the local controller's error precedence/retention, then review the exact full definition against the original two cases. ROOT retains exclusive source-edit and execution authority. Do not interpret this review as permission for shared support changes or stronger repeated-cancellation/reclamation guarantees.

## Revision 2: exact replacement review

Verdict: **SPEC ACCEPT; QUALITY ACCEPT. Both prior P2 findings are resolved; no remaining blocking source/design findings.** This verdict supersedes the original revision's request for changes. It approves the supplied exact replacement for ROOT's implementation/verification gate, not its execution outcome.

Read revision 2 in full, including the complete test definition and twelve-row verification matrix, and rechecked the still-legacy live cancellation body and current worker/canonical, custody and terminal-drain helpers. The exact replacement preserves both kind cases (the singleton guest parameter adds no multiplier), staging/committed snapshot order, real class-method insertion and thread-safe notification, both original ten-second waits, actual cancel-before-release, same-operation explicit rollback, and the ordered target-empty/unrelated-byte oracles. The controller uses one canonical exercise and one tracked actual operation, with the original allocated only inside that operation.

Finding 1 is closed: the done-only gather is now within `try/except BaseException`; its exception goes through synchronous `retain`, and the selected object is re-raised only after the final cleanup await. An existing controller, operation, settlement or assertion primary cannot be replaced by this gather interruption. With no earlier primary, the interruption becomes the exact primary and prevents the byte reads. There is no gather retry and no await of an unresolved operation.

Finding 2 is closed: settlement's raised error is saved without selecting it first, then `.exception()` is read only for a done, non-cancelled operation. That operation object is selected before the saved settlement error unless a controller primary already exists. Release failures remain in existing custody errors/worker registration, and the local reducer roots the observed operation/settlement objects in diagnostics and annotates secondary failures. When settlement itself absorbs cleanup because it received a controller primary, the existing helper still retains that cleanup in custody errors and notes the same controller object. This is consistent with the stated precedence and does not require every helper-internal error to be redundantly copied into local diagnostics.

The normal cancelled result remains an expected oracle, and a normal operation return still fails `pytest.raises`. Settlement interruption/timeout supplies a failure and leaves an unresolved child registered; the controller skips its task await and gather. A completed child can still be inspected/gathered after settlement failure. Exactly one child settlement is attempted, and at most one done-only gather follows. Outer canonical timeout retains its unchanged external precedence; locally observed failures remain rooted even when outer settlement retrieves and discards the controller result. No stronger eventual-reclamation claim is inferred.

`retain` is local synchronous exception selection, diagnostic retention and annotation using existing capabilities. It adds no owner, worker, cleanup attempt, timeout, retry, factory, production authority or shared lifecycle behavior. Its narrow definition of operation failure correctly avoids claiming to undo exception replacement already performed by the original explicit rollback `finally`.

The twelve-row proposed model matrix covers the identified precedence/interruption branches. It is a verification recommendation, not evidence that any branch or real native drain has run. ROOT must separately perform the approved applied-source/static/model/native checks; this review performed none.

Reviewed SHA-256 pins:

| Artifact | SHA-256 |
| --- | --- |
| `approval-event-storage-cancellation-design.md` revision 2 | `67ae20b60497096fef67dde345bf03e62a830aed7770edfb5da6e3025dbde947` |
| Event-storage source, still-legacy cancellation at review | `ea07b15c4bff15ea884be101a485a4ae2be5083cf6aaae2c68b4386cf0b5207a` |
| `tests/owner_lockout_support.py` | `17f33038a19355005a14e558b9919acc3f9529a259861ff662f33c0466edeabc` |
| `tests/fixtures/owner_lockout_custody.py` | `329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97` |
| Production `async_unit_of_work.py` | `6a0fb07c17dc1297c222b8e721dae92d2bb173c622d546642bab6e29bc6e8963` |

Source-only shell reads/hashes and this Markdown append; no Python/import/static/test/native/Git execution or source edit.
