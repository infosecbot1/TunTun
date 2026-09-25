# Durable search gap5: actual session ownership inventory

2026-09-24, ROOT source audit only. This is not a complete implementation plan or
activation authority. The four-file standalone capture support is accepted by
search-capture-support-root-report.md; it does not implement borrowed sessions.

## Observed boundaries

- `test_controlled_search_workflow_composition.py::_status_graph` returns only
  constructor keyword arguments. Adding database/capture metadata to this mapping
  would break its direct `ControlledSearchWorkflow(**graph)` callers. Carry roots
  in a separate explicit object or argument, not extra constructor keywords.
- `_workflow_fixture` and `_tracking_dependencies` manually admit a tracker and
  return synthetic context/authority. Its real-start cases need inline async
  custody. Constructor-only handoff `_dependencies` tests need no SQL capture and
  must retain their intentionally missing/wrong dependency checks.
- Composition `_AuthorityProvider` and `_IntentBuilder` compare to a newly built
  frozen `_provider_context()`. Those positive assertions cannot accompany a
  production-issued capture: the exact context instance must flow through the
  source, facade, handoff and synthetic observation ports. The query-intent wire
  commitment oracle is independent and must remain unchanged.
- The synthetic authority and `_route` use fixed `SUBJECT_ID` and generation3.
  A standalone helper seeds a fresh subject at generation1. Passing its context
  alone will correctly fail `search_authority_subject_mismatch`; authority,
  reasoning material and route subject fields must consistently derive from the
  actual SQL capture, or the fixture must explicitly seed the fixed profile using
  its real SQL repository. No hand-minted snapshot is an alternative.
- `test_search_operation_budget_drain.py::search_harness` constructs its real
  coordinator with `_ObservedBudget`, tracker and SessionManager before tests
  open sessions. That exact manager must remain: cancellation waits, worker joins,
  native commit gates and budget-scan ordering are the behavioral oracle. Replace
  synthetic `_Context` only with an exact-source production producer bound to
  those roots; do not replace the coordinator with the standalone helper's
  unrelated `_Budget` port.
- Global `test_controlled_search_pending_handoff_is_covered_before_budget_scan`
  creates `NativeCase`, explicitly opens its authority and session, and uses its
  actual core budget guard/factory. The source must borrow that manager and same
  already-open authority before the test closes it. Never reopen it afterward.
- Transport `test_adapter_cancellation_closes_real_controlled_search_owner`
  also opens its native session first, then currently borrows synthetic handoff
  dependencies while replacing tracker/resolver. Capture must borrow all three
  correlated roots, not silently install a second manager. Its real session
  `track_task` edge and adapter receipt assertions stay in scope.
- `NativeCase.aclose` joins/cancels known tasks but is not proof of authenticated
  durable search cleanup. A completed Python task, emptied task registry or
  record body release alone cannot authorize database finalization.

## Required borrowed-capture contract (not implemented)

1. Consume the actual leased database, bridge/clock, active SessionManager,
   correlated coordinator/tracker, already-open privacy authority and exact
   active admission. Reject mismatch or closed authority before changing roots.
2. Retain custody in the owning database before any native setup/await, preserve
   its additional cleanup error/task lists, and keep setup transactions separate
   from operation-count originals. No second factory/engine/process lease.
3. Read/seed an actual scoped encrypted profile, then use the genuine production
   source and exact PersonalizedTurnContextProvider to issue context/snapshot.
   Configure each bridge source once; never overwrite a used source or clear an
   unretired slot to allow another preparation.
4. Separate caller ownership from borrowed observation. This helper may release
   its own context preparation only through the real producer; it must not finish
   the caller's active session, reset privacy, retire tracker state, or substitute
   its own coordinator while cancellation/reconciliation owns the lifetime.
5. The caller must register the actual session/cancellation tasks with the shared
   database barrier and prove terminal originals/tasks before native disposal.
   Any failure/timeout/cancellation is a sticky error retaining the exact roots.
   Expected negative cleanup cases need explicit child-process containment with
   normal exit and exact parent reap, or must remain visibly failing. They cannot
   be relabeled successful cleanup.
6. A new borrowed-helper qualification should use a real SessionManager and
   existing admitted turn: same manager/tracker/authority identity before/after
   capture, exact context binding, closed-authority refusal without reopening,
   and failure finalizer refusal. These are additional tests, not a replacement
   for the five currently failing end-to-end cleanup regressions.

## Preserved failures / next implementation boundary

The accepted process-guard baseline still has five genuine cleanup failures:
three budget-drain cases, one global search-drain case and one transport search
case. The exact preimage also fails them. Capture adaptation must not change
their successful-cleanup assertions to expected failures, invent a receipt, set
`retired`, reset a coverage fault or hide the missing authenticated terminal
source. Major audit-lineage choices remain separately unapproved.

Gap5 is therefore not closed by this inventory. A complete borrowed helper,
composition adapter bodies, exact per-caller edits and finite regression gates
remain required. Gap4's existing-adult capture proposal and gap2's persistent
same-source owner proposal are separate lifetimes, not interchangeable APIs.
No runtime, production/callsite edit, Git write, dependency operation or external
system action was performed for this audit.
