from __future__ import annotations

import hmac
import json
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from functools import partial
from types import TracebackType
from typing import Annotated, Literal, Protocol, Self
from uuid import UUID, uuid4

from pydantic import AwareDatetime, Field, model_validator
from tuntun_contracts.base import (
    Commitment,
    ContractModel,
    ContractParseError,
    canonical_bytes,
    canonical_mapping_bytes,
    parse_contract_json,
)
from tuntun_contracts.budget import LlmUsageUnits, SttUsageUnits, TtsUsageUnits
from tuntun_contracts.provider import (
    RouteAuthorization,
    RouteAuthorizationRequest,
    RouteConsumption,
)
from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
from tuntun_core.services.privacy.route_receipts import PrivacyRouteReceiptVerifier
from tuntun_core.services.transactions.protocols import (
    AsyncUnitOfWorkProtocol,
    UnitOfWorkProtocol,
)

from .privacy_admission import (
    RoutePrivacyBindingV1,
    RoutePrivacyPermit,
    capture_privacy_permit,
    require_privacy_binding,
)
from .review import ProviderReviewStore, RuntimeProviderIdentityReader
from .route_verifier import authorization_from_request, verify_route_consumption

_ROUTE_TTL = timedelta(seconds=30)
_ROUTE_ENVELOPE_MAX_BYTES = 131_072
_REVOCATION_SCAN_BATCH_SIZE = 128
_ISSUE_OPERATION = "provider.route.authorize"
_CONSUME_OPERATION = "provider.route.consume"


class QwenRouteActivationBindingV1(ContractModel):
    schema_version: Literal["tuntun.qwen-route-activation.v1"]
    owner_activation_commitment: Commitment
    evaluation_report_commitment: Commitment
    endpoint_authority_commitment: Commitment
    pricing_schedule_commitment: Commitment
    workspace_probe_receipt_id: UUID
    workspace_probe_generation: Annotated[int, Field(ge=1)]
    workspace_probe_commitment: Commitment
    workspace_probe_expires_at: AwareDatetime
    owner_passkey_receipt_id: UUID
    workspace_id: Annotated[
        str,
        Field(
            min_length=1,
            max_length=63,
            pattern=r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$",
        ),
    ]
    region: Literal["ap-southeast-1"]
    base_url: Annotated[str, Field(min_length=1, max_length=256)]
    resolved_model_snapshot: Literal["qwen3.7-plus-2026-05-26"]
    endpoint_review_version: Annotated[int, Field(ge=1)]
    endpoint_source_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    terms_review_version: Annotated[int, Field(ge=1)]
    terms_reviewed_at: AwareDatetime
    evaluation_prompt_version: Annotated[str, Field(min_length=1, max_length=128)]
    evaluation_prompt_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    pricing_version: Annotated[str, Field(min_length=1, max_length=128)]
    price_source_url: Literal["https://www.alibabacloud.com/help/en/model-studio/model-pricing"]
    price_source_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    fx_version: Annotated[str, Field(min_length=1, max_length=128)]
    fx_micros_sgd_per_usd: Annotated[int, Field(ge=1, le=10_000_000)]
    fx_source: Annotated[str, Field(min_length=1, max_length=256)]
    fx_source_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    fx_record_commitment: Commitment
    terms_source_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    expires_at: AwareDatetime

    @model_validator(mode="after")
    def exact_endpoint_and_expiry(self) -> Self:
        expected_base_url = (
            f"https://{self.workspace_id}.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1"
        )
        if self.base_url != expected_base_url:
            raise ValueError("qwen_route_activation_endpoint_mismatch")
        if self.expires_at > self.workspace_probe_expires_at:
            raise ValueError("qwen_route_activation_expiry_mismatch")
        if not self.terms_reviewed_at < self.expires_at:
            raise ValueError("qwen_route_activation_expiry_mismatch")
        return self


class RouteAuthorizationEnvelopeV1(ContractModel):
    schema_version: Literal["1.0"] = "1.0"
    route: RouteAuthorization
    subject_authority_generation: Annotated[int | None, Field(default=None, ge=1)]
    qwen_activation: QwenRouteActivationBindingV1 | None = None
    privacy_binding: RoutePrivacyBindingV1 | None = None

    @model_validator(mode="after")
    def bindings_match_route(self) -> Self:
        if (self.route.subject_id is None) != (self.subject_authority_generation is None):
            raise ValueError("route_subject_authority_generation_mismatch")
        if (self.route.provider == "qwen") != (self.qwen_activation is not None):
            raise ValueError("route_qwen_activation_binding_mismatch")
        if self.qwen_activation is not None and self.route.model != "qwen3.7-plus":
            raise ValueError("route_qwen_activation_binding_mismatch")
        return self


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


class RoutePrerequisites(Protocol):
    async def require_current_subject_authority(
        self,
        uow: AsyncUnitOfWorkProtocol,
        household_id: UUID,
        subject_id: UUID | None,
        expected_generation: int | None = None,
    ) -> int | None: ...

    async def require_current_consent(
        self,
        uow: AsyncUnitOfWorkProtocol,
        household_id: UUID,
        subject_id: UUID | None,
        session_id: UUID,
        purpose: str,
        receipt_ids: tuple[UUID, ...],
    ) -> None: ...

    async def require_privacy_receipt(
        self,
        uow: AsyncUnitOfWorkProtocol,
        request: RouteAuthorizationRequest,
    ) -> None: ...

    async def require_provider_review(
        self,
        uow: AsyncUnitOfWorkProtocol,
        provider: str,
        model: str,
        purpose: str,
    ) -> None: ...

    async def require_provider_activation(
        self,
        uow: AsyncUnitOfWorkProtocol,
        request: RouteAuthorizationRequest,
        expected: QwenRouteActivationBindingV1 | None = None,
    ) -> QwenRouteActivationBindingV1 | None: ...

    async def require_budget_reservation(
        self,
        uow: AsyncUnitOfWorkProtocol,
        request: RouteAuthorizationRequest,
    ) -> None: ...

    def require_authorizable_in_transaction(
        self,
        transaction: UnitOfWorkProtocol,
        envelope: RouteAuthorizationEnvelopeV1,
        now: datetime,
    ) -> None: ...

    def require_consumable_in_transaction(
        self,
        transaction: UnitOfWorkProtocol,
        envelope: RouteAuthorizationEnvelopeV1,
        consumption: RouteConsumption,
        now: datetime,
    ) -> None: ...


class SubjectAuthorityVerifier(Protocol):
    async def require_current_in_uow(
        self,
        uow: AsyncUnitOfWorkProtocol,
        household_id: UUID,
        subject_id: UUID,
        expected_generation: int | None,
    ) -> int: ...


class ConsentEvidenceVerifier(Protocol):
    async def require_exact_in_uow(
        self,
        uow: AsyncUnitOfWorkProtocol,
        household_id: UUID,
        subject_id: UUID | None,
        session_id: UUID,
        purpose: str,
        receipt_ids: tuple[UUID, ...],
    ) -> None: ...


class ConsentEvidenceReceipt(Protocol):
    receipt_id: UUID


class ConsentEvidenceReader(Protocol):
    async def require(
        self,
        household_id: UUID,
        subject_id: UUID | None,
        session_id: UUID,
        purposes: tuple[str, ...],
        now: datetime,
    ) -> tuple[ConsentEvidenceReceipt, ...]: ...


class ConsentReceiptAttachable(Protocol):
    household_id: UUID
    subject_id: UUID | None
    session_id: UUID
    required_consent_purposes: tuple[str, ...]

    def with_consent_receipt_ids(self, receipt_ids: tuple[UUID, ...]) -> Self: ...


class QwenActivationStore(Protocol):
    def require_current_in_transaction(
        self,
        transaction: UnitOfWorkProtocol,
        *,
        model: str,
        purpose: str,
        expected: QwenRouteActivationBindingV1 | None,
        now: datetime,
    ) -> QwenRouteActivationBindingV1: ...


def _trusted_now(clock: Clock) -> datetime:
    value = clock.now()
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() is None:
        raise RuntimeError("route authorization clock must return an aware datetime")
    return value.astimezone(UTC)


def _utc_storage(value: datetime) -> str:
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() is None:
        raise TypeError("stored timestamp must be timezone-aware")
    return value.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _runtime_key(authorization_id: UUID) -> str:
    if type(authorization_id) is not UUID:
        raise TypeError("authorization_id must be an exact UUID")
    return f"route.authorization.{authorization_id}"


def _parse_persisted_route_envelope(raw: object) -> RouteAuthorizationEnvelopeV1:
    if type(raw) is not str:
        raise PermissionError("route_authorization_corrupt")
    try:
        envelope = parse_contract_json(
            RouteAuthorizationEnvelopeV1,
            raw.encode("utf-8"),
            max_bytes=_ROUTE_ENVELOPE_MAX_BYTES,
        )
        encoded = raw.encode("utf-8")
        if canonical_bytes(envelope) != encoded:
            # Older canonical envelopes predate the optional native binding.
            # Only that field may be absent; all other canonical checks remain.
            legacy = envelope.model_dump(mode="json")
            if envelope.privacy_binding is not None:
                raise ContractParseError("route envelope is not canonical")
            del legacy["privacy_binding"]
            if canonical_mapping_bytes(legacy) != encoded:
                raise ContractParseError("route envelope is not canonical")
        return envelope
    except (ContractParseError, UnicodeError, ValueError):
        raise PermissionError("route_authorization_corrupt") from None


async def attach_current_consent_receipts(
    draft: ConsentReceiptAttachable,
    consent_evidence: ConsentEvidenceReader,
    now: datetime,
) -> ConsentReceiptAttachable:
    evidence = await consent_evidence.require(
        draft.household_id,
        draft.subject_id,
        draft.session_id,
        draft.required_consent_purposes,
        now,
    )
    return draft.with_consent_receipt_ids(tuple(item.receipt_id for item in evidence))


def _select_text_setting(
    transaction: UnitOfWorkProtocol,
    key: str,
) -> str | None:
    row = transaction.exec_driver_sql(
        "SELECT value_json FROM runtime_settings WHERE key = ?",
        (key,),
    ).fetchone()
    if row is None:
        return None
    value = row[0]
    if type(value) is not str:
        raise PermissionError("route_authorization_corrupt")
    return value


def _idempotency_exists(
    transaction: UnitOfWorkProtocol,
    operation: str,
    household_id: UUID,
    idempotency_key: UUID,
) -> bool:
    value = transaction.exec_driver_sql(
        "SELECT count(*) FROM idempotency_receipts "
        "WHERE operation = ? AND scope = ? AND idempotency_key = ?",
        (operation, str(household_id), str(idempotency_key)),
    ).scalar_one()
    if type(value) is not int or value not in (0, 1):
        raise RuntimeError("invalid route consumption state")
    return value == 1


def _consumption_exists(
    transaction: UnitOfWorkProtocol,
    household_id: UUID,
    authorization_id: UUID,
) -> bool:
    return _idempotency_exists(
        transaction,
        _CONSUME_OPERATION,
        household_id,
        authorization_id,
    )


def _consumption_exists_any_scope(
    transaction: UnitOfWorkProtocol,
    authorization_id: UUID,
) -> bool:
    value = transaction.exec_driver_sql(
        "SELECT count(*) FROM idempotency_receipts WHERE operation = ? AND idempotency_key = ?",
        (_CONSUME_OPERATION, str(authorization_id)),
    ).scalar_one()
    if type(value) is not int or value not in (0, 1):
        raise RuntimeError("invalid route consumption state")
    return value == 1


def _authorization_id_from_runtime_key(key: object) -> UUID | None:
    prefix = "route.authorization."
    if type(key) is not str or not key.startswith(prefix):
        return None
    suffix = key.removeprefix(prefix)
    try:
        authorization_id = UUID(suffix)
    except ValueError:
        return None
    if str(authorization_id) != suffix:
        return None
    return authorization_id


def _budget_category(purpose: str) -> Literal["stt", "llm", "tts"]:
    categories: dict[str, Literal["stt", "llm", "tts"]] = {
        "cloud_stt": "stt",
        "cloud_reasoning": "llm",
        "cloud_tts": "tts",
    }
    try:
        return categories[purpose]
    except (KeyError, TypeError):
        raise PermissionError("route_invalidated:budget_reservation") from None


def _parse_usage_ceiling(
    raw: object,
    category: Literal["stt", "llm", "tts"],
) -> LlmUsageUnits | SttUsageUnits | TtsUsageUnits:
    if type(raw) is not str:
        raise PermissionError("route_invalidated:budget_reservation")
    model_type: type[LlmUsageUnits] | type[SttUsageUnits] | type[TtsUsageUnits]
    if category == "llm":
        model_type = LlmUsageUnits
    elif category == "stt":
        model_type = SttUsageUnits
    else:
        model_type = TtsUsageUnits
    try:
        return parse_contract_json(
            model_type,
            raw.encode("utf-8"),
            max_bytes=8_192,
            require_canonical=True,
        )
    except (ContractParseError, UnicodeError, ValueError):
        raise PermissionError("route_invalidated:budget_reservation") from None


def _usage_input_units(
    usage: LlmUsageUnits | SttUsageUnits | TtsUsageUnits,
) -> int:
    if type(usage) is LlmUsageUnits:
        return usage.input_tokens
    if type(usage) is SttUsageUnits:
        return usage.audio_millis
    if type(usage) is TtsUsageUnits:
        return usage.characters
    raise PermissionError("route_invalidated:budget_reservation")


def _require_budget_reservation_in_transaction(
    transaction: UnitOfWorkProtocol,
    binding: RouteAuthorizationRequest | RouteAuthorization,
    now: datetime,
) -> None:
    category = _budget_category(binding.purpose)
    row = transaction.exec_driver_sql(
        "SELECT usage_ceiling_json FROM budget_reservations "
        "WHERE id = ? AND request_id = ? AND attempt_id = ? "
        "AND provider = ? AND model = ? AND category = ? "
        "AND outcome IN ('allow','allow_soft_warning') "
        "AND state = 'reserved' AND transport_phase = 'not_claimed' "
        "AND gateway_ordering_version = 1 AND reserved_micros_sgd > 0 "
        "AND price_snapshot_json IS NOT NULL AND charged_micros_sgd IS NULL "
        "AND settled_at IS NULL AND expires_at > ?",
        (
            str(binding.budget_reservation_id),
            str(binding.request_id),
            str(binding.attempt_id),
            binding.provider,
            binding.model,
            category,
            _utc_storage(now),
        ),
    ).fetchone()
    if row is None:
        raise PermissionError("route_invalidated:budget_reservation")
    usage = _parse_usage_ceiling(row[0], category)
    if _usage_input_units(usage) != binding.max_input_units:
        raise PermissionError("route_invalidated:budget_reservation")


def _require_active_session_in_transaction(
    transaction: UnitOfWorkProtocol,
    route: RouteAuthorization,
) -> None:
    if route.subject_id is None:
        subject_clause = "speaker_subject_id IS NULL"
        parameters: tuple[object, ...] = (
            str(route.session_id),
            str(route.household_id),
        )
    else:
        subject_clause = "speaker_subject_id = ?"
        parameters = (
            str(route.session_id),
            str(route.household_id),
            str(route.subject_id),
        )
    row = transaction.exec_driver_sql(
        "SELECT 1 FROM sessions WHERE id = ? AND household_id = ? "
        "AND state = 'active' AND closed_at IS NULL AND " + subject_clause,
        parameters,
    ).fetchone()
    if row is None:
        raise PermissionError("route_invalidated:turn")


def _require_qwen_fallback_claim_in_transaction(
    transaction: UnitOfWorkProtocol,
    request: RouteAuthorizationRequest | RouteAuthorization,
    now: datetime,
    *,
    required_state: Literal["qwen:claimed", "qwen:authorized"],
) -> None:
    row = transaction.exec_driver_sql(
        "SELECT value_json FROM runtime_settings WHERE key = ?",
        (f"provider.route-generation.{request.request_id}",),
    ).fetchone()
    if row is None or type(row[0]) is not str:
        raise PermissionError("route_invalidated:qwen_fallback_state")
    try:
        value = json.loads(row[0])
    except json.JSONDecodeError:
        raise PermissionError("route_invalidated:qwen_fallback_state") from None
    if (
        not isinstance(value, dict)
        or value.get("schema_version") != "tuntun.provider-route-generation.v1"
        or value.get("request_id") != str(request.request_id)
        or value.get("provider") != "qwen"
        or value.get("state") != required_state
        or not _qwen_claim_matches_route(value, request, now)
    ):
        raise PermissionError("route_invalidated:qwen_fallback_state")


def _commitment_from_claim(value: object) -> Commitment:
    try:
        return Commitment.model_validate(value, strict=True)
    except Exception:
        raise PermissionError("route_invalidated:qwen_fallback_state") from None


def _same_commitment(left: Commitment, right: Commitment) -> bool:
    return (
        hmac.compare_digest(left.algorithm, right.algorithm)
        and hmac.compare_digest(left.key_id, right.key_id)
        and hmac.compare_digest(left.value_b64, right.value_b64)
    )


def _qwen_claim_datetime(value: object) -> datetime:
    if type(value) is not str:
        raise PermissionError("route_invalidated:qwen_fallback_state")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise PermissionError("route_invalidated:qwen_fallback_state") from None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise PermissionError("route_invalidated:qwen_fallback_state")
    return parsed.astimezone(UTC)


def _qwen_claim_matches_route(
    value: dict[str, object],
    request: RouteAuthorizationRequest | RouteAuthorization,
    now: datetime,
) -> bool:
    try:
        claim_id = UUID(str(value["qwen_fallback_claim_id"]))
        expires_at = _qwen_claim_datetime(value["expires_at"])
        if now >= expires_at:
            return False
        if request.sanitized_input_commitment is None or request.qwen_fallback_claim_id is None:
            return False
        if (
            claim_id != request.qwen_fallback_claim_id
            or value.get("household_id") != str(request.household_id)
            or value.get("subject_id")
            != (None if request.subject_id is None else str(request.subject_id))
            or value.get("session_id") != str(request.session_id)
            or value.get("turn_id") != str(request.turn_id)
            or value.get("model") != request.model
            or not _same_commitment(
                _commitment_from_claim(value.get("request_commitment")),
                request.request_commitment,
            )
            or not _same_commitment(
                _commitment_from_claim(value.get("sanitized_input_commitment")),
                request.sanitized_input_commitment,
            )
        ):
            return False
        if isinstance(request, RouteAuthorization):
            route_expires_at = _qwen_claim_datetime(value.get("route_expires_at"))
            return (
                value.get("attempt_id") == str(request.attempt_id)
                and value.get("budget_reservation_id") == str(request.budget_reservation_id)
                and value.get("authorization_id") == str(request.authorization_id)
                and route_expires_at == request.expires_at.astimezone(UTC)
            )
        return True
    except PermissionError:
        raise
    except Exception:
        raise PermissionError("route_invalidated:qwen_fallback_state") from None


def _consume_qwen_fallback_claim_in_transaction(
    transaction: UnitOfWorkProtocol,
    route: RouteAuthorization,
    now: datetime,
) -> None:
    row = transaction.exec_driver_sql(
        "SELECT value_json FROM runtime_settings WHERE key = ?",
        (f"provider.route-generation.{route.request_id}",),
    ).fetchone()
    if row is None or type(row[0]) is not str:
        raise PermissionError("route_invalidated:qwen_fallback_state")
    try:
        value = json.loads(row[0])
    except json.JSONDecodeError:
        raise PermissionError("route_invalidated:qwen_fallback_state") from None
    if (
        not isinstance(value, dict)
        or value.get("schema_version") != "tuntun.provider-route-generation.v1"
        or value.get("request_id") != str(route.request_id)
        or value.get("provider") != "qwen"
        or value.get("state") != "qwen:claimed"
    ):
        raise PermissionError("route_invalidated:qwen_fallback_state")
    # A pending claim is matched by request fields; it does not yet contain
    # route issuance fields. Validate that pending claim first, then bind it.
    route_as_request = RouteAuthorizationRequest(
        request_id=route.request_id,
        attempt_id=route.attempt_id,
        purpose=route.purpose,
        household_id=route.household_id,
        subject_id=route.subject_id,
        session_id=route.session_id,
        turn_id=route.turn_id,
        provider=route.provider,
        model=route.model,
        request_commitment=route.request_commitment,
        max_input_bytes=route.max_input_bytes,
        max_input_units=route.max_input_units,
        privacy_receipt_id=route.privacy_receipt_id,
        consent_receipt_ids=route.consent_receipt_ids,
        budget_reservation_id=route.budget_reservation_id,
        maximum_sensitivity=route.maximum_sensitivity,
        sanitized_input_commitment=route.sanitized_input_commitment,
        qwen_fallback_claim_id=route.qwen_fallback_claim_id,
    )
    if not _qwen_claim_matches_route(value, route_as_request, now):
        raise PermissionError("route_invalidated:qwen_fallback_state")
    value = dict(value)
    value.update(
        {
            "attempt_id": str(route.attempt_id),
            "authorization_id": str(route.authorization_id),
            "budget_reservation_id": str(route.budget_reservation_id),
            "route_expires_at": _utc_storage(route.expires_at),
            "state": "qwen:authorized",
            "updated_at": _utc_storage(now),
        }
    )
    changed = transaction.exec_driver_sql(
        "UPDATE runtime_settings SET value_json=?,version=version+1,updated_at=? "
        "WHERE key=? AND value_json=?",
        (
            json.dumps(value, allow_nan=False, sort_keys=True, separators=(",", ":")),
            _utc_storage(now),
            f"provider.route-generation.{route.request_id}",
            row[0],
        ),
    ).rowcount
    if changed != 1:
        raise PermissionError("route_invalidated:qwen_fallback_state")


class SqlRoutePrerequisites:
    """SQL-backed Phase-1 gates with Task-17 identity/consent ports injected."""

    def __init__(
        self,
        clock: Clock,
        subjects: SubjectAuthorityVerifier,
        consent: ConsentEvidenceVerifier,
        runtime_identities: RuntimeProviderIdentityReader,
        *,
        privacy_receipts: PrivacyRouteReceiptVerifier | None = None,
        qwen_activation_store: QwenActivationStore | None = None,
    ) -> None:
        self._clock = clock
        self._subjects = subjects
        self._consent = consent
        self._runtime_identities = runtime_identities
        self._privacy_receipts = privacy_receipts
        self._qwen_activation_store = qwen_activation_store

    async def require_current_subject_authority(
        self,
        uow: AsyncUnitOfWorkProtocol,
        household_id: UUID,
        subject_id: UUID | None,
        expected_generation: int | None = None,
    ) -> int | None:
        if subject_id is None:
            if expected_generation is not None:
                raise PermissionError("route_invalidated:subject_authority")
            return None
        try:
            generation = await self._subjects.require_current_in_uow(
                uow,
                household_id,
                subject_id,
                expected_generation,
            )
        except Exception:
            raise PermissionError("route_invalidated:subject_authority") from None
        if (
            type(generation) is not int
            or generation < 1
            or (expected_generation is not None and generation != expected_generation)
        ):
            raise PermissionError("route_invalidated:subject_authority")
        return generation

    async def require_current_consent(
        self,
        uow: AsyncUnitOfWorkProtocol,
        household_id: UUID,
        subject_id: UUID | None,
        session_id: UUID,
        purpose: str,
        receipt_ids: tuple[UUID, ...],
    ) -> None:
        try:
            await self._consent.require_exact_in_uow(
                uow,
                household_id,
                subject_id,
                session_id,
                purpose,
                receipt_ids,
            )
        except PermissionError as exc:
            message = str(exc)
            if message.startswith(("consent_required:", "guest_session_consent_required:")):
                raise PermissionError(message) from None
            raise PermissionError("route_invalidated:consent") from None
        except Exception:
            raise PermissionError("route_invalidated:consent") from None

    async def require_privacy_receipt(
        self,
        uow: AsyncUnitOfWorkProtocol,
        request: RouteAuthorizationRequest,
    ) -> None:
        if self._privacy_receipts is None:
            raise PermissionError("route_invalidated:privacy")
        try:
            await self._privacy_receipts.require_route_in_uow(uow, request)
        except Exception:
            raise PermissionError("route_invalidated:privacy") from None

    async def require_provider_review(
        self,
        uow: AsyncUnitOfWorkProtocol,
        provider: str,
        model: str,
        purpose: str,
    ) -> None:
        if provider == "qwen":
            if (
                self._qwen_activation_store is None
                or model != "qwen3.7-plus"
                or purpose != "cloud_reasoning"
            ):
                raise PermissionError("route_invalidated:qwen_activation")
            return
        now = _trusted_now(self._clock)

        def require(transaction: UnitOfWorkProtocol) -> None:
            try:
                ProviderReviewStore(
                    transaction,
                    self._runtime_identities,
                ).require_current(provider, model, purpose, now)
            except PermissionError:
                raise PermissionError("route_invalidated:provider_review") from None

        await uow.run_sync(require)

    async def require_provider_activation(
        self,
        uow: AsyncUnitOfWorkProtocol,
        request: RouteAuthorizationRequest,
        expected: QwenRouteActivationBindingV1 | None = None,
    ) -> QwenRouteActivationBindingV1 | None:
        if request.provider == "qwen":
            qwen_activation_store = self._qwen_activation_store
            if qwen_activation_store is None:
                raise PermissionError("route_invalidated:qwen_activation")
            now = _trusted_now(self._clock)
            try:
                await uow.run_sync(
                    lambda transaction: _require_qwen_fallback_claim_in_transaction(
                        transaction,
                        request,
                        now,
                        required_state="qwen:claimed",
                    )
                )
                raw = await uow.run_sync(
                    lambda transaction: canonical_bytes(
                        qwen_activation_store.require_current_in_transaction(
                            transaction,
                            model=request.model,
                            purpose=request.purpose,
                            expected=expected,
                            now=now,
                        )
                    ).decode("utf-8")
                )
                return parse_contract_json(
                    QwenRouteActivationBindingV1,
                    raw.encode("utf-8"),
                    max_bytes=_ROUTE_ENVELOPE_MAX_BYTES,
                    require_canonical=True,
                )
            except PermissionError as error:
                if str(error) == "route_invalidated:qwen_fallback_state":
                    raise
                raise PermissionError("route_invalidated:qwen_activation") from None
            except Exception:
                raise PermissionError("route_invalidated:qwen_activation") from None
        if request.provider != "openai" or expected is not None:
            raise PermissionError("route_invalidated:qwen_activation")
        return None

    async def require_budget_reservation(
        self,
        uow: AsyncUnitOfWorkProtocol,
        request: RouteAuthorizationRequest,
    ) -> None:
        now = _trusted_now(self._clock)
        await uow.run_sync(
            lambda transaction: _require_budget_reservation_in_transaction(
                transaction,
                request,
                now,
            )
        )

    def require_authorizable_in_transaction(
        self,
        transaction: UnitOfWorkProtocol,
        envelope: RouteAuthorizationEnvelopeV1,
        now: datetime,
    ) -> None:
        if envelope.route.provider == "qwen":
            _consume_qwen_fallback_claim_in_transaction(transaction, envelope.route, now)
        self._require_runtime_state(transaction, envelope, now)

    def require_consumable_in_transaction(
        self,
        transaction: UnitOfWorkProtocol,
        envelope: RouteAuthorizationEnvelopeV1,
        consumption: RouteConsumption,
        now: datetime,
    ) -> None:
        del consumption
        self._require_runtime_state(transaction, envelope, now)

    def _require_runtime_state(
        self,
        transaction: UnitOfWorkProtocol,
        envelope: RouteAuthorizationEnvelopeV1,
        now: datetime,
    ) -> None:
        route = envelope.route
        _require_active_session_in_transaction(transaction, route)
        if self._privacy_receipts is None:
            raise PermissionError("route_invalidated:privacy")
        try:
            self._privacy_receipts.require_route_in_transaction(transaction, route, now)
        except Exception:
            raise PermissionError("route_invalidated:privacy") from None
        if route.provider == "qwen":
            if self._qwen_activation_store is None or envelope.qwen_activation is None:
                raise PermissionError("route_invalidated:qwen_activation")
            try:
                _require_qwen_fallback_claim_in_transaction(
                    transaction,
                    route,
                    now,
                    required_state="qwen:authorized",
                )
                actual = self._qwen_activation_store.require_current_in_transaction(
                    transaction,
                    model=route.model,
                    purpose=route.purpose,
                    expected=envelope.qwen_activation,
                    now=now,
                )
            except PermissionError as error:
                if str(error) == "route_invalidated:qwen_fallback_state":
                    raise
                raise PermissionError("route_invalidated:qwen_activation") from None
            except Exception:
                raise PermissionError("route_invalidated:qwen_activation") from None
            if actual != envelope.qwen_activation:
                raise PermissionError("route_invalidated:qwen_activation")
        else:
            if envelope.qwen_activation is not None:
                raise PermissionError("route_invalidated:qwen_activation")
            try:
                ProviderReviewStore(
                    transaction,
                    self._runtime_identities,
                ).require_current(route.provider, route.model, route.purpose, now)
            except PermissionError:
                raise PermissionError("route_invalidated:provider_review") from None
        _require_budget_reservation_in_transaction(transaction, route, now)


class RouteAuthorizationService:
    def __init__(
        self,
        uow_factory: AsyncUnitOfWorkFactory,
        prerequisites: RoutePrerequisites,
        clock: Clock,
        *,
        authorization_id_factory: Callable[[], UUID] = uuid4,
        privacy_authority: PrivacyAuthorityStore | None = None,
    ) -> None:
        if privacy_authority is not None and type(privacy_authority) is not PrivacyAuthorityStore:
            raise TypeError("privacy authority must be an exact PrivacyAuthorityStore")
        self._privacy_authority = privacy_authority
        self._uow_factory = uow_factory
        self._prerequisites = prerequisites
        self._clock = clock
        self._authorization_id_factory = authorization_id_factory

    async def authorize(self, request: RouteAuthorizationRequest) -> RouteAuthorization:
        if type(request) is not RouteAuthorizationRequest:
            raise TypeError("request must be an exact RouteAuthorizationRequest")
        permit = capture_privacy_permit(self._privacy_authority)
        committed = False
        async with self._uow_factory() as uow:
            already_issued = await uow.run_sync(
                lambda transaction: _idempotency_exists(
                    transaction,
                    _ISSUE_OPERATION,
                    request.household_id,
                    request.attempt_id,
                )
            )
            if already_issued:
                raise PermissionError("route_authorization_already_issued")
            subject_generation = await self._prerequisites.require_current_subject_authority(
                uow,
                request.household_id,
                request.subject_id,
            )
            await self._prerequisites.require_current_consent(
                uow,
                request.household_id,
                request.subject_id,
                request.session_id,
                request.purpose,
                request.consent_receipt_ids,
            )
            await self._prerequisites.require_privacy_receipt(
                uow,
                request,
            )
            await self._prerequisites.require_provider_review(
                uow,
                request.provider,
                request.model,
                request.purpose,
            )
            qwen_activation = await self._prerequisites.require_provider_activation(
                uow,
                request,
            )
            await self._prerequisites.require_budget_reservation(
                uow,
                request,
            )
            now = _trusted_now(self._clock)
            authorization_id = self._authorization_id_factory()
            if type(authorization_id) is not UUID:
                raise RuntimeError("authorization id factory must return an exact UUID")
            route = authorization_from_request(
                request,
                authorization_id=authorization_id,
                expires_at=now + _ROUTE_TTL,
            )
            envelope = RouteAuthorizationEnvelopeV1(
                route=route,
                subject_authority_generation=subject_generation,
                qwen_activation=qwen_activation,
                privacy_binding=None if permit is None else permit.binding,
            )

            def persist_authorization(transaction: UnitOfWorkProtocol) -> tuple[int, int]:
                writer_now = _trusted_now(self._clock)
                if writer_now < now:
                    raise RuntimeError("route authorization clock moved backwards")
                if writer_now >= route.expires_at.astimezone(UTC):
                    raise PermissionError("route_authorization_expired")
                self._prerequisites.require_authorizable_in_transaction(
                    transaction,
                    envelope,
                    writer_now,
                )
                persisted_at = _trusted_now(self._clock)
                if persisted_at < writer_now:
                    raise RuntimeError("route authorization clock moved backwards")
                if persisted_at >= route.expires_at.astimezone(UTC):
                    raise PermissionError("route_authorization_expired")
                require_privacy_binding(permit, envelope.privacy_binding)
                route_count = transaction.exec_driver_sql(
                    "INSERT INTO runtime_settings(key,value_json,version,updated_at) "
                    "VALUES(?,?,1,?)",
                    (
                        _runtime_key(route.authorization_id),
                        canonical_bytes(envelope).decode("utf-8"),
                        _utc_storage(persisted_at),
                    ),
                ).rowcount
                receipt_count = transaction.exec_driver_sql(
                    "INSERT INTO idempotency_receipts("
                    "id,operation,scope,idempotency_key,state,"
                    "first_seen_at,last_seen_at,expires_at"
                    ") VALUES(?,?,?,?,?,?,?,?)",
                    (
                        str(uuid4()),
                        _ISSUE_OPERATION,
                        str(route.household_id),
                        str(route.attempt_id),
                        "completed",
                        _utc_storage(persisted_at),
                        _utc_storage(persisted_at),
                        _utc_storage(route.expires_at),
                    ),
                ).rowcount
                return route_count, receipt_count

            persisted = await uow.run_sync(persist_authorization)
            if persisted != (1, 1):
                raise RuntimeError("route authorization persistence lost ownership")
            await uow.commit()
            require_privacy_binding(permit, envelope.privacy_binding)
            committed = True
        if not committed:
            raise RuntimeError("route authorization transaction suppressed an exception")
        require_privacy_binding(permit, envelope.privacy_binding)
        return route

    async def consume(
        self,
        authorization_id: UUID,
        consumption: RouteConsumption,
    ) -> RoutePrivacyPermit | None:
        if type(authorization_id) is not UUID:
            raise TypeError("authorization_id must be an exact UUID")
        if type(consumption) is not RouteConsumption:
            raise TypeError("consumption must be an exact RouteConsumption")
        permit = capture_privacy_permit(self._privacy_authority)
        committed = False
        async with self._uow_factory() as uow:
            raw = await uow.run_sync(
                lambda transaction: _select_text_setting(
                    transaction,
                    _runtime_key(authorization_id),
                )
            )
            if raw is None:
                raise PermissionError("route_authorization_unknown")
            envelope = _parse_persisted_route_envelope(raw)
            require_privacy_binding(permit, envelope.privacy_binding)
            route = envelope.route
            if route.authorization_id != authorization_id:
                raise PermissionError("route_authorization_corrupt")
            already_consumed = await uow.run_sync(
                lambda transaction: _consumption_exists(
                    transaction,
                    route.household_id,
                    route.authorization_id,
                )
            )
            if already_consumed:
                raise PermissionError("route_authorization_consumed")

            now = _trusted_now(self._clock)
            verify_route_consumption(route, consumption, now=now)
            await self._prerequisites.require_current_subject_authority(
                uow,
                route.household_id,
                route.subject_id,
                envelope.subject_authority_generation,
            )
            await self._prerequisites.require_current_consent(
                uow,
                route.household_id,
                route.subject_id,
                route.session_id,
                route.purpose,
                route.consent_receipt_ids,
            )
            final_now = _trusted_now(self._clock)
            verify_route_consumption(route, consumption, now=final_now)

            def persist_consumption(transaction: UnitOfWorkProtocol) -> int:
                writer_now = _trusted_now(self._clock)
                if writer_now < final_now:
                    raise RuntimeError("route authorization clock moved backwards")
                verify_route_consumption(route, consumption, now=writer_now)
                self._prerequisites.require_consumable_in_transaction(
                    transaction,
                    envelope,
                    consumption,
                    writer_now,
                )
                receipt_now = _trusted_now(self._clock)
                if receipt_now < writer_now:
                    raise RuntimeError("route authorization clock moved backwards")
                verify_route_consumption(route, consumption, now=receipt_now)
                receipt_id = uuid4()
                require_privacy_binding(permit, envelope.privacy_binding)
                return transaction.exec_driver_sql(
                    "INSERT INTO idempotency_receipts("
                    "id,operation,scope,idempotency_key,state,"
                    "first_seen_at,last_seen_at,expires_at"
                    ") VALUES(?,?,?,?,?,?,?,?)",
                    (
                        str(receipt_id),
                        _CONSUME_OPERATION,
                        str(route.household_id),
                        str(route.authorization_id),
                        "completed",
                        _utc_storage(receipt_now),
                        _utc_storage(receipt_now),
                        _utc_storage(route.expires_at),
                    ),
                ).rowcount

            persisted = await uow.run_sync(persist_consumption)
            if persisted != 1:
                raise RuntimeError("route consumption persistence lost ownership")
            await uow.commit()
            require_privacy_binding(permit, envelope.privacy_binding)
            committed = True
        if not committed:
            raise RuntimeError("route consumption transaction suppressed an exception")
        require_privacy_binding(permit, envelope.privacy_binding)
        return permit

    async def count_consumptions(self, authorization_id: UUID) -> int:
        if type(authorization_id) is not UUID:
            raise TypeError("authorization_id must be an exact UUID")
        async with self._uow_factory() as uow:
            value = await uow.run_sync(
                lambda transaction: transaction.exec_driver_sql(
                    "SELECT count(*) FROM idempotency_receipts "
                    "WHERE operation = ? AND idempotency_key = ?",
                    (_CONSUME_OPERATION, str(authorization_id)),
                ).scalar_one()
            )
            await uow.rollback()
        if type(value) is not int or value < 0:
            raise RuntimeError("invalid route consumption count")
        return value

    async def invalidate_subject_purpose_in_uow(
        self,
        uow: AsyncUnitOfWorkProtocol,
        subject_id: UUID,
        purpose: str,
        now: datetime,
    ) -> tuple[UUID, ...]:
        """Delete matching unused routes inside the caller's revocation transaction."""

        if type(subject_id) is not UUID:
            raise TypeError("subject_id must be an exact UUID")
        if type(purpose) is not str or purpose not in {
            "cloud_stt",
            "cloud_reasoning",
            "cloud_tts",
        }:
            raise TypeError("purpose must be an exact cloud route purpose")
        _utc_storage(now)

        def invalidate_batch(
            transaction: UnitOfWorkProtocol,
            cursor: str,
        ) -> tuple[str, tuple[UUID, ...], int]:
            rows = transaction.exec_driver_sql(
                "SELECT key,value_json FROM runtime_settings "
                "WHERE key GLOB 'route.authorization.*' "
                "AND json_type(value_json,'$.route.subject_id') = 'text' "
                "AND json_extract(value_json,'$.route.subject_id') = ? "
                "AND json_type(value_json,'$.route.purpose') = 'text' "
                "AND json_extract(value_json,'$.route.purpose') = ? "
                "AND key > ? ORDER BY key LIMIT ?",
                (
                    str(subject_id),
                    purpose,
                    cursor,
                    _REVOCATION_SCAN_BATCH_SIZE,
                ),
            ).fetchall()
            next_cursor = cursor
            revoked_batch: list[UUID] = []
            for row in rows:
                key, raw = row
                if type(key) is not str or type(raw) is not str:
                    raise PermissionError("route_authorization_corrupt")
                next_cursor = key
                key_authorization_id = _authorization_id_from_runtime_key(key)
                try:
                    envelope = _parse_persisted_route_envelope(raw)
                except PermissionError:
                    if key_authorization_id is not None and _consumption_exists_any_scope(
                        transaction,
                        key_authorization_id,
                    ):
                        continue
                    deleted = transaction.exec_driver_sql(
                        "DELETE FROM runtime_settings WHERE key = ?",
                        (key,),
                    ).rowcount
                    if deleted != 1:
                        raise RuntimeError(
                            "route authorization revocation lost ownership"
                        ) from None
                    if key_authorization_id is not None:
                        revoked_batch.append(key_authorization_id)
                    continue
                route = envelope.route
                if key != _runtime_key(route.authorization_id):
                    if key_authorization_id is not None and _consumption_exists_any_scope(
                        transaction,
                        key_authorization_id,
                    ):
                        continue
                    deleted = transaction.exec_driver_sql(
                        "DELETE FROM runtime_settings WHERE key = ?",
                        (key,),
                    ).rowcount
                    if deleted != 1:
                        raise RuntimeError("route authorization revocation lost ownership")
                    if key_authorization_id is not None:
                        revoked_batch.append(key_authorization_id)
                    continue
                if route.subject_id != subject_id or route.purpose != purpose:
                    continue
                if _consumption_exists(
                    transaction,
                    route.household_id,
                    route.authorization_id,
                ):
                    continue
                deleted = transaction.exec_driver_sql(
                    "DELETE FROM runtime_settings WHERE key = ?",
                    (key,),
                ).rowcount
                if deleted != 1:
                    raise RuntimeError("route authorization revocation lost ownership")
                revoked_batch.append(route.authorization_id)
            return next_cursor, tuple(revoked_batch), len(rows)

        cursor = ""
        revoked: list[UUID] = []
        while True:
            cursor, revoked_batch, scanned = await uow.run_sync(
                partial(invalidate_batch, cursor=cursor)
            )
            revoked.extend(revoked_batch)
            if scanned < _REVOCATION_SCAN_BATCH_SIZE:
                return tuple(revoked)
