# Bounded activation policy worker-boundary repair

## Evidence and authority
The full installed offline PTT test fails before provider access when the real
SqlOpenAISpeechActivationPolicyGuard.require_current returns its method-bearing
OpenAISpeechActivationPolicySnapshot through real AsyncUnitOfWork.run_sync.
The strict repository result snapshot rejects this with _RejectedDeferredResult;
the guard converts it to PermissionError. Pure _reject_worker_result(snapshot)
also confirms the shape incompatibility. User authorizes small repair decisions.

## Owned files
- apps/core/src/tuntun_core/services/providers/openai_speech_activation_commissioning.py
- New tests/integration/storage/test_openai_speech_policy_worker_boundary.py
- .superpowers/sdd/installed-ptt-policy-boundary-report.md

Do not edit any other files, especially the two active rehearsal agent files.
These source/new test paths were not among the154 pre-existing dirty files.
Use existing linked worktree and .venv only. No git mutations/installs/network/
listeners/subprocesses/real databases/Keychain/hardware/provider calls.

## Required work
- Diagnose using source and existing working data-only worker handoff patterns.
- Write and run a focused real async SQLCipher UOW regression reproducing valid
  current policy rejection before editing production. Use private migrated test
  DB, synthetic keys/runtime identity and real ProviderReviewStore, not a fake
  run_sync or a stub policy result. Capture RED.
- Minimal fix: return validated immutable/data-only policy fields across worker
  boundary, reconstruct the exact public policy snapshot after handoff. Keep
  validation, paired review equivalence, current runtime identity, rollback,
  cancellation and fail-closed error behavior. Do not loosen repository_facade
  inspection or remove snapshot validation/methods. No architecture expansion.
- Regression asserts exact returned policy values/commitment, no open UOW or DB
  ownership after cleanup, and invalid/expired review still fails closed. Reuse
  existing fixture helpers where appropriate. Preserve cancellation behavior;
  add a focused case if existing coverage does not prove it.
- Run regression and existing activation commissioning/review nearby tests,
  scoped Ruff/format, strict type check of changed production module if feasible.
- Inform root and installed_ptt_rehearsal_impl as soon as minimal repair is on disk
  and focused GREEN so full rehearsal can continue. Keep own files stable for review.
- Report commands/results, RED/GREEN, hashes, limitations. No completion claim
  about physical home play or whole project. Return for independent review.
