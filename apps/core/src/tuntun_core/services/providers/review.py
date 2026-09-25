from __future__ import annotations

import hashlib
import hmac
import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal, Protocol

from pydantic import AwareDatetime, Field, field_validator
from tuntun_contracts.base import (
    JCS_MAX_SAFE_INTEGER,
    ContractModel,
    ContractParseError,
    canonical_bytes,
    canonical_mapping_bytes,
    parse_contract_json,
)
from tuntun_core.services.storage_time import utc_storage
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol

_HEX_SHA256_PATTERN = r"^[0-9a-f]{64}$"
_OPENAI_REVIEW_KEY = "provider.review.openai"
_OPENAI_ROUTES = frozenset(
    {
        ("cloud_stt", "gpt-transcribe"),
        ("cloud_reasoning", "gpt-5.6-sol"),
        ("cloud_tts", "tts-1"),
        ("web_search", "gpt-5.6-sol"),
    }
)
_OPENAI_MODELS = frozenset(model for _, model in _OPENAI_ROUTES)
_REVIEW_MAX_AGE = timedelta(days=90)
_STORAGE_TIMESTAMP_FORMAT = "%Y-%m-%dT%H:%M:%S.%fZ"
_OPENAI_PROJECT_ID = re.compile(r"^proj_[A-Za-z0-9_-]{1,123}$")
_CENTS_TO_MICROS_USD = 10_000
_MAX_PROVIDER_LIMIT_MICROS_USD = 100_000_000
_MAX_REVIEW_SOURCE_CAPTURE_BYTES = 1_048_576
_PROVIDER_REVIEW_SAVEPOINT = "provider_review_commissioning"


@dataclass(frozen=True, slots=True)
class RuntimeProviderIdentity:
    project_id_commitment_sha256: str
    credential_kind: str
    admin_key_present: bool
    credential_keychain_service: str = "tuntun.provider.openai"
    credential_keychain_account: str = "api-v1"


class RuntimeProviderIdentityReader(Protocol):
    def require_current(self, provider: str) -> RuntimeProviderIdentity: ...


class _OpenAIHardLimitEnforcementV1(ContractModel):
    status: Literal["enforcing"]


class _OpenAIProjectSpendLimitV1(ContractModel):
    object: Literal["project.spend_limit"]
    threshold_amount: Annotated[int, Field(ge=1, le=JCS_MAX_SAFE_INTEGER)]
    currency: Literal["USD"]
    interval: Literal["month"]
    enforcement: _OpenAIHardLimitEnforcementV1


class OpenAIProviderHardLimitV1(ContractModel):
    project_id_commitment_sha256: str = Field(pattern=_HEX_SHA256_PATTERN)
    threshold_micros_usd: Annotated[int, Field(ge=1, le=100_000_000)]
    currency: Literal["USD"]
    interval: Literal["provider_month"]
    enforcement_status: Literal["enforcing"]
    dashboard_evidence_sha256: str = Field(pattern=_HEX_SHA256_PATTERN)
    settings_commitment_sha256: str = Field(pattern=_HEX_SHA256_PATTERN)
    runtime_credential_kind: Literal["project_service_account"]
    runtime_admin_key_present: Literal[False]

    def committed_settings(self) -> dict[str, object]:
        return {
            "project_id_commitment_sha256": self.project_id_commitment_sha256,
            "threshold_micros_usd": self.threshold_micros_usd,
            "currency": self.currency,
            "interval": self.interval,
            "enforcement_status": self.enforcement_status,
            "dashboard_evidence_sha256": self.dashboard_evidence_sha256,
        }


def commission_openai_provider_hard_limit(
    raw: bytes,
    *,
    observed_project_id: str,
    runtime_identity: RuntimeProviderIdentity,
) -> OpenAIProviderHardLimitV1:
    """Fail-closed normalization of the raw admin API response."""
    try:
        payload = parse_contract_json(
            _OpenAIProjectSpendLimitV1,
            raw,
            max_bytes=2_048,
            require_canonical=False,
        )
    except (ContractParseError, TypeError, UnicodeError, ValueError):
        raise PermissionError("provider_hard_limit_commissioning_failed") from None
    if (
        type(observed_project_id) is not str
        or _OPENAI_PROJECT_ID.fullmatch(observed_project_id) is None
        or type(runtime_identity) is not RuntimeProviderIdentity
        or type(runtime_identity.project_id_commitment_sha256) is not str
        or re.fullmatch(_HEX_SHA256_PATTERN, runtime_identity.project_id_commitment_sha256) is None
        or runtime_identity.credential_kind != "project_service_account"
        or runtime_identity.admin_key_present is not False
    ):
        raise PermissionError("provider_hard_limit_commissioning_failed") from None
    project_commitment = hashlib.sha256(observed_project_id.encode("ascii")).hexdigest()
    if not hmac.compare_digest(
        project_commitment,
        runtime_identity.project_id_commitment_sha256,
    ):
        raise PermissionError("provider_hard_limit_commissioning_failed") from None
    cents = payload.threshold_amount
    if cents > JCS_MAX_SAFE_INTEGER // _CENTS_TO_MICROS_USD:
        raise PermissionError("provider_hard_limit_commissioning_failed") from None
    threshold_micros_usd = cents * _CENTS_TO_MICROS_USD
    if threshold_micros_usd > _MAX_PROVIDER_LIMIT_MICROS_USD:
        raise PermissionError("provider_hard_limit_commissioning_failed") from None
    committed: dict[str, object] = {
        "project_id_commitment_sha256": project_commitment,
        "threshold_micros_usd": threshold_micros_usd,
        "currency": "USD",
        "interval": "provider_month",
        "enforcement_status": "enforcing",
        "dashboard_evidence_sha256": hashlib.sha256(raw).hexdigest(),
    }
    return OpenAIProviderHardLimitV1.model_validate(
        committed
        | {
            "settings_commitment_sha256": hashlib.sha256(
                canonical_mapping_bytes(committed),
            ).hexdigest(),
            "runtime_credential_kind": "project_service_account",
            "runtime_admin_key_present": False,
        },
        strict=True,
    )


class ProviderReviewV1(ContractModel):
    schema_version: Literal["tuntun.provider-review.v1"]
    provider: Literal["openai"]
    accepted: Literal[True]
    expires_at: AwareDatetime
    source_changed: Literal[False]
    dashboard_changed: Literal[False]
    purposes: Annotated[
        tuple[Literal["cloud_stt", "cloud_reasoning", "cloud_tts", "web_search"], ...],
        Field(min_length=1, max_length=4),
    ]
    models: Annotated[tuple[str, ...], Field(min_length=1, max_length=32)]
    endpoint: Literal["https://api.openai.com/v1"]
    workspace_id: None
    region: Literal["global"]
    review_version: Annotated[int, Field(ge=1)]
    source_sha256: str = Field(pattern=_HEX_SHA256_PATTERN)
    provider_hard_limit: OpenAIProviderHardLimitV1

    @field_validator("purposes", "models")
    @classmethod
    def unique_values(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        if len(set(value)) != len(value):
            raise ValueError("provider review values must be unique")
        return value

    @field_validator("models")
    @classmethod
    def bounded_ascii_models(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        if any(
            not 1 <= len(item) <= 128
            or not item.isascii()
            or any(not 0x20 <= ord(character) <= 0x7E for character in item)
            or item not in _OPENAI_MODELS
            for item in value
        ):
            raise ValueError("provider review models must be bounded printable ASCII")
        return value


type ProviderReviewState = Literal[
    "current",
    "missing",
    "stale",
    "not_yet_valid",
    "invalid",
    "unavailable",
    "drifted",
    "not_covered",
]


@dataclass(frozen=True, slots=True)
class ProviderReviewAssessment:
    state: ProviderReviewState
    review: ProviderReviewV1 | None
    reviewed_at: datetime | None
    next_change_at: datetime | None


def _trusted_now(value: datetime) -> datetime:
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() is None:
        raise PermissionError("provider_review_not_current")
    return value.astimezone(UTC)


def _parse_storage_timestamp(raw: object) -> datetime:
    if type(raw) is not str:
        raise PermissionError("provider_review_not_current")
    try:
        parsed = datetime.strptime(raw, _STORAGE_TIMESTAMP_FORMAT).replace(tzinfo=UTC)
    except ValueError:
        raise PermissionError("provider_review_not_current") from None
    if parsed.strftime(_STORAGE_TIMESTAMP_FORMAT) != raw:
        raise PermissionError("provider_review_not_current")
    return parsed


def _parse_review(raw: object) -> ProviderReviewV1:
    if type(raw) is not str:
        raise PermissionError("provider_review_not_current")
    try:
        return parse_contract_json(
            ProviderReviewV1,
            raw.encode("utf-8"),
            max_bytes=32_768,
            require_canonical=True,
        )
    except (ContractParseError, UnicodeError, ValueError):
        raise PermissionError("provider_review_not_current") from None


def _require_current_review_for_identity(
    review: ProviderReviewV1,
    reviewed_at: datetime,
    provider: str,
    model: str,
    purpose: str,
    now: datetime,
    identity: RuntimeProviderIdentity,
) -> None:
    if (
        type(provider) is not str
        or provider != "openai"
        or type(model) is not str
        or type(purpose) is not str
    ):
        raise PermissionError("provider_review_not_current")
    normalized_now = _trusted_now(now)
    expires_at = review.expires_at.astimezone(UTC)
    if (
        reviewed_at > normalized_now
        or expires_at > reviewed_at + _REVIEW_MAX_AGE
        or normalized_now >= expires_at
        or model not in review.models
        or purpose not in review.purposes
        or (purpose, model) not in _OPENAI_ROUTES
    ):
        raise PermissionError("provider_review_not_current")
    if (
        type(identity) is not RuntimeProviderIdentity
        or type(identity.project_id_commitment_sha256) is not str
        or len(identity.project_id_commitment_sha256) != 64
        or any(
            character not in "0123456789abcdef"
            for character in identity.project_id_commitment_sha256
        )
        or type(identity.credential_kind) is not str
        or type(identity.admin_key_present) is not bool
        or identity.credential_keychain_service != "tuntun.provider.openai"
        or identity.credential_keychain_account != "api-v1"
    ):
        raise PermissionError("provider_review_not_current")
    hard_limit = review.provider_hard_limit
    calculated_commitment = hashlib.sha256(
        canonical_mapping_bytes(hard_limit.committed_settings())
    ).hexdigest()
    if (
        not hmac.compare_digest(
            hard_limit.settings_commitment_sha256,
            calculated_commitment,
        )
        or not hmac.compare_digest(
            hard_limit.project_id_commitment_sha256,
            identity.project_id_commitment_sha256,
        )
        or hard_limit.runtime_credential_kind != identity.credential_kind
        or hard_limit.runtime_admin_key_present is not identity.admin_key_present
        or identity.credential_kind != "project_service_account"
        or identity.admin_key_present is not False
    ):
        raise PermissionError("provider_review_not_current")


def _assessment_time(value: datetime) -> datetime:
    if type(value) is not datetime:
        raise TypeError("provider review assessment arguments invalid")
    try:
        if value.tzinfo is None or value.utcoffset() != timedelta(0):
            raise TypeError("provider review assessment arguments invalid")
        return value.astimezone(UTC)
    except Exception:
        raise TypeError("provider review assessment arguments invalid") from None


def _hard_limit_commitment_is_valid(review: ProviderReviewV1) -> bool:
    hard_limit = review.provider_hard_limit
    calculated = hashlib.sha256(
        canonical_mapping_bytes(hard_limit.committed_settings())
    ).hexdigest()
    return hmac.compare_digest(hard_limit.settings_commitment_sha256, calculated)


def _exposed_review_digests_are_valid(review: ProviderReviewV1) -> bool:
    return (
        review.source_sha256 != "0" * 64
        and review.provider_hard_limit.dashboard_evidence_sha256 != "0" * 64
    )


def _runtime_identity_representation_is_valid(identity: object) -> bool:
    if type(identity) is not RuntimeProviderIdentity:
        return False
    try:
        return (
            type(identity.project_id_commitment_sha256) is str
            and re.fullmatch(_HEX_SHA256_PATTERN, identity.project_id_commitment_sha256) is not None
            and type(identity.credential_kind) is str
            and 1 <= len(identity.credential_kind) <= 128
            and identity.credential_kind.isascii()
            and all(0x20 <= ord(character) <= 0x7E for character in identity.credential_kind)
            and type(identity.admin_key_present) is bool
            and type(identity.credential_keychain_service) is str
            and identity.credential_keychain_service == "tuntun.provider.openai"
            and type(identity.credential_keychain_account) is str
            and identity.credential_keychain_account == "api-v1"
        )
    except AttributeError:
        return False


def assess_openai_review(
    *,
    raw: object,
    updated_at: object,
    model: str,
    purpose: str,
    observed_at: datetime,
    runtime_identity: RuntimeProviderIdentity | None,
) -> ProviderReviewAssessment:
    """Classify stored OpenAI review evidence without reading external state."""
    configured_routes = {
        ("cloud_stt", "gpt-transcribe"),
        ("cloud_reasoning", "gpt-5.6-sol"),
        ("cloud_tts", "tts-1"),
    }
    if (
        type(model) is not str
        or type(purpose) is not str
        or (purpose, model) not in configured_routes
    ):
        raise TypeError("provider review assessment arguments invalid")
    normalized_observed_at = _assessment_time(observed_at)
    absent = ProviderReviewAssessment("missing", None, None, None)
    invalid = ProviderReviewAssessment("invalid", None, None, None)
    if raw is None and updated_at is None:
        return absent
    if raw is None or updated_at is None:
        return invalid
    try:
        review = _parse_review(raw)
        reviewed_at = _parse_storage_timestamp(updated_at)
    except PermissionError:
        return invalid
    expires_at = review.expires_at.astimezone(UTC)
    try:
        maximum_expiry = reviewed_at + _REVIEW_MAX_AGE
    except OverflowError:
        return invalid
    if (
        expires_at <= reviewed_at
        or expires_at > maximum_expiry
        or not _hard_limit_commitment_is_valid(review)
        or not _exposed_review_digests_are_valid(review)
    ):
        return invalid
    if normalized_observed_at < reviewed_at:
        return ProviderReviewAssessment("not_yet_valid", review, reviewed_at, reviewed_at)
    if normalized_observed_at >= expires_at:
        return ProviderReviewAssessment("stale", review, reviewed_at, None)
    if model not in review.models or purpose not in review.purposes:
        return ProviderReviewAssessment("not_covered", review, reviewed_at, expires_at)
    if runtime_identity is None or not _runtime_identity_representation_is_valid(runtime_identity):
        return ProviderReviewAssessment("unavailable", review, reviewed_at, expires_at)
    hard_limit = review.provider_hard_limit
    if (
        not hmac.compare_digest(
            hard_limit.project_id_commitment_sha256,
            runtime_identity.project_id_commitment_sha256,
        )
        or hard_limit.runtime_credential_kind != runtime_identity.credential_kind
        or hard_limit.runtime_admin_key_present is not runtime_identity.admin_key_present
    ):
        return ProviderReviewAssessment("drifted", review, reviewed_at, expires_at)
    try:
        _require_current_review_for_identity(
            review,
            reviewed_at,
            "openai",
            model,
            purpose,
            normalized_observed_at,
            runtime_identity,
        )
    except PermissionError:
        return invalid
    return ProviderReviewAssessment("current", review, reviewed_at, expires_at)


def commission_openai_provider_review_for_owner_attended_ceremony(
    transaction: UnitOfWorkProtocol,
    runtime_identities: RuntimeProviderIdentityReader,
    *,
    source_capture: bytes,
    hard_limit_response: bytes,
    observed_project_id: str,
    expected_provider_version: int,
    expires_at: datetime,
    allow_attended_commissioning: Literal[True],
    now: datetime | None = None,
) -> ProviderReviewV1:
    """Persist the canonical owner-attended OpenAI review record without provider calls."""
    if allow_attended_commissioning is not True:
        raise TypeError("provider_review_commissioning_attestation_required")
    if not callable(getattr(transaction, "exec_driver_sql", None)):
        raise TypeError("provider review transaction required")
    if not callable(getattr(runtime_identities, "require_current", None)):
        raise TypeError("provider review runtime identity reader required")
    try:
        reviewed_at = _trusted_commissioning_time(datetime.now(UTC) if now is None else now)
        expires_at_utc = _trusted_commissioning_time(expires_at)
        if reviewed_at >= expires_at_utc or expires_at_utc > reviewed_at + _REVIEW_MAX_AGE:
            raise PermissionError("provider_review_commissioning_failed")
        if (
            type(source_capture) is not bytes
            or not 1 <= len(source_capture) <= _MAX_REVIEW_SOURCE_CAPTURE_BYTES
        ):
            raise PermissionError("provider_review_commissioning_failed")
        review_version = _next_provider_review_version(transaction, expected_provider_version)
        try:
            runtime_identity = runtime_identities.require_current("openai")
        except Exception:
            raise PermissionError("provider_review_commissioning_failed") from None
        hard_limit = commission_openai_provider_hard_limit(
            hard_limit_response,
            observed_project_id=observed_project_id,
            runtime_identity=runtime_identity,
        )
        review = ProviderReviewV1.model_validate(
            {
                "schema_version": "tuntun.provider-review.v1",
                "provider": "openai",
                "accepted": True,
                "expires_at": expires_at_utc,
                "source_changed": False,
                "dashboard_changed": False,
                "purposes": (
                    "cloud_stt",
                    "cloud_reasoning",
                    "cloud_tts",
                    "web_search",
                ),
                "models": ("gpt-transcribe", "gpt-5.6-sol", "tts-1"),
                "endpoint": "https://api.openai.com/v1",
                "workspace_id": None,
                "region": "global",
                "review_version": review_version,
                "source_sha256": hashlib.sha256(source_capture).hexdigest(),
                "provider_hard_limit": hard_limit,
            },
            strict=True,
        )
        for purpose, model in _OPENAI_ROUTES:
            _require_current_review_for_identity(
                review,
                reviewed_at,
                "openai",
                model,
                purpose,
                reviewed_at,
                runtime_identity,
            )
        _persist_provider_review(transaction, review, reviewed_at, expected_provider_version)
        return review
    except PermissionError:
        raise PermissionError("provider_review_commissioning_failed") from None
    except Exception:
        raise PermissionError("provider_review_commissioning_failed") from None


def _trusted_commissioning_time(value: datetime) -> datetime:
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() is None:
        raise PermissionError("provider_review_commissioning_failed")
    return value.astimezone(UTC)


def _next_provider_review_version(
    transaction: UnitOfWorkProtocol,
    expected_provider_version: int,
) -> int:
    if type(expected_provider_version) is not int or expected_provider_version < 1:
        raise PermissionError("provider_review_commissioning_failed")
    row = transaction.exec_driver_sql(
        "SELECT version FROM runtime_settings WHERE key=?",
        (_OPENAI_REVIEW_KEY,),
    ).fetchone()
    if row is None:
        if expected_provider_version != 1:
            raise PermissionError("provider_review_commissioning_failed")
        return 1
    current_version = row[0]
    if (
        type(current_version) is not int
        or current_version < 1
        or current_version != expected_provider_version
    ):
        raise PermissionError("provider_review_commissioning_failed")
    return current_version + 1


def _persist_provider_review(
    transaction: UnitOfWorkProtocol,
    review: ProviderReviewV1,
    reviewed_at: datetime,
    expected_provider_version: int,
) -> None:
    raw = canonical_bytes(review).decode("utf-8")
    reviewed_at_storage = utc_storage(reviewed_at)
    transaction.exec_driver_sql(f"SAVEPOINT {_PROVIDER_REVIEW_SAVEPOINT}")
    try:
        if review.review_version == 1:
            result = transaction.exec_driver_sql(
                "INSERT INTO runtime_settings(key,value_json,version,updated_at) "
                "VALUES(?,?,?,?)",
                (
                    _OPENAI_REVIEW_KEY,
                    raw,
                    1,
                    reviewed_at_storage,
                ),
            )
        else:
            result = transaction.exec_driver_sql(
                "UPDATE runtime_settings SET value_json=?,version=?,updated_at=? "
                "WHERE key=? AND version=?",
                (
                    raw,
                    review.review_version,
                    reviewed_at_storage,
                    _OPENAI_REVIEW_KEY,
                    expected_provider_version,
                ),
            )
        if result.rowcount != 1:
            raise PermissionError("provider_review_commissioning_failed")
        readback = transaction.exec_driver_sql(
            "SELECT value_json,version,updated_at FROM runtime_settings WHERE key=?",
            (_OPENAI_REVIEW_KEY,),
        ).fetchone()
        if (
            readback is None
            or readback[0] != raw
            or readback[1] != review.review_version
            or readback[2] != reviewed_at_storage
        ):
            raise PermissionError("provider_review_commissioning_failed")
        transaction.exec_driver_sql(f"RELEASE SAVEPOINT {_PROVIDER_REVIEW_SAVEPOINT}")
    except BaseException as exc:
        cleanup_failed = _cleanup_provider_review_savepoint(transaction)
        if isinstance(exc, Exception):
            failure = PermissionError("provider_review_commissioning_failed")
            if cleanup_failed:
                failure.add_note("provider_review_commissioning_savepoint_cleanup_failed")
            raise failure from None
        if cleanup_failed:
            exc.add_note("provider_review_commissioning_savepoint_cleanup_failed")
        raise


def _cleanup_provider_review_savepoint(transaction: UnitOfWorkProtocol) -> bool:
    cleanup_failed = False
    try:
        transaction.exec_driver_sql(f"ROLLBACK TO SAVEPOINT {_PROVIDER_REVIEW_SAVEPOINT}")
    except BaseException:
        cleanup_failed = True
        try:
            transaction.rollback()
        except BaseException:
            cleanup_failed = True
        return cleanup_failed
    try:
        transaction.exec_driver_sql(f"RELEASE SAVEPOINT {_PROVIDER_REVIEW_SAVEPOINT}")
    except BaseException:
        cleanup_failed = True
    return cleanup_failed


class ProviderReviewStore:
    """Read and validate the owner-accepted, encrypted OpenAI review record."""

    def __init__(
        self,
        transaction: UnitOfWorkProtocol,
        runtime_identities: RuntimeProviderIdentityReader,
    ) -> None:
        self._transaction = transaction
        self._runtime_identities = runtime_identities

    def require_current(
        self,
        provider: str,
        model: str,
        purpose: str,
        now: datetime,
    ) -> ProviderReviewV1:
        if (
            type(provider) is not str
            or provider != "openai"
            or type(model) is not str
            or type(purpose) is not str
        ):
            raise PermissionError("provider_review_not_current")
        normalized_now = _trusted_now(now)
        row = self._transaction.exec_driver_sql(
            "SELECT value_json,updated_at FROM runtime_settings WHERE key = ?",
            (_OPENAI_REVIEW_KEY,),
        ).fetchone()
        if row is None:
            raise PermissionError("provider_review_not_current")
        review = _parse_review(row[0])
        reviewed_at = _parse_storage_timestamp(row[1])

        try:
            identity = self._runtime_identities.require_current(provider)
        except Exception:
            raise PermissionError("provider_review_not_current") from None
        _require_current_review_for_identity(
            review,
            reviewed_at,
            provider,
            model,
            purpose,
            normalized_now,
            identity,
        )
        return review


class SqlcipherCurrentProviderReviews:
    def __init__(self, runtime_identities: RuntimeProviderIdentityReader) -> None:
        self._runtime_identities = runtime_identities

    def require_current(
        self,
        uow: UnitOfWorkProtocol,
        provider: str,
        model: str,
        purpose: str,
        now: datetime,
    ) -> object:
        return ProviderReviewStore(uow, self._runtime_identities).require_current(
            provider,
            model,
            purpose,
            now,
        )
