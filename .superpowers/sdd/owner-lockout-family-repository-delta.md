# Current qualification reader: complete source proposal

2026-09-24. Source-only proposal. No Python, native SQL, tests, imports, installed
operations or Git writes were performed by this subagent. ROOT owns implementation
and verification. This is the current recovery qualification reader component,
**not** the complete production family/onboarding guard.

## Exact API and prerequisites

Add to `OwnerLockoutRepositoryPort` in
`apps/core/src/tuntun_core/services/auth/owner_lockout_ports.py`, immediately after
`require_qualification_in_uow`:

```python
    async def require_current_qualification_in_uow(
        self, scope: OwnerLockoutScope, *, now: datetime
    ) -> OwnerLockoutQualificationV1: ...
```

The caller supplies a scope obtained/authenticated from the actual closed
installation under its original-bound `ClosedEnrollmentLease`. The repository
does not select an installation from a browser run UUID, acquire a different UoW,
or create/commit any evidence. Internal offline fixtures can use their genuine
`offline_fixture` scope; this does not make their evidence eligible for production
or prove attended onboarding. ROOT owns scope discovery and original custody.

The repository rechecks current owner/profile/authority generations and reads the
existing recovery epoch. It accepts the final valid generation `MAX_GENERATION`;
`require_reservation_scope_in_uow` is unsuitable because it rejects that generation
to reserve capacity for a future increment. The reader never initializes an epoch.

## Complete repository helper

Add this function after `_reservation_requests_in_tx` in
`apps/core/src/tuntun_core/adapters/sqlcipher/owner_lockout_repositories.py`.
All referenced imports/types/helpers already exist in that file.

```python
def _current_qualification_rows_in_tx(
    tx: UnitOfWorkProtocol,
    *,
    scope: OwnerLockoutScope,
) -> tuple[int, PackedRow, PackedRow]:
    observed = current_owner_projection_in_tx(
        tx, scope.household_id, scope.owner_subject_id
    )
    if observed != (
        scope.owner_generation,
        scope.profile_version,
        scope.subject_authority_generation,
    ):
        raise PermissionError("owner_lockout_current_scope_changed")
    epochs = tx.exec_driver_sql(
        "SELECT owner_admin_recovery_generation FROM owner_admin_recovery_epochs "
        "WHERE household_id=? AND owner_subject_id=? LIMIT 2",
        (scope.household_id, scope.owner_subject_id),
    ).fetchall()
    if (
        len(epochs) != 1
        or type(epochs[0][0]) is not int
        or not 1 <= epochs[0][0] <= MAX_GENERATION
    ):
        raise PermissionError("owner_lockout_epoch_invalid")
    generation = epochs[0][0]
    parameters = (
        scope.installation_epoch_id,
        scope.household_id,
        scope.owner_subject_id,
        generation,
    )
    runs = tx.exec_driver_sql(
        "SELECT * FROM owner_lockout_runs "
        "WHERE installation_epoch_id=? AND household_id=? AND owner_subject_id=? "
        "AND recovery_generation_after=? "
        "AND (state IN ('replacement_committed','replacement_login_verified') "
        "OR replacement_evidence_json IS NOT NULL) LIMIT 2",
        parameters,
    ).fetchall()
    qualifications = tx.exec_driver_sql(
        "SELECT * FROM owner_lockout_qualifications "
        "WHERE installation_epoch_id=? AND household_id=? AND owner_subject_id=? "
        "AND recovery_generation=? LIMIT 2",
        parameters,
    ).fetchall()
    if len(runs) > 1 or len(qualifications) > 1:
        raise PermissionError("owner_lockout_current_qualification_ambiguous")
    if len(runs) != 1 or len(qualifications) != 1:
        raise PermissionError("owner_lockout_current_qualification_required")
    return (
        generation,
        _pack_row(_scalar_row(runs[0])),
        _pack_row(_scalar_row(qualifications[0])),
    )
```

Both discovery queries are bounded to two rows and use existing scope indexes.
They are deliberately independent: a bare qualification row is never authoritative,
and duplicate committed runs deny even if a qualification uniqueness constraint
would normally prevent a second receipt. Failed/cancelled earlier attempts with no
replacement evidence do not conflict with the genuine winner. The extra replacement
evidence predicate keeps a corrupted state discriminator from hiding a committed
competitor. No other installation/household/owner or historical recovery generation
is searched or used as fallback.

## Complete repository method

Add this method to `SqlOwnerLockoutRepository`, immediately after
`require_qualification_in_uow`. No new imports are needed.

```python
    async def require_current_qualification_in_uow(
        self, scope: OwnerLockoutScope, *, now: datetime
    ) -> OwnerLockoutQualificationV1:
        if type(scope) is not OwnerLockoutScope:
            raise TypeError("owner_lockout_exact_scope_required")
        validated = OwnerLockoutScope.model_validate(
            scope.model_dump(mode="python"), strict=True
        )
        if validated != scope:
            raise PermissionError("owner_lockout_current_qualification_scope_mismatch")
        timestamp = utc_storage(now)
        read_rows = partial(_current_qualification_rows_in_tx, scope=validated)
        before = await self._uow.run_sync(read_rows)
        generation, run_items, qualification_items = before
        observed = parse_run_columns(dict(run_items), self._authenticator)
        if (
            observed.scope != validated
            or observed.state != "replacement_login_verified"
            or observed.revision != 5
            or observed.reservation.recovery_generation_after != generation
        ):
            raise PermissionError("owner_lockout_current_qualification_scope_mismatch")
        run = await self.load_in_uow(observed.run_id)
        if run != observed:
            raise PermissionError("owner_lockout_run_changed")
        if await self._row(
            "owner_lockout_qualifications", "run_id", str(run.run_id)
        ) != dict(qualification_items):
            raise PermissionError("owner_lockout_current_qualification_lookup_mismatch")
        await self.require_committed_effects_in_uow(run)
        qualification = await self.require_qualification_in_uow(run)
        if qualification.qualified_at > timestamp:
            raise PermissionError("owner_lockout_qualification_clock_regressed")
        await self.require_current_scope_in_uow(run, committed=True)
        if await self._uow.run_sync(read_rows) != before:
            raise PermissionError("owner_lockout_current_qualification_changed")
        return qualification
```

`load_in_uow` authenticates the run, retirement snapshot/receipt, qualification,
login evidence and qualification audit. `require_committed_effects_in_uow` also
checks current owner/epoch, historical retirement effects, immutable replacement
credential material, original SQL closure/intent scope and replacement audit.
`require_qualification_in_uow` authenticates the selected receipt and its exact
login/run/audit links again. The final scope and discovery checks retain the same
epoch and complete observed rows through awaited validation.

`now` rejects a future qualification after clock regression. It does not impose
an expiry on the successful ceremony, re-run challenge freshness, inspect the old
DPoP replay entry, or demand that the winning session remain alive. Historical
credential lifecycle movement is handled by the existing committed-effects reader.

Expected denial names coordinated with the test subagent:

- Phase 4 with login evidence but no qualification:
  `owner_lockout_current_qualification_required`.
- Current epoch advanced beyond the stored qualification:
  `owner_lockout_current_qualification_required`.
- Duplicate matching committed runs/qualification rows:
  `owner_lockout_current_qualification_ambiguous`.
- Authenticated run has another complete scope/phase/generation:
  `owner_lockout_current_qualification_scope_mismatch`.
- Existing parser/authenticator/history errors propagate unchanged and deny.

## Exact existing closure authority and remaining onboarding dependency

The current closure authority is concrete and reusable:

1. `ClosedEnrollmentAuthority` requires the exact `ReleaseLayout` and
   `AsyncUnitOfWorkFactory`; `require_uow_factory` enforces identity.
2. `_ClosedEnrollmentLease` acquires the ownership-store lock before original
   entry; `bind_original` and `require_scope_in_uow` require that exact original.
3. `installed_ownership_context` resolves the installed target/account/home/key
   context outside SQL. `read_closed_enrollment_records_locked` verifies canonical,
   signed `intent.json` and `ready.json`, checks the intent against that current
   context, and requires canonical `closed.json` with reason `enrolled`.
4. `closed_owner_projection_in_tx` verifies restore/database identity and compares
   the original transaction's `installation_ownership` state, full canonical intent,
   intent digest, closure operation, household and owner. It then obtains current
   owner/profile/authority generations.
5. `scope_from_authenticated_installation` derives installation/source commitments
   from `OwnershipIntent` and compares the complete scope. Installed source fields
   include install record, approval, source policy, consumed claim, preflight report
   and candidate manifest commitments.

The existing dependency cannot prove the additional onboarding requirement in
`owner-lockout-persistence-design.md:521–524`:

- `owner_lockout_records.py:80` declares `original_setup_request_id: None` and
  `scope_from_authenticated_installation` explicitly assigns `None` (:961).
- The only provenance values are `installed_intact` and `offline_fixture`; no
  attended-setup evidence or producer is present in this model.
- `OwnershipFence.first_operation_id` is an enrollment closure operation, not an
  authenticated original setup request. `OwnershipIntent.install_record_id` is
  an installation record. Neither can be renamed or copied into a setup receipt.
- The current offline fixture creates `ClosedEnrollmentAuthority(...,
  execution_provenance="offline_fixture")`; a genuine DPoP receipt created from
  that fixture retains exactly that provenance. It does not upgrade it.

Therefore this reader can be implemented and checked now. A complete production
family/onboarding guard still needs a genuine original-setup/attended-installed
evidence producer and authoritative same-original reader, bound to this installation,
closure, household and owner. Its absence must deny the full onboarding requirement.
Do not widen the receipt schema, invent an attendance bit, synthesize a setup UUID,
or treat `installed_intact` alone as that evidence in this component. No new policy
question is needed for the reader; the missing onboarding producer remains distinct
work under the already adopted requirement.
