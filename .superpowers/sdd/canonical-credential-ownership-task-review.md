# Canonical credential ownership closure — independent spec and quality review

## Verdict

**PASS / approve Task 3 Steps 1–2.** The frozen two-path diff matches the task brief, and I found no Critical or Important correctness, scope, error-handling, or test-quality defect.

This is an independent source-only judgment. I reviewed the supplied brief and report against the saved beforeimage-relative diff, then inspected only the truncated continuation of the changed test and the existing ownership closure helper whose semantics are directly relied upon. I did not run tests, linters, Python, Node, native tooling, network access, or Git commands.

## Spec and correctness assessment

- The production change is minimal and correctly located in the canonical credential writer. After the existing credential `INSERT`, an `owner_admin` record calls `close_ownership_in_tx` before the writer returns, using the same caller-owned `tx`; there is no nested unit of work or commit (`apps/core/src/tuntun_core/adapters/sqlcipher/owner_auth_repositories.py:400`). Consequently, a caller rollback covers both the credential and ownership mutations.
- The existing closure helper is legitimate for this use. It strictly reads the singleton row, preserves every already-closed terminal row by returning without an update, and uses a revision-guarded update for an open row; a lost race raises rather than silently succeeding (`apps/core/src/tuntun_core/adapters/sqlcipher/installation_ownership.py:149`). The new caller also refuses a false result with `PermissionError("ownership_projection_unavailable")` (`apps/core/src/tuntun_core/adapters/sqlcipher/owner_auth_repositories.py:408`). Missing or malformed ownership storage is not given a fallback, so the existing strict-denial behavior remains intact.
- The capability guard is exact: non-owner credentials bypass the ownership helper entirely, so this patch adds no ownership read or write for `adult_self_consent` or `profile_persona` (`apps/core/src/tuntun_core/adapters/sqlcipher/owner_auth_repositories.py:400`). No authorization, grant, WebAuthn verification, credential-limit, listener, schema, Keychain, signing, restore, or installation-genesis producer behavior is added.
- The real authenticated registration regression retains the prior ceremony, binding, credential-ID, and capability assertions and adds the expected terminal ownership identity (`tests/integration/storage/test_production_owner_passkeys.py:2223`). This exercises the actual registration route rather than replacing it with the direct writer helper.
- The direct writer regression covers both `unavailable` and synthetic `eligible` starting states, verifies scope preservation and revision advancement, explicitly rolls back, and proves that both the ownership row and full credential table return to their before state (`tests/integration/storage/test_production_owner_passkeys.py:2284`). It then proves the first closed identity remains unchanged when a second owner credential is inserted (`tests/integration/storage/test_production_owner_passkeys.py:2346`).
- The non-owner regression seeds the synthetic eligible scope before fixture owner history, verifies the whole ownership row before and after each insertion, commits the credential, and covers both non-owner capabilities (`tests/integration/storage/test_production_owner_passkeys.py:2382`). The comments accurately avoid making an authentication-admission or real installation claim.
- The report's RED interpretation is consistent with the requested behavior: exactly the three owner-path cases failed before the production edit while both non-owner parameters passed. Its GREEN and covering-gate results are internally coherent: 5 focused cases passed, then 142 covering cases passed; the reported Ruff, formatting, and strict mypy checks are clean (`.superpowers/sdd/canonical-credential-ownership-task-report.md:55`, `.superpowers/sdd/canonical-credential-ownership-task-report.md:82`, `.superpowers/sdd/canonical-credential-ownership-task-report.md:115`).

## Findings

### Critical

None.

### Important

None.

### Minor

1. **Inherited dependency deprecation warning remains.** Every reported pytest run emits `LangChainPendingDeprecationWarning` because `langgraph.checkpoint` has not been given an explicit `allowed_objects` value (`.superpowers/sdd/canonical-credential-ownership-task-report.md:51`, `.superpowers/sdd/canonical-credential-ownership-task-report.md:78`, `.superpowers/sdd/canonical-credential-ownership-task-report.md:111`). The report correctly identifies it as inherited; it is not introduced by either changed path and is not a blocker for this task.

## Review limits

The diff supports the claimed two-path source scope and the absence of the prohibited constructs within those changes. Cross-task and operational claims—runtime-ownership transfer, unchanged HEAD/no Git writes, commands actually executed, terminal cleanup, and absence of activity outside the captured diff—cannot be independently verified in this source-only review. They are recorded as **Cannot verify**, not treated as defects, and this is not a broader repository review.
