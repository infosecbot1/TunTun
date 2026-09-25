from __future__ import annotations

import asyncio
import hashlib
from dataclasses import replace
from datetime import UTC, datetime, timedelta, timezone

import pytest
import tuntun_core.services.providers.openai_speech_activation_commissioning as commissioning
from sqlalchemy import event
from tuntun_contracts.base import canonical_bytes
from tuntun_core.adapters.sqlcipher.async_unit_of_work import (
    AsyncUnitOfWork,
    AsyncUnitOfWorkFactory,
)
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
from tuntun_core.services.providers.openai_speech_activation_commissioning import (
    OpenAISpeechActivationPolicySnapshot,
    SqlOpenAISpeechActivationPolicyGuard,
)
from tuntun_core.services.providers.review import (
    ProviderReviewV1,
    RuntimeProviderIdentity,
    commission_openai_provider_review_for_owner_attended_ceremony,
)

from tests.integration.storage.conftest import MigratedDatabase

NOW = datetime(2026, 9, 9, 9, tzinfo=UTC)
PROJECT_ID = "proj_synthetic_policy_boundary"
ERROR = "^openai_speech_activation_commissioning_unavailable$"


class FixedClock:
    def __init__(self, now: datetime = NOW) -> None:
        self.value = now

    def now(self) -> datetime:
        return self.value


class RuntimeIdentities:
    def __init__(self) -> None:
        self.identity = RuntimeProviderIdentity(
            hashlib.sha256(PROJECT_ID.encode("ascii")).hexdigest(),
            "project_service_account",
            False,
        )
        self.cancel = False
        self.calls = 0

    def require_current(self, provider: str) -> RuntimeProviderIdentity:
        assert provider == "openai"
        self.calls += 1
        if self.cancel:
            raise asyncio.CancelledError("synthetic policy cancellation")
        return self.identity


def _seed(database: MigratedDatabase, identities: RuntimeIdentities) -> ProviderReviewV1:
    with UnitOfWork(database.engine) as transaction:
        review = commission_openai_provider_review_for_owner_attended_ceremony(
            transaction,
            identities,
            source_capture=b"synthetic reviewed policy",
            hard_limit_response=(
                b'{"object":"project.spend_limit","threshold_amount":10000,'
                b'"currency":"USD","interval":"month",'
                b'"enforcement":{"status":"enforcing"}}'
            ),
            observed_project_id=PROJECT_ID,
            expected_provider_version=1,
            expires_at=NOW + timedelta(days=1),
            allow_attended_commissioning=True,
            now=NOW,
        )
        transaction.commit()
    identities.calls = 0
    return review


def test_caller_transaction_policy_helper_uses_only_observed_identity(
    migrated_database: MigratedDatabase,
) -> None:
    identities = RuntimeIdentities()
    review = _seed(migrated_database, identities)
    assert hasattr(
        commissioning,
        "require_current_openai_speech_policy_in_transaction",
    ), "caller-UoW OpenAI speech policy helper required"

    with UnitOfWork(migrated_database.engine) as transaction:
        result = commissioning.require_current_openai_speech_policy_in_transaction(
            transaction,
            runtime_identity=identities.identity,
            observed_at=NOW,
        )
        transaction.rollback()

    assert result.review_version == review.review_version
    assert result.project_id_commitment_sha256 == identities.identity.project_id_commitment_sha256
    assert identities.calls == 0


def test_caller_transaction_policy_helper_requires_exact_utc_observation(
    migrated_database: MigratedDatabase,
) -> None:
    identities = RuntimeIdentities()
    _seed(migrated_database, identities)
    non_utc = NOW.astimezone(timezone(timedelta(hours=1)))

    with UnitOfWork(migrated_database.engine) as transaction:
        with pytest.raises(
            PermissionError,
            match="^openai_speech_activation_commissioning_unavailable$",
        ):
            commissioning.require_current_openai_speech_policy_in_transaction(
                transaction,
                runtime_identity=identities.identity,
                observed_at=non_utc,
            )
        transaction.rollback()

    assert identities.calls == 0


class TrackedFactory:
    def __init__(self, database: MigratedDatabase) -> None:
        self.factory = AsyncUnitOfWorkFactory(database.engine)
        self.units: list[AsyncUnitOfWork] = []
        self.connections: set[int] = set()
        event.listen(database.engine, "connect", self._connected)
        event.listen(database.engine, "close", self._closed)

    def _connected(self, connection: object, record: object) -> None:
        self.connections.add(id(connection))

    def _closed(self, connection: object, record: object) -> None:
        self.connections.remove(id(connection))

    def __call__(self) -> AsyncUnitOfWork:
        unit = self.factory()
        self.units.append(unit)
        return unit

    def assert_released(self) -> None:
        assert self.units
        assert all(unit._sync is None and not unit._owns_lock for unit in self.units)
        assert self.factory._active_owner is None
        assert not self.factory._transaction_lock.locked()
        assert not self.connections


@pytest.mark.asyncio
async def test_current_policy_crosses_real_worker_boundary_with_exact_values(
    migrated_database: MigratedDatabase,
) -> None:
    identities = RuntimeIdentities()
    review = _seed(migrated_database, identities)
    factory = TrackedFactory(migrated_database)
    hard_limit = review.provider_hard_limit
    expected = OpenAISpeechActivationPolicySnapshot(
        provider="openai",
        endpoint="https://api.openai.com/v1",
        region="global",
        review_version=review.review_version,
        project_id_commitment_sha256=hard_limit.project_id_commitment_sha256,
        provider_review_canonical_sha256=hashlib.sha256(canonical_bytes(review)).hexdigest(),
        provider_review_source_sha256=review.source_sha256,
        provider_review_expires_at=review.expires_at,
        hard_limit_settings_commitment_sha256=hard_limit.settings_commitment_sha256,
        hard_limit_dashboard_evidence_sha256=hard_limit.dashboard_evidence_sha256,
        hard_limit_threshold_micros_usd=hard_limit.threshold_micros_usd,
        hard_limit_currency="USD",
        hard_limit_interval="provider_month",
        hard_limit_enforcement_status="enforcing",
        runtime_credential_kind="project_service_account",
        runtime_admin_key_present=False,
        stt_model="gpt-transcribe",
        tts_model="tts-1",
    )
    try:
        result = await SqlOpenAISpeechActivationPolicyGuard(
            factory, identities, FixedClock()
        ).require_current()
        assert type(result) is OpenAISpeechActivationPolicySnapshot
        assert result == expected
        assert result.commitment_sha256() == expected.commitment_sha256()
        assert identities.calls == 2
        assert factory.factory._quarantined_result_total == 0
        factory.assert_released()
    finally:
        await factory.factory.aclose()
        factory.assert_released()


@pytest.mark.asyncio
@pytest.mark.parametrize("invalid", ["expired", "malformed", "runtime_identity"])
async def test_invalid_policy_fails_closed_and_releases_real_worker(
    migrated_database: MigratedDatabase,
    invalid: str,
) -> None:
    identities = RuntimeIdentities()
    _seed(migrated_database, identities)
    clock = FixedClock()
    if invalid == "expired":
        clock.value += timedelta(days=1)
    elif invalid == "malformed":
        with UnitOfWork(migrated_database.engine) as transaction:
            transaction.exec_driver_sql(
                "UPDATE runtime_settings SET value_json='{}' WHERE key='provider.review.openai'"
            )
            transaction.commit()
    else:
        identities.identity = replace(identities.identity, project_id_commitment_sha256="a" * 64)
    factory = TrackedFactory(migrated_database)
    try:
        with pytest.raises(PermissionError, match=ERROR) as captured:
            await SqlOpenAISpeechActivationPolicyGuard(factory, identities, clock).require_current()
        assert captured.value.__cause__ is None
        factory.assert_released()
    finally:
        await factory.factory.aclose()
        factory.assert_released()


@pytest.mark.asyncio
async def test_policy_cancellation_is_preserved_and_releases_real_worker(
    migrated_database: MigratedDatabase,
) -> None:
    identities = RuntimeIdentities()
    _seed(migrated_database, identities)
    identities.cancel = True
    factory = TrackedFactory(migrated_database)
    try:
        with pytest.raises(asyncio.CancelledError, match="synthetic policy cancellation"):
            await SqlOpenAISpeechActivationPolicyGuard(
                factory, identities, FixedClock()
            ).require_current()
        factory.assert_released()
    finally:
        await factory.factory.aclose()
        factory.assert_released()
