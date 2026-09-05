from __future__ import annotations

import hmac
from dataclasses import dataclass
from datetime import UTC, datetime
from types import TracebackType
from typing import Annotated, Literal, Protocol, Self
from uuid import UUID

from pydantic import AwareDatetime, Field, field_validator, model_validator
from tuntun_contracts.base import (
    Commitment,
    ContractModel,
    ContractParseError,
    canonical_bytes,
    canonical_mapping_bytes,
    parse_contract_json,
    validate_canonical_base64,
)
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.provider import RouteAuthorization, RouteAuthorizationRequest
from tuntun_core.services.search.route_authorization import (
    release_and_delete_proven_unsent_search_routes_in_transaction,
)
from tuntun_core.services.storage_time import utc_storage
from tuntun_core.services.transactions.protocols import (
    AsyncUnitOfWorkProtocol,
    UnitOfWorkProtocol,
)

_ROUTE_RECEIPT_SCHEMA = "tuntun.privacy-route-receipt.v1"
_ROUTE_RECEIPT_PURPOSE = "privacy.route-receipt.v1"
_ROUTE_RECEIPT_MAX_BYTES = 32_768
_LEGACY_RECEIPT_MAX_BYTES = 8_192


class AsyncUnitOfWorkContext(AsyncUnitOfWorkProtocol, Protocol):
    async def __aenter__(self) -> Self: ...

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> bool: ...


class AsyncUnitOfWorkFactory(Protocol):
    def __call__(self) -> AsyncUnitOfWorkContext: ...


class Clock(Protocol):
    def now(self) -> datetime: ...


class PrivacyRouteReceiptVerifier(Protocol):
    async def require_route_in_uow(
        self,
        uow: AsyncUnitOfWorkProtocol,
        request: RouteAuthorizationRequest,
    ) -> PrivacyRouteReceiptV1: ...

    def require_route_in_transaction(
        self,
        transaction: UnitOfWorkProtocol,
        route: RouteAuthorization,
        now: datetime,
    ) -> PrivacyRouteReceiptV1: ...


class PrivacyRouteReceiptConflict(RuntimeError):
    """A route receipt id already belongs to different immutable evidence."""


class PrivacyReceiptBindingV1(ContractModel):
    schema_version: Literal["tuntun.privacy-receipt-binding.v1"]
    receipt_id: UUID
    turn_id: UUID
    active: Literal[True]
    expires_at: AwareDatetime


@dataclass(frozen=True, slots=True)
class PrivacyRouteReceiptDraft:
    receipt_id: UUID
    request_id: UUID
    attempt_id: UUID
    purpose: Literal["cloud_stt", "cloud_reasoning", "cloud_tts"]
    budget_category: Literal["stt", "llm", "tts"]
    household_id: UUID
    subject_id: UUID | None
    session_id: UUID
    turn_id: UUID
    correlation_id: UUID
    identity_mode: str
    identity_confidence_band: str
    language_mode: str
    removed_categories: tuple[str, ...]
    maximum_outbound_sensitivity: str
    provider: str
    model: str
    request_commitment: Commitment
    max_input_bytes: int
    max_input_units: int
    prompt_bundle_sha256: str
    policy_version: str
    model_manifest_sha256: str
    store: bool
    memory_item_count: int
    memory_item_types: tuple[str, ...]
    consent_receipt_ids: tuple[UUID, ...]
    redaction_receipt_id: UUID | None
    budget_reservation_id: UUID | None
    outcome: str
    retention_actions: tuple[str, ...]
    expires_at: datetime

    def __post_init__(self) -> None:
        _require_uuid(self.receipt_id, "privacy route receipt id must be exact UUID")
        _require_uuid(self.request_id, "privacy route request id must be exact UUID")
        _require_uuid(self.attempt_id, "privacy route attempt id must be exact UUID")
        _require_uuid(self.household_id, "privacy route household id must be exact UUID")
        if self.subject_id is not None and type(self.subject_id) is not UUID:
            raise TypeError("privacy route subject id must be exact UUID or None")
        _require_uuid(self.session_id, "privacy route session id must be exact UUID")
        _require_uuid(self.turn_id, "privacy route turn id must be exact UUID")
        _require_uuid(self.correlation_id, "privacy route correlation id must be exact UUID")
        if self.correlation_id != self.request_id:
            raise ValueError("privacy route correlation id must match request id")
        if type(self.request_commitment) is not Commitment:
            raise TypeError("privacy route request commitment must be exact Commitment")
        if type(self.max_input_bytes) is not int or not 1 <= self.max_input_bytes <= 8_388_608:
            raise ValueError("privacy route max input bytes is invalid")
        if type(self.max_input_units) is not int or self.max_input_units < 1:
            raise ValueError("privacy route max input units is invalid")
        if type(self.store) is not bool or self.store:
            raise ValueError("privacy route receipt requires provider store false")
        if type(self.memory_item_count) is not int or self.memory_item_count < 0:
            raise ValueError("privacy route memory item count is invalid")
        _require_string_tuple(self.removed_categories, "privacy route removed categories")
        _require_string_tuple(self.memory_item_types, "privacy route memory item types")
        _require_string_tuple(self.retention_actions, "privacy route retention actions")
        if type(self.consent_receipt_ids) is not tuple or any(
            type(receipt_id) is not UUID for receipt_id in self.consent_receipt_ids
        ):
            raise TypeError("privacy route consent receipt ids must be exact UUID tuple")
        if self.redaction_receipt_id is not None and type(self.redaction_receipt_id) is not UUID:
            raise TypeError("privacy route redaction receipt id must be exact UUID or None")
        if self.budget_reservation_id is not None and type(self.budget_reservation_id) is not UUID:
            raise TypeError("privacy route budget reservation id must be exact UUID or None")
        _trusted_datetime(self.expires_at, "privacy route receipt expiry must be aware UTC")


class PrivacyRouteReceiptV1(ContractModel):
    schema_version: Literal["tuntun.privacy-route-receipt.v1"]
    receipt_id: UUID
    request_id: UUID
    attempt_id: UUID
    purpose: Literal["cloud_stt", "cloud_reasoning", "cloud_tts"]
    budget_category: Literal["stt", "llm", "tts"]
    household_id: UUID
    subject_id: UUID | None
    session_id: UUID
    turn_id: UUID
    correlation_id: UUID
    identity_mode: Annotated[str, Field(min_length=1, max_length=64)]
    identity_confidence_band: Annotated[str, Field(min_length=1, max_length=32)]
    language_mode: Annotated[str, Field(min_length=1, max_length=32)]
    removed_categories: Annotated[
        tuple[Annotated[str, Field(min_length=1, max_length=64)], ...],
        Field(max_length=16),
    ]
    maximum_outbound_sensitivity: Literal[
        "public",
        "household",
        "personal",
        "sensitive",
        "restricted",
    ]
    provider: Literal["openai", "qwen"]
    model: Annotated[str, Field(min_length=1, max_length=128)]
    request_commitment: Commitment
    max_input_bytes: Annotated[int, Field(ge=1, le=8_388_608)]
    max_input_units: Annotated[int, Field(ge=1)]
    prompt_bundle_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    policy_version: Annotated[str, Field(min_length=1, max_length=128)]
    model_manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    store: Literal[False]
    memory_item_count: Annotated[int, Field(ge=0, le=256)]
    memory_item_types: Annotated[
        tuple[Annotated[str, Field(min_length=1, max_length=64)], ...],
        Field(max_length=16),
    ]
    consent_receipt_ids: Annotated[tuple[UUID, ...], Field(max_length=16)]
    redaction_receipt_id: UUID | None
    budget_reservation_id: UUID | None
    outcome: Annotated[str, Field(min_length=1, max_length=64)]
    retention_actions: Annotated[
        tuple[Annotated[str, Field(min_length=1, max_length=64)], ...],
        Field(min_length=1, max_length=16),
    ]
    expires_at: AwareDatetime
    receipt_hmac_key_id: Annotated[str, Field(min_length=8, max_length=128)]
    receipt_hmac_b64: Annotated[str, Field(min_length=44, max_length=44)]

    @field_validator("removed_categories", "memory_item_types", "retention_actions")
    @classmethod
    def unique_text_values(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        if len(set(value)) != len(value):
            raise ValueError("privacy route receipt duplicate tuple value")
        return value

    @field_validator("consent_receipt_ids")
    @classmethod
    def unique_receipt_ids(cls, value: tuple[UUID, ...]) -> tuple[UUID, ...]:
        if len(set(value)) != len(value):
            raise ValueError("privacy route receipt duplicate consent receipt")
        return value

    @field_validator("receipt_hmac_b64")
    @classmethod
    def canonical_route_receipt_hmac(cls, value: str) -> str:
        return validate_canonical_base64(
            value,
            expected_bytes=32,
            label="privacy route receipt HMAC",
        )

    @model_validator(mode="after")
    def exact_privacy_shape(self) -> Self:
        if self.correlation_id != self.request_id:
            raise ValueError("privacy route receipt correlation mismatch")
        if self.memory_item_count == 0 and self.memory_item_types:
            raise ValueError("privacy route receipt memory shape invalid")
        if self.memory_item_count > 0 and not self.memory_item_types:
            raise ValueError("privacy route receipt memory shape invalid")
        return self


class PrivacyRouteReceiptRepository:
    def __init__(
        self,
        uow_factory: AsyncUnitOfWorkFactory,
        *,
        clock: Clock,
        receipt_hmac_root: bytes,
        receipt_hmac_key_id: str,
    ) -> None:
        commit_private(
            receipt_hmac_root,
            receipt_hmac_key_id,
            _ROUTE_RECEIPT_PURPOSE,
            b"{}",
        )
        self._uow_factory = uow_factory
        self._clock = clock
        self._receipt_hmac_root = receipt_hmac_root
        self._receipt_hmac_key_id = receipt_hmac_key_id

    async def record_once(self, draft: PrivacyRouteReceiptDraft) -> PrivacyRouteReceiptV1:
        if type(draft) is not PrivacyRouteReceiptDraft:
            raise TypeError("privacy route receipt draft must be exact")
        now = _trusted_now(self._clock)
        receipt = self._build_receipt(draft)
        receipt_raw = canonical_bytes(receipt).decode("utf-8")
        legacy = PrivacyReceiptBindingV1(
            schema_version="tuntun.privacy-receipt-binding.v1",
            receipt_id=receipt.receipt_id,
            turn_id=receipt.turn_id,
            active=True,
            expires_at=receipt.expires_at,
        )
        legacy_raw = canonical_bytes(legacy).decode("utf-8")

        def store(transaction: UnitOfWorkProtocol) -> tuple[str | None, str | None]:
            existing_raw = _select_text_setting(transaction, _full_key(receipt.receipt_id))
            existing_legacy_raw = _select_text_setting(
                transaction,
                _legacy_key(receipt.receipt_id),
            )
            if existing_raw is not None or existing_legacy_raw is not None:
                return existing_raw, existing_legacy_raw
            _insert_setting_once(
                transaction,
                _full_key(receipt.receipt_id),
                receipt_raw,
                now,
            )
            _insert_setting_once(
                transaction,
                _legacy_key(receipt.receipt_id),
                legacy_raw,
                now,
            )
            return (
                _select_text_setting(transaction, _full_key(receipt.receipt_id)),
                _select_text_setting(transaction, _legacy_key(receipt.receipt_id)),
            )

        async with self._uow_factory() as uow:
            persisted_raw, persisted_legacy_raw = await uow.run_sync(store)
            try:
                self._require_exact_persisted(
                    receipt,
                    receipt_raw,
                    legacy_raw,
                    persisted_raw,
                    persisted_legacy_raw,
                )
            except PrivacyRouteReceiptConflict:
                await uow.rollback()
                raise
            await uow.commit()
        return receipt

    async def load(self, receipt_id: UUID) -> PrivacyRouteReceiptV1 | None:
        _require_uuid(receipt_id, "privacy route receipt id must be exact UUID")

        def load_row(transaction: UnitOfWorkProtocol) -> str | None:
            return _select_text_setting(transaction, _full_key(receipt_id))

        async with self._uow_factory() as uow:
            raw = await uow.run_sync(load_row)
            await uow.rollback()
        if raw is None:
            return None
        return self._parse_full_receipt(raw)

    async def require_active_in_uow(
        self,
        uow: AsyncUnitOfWorkProtocol,
        receipt_id: UUID,
        turn_id: UUID,
    ) -> PrivacyRouteReceiptV1:
        _require_uuid(receipt_id, "privacy route receipt id must be exact UUID")
        _require_uuid(turn_id, "privacy route turn id must be exact UUID")
        now = _trusted_now(self._clock)
        raw, legacy_raw = await uow.run_sync(
            lambda transaction: self._select_active_raw_in_transaction(transaction, receipt_id)
        )
        return self._parse_active_receipt(raw, legacy_raw, receipt_id, turn_id, now)

    async def require_route_in_uow(
        self,
        uow: AsyncUnitOfWorkProtocol,
        request: RouteAuthorizationRequest,
    ) -> PrivacyRouteReceiptV1:
        if type(request) is not RouteAuthorizationRequest:
            raise TypeError("route authorization request must be exact")
        receipt = await self.require_active_in_uow(
            uow,
            request.privacy_receipt_id,
            request.turn_id,
        )
        _require_route_binding(receipt, request)
        return receipt

    def require_route_in_transaction(
        self,
        transaction: UnitOfWorkProtocol,
        route: RouteAuthorization,
        now: datetime,
    ) -> PrivacyRouteReceiptV1:
        if type(route) is not RouteAuthorization:
            raise TypeError("route authorization must be exact")
        receipt = self._require_active_in_transaction(
            transaction,
            route.privacy_receipt_id,
            route.turn_id,
            _trusted_datetime(now, "privacy route receipt validation time must be aware UTC"),
        )
        _require_route_binding(receipt, route)
        return receipt

    def _require_active_in_transaction(
        self,
        transaction: UnitOfWorkProtocol,
        receipt_id: UUID,
        turn_id: UUID,
        now: datetime,
    ) -> PrivacyRouteReceiptV1:
        raw, legacy_raw = self._select_active_raw_in_transaction(transaction, receipt_id)
        return self._parse_active_receipt(raw, legacy_raw, receipt_id, turn_id, now)

    def _select_active_raw_in_transaction(
        self,
        transaction: UnitOfWorkProtocol,
        receipt_id: UUID,
    ) -> tuple[str, str]:
        raw = _select_text_setting(transaction, _full_key(receipt_id))
        if raw is None:
            raise PermissionError("privacy_route_receipt_binding")
        legacy_raw = _select_text_setting(transaction, _legacy_key(receipt_id))
        if legacy_raw is None:
            raise PermissionError("privacy_route_receipt_inactive")
        return raw, legacy_raw

    def _parse_active_receipt(
        self,
        raw: str,
        legacy_raw: str,
        receipt_id: UUID,
        turn_id: UUID,
        now: datetime,
    ) -> PrivacyRouteReceiptV1:
        receipt = self._parse_full_receipt(raw)
        if receipt.receipt_id != receipt_id or receipt.turn_id != turn_id:
            raise PermissionError("privacy_route_receipt_binding")
        legacy = _parse_legacy_receipt(legacy_raw)
        if (
            legacy.receipt_id != receipt_id
            or legacy.turn_id != turn_id
            or legacy.expires_at != receipt.expires_at
        ):
            raise PermissionError("privacy_route_receipt_binding")
        if now >= receipt.expires_at.astimezone(UTC):
            raise PermissionError("privacy_route_receipt_inactive")
        return receipt

    async def revoke_turn(self, turn_id: UUID) -> tuple[UUID, ...]:
        _require_uuid(turn_id, "privacy route turn id must be exact UUID")
        now = _trusted_now(self._clock)

        def revoke(transaction: UnitOfWorkProtocol) -> tuple[UUID, ...]:
            rows = transaction.exec_driver_sql(
                "SELECT key,value_json FROM runtime_settings "
                "WHERE key LIKE 'privacy.receipt.%' ORDER BY key"
            ).fetchall()
            revoked: list[UUID] = []
            for key, raw in rows:
                if type(key) is not str or type(raw) is not str:
                    raise PermissionError("privacy_route_receipt_binding")
                legacy = _parse_legacy_receipt(raw)
                if legacy.turn_id != turn_id:
                    continue
                full_raw = _select_text_setting(transaction, _full_key(legacy.receipt_id))
                if full_raw is None:
                    raise PermissionError("privacy_route_receipt_binding")
                receipt = self._parse_full_receipt(full_raw)
                if (
                    receipt.receipt_id != legacy.receipt_id
                    or receipt.turn_id != turn_id
                    or receipt.expires_at != legacy.expires_at
                ):
                    raise PermissionError("privacy_route_receipt_binding")
                result = transaction.exec_driver_sql(
                    "DELETE FROM runtime_settings WHERE key=?",
                    (key,),
                )
                if result.rowcount != 1:
                    raise PermissionError("privacy_route_receipt_binding")
                revoked.append(legacy.receipt_id)
            release_and_delete_proven_unsent_search_routes_in_transaction(
                transaction,
                turn_id=turn_id,
                now=now,
            )
            return tuple(revoked)

        async with self._uow_factory() as uow:
            revoked = await uow.run_sync(revoke)
            await uow.commit()
            return revoked
        raise AssertionError("unreachable privacy route receipt revocation path")

    def _build_receipt(self, draft: PrivacyRouteReceiptDraft) -> PrivacyRouteReceiptV1:
        unsigned = _receipt_mapping(
            draft,
            receipt_hmac_key_id=self._receipt_hmac_key_id,
        )
        signature = commit_private(
            self._receipt_hmac_root,
            self._receipt_hmac_key_id,
            _ROUTE_RECEIPT_PURPOSE,
            canonical_mapping_bytes(unsigned),
        )
        return PrivacyRouteReceiptV1.model_validate(
            {**unsigned, "receipt_hmac_b64": signature.value_b64},
            strict=True,
        )

    def _parse_full_receipt(self, raw: object) -> PrivacyRouteReceiptV1:
        if type(raw) is not str:
            raise PermissionError("privacy_route_receipt_binding")
        try:
            receipt = parse_contract_json(
                PrivacyRouteReceiptV1,
                raw.encode("utf-8"),
                max_bytes=_ROUTE_RECEIPT_MAX_BYTES,
                require_canonical=True,
            )
        except (ContractParseError, UnicodeError, ValueError):
            raise PermissionError("privacy_route_receipt_binding") from None
        unsigned = receipt.model_dump(mode="python", exclude={"receipt_hmac_b64"})
        expected = commit_private(
            self._receipt_hmac_root,
            self._receipt_hmac_key_id,
            _ROUTE_RECEIPT_PURPOSE,
            canonical_mapping_bytes(unsigned),
        )
        if receipt.receipt_hmac_key_id != self._receipt_hmac_key_id or not hmac.compare_digest(
            receipt.receipt_hmac_b64,
            expected.value_b64,
        ):
            raise PermissionError("privacy_route_receipt_binding")
        return receipt

    def _require_exact_persisted(
        self,
        receipt: PrivacyRouteReceiptV1,
        receipt_raw: str,
        legacy_raw: str,
        persisted_raw: str | None,
        persisted_legacy_raw: str | None,
    ) -> None:
        if persisted_raw is None or persisted_legacy_raw is None:
            raise PrivacyRouteReceiptConflict("privacy_route_receipt_collision")
        try:
            persisted = self._parse_full_receipt(persisted_raw)
            persisted_legacy = _parse_legacy_receipt(persisted_legacy_raw)
        except PermissionError:
            raise PrivacyRouteReceiptConflict("privacy_route_receipt_collision") from None
        if (
            persisted != receipt
            or not hmac.compare_digest(persisted_raw, receipt_raw)
            or not hmac.compare_digest(persisted_legacy_raw, legacy_raw)
            or persisted_legacy.receipt_id != receipt.receipt_id
            or persisted_legacy.turn_id != receipt.turn_id
            or persisted_legacy.expires_at != receipt.expires_at
        ):
            raise PrivacyRouteReceiptConflict("privacy_route_receipt_collision")


def _require_route_binding(
    receipt: PrivacyRouteReceiptV1,
    route: RouteAuthorization | RouteAuthorizationRequest,
) -> None:
    if (
        receipt.receipt_id != route.privacy_receipt_id
        or receipt.request_id != route.request_id
        or receipt.attempt_id != route.attempt_id
        or receipt.purpose != route.purpose
        or receipt.budget_category != _budget_category(route.purpose)
        or receipt.household_id != route.household_id
        or receipt.subject_id != route.subject_id
        or receipt.session_id != route.session_id
        or receipt.turn_id != route.turn_id
        or receipt.provider != route.provider
        or receipt.model != route.model
        or receipt.request_commitment
        != (
            route.sanitized_input_commitment
            if route.sanitized_input_commitment is not None
            else route.request_commitment
        )
        or receipt.max_input_bytes != route.max_input_bytes
        or receipt.max_input_units != route.max_input_units
        or receipt.consent_receipt_ids != route.consent_receipt_ids
        or receipt.budget_reservation_id != route.budget_reservation_id
        or receipt.maximum_outbound_sensitivity != route.maximum_sensitivity.value
    ):
        raise PermissionError("privacy_route_receipt_binding")


def _budget_category(purpose: str) -> Literal["stt", "llm", "tts"]:
    if purpose == "cloud_stt":
        return "stt"
    if purpose == "cloud_reasoning":
        return "llm"
    if purpose == "cloud_tts":
        return "tts"
    raise ValueError("privacy route receipt purpose is invalid")


def _receipt_mapping(
    draft: PrivacyRouteReceiptDraft,
    *,
    receipt_hmac_key_id: str,
) -> dict[str, object]:
    return {
        "schema_version": _ROUTE_RECEIPT_SCHEMA,
        "receipt_id": draft.receipt_id,
        "request_id": draft.request_id,
        "attempt_id": draft.attempt_id,
        "purpose": draft.purpose,
        "budget_category": draft.budget_category,
        "household_id": draft.household_id,
        "subject_id": draft.subject_id,
        "session_id": draft.session_id,
        "turn_id": draft.turn_id,
        "correlation_id": draft.correlation_id,
        "identity_mode": draft.identity_mode,
        "identity_confidence_band": draft.identity_confidence_band,
        "language_mode": draft.language_mode,
        "removed_categories": draft.removed_categories,
        "maximum_outbound_sensitivity": draft.maximum_outbound_sensitivity,
        "provider": draft.provider,
        "model": draft.model,
        "request_commitment": draft.request_commitment.model_dump(mode="python"),
        "max_input_bytes": draft.max_input_bytes,
        "max_input_units": draft.max_input_units,
        "prompt_bundle_sha256": draft.prompt_bundle_sha256,
        "policy_version": draft.policy_version,
        "model_manifest_sha256": draft.model_manifest_sha256,
        "store": draft.store,
        "memory_item_count": draft.memory_item_count,
        "memory_item_types": draft.memory_item_types,
        "consent_receipt_ids": draft.consent_receipt_ids,
        "redaction_receipt_id": draft.redaction_receipt_id,
        "budget_reservation_id": draft.budget_reservation_id,
        "outcome": draft.outcome,
        "retention_actions": draft.retention_actions,
        "expires_at": draft.expires_at,
        "receipt_hmac_key_id": receipt_hmac_key_id,
    }


def _parse_legacy_receipt(raw: object) -> PrivacyReceiptBindingV1:
    if type(raw) is not str:
        raise PermissionError("privacy_route_receipt_binding")
    try:
        receipt = parse_contract_json(
            PrivacyReceiptBindingV1,
            raw.encode("utf-8"),
            max_bytes=_LEGACY_RECEIPT_MAX_BYTES,
            require_canonical=True,
        )
    except (ContractParseError, UnicodeError, ValueError):
        raise PermissionError("privacy_route_receipt_binding") from None
    return receipt


def _select_text_setting(transaction: UnitOfWorkProtocol, key: str) -> str | None:
    row = transaction.exec_driver_sql(
        "SELECT value_json FROM runtime_settings WHERE key=?",
        (key,),
    ).fetchone()
    if row is None:
        return None
    value = row[0]
    if type(value) is not str:
        raise PermissionError("privacy_route_receipt_binding")
    return value


def _insert_setting_once(
    transaction: UnitOfWorkProtocol,
    key: str,
    value_json: str,
    now: datetime,
) -> None:
    transaction.exec_driver_sql(
        "INSERT OR IGNORE INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
        (key, value_json, utc_storage(now)),
    )


def _full_key(receipt_id: UUID) -> str:
    return f"privacy.route_receipt.{receipt_id}"


def _legacy_key(receipt_id: UUID) -> str:
    return f"privacy.receipt.{receipt_id}"


def _trusted_now(clock: Clock) -> datetime:
    value = clock.now()
    return _trusted_datetime(value, "privacy route receipt clock must return aware UTC")


def _trusted_datetime(value: datetime, reason: str) -> datetime:
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() is None:
        raise TypeError(reason)
    return value.astimezone(UTC)


def _require_uuid(value: object, reason: str) -> None:
    if type(value) is not UUID:
        raise TypeError(reason)


def _require_string_tuple(value: object, label: str) -> None:
    if type(value) is not tuple or any(type(item) is not str or not item for item in value):
        raise TypeError(f"{label} must be a non-empty string tuple")
