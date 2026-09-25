# Owner recovery runtime task review

Review one task for spec compliance and code quality, not a whole-branch merge review.

## Inputs

- Requirements: `.superpowers/sdd/owner-recovery-runtime-brief.md`.
- Implementer report: `.superpowers/sdd/owner-recovery-runtime-report.md`.
- Task-only diff: `.superpowers/sdd/owner-recovery-runtime-review.diff`.
- Base and HEAD: `f779ee813929fdcf142d4adc681d2704c83f3a09`; no commits are authorized. The task-only diff compares the two already-dirty files against immutable pre-task copies, the previously clean runtime.py against its pre-task copy, and the two new files against /dev/null.

## Binding global constraints

- Work only in `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition` at existing HEAD `f779ee813929fdcf142d4adc681d2704c83f3a09`.
- Preserve all pre-existing dirty changes; no staging, commits, reset, clean, reclone, push, merge, deployment, or activation.
- Existing `.venv` only; no installs or external network.
- No real database, secrets, Keychain, native console prompts, model assets, provider, camera, or hardware access. Temporary synthetic head-migrated SQLCipher is permitted.
- No new route, DTO, OpenAPI path, browser method, CLI ceremony, owner-app dependency, secret slot, or configuration switch.
- Recovery assurance remains exact-only; it must not open passkey-only local admin sessions.
- Reuse the exact authentication instance, UoW factory, runtime clock, and AsyncAuditLedger already built for the production identity bundle.
- Required concrete service fields only; no optional defaults, success-shaped unavailable stubs, or new runtime protocol.
- Do not change the accepted recovery algorithm, authentication semantics, worker-frame retention, or pending browser recovery behavior.


## Review method

Read the diff once. Context lines are the changed files; read a changed file separately only if a hunk is cut off mid-function, naming that reason. Do not re-run git commands or crawl the codebase. Inspect unchanged source only for a concrete named task risk, one focused check per risk; name it in the report. The report is a claim, not proof.

This checkout is read-only for you except your assigned review report. Do not change production/tests/index/HEAD/branch. Do not re-run the implementer's reported suite. Only run a focused diagnostic if a specific code doubt is not answered by existing evidence; no external systems, installs, network, real credentials/native prompts.

Assess missing/extra/misunderstood requirements and code structure, dependency identity, pure construction, real SQLCipher tests, meaningful assertions, and behavior preservation. Warnings are findings; classify by actual impact. Requirements in unchanged source that you cannot confirm are separate Cannot verify items for root. Do not broaden scope to solve them.

Return Spec Compliant or Issues Found; strengths with evidence; Critical/Important/Minor findings with exact file:line, impact, and remedy; Cannot verify items; and Task Quality Approved or Needs Fixes. Do not pre-rate any issue based on this task's design rationale. A plan-mandated defect must be labeled and reported, not silently excused. Write your complete review to `.superpowers/sdd/owner-recovery-runtime-review-report.md`, then return the two verdicts and findings concisely.
