from __future__ import annotations

import asyncio
import base64
import json
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta, timezone
from threading import Event, Thread
from typing import Any, Protocol, cast
from uuid import uuid4

import pytest
import tuntun_core.adapters.sqlcipher.cloud_activation_evidence as activation_evidence
import tuntun_core.services.providers.openai_speech_activation_commissioning as speech_commissioning
from sqlalchemy import event
from sqlalchemy.engine import Engine
from tuntun_contracts.base import Commitment, Sensitivity, canonical_mapping_bytes
from tuntun_contracts.provider import RouteAuthorization
from tuntun_contracts.speech import AudioFormat, AuthorizedTranscriptionRequest
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.cloud_activation_evidence import (
    SqlCloudActivationEvidenceStore,
)
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
from tuntun_core.services.providers.tts_activation import (
    CloudRequestBoundSttEvidence,
    CloudRequestBoundTtsEvidence,
    LocalCloudSttActivationEvidenceProbe,
    LocalCloudTtsActivationEvidenceProbe,
    ProductionCloudSttActivationEvidenceVerifier,
    ProductionCloudTtsActivationEvidenceVerifier,
    bind_cloud_stt_activation_evidence,
    bind_cloud_tts_activation_evidence,
    encode_cloud_stt_activation_evidence,
    encode_cloud_tts_activation_evidence,
)
from tuntun_core.services.storage_time import utc_storage

NOW = datetime(2026, 8, 27, 12, tzinfo=UTC)
ROOT = b"K" * 32
KEY_ID = "cloud-activation-hmac-v1"
STT_KEY = "provider.openai.cloud_stt.activation.current"
TTS_KEY = "provider.openai.cloud_tts.activation.current"


class EngineFixture(Protocol):
    engine: Engine


class ClockFixture(Protocol):
    def now(self) -> datetime: ...


class FixedClock:
    def __init__(self, now: datetime = NOW) -> None:
        self._now = now

    def now(self) -> datetime:
        return self._now

    def set(self, now: datetime) -> None:
        self._now = now


class SingleSampleClock:
    def __init__(self, now: datetime = NOW) -> None:
        self._now = now
        self.calls = 0

    def now(self) -> datetime:
        self.calls += 1
        if self.calls > 1:
            raise AssertionError("clock sampled more than once")
        return self._now


class DerivedCloudSttActivationEvidenceVerifier(ProductionCloudSttActivationEvidenceVerifier):
    pass


class DerivedCloudTtsActivationEvidenceVerifier(ProductionCloudTtsActivationEvidenceVerifier):
    pass


def _store(
    engine: Engine,
    *,
    clock: ClockFixture | None = None,
    uow_factory: AsyncUnitOfWorkFactory | None = None,
) -> SqlCloudActivationEvidenceStore:
    return SqlCloudActivationEvidenceStore(
        uow_factory or AsyncUnitOfWorkFactory(engine),
        stt_verifier=ProductionCloudSttActivationEvidenceVerifier(
            commitment_root=ROOT,
            key_id=KEY_ID,
        ),
        tts_verifier=ProductionCloudTtsActivationEvidenceVerifier(
            commitment_root=ROOT,
            key_id=KEY_ID,
        ),
        clock=clock or FixedClock(),
    )


def _sha(byte: int) -> str:
    return base64.b64encode(bytes([byte]) * 32).decode("ascii")


def _commitment(byte: int) -> Commitment:
    return Commitment(
        algorithm="HMAC-SHA-256",
        key_id="route-hmac-v1",
        value_b64=_sha(byte),
    )


def _cloud_tts_evidence(**overrides: object) -> CloudRequestBoundTtsEvidence:
    values: dict[str, object] = {
        "review_receipt_id": uuid4(),
        "provenance_receipt_id": uuid4(),
        "measured_at": NOW,
        "provider": "openai",
        "model": "tts-1",
        "provider_request_id": "req_tts_activation_probe",
        "accounting_basis": "request_bound_exact",
        "binary_response_has_usage": False,
        "character_limit": 4_096,
        "response_format": "pcm",
        "pcm_evidence_kind": "owner_retained_binary_capture",
        "pcm_sample_format": "s16le",
        "pcm_sample_rate_hz": 24_000,
        "pcm_channels": 1,
        "pcm_interleaved": False,
        "pcm_container": "raw",
        "request_capture_sha256_b64": _sha(1),
        "pcm_capture_sha256_b64": _sha(2),
    }
    values.update(overrides)
    return CloudRequestBoundTtsEvidence(**cast(Any, values))


def _cloud_stt_evidence(**overrides: object) -> CloudRequestBoundSttEvidence:
    values: dict[str, object] = {
        "review_receipt_id": uuid4(),
        "provenance_receipt_id": uuid4(),
        "measured_at": NOW,
        "provider": "openai",
        "model": "gpt-transcribe",
        "purpose": "cloud_stt",
        "endpoint_path": "/audio/transcriptions",
        "method": "POST",
        "provider_request_id": "req_stt_activation_probe",
        "request_transport": "multipart/form-data",
        "request_file_container": "wav",
        "request_file_content_type": "audio/wav",
        "request_file_name": "turn.wav",
        "source_sample_format": "s16le",
        "source_sample_rate_hz": 16_000,
        "source_channels": 1,
        "source_interleaved": False,
        "source_channel_layout": "mono",
        "max_audio_bytes": 8_388_608,
        "max_audio_millis": 90_000,
        "language_hints_parameter": "languages",
        "language_hints_max_count": 2,
        "chunking_strategy_parameter_sent": False,
        "keywords_parameter_sent": False,
        "known_speaker_names_parameter_sent": False,
        "known_speaker_references_parameter_sent": False,
        "language_parameter_sent": False,
        "response_format": "json",
        "stream_parameter_sent": False,
        "include_parameter_sent": False,
        "prompt_parameter_sent": False,
        "timestamp_granularities_parameter_sent": False,
        "response_usage_basis": "duration",
        "response_max_bytes": 1_048_576,
        "request_capture_sha256_b64": _sha(3),
        "response_capture_sha256_b64": _sha(4),
    }
    values.update(overrides)
    return CloudRequestBoundSttEvidence(**cast(Any, values))


def _bind_tts(
    evidence: CloudRequestBoundTtsEvidence,
    *,
    issued_at: datetime = NOW,
    expires_at: datetime | None = None,
) -> CloudRequestBoundTtsEvidence:
    return bind_cloud_tts_activation_evidence(
        evidence,
        receipt_id=uuid4(),
        issued_at=issued_at,
        expires_at=expires_at or issued_at + timedelta(minutes=5),
        commitment_root=ROOT,
        key_id=KEY_ID,
    )


def _bind_stt(
    evidence: CloudRequestBoundSttEvidence,
    *,
    issued_at: datetime = NOW,
    expires_at: datetime | None = None,
) -> CloudRequestBoundSttEvidence:
    return bind_cloud_stt_activation_evidence(
        evidence,
        receipt_id=uuid4(),
        issued_at=issued_at,
        expires_at=expires_at or issued_at + timedelta(minutes=5),
        commitment_root=ROOT,
        key_id=KEY_ID,
    )


def _request() -> AuthorizedTranscriptionRequest:
    commitment = _commitment(5)
    route = RouteAuthorization(
        authorization_id=uuid4(),
        request_id=uuid4(),
        attempt_id=uuid4(),
        purpose="cloud_stt",
        household_id=uuid4(),
        subject_id=uuid4(),
        session_id=uuid4(),
        turn_id=uuid4(),
        provider="openai",
        model="gpt-transcribe",
        request_commitment=commitment,
        max_input_bytes=8,
        max_input_units=1_000,
        privacy_receipt_id=uuid4(),
        consent_receipt_ids=(uuid4(),),
        budget_reservation_id=uuid4(),
        maximum_sensitivity=Sensitivity.PERSONAL,
        expires_at=NOW + timedelta(seconds=30),
    )
    return AuthorizedTranscriptionRequest(
        request_id=route.request_id,
        turn_id=route.turn_id,
        audio_format=AudioFormat(
            sample_format="s16le",
            sample_rate_hz=16_000,
            channels=1,
            interleaved=False,
            channel_layout="mono",
        ),
        audio_commitment=commitment,
        audio_bytes=8,
        duration_ms=1_000,
        language_hints=("en", "hi"),
        route=route,
    )


def _stt_raw(
    evidence: CloudRequestBoundSttEvidence | None = None,
    *,
    issued_at: datetime = NOW,
    expires_at: datetime | None = None,
) -> bytes:
    return encode_cloud_stt_activation_evidence(
        _bind_stt(
            evidence or _cloud_stt_evidence(),
            issued_at=issued_at,
            expires_at=expires_at,
        )
    )


def _tts_raw(
    evidence: CloudRequestBoundTtsEvidence | None = None,
    *,
    issued_at: datetime = NOW,
    expires_at: datetime | None = None,
) -> bytes:
    return encode_cloud_tts_activation_evidence(
        _bind_tts(
            evidence or _cloud_tts_evidence(),
            issued_at=issued_at,
            expires_at=expires_at,
        )
    )


def _row(engine: Engine, key: str) -> tuple[str, int, str] | None:
    with engine.connect() as connection:
        row = connection.exec_driver_sql(
            "SELECT value_json,version,updated_at FROM runtime_settings WHERE key=?",
            (key,),
        ).fetchone()
    if row is None:
        return None
    return (str(row[0]), int(row[1]), str(row[2]))


async def _assert_fails_closed(operation: Callable[[], Awaitable[object]]) -> None:
    with pytest.raises(PermissionError) as caught:
        await operation()
    assert caught.value.__cause__ is None
    assert "private child phrase" not in str(caught.value)
    assert "req_stt_activation_probe" not in str(caught.value)
    assert "req_tts_activation_probe" not in str(caught.value)


async def _hold_serialized_boundary(
    uow_factory: AsyncUnitOfWorkFactory,
) -> tuple[asyncio.Event, asyncio.Task[None]]:
    entered = asyncio.Event()
    release = asyncio.Event()

    async def hold() -> None:
        async with uow_factory() as uow:
            entered.set()
            await release.wait()
            await uow.rollback()

    task = asyncio.create_task(hold())
    await entered.wait()
    return release, task


async def _wait_for_boundary_waiter(uow_factory: AsyncUnitOfWorkFactory) -> None:
    lock = cast(Any, uow_factory)._transaction_lock
    for _ in range(100):
        waiters = getattr(lock, "_waiters", None)
        if waiters is not None and any(not waiter.done() for waiter in waiters):
            return
        await asyncio.sleep(0)
    raise AssertionError("operation did not queue behind serialized UOW boundary")


@pytest.mark.asyncio
async def test_sql_cloud_activation_source_fails_closed_for_missing_or_unknown_key(
    migrated_sqlcipher_engine: EngineFixture,
) -> None:
    store = _store(migrated_sqlcipher_engine.engine)

    for key in (STT_KEY, TTS_KEY, "provider.openai.cloud_reasoning.activation.current"):
        with pytest.raises(PermissionError) as caught:
            await store.read_current(key)
        assert caught.value.__cause__ is None
        assert "provider_request_id" not in str(caught.value)


@pytest.mark.asyncio
async def test_sql_cloud_activation_store_installs_signed_canonical_evidence_and_reads_exact_bytes(
    migrated_sqlcipher_engine: EngineFixture,
) -> None:
    store = _store(migrated_sqlcipher_engine.engine)
    stt = _stt_raw()
    tts = _tts_raw()

    await store.upsert_current(STT_KEY, stt)
    await store.upsert_current(TTS_KEY, tts.decode("utf-8"))

    assert await store.read_current(STT_KEY) == stt
    assert await store.read_current(TTS_KEY) == tts
    assert _row(migrated_sqlcipher_engine.engine, STT_KEY) == (
        stt.decode("utf-8"),
        1,
        utc_storage(NOW),
    )
    assert _row(migrated_sqlcipher_engine.engine, TTS_KEY) == (
        tts.decode("utf-8"),
        1,
        utc_storage(NOW),
    )


@pytest.mark.asyncio
async def test_sql_cloud_activation_store_overwrites_exact_key_with_version_increment(
    migrated_sqlcipher_engine: EngineFixture,
) -> None:
    clock = FixedClock()
    store = _store(migrated_sqlcipher_engine.engine, clock=clock)
    first = _stt_raw()
    second = _stt_raw(
        _cloud_stt_evidence(
            provider_request_id="req_stt_activation_probe_second",
            response_capture_sha256_b64=_sha(6),
        )
    )

    await store.upsert_current(STT_KEY, first)
    clock.set(NOW + timedelta(seconds=1))
    await store.upsert_current(STT_KEY, second)

    assert await store.read_current(STT_KEY) == second
    assert _row(migrated_sqlcipher_engine.engine, STT_KEY) == (
        second.decode("utf-8"),
        2,
        utc_storage(NOW + timedelta(seconds=1)),
    )


@pytest.mark.asyncio
async def test_sql_cloud_activation_store_rejects_wrong_key_and_cross_kind_substitution(
    migrated_sqlcipher_engine: EngineFixture,
) -> None:
    store = _store(migrated_sqlcipher_engine.engine)
    unknown_key = "provider.openai.cloud_reasoning.activation.current"

    await _assert_fails_closed(lambda: store.read_current(cast(Any, b"not-a-str-key")))
    await _assert_fails_closed(
        lambda: store.upsert_current(cast(Any, b"not-a-str-key"), _stt_raw())
    )
    await _assert_fails_closed(lambda: store.upsert_current(unknown_key, _stt_raw()))
    await _assert_fails_closed(lambda: store.upsert_current(STT_KEY, _tts_raw()))
    await _assert_fails_closed(lambda: store.upsert_current(TTS_KEY, _stt_raw()))
    await _assert_fails_closed(
        lambda: store.upsert_current(STT_KEY, _bind_stt(_cloud_stt_evidence()))
    )

    assert _row(migrated_sqlcipher_engine.engine, STT_KEY) is None
    assert _row(migrated_sqlcipher_engine.engine, TTS_KEY) is None


@pytest.mark.asyncio
async def test_sql_cloud_activation_read_samples_clock_after_serialized_boundary(
    migrated_sqlcipher_engine: EngineFixture,
) -> None:
    uow_factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)
    clock = FixedClock()
    store = _store(
        migrated_sqlcipher_engine.engine,
        clock=clock,
        uow_factory=uow_factory,
    )
    raw = _stt_raw(expires_at=NOW + timedelta(seconds=1))
    with migrated_sqlcipher_engine.engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
            (STT_KEY, raw.decode("utf-8"), utc_storage(NOW)),
        )
    release, holder = await _hold_serialized_boundary(uow_factory)
    read_task = asyncio.create_task(store.read_current(STT_KEY))

    try:
        await _wait_for_boundary_waiter(uow_factory)
        clock.set(NOW + timedelta(seconds=2))
        release.set()
        await _assert_fails_closed(lambda: read_task)
    finally:
        release.set()
        await holder


@pytest.mark.asyncio
async def test_sql_cloud_activation_upsert_samples_clock_after_serialized_boundary(
    migrated_sqlcipher_engine: EngineFixture,
) -> None:
    uow_factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)
    clock = FixedClock()
    store = _store(
        migrated_sqlcipher_engine.engine,
        clock=clock,
        uow_factory=uow_factory,
    )
    raw = _stt_raw(expires_at=NOW + timedelta(seconds=1))
    release, holder = await _hold_serialized_boundary(uow_factory)
    write_task = asyncio.create_task(store.upsert_current(STT_KEY, raw))

    try:
        await _wait_for_boundary_waiter(uow_factory)
        clock.set(NOW + timedelta(seconds=2))
        release.set()
        await _assert_fails_closed(lambda: write_task)
    finally:
        release.set()
        await holder
    assert _row(migrated_sqlcipher_engine.engine, STT_KEY) is None


@pytest.mark.asyncio
async def test_sql_cloud_activation_upsert_stamps_post_boundary_clock(
    migrated_sqlcipher_engine: EngineFixture,
) -> None:
    uow_factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)
    clock = FixedClock()
    store = _store(
        migrated_sqlcipher_engine.engine,
        clock=clock,
        uow_factory=uow_factory,
    )
    raw = _stt_raw(expires_at=NOW + timedelta(seconds=10))
    release, holder = await _hold_serialized_boundary(uow_factory)
    write_task = asyncio.create_task(store.upsert_current(STT_KEY, raw))

    try:
        await _wait_for_boundary_waiter(uow_factory)
        clock.set(NOW + timedelta(seconds=2))
        release.set()
        await write_task
    finally:
        release.set()
        await holder
    assert _row(migrated_sqlcipher_engine.engine, STT_KEY) == (
        raw.decode("utf-8"),
        1,
        utc_storage(NOW + timedelta(seconds=2)),
    )


@pytest.mark.asyncio
async def test_sql_cloud_activation_read_rejects_cross_kind_rows(
    migrated_sqlcipher_engine: EngineFixture,
) -> None:
    store = _store(migrated_sqlcipher_engine.engine)
    with migrated_sqlcipher_engine.engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
            (STT_KEY, _tts_raw().decode("utf-8"), utc_storage(NOW)),
        )
        connection.exec_driver_sql(
            "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
            (TTS_KEY, _stt_raw().decode("utf-8"), utc_storage(NOW)),
        )

    await _assert_fails_closed(lambda: store.read_current(STT_KEY))
    await _assert_fails_closed(lambda: store.read_current(TTS_KEY))


def test_sql_cloud_activation_store_requires_exact_production_dependencies_and_safe_repr(
    migrated_sqlcipher_engine: EngineFixture,
) -> None:
    stt_verifier = ProductionCloudSttActivationEvidenceVerifier(
        commitment_root=ROOT,
        key_id=KEY_ID,
    )
    tts_verifier = ProductionCloudTtsActivationEvidenceVerifier(
        commitment_root=ROOT,
        key_id=KEY_ID,
    )
    store = SqlCloudActivationEvidenceStore(
        AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine),
        stt_verifier=stt_verifier,
        tts_verifier=tts_verifier,
        clock=FixedClock(),
    )

    assert repr(store) == "SqlCloudActivationEvidenceStore()"
    assert "activation.current" not in repr(store)
    assert "req_stt_activation_probe" not in repr(store)
    assert "req_tts_activation_probe" not in repr(store)
    with pytest.raises(TypeError):
        SqlCloudActivationEvidenceStore(
            cast(Any, object()),
            stt_verifier=stt_verifier,
            tts_verifier=tts_verifier,
            clock=FixedClock(),
        )
    with pytest.raises(TypeError):
        SqlCloudActivationEvidenceStore(
            AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine),
            stt_verifier=DerivedCloudSttActivationEvidenceVerifier(
                commitment_root=ROOT,
                key_id=KEY_ID,
            ),
            tts_verifier=tts_verifier,
            clock=FixedClock(),
        )
    with pytest.raises(TypeError):
        SqlCloudActivationEvidenceStore(
            AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine),
            stt_verifier=stt_verifier,
            tts_verifier=DerivedCloudTtsActivationEvidenceVerifier(
                commitment_root=ROOT,
                key_id=KEY_ID,
            ),
            clock=FixedClock(),
        )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "raw",
    (
        b"{",
        b'{"padding":' + b'"x"' * 8_200 + b"}",
        _stt_raw().replace(b'":"', b'": "'),
        _stt_raw().replace(_sha(3).encode("ascii"), _sha(7).encode("ascii")),
        _stt_raw(
            _cloud_stt_evidence(measured_at=NOW - timedelta(days=2)),
            issued_at=NOW - timedelta(days=2),
            expires_at=NOW - timedelta(days=2) + timedelta(minutes=5),
        ),
        _stt_raw(
            _cloud_stt_evidence(measured_at=NOW - timedelta(minutes=10)),
            issued_at=NOW - timedelta(minutes=10),
            expires_at=NOW - timedelta(seconds=1),
        ),
        _stt_raw(
            _cloud_stt_evidence(measured_at=NOW + timedelta(minutes=1)),
            issued_at=NOW + timedelta(minutes=1),
            expires_at=NOW + timedelta(minutes=6),
        ),
    ),
)
async def test_sql_cloud_activation_store_rejects_bad_stt_evidence_and_preserves_existing_row(
    migrated_sqlcipher_engine: EngineFixture,
    raw: bytes,
) -> None:
    store = _store(migrated_sqlcipher_engine.engine)
    existing = _stt_raw()
    await store.upsert_current(STT_KEY, existing)

    await _assert_fails_closed(lambda: store.upsert_current(STT_KEY, raw))

    assert _row(migrated_sqlcipher_engine.engine, STT_KEY) == (
        existing.decode("utf-8"),
        1,
        utc_storage(NOW),
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "raw",
    (
        b"{",
        b'{"padding":' + b'"x"' * 8_200 + b"}",
        _tts_raw().replace(b'":"', b'": "'),
        _tts_raw().replace(_sha(1).encode("ascii"), _sha(8).encode("ascii")),
        _tts_raw(
            _cloud_tts_evidence(measured_at=NOW - timedelta(days=2)),
            issued_at=NOW - timedelta(days=2),
            expires_at=NOW - timedelta(days=2) + timedelta(minutes=5),
        ),
        _tts_raw(
            _cloud_tts_evidence(measured_at=NOW - timedelta(minutes=10)),
            issued_at=NOW - timedelta(minutes=10),
            expires_at=NOW - timedelta(seconds=1),
        ),
        _tts_raw(
            _cloud_tts_evidence(measured_at=NOW + timedelta(minutes=1)),
            issued_at=NOW + timedelta(minutes=1),
            expires_at=NOW + timedelta(minutes=6),
        ),
    ),
)
async def test_sql_cloud_activation_store_rejects_bad_tts_evidence_and_preserves_existing_row(
    migrated_sqlcipher_engine: EngineFixture,
    raw: bytes,
) -> None:
    store = _store(migrated_sqlcipher_engine.engine)
    existing = _tts_raw()
    await store.upsert_current(TTS_KEY, existing)

    await _assert_fails_closed(lambda: store.upsert_current(TTS_KEY, raw))

    assert _row(migrated_sqlcipher_engine.engine, TTS_KEY) == (
        existing.decode("utf-8"),
        1,
        utc_storage(NOW),
    )


@pytest.mark.asyncio
async def test_sql_cloud_activation_read_fails_closed_for_manually_corrupted_rows(
    migrated_sqlcipher_engine: EngineFixture,
) -> None:
    store = _store(migrated_sqlcipher_engine.engine)
    contentful = json.loads(_stt_raw())
    contentful["transcript"] = "private child phrase"
    with migrated_sqlcipher_engine.engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
            (STT_KEY, canonical_mapping_bytes(contentful).decode("utf-8"), utc_storage(NOW)),
        )

    await _assert_fails_closed(lambda: store.read_current(STT_KEY))


@pytest.mark.asyncio
async def test_sql_cloud_activation_read_fails_closed_for_oversized_rows(
    migrated_sqlcipher_engine: EngineFixture,
) -> None:
    store = _store(migrated_sqlcipher_engine.engine)
    oversized_json = canonical_mapping_bytes({"padding": "x" * 9_000}).decode("utf-8")
    with migrated_sqlcipher_engine.engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
            (STT_KEY, oversized_json, utc_storage(NOW)),
        )

    await _assert_fails_closed(lambda: store.read_current(STT_KEY))


@pytest.mark.asyncio
async def test_sql_cloud_activation_sql_failure_rolls_back_without_content_leak(
    migrated_sqlcipher_engine: EngineFixture,
) -> None:
    store = _store(migrated_sqlcipher_engine.engine)
    original = _stt_raw()
    replacement = _stt_raw(
        _cloud_stt_evidence(
            provider_request_id="req_stt_activation_probe_second",
            response_capture_sha256_b64=_sha(9),
        )
    )
    await store.upsert_current(STT_KEY, original)
    with migrated_sqlcipher_engine.engine.begin() as connection:
        connection.exec_driver_sql(
            "CREATE TRIGGER fail_cloud_activation_update "
            "BEFORE UPDATE ON runtime_settings WHEN NEW.key = "
            "'provider.openai.cloud_stt.activation.current' "
            "BEGIN SELECT RAISE(ABORT, 'private child phrase db failure'); END"
        )

    await _assert_fails_closed(lambda: store.upsert_current(STT_KEY, replacement))

    assert _row(migrated_sqlcipher_engine.engine, STT_KEY) == (
        original.decode("utf-8"),
        1,
        utc_storage(NOW),
    )


@pytest.mark.asyncio
async def test_sql_cloud_activation_install_cancellation_rolls_back_pending_write(
    migrated_sqlcipher_engine: EngineFixture,
) -> None:
    started = Event()
    release = Event()

    def block_once() -> int:
        started.set()
        release.wait(timeout=5)
        return 0

    event.listen(
        migrated_sqlcipher_engine.engine,
        "connect",
        lambda dbapi_connection, _record: dbapi_connection.create_function(
            "block_cloud_activation_insert",
            0,
            block_once,
        ),
    )
    migrated_sqlcipher_engine.engine.dispose()
    with migrated_sqlcipher_engine.engine.begin() as connection:
        connection.exec_driver_sql(
            "CREATE TRIGGER block_cloud_activation_insert "
            "BEFORE INSERT ON runtime_settings WHEN NEW.key = "
            "'provider.openai.cloud_stt.activation.current' "
            "BEGIN SELECT block_cloud_activation_insert(); END"
        )
    store = _store(migrated_sqlcipher_engine.engine)
    task = asyncio.create_task(store.upsert_current(STT_KEY, _stt_raw()))

    assert await asyncio.to_thread(started.wait, 2)
    task.cancel()
    release.set()
    with pytest.raises(asyncio.CancelledError):
        await task

    assert _row(migrated_sqlcipher_engine.engine, STT_KEY) is None


@pytest.mark.asyncio
async def test_sql_cloud_activation_store_interoperates_with_production_probes(
    migrated_sqlcipher_engine: EngineFixture,
) -> None:
    clock = FixedClock()
    stt_verifier = ProductionCloudSttActivationEvidenceVerifier(
        commitment_root=ROOT,
        key_id=KEY_ID,
    )
    tts_verifier = ProductionCloudTtsActivationEvidenceVerifier(
        commitment_root=ROOT,
        key_id=KEY_ID,
    )
    store = SqlCloudActivationEvidenceStore(
        AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine),
        stt_verifier=stt_verifier,
        tts_verifier=tts_verifier,
        clock=clock,
    )
    stt = _bind_stt(_cloud_stt_evidence())
    tts = _bind_tts(_cloud_tts_evidence())

    await store.upsert_current(STT_KEY, encode_cloud_stt_activation_evidence(stt))
    await store.upsert_current(TTS_KEY, encode_cloud_tts_activation_evidence(tts))

    observed_stt = await LocalCloudSttActivationEvidenceProbe(
        store,
        stt_verifier,
        clock,
    ).current_request_bound_receipt()
    observed_tts = await LocalCloudTtsActivationEvidenceProbe(
        store,
        tts_verifier,
        clock,
    ).current_request_bound_receipt()

    assert observed_stt == stt
    assert observed_tts == tts
    assert (
        stt_verifier.require_bound_receipt(
            observed_stt,
            _request(),
            now=NOW,
            max_age_seconds=86_400,
        ).receipt_id
        == stt.receipt_id
    )


@pytest.mark.asyncio
async def test_sql_cloud_activation_store_upserts_openai_speech_pair_atomically(
    migrated_sqlcipher_engine: EngineFixture,
) -> None:
    store = _store(migrated_sqlcipher_engine.engine)
    stt = _stt_raw()
    tts = _tts_raw()

    await store.upsert_openai_speech_pair(stt, tts)

    assert _row(migrated_sqlcipher_engine.engine, STT_KEY) == (
        stt.decode("utf-8"),
        1,
        utc_storage(NOW),
    )
    assert _row(migrated_sqlcipher_engine.engine, TTS_KEY) == (
        tts.decode("utf-8"),
        1,
        utc_storage(NOW),
    )


@pytest.mark.asyncio
async def test_sql_cloud_activation_store_reads_openai_speech_pair_as_exact_tuple(
    migrated_sqlcipher_engine: EngineFixture,
) -> None:
    clock = SingleSampleClock()
    store = _store(migrated_sqlcipher_engine.engine, clock=clock)
    stt = _stt_raw()
    tts = _tts_raw()
    with migrated_sqlcipher_engine.engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
            (STT_KEY, stt.decode("utf-8"), utc_storage(NOW)),
        )
        connection.exec_driver_sql(
            "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
            (TTS_KEY, tts.decode("utf-8"), utc_storage(NOW)),
        )

    assert await store.read_current_openai_speech_pair() == (stt, tts)
    assert clock.calls == 1


def test_sql_cloud_activation_store_reads_pair_in_caller_transaction_without_clock_or_write(
    migrated_sqlcipher_engine: EngineFixture,
) -> None:
    clock = SingleSampleClock()
    store = _store(migrated_sqlcipher_engine.engine, clock=clock)
    stt = _stt_raw()
    tts = _tts_raw()
    with migrated_sqlcipher_engine.engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
            (STT_KEY, stt.decode("utf-8"), utc_storage(NOW)),
        )
        connection.exec_driver_sql(
            "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
            (TTS_KEY, tts.decode("utf-8"), utc_storage(NOW)),
        )

    assert hasattr(
        store,
        "read_current_openai_speech_pair_in_uow",
    ), "caller-UoW OpenAI speech pair reader required"
    with UnitOfWork(migrated_sqlcipher_engine.engine) as transaction:
        before = transaction.exec_driver_sql(
            "SELECT key,value_json,version,updated_at FROM runtime_settings ORDER BY key"
        ).fetchall()
        pair = store.read_current_openai_speech_pair_in_uow(transaction, observed_at=NOW)
        after = transaction.exec_driver_sql(
            "SELECT key,value_json,version,updated_at FROM runtime_settings ORDER BY key"
        ).fetchall()
        transaction.rollback()

    assert pair == (stt, tts)
    assert after == before
    assert clock.calls == 0


@pytest.mark.parametrize("present_key", (None, STT_KEY, TTS_KEY))
def test_caller_transaction_pair_read_distinguishes_genuine_absence(
    migrated_sqlcipher_engine: EngineFixture,
    present_key: str | None,
) -> None:
    store = _store(migrated_sqlcipher_engine.engine)
    if present_key is not None:
        raw = _stt_raw() if present_key == STT_KEY else _tts_raw()
        with migrated_sqlcipher_engine.engine.begin() as connection:
            connection.exec_driver_sql(
                "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
                (present_key, raw.decode("utf-8"), utc_storage(NOW)),
            )
    assert hasattr(
        activation_evidence,
        "CloudActivationEvidenceMissing",
    ), "typed cloud activation absence required"

    with UnitOfWork(migrated_sqlcipher_engine.engine) as transaction:
        with pytest.raises(activation_evidence.CloudActivationEvidenceMissing) as captured:
            store.read_current_openai_speech_pair_in_uow(transaction, observed_at=NOW)
        transaction.rollback()

    assert str(captured.value) == "cloud_activation_evidence_missing"
    assert captured.value.__cause__ is None


@pytest.mark.parametrize(
    "malformed",
    (
        "{}",
        _stt_raw().decode("utf-8") + " ",
        json.dumps({"value": "x" * 8_193}, separators=(",", ":")),
    ),
    ids=("invalid-shape", "noncanonical", "oversize"),
)
def test_caller_transaction_pair_read_never_relabels_present_malformed_row_as_missing(
    migrated_sqlcipher_engine: EngineFixture,
    malformed: str,
) -> None:
    store = _store(migrated_sqlcipher_engine.engine)
    with migrated_sqlcipher_engine.engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
            (STT_KEY, malformed, utc_storage(NOW)),
        )
    assert hasattr(
        store,
        "read_current_openai_speech_pair_in_uow",
    ), "caller-UoW OpenAI speech pair reader required"

    with UnitOfWork(migrated_sqlcipher_engine.engine) as transaction:
        with pytest.raises(PermissionError) as captured:
            store.read_current_openai_speech_pair_in_uow(transaction, observed_at=NOW)
        transaction.rollback()

    assert type(captured.value) is PermissionError
    assert str(captured.value) == "cloud_activation_evidence_unavailable"
    assert captured.value.__cause__ is None


def test_caller_transaction_pair_read_rejects_non_utc_observation_before_absence(
    migrated_sqlcipher_engine: EngineFixture,
) -> None:
    store = _store(migrated_sqlcipher_engine.engine)
    non_utc = NOW.astimezone(timezone(timedelta(hours=1)))

    with UnitOfWork(migrated_sqlcipher_engine.engine) as transaction:
        with pytest.raises(PermissionError) as captured:
            store.read_current_openai_speech_pair_in_uow(transaction, observed_at=non_utc)
        transaction.rollback()

    assert type(captured.value) is PermissionError
    assert str(captured.value) == "cloud_activation_evidence_unavailable"


@pytest.mark.asyncio
async def test_sql_cloud_activation_store_pair_read_uses_one_transaction_snapshot(
    migrated_sqlcipher_engine: EngineFixture,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    store = _store(engine)
    original_stt = _stt_raw()
    original_tts = _tts_raw()
    replacement_tts = _tts_raw(
        _cloud_tts_evidence(
            provider_request_id="req_tts_activation_probe_replacement",
            pcm_capture_sha256_b64=_sha(8),
        )
    )
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
            (STT_KEY, original_stt.decode("utf-8"), utc_storage(NOW)),
        )
        connection.exec_driver_sql(
            "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
            (TTS_KEY, original_tts.decode("utf-8"), utc_storage(NOW)),
        )

    update_started = Event()
    update_committed = Event()
    update_errors: list[BaseException] = []
    update_thread: Thread | None = None

    def is_single_key_select(statement: str, parameters: Any, key: str) -> bool:
        return (
            statement
            == "SELECT value_json FROM runtime_settings "
            "WHERE key = ? AND length(CAST(value_json AS BLOB)) BETWEEN 1 AND ?"
            and type(parameters) is tuple
            and len(parameters) == 2
            and parameters[0] == key
        )

    def update_tts_after_stt_read() -> None:
        update_started.set()
        try:
            with engine.begin() as connection:
                connection.exec_driver_sql(
                    "UPDATE runtime_settings "
                    "SET value_json=?,version=version+1,updated_at=? WHERE key=?",
                    (
                        replacement_tts.decode("utf-8"),
                        utc_storage(NOW + timedelta(seconds=1)),
                        TTS_KEY,
                    ),
                )
        except BaseException as error:
            update_errors.append(error)
        finally:
            update_committed.set()

    def start_update_after_stt_select(
        _connection: Any,
        _cursor: Any,
        statement: str,
        parameters: Any,
        _context: Any,
        _executemany: bool,
    ) -> None:
        nonlocal update_thread
        if update_thread is None and is_single_key_select(statement, parameters, STT_KEY):
            update_thread = Thread(target=update_tts_after_stt_read)
            update_thread.start()

    def wait_for_update_before_tts_select(
        _connection: Any,
        _cursor: Any,
        statement: str,
        parameters: Any,
        _context: Any,
        _executemany: bool,
    ) -> None:
        if update_started.is_set() and is_single_key_select(statement, parameters, TTS_KEY):
            update_committed.wait(timeout=0.5)

    event.listen(engine, "after_cursor_execute", start_update_after_stt_select)
    event.listen(engine, "before_cursor_execute", wait_for_update_before_tts_select)
    try:
        assert await store.read_current_openai_speech_pair() == (original_stt, original_tts)
    finally:
        event.remove(engine, "after_cursor_execute", start_update_after_stt_select)
        event.remove(engine, "before_cursor_execute", wait_for_update_before_tts_select)
        if update_thread is not None:
            update_thread.join(timeout=2)

    assert update_errors == []


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("stt", "tts"),
    (
        (_stt_raw().replace(b'":"', b'": "'), _tts_raw()),
        (_stt_raw(), _tts_raw().replace(b'":"', b'": "')),
        (_tts_raw(), _tts_raw()),
        (_stt_raw(), _stt_raw()),
    ),
)
async def test_sql_cloud_activation_store_pair_read_verifies_both_rows_fail_closed(
    migrated_sqlcipher_engine: EngineFixture,
    stt: bytes,
    tts: bytes,
) -> None:
    store = _store(migrated_sqlcipher_engine.engine)
    with migrated_sqlcipher_engine.engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
            (STT_KEY, stt.decode("utf-8"), utc_storage(NOW)),
        )
        connection.exec_driver_sql(
            "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
            (TTS_KEY, tts.decode("utf-8"), utc_storage(NOW)),
        )

    await _assert_fails_closed(lambda: store.read_current_openai_speech_pair())


@pytest.mark.asyncio
async def test_sql_cloud_activation_store_pair_failure_rolls_back_both_keys(
    migrated_sqlcipher_engine: EngineFixture,
) -> None:
    store = _store(migrated_sqlcipher_engine.engine)
    original_stt = _stt_raw()
    original_tts = _tts_raw()
    replacement_stt = _stt_raw(
        _cloud_stt_evidence(
            provider_request_id="req_stt_activation_probe_second",
            response_capture_sha256_b64=_sha(9),
        )
    )
    replacement_tts = _tts_raw(
        _cloud_tts_evidence(
            provider_request_id="req_tts_activation_probe_second",
            pcm_capture_sha256_b64=_sha(8),
        )
    )
    await store.upsert_openai_speech_pair(original_stt, original_tts)
    with migrated_sqlcipher_engine.engine.begin() as connection:
        connection.exec_driver_sql(
            "CREATE TRIGGER fail_cloud_activation_tts_update "
            "BEFORE UPDATE ON runtime_settings WHEN NEW.key = "
            "'provider.openai.cloud_tts.activation.current' "
            "BEGIN SELECT RAISE(ABORT, 'private tts sql failure'); END"
        )

    await _assert_fails_closed(
        lambda: store.upsert_openai_speech_pair(replacement_stt, replacement_tts)
    )

    assert _row(migrated_sqlcipher_engine.engine, STT_KEY) == (
        original_stt.decode("utf-8"),
        1,
        utc_storage(NOW),
    )
    assert _row(migrated_sqlcipher_engine.engine, TTS_KEY) == (
        original_tts.decode("utf-8"),
        1,
        utc_storage(NOW),
    )


@pytest.mark.asyncio
async def test_sql_openai_speech_activation_gateway_persists_typed_governance_receipt(
    migrated_sqlcipher_engine: EngineFixture,
) -> None:
    gateway_type = speech_commissioning.SqlOpenAISpeechActivationCommissioningGateway
    response_type = speech_commissioning.OpenAISpeechActivationProviderResponse
    policy = speech_commissioning.OpenAISpeechActivationPolicySnapshot(
        provider="openai",
        endpoint="https://api.openai.com/v1",
        region="global",
        review_version=7,
        project_id_commitment_sha256="a" * 64,
        provider_review_canonical_sha256="b" * 64,
        provider_review_source_sha256="c" * 64,
        provider_review_expires_at=NOW + timedelta(days=1),
        hard_limit_settings_commitment_sha256="d" * 64,
        hard_limit_dashboard_evidence_sha256="e" * 64,
        hard_limit_threshold_micros_usd=100_000_000,
        hard_limit_currency="USD",
        hard_limit_interval="provider_month",
        hard_limit_enforcement_status="enforcing",
        runtime_credential_kind="project_service_account",
        runtime_admin_key_present=False,
        stt_model="gpt-transcribe",
        tts_model="tts-1",
    )
    gateway = gateway_type(
        AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine),
        policy_guard=_AlwaysCurrentPolicyGuard(policy),
        clock=FixedClock(),
    )

    async def invoke() -> speech_commissioning.OpenAISpeechActivationProviderResponse:
        return response_type(
            provider_request_id="req_tts_governed",
            response_body=b"\x01\x00" * 12,
            reported_usage_units=None,
        )

    capture = await gateway.run_probe(
        policy=policy,
        purpose="cloud_tts",
        model="tts-1",
        request_capture=b"governed request",
        input_bytes=len(b"governed request"),
        input_units=23,
        usage_ceiling_units=23,
        invoke=invoke,
    )

    assert capture.governance_receipt.provider_usage_receipt_id.int != 0
    assert capture.governance_receipt.budget_reservation_id.int != 0
    async with AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)() as uow:
        rows = await uow.run_sync(
            lambda tx: [
                row[0]
                for row in tx.exec_driver_sql(
                    "SELECT value_json FROM runtime_settings "
                    "WHERE key LIKE 'provider.openai.speech_activation.%'"
                ).fetchall()
            ]
        )
        await uow.rollback()
    assert len(rows) == 2


@pytest.mark.asyncio
async def test_sql_openai_speech_activation_gateway_settles_cancelled_probe_uncertain(
    migrated_sqlcipher_engine: EngineFixture,
) -> None:
    policy = _openai_speech_policy()
    gateway = speech_commissioning.SqlOpenAISpeechActivationCommissioningGateway(
        AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine),
        policy_guard=_AlwaysCurrentPolicyGuard(policy),
        clock=FixedClock(),
    )

    async def invoke() -> speech_commissioning.OpenAISpeechActivationProviderResponse:
        raise asyncio.CancelledError("owner cancelled activation")

    with pytest.raises(asyncio.CancelledError):
        await _run_tts_probe(gateway, policy, invoke)

    rows = await _speech_activation_rows(migrated_sqlcipher_engine.engine)
    authority_rows = [row for row in rows if ".authority." in row[0]]
    usage_rows = [row for row in rows if ".usage." in row[0]]
    assert len(authority_rows) == 1
    assert authority_rows[0][1]["state"] == "cancelled_uncertain"
    assert "provider_usage_receipt_id" not in authority_rows[0][1]
    assert usage_rows == []


@pytest.mark.asyncio
async def test_sql_openai_speech_activation_gateway_preserves_cancellation_on_cleanup_failure(
    migrated_sqlcipher_engine: EngineFixture,
) -> None:
    with migrated_sqlcipher_engine.engine.begin() as connection:
        connection.exec_driver_sql(
            "CREATE TRIGGER fail_speech_activation_cancel_settlement "
            "BEFORE UPDATE ON runtime_settings WHEN OLD.key LIKE "
            "'provider.openai.speech_activation.authority.%' "
            "BEGIN SELECT RAISE(ABORT, 'cancel settle failure'); END"
        )
    policy = _openai_speech_policy()
    gateway = speech_commissioning.SqlOpenAISpeechActivationCommissioningGateway(
        AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine),
        policy_guard=_AlwaysCurrentPolicyGuard(policy),
        clock=FixedClock(),
    )

    async def invoke() -> speech_commissioning.OpenAISpeechActivationProviderResponse:
        raise asyncio.CancelledError("owner cancelled activation")

    with pytest.raises(asyncio.CancelledError) as caught:
        await _run_tts_probe(gateway, policy, invoke)

    assert any("settlement failed" in note for note in getattr(caught.value, "__notes__", ()))
    rows = await _speech_activation_rows(migrated_sqlcipher_engine.engine)
    authority_rows = [row for row in rows if ".authority." in row[0]]
    usage_rows = [row for row in rows if ".usage." in row[0]]
    assert len(authority_rows) == 1
    assert authority_rows[0][1]["state"] == "authorized"
    assert usage_rows == []


@pytest.mark.asyncio
async def test_sql_openai_speech_activation_gateway_fences_success_from_tampered_authority(
    migrated_sqlcipher_engine: EngineFixture,
) -> None:
    policy = _openai_speech_policy()
    gateway = speech_commissioning.SqlOpenAISpeechActivationCommissioningGateway(
        AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine),
        policy_guard=_AlwaysCurrentPolicyGuard(policy),
        clock=FixedClock(),
    )

    async def invoke() -> speech_commissioning.OpenAISpeechActivationProviderResponse:
        await _mutate_speech_authority(
            migrated_sqlcipher_engine.engine,
            lambda record: record | {"state": "tampered-by-test"},
        )
        return speech_commissioning.OpenAISpeechActivationProviderResponse(
            provider_request_id="req_tts_tampered",
            response_body=b"\x01\x00" * 12,
            reported_usage_units=None,
        )

    with pytest.raises(PermissionError):
        await _run_tts_probe(gateway, policy, invoke)

    rows = await _speech_activation_rows(migrated_sqlcipher_engine.engine)
    authority_rows = [row for row in rows if ".authority." in row[0]]
    usage_rows = [row for row in rows if ".usage." in row[0]]
    assert len(authority_rows) == 1
    assert authority_rows[0][1]["state"] == "tampered-by-test"
    assert usage_rows == []


@pytest.mark.asyncio
async def test_sql_openai_speech_activation_gateway_fences_failure_from_concurrent_settlement(
    migrated_sqlcipher_engine: EngineFixture,
) -> None:
    policy = _openai_speech_policy()
    gateway = speech_commissioning.SqlOpenAISpeechActivationCommissioningGateway(
        AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine),
        policy_guard=_AlwaysCurrentPolicyGuard(policy),
        clock=FixedClock(),
    )

    async def invoke() -> speech_commissioning.OpenAISpeechActivationProviderResponse:
        await _mutate_speech_authority(
            migrated_sqlcipher_engine.engine,
            lambda record: record | {"settled_at": utc_storage(NOW), "state": "failed_uncertain"},
        )
        raise RuntimeError("provider failed")

    with pytest.raises(RuntimeError) as caught:
        await _run_tts_probe(gateway, policy, invoke)

    assert any("settlement failed" in note for note in getattr(caught.value, "__notes__", ()))
    rows = await _speech_activation_rows(migrated_sqlcipher_engine.engine)
    authority_rows = [row for row in rows if ".authority." in row[0]]
    usage_rows = [row for row in rows if ".usage." in row[0]]
    assert len(authority_rows) == 1
    assert authority_rows[0][1]["state"] == "failed_uncertain"
    assert usage_rows == []


def _openai_speech_policy() -> speech_commissioning.OpenAISpeechActivationPolicySnapshot:
    return speech_commissioning.OpenAISpeechActivationPolicySnapshot(
        provider="openai",
        endpoint="https://api.openai.com/v1",
        region="global",
        review_version=7,
        project_id_commitment_sha256="a" * 64,
        provider_review_canonical_sha256="b" * 64,
        provider_review_source_sha256="c" * 64,
        provider_review_expires_at=NOW + timedelta(days=1),
        hard_limit_settings_commitment_sha256="d" * 64,
        hard_limit_dashboard_evidence_sha256="e" * 64,
        hard_limit_threshold_micros_usd=100_000_000,
        hard_limit_currency="USD",
        hard_limit_interval="provider_month",
        hard_limit_enforcement_status="enforcing",
        runtime_credential_kind="project_service_account",
        runtime_admin_key_present=False,
        stt_model="gpt-transcribe",
        tts_model="tts-1",
    )


async def _run_tts_probe(
    gateway: speech_commissioning.SqlOpenAISpeechActivationCommissioningGateway,
    policy: speech_commissioning.OpenAISpeechActivationPolicySnapshot,
    invoke: Callable[[], Awaitable[speech_commissioning.OpenAISpeechActivationProviderResponse]],
) -> speech_commissioning.OpenAIProviderProbeCapture:
    return await gateway.run_probe(
        policy=policy,
        purpose="cloud_tts",
        model="tts-1",
        request_capture=b"governed request",
        input_bytes=len(b"governed request"),
        input_units=23,
        usage_ceiling_units=23,
        invoke=invoke,
    )


async def _speech_activation_rows(
    engine: Engine,
) -> list[tuple[str, dict[str, Any], int]]:
    async with AsyncUnitOfWorkFactory(engine)() as uow:
        rows = await uow.run_sync(
            lambda tx: [
                (str(row[0]), cast(dict[str, Any], json.loads(str(row[1]))), int(row[2]))
                for row in tx.exec_driver_sql(
                    "SELECT key,value_json,version FROM runtime_settings "
                    "WHERE key LIKE 'provider.openai.speech_activation.%' ORDER BY key"
                ).fetchall()
            ]
        )
        await uow.rollback()
    return rows


async def _mutate_speech_authority(
    engine: Engine,
    mutator: Callable[[dict[str, Any]], dict[str, Any]],
) -> None:
    async with AsyncUnitOfWorkFactory(engine)() as uow:
        await uow.run_sync(lambda tx: _mutate_speech_authority_sync(tx, mutator))
        await uow.commit()


def _mutate_speech_authority_sync(
    transaction: Any,
    mutator: Callable[[dict[str, Any]], dict[str, Any]],
) -> None:
    row = transaction.exec_driver_sql(
        "SELECT key,value_json FROM runtime_settings "
        "WHERE key LIKE 'provider.openai.speech_activation.authority.%'"
    ).fetchone()
    if row is None:
        raise AssertionError("missing authority row")
    key = str(row[0])
    current = cast(dict[str, Any], json.loads(str(row[1])))
    updated = mutator(current)
    changed = transaction.exec_driver_sql(
        "UPDATE runtime_settings SET value_json=?,version=version+1,updated_at=? WHERE key=?",
        (canonical_mapping_bytes(updated).decode("utf-8"), utc_storage(NOW), key),
    )
    if changed.rowcount != 1:
        raise AssertionError("authority mutation failed")


class _AlwaysCurrentPolicyGuard:
    def __init__(self, policy: speech_commissioning.OpenAISpeechActivationPolicySnapshot) -> None:
        self._policy = policy

    async def require_current(
        self,
    ) -> speech_commissioning.OpenAISpeechActivationPolicySnapshot:
        return self._policy
