# Required family guard in both real writers

2026-09-25. Complete source-only writer proposal. ROOT owns Python edits/runtime.
No production/test Python, native commands, Git, network or installed state changed.
The real guard/custody and their genuine standalone tests are preceding slices.
This proposal does not invent a production release layout or an onboarding receipt.

## Narrow decision

Both service constructors gain a required keyword-only
`lockout_family: OwnerLockoutFamilyQualificationPort`. Construction validates the
two required methods and calls its exact-factory check. Only the common create/
enrollment request writer calls the guard; unrelated service operations do not.

Keep all prior current-owner, guardian, parameter, action ownership, privacy and
consent checks. After the added awaited guard, resample the existing service clock
and recheck the existing passkey limit (120 seconds, equality still allowed).
Enrollment also rereads its current authenticated consent in the same original,
then rechecks its temporal bounds after that awaited read. It rechecks privacy at
the final insertion boundary. These are the existing policies, not new TTLs.

The shared in-memory fixture gets an explicit factory-bound **deny-only** guard.
It records the exact call then raises; it cannot produce fake qualification.
Consequently legacy unit family-positive tests need explicit reviewed migration;
they must not be silently kept green with a universal allow. The minimal unit
tests below check protocol wiring and denial-before-insert only. Genuine positive
and deadline-crossing acceptance belongs to the real fixture writer slice being
prepared in `owner-lockout-family-fresh-grants-proposal.md`.

## 1. ProfileService complete changed members

In `apps/core/src/tuntun_core/services/identity/profiles.py`, add this import:

```python
from tuntun_core.services.auth.owner_lockout_ports import OwnerLockoutFamilyQualificationPort
```

Replace `ProfileService.__init__` and `ProfileService.create` with these complete
members. All other members remain unchanged, including exact-UoW `create_in_uow`.

```python
    def __init__(
        self,
        uow_factory: IdentityUnitOfWorkFactory,
        mutation_scope: MutationScopePort,
        audit_ledger: AuditLedgerPort,
        consent_service: ConsentReadPort,
        subject_revocations: SubjectAuthorityRevocationCascade,
        profile_crypto: ProfileCryptoPort,
        parameter_verifier: ActionParameterBindingVerifier,
        action_binding_verifier: ActionBindingVerifier,
        clock: ClockPort,
        *,
        lockout_family: OwnerLockoutFamilyQualificationPort,
    ) -> None:
        if not callable(getattr(lockout_family, "require_uow_factory", None)) or not callable(
            getattr(lockout_family, "require_lockout_recovery_qualified_in_uow", None)
        ):
            raise TypeError("owner_lockout_family_guard_required")
        lockout_family.require_uow_factory(uow_factory)
        self._uow_factory = uow_factory
        self._scope = mutation_scope
        self._audit = audit_ledger
        self._consents = consent_service
        self._subject_revocations = subject_revocations
        self._profile_crypto = profile_crypto
        self._parameters = parameter_verifier
        self._bindings = action_binding_verifier
        self._clock = clock
        self._lockout_family = lockout_family

    async def create(self, command: CreateProfile, auth: AuthContext) -> Profile:
        if command.profile_class not in {ProfileClass.ADULT, ProfileClass.K2, ProfileClass.N1}:
            raise PermissionError("ordinary_profile_create_owner_forbidden")
        now = self._clock.now()
        require_fresh_passkey(auth, command.action_binding, now, self._bindings)
        self._parameters.require(
            command.action_binding,
            action_name="profile.create",
            resource_type="profile",
            resource_id=command.subject_id,
            actor_id=auth.subject_id,
            parameters=profile_create_parameters(command),
        )
        if command.action_binding.household_id != command.household_id:
            raise PermissionError("profile_create_household_mismatch")
        uow = self._scope.require_active_uow()
        if auth.subject_id is None:
            raise PermissionError("current_owner_authority_required")
        guardian_generation = await self._guardian_generation_for_create(
            uow,
            command,
            auth.subject_id,
            now,
        )
        await self._lockout_family.require_lockout_recovery_qualified_in_uow(
            uow,
            household_id=command.household_id,
            owner_subject_id=auth.subject_id,
            now=now,
        )
        checked_at = self._clock.now()
        if checked_at < now:
            raise PermissionError("owner_lockout_family_clock_regressed")
        now = checked_at
        require_fresh_passkey(auth, command.action_binding, now, self._bindings)
        encrypted_display_label = self._profile_crypto.seal_display_label(
            command.household_id,
            command.subject_id,
            1,
            command.display_label,
        )
        profile = Profile(
            id=command.subject_id,
            household_id=command.household_id,
            guardian_id=command.guardian_id,
            guardian_generation=guardian_generation,
            profile_class=command.profile_class,
            encrypted_display_label=encrypted_display_label,
            encrypted_persona_traits=None,
            current_consent_receipt_ids=(),
            active=True,
            authority_generation=1,
            version=1,
            next_reenrollment_reminder_at=None,
            created_at=now,
            updated_at=now,
        )
        await uow.profiles.insert(profile)
        await self._audit.append(uow, uow.profiles.created_audit(profile, auth))
        return profile
```

The passed owner is the already-validated authenticated actor, never the newly
created subject. No awaited authorization runs between the final passkey check
and insertion. The synchronous encryption/model construction is unchanged.

## 2. EnrollmentService complete changed members

In `apps/core/src/tuntun_core/services/identity/enrollment.py`, add the same port
import. Replace its constructor and passkey helper, and replace its common request
writer, with the complete members below. Existing request/cancel authorization
callers continue to use the original two-argument helper. The new private
`_require_fresh_owner_passkey_at` permits one shared final timestamp without an
optional clock argument or changes to cancellation behavior.

```python
    def __init__(
        self,
        uow_factory: IdentityUnitOfWorkFactory,
        mutation_scope: MutationScopePort,
        consents: ConsentReadPort,
        parameter_verifier: ActionParameterBindingVerifier,
        action_binding_verifier: ActionBindingVerifier,
        audit_ledger: AuditLedgerPort,
        clock: ClockPort,
        action_ownership: EnrollmentActionOwnershipPort,
        *,
        lockout_family: OwnerLockoutFamilyQualificationPort,
        privacy_authority: PrivacyAuthorityPort | None = None,
    ) -> None:
        if not callable(getattr(lockout_family, "require_uow_factory", None)) or not callable(
            getattr(lockout_family, "require_lockout_recovery_qualified_in_uow", None)
        ):
            raise TypeError("owner_lockout_family_guard_required")
        lockout_family.require_uow_factory(uow_factory)
        self._uow_factory = uow_factory
        self._scope = mutation_scope
        self._consents = consents
        self._parameters = parameter_verifier
        self._bindings = action_binding_verifier
        self._audit = audit_ledger
        self._clock = clock
        self._action_ownership = action_ownership
        self._lockout_family = lockout_family
        if privacy_authority is not None and not callable(
            getattr(privacy_authority, "require_open", None)
        ):
            raise TypeError("privacy authority must expose require_open")
        self._privacy_authority = privacy_authority

    def _require_fresh_owner_passkey(self, auth: AuthContext, binding: ActionBinding) -> None:
        self._require_fresh_owner_passkey_at(auth, binding, now=self._clock.now())

    def _require_fresh_owner_passkey_at(
        self, auth: AuthContext, binding: ActionBinding, *, now: datetime
    ) -> None:
        if (
            auth.assurance is not AssuranceLevel.PASSKEY_VERIFIED
            or auth.assurance_source != "passkey"
            or auth.subject_id is None
        ):
            raise EnrollmentDenied("fresh_owner_passkey_required")
        try:
            self._bindings.require_exact(auth.binding, binding)
        except PermissionError as exc:
            raise EnrollmentDenied("fresh_owner_passkey_required") from exc
        age = now - auth.consumed_at
        if age < timedelta(0) or age > timedelta(seconds=_FRESH_OWNER_PASSKEY_SECONDS):
            raise EnrollmentDenied("fresh_owner_passkey_required")

    async def _request_in_active_uow(
        self,
        uow: IdentityUnitOfWork,
        command: RequestEnrollment,
        auth: AuthContext,
    ) -> EnrollmentSession:
        now = self._clock.now()
        assert auth.subject_id is not None
        try:
            await uow.profiles.require_current_owner_guardian_generation(
                command.action_binding.household_id,
                auth.subject_id,
                now,
            )
        except PermissionError as exc:
            raise EnrollmentDenied("fresh_owner_passkey_required") from exc
        try:
            profile = await uow.profiles.get_scoped(
                command.action_binding.household_id,
                command.subject_id,
            )
        except KeyError as exc:
            raise EnrollmentDenied("enrollment_profile_state_changed") from exc
        if (
            not profile.active
            or profile.revoked_at is not None
            or profile.version != command.expected_profile_version
        ):
            raise EnrollmentDenied("enrollment_profile_state_changed")
        try:
            consent = await self._consents.require_current_in_uow(
                uow,
                command.subject_id,
                command.modality.consent_purpose,
                now,
            )
        except ConsentDenied as exc:
            raise EnrollmentDenied("enrollment_consent_state_changed") from exc
        if (
            consent.household_id != profile.household_id
            or consent.id != command.expected_consent_receipt_id
        ):
            raise EnrollmentDenied("enrollment_consent_state_changed")
        await self._lockout_family.require_lockout_recovery_qualified_in_uow(
            uow,
            household_id=command.action_binding.household_id,
            owner_subject_id=auth.subject_id,
            now=now,
        )
        checked_at = self._clock.now()
        if checked_at < now:
            raise PermissionError("owner_lockout_family_clock_regressed")
        try:
            current_consent = await self._consents.require_current_in_uow(
                uow,
                command.subject_id,
                command.modality.consent_purpose,
                checked_at,
            )
        except ConsentDenied as exc:
            raise EnrollmentDenied("enrollment_consent_state_changed") from exc
        now = self._clock.now()
        if now < checked_at:
            raise PermissionError("owner_lockout_family_clock_regressed")
        self._require_fresh_owner_passkey_at(auth, command.action_binding, now=now)
        if (
            current_consent != consent
            or not current_consent.granted
            or current_consent.created_at > now
            or (current_consent.expires_at is not None and current_consent.expires_at <= now)
        ):
            raise EnrollmentDenied("enrollment_consent_state_changed")
        self._require_privacy_open()
        session = await uow.enrollments.create(
            command,
            auth,
            household_id=profile.household_id,
            consent_receipt_id=current_consent.id,
            subject_is_child=profile.profile_class in _CHILD_PROFILE_CLASSES,
            now=now,
            expires_at=now + _ENROLLMENT_SESSION_TTL,
            synthetic_template_id=uuid4(),
        )
        await self._audit.append(uow, uow.enrollments.requested_audit(session, auth))
        return session
```

The final consent comparison preserves the exact selected, authenticated receipt;
the final synchronous date checks close the time passage during the second consent
read. There is no further awaited authorization between these checks and insert.
Current SQL owner/profile/consent mutation is serialized by the same original;
the guard itself is read-only. No new transaction, commit or lease acquisition is
introduced in either writer.

## 3. Explicit fail-closed in-memory harness adaptation

In `tests/identity_support.py`, add the following imports (the existing file already
imports the transaction identity types and `datetime`/`UUID`):

```python
from tuntun_core.services.auth.owner_lockout_records import OwnerLockoutQualificationV1
```

Add this complete test-only class before `InMemoryIdentityStore`:

```python
class UnqualifiedIdentityFamilyGuard:
    """Protocol-only fixture: no genuine recovery producer, therefore no allows."""

    def __init__(
        self,
        factory: IdentityUnitOfWorkFactory,
        mutation_scope: ProfileMutationScopePort,
    ) -> None:
        self._factory = factory
        self._scope = mutation_scope
        self.calls: list[tuple[IdentityUnitOfWork, UUID, UUID, datetime]] = []

    def require_uow_factory(self, factory: object) -> None:
        if factory is not self._factory:
            raise TypeError("owner_lockout_family_fixture_factory_mismatch")

    async def require_lockout_recovery_qualified_in_uow(
        self,
        uow: IdentityUnitOfWork,
        *,
        household_id: UUID,
        owner_subject_id: UUID,
        now: datetime,
    ) -> OwnerLockoutQualificationV1:
        if self._scope.require_active_uow() is not uow:
            raise RuntimeError("owner_lockout_family_fixture_original_mismatch")
        self.calls.append((uow, household_id, owner_subject_id, now))
        raise PermissionError("owner_lockout_family_fixture_qualification_required")
```

In `InMemoryIdentityStore.__init__`, immediately after existing
`profile_scope = cast(ProfileMutationScopePort, self.scope)`, insert:

```python
        self.lockout_family = UnqualifiedIdentityFamilyGuard(identity_uow_factory, profile_scope)
```

Add the following exact keyword to both existing `EnrollmentService` and
`ProfileService` calls in that initializer (`:546` and `:563` before this change):

```python
            lockout_family=self.lockout_family,
```

In `tests/e2e/test_privacy_interrupt.py::_enrollment_service_with_privacy`, add:

```python
        lockout_family=identity_env.lockout_family,
```

That replacement preserves the exact explicitly configured test collaborator.
No deny-only helper can be used by production bootstrap, and no test fixture flag
or synthetic receipt promotes these unit tests into successful qualification.

## 4. Complete minimal protocol-only writer tests

Create `tests/unit/identity/test_family_guard_required.py` with this complete code.
These tests deliberately stop at the deny-only port and make **no** cryptographic
qualification claim. Fake `AuthContext` is existing unit wiring only, never reused
by the genuine integration acceptance.

```python
# mypy: disable-error-code="no-untyped-def"
from __future__ import annotations

from inspect import Parameter, signature

import pytest
from tuntun_core.domain.profile import ProfileClass
from tuntun_core.services.identity.enrollment import EnrollmentService
from tuntun_core.services.identity.profiles import ProfileService

from tests.identity_support import (
    FakeEnrollmentActionOwnership,
    UnqualifiedIdentityFamilyGuard,
    _profile_create_command,
)


def _construct(service_type, env, guard):
    if service_type is ProfileService:
        return ProfileService(
            env.uow_factory,
            env.scope,
            env.audit,
            env.consent_service,
            env.subject_revocation_cascade,
            env.profile_crypto,
            env.parameter_verifier,
            env.binding_verifier,
            env.clock,
            lockout_family=guard,
        )
    assert service_type is EnrollmentService
    return EnrollmentService(
        env.uow_factory,
        env.scope,
        env.consent_service,
        env.parameter_verifier,
        env.binding_verifier,
        env.audit,
        env.clock,
        FakeEnrollmentActionOwnership(),
        lockout_family=guard,
    )


@pytest.mark.parametrize("service_type", [ProfileService, EnrollmentService])
def test_family_writer_guard_is_required_and_factory_bound(identity_env, service_type):
    dependency = signature(service_type).parameters["lockout_family"]
    assert dependency.kind is Parameter.KEYWORD_ONLY
    assert dependency.default is Parameter.empty
    _construct(service_type, identity_env, identity_env.lockout_family)
    with pytest.raises(TypeError, match="^owner_lockout_family_guard_required$"):
        _construct(service_type, identity_env, None)
    with pytest.raises(TypeError, match="^owner_lockout_family_guard_required$"):
        _construct(service_type, identity_env, object())

    def unused_factory():
        raise AssertionError("constructor must not allocate an original")

    foreign = UnqualifiedIdentityFamilyGuard(unused_factory, identity_env.scope)
    with pytest.raises(TypeError, match="^owner_lockout_family_fixture_factory_mismatch$"):
        _construct(service_type, identity_env, foreign)


@pytest.mark.asyncio
@pytest.mark.parametrize("writer", ["profile", "enrollment"])
async def test_actual_family_writer_calls_required_guard_before_insert(
    identity_env,
    mutation_scope,
    bound_enrollment_request_factory,
    owner_auth_factory,
    writer,
):
    if writer == "profile":
        command = _profile_create_command(identity_env, profile_class=ProfileClass.ADULT)
        invoke = identity_env.profile_service.create_in_uow
    else:
        command = bound_enrollment_request_factory()
        invoke = identity_env.enrollment_service.request_in_uow
    auth = owner_auth_factory(command.action_binding)
    before_profiles = dict(identity_env.profiles)
    before_enrollments = dict(identity_env.enrollments)
    before_audits = dict(identity_env.audit_count_by_event)
    assert identity_env.lockout_family.calls == []
    async with mutation_scope.open() as original:
        with pytest.raises(
            PermissionError, match="^owner_lockout_family_fixture_qualification_required$"
        ):
            await invoke(original, command, auth)
        assert len(identity_env.lockout_family.calls) == 1
        checked, household_id, owner_id, checked_at = identity_env.lockout_family.calls[0]
        assert checked is original
        assert household_id == command.action_binding.household_id
        assert owner_id == auth.subject_id == identity_env.owner.id
        assert checked_at == identity_env.clock.now()
        assert identity_env.profiles == before_profiles
        assert identity_env.enrollments == before_enrollments
        assert identity_env.audit_count_by_event == before_audits
        await original.rollback()
```

Existing early-denial owner/guardian/parameter/consent tests should still fail at
their old checks before the new guard; non-family unit tests should not call it.
Family-positive unit tests are explicitly not preserved by this deny-only harness.
ROOT should identify/adapt those next, or replace the relevant success coverage
with genuine integration evidence; do not claim the broad identity suite is green
from these four narrowly scoped tests.

## 5. Composition and genuine-test coordination, not fabricated wiring

Exactly two production direct calls must change with constructor activation:
`bootstrap/container.py:4427` (enrollment) and `:4438` (profile), both inside
`_build_task1_identity_services`. They need the same real guard and ownership-only
scope; adding a missing-guard default merely to keep fixture/bootstrap creation
working is forbidden. The private builder currently lacks a release layout;
the real composition must supply authority explicitly in its separate slice.

This does not require an already-closed installation just to construct the real
collaborators: `ClosedEnrollmentAuthority.__init__` and custody/guard constructors
validate types/factory bindings, not current enrollment. A genuine isolated fixture
may create these objects from its already-issued layout before first family use,
while retaining fixed `offline_fixture`; it must still use actual producers and
actual closure at authorization time. Thus do not mistake constructor ordering
for a new onboarding prerequisite or fabricate an installed layout.

The custody-test agent found that real post-recovery WebAuthn step-up requires
actual staged action + prepared mutation metadata. Its proposal uses genuine
`ActionProposalService.stage_in_uow`, real approval source receipts and the actual
replacement-key assertion; no legacy credential secret or seeded grant is valid.
For enrollment, direct request correctly denies staged bindings: use the actual
`ActionMutationCoordinator` / `IdentityLocalActionProvider`, or label a focused
`request_in_uow` + real grant consumption test only as writer-seam evidence.

Finite subsequent genuine writer checks must cover: phase 4 denies both inserts;
phase 5 plus each real fresh bound grant permits the actual insert; wrong actor
cannot borrow another owner's qualification; guard-await advancement past 120s
denies both passkeys; consent expires during guard or final reread denies enrollment;
privacy closes during awaited guard denies enrollment; no mutation/grant consumption
commits on these failures; one original and held ownership continue through commit
and positive close. A later winning-session expiry alone must not invalidate the
qualification (use a new genuine current action grant).

No runtime verification or Python edits were performed for this proposal.

## Activation checklist for the next coherent slice

Do **not** apply the required constructor changes as an isolated usable state.
The next activation slice must join these already-identified dependencies:

- [ ] Adopt the two writer members and exact required-port/factory checks above.
- [ ] Forward the real required trusted installation authority through production
  builder layers, with source-verified installed-layout/path binding. The separate
  builder inventory owns that code; no guessed layout or fallback belongs here.
- [ ] Compose one ownership-only mutation scope and real guard for both services,
  and share that scope with the family-capable action coordinator before SQL entry.
- [ ] Register the real `owner_lockout` facade with its actual authenticator,
  challenge/factor verification and audit dependencies before the raw factory's
  first call. Production's current base owner-auth registration is insufficient;
  remove any fixture duplicate only as part of that coherent registration change.
- [ ] Move genuine isolated fixture authority construction before service creation
  (construction is read-free), preserve fixed `offline_fixture`, and pass the same
  raw factory/custody/clock throughout. No relabeled production evidence is needed.
- [ ] Adapt the five direct service constructors listed above plus affected builder
  callers. The builder inventory reports 107 full-builder test calls in 29 files
  and one direct services-builder test: distinguish tests needing genuine family
  success from tests needing only a fail-closed, non-family composition. Do not
  hide that migration with an optional/default dependency.
- [ ] Apply the four protocol-only deny/constructor tests here. Keep explicit track
  of legacy unit family-positive migrations; no broad-suite success claim until
  those expectations and their evidence are genuinely handled.
- [ ] Connect the already-authored genuine fresh-grant fixture proposal, then run
  the bounded two-writer/actual action enrollment acceptance and final freshness
  negatives. Preserve all earlier guard/custody/current-reader verification.

These are concrete composition/test activation dependencies, not a new onboarding
producer requirement or a reason to defer source progress for already-installed
non-onboarding scope. The full family goal remains both real writers and their
real entry paths; the standalone guard's passing tests alone do not finish it.
