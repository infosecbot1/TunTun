# Answer/receipt capture independent review

SOURCE ONLY. Read the complete two-path patch, plan07170cdf, handoff, current context and named unchanged native helpers. No runtime/import/lint/format/Git or source edits. Plan authorship is not implementation authorship; ROOT authored this implementation.

## Verdict

**Spec: changes required for exceptional installation and primary-preserving captured teardown.** The bounded admission repair, optional default, persistent allocation list and native cleanup-result inspection otherwise match the plan.

**Quality: two P2 findings below.** These are source-established control-flow gaps, not claims of newly executed failures. ROOT reports focused receipt reopen `aad7a8`, exit0, 1 passed in2.34s; Ruff/format `612a1f` pass. No further test outcome is assumed.

## Findings

### R1 [P2] Retain the exact observer-installation error before accepted fixture exit

`tests/integration/search/test_search_status_answer_shells.py:76-88,102-112` sets `captured = f` before `_observe_answer_capture`, but that function's identity assertions precede initialization of `capture_originals`, `capture_entries` and `capture_cleanups`. A failing identity assertion therefore unwinds the accepted answer/capture contexts before this wrapper handles it. `_check_answer_capture` then accesses missing fields and adds an `AttributeError` as the database hold instead of the actual installation error. A partial `patch.setattr` failure similarly escapes without explicitly retaining its exact error; the final audit may even succeed if no work occurred. The original escaping exception is not necessarily replaced, but the promised exact/sticky database installation-error custody is missing or wrong.

Initialize explicit observation state before assertions/patching and catch installation failures **inside** the `answer_fixture` scope, retaining the actual exception before native fixture unwind. Final checks should know which inventory/hooks were established, without inventing entries or calling incomplete installation successful. Preserve the original exception as primary and do not replace it with a missing-state audit exception. Qualify an exact installation failure plus real finalizer refusal in containment; do not clear errors to make a normal fixture pass.

### R2 [P2] Preserve a caller primary across captured counted-original close failure

`tests/integration/search/test_search_status_answer_shells.py:265-270` retains the old bare `finally: await original.aclose()` loop. If the caller body raises primary P and native `aclose` raises C, C replaces P before `_observed_answer_fixture`'s outer `except` at80-82 runs. That wrapper then regards C as the primary; its careful handling of the later audit cannot recover P. This loop is **inherited**, not a new regression in the unprepared mode, but the newly activated captured lifetime does not meet the plan's explicit primary-preservation contract. Native `AsyncUnitOfWork.aclose` really can raise close/release errors (`async_unit_of_work.py:438-460`), so this is not an impossible seam.

For captured mode, save the body primary before drainage, retain actual close errors in database custody, preserve P with the built-in opaque-note pattern, and propagate the first cleanup error when no P exists. Continue only safe same-task native cleanup; do not treat C as success, cancel unrelated work, or reset ownership. Keep the legacy unprepared default unchanged. Qualification should distinguish P+C and no-P+C, assert exact identities/order and database refusal, and use child containment for sticky holds.

## Confirmed correct scope and normal flow

- `_case(..., subject_mode="unprepared")` at179 is backward compatible; only receipt `_owned_receipt_case:266` opts into captured mode. Unprepared answer-shell/two-pass callers still use the original context path. Existing `answer_fixture` defaults, constructor/read-only behavior and accepted wrappers are unchanged.
- Before decide, the observer checks actual context/source/adult/session/tracker roots. `_case:191-192` passes the exact captured context, not a value-equal replacement. No production guard or source is replaced.
- `capture.originals` is saved at110; later `f.originals=[]` at254 affects only the operation-count list. `observe_make:119-129` is the sole persistent-list appender, before return/native entry; the existing factories append separately to counted/preparation lists. The observer sees raw native factory calls as well as wrapped receipt writes. Setup originals are not mixed into operation counts.
- `observe_enter:131-140` witnesses one persistent identity occurrence before native entry and forwards the original `__aenter__`. Allocation/entry audit errors are immediately made sticky. The patch scope encloses actual `answer_fixture` exit, not just its yield body.
- `_request` is called unchanged before its selected cleanup object/task is retained. Native `_request` returns the real owner and gates its coroutine (`operation_handoff.py:677-718`), so registration occurs before the caller's wait. Repeated observation does not duplicate an existing database task. No task-name inference, synthetic task or lifetime reset is introduced.
- `_check_answer_capture:167-175` handles setup error, missing/pending owner, actual task exception/cancellation via `result()`, and native `_Result.error`. It does not infer successful cleanup from a done task. Its own secondary audit errors are retained and attached to an already escaping primary using `BaseException.add_note` rather than overridden hooks.
- The receipt diff changes one fixture call only. All receipt decision parameters, full SQL/authentication/accounting/privacy/count/retry assertions, real lifecycle installation and positive ordinary-close/finally assertions remain byte-identical. The later Gate B/D completion boundary is neither implemented nor weakened; focused reopen is not whole-module or positive-close acceptance.

## Frozen hashes independently checked

```text
tests/integration/search/test_search_status_answer_shells.py 97c52d664e022055186d6ecb9aeb94ae489badddc2bf46346d2c79322c65d218
tests/integration/search/test_search_receipts.py 348d63e73fefdb5c5b98bf2a65df193577ab5257ed7fd327eed2597610915b25
tests/fixtures/search_answer_path.py 28668eec4c7585288097fa3fdb8a1a90edc0f868bac956f04d9848c715b6b754
tests/fixtures/search_subject_capture.py a80e9f94b55926692d0b05f18d44e9b1ea7e3fe47535c4d0853d1489f4d6182b
tests/integration/search/test_search_status_workflow_shell.py 0a8f83982df791baf6141138e93f182f0093b1cd0b744cce6b79e47a05a05fc8
```

The last three match the accepted unchanged anchors. Correct R1/R2 and qualify their exact exceptional behavior before claiming the complete captured adapter contract; ROOT owns any additional source/test release and all runtime.
