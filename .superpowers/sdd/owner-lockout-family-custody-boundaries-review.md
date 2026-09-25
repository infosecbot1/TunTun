# Custody boundary and pending test review

2026-09-25. Independent source-only review of the current applied custody scope,
all 241 lines of `test_installation_mutation_scope_boundaries.py`, and complete
Python blocks 3–5 of `owner-lockout-family-custody-tests-delta.md`. Checked the
existing genuine fixture ownership helpers and accepted isolated terminal probe
only where needed to assess those oracles. No Python/imports, native/runtime
execution, Git, network, or production edits.

No concrete blocker found. The applied boundary module matches its proposed
Python block exactly by read-only extraction/diff. No additional test matrix or
replacement implementation is requested.

- Native boundary observations delegate to genuine operations. The wrong
  allocation stays unentered and is closed by its exact allocating task; it is
  not presented as a second native writer. Child/nested denial asserts no new
  lease acquisition or allocation. Actual task cancellation is caught inside
  its owning worker so exception identity is checked before Task result handling.
- Both unknown-commit cases call real `Connection.commit` before throwing the
  response-loss error. Real `UnitOfWork.commit` has already moved the outcome to
  unknown, and the tests never assign that outcome. They distinguish preserving
  the commit primary from rejecting an unknown outcome after the body swallowed
  that primary. Genuine original release and same-task lease ordering remain
  checked by the shared delegating observer.
- The eleven pending protocol-only cases explicitly identify their synthetic
  originals/outcomes as control-flow evidence. They invoke no real family guard,
  qualification reader, or production builder. Publication/reset failures occur
  before the real operation, avoiding invented lost-token semantics. Faulting
  resets stay in their actual child-task context. Failed close/retention paths
  assert exact rooted lifetime and skipped lease exit; no pending registry or
  production quarantine is cleared.
- The pending terminal probe follows the accepted isolated subprocess pattern:
  same genuine issued-install/lockout fixtures, same process group, bounded
  parent wait, and exact-root retention until child exit. It changes the exercise
  to the new scope and injects response loss inside real `Connection.commit`.
  Native-close denial targets only the captured exact native on its worker
  thread, delegating all other closes. It observes three same-owner original
  attempts, unknown outcome, held transaction lock, exact factory quarantine,
  positive lease, live native guard/registry, and revoked pending lifetime.
- The probe sends the operation primary through the unmodified fixture finalizer
  and checks that teardown refuses shutdown, disposal, and unlink. Its parent
  expects `held_until_exit=true` and `cleanup_complete=false`, and confirms the
  database remains. Child exit is not misreported as successful native cleanup.

ROOT owns runtime results and application of pending blocks. This source review
does not independently certify the reported passes, and does not complete the
remaining family writer guards or installed builder integration.
