# Independent full-projected-deadline proposal review

Current verdict: **SPEC ACCEPT; QUALITY ACCEPT for revised source proposal `a08a263b…`.** The blocking controller-retention finding below is resolved. Source-extracted model and native gates remain pending; see the revision review at the end.

## Original review (superseded)

Original verdict: **REQUEST CHANGES — one blocking controller-retention finding.** The scalar prefetch and core publication oracle were acceptable; the shortened reducer was not equivalent to the accepted consent-controller policy.

Reviewed proposal `c7c7db169cca803e44b49460c42936c593a874379c09673f9104ee3b7333fd6a` against original views source `a0715a616acc46631ce406137709f4ab351180a0e07565aa92f59be316443321` and actual `_settle_worker` / `_exit_after_gate` behavior. No source changes or execution.

## Blocking finding: secondary operation/settlement evidence is dropped

`task.result()` runs only on the normal controller path, before settlement. If the controller fails at its entered/completion wait, it skips that inspection. The finally calls `_settle_worker`, which merely calls `worker.exception()` for a completed noncancelled task and does not retain/propagate that operation error. The subsequent `if primary is not None: raise primary` then exits without inspecting the now-completed reader.

Concrete case: reader fails with object O before setting `entered`; the entered wait fails with object C. Settlement observes O and removes the released worker, but neither records O in custody diagnostics nor notes it on C. Likewise, a reader that completes exceptionally during cancellation/settlement loses that secondary operation failure. This contradicts the accepted primary-identity/secondary-retention contract and loses evidence retained by the legacy unhandled-task cleanup path.

The early primary raise also ignores a locally caught `settlement_error`. The helper usually retains its own errors when passed C, but failures before its internal try (notably custody lookup) or injected/interrupt faults outside that retained path still need the caller's independent retention. Do not assume every caught settlement exception already received a custody record/note.

**Required narrow correction:** reuse the accepted consent controller policy, adapted only to this gate/filter: controller/operation/settlement slots; release in finally; exactly one settle with controller error only; done-only reader result capture after settlement; retain observed exception objects and phase notes; controller identity first, unexpected operation next, settlement next; matching reader PermissionError remains outcome data and cannot suppress settlement failure. Preserve the original expected-denial assertion after successful settlement. No new shared helper is needed.

## Accepted portions

The prelaunch query preserves exact SQL, parameter and parser, using the existing owned scalar/rollback helper before patching exit or starting the reader. Only the immutable-for-this-test setup field moves: this test starts no writer between setup/prefetch and publication, and the real reader is read-only. It does not infer a deadline from constants or relax the global custody guard.

Filter `state="approved", kind="provider"`, the literal two-second entered wait, clock movement only after entered, gate release, and actual production PermissionError denial remain. `_exit_after_gate` emits entered **before delegating the actual exit**; the actual rollback has already been requested by the reader, but actual exit must remain paused until release (or the helper's cancellation cleanup). Keep that distinction explicit; this is not the consent singleton's post-actual-exit gate.

Normal noncancelling completion observation before settlement is correct. One canonical exercise and one reader registration/settlement are sufficient. Prefetch adds only the existing owned read interval, not a new authority, factory, registration, cleanup primitive or timeout. Do not apply the currently shortened reducer merely because this normal path is sound.

## Model gate before native

Extract the revised actual controller, not a simplified substitute; reuse the accepted consent-controller fault matrix. At minimum verify exact identities/diagnostics for controller C plus completed reader O, O arising during settlement, simultaneous O/S, expected denial plus S, and earlier C plus locally caught S. Include ordinary denial, unexpected successful return, completion-wait interruption, second interruption during settlement and a retained unresolved worker. Check one settlement, all-path release and no pending result inspection/gather.

Additionally model this exact **pre-exit** gate: entered precedes real exit; release or cancellation delegates the original exit on the reader's task; controller boundary change occurs after entered and before released publication. Such a model supplies controller/gate evidence only, not native cleanup or real deadline/empty-page proof. Native singleton execution follows corrected proposal/model review; no timeout change or result is inferred here.

Only shell/JavaScript source/artifact/hash reads and this Markdown review; no Python/import/static/model/native/test/Git/network execution or source edit.

## Revised proposal review

Read revised proposal SHA-256 `a08a263be8d4dc3cb9bc6fbe75c7e72b1266387bd1b1f383d95077ff3f3b3c45` and actual accepted consent singleton in current views source `d72635404d06701dafdcc5e928fc966f3f47272e2581dfdebd1da558b3468697`. No blocking source findings remain.

The revised controller now uses the accepted consent policy, differing in the intended reader filter/comment and diagnostic prefix: identical controller/operation/settlement slots, noncancelling completion wait, all-path release, exactly one settlement with controller error only, done-only outcome capture **after** settlement, and the same inline identity-preserving diagnostic reducer. Unexpected reader failure completed during cleanup is retained; locally caught settlement failure is recorded/noted even when a controller primary exists. A matching reader PermissionError is outcome data, not settlement's primary, and the final expected-error assertion cannot consume controller/settlement failures. No gather, duplicate settlement or extra direct original was introduced.

The prelaunch owned scalar read, literal SQL/parameter/parser, original filtered request and two-second gate remain acceptable. The gate still delegates unchanged `_exit_after_gate`: entered is signaled before actual exit delegation; boundary clock mutation remains after entered and before release. No proposal writer is introduced between prefetch and publication. This preserves the original empty-filter/full-projection deadline test without allowing an overlapping sync connection.

One nonblocking prose correction remains: replace runtime gate “no custody/settlement diagnostic” with “no unexpected cleanup/settlement errors or retained unresolved worker.” A normal expected reader PermissionError is intentionally present in `custody["diagnostics"]`; that record must not be treated as failure or removed to meet the prose. Distinguish it from custody `errors` and unexpected diagnostics. Also continue to describe this as a pre-actual-exit gate, not the consent test's post-exit gate.

Before native execution, use the actual revised controller and actual pre-exit helper in the source-extracted model: accepted consent fault matrix plus O arising during settlement and locally caught S before the helper's own retention, with exact identities, diagnostic membership, one settlement and gate delegation order checked. Prior consent-model evidence alone does not exercise this gate. No model/native result is claimed by this rereview; no source or executable tool action was performed.
