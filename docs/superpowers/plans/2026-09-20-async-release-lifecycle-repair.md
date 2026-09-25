# Async release lifecycle repair implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox syntax for tracking.

**Goal:** Preserve async approval, assembly and publication verification while making persisted verification and cleanup serialized, cancellation-drained and owner-loop correct.

**Architecture:** An internal SerialWorker confines synchronous evidence work to one thread and provides non-abandoning async calls and shared terminal cleanup. An AsyncEvidenceVerification group owns a fresh child composition on that worker; borrowed VerificationDependencies are rejected by the async helper rather than silently adopted. Persisted action receipt verifiers own a separate worker from first use. Outer composition aclose handles flow runtimes on the caller loop before it exits.

**Tech Stack:** Existing Python .venv, asyncio, concurrent.futures, pytest and synthetic SQLCipher.

**Completion:** accepted on 2026-09-20 after277 root tests and clean independent task/integration reviews. See .superpowers/sdd/async-repair-checkpoint.md for exact evidence, baseline typing limits and remaining project gates.

## Global Constraints

- Existing .venv only. No installs/new venv/external network.
- No staging, commits, reset, clean, reclone, push, merge, deployment, activation, actual release/tag/publication.
- Preserve all pre-existing dirty work. Local edits via apply_patch; exact backups with cp allowed.
- No real DB/secrets/Keychain/providers/models/camera/hardware. Private temporary real SQLCipher DBs and synthetic keys allowed.
- Preserve exact raw-evidence gate ordering, receipt/candidate bindings, current consent revalidation, synchronous sibling CLI contracts and manual publication authority.
- No successful consent authority cache, public supplied VerifiedEvidenceSet bypass, factory loop reset, expiry policy change or public ceremony change.
- Cancellation drains admitted work, retrieves its outcome, then propagates before authority advances. Repeated cancellation cannot interrupt cleanup.
- Close factories before disposing engines and closing owning loops. Cleanup attempts all owned resources and retains failures.
- Changes are uncommitted against the exact working-tree baseline at f779ee813929fdcf142d4adc681d2704c83f3a09.

---

### Task 1: Serial execution primitive and persisted receipt lifetime

**Files:** Create scripts/release_async.py and tests/unit/test_release_async.py. Modify scripts/release_action_approval.py. Add tests/integration/storage/test_release_receipt_async_lifetime.py. Existing receipt tests are regression consumers.

**Interfaces:**
- Produces `async def drain(awaitable: Awaitable[T]) -> T`: retain task/future, repeated shield, retrieve terminal outcome, propagate recorded cancellation with secondary failure preserved.
- Produces `SerialWorker(finalizer: Callable[[], None])`, `call(operation: Callable[[], T]) -> T`, `async acall(operation: Callable[[], T]) -> T`, `close() -> None`, `async aclose() -> None`.
- One lazy ThreadPoolExecutor(max_workers=1). Atomically admit ordinary jobs until close seals admission; a single retained finalizer future runs after admitted jobs. Finalizer and executor shutdown attempted on every path. Reentrant worker calls reject rather than deadlock. Sync call/close reject an active event loop before submission.
- All action verifier sync and async Runner access uses its own SerialWorker, including never-used close. Keep _runner inspectable and existing authorization code unchanged.

- [x] Write worker RED tests with threading.Event gates: repeat cancellation stays pending until release; cancellation plus worker error retrieves outcome; FIFO serialization and identical thread identity; close racing pending job waits; close seals later admission; concurrent close shares one finalizer; finalizer failure still joins executor; reentrant and active-loop sync calls reject before execution.
- [x] Run `.venv/bin/python -m pytest -q tests/unit/test_release_async.py` and record expected missing-feature failures.
- [x] Implement SerialWorker/drain and receipt integration; preserve Runner.close in a finally even when factory close raises, preserve primary failure.
- [x] Promote real receipt diagnostic into pytest regressions using _executed_release_authority: actual reload delegates before event hold; cancel twice, verify task pending while transaction held, release, assert cancellation and clean transaction; concurrent verify/close; sync→async calls retain same worker/loop; denial/failure and unused close.
- [x] Run `.venv/bin/python -m pytest -q tests/unit/test_release_async.py tests/integration/storage/test_release_receipt_async_lifetime.py tests/acceptance/test_release_action_approval.py`; Ruff/format/compile changed files. Report RED/GREEN, no commit.

Test boundary pattern:
```python
verification = asyncio.create_task(verifier.verify(receipt_id, binding, approved_at))
await entered.wait()
verification.cancel()
await asyncio.sleep(0)
verification.cancel()
await asyncio.sleep(0)
assert not verification.done()
worker_loop.call_soon_threadsafe(release.set)
with pytest.raises(asyncio.CancelledError):
    await verification
assert factory._active_owner is None
await verifier.aclose()
assert factory._closed
assert verifier._runner is None
```

### Task 2: Owned async evidence graph and truthful composition cleanup

**Files:** Create scripts/release_evidence_async.py and tests/integration/storage/test_release_evidence_async_lifetime.py; modify scripts/release_ceremony_composition.py and scripts/approve_latency_deviation.py; extend tests/acceptance/test_release_ceremony_family_actions.py only as necessary.

**Interfaces:**
- Consumes Task1 SerialWorker/drain.
- Produces AsyncEvidenceVerification with worker-owned lazy fresh graph construction and `async verify(paths, schemas, registry, version, commit, now) -> VerifiedEvidenceSet`, `close()`, `async aclose()`.
- Produces `async verify_evidence_set_async(paths, schemas, registry, version, commit, now, dependencies: AsyncEvidenceVerification) -> VerifiedEvidenceSet` with exact owner-group validation, dispatches existing sync gate over raw evidence.
- Composition `async_release_verification_dependencies(current_candidate=..., now=...)` returns registered group. Construct a fresh child composition on group's worker from existing trusted config/raw; child owns only evidence resources, closed on same worker. Do not transfer already-created graphs.
- Composition `p1r0_receipt_verifier(current_candidate=...)` builds read-only persisted verifier, no approval flow/passkey file.
- Composition `async aclose()` first drains groups and persisted verifier close, then closes remaining runtimes on this caller loop; sync close preserves guard and complete cleanup attempts.
- _ReleaseRuntime.aclose must not swallow wrong-loop errors or mark/dispose an open factory. Verifier-owned factories closed elsewhere allow engine disposal only once proven closed. Shared _ProductionReleaseActionFlow closes its runtime on execution loop in finally, covering P1R0 and synchronous family review; preserve primary exception/cancellation. Unused flow runtimes are closed by composition.
- Latency close guarantees Runner.close on dependency shutdown failure and async close is non-abandoning; owned graph serializes latency use.

- [x] Add RED real signed family + SQLCipher tests based on diagnostic: async helper succeeds with two children and repeated fresh reads, mutation revokes later verification, sync accepted guards still hold. Reject plain borrowed dependencies before work.
- [x] Add owner-loop and all-resources cleanup RED tests: success, malformed evidence, construction partial failure, repeated cancellation in held read/close, wrong-loop runtime doesn't dispose/lie, cleanup failure does not skip remaining resources.
- [x] Run focused new tests to capture defects before production edits.
- [x] Implement group and composition lifecycle according to interfaces. Registration precedes lazy construction; partial construction stays owned until cleanup. Group rejects calls after sealing close.
- [x] Run new tests plus accepted family runtime and composition tests, latency approval tests; lint/format/compile. Report exact evidence and limitations.

### Task 3: Connect async callers and production CLI ownership

**Files:** Modify scripts/approve_p1r0.py, scripts/assemble_release.py, scripts/release_gate.py; extend tests/acceptance/test_p1r0_approval.py, tests/release/test_candidate_assembly.py, tests/release/test_release_gate.py; add focused tests/acceptance/test_release_async_callers.py if needed.

**Interfaces:**
- Consumes Task2 async helper/group and composition async factory/aclose/read-only receipt verifier.
- approve_p1r0 awaits async helper over exact raw inputs before request/approval/consume/signing.
- Assembly/publication default evidence resolver selects async helper; injected sync/async verifier support remains.
- CLI approval setup/use/cleanup runs inside one async scope, synchronous outer command only asyncio.run plus output write after successful scope.
- Assembly context builder becomes async, cleanup callback is async; both setup failure and command terminal cleanup use drain. Preserve primary operation errors with cleanup failures retained.
- Publication driver parses candidate version/commit using existing validated parser, composes exact async evidence group and read-only receipt verifier; removes object fallbacks, verifies configured schemas/registry where other CLIs do, and always awaits aclose. No actual command/publication run.

- [x] Write RED default caller/context wiring and cancellation ordering tests, no supplied VerifiedEvidenceSet acceptance. Denied/cancelled evidence must record no owner action/signing/output.
- [x] Run focused tests to confirm pre-fix failures.
- [x] Implement minimal caller wiring and cleanup changes; keep frozen descriptors and temp snapshots open until non-abandoning helper returns.
- [x] Test setup failure, success, verification failure, repeated cancellation and cleanup failure on each real driver scope using synthetic dependencies; default raw-gate plus real persisted SQL tests from Task2 establish actual boundary.
- [x] Run all release/P1R0/assembly/publication focused tests plus lint/format/compile. No actual CLI release operation.

### Final verification

- [x] Independently review each task diff against before copies, not HEAD (pre-existing dirty work).
- [x] Run combined release evidence, receipt, family, latency, assembly/publication and storage tests; check typed modules where feasible and explicitly compare existing mypy baseline.
- [x] Recheck prior dirty hashes, HEAD/index and final changed-file hashes; record only authorized deltas.
- [x] Update recovery handoff and progress with results and remaining broader project gates. No whole-project completion claim.
