# Exact child-memory consent revocation plan

> Required workflow: subagent-driven-development, TDD, independent task review,
> verification-before-completion. No Git writes/install/live systems permitted.

Goal: implement the bounded spec in child-memory-consent-revocation-spec.md.
Existing named linked worktree is the isolated checkout. Baseline is 213 dirty
paths, HEAD f779ee813929fdcf142d4adc681d2704c83f3a09, empty index. Preserve all
prior changes; use child-memory-consent-revocation artifact prefix.

## Task 1: Exact transaction-local cancellation

- [x] Read task brief, write actual missing-behavior test, observe RED.
- [x] Add explicit old receipt contract, production handler/registration and
  same-UoW exact memory/action/prepared cancellation.
- [x] Update existing concrete handlers/direct calls; add integration isolation,
  rollback, terminal-state and TTL regression coverage; observe GREEN.
- [x] Self-review, report exact tests/statics and remaining limitations.
- [x] Independent task review returns both Spec Approved and Quality Approved.

Owned source: services/identity/consent.py, identity/revocation_handlers.py,
services/search/route_authorization.py, bootstrap/container.py. Owned tests:
new integration/memory/test_child_memory_consent_revocation.py, existing direct
handler callers and narrowly necessary production/TTL tests. Reuse the accepted
child capture fixture by explicit import if feasible; avoid rewriting its tested
production behavior or unnecessary fixture extraction.

## Task 2: Integrated verification and handoff

- [x] Root verifies frozen selected tests/statics and baseline preservation.
- [x] Final integrated review of baseline-relative diff and exact report.
- [x] Update checkpoint, progress, delivery scope and recovery handoff; full goal
  remains active. This is not full child-memory completion or live readiness.

Independent parallel read-only work: real passkey fixture recipe for the next
writer slice. Do not run competing broad SQL suites during final verification.
