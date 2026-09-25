# Approval cancellation candidate — independent source review

**Final SPEC and source-quality verdict: ACCEPT for revised candidate `ce59c97968040ef7d238fa64401a008ad76053b2875ab82b92d7381afacbbd4a`. R1 is resolved by explicit fail-closed retention.** No Python/import/static/runtime/native/source-code operation was performed. The exact base phase and complete ordinary helper remain separately reviewed prerequisites; this review does not report either cancellation case as passing.

Reviewed complete candidate `approval-action-memory-cancellation-proposal.md` SHA-256 `c71a4560c5a8700c322da9175016e6350da99b29cdd9f358a9f0bf5e3aeabba9`, design `799111f0b04d51ffd3848b0ecf45d151f106505fe1c2d8725be2474408e46734`, and original producer `e033346f60bd761632d523a793e001430c6972bc2bafc8d617dab0d66c8668c0`. Candidate's new exact base prerequisite supersedes the older design's provisional guest-base/False composition discussion.

## Successor review — R1 resolved

I read the complete revised proposal, not just its correction note. It now constructs and roots the actual stage coroutine locally before attempting `_tracked_worker`, records `creation_attempted`, and detects any no-return creation attempt before `patch.undo`. Such a path raises the local unresolved-ownership cleanup error and retains the exact coroutine, read-only `getcoroutinestate` observation, patch, error list and cleanup exception in the existing custody error record. The unexpected creation exception remains the primary; the cleanup retention is noted without replacing it. It neither closes an ownership-unknown coroutine nor equates `CORO_CREATED` with no adoption. Existing owner finalization therefore cannot accept the unresolved state.

Before creation is attempted, partial patch/service-coroutine construction failure still reaches safe undo because no stage coroutine has been submitted. After a task has actually returned, normal real settlement/proof remains unchanged. The state inspector is the standard read-only `inspect.getcoroutinestate` over the actual coroutine returned by the unchanged async service method, used only diagnostically; it is not cleanup authority.

Independent text normalization removing only the added locals, explicit coroutine submission, no-return retention branch and two diagnostic fields recovers the complete prior candidate definition exactly. All original real-call/cancel/wait/read/assert/rollback semantics and both five-second constants therefore remain. There is still one public stage call, no direct `.close()`, no new fault matrix or task-factory recovery framework. The added inspector import is present. This resolves the bounded source-quality finding without making a runtime failure-control claim.

## Historical R1 on `c71a4560` — stage coroutine ownership absent on creation failure

The candidate passes `service.stage(draft, context)` inline to `lockout_support._tracked_worker`. That helper (`owner_lockout_support.py:216–219`) calls `asyncio.create_task(coroutine)`, appends the returned task, then returns; it does not close or retain its input if creation raises. On a pre-ownership task-creation failure, the candidate leaves `task is None`, releases the gate and undoes the patch, but drops an unclosed, never-awaited stage coroutine.

This is a concrete missing branch in the requested child-creation failure handling, not evidence of a native leak or a reproduced runtime error. With ordinary pre-scheduling failure no service original has opened, but the coroutine still needs deliberate ownership/closure. Keep the stage coroutine in a local and handle a provably unstarted creation failure without losing the original creation exception. Do not blindly close a coroutine when an unusual task factory may have started/retained it and failed without returning a task; either require the supported default task factory before creation or retain uncertain creation state fail-closed. Likewise do not interpret `task is None` as universal proof that arbitrary custom task-factory side effects did not occur.

The author and ROOT were notified. No new fault matrix, helper redesign or fabricated failure result is requested. A narrow revised candidate is sufficient; this review must be updated against that exact successor before code acceptance.

## Preserved original obligations

Read-only JavaScript compared the complete original definition and candidate:

- Same two namespace cases in `("action", "memory")` order, same context/draft/service selection and action-only real source attachment/commit.
- The class hook delegates the captured **actual** `put_request_in_tx` before loop notification. Actual repository code validates/signs/inserts evidence and updates the parent marker before the hook pauses.
- Exact `release.wait(5)`, `wait_for(entered.wait(), 5)`, `TimeoutError("evidence cancellation gate timed out")`, child cancel → native release → expected `CancelledError` sequence.
- Exactly one real public `service.stage(draft, context)` remains; neither namespace is changed to caller-owned `stage_in_uow`. The action and memory public services own their originals and commit only after the staged call returns.
- The entire original table-loop/count/assert/rollback block matches after removing the one new indentation level. It still checks both global tables, not filtered rows/deltas; no new audit-count assertion or source deletion is introduced.
- One outer canonical orchestration worker and one independently tracked service child. Its readback uses the same accepted factory only after successful child settlement/proof and patch restoration.

The candidate's extra callback try/except changes observation, not the method's result: actual errors are appended and re-raised. Real native `_terminal_call` may propagate cancellation with a callback failure only attached as a note; explicitly raising the recorded callback failure after actual task termination prevents treating a timed-out/failed gate as successful cancellation.

## Other lifecycle/error paths examined

**Partial patch installation.** The independent `pytest.MonkeyPatch` is created before the try and installation is inside it. With no child yet, undo on ordinary installation failure is appropriate. Undo failure roots the patch and actual cleanup exception through existing custody errors. It does not undo fixture allocation/native observers.

**Normal expected cancellation.** The real stage task is awaited to terminal state. Finally releases the gate again, invokes the existing bounded settlement, checks actual `task.done()` and per-worker original terminal release, then undoes the patch before readback. Expected cancellation is not recorded as an unrelated primary.

**Primary service/event/outer-cancellation failure.** Bare re-raise preserves the unexpected primary. Release precedes settlement on every entered finally path. The candidate does not add an unbounded gather or extend either existing ten-second canonical/settlement bound. Distinct completed child exceptions are consumed and retained diagnostically; hook errors retain their actual identity.

**Settlement failure with a primary.** Existing `_settle_worker` can append an error, leave its tracked record and return after adding a note. The candidate does not equate that return with release: it independently requires terminal child and original release. If either fails, it retains patch/worker/mutable callback-error list/actual cleanup error on an exception rooted in `custody["errors"]`, and does not undo or proceed to readback. This prevents ordinary owner finalization through existing error checks. If the child and originals genuinely released but settlement bookkeeping failed, a safe patch undo does not erase the separately sticky custody error/worker record.

**Cleanup failure without a primary.** The retained error is raised with the real failure as cause. With a primary it becomes a note while remaining in custody. No worker record is manually removed; no gate, quarantine or native resource is cleared. The error-held namespace is test retention only, not a new cleanup authority or success flag.

**Late callback visibility.** On ordinary terminal task completion the native callback has drained before the normal callback-error check. On an unresolved path the same mutable list is rooted by the retained record, so later callback failure cannot lose its sole test reference. Diagnostics do not falsely establish terminal success.

These source conclusions do not prove arbitrary custom task-factory behavior, successful native rollback or actual teardown; R1 makes the supported creation boundary explicit.

## Composition and evidence boundaries

The new `guest_identity_services_only_inputs` input must be consumed by the complete reviewed helper with original **`action_authorities_installed=True`**, actual full action-memory composition and ROOT's same-`case.clock`/forward-advance decision, before the first original. No second factory, fake repository, facade replacement, alternative authority, positive qualification or narrowed action-only runtime is accepted. The old `monkeypatch` fixture parameter is removed only because the gate uses an independent conditional-undo patch.

Dependency hashes confirmed by source reads:

| Source | SHA-256 |
| --- | --- |
| `tests/owner_lockout_support.py` | `06f6850fa97450e1c852e9872b4bb430363299ef4923c2ad462d8eeb093ae5c8` |
| `tests/fixtures/owner_lockout_custody.py` | `329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97` |
| `adapters/sqlcipher/async_unit_of_work.py` | `6a0fb07c17dc1297c222b8e721dae92d2bb173c622d546642bab6e29bc6e8963` |
| `adapters/sqlcipher/approval_evidence.py` | `6717ada64e6dd5f66886085158e9a856f2333909cec30b4cc7cbcbff9fb70cd4` |
| `services/actions/proposals.py` | `6c8ac85ae4cc7dcd2ee5f1e37fa15048ccd3d78c482752387ca45019ed0023d9` |
| `adapters/sqlcipher/local_memory.py` | `e946a276dc1d9f75253684e28c775342aa66fdff2f7c4701b5f01549583d9395` |

Short production paths are under `apps/core/src/tuntun_core/`. No runtime result or whole-batch acceptance is inferred from these pins.
