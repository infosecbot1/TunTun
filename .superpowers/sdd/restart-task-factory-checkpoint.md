# Restart task-factory checkpoint — 2026-09-20

Status: implemented, independently approved and root-verified; unstaged/uncommitted.
Phase1 goal remains active and incomplete. HEAD f779ee813929fdcf142d4adc681d2704c83f3a09,
branch feat/live-cloud-production-composition in the authoritative linked worktree.

## Accepted repair

RestartRecovery now passes operation factories to its bounded runner. A fresh wrapper
first uses the configured asyncio task factory; ordinary constructor failure closes
that wrapper and uses a fresh direct loop-bound Task. Non-Exception control flow,
including CancelledError, is closed and re-raised unchanged without fallback.
Operation invocation remains lazy and supports the existing arbitrary Awaitable
interface. Timeout, cancellation precedence, detached observation, ordering,
deduplication, retry, error-safe, prepared-expiry and process-lease gates are preserved.

Only recovery.py and tests/integration/faults/test_disk_and_key_failures.py changed.
The four previously excluded budget task-factory cases now pass without weakening
their assertions. A new public-reconciliation regression verifies identical factory
cancellation, zero operation/error-safe execution and no unawaited wrapper warning;
it clears retained traceback before collection so the warning assertion is effective.

## Review and test evidence

- Independent initial review found construction-time cancellation was swallowed;
  it was repaired with recorded RED/GREEN evidence.
- Re-review confirmed production correctness and identified a warning-test reachability
  weakness; the test-only repair is accepted in final v3 review.
- Final verdict: **Spec compliant; Quality Approved; no Critical/Important/Minor findings.**
- Report: restart-task-factory-report.md. Accepted packet:
  restart-task-factory-review-v3.diff. V1/v2 packets are historical, not accepted.
- Implementer final focused1 and full budget/fault54 tests passed; counts overlap
  root's final suite and are not added to it.

Root final command on the final source/test version:

```sh
.venv/bin/python -m pytest tests/unit/auth/test_prepared_expiry_service.py tests/unit/auth/test_prepared_expiry_lifecycle.py tests/integration/storage/test_prepared_expiry.py tests/integration/storage/test_prepared_expiry_runtime.py tests/integration/identity/test_production_container_wiring.py tests/integration/budget/test_expiry_reconciliation.py tests/integration/faults/test_disk_and_key_failures.py tests/integration/deploy/test_core_macos_lifecycle.py tests/integration/reachy/test_production_composition.py -q --tb=short
```

**246 passed in31.97s, exit0**, with no exclusions. Two existing warnings: LangGraph
pending deprecation and pytest assertion-rewrite for tests.fixtures.provider_routes.
Root Ruff check/format passed both changed files, strict mypy/compile passed recovery.py,
and diff checks passed. Mypy's unused platform configuration note is pre-existing.
The index is empty and HEAD unchanged. All root/agent test processes have finished.

Earlier root245/246 runs preceded the final test repair and are superseded by this run.
This slice plus the disjoint owner issuance selections yields573 root passing cases
(327 auth/compatibility +246 lifecycle/fault) in the current goal continuation.

## Preservation and next work

Original recovery/fault-test bytes were clean at HEAD and are also preserved under
/private/tmp/tuntun-owner-issuance-before.uzIsJa. No real systems, databases, credentials,
Keychain, providers, hardware, dependency installation, deployment, staging or commits.
No frontend dependency links were recreated.

The browser recovery choice remains unanswered: explicit same-session in-tab Resume
versus designing cross-login recovery first. No UI/retry protocol was added. Installed
owner listener/read composition, CLI/browser handoff, terminal retention, external
export recipients and remaining exact software/physical acceptance are still open.
Do not redispatch accepted browser, owner issuance, prepared-expiry or restart repairs.
