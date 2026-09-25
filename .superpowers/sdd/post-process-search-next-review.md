# Post-process search next design — independent source review

**Verdict: accept the preparatory same-owner design direction, with the concrete implementation boundaries below.** The complete interrupted-search singleton remains unimplementable as a faithful terminal-success path with the currently available production writer. This is not a blocker to a separately bounded capture/session/native-drainage slice. No unseen implementation or runtime is approved by this review.

Reviewed `post-process-search-next-design.md` at SHA-256 `fc6a22d51f83ae0b1bdc660822b31ac0673157c82fd2e3d0e470d1deb1584489`, the linked custody/process-only designs, controlling audit/status and capture-fixture provisions, and actual sources listed below. Source/artifact reads only; no Python/import/runtime, lease acquisition, Git, network, cleanup or source edit occurred. Only this report is added.

## Spec findings

1. **No second native owner is necessary or proposed.** The current `owner_lockout_support.py:2081` branch already supplies the one identity-base factory, real accounting guard, keys and owner rows, while the process binding retains the same original lease/database/epoch. `owner_lockout_custody.py:229` acquires before the main engine; `:489` is the sole terminal factory/disposal/unlink/release chain. A new opt-in capture aggregate/view can add ownership roots before its first await without another engine, factory, SQL executor, lease acquisition or closer. Keep `search_identity_inputs` and its early `factory` rejection (`:223`) unchanged. The new view is not a family qualification or a production identity source.

2. **The interrupted-producer gap is real, not just a stale signature.** `search_status_repository.py:282` enforces a null audit reference; `:903` supports active-body transitions and receipt-preserving closes, not failed/interrupted production; `:2140` rejects those terminal phases without their approved audit proof. `status_writes.py:807` checks cleanup cause/source consistency but does not authenticate an audit event. `_prepare_finish` at `:2106` requires a genuine terminal source and cause acknowledgement. `operation_handoff.py:1086` currently finishes through `_complete_receipt`; absent completion produces `search_status_pending_recovery` and a tracker fault. Changing a Literal, passing `"CLOSED"`, obtaining `lease is None`, or making a task return normally is not the missing terminal evidence.

3. **Existing approval boundary is accurately retained.** `search-status-plan-draft.md:41,249,326`, `search-status-task3-design-acceptance.md:16`, and the still-unapproved `owner-audit-lineage-decision-proposal.md` require the authenticated per-event source contract and actual producer. The recorded approval checkpoint says the three major choices were already asked once and remain unanswered. This review neither repeats that request nor infers approval. The audit-source Gate B is distinct from the fixture's terminal native/unlink ordering gate; satisfying one cannot satisfy the other.

4. **The original revocation oracles are represented faithfully.** The original singleton (`test_subject_revocation_handlers.py:967`) genuinely requires: both tasks live before and immediately after commit; real subject-worker drain `1`; target cancellation with unrelated task surviving; cancellation counts `0`/`1`; exact ambiguous/finished provider row and settled/finished reservation row at the booked ceiling; exactly one ledger row; then subject drain `0` and target count `0`. The proposed active generation-1 target before capture followed by an actual generation-2 revocation is necessary for the current start authority (`search_status_repository.py:465`). It does not authorize changing those assertions, turning the target into the fixture owner, replacing ambiguous settlement with a successful call/receipt, or substituting denial coverage.

## Concrete implementation requirements / omissions to close

### A. Preserve the task-factory precondition of the observation seam

The proposed seams are real and useful, but their correctness has an explicit precondition: `observe_borrowed_cleanup_tasks` (`search_subject_capture.py:1310–1385`) requires the running loop's task factory to be `None` before delegating construction and retaining returned tasks. An eager/custom factory can execute or remove a task before a post-return observer roots it. The new capture extension must carry forward that pre-side-effect rejection, or supply separately reviewed evidence for a different observation mechanism. Do not silently drop this check, replace the loop factory, or infer successful ownership from empty live registries.

The actual manager and coordinator shield children (`manager.py:238,325`; `turn_coordinator.py:498,514`) and remove completed tasks from their maps/sets (`manager.py:640`; coordinator `:644,657,858`). Therefore the proposal is correct to retain actual returned manager/barrier/reconciliation/background tasks independently through final proof, including safety retries and task-factory fallback errors. A terminal outer waiter alone is insufficient.

### B. “Task result retrieved” must include structured cleanup failure

For manager/barrier tasks, validate the genuine semantic result as well as completion, as the borrowed closer already does (`search_subject_capture.py:1411–1428`). For handoff cleanup this is stricter: `_capture` catches failures and **returns** `_Result(error)` (`operation_handoff.py:1018`), and `_wait` propagates `settlement.result().error` (`:1035`). A successful `task.result()` call can therefore still contain a failed cleanup. Retain the exact cleanup owner, settlement, setup error and fallback driver before `finish` clears `record.cleanup`; prove their actual terminal/error state. Do not use only `done()`, `exception() is None`, record phase, or the cleared record field.

This is an implementation precision requirement, not a demand to start handoff cleanup in the initial capture-only slice.

### C. Make the initial witness's capability boundary explicit

The smallest positive preparation can create a real subject capture/session and prove real session/context/native drainage **without beginning an owned search operation**. That path does not depend on the audit terminal producer. If a later preparatory witness instead begins an operation and deliberately leaves durable status nonterminal, it must be expressly limited to the established native-drainage contract; it cannot call the currently failing production cleanup and discard its error, manufacture a terminal status, or pass the borrowed closer's explicit non-null-record rejection (`search_subject_capture.py:1387–1394`).

`close_search_subject_capture` (`:304–377`) is precedent for limited body/session drainage, not a replacement for full operation completion. Its approved plan expressly excludes `handoff.finish`/durable cleanup claims. Its successful return also does not replace the new same-owner gate's independent retained-child checks. Correlate pre-return `_CAPTURE_FIXTURE_CUSTODY` entries by the exact view, keep setup errors in ordinary custody, and preserve the process lease/common finalizer ordering. A complete positive original singleton still requires the genuine interruption producer.

### D. Preserve task ownership and settlement ordering in the later singleton

The proposal correctly distinguishes a genuine body handoff from transferring a native original. `begin/check` bind the actual task (`operation_handoff.py:808–844`); `publish_plan/answer` provide the real suspend/resume transfer (`:846–877`). The cancelled producer must own its record and release its registration in its own finally. Both task constructions and readiness waits need the enclosing cleanup scope; every returned task must be retained and joined, including a first task when second-task construction fails.

The new source producer must not make a cleanup validator require the target to remain currently active after genuine revocation. Existing start validation is current-subject validation; cleanup needs captured/durable source identity and actual commit/exit acknowledgements, not recapture, profile resurrection, owner-pointer mutation or another subject.

## Subject versus route outbox: verified distinction

`container.py:4728,4781,4787` composes two distinct workers/signals. `ProviderRouteRevocationHandler._apply` (`subject_revocation_handlers.py:318`) cancels matching tasks and then awaits actual reconciliation; this is the original subject worker's settlement evidence. `SearchRouteTurnLifecycle.close_owned_turn` (`route_authorization.py:607`) separately schedules a route revocation event after its genuine mutation, including the sent-authority case with empty revoked IDs (`status_writes.py:2594`). `SearchRouteRevocationWorker` (`route_authorization.py:368–409`) separately cancels/reconciles/completes that queue.

Consequently a route event does not itself alter the original subject-worker second-drain count. The design correctly requires separately rooted/drained route cleanup and no duplicate charge. The later executable proposal still needs an exact retained ordering dependency so an early handoff/session/route cleanup cannot settle first and replace the original subject-worker oracle. Do not solve that race with a no-op route effect, a fake completed cleanup result or a merged worker count. No such workaround is proposed here.

## Other checked compatibility details

- Existing-subject capture (`search_subject_capture.py:399`) uses the supplied real profile and consent services, real session/provider/source and SQL current-subject capture, but currently hardcodes `_Budget`/`_Reachy`. Passing the accepted real budget guard through a narrow explicit constructor seam is sound; retain the already-approved synthetic Reachy limitation, not a hardware/safety claim.
- Its internal `task1_test_identity_keys()` has the same deterministic material/key IDs as `case.keys` today (`tests/identity_support.py:157`; support `:1941`). This is not a current decryption blocker or reason to create another key provider. An executable helper should preserve that exact mapping (or explicitly accept the same case key bundle) rather than silently assume unrelated keys.
- `SearchBudgetService.reserve_one_call` (`consent_budget.py:78`) and `_SqlSearchRoutePersistence.persist_issued` (`container.py:1781`) are the real current ownership-aware writers. The old plain `reserve(web_search)`/two-argument route persist cannot be copied unchanged.
- Closed SQL callbacks must materialize exact builtin values inside the worker. Actual production originals remain factory-observed and task-owned; no engine-shaped proxy, Row/cursor transfer, new shutdown path or cross-task original close is needed.
- `_NoResources` (`tests/fixtures/search_status_owned.py:109`) is a denial tripwire, and `_ScriptedCleanup` (`test_search_status_bridge_transactions.py:1535`) explicitly supplies mechanics-only evidence. Neither can supply a genuine positive terminal cleanup for this migration.

## Conclusion and evidence limit

No concrete product/authority choice or second native lifetime blocks the narrowly described capture/session extension. Close A–C explicitly in its implementation proposal and test the finite partial-setup/child-failure gates before claiming native acceptance. D and exact route/subject ordering remain requirements of the later original-singleton proposal. The audit-backed interruption producer and its previously unanswered Gate B contract remain required, separately outstanding work. No complete-search, installed/home, provider/robot, runtime-pass or broader-goal completion claim follows from this review.

All eleven non-target source pins listed in the reviewed design were freshly checked and match, including capture `ec8a488e…`, handoff `7cd170e1…`, bridge `8efffa75…`, repository `45ab85f3…`, manager `94894798…`, coordinator `977cae84…`, controlling design/plan `7547f32f…`/`53212185…`, Task 3 acceptance `d574839c…`, audit proposal `8cad27af…`, and capture-fixture plan `8dd01442…`.
