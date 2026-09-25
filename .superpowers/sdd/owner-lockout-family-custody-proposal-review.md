# Installation mutation custody proposal review

2026-09-25. Independent source-only review of the complete 387-line
`owner-lockout-family-custody-delta.md` and complete 267-line
`owner-lockout-family-custody-design.md`, including its provenance clarification.
No Python edits, imports, tests, native execution, Git, or network operations.
This review covers only the proposed custody scope and protocol additions; it
does not approve the still-pending family guards or builder integration.

## Assessment

No blocking correctness issue found in the proposed lifecycle against the
concrete implementations inspected. The delta is suitable for ROOT to implement
after the required RED evidence. No replacement code is needed.

The proposal's pending lifetime registry is justified by one concrete ownership
gap: a returned original whose bind fails has no reference in the positive
lease's `_original` slot. Registering the lifetime before allocation, assigning
the returned exact original before binding, and retaining that lifetime until
positive original release and successful lease exit closes this gap. The
registry is retention, not a claim that native resources have been released.

## Concrete lifecycle findings

- `AsyncUnitOfWorkFactory.__call__` (`async_unit_of_work.py:675`) checks the loop
  and factory state and constructs an original. It does not open SQL. The
  proposal therefore correctly releases an entered filesystem lease when
  allocation raises before returning, and calls the exact returned original's
  `aclose` when bind fails before native entry. `aclose` supports this unentered
  allocation: there is no sync original or task owner, and terminal ownership
  release completes without allocating another native handle.
- Binding precedes the first `await original.__aenter__()`. The real
  `_ClosedEnrollmentLease.bind_original` requires the exact concrete original,
  checks lease/factory availability, then stores it. A native-entry failure is
  consequently already owned by the positive lease. The scope never replaces
  the raw factory with a wrapper and rejects nesting/copied task authority before
  acquiring filesystem ownership or allocating an original.
- `MutationScopeAuthority` uses the module-wide active authority plus exact raw
  factory/task identity. The separate private custody record adds the exact
  original/lease and reciprocal lifetime checks. A same-factory plain mutation
  scope can satisfy the generic authority contract but cannot supply this live
  custody record. Post-commit borrowing fails the actual transaction outcome
  check, and post-exit borrowing fails even if a stale ContextVar survives.
- Activation failure after custody publication still reaches token reset and
  original cleanup. Revoking `lifetime.live` before either reset makes a failed
  reset fail closed for family custody. Each reset is attempted separately and
  its failure cannot skip native close. This is grounded in the real ContextVar
  operations; tests should continue to inject before their actual operations,
  as the delta specifies, rather than manufacture a token that was published
  but could not be returned by the real method.
- `AsyncUnitOfWork.aclose` (`async_unit_of_work.py:438`) closes the existing sync
  original and releases all terminal ownership. `UnitOfWork.close` delegates to
  `_terminate` (`unit_of_work.py:189`), which rolls back an active uncommitted
  transaction before native close. No second `__aexit__`, cleanup UoW, or task
  is needed. The proposed scope keeps the caller-owned operation in the original
  task; existing internal worker dispatch remains the adapter's responsibility.
- The terminal outcome gate permits only genuine committed/rolled-back outcomes
  with completed exit after successful entry. A failed commit's `unknown`
  outcome cannot become success even if close physically completes. The
  proposal preserves an existing body/entry/commit/cancellation `BaseException`
  over cleanup and outcome errors. The `entered` distinction is appropriate:
  failed entry may have no transaction outcome, but its primary still propagates.
- `_ClosedEnrollmentLease.close_original` performs its existing three bounded
  original-close attempts. When physical release is still incomplete, it marks
  the positive lease denied and assigns the exact factory quarantine original
  before the quarantine validator can fail. The scope then retains the exact
  original and skips lease exit. If cleanup or retention itself unexpectedly
  raises, the pending lifetime still roots the exact lease/original/factory;
  no failure is mistaken for permission to release the ownership lock.
- `_PositiveLease` registers itself before acquiring its filesystem lock and
  retains that registration while quarantined. Successful scope removal occurs
  only after positive terminal release, actual non-quarantined lease exit, and
  successful token resets. A reset/exit/removal failure may retain a diagnostic
  lifetime after native release; that is intentional bounded-per-failure
  retention, not an active authorization record, because its `live` flag is false.

## Scope boundaries and verification handoff

The scope entry path performs ownership acquisition only. It invokes no current
installation/scope/qualification reader and introduces no provenance override.
The design clarification remains intact: production composition will fix
`installed_intact`, the genuine isolated fixture composition will fix
`offline_fixture`, and the later real guard must use authenticated reconstructed
scope equality instead of adding a guard-local production-only provenance gate.

ROOT's proposed finite tests are proportional to this delta. In particular,
retain explicit observations for successful commit versus normal rollback;
allocation/bind/entry/activation and reset failures; same-task exact borrowing
versus child/plain-scope/post-commit denial; cancellation/unknown commit; and
incomplete physical release retaining the original, factory quarantine, positive
lease, and pending lifetime. The real raw factory must remain unwrapped in
native fixture tests, and the scope itself must own the single original.

This is a source assessment, not runtime verification or full-goal completion.
