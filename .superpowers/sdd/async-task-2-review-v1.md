# Async Task 2 review v1

## Scope and spec verdict

**Changes requested.** Reviewed the exact pre-task diff in `async-task-2-review-v1.diff`, the Task 2 brief and implementation report, and the supplemental mixed-runtime report. The worker-owned async gate, read-only P1R0 reader, operation-loop flow cleanup, and normal composition shutdown paths meet the intended design. Partial runtime construction still violates the explicit ownership/cleanup requirement described below.

Task 1's `SerialWorker`/`drain` implementation was read only to assess Task 2's calls and ownership assumptions; it is a separately reviewed prerequisite. Task 3 caller implementation was not reviewed. Additional source inspection was limited to the named factory construction, persisted-verifier cleanup, and synchronous raw-evidence gate contracts. No product/test/git mutation, installation, network access, real database, secret, Keychain, provider/model, hardware, or release operation was performed.

## Strengths

- `verify_evidence_set_async` requires the exact owned group before dispatch; its worker invokes the existing synchronous raw-evidence gate with the original arguments. It does not accept a supplied verified result or rewrite evidence parsing, binding checks, semantic gate order, or publication authority.
- The composition registers the lazy group before graph construction. The child composition is created on the worker, and group admission prevents overlapping verification. Cancellation uses the reviewed non-abandoning drain path.
- The signed two-child regression exercises actual signatures/schema validation and current-consent SQL reads, repeats the reads, then confirms revocation prevents subsequent owner approval/signing. Supplemental receipt tests cover real persisted latency/adult-review chains and stable owner-loop cleanup, with unrelated doubles clearly identified.
- `_ReleaseRuntime.aclose` now propagates wrong-loop failures and only disposes once the factory is proven closed. The real wrong-loop regression checks this behavior and subsequent owner-loop cleanup.
- Normal composition cleanup attempts groups, verifiers, and runtimes in order, retains failed registrations and terminal failures, and shares async close work. The shared action flow closes its runtime on the execution loop. The P1R0 read-only verifier no longer needs the approval passkey-response file.

## Findings

### Critical

None found.

### Important

**[P2] Retain ownership before a runtime constructor can fail after allocating its factory** — `scripts/release_ceremony_composition.py:1101` (registration at 1102; construction/error path at 1133–1164).

`_release_runtime` appends the runtime only after `_build_release_runtime` returns. If `build_task1_identity_container` or `build_sqlcipher_action_memory_runtime` raises after `build_task1_sqlcipher_uow_factory` has returned, the builder's exception handler disposes the engine directly, does not close the factory, and leaves no entry for the child/composition finalizer to clean. The newly introduced registration wrapper therefore does not cover this partial construction boundary. The exception body existed before this task, but keeping it behind late registration fails this task's explicit partial-construction and factory-before-engine requirements. It also permits an engine-disposal exception to replace the original construction failure.

A focused synthetic probe used the real `AsyncUnitOfWorkFactory`, a mocked engine/provider, and an injected identity-builder `RuntimeError` immediately after factory creation. No database was opened. After the error and `composition.close()`, the observed values were:

```text
events: [('dispose', False)]
registered_runtimes: 0
factory_closed_after_composition_close: False
factory_executor_shutdown: False
```

The probe explicitly closed the factory afterward. Fix by retaining the allocated engine/factory before subsequent construction can fail, or by adding an owned partial-construction cleanup path that closes the factory before engine disposal and preserves the primary error plus cleanup failures. Cover failure after factory creation, rather than only the current test's already-registered synthetic verifier failure. Do not reset factory loop ownership.

### Minor

None found that warrants expanding this task.

## Quality verdict and validation limits

The normal-path design and targeted integration coverage are sound, but the partial-construction gap should be fixed before approval. No other blocking finding emerged from this scoped review.

The reported suites were not rerun, per the review instructions. The sole new execution was the focused probe above, using the existing `.venv`; it completed successfully as a diagnostic and confirmed the finding. It emitted the existing `LangChainPendingDeprecationWarning` about `allowed_objects`.

The implementation report records 94 passing tests with one existing LangChain warning, successful Ruff/format/compile checks, strict typing success for the new async boundary, and three existing `_ProductionReleaseActionFlow._draft_for_request` object-attribute diagnostics with the correct `MYPYPATH`. These are reported validation results, not independently rerun claims. The three typing diagnostics are baseline limitations, not new findings here. The supplied regressions are boundary/lifecycle proofs with disclosed doubles; neither their results nor this review establish full production-ceremony or deployment readiness.
