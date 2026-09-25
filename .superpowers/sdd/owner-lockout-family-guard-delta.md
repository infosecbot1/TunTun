# Required family qualification guard: complete source proposal

2026-09-25. Source-only standalone collaborator proposal; ROOT owns Python edits
and all runtime checks. Depends on the approved custody delta's
`ActiveInstallationCustodyPort` and `InstallationOwnedMutationScope`. No builders,
writer constructors, HTTP routes, onboarding or production Python are changed here.

## Decision and exact existing dependencies

The guard has required raw-factory, active-custody and trusted-clock dependencies.
It borrows the already-held lease for the exact active task/original, derives the
current authenticated scope from the supplied household/owner identity, invokes
the real current-qualification reader on that same original, then rechecks the
held scope and custody. It never accepts a run ID, receipt, scope, provenance,
lease or successful eligibility flag from its caller.

Existing APIs, not invented adapters:

- `C/deploy/owner_lockout_scope.py:102–143`:
  `lease.require_current_scope_in_uow(original, *, household_id, owner_subject_id)`
  authenticates installation records and current owner generations and returns
  exact `OwnerLockoutScope`.
- `C/deploy/owner_lockout_scope.py:145–176`:
  `lease.require_scope_in_uow(original, expected)` rereads installation/SQL
  authority and compares the complete scope, including provenance.
- `C/adapters/sqlcipher/owner_lockout_repositories.py:1767–1801`:
  `original.owner_lockout.require_current_qualification_in_uow(scope, *, now)`
  authenticates the uniquely selected current run/qualification and all linked
  effects/audit, rejects qualification later than `now`, and rereads current
  scope/current generation and selected rows before returning.
- The custody delta's `require_lease_in_uow` already denies a different task,
  plain same-factory scope, wrong original, quarantined/released original and
  post-commit use. It returns only its exact live held lease. The guard must not
  reacquire an ownership lock after SQL entry.

Here and below `C/` means `apps/core/src/tuntun_core/`.

## Required writer-facing protocol

Append this protocol to `C/services/auth/owner_lockout_ports.py`, after the
custody delta's `ActiveInstallationCustodyPort`. Its imports already include
`IdentityUnitOfWork`, `UUID`, `datetime`, `Protocol` and the qualification type.

```python
class OwnerLockoutFamilyQualificationPort(Protocol):
    def require_uow_factory(self, factory: object) -> None: ...

    async def require_lockout_recovery_qualified_in_uow(
        self,
        uow: IdentityUnitOfWork,
        *,
        household_id: UUID,
        owner_subject_id: UUID,
        now: datetime,
    ) -> OwnerLockoutQualificationV1: ...
```

Accepting `IdentityUnitOfWork` here preserves both writers' current public types.
The concrete implementation's `cast` below is only a static refinement of the
same object whose authority is then checked by custody; it allocates no wrapper
or replacement original. Runtime exact-original enforcement remains in real custody
and the concrete lease. Constructors in the subsequent writer slice must call
`guard.require_uow_factory(uow_factory)` and require the port without a default.

## Complete standalone implementation

Create `C/services/auth/owner_lockout_family.py` with these complete contents:

```python
"""Read current family recovery qualification in the caller's held original."""

from __future__ import annotations

from datetime import datetime
from typing import Protocol, cast
from uuid import UUID

from tuntun_core.services.auth.owner_lockout_ports import (
    ActiveInstallationCustodyPort,
    ClosedEnrollmentLease,
    OwnerLockoutUnitOfWork,
    OwnerLockoutUnitOfWorkFactory,
)
from tuntun_core.services.auth.owner_lockout_records import OwnerLockoutQualificationV1
from tuntun_core.services.storage_time import utc_storage
from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWork


class ClockPort(Protocol):
    def now(self) -> datetime: ...


class OwnerLockoutFamilyQualificationGuard:
    def __init__(
        self,
        factory: OwnerLockoutUnitOfWorkFactory,
        custody: ActiveInstallationCustodyPort,
        clock: ClockPort,
    ) -> None:
        if not callable(factory) or not callable(getattr(clock, "now", None)):
            raise TypeError("owner_lockout_factory_and_clock_required")
        if not callable(getattr(custody, "require_uow_factory", None)) or not callable(
            getattr(custody, "require_lease_in_uow", None)
        ):
            raise TypeError("owner_lockout_active_custody_required")
        custody.require_uow_factory(factory)
        self._factory, self._custody, self._clock = factory, custody, clock

    def require_uow_factory(self, factory: object) -> None:
        if factory is not self._factory:
            raise TypeError("owner_lockout_factory_mismatch")
        self._custody.require_uow_factory(factory)

    def _require_same_lease(
        self,
        original: OwnerLockoutUnitOfWork,
        lease: ClosedEnrollmentLease,
    ) -> None:
        if self._custody.require_lease_in_uow(original) is not lease:
            raise PermissionError("owner_lockout_active_custody_changed")

    async def require_lockout_recovery_qualified_in_uow(
        self,
        uow: IdentityUnitOfWork,
        *,
        household_id: UUID,
        owner_subject_id: UUID,
        now: datetime,
    ) -> OwnerLockoutQualificationV1:
        if any(
            type(identifier) is not UUID or identifier.int == 0
            for identifier in (household_id, owner_subject_id)
        ):
            raise TypeError("owner_lockout_exact_identity_required")
        supplied_time = utc_storage(now)
        original = cast(OwnerLockoutUnitOfWork, uow)
        lease = self._custody.require_lease_in_uow(original)
        started_at = utc_storage(self._clock.now())
        if started_at < supplied_time:
            raise PermissionError("owner_lockout_family_clock_regressed")

        scope = await lease.require_current_scope_in_uow(
            original,
            household_id=household_id,
            owner_subject_id=owner_subject_id,
        )
        self._require_same_lease(original, lease)
        qualification = await original.owner_lockout.require_current_qualification_in_uow(
            scope, now=now
        )
        self._require_same_lease(original, lease)
        if type(qualification) is not OwnerLockoutQualificationV1:
            raise TypeError("owner_lockout_exact_qualification_required")

        # Reread using the already-held lease; never acquire a second lock/writer.
        await lease.require_scope_in_uow(original, scope)
        self._require_same_lease(original, lease)
        finished_at = utc_storage(self._clock.now())
        if finished_at < started_at:
            raise PermissionError("owner_lockout_family_clock_regressed")
        return qualification
```

No catching/conversion is needed: scope, qualification, task, clock and terminal
errors propagate to the caller-owned mutation scope, which retains ownership
through rollback/positive original close. The guard never calls `_factory()`,
`acquire`, `bind_original`, `open`, `commit`, `rollback`, `aclose` or lease exit.
The real repository remains responsible for authenticated receipt/run linkage;
the guard does not replace that reader with a second partial projection check.

The final lease recheck is small and intentional. The qualification reader's
final recheck is SQL-only; the final lease call rereads signed external records
and exact closure under the same continuously held ownership lock. Its additional
awaits cannot authorize a different task/original: custody is checked again before
return. This is not a second transaction and introduces no late lock acquisition.

## Time semantics and the concrete adjacent freshness issue

`now` is passed unchanged to the current reader. A caller time before the actual
qualification continues to deny even if the guard's later trusted-clock sample is
newer. A supplied time later than the trusted clock denies before scope discovery.
Both clock samples use the existing exact-aware-datetime `utc_storage` contract;
backward clock movement across awaited reads denies before guard return.

This adds no expiry/max-age policy to recovery qualification. The current record
has `qualified_at` but no expiry (`owner_lockout_records.py:293–321`), and the reader
requires only `qualified_at <= now` (`owner_lockout_repositories.py:1796–1797`).
Historical winning session expiry/revocation must not become a guard prerequisite.
Thus a forward clock advance during these read-only checks cannot make a valid
qualification expire. No second qualification query solely for elapsed time is
necessary.

There is a **writer integration** freshness window, not a missing guard policy:
`ProfileService.create` checks the action passkey at `profiles.py:177–178` before
its awaited owner check; enrollment checks it in `_require_request_authorization`
before awaited owner/profile/consent reads. Both use the existing 120-second policy
(`profiles.py:133–148`, `enrollment.py:336–352`). Adding the guard adds awaited
work before insertion. Integration must recheck those existing freshness rules
after the guard, before insert, using a fresh service-clock sample. Enrollment
must also keep its already-authenticated consent current at that final timestamp:
`ConsentService.require_current_in_uow` rejects `expires_at <= now`
(`consent.py:528–546`). A test that advances the fixture clock across the guard
must deny when an existing passkey or consent deadline is crossed. Do not put
action/consent/private-policy inputs into this recovery guard or invent new TTLs.

## Concrete existing writer placements for the subsequent slice

In `C/services/identity/profiles.py::ProfileService.create`, immediately after
`_guardian_generation_for_create` returns (`:192–197`), before label sealing,
profile construction and `uow.profiles.insert` (`:220`):

```python
await self._lockout_family.require_lockout_recovery_qualified_in_uow(
    uow,
    household_id=command.household_id,
    owner_subject_id=auth.subject_id,
    now=now,
)
```

The earlier `auth.subject_id is None` branch already denies. The authenticated
actor is the owner; **do not** pass the new profile's `command.subject_id`.
`create_in_uow` delegates to this same method, preserving exact active-UoW checks.

In `C/services/identity/enrollment.py::EnrollmentService._request_in_active_uow`,
after the existing current owner/profile/consent checks (`:364–400`) and before
`uow.enrollments.create` (`:401`):

```python
await self._lockout_family.require_lockout_recovery_qualified_in_uow(
    uow,
    household_id=command.action_binding.household_id,
    owner_subject_id=auth.subject_id,
    now=now,
)
```

The method's existing assertion narrows the subject. The supplied owner is again
the action actor, **not** the profile being enrolled. Both direct requests and
`IdentityLocalActionProvider`/prepared requests reach this common actual writer.
Do not add the guard to cancellation, capture progress, consent, recovery or other
unrelated operations. Required constructor injection and the final existing-policy
freshness rechecks belong to the next writer/composition slice, not this module.

## Trusted provenance remains a composition decision

Use this exact real guard for both installed and genuine offline acceptance.
Its custody authority supplies authenticated provenance from the required trusted
constructor: production builder fixes `installed_intact`; isolated fixture builder
fixes `offline_fixture`. Scope equality and the authenticated current reader deny
cross-provenance evidence. There is no guard-local provenance argument, installed-
only hardcoded gate, `allow_offline` switch or receipt relabeling. This is the
frozen plan's explicit contract (`2026-09-24-owner-lockout-transaction.md:2011–2018`
and `:2928–2930`), detailed in `owner-lockout-family-custody-design.md:209`.
The existing installed non-onboarding branch may proceed; unsupported onboarding
still lacks its separate genuine setup producer and remains unsupported.

## Finite guard verification for ROOT

Create `tests/integration/storage/test_owner_lockout_family_guard.py`. Reuse
`lockout_case`, `_prepared_login`/`_prove`, `_authority(case)` from the closed-scope
tests, `_canonical_await`, `_snapshot_in_uow` and `owner_custody_for`. Compose
`InstallationOwnedMutationScope(case.factory, _authority(case))` and the exact
guard above. Let `scope.open()` own its original; do not wrap it with
`owner_original` and accidentally allocate another writer.

1. Genuine phase 4 after `_prepared_login` denies; genuine committed phase 5 after
   `_prove` returns the exact actual receipt. Explicitly assert `offline_fixture`.
   Expire the winning session as in `test_owner_lockout_current_qualification.py`;
   the real guard still returns the same receipt without requalifying it.
2. Inside each guard call, snapshot the complete SQL image before/after and assert
   equality; original remains `active`, not exited/released. The scope's normal
   no-commit exit rolls it back. Custody observations show exactly one allocated
   original and positive close before ownership release. The guard itself makes
   no factory call, mutation or transaction lifecycle call.
3. Constructor wrong-factory and missing custody/clock deny. Wrong original, plain
   same-factory scope, copied child task and post-commit/post-exit borrowing deny
   before discovery. Reuse the real custody suite's bounded instrumentation;
   do not create a successful allow-custody double.
4. Different exact owner/household UUIDs, malformed/non-UUID/nil identities and naive
   or non-datetime timestamps deny. Forward-supplied `now` denies against current
   clock; `now` before genuine qualification still reaches the repository's
   existing clock-regression denial. Move the same fixture clock backward during
   a real delegated reader/scope call and require final guard denial.
5. Preserve the existing genuine current-epoch, signed-ready/closure, HMAC and
   selected-receipt negatives; check denial propagates through this guard while
   its original stays owned. Exercise final scope recheck by delegating the real
   first discovery/read and injecting a denial only at the final recheck; preserve
   that failure and positive close. Do not spoof a successful scope or receipt.

Both actual writer positives with fresh real action grants remain mandatory in
the subsequent dual-writer slice. These standalone guard checks do not claim
builder adoption, attended installed success, or completion of the full family
goal. No runtime checks were performed for this Markdown proposal.
