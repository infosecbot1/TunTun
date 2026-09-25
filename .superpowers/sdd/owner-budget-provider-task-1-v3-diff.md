# owner-budget-provider incremental review task-1-v3

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## apps/core/src/tuntun_core/services/providers/review.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/core/src/tuntun_core/services/providers/review.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/providers/review.py
index bbbf4b5..2755a46 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/core/src/tuntun_core/services/providers/review.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/providers/review.py
@@ -178,20 +178,40 @@ class ProviderReviewV1(ContractModel):
             not 1 <= len(item) <= 128
             or not item.isascii()
             or any(not 0x20 <= ord(character) <= 0x7E for character in item)
             or item not in _OPENAI_MODELS
             for item in value
         ):
             raise ValueError("provider review models must be bounded printable ASCII")
         return value
 
 
+type ProviderReviewState = Literal[
+    "current",
+    "missing",
+    "stale",
+    "not_yet_valid",
+    "invalid",
+    "unavailable",
+    "drifted",
+    "not_covered",
+]
+
+
+@dataclass(frozen=True, slots=True)
+class ProviderReviewAssessment:
+    state: ProviderReviewState
+    review: ProviderReviewV1 | None
+    reviewed_at: datetime | None
+    next_change_at: datetime | None
+
+
 def _trusted_now(value: datetime) -> datetime:
     if type(value) is not datetime or value.tzinfo is None or value.utcoffset() is None:
         raise PermissionError("provider_review_not_current")
     return value.astimezone(UTC)
 
 
 def _parse_storage_timestamp(raw: object) -> datetime:
     if type(raw) is not str:
         raise PermissionError("provider_review_not_current")
     try:
@@ -272,20 +292,145 @@ def _require_current_review_for_identity(
             identity.project_id_commitment_sha256,
         )
         or hard_limit.runtime_credential_kind != identity.credential_kind
         or hard_limit.runtime_admin_key_present is not identity.admin_key_present
         or identity.credential_kind != "project_service_account"
         or identity.admin_key_present is not False
     ):
         raise PermissionError("provider_review_not_current")
 
 
+def _assessment_time(value: datetime) -> datetime:
+    if type(value) is not datetime:
+        raise TypeError("provider review assessment arguments invalid")
+    try:
+        if value.tzinfo is None or value.utcoffset() != timedelta(0):
+            raise TypeError("provider review assessment arguments invalid")
+        return value.astimezone(UTC)
+    except Exception:
+        raise TypeError("provider review assessment arguments invalid") from None
+
+
+def _hard_limit_commitment_is_valid(review: ProviderReviewV1) -> bool:
+    hard_limit = review.provider_hard_limit
+    calculated = hashlib.sha256(
+        canonical_mapping_bytes(hard_limit.committed_settings())
+    ).hexdigest()
+    return hmac.compare_digest(hard_limit.settings_commitment_sha256, calculated)
+
+
+def _exposed_review_digests_are_valid(review: ProviderReviewV1) -> bool:
+    return (
+        review.source_sha256 != "0" * 64
+        and review.provider_hard_limit.dashboard_evidence_sha256 != "0" * 64
+    )
+
+
+def _runtime_identity_representation_is_valid(identity: object) -> bool:
+    if type(identity) is not RuntimeProviderIdentity:
+        return False
+    try:
+        return (
+            type(identity.project_id_commitment_sha256) is str
+            and re.fullmatch(_HEX_SHA256_PATTERN, identity.project_id_commitment_sha256) is not None
+            and type(identity.credential_kind) is str
+            and 1 <= len(identity.credential_kind) <= 128
+            and identity.credential_kind.isascii()
+            and all(0x20 <= ord(character) <= 0x7E for character in identity.credential_kind)
+            and type(identity.admin_key_present) is bool
+            and type(identity.credential_keychain_service) is str
+            and identity.credential_keychain_service == "tuntun.provider.openai"
+            and type(identity.credential_keychain_account) is str
+            and identity.credential_keychain_account == "api-v1"
+        )
+    except AttributeError:
+        return False
+
+
+def assess_openai_review(
+    *,
+    raw: object,
+    updated_at: object,
+    model: str,
+    purpose: str,
+    observed_at: datetime,
+    runtime_identity: RuntimeProviderIdentity | None,
+) -> ProviderReviewAssessment:
+    """Classify stored OpenAI review evidence without reading external state."""
+    configured_routes = {
+        ("cloud_stt", "gpt-transcribe"),
+        ("cloud_reasoning", "gpt-5.6-sol"),
+        ("cloud_tts", "tts-1"),
+    }
+    if (
+        type(model) is not str
+        or type(purpose) is not str
+        or (purpose, model) not in configured_routes
+    ):
+        raise TypeError("provider review assessment arguments invalid")
+    normalized_observed_at = _assessment_time(observed_at)
+    absent = ProviderReviewAssessment("missing", None, None, None)
+    invalid = ProviderReviewAssessment("invalid", None, None, None)
+    if raw is None and updated_at is None:
+        return absent
+    if raw is None or updated_at is None:
+        return invalid
+    try:
+        review = _parse_review(raw)
+        reviewed_at = _parse_storage_timestamp(updated_at)
+    except PermissionError:
+        return invalid
+    expires_at = review.expires_at.astimezone(UTC)
+    try:
+        maximum_expiry = reviewed_at + _REVIEW_MAX_AGE
+    except OverflowError:
+        return invalid
+    if (
+        expires_at <= reviewed_at
+        or expires_at > maximum_expiry
+        or not _hard_limit_commitment_is_valid(review)
+        or not _exposed_review_digests_are_valid(review)
+    ):
+        return invalid
+    if normalized_observed_at < reviewed_at:
+        return ProviderReviewAssessment("not_yet_valid", review, reviewed_at, reviewed_at)
+    if normalized_observed_at >= expires_at:
+        return ProviderReviewAssessment("stale", review, reviewed_at, None)
+    if model not in review.models or purpose not in review.purposes:
+        return ProviderReviewAssessment("not_covered", review, reviewed_at, expires_at)
+    if runtime_identity is None or not _runtime_identity_representation_is_valid(runtime_identity):
+        return ProviderReviewAssessment("unavailable", review, reviewed_at, expires_at)
+    hard_limit = review.provider_hard_limit
+    if (
+        not hmac.compare_digest(
+            hard_limit.project_id_commitment_sha256,
+            runtime_identity.project_id_commitment_sha256,
+        )
+        or hard_limit.runtime_credential_kind != runtime_identity.credential_kind
+        or hard_limit.runtime_admin_key_present is not runtime_identity.admin_key_present
+    ):
+        return ProviderReviewAssessment("drifted", review, reviewed_at, expires_at)
+    try:
+        _require_current_review_for_identity(
+            review,
+            reviewed_at,
+            "openai",
+            model,
+            purpose,
+            normalized_observed_at,
+            runtime_identity,
+        )
+    except PermissionError:
+        return invalid
+    return ProviderReviewAssessment("current", review, reviewed_at, expires_at)
+
+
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

## apps/core/src/tuntun_core/services/budget/catalog_assessment.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/core/src/tuntun_core/services/budget/catalog_assessment.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/budget/catalog_assessment.py
index e69de29..cdfa1b3 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/core/src/tuntun_core/services/budget/catalog_assessment.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/budget/catalog_assessment.py
@@ -0,0 +1,309 @@
+from __future__ import annotations
+
+import re
+from dataclasses import dataclass
+from datetime import UTC, datetime, timedelta
+from typing import Literal
+from urllib.parse import urlsplit
+
+from tuntun_core.services.budget.catalog import (
+    MAX_FX_MICROS_SGD_PER_USD,
+    MAX_RATE_MICROS_USD,
+    FxRecord,
+    PriceCatalog,
+    PriceRecord,
+)
+
+_DIGEST = re.compile(r"^[0-9a-f]{64}$")
+_MODEL = re.compile(r"^[A-Za-z0-9_.:-]+$")
+_PROVIDERS = {"openai", "qwen"}
+_CATEGORIES = {"stt", "llm", "tts", "web_search"}
+_PUBLIC_ROUTES = {
+    ("openai", "gpt-transcribe", "stt"),
+    ("openai", "gpt-5.6-sol", "llm"),
+    ("openai", "tts-1", "tts"),
+}
+
+type CatalogEvidenceState = Literal[
+    "current", "missing", "stale", "not_yet_valid", "ambiguous", "invalid"
+]
+
+
+@dataclass(frozen=True, slots=True)
+class PriceAssessment:
+    state: CatalogEvidenceState
+    records: tuple[PriceRecord, ...]
+    next_change_at: datetime | None
+
+
+@dataclass(frozen=True, slots=True)
+class FxAssessment:
+    state: Literal["current", "missing", "stale", "not_yet_valid", "invalid"]
+    record: FxRecord | None
+    next_change_at: datetime | None
+
+
+def _assessment_time(value: datetime) -> datetime:
+    if type(value) is not datetime:
+        raise TypeError("catalog assessment arguments invalid")
+    try:
+        if value.tzinfo is None or value.utcoffset() != timedelta(0):
+            raise TypeError("catalog assessment arguments invalid")
+        return value.astimezone(UTC)
+    except Exception:
+        raise TypeError("catalog assessment arguments invalid") from None
+
+
+def _bounded_string(value: object, minimum: int, maximum: int) -> bool:
+    return (
+        type(value) is str
+        and minimum <= len(value) <= maximum
+        and all(
+            ord(character) >= 0x20 and not 0x7F <= ord(character) <= 0x9F for character in value
+        )
+    )
+
+
+def _nonzero_digest(value: object) -> bool:
+    return type(value) is str and _DIGEST.fullmatch(value) is not None and value != "0" * 64
+
+
+def _source_time(value: object) -> bool:
+    if type(value) is not datetime:
+        return False
+    try:
+        return value.tzinfo is not None and value.utcoffset() == timedelta(0)
+    except Exception:
+        return False
+
+
+def _https_source_is_valid(value: object) -> bool:
+    if type(value) is not str or not _bounded_string(value, 8, 512):
+        return False
+    try:
+        source = urlsplit(value)
+        port = source.port
+    except (TypeError, ValueError):
+        return False
+    return (
+        source.scheme == "https"
+        and bool(source.hostname)
+        and source.username is None
+        and source.password is None
+        and port in {None, 443}
+        and not source.query
+        and not source.fragment
+    )
+
+
+def _price_record_is_valid(record: object) -> bool:
+    if type(record) is not PriceRecord:
+        return False
+    try:
+        rates = (
+            record.input_micro_usd_per_million,
+            record.output_micro_usd_per_million,
+            record.audio_micro_usd_per_minute,
+            record.web_search_micro_usd_per_call,
+        )
+        integers = (*rates, record.tier_min_input_tokens, record.tier_max_input_tokens)
+        if (
+            type(record.provider) is not str
+            or record.provider not in _PROVIDERS
+            or not _bounded_string(record.model, 1, 128)
+            or not record.model.isascii()
+            or _MODEL.fullmatch(record.model) is None
+            or type(record.category) is not str
+            or record.category not in _CATEGORIES
+            or type(record.native_currency) is not str
+            or record.native_currency != "USD"
+            or not _bounded_string(record.pricing_version, 1, 128)
+            or type(record.primary_accounting_basis) is not str
+            or record.primary_accounting_basis
+            not in {"provider_reported_exact", "request_bound_exact"}
+            or type(record.missing_evidence_policy) is not str
+            or record.missing_evidence_policy
+            not in {"freeze_unknown_overage", "conservative_full_reservation"}
+            or any(type(value) is not int for value in integers)
+            or any(not 0 <= rate <= MAX_RATE_MICROS_USD for rate in rates)
+            or not _source_time(record.effective_at)
+            or not _source_time(record.expires_at)
+            or not record.effective_at < record.expires_at
+            or not _https_source_is_valid(record.source_url)
+            or not _nonzero_digest(record.source_sha256)
+            or type(record.tier_basis) is not str
+            or record.tier_basis not in {"flat", "llm_input_tokens"}
+        ):
+            return False
+        record.__post_init__()
+    except Exception:
+        return False
+    return True
+
+
+def _prices_are_valid(catalog: object) -> bool:
+    if type(catalog) is not PriceCatalog:
+        return False
+    try:
+        if type(catalog.prices) is not tuple or any(
+            not _price_record_is_valid(record) for record in catalog.prices
+        ):
+            return False
+        catalog.__post_init__()
+    except Exception:
+        return False
+    return True
+
+
+def _fx_is_valid(record: object) -> bool:
+    if type(record) is not FxRecord:
+        return False
+    try:
+        if (
+            type(record.micros_sgd_per_usd) is not int
+            or not 1 <= record.micros_sgd_per_usd <= MAX_FX_MICROS_SGD_PER_USD
+            or not _bounded_string(record.fx_version, 1, 128)
+            or not _source_time(record.effective_at)
+            or not _source_time(record.expires_at)
+            or not record.effective_at < record.expires_at
+            or not _bounded_string(record.source, 1, 512)
+            or not _nonzero_digest(record.source_sha256)
+        ):
+            return False
+        record.__post_init__()
+    except Exception:
+        return False
+    return True
+
+
+def _schedule_key(record: PriceRecord) -> tuple[object, ...]:
+    return (
+        record.pricing_version,
+        record.source_url,
+        record.source_sha256,
+        record.effective_at,
+        record.expires_at,
+        record.primary_accounting_basis,
+        record.missing_evidence_policy,
+        record.tier_basis,
+    )
+
+
+def _route_schedules(
+    catalog: PriceCatalog, provider: str, model: str, category: str
+) -> tuple[tuple[PriceRecord, ...], ...]:
+    grouped: dict[tuple[object, ...], list[PriceRecord]] = {}
+    for record in catalog.prices:
+        if (record.provider, record.model, record.category) == (provider, model, category):
+            grouped.setdefault(_schedule_key(record), []).append(record)
+    return tuple(
+        tuple(sorted(records, key=lambda record: record.tier_min_input_tokens))
+        for records in grouped.values()
+    )
+
+
+def assess_route_prices(
+    catalog: PriceCatalog,
+    *,
+    provider: str,
+    model: str,
+    category: str,
+    observed_at: datetime,
+) -> PriceAssessment:
+    """Classify one route's exact price schedule without external reads."""
+    if (
+        type(provider) is not str
+        or type(model) is not str
+        or type(category) is not str
+        or (provider, model, category) not in _PUBLIC_ROUTES
+    ):
+        raise TypeError("catalog assessment arguments invalid")
+    normalized_observed_at = _assessment_time(observed_at)
+    if not _prices_are_valid(catalog):
+        return PriceAssessment("invalid", (), None)
+    try:
+        return _assess_valid_route_prices(
+            catalog,
+            provider=provider,
+            model=model,
+            category=category,
+            observed_at=normalized_observed_at,
+        )
+    except Exception:
+        return PriceAssessment("invalid", (), None)
+
+
+def _assess_valid_route_prices(
+    catalog: PriceCatalog,
+    *,
+    provider: str,
+    model: str,
+    category: str,
+    observed_at: datetime,
+) -> PriceAssessment:
+    schedules = _route_schedules(catalog, provider, model, category)
+    if not schedules:
+        return PriceAssessment("missing", (), None)
+    current = tuple(
+        schedule
+        for schedule in schedules
+        if schedule[0].effective_at <= observed_at < schedule[0].expires_at
+    )
+    if len(current) > 1:
+        return PriceAssessment("ambiguous", (), None)
+    if current:
+        records = catalog.current_prices(provider, model, category, observed_at)
+        expiry = records[0].expires_at.astimezone(UTC)
+        future_starts = tuple(
+            schedule[0].effective_at.astimezone(UTC)
+            for schedule in schedules
+            if observed_at < schedule[0].effective_at < expiry
+        )
+        return PriceAssessment("current", records, min((expiry, *future_starts)))
+    future = tuple(schedule for schedule in schedules if schedule[0].effective_at > observed_at)
+    if future:
+        earliest = min(schedule[0].effective_at for schedule in future)
+        selected = tuple(schedule for schedule in future if schedule[0].effective_at == earliest)
+        if len(selected) != 1:
+            return PriceAssessment("ambiguous", (), None)
+        return PriceAssessment("not_yet_valid", selected[0], earliest.astimezone(UTC))
+    expired = tuple(schedule for schedule in schedules if schedule[0].expires_at <= observed_at)
+    latest = max(schedule[0].expires_at for schedule in expired)
+    selected = tuple(schedule for schedule in expired if schedule[0].expires_at == latest)
+    if len(selected) != 1:
+        return PriceAssessment("ambiguous", (), None)
+    return PriceAssessment("stale", selected[0], None)
+
+
+def assess_fx(catalog: PriceCatalog, *, observed_at: datetime) -> FxAssessment:
+    """Classify the catalog's FX evidence independently from route pricing."""
+    normalized_observed_at = _assessment_time(observed_at)
+    if type(catalog) is not PriceCatalog:
+        return FxAssessment("invalid", None, None)
+    try:
+        record = catalog.fx
+    except AttributeError:
+        return FxAssessment("invalid", None, None)
+    if record is None:
+        return FxAssessment("missing", None, None)
+    if not _fx_is_valid(record):
+        return FxAssessment("invalid", None, None)
+    try:
+        return _assess_valid_fx(catalog, record, normalized_observed_at)
+    except Exception:
+        return FxAssessment("invalid", None, None)
+
+
+def _assess_valid_fx(
+    catalog: PriceCatalog,
+    record: FxRecord,
+    observed_at: datetime,
+) -> FxAssessment:
+    effective_at = record.effective_at.astimezone(UTC)
+    expires_at = record.expires_at.astimezone(UTC)
+    if observed_at < effective_at:
+        return FxAssessment("not_yet_valid", record, effective_at)
+    if observed_at >= expires_at:
+        return FxAssessment("stale", record, None)
+    selected = catalog.current_fx(observed_at)
+    return FxAssessment("current", selected, expires_at)

## tests/unit/providers/test_owner_review_assessment.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/unit/providers/test_owner_review_assessment.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/providers/test_owner_review_assessment.py
index e69de29..d344ac0 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/unit/providers/test_owner_review_assessment.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/providers/test_owner_review_assessment.py
@@ -0,0 +1,366 @@
+from __future__ import annotations
+
+from dataclasses import replace
+from datetime import UTC, datetime, timedelta, tzinfo
+from typing import Any
+
+import pytest
+from tuntun_contracts.base import canonical_bytes, canonical_mapping_bytes
+from tuntun_core.api.provider_budget_read_dtos import OwnerReviewEvidenceView
+from tuntun_core.services.providers import review as review_module
+from tuntun_core.services.providers.review import (
+    OpenAIProviderHardLimitV1,
+    ProviderReviewV1,
+    RuntimeProviderIdentity,
+)
+from tuntun_core.services.storage_time import utc_storage
+
+NOW = datetime(2026, 9, 21, 12, 0, tzinfo=UTC)
+REVIEWED_AT = NOW - timedelta(days=1)
+EXPIRES_AT = NOW + timedelta(days=1)
+
+
+class TimeCallbackFailure(RuntimeError):
+    pass
+
+
+class TimeControlFlow(BaseException):
+    pass
+
+
+class ThrowingTimezone(tzinfo):
+    def __init__(self, failure: BaseException) -> None:
+        self.failure = failure
+
+    def utcoffset(self, value: datetime | None) -> timedelta:
+        del value
+        raise self.failure
+
+    def dst(self, value: datetime | None) -> timedelta:
+        del value
+        return timedelta(0)
+
+    def tzname(self, value: datetime | None) -> str:
+        del value
+        return "throwing"
+
+
+def _assess(**kwargs: object) -> Any:
+    implementation = getattr(review_module, "assess_openai_review", None)
+    assert callable(implementation), "assess_openai_review interface is missing"
+    return implementation(**kwargs)
+
+
+def _hard_limit(*, dashboard_sha256: str = "b" * 64) -> OpenAIProviderHardLimitV1:
+    committed: dict[str, object] = {
+        "project_id_commitment_sha256": "a" * 64,
+        "threshold_micros_usd": 100_000_000,
+        "currency": "USD",
+        "interval": "provider_month",
+        "enforcement_status": "enforcing",
+        "dashboard_evidence_sha256": dashboard_sha256,
+    }
+    return OpenAIProviderHardLimitV1.model_validate(
+        committed
+        | {
+            "settings_commitment_sha256": __import__("hashlib")
+            .sha256(canonical_mapping_bytes(committed))
+            .hexdigest(),
+            "runtime_credential_kind": "project_service_account",
+            "runtime_admin_key_present": False,
+        },
+        strict=True,
+    )
+
+
+def _review(
+    *,
+    expires_at: datetime = EXPIRES_AT,
+    purposes: tuple[str, ...] = ("cloud_stt", "cloud_reasoning", "cloud_tts"),
+    models: tuple[str, ...] = ("gpt-transcribe", "gpt-5.6-sol", "tts-1"),
+    source_sha256: str = "c" * 64,
+    dashboard_sha256: str = "b" * 64,
+) -> ProviderReviewV1:
+    return ProviderReviewV1.model_validate(
+        {
+            "schema_version": "tuntun.provider-review.v1",
+            "provider": "openai",
+            "accepted": True,
+            "expires_at": expires_at,
+            "source_changed": False,
+            "dashboard_changed": False,
+            "purposes": purposes,
+            "models": models,
+            "endpoint": "https://api.openai.com/v1",
+            "workspace_id": None,
+            "region": "global",
+            "review_version": 1,
+            "source_sha256": source_sha256,
+            "provider_hard_limit": _hard_limit(dashboard_sha256=dashboard_sha256),
+        },
+        strict=True,
+    )
+
+
+def _raw(**kwargs: object) -> str:
+    return canonical_bytes(_review(**kwargs)).decode("utf-8")
+
+
+def _identity() -> RuntimeProviderIdentity:
+    return RuntimeProviderIdentity(
+        project_id_commitment_sha256="a" * 64,
+        credential_kind="project_service_account",
+        admin_key_present=False,
+    )
+
+
+def _call(**changes: object) -> Any:
+    values: dict[str, object] = {
+        "raw": _raw(),
+        "updated_at": utc_storage(REVIEWED_AT),
+        "model": "gpt-transcribe",
+        "purpose": "cloud_stt",
+        "observed_at": NOW,
+        "runtime_identity": _identity(),
+    }
+    values.update(changes)
+    return _assess(**values)
+
+
+def _assert_absent_metadata(result: Any, state: str) -> None:
+    assert (result.state, result.review, result.reviewed_at, result.next_change_at) == (
+        state,
+        None,
+        None,
+        None,
+    )
+
+
+def _review_view(result: Any) -> OwnerReviewEvidenceView:
+    review = result.review
+    hard_limit = None if review is None else review.provider_hard_limit
+    return OwnerReviewEvidenceView.model_validate(
+        {
+            "state": result.state,
+            "reviewed_at": result.reviewed_at,
+            "expires_at": None if review is None else review.expires_at,
+            "source_sha256": None if review is None else review.source_sha256,
+            "dashboard_sha256": (
+                None if hard_limit is None else hard_limit.dashboard_evidence_sha256
+            ),
+            "hard_limit_micros_usd": (
+                None if hard_limit is None else hard_limit.threshold_micros_usd
+            ),
+        }
+    )
+
+
+def test_absent_review_is_missing_and_partial_row_is_invalid() -> None:
+    _assert_absent_metadata(_call(raw=None, updated_at=None), "missing")
+    _assert_absent_metadata(_call(raw=None), "invalid")
+    _assert_absent_metadata(_call(updated_at=None), "invalid")
+
+
+def test_current_review_matches_existing_enforcement_and_exposes_expiry() -> None:
+    result = _call()
+
+    assert result.state == "current"
+    assert result.review == _review()
+    assert result.reviewed_at == REVIEWED_AT
+    assert result.next_change_at == EXPIRES_AT
+
+
+def test_review_is_current_one_microsecond_before_expiry_and_stale_at_expiry() -> None:
+    assert _call(observed_at=EXPIRES_AT - timedelta(microseconds=1)).state == "current"
+    result = _call(observed_at=EXPIRES_AT)
+
+    assert result.state == "stale"
+    assert result.review == _review()
+    assert result.reviewed_at == REVIEWED_AT
+    assert result.next_change_at is None
+
+
+def test_future_review_reports_exact_next_change_boundary() -> None:
+    result = _call(observed_at=REVIEWED_AT - timedelta(microseconds=1))
+
+    assert result.state == "not_yet_valid"
+    assert result.review == _review()
+    assert result.reviewed_at == REVIEWED_AT
+    assert result.next_change_at == REVIEWED_AT
+    assert _call(observed_at=REVIEWED_AT).state == "current"
+
+
+@pytest.mark.parametrize(
+    ("raw", "updated_at"),
+    (
+        ("{}", utc_storage(REVIEWED_AT)),
+        (_raw() + "\n", utc_storage(REVIEWED_AT)),
+        (_raw(), "2026-09-20T12:00:00Z"),
+        (_raw(), True),
+    ),
+)
+def test_malformed_noncanonical_review_or_timestamp_is_invalid(
+    raw: object,
+    updated_at: object,
+) -> None:
+    _assert_absent_metadata(_call(raw=raw, updated_at=updated_at), "invalid")
+
+
+@pytest.mark.parametrize(
+    "expires_at",
+    (
+        REVIEWED_AT,
+        REVIEWED_AT - timedelta(microseconds=1),
+        REVIEWED_AT + timedelta(days=90, microseconds=1),
+    ),
+)
+def test_nonpositive_or_overlong_review_interval_is_invalid(expires_at: datetime) -> None:
+    _assert_absent_metadata(_call(raw=_raw(expires_at=expires_at)), "invalid")
+
+
+def test_late_year_review_interval_overflow_is_invalid_not_an_exception() -> None:
+    reviewed_at = datetime(9999, 12, 1, tzinfo=UTC)
+    _assert_absent_metadata(
+        _call(
+            raw=_raw(expires_at=datetime(9999, 12, 31, tzinfo=UTC)),
+            updated_at=utc_storage(reviewed_at),
+        ),
+        "invalid",
+    )
+
+
+def test_bad_hard_limit_commitment_is_invalid_even_when_review_is_future() -> None:
+    review = _review()
+    payload = review.model_dump(mode="json")
+    payload["provider_hard_limit"]["settings_commitment_sha256"] = "f" * 64
+
+    _assert_absent_metadata(
+        _call(
+            raw=canonical_mapping_bytes(payload).decode("utf-8"),
+            observed_at=REVIEWED_AT - timedelta(days=1),
+        ),
+        "invalid",
+    )
+
+
+@pytest.mark.parametrize(
+    "raw",
+    (
+        _raw(source_sha256="0" * 64),
+        _raw(dashboard_sha256="0" * 64),
+    ),
+)
+def test_zero_review_digests_never_reach_strict_get_view(raw: str) -> None:
+    result = _call(raw=raw)
+
+    assert _review_view(result).state == "invalid"
+
+
+def test_nonzero_review_digest_boundary_remains_current_and_projectable() -> None:
+    digest = "0" * 63 + "1"
+    result = _call(raw=_raw(source_sha256=digest, dashboard_sha256=digest))
+
+    assert _review_view(result).state == "current"
+
+
+@pytest.mark.parametrize(
+    "raw",
+    (
+        _raw(purposes=("cloud_reasoning", "cloud_tts")),
+        _raw(models=("gpt-5.6-sol", "tts-1")),
+    ),
+)
+def test_current_review_missing_exact_route_coverage_is_not_covered(raw: str) -> None:
+    result = _call(raw=raw)
+
+    assert result.state == "not_covered"
+    assert result.review is not None
+    assert result.reviewed_at == REVIEWED_AT
+    assert result.next_change_at == EXPIRES_AT
+
+
+def test_absent_or_malformed_runtime_identity_is_unavailable() -> None:
+    result = _call(runtime_identity=None)
+    assert (result.state, result.next_change_at) == ("unavailable", EXPIRES_AT)
+
+    malformed = _identity()
+    object.__setattr__(malformed, "admin_key_present", 0)
+    result = _call(runtime_identity=malformed)
+    assert (result.state, result.next_change_at) == ("unavailable", EXPIRES_AT)
+    assert result.review == _review()
+    assert result.reviewed_at == REVIEWED_AT
+
+    object.__delattr__(malformed, "credential_kind")
+    assert _call(runtime_identity=malformed).state == "unavailable"
+
+    class StringSubclass(str):
+        pass
+
+    subclass_value = _identity()
+    object.__setattr__(
+        subclass_value,
+        "credential_keychain_service",
+        StringSubclass("tuntun.provider.openai"),
+    )
+    assert _call(runtime_identity=subclass_value).state == "unavailable"
+
+
+@pytest.mark.parametrize(
+    "identity",
+    (
+        replace(_identity(), project_id_commitment_sha256="d" * 64),
+        replace(_identity(), credential_kind="api_key"),
+        replace(_identity(), admin_key_present=True),
+    ),
+)
+def test_well_formed_runtime_identity_mismatch_is_drifted(
+    identity: RuntimeProviderIdentity,
+) -> None:
+    result = _call(runtime_identity=identity)
+
+    assert result.state == "drifted"
+    assert result.review == _review()
+    assert result.reviewed_at == REVIEWED_AT
+    assert result.next_change_at == EXPIRES_AT
+
+
+@pytest.mark.parametrize(
+    "changes",
+    (
+        {"model": True},
+        {"purpose": None},
+        {"observed_at": "2026-09-21T12:00:00.000000Z"},
+        {"observed_at": datetime(2026, 9, 21, 12, 0)},
+        {"model": "gpt-5.6-sol", "purpose": "cloud_stt"},
+        {"model": "gpt-5.6-sol", "purpose": "web_search"},
+    ),
+)
+def test_unsupported_caller_route_or_time_is_an_argument_error(
+    changes: dict[str, object],
+) -> None:
+    with pytest.raises(TypeError, match="provider review assessment arguments invalid"):
+        _call(**changes)
+
+
+def test_throwing_caller_time_callback_is_an_argument_error() -> None:
+    observed_at = datetime(
+        2026,
+        9,
+        21,
+        tzinfo=ThrowingTimezone(TimeCallbackFailure("caller time failed")),
+    )
+
+    with pytest.raises(TypeError, match="provider review assessment arguments invalid"):
+        _call(observed_at=observed_at)
+
+
+def test_caller_time_control_flow_is_not_swallowed() -> None:
+    observed_at = datetime(
+        2026,
+        9,
+        21,
+        tzinfo=ThrowingTimezone(TimeControlFlow("caller control flow")),
+    )
+
+    with pytest.raises(TimeControlFlow, match="caller control flow"):
+        _call(observed_at=observed_at)

## tests/unit/budget/test_catalog_assessment.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/unit/budget/test_catalog_assessment.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/budget/test_catalog_assessment.py
index e69de29..65a4030 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/unit/budget/test_catalog_assessment.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/budget/test_catalog_assessment.py
@@ -0,0 +1,530 @@
+from __future__ import annotations
+
+import importlib
+from dataclasses import replace
+from datetime import UTC, datetime, timedelta, tzinfo
+from pathlib import Path
+from typing import Any
+
+import pytest
+from tuntun_core.api.provider_budget_read_dtos import (
+    OwnerFxEvidenceView,
+    OwnerPriceEvidenceView,
+)
+from tuntun_core.services.budget.catalog import FxRecord, PriceCatalog, PriceRecord
+
+try:
+    assessment_module = importlib.import_module("tuntun_core.services.budget.catalog_assessment")
+except ModuleNotFoundError:
+    assessment_module = None
+
+NOW = datetime(2026, 9, 21, 12, 0, tzinfo=UTC)
+
+
+class TimeCallbackFailure(RuntimeError):
+    pass
+
+
+class TimeControlFlow(BaseException):
+    pass
+
+
+class ThrowingTimezone(tzinfo):
+    def __init__(self, failure: BaseException) -> None:
+        self.failure = failure
+
+    def utcoffset(self, value: datetime | None) -> timedelta:
+        del value
+        raise self.failure
+
+    def dst(self, value: datetime | None) -> timedelta:
+        del value
+        return timedelta(0)
+
+    def tzname(self, value: datetime | None) -> str:
+        del value
+        return "throwing"
+
+
+class ReentrantThrowingTimezone(tzinfo):
+    def __init__(self) -> None:
+        self.calls = 0
+
+    def utcoffset(self, value: datetime | None) -> timedelta:
+        del value
+        self.calls += 1
+        if self.calls > 1:
+            raise TimeCallbackFailure("source time comparison failed")
+        return timedelta(0)
+
+    def dst(self, value: datetime | None) -> timedelta:
+        del value
+        return timedelta(0)
+
+    def tzname(self, value: datetime | None) -> str:
+        del value
+        return "reentrant"
+
+
+def _assess_prices(catalog: object, **changes: object) -> Any:
+    implementation = getattr(assessment_module, "assess_route_prices", None)
+    assert callable(implementation), "assess_route_prices interface is missing"
+    values: dict[str, object] = {
+        "provider": "openai",
+        "model": "gpt-5.6-sol",
+        "category": "llm",
+        "observed_at": NOW,
+    }
+    values.update(changes)
+    return implementation(catalog, **values)
+
+
+def _assess_fx(catalog: object, **changes: object) -> Any:
+    implementation = getattr(assessment_module, "assess_fx", None)
+    assert callable(implementation), "assess_fx interface is missing"
+    return implementation(catalog, observed_at=changes.get("observed_at", NOW))
+
+
+def _flat(
+    *,
+    version: str = "price-v1",
+    effective_at: datetime = NOW - timedelta(days=1),
+    expires_at: datetime = NOW + timedelta(days=1),
+    digest: str = "a" * 64,
+) -> PriceRecord:
+    return PriceRecord(
+        provider="openai",
+        model="gpt-5.6-sol",
+        category="llm",
+        native_currency="USD",
+        input_micro_usd_per_million=4_000_000,
+        output_micro_usd_per_million=20_000_000,
+        audio_micro_usd_per_minute=0,
+        web_search_micro_usd_per_call=0,
+        primary_accounting_basis="provider_reported_exact",
+        missing_evidence_policy="freeze_unknown_overage",
+        pricing_version=version,
+        effective_at=effective_at,
+        expires_at=expires_at,
+        source_url="https://developers.openai.com/api/docs/models/gpt-5.6-sol",
+        source_sha256=digest,
+    )
+
+
+def _fx(
+    *,
+    effective_at: datetime = NOW - timedelta(days=1),
+    expires_at: datetime = NOW + timedelta(days=1),
+) -> FxRecord:
+    return FxRecord(
+        micros_sgd_per_usd=1_500_000,
+        fx_version="fx-v1",
+        effective_at=effective_at,
+        expires_at=expires_at,
+        source="owner_policy",
+        source_sha256="e" * 64,
+    )
+
+
+def _catalog(*prices: PriceRecord, fx: FxRecord | None = None) -> PriceCatalog:
+    return PriceCatalog(prices=prices, fx=_fx() if fx is None else fx)
+
+
+def _assert_no_price_metadata(result: Any, state: str) -> None:
+    assert (result.state, result.records, result.next_change_at) == (state, (), None)
+
+
+def _assert_no_fx_metadata(result: Any, state: str) -> None:
+    assert (result.state, result.record, result.next_change_at) == (state, None, None)
+
+
+def _price_view(result: Any) -> OwnerPriceEvidenceView:
+    record = result.records[0] if result.records else None
+    return OwnerPriceEvidenceView.model_validate(
+        {
+            "state": result.state,
+            "pricing_version": None if record is None else record.pricing_version,
+            "effective_at": None if record is None else record.effective_at,
+            "expires_at": None if record is None else record.expires_at,
+            "source_sha256": None if record is None else record.source_sha256,
+        }
+    )
+
+
+def _fx_view(result: Any) -> OwnerFxEvidenceView:
+    record = result.record
+    return OwnerFxEvidenceView.model_validate(
+        {
+            "state": result.state,
+            "fx_version": None if record is None else record.fx_version,
+            "effective_at": None if record is None else record.effective_at,
+            "expires_at": None if record is None else record.expires_at,
+            "source_sha256": None if record is None else record.source_sha256,
+            "micros_sgd_per_usd": None if record is None else record.micros_sgd_per_usd,
+        }
+    )
+
+
+def test_real_openai_routes_retain_their_three_distinct_source_digests() -> None:
+    catalog = PriceCatalog.load(
+        Path("config/providers/prices/openai-2026-08-27.yaml"),
+        Path("config/providers/fx/bootstrap-safety-factor-2026-08-27.yaml"),
+    )
+
+    results = (
+        _assess_prices(catalog),
+        _assess_prices(catalog, model="gpt-transcribe", category="stt"),
+        _assess_prices(catalog, model="tts-1", category="tts"),
+    )
+
+    assert [result.state for result in results] == ["current", "current", "current"]
+    assert [result.records[0].source_sha256 for result in results] == [
+        "c028e5b0700e60f80e0f5bdb59bc9653e3c3543d5436287d5337f7488d62dafa",
+        "4682df2d8f9ccee74d7b983ae891ca1daa11b0ab7a413d200e5710c1166b1648",
+        "0ec6885e9e7b8efeff2a66784f6d7e490a85a97ff85eeb26a7b375b9962bed89",
+    ]
+
+
+def test_missing_route_and_missing_fx_are_independent() -> None:
+    catalog = PriceCatalog(prices=(), fx=None)
+
+    _assert_no_price_metadata(_assess_prices(catalog), "missing")
+    _assert_no_fx_metadata(_assess_fx(catalog), "missing")
+
+
+def test_current_schedule_reuses_catalog_selection_and_reports_expiry() -> None:
+    catalog = _catalog(_flat())
+    result = _assess_prices(catalog)
+
+    assert result.state == "current"
+    assert result.records == catalog.current_prices("openai", "gpt-5.6-sol", "llm", NOW)
+    assert result.next_change_at == NOW + timedelta(days=1)
+
+
+def test_bounded_unicode_version_and_fx_source_are_valid_catalog_text() -> None:
+    price = replace(_flat(), pricing_version="價格-v1")
+    fx = replace(_fx(), fx_version="匯率-v1", source="擁有者政策")
+    catalog = _catalog(price, fx=fx)
+
+    assert _assess_prices(catalog).state == "current"
+    assert _assess_fx(catalog).state == "current"
+
+
+def test_control_characters_in_bounded_catalog_text_are_invalid() -> None:
+    price = replace(_flat(), pricing_version="price\nversion")
+    _assert_no_price_metadata(_assess_prices(_catalog(price)), "invalid")
+
+    fx = replace(_fx(), source="owner\x7fpolicy")
+    _assert_no_fx_metadata(_assess_fx(_catalog(_flat(), fx=fx)), "invalid")
+
+
+@pytest.mark.parametrize("control", ("\x00", "\x1f", "\x7f", "\x85", "\x9f"))
+def test_price_version_controls_never_reach_strict_get_view(control: str) -> None:
+    price_result = _assess_prices(
+        _catalog(replace(_flat(), pricing_version=f"price{control}version"))
+    )
+
+    assert _price_view(price_result).state == "invalid"
+
+
+@pytest.mark.parametrize("control", ("\x00", "\x1f", "\x7f", "\x85", "\x9f"))
+def test_fx_version_controls_never_reach_strict_get_view(control: str) -> None:
+    fx_result = _assess_fx(_catalog(_flat(), fx=replace(_fx(), fx_version=f"fx{control}version")))
+
+    assert _fx_view(fx_result).state == "invalid"
+
+
+def test_zero_price_digest_never_reaches_strict_get_view() -> None:
+    price_result = _assess_prices(_catalog(_flat(digest="0" * 64)))
+
+    assert _price_view(price_result).state == "invalid"
+
+
+def test_zero_fx_digest_never_reaches_strict_get_view() -> None:
+    fx_result = _assess_fx(_catalog(_flat(), fx=replace(_fx(), source_sha256="0" * 64)))
+
+    assert _fx_view(fx_result).state == "invalid"
+
+
+def test_nonzero_digest_boundary_remains_current_and_projectable() -> None:
+    digest = "0" * 63 + "1"
+    price_result = _assess_prices(_catalog(_flat(digest=digest)))
+    fx_result = _assess_fx(_catalog(_flat(), fx=replace(_fx(), source_sha256=digest)))
+
+    assert _price_view(price_result).state == "current"
+    assert _fx_view(fx_result).state == "current"
+
+
+def test_different_current_schedules_are_ambiguous_without_metadata() -> None:
+    catalog = _catalog(_flat(), _flat(version="price-v2", digest="b" * 64))
+
+    _assert_no_price_metadata(_assess_prices(catalog), "ambiguous")
+
+
+def test_future_overlap_start_is_the_current_schedules_next_change() -> None:
+    future_start = NOW + timedelta(hours=1)
+    catalog = _catalog(
+        _flat(expires_at=NOW + timedelta(days=2)),
+        _flat(
+            version="price-v2",
+            effective_at=future_start,
+            expires_at=NOW + timedelta(days=3),
+            digest="b" * 64,
+        ),
+    )
+
+    result = _assess_prices(catalog)
+
+    assert result.state == "current"
+    assert result.records == (_flat(expires_at=NOW + timedelta(days=2)),)
+    assert result.next_change_at == future_start
+    _assert_no_price_metadata(
+        _assess_prices(catalog, observed_at=future_start),
+        "ambiguous",
+    )
+
+
+def test_unique_earliest_future_schedule_is_not_yet_valid() -> None:
+    earliest = _flat(
+        version="future-1",
+        effective_at=NOW + timedelta(hours=1),
+        expires_at=NOW + timedelta(days=1),
+    )
+    later = _flat(
+        version="future-2",
+        effective_at=NOW + timedelta(hours=2),
+        expires_at=NOW + timedelta(days=2),
+        digest="b" * 64,
+    )
+
+    result = _assess_prices(_catalog(later, earliest))
+
+    assert (result.state, result.records, result.next_change_at) == (
+        "not_yet_valid",
+        (earliest,),
+        earliest.effective_at,
+    )
+
+
+def test_unique_latest_expired_schedule_is_stale() -> None:
+    earlier = _flat(
+        version="old-1",
+        effective_at=NOW - timedelta(days=4),
+        expires_at=NOW - timedelta(days=3),
+    )
+    latest = _flat(
+        version="old-2",
+        effective_at=NOW - timedelta(days=2),
+        expires_at=NOW - timedelta(days=1),
+        digest="b" * 64,
+    )
+
+    result = _assess_prices(_catalog(earlier, latest))
+
+    assert (result.state, result.records, result.next_change_at) == ("stale", (latest,), None)
+
+
+@pytest.mark.parametrize("temporal", ("future", "expired"))
+def test_equal_temporal_candidates_are_ambiguous(temporal: str) -> None:
+    if temporal == "future":
+        start, end = NOW + timedelta(hours=1), NOW + timedelta(days=1)
+    else:
+        start, end = NOW - timedelta(days=2), NOW - timedelta(days=1)
+    catalog = _catalog(
+        _flat(version="one", effective_at=start, expires_at=end),
+        _flat(version="two", effective_at=start, expires_at=end, digest="b" * 64),
+    )
+
+    _assert_no_price_metadata(_assess_prices(catalog), "ambiguous")
+
+
+def test_current_fx_reuses_catalog_selection_and_temporal_states_are_exact() -> None:
+    current = _catalog(_flat())
+    result = _assess_fx(current)
+    assert (result.state, result.record, result.next_change_at) == (
+        "current",
+        current.current_fx(NOW),
+        NOW + timedelta(days=1),
+    )
+
+    future_fx = _fx(
+        effective_at=NOW + timedelta(microseconds=1), expires_at=NOW + timedelta(days=1)
+    )
+    result = _assess_fx(_catalog(_flat(), fx=future_fx))
+    assert (result.state, result.record, result.next_change_at) == (
+        "not_yet_valid",
+        future_fx,
+        future_fx.effective_at,
+    )
+
+    stale_fx = _fx(effective_at=NOW - timedelta(days=2), expires_at=NOW)
+    result = _assess_fx(_catalog(_flat(), fx=stale_fx))
+    assert (result.state, result.record, result.next_change_at) == ("stale", stale_fx, None)
+
+
+@pytest.mark.parametrize(
+    ("field", "value"),
+    (
+        ("input_micro_usd_per_million", True),
+        ("tier_min_input_tokens", False),
+        ("pricing_version", ""),
+        ("effective_at", datetime(2026, 9, 20, 12, 0)),
+        ("source_url", "https://example.com:not-a-port"),
+    ),
+)
+def test_tampered_price_primitive_or_timestamp_is_invalid(field: str, value: object) -> None:
+    row = _flat()
+    object.__setattr__(row, field, value)
+
+    _assert_no_price_metadata(_assess_prices(_catalog(row)), "invalid")
+
+
+def test_tampered_catalog_tuple_or_tier_schedule_is_invalid() -> None:
+    catalog = _catalog(_flat())
+    object.__setattr__(catalog, "prices", [_flat()])
+    _assert_no_price_metadata(_assess_prices(catalog), "invalid")
+
+    source = PriceCatalog.load_many(
+        (Path("config/providers/prices/qwen3.7-plus-sg-2026-09-05.yaml"),),
+        Path("config/providers/fx/bootstrap-safety-factor-2026-08-27.yaml"),
+    )
+    object.__setattr__(source.prices[1], "tier_min_input_tokens", 256_002)
+    _assert_no_price_metadata(_assess_prices(source), "invalid")
+
+
+def test_partially_uninitialized_price_catalog_is_invalid_not_an_attribute_error() -> None:
+    row = _flat()
+    object.__delattr__(row, "source_sha256")
+    catalog = object.__new__(PriceCatalog)
+    object.__setattr__(catalog, "prices", (row,))
+    object.__setattr__(catalog, "fx", _fx())
+
+    _assert_no_price_metadata(_assess_prices(catalog), "invalid")
+
+
+@pytest.mark.parametrize(
+    ("field", "value"),
+    (
+        ("micros_sgd_per_usd", True),
+        ("fx_version", ""),
+        ("source_sha256", "f"),
+        ("expires_at", datetime(2026, 9, 22, 12, 0)),
+    ),
+)
+def test_tampered_fx_is_invalid(field: str, value: object) -> None:
+    fx = _fx()
+    object.__setattr__(fx, field, value)
+    catalog = _catalog(_flat(), fx=fx)
+
+    _assert_no_fx_metadata(_assess_fx(catalog), "invalid")
+
+
+def test_partially_uninitialized_fx_and_catalog_are_invalid() -> None:
+    fx = _fx()
+    object.__delattr__(fx, "source")
+    _assert_no_fx_metadata(_assess_fx(_catalog(_flat(), fx=fx)), "invalid")
+
+    catalog = object.__new__(PriceCatalog)
+    _assert_no_fx_metadata(_assess_fx(catalog), "invalid")
+
+
+def test_throwing_source_time_callbacks_are_invalid_including_reentry() -> None:
+    price = _flat()
+    price_catalog = _catalog(price)
+    object.__setattr__(
+        price,
+        "effective_at",
+        datetime(2026, 9, 20, tzinfo=ThrowingTimezone(TimeCallbackFailure("price time failed"))),
+    )
+    _assert_no_price_metadata(_assess_prices(price_catalog), "invalid")
+
+    reentrant = _flat()
+    reentrant_catalog = _catalog(reentrant)
+    object.__setattr__(
+        reentrant,
+        "effective_at",
+        datetime(2026, 9, 20, tzinfo=ReentrantThrowingTimezone()),
+    )
+    _assert_no_price_metadata(_assess_prices(reentrant_catalog), "invalid")
+
+    fx = _fx()
+    object.__setattr__(
+        fx,
+        "effective_at",
+        datetime(2026, 9, 20, tzinfo=ThrowingTimezone(TimeCallbackFailure("FX time failed"))),
+    )
+    _assert_no_fx_metadata(_assess_fx(_catalog(_flat(), fx=fx)), "invalid")
+
+
+def test_throwing_caller_time_callbacks_are_argument_errors() -> None:
+    observed_at = datetime(
+        2026,
+        9,
+        21,
+        tzinfo=ThrowingTimezone(TimeCallbackFailure("caller time failed")),
+    )
+    with pytest.raises(TypeError, match="catalog assessment arguments invalid"):
+        _assess_prices(_catalog(_flat()), observed_at=observed_at)
+    with pytest.raises(TypeError, match="catalog assessment arguments invalid"):
+        _assess_fx(_catalog(_flat()), observed_at=observed_at)
+
+
+def test_time_control_flow_is_never_swallowed() -> None:
+    observed_at = datetime(
+        2026,
+        9,
+        21,
+        tzinfo=ThrowingTimezone(TimeControlFlow("caller control flow")),
+    )
+    with pytest.raises(TimeControlFlow, match="caller control flow"):
+        _assess_prices(_catalog(_flat()), observed_at=observed_at)
+
+    price = _flat()
+    catalog = _catalog(price)
+    object.__setattr__(
+        price,
+        "effective_at",
+        datetime(
+            2026,
+            9,
+            20,
+            tzinfo=ThrowingTimezone(TimeControlFlow("source control flow")),
+        ),
+    )
+    with pytest.raises(TimeControlFlow, match="source control flow"):
+        _assess_prices(catalog)
+
+
+@pytest.mark.parametrize(
+    "changes",
+    (
+        {"provider": True},
+        {"model": None},
+        {"category": "unknown"},
+        {"observed_at": "2026-09-21T12:00:00.000000Z"},
+        {"observed_at": datetime(2026, 9, 21, 12, 0)},
+    ),
+)
+def test_price_caller_types_are_argument_errors(changes: dict[str, object]) -> None:
+    with pytest.raises(TypeError, match="catalog assessment arguments invalid"):
+        _assess_prices(_catalog(_flat()), **changes)
+
+
+@pytest.mark.parametrize(
+    "changes",
+    (
+        {"provider": "qwen", "model": "qwen3.7-plus", "category": "llm"},
+        {"provider": "openai", "model": "gpt-transcribe", "category": "llm"},
+        {"provider": "openai", "model": "gpt-5.6-sol", "category": "web_search"},
+    ),
+)
+def test_only_three_configured_price_routes_are_public_arguments(
+    changes: dict[str, object],
+) -> None:
+    with pytest.raises(TypeError, match="catalog assessment arguments invalid"):
+        _assess_prices(_catalog(_flat()), **changes)
+
+
+def test_fx_caller_time_type_is_an_argument_error() -> None:
+    with pytest.raises(TypeError, match="catalog assessment arguments invalid"):
+        _assess_fx(_catalog(_flat()), observed_at=True)
