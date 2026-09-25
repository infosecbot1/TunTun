# Next internal component: independent family qualification fences

2026-09-24. Source-only inventory, **family fences unimplemented**. The real first
ordinary DPoP qualifier is now source-applied; ROOT is finishing its finite runtime
checks. This note adds no Python, full implementation plan, test matrix or policy.

## Adopted contract

`owner-lockout-persistence-design.md:501–527,590–679` and
`owner-lockout-task4-current-boundary.md` already require both real family writers
to authenticate current-scope qualification inside their own mutation original,
in addition to all existing action/passkey/guardian/consent/privacy checks.
The fresh ordinary login alone leaves phase 4; only committed real DPoP establishes
phase 5. Family authorization cannot follow a browser flag, route precheck or an
uncommitted qualification observed in some other transaction.

The adopted narrow port is
`require_lockout_recovery_qualified_in_uow(uow, *, household_id, owner_subject_id,
now) -> OwnerLockoutQualificationV1`. It is a required production dependency with
same-factory/clock/installation authority/commitment composition; no optional None
or always-allow production fallback. It reads, never creates qualification.

## Exact current writers and entry coverage

- `services/identity/profiles.py:174` `ProfileService.create`: gets the active UoW,
  checks fresh action-bound passkey, exact parameters/household and current owner/
  guardian via `_guardian_generation_for_create`; insert the guard after that
  authority check and before `uow.profiles.insert` (:220). `create_in_uow` (:224)
  checks exact active-scope identity then delegates to `create`; both are covered.
  `IdentityMutationCoordinator.create_profile` (`identity/consent.py:1145`) consumes
  the action grant in its writer and reaches this same service. Ordinary create
  still permits only ADULT/K2/N1; first-owner initialization stays separate.
- `services/identity/enrollment.py:358` `_request_in_active_uow`: rechecks current
  owner, live/version-matched profile and exact current consent before
  `uow.enrollments.create` (:401). Add the independent guard before that mutation.
  `request` (:113), `request_in_uow` (:135), `EnrollmentMutationCoordinator.request`
  (:430) and `IdentityLocalActionProvider.execute_in_uow`
  (`actions/providers/identity.py:44`) all converge here; preserve their distinct
  direct-action ownership and prepared-action entry checks.

## Small missing dependencies

- A bounded current-installation/household/owner/recovery-generation lookup and
  authenticated guard are missing. Existing `SqlOwnerLockoutRepository` methods
  `load_in_uow`, `require_qualification_in_uow`, `require_current_scope_in_uow` and
  `require_committed_effects_in_uow` supply authenticated run/receipt/login/audit,
  current owner/epoch and historical retirement checks once the exact run is found.
  Do not use a bare qualification SQL row or caller-selected public run UUID.
- Reuse current installation closure/authenticated scope and existing epoch;
  missing/stale/cross-owner/cross-installation/conflicting/corrupted evidence denies.
  Preserve the original setup/closure and attended-installed provenance requirement
  for onboarding; real onboarding receipt production remains distinct work and
  must not be fabricated from the new DPoP receipt or offline fixture provenance.
- The historical winning session may expire or be revoked; that does not erase
  qualification. Require the current action authority/current generation, not
  liveness of the historical winning session or its old replay row.
- `SqlIdentityMutationScope` (`identity/runtime.py:185`) already owns the active
  original. Existing closed-installation lease scope checks require a bound original;
  make custody/factory integration explicit at mutation-scope entry, preserving
  lock ordering. The guard must not open a nested writer or commit the caller.
- Wire required dependencies through `_build_task1_identity_services`
  (`bootstrap/container.py:4361`, constructors :4427/:4438), with required facades
  registered before first factory use. This identifies source composition work,
  not permission to alter installed/public composition or listener policy.

## Existing test seams and next bounded step

Reuse the genuine reservation→candidate→factors→replacement→normal-login→DPoP
helpers in `tests/integration/storage/test_owner_lockout_dpop.py` and the existing
`tests/owner_lockout_support.py` custody/factory/audit keys. Positive family evidence
must continue from actual committed qualification and a fresh action-bound grant.
`tests/unit/identity/test_profiles.py` covers owner/guardian and exact in-UoW entry;
`test_enrollment.py` covers direct/in-UoW, bound passkey, profile/consent and privacy
behavior; `tests/integration/identity/test_enrollment_sql.py` and
`test_production_container_wiring.py` expose genuine SQL and constructor seams.
`tests/identity_support.py:546/:563` and `tests/e2e/test_privacy_interrupt.py:758`
are existing constructor consumers, not authority to inject bypasses in production.
Next: detail this one guard/current-scope lookup plus both call sites before source
implementation; retain both independent fences and existing authorization behavior.
Public routes, recovery transport, installed listeners and onboarding production are outside this component.
