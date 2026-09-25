# Async Task 2 implementation report

## Status

DONE_WITH_CONCERNS. Implemented the owned asynchronous evidence graph and composition lifecycle repair without git mutations, installs, network, real secrets, hardware, or release operations.

## RED evidence

- After adding `tests/integration/storage/test_release_evidence_async_lifetime.py`, ran:
  - `.venv/bin/python -m pytest -q tests/integration/storage/test_release_evidence_async_lifetime.py`
  - Result after correcting an initial test syntax mistake: collection failed because `scripts.release_evidence_async` did not exist. This was the expected missing-boundary RED.
- Root-owned supplemental mixed persisted-receipt test ran before implementation:
  - `.venv/bin/python -m pytest -q tests/integration/storage/test_release_mixed_evidence_runtime.py`
  - Result: 2 failures because `scripts.release_evidence_async` did not exist.
- The preserved signed-family diagnostic established the original async approval failure before owner action. Root promoted it into `tests/integration/storage/test_async_p1r0_signed_family.py`; details are in `.superpowers/sdd/async-mixed-runtime-test-report.md`.

## Implemented behavior

- Added `AsyncEvidenceVerification(build_dependencies, finalizer)` and exact-type `verify_evidence_set_async(...)`.
  - One lazy `SerialWorker` owns graph construction, all synchronous gate calls, and cleanup.
  - A shared group rejects concurrent verification instead of silently queueing authority-bearing work.
  - Plain/prebound `VerificationDependencies` are rejected before evidence work.
  - Partial construction cleanup executes immediately on the worker. Failed cleanup remains retained in the group's terminal state.
  - Cancellation drains admitted verification before propagating.
- Added `ReleaseCeremonyComposition.async_release_verification_dependencies(...)` as a synchronous lazy constructor.
  - The outer composition registers only the async group before use.
  - A fresh child composition is created inside the worker and owns the evidence subgroup.
  - Child ownership is retained if cleanup fails.
- Added read-only `p1r0_receipt_verifier(...)`; it does not consult the approval passkey file.
- Added shared, owner-loop `ReleaseCeremonyComposition.aclose()` and strengthened synchronous `close()`.
  - Async close is one strongly retained task on its first loop; concurrent callers share it.
  - Registration is sealed when close is admitted.
  - Every owned group, verifier, and runtime is attempted; successful registrations are removed, failed registrations and terminal errors are retained.
  - Caller cancellation remains public while cleanup failures are retained as secondary context.
- `_ReleaseRuntime.aclose()` no longer suppresses wrong-loop factory errors, disposes an engine only after factory closure is proven, and does not claim closed after incomplete cleanup.
- `_ProductionReleaseActionFlow` closes family/P1R0 runtimes on their execution loop in all terminal paths. The latency flow now closes its Runner even if runtime cleanup fails. Primary operation/cancellation errors are preserved with cleanup failures attached.
- `PersistedLatencyDeviationReceiptVerifier.aclose()` is non-abandoning and its Runner is closed even when dependency shutdown fails.

## Test coverage added

- Actual SQLCipher child-consent graph with two children, repeated fresh reads, later real revocation denial, and terminal factory/transaction cleanup.
- Cancellation held inside the actual `ConsentService.require_current_in_uow` transaction; repeated cancellation remains pending while `_active_owner` is non-`None`, then drains before close.
- Exact borrowed-dependency rejection, overlap rejection, lazy construction, fresh child identity, same-worker partial-init cleanup, registration sealing, concurrent shared composition close, cleanup continuation, retained repeated-close failure, and wrong-loop runtime truthfulness.
- Actual family-review and P1R0 production flows assert their real factory closes before engine disposal; read-only P1R0 reopening succeeds after deleting the passkey-response file.
- Latency dependency failure asserts Runner closure.
- Root supplemental tests cover actual persisted latency/adult-review receipt chains, actual SQLCipher wrong-loop runtime behavior, and signed two-child family-trial verification through async P1R0 approval.

## GREEN and verification evidence

- Focused Task 2 + supplemental integration:
  - `.venv/bin/python -m pytest -q tests/integration/storage/test_release_evidence_async_lifetime.py tests/integration/storage/test_release_mixed_evidence_runtime.py tests/integration/storage/test_async_p1r0_signed_family.py tests/acceptance/test_release_ceremony_family_actions.py`
  - Result: `23 passed, 1 warning`.
- Expanded accepted lifetime suites:
  - `.venv/bin/python -m pytest -q tests/integration/storage/test_release_evidence_async_lifetime.py tests/integration/storage/test_release_mixed_evidence_runtime.py tests/integration/storage/test_async_p1r0_signed_family.py tests/acceptance/test_release_ceremony_family_actions.py tests/integration/storage/test_family_consent_release_runtime.py tests/acceptance/test_latency_deviation_approval.py tests/acceptance/test_release_action_approval.py tests/unit/test_release_async.py`
  - Result: `66 passed, 1 warning`.
- Final Task 2/caller/synchronous-gate matrix:
  - `.venv/bin/python -m pytest -q tests/integration/storage/test_release_evidence_async_lifetime.py tests/integration/storage/test_release_mixed_evidence_runtime.py tests/integration/storage/test_async_p1r0_signed_family.py tests/acceptance/test_release_ceremony_family_actions.py tests/integration/storage/test_family_consent_release_runtime.py tests/acceptance/test_latency_deviation_approval.py tests/acceptance/test_release_action_approval.py tests/acceptance/test_release_evidence_gate.py tests/acceptance/test_release_async_callers.py tests/unit/test_release_async.py`
  - Result: `94 passed, 1 existing LangChainPendingDeprecationWarning`.
- Ruff:
  - `.venv/bin/ruff check scripts/release_evidence_async.py scripts/release_ceremony_composition.py scripts/approve_latency_deviation.py tests/integration/storage/test_release_evidence_async_lifetime.py tests/acceptance/test_release_ceremony_family_actions.py`
  - Result: all checks passed.
  - `.venv/bin/ruff format --check ...` over the same files: 5 files already formatted.
- New boundary strict typing:
  - `.venv/bin/mypy --strict --follow-imports=silent scripts/release_async.py scripts/release_evidence_async.py`
  - Result: success, no issues.
- Correct source-path strict typing:
  - `MYPYPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/testing/src:packages/privacy_atomic/src .venv/bin/mypy --strict --follow-imports=silent scripts/release_async.py scripts/release_evidence_async.py scripts/release_ceremony_composition.py scripts/approve_latency_deviation.py`
  - Result: the three known baseline `object` attribute diagnostics in `_draft_for_request` remain; zero new diagnostics. The prior checkpoint baseline was five and this change removes the two old verifier-protocol diagnostics.
- Compile:
  - `.venv/bin/python -m compileall -q` over all five owned source/test files.
  - Result: exit 0.

## Owned changed files

- `scripts/release_evidence_async.py` (new)
- `scripts/release_ceremony_composition.py`
- `scripts/approve_latency_deviation.py`
- `tests/integration/storage/test_release_evidence_async_lifetime.py` (new)
- `tests/acceptance/test_release_ceremony_family_actions.py`
- `.superpowers/sdd/async-task-2-report.md` (this report)

Root separately owns the supplemental test files and report named above. No Task 3 caller source was edited here.

## Concerns / limits

- The one warning in test runs is the pre-existing LangChain pending deprecation warning.
- The correct-MYPYPATH strict mypy run retains three previously documented `_ProductionReleaseActionFlow._draft_for_request` `object`-attribute diagnostics. No suppression was added.
- Supplemental gate tests deliberately isolate unrelated evidence roles with explicit doubles; the signed-family test uses real family signatures/schema/SQL, while the mixed tests use real selected persisted receipt chains. These are lifecycle/authorization-boundary proofs, not a complete production release ceremony.
- Whole-project and deployment/release validation were outside this task and were not claimed or run.
