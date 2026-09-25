from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Literal, Protocol

from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.services.providers.tts_activation import (
    ProductionCloudSttActivationEvidenceVerifier,
    ProductionCloudTtsActivationEvidenceVerifier,
    encode_cloud_stt_activation_evidence,
    encode_cloud_tts_activation_evidence,
    parse_cloud_stt_activation_evidence,
    parse_cloud_tts_activation_evidence,
)
from tuntun_core.services.storage_time import utc_storage
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol

_STT_KEY = "provider.openai.cloud_stt.activation.current"
_TTS_KEY = "provider.openai.cloud_tts.activation.current"
_ERROR = "cloud_activation_evidence_unavailable"
_MAX_EVIDENCE_BYTES = 8_192


class CloudActivationEvidenceMissing(PermissionError):
    """The current speech activation pair has not been fully commissioned."""


class _Clock(Protocol):
    def now(self) -> datetime: ...


class SqlCloudActivationEvidenceStore:
    """SQLCipher-backed source/store for current OpenAI cloud activation evidence."""

    __slots__ = ("_clock", "_max_age_seconds", "_stt_verifier", "_tts_verifier", "_uow_factory")

    def __init__(
        self,
        uow_factory: AsyncUnitOfWorkFactory,
        *,
        stt_verifier: ProductionCloudSttActivationEvidenceVerifier,
        tts_verifier: ProductionCloudTtsActivationEvidenceVerifier,
        clock: _Clock,
        max_age_seconds: int = 86_400,
    ) -> None:
        if type(uow_factory) is not AsyncUnitOfWorkFactory:
            raise TypeError("cloud activation evidence uow factory required")
        if type(stt_verifier) is not ProductionCloudSttActivationEvidenceVerifier:
            raise TypeError("production cloud stt activation verifier required")
        if type(tts_verifier) is not ProductionCloudTtsActivationEvidenceVerifier:
            raise TypeError("production cloud tts activation verifier required")
        if not callable(getattr(clock, "now", None)):
            raise TypeError("cloud activation evidence clock required")
        if type(max_age_seconds) is not int or not 1 <= max_age_seconds <= 86_400:
            raise ValueError(_ERROR)
        self._uow_factory = uow_factory
        self._stt_verifier = stt_verifier
        self._tts_verifier = tts_verifier
        self._clock = clock
        self._max_age_seconds = max_age_seconds

    async def read_current(self, key: str) -> bytes:
        try:
            kind = _require_key(key)
            async with self._uow_factory() as uow:
                now = _trusted_now(self._clock)
                value = await uow.run_sync(lambda tx: _select_current(tx, key))
                await uow.rollback()
            if value is None:
                raise PermissionError(_ERROR)
            return self._verified_canonical_bytes(kind, value, now=now)
        except Exception:
            raise PermissionError(_ERROR) from None

    async def read_current_openai_speech_pair(self) -> tuple[bytes, bytes]:
        try:
            async with self._uow_factory() as uow:
                now = _trusted_now(self._clock)
                values = await uow.run_sync(
                    lambda transaction: self.read_current_openai_speech_pair_in_uow(
                        transaction,
                        observed_at=now,
                    )
                )
                await uow.rollback()
            return values
        except Exception:
            raise PermissionError(_ERROR) from None

    def read_current_openai_speech_pair_in_uow(
        self,
        transaction: UnitOfWorkProtocol,
        *,
        observed_at: datetime,
    ) -> tuple[bytes, bytes]:
        """Read one verified pair without acquiring or completing a transaction."""

        try:
            now = _trusted_observed_at(observed_at)
            raw_values = _select_bounded_openai_speech_rows(transaction)
            verified: dict[Literal["stt", "tts"], bytes] = {}
            for kind, value in raw_values:
                verified[kind] = self._verified_canonical_bytes(kind, value, now=now)
            if len(verified) != 2:
                raise CloudActivationEvidenceMissing("cloud_activation_evidence_missing")
            return (verified["stt"], verified["tts"])
        except CloudActivationEvidenceMissing:
            raise CloudActivationEvidenceMissing("cloud_activation_evidence_missing") from None
        except Exception:
            raise PermissionError(_ERROR) from None

    async def upsert_current(self, key: str, evidence: object) -> None:
        try:
            kind = _require_key(key)
            async with self._uow_factory() as uow:
                now = _trusted_now(self._clock)
                canonical = self._verified_canonical_bytes(kind, evidence, now=now)
                updated_at = utc_storage(now)
                value = canonical.decode("utf-8", errors="strict")
                changed = await uow.run_sync(
                    lambda tx: _upsert_current(tx, key=key, value=value, updated_at=updated_at)
                )
                if changed is not True:
                    raise PermissionError(_ERROR)
                await uow.commit()
        except Exception:
            raise PermissionError(_ERROR) from None

    async def upsert_openai_speech_pair(self, stt_evidence: object, tts_evidence: object) -> None:
        try:
            async with self._uow_factory() as uow:
                now = _trusted_now(self._clock)
                stt = self._verified_canonical_bytes("stt", stt_evidence, now=now)
                tts = self._verified_canonical_bytes("tts", tts_evidence, now=now)
                updated_at = utc_storage(now)
                changed = await uow.run_sync(
                    lambda tx: _upsert_openai_speech_pair(
                        tx,
                        stt_value=stt.decode("utf-8", errors="strict"),
                        tts_value=tts.decode("utf-8", errors="strict"),
                        updated_at=updated_at,
                    )
                )
                if changed is not True:
                    raise PermissionError(_ERROR)
                await uow.commit()
        except Exception:
            raise PermissionError(_ERROR) from None

    def _verified_canonical_bytes(
        self,
        kind: Literal["stt", "tts"],
        evidence: object,
        *,
        now: datetime,
    ) -> bytes:
        try:
            data = _bounded_evidence_bytes(evidence)
            if kind == "stt":
                stt = parse_cloud_stt_activation_evidence(data)
                self._stt_verifier.require_current_evidence(
                    stt,
                    now=now,
                    max_age_seconds=self._max_age_seconds,
                )
                canonical = encode_cloud_stt_activation_evidence(stt)
            else:
                tts = parse_cloud_tts_activation_evidence(data)
                self._tts_verifier.require_bound_receipt(
                    tts,
                    now=now,
                    max_age_seconds=self._max_age_seconds,
                )
                canonical = encode_cloud_tts_activation_evidence(tts)
            if canonical != data:
                raise PermissionError(_ERROR)
            return canonical
        except Exception:
            raise PermissionError(_ERROR) from None

    def __repr__(self) -> str:
        return "SqlCloudActivationEvidenceStore()"


def _require_key(key: str) -> Literal["stt", "tts"]:
    if type(key) is not str:
        raise PermissionError(_ERROR)
    if key == _STT_KEY:
        return "stt"
    if key == _TTS_KEY:
        return "tts"
    raise PermissionError(_ERROR)


def _bounded_evidence_bytes(value: object) -> bytes:
    if type(value) is bytes:
        data = value
    elif type(value) is str:
        data = value.encode("utf-8", errors="strict")
    else:
        raise PermissionError(_ERROR)
    if not 1 <= len(data) <= _MAX_EVIDENCE_BYTES:
        raise PermissionError(_ERROR)
    return data


def _select_current(transaction: UnitOfWorkProtocol, key: str) -> str | None:
    row = transaction.exec_driver_sql(
        "SELECT value_json FROM runtime_settings "
        "WHERE key = ? AND length(CAST(value_json AS BLOB)) BETWEEN 1 AND ?",
        (key, _MAX_EVIDENCE_BYTES),
    ).fetchone()
    if row is None:
        return None
    if type(row[0]) is not str:
        raise PermissionError(_ERROR)
    return row[0]


def _select_bounded_openai_speech_rows(
    transaction: UnitOfWorkProtocol,
) -> tuple[tuple[Literal["stt", "tts"], bytes], ...]:
    rows = transaction.exec_driver_sql(
        "SELECT key,typeof(value_json),length(CAST(value_json AS BLOB)),"
        "substr(CAST(value_json AS BLOB),1,?) FROM runtime_settings WHERE key IN (?,?)",
        (_MAX_EVIDENCE_BYTES + 1, _STT_KEY, _TTS_KEY),
    ).fetchall()
    values: dict[str, bytes] = {}
    for row in rows:
        key_value = row[0]
        storage_type = row[1]
        byte_length = row[2]
        value = row[3]
        if (
            type(key_value) is not str
            or key_value not in (_STT_KEY, _TTS_KEY)
            or key_value in values
            or storage_type != "text"
            or type(byte_length) is not int
            or not 1 <= byte_length <= _MAX_EVIDENCE_BYTES
            or type(value) is not bytes
            or len(value) != byte_length
        ):
            raise PermissionError(_ERROR)
        values[key_value] = value
    result: list[tuple[Literal["stt", "tts"], bytes]] = []
    if _STT_KEY in values:
        result.append(("stt", values[_STT_KEY]))
    if _TTS_KEY in values:
        result.append(("tts", values[_TTS_KEY]))
    return tuple(result)


def _upsert_current(
    transaction: UnitOfWorkProtocol,
    *,
    key: str,
    value: str,
    updated_at: str,
) -> bool:
    result = transaction.exec_driver_sql(
        "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?) "
        "ON CONFLICT(key) DO UPDATE SET value_json=excluded.value_json,"
        "version=runtime_settings.version+1,updated_at=excluded.updated_at",
        (key, value, updated_at),
    )
    return result.rowcount == 1


def _upsert_openai_speech_pair(
    transaction: UnitOfWorkProtocol,
    *,
    stt_value: str,
    tts_value: str,
    updated_at: str,
) -> bool:
    return _upsert_current(
        transaction,
        key=_STT_KEY,
        value=stt_value,
        updated_at=updated_at,
    ) and _upsert_current(
        transaction,
        key=_TTS_KEY,
        value=tts_value,
        updated_at=updated_at,
    )


def _trusted_now(clock: _Clock) -> datetime:
    value = clock.now()
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() is None:
        raise PermissionError(_ERROR)
    return value.astimezone(UTC)


def _trusted_observed_at(value: datetime) -> datetime:
    if type(value) is not datetime or value.utcoffset() != timedelta(0):
        raise PermissionError(_ERROR)
    return value.astimezone(UTC)


__all__ = ["CloudActivationEvidenceMissing", "SqlCloudActivationEvidenceStore"]
