# Bound-lease current scope discovery — proposal review

2026-09-24. Independent source-only review of
`owner-lockout-current-scope-delta.md` against the existing lease, closed/current
owner projections, restore boundary, and protocol. The proposal is not applied
source or runtime evidence. No Python edits, imports, tests, native runtime,
network, installed-system access, or Git operations were performed. Only this
Markdown report was written. The previous qualification reader was not rereviewed.

## Verdict

No concrete correctness blocker found in the proposed discovery slice. It is
suitable for ROOT to apply and verify with the separately prepared genuine cases.
No additional implementation or test-matrix expansion is requested by this review.

## Checked authority and custody boundaries

References to production paths below are relative to `apps/core/src/tuntun_core/`.

- The new port (`owner-lockout-current-scope-delta.md:32`) takes the caller's
  original and exact household/owner UUIDs. The method (`:125`) does not accept a
  run, qualification, expected installation scope, supplied generation, epoch,
  commitment, or provenance. It creates the returned scope only after deriving
  generations from actual SQL and installation fields from authenticated records.
  The existing strict scope constructor therefore receives observed values rather
  than a fabricated expected scope.
- The proposed entry checks exact `AsyncUnitOfWork` type, nonzero exact UUIDs,
  identity with the lease's bound `_original`, an acquired store, and non-denied
  custody before `installed_ownership_context` or SQL lookup (`:132`). It then
  invokes `run_sync` only on that same original. It neither binds another original
  nor opens a new transaction. Existing acquisition/binding/positive-close duties
  stay with the caller; the new method does not acquire or release the lease.
- Native installed context remains resolved on the caller, outside the SQL worker,
  exactly as in `deploy/owner_lockout_scope.py:98`. The existing
  `deploy/installation_ownership.py:182` validates the installed account, home and
  database layout and resolves the installed approval/key context. The unchanged
  `read_closed_enrollment_records_locked` (`deploy/owner_lockout_scope.py:183`)
  verifies signed canonical intent and ready records, intent/account/key/home
  binding, matching ready intent digest/epoch/genesis, and the enrolled closure.
  The proposal reuses this full path rather than promoting a SQL row to installed
  authority.
- The extracted identity helper (`owner-lockout-current-scope-delta.md:53`)
  preserves all comparisons in the actual
  `adapters/sqlcipher/owner_lockout_repositories.py:151`: restore/database binding,
  strict singleton ownership projection, `closed_enrolled` state, exact canonical
  intent/digest, closure, household, and owner. It then calls the existing bounded
  current-owner projection (`:97`), preserving positive exact generations, active
  and unrevoked subject, owner profile class, and exact owner/household linkage.
- `_require_restore_database_in_tx`
  (`adapters/sqlcipher/restore_ownership.py:40`) still receives the actual worker
  original. It requires the exact active SQL UoW/native connection/terminal/path
  guard, revalidates storage, and checks `PRAGMA database_list` against the lease's
  database. The extraction does not replace this check with a caller path assertion.
- The existing `closed_owner_projection_in_tx` wrapper keeps its signature and
  forwards the same expected household/owner values to the shared helper. The
  existing `require_scope_in_uow` body is explicitly unchanged: it still derives
  the complete current scope and compares it with the frozen expected scope
  (`deploy/owner_lockout_scope.py:118`). Discovery of a changed current generation
  consequently does not make a stale frozen-run comparison succeed.
- The discovery method and its shared SQL helper contain no inserts, updates,
  epoch initialization, commit, rollback, close, or alternate UoW allocation.
  Existing installed-record reading and the existing fence durability check are
  retained. Recovery generation is intentionally outside `OwnerLockoutScope` and
  remains a separate same-original qualification check.

## Provenance and remaining scope

`_provenance` comes from the existing trusted authority/lease composition
(`deploy/owner_lockout_scope.py:158`), and the new method provides no request
argument that can override it. The existing scope constructor supplies
`original_setup_request_id=None`, which the adopted persistence design at line 191
permits for trusted already-owned non-onboarding scope. The proposal correctly
keeps the line 521 setup/attended evidence requirement specific to onboarding;
missing onboarding production does not block this already-owned discovery slice.

The eventual production guard must require the trusted `installed_intact` branch;
the proposal does not relabel `offline_fixture` or claim attended eligibility.
It also does not claim completed family writer integration. Shared custody before
both actual writer paths, fresh family authorization and the remaining owner,
guardian, consent, privacy, and action-ownership checks remain separate obligations.
These are stated component boundaries, not a blocker to applying this proposal.
