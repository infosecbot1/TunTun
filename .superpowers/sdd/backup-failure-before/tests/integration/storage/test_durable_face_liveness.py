from __future__ import annotations

import asyncio
import base64
from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import cast
from uuid import UUID

import pytest
from sqlalchemy import Engine, text
from tuntun_contracts.actions import ActionBinding
from tuntun_contracts.base import Commitment
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.adapters.sqlcipher.face_liveness_crypto import FaceLivenessCrypto
from tuntun_core.bootstrap.face_liveness import build_face_liveness_service
from tuntun_core.services.audit.ledger import AsyncAuditLedger
from tuntun_core.services.identity.face_liveness import FaceLivenessUnitOfWorkPort
from tuntun_core.services.identity.runtime import Task1IdentityKeyMaterial

from tests.identity_support import task1_test_identity_keys
from tests.integration.storage.conftest import MigratedDatabase

NOW = datetime(2026, 9, 20, 4, 30, tzinfo=UTC)


def _binding() -> ActionBinding:
    return ActionBinding(
        household_id=UUID("11111111-1111-4111-8111-111111111111"),
        proposal_id=UUID("22222222-2222-4222-8222-222222222222"),
        turn_id=UUID("33333333-3333-4333-8333-333333333333"),
        idempotency_key=UUID("44444444-4444-4444-8444-444444444444"),
        action_name="identity.face_liveness",
        resource_type="identity",
        resource_id=UUID("66666666-6666-4666-8666-666666666666"),
        parameter_commitment=Commitment(
            algorithm="HMAC-SHA-256",
            key_id="test-key-v1",
            value_b64="A" * 43 + "=",
        ),
        policy_version="phase1-v1",
        session_id=UUID("55555555-5555-4555-8555-555555555555"),
        subject_id=UUID("66666666-6666-4666-8666-666666666666"),
    )


class _Clock:
    def __init__(self, *values: datetime) -> None:
        self._values = list(values)

    def now(self) -> datetime:
        if not self._values:
            raise AssertionError("unexpected trusted-clock read")
        return self._values.pop(0)


class _MutableClock:
    def __init__(self, value: datetime) -> None:
        self.value = value
        self.calls = 0

    def now(self) -> datetime:
        self.calls += 1
        return self.value


class _Landmarks:
    def __init__(
        self,
        clock: _MutableClock | None = None,
        advance_to: datetime | None = None,
    ) -> None:
        self.calls = 0
        self._clock = clock
        self._advance_to = advance_to

    def classify_ordered_steps(self, observations: Sequence[str]) -> tuple[str, ...]:
        self.calls += 1
        if self._clock is not None and self._advance_to is not None:
            self._clock.value = self._advance_to
        return tuple(observations)


def _receipt(engine: Engine, challenge_id: UUID) -> tuple[str, str, str]:
    with engine.connect() as connection:
        row = connection.execute(
            text(
                "SELECT state,last_seen_at,result_hmac_key_id FROM idempotency_receipts "
                "WHERE id=:id"
            ),
            {"id": str(challenge_id)},
        ).one()
    return row.state, row.last_seen_at, row.result_hmac_key_id


def _counts(engine: Engine) -> tuple[int, int]:
    with engine.connect() as connection:
        receipt_count = connection.execute(
            text("SELECT count(*) FROM idempotency_receipts")
        ).scalar_one()
        audit_count = connection.execute(text("SELECT count(*) FROM audit_receipts")).scalar_one()
    return receipt_count, audit_count


def test_binding_scope_commits_every_action_binding_field() -> None:
    original = _binding()
    keys = task1_test_identity_keys()
    crypto = FaceLivenessCrypto(keys.receipt.root_key, key_id=keys.receipt.key_id)
    replacements = {
        "household_id": UUID("71111111-1111-4111-8111-111111111111"),
        "proposal_id": UUID("72222222-2222-4222-8222-222222222222"),
        "turn_id": UUID("73333333-3333-4333-8333-333333333333"),
        "idempotency_key": UUID("74444444-4444-4444-8444-444444444444"),
        "action_name": "identity.face_liveness.changed",
        "resource_type": "identity_changed",
        "resource_id": UUID("76666666-6666-4666-8666-666666666666"),
        "parameter_commitment": Commitment(
            algorithm="HMAC-SHA-256",
            key_id="test-key-v2",
            value_b64=base64.b64encode(b"b" * 32).decode("ascii"),
        ),
        "policy_version": "phase1-v2",
        "session_id": UUID("75555555-5555-4555-8555-555555555555"),
        "subject_id": UUID("76666666-6666-4666-8666-666666666666"),
    }
    original_scope = crypto.binding_scope(original)
    changed_scopes = {
        crypto.binding_scope(original.model_copy(update={field: value}))
        for field, value in replacements.items()
    }

    assert len(original_scope) == 81
    assert original_scope.startswith("face_liveness_v1:")
    assert original_scope not in changed_scopes
    assert len(changed_scopes) == len(replacements)


@pytest.mark.asyncio
async def test_face_challenge_survives_factory_restart_and_consumes_once(
    migrated_database: MigratedDatabase,
) -> None:
    engine = migrated_database.engine
    path = migrated_database.path
    sqlcipher_key = migrated_database.key
    keys = task1_test_identity_keys()
    supplied_binding = _binding()

    first_factory = AsyncUnitOfWorkFactory(engine)
    first_service = build_face_liveness_service(
        async_uow_factory=first_factory,
        clock=_Clock(NOW),
        keys=keys,
        landmark_model=_Landmarks(),
    )
    challenge = await first_service.start(supplied_binding, now=NOW - timedelta(days=1))
    await first_factory.aclose()

    restarted_engine = create_sqlcipher_engine(path, sqlcipher_key)
    restarted_factory = AsyncUnitOfWorkFactory(restarted_engine)
    restarted_service = build_face_liveness_service(
        async_uow_factory=restarted_factory,
        clock=_Clock(
            NOW + timedelta(seconds=1),
            NOW + timedelta(seconds=2),
            NOW + timedelta(seconds=3),
        ),
        keys=keys,
        landmark_model=_Landmarks(),
    )
    try:
        evidence = await restarted_service.verify(
            challenge.id,
            supplied_binding,
            challenge.steps,
            NOW + timedelta(days=1),
        )
        assert evidence.accepted is True

        with restarted_engine.connect() as connection:
            receipt = connection.execute(
                text(
                    "SELECT state FROM idempotency_receipts "
                    "WHERE id=:id AND operation='identity.face_liveness'"
                ),
                {"id": str(challenge.id)},
            ).one()
            audit_count = connection.execute(
                text("SELECT count(*) FROM audit_receipts")
            ).scalar_one()
        assert receipt.state == "succeeded"
        assert audit_count == 2

        with pytest.raises(PermissionError, match="face_challenge_consumed"):
            await restarted_service.verify(
                challenge.id,
                supplied_binding,
                challenge.steps,
                NOW,
            )
        assert _counts(restarted_engine) == (1, 2)
    finally:
        await restarted_factory.aclose()
        restarted_engine.dispose()


@pytest.mark.asyncio
async def test_complete_binding_mismatch_consumes_authenticated_original_before_inference(
    migrated_database: MigratedDatabase,
) -> None:
    engine = migrated_database.engine
    clock = _MutableClock(NOW)
    landmarks = _Landmarks()
    factory = AsyncUnitOfWorkFactory(engine)
    service = build_face_liveness_service(
        async_uow_factory=factory,
        clock=clock,
        keys=task1_test_identity_keys(),
        landmark_model=landmarks,
    )
    original = _binding()
    try:
        challenge = await service.start(original, now=NOW - timedelta(days=1))
        clock.value = challenge.expires_at
        mismatched = original.model_copy(
            update={"idempotency_key": UUID("77777777-7777-4777-8777-777777777777")}
        )
        with pytest.raises(PermissionError, match="^face_challenge_binding$"):
            await service.verify(challenge.id, mismatched, challenge.steps, NOW)

        assert landmarks.calls == 0
        assert _receipt(engine, challenge.id)[0] == "failed"
        assert _counts(engine) == (1, 2)
        with engine.connect() as connection:
            body = connection.execute(
                text("SELECT canonical_body_json FROM audit_receipts ORDER BY ordinal DESC LIMIT 1")
            ).scalar_one()
        assert '"reason_code":"face_challenge_binding"' in body
    finally:
        await factory.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("boundary", ["initial", "final"])
async def test_half_open_expiry_boundary_consumes_failure_without_acceptance(
    migrated_database: MigratedDatabase,
    boundary: str,
) -> None:
    engine = migrated_database.engine
    clock = _MutableClock(NOW)
    landmarks = _Landmarks(
        clock if boundary == "final" else None,
        NOW + timedelta(seconds=10) if boundary == "final" else None,
    )
    factory = AsyncUnitOfWorkFactory(engine)
    service = build_face_liveness_service(
        async_uow_factory=factory,
        clock=clock,
        keys=task1_test_identity_keys(),
        landmark_model=landmarks,
    )
    try:
        challenge = await service.start(_binding(), now=NOW - timedelta(days=1))
        clock.value = challenge.expires_at if boundary == "initial" else NOW + timedelta(seconds=1)
        with pytest.raises(PermissionError, match="^face_challenge_expired$"):
            await service.verify(challenge.id, challenge.binding, challenge.steps, NOW)

        assert landmarks.calls == (0 if boundary == "initial" else 1)
        assert _receipt(engine, challenge.id)[0] == "failed"
        assert _counts(engine) == (1, 2)
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_concurrent_verify_allows_exactly_one_success_and_success_audit(
    migrated_database: MigratedDatabase,
) -> None:
    engine = migrated_database.engine
    clock = _MutableClock(NOW)
    factory = AsyncUnitOfWorkFactory(engine)
    service = build_face_liveness_service(
        async_uow_factory=factory,
        clock=clock,
        keys=task1_test_identity_keys(),
        landmark_model=_Landmarks(),
    )
    try:
        challenge = await service.start(_binding(), now=NOW)
        clock.value = NOW + timedelta(seconds=1)
        results = await asyncio.gather(
            service.verify(challenge.id, challenge.binding, challenge.steps, NOW),
            service.verify(challenge.id, challenge.binding, challenge.steps, NOW),
            return_exceptions=True,
        )
        assert len([item for item in results if not isinstance(item, BaseException)]) == 1
        denied = [item for item in results if isinstance(item, PermissionError)]
        assert len(denied) == 1
        assert str(denied[0]) == "face_challenge_consumed"
        assert _receipt(engine, challenge.id)[0] == "succeeded"
        assert _counts(engine) == (1, 2)
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_reordered_steps_consume_failure_and_do_not_reopen(
    migrated_database: MigratedDatabase,
) -> None:
    engine = migrated_database.engine
    clock = _MutableClock(NOW)
    factory = AsyncUnitOfWorkFactory(engine)
    service = build_face_liveness_service(
        async_uow_factory=factory,
        clock=clock,
        keys=task1_test_identity_keys(),
        landmark_model=_Landmarks(),
    )
    try:
        challenge = await service.start(_binding(), now=NOW)
        clock.value = NOW + timedelta(seconds=1)
        with pytest.raises(PermissionError, match="^face_challenge_sequence$"):
            await service.verify(
                challenge.id,
                challenge.binding,
                tuple(reversed(challenge.steps)),
                NOW,
            )
        with pytest.raises(PermissionError, match="face_challenge_consumed"):
            await service.verify(challenge.id, challenge.binding, challenge.steps, NOW)
        assert _receipt(engine, challenge.id)[0] == "failed"
        assert _counts(engine) == (1, 2)
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_steps_and_snapshot_are_stable_across_new_factory(
    migrated_database: MigratedDatabase,
) -> None:
    engine = migrated_database.engine
    keys = task1_test_identity_keys()
    first_factory = AsyncUnitOfWorkFactory(engine)
    service = build_face_liveness_service(
        async_uow_factory=first_factory,
        clock=_MutableClock(NOW),
        keys=keys,
        landmark_model=_Landmarks(),
    )
    challenge = await service.start(_binding(), now=NOW)
    await first_factory.aclose()

    restarted_engine = create_sqlcipher_engine(
        migrated_database.path,
        migrated_database.key,
    )
    restarted_factory = AsyncUnitOfWorkFactory(restarted_engine)
    build_face_liveness_service(
        async_uow_factory=restarted_factory,
        clock=_MutableClock(NOW + timedelta(seconds=1)),
        keys=keys,
        landmark_model=_Landmarks(),
    )
    try:
        async with restarted_factory() as uow:
            challenges = cast(FaceLivenessUnitOfWorkPort, uow).identity_challenges
            snapshot = await challenges.get_open_snapshot(
                challenge.id,
                challenge.binding,
                NOW + timedelta(seconds=1),
            )
        assert snapshot.steps == challenge.steps
        assert snapshot.snapshot_commitment == challenge.snapshot_commitment
    finally:
        await restarted_factory.aclose()
        restarted_engine.dispose()


@pytest.mark.asyncio
async def test_rotated_receipt_key_denies_without_fallback_or_transition(
    migrated_database: MigratedDatabase,
) -> None:
    engine = migrated_database.engine
    keys = task1_test_identity_keys()
    first_factory = AsyncUnitOfWorkFactory(engine)
    first_service = build_face_liveness_service(
        async_uow_factory=first_factory,
        clock=_MutableClock(NOW),
        keys=keys,
        landmark_model=_Landmarks(),
    )
    challenge = await first_service.start(_binding(), now=NOW)
    await first_factory.aclose()

    rotated_keys = replace(
        keys,
        receipt=Task1IdentityKeyMaterial(
            bytes(range(32, 0, -1)),
            "rotated-receipt-v1",
        ),
    )
    landmarks = _Landmarks()
    restarted_engine = create_sqlcipher_engine(
        migrated_database.path,
        migrated_database.key,
    )
    restarted_factory = AsyncUnitOfWorkFactory(restarted_engine)
    restarted_service = build_face_liveness_service(
        async_uow_factory=restarted_factory,
        clock=_MutableClock(NOW + timedelta(seconds=1)),
        keys=rotated_keys,
        landmark_model=landmarks,
    )
    try:
        with pytest.raises(PermissionError, match="face_challenge_invalid"):
            await restarted_service.verify(
                challenge.id,
                challenge.binding,
                challenge.steps,
                NOW,
            )
        assert landmarks.calls == 0
        assert _receipt(restarted_engine, challenge.id)[0] == "open"
        assert _counts(restarted_engine) == (1, 1)
    finally:
        await restarted_factory.aclose()
        restarted_engine.dispose()


@pytest.mark.asyncio
async def test_start_samples_trusted_time_only_after_shared_lock_wait(
    migrated_database: MigratedDatabase,
) -> None:
    engine = migrated_database.engine
    clock = _MutableClock(NOW)
    factory = AsyncUnitOfWorkFactory(engine)
    service = build_face_liveness_service(
        async_uow_factory=factory,
        clock=clock,
        keys=task1_test_identity_keys(),
        landmark_model=_Landmarks(),
    )
    try:
        async with factory():
            pending = asyncio.create_task(service.start(_binding(), now=NOW))
            for _ in range(8):
                await asyncio.sleep(0)
            assert not pending.done()
            clock.value = NOW + timedelta(seconds=4)
        challenge = await pending
        assert challenge.issued_at == NOW + timedelta(seconds=4)
    finally:
        await factory.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("phase", ["start", "terminal"])
async def test_audit_failure_rolls_back_challenge_mutation(
    migrated_database: MigratedDatabase,
    monkeypatch: pytest.MonkeyPatch,
    phase: str,
) -> None:
    engine = migrated_database.engine
    clock = _MutableClock(NOW)
    factory = AsyncUnitOfWorkFactory(engine)
    service = build_face_liveness_service(
        async_uow_factory=factory,
        clock=clock,
        keys=task1_test_identity_keys(),
        landmark_model=_Landmarks(),
    )
    challenge = None
    if phase == "terminal":
        challenge = await service.start(_binding(), now=NOW)
        clock.value = NOW + timedelta(seconds=1)

    async def fail_append(*_args: object, **_kwargs: object) -> None:
        raise RuntimeError("synthetic audit failure")

    monkeypatch.setattr(AsyncAuditLedger, "append", fail_append)
    try:
        with pytest.raises(RuntimeError, match="synthetic audit failure"):
            if phase == "start":
                await service.start(_binding(), now=NOW)
            else:
                assert challenge is not None
                await service.verify(challenge.id, challenge.binding, challenge.steps, NOW)

        if phase == "start":
            assert _counts(engine) == (0, 0)
        else:
            assert challenge is not None
            assert _receipt(engine, challenge.id)[0] == "open"
            assert _counts(engine) == (1, 1)
    finally:
        await factory.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "tamper_sql,params",
    [
        (
            "UPDATE idempotency_receipts SET result_hmac_key_id=:value WHERE id=:id",
            {"value": "unknown-key-v1"},
        ),
        (
            "UPDATE idempotency_receipts SET result_hmac_b64=:value WHERE id=:id",
            {"value": "A" * 43 + "="},
        ),
        (
            "UPDATE idempotency_receipts SET operation=:value WHERE id=:id",
            {"value": "identity.foreign_operation"},
        ),
    ],
)
async def test_untrusted_or_foreign_metadata_denies_without_inference_or_transition(
    migrated_database: MigratedDatabase,
    tamper_sql: str,
    params: dict[str, str],
) -> None:
    engine = migrated_database.engine
    clock = _MutableClock(NOW)
    landmarks = _Landmarks()
    factory = AsyncUnitOfWorkFactory(engine)
    service = build_face_liveness_service(
        async_uow_factory=factory,
        clock=clock,
        keys=task1_test_identity_keys(),
        landmark_model=landmarks,
    )
    try:
        challenge = await service.start(_binding(), now=NOW)
        with engine.begin() as connection:
            connection.execute(text(tamper_sql), params | {"id": str(challenge.id)})
        clock.value = NOW + timedelta(seconds=1)

        with pytest.raises(PermissionError, match="face_challenge_invalid"):
            await service.verify(challenge.id, challenge.binding, challenge.steps, NOW)
        assert landmarks.calls == 0
        assert _counts(engine) == (1, 1)
        assert _receipt(engine, challenge.id)[0] == "open"
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_builder_uses_supplied_factory_closes_registration_and_performs_no_io(
    migrated_database: MigratedDatabase,
) -> None:
    engine = migrated_database.engine
    clock = _MutableClock(NOW)
    landmarks = _Landmarks()
    factory = AsyncUnitOfWorkFactory(engine)
    service = build_face_liveness_service(
        async_uow_factory=factory,
        clock=clock,
        keys=task1_test_identity_keys(),
        landmark_model=landmarks,
    )
    assert service._uow_factory is factory
    assert clock.calls == 0
    assert landmarks.calls == 0
    with pytest.raises(ValueError, match="invalid repository facade registration"):
        build_face_liveness_service(
            async_uow_factory=factory,
            clock=clock,
            keys=task1_test_identity_keys(),
            landmark_model=landmarks,
        )
    pending = factory()
    with pytest.raises(RuntimeError, match="repository facade registration closed"):
        build_face_liveness_service(
            async_uow_factory=factory,
            clock=clock,
            keys=task1_test_identity_keys(),
            landmark_model=landmarks,
        )
    del pending
    await factory.aclose()


@pytest.mark.asyncio
async def test_storage_and_public_audit_retain_no_observations_or_raw_binding(
    migrated_database: MigratedDatabase,
) -> None:
    engine = migrated_database.engine
    clock = _MutableClock(NOW)
    factory = AsyncUnitOfWorkFactory(engine)
    service = build_face_liveness_service(
        async_uow_factory=factory,
        clock=clock,
        keys=task1_test_identity_keys(),
        landmark_model=_Landmarks(),
    )
    supplied = _binding()
    try:
        challenge = await service.start(supplied, now=NOW)
        clock.value = NOW + timedelta(seconds=1)
        await service.verify(challenge.id, supplied, challenge.steps, NOW)
        with engine.connect() as connection:
            receipt = connection.execute(
                text(
                    "SELECT operation,scope,idempotency_key,state,result_hmac_key_id,"
                    "result_hmac_b64,first_seen_at,last_seen_at,expires_at "
                    "FROM idempotency_receipts WHERE id=:id"
                ),
                {"id": str(challenge.id)},
            ).one()
            audit_bodies = (
                connection.execute(
                    text("SELECT canonical_body_json FROM audit_receipts ORDER BY ordinal")
                )
                .scalars()
                .all()
            )
            revision = connection.execute(
                text("SELECT version_num FROM alembic_version")
            ).scalar_one()
            tables = set(
                connection.execute(
                    text("SELECT name FROM sqlite_master WHERE type='table'")
                ).scalars()
            )
        retained = "\n".join([*(str(value) for value in receipt), *audit_bodies])
        for raw_id in (
            supplied.household_id,
            supplied.proposal_id,
            supplied.turn_id,
            supplied.idempotency_key,
            supplied.session_id,
            supplied.subject_id,
        ):
            assert raw_id is not None
            assert str(raw_id) not in retained
        assert '"steps"' not in retained
        assert "blink" not in retained
        assert revision == "0016_private_beta_child_trial_consent"
        assert "identity_challenges" not in tables
    finally:
        await factory.aclose()
