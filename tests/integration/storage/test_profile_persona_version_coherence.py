from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import timedelta
from typing import Any, cast
from uuid import UUID, uuid4

import pytest
import pytest_asyncio
from tuntun_contracts.actions import ActionBinding
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.identity import PersonaTraits
from tuntun_contracts.policy import AssuranceLevel, AuthContext
from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
from tuntun_core.domain.profile import (
    ConsentPurpose,
    ConsentReceipt,
    Profile,
    ProfileClass,
    UpdatePersonaTraits,
)
from tuntun_core.services.actions.parameter_binding import profile_persona_parameters
from tuntun_core.services.audit.ledger import AsyncAuditLedger
from tuntun_core.services.auth.owner_lockout_family import OwnerLockoutFamilyQualificationGuard
from tuntun_core.services.identity.consent import ConsentDenied
from tuntun_core.services.identity.profiles import ProfileService, StaleProfileVersion
from tuntun_core.services.identity.runtime import HmacReceiptSigner, Task1IdentityKeyBundle
from tuntun_core.services.transactions.installation_mutation_scope import (
    InstallationOwnedMutationScope,
)
from tuntun_testing.fake_clock import FakeClock

from tests.fixtures.owner_lockout_custody import owner_original, require_owner_observation
from tests.owner_lockout_support import _canonical_await, _canonical_sql

pytest_plugins = ("tests.owner_lockout_support",)
pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True),
]

SUBJECT_ID = UUID("00000000-0000-4000-8000-00000000c102")
OTHER_SUBJECT_ID = UUID("00000000-0000-4000-8000-00000000c103")
DISPLAY_LABEL = "Asha 花 🌻"


@dataclass(frozen=True, slots=True)
class Runtime:
    factory: Any
    service: ProfileService
    consents: Any
    scope: InstallationOwnedMutationScope
    crypto: ProfileCrypto
    keys: Task1IdentityKeyBundle
    clock: FakeClock
    household_id: UUID
    owner_subject_id: UUID
    custody: dict[str, Any]


async def _assert_unqualified_base(runtime: Runtime) -> None:
    def read(tx):
        counts = tuple(
            tx.exec_driver_sql(
                "SELECT (SELECT count(*) FROM owner_lockout_runs),"
                "(SELECT count(*) FROM owner_lockout_qualifications)"
            ).one()
        )
        owner = tuple(
            tx.exec_driver_sql(
                "SELECT subject_id,owner_generation FROM current_owner_authority "
                "WHERE household_id=?",
                (str(runtime.household_id),),
            ).one()
        )
        return counts, owner

    counts, owner = await _canonical_await(runtime.factory, _canonical_sql(runtime.factory, read))
    assert counts == (0, 0)
    assert owner == (str(runtime.owner_subject_id), 1)
    require_owner_observation(runtime.custody)


@pytest_asyncio.fixture
async def runtime(lockout_case: Any, monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[Runtime]:
    base = lockout_case
    assert base.phase == "identity_base"
    assert base.identity.identity_services is base.services
    assert base.custody["factory"] is base.factory
    base.scope_authority.require_uow_factory(base.factory)
    service = base.services.profiles
    scope = service._scope
    assert type(scope) is InstallationOwnedMutationScope
    assert base.services.consents._scope is scope
    scope.require_uow_factory(base.factory)
    value = Runtime(
        factory=base.factory,
        service=service,
        consents=base.services.consents,
        scope=scope,
        crypto=cast(ProfileCrypto, service._profile_crypto),
        keys=base.keys,
        clock=base.clock,
        household_id=base.household_id,
        owner_subject_id=base.owner_subject_id,
        custody=base.custody,
    )
    assert value.owner_subject_id != SUBJECT_ID
    assert value.owner_subject_id != OTHER_SUBJECT_ID
    await _assert_unqualified_base(value)
    guard_calls = []

    async def forbidden_family_guard(guard, original, **kwargs):
        guard_calls.append((guard, original, kwargs))
        raise AssertionError("non-family persona invoked recovery qualification")

    with monkeypatch.context() as patch:
        patch.setattr(
            OwnerLockoutFamilyQualificationGuard,
            "require_lockout_recovery_qualified_in_uow",
            forbidden_family_guard,
        )
        yield value
        assert guard_calls == []
        await _assert_unqualified_base(value)


def _binding(
    keys: Task1IdentityKeyBundle,
    *,
    household_id: UUID,
    actor_id: UUID,
    subject_id: UUID,
    parameters: dict[str, object],
) -> ActionBinding:
    return ActionBinding(
        household_id=household_id,
        proposal_id=uuid4(),
        turn_id=uuid4(),
        idempotency_key=uuid4(),
        action_name="profile.edit",
        resource_type="profile",
        resource_id=subject_id,
        parameter_commitment=commit_private(
            keys.action_parameters.root_key,
            keys.action_parameters.key_id,
            "action.parameters",
            canonical_mapping_bytes(parameters),
        ),
        policy_version="phase1-v1",
        session_id=uuid4(),
        subject_id=actor_id,
    )


def _command(
    runtime: Runtime,
    profile: Profile,
    traits: PersonaTraits | None,
    *,
    actor_id: UUID | None = None,
    expected_version: int | None = None,
    binding_household_id: UUID | None = None,
) -> tuple[UpdatePersonaTraits, AuthContext]:
    actor = profile.id if actor_id is None else actor_id
    version = profile.version if expected_version is None else expected_version
    placeholder = _binding(
        runtime.keys,
        household_id=profile.household_id,
        actor_id=actor,
        subject_id=profile.id,
        parameters={},
    )
    draft = UpdatePersonaTraits(
        subject_id=profile.id,
        actor_id=actor,
        target_profile_class=profile.profile_class,
        traits=traits,
        expected_version=version,
        action_binding=placeholder,
    )
    binding = _binding(
        runtime.keys,
        household_id=(
            profile.household_id if binding_household_id is None else binding_household_id
        ),
        actor_id=actor,
        subject_id=profile.id,
        parameters=profile_persona_parameters(draft),
    )
    command = draft.model_copy(update={"action_binding": binding})
    # Existing non-family service input; not a persisted WebAuthn/family grant.
    return command, AuthContext(
        grant_id=uuid4(),
        subject_id=actor,
        binding=binding,
        assurance=AssuranceLevel.PASSKEY_VERIFIED,
        assurance_source="passkey",
        consumed_at=runtime.clock.now(),
    )


def _profile(
    runtime: Runtime,
    *,
    subject_id: UUID = SUBJECT_ID,
    encrypted_display_label: bytes | None = None,
    active: bool = True,
) -> Profile:
    return Profile(
        id=subject_id,
        household_id=runtime.household_id,
        guardian_id=None,
        guardian_generation=0,
        profile_class=ProfileClass.ADULT,
        encrypted_display_label=(
            runtime.crypto.seal_display_label(runtime.household_id, subject_id, 1, DISPLAY_LABEL)
            if encrypted_display_label is None
            else encrypted_display_label
        ),
        encrypted_persona_traits=None,
        current_consent_receipt_ids=(),
        active=active,
        authority_generation=1,
        version=1,
        next_reenrollment_reminder_at=None,
        created_at=runtime.clock.now(),
        updated_at=runtime.clock.now(),
    )


async def _insert_profile(runtime: Runtime, profile: Profile) -> None:
    async def insert():
        async with owner_original(runtime.factory) as original:
            await original.profiles.insert(profile)
            await original.commit()

    await _canonical_await(runtime.factory, insert())


async def _read_profile(runtime: Runtime, subject_id: UUID = SUBJECT_ID) -> Profile:
    async def read():
        async with owner_original(runtime.factory) as original:
            profile = await original.profiles.get(subject_id)
            await original.rollback()
        return profile

    return await _canonical_await(runtime.factory, read())


async def _append_personalization(
    runtime: Runtime,
    receipt: ConsentReceipt,
    *,
    expected_latest_receipt_id: UUID | None,
) -> None:
    async def append():
        async with owner_original(runtime.factory) as original:
            await original.consent_receipts.append_replacing_current(
                receipt,
                expected_latest_receipt_id=expected_latest_receipt_id,
                auth=cast(Any, object()),
            )
            await original.commit()

    await _canonical_await(runtime.factory, append())


async def _grant_personalization(runtime: Runtime, profile: Profile) -> ConsentReceipt:
    signer = HmacReceiptSigner(
        runtime.keys.receipt.root_key,
        key_id=runtime.keys.receipt.key_id,
    )
    fields = (
        profile.household_id,
        profile.id,
        ConsentPurpose.PERSONALIZATION,
        profile.id,
        None,
        None,
        True,
        "phase1-v1",
        "phase1-disclosure-v1",
        runtime.clock.now(),
        None,
    )
    key_id, receipt_hmac = signer.sign_fields("subject_consent_receipt", fields)
    receipt = ConsentReceipt(
        id=uuid4(),
        household_id=profile.household_id,
        subject_id=profile.id,
        actor_id=profile.id,
        guardian_id=None,
        guardian_generation=None,
        purpose=ConsentPurpose.PERSONALIZATION,
        granted=True,
        policy_version="phase1-v1",
        disclosure_version="phase1-disclosure-v1",
        commitment_key_id=key_id,
        receipt_hmac=receipt_hmac,
        created_at=runtime.clock.now(),
        expires_at=None,
    )
    await _append_personalization(runtime, receipt, expected_latest_receipt_id=None)
    return receipt


async def _revoke_personalization(
    runtime: Runtime,
    profile: Profile,
    granted: ConsentReceipt,
) -> ConsentReceipt:
    runtime.clock.advance(timedelta(microseconds=1))
    signer = HmacReceiptSigner(
        runtime.keys.receipt.root_key,
        key_id=runtime.keys.receipt.key_id,
    )
    fields = (
        profile.household_id,
        profile.id,
        ConsentPurpose.PERSONALIZATION,
        profile.id,
        None,
        None,
        False,
        "phase1-v1",
        "phase1-disclosure-v1",
        runtime.clock.now(),
        runtime.clock.now(),
    )
    key_id, receipt_hmac = signer.sign_fields("subject_consent_receipt", fields)
    revoked = granted.model_copy(
        update={
            "id": uuid4(),
            "granted": False,
            "commitment_key_id": key_id,
            "receipt_hmac": receipt_hmac,
            "created_at": runtime.clock.now(),
            "expires_at": runtime.clock.now(),
        }
    )
    await _append_personalization(runtime, revoked, expected_latest_receipt_id=granted.id)
    return revoked


async def _assert_personalization_revoked(runtime: Runtime, profile: Profile) -> None:
    async def read():
        async with owner_original(runtime.factory) as original:
            with pytest.raises(ConsentDenied, match="current_consent_required"):
                await runtime.consents.require_current_in_uow(
                    original,
                    profile.id,
                    ConsentPurpose.PERSONALIZATION,
                    runtime.clock.now(),
                )
            await original.rollback()

    await _canonical_await(runtime.factory, read())


async def _update_persona(
    runtime: Runtime,
    command: UpdatePersonaTraits,
    auth: AuthContext,
) -> Profile:
    async def mutate():
        async with runtime.scope.open() as original:
            updated = await runtime.service.update_persona_traits_in_uow(original, command, auth)
            await original.commit()
        return updated

    return await _canonical_await(runtime.factory, mutate())


def _assert_label_advanced(
    crypto: ProfileCrypto,
    before: Profile,
    updated: Profile,
) -> None:
    assert updated.version == before.version + 1
    assert updated.encrypted_display_label != before.encrypted_display_label
    assert DISPLAY_LABEL.encode("utf-8") not in updated.encrypted_display_label
    assert (
        crypto.open_display_label(
            updated.household_id,
            updated.id,
            updated.version,
            updated.encrypted_display_label,
        )
        == DISPLAY_LABEL
    )
    with pytest.raises(PermissionError, match="encrypted_display_label_invalid"):
        crypto.open_display_label(
            updated.household_id,
            updated.id,
            before.version,
            updated.encrypted_display_label,
        )


async def test_persona_replace_then_clear_reseals_label_at_each_persisted_version(
    runtime: Runtime,
) -> None:
    original = _profile(runtime)
    await _insert_profile(runtime, original)
    granted = await _grant_personalization(runtime, original)
    traits = PersonaTraits(
        context="technical_security",
        tone="precise",
        depth="detailed",
        learning_level="none",
    )
    before = await _read_profile(runtime)
    replace, auth = _command(runtime, before, traits)
    replaced = await _update_persona(runtime, replace, auth)

    _assert_label_advanced(runtime.crypto, before, replaced)
    assert replaced.encrypted_persona_traits is not None
    assert traits.model_dump_json().encode("utf-8") not in replaced.encrypted_persona_traits
    assert (
        runtime.crypto.open_traits(
            replaced.household_id,
            replaced.id,
            replaced.version,
            replaced.encrypted_persona_traits,
        )
        == traits
    )
    assert await _read_profile(runtime) == replaced

    await _revoke_personalization(runtime, replaced, granted)
    before_clear = await _read_profile(runtime)
    await _assert_personalization_revoked(runtime, before_clear)
    clear, clear_auth = _command(runtime, before_clear, None)
    cleared = await _update_persona(runtime, clear, clear_auth)

    _assert_label_advanced(runtime.crypto, before_clear, cleared)
    assert cleared.encrypted_persona_traits is None
    assert await _read_profile(runtime) == cleared


@pytest.mark.parametrize("label_kind", ["corrupt", "swapped"])
async def test_corrupt_or_swapped_label_fails_closed_without_partial_update(
    runtime: Runtime,
    label_kind: str,
) -> None:
    if label_kind == "corrupt":
        label = b"x" * 28
    else:
        label = runtime.crypto.seal_display_label(
            runtime.household_id,
            OTHER_SUBJECT_ID,
            1,
            DISPLAY_LABEL,
        )
    original = _profile(runtime, encrypted_display_label=label)
    await _insert_profile(runtime, original)
    command, auth = _command(runtime, original, None)
    with pytest.raises(PermissionError, match="encrypted_display_label_invalid"):
        await _update_persona(runtime, command, auth)

    assert await _read_profile(runtime) == original


@pytest.mark.parametrize(
    "rejection",
    ["stale", "authority", "household", "inactive", "replacement_consent"],
)
async def test_rejections_happen_before_label_open(
    runtime: Runtime,
    monkeypatch: pytest.MonkeyPatch,
    rejection: str,
) -> None:
    original = _profile(runtime, active=rejection != "inactive")
    await _insert_profile(runtime, original)
    kwargs: dict[str, Any] = {}
    expected_exception: type[BaseException] = PermissionError
    expected_message = "current_active_subject_required"
    if rejection == "stale":
        kwargs["expected_version"] = original.version + 1
        expected_exception = StaleProfileVersion
        expected_message = "stale_profile_version"
    elif rejection == "authority":
        kwargs["actor_id"] = OTHER_SUBJECT_ID
        expected_message = "profile_persona_subject_authority_required"
    elif rejection == "household":
        kwargs["binding_household_id"] = uuid4()
        expected_message = "profile_persona_household_mismatch"
    traits = (
        PersonaTraits(
            context="technical_security",
            tone="precise",
            depth="detailed",
            learning_level="none",
        )
        if rejection == "replacement_consent"
        else None
    )
    if rejection == "replacement_consent":
        expected_exception = ConsentDenied
        expected_message = "current_consent_required"
    command, auth = _command(runtime, original, traits, **kwargs)
    opens = 0

    def fail_if_opened(*_args: object, **_kwargs: object) -> str:
        nonlocal opens
        opens += 1
        raise AssertionError("label opened before persona rejection")

    monkeypatch.setattr(runtime.crypto, "open_display_label", fail_if_opened)
    with pytest.raises(expected_exception, match=expected_message):
        await _update_persona(runtime, command, auth)

    assert opens == 0
    assert await _read_profile(runtime) == original


async def test_audit_failure_rolls_back_resealed_label_traits_and_version(
    runtime: Runtime,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original_traits = PersonaTraits(
        context="technical_security",
        tone="precise",
        depth="detailed",
        learning_level="none",
    )
    original = _profile(runtime).model_copy(
        update={
            "encrypted_persona_traits": runtime.crypto.seal_traits(
                runtime.household_id,
                SUBJECT_ID,
                1,
                original_traits,
            )
        }
    )
    await _insert_profile(runtime, original)
    assert original.encrypted_persona_traits is not None
    assert (
        runtime.crypto.open_traits(
            original.household_id,
            original.id,
            original.version,
            original.encrypted_persona_traits,
        )
        == original_traits
    )
    runtime.clock.advance(timedelta(seconds=1))
    assert runtime.clock.now() > original.updated_at
    command, auth = _command(runtime, original, None)

    async def fail_append(*_args: object, **_kwargs: object) -> None:
        raise RuntimeError("synthetic profile audit failure")

    monkeypatch.setattr(AsyncAuditLedger, "append", fail_append)
    with pytest.raises(RuntimeError, match="synthetic profile audit failure"):
        await _update_persona(runtime, command, auth)

    persisted = await _read_profile(runtime)
    assert persisted.encrypted_display_label == original.encrypted_display_label
    assert persisted.encrypted_persona_traits == original.encrypted_persona_traits
    assert persisted.version == original.version
    assert persisted.updated_at == original.updated_at
    assert persisted == original
