from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, cast
from uuid import UUID, uuid4

import pytest
from tuntun_contracts.actions import ActionBinding
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.identity import PersonaTraits
from tuntun_contracts.policy import AssuranceLevel, AuthContext
from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
from tuntun_core.bootstrap.container import (
    build_task1_identity_container,
    build_task1_sqlcipher_uow_factory,
)
from tuntun_core.domain.profile import (
    ConsentPurpose,
    ConsentReceipt,
    Profile,
    ProfileClass,
    UpdatePersonaTraits,
)
from tuntun_core.services.actions.parameter_binding import profile_persona_parameters
from tuntun_core.services.audit.ledger import AsyncAuditLedger
from tuntun_core.services.identity.consent import ConsentDenied
from tuntun_core.services.identity.profiles import ProfileService, StaleProfileVersion
from tuntun_core.services.identity.runtime import (
    HmacReceiptSigner,
    SqlIdentityMutationScope,
    Task1IdentityKeyBundle,
)
from tuntun_core.services.storage_time import utc_storage

from tests.identity_support import task1_test_identity_keys

pytestmark = pytest.mark.asyncio

NOW = datetime(2026, 9, 20, 6, 30, tzinfo=UTC)
HOUSEHOLD_ID = UUID("00000000-0000-4000-8000-00000000c101")
SUBJECT_ID = UUID("00000000-0000-4000-8000-00000000c102")
OTHER_SUBJECT_ID = UUID("00000000-0000-4000-8000-00000000c103")
DISPLAY_LABEL = "Asha 花 🌻"


@dataclass(slots=True)
class Clock:
    value: datetime = NOW

    def now(self) -> datetime:
        return self.value

    def monotonic(self) -> float:
        return self.value.timestamp()


@dataclass(frozen=True, slots=True)
class Runtime:
    factory: Any
    service: ProfileService
    consents: Any
    scope: SqlIdentityMutationScope
    crypto: ProfileCrypto
    keys: Task1IdentityKeyBundle
    clock: Clock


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
    return command, AuthContext(
        grant_id=uuid4(),
        subject_id=actor,
        binding=binding,
        assurance=AssuranceLevel.PASSKEY_VERIFIED,
        assurance_source="passkey",
        consumed_at=runtime.clock.now(),
    )


def _runtime(migrated_database: Any) -> Runtime:
    keys = task1_test_identity_keys()
    clock = Clock()
    factory = build_task1_sqlcipher_uow_factory(migrated_database.engine, clock, keys)
    identity = build_task1_identity_container(factory, clock, keys)
    service = identity.identity_services.profiles
    return Runtime(
        factory=factory,
        service=service,
        consents=identity.identity_services.consents,
        scope=cast(SqlIdentityMutationScope, service._scope),
        crypto=cast(ProfileCrypto, service._profile_crypto),
        keys=keys,
        clock=clock,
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
        household_id=HOUSEHOLD_ID,
        guardian_id=None,
        guardian_generation=0,
        profile_class=ProfileClass.ADULT,
        encrypted_display_label=(
            runtime.crypto.seal_display_label(HOUSEHOLD_ID, subject_id, 1, DISPLAY_LABEL)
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


def _insert_household(runtime: Runtime, migrated_database: Any) -> None:
    with migrated_database.engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
            "VALUES(?,?,?,?)",
            (
                str(HOUSEHOLD_ID),
                b"synthetic-household-label",
                "Asia/Singapore",
                utc_storage(runtime.clock.now()),
            ),
        )


async def _insert_profile(runtime: Runtime, profile: Profile) -> None:
    async with runtime.factory() as uow:
        await uow.profiles.insert(profile)
        await uow.commit()


async def _read_profile(runtime: Runtime, subject_id: UUID = SUBJECT_ID) -> Profile:
    async with runtime.factory() as uow:
        profile = await uow.profiles.get(subject_id)
        await uow.rollback()
    return profile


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
    async with runtime.factory() as uow:
        await uow.consent_receipts.append_replacing_current(
            receipt,
            expected_latest_receipt_id=None,
            auth=cast(Any, object()),
        )
        await uow.commit()
    return receipt


async def _revoke_personalization(
    runtime: Runtime,
    profile: Profile,
    granted: ConsentReceipt,
) -> ConsentReceipt:
    runtime.clock.value += timedelta(microseconds=1)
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
    async with runtime.factory() as uow:
        await uow.consent_receipts.append_replacing_current(
            revoked,
            expected_latest_receipt_id=granted.id,
            auth=cast(Any, object()),
        )
        await uow.commit()
    return revoked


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
    migrated_database: Any,
) -> None:
    runtime = _runtime(migrated_database)
    _insert_household(runtime, migrated_database)
    original = _profile(runtime)
    await _insert_profile(runtime, original)
    granted = await _grant_personalization(runtime, original)
    traits = PersonaTraits(
        context="technical_security",
        tone="precise",
        depth="detailed",
        learning_level="none",
    )
    try:
        before = await _read_profile(runtime)
        replace, auth = _command(runtime, before, traits)
        async with runtime.scope.open() as uow:
            replaced = await runtime.service.update_persona_traits_in_uow(uow, replace, auth)
            await uow.commit()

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
        async with runtime.factory() as uow:
            with pytest.raises(ConsentDenied, match="current_consent_required"):
                await runtime.consents.require_current_in_uow(
                    uow,
                    before_clear.id,
                    ConsentPurpose.PERSONALIZATION,
                    runtime.clock.now(),
                )
            await uow.rollback()
        clear, clear_auth = _command(runtime, before_clear, None)
        async with runtime.scope.open() as uow:
            cleared = await runtime.service.update_persona_traits_in_uow(
                uow,
                clear,
                clear_auth,
            )
            await uow.commit()

        _assert_label_advanced(runtime.crypto, before_clear, cleared)
        assert cleared.encrypted_persona_traits is None
        assert await _read_profile(runtime) == cleared
    finally:
        await runtime.factory.aclose()


@pytest.mark.parametrize("label_kind", ["corrupt", "swapped"])
async def test_corrupt_or_swapped_label_fails_closed_without_partial_update(
    migrated_database: Any,
    label_kind: str,
) -> None:
    runtime = _runtime(migrated_database)
    _insert_household(runtime, migrated_database)
    if label_kind == "corrupt":
        label = b"x" * 28
    else:
        label = runtime.crypto.seal_display_label(
            HOUSEHOLD_ID,
            OTHER_SUBJECT_ID,
            1,
            DISPLAY_LABEL,
        )
    original = _profile(runtime, encrypted_display_label=label)
    await _insert_profile(runtime, original)
    command, auth = _command(runtime, original, None)
    try:
        with pytest.raises(PermissionError, match="encrypted_display_label_invalid"):
            async with runtime.scope.open() as uow:
                await runtime.service.update_persona_traits_in_uow(uow, command, auth)
                await uow.commit()

        assert await _read_profile(runtime) == original
    finally:
        await runtime.factory.aclose()


@pytest.mark.parametrize(
    "rejection",
    ["stale", "authority", "household", "inactive", "replacement_consent"],
)
async def test_rejections_happen_before_label_open(
    migrated_database: Any,
    monkeypatch: pytest.MonkeyPatch,
    rejection: str,
) -> None:
    runtime = _runtime(migrated_database)
    _insert_household(runtime, migrated_database)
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
    try:
        with pytest.raises(expected_exception, match=expected_message):
            async with runtime.scope.open() as uow:
                await runtime.service.update_persona_traits_in_uow(uow, command, auth)
                await uow.commit()

        assert opens == 0
        assert await _read_profile(runtime) == original
    finally:
        await runtime.factory.aclose()


async def test_audit_failure_rolls_back_resealed_label_traits_and_version(
    migrated_database: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    runtime = _runtime(migrated_database)
    _insert_household(runtime, migrated_database)
    original_traits = PersonaTraits(
        context="technical_security",
        tone="precise",
        depth="detailed",
        learning_level="none",
    )
    original = _profile(runtime).model_copy(
        update={
            "encrypted_persona_traits": runtime.crypto.seal_traits(
                HOUSEHOLD_ID,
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
    runtime.clock.value += timedelta(seconds=1)
    assert runtime.clock.now() > original.updated_at
    command, auth = _command(runtime, original, None)

    async def fail_append(*_args: object, **_kwargs: object) -> None:
        raise RuntimeError("synthetic profile audit failure")

    monkeypatch.setattr(AsyncAuditLedger, "append", fail_append)
    try:
        with pytest.raises(RuntimeError, match="synthetic profile audit failure"):
            async with runtime.scope.open() as uow:
                await runtime.service.update_persona_traits_in_uow(uow, command, auth)
                await uow.commit()

        persisted = await _read_profile(runtime)
        assert persisted.encrypted_display_label == original.encrypted_display_label
        assert persisted.encrypted_persona_traits == original.encrypted_persona_traits
        assert persisted.version == original.version
        assert persisted.updated_at == original.updated_at
        assert persisted == original
    finally:
        await runtime.factory.aclose()
