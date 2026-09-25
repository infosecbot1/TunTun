### Task 7: Add passkeys, recovery, and signed local presence

**Master coverage:** authentication portion of Task 20
**Depends on:** Task 6
**Estimated effort:** 3 person-days

**Files:**
- Create: `apps/core/src/tuntun_core/services/auth/passkey.py`
- Create: `apps/core/src/tuntun_core/services/auth/recovery.py`
- Create: `apps/core/src/tuntun_core/services/auth/local_presence.py`
- Create: `apps/core/src/tuntun_core/services/auth/service.py`
- Modify: `apps/core/pyproject.toml` (Argon2 and WebAuthn dependencies)
- Modify: `uv.lock` (resolved artifacts and hashes)
- Create: `tests/security/test_passkey_binding.py`
- Create: `tests/security/test_recovery.py`
- Create: `tests/security/test_local_presence.py`

**Interfaces:**
- Consumes: exact frozen `ActionBinding(household_id, proposal_id, turn_id, idempotency_key, action_name, resource_type, resource_id, parameter_commitment, policy_version, session_id, subject_id)`, `ActionBindingVerifierPort`, `CurrentOwnerAuthorityPort`, canonical active profile/current-primary-guardian state, WebAuthn RP/origin settings, Keychain signing key, local console session inspector.
- Produces: passkey grants valid for one action and no more than 120 seconds; the closed credential capabilities `owner_admin|adult_self_consent|profile_persona`; single-use recovery requiring PIN, unused recovery code, and local presence; local-presence receipts valid for 60 seconds and rejected for SSH/remote sessions. Every credential binds its household, subject, current profile version, credential version, and revocation state. An `owner_admin` credential additionally binds the exact owner generation, and verification revalidates the current-owner pointer before capability or protected target reads; revoked, wrong-household, wrong-subject, replaced-owner, stale-profile, or forged adult-owner credentials fail closed. Every other capability first requires its credential subject to remain current and active. `adult_self_consent` remains limited to own consent grant/revoke. `profile_persona` is limited to an exact `profile.edit` for the credential subject's own owner/adult profile or a current-primary-guardian-bound K2/N1 profile; it cannot authorize consent, administration, another adult, or a stale guardian relationship. The action binding commits the target profile, optimistic version, replace-versus-clear, and the complete typed traits. Persona replacement still requires current personalization consent in `ProfileService`, while an authority-valid clear remains available after that consent is revoked.

`AuthenticationService.start` persists the complete binding fields, fresh WebAuthn server challenge bytes for passkey factors, and a purpose-separated snapshot HMAC in `auth_challenges`. Verification performs WebAuthn outside SQLCipher, then re-locks that exact snapshot and consumes the challenge once before issuing any grant.

- [ ] **Step 1: Write failing passkey, recovery, and local-presence tests**

```python
# tests/security/test_passkey_binding.py
import asyncio
import pytest

@pytest.mark.asyncio
async def test_passkey_grant_rejects_changed_parameters(passkey_service, auth_noop_coordinator, verified_assertion, binding, different_commitment):
    grant = await passkey_service.verify(verified_assertion, binding)
    changed = binding.model_copy(update={"parameter_commitment": different_commitment})
    with pytest.raises(PermissionError, match="binding_mismatch"):
        await auth_noop_coordinator.consume(grant.grant_id, changed)

@pytest.mark.asyncio
async def test_webauthn_assertion_cannot_cross_prepared_binding(passkey_service, verified_assertion, passkey_challenge, other_binding):
    with pytest.raises(PermissionError, match="passkey_challenge_binding_mismatch"):
        await passkey_service.verify(verified_assertion.for_challenge(passkey_challenge.id), other_binding)

@pytest.mark.asyncio
async def test_webauthn_challenge_cannot_mint_two_grants(passkey_service, verified_assertion, binding):
    results = await asyncio.gather(passkey_service.verify(verified_assertion, binding), passkey_service.verify(verified_assertion, binding), return_exceptions=True)
    assert sum(not isinstance(item, Exception) for item in results) == 1

@pytest.mark.asyncio
async def test_owner_invitation_cannot_complete_adult_self_consent_registration(passkey_service, adult_invitation, owner_presence, adult):
    with pytest.raises(PermissionError, match="adult_subject_presence_required"):
        await passkey_service.register_adult_credential(adult_invitation.id, adult.id, owner_presence, capability="adult_self_consent")

def test_auth_migration_closes_credential_capabilities(auth_schema_checks):
    assert "capability IN ('owner_admin','adult_self_consent','profile_persona')" in auth_schema_checks["auth_credentials"]
    assert "capability IN ('adult_self_consent','profile_persona')" in auth_schema_checks["credential_invitations"]
    assert {"household_id", "subject_id", "owner_generation", "profile_version", "credential_version", "revoked_at"} <= auth_schema_checks.columns("auth_credentials")

@pytest.mark.asyncio
async def test_rp_mode_change_invalidates_old_scope(passkey_service, lan_assertion, localhost_settings, binding):
    with pytest.raises(PermissionError, match="passkey_origin_or_rp_mismatch"):
        await passkey_service.verify(lan_assertion, binding, settings=localhost_settings)

@pytest.mark.asyncio
async def test_adult_self_consent_credential_cannot_admin_other_subject(passkey_service, adult_assertion, other_subject_admin_binding):
    with pytest.raises(PermissionError, match="credential_capability_denied"):
        await passkey_service.verify(adult_assertion, other_subject_admin_binding)

@pytest.mark.asyncio
@pytest.mark.parametrize("change", ["credential_revoked", "wrong_household", "wrong_subject", "owner_replaced", "owner_generation_stale", "profile_version_stale", "owner_profile_revoked"])
async def test_owner_admin_credential_requires_exact_current_owner_before_domain_read(passkey_service, owner_admin_scenario, change, protected_profile_repository_spy):
    assertion, binding = await owner_admin_scenario.issue_then(change)
    with pytest.raises(PermissionError, match="credential_not_current|current_owner_authority_required"):
        await passkey_service.verify(assertion, binding)
    assert protected_profile_repository_spy.target_read_count == 0

@pytest.mark.asyncio
async def test_adult_cannot_forge_owner_admin_capability(passkey_service, forged_adult_owner_admin_assertion, owner_action_binding, protected_profile_repository_spy):
    with pytest.raises(PermissionError, match="current_owner_authority_required"):
        await passkey_service.verify(forged_adult_owner_admin_assertion, owner_action_binding)
    assert protected_profile_repository_spy.target_read_count == 0

@pytest.mark.asyncio
@pytest.mark.parametrize("capability", ["adult_self_consent", "profile_persona"])
@pytest.mark.parametrize("change", ["inactive", "revoked", "profile_version_changed"])
async def test_non_owner_capability_requires_current_active_subject(passkey_service, changed_adult_assertion_factory, self_binding_factory, capability, change):
    assertion = changed_adult_assertion_factory(capability, change)
    with pytest.raises(PermissionError, match="credential_subject_not_current"):
        await passkey_service.verify(assertion, self_binding_factory(capability))

@pytest.mark.asyncio
@pytest.mark.parametrize("operation", ["replace", "clear"])
async def test_profile_persona_credential_mints_only_exact_self_edit(passkey_service, adult_profile_assertion, self_persona_binding_factory, operation):
    binding = self_persona_binding_factory(operation=operation)
    grant = await passkey_service.verify(adult_profile_assertion.for_binding(binding), binding)
    assert grant.binding == binding

@pytest.mark.asyncio
@pytest.mark.parametrize("profile_class", ["k2", "n1"])
async def test_current_guardian_profile_persona_credential_can_bind_child_edit(passkey_service, guardian_profile_assertion, child_persona_binding_factory, profile_class):
    binding = child_persona_binding_factory(profile_class=profile_class, current_guardian=True)
    assert (await passkey_service.verify(guardian_profile_assertion.for_binding(binding), binding)).binding == binding

@pytest.mark.asyncio
@pytest.mark.parametrize("case", ["other_adult", "stale_guardian", "changed_target", "changed_commitment", "consent_action"])
async def test_profile_persona_capability_fails_closed(passkey_service, profile_persona_denial_case, case):
    assertion, binding = profile_persona_denial_case(case)
    with pytest.raises(PermissionError, match="credential_capability_denied|passkey_challenge_binding_mismatch"):
        await passkey_service.verify(assertion, binding)

@pytest.mark.asyncio
async def test_adult_self_consent_capability_cannot_edit_persona(passkey_service, adult_consent_assertion, self_persona_binding):
    with pytest.raises(PermissionError, match="credential_capability_denied"):
        await passkey_service.verify(adult_consent_assertion.for_binding(self_persona_binding), self_persona_binding)

@pytest.mark.asyncio
async def test_profile_persona_clear_grant_survives_personalization_consent_revocation(passkey_service, revoked_personalization_subject, profile_clear_assertion, profile_clear_binding):
    grant = await passkey_service.verify(profile_clear_assertion, profile_clear_binding)
    assert grant.binding == profile_clear_binding and grant.subject_id == revoked_personalization_subject.id

@pytest.mark.asyncio
async def test_consume_requires_caller_owned_atomic_scope(authentication, passkey_grant):
    with pytest.raises(RuntimeError, match="atomic_mutation_scope_required"):
        await authentication.consume(passkey_grant.id, passkey_grant.binding)

@pytest.mark.asyncio
async def test_consume_in_uow_does_not_commit_and_rolls_back(authentication, mutation_scope, passkey_grant, auth_grants, audit_rows):
    with pytest.raises(RuntimeError, match="force_rollback"):
        async with mutation_scope.open() as uow:
            await authentication.consume_in_uow(uow, passkey_grant.id, passkey_grant.binding)
            raise RuntimeError("force_rollback")
    assert await auth_grants.is_consumed(passkey_grant.id) is False
    assert await audit_rows.authorization_for(passkey_grant.id) is None

@pytest.mark.asyncio
async def test_frozen_verify_response_dispatches_passkey_with_server_stored_binding(authentication, passkey_response, auth_challenge_repository_spy, passkey_service_spy):
    grant = await authentication.verify(passkey_response)
    assert passkey_service_spy.calls == ((passkey_response.response, auth_challenge_repository_spy.binding),)
    assert grant.binding == auth_challenge_repository_spy.binding

@pytest.mark.asyncio
async def test_confirmation_adapter_uses_challenge_id_and_text(authentication, confirmation_response, confirmation_service_spy):
    await authentication.verify(confirmation_response)
    assert confirmation_service_spy.calls == ((confirmation_response.challenge_id, confirmation_response.response),)

@pytest.mark.asyncio
async def test_recovery_is_not_a_generic_authentication_challenge(authentication, recovery_authentication_request):
    with pytest.raises(PermissionError, match="recovery_separate_ceremony_required"):
        await authentication.start(recovery_authentication_request)
```

```python
# tests/security/test_local_presence.py
import pytest

@pytest.mark.asyncio
async def test_ssh_session_cannot_create_local_presence(local_presence, ssh_console, binding):
    with pytest.raises(PermissionError, match="interactive_local_console_required"):
        await local_presence.issue(ssh_console, binding)
```

```python
# tests/security/test_recovery.py
import pytest

@pytest.mark.asyncio
async def test_recovery_code_is_single_use(recovery, pin_grant, code, local_presence_receipt, binding):
    await recovery.consume(pin_grant.id, code, local_presence_receipt, binding)
    with pytest.raises(PermissionError, match="recovery_code_consumed"):
        await recovery.consume(pin_grant.id, code, local_presence_receipt, binding)
```

- [ ] **Step 2: Run red tests**

Run: `uv run pytest tests/security/test_passkey_binding.py tests/security/test_recovery.py tests/security/test_local_presence.py -q`
Expected: FAIL during collection with `ModuleNotFoundError: No module named 'tuntun_core.services.auth.passkey'`.

- [ ] **Step 3: Implement exact binding and factor composition**

```python
# apps/core/src/tuntun_core/services/auth/passkey.py
import hmac
from datetime import timedelta
from tuntun_core.domain.profile import ProfileClass

ADULT_PROFILE_CLASSES = frozenset({ProfileClass.OWNER, ProfileClass.ADULT})
CHILD_PROFILE_CLASSES = frozenset({ProfileClass.K2, ProfileClass.N1})

class PasskeyService:
    MAX_AGE_SECONDS = 120

    def __init__(self, webauthn_backend, uow_factory, mutation_scope, binding_factory, binding_verifier, profiles, current_owner, audit_ledger, clock, settings):
        self._backend, self._uow_factory, self._audit = webauthn_backend, uow_factory, audit_ledger
        self._scope, self._bindings, self._binding_verifier = mutation_scope, binding_factory, binding_verifier
        self._profiles, self._current_owner, self._clock, self._settings = profiles, current_owner, clock, settings

    async def verify(self, assertion, binding, settings=None):
        expected = (settings or self._settings).webauthn_scope()
        async with self._uow_factory() as preflight:
            snapshot = await preflight.auth_challenges.require_open(assertion.challenge_id, self._clock.now())
            if snapshot.factor != "passkey": raise PermissionError("passkey_challenge_binding_mismatch")
            self._binding_verifier.require_exact(snapshot.binding, binding)
        try:
            result = self._backend.verify(assertion, expected_challenge=snapshot.webauthn_challenge, expected_origin=expected.origin, expected_rp_id=expected.rp_id)
        except ValueError as exc:
            raise PermissionError("passkey_origin_or_rp_mismatch") from exc
        async with self._uow_factory() as uow:
            challenge = await uow.auth_challenges.lock_open(assertion.challenge_id, self._clock.now())
            if challenge.factor != "passkey" or not hmac.compare_digest(challenge.webauthn_challenge, snapshot.webauthn_challenge) or not hmac.compare_digest(challenge.snapshot_commitment, snapshot.snapshot_commitment):
                raise PermissionError("passkey_challenge_binding_mismatch")
            self._binding_verifier.require_exact(challenge.binding, binding)
            credential = await uow.auth_credentials.lock(result.credential_id)
            if credential.revoked_at is not None or credential.household_id != binding.household_id or credential.subject_id != binding.subject_id:
                raise PermissionError("credential_not_current")
            try:
                actor = await self._profiles.require_current_active_in_uow(uow, binding.household_id, credential.subject_id)
            except PermissionError as exc:
                raise PermissionError("credential_subject_not_current") from exc
            if actor.version != credential.profile_version:
                reason = "credential_not_current" if credential.capability == "owner_admin" else "credential_subject_not_current"
                raise PermissionError(reason)
            if credential.capability == "owner_admin":
                await self._current_owner.require_current_in_uow(
                    uow, binding.household_id, credential.subject_id,
                    credential.owner_generation, credential.profile_version, self._clock.now(),
                )
            if result.sign_count < credential.sign_count or (credential.sign_count != 0 and result.sign_count == credential.sign_count):
                raise PermissionError("passkey_counter_regression")
            if credential.capability == "adult_self_consent" and (binding.action_name not in {"consent.grant", "consent.revoke"} or binding.subject_id != credential.subject_id):
                raise PermissionError("credential_capability_denied")
            if credential.capability == "profile_persona":
                if binding.action_name != "profile.edit" or binding.resource_type != "profile" or binding.resource_id is None or binding.subject_id != credential.subject_id:
                    raise PermissionError("credential_capability_denied")
                target = await uow.profiles.get_scoped(binding.household_id, binding.resource_id)
                self_edit = target.id == credential.subject_id and target.profile_class in ADULT_PROFILE_CLASSES
                guardian_edit = target.profile_class in CHILD_PROFILE_CLASSES and await uow.profiles.is_current_primary_guardian(credential.subject_id, target.id)
                if not (self_edit or guardian_edit):
                    raise PermissionError("credential_capability_denied")
            await uow.auth_credentials.update_counter(credential.id, result.sign_count)
            await uow.auth_challenges.consume_success(challenge.id, self._clock.now())
            grant = await uow.auth_grants.issue(assurance="passkey_verified", assurance_source="passkey", binding=binding, expires_at=self._clock.now() + timedelta(seconds=self.MAX_AGE_SECONDS), single_use=True)
            await self._audit.append(uow, uow.auth_grants.issued_audit(grant))
            await uow.commit()
            return grant

    async def create_adult_invitation(self, owner_auth, adult_subject_id, capability):
        if capability not in {"adult_self_consent", "profile_persona"}:
            raise PermissionError("credential_capability_denied")
        expected = self._bindings.adult_credential_invitation(owner_auth.subject_id, adult_subject_id, capability)
        if owner_auth.assurance_source != "passkey":
            raise PermissionError("owner_passkey_invitation_required")
        try:
            self._binding_verifier.require_exact(owner_auth.binding, expected)
        except PermissionError as exc:
            raise PermissionError("owner_passkey_invitation_required") from exc
        uow = self._scope.require_active_uow()
        invitation = await uow.credential_invitations.create(subject_id=adult_subject_id, capability=capability, expires_at=self._clock.now() + timedelta(minutes=10), single_use=True)
        await self._audit.append(uow, uow.credential_invitations.created_audit(invitation, owner_auth))
        return invitation

    async def register_adult_credential(self, invitation_id, subject_id, physical_presence, capability):
        if physical_presence.subject_id != subject_id or not physical_presence.verified_local_console:
            raise PermissionError("adult_subject_presence_required")
        registration = self._backend.verify_registration(physical_presence.registration_response, expected_origin=self._settings.webauthn_scope().origin, expected_rp_id=self._settings.webauthn_scope().rp_id)
        async with self._uow_factory() as uow:
            invitation = await uow.credential_invitations.lock(invitation_id)
            if invitation.consumed_at is not None or invitation.expires_at <= self._clock.now() or invitation.subject_id != subject_id or capability != invitation.capability:
                raise PermissionError("invitation_invalid_or_replayed")
            profile = await self._profiles.require_current_active_in_uow(uow, invitation.household_id, subject_id)
            credential = await uow.auth_credentials.add_passkey(household_id=invitation.household_id, subject_id=subject_id, capability=capability, owner_generation=None, profile_version=profile.version, credential_version=1, credential_id=registration.credential_id, public_key=registration.credential_public_key, sign_count=registration.sign_count, transports=registration.transports)
            await uow.credential_invitations.consume(invitation_id, self._clock.now())
            await self._audit.append(uow, uow.auth_credentials.registered_audit(credential))
            await uow.commit()
            return credential

```

Owner-passkey registration uses the same repository method but must first call `CurrentOwnerAuthorityPort.require_current_in_uow` and persist its exact `household_id`, `subject_id`, `owner_generation`, and `profile_version`; it never accepts any of those epochs from a registration response or browser body. Credential revocation increments `credential_version` and sets `revoked_at`. Owner replacement revokes all historical-owner credentials and sessions transactionally, but the generation/profile checks remain mandatory defense in depth.

```python
# apps/core/src/tuntun_core/services/auth/local_presence.py
from datetime import datetime, timedelta
from uuid import UUID
from typing import Annotated
from pydantic import BaseModel, ConfigDict, Field, field_validator
import rfc8785
from tuntun_contracts.actions import ActionBinding

class LocalPresencePayload(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)
    binding: ActionBinding
    issued_at: datetime
    expires_at: datetime
    nonce: bytes

class LocalPresenceReceipt(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)
    receipt_id: UUID
    payload: LocalPresencePayload
    purpose_id: str
    key_id: str
    signature: bytes
    single_use: bool

class LocalPresenceService:
    def __init__(self, keychain, nonce, uow_factory, audit_ledger, clock, key_id="tuntun-local-presence-v1"):
        self._keychain, self._nonce, self._uow_factory, self._audit, self._clock, self._key_id = keychain, nonce, uow_factory, audit_ledger, clock, key_id

    async def issue(self, console, binding):
        if not console.interactive or console.remote or console.ssh_connection:
            raise PermissionError("interactive_local_console_required")
        if not await console.verify_os_user():
            raise PermissionError("os_authentication_failed")
        issued_at = self._clock.now()
        body = LocalPresencePayload(binding=binding, issued_at=issued_at, expires_at=issued_at + timedelta(seconds=60), nonce=self._nonce.random())
        purpose_id = "tuntun.local-presence.v1"
        canonical = rfc8785.dumps(body.model_dump(mode="json"))
        signature = await self._keychain.sign(self._key_id, purpose_id.encode("ascii") + b"\x00" + canonical)
        receipt = LocalPresenceReceipt(receipt_id=self._nonce.uuid4(), payload=body, purpose_id=purpose_id, key_id=self._key_id, signature=signature, single_use=True)
        async with self._uow_factory() as uow:
            await uow.local_presence_receipts.insert(receipt)
            await self._audit.append(uow, receipt.issued_audit())
            await uow.commit()
        return receipt

    async def verify(self, receipt, binding, now):
        if receipt.payload.binding != binding or receipt.payload.expires_at <= now:
            raise PermissionError("current_presence_binding_required")
        canonical = rfc8785.dumps(receipt.payload.model_dump(mode="json"))
        signed = receipt.purpose_id.encode("ascii") + b"\x00" + canonical
        if receipt.purpose_id != "tuntun.local-presence.v1" or not await self._keychain.verify(receipt.key_id, signed, receipt.signature):
            raise PermissionError("local_presence_signature_invalid")
        return receipt

    async def consume_verified_in_uow(self, uow, receipt, now):
        await uow.local_presence_receipts.consume_exactly_once(receipt.receipt_id, now)
        await self._audit.append(uow, receipt.consumed_audit(now))
```

```python
# apps/core/src/tuntun_core/services/auth/recovery.py
from datetime import timedelta
from argon2.exceptions import InvalidHashError, VerificationError
from tuntun_contracts.policy import AssuranceLevel

class RecoveryService:
    def __init__(self, uow_factory, mutation_scope, authentication, presence, hasher, audit_ledger, clock):
        self._uow_factory = uow_factory
        self._scope, self._authentication, self._presence = mutation_scope, authentication, presence
        self._hasher, self._audit, self._clock = hasher, audit_ledger, clock

    def _verify_code_outside_transaction(self, credential_hash, plaintext_code):
        try:
            return bool(self._hasher.verify(credential_hash, plaintext_code))
        except (VerificationError, InvalidHashError):
            return False

    async def consume(self, pin_grant_id, plaintext_code, presence, binding):
        if binding.subject_id is None:
            raise PermissionError("recovery_subject_required")
        now = self._clock.now()
        async with self._uow_factory() as read_uow:
            pin_snapshot = await read_uow.auth_grants.get_open_snapshot(pin_grant_id, binding, now)
            if pin_snapshot.assurance is not AssuranceLevel.PIN_VERIFIED:
                raise PermissionError("pin_binding_required")
            code_snapshot = await read_uow.recovery_codes.get_current_snapshot(binding.subject_id)
            if code_snapshot.consumed_at is not None:
                raise PermissionError("recovery_code_consumed_or_invalid")
        if not self._verify_code_outside_transaction(code_snapshot.hash, plaintext_code):
            raise PermissionError("recovery_code_consumed_or_invalid")
        verified_presence = await self._presence.verify(presence, binding, self._clock.now())
        async with self._scope.open() as uow:
            pin_auth = await self._authentication.consume_in_uow(uow, pin_grant_id, binding)
            if pin_auth.assurance is not AssuranceLevel.PIN_VERIFIED: raise PermissionError("pin_binding_required")
            await self._presence.consume_verified_in_uow(uow, verified_presence, self._clock.now())
            record = await uow.recovery_codes.lock_by_subject(binding.subject_id)
            if record.consumed_at is not None or record.snapshot_commitment != code_snapshot.snapshot_commitment:
                raise PermissionError("recovery_code_consumed_or_invalid")
            await uow.recovery_codes.consume(record.id, self._clock.now())
            grant = await uow.auth_grants.issue(assurance="recovery_verified", assurance_source="recovery", binding=binding, expires_at=self._clock.now() + timedelta(seconds=120), single_use=True)
            await self._audit.append(uow, record.consumed_audit(pin_auth, verified_presence, self._clock.now()))
            await self._audit.append(uow, grant.issued_audit())
            await uow.commit()
            return grant
```

```python
# apps/core/src/tuntun_core/services/auth/service.py
from tuntun_contracts.base import parse_contract_json
from tuntun_contracts.policy import AuthContext

class AuthenticationResponseAdapter(Protocol):
    async def verify_response(self, response): raise NotImplementedError

class ConfirmationResponseAdapter:
    def __init__(self, confirmation): self._confirmation = confirmation
    async def verify_response(self, response):
        return await self._confirmation.confirm(response.challenge_id, response.response)

class PinResponseAdapter:
    def __init__(self, pin): self._pin = pin
    async def verify_response(self, response):
        return await self._pin.verify(response)

class PasskeyResponseAdapter:
    def __init__(self, uow_factory, passkeys, clock):
        self._uow_factory, self._passkeys, self._clock = uow_factory, passkeys, clock
    async def verify_response(self, response):
        raw=response.response
        if not isinstance(raw,(str,bytes)):
            raise PermissionError("passkey_response_encoding_invalid")
        assertion=parse_contract_json(
            PasskeyAssertion,raw.encode("utf-8") if isinstance(raw,str) else raw,
            max_bytes=65_536,require_canonical=False,
        )
        if assertion.challenge_id != response.challenge_id:
            raise PermissionError("passkey_response_challenge_mismatch")
        async with self._uow_factory() as uow:
            snapshot = await uow.auth_challenges.require_open(response.challenge_id, self._clock.now())
            if snapshot.factor != "passkey":
                raise PermissionError("authentication_factor_mismatch")
        return await self._passkeys.verify(assertion, snapshot.binding)

class AuthenticationService:
    def __init__(self, uow_factory, mutation_scope, response_adapters, binding_verifier, audit_ledger, clock):
        self._uow_factory, self._scope, self._response_adapters = uow_factory, mutation_scope, response_adapters
        self._binding_verifier, self._audit, self._clock = binding_verifier, audit_ledger, clock

    async def start(self, request):
        if request.requested_assurance is AssuranceLevel.RECOVERY_VERIFIED:
            raise PermissionError("recovery_separate_ceremony_required")
        async with self._uow_factory() as uow:
            challenge = await uow.auth_challenges.create_from_request(request)
            await self._audit.append(uow, uow.auth_challenges.started_audit(challenge))
            await uow.commit()
            return challenge

    async def verify(self, response):
        async with self._uow_factory() as uow:
            factor = await uow.auth_challenges.factor_for_open(response.challenge_id, response.occurred_at)
        adapter = self._response_adapters.get(factor)
        if adapter is None:
            raise PermissionError("authentication_factor_not_registered")
        return await adapter.verify_response(response)

    async def consume(self, grant_id, binding):
        uow = self._scope.require_active_uow()  # raises atomic_mutation_scope_required
        return await self.consume_in_uow(uow, grant_id, binding)

    async def consume_in_uow(self, uow, grant_id, binding):
        now = self._clock.now()
        grant = await uow.auth_grants.lock_open(grant_id, now)
        subject = await uow.profiles.lock(grant.subject_id)
        if (
            not subject.active
            or subject.revoked_at is not None
            or subject.authority_generation != grant.subject_authority_generation
        ):
            raise PermissionError("current_subject_authority_required")
        self._binding_verifier.require_exact(grant.binding, binding)
        await uow.auth_grants.mark_consumed(grant_id, now)
        context = AuthContext(grant_id=grant.grant_id, subject_id=grant.subject_id, binding=grant.binding, assurance=grant.assurance, assurance_source=grant.assurance_source, consumed_at=now)
        await self._audit.append(uow, uow.auth_grants.consumed_audit(grant))
        return context  # caller commits grant + authorized mutation + both audit drafts once
```

- [ ] **Step 4: Run green and affected auth tests**

Run: `uv run pytest tests/security/test_passkey_binding.py tests/security/test_recovery.py tests/security/test_local_presence.py tests/security/test_auth_replay.py tests/security/test_auth_rate_limit.py -q`
Expected: PASS; schema checks expose only `owner_admin|adult_self_consent|profile_persona` credentials and only the two adult invitation capabilities. Revoked credentials, wrong household/subject, historical or replaced owners, stale owner/profile generations, an adult-forged `owner_admin` capability, wrong origin/RP/action/resource/parameters/session/policy, other-adult/stale-guardian profile edits, cross-capability use, expiry, and replay all fail closed before protected target reads; both K2 and N1 current-guardian edits bind exactly, and privacy-reducing persona clear can still obtain its exact grant after personalization consent revocation.

- [ ] **Step 5: Check and commit**

Run: `uv run ruff format --check apps/core/src/tuntun_core/services/auth/passkey.py apps/core/src/tuntun_core/services/auth/recovery.py apps/core/src/tuntun_core/services/auth/local_presence.py apps/core/src/tuntun_core/services/auth/service.py tests/security/test_passkey_binding.py tests/security/test_recovery.py tests/security/test_local_presence.py && uv run ruff check apps/core/src/tuntun_core/services/auth/passkey.py apps/core/src/tuntun_core/services/auth/recovery.py apps/core/src/tuntun_core/services/auth/local_presence.py apps/core/src/tuntun_core/services/auth/service.py tests/security/test_passkey_binding.py tests/security/test_recovery.py tests/security/test_local_presence.py && uv run mypy apps/core/src/tuntun_core/services/auth`
Expected: PASS with exit code 0.

```bash
git add apps/core/src/tuntun_core/services/auth/passkey.py apps/core/src/tuntun_core/services/auth/recovery.py apps/core/src/tuntun_core/services/auth/local_presence.py apps/core/src/tuntun_core/services/auth/service.py apps/core/pyproject.toml uv.lock tests/security/test_passkey_binding.py tests/security/test_recovery.py tests/security/test_local_presence.py
git diff --cached --name-only
git diff --cached
git commit -m "feat(auth): add passkey recovery and local presence"
```

