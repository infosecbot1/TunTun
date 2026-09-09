from __future__ import annotations

import asyncio
import hashlib
import json
from copy import deepcopy
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import cast

import pytest
from sqlalchemy.engine import CursorResult
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
from tuntun_core.services.providers.review import (
    OpenAIProviderHardLimitV1,
    ProviderReviewStore,
    RuntimeProviderIdentity,
    commission_openai_provider_hard_limit,
    commission_openai_provider_review_for_owner_attended_ceremony,
)
from tuntun_core.services.storage_time import utc_storage
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol

from tests.fixtures.provider_routes import RouteDatabase

pytest_plugins = ("tests.fixtures.provider_routes",)

NOW = datetime(2026, 8, 27, 1, 2, 3, 4, tzinfo=UTC)
_COMMISSIONED_PROJECT_ID = "proj_tuntun_phase1"


def _raw_project_spend_limit(**changes: object) -> bytes:
    value: dict[str, object] = {
        "object": "project.spend_limit",
        "threshold_amount": 10_000,
        "currency": "USD",
        "interval": "month",
        "enforcement": {"status": "enforcing"},
    }
    value.update(changes)
    return json.dumps(value, separators=(",", ":"), ensure_ascii=True).encode()


def _commission(
    raw: bytes,
    *,
    observed_project_id: str = _COMMISSIONED_PROJECT_ID,
) -> OpenAIProviderHardLimitV1:
    identity = RuntimeProviderIdentity(
        project_id_commitment_sha256=hashlib.sha256(
            _COMMISSIONED_PROJECT_ID.encode("ascii")
        ).hexdigest(),
        credential_kind="project_service_account",
        admin_key_present=False,
    )
    return commission_openai_provider_hard_limit(
        raw,
        observed_project_id=observed_project_id,
        runtime_identity=identity,
    )


def test_raw_exact_usd100_limit_is_normalized_without_project_identifier() -> None:
    raw = _raw_project_spend_limit()
    result = _commission(raw)
    assert result.threshold_micros_usd == 100_000_000
    assert result.interval == "provider_month"
    assert result.enforcement_status == "enforcing"
    assert result.dashboard_evidence_sha256 == hashlib.sha256(raw).hexdigest()
    assert (
        result.project_id_commitment_sha256
        == hashlib.sha256(_COMMISSIONED_PROJECT_ID.encode("ascii")).hexdigest()
    )
    assert (
        result.settings_commitment_sha256
        == hashlib.sha256(canonical_mapping_bytes(result.committed_settings())).hexdigest()
    )
    assert _COMMISSIONED_PROJECT_ID not in result.model_dump_json()


@pytest.mark.parametrize(
    "raw",
    [
        _raw_project_spend_limit(threshold_amount=10_001),
        _raw_project_spend_limit(threshold_amount=0),
        _raw_project_spend_limit(threshold_amount=-1),
        _raw_project_spend_limit(threshold_amount=10_000.0),
        _raw_project_spend_limit(threshold_amount=True),
        _raw_project_spend_limit(threshold_amount="10000"),
        _raw_project_spend_limit(threshold_amount=900_719_925_475),
        _raw_project_spend_limit(object="project.budget"),
        _raw_project_spend_limit(currency="SGD"),
        _raw_project_spend_limit(interval="rolling_30d"),
        _raw_project_spend_limit(enforcement={"status": "warning"}),
        _raw_project_spend_limit(enforcement={"status": "enforcing", "extra": True}),
        _raw_project_spend_limit(unexpected=True),
        _raw_project_spend_limit(project_id="proj_secret"),
        b'{"object":"project.spend_limit","threshold_amount":10000,'
        b'"currency":"USD","interval":"month"}',
        b'{"object":"project.spend_limit","threshold_amount":10000,'
        b'"threshold_amount":1,"currency":"USD","interval":"month",'
        b'"enforcement":{"status":"enforcing"}}',
    ],
)
def test_raw_limit_malformed_inactive_high_or_unknown_shape_fails_closed(raw: bytes) -> None:
    with pytest.raises(
        PermissionError,
        match="provider_hard_limit_commissioning_failed",
    ) as captured:
        _commission(raw)
    assert captured.value.__cause__ is None


def test_commissioning_binds_requested_project_and_runtime_credential() -> None:
    raw = _raw_project_spend_limit()
    with pytest.raises(PermissionError, match="commissioning_failed"):
        _commission(raw, observed_project_id="proj_other")
    committed = hashlib.sha256(_COMMISSIONED_PROJECT_ID.encode("ascii")).hexdigest()
    for identity in (
        RuntimeProviderIdentity(committed, "project_admin", False),
        RuntimeProviderIdentity(committed, "project_service_account", True),
    ):
        with pytest.raises(PermissionError, match="commissioning_failed"):
            commission_openai_provider_hard_limit(
                raw,
                observed_project_id=_COMMISSIONED_PROJECT_ID,
                runtime_identity=identity,
            )


class RuntimeIdentities:
    def __init__(self, identity: RuntimeProviderIdentity) -> None:
        self.identity = identity
        self.calls = 0

    def require_current(self, provider: str) -> RuntimeProviderIdentity:
        self.calls += 1
        if provider != "openai":
            raise PermissionError("provider_review_not_current")
        return self.identity


class FailingRuntimeIdentities:
    def __init__(self) -> None:
        self.calls = 0

    def require_current(self, provider: str) -> RuntimeProviderIdentity:
        self.calls += 1
        del provider
        raise RuntimeError("raw-project-id=proj_sensitive_provider_review")


class FlakyPostWriteRuntimeIdentities:
    def __init__(self, identity: RuntimeProviderIdentity) -> None:
        self.identity = identity
        self.calls = 0

    def require_current(self, provider: str) -> RuntimeProviderIdentity:
        self.calls += 1
        if provider != "openai":
            raise PermissionError("provider_review_not_current")
        if self.calls > 1:
            raise RuntimeError("runtime identity drift after write")
        return self.identity


class TamperingReadbackTransaction:
    def __init__(self, inner: UnitOfWork) -> None:
        self.inner = inner
        self.tampered = False

    def exec_driver_sql(
        self,
        statement: str,
        parameters: tuple[object, ...] | dict[str, object] = (),
    ) -> CursorResult[object]:
        result = self.inner.exec_driver_sql(statement, parameters)
        if (
            not self.tampered
            and statement.startswith("INSERT INTO runtime_settings")
            and isinstance(parameters, tuple)
            and parameters
            and parameters[0] == "provider.review.openai"
        ):
            self.tampered = True
            self.inner.exec_driver_sql(
                "UPDATE runtime_settings SET value_json=? WHERE key=?",
                ("{}", "provider.review.openai"),
            )
        return result


class CancelAfterProviderReviewInsertTransaction:
    def __init__(self, inner: UnitOfWork) -> None:
        self.inner = inner
        self.cancelled = False

    def exec_driver_sql(
        self,
        statement: str,
        parameters: tuple[object, ...] | dict[str, object] = (),
    ) -> CursorResult[object]:
        result = self.inner.exec_driver_sql(statement, parameters)
        if (
            not self.cancelled
            and statement.startswith("INSERT INTO runtime_settings")
            and isinstance(parameters, tuple)
            and parameters
            and parameters[0] == "provider.review.openai"
        ):
            self.cancelled = True
            raise asyncio.CancelledError
        return result

    def commit(self) -> None:
        self.inner.commit()

    def rollback(self) -> None:
        self.inner.rollback()


class CleanupFailingCancelAfterProviderReviewInsertTransaction(
    CancelAfterProviderReviewInsertTransaction
):
    def __init__(self, inner: UnitOfWork) -> None:
        super().__init__(inner)
        self.cleanup_failed = False

    def exec_driver_sql(
        self,
        statement: str,
        parameters: tuple[object, ...] | dict[str, object] = (),
    ) -> CursorResult[object]:
        if self.cancelled and statement.startswith("RELEASE SAVEPOINT"):
            self.cleanup_failed = True
            raise RuntimeError("raw-project-id=private-cleanup-failure")
        return super().exec_driver_sql(statement, parameters)


class RollbackFailingCancelAfterProviderReviewInsertTransaction(
    CancelAfterProviderReviewInsertTransaction
):
    def __init__(self, inner: UnitOfWork) -> None:
        super().__init__(inner)
        self.rollback_failed = False
        self.outer_rolled_back = False
        self.release_attempted_after_rollback_failure = False

    def exec_driver_sql(
        self,
        statement: str,
        parameters: tuple[object, ...] | dict[str, object] = (),
    ) -> CursorResult[object]:
        if self.cancelled and statement.startswith("ROLLBACK TO SAVEPOINT"):
            self.rollback_failed = True
            raise RuntimeError("raw-project-id=private-rollback-failure")
        if self.rollback_failed and statement.startswith("RELEASE SAVEPOINT"):
            self.release_attempted_after_rollback_failure = True
        return super().exec_driver_sql(statement, parameters)

    def rollback(self) -> None:
        self.outer_rolled_back = True
        self.inner.rollback()


def _recommit_hard_limit(value: dict[str, object]) -> None:
    committed = {
        key: value[key]
        for key in (
            "project_id_commitment_sha256",
            "threshold_micros_usd",
            "currency",
            "interval",
            "enforcement_status",
            "dashboard_evidence_sha256",
        )
    }
    value["settings_commitment_sha256"] = hashlib.sha256(
        canonical_mapping_bytes(committed)
    ).hexdigest()


def _valid_review() -> dict[str, object]:
    hard_limit: dict[str, object] = {
        "project_id_commitment_sha256": "a" * 64,
        "threshold_micros_usd": 100_000_000,
        "currency": "USD",
        "interval": "provider_month",
        "enforcement_status": "enforcing",
        "dashboard_evidence_sha256": "b" * 64,
        "settings_commitment_sha256": "0" * 64,
        "runtime_credential_kind": "project_service_account",
        "runtime_admin_key_present": False,
    }
    _recommit_hard_limit(hard_limit)
    return {
        "schema_version": "tuntun.provider-review.v1",
        "provider": "openai",
        "accepted": True,
        "expires_at": utc_storage(NOW + timedelta(days=90)),
        "source_changed": False,
        "dashboard_changed": False,
        "purposes": ["cloud_stt", "cloud_reasoning", "cloud_tts"],
        "models": ["gpt-5.6-sol"],
        "endpoint": "https://api.openai.com/v1",
        "workspace_id": None,
        "region": "global",
        "review_version": 1,
        "source_sha256": "c" * 64,
        "provider_hard_limit": hard_limit,
    }


def _identity() -> RuntimeProviderIdentity:
    return RuntimeProviderIdentity(
        project_id_commitment_sha256="a" * 64,
        credential_kind="project_service_account",
        admin_key_present=False,
    )


def _commissioned_identity() -> RuntimeProviderIdentity:
    return RuntimeProviderIdentity(
        project_id_commitment_sha256=hashlib.sha256(
            _COMMISSIONED_PROJECT_ID.encode("ascii")
        ).hexdigest(),
        credential_kind="project_service_account",
        admin_key_present=False,
    )


def _insert_review(
    database: RouteDatabase,
    raw: str,
    *,
    updated_at: datetime = NOW,
) -> None:
    with UnitOfWork(database.engine) as uow:
        uow.exec_driver_sql(
            "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
            (
                "provider.review.openai",
                raw,
                utc_storage(updated_at),
            ),
        )
        uow.commit()


def _require_current(
    database: RouteDatabase,
    identity: RuntimeProviderIdentity,
    *,
    now: datetime = NOW,
    model: str = "gpt-5.6-sol",
    purpose: str = "cloud_reasoning",
) -> None:
    with UnitOfWork(database.engine) as uow:
        ProviderReviewStore(uow, RuntimeIdentities(identity)).require_current(
            "openai",
            model,
            purpose,
            now,
        )
        uow.rollback()


def test_owner_attended_provider_review_commissioning_persists_canonical_current_record(
    route_database: RouteDatabase,
) -> None:
    source_capture = b"owner-reviewed-openai-docs-dashboard-and-policy-capture-v1"
    hard_limit_raw = _raw_project_spend_limit()
    runtime_identities = RuntimeIdentities(_commissioned_identity())

    with UnitOfWork(route_database.engine) as uow:
        review = commission_openai_provider_review_for_owner_attended_ceremony(
            uow,
            runtime_identities,
            source_capture=source_capture,
            hard_limit_response=hard_limit_raw,
            observed_project_id=_COMMISSIONED_PROJECT_ID,
            expected_provider_version=1,
            expires_at=NOW + timedelta(days=30),
            allow_attended_commissioning=True,
            now=NOW,
        )
        row = uow.exec_driver_sql(
            "SELECT value_json, version FROM runtime_settings WHERE key=?",
            ("provider.review.openai",),
        ).mappings().one()
        uow.commit()

    assert review.review_version == 1
    assert row["version"] == 1
    stored = row["value_json"]
    assert isinstance(stored, str)
    assert stored == canonical_mapping_bytes(review.model_dump(mode="json")).decode("utf-8")
    assert review.source_sha256 == hashlib.sha256(source_capture).hexdigest()
    assert (
        review.provider_hard_limit.dashboard_evidence_sha256
        == hashlib.sha256(hard_limit_raw).hexdigest()
    )
    assert _COMMISSIONED_PROJECT_ID not in stored
    assert source_capture.decode("ascii") not in stored
    assert hard_limit_raw.decode("ascii") not in stored
    assert runtime_identities.calls >= 1

    with UnitOfWork(route_database.engine) as uow:
        store = ProviderReviewStore(uow, RuntimeIdentities(_commissioned_identity()))
        for purpose, model in (
            ("cloud_stt", "gpt-transcribe"),
            ("cloud_reasoning", "gpt-5.6-sol"),
            ("cloud_tts", "tts-1"),
            ("web_search", "gpt-5.6-sol"),
        ):
            store.require_current("openai", model, purpose, NOW)
        uow.rollback()


def test_provider_review_commissioning_requires_attended_flag_before_identity_or_persist(
    route_database: RouteDatabase,
) -> None:
    runtime_identities = RuntimeIdentities(_commissioned_identity())
    with UnitOfWork(route_database.engine) as uow:
        with pytest.raises(
            TypeError,
            match="provider_review_commissioning_attestation_required",
        ):
            commission_openai_provider_review_for_owner_attended_ceremony(
                uow,
                runtime_identities,
                source_capture=b"source",
                hard_limit_response=_raw_project_spend_limit(),
                observed_project_id=_COMMISSIONED_PROJECT_ID,
                expected_provider_version=1,
                expires_at=NOW + timedelta(days=30),
                allow_attended_commissioning=False,  # type: ignore[arg-type]
                now=NOW,
            )
        rows = uow.exec_driver_sql(
            "SELECT COUNT(*) FROM runtime_settings WHERE key=?",
            ("provider.review.openai",),
        ).scalar_one()
        uow.rollback()

    assert runtime_identities.calls == 0
    assert rows == 0


def test_provider_review_commissioning_requires_current_runtime_identity_before_persist(
    route_database: RouteDatabase,
) -> None:
    runtime_identities = FailingRuntimeIdentities()

    with UnitOfWork(route_database.engine) as uow:
        with pytest.raises(
            PermissionError,
            match="provider_review_commissioning_failed",
        ) as captured:
            commission_openai_provider_review_for_owner_attended_ceremony(
                uow,
                runtime_identities,
                source_capture=b"source",
                hard_limit_response=_raw_project_spend_limit(),
                observed_project_id=_COMMISSIONED_PROJECT_ID,
                expected_provider_version=1,
                expires_at=NOW + timedelta(days=30),
                allow_attended_commissioning=True,
                now=NOW,
            )
        rows = uow.exec_driver_sql(
            "SELECT COUNT(*) FROM runtime_settings WHERE key=?",
            ("provider.review.openai",),
        ).scalar_one()
        uow.rollback()

    assert captured.value.__cause__ is None
    assert "sensitive_provider_review" not in str(captured.value)
    assert runtime_identities.calls == 1
    assert rows == 0


def test_provider_review_commissioning_does_not_reread_flaky_identity_after_write(
    route_database: RouteDatabase,
) -> None:
    runtime_identities = FlakyPostWriteRuntimeIdentities(_commissioned_identity())

    with UnitOfWork(route_database.engine) as uow:
        commission_openai_provider_review_for_owner_attended_ceremony(
            uow,
            runtime_identities,
            source_capture=b"source",
            hard_limit_response=_raw_project_spend_limit(),
            observed_project_id=_COMMISSIONED_PROJECT_ID,
            expected_provider_version=1,
            expires_at=NOW + timedelta(days=30),
            allow_attended_commissioning=True,
            now=NOW,
        )
        row_count = uow.exec_driver_sql(
            "SELECT COUNT(*) FROM runtime_settings WHERE key=?",
            ("provider.review.openai",),
        ).scalar_one()
        uow.commit()

    assert runtime_identities.calls == 1
    assert row_count == 1


def test_failed_provider_review_readback_cannot_be_committed_by_caller(
    route_database: RouteDatabase,
) -> None:
    runtime_identities = RuntimeIdentities(_commissioned_identity())

    with UnitOfWork(route_database.engine) as uow:
        transaction = TamperingReadbackTransaction(uow)
        with pytest.raises(
            PermissionError,
            match="provider_review_commissioning_failed",
        ):
            commission_openai_provider_review_for_owner_attended_ceremony(
                cast(UnitOfWorkProtocol, transaction),
                runtime_identities,
                source_capture=b"source",
                hard_limit_response=_raw_project_spend_limit(),
                observed_project_id=_COMMISSIONED_PROJECT_ID,
                expected_provider_version=1,
                expires_at=NOW + timedelta(days=30),
                allow_attended_commissioning=True,
                now=NOW,
            )
        uow.commit()

    with UnitOfWork(route_database.engine) as uow:
        rows = uow.exec_driver_sql(
            "SELECT COUNT(*) FROM runtime_settings WHERE key=?",
            ("provider.review.openai",),
        ).scalar_one()
        uow.rollback()

    assert transaction.tampered
    assert rows == 0


def test_provider_review_commissioning_cancellation_after_insert_rolls_back_savepoint(
    route_database: RouteDatabase,
) -> None:
    runtime_identities = RuntimeIdentities(_commissioned_identity())

    with UnitOfWork(route_database.engine) as uow:
        transaction = CancelAfterProviderReviewInsertTransaction(uow)
        with pytest.raises(asyncio.CancelledError):
            commission_openai_provider_review_for_owner_attended_ceremony(
                cast(UnitOfWorkProtocol, transaction),
                runtime_identities,
                source_capture=b"source",
                hard_limit_response=_raw_project_spend_limit(),
                observed_project_id=_COMMISSIONED_PROJECT_ID,
                expected_provider_version=1,
                expires_at=NOW + timedelta(days=30),
                allow_attended_commissioning=True,
                now=NOW,
            )
        uow.commit()

    with UnitOfWork(route_database.engine) as uow:
        rows = uow.exec_driver_sql(
            "SELECT COUNT(*) FROM runtime_settings WHERE key=?",
            ("provider.review.openai",),
        ).scalar_one()
        uow.rollback()

    assert transaction.cancelled
    assert rows == 0


def test_provider_review_commissioning_cleanup_failure_preserves_cancellation(
    route_database: RouteDatabase,
) -> None:
    runtime_identities = RuntimeIdentities(_commissioned_identity())

    with UnitOfWork(route_database.engine) as uow:
        transaction = CleanupFailingCancelAfterProviderReviewInsertTransaction(uow)
        with pytest.raises(asyncio.CancelledError) as captured:
            commission_openai_provider_review_for_owner_attended_ceremony(
                cast(UnitOfWorkProtocol, transaction),
                runtime_identities,
                source_capture=b"source",
                hard_limit_response=_raw_project_spend_limit(),
                observed_project_id=_COMMISSIONED_PROJECT_ID,
                expected_provider_version=1,
                expires_at=NOW + timedelta(days=30),
                allow_attended_commissioning=True,
                now=NOW,
            )
        uow.commit()

    with UnitOfWork(route_database.engine) as uow:
        rows = uow.exec_driver_sql(
            "SELECT COUNT(*) FROM runtime_settings WHERE key=?",
            ("provider.review.openai",),
        ).scalar_one()
        uow.rollback()

    notes = getattr(captured.value, "__notes__", ())
    assert transaction.cleanup_failed
    assert rows == 0
    assert notes == ["provider_review_commissioning_savepoint_cleanup_failed"]
    assert "private-cleanup-failure" not in repr(notes)


def test_provider_review_commissioning_rollback_cleanup_failure_aborts_outer_uow(
    route_database: RouteDatabase,
) -> None:
    runtime_identities = RuntimeIdentities(_commissioned_identity())
    commit_failed = False

    with UnitOfWork(route_database.engine) as uow:
        transaction = RollbackFailingCancelAfterProviderReviewInsertTransaction(uow)
        with pytest.raises(asyncio.CancelledError) as captured:
            commission_openai_provider_review_for_owner_attended_ceremony(
                cast(UnitOfWorkProtocol, transaction),
                runtime_identities,
                source_capture=b"source",
                hard_limit_response=_raw_project_spend_limit(),
                observed_project_id=_COMMISSIONED_PROJECT_ID,
                expected_provider_version=1,
                expires_at=NOW + timedelta(days=30),
                allow_attended_commissioning=True,
                now=NOW,
            )
        try:
            uow.commit()
        except RuntimeError:
            commit_failed = True

    with UnitOfWork(route_database.engine) as uow:
        rows = uow.exec_driver_sql(
            "SELECT COUNT(*) FROM runtime_settings WHERE key=?",
            ("provider.review.openai",),
        ).scalar_one()
        uow.rollback()

    notes = getattr(captured.value, "__notes__", ())
    assert transaction.rollback_failed
    assert transaction.outer_rolled_back
    assert not transaction.release_attempted_after_rollback_failure
    assert commit_failed
    assert rows == 0
    assert notes == ["provider_review_commissioning_savepoint_cleanup_failed"]
    assert "private-rollback-failure" not in repr(notes)


def test_provider_review_commissioning_double_rollback_failure_poisoned_uow(
    route_database: RouteDatabase,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    runtime_identities = RuntimeIdentities(_commissioned_identity())
    commit_failed = False

    with UnitOfWork(route_database.engine) as uow:
        transaction = RollbackFailingCancelAfterProviderReviewInsertTransaction(uow)
        assert uow.connection is not None

        def fail_connection_rollback() -> None:
            raise RuntimeError("raw-project-id=private-outer-rollback-failure")

        monkeypatch.setattr(uow.connection, "rollback", fail_connection_rollback)
        with pytest.raises(asyncio.CancelledError) as captured:
            commission_openai_provider_review_for_owner_attended_ceremony(
                cast(UnitOfWorkProtocol, transaction),
                runtime_identities,
                source_capture=b"source",
                hard_limit_response=_raw_project_spend_limit(),
                observed_project_id=_COMMISSIONED_PROJECT_ID,
                expected_provider_version=1,
                expires_at=NOW + timedelta(days=30),
                allow_attended_commissioning=True,
                now=NOW,
            )
        try:
            uow.commit()
        except RuntimeError:
            commit_failed = True

    with UnitOfWork(route_database.engine) as uow:
        rows = uow.exec_driver_sql(
            "SELECT COUNT(*) FROM runtime_settings WHERE key=?",
            ("provider.review.openai",),
        ).scalar_one()
        uow.rollback()

    notes = getattr(captured.value, "__notes__", ())
    assert transaction.rollback_failed
    assert transaction.outer_rolled_back
    assert not transaction.release_attempted_after_rollback_failure
    assert commit_failed
    assert rows == 0
    assert notes == ["provider_review_commissioning_savepoint_cleanup_failed"]
    assert "private-rollback-failure" not in repr(notes)
    assert "private-outer-rollback-failure" not in repr(notes)


def test_provider_review_commissioning_fails_closed_on_expected_version_mismatch(
    route_database: RouteDatabase,
) -> None:
    _insert_review(
        route_database,
        canonical_mapping_bytes(_valid_review()).decode("utf-8"),
    )
    runtime_identities = RuntimeIdentities(_commissioned_identity())

    with UnitOfWork(route_database.engine) as uow:
        before = uow.exec_driver_sql(
            "SELECT value_json, version FROM runtime_settings WHERE key=?",
            ("provider.review.openai",),
        ).one()
        with pytest.raises(
            PermissionError,
            match="provider_review_commissioning_failed",
        ) as captured:
            commission_openai_provider_review_for_owner_attended_ceremony(
                uow,
                runtime_identities,
                source_capture=b"source",
                hard_limit_response=_raw_project_spend_limit(),
                observed_project_id=_COMMISSIONED_PROJECT_ID,
                expected_provider_version=2,
                expires_at=NOW + timedelta(days=30),
                allow_attended_commissioning=True,
                now=NOW,
            )
        after = uow.exec_driver_sql(
            "SELECT value_json, version FROM runtime_settings WHERE key=?",
            ("provider.review.openai",),
        ).one()
        uow.rollback()

    assert captured.value.__cause__ is None
    assert after == before


def test_current_canonical_openai_review_is_accepted(route_database: RouteDatabase) -> None:
    value = _valid_review()
    _insert_review(route_database, canonical_mapping_bytes(value).decode("utf-8"))

    _require_current(route_database, _identity())


@pytest.mark.parametrize(
    ("model", "purpose"),
    [
        ("gpt-5.6-sol", "cloud_stt"),
        ("tts-1", "cloud_reasoning"),
        ("gpt-transcribe", "cloud_reasoning"),
        ("gpt-5.6-sol", "cloud_tts"),
        ("gpt-transcribe", "cloud_tts"),
        ("tts-1", "cloud_stt"),
        ("gpt-transcribe", "web_search"),
        ("tts-1", "web_search"),
    ],
)
def test_openai_review_rejects_invalid_purpose_model_cross_products(
    route_database: RouteDatabase,
    model: str,
    purpose: str,
) -> None:
    value = _valid_review()
    value["purposes"] = ["cloud_stt", "cloud_reasoning", "cloud_tts", "web_search"]
    value["models"] = ["gpt-transcribe", "gpt-5.6-sol", "tts-1"]
    _insert_review(route_database, canonical_mapping_bytes(value).decode("utf-8"))

    with pytest.raises(PermissionError, match="provider_review_not_current"):
        _require_current(
            route_database,
            _identity(),
            model=model,
            purpose=purpose,
        )


@pytest.mark.parametrize(
    ("model", "purpose"),
    [
        ("gpt-transcribe", "cloud_stt"),
        ("gpt-5.6-sol", "cloud_reasoning"),
        ("tts-1", "cloud_tts"),
        ("gpt-5.6-sol", "web_search"),
    ],
)
def test_openai_review_accepts_every_frozen_purpose_model_pair(
    route_database: RouteDatabase,
    model: str,
    purpose: str,
) -> None:
    value = _valid_review()
    value["purposes"] = ["cloud_stt", "cloud_reasoning", "cloud_tts", "web_search"]
    value["models"] = ["gpt-transcribe", "gpt-5.6-sol", "tts-1"]
    _insert_review(route_database, canonical_mapping_bytes(value).decode("utf-8"))

    _require_current(
        route_database,
        _identity(),
        model=model,
        purpose=purpose,
    )


@pytest.mark.parametrize(
    ("path", "replacement"),
    [
        (("accepted",), False),
        (("source_changed",), True),
        (("dashboard_changed",), True),
        (("purposes",), ["cloud_stt", "cloud_tts"]),
        (("purposes",), ["cloud_reasoning", "cloud_reasoning"]),
        (("models",), ["other-model"]),
        (("models",), ["gpt-5.6-sol", "gpt-5.6-sol"]),
        (("endpoint",), "https://example.com/v1"),
        (("workspace_id",), "workspace"),
        (("region",), "ap-southeast-1"),
        (("provider_hard_limit", "threshold_micros_usd"), 100_000_001),
        (("provider_hard_limit", "currency"), "SGD"),
        (("provider_hard_limit", "interval"), "rolling_30d"),
        (("provider_hard_limit", "enforcement_status"), "warning_only"),
        (("provider_hard_limit", "runtime_admin_key_present"), True),
        (("provider_hard_limit", "runtime_credential_kind"), "project_admin"),
        (("provider_hard_limit", "dashboard_evidence_sha256"), "d" * 64),
        (("provider_hard_limit", "settings_commitment_sha256"), "e" * 64),
    ],
)
def test_review_policy_or_evidence_drift_fails_closed(
    route_database: RouteDatabase,
    path: tuple[str, ...],
    replacement: object,
) -> None:
    value = deepcopy(_valid_review())
    target = value
    for key in path[:-1]:
        nested = target[key]
        assert isinstance(nested, dict)
        target = nested
    target[path[-1]] = replacement
    _insert_review(route_database, canonical_mapping_bytes(value).decode("utf-8"))

    with pytest.raises(PermissionError, match="provider_review_not_current"):
        _require_current(route_database, _identity())


def test_self_consistent_wrong_project_still_fails_runtime_binding(
    route_database: RouteDatabase,
) -> None:
    value = _valid_review()
    hard_limit = value["provider_hard_limit"]
    assert isinstance(hard_limit, dict)
    hard_limit["project_id_commitment_sha256"] = "d" * 64
    _recommit_hard_limit(hard_limit)
    _insert_review(route_database, canonical_mapping_bytes(value).decode("utf-8"))

    with pytest.raises(PermissionError, match="provider_review_not_current"):
        _require_current(route_database, _identity())


def test_runtime_admin_or_wrong_credential_fails_closed(route_database: RouteDatabase) -> None:
    _insert_review(
        route_database,
        canonical_mapping_bytes(_valid_review()).decode("utf-8"),
    )

    for identity in (
        replace(_identity(), admin_key_present=True),
        replace(_identity(), credential_kind="project_admin"),
    ):
        with pytest.raises(PermissionError, match="provider_review_not_current"):
            _require_current(route_database, identity)


def test_malformed_runtime_identity_fails_closed(route_database: RouteDatabase) -> None:
    _insert_review(
        route_database,
        canonical_mapping_bytes(_valid_review()).decode("utf-8"),
    )
    malformed = (
        RuntimeProviderIdentity(
            project_id_commitment_sha256=cast("str", 1),
            credential_kind="project_service_account",
            admin_key_present=False,
        ),
        RuntimeProviderIdentity(
            project_id_commitment_sha256="a" * 64,
            credential_kind=cast("str", 1),
            admin_key_present=False,
        ),
        RuntimeProviderIdentity(
            project_id_commitment_sha256="a" * 64,
            credential_kind="project_service_account",
            admin_key_present=cast("bool", 0),
        ),
    )

    for identity in malformed:
        with pytest.raises(PermissionError, match="provider_review_not_current"):
            _require_current(route_database, identity)


def test_runtime_identity_cancellation_propagates(route_database: RouteDatabase) -> None:
    class CancelledIdentities:
        def require_current(self, provider: str) -> RuntimeProviderIdentity:
            del provider
            raise asyncio.CancelledError

    _insert_review(
        route_database,
        canonical_mapping_bytes(_valid_review()).decode("utf-8"),
    )
    with UnitOfWork(route_database.engine) as uow, pytest.raises(asyncio.CancelledError):
        ProviderReviewStore(uow, CancelledIdentities()).require_current(
            "openai",
            "gpt-5.6-sol",
            "cloud_reasoning",
            NOW,
        )


def test_runtime_identity_failure_is_sanitized(route_database: RouteDatabase) -> None:
    class FailingIdentities:
        def require_current(self, provider: str) -> RuntimeProviderIdentity:
            del provider
            raise RuntimeError("raw-project-id=secret-project")

    _insert_review(
        route_database,
        canonical_mapping_bytes(_valid_review()).decode("utf-8"),
    )
    with (
        UnitOfWork(route_database.engine) as uow,
        pytest.raises(
            PermissionError,
            match="provider_review_not_current",
        ) as captured,
    ):
        ProviderReviewStore(uow, FailingIdentities()).require_current(
            "openai",
            "gpt-5.6-sol",
            "cloud_reasoning",
            NOW,
        )

    assert captured.value.__cause__ is None
    assert "secret-project" not in str(captured.value)


def test_missing_malformed_noncanonical_or_extra_key_review_fails_closed(
    route_database: RouteDatabase,
) -> None:
    with pytest.raises(PermissionError, match="provider_review_not_current"):
        _require_current(route_database, _identity())

    cases = []
    value = _valid_review()
    cases.append(json.dumps(value, indent=2))
    cases.append("[]")
    extra = _valid_review()
    extra["unexpected"] = True
    cases.append(canonical_mapping_bytes(extra).decode("utf-8"))
    missing = _valid_review()
    del missing["source_sha256"]
    cases.append(canonical_mapping_bytes(missing).decode("utf-8"))

    for index, raw in enumerate(cases):
        database = route_database
        if index:
            with UnitOfWork(database.engine) as uow:
                uow.exec_driver_sql("DELETE FROM runtime_settings")
                uow.commit()
        _insert_review(database, raw)
        with pytest.raises(PermissionError, match="provider_review_not_current"):
            _require_current(database, _identity())


def test_malformed_review_parse_error_is_sanitized(
    route_database: RouteDatabase,
) -> None:
    _insert_review(route_database, json.dumps(_valid_review(), indent=2))

    with pytest.raises(
        PermissionError,
        match="provider_review_not_current",
    ) as captured:
        _require_current(route_database, _identity())

    assert captured.value.__cause__ is None
    assert captured.value.__suppress_context__ is True


def test_expiry_equality_and_qwen_fail_closed(route_database: RouteDatabase) -> None:
    value = _valid_review()
    value["expires_at"] = utc_storage(NOW)
    _insert_review(route_database, canonical_mapping_bytes(value).decode("utf-8"))

    with pytest.raises(PermissionError, match="provider_review_not_current"):
        _require_current(route_database, _identity(), now=NOW)

    with UnitOfWork(route_database.engine) as uow:
        with pytest.raises(PermissionError, match="provider_review_not_current"):
            ProviderReviewStore(uow, RuntimeIdentities(_identity())).require_current(
                "qwen",
                "qwen3.7-plus",
                "cloud_reasoning",
                NOW,
            )
        uow.rollback()


@pytest.mark.parametrize(
    ("updated_at", "expires_at"),
    [
        (NOW, NOW + timedelta(days=90, microseconds=1)),
        (NOW + timedelta(microseconds=1), NOW + timedelta(days=90)),
    ],
)
def test_review_timestamp_cannot_be_future_or_exceed_ninety_days(
    route_database: RouteDatabase,
    updated_at: datetime,
    expires_at: datetime,
) -> None:
    value = _valid_review()
    value["expires_at"] = utc_storage(expires_at)
    _insert_review(
        route_database,
        canonical_mapping_bytes(value).decode("utf-8"),
        updated_at=updated_at,
    )

    with pytest.raises(PermissionError, match="provider_review_not_current"):
        _require_current(route_database, _identity())
