from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta, tzinfo
from typing import Any

import pytest
from tuntun_contracts.base import canonical_bytes, canonical_mapping_bytes
from tuntun_core.api.provider_budget_read_dtos import OwnerReviewEvidenceView
from tuntun_core.services.providers import review as review_module
from tuntun_core.services.providers.review import (
    OpenAIProviderHardLimitV1,
    ProviderReviewV1,
    RuntimeProviderIdentity,
)
from tuntun_core.services.storage_time import utc_storage

NOW = datetime(2026, 9, 21, 12, 0, tzinfo=UTC)
REVIEWED_AT = NOW - timedelta(days=1)
EXPIRES_AT = NOW + timedelta(days=1)


class TimeCallbackFailure(RuntimeError):
    pass


class TimeControlFlow(BaseException):
    pass


class ThrowingTimezone(tzinfo):
    def __init__(self, failure: BaseException) -> None:
        self.failure = failure

    def utcoffset(self, value: datetime | None) -> timedelta:
        del value
        raise self.failure

    def dst(self, value: datetime | None) -> timedelta:
        del value
        return timedelta(0)

    def tzname(self, value: datetime | None) -> str:
        del value
        return "throwing"


def _assess(**kwargs: object) -> Any:
    implementation = getattr(review_module, "assess_openai_review", None)
    assert callable(implementation), "assess_openai_review interface is missing"
    return implementation(**kwargs)


def _hard_limit(*, dashboard_sha256: str = "b" * 64) -> OpenAIProviderHardLimitV1:
    committed: dict[str, object] = {
        "project_id_commitment_sha256": "a" * 64,
        "threshold_micros_usd": 100_000_000,
        "currency": "USD",
        "interval": "provider_month",
        "enforcement_status": "enforcing",
        "dashboard_evidence_sha256": dashboard_sha256,
    }
    return OpenAIProviderHardLimitV1.model_validate(
        committed
        | {
            "settings_commitment_sha256": __import__("hashlib")
            .sha256(canonical_mapping_bytes(committed))
            .hexdigest(),
            "runtime_credential_kind": "project_service_account",
            "runtime_admin_key_present": False,
        },
        strict=True,
    )


def _review(
    *,
    expires_at: datetime = EXPIRES_AT,
    purposes: tuple[str, ...] = ("cloud_stt", "cloud_reasoning", "cloud_tts"),
    models: tuple[str, ...] = ("gpt-transcribe", "gpt-5.6-sol", "tts-1"),
    source_sha256: str = "c" * 64,
    dashboard_sha256: str = "b" * 64,
) -> ProviderReviewV1:
    return ProviderReviewV1.model_validate(
        {
            "schema_version": "tuntun.provider-review.v1",
            "provider": "openai",
            "accepted": True,
            "expires_at": expires_at,
            "source_changed": False,
            "dashboard_changed": False,
            "purposes": purposes,
            "models": models,
            "endpoint": "https://api.openai.com/v1",
            "workspace_id": None,
            "region": "global",
            "review_version": 1,
            "source_sha256": source_sha256,
            "provider_hard_limit": _hard_limit(dashboard_sha256=dashboard_sha256),
        },
        strict=True,
    )


def _raw(**kwargs: object) -> str:
    return canonical_bytes(_review(**kwargs)).decode("utf-8")


def _identity() -> RuntimeProviderIdentity:
    return RuntimeProviderIdentity(
        project_id_commitment_sha256="a" * 64,
        credential_kind="project_service_account",
        admin_key_present=False,
    )


def _call(**changes: object) -> Any:
    values: dict[str, object] = {
        "raw": _raw(),
        "updated_at": utc_storage(REVIEWED_AT),
        "model": "gpt-transcribe",
        "purpose": "cloud_stt",
        "observed_at": NOW,
        "runtime_identity": _identity(),
    }
    values.update(changes)
    return _assess(**values)


def _assert_absent_metadata(result: Any, state: str) -> None:
    assert (result.state, result.review, result.reviewed_at, result.next_change_at) == (
        state,
        None,
        None,
        None,
    )


def _review_view(result: Any) -> OwnerReviewEvidenceView:
    review = result.review
    hard_limit = None if review is None else review.provider_hard_limit
    return OwnerReviewEvidenceView.model_validate(
        {
            "state": result.state,
            "reviewed_at": result.reviewed_at,
            "expires_at": None if review is None else review.expires_at,
            "source_sha256": None if review is None else review.source_sha256,
            "dashboard_sha256": (
                None if hard_limit is None else hard_limit.dashboard_evidence_sha256
            ),
            "hard_limit_micros_usd": (
                None if hard_limit is None else hard_limit.threshold_micros_usd
            ),
        }
    )


def test_absent_review_is_missing_and_partial_row_is_invalid() -> None:
    _assert_absent_metadata(_call(raw=None, updated_at=None), "missing")
    _assert_absent_metadata(_call(raw=None), "invalid")
    _assert_absent_metadata(_call(updated_at=None), "invalid")


def test_current_review_matches_existing_enforcement_and_exposes_expiry() -> None:
    result = _call()

    assert result.state == "current"
    assert result.review == _review()
    assert result.reviewed_at == REVIEWED_AT
    assert result.next_change_at == EXPIRES_AT


def test_review_is_current_one_microsecond_before_expiry_and_stale_at_expiry() -> None:
    assert _call(observed_at=EXPIRES_AT - timedelta(microseconds=1)).state == "current"
    result = _call(observed_at=EXPIRES_AT)

    assert result.state == "stale"
    assert result.review == _review()
    assert result.reviewed_at == REVIEWED_AT
    assert result.next_change_at is None


def test_future_review_reports_exact_next_change_boundary() -> None:
    result = _call(observed_at=REVIEWED_AT - timedelta(microseconds=1))

    assert result.state == "not_yet_valid"
    assert result.review == _review()
    assert result.reviewed_at == REVIEWED_AT
    assert result.next_change_at == REVIEWED_AT
    assert _call(observed_at=REVIEWED_AT).state == "current"


@pytest.mark.parametrize(
    ("raw", "updated_at"),
    (
        ("{}", utc_storage(REVIEWED_AT)),
        (_raw() + "\n", utc_storage(REVIEWED_AT)),
        (_raw(), "2026-09-20T12:00:00Z"),
        (_raw(), True),
    ),
)
def test_malformed_noncanonical_review_or_timestamp_is_invalid(
    raw: object,
    updated_at: object,
) -> None:
    _assert_absent_metadata(_call(raw=raw, updated_at=updated_at), "invalid")


@pytest.mark.parametrize(
    "expires_at",
    (
        REVIEWED_AT,
        REVIEWED_AT - timedelta(microseconds=1),
        REVIEWED_AT + timedelta(days=90, microseconds=1),
    ),
)
def test_nonpositive_or_overlong_review_interval_is_invalid(expires_at: datetime) -> None:
    _assert_absent_metadata(_call(raw=_raw(expires_at=expires_at)), "invalid")


def test_late_year_review_interval_overflow_is_invalid_not_an_exception() -> None:
    reviewed_at = datetime(9999, 12, 1, tzinfo=UTC)
    _assert_absent_metadata(
        _call(
            raw=_raw(expires_at=datetime(9999, 12, 31, tzinfo=UTC)),
            updated_at=utc_storage(reviewed_at),
        ),
        "invalid",
    )


def test_bad_hard_limit_commitment_is_invalid_even_when_review_is_future() -> None:
    review = _review()
    payload = review.model_dump(mode="json")
    payload["provider_hard_limit"]["settings_commitment_sha256"] = "f" * 64

    _assert_absent_metadata(
        _call(
            raw=canonical_mapping_bytes(payload).decode("utf-8"),
            observed_at=REVIEWED_AT - timedelta(days=1),
        ),
        "invalid",
    )


@pytest.mark.parametrize(
    "raw",
    (
        _raw(source_sha256="0" * 64),
        _raw(dashboard_sha256="0" * 64),
    ),
)
def test_zero_review_digests_never_reach_strict_get_view(raw: str) -> None:
    result = _call(raw=raw)

    assert _review_view(result).state == "invalid"


def test_nonzero_review_digest_boundary_remains_current_and_projectable() -> None:
    digest = "0" * 63 + "1"
    result = _call(raw=_raw(source_sha256=digest, dashboard_sha256=digest))

    assert _review_view(result).state == "current"


@pytest.mark.parametrize(
    "raw",
    (
        _raw(purposes=("cloud_reasoning", "cloud_tts")),
        _raw(models=("gpt-5.6-sol", "tts-1")),
    ),
)
def test_current_review_missing_exact_route_coverage_is_not_covered(raw: str) -> None:
    result = _call(raw=raw)

    assert result.state == "not_covered"
    assert result.review is not None
    assert result.reviewed_at == REVIEWED_AT
    assert result.next_change_at == EXPIRES_AT


def test_absent_or_malformed_runtime_identity_is_unavailable() -> None:
    result = _call(runtime_identity=None)
    assert (result.state, result.next_change_at) == ("unavailable", EXPIRES_AT)

    malformed = _identity()
    object.__setattr__(malformed, "admin_key_present", 0)
    result = _call(runtime_identity=malformed)
    assert (result.state, result.next_change_at) == ("unavailable", EXPIRES_AT)
    assert result.review == _review()
    assert result.reviewed_at == REVIEWED_AT

    object.__delattr__(malformed, "credential_kind")
    assert _call(runtime_identity=malformed).state == "unavailable"

    class StringSubclass(str):
        pass

    subclass_value = _identity()
    object.__setattr__(
        subclass_value,
        "credential_keychain_service",
        StringSubclass("tuntun.provider.openai"),
    )
    assert _call(runtime_identity=subclass_value).state == "unavailable"


@pytest.mark.parametrize(
    "identity",
    (
        replace(_identity(), project_id_commitment_sha256="d" * 64),
        replace(_identity(), credential_kind="api_key"),
        replace(_identity(), admin_key_present=True),
    ),
)
def test_well_formed_runtime_identity_mismatch_is_drifted(
    identity: RuntimeProviderIdentity,
) -> None:
    result = _call(runtime_identity=identity)

    assert result.state == "drifted"
    assert result.review == _review()
    assert result.reviewed_at == REVIEWED_AT
    assert result.next_change_at == EXPIRES_AT


@pytest.mark.parametrize(
    "changes",
    (
        {"model": True},
        {"purpose": None},
        {"observed_at": "2026-09-21T12:00:00.000000Z"},
        {"observed_at": datetime(2026, 9, 21, 12, 0)},
        {"model": "gpt-5.6-sol", "purpose": "cloud_stt"},
        {"model": "gpt-5.6-sol", "purpose": "web_search"},
    ),
)
def test_unsupported_caller_route_or_time_is_an_argument_error(
    changes: dict[str, object],
) -> None:
    with pytest.raises(TypeError, match="provider review assessment arguments invalid"):
        _call(**changes)


def test_throwing_caller_time_callback_is_an_argument_error() -> None:
    observed_at = datetime(
        2026,
        9,
        21,
        tzinfo=ThrowingTimezone(TimeCallbackFailure("caller time failed")),
    )

    with pytest.raises(TypeError, match="provider review assessment arguments invalid"):
        _call(observed_at=observed_at)


def test_caller_time_control_flow_is_not_swallowed() -> None:
    observed_at = datetime(
        2026,
        9,
        21,
        tzinfo=ThrowingTimezone(TimeControlFlow("caller control flow")),
    )

    with pytest.raises(TimeControlFlow, match="caller control flow"):
        _call(observed_at=observed_at)
