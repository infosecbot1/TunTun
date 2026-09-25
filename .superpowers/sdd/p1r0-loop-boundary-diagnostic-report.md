# P1R0 loop-boundary diagnostic — 2026-09-20

## Status

The previous goal turn made verified progress (two accepted repairs). This continuation adds dynamic evidence that changes the next repair scope. The goal remains active, not complete or blocked. No production code or existing tests were changed.

## Reproduction

```text
PYTHONPATH=. .venv/bin/python .superpowers/sdd/p1r0-loop-boundary-diagnostic.py
```

Exit0, with the existing LangChain pending-deprecation warning. This is a diagnostic that asserts known defects, not a passing repaired-feature test.

Observed:
- Synchronous positive control: the actual evidence gate opens a genuinely signed child trial and the production-created SQLCipher consent verifier accepts its real persisted grant.
- The same raw evidence through async approve_p1r0 fails with: family_trial semantic gate rejected: child_stage:guardian_consent.
- The actual trial verifier reached the persisted-consent boundary after the two review callbacks; the approval service, receipt verifier and signer were never invoked.
- The family verifier's factory was closed by its accepted owner-loop cleanup.
- A separate production-created runtime was bound by a real consent read, then closed from a different loop. It reported runtime.closed=True while factory._closed=False.
- The diagnostic deliberately retained that original owner Runner and then closed the actual factory on it. Factory shutdown was confirmed before disposing the test engine and removing the private synthetic temporary fixture. No executor was intentionally abandoned.

All data, key material and signed evidence were synthetic. No real release ceremony, provider, Keychain, model, camera or hardware was accessed.

Proof limit: the chain approve_p1r0 -> verify_evidence_set -> signed verify_trial -> production SQLCipher family consent is real. Existing bounded test doubles stand in for security, acceptance, soak semantic gates, family-review persisted receipts, and the unused final owner-approval service. This does NOT prove a whole real P1R0 ceremony or the entire production dependency graph. The source audit independently shows the production latency and family-review verifiers also reject active-loop calls, often before child consent is reached.

Initial harness attempts corrected a clock lacking the required monotonic method and an incorrectly guessed failure-label assertion. Neither was a product fix. Final runs consistently reproduced both defects. Diagnostic Ruff check, format check, compilation and diff checks pass after format-only refinements.

## Ownership conclusions

Read p1r0-dependency-ownership-audit.md for exact source references. All three synchronous evidence dependencies own retained Runners. The async approval flow and its async persisted receipt bridge have additional lifetimes that must be covered; moving only the evidence gate to an unowned thread is insufficient.

Important scope distinction: this environment's asyncio.Runner.close calls shutdown_default_executor before returning. Thus the ordinary outer CLI asyncio.run adds a default-executor join on teardown; this report does NOT claim an observed CLI engine-disposal race solely from bare to_thread. That eventual outer-loop teardown is not a function-level ownership guarantee for independently awaited approve_p1r0/verify/aclose calls. The wrong-loop factory shutdown defect was demonstrated separately and does not depend on that race hypothesis.

## Design choice pending

A nonblocking user question asks whether to preserve the async API (recommended) or switch to a synchronous outer ceremony. Preselected UI answers are not approval. The brainstorming review gate requires design approval before production implementation; the diagnostic investigation is complete and may inform that approval. No approved implementation plan is claimed.

Recommended direction:
- Preserve async entry, with an explicitly owned serial execution boundary for the whole synchronous evidence graph, including creation/admission, use and closure of its Runners.
- Complete exact raw-evidence verification before proposal, owner/passkey action, consumption or signing. No caller-supplied success object bypass.
- Do not abandon submitted work on cancellation. Drain despite repeated cancellation, retrieve terminal errors, complete owned cleanup, then propagate cancellation without advancing authority.
- Keep the approval flow's factory closure on its own event loop before it exits, and cover the persisted P1R0 receipt bridge as well as evidence verification.
- Preserve same-loop factory guards, fresh consent reads, exact candidate/receipt binding and existing CLI/schema contracts.
- Make resource ownership explicit; reject incompatible already-bound or concurrently shared borrowed graphs rather than silently migrating their ownership.
- Test real storage lifetimes on success, denial, unused construction, worker failure, repeated cancellation and close failure. Assert factory/executor/transaction/Runner closure, not only runtime.closed.

Alternative: a synchronous outer orchestrator that always verifies before a private async approval phase. This avoids the new evidence worker but changes the current exported async callable and still requires approval-flow and receipt-bridge cleanup repairs. A fully async conversion of every evidence verifier is coherent but substantially broader.

Before implementation, the chosen design still needs concrete composition resource-group/API ownership details, a written implementation plan, failing regressions, independent review and root verification. Do not weaken accepted guards as a workaround.

## Preservation

All17 accepted child-trial storage hashes and all3 accepted family-runtime hashes remain unchanged. The inspected approval, release-action, latency, evidence-gate and SQLCipher factory production files have no diff. HEAD remains f779ee813929fdcf142d4adc681d2704c83f3a09 and index is empty. No install/new environment, external network, staging, commit, deployment or activation.
