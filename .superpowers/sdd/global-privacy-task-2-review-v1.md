# Global Privacy Task 2 Review v1

## Spec Compliance

- ✅ Spec compliant within Task 2: required scoped entrypoints validate exact targets and derived keys before transport effects, use existing receipt constructors/validators and deterministic UUID5 identities, and carry the recovery receipt UUID in global receipts (`apps/core/src/tuntun_core/services/privacy/transport_reconciliation.py:29`, `:64`). Job generation is validated without comparing it numerically to the current observation (`:36`).
- ✅ The adapter follows cancel → independent drain → synchronous retained-owner scan → final scope validation, under the original absolute deadline for awaited work; it introduces no cache or recovery/cancellation discovery mechanism (`apps/core/src/tuntun_core/services/privacy/transport_reconciliation.py:116`).
- ✅ Both owner seams inspect the specified containers using base `asyncio.Future.done`; manager inspection is bracketed by coordinator checks, and coordinator inspection is bracketed by exact native-observation checks. Active/non-IDLE/restart-required state and nonzero context leases deny success; terminal tasks do not (`apps/core/src/tuntun_core/services/sessions/manager.py:104`; `apps/core/src/tuntun_core/services/sessions/turn_coordinator.py:342`).
- ⚠️ Cannot verify from this packet: Task 1 boundary issuance, native observation guarantees, operation tracker coverage, production composition/enablement, worker timing and receipt-credit integration. Task 2 consumes those interfaces at `apps/core/src/tuntun_core/services/privacy/transport_reconciliation.py:51` and `:116`; root retains their cross-task acceptance. The diff contains no changes to the frozen lifetime implementation, schemas, BudgetPort, native reopening, or duration defaults.
- ⚠️ Reported test/static results and owned-file hashes were reviewed as claims, not independently rerun/recomputed (`.superpowers/sdd/global-privacy-task-2-report.md:62`, `:79`, `:97`). The historical search-cancellation timeout remains open; this review does not qualify connected acceptance.

## Strengths

- Real retained owners are exercised: an unregistered lexical body keeps reconciliation pending despite no active session, and an old cancellation-resistant Reachy task denies success even after an operation proof is available (`tests/integration/privacy/test_transport_reconciliation.py:321`, `:368`).
- Tests cover manager finalization/context leases, SAFETY_BLOCKED, live reconciliation owners versus terminal retained entries, and an overridable Task.done that lies about completion (`tests/integration/privacy/test_transport_reconciliation.py:402`, `:426`, `:446`, `:482`).
- Foreign scope, copied job, malformed generation, and incorrect global target/key/generation tests assert cancellation has not started, rather than merely asserting an exception (`tests/integration/privacy/test_transport_reconciliation.py:232`, `:268`, `:290`).
- The cancelled-waiter test checks the actual manager-owned task remains live, then demonstrates successful reconciliation after its owner ends; search and PTT tests exercise existing cleanup edges (`tests/integration/privacy/test_transport_reconciliation.py:511`, `:569`, `:631`).
- Production additions remain small and separated: transport orchestration occupies one 129-line module, and each existing owner gets one synchronous inspection method (`apps/core/src/tuntun_core/services/privacy/transport_reconciliation.py:24`; `apps/core/src/tuntun_core/services/sessions/manager.py:104`; `apps/core/src/tuntun_core/services/sessions/turn_coordinator.py:342`).

## Issues

### Critical (Must Fix)

- None found.

### Important (Should Fix)

- None found.

### Minor (Nice to Have)

- `.superpowers/sdd/global-privacy-task-2-report.md:66`, `:73`, `:76`: both final pytest runs report one LangGraph pending-deprecation warning. This is reported as existing environment noise, not a Task 2 regression, but output is not pristine. Track its upstream resolution or an explicitly documented narrow warning policy outside this task; do not silently suppress it.
- `.superpowers/sdd/global-privacy-task-2-report.md:92`: the exploratory test-inclusive mypy run still has reported pre-existing imported-test errors. Production mypy is reported clean and test mypy is not a Task 2 requirement, so this is nonblocking. Preserve the distinction in final qualification and track imported-test typing separately.

## Focused Checks and Limits

- Read the entire 1,106-line v1 packet, the 103-line brief, the 130-line implementer report, and the supplied task-reviewer prompt. Used an AWK hunk-line mapping only to resolve exact references; did not reread changed source files or run Git commands.
- Named risk: malformed job identity might be rejected only after cancellation. One focused `rg -n -A 45 -B 4` read of existing receipt helpers in `apps/core/src/tuntun_core/services/privacy/post_response_jobs.py:39`, `:163`, `:193`, `:217` confirms the derived-key helper rejects a non-exact UUID before effects, while the adapter validates generation/closed state before work.
- Named risk: the old-Reachy test lacks a local finally around its release gate. One focused `rg -n -A 95 -B 12 'async def aclose'` read of `tests/integration/privacy/global_reconciliation_support.py:32` confirms fixture teardown uses base Future.done, cancels retained manager/coordinator tasks, and joins them. The test fake suppresses its first cancellation only (`tests/integration/privacy/test_transport_reconciliation.py:56`), so fixture teardown supplies a terminating subsequent cancellation; no blocking cleanup defect established.
- Named contract risk: old durable job generation versus current native observation and scoped transport ordering. Focused reads of `docs/superpowers/specs/2026-09-21-global-privacy-reconciliation-design.md:181` and `:203` confirm the implemented distinction and required owner scan. No wider codebase crawl performed.
- No diagnostic tests were necessary; no suites were rerun. No network, installation, browser, hardware, credentials, installed-database access, OS-process discovery, or source/test mutations occurred. All read commands completed synchronously with no live terminal/session handles. The sole write is this review report.

## Assessment

**Task quality: Approved.**

The implementation meets the scoped transport and retained-owner requirements, and the tests check the critical real-owner behaviors. The recorded warning/type-check noise is nonblocking; root must separately resolve or qualify the historical timing risk and cross-task acceptance.
