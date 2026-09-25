from __future__ import annotations

import asyncio
import base64
import gc
import json
import warnings
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from tuntun_core.bootstrap.container import (
    build_task1_identity_container,
)
from tuntun_core.domain.profile import ConsentPurpose, ConsentReceipt
from tuntun_core.services.identity.consent import (
    ConsentDenied,
    _subject_consent_receipt_fields,
)
from tuntun_core.services.identity.runtime import HmacReceiptSigner
from tuntun_core.services.storage_time import utc_storage

from scripts import release_ceremony_composition
from scripts.evidence import Clock, canonical
from scripts.release_ceremony_composition import (
    _PersistedFamilyConsentReceiptVerifier,
    load_release_ceremony_composition,
)
from tests.acceptance.test_soak_thresholds import (
    _production_composition_config_for_keys,
    _registry_for_keys,
)
from tests.identity_support import (
    build_test_task1_accounting_factory,
    task1_test_identity_keys,
)
from tests.integration.storage.conftest import MigratedDatabase
from tests.integration.storage.test_child_trial_consent import (
    _runtime_auth,
    _runtime_grant_command,
    _runtime_revoke_command,
    _seed_runtime_identity,
)


@dataclass(frozen=True, slots=True)
class _GrantedTrials:
    first: ConsentReceipt
    second: ConsentReceipt
    first_other_actor_id: UUID
    second_other_actor_id: UUID


class _FixedVerificationClock:
    def __init__(self, now: datetime) -> None:
        self._now = now

    def now(self) -> datetime:
        return self._now


@pytest.fixture(autouse=True)
def _fixed_production_verification_time(
    monkeypatch: pytest.MonkeyPatch,
    clock: Clock,
) -> datetime:
    writer_time = clock.now()
    assert writer_time.tzinfo is not None
    verification_time = writer_time + timedelta(minutes=1)
    fixed_clock = _FixedVerificationClock(verification_time)
    monkeypatch.setattr(
        release_ceremony_composition,
        "_SystemUtcClock",
        lambda: fixed_clock,
    )
    return verification_time


def _production_consent_config(
    tmp_path: Path,
    database: MigratedDatabase,
) -> Path:
    registry_path = _registry_for_keys(tmp_path, {})
    config_path = _production_composition_config_for_keys(
        tmp_path,
        {},
        registry_path=registry_path,
    )
    config = json.loads(config_path.read_bytes())
    secret_path = Path(config["secret_provider"]["path"])
    secrets = json.loads(secret_path.read_bytes())
    secrets["secrets"].append(
        {
            "service": "tuntun.database",
            "account": "root-v1",
            "value_b64": base64.b64encode(database.key).decode("ascii"),
        }
    )
    secret_path.write_bytes(canonical(secrets))
    config["family_review_approval"] = {
        "kind": "local_passkey_sqlite",
        "database": {
            "kind": "sqlcipher",
            "path": str(database.path),
            "key_service": "tuntun.database",
            "key_account": "root-v1",
        },
    }
    config_path.write_bytes(canonical(config))
    return config_path


async def _grant_trial_receipts(
    database: MigratedDatabase,
    clock: Clock,
) -> _GrantedTrials:
    keys = task1_test_identity_keys()
    first_household, first_guardian, first_child, first_other_actor = _seed_runtime_identity(
        database,
        clock.now(),
    )
    second_household, second_guardian, second_child, second_other_actor = _seed_runtime_identity(
        database,
        clock.now(),
    )
    factory, factory_budget_guard = build_test_task1_accounting_factory(
        database.engine, clock, keys
    )
    service = build_task1_identity_container(
        factory, clock, keys, budget_guard=factory_budget_guard
    ).identity_services.consents
    receipts: list[ConsentReceipt] = []
    try:
        for household_id, guardian_id, child_id in (
            (first_household, first_guardian, first_child),
            (second_household, second_guardian, second_child),
        ):
            command = _runtime_grant_command(
                keys,
                household_id=household_id,
                guardian_id=guardian_id,
                child_id=child_id,
                purpose=ConsentPurpose.PRIVATE_BETA_CHILD_TRIAL,
            )
            receipts.append(await service.grant(command, _runtime_auth(command, clock.now())))
    finally:
        await factory.aclose()
    return _GrantedTrials(
        receipts[0],
        receipts[1],
        first_other_actor,
        second_other_actor,
    )


async def _replace_or_revoke_trial_receipt(
    database: MigratedDatabase,
    clock: Clock,
    receipt: ConsentReceipt,
    *,
    mutation: str,
) -> None:
    keys = task1_test_identity_keys()
    factory, factory_budget_guard = build_test_task1_accounting_factory(
        database.engine, clock, keys
    )
    service = build_task1_identity_container(
        factory, clock, keys, budget_guard=factory_budget_guard
    ).identity_services.consents
    try:
        if mutation == "replacement":
            command = _runtime_grant_command(
                keys,
                household_id=receipt.household_id,
                guardian_id=receipt.actor_id,
                child_id=receipt.subject_id,
                purpose=receipt.purpose,
                expected_latest_receipt_id=receipt.id,
            )
            await service.grant(command, _runtime_auth(command, clock.now()))
        else:
            command = _runtime_revoke_command(
                keys,
                household_id=receipt.household_id,
                guardian_id=receipt.actor_id,
                child_id=receipt.subject_id,
                current=receipt,
            )
            await service.revoke(command, _runtime_auth(command, clock.now()))
    finally:
        await factory.aclose()


async def _assert_expiry_boundary_with_real_service(
    database: MigratedDatabase,
    clock: Clock,
    receipt: ConsentReceipt,
    verification_time: datetime,
) -> None:
    keys = task1_test_identity_keys()
    factory, factory_budget_guard = build_test_task1_accounting_factory(
        database.engine, clock, keys
    )
    service = build_task1_identity_container(
        factory, clock, keys, budget_guard=factory_budget_guard
    ).identity_services.consents
    try:
        current_at_stage_start = await service.require_current(
            receipt.subject_id,
            receipt.purpose,
            receipt.created_at,
        )
        assert current_at_stage_start.id == receipt.id
        with pytest.raises(ConsentDenied, match="current_consent_required"):
            await service.require_current(
                receipt.subject_id,
                receipt.purpose,
                verification_time,
            )
    finally:
        await factory.aclose()


def _resign_receipt(
    receipt: ConsentReceipt,
    *,
    policy_version: str,
    expires_at: datetime | None,
) -> tuple[str, bytes]:
    keys = task1_test_identity_keys()
    return HmacReceiptSigner(
        keys.receipt.root_key,
        key_id=keys.receipt.key_id,
    ).sign_fields(
        "subject_consent_receipt",
        _subject_consent_receipt_fields(
            household_id=receipt.household_id,
            subject_id=receipt.subject_id,
            purpose=receipt.purpose,
            actor_id=receipt.actor_id,
            guardian_id=receipt.guardian_id,
            guardian_generation=receipt.guardian_generation,
            granted=receipt.granted,
            policy_version=policy_version,
            disclosure_version=receipt.disclosure_version,
            created_at=receipt.created_at,
            expires_at=expires_at,
        ),
    )


def _verify(
    verifier: _PersistedFamilyConsentReceiptVerifier,
    receipt: ConsentReceipt,
    *,
    receipt_id: UUID | None = None,
) -> None:
    assert receipt.guardian_id is not None
    verifier.verify(
        receipt.id if receipt_id is None else receipt_id,
        receipt.subject_id,
        receipt.guardian_id,
        ConsentPurpose.PRIVATE_BETA_CHILD_TRIAL.value,
        receipt.created_at,
    )


def test_production_family_consent_verifier_reuses_one_real_sqlcipher_runtime(
    tmp_path: Path,
    migrated_database: MigratedDatabase,
    clock: Clock,
    _fixed_production_verification_time: datetime,
) -> None:
    with asyncio.Runner() as writer:
        granted = writer.run(_grant_trial_receipts(migrated_database, clock))
    composition = load_release_ceremony_composition(
        _production_consent_config(tmp_path, migrated_database)
    )
    verifier = composition.family_consent_receipt_verifier()
    assert verifier._clock.now() == _fixed_production_verification_time
    assert _fixed_production_verification_time > granted.second.created_at
    try:
        for _verification_pass in range(2):
            for receipt in (granted.first, granted.second):
                _verify(verifier, receipt)
    finally:
        composition.close()


@pytest.mark.parametrize(
    "mutation",
    (
        "replacement",
        "revocation",
        "guardian_generation",
        "guardian_reassignment",
        "wrong_receipt_id",
        "expiry",
        "policy",
        "hmac",
    ),
)
def test_production_verifier_rereads_sql_after_success_and_denies_stale_authority(
    tmp_path: Path,
    migrated_database: MigratedDatabase,
    clock: Clock,
    mutation: str,
    _fixed_production_verification_time: datetime,
) -> None:
    with asyncio.Runner() as writer:
        granted = writer.run(_grant_trial_receipts(migrated_database, clock))
    receipt = granted.first
    composition = load_release_ceremony_composition(
        _production_consent_config(tmp_path, migrated_database)
    )
    verifier = composition.family_consent_receipt_verifier()
    runtime = composition._runtimes[-1]
    try:
        _verify(verifier, receipt)
        if mutation in {"replacement", "revocation"}:
            with asyncio.Runner() as writer:
                writer.run(
                    _replace_or_revoke_trial_receipt(
                        migrated_database,
                        clock,
                        receipt,
                        mutation=mutation,
                    )
                )
        elif mutation == "guardian_generation":
            with migrated_database.engine.begin() as connection:
                connection.exec_driver_sql(
                    "UPDATE subjects SET guardian_generation=2 WHERE id=?",
                    (str(receipt.subject_id),),
                )
        elif mutation == "guardian_reassignment":
            with migrated_database.engine.begin() as connection:
                connection.exec_driver_sql(
                    "UPDATE subjects SET guardian_id=? WHERE id=?",
                    (str(granted.first_other_actor_id), str(receipt.subject_id)),
                )
        elif mutation in {"expiry", "policy"}:
            policy_version = (
                "obsolete-policy-v0" if mutation == "policy" else receipt.policy_version
            )
            expires_at = (
                receipt.created_at + timedelta(seconds=1)
                if mutation == "expiry"
                else receipt.expires_at
            )
            if mutation == "expiry":
                assert receipt.created_at < expires_at < _fixed_production_verification_time
            key_id, receipt_hmac = _resign_receipt(
                receipt,
                policy_version=policy_version,
                expires_at=expires_at,
            )
            with migrated_database.engine.begin() as connection:
                connection.exec_driver_sql(
                    "UPDATE consent_receipts SET policy_version=?,expires_at=?,"
                    "commitment_key_id=?,receipt_hmac=? WHERE id=?",
                    (
                        policy_version,
                        None if expires_at is None else utc_storage(expires_at),
                        key_id,
                        receipt_hmac,
                        str(receipt.id),
                    ),
                )
            if mutation == "expiry":
                with asyncio.Runner() as boundary_reader:
                    boundary_reader.run(
                        _assert_expiry_boundary_with_real_service(
                            migrated_database,
                            clock,
                            receipt,
                            _fixed_production_verification_time,
                        )
                    )
        elif mutation == "hmac":
            with migrated_database.engine.begin() as connection:
                connection.exec_driver_sql(
                    "UPDATE consent_receipts SET receipt_hmac=? WHERE id=?",
                    (b"x" * 32, str(receipt.id)),
                )

        with pytest.raises(PermissionError, match="family consent receipt rejected"):
            _verify(
                verifier,
                receipt,
                receipt_id=uuid4() if mutation == "wrong_receipt_id" else None,
            )
    finally:
        composition.close()
    assert runtime.closed
    assert runtime.factory._closed
    assert runtime.factory._active_owner is None


def test_denied_verification_keeps_runtime_usable_until_explicit_close(
    tmp_path: Path,
    migrated_database: MigratedDatabase,
    clock: Clock,
) -> None:
    with asyncio.Runner() as writer:
        granted = writer.run(_grant_trial_receipts(migrated_database, clock))
    composition = load_release_ceremony_composition(
        _production_consent_config(tmp_path, migrated_database)
    )
    verifier = composition.family_consent_receipt_verifier()
    try:
        with pytest.raises(PermissionError, match="family consent receipt rejected"):
            _verify(verifier, granted.first, receipt_id=uuid4())
        _verify(verifier, granted.first)
    finally:
        composition.close()


def test_composition_closes_successful_family_runtime_on_its_owner_loop(
    tmp_path: Path,
    migrated_database: MigratedDatabase,
    clock: Clock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with asyncio.Runner() as writer:
        granted = writer.run(_grant_trial_receipts(migrated_database, clock))
    composition = load_release_ceremony_composition(
        _production_consent_config(tmp_path, migrated_database)
    )
    verifier = composition.family_consent_receipt_verifier()
    runtime = composition._runtimes[-1]
    _verify(verifier, granted.first)
    runner = verifier._runner
    assert runner is not None
    owner_loop = runner.get_loop()
    disposed_after_factory_close: list[bool] = []
    dispose = runtime.engine.dispose

    def observe_dispose() -> None:
        disposed_after_factory_close.append(runtime.factory._closed)
        dispose()

    monkeypatch.setattr(runtime.engine, "dispose", observe_dispose)

    composition.close()
    composition.close()

    assert runtime.closed
    assert runtime.factory._closed
    assert runtime.factory._active_owner is None
    assert disposed_after_factory_close == [True]
    assert verifier._closed
    assert verifier._runner is None
    assert owner_loop.is_closed()
    assert composition._verifiers == []
    assert composition._runtimes == []
    with pytest.raises(PermissionError, match="family consent receipt rejected"):
        _verify(verifier, granted.first)


def test_composition_closes_unused_family_runtime_and_executor(
    tmp_path: Path,
    migrated_database: MigratedDatabase,
) -> None:
    composition = load_release_ceremony_composition(
        _production_consent_config(tmp_path, migrated_database)
    )
    verifier = composition.family_consent_receipt_verifier()
    runtime = composition._runtimes[-1]

    composition.close()

    owner_loop = runtime.factory._loop
    assert owner_loop is not None and owner_loop.is_closed()
    assert runtime.closed
    assert runtime.factory._closed
    assert runtime.factory._active_owner is None
    assert verifier._closed


def test_active_loop_guards_preserve_composition_ownership_for_later_close(
    tmp_path: Path,
    migrated_database: MigratedDatabase,
    clock: Clock,
) -> None:
    with asyncio.Runner() as writer:
        granted = writer.run(_grant_trial_receipts(migrated_database, clock))
    composition = load_release_ceremony_composition(
        _production_consent_config(tmp_path, migrated_database)
    )
    verifier = composition.family_consent_receipt_verifier()
    runtime = composition._runtimes[-1]

    async def reject_sync_entries() -> None:
        with pytest.raises(PermissionError, match="family consent receipt rejected"):
            _verify(verifier, granted.first)
        with pytest.raises(RuntimeError, match="requires a synchronous context"):
            verifier.close()
        with pytest.raises(RuntimeError, match="requires a synchronous context"):
            composition.close()

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        asyncio.run(reject_sync_entries())
        gc.collect()
    assert not [warning for warning in caught if "was never awaited" in str(warning.message)]
    assert composition._verifiers == [verifier]
    assert composition._runtimes == [runtime]
    assert not runtime.closed

    composition.close()
    assert runtime.closed
    assert runtime.factory._closed
