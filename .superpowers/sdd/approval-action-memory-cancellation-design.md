# Two-namespace approval cancellation: bounded custody design

Design only; no Python/source application, runtime, import or static execution. Scope is exactly `test_cancellation_after_actual_evidence_write_rolls_back_request[action]` and `[memory]`, together within the pending full-action-memory batch. Do not split out the action case or infer approval of the pending base composition.

## Original obligation and actual call chain

The unchanged source is `tests/integration/storage/test_owner_approval_evidence_producers.py:705–758`, SHA-256 `e033346f60bd761632d523a793e001430c6972bc2bafc8d617dab0d66c8668c0`.

Preserve both namespace values and original order of context creation, namespace-specific draft/service selection, and action-only `_attach` source issuance/commit. `_action(..., "budget")` retains five-minute expiry; `_memory` retains four-minute expiry, original synthetic memory source/claim metadata and exact original scope remapping. Neither synthetic context is genuine authentication or family qualification.

The class hook must call the captured actual `ApprovalEvidenceRepository.put_request_in_tx(self, tx, value)` **before** signaling `entered`. Actual repository code at `approval_evidence.py:277–311` validates parent scope/status, signs the actual request, inserts its evidence and updates the actual parent's format to 1. No existing request is seeded for this fresh draft. Therefore reaching the event follows actual successful write work, not a fake success or a pre-write cancellation.

- `ActionProposalService.stage` (`services/actions/proposals.py:384`) opens its own original, calls `stage_in_uow`, then commits. Its in-UOW path inserts the proposal, calls `put_request_in_uow` through `run_sync`, then appends the audit. The gate is before the outer commit.
- `LocalMemoryProposalService.stage` (`adapters/sqlcipher/local_memory.py:148`) likewise owns its original and commits only after staging. Its synchronous staging callback inserts the proposal and invokes the same `put_request_in_tx` at line 306. The callback cannot return its model until the gate releases.
- `AsyncUnitOfWork.run_sync` (`async_unit_of_work.py:373`) uses `_terminal_call` (line 167): it shields and drains the real native callback task, retains cancellation, and propagates it after callback completion. This is why cancellation of the service task does not authorize early patch restoration or factory close. The actual context-exit rollback must finish on that service task.

Original synchronization remains `asyncio.Event` for loop notification and `threading.Event` for native-callback release. Capture the actual running loop and use `loop.call_soon_threadsafe(entered.set)`; never set an asyncio event directly from the native callback. Keep `release.wait(5)` and its exact `TimeoutError("evidence cancellation gate timed out")`; keep the five-second entered wait. No timeout increase or callback substitute.

After entered, cancel the **actual public `service.stage(draft, context)` task**, set release, and require its awaited result to raise `asyncio.CancelledError`. Do not replace public stage with caller-owned `stage_in_uow`, cancel a wrapper before dispatch, inject a cancellation exception, or return an invented result.

After actual stage termination/release, one new owned read original retains the original two COUNT queries and their `== 0` assertions for `<namespace>_proposals` and `<namespace>_approval_request_evidence`, followed by explicit rollback. Do not narrow counts to a request, combine away assertions, delete the committed action source, or change read transaction ownership. Both scalar results are closed primitive data. The exact test does not assert audit counts or all-table emptiness; do not invent those oracles.

## Recommended choreography

1. Obtain the eventually reviewed full-runtime harness. Complete its canonical seed and action-only source attachment before installing the hook. The helper must expose the same accepted factory and both real services. No original is allocated by test setup outside the existing custody route.
2. Inside a tracked orchestration exercise, install a **test-local independent patch** capturing the actual class method. Preserve the hook's real call → loop notification → bounded native wait sequence. Do not use shared `monkeypatch.undo()`, which could remove fixture observers.
3. Create the service child with `lockout_support._tracked_worker(factory, service.stage(...))`, not raw `asyncio.create_task`. The observer in `owner_lockout_custody.py:90` records service-created originals with this actual allocating task, so per-child terminal proofs are meaningful. The outer exercise, if run with `_canonical_await`, is separately tracked; it cannot stand in for tracking the child.
4. Keep the original entered wait, actual child cancellation and release ordering, and the `pytest.raises(CancelledError)` oracle. Capture an escaping unexpected primary with `except BaseException` and re-raise it; expected cancellation consumed by `pytest.raises` is not an unexpected primary.
5. In every exit path, set the native `release` event **before** trying to settle the child. Use the existing `_settle_worker(factory, child, release, primary)` to cancel if necessary, wait with its unchanged ten-second bound, retrieve actual exceptions, prove that child's originals released and remove only a successfully settled tracked record. Do not place an unbounded `gather` ahead of this bounded settlement. A final gather of an already-terminal child can retrieve its result but supplies no independent release proof.
6. Restore the local class hook only after the actual child is terminal and `require_owner_originals_released(custody, worker=child)` succeeds. Then run the exact read/rollback assertions through `owner_original` on the same accepted factory. No factory close, second owner, injected factory or manual native cleanup is allowed.

The outer canonical ten-second bound remains unchanged. On its cancellation, its `finally` must release and settle the service child before propagating the primary. Starting setup before the fault exercise is permissible only through existing canonical setup calls; no changed SQL/commit semantics or longer deadline follows.

## Concrete cleanup trap requiring explicit candidate handling

`lockout_support._settle_worker` (`owner_lockout_support.py:222–242`) is not an unconditional success guarantee. On unresolved worker or terminal-release proof failure it appends the actual failure to custody errors, leaves the tracked record retained, and—if a primary exists—adds a cleanup note and **returns**. Consequently, unconditional lexical `with monkeypatch.context(): ...` exit would restore the hook even when that child is still live. That does not satisfy this task's restoration boundary.

The complete candidate must make restoration conditional on successful terminal and release proof, not merely on `_settle_worker` returning. Smallest local option: independent patch object with explicit undo after that proof, and a retained local failure record containing the patch/child if proof fails; root that diagnostic in the existing custody error path without changing any guard or clearing tracked workers. A reference on the retained exception is bookkeeping, not native cleanup authority. Do not register unconditional fixture teardown undo for this local patch. Any unresolved path must fail and retain custody, not proceed to readback or report cleanup success. ROOT must review that exact retention implementation before application.

Similarly, preserve a gate/callback failure if it races with cancellation: production `_terminal_call` can attach a worker failure as a note to the propagated cancellation (`async_unit_of_work.py:188–192`). A control must not treat an expected cancellation as evidence that a timed-out gate succeeded. The candidate should retain the hook's actual failure and fail after terminal proof if one occurred; it must not replace the original TimeoutError or suppress it. No new parameter cases are needed.

Useful existing patterns are `test_owner_overview_views.py:458–492` and `:662–723`: they patch locally, run actual services as tracked children, release gates and check real ownership. Their unbounded gather and primary=None cleanup are precedent for real child observation, **not** a template to copy unchanged for this stronger bounded/sticky failure requirement. `_canonical_await` (`owner_lockout_support.py:920–932`) settles only its own worker; it does not discover an untracked service child for this test.

## Composition choice boundary

Preferred conditional route is the parallel author's proposed existing `guest_identity_base` → actual `build_sqlcipher_action_memory_runtime` **before first original**, then canonical original owner/current-authority generation-7 seed, using the same factory/clock/key bundle. Both services must come from that real full builder, preserving original production composition coverage. This requires the author's full source review and ROOT's adjudication of the declared clock/key/label and `action_authorities_installed` differences; this cancellation design does not approve those choices.

Rejected shortcuts: existing action-evidence-only view plus a separately constructed memory service loses the original full-runtime coverage; retaining legacy `production` allocates a second uncontrolled factory/lifetime. The test-local gate itself needs no new shared fixture phase, production API or authority.

## Finite verification obligations for ROOT, after coherent review

- Exact two existing cases only; both reach the actual post-write hook, propagate actual cancellation, settle their service-owned original and preserve the two zero-count/rollback oracles.
- All original five-second gate/wait constants and existing custody settlement bounds remain. No fabricated missing-helper RED or legacy-runtime probe.
- Source checks preserve namespace parameters, draft/source sequence, original query strings/table choices/assertions/rollback and actual hook delegation. Check local hook restoration occurs before accepted owner finalizer on every successfully settled path; unresolved paths retain diagnostics and do not count as successful cleanup.
- Retain any actual callback, stage, timeout, rollback or teardown failure. No runtime result is claimed by this document, and no accepted full29 or HTTP scope is implied.

## Dependency pins

`tests/owner_lockout_support.py`: `06f6850fa97450e1c852e9872b4bb430363299ef4923c2ad462d8eeb093ae5c8`.

`tests/fixtures/owner_lockout_custody.py`: `329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97`.

`async_unit_of_work.py`: `6a0fb07c17dc1297c222b8e721dae92d2bb173c622d546642bab6e29bc6e8963`; `approval_evidence.py`: `6717ada64e6dd5f66886085158e9a856f2333909cec30b4cc7cbcbff9fb70cd4`.

`services/actions/proposals.py`: `6c8ac85ae4cc7dcd2ee5f1e37fa15048ccd3d78c482752387ca45019ed0023d9`; `adapters/sqlcipher/local_memory.py`: `e946a276dc1d9f75253684e28c775342aa66fdff2f7c4701b5f01549583d9395`.

Accepted cancellation examples `tests/integration/storage/test_owner_overview_views.py`: `fce4a44192a4f5c30b7564489aabf14bac4d73263e70aa90510f30c53076d36e`.
