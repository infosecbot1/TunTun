# Async Task 2 review v2

## Scope and verdict

**Spec: approved. Quality: approved for Task 2 integration.** The v1 Important/P2 partial-runtime ownership finding is resolved. No additional blocking findings emerged from the v2 package review.

Reviewed `async-task-2-brief.md`, `async-task-2-report.md`, `async-task-2-review-v1.md`, `async-partial-runtime-fix-report.md`, and the exact pre-task baseline in `async-task-2-review-v2.diff`, with current source and tests for line verification. The reviewed HEAD remains `f779ee813929fdcf142d4adc681d2704c83f3a09`. The current composition and partial-runtime regression hashes exactly match the repair report's frozen hashes.

The requesting-code-review skill's spec, quality, error handling, lifecycle, and regression criteria guided this independent review. Task 1 is the independently approved prerequisite; its worker/drain implementation was inspected only to confirm Task 2's usage assumptions. Task 3's assembly/promotion repair is outside this verdict. Root retains final integration review and testing responsibility.

## Strengths and resolved finding

- **Retained partial ownership:** `scripts/release_ceremony_composition.py:1158` registers the engine owner before key loading. Line 1164 attaches the returned factory before identity or action-memory construction. The construction error is retained and re-raised at line 1193. Successful promotion removes the partial owner at line 1198 and registers the complete runtime at line 1130 while the same registration lock remains held (line 1127).
- **Truthful cleanup ordering:** `_PartialReleaseRuntime.aclose` at `scripts/release_ceremony_composition.py:156` closes and checks the factory before engine disposal, annotates the original construction exception when cleanup fails, and only marks the runtime closed after successful cleanup. It avoids synchronous construction-time event-loop entry and does not reset factory ownership. Existing composition cleanup retains failed runtime registrations at lines 442 and 505 and retains terminal close failures at lines 454 and 472.
- **Targeted regression coverage:** `tests/integration/storage/test_release_partial_runtime_lifetime.py:77` covers failures during key loading, identity construction, and action-memory construction in both synchronous and active-loop callers using actual factory instances. It checks primary exception identity, no early disposal or loop binding, eventual factory-before-engine closure, and executor shutdown. The cases at line 126 separately check factory/engine cleanup failure, retained registration, original-error notes, truthful open state, and repeated-close failure retention.
- **Original Task 2 behavior remains intact:** the owned exact-type async boundary still invokes the synchronous gate over raw evidence; one worker owns lazy graph creation, verification, and subgroup cleanup. Composition admission seals registration, shares async cleanup, and attempts all resource classes in the required order. Runtime shutdown preserves wrong-loop errors. Read-only P1R0 construction does not require the approval passkey file. Action flows close their runtime on the execution loop and preserve primary operation errors; latency shutdown closes its Runner after dependency failure.
- **Supplemental tests exercise meaningful boundaries:** the signed two-child test uses actual family signatures, schema validation, repeated current-consent SQL reads, revocation, and assertions that denial precedes further owner approval/signing. The mixed tests use actual selected persisted latency/adult-review receipt chains and assert stable read/cleanup loops, current-authority denial, and closure. Their unrelated doubles are explicitly disclosed.

## Findings

### Critical

None found.

### Important

None outstanding. The v1 P2 is resolved by the retained partial owner and focused regressions described above.

### Minor

None that warrants expanding this task.

## Validation and limits

No test suites were rerun, as requested. Source inspection resolved the reviewed lifecycle uncertainty; no additional synthetic probe was necessary. Read-only hash and HEAD checks independently confirmed the frozen repair artifacts. The only file written by this review is this report; no source/test changes or git writes were made.

The repair report records 8 focused partial-runtime cases passing, then 46 focused composition/evidence tests passing, Ruff/format/compile checks passing, and only the three documented baseline `_draft_for_request` object-attribute mypy errors. Root also reports a 248-test matrix passing before the partial-runtime repair. Those are supplied execution results, not independently rerun claims. The existing LangChain pending-deprecation warning and baseline typing diagnostics remain disclosed limitations.

This verdict approves the bounded Task 2 implementation for integration. It does not establish the separate Task 3 repair, whole-project correctness, a complete production ceremony, or deployment readiness. No installs, network access, real database/secret/provider/hardware interaction, or release operation occurred during this review.
