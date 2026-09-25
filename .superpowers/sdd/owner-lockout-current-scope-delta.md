# Authenticated current scope discovery on the bound closed lease

2026-09-24. Complete source proposal; Markdown only. ROOT owns Python edits and
all runtime/native verification. This is one prerequisite for the independent
family guard, not production composition or completion of the family writers.

## Adopted boundary and correction

`owner-lockout-persistence-design.md:191` permits `original_setup_request_id=None`
for a trusted already-owned non-onboarding scope. The original setup receipt and
attended installed provenance requirement at lines521–524 is **for onboarding**.
The earlier repository-delta note's broad implication that missing onboarding
evidence blocks all production family guard work was incorrect. It does not block
this discovery method or the trusted, already-owned `installed_intact` branch.
No record/schema or policy change is proposed. Offline fixture evidence remains
offline fixture evidence and cannot qualify an attended installation.

The method takes only the actual bound original and exact household/owner IDs.
It obtains installation epoch, installation/source commitments, database genesis,
closure, current owner/profile/authority generations and execution provenance
from existing authorities. It does not accept an expected installation scope,
run ID, provenance, epoch or any browser success flag. Recovery generation is
deliberately absent from `OwnerLockoutScope`; the current qualification reader
authenticates the existing recovery epoch in this same original next.

## Public port addition

In `apps/core/src/tuntun_core/services/auth/owner_lockout_ports.py`, add this to
`ClosedEnrollmentLease` immediately after `bind_original`. `UUID` is already imported.

```python
    async def require_current_scope_in_uow(
        self,
        uow: OwnerLockoutUnitOfWork,
        *,
        household_id: UUID,
        owner_subject_id: UUID,
    ) -> OwnerLockoutScope: ...
```

Keep existing `require_scope_in_uow(uow, expected) -> None` intact. The new method
discovers the current scope; the existing method continues comparing the complete
current scope with an existing frozen run's expected scope.

## Shared closed identity projection

In `apps/core/src/tuntun_core/adapters/sqlcipher/owner_lockout_repositories.py`,
replace the current `closed_owner_projection_in_tx` block with these two functions.
All imports already exist. This extracts the existing identity comparison without
weakening or changing the existing wrapper's input/error semantics.

```python
def closed_owner_identity_projection_in_tx(
    tx: UnitOfWorkProtocol,
    database: Path,
    intent_json: bytes,
    intent_digest: str,
    closure_id: str,
    *,
    household_id: str,
    owner_subject_id: str,
) -> tuple[int, int, int]:
    _require_restore_database_in_tx(tx, database=database)
    row = ownership_row_in_tx(tx)
    if (
        row["state"] != "closed_enrolled"
        or row["scope_json"] != intent_json.decode("utf-8")
        or row["scope_sha256"] != intent_digest
        or row["closure_id"] != closure_id
        or row["household_id"] != household_id
        or row["subject_id"] != owner_subject_id
    ):
        raise PermissionError("owner_lockout_closed_scope_mismatch")
    return current_owner_projection_in_tx(tx, household_id, owner_subject_id)


def closed_owner_projection_in_tx(
    tx: UnitOfWorkProtocol,
    database: Path,
    intent_json: bytes,
    intent_digest: str,
    closure_id: str,
    expected: OwnerLockoutScope,
) -> tuple[int, int, int]:
    return closed_owner_identity_projection_in_tx(
        tx,
        database,
        intent_json,
        intent_digest,
        closure_id,
        household_id=expected.household_id,
        owner_subject_id=expected.owner_subject_id,
    )
```

This helper never accepts SQL projections as an installation authority. Its intent
and closure arguments come from the locked, verified installed records. It checks
the original's actual database path/restore boundary, strict singleton ownership
projection, canonical intent and digest, closure, and exact household/owner before
reading current owner authority. `current_owner_projection_in_tx` retains its
bounded query and exact positive generations, active/unrevoked subject and owner
profile requirements. No writes, initialization, epoch reads or fallbacks occur.

## Complete lease method

In `apps/core/src/tuntun_core/deploy/owner_lockout_scope.py`, add:

```python
from uuid import UUID
```

Replace the one-line repository helper import with:

```python
from tuntun_core.adapters.sqlcipher.owner_lockout_repositories import (
    closed_owner_identity_projection_in_tx,
    closed_owner_projection_in_tx,
)
```

Add this method to `_ClosedEnrollmentLease`, immediately before the existing
`require_scope_in_uow`. The existing method body remains unchanged.

```python
    async def require_current_scope_in_uow(
        self,
        uow: AsyncUnitOfWork,
        *,
        household_id: UUID,
        owner_subject_id: UUID,
    ) -> OwnerLockoutScope:
        if type(uow) is not AsyncUnitOfWork:
            raise TypeError("owner_lockout_exact_original_required")
        if any(
            type(identifier) is not UUID or identifier.int == 0
            for identifier in (household_id, owner_subject_id)
        ):
            raise TypeError("owner_lockout_exact_identity_required")
        if uow is not self._original or self._store is None or self._denied:
            raise PermissionError("owner_lockout_original_scope_required")
        # Resolve native account/key authority on the caller, never the SQL worker.
        context = installed_ownership_context(self._layout)
        intent, fence = read_closed_enrollment_records_locked(self._store, context)
        household = str(household_id)
        owner = str(owner_subject_id)
        generations = await uow.run_sync(
            lambda tx: closed_owner_identity_projection_in_tx(
                tx,
                self._layout.database,
                intent.canonical(),
                intent.digest(),
                fence.first_operation_id,
                household_id=household,
                owner_subject_id=owner,
            )
        )
        return scope_from_authenticated_installation(
            intent,
            enrollment_closure_id=fence.first_operation_id,
            household_id=household,
            owner_subject_id=owner,
            owner_generation=generations[0],
            profile_version=generations[1],
            subject_authority_generation=generations[2],
            execution_provenance=self._provenance,
        )
```

The entry rejects UoW wrappers, nil/string IDs and another original before native
context lookup or SQL. Its ownership lease was already acquired and bound by the
caller. `read_closed_enrollment_records_locked` verifies canonical signed intent
and ready records against the current installed context, requires the enrolled
fence, and checks exact intent/ready epoch and genesis linkage. Only the trusted
authority constructor determines `_provenance`; no request argument can change it.
`scope_from_authenticated_installation` supplies the complete strict scope, including
the permitted `None` setup request for already-owned non-onboarding installations.

The method neither allocates/enters another UoW nor commits, rolls back, closes,
rebinds or releases the caller's original/lease. It does not become a family guard
by itself: the caller still authenticates current qualification and its existing
fresh action/owner/guardian/consent/privacy authority before a family mutation.

## Composition shape for the next guard step

This illustrates sequencing only, not a new service/writer implementation:

```python
scope = await bound_lease.require_current_scope_in_uow(
    original,
    household_id=household_id,
    owner_subject_id=owner_subject_id,
)
qualification = await original.owner_lockout.require_current_qualification_in_uow(
    scope, now=now
)
```

The trusted already-owned production branch requires derived provenance
`installed_intact`; fixture callers retain `offline_fixture`. An onboarding branch
still requires its genuine original setup/attended evidence separately. Neither
branch should obtain the initial scope from a stored run, a qualification receipt,
the UI or caller-selected installation fields. No optional production fallback is
introduced by this prerequisite.

## Concrete test seams and custody

Extend the existing closed-scope native test seam rather than creating another
fixture family. `tests/integration/storage/test_owner_lockout_closed_scope.py`
already provides `_authority`, `_leased_original`, `_installation`,
`_released_rollback`, genuine signed isolated installation records and tamper
helpers. All test runtime belongs to ROOT.

- Positive read: under `_authority(case).acquire()` and `_leased_original(case,
  lease)`, call the new method with UUIDs from `case.run.scope`, assert full equality
  to that scope and unchanged SQL snapshots, then roll back and confirm original
  positive release before the lease exits. Assert fixture provenance stays
  `offline_fixture` and setup request stays `None`; never relabel it installed.
- Actual generation discovery: reuse `_change_current_owner_generation(case)` in
  its own completed original. The new method must return that current generation;
  existing `require_scope_in_uow(original, case.run.scope)` must still reject the
  stale frozen scope with `owner_lockout_complete_scope_mismatch`. This distinguishes
  actual discovery from borrowing a run/fixture scope.
- Authentication negatives: reuse the existing signed-record/ready/closure tamper
  helpers and call the new method directly. A missing/bad signature, mismatched
  epoch or closure, restore fence, or different household/owner must deny. Existing
  error types/reasons propagate; cross-identity SQL comparison uses
  `owner_lockout_closed_scope_mismatch`. Test the shared identity helper's actual
  database mismatch through the existing exact-original pattern.
- Original boundary: adapt the existing never-entered second genuine original test
  to this method; it must fail with `owner_lockout_original_scope_required` before
  any lookup and leave the bound original unchanged. Close the unused allocation
  with `close_owner_original`, not an invented transaction. Exact/nil-ID rejection
  can be verified before `run_sync` through the same bound-original fixture.

Retain existing lock ordering: ownership lease first, actual original second;
close the actual original completely before releasing the ownership lease. Use
the established `_canonical_await` and custody harness for same-task native work,
retain the lease/original on uncertain cleanup, and preserve body failures. The
new method must never own cleanup or open a test helper's nested native original.
Existing closed-scope tests continue exercising the unchanged comparison wrapper.

No additional source dependency or policy decision blocks this slice.
