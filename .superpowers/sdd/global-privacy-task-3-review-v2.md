# Spec compliance: Compliant within reviewed task scope

- **I1 resolved:** `apps/core/src/tuntun_core/services/budget/reconciler.py:215` now checks the full proof as the first statement after awaited UoW entry, before submitting `run_sync`. The subsequent full checks after callback, actual commit, and successful exit remain at lines 217, 219, and 220.
- Reviewed the appended authorized correction report and the complete v1-to-v2 packet comparison. That comparison establishes that the only task-code changes since the fully reviewed v1 packet are this proof check, the SQLAlchemy observer import, the bounded lock-wait helper, and the causal integration test. The adapter and other three owned files' implementation deltas are unchanged. No changed-source reread or Git command was used.
- The prior task-local conclusions about shared expiry/restart dispatch, canonical mapping validation, whole-database finite orchestration, rollback/quarantine ordering, and adapter receipt identity remain applicable; see `.superpowers/sdd/global-privacy-task-3-review-v1.md`, Strengths. The root-owned qualifications below remain open.

## Strengths

- `apps/core/src/tuntun_core/services/budget/reconciler.py:215` fixes the actual asynchronous boundary without changing selectors, timeouts, transaction ownership, evidence dispatch, receipt contracts, or the legacy API. Both native callback checks and loop-affine full proof checks remain in their intended contexts.
- `tests/integration/budget/test_privacy_all_open_reconciliation.py:452` creates a real entered UoW, starts reconciliation behind its actual transaction lock, waits for a pending lock waiter, and then changes the Guard binding before releasing that lock. The bounded helper at line 140 does not replace the UoW or SQL execution. Checking the unchanged native observation at line 494 distinguishes full-proof invalidation from the already-covered native-reopen path.
- `tests/integration/budget/test_privacy_all_open_reconciliation.py:473` observes actual engine SQL. The zero-reservation-SQL assertion at line 495 directly checks that the callback was never submitted, followed by zero quarantine markers and one remaining open row. The reported RED at `.superpowers/sdd/global-privacy-task-3-report.md:227` identifies the original snapshot SELECT as the causal failure; the later GREEN and covering result at line 260 are consistent with the correction. These are implementer-reported executions, not reruns by this reviewer.
- `tests/integration/budget/test_privacy_all_open_reconciliation.py:498` protects the exercised test body: it restores the exact original Guard, releases an unexited blocker, removes the observer, cancels/joins the exact task, and closes the native case. Assertions and the lock-wait timeout within that body therefore reach cleanup. Setup protection can be improved as M2 notes.

## Issues

### Critical

- None found.

### Important

- None remaining. V1 I1 is closed by `apps/core/src/tuntun_core/services/budget/reconciler.py:215` and its causal regression at `tests/integration/budget/test_privacy_all_open_reconciliation.py:452`.

### Minor

- **M1 retained — inherited warning noise.** `.superpowers/sdd/global-privacy-task-3-report.md:260` reports `58 passed, 1 warning`; line 278 identifies the inherited LangGraph/LangChain pending deprecation. Keep this with its existing owner. It does not justify dependency changes or broad suppression within Task 3.
- **M2 — protect setup as well as the test body.** `tests/integration/budget/test_privacy_all_open_reconciliation.py:458` awaits proof creation, and lines 473–475 register the observer and await blocker entry before the cleanup `try` begins at line 484. An unexpected proof/setup failure can therefore skip `native.aclose()`, or leave the observer registered after failed blocker entry. Move cleanup protection around setup, with flags or scoped cleanup for resources successfully acquired. This is a test resilience improvement; the reported causal RED/GREEN and the exercised assertion/lock-timeout paths do reach the existing cleanup, and no leak was observed by this reviewer.

## Cannot verify / retained qualification limits

- Task 1 issuance/provenance, native-unbound production behavior, full production composition, and connected SQL-race qualification remain root-owned. V2 introduces no change to those dependencies; the consumed distinction between full and native proof checks was examined in v1 at `apps/core/src/tuntun_core/services/privacy/reconciliation_boundary.py:365` and `:379`.
- Existing Guard authentication, actual-month freeze lookup, ledger uniqueness, and full unchanged restart coverage retain the v1 evidence and limits. The unchanged accounting dispatch is at `apps/core/src/tuntun_core/services/budget/reconciler.py:63`; the all-open rollback-then-freeze catch is now at line 333. The v2 covering/static results are reported at `.superpowers/sdd/global-privacy-task-3-report.md:260`, not independently rerun here.
- The updated disjoint baseline mismatches at `.superpowers/sdd/global-privacy-task-3-report.md:292` require root integration accounting. No unrelated source or baseline paths were audited or modified.
- Historical search cancellation timing remains open (`.superpowers/sdd/global-privacy-task-3-report.md:190`). This task-local approval does not grant connected/global or final integration acceptance.

## Checks and terminal-handle status

- Read the complete appended v2 correction report; compared the supplied complete v1/v2 packets and derived exact v2 source-line references from diff hunk counters. The comparison exited 1 because the expected correction differences exist; all other read commands exited 0.
- No test suite or diagnostic workload rerun; no additional outside-source investigation was needed. No source/test mutation, Git operation, install, dependency/network/browser/listener/hardware/credential/installed-database operation, or OS process discovery occurred.
- Every reviewer command reached terminal status; no live process/session handle remains. Sole write: this report via `apply_patch`. Report frozen after creation.

## Task quality: Approved with minor observations

The correction closes the only blocking finding with a direct causal test and preserves the existing accounting and adapter behavior. M1 and M2 are non-blocking; final gates and integration remain with root.
