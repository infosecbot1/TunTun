# Task 4 independent review — actor-revocation approval closure

## Verdicts

**Spec: PASS (source/offline).** The frozen eight-path implementation and fixture
supplement conform to the Task 4 release brief. I found no Critical, Important,
or Minor specification defect.

**Quality: PASS (source/offline).** The implementation is narrowly scoped,
fail-closed, transactionally composed, and backed by tests with meaningful
positive controls. I found no Critical, Important, or Minor code-quality defect.

**Acceptance qualification:** recommend root accept the Task 4 source increment.
The author report records a terminal Task 4 consuming gate of 209 passed, but I
did not execute tests or static checks in this read-only review. Final runtime
acceptance, including the separate all-four-task integrated gate, remains
root-owned.

## Strengths

- `apps/core/src/tuntun_core/adapters/sqlcipher/approval_action_history.py:42-111`
  validates exact UUIDs, an exact positive Python `int`, and UTC time before SQL;
  avoids binding integers above SQLite's signed maximum; selects only the four
  authorized columns with exact household, actor, pending, format-1, and
  generation scope; then rechecks every selected value against authenticated
  request evidence before writing a closure.
- `apps/core/src/tuntun_core/adapters/sqlcipher/approval_action_history.py:87-110`
  fixes the request key at action/version 1, rejects legacy/missing evidence,
  derives the request commitment from the authenticated original request, and
  writes the exact `subject_revoked`/actorless closure at the supplied time.
- `apps/core/src/tuntun_core/services/auth/local.py:198-241` makes the closure
  port mandatory, imports its type only under `TYPE_CHECKING`, validates all
  mutation-driving inputs before the worker call, and performs revoke then close
  in one `run_sync` callback on the same transaction without catching failure.
- `apps/core/src/tuntun_core/bootstrap/container.py:3931-3952` composes an
  independent writer with `keys.action_parameters` and injects it into the
  production action-authority handler before the later action-memory runtime.
- `tests/integration/storage/test_action_approval_revocation_history.py:159-435`
  uses real staging and storage to exercise exact selection and exclusions,
  unbounded positive thresholds, authenticated corruption rollback, elapsed
  pending requests, production key interoperability, current-generation denial,
  and immutable first decision/closure slots. Its source snapshots demonstrate
  that status and signed request bytes remain unchanged.
- `tests/integration/storage/test_production_owner_passkeys.py:728-1064` supplies
  nonempty WebAuthn and local credentials, both challenge classes, a grant,
  session, session-authority link, and loopback proof. It observes real authority
  mutations before a real evidence-repository failure, proves whole-row rollback,
  then restores the request and proves successful closure while proposal status
  remains pending.
- `tests/integration/identity/test_subject_revocation_handlers.py:877-1015`
  corrects only the released composition fixture: it reuses the full-head engine,
  asserts foreign keys remain enabled, creates a schema-legal household, and
  persists the already-built revoked profile through the real repository in the
  same UoW before the unchanged cascade call. The worker and cancellation oracles
  remain intact.
- The accepted evidence repository confirms the writer's assumptions:
  `apps/core/src/tuntun_core/adapters/sqlcipher/approval_evidence.py:118-269`
  authenticates and cross-checks the stored parent/request without private-body
  access, while `:313-448` preserves first event slots and inserts only event
  evidence. The existing revocation helper at
  `apps/core/src/tuntun_core/services/auth/local.py:2266-2351` retains its prior
  authority-update scope and order.

## Findings

### Critical

None.

### Important

None.

### Minor

None.

## Named external checks

These are author/root-recorded results, not commands independently rerun by this
reviewer:

- Task 4 consuming gate, session `25831`: 209 passed with one warning
  (`owner-approval-action-event-task4-report.md:103-105`).
- Corrected full-head controlled-search test, session `81594`: 1 passed; full
  subject-revocation handler module, session `64788`: 44 passed
  (`owner-approval-action-event-task4-report.md:99-102`).
- Unit plus standalone SQL closure modules, session `23459`: 44 passed; passkey
  module, session `16555`: 70 passed; producer module, session `68018`: 51 passed;
  focused composition/dependency checks, session `14993`: 1 passed then 2 passed
  (`owner-approval-action-event-task4-report.md:43-64`).
- Eight-path Ruff and format gates are reported clean; strict typing of the new
  adapter, local-auth service, and container reports no issues
  (`owner-approval-action-event-task4-report.md:65-72`).

The single pytest warning is specifically reported as the same pre-existing
`LangChainPendingDeprecationWarning` from
`langgraph/checkpoint/base/__init__.py:17`
(`owner-approval-action-event-task4-report.md:123-125`). It is not caused by the
Task 4 paths and is non-blocking for this increment, but the gate is therefore
passing with a known inherited deprecation warning, not warning-free. The mypy
unused-section note at report lines 67-69 is likewise recorded as inherited
configuration debt rather than a Task 4 diagnostic.

## Limitations

- Review basis was the updated release brief, author report, complete 1,625-line
  seven-path review diff, complete 136-line eighth-path supplement, the eight
  frozen working-tree files, and only the concrete dependencies named above.
- The review diff is intentionally based on preserved beforecopies, not Git HEAD;
  HEAD remained outside the comparison contract.
- Per the dispatch, I performed no imports, tests, SQL execution, Git operations,
  network access, installation, live actions, or broad whole-branch crawl.
- This verdict establishes source/spec and code-quality acceptance. Root retains
  ownership of final runtime acceptance and the all-four-task integrated gate.
