# Exact subject read — bounded independent task review

2026-09-24. SOURCE ONLY. Reviewer did not author the production patch, run tests,
import modules, or change production/test source. Reviewed the complete one-task
plan, implementation report, exact beforeimage review diff, current method and
complete 272-line new test. This is not a branch or broader search acceptance.

## Spec compliance: compliant

The method matches the planned implementation. Its single SQL observation
checks exact subject/household scope and an exact `profile.delete` job scope
without filtering state or expiry (`bootstrap/container.py:2240–2245`). The
operation and scope match the actual deletion writer's constant and helper
(`adapters/sqlcipher/data_lifecycle.py:98,180–181,3125`). This is denial evidence,
not authentication of a deletion request.

Stored profile class, active state, generation and EXISTS result are checked
without coercion (`bootstrap/container.py:2249–2263`); generation is restricted
to positive signed-64-bit stored integers. The native-worker result remains
primitive, the explicit read rollback remains, and the existing persona-class
comparison remains (`bootstrap/container.py:2264–2273`). The new exact context
check matches the actual `SessionManager.active_context_lease` producer
(`services/sessions/manager.py:155–158`). The verified-subject caller still uses
this method, while the existing guest branch bypasses it
(`bootstrap/container.py:2149–2158`). No API, migration, capture, start,
quiesce, restart, or deletion-completion change is in the task diff.

## Strengths

- The eight exact-target tests cover open, reconciliation-pending, complete,
  and malformed empty state with both live and expired TTL; unrelated subject
  and operation cases remain successful (`test_production_search_subject_read.py:137–169`).
- Malformed-generation tests assert the actual SQL storage type before asking
  the production method to deny TEXT, BLOB and REAL. The ASCII numeric affinity
  case explicitly remains accepted as stored INTEGER
  (`test_production_search_subject_read.py:172–233`). The captured persona is a
  narrow isolation seam, not a fake SQL result or identity-admission claim.
- Before/after snapshots compare every non-internal SQL table using the real
  fixture helper (`test_search_status_budget_writes.py:207–224`), including
  unrelated state. The fixture denies provider dispatch and operation building,
  and asserts no handoff (`test_production_search_subject_read.py:29–39,53–67`).
- Wrong household, inactive subject and persona-class drift remain denial
  cases (`test_production_search_subject_read.py:236–267`). Temporary database
  scope and cleanup are explicit in the reused fixture
  (`test_search_status_budget_writes.py:78–95`).

## Findings

- **Critical:** none found in this task diff.
- **Important:** none found in this task diff.
- **Minor:** none requiring a code change. The reported existing
  `LangChainPendingDeprecationWarning` and unused LocalAuthentication mypy
  configuration note are not introduced or suppressed by this diff. They are
  retained observations, not evidence that the task failed.

## Evidence limits and remaining architecture

The implementation report's RED/GREEN, lint, format, mypy, process termination,
and cleanup results were read but not independently rerun. ROOT separately
reports a final formatted-code 27-test pass; final static verification belongs
to ROOT. This review does not authenticate runtime transcripts or recompute the
reported outside-method hash. Direct current-source inspection confirms the
reviewed method and new test; broad dirty-tree preservation remains ROOT's
beforeimage/hash responsibility.

The new guest test only checks explicit `_GuestOnlyIdentity` behavior. Wider
guest/non-search compatibility rests on the separately selected existing tests
and unchanged caller paths, not on a claim that this new module exercises every
workflow. The persona read precedes the SQL observation, and this SQL transaction
ends before status admission. Exact-context sharing and same-writer start/delete
fencing remain explicitly excluded mandatory follow-on work; this approval does
not certify either race resolved.

## Task quality verdict: Approved

Approved for this finite intermediate subject-read task, subject to ROOT's final
verification and task integration decision. No scope expansion or production
action is authorized by this source-only review.
