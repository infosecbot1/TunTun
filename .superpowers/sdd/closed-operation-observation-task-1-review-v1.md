# Task 1 independent review v1

Spec verdict: **Needs fixes** — one required causal test is incomplete.

Quality verdict: **Needs fixes** — the same test issue below; no separate implementation defect found.

## Finding

- **P2 — Exercise the global waiter between completion stages.** `tests/unit/privacy/test_closed_operation_observation.py:102` through the late-child completion at line 107 run synchronously: the parent Future completes, its ticket is processed, the test asserts the waiter is unfinished, and the late child completes, all before the waiter can run again. Consequently the assertion at line 106 proves only that the test has not yielded; it cannot establish that a pending late child holds the global drain open. There is also no observation of the completed-parent/pending-ticket interval. The brief explicitly requires causal coverage of both intervals. Add deterministic scheduling/observation boundaries after parent completion before processing its ticket, and after attaching the child before completing it, establishing that the global waiter has had an opportunity to observe each interval and remains pending. Then complete/process the last obligation and obtain the proof. Use event/callback coordination or a bounded deterministic check, not an arbitrary sleep, and ensure the waiter is joined on every exit.

Existing per-turn tests directly check pending registry state at these stages (`test_operation_lifetime.py:35` and `:463`), which supports the underlying implementation but does not make this new global-wait assertion causal. This finding does not assert that production currently issues an early proof.

## Reviewed implementation

The authoritative two-path increment was read once, against the immutable pre-increment snapshot rather than Git HEAD. The implementation preserves cancellation ownership and the native/public interfaces. It uses the exact authority object, a copied frozen full observation, native snapshots, sticky health, and loop/thread affinity. Proof validation checks issuer identity and global emptiness and rereads native state. Registry-based waiting covers retired turns and late retained obligations without keeping a task snapshot. Base-Future inspection is used for self-join checks. The shared waiter helper preserves the previous capacity, absolute deadline, exceptional recheck, and cleanup behavior. No new admission, cancellation, polling, automatic reopen, or task owner appears in the increment.

Targeted unchanged-source checks were limited to two named questions: whether tracker construction already rejects authority subclasses (confirmed in the immutable baseline constructor), and whether predecessor tests cover completion-ticket/late-child registry semantics (confirmed). The frozen authority observation definition was also checked. No source/test edits, suite reruns, installs, live I/O, or Git writes were performed. Reported covering/static results were considered implementer evidence, not independently rerun results.

## Root-owned completion checks

- Obtain a revised causal test and focused verification for the finding, then refresh the changed test hash/review package and applicable completion evidence.
- Verify the independent actual SQL reserve/worker witness and its cleanup/idempotency evidence against the final tracker implementation.
- Verify the 425-path unchanged baseline audit, final covering/static evidence, unchanged Git HEAD, and terminal task/worker handles.
- Keep this proof's claim limited to tracked operation obligations. Worker effects, transport owners, reservation-driven all-open reconciliation, same tracker/UoW producer coverage, and Phase 1/home qualification remain subsequent integration requirements.

Reviewer handle status: all read commands terminal; no background tasks, subprocess sessions, or subagents created. Only this review report was written.
