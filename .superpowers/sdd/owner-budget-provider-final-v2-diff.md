# owner-budget-provider incremental review final-v2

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

## apps/core/src/tuntun_core/api/provider_budget_read_dtos.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/core/src/tuntun_core/api/provider_budget_read_dtos.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/provider_budget_read_dtos.py
index e69de29..a16301c 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/core/src/tuntun_core/api/provider_budget_read_dtos.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/provider_budget_read_dtos.py
@@ -0,0 +1,550 @@
+from __future__ import annotations
+
+from datetime import datetime, timedelta
+from typing import Annotated, Final, Literal, Self
+from zoneinfo import ZoneInfo
+
+from pydantic import AfterValidator, AwareDatetime, Field, model_validator
+from tuntun_core.api.dtos import OwnerApiModel
+
+_HEX_SHA256_PATTERN: Final = r"^[0-9a-f]{64}$"
+_MODEL_SLUG_PATTERN: Final = r"^[A-Za-z0-9_.:-]+$"
+_VERSION_PATTERN: Final = r"^[^\x00-\x1f\x7f-\x9f]+$"
+_MAX_REVIEW_LIFETIME: Final = timedelta(days=90)
+_MAX_PROVIDER_HARD_LIMIT_MICROS_USD: Final = 100_000_000
+_MAX_FX_MICROS_SGD_PER_USD: Final = 10_000_000
+_MAX_LOCAL_HARD_LIMIT_MICROS_SGD: Final = 150_000_000
+_MAX_AGGREGATE_MICROS_SGD: Final = 9_000_000_000_000_000
+_SINGAPORE: Final = ZoneInfo("Asia/Singapore")
+
+type ReviewState = Literal[
+    "missing",
+    "invalid",
+    "not_yet_valid",
+    "stale",
+    "not_covered",
+    "unavailable",
+    "drifted",
+    "current",
+]
+type PriceState = Literal[
+    "current",
+    "missing",
+    "stale",
+    "not_yet_valid",
+    "ambiguous",
+    "invalid",
+]
+type FxState = Literal["current", "missing", "stale", "not_yet_valid", "invalid"]
+type ActivationState = Literal["current", "missing", "unavailable", "not_required"]
+type ProviderRouteAvailability = Literal["ready", "blocked", "unavailable"]
+type ProviderAvailability = Literal["ready", "blocked", "disabled", "unavailable"]
+type AccountingState = Literal["recorded", "unknown", "unavailable"]
+type BudgetState = Literal["ok", "soft_warning", "hard_stopped", "unavailable"]
+type FreezeState = Literal["none", "present", "invalid", "unavailable"]
+type FreezeReasonCode = Literal[
+    "provider_usage_partial_unknown_overage",
+    "provider_usage_missing_unknown_overage",
+    "provider_usage_out_of_range_unknown_overage",
+    "budget_total_missing_unknown_overage",
+    "budget_total_invalid_unknown_overage",
+    "hard_cap_actual_exceeded",
+    "estimate_overrun",
+    "privacy_shield",
+    "deployment_lifecycle",
+]
+type ProviderPurpose = Literal["cloud_stt", "cloud_reasoning", "cloud_tts"]
+type ProviderCategory = Literal["stt", "llm", "tts"]
+
+
+def _require_utc(value: datetime) -> datetime:
+    if value.utcoffset() != timedelta(0):
+        raise ValueError("timestamp must be UTC")
+    return value
+
+
+def _require_nonzero_digest(value: str) -> str:
+    if value == "0" * 64:
+        raise ValueError("digest must not be all zeroes")
+    return value
+
+
+type UtcDatetime = Annotated[AwareDatetime, AfterValidator(_require_utc)]
+type HexSha256 = Annotated[
+    str,
+    Field(pattern=_HEX_SHA256_PATTERN),
+    AfterValidator(_require_nonzero_digest),
+]
+type Version = Annotated[
+    str,
+    Field(min_length=1, max_length=128, pattern=_VERSION_PATTERN),
+]
+type ModelSlug = Annotated[
+    str,
+    Field(min_length=1, max_length=128, pattern=_MODEL_SLUG_PATTERN),
+]
+type AggregateMicrosSgd = Annotated[int, Field(ge=0, le=_MAX_AGGREGATE_MICROS_SGD)]
+
+
+class OwnerReviewEvidenceView(OwnerApiModel):
+    state: ReviewState
+    reviewed_at: UtcDatetime | None
+    expires_at: UtcDatetime | None
+    source_sha256: HexSha256 | None
+    dashboard_sha256: HexSha256 | None
+    hard_limit_micros_usd: (
+        Annotated[
+            int,
+            Field(ge=1, le=_MAX_PROVIDER_HARD_LIMIT_MICROS_USD),
+        ]
+        | None
+    )
+
+    @model_validator(mode="after")
+    def evidence_matches_state(self) -> Self:
+        values = (
+            self.reviewed_at,
+            self.expires_at,
+            self.source_sha256,
+            self.dashboard_sha256,
+            self.hard_limit_micros_usd,
+        )
+        if self.state in {"missing", "invalid"}:
+            if any(value is not None for value in values):
+                raise ValueError("missing or invalid review evidence must be absent")
+            return self
+        if any(value is None for value in values):
+            raise ValueError("review evidence must be complete")
+        if self.reviewed_at is None or self.expires_at is None:
+            raise ValueError("review evidence must be complete")
+        lifetime = self.expires_at - self.reviewed_at
+        if lifetime <= timedelta(0):
+            raise ValueError("reviewed_at must be before expires_at")
+        if lifetime > _MAX_REVIEW_LIFETIME:
+            raise ValueError("review evidence lifetime must not exceed 90 days")
+        return self
+
+
+class OwnerPriceEvidenceView(OwnerApiModel):
+    state: PriceState
+    pricing_version: Version | None
+    effective_at: UtcDatetime | None
+    expires_at: UtcDatetime | None
+    source_sha256: HexSha256 | None
+
+    @model_validator(mode="after")
+    def evidence_matches_state(self) -> Self:
+        values = (
+            self.pricing_version,
+            self.effective_at,
+            self.expires_at,
+            self.source_sha256,
+        )
+        if self.state in {"missing", "ambiguous", "invalid"}:
+            if any(value is not None for value in values):
+                raise ValueError("missing, ambiguous or invalid price evidence must be absent")
+            return self
+        if any(value is None for value in values):
+            raise ValueError("price evidence must be complete")
+        if self.effective_at is None or self.expires_at is None:
+            raise ValueError("price evidence must be complete")
+        if self.effective_at >= self.expires_at:
+            raise ValueError("price effective_at must be before expires_at")
+        return self
+
+
+class OwnerFxEvidenceView(OwnerApiModel):
+    state: FxState
+    fx_version: Version | None
+    effective_at: UtcDatetime | None
+    expires_at: UtcDatetime | None
+    source_sha256: HexSha256 | None
+    micros_sgd_per_usd: (
+        Annotated[
+            int,
+            Field(ge=1, le=_MAX_FX_MICROS_SGD_PER_USD),
+        ]
+        | None
+    )
+
+    @model_validator(mode="after")
+    def evidence_matches_state(self) -> Self:
+        values = (
+            self.fx_version,
+            self.effective_at,
+            self.expires_at,
+            self.source_sha256,
+            self.micros_sgd_per_usd,
+        )
+        if self.state in {"missing", "invalid"}:
+            if any(value is not None for value in values):
+                raise ValueError("missing or invalid FX evidence must be absent")
+            return self
+        if any(value is None for value in values):
+            raise ValueError("FX evidence must be complete")
+        if self.effective_at is None or self.expires_at is None:
+            raise ValueError("FX evidence must be complete")
+        if self.effective_at >= self.expires_at:
+            raise ValueError("FX effective_at must be before expires_at")
+        return self
+
+
+class OwnerActivationEvidenceView(OwnerApiModel):
+    state: ActivationState
+    issued_at: UtcDatetime | None
+    expires_at: UtcDatetime | None
+
+    @model_validator(mode="after")
+    def evidence_matches_state(self) -> Self:
+        if self.state == "current":
+            if self.issued_at is None or self.expires_at is None:
+                raise ValueError("current activation requires complete evidence")
+            if self.issued_at >= self.expires_at:
+                raise ValueError("activation issued_at must be before expires_at")
+            return self
+        if self.issued_at is not None or self.expires_at is not None:
+            raise ValueError("non-current activation evidence must be absent")
+        return self
+
+
+_ROUTE_BY_PURPOSE: Final[dict[str, tuple[str, str]]] = {
+    "cloud_stt": ("stt", "gpt-transcribe"),
+    "cloud_reasoning": ("llm", "gpt-5.6-sol"),
+    "cloud_tts": ("tts", "tts-1"),
+}
+
+
+class OwnerProviderRouteView(OwnerApiModel):
+    purpose: ProviderPurpose
+    category: ProviderCategory
+    model: ModelSlug
+    availability: ProviderRouteAvailability
+    review_state: ReviewState
+    pricing: OwnerPriceEvidenceView
+    activation: OwnerActivationEvidenceView
+
+    @model_validator(mode="after")
+    def route_is_frozen_and_locally_consistent(self) -> Self:
+        if (self.category, self.model) != _ROUTE_BY_PURPOSE[self.purpose]:
+            raise ValueError("route is outside the frozen OpenAI route matrix")
+        if self.purpose == "cloud_reasoning":
+            if self.activation.state != "not_required":
+                raise ValueError("reasoning activation must be not_required")
+        elif self.activation.state == "not_required":
+            raise ValueError("speech activation cannot be not_required")
+
+        unavailable = self.review_state == "unavailable" or self.activation.state == "unavailable"
+        locally_ready = (
+            self.review_state == "current"
+            and self.pricing.state == "current"
+            and self.activation.state in {"current", "not_required"}
+        )
+        if unavailable and self.availability != "unavailable":
+            raise ValueError("unverifiable route evidence requires unavailable availability")
+        if self.availability == "unavailable" and not unavailable:
+            raise ValueError("unavailable route requires unverifiable identity or activation")
+        if self.availability == "ready" and not locally_ready:
+            raise ValueError("ready route requires current local evidence")
+        return self
+
+
+class OwnerProviderView(OwnerApiModel):
+    provider: Literal["openai", "qwen"]
+    configuration_enabled: bool | None
+    toggle_supported: bool
+    availability: ProviderAvailability
+    review: OwnerReviewEvidenceView | None
+    routes: Annotated[tuple[OwnerProviderRouteView, ...], Field(max_length=3)]
+    updated_at: None
+
+    @model_validator(mode="after")
+    def provider_shape_and_aggregate_are_exact(self) -> Self:
+        if self.provider == "qwen":
+            if (
+                self.configuration_enabled is None
+                or not self.toggle_supported
+                or self.review is not None
+                or self.routes
+            ):
+                raise ValueError("Qwen exposes only its configured toggle state")
+            expected = "unavailable" if self.configuration_enabled else "disabled"
+            if self.availability != expected:
+                raise ValueError("Qwen availability must match configuration")
+            return self
+
+        if self.configuration_enabled is not None or self.toggle_supported or self.review is None:
+            raise ValueError("OpenAI configuration and review shape is fixed")
+        matrix = tuple((route.purpose, route.category, route.model) for route in self.routes)
+        if matrix != (
+            ("cloud_stt", "stt", "gpt-transcribe"),
+            ("cloud_reasoning", "llm", "gpt-5.6-sol"),
+            ("cloud_tts", "tts", "tts-1"),
+        ):
+            raise ValueError("provider routes must match the frozen OpenAI route matrix")
+        review_precedence = (
+            "invalid",
+            "drifted",
+            "unavailable",
+            "missing",
+            "not_covered",
+            "not_yet_valid",
+            "stale",
+            "current",
+        )
+        aggregate_review = next(
+            state
+            for state in review_precedence
+            if any(route.review_state == state for route in self.routes)
+        )
+        if self.review.state != aggregate_review:
+            raise ValueError("OpenAI review evidence must match route review aggregate")
+        route_states = tuple(route.availability for route in self.routes)
+        expected = (
+            "ready"
+            if all(state == "ready" for state in route_states)
+            else "unavailable"
+            if "unavailable" in route_states
+            else "blocked"
+        )
+        if self.availability != expected:
+            raise ValueError("OpenAI availability must match route aggregate")
+        return self
+
+
+def _require_temporal_state(
+    *,
+    state: str,
+    starts_at: datetime | None,
+    expires_at: datetime | None,
+    generated_at: datetime,
+    label: str,
+) -> None:
+    if starts_at is None or expires_at is None:
+        return
+    if state == "not_yet_valid":
+        if starts_at <= generated_at:
+            raise ValueError(f"not_yet_valid {label} must start after generated_at")
+    elif state == "stale":
+        if expires_at > generated_at:
+            raise ValueError(f"stale {label} must expire by generated_at")
+    elif not (starts_at <= generated_at < expires_at):
+        raise ValueError(f"current {label} interval must contain generated_at")
+
+
+class OwnerProviderListView(OwnerApiModel):
+    generated_at: UtcDatetime
+    runtime_identity_observed_at: UtcDatetime | None
+    fx: OwnerFxEvidenceView
+    providers: Annotated[tuple[OwnerProviderView, ...], Field(min_length=1, max_length=2)]
+
+    @model_validator(mode="after")
+    def provider_set_and_evidence_are_coherent(self) -> Self:
+        if tuple(provider.provider for provider in self.providers) not in {
+            ("openai",),
+            ("openai", "qwen"),
+        }:
+            raise ValueError("provider list must contain OpenAI and optional Qwen exactly once")
+        if (
+            self.runtime_identity_observed_at is not None
+            and self.runtime_identity_observed_at > self.generated_at
+        ):
+            raise ValueError("runtime identity observation cannot follow generation")
+        _require_temporal_state(
+            state=self.fx.state,
+            starts_at=self.fx.effective_at,
+            expires_at=self.fx.expires_at,
+            generated_at=self.generated_at,
+            label="FX",
+        )
+        openai = self.providers[0]
+        if openai.review is None:
+            raise ValueError("OpenAI review evidence is required")
+        if self.runtime_identity_observed_at is None and any(
+            route.review_state in {"current", "drifted"} for route in openai.routes
+        ):
+            raise ValueError("current or drifted review requires runtime identity observation")
+        _require_temporal_state(
+            state=openai.review.state,
+            starts_at=openai.review.reviewed_at,
+            expires_at=openai.review.expires_at,
+            generated_at=self.generated_at,
+            label="review",
+        )
+        structural_review_states = {"missing", "invalid", "not_yet_valid", "stale"}
+        route_review_states = tuple(route.review_state for route in openai.routes)
+        if openai.review.state in structural_review_states:
+            if any(state != openai.review.state for state in route_review_states):
+                raise ValueError("structural route review states must match shared review evidence")
+        elif any(state in structural_review_states for state in route_review_states):
+            raise ValueError("current-interval route review states cannot be structurally stale")
+        for route in openai.routes:
+            _require_temporal_state(
+                state=route.pricing.state,
+                starts_at=route.pricing.effective_at,
+                expires_at=route.pricing.expires_at,
+                generated_at=self.generated_at,
+                label="price",
+            )
+            if route.activation.state == "current" and not (
+                route.activation.issued_at is not None
+                and route.activation.expires_at is not None
+                and route.activation.issued_at <= self.generated_at < route.activation.expires_at
+            ):
+                raise ValueError("current activation interval must contain generated_at")
+            unavailable = (
+                route.review_state == "unavailable" or route.activation.state == "unavailable"
+            )
+            ready = (
+                route.review_state == "current"
+                and route.pricing.state == "current"
+                and self.fx.state == "current"
+                and route.activation.state in {"current", "not_required"}
+            )
+            expected = "unavailable" if unavailable else "ready" if ready else "blocked"
+            if route.availability != expected:
+                raise ValueError(f"{expected} route availability must match FX and route evidence")
+        return self
+
+
+class OwnerBudgetFreezeView(OwnerApiModel):
+    state: FreezeState
+    reason_code: FreezeReasonCode | None
+    recorded_at: UtcDatetime | None
+
+    @model_validator(mode="after")
+    def evidence_matches_state(self) -> Self:
+        if self.state == "present":
+            if self.reason_code is None or self.recorded_at is None:
+                raise ValueError("present freeze evidence must be complete")
+        elif self.reason_code is not None or self.recorded_at is not None:
+            raise ValueError("non-present freeze evidence must be absent")
+        return self
+
+
+class OwnerBudgetView(OwnerApiModel):
+    generated_at: UtcDatetime
+    month_key: Annotated[str, Field(pattern=r"^[0-9]{4}-(?:0[1-9]|1[0-2])$")]
+    timezone: Literal["Asia/Singapore"]
+    soft_limit_micros_sgd: Annotated[int, Field(ge=0, le=_MAX_LOCAL_HARD_LIMIT_MICROS_SGD)]
+    hard_limit_micros_sgd: Annotated[int, Field(ge=0, le=_MAX_LOCAL_HARD_LIMIT_MICROS_SGD)]
+    spent_micros_sgd: AggregateMicrosSgd | None
+    reserved_micros_sgd: AggregateMicrosSgd | None
+    projected_micros_sgd: AggregateMicrosSgd | None
+    accounting_state: AccountingState
+    freeze: OwnerBudgetFreezeView
+    state: BudgetState
+    provider_review_state: ReviewState
+    pricing_state: PriceState
+    updated_at: None
+
+    @model_validator(mode="after")
+    def totals_and_state_are_consistent(self) -> Self:
+        if self.soft_limit_micros_sgd > self.hard_limit_micros_sgd:
+            raise ValueError("soft limit cannot exceed hard limit")
+        expected_month = self.generated_at.astimezone(_SINGAPORE).strftime("%Y-%m")
+        if self.month_key != expected_month:
+            raise ValueError("month_key must match generated_at in Asia/Singapore")
+        amounts = (
+            self.spent_micros_sgd,
+            self.reserved_micros_sgd,
+            self.projected_micros_sgd,
+        )
+        if self.accounting_state == "unavailable":
+            if any(amount is not None for amount in amounts):
+                raise ValueError("unavailable accounting must omit all amounts")
+        else:
+            if any(amount is None for amount in amounts):
+                raise ValueError("known accounting must include all amounts")
+            if (
+                self.spent_micros_sgd is None
+                or self.reserved_micros_sgd is None
+                or self.projected_micros_sgd is None
+            ):
+                raise ValueError("known accounting must include all amounts")
+            if self.spent_micros_sgd + self.reserved_micros_sgd != self.projected_micros_sgd:
+                raise ValueError("projected amount must exactly equal spent plus reserved")
+        if self.freeze.recorded_at is not None and self.freeze.recorded_at > self.generated_at:
+            raise ValueError("freeze recorded_at cannot follow generated_at")
+        unknown_overage_reasons = {
+            "provider_usage_partial_unknown_overage",
+            "provider_usage_missing_unknown_overage",
+            "provider_usage_out_of_range_unknown_overage",
+            "budget_total_missing_unknown_overage",
+            "budget_total_invalid_unknown_overage",
+        }
+        if (
+            self.freeze.state == "invalid"
+            or (
+                self.freeze.state == "present"
+                and self.freeze.reason_code in unknown_overage_reasons
+            )
+        ) and self.accounting_state == "recorded":
+            raise ValueError("invalid or unknown-overage freeze requires unknown accounting")
+
+        if self.freeze.state in {"present", "invalid"}:
+            expected_state = "hard_stopped"
+        elif (
+            self.freeze.state == "unavailable"
+            or self.accounting_state != "recorded"
+            or self.projected_micros_sgd is None
+        ):
+            expected_state = "unavailable"
+        elif self.projected_micros_sgd > self.hard_limit_micros_sgd:
+            expected_state = "hard_stopped"
+        elif self.provider_review_state != "current" or self.pricing_state != "current":
+            expected_state = "unavailable"
+        elif self.projected_micros_sgd > self.soft_limit_micros_sgd:
+            expected_state = "soft_warning"
+        else:
+            expected_state = "ok"
+        if self.state != expected_state:
+            if self.provider_review_state != "current":
+                raise ValueError("provider review state requires unavailable budget state")
+            if self.pricing_state != "current":
+                raise ValueError("pricing state requires unavailable budget state")
+            if self.freeze.state != "none":
+                raise ValueError("freeze state does not match budget state")
+            raise ValueError("budget state does not match accounting and limits")
+        return self
+
+
+OWNER_PROVIDER_BUDGET_READ_DTO_MODELS: Final[tuple[type[OwnerApiModel], ...]] = (
+    OwnerReviewEvidenceView,
+    OwnerPriceEvidenceView,
+    OwnerFxEvidenceView,
+    OwnerActivationEvidenceView,
+    OwnerProviderRouteView,
+    OwnerProviderView,
+    OwnerProviderListView,
+    OwnerBudgetFreezeView,
+    OwnerBudgetView,
+)
+
+__all__ = (
+    "AccountingState",
+    "ActivationState",
+    "BudgetState",
+    "FreezeReasonCode",
+    "FreezeState",
+    "FxState",
+    "HexSha256",
+    "ModelSlug",
+    "OWNER_PROVIDER_BUDGET_READ_DTO_MODELS",
+    "OwnerActivationEvidenceView",
+    "OwnerBudgetFreezeView",
+    "OwnerBudgetView",
+    "OwnerFxEvidenceView",
+    "OwnerPriceEvidenceView",
+    "OwnerProviderListView",
+    "OwnerProviderRouteView",
+    "OwnerProviderView",
+    "OwnerReviewEvidenceView",
+    "PriceState",
+    "ProviderAvailability",
+    "ProviderCategory",
+    "ProviderPurpose",
+    "ProviderRouteAvailability",
+    "ReviewState",
+    "UtcDatetime",
+    "Version",
+)

## apps/core/src/tuntun_core/api/route_contract.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/core/src/tuntun_core/api/route_contract.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/route_contract.py
index 933950a..cb471c8 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/core/src/tuntun_core/api/route_contract.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/route_contract.py
@@ -170,29 +170,29 @@ OWNER_API_V1_ROUTES: Final[tuple[OwnerApiRoute, ...]] = (
         "/approvals/{approval_id}/edit-approve",
         "ApprovalEditDecisionRequest",
         "ApprovalView",
     ),
     _route(
         "POST",
         "/approvals/{approval_id}/reject",
         "ApprovalDecisionRequest",
         "ApprovalView",
     ),
-    _route("GET", "/providers", "Empty", "ProviderListView"),
+    _route("GET", "/providers", "Empty", "OwnerProviderListView"),
     _route("PATCH", "/providers/{provider}", "ProviderPatchRequest", "ProviderView"),
     _route(
         "POST",
         "/providers/{provider}/review",
         "ProviderReviewRequest",
         "ProviderReviewView",
     ),
-    _route("GET", "/budget", "Empty", "BudgetView"),
+    _route("GET", "/budget", "Empty", "OwnerBudgetView"),
     _route("PATCH", "/budget", "BudgetPatchRequest", "BudgetView"),
     _route("GET", "/reachy", "Empty", "ReachyView"),
     _route(
         "POST",
         "/reachy/gestures/{gesture}/test",
         "GestureTestRequest",
         "AcceptedOperationView",
     ),
     _route("GET", "/offline", "Empty", "OfflineCapabilityView"),
     _route(

## apps/core/src/tuntun_core/api/owner_dto_registry.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/core/src/tuntun_core/api/owner_dto_registry.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/owner_dto_registry.py
index 65fa08b..149bc3b 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/core/src/tuntun_core/api/owner_dto_registry.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/owner_dto_registry.py
@@ -5,20 +5,21 @@ from dataclasses import dataclass
 from types import MappingProxyType
 from typing import Final, Literal
 
 from tuntun_core.api import (
     auth_dtos,
     identity_memory_dtos,
     lifecycle_dtos,
     operational_dtos,
     owner_admin_dtos,
     profile_consent_dtos,
+    provider_budget_read_dtos,
     search_dtos,
 )
 from tuntun_core.api.dtos import (
     DOMAIN_MUTATION_REQUEST_MODELS,
     PREEMPTIVE_PRIVACY_REQUEST_MODELS,
     AcceptedOperationView,
     BoundMutationRequest,
     OneTimeDownloadView,
     OwnerApiModel,
     PreemptivePrivacyMutationRequest,
@@ -384,20 +385,21 @@ _CONCRETE_DTO_MODEL_SOURCES: Final[tuple[tuple[type[OwnerApiModel], ...], ...]]
         OneTimeDownloadView,
     ),
     _owner_model_tuple(auth_dtos.AUTH_CREDENTIAL_ROUTE_MODELS),
     (
         auth_dtos.PasskeyAssertionApi,
         auth_dtos.PasskeyRegistrationApi,
     ),
     _owner_model_tuple(profile_consent_dtos.PROFILE_CONSENT_OWNER_DTO_MODELS),
     _owner_model_tuple(identity_memory_dtos.IDENTITY_MEMORY_PUBLIC_DTO_MODELS),
     _owner_model_tuple(owner_admin_dtos.OWNER_ADMIN_OWNER_DTO_MODELS),
+    _owner_model_tuple(provider_budget_read_dtos.OWNER_PROVIDER_BUDGET_READ_DTO_MODELS),
     _owner_model_tuple(search_dtos.SEARCH_OWNER_DTO_MODELS),
     _owner_model_tuple(operational_dtos.OPERATIONAL_OWNER_DTO_MODELS),
     _owner_model_tuple(lifecycle_dtos.LIFECYCLE_PUBLIC_DTO_MODELS),
 )
 
 OWNER_API_CONCRETE_DTO_MODELS, OWNER_API_CONCRETE_DTO_MODELS_BY_NAME = _unique_model_registry(
     _flatten_model_sources(_CONCRETE_DTO_MODEL_SOURCES)
 )
 
 _ROUTE_TARGET_NAMES: Final[tuple[str, ...]] = _route_target_names()

## apps/core/src/tuntun_core/api/owner_reads.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/core/src/tuntun_core/api/owner_reads.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/owner_reads.py
index 6689b41..a072afa 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/core/src/tuntun_core/api/owner_reads.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/owner_reads.py
@@ -28,34 +28,33 @@ from tuntun_core.api.lifecycle_dtos import (
 )
 from tuntun_core.api.operational_dtos import (
     AccessConfigView,
     OfflineCapabilityView,
     PrivacyView,
     ReachyView,
 )
 from tuntun_core.api.owner_admin_dtos import (
     ApprovalFilter,
     ApprovalListView,
-    BudgetView,
     OwnerSearchFilter,
     OwnerSearchView,
-    ProviderListView,
 )
 from tuntun_core.api.owner_auth import OwnerRequestContext, revalidate_owner_request_context
 from tuntun_core.api.profile_consent_dtos import (
     ConsentListView,
     ConsentView,
     OverviewView,
     ProfileFilter,
     ProfileListView,
     ProfileView,
 )
+from tuntun_core.api.provider_budget_read_dtos import OwnerBudgetView, OwnerProviderListView
 from tuntun_core.api.search_dtos import SearchStatusV1
 
 _CANONICAL_UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
 _RFC3339_QUERY = re.compile(
     r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
     r"(?:\.[0-9]{1,6})?(?:Z|[+-][0-9]{2}:[0-9]{2})$"
 )
 
 
 def _parse_canonical_uuid_path(value: object) -> UUID:
@@ -70,22 +69,22 @@ def _parse_canonical_uuid_path(value: object) -> UUID:
     return parsed
 
 
 type CanonicalUuidPath = Annotated[UUID, BeforeValidator(_parse_canonical_uuid_path)]
 type OpaqueMemoryHandlePath = Annotated[
     str,
     Field(min_length=16, max_length=128, pattern=r"^memh_v1_[A-Za-z0-9_]+$"),
 ]
 
 type OverviewReader = Callable[[OwnerRequestContext], Awaitable[OverviewView]]
-type ProviderListReader = Callable[[OwnerRequestContext], Awaitable[ProviderListView]]
-type BudgetReader = Callable[[OwnerRequestContext], Awaitable[BudgetView]]
+type ProviderListReader = Callable[[OwnerRequestContext], Awaitable[OwnerProviderListView]]
+type BudgetReader = Callable[[OwnerRequestContext], Awaitable[OwnerBudgetView]]
 type ReachyReader = Callable[[OwnerRequestContext], Awaitable[ReachyView]]
 type OfflineCapabilityReader = Callable[[OwnerRequestContext], Awaitable[OfflineCapabilityView]]
 type PrivacyReader = Callable[[OwnerRequestContext], Awaitable[PrivacyView]]
 type AccessConfigReader = Callable[[OwnerRequestContext], Awaitable[AccessConfigView]]
 type PasskeyListReader = Callable[[OwnerRequestContext], Awaitable[PasskeyListView]]
 type ProfileReader = Callable[[OwnerRequestContext, UUID], Awaitable[ProfileView]]
 type ConsentListReader = Callable[[OwnerRequestContext, UUID], Awaitable[ConsentListView]]
 type EnrollmentReader = Callable[[OwnerRequestContext, UUID], Awaitable[EnrollmentView]]
 type MemoryReader = Callable[[OwnerRequestContext, str], Awaitable[MemoryView]]
 type BackupListReader = Callable[[OwnerRequestContext, BackupFilter], Awaitable[BackupListView]]
@@ -126,24 +125,24 @@ class OwnerReadPorts:
     audit_list_reader: AuditListReader
 
     def __post_init__(self) -> None:
         for dependency in fields(self):
             if not callable(getattr(self, dependency.name)):
                 raise TypeError("owner read ports must be callable")
 
     async def overview(self, context: OwnerRequestContext) -> OverviewView:
         return await self.overview_reader(context)
 
-    async def providers(self, context: OwnerRequestContext) -> ProviderListView:
+    async def providers(self, context: OwnerRequestContext) -> OwnerProviderListView:
         return await self.provider_list_reader(context)
 
-    async def budget(self, context: OwnerRequestContext) -> BudgetView:
+    async def budget(self, context: OwnerRequestContext) -> OwnerBudgetView:
         return await self.budget_reader(context)
 
     async def reachy(self, context: OwnerRequestContext) -> ReachyView:
         return await self.reachy_reader(context)
 
     async def offline(self, context: OwnerRequestContext) -> OfflineCapabilityView:
         return await self.offline_capability_reader(context)
 
     async def privacy(self, context: OwnerRequestContext) -> PrivacyView:
         return await self.privacy_reader(context)

## apps/core/src/tuntun_core/api/routes/owner_reads.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/core/src/tuntun_core/api/routes/owner_reads.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/routes/owner_reads.py
index a11dd99..c12dac4 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/core/src/tuntun_core/api/routes/owner_reads.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/routes/owner_reads.py
@@ -23,26 +23,24 @@ from tuntun_core.api.lifecycle_dtos import (
 from tuntun_core.api.operational_dtos import (
     AccessConfigView,
     OfflineCapabilityView,
     PrivacyView,
     ReachyView,
 )
 from tuntun_core.api.owner_admin_dtos import (
     ApprovalFilter,
     ApprovalListView,
     ApprovalSummaryView,
-    BudgetView,
     OwnerConsoleCapabilitiesView,
     OwnerSearchFilter,
     OwnerSearchResultView,
     OwnerSearchView,
-    ProviderListView,
 )
 from tuntun_core.api.owner_auth import (
     OwnerRequestContext,
     owner_context,
     revalidate_owner_request_context,
 )
 from tuntun_core.api.owner_reads import (
     CanonicalUuidPath,
     OpaqueMemoryHandlePath,
     owner_read_ports_from_request,
@@ -55,20 +53,21 @@ from tuntun_core.api.owner_reads import (
     require_exact_owner_read_model,
 )
 from tuntun_core.api.profile_consent_dtos import (
     ConsentListView,
     OverviewView,
     ProfileFilter,
     ProfileListView,
     ProfileSummaryView,
     ProfileView,
 )
+from tuntun_core.api.provider_budget_read_dtos import OwnerBudgetView, OwnerProviderListView
 
 _OWNER_CONTEXT_DEPENDENCY = Depends(owner_context)
 
 
 class _ProfileFilterQuery(ProfileFilter):
     model_config = ConfigDict(strict=False)
 
 
 class _MemoryFilterQuery(MemoryFilter):
     model_config = ConfigDict(strict=False)
@@ -126,25 +125,25 @@ def register_owner_read_routes(app: FastAPI) -> None:
         request: Request,
         context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
     ) -> OverviewView:
         await reject_owner_read_request_authority(request)
         ports = owner_read_ports_from_request(request)
         return await require_exact_owner_read_model(request, ports.overview, context, OverviewView)
 
     async def providers(
         request: Request,
         context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
-    ) -> ProviderListView:
+    ) -> OwnerProviderListView:
         await reject_owner_read_request_authority(request)
         ports = owner_read_ports_from_request(request)
         return await require_exact_owner_read_model(
-            request, ports.providers, context, ProviderListView
+            request, ports.providers, context, OwnerProviderListView
         )
 
     async def capabilities(
         request: Request,
         context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
     ) -> OwnerConsoleCapabilitiesView:
         await reject_owner_read_request_authority(request)
         result = OwnerConsoleCapabilitiesView(
             access_mode=context.principal.access_mode,
             read_paths=_COMPOSED_READ_PATHS,
@@ -154,24 +153,24 @@ def register_owner_read_routes(app: FastAPI) -> None:
             owner_search_available=True,
             feature_manifest_available=False,
             generated_at=context.principal.authenticated_at,
         )
         await revalidate_owner_request_context(request, context)
         return result
 
     async def budget(
         request: Request,
         context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
-    ) -> BudgetView:
+    ) -> OwnerBudgetView:
         await reject_owner_read_request_authority(request)
         ports = owner_read_ports_from_request(request)
-        return await require_exact_owner_read_model(request, ports.budget, context, BudgetView)
+        return await require_exact_owner_read_model(request, ports.budget, context, OwnerBudgetView)
 
     async def reachy(
         request: Request,
         context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
     ) -> ReachyView:
         await reject_owner_read_request_authority(request)
         ports = owner_read_ports_from_request(request)
         return await require_exact_owner_read_model(request, ports.reachy, context, ReachyView)
 
     async def offline(
@@ -384,35 +383,35 @@ def register_owner_read_routes(app: FastAPI) -> None:
         "/api/v1/overview",
         overview,
         methods=["GET"],
         response_model=OverviewView,
         name="owner_reads.overview",
     )
     app.add_api_route(
         "/api/v1/providers",
         providers,
         methods=["GET"],
-        response_model=ProviderListView,
+        response_model=OwnerProviderListView,
         name="owner_reads.providers",
     )
     app.add_api_route(
         "/api/v1/capabilities",
         capabilities,
         methods=["GET"],
         response_model=OwnerConsoleCapabilitiesView,
         name="owner_reads.capabilities",
     )
     app.add_api_route(
         "/api/v1/budget",
         budget,
         methods=["GET"],
-        response_model=BudgetView,
+        response_model=OwnerBudgetView,
         name="owner_reads.budget",
     )
     app.add_api_route(
         "/api/v1/reachy",
         reachy,
         methods=["GET"],
         response_model=ReachyView,
         name="owner_reads.reachy",
     )
     app.add_api_route(

## packages/contracts/openapi/admin-v1.yaml

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/packages/contracts/openapi/admin-v1.yaml b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/packages/contracts/openapi/admin-v1.yaml
index f7d5eda..9e5dba8 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/packages/contracts/openapi/admin-v1.yaml
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/packages/contracts/openapi/admin-v1.yaml
@@ -1318,31 +1318,31 @@ paths:
         '428':
           description: Exact action-bound step-up is required
           content:
             application/json:
               schema:
                 $ref: '#/components/schemas/tuntun_core.api.dtos.StepUpRequiredView'
   /api/v1/providers:
     get:
       operationId: owner_get_providers
       x-tuntun-request-dto: Empty
-      x-tuntun-response-dto: ProviderListView
+      x-tuntun-response-dto: OwnerProviderListView
       security:
       - TuntunAuthorization: []
         TuntunDPoP: []
       responses:
         '200':
-          description: ProviderListView
+          description: OwnerProviderListView
           content:
             application/json:
               schema:
-                $ref: '#/components/schemas/tuntun_core.api.owner_admin_dtos.ProviderListView'
+                $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView'
   /api/v1/providers/{provider}:
     patch:
       operationId: owner_patch_providers_by_provider
       x-tuntun-request-dto: ProviderPatchRequest
       x-tuntun-response-dto: ProviderView
       security:
       - TuntunAuthorization: []
         TuntunDPoP: []
       requestBody:
         required: true
@@ -1411,31 +1411,31 @@ paths:
         '428':
           description: Exact action-bound step-up is required
           content:
             application/json:
               schema:
                 $ref: '#/components/schemas/tuntun_core.api.dtos.StepUpRequiredView'
   /api/v1/budget:
     get:
       operationId: owner_get_budget
       x-tuntun-request-dto: Empty
-      x-tuntun-response-dto: BudgetView
+      x-tuntun-response-dto: OwnerBudgetView
       security:
       - TuntunAuthorization: []
         TuntunDPoP: []
       responses:
         '200':
-          description: BudgetView
+          description: OwnerBudgetView
           content:
             application/json:
               schema:
-                $ref: '#/components/schemas/tuntun_core.api.owner_admin_dtos.BudgetView'
+                $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerBudgetView'
     patch:
       operationId: owner_patch_budget
       x-tuntun-request-dto: BudgetPatchRequest
       x-tuntun-response-dto: BudgetView
       security:
       - TuntunAuthorization: []
         TuntunDPoP: []
       requestBody:
         required: true
         content:
@@ -25616,20 +25616,1051 @@ components:
         summary:
           $ref: '#/components/schemas/tuntun_core.api.profile_consent_dtos.StatusEventView/$defs/DisplayText'
       required:
       - event_id
       - sequence
       - kind
       - occurred_at
       - summary
       title: StatusEventView
       type: object
+    tuntun_core.api.provider_budget_read_dtos.OwnerActivationEvidenceView:
+      $defs:
+        ActivationState:
+          enum:
+          - current
+          - missing
+          - unavailable
+          - not_required
+          type: string
+        UtcDatetime:
+          format: date-time
+          type: string
+      additionalProperties: false
+      properties:
+        state:
+          $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerActivationEvidenceView/$defs/ActivationState'
+        issued_at:
+          anyOf:
+          - $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerActivationEvidenceView/$defs/UtcDatetime'
+          - type: 'null'
+        expires_at:
+          anyOf:
+          - $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerActivationEvidenceView/$defs/UtcDatetime'
+          - type: 'null'
+      required:
+      - state
+      - issued_at
+      - expires_at
+      title: OwnerActivationEvidenceView
+      type: object
+    tuntun_core.api.provider_budget_read_dtos.OwnerBudgetFreezeView:
+      $defs:
+        FreezeReasonCode:
+          enum:
+          - provider_usage_partial_unknown_overage
+          - provider_usage_missing_unknown_overage
+          - provider_usage_out_of_range_unknown_overage
+          - budget_total_missing_unknown_overage
+          - budget_total_invalid_unknown_overage
+          - hard_cap_actual_exceeded
+          - estimate_overrun
+          - privacy_shield
+          - deployment_lifecycle
+          type: string
+        FreezeState:
+          enum:
+          - none
+          - present
+          - invalid
+          - unavailable
+          type: string
+        UtcDatetime:
+          format: date-time
+          type: string
+      additionalProperties: false
+      properties:
+        state:
+          $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerBudgetFreezeView/$defs/FreezeState'
+        reason_code:
+          anyOf:
+          - $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerBudgetFreezeView/$defs/FreezeReasonCode'
+          - type: 'null'
+        recorded_at:
+          anyOf:
+          - $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerBudgetFreezeView/$defs/UtcDatetime'
+          - type: 'null'
+      required:
+      - state
+      - reason_code
+      - recorded_at
+      title: OwnerBudgetFreezeView
+      type: object
+    tuntun_core.api.provider_budget_read_dtos.OwnerBudgetView:
+      $defs:
+        AccountingState:
+          enum:
+          - recorded
+          - unknown
+          - unavailable
+          type: string
+        AggregateMicrosSgd:
+          maximum: 9000000000000000
+          minimum: 0
+          type: integer
+        BudgetState:
+          enum:
+          - ok
+          - soft_warning
+          - hard_stopped
+          - unavailable
+          type: string
+        FreezeReasonCode:
+          enum:
+          - provider_usage_partial_unknown_overage
+          - provider_usage_missing_unknown_overage
+          - provider_usage_out_of_range_unknown_overage
+          - budget_total_missing_unknown_overage
+          - budget_total_invalid_unknown_overage
+          - hard_cap_actual_exceeded
+          - estimate_overrun
+          - privacy_shield
+          - deployment_lifecycle
+          type: string
+        FreezeState:
+          enum:
+          - none
+          - present
+          - invalid
+          - unavailable
+          type: string
+        OwnerBudgetFreezeView:
+          additionalProperties: false
+          properties:
+            state:
+              $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerBudgetView/$defs/FreezeState'
+            reason_code:
+              anyOf:
+              - $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerBudgetView/$defs/FreezeReasonCode'
+              - type: 'null'
+            recorded_at:
+              anyOf:
+              - $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerBudgetView/$defs/UtcDatetime'
+              - type: 'null'
+          required:
+          - state
+          - reason_code
+          - recorded_at
+          title: OwnerBudgetFreezeView
+          type: object
+        PriceState:
+          enum:
+          - current
+          - missing
+          - stale
+          - not_yet_valid
+          - ambiguous
+          - invalid
+          type: string
+        ReviewState:
+          enum:
+          - missing
+          - invalid
+          - not_yet_valid
+          - stale
+          - not_covered
+          - unavailable
+          - drifted
+          - current
+          type: string
+        UtcDatetime:
+          format: date-time
+          type: string
+      additionalProperties: false
+      properties:
+        generated_at:
+          $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerBudgetView/$defs/UtcDatetime'
+        month_key:
+          pattern: ^[0-9]{4}-(?:0[1-9]|1[0-2])$
+          title: Month Key
+          type: string
+        timezone:
+          const: Asia/Singapore
+          title: Timezone
+          type: string
+        soft_limit_micros_sgd:
+          maximum: 150000000
+          minimum: 0
+          title: Soft Limit Micros Sgd
+          type: integer
+        hard_limit_micros_sgd:
+          maximum: 150000000
+          minimum: 0
+          title: Hard Limit Micros Sgd
+          type: integer
+        spent_micros_sgd:
+          anyOf:
+          - $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerBudgetView/$defs/AggregateMicrosSgd'
+          - type: 'null'
+        reserved_micros_sgd:
+          anyOf:
+          - $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerBudgetView/$defs/AggregateMicrosSgd'
+          - type: 'null'
+        projected_micros_sgd:
+          anyOf:
+          - $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerBudgetView/$defs/AggregateMicrosSgd'
+          - type: 'null'
+        accounting_state:
+          $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerBudgetView/$defs/AccountingState'
+        freeze:
+          $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerBudgetView/$defs/OwnerBudgetFreezeView'
+        state:
+          $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerBudgetView/$defs/BudgetState'
+        provider_review_state:
+          $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerBudgetView/$defs/ReviewState'
+        pricing_state:
+          $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerBudgetView/$defs/PriceState'
+        updated_at:
+          title: Updated At
+          type: 'null'
+      required:
+      - generated_at
+      - month_key
+      - timezone
+      - soft_limit_micros_sgd
+      - hard_limit_micros_sgd
+      - spent_micros_sgd
+      - reserved_micros_sgd
+      - projected_micros_sgd
+      - accounting_state
+      - freeze
+      - state
+      - provider_review_state
+      - pricing_state
+      - updated_at
+      title: OwnerBudgetView
+      type: object
+    tuntun_core.api.provider_budget_read_dtos.OwnerFxEvidenceView:
+      $defs:
+        FxState:
+          enum:
+          - current
+          - missing
+          - stale
+          - not_yet_valid
+          - invalid
+          type: string
+        HexSha256:
+          pattern: ^[0-9a-f]{64}$
+          type: string
+        UtcDatetime:
+          format: date-time
+          type: string
+        Version:
+          maxLength: 128
+          minLength: 1
+          pattern: ^[^\x00-\x1f\x7f-\x9f]+$
+          type: string
+      additionalProperties: false
+      properties:
+        state:
+          $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerFxEvidenceView/$defs/FxState'
+        fx_version:
+          anyOf:
+          - $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerFxEvidenceView/$defs/Version'
+          - type: 'null'
+        effective_at:
+          anyOf:
+          - $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerFxEvidenceView/$defs/UtcDatetime'
+          - type: 'null'
+        expires_at:
+          anyOf:
+          - $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerFxEvidenceView/$defs/UtcDatetime'
+          - type: 'null'
+        source_sha256:
+          anyOf:
+          - $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerFxEvidenceView/$defs/HexSha256'
+          - type: 'null'
+        micros_sgd_per_usd:
+          anyOf:
+          - maximum: 10000000
+            minimum: 1
+            type: integer
+          - type: 'null'
+          title: Micros Sgd Per Usd
+      required:
+      - state
+      - fx_version
+      - effective_at
+      - expires_at
+      - source_sha256
+      - micros_sgd_per_usd
+      title: OwnerFxEvidenceView
+      type: object
+    tuntun_core.api.provider_budget_read_dtos.OwnerPriceEvidenceView:
+      $defs:
+        HexSha256:
+          pattern: ^[0-9a-f]{64}$
+          type: string
+        PriceState:
+          enum:
+          - current
+          - missing
+          - stale
+          - not_yet_valid
+          - ambiguous
+          - invalid
+          type: string
+        UtcDatetime:
+          format: date-time
+          type: string
+        Version:
+          maxLength: 128
+          minLength: 1
+          pattern: ^[^\x00-\x1f\x7f-\x9f]+$
+          type: string
+      additionalProperties: false
+      properties:
+        state:
+          $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerPriceEvidenceView/$defs/PriceState'
+        pricing_version:
+          anyOf:
+          - $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerPriceEvidenceView/$defs/Version'
+          - type: 'null'
+        effective_at:
+          anyOf:
+          - $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerPriceEvidenceView/$defs/UtcDatetime'
+          - type: 'null'
+        expires_at:
+          anyOf:
+          - $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerPriceEvidenceView/$defs/UtcDatetime'
+          - type: 'null'
+        source_sha256:
+          anyOf:
+          - $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerPriceEvidenceView/$defs/HexSha256'
+          - type: 'null'
+      required:
+      - state
+      - pricing_version
+      - effective_at
+      - expires_at
+      - source_sha256
+      title: OwnerPriceEvidenceView
+      type: object
+    tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView:
+      $defs:
+        ActivationState:
+          enum:
+          - current
+          - missing
+          - unavailable
+          - not_required
+          type: string
+        FxState:
+          enum:
+          - current
+          - missing
+          - stale
+          - not_yet_valid
+          - invalid
+          type: string
+        HexSha256:
+          pattern: ^[0-9a-f]{64}$
+          type: string
+        ModelSlug:
+          maxLength: 128
+          minLength: 1
+          pattern: ^[A-Za-z0-9_.:-]+$
+          type: string
+        OwnerActivationEvidenceView:
+          additionalProperties: false
+          properties:
+            state:
+              $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView/$defs/ActivationState'
+            issued_at:
+              anyOf:
+              - $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView/$defs/UtcDatetime'
+              - type: 'null'
+            expires_at:
+              anyOf:
+              - $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView/$defs/UtcDatetime'
+              - type: 'null'
+          required:
+          - state
+          - issued_at
+          - expires_at
+          title: OwnerActivationEvidenceView
+          type: object
+        OwnerFxEvidenceView:
+          additionalProperties: false
+          properties:
+            state:
+              $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView/$defs/FxState'
+            fx_version:
+              anyOf:
+              - $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView/$defs/Version'
+              - type: 'null'
+            effective_at:
+              anyOf:
+              - $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView/$defs/UtcDatetime'
+              - type: 'null'
+            expires_at:
+              anyOf:
+              - $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView/$defs/UtcDatetime'
+              - type: 'null'
+            source_sha256:
+              anyOf:
+              - $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView/$defs/HexSha256'
+              - type: 'null'
+            micros_sgd_per_usd:
+              anyOf:
+              - maximum: 10000000
+                minimum: 1
+                type: integer
+              - type: 'null'
+              title: Micros Sgd Per Usd
+          required:
+          - state
+          - fx_version
+          - effective_at
+          - expires_at
+          - source_sha256
+          - micros_sgd_per_usd
+          title: OwnerFxEvidenceView
+          type: object
+        OwnerPriceEvidenceView:
+          additionalProperties: false
+          properties:
+            state:
+              $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView/$defs/PriceState'
+            pricing_version:
+              anyOf:
+              - $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView/$defs/Version'
+              - type: 'null'
+            effective_at:
+              anyOf:
+              - $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView/$defs/UtcDatetime'
+              - type: 'null'
+            expires_at:
+              anyOf:
+              - $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView/$defs/UtcDatetime'
+              - type: 'null'
+            source_sha256:
+              anyOf:
+              - $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView/$defs/HexSha256'
+              - type: 'null'
+          required:
+          - state
+          - pricing_version
+          - effective_at
+          - expires_at
+          - source_sha256
+          title: OwnerPriceEvidenceView
+          type: object
+        OwnerProviderRouteView:
+          additionalProperties: false
+          properties:
+            purpose:
+              $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView/$defs/ProviderPurpose'
+            category:
+              $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView/$defs/ProviderCategory'
+            model:
+              $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView/$defs/ModelSlug'
+            availability:
+              $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView/$defs/ProviderRouteAvailability'
+            review_state:
+              $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView/$defs/ReviewState'
+            pricing:
+              $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView/$defs/OwnerPriceEvidenceView'
+            activation:
+              $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView/$defs/OwnerActivationEvidenceView'
+          required:
+          - purpose
+          - category
+          - model
+          - availability
+          - review_state
+          - pricing
+          - activation
+          title: OwnerProviderRouteView
+          type: object
+        OwnerProviderView:
+          additionalProperties: false
+          properties:
+            provider:
+              enum:
+              - openai
+              - qwen
+              title: Provider
+              type: string
+            configuration_enabled:
+              anyOf:
+              - type: boolean
+              - type: 'null'
+              title: Configuration Enabled
+            toggle_supported:
+              title: Toggle Supported
+              type: boolean
+            availability:
+              $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView/$defs/ProviderAvailability'
+            review:
+              anyOf:
+              - $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView/$defs/OwnerReviewEvidenceView'
+              - type: 'null'
+            routes:
+              items:
+                $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView/$defs/OwnerProviderRouteView'
+              maxItems: 3
+              title: Routes
+              type: array
+            updated_at:
+              title: Updated At
+              type: 'null'
+          required:
+          - provider
+          - configuration_enabled
+          - toggle_supported
+          - availability
+          - review
+          - routes
+          - updated_at
+          title: OwnerProviderView
+          type: object
+        OwnerReviewEvidenceView:
+          additionalProperties: false
+          properties:
+            state:
+              $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView/$defs/ReviewState'
+            reviewed_at:
+              anyOf:
+              - $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView/$defs/UtcDatetime'
+              - type: 'null'
+            expires_at:
+              anyOf:
+              - $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView/$defs/UtcDatetime'
+              - type: 'null'
+            source_sha256:
+              anyOf:
+              - $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView/$defs/HexSha256'
+              - type: 'null'
+            dashboard_sha256:
+              anyOf:
+              - $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView/$defs/HexSha256'
+              - type: 'null'
+            hard_limit_micros_usd:
+              anyOf:
+              - maximum: 100000000
+                minimum: 1
+                type: integer
+              - type: 'null'
+              title: Hard Limit Micros Usd
+          required:
+          - state
+          - reviewed_at
+          - expires_at
+          - source_sha256
+          - dashboard_sha256
+          - hard_limit_micros_usd
+          title: OwnerReviewEvidenceView
+          type: object
+        PriceState:
+          enum:
+          - current
+          - missing
+          - stale
+          - not_yet_valid
+          - ambiguous
+          - invalid
+          type: string
+        ProviderAvailability:
+          enum:
+          - ready
+          - blocked
+          - disabled
+          - unavailable
+          type: string
+        ProviderCategory:
+          enum:
+          - stt
+          - llm
+          - tts
+          type: string
+        ProviderPurpose:
+          enum:
+          - cloud_stt
+          - cloud_reasoning
+          - cloud_tts
+          type: string
+        ProviderRouteAvailability:
+          enum:
+          - ready
+          - blocked
+          - unavailable
+          type: string
+        ReviewState:
+          enum:
+          - missing
+          - invalid
+          - not_yet_valid
+          - stale
+          - not_covered
+          - unavailable
+          - drifted
+          - current
+          type: string
+        UtcDatetime:
+          format: date-time
+          type: string
+        Version:
+          maxLength: 128
+          minLength: 1
+          pattern: ^[^\x00-\x1f\x7f-\x9f]+$
+          type: string
+      additionalProperties: false
+      properties:
+        generated_at:
+          $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView/$defs/UtcDatetime'
+        runtime_identity_observed_at:
+          anyOf:
+          - $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView/$defs/UtcDatetime'
+          - type: 'null'
+        fx:
+          $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView/$defs/OwnerFxEvidenceView'
+        providers:
+          items:
+            $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView/$defs/OwnerProviderView'
+          maxItems: 2
+          minItems: 1
+          title: Providers
+          type: array
+      required:
+      - generated_at
+      - runtime_identity_observed_at
+      - fx
+      - providers
+      title: OwnerProviderListView
+      type: object
+    tuntun_core.api.provider_budget_read_dtos.OwnerProviderRouteView:
+      $defs:
+        ActivationState:
+          enum:
+          - current
+          - missing
+          - unavailable
+          - not_required
+          type: string
+        HexSha256:
+          pattern: ^[0-9a-f]{64}$
+          type: string
+        ModelSlug:
+          maxLength: 128
+          minLength: 1
+          pattern: ^[A-Za-z0-9_.:-]+$
+          type: string
+        OwnerActivationEvidenceView:
+          additionalProperties: false
+          properties:
+            state:
+              $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderRouteView/$defs/ActivationState'
+            issued_at:
+              anyOf:
+              - $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderRouteView/$defs/UtcDatetime'
+              - type: 'null'
+            expires_at:
+              anyOf:
+              - $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderRouteView/$defs/UtcDatetime'
+              - type: 'null'
+          required:
+          - state
+          - issued_at
+          - expires_at
+          title: OwnerActivationEvidenceView
+          type: object
+        OwnerPriceEvidenceView:
+          additionalProperties: false
+          properties:
+            state:
+              $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderRouteView/$defs/PriceState'
+            pricing_version:
+              anyOf:
+              - $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderRouteView/$defs/Version'
+              - type: 'null'
+            effective_at:
+              anyOf:
+              - $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderRouteView/$defs/UtcDatetime'
+              - type: 'null'
+            expires_at:
+              anyOf:
+              - $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderRouteView/$defs/UtcDatetime'
+              - type: 'null'
+            source_sha256:
+              anyOf:
+              - $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderRouteView/$defs/HexSha256'
+              - type: 'null'
+          required:
+          - state
+          - pricing_version
+          - effective_at
+          - expires_at
+          - source_sha256
+          title: OwnerPriceEvidenceView
+          type: object
+        PriceState:
+          enum:
+          - current
+          - missing
+          - stale
+          - not_yet_valid
+          - ambiguous
+          - invalid
+          type: string
+        ProviderCategory:
+          enum:
+          - stt
+          - llm
+          - tts
+          type: string
+        ProviderPurpose:
+          enum:
+          - cloud_stt
+          - cloud_reasoning
+          - cloud_tts
+          type: string
+        ProviderRouteAvailability:
+          enum:
+          - ready
+          - blocked
+          - unavailable
+          type: string
+        ReviewState:
+          enum:
+          - missing
+          - invalid
+          - not_yet_valid
+          - stale
+          - not_covered
+          - unavailable
+          - drifted
+          - current
+          type: string
+        UtcDatetime:
+          format: date-time
+          type: string
+        Version:
+          maxLength: 128
+          minLength: 1
+          pattern: ^[^\x00-\x1f\x7f-\x9f]+$
+          type: string
+      additionalProperties: false
+      properties:
+        purpose:
+          $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderRouteView/$defs/ProviderPurpose'
+        category:
+          $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderRouteView/$defs/ProviderCategory'
+        model:
+          $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderRouteView/$defs/ModelSlug'
+        availability:
+          $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderRouteView/$defs/ProviderRouteAvailability'
+        review_state:
+          $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderRouteView/$defs/ReviewState'
+        pricing:
+          $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderRouteView/$defs/OwnerPriceEvidenceView'
+        activation:
+          $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderRouteView/$defs/OwnerActivationEvidenceView'
+      required:
+      - purpose
+      - category
+      - model
+      - availability
+      - review_state
+      - pricing
+      - activation
+      title: OwnerProviderRouteView
+      type: object
+    tuntun_core.api.provider_budget_read_dtos.OwnerProviderView:
+      $defs:
+        ActivationState:
+          enum:
+          - current
+          - missing
+          - unavailable
+          - not_required
+          type: string
+        HexSha256:
+          pattern: ^[0-9a-f]{64}$
+          type: string
+        ModelSlug:
+          maxLength: 128
+          minLength: 1
+          pattern: ^[A-Za-z0-9_.:-]+$
+          type: string
+        OwnerActivationEvidenceView:
+          additionalProperties: false
+          properties:
+            state:
+              $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderView/$defs/ActivationState'
+            issued_at:
+              anyOf:
+              - $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderView/$defs/UtcDatetime'
+              - type: 'null'
+            expires_at:
+              anyOf:
+              - $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderView/$defs/UtcDatetime'
+              - type: 'null'
+          required:
+          - state
+          - issued_at
+          - expires_at
+          title: OwnerActivationEvidenceView
+          type: object
+        OwnerPriceEvidenceView:
+          additionalProperties: false
+          properties:
+            state:
+              $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderView/$defs/PriceState'
+            pricing_version:
+              anyOf:
+              - $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderView/$defs/Version'
+              - type: 'null'
+            effective_at:
+              anyOf:
+              - $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderView/$defs/UtcDatetime'
+              - type: 'null'
+            expires_at:
+              anyOf:
+              - $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderView/$defs/UtcDatetime'
+              - type: 'null'
+            source_sha256:
+              anyOf:
+              - $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderView/$defs/HexSha256'
+              - type: 'null'
+          required:
+          - state
+          - pricing_version
+          - effective_at
+          - expires_at
+          - source_sha256
+          title: OwnerPriceEvidenceView
+          type: object
+        OwnerProviderRouteView:
+          additionalProperties: false
+          properties:
+            purpose:
+              $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderView/$defs/ProviderPurpose'
+            category:
+              $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderView/$defs/ProviderCategory'
+            model:
+              $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderView/$defs/ModelSlug'
+            availability:
+              $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderView/$defs/ProviderRouteAvailability'
+            review_state:
+              $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderView/$defs/ReviewState'
+            pricing:
+              $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderView/$defs/OwnerPriceEvidenceView'
+            activation:
+              $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderView/$defs/OwnerActivationEvidenceView'
+          required:
+          - purpose
+          - category
+          - model
+          - availability
+          - review_state
+          - pricing
+          - activation
+          title: OwnerProviderRouteView
+          type: object
+        OwnerReviewEvidenceView:
+          additionalProperties: false
+          properties:
+            state:
+              $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderView/$defs/ReviewState'
+            reviewed_at:
+              anyOf:
+              - $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderView/$defs/UtcDatetime'
+              - type: 'null'
+            expires_at:
+              anyOf:
+              - $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderView/$defs/UtcDatetime'
+              - type: 'null'
+            source_sha256:
+              anyOf:
+              - $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderView/$defs/HexSha256'
+              - type: 'null'
+            dashboard_sha256:
+              anyOf:
+              - $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderView/$defs/HexSha256'
+              - type: 'null'
+            hard_limit_micros_usd:
+              anyOf:
+              - maximum: 100000000
+                minimum: 1
+                type: integer
+              - type: 'null'
+              title: Hard Limit Micros Usd
+          required:
+          - state
+          - reviewed_at
+          - expires_at
+          - source_sha256
+          - dashboard_sha256
+          - hard_limit_micros_usd
+          title: OwnerReviewEvidenceView
+          type: object
+        PriceState:
+          enum:
+          - current
+          - missing
+          - stale
+          - not_yet_valid
+          - ambiguous
+          - invalid
+          type: string
+        ProviderAvailability:
+          enum:
+          - ready
+          - blocked
+          - disabled
+          - unavailable
+          type: string
+        ProviderCategory:
+          enum:
+          - stt
+          - llm
+          - tts
+          type: string
+        ProviderPurpose:
+          enum:
+          - cloud_stt
+          - cloud_reasoning
+          - cloud_tts
+          type: string
+        ProviderRouteAvailability:
+          enum:
+          - ready
+          - blocked
+          - unavailable
+          type: string
+        ReviewState:
+          enum:
+          - missing
+          - invalid
+          - not_yet_valid
+          - stale
+          - not_covered
+          - unavailable
+          - drifted
+          - current
+          type: string
+        UtcDatetime:
+          format: date-time
+          type: string
+        Version:
+          maxLength: 128
+          minLength: 1
+          pattern: ^[^\x00-\x1f\x7f-\x9f]+$
+          type: string
+      additionalProperties: false
+      properties:
+        provider:
+          enum:
+          - openai
+          - qwen
+          title: Provider
+          type: string
+        configuration_enabled:
+          anyOf:
+          - type: boolean
+          - type: 'null'
+          title: Configuration Enabled
+        toggle_supported:
+          title: Toggle Supported
+          type: boolean
+        availability:
+          $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderView/$defs/ProviderAvailability'
+        review:
+          anyOf:
+          - $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderView/$defs/OwnerReviewEvidenceView'
+          - type: 'null'
+        routes:
+          items:
+            $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerProviderView/$defs/OwnerProviderRouteView'
+          maxItems: 3
+          title: Routes
+          type: array
+        updated_at:
+          title: Updated At
+          type: 'null'
+      required:
+      - provider
+      - configuration_enabled
+      - toggle_supported
+      - availability
+      - review
+      - routes
+      - updated_at
+      title: OwnerProviderView
+      type: object
+    tuntun_core.api.provider_budget_read_dtos.OwnerReviewEvidenceView:
+      $defs:
+        HexSha256:
+          pattern: ^[0-9a-f]{64}$
+          type: string
+        ReviewState:
+          enum:
+          - missing
+          - invalid
+          - not_yet_valid
+          - stale
+          - not_covered
+          - unavailable
+          - drifted
+          - current
+          type: string
+        UtcDatetime:
+          format: date-time
+          type: string
+      additionalProperties: false
+      properties:
+        state:
+          $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerReviewEvidenceView/$defs/ReviewState'
+        reviewed_at:
+          anyOf:
+          - $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerReviewEvidenceView/$defs/UtcDatetime'
+          - type: 'null'
+        expires_at:
+          anyOf:
+          - $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerReviewEvidenceView/$defs/UtcDatetime'
+          - type: 'null'
+        source_sha256:
+          anyOf:
+          - $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerReviewEvidenceView/$defs/HexSha256'
+          - type: 'null'
+        dashboard_sha256:
+          anyOf:
+          - $ref: '#/components/schemas/tuntun_core.api.provider_budget_read_dtos.OwnerReviewEvidenceView/$defs/HexSha256'
+          - type: 'null'
+        hard_limit_micros_usd:
+          anyOf:
+          - maximum: 100000000
+            minimum: 1
+            type: integer
+          - type: 'null'
+          title: Hard Limit Micros Usd
+      required:
+      - state
+      - reviewed_at
+      - expires_at
+      - source_sha256
+      - dashboard_sha256
+      - hard_limit_micros_usd
+      title: OwnerReviewEvidenceView
+      type: object
     tuntun_core.api.search_dtos.SearchModeSummaryV1:
       additionalProperties: false
       description: Content-minimal web-mode projection safe for the owner console.
       properties:
         schema_version:
           const: '1.0'
           title: Schema Version
           type: string
         web_mode:
           enum:

## apps/admin/src/api/generated/admin-v1.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/admin/src/api/generated/admin-v1.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/generated/admin-v1.ts
index 004c7b2..58a191e 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/admin/src/api/generated/admin-v1.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/generated/admin-v1.ts
@@ -13896,20 +13896,354 @@ export interface components {
                 DisplayText: string;
                 /**
                  * ProfileClass
                  * @enum {string}
                  */
                 ProfileClass: "owner" | "adult" | "k2" | "n1" | "guest";
                 /** @enum {string} */
                 StatusEventKind: "overview_changed" | "operation_state_changed" | "profile_created" | "profile_deleted" | "profile_export_ready" | "profile_updated" | "consent_granted" | "consent_revoked" | "approval_state_changed" | "budget_changed" | "provider_review_changed" | "provider_state_changed";
             };
         };
+        /** OwnerActivationEvidenceView */
+        "tuntun_core.api.provider_budget_read_dtos.OwnerActivationEvidenceView": {
+            state: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerActivationEvidenceView"]["$defs"]["ActivationState"];
+            issued_at: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerActivationEvidenceView"]["$defs"]["UtcDatetime"] | null;
+            expires_at: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerActivationEvidenceView"]["$defs"]["UtcDatetime"] | null;
+            $defs: {
+                /** @enum {string} */
+                ActivationState: "current" | "missing" | "unavailable" | "not_required";
+                /** Format: date-time */
+                UtcDatetime: string;
+            };
+        };
+        /** OwnerBudgetFreezeView */
+        "tuntun_core.api.provider_budget_read_dtos.OwnerBudgetFreezeView": {
+            state: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerBudgetFreezeView"]["$defs"]["FreezeState"];
+            reason_code: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerBudgetFreezeView"]["$defs"]["FreezeReasonCode"] | null;
+            recorded_at: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerBudgetFreezeView"]["$defs"]["UtcDatetime"] | null;
+            $defs: {
+                /** @enum {string} */
+                FreezeReasonCode: "provider_usage_partial_unknown_overage" | "provider_usage_missing_unknown_overage" | "provider_usage_out_of_range_unknown_overage" | "budget_total_missing_unknown_overage" | "budget_total_invalid_unknown_overage" | "hard_cap_actual_exceeded" | "estimate_overrun" | "privacy_shield" | "deployment_lifecycle";
+                /** @enum {string} */
+                FreezeState: "none" | "present" | "invalid" | "unavailable";
+                /** Format: date-time */
+                UtcDatetime: string;
+            };
+        };
+        /** OwnerBudgetView */
+        "tuntun_core.api.provider_budget_read_dtos.OwnerBudgetView": {
+            generated_at: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerBudgetView"]["$defs"]["UtcDatetime"];
+            /** Month Key */
+            month_key: string;
+            /**
+             * Timezone
+             * @constant
+             */
+            timezone: "Asia/Singapore";
+            /** Soft Limit Micros Sgd */
+            soft_limit_micros_sgd: number;
+            /** Hard Limit Micros Sgd */
+            hard_limit_micros_sgd: number;
+            spent_micros_sgd: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerBudgetView"]["$defs"]["AggregateMicrosSgd"] | null;
+            reserved_micros_sgd: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerBudgetView"]["$defs"]["AggregateMicrosSgd"] | null;
+            projected_micros_sgd: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerBudgetView"]["$defs"]["AggregateMicrosSgd"] | null;
+            accounting_state: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerBudgetView"]["$defs"]["AccountingState"];
+            freeze: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerBudgetView"]["$defs"]["OwnerBudgetFreezeView"];
+            state: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerBudgetView"]["$defs"]["BudgetState"];
+            provider_review_state: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerBudgetView"]["$defs"]["ReviewState"];
+            pricing_state: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerBudgetView"]["$defs"]["PriceState"];
+            /** Updated At */
+            updated_at: null;
+            $defs: {
+                /** @enum {string} */
+                AccountingState: "recorded" | "unknown" | "unavailable";
+                AggregateMicrosSgd: number;
+                /** @enum {string} */
+                BudgetState: "ok" | "soft_warning" | "hard_stopped" | "unavailable";
+                /** @enum {string} */
+                FreezeReasonCode: "provider_usage_partial_unknown_overage" | "provider_usage_missing_unknown_overage" | "provider_usage_out_of_range_unknown_overage" | "budget_total_missing_unknown_overage" | "budget_total_invalid_unknown_overage" | "hard_cap_actual_exceeded" | "estimate_overrun" | "privacy_shield" | "deployment_lifecycle";
+                /** @enum {string} */
+                FreezeState: "none" | "present" | "invalid" | "unavailable";
+                /** OwnerBudgetFreezeView */
+                OwnerBudgetFreezeView: {
+                    state: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerBudgetView"]["$defs"]["FreezeState"];
+                    reason_code: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerBudgetView"]["$defs"]["FreezeReasonCode"] | null;
+                    recorded_at: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerBudgetView"]["$defs"]["UtcDatetime"] | null;
+                };
+                /** @enum {string} */
+                PriceState: "current" | "missing" | "stale" | "not_yet_valid" | "ambiguous" | "invalid";
+                /** @enum {string} */
+                ReviewState: "missing" | "invalid" | "not_yet_valid" | "stale" | "not_covered" | "unavailable" | "drifted" | "current";
+                /** Format: date-time */
+                UtcDatetime: string;
+            };
+        };
+        /** OwnerFxEvidenceView */
+        "tuntun_core.api.provider_budget_read_dtos.OwnerFxEvidenceView": {
+            state: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerFxEvidenceView"]["$defs"]["FxState"];
+            fx_version: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerFxEvidenceView"]["$defs"]["Version"] | null;
+            effective_at: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerFxEvidenceView"]["$defs"]["UtcDatetime"] | null;
+            expires_at: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerFxEvidenceView"]["$defs"]["UtcDatetime"] | null;
+            source_sha256: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerFxEvidenceView"]["$defs"]["HexSha256"] | null;
+            /** Micros Sgd Per Usd */
+            micros_sgd_per_usd: number | null;
+            $defs: {
+                /** @enum {string} */
+                FxState: "current" | "missing" | "stale" | "not_yet_valid" | "invalid";
+                HexSha256: string;
+                /** Format: date-time */
+                UtcDatetime: string;
+                Version: string;
+            };
+        };
+        /** OwnerPriceEvidenceView */
+        "tuntun_core.api.provider_budget_read_dtos.OwnerPriceEvidenceView": {
+            state: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerPriceEvidenceView"]["$defs"]["PriceState"];
+            pricing_version: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerPriceEvidenceView"]["$defs"]["Version"] | null;
+            effective_at: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerPriceEvidenceView"]["$defs"]["UtcDatetime"] | null;
+            expires_at: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerPriceEvidenceView"]["$defs"]["UtcDatetime"] | null;
+            source_sha256: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerPriceEvidenceView"]["$defs"]["HexSha256"] | null;
+            $defs: {
+                HexSha256: string;
+                /** @enum {string} */
+                PriceState: "current" | "missing" | "stale" | "not_yet_valid" | "ambiguous" | "invalid";
+                /** Format: date-time */
+                UtcDatetime: string;
+                Version: string;
+            };
+        };
+        /** OwnerProviderListView */
+        "tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView": {
+            generated_at: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView"]["$defs"]["UtcDatetime"];
+            runtime_identity_observed_at: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView"]["$defs"]["UtcDatetime"] | null;
+            fx: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView"]["$defs"]["OwnerFxEvidenceView"];
+            /** Providers */
+            providers: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView"]["$defs"]["OwnerProviderView"][];
+            $defs: {
+                /** @enum {string} */
+                ActivationState: "current" | "missing" | "unavailable" | "not_required";
+                /** @enum {string} */
+                FxState: "current" | "missing" | "stale" | "not_yet_valid" | "invalid";
+                HexSha256: string;
+                ModelSlug: string;
+                /** OwnerActivationEvidenceView */
+                OwnerActivationEvidenceView: {
+                    state: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView"]["$defs"]["ActivationState"];
+                    issued_at: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView"]["$defs"]["UtcDatetime"] | null;
+                    expires_at: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView"]["$defs"]["UtcDatetime"] | null;
+                };
+                /** OwnerFxEvidenceView */
+                OwnerFxEvidenceView: {
+                    state: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView"]["$defs"]["FxState"];
+                    fx_version: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView"]["$defs"]["Version"] | null;
+                    effective_at: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView"]["$defs"]["UtcDatetime"] | null;
+                    expires_at: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView"]["$defs"]["UtcDatetime"] | null;
+                    source_sha256: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView"]["$defs"]["HexSha256"] | null;
+                    /** Micros Sgd Per Usd */
+                    micros_sgd_per_usd: number | null;
+                };
+                /** OwnerPriceEvidenceView */
+                OwnerPriceEvidenceView: {
+                    state: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView"]["$defs"]["PriceState"];
+                    pricing_version: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView"]["$defs"]["Version"] | null;
+                    effective_at: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView"]["$defs"]["UtcDatetime"] | null;
+                    expires_at: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView"]["$defs"]["UtcDatetime"] | null;
+                    source_sha256: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView"]["$defs"]["HexSha256"] | null;
+                };
+                /** OwnerProviderRouteView */
+                OwnerProviderRouteView: {
+                    purpose: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView"]["$defs"]["ProviderPurpose"];
+                    category: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView"]["$defs"]["ProviderCategory"];
+                    model: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView"]["$defs"]["ModelSlug"];
+                    availability: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView"]["$defs"]["ProviderRouteAvailability"];
+                    review_state: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView"]["$defs"]["ReviewState"];
+                    pricing: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView"]["$defs"]["OwnerPriceEvidenceView"];
+                    activation: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView"]["$defs"]["OwnerActivationEvidenceView"];
+                };
+                /** OwnerProviderView */
+                OwnerProviderView: {
+                    /**
+                     * Provider
+                     * @enum {string}
+                     */
+                    provider: "openai" | "qwen";
+                    /** Configuration Enabled */
+                    configuration_enabled: boolean | null;
+                    /** Toggle Supported */
+                    toggle_supported: boolean;
+                    availability: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView"]["$defs"]["ProviderAvailability"];
+                    review: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView"]["$defs"]["OwnerReviewEvidenceView"] | null;
+                    /** Routes */
+                    routes: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView"]["$defs"]["OwnerProviderRouteView"][];
+                    /** Updated At */
+                    updated_at: null;
+                };
+                /** OwnerReviewEvidenceView */
+                OwnerReviewEvidenceView: {
+                    state: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView"]["$defs"]["ReviewState"];
+                    reviewed_at: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView"]["$defs"]["UtcDatetime"] | null;
+                    expires_at: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView"]["$defs"]["UtcDatetime"] | null;
+                    source_sha256: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView"]["$defs"]["HexSha256"] | null;
+                    dashboard_sha256: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView"]["$defs"]["HexSha256"] | null;
+                    /** Hard Limit Micros Usd */
+                    hard_limit_micros_usd: number | null;
+                };
+                /** @enum {string} */
+                PriceState: "current" | "missing" | "stale" | "not_yet_valid" | "ambiguous" | "invalid";
+                /** @enum {string} */
+                ProviderAvailability: "ready" | "blocked" | "disabled" | "unavailable";
+                /** @enum {string} */
+                ProviderCategory: "stt" | "llm" | "tts";
+                /** @enum {string} */
+                ProviderPurpose: "cloud_stt" | "cloud_reasoning" | "cloud_tts";
+                /** @enum {string} */
+                ProviderRouteAvailability: "ready" | "blocked" | "unavailable";
+                /** @enum {string} */
+                ReviewState: "missing" | "invalid" | "not_yet_valid" | "stale" | "not_covered" | "unavailable" | "drifted" | "current";
+                /** Format: date-time */
+                UtcDatetime: string;
+                Version: string;
+            };
+        };
+        /** OwnerProviderRouteView */
+        "tuntun_core.api.provider_budget_read_dtos.OwnerProviderRouteView": {
+            purpose: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderRouteView"]["$defs"]["ProviderPurpose"];
+            category: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderRouteView"]["$defs"]["ProviderCategory"];
+            model: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderRouteView"]["$defs"]["ModelSlug"];
+            availability: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderRouteView"]["$defs"]["ProviderRouteAvailability"];
+            review_state: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderRouteView"]["$defs"]["ReviewState"];
+            pricing: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderRouteView"]["$defs"]["OwnerPriceEvidenceView"];
+            activation: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderRouteView"]["$defs"]["OwnerActivationEvidenceView"];
+            $defs: {
+                /** @enum {string} */
+                ActivationState: "current" | "missing" | "unavailable" | "not_required";
+                HexSha256: string;
+                ModelSlug: string;
+                /** OwnerActivationEvidenceView */
+                OwnerActivationEvidenceView: {
+                    state: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderRouteView"]["$defs"]["ActivationState"];
+                    issued_at: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderRouteView"]["$defs"]["UtcDatetime"] | null;
+                    expires_at: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderRouteView"]["$defs"]["UtcDatetime"] | null;
+                };
+                /** OwnerPriceEvidenceView */
+                OwnerPriceEvidenceView: {
+                    state: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderRouteView"]["$defs"]["PriceState"];
+                    pricing_version: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderRouteView"]["$defs"]["Version"] | null;
+                    effective_at: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderRouteView"]["$defs"]["UtcDatetime"] | null;
+                    expires_at: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderRouteView"]["$defs"]["UtcDatetime"] | null;
+                    source_sha256: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderRouteView"]["$defs"]["HexSha256"] | null;
+                };
+                /** @enum {string} */
+                PriceState: "current" | "missing" | "stale" | "not_yet_valid" | "ambiguous" | "invalid";
+                /** @enum {string} */
+                ProviderCategory: "stt" | "llm" | "tts";
+                /** @enum {string} */
+                ProviderPurpose: "cloud_stt" | "cloud_reasoning" | "cloud_tts";
+                /** @enum {string} */
+                ProviderRouteAvailability: "ready" | "blocked" | "unavailable";
+                /** @enum {string} */
+                ReviewState: "missing" | "invalid" | "not_yet_valid" | "stale" | "not_covered" | "unavailable" | "drifted" | "current";
+                /** Format: date-time */
+                UtcDatetime: string;
+                Version: string;
+            };
+        };
+        /** OwnerProviderView */
+        "tuntun_core.api.provider_budget_read_dtos.OwnerProviderView": {
+            /**
+             * Provider
+             * @enum {string}
+             */
+            provider: "openai" | "qwen";
+            /** Configuration Enabled */
+            configuration_enabled: boolean | null;
+            /** Toggle Supported */
+            toggle_supported: boolean;
+            availability: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderView"]["$defs"]["ProviderAvailability"];
+            review: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderView"]["$defs"]["OwnerReviewEvidenceView"] | null;
+            /** Routes */
+            routes: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderView"]["$defs"]["OwnerProviderRouteView"][];
+            /** Updated At */
+            updated_at: null;
+            $defs: {
+                /** @enum {string} */
+                ActivationState: "current" | "missing" | "unavailable" | "not_required";
+                HexSha256: string;
+                ModelSlug: string;
+                /** OwnerActivationEvidenceView */
+                OwnerActivationEvidenceView: {
+                    state: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderView"]["$defs"]["ActivationState"];
+                    issued_at: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderView"]["$defs"]["UtcDatetime"] | null;
+                    expires_at: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderView"]["$defs"]["UtcDatetime"] | null;
+                };
+                /** OwnerPriceEvidenceView */
+                OwnerPriceEvidenceView: {
+                    state: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderView"]["$defs"]["PriceState"];
+                    pricing_version: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderView"]["$defs"]["Version"] | null;
+                    effective_at: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderView"]["$defs"]["UtcDatetime"] | null;
+                    expires_at: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderView"]["$defs"]["UtcDatetime"] | null;
+                    source_sha256: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderView"]["$defs"]["HexSha256"] | null;
+                };
+                /** OwnerProviderRouteView */
+                OwnerProviderRouteView: {
+                    purpose: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderView"]["$defs"]["ProviderPurpose"];
+                    category: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderView"]["$defs"]["ProviderCategory"];
+                    model: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderView"]["$defs"]["ModelSlug"];
+                    availability: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderView"]["$defs"]["ProviderRouteAvailability"];
+                    review_state: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderView"]["$defs"]["ReviewState"];
+                    pricing: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderView"]["$defs"]["OwnerPriceEvidenceView"];
+                    activation: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderView"]["$defs"]["OwnerActivationEvidenceView"];
+                };
+                /** OwnerReviewEvidenceView */
+                OwnerReviewEvidenceView: {
+                    state: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderView"]["$defs"]["ReviewState"];
+                    reviewed_at: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderView"]["$defs"]["UtcDatetime"] | null;
+                    expires_at: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderView"]["$defs"]["UtcDatetime"] | null;
+                    source_sha256: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderView"]["$defs"]["HexSha256"] | null;
+                    dashboard_sha256: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderView"]["$defs"]["HexSha256"] | null;
+                    /** Hard Limit Micros Usd */
+                    hard_limit_micros_usd: number | null;
+                };
+                /** @enum {string} */
+                PriceState: "current" | "missing" | "stale" | "not_yet_valid" | "ambiguous" | "invalid";
+                /** @enum {string} */
+                ProviderAvailability: "ready" | "blocked" | "disabled" | "unavailable";
+                /** @enum {string} */
+                ProviderCategory: "stt" | "llm" | "tts";
+                /** @enum {string} */
+                ProviderPurpose: "cloud_stt" | "cloud_reasoning" | "cloud_tts";
+                /** @enum {string} */
+                ProviderRouteAvailability: "ready" | "blocked" | "unavailable";
+                /** @enum {string} */
+                ReviewState: "missing" | "invalid" | "not_yet_valid" | "stale" | "not_covered" | "unavailable" | "drifted" | "current";
+                /** Format: date-time */
+                UtcDatetime: string;
+                Version: string;
+            };
+        };
+        /** OwnerReviewEvidenceView */
+        "tuntun_core.api.provider_budget_read_dtos.OwnerReviewEvidenceView": {
+            state: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerReviewEvidenceView"]["$defs"]["ReviewState"];
+            reviewed_at: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerReviewEvidenceView"]["$defs"]["UtcDatetime"] | null;
+            expires_at: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerReviewEvidenceView"]["$defs"]["UtcDatetime"] | null;
+            source_sha256: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerReviewEvidenceView"]["$defs"]["HexSha256"] | null;
+            dashboard_sha256: components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerReviewEvidenceView"]["$defs"]["HexSha256"] | null;
+            /** Hard Limit Micros Usd */
+            hard_limit_micros_usd: number | null;
+            $defs: {
+                HexSha256: string;
+                /** @enum {string} */
+                ReviewState: "missing" | "invalid" | "not_yet_valid" | "stale" | "not_covered" | "unavailable" | "drifted" | "current";
+                /** Format: date-time */
+                UtcDatetime: string;
+            };
+        };
         /**
          * SearchModeSummaryV1
          * @description Content-minimal web-mode projection safe for the owner console.
          */
         "tuntun_core.api.search_dtos.SearchModeSummaryV1": {
             /**
              * Schema Version
              * @constant
              */
             schema_version: "1.0";
@@ -17700,27 +18034,27 @@ export interface operations {
     };
     owner_get_providers: {
         parameters: {
             query?: never;
             header?: never;
             path?: never;
             cookie?: never;
         };
         requestBody?: never;
         responses: {
-            /** @description ProviderListView */
+            /** @description OwnerProviderListView */
             200: {
                 headers: {
                     [name: string]: unknown;
                 };
                 content: {
-                    "application/json": components["schemas"]["tuntun_core.api.owner_admin_dtos.ProviderListView"];
+                    "application/json": components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerProviderListView"];
                 };
             };
         };
     };
     owner_patch_providers_by_provider: {
         parameters: {
             query?: never;
             header: {
                 "Idempotency-Key": string;
             };
@@ -17794,27 +18128,27 @@ export interface operations {
     };
     owner_get_budget: {
         parameters: {
             query?: never;
             header?: never;
             path?: never;
             cookie?: never;
         };
         requestBody?: never;
         responses: {
-            /** @description BudgetView */
+            /** @description OwnerBudgetView */
             200: {
                 headers: {
                     [name: string]: unknown;
                 };
                 content: {
-                    "application/json": components["schemas"]["tuntun_core.api.owner_admin_dtos.BudgetView"];
+                    "application/json": components["schemas"]["tuntun_core.api.provider_budget_read_dtos.OwnerBudgetView"];
                 };
             };
         };
     };
     owner_patch_budget: {
         parameters: {
             query?: never;
             header: {
                 "Idempotency-Key": string;
             };

## apps/admin/src/api/owner-console-client.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/admin/src/api/owner-console-client.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/owner-console-client.ts
index ce0e1a0..ef949f2 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/admin/src/api/owner-console-client.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/owner-console-client.ts
@@ -1363,40 +1363,70 @@ const backupIntegrityStates = new Set([
 ]);
 const backupSummaryCountBands = new Set(["few", "many", "none", "single"]);
 const backupSummarySizeBands = new Set(["empty", "large", "medium", "small"]);
 const backupConfirmationLabelPattern =
   /^(?:backup-[A-Za-z0-9][A-Za-z0-9._-]{0,120}|post-deletion-[0-9a-f]{12}-[0-9a-f]{12})$/u;
 const backupHandlePattern = /^backh_v1_[A-Za-z0-9_]+$/u;
 const lifecycleCursorPattern = /^curh_v1_[A-Za-z0-9_]+$/u;
 const integrityHashPattern = /^[0-9a-f]{64}$/u;
 const profileClasses = new Set(["adult", "guest", "k2", "n1", "owner"]);
 const providerNames = new Set(["openai", "qwen"]);
-const providerAvailabilities = new Set([
+const providerReadAvailabilities = new Set([
+  "blocked",
   "disabled",
-  "enabled",
-  "pricing_required",
-  "review_required",
+  "ready",
   "unavailable",
 ]);
 const providerReviewStates = new Set([
   "current",
   "drifted",
+  "invalid",
   "missing",
-  "rejected",
+  "not_covered",
+  "not_yet_valid",
   "stale",
+  "unavailable",
 ]);
-const providerFreshnessStates = new Set([
+const providerPriceStates = new Set([
+  "ambiguous",
   "current",
-  "drifted",
+  "invalid",
   "missing",
+  "not_yet_valid",
   "stale",
 ]);
+const providerFxStates = new Set(["current", "invalid", "missing", "not_yet_valid", "stale"]);
+const providerActivationStates = new Set(["current", "missing", "not_required", "unavailable"]);
+const providerRouteAvailabilities = new Set(["blocked", "ready", "unavailable"]);
+const providerAccountingStates = new Set(["recorded", "unknown", "unavailable"]);
+const providerBudgetStates = new Set(["hard_stopped", "ok", "soft_warning", "unavailable"]);
+const providerFreezeStates = new Set(["invalid", "none", "present", "unavailable"]);
+const providerFreezeReasons = new Set([
+  "budget_total_invalid_unknown_overage",
+  "budget_total_missing_unknown_overage",
+  "deployment_lifecycle",
+  "estimate_overrun",
+  "hard_cap_actual_exceeded",
+  "privacy_shield",
+  "provider_usage_missing_unknown_overage",
+  "provider_usage_out_of_range_unknown_overage",
+  "provider_usage_partial_unknown_overage",
+]);
+const unknownOverageFreezeReasons = new Set([
+  "budget_total_invalid_unknown_overage",
+  "budget_total_missing_unknown_overage",
+  "provider_usage_missing_unknown_overage",
+  "provider_usage_out_of_range_unknown_overage",
+  "provider_usage_partial_unknown_overage",
+]);
+const digestPattern = /^[0-9a-f]{64}$/u;
+const modelSlugPattern = /^[A-Za-z0-9_.:-]{1,128}$/u;
 const providerPurposes = new Set([
   "cloud_reasoning",
   "cloud_stt",
   "cloud_tts",
 ]);
 const providerCategories = new Set(["llm", "stt", "tts"]);
 const memoryKinds = new Set([
   "episodic",
   "policy",
   "preference",
@@ -1488,48 +1518,21 @@ function isValidAdminRead(key: AdminReadKey, value: unknown): boolean {
     case "memories":
       return isPagedItemsView(value, isOpaqueMemoryView);
     case "profiles":
       return (
         hasExactKeys(value, ["next_cursor", "profiles"]) &&
         (value.next_cursor === null || (typeof value.next_cursor === "string" &&
           /^[A-Za-z0-9_-]{16,512}$/u.test(value.next_cursor))) &&
         isArrayOf(value.profiles, isProfileSummaryView)
       );
     case "budget":
-      return (
-        hasExactKeys(value, [
-          "generated_at",
-          "hard_limit_micros_sgd",
-          "month_key",
-          "pricing_state",
-          "projected_micros_sgd",
-          "provider_review_state",
-          "reserved_micros_sgd",
-          "soft_limit_micros_sgd",
-          "spent_micros_sgd",
-          "state",
-          "timezone",
-          "updated_at",
-        ]) &&
-        typeof value.generated_at === "string" &&
-        typeof value.month_key === "string" &&
-        typeof value.pricing_state === "string" &&
-        typeof value.provider_review_state === "string" &&
-        typeof value.state === "string" &&
-        typeof value.timezone === "string" &&
-        typeof value.updated_at === "string" &&
-        Number.isSafeInteger(value.hard_limit_micros_sgd) &&
-        Number.isSafeInteger(value.projected_micros_sgd) &&
-        Number.isSafeInteger(value.reserved_micros_sgd) &&
-        Number.isSafeInteger(value.soft_limit_micros_sgd) &&
-        Number.isSafeInteger(value.spent_micros_sgd)
-      );
+      return isOwnerBudgetView(value);
     case "offline":
       return (
         hasExactKeys(value, [
           "offline_asr_available",
           "prompt_catalog_version",
           "prompt_tests",
           "state",
           "updated_at",
         ]) &&
         typeof value.offline_asr_available === "boolean" &&
@@ -1556,22 +1559,21 @@ function isValidAdminRead(key: AdminReadKey, value: unknown): boolean {
     case "passkeys":
       return (
         hasExactKeys(value, ["passkeys"]) &&
         Array.isArray(value.passkeys) &&
         value.passkeys.length <= 32 &&
         value.passkeys.every(isPasskeyView)
       );
     case "privacy":
       return isPrivacyView(value);
     case "providers":
-      return hasExactKeys(value, ["providers"]) &&
-        isArrayOf(value.providers, isProviderView);
+      return isOwnerProviderListView(value);
     case "reachy":
       return (
         hasExactKeys(value, [
           "gesture_tests",
           "privacy_blocked",
           "ready",
           "state",
           "updated_at",
         ]) &&
         Array.isArray(value.gesture_tests) &&
@@ -1687,20 +1689,35 @@ function compareAwareRfc3339Timestamps(left: string, right: string): number {
 
   const leftFraction = leftMatch[7] ?? "";
   const rightFraction = rightMatch[7] ?? "";
   const width = Math.max(leftFraction.length, rightFraction.length);
   const normalizedLeft = leftFraction.padEnd(width, "0");
   const normalizedRight = rightFraction.padEnd(width, "0");
   if (normalizedLeft === normalizedRight) return 0;
   return normalizedLeft < normalizedRight ? -1 : 1;
 }
 
+function isDurationAtMostDays(start: string, end: string, days: number): boolean {
+  const startMatch = awareRfc3339TimestampPattern.exec(start);
+  const endMatch = awareRfc3339TimestampPattern.exec(end);
+  if (startMatch === null || endMatch === null) return false;
+  const width = Math.max((startMatch[7] ?? "").length, (endMatch[7] ?? "").length);
+  const scale = 10n ** BigInt(width);
+  const exactUnits = (value: string, match: RegExpExecArray): bigint => {
+    const seconds = Date.parse(`${value.slice(0, 19)}${match[8]}`) / 1_000;
+    const fraction = (match[7] ?? "").padEnd(width, "0") || "0";
+    return BigInt(seconds) * scale + BigInt(fraction);
+  };
+  const duration = exactUnits(end, endMatch) - exactUnits(start, startMatch);
+  return duration <= BigInt(days * 86_400) * scale;
+}
+
 function isBoundedSafeInteger(value: unknown, minimum: number, maximum: number): boolean {
   return Number.isSafeInteger(value) && Number(value) >= minimum && Number(value) <= maximum;
 }
 
 function isNonNegativeSafeInteger(value: unknown): boolean {
   return Number.isSafeInteger(value) && Number(value) >= 0;
 }
 
 function isNullableNonNegativeSafeInteger(value: unknown): boolean {
   return value === null || isNonNegativeSafeInteger(value);
@@ -1953,126 +1970,341 @@ function isProfileSummaryView(value: unknown): boolean {
     Array.from(value.display_label).every(character => {
       const point = character.codePointAt(0)!;
       return point >= 32 && point !== 127;
     }) &&
     typeof value.active === "boolean" &&
     enumHas(consentHealthStates, value.consent_health) &&
     isAwareRfc3339Timestamp(value.updated_at)
   );
 }
 
-function isProviderView(value: unknown): boolean {
-  if (!isRecord(value)) return false;
-  return (
-    hasExactKeys(value, [
-      "availability",
-      "enabled",
-      "hard_limit",
-      "pricing",
-      "provider",
-      "review",
-      "routes",
-      "updated_at",
-    ]) &&
-    enumHas(providerNames, value.provider) &&
-    typeof value.enabled === "boolean" &&
-    enumHas(providerAvailabilities, value.availability) &&
-    isProviderReviewStatusView(value.review) &&
-    isProviderPricingStatusView(value.pricing) &&
-    (value.hard_limit === null || isProviderHardLimitView(value.hard_limit)) &&
-    isArrayOf(value.routes, isProviderRouteView) &&
-    isString(value.updated_at)
+function isOwnerProviderListView(value: Record<string, unknown>): boolean {
+  if (
+    !hasExactKeys(value, [
+      "fx",
+      "generated_at",
+      "providers",
+      "runtime_identity_observed_at",
+    ]) ||
+    !isUtcRfc3339Timestamp(value.generated_at) ||
+    (value.runtime_identity_observed_at !== null &&
+      !isUtcRfc3339Timestamp(value.runtime_identity_observed_at)) ||
+    !isOwnerFxEvidenceView(value.fx) ||
+    !Array.isArray(value.providers) ||
+    value.providers.length < 1 ||
+    value.providers.length > 2 ||
+    !value.providers.every(isOwnerProviderView)
+  ) {
+    return false;
+  }
+  if (
+    typeof value.runtime_identity_observed_at === "string" &&
+    compareAwareRfc3339Timestamps(
+      value.runtime_identity_observed_at,
+      value.generated_at,
+    ) > 0
+  ) {
+    return false;
+  }
+  const providers = value.providers as Record<string, unknown>[];
+  const fx = value.fx as Record<string, unknown>;
+  if (
+    providers[0].provider !== "openai" ||
+    (providers.length === 2 && providers[1].provider !== "qwen")
+  ) {
+    return false;
+  }
+  const openai = providers[0];
+  if (!isRecord(openai.review) || !Array.isArray(openai.routes)) return false;
+  const review = openai.review;
+  const routes = openai.routes;
+  if (
+    value.runtime_identity_observed_at === null &&
+    routes.some((route) => isRecord(route) &&
+      (route.review_state === "current" || route.review_state === "drifted"))
+  ) {
+    return false;
+  }
+  if (
+    !hasTemporalEvidenceState(
+      fx.state,
+      fx.effective_at,
+      fx.expires_at,
+      value.generated_at,
+    ) ||
+    !hasTemporalEvidenceState(
+      review.state,
+      review.reviewed_at,
+      review.expires_at,
+      value.generated_at,
+    )
+  ) {
+    return false;
+  }
+  const structuralReviewStates = new Set(["invalid", "missing", "not_yet_valid", "stale"]);
+  const routeReviewStates = routes.map((route) =>
+    isRecord(route) ? route.review_state : undefined
+  );
+  if (
+    structuralReviewStates.has(String(review.state))
+      ? routeReviewStates.some((state) => state !== review.state)
+      : routeReviewStates.some((state) => structuralReviewStates.has(String(state)))
+  ) {
+    return false;
+  }
+  return routes.every((route) =>
+    isRecord(route) &&
+    isRecord(route.pricing) &&
+    isRecord(route.activation) &&
+    hasTemporalEvidenceState(
+      route.pricing.state,
+      route.pricing.effective_at,
+      route.pricing.expires_at,
+      value.generated_at as string,
+    ) &&
+    (route.activation.state !== "current" ||
+      (typeof route.activation.issued_at === "string" &&
+        typeof route.activation.expires_at === "string" &&
+        compareAwareRfc3339Timestamps(route.activation.issued_at, value.generated_at as string) <= 0 &&
+        compareAwareRfc3339Timestamps(value.generated_at as string, route.activation.expires_at) < 0)) &&
+    route.availability === expectedRouteAvailability(route, fx)
   );
 }
 
-function isProviderReviewStatusView(value: unknown): boolean {
-  if (!isRecord(value)) return false;
-  return (
-    hasExactKeys(value, [
-      "accepted",
-      "dashboard_sha256",
-      "expires_at",
-      "reviewed_at",
-      "source_sha256",
-      "state",
-    ]) &&
-    enumHas(providerReviewStates, value.state) &&
-    typeof value.accepted === "boolean" &&
-    isNullableString(value.reviewed_at) &&
-    isNullableString(value.expires_at) &&
-    isNullableString(value.source_sha256) &&
-    isNullableString(value.dashboard_sha256)
+function isOwnerProviderView(value: unknown): boolean {
+  if (!isRecord(value) || !hasExactKeys(value, [
+    "availability",
+    "configuration_enabled",
+    "provider",
+    "review",
+    "routes",
+    "toggle_supported",
+    "updated_at",
+  ]) || !enumHas(providerNames, value.provider) ||
+    !enumHas(providerReadAvailabilities, value.availability) ||
+    typeof value.toggle_supported !== "boolean" || value.updated_at !== null ||
+    !Array.isArray(value.routes) || value.routes.length > 3 ||
+    !value.routes.every(isOwnerProviderRouteView)) {
+    return false;
+  }
+  if (value.provider === "qwen") {
+    return typeof value.configuration_enabled === "boolean" &&
+      value.toggle_supported && value.review === null && value.routes.length === 0 &&
+      value.availability === (value.configuration_enabled ? "unavailable" : "disabled");
+  }
+  if (value.configuration_enabled !== null || value.toggle_supported ||
+    !isOwnerReviewEvidenceView(value.review) || value.routes.length !== 3) {
+    return false;
+  }
+  const routes = value.routes;
+  const matrix = [
+    ["cloud_stt", "stt", "gpt-transcribe"],
+    ["cloud_reasoning", "llm", "gpt-5.6-sol"],
+    ["cloud_tts", "tts", "tts-1"],
+  ];
+  if (!routes.every((route, index) =>
+    isRecord(route) && route.purpose === matrix[index][0] &&
+    route.category === matrix[index][1] && route.model === matrix[index][2]
+  )) return false;
+  const precedence = [
+    "invalid", "drifted", "unavailable", "missing", "not_covered",
+    "not_yet_valid", "stale", "current",
+  ];
+  const aggregateReview = precedence.find((state) =>
+    routes.some((route) => isRecord(route) && route.review_state === state)
   );
+  if (!isRecord(value.review) || value.review.state !== aggregateReview) return false;
+  const routeStates = routes.map((route) => isRecord(route) ? route.availability : undefined);
+  const aggregate = routeStates.every((state) => state === "ready")
+    ? "ready"
+    : routeStates.includes("unavailable") ? "unavailable" : "blocked";
+  return value.availability === aggregate;
+}
+
+function isOwnerReviewEvidenceView(value: unknown): boolean {
+  if (!isRecord(value) || !hasExactKeys(value, [
+    "dashboard_sha256", "expires_at", "hard_limit_micros_usd",
+    "reviewed_at", "source_sha256", "state",
+  ]) || !enumHas(providerReviewStates, value.state)) return false;
+  const metadata = [value.reviewed_at, value.expires_at, value.source_sha256,
+    value.dashboard_sha256, value.hard_limit_micros_usd];
+  if (value.state === "missing" || value.state === "invalid") {
+    return metadata.every((item) => item === null);
+  }
+  return isUtcRfc3339Timestamp(value.reviewed_at) &&
+    isUtcRfc3339Timestamp(value.expires_at) &&
+    isDigest(value.source_sha256) && isDigest(value.dashboard_sha256) &&
+    isBoundedSafeInteger(value.hard_limit_micros_usd, 1, 100_000_000) &&
+    compareAwareRfc3339Timestamps(value.reviewed_at, value.expires_at) < 0 &&
+    isDurationAtMostDays(value.reviewed_at, value.expires_at, 90);
+}
+
+function isOwnerPriceEvidenceView(value: unknown): boolean {
+  if (!isRecord(value) || !hasExactKeys(value, [
+    "effective_at", "expires_at", "pricing_version", "source_sha256", "state",
+  ]) || !enumHas(providerPriceStates, value.state)) return false;
+  const metadata = [value.pricing_version, value.effective_at, value.expires_at, value.source_sha256];
+  if (["ambiguous", "invalid", "missing"].includes(String(value.state))) {
+    return metadata.every((item) => item === null);
+  }
+  return isBoundedVersion(value.pricing_version) && isUtcRfc3339Timestamp(value.effective_at) &&
+    isUtcRfc3339Timestamp(value.expires_at) && isDigest(value.source_sha256) &&
+    compareAwareRfc3339Timestamps(value.effective_at, value.expires_at) < 0;
+}
+
+function isOwnerFxEvidenceView(value: unknown): boolean {
+  if (!isRecord(value) || !hasExactKeys(value, [
+    "effective_at", "expires_at", "fx_version", "micros_sgd_per_usd",
+    "source_sha256", "state",
+  ]) || !enumHas(providerFxStates, value.state)) return false;
+  const metadata = [value.fx_version, value.effective_at, value.expires_at,
+    value.source_sha256, value.micros_sgd_per_usd];
+  if (value.state === "invalid" || value.state === "missing") {
+    return metadata.every((item) => item === null);
+  }
+  return isBoundedVersion(value.fx_version) && isUtcRfc3339Timestamp(value.effective_at) &&
+    isUtcRfc3339Timestamp(value.expires_at) && isDigest(value.source_sha256) &&
+    isBoundedSafeInteger(value.micros_sgd_per_usd, 1, 10_000_000) &&
+    compareAwareRfc3339Timestamps(value.effective_at, value.expires_at) < 0;
+}
+
+function isOwnerActivationEvidenceView(value: unknown): boolean {
+  if (!isRecord(value) || !hasExactKeys(value, ["expires_at", "issued_at", "state"]) ||
+    !enumHas(providerActivationStates, value.state)) return false;
+  if (value.state !== "current") return value.issued_at === null && value.expires_at === null;
+  return isUtcRfc3339Timestamp(value.issued_at) && isUtcRfc3339Timestamp(value.expires_at) &&
+    compareAwareRfc3339Timestamps(value.issued_at, value.expires_at) < 0;
+}
+
+function isOwnerProviderRouteView(value: unknown): boolean {
+  if (!isRecord(value) || !hasExactKeys(value, [
+    "activation", "availability", "category", "model", "pricing", "purpose", "review_state",
+  ]) || !enumHas(providerPurposes, value.purpose) || !enumHas(providerCategories, value.category) ||
+    !modelSlugPattern.test(String(value.model)) ||
+    !enumHas(providerRouteAvailabilities, value.availability) ||
+    !enumHas(providerReviewStates, value.review_state) ||
+    !isOwnerPriceEvidenceView(value.pricing) || !isOwnerActivationEvidenceView(value.activation)) {
+    return false;
+  }
+  const expected = value.purpose === "cloud_stt" ? ["stt", "gpt-transcribe"]
+    : value.purpose === "cloud_reasoning" ? ["llm", "gpt-5.6-sol"] : ["tts", "tts-1"];
+  if (value.category !== expected[0] || value.model !== expected[1] || !isRecord(value.activation)) {
+    return false;
+  }
+  if ((value.purpose === "cloud_reasoning") !== (value.activation.state === "not_required")) {
+    return false;
+  }
+  const unavailable = value.review_state === "unavailable" || value.activation.state === "unavailable";
+  const locallyReady = value.review_state === "current" && isRecord(value.pricing) &&
+    value.pricing.state === "current" && ["current", "not_required"].includes(String(value.activation.state));
+  return unavailable ? value.availability === "unavailable"
+    : value.availability !== "unavailable" && (value.availability !== "ready" || locallyReady);
+}
+
+function expectedRouteAvailability(
+  route: Record<string, unknown>,
+  fx: Record<string, unknown>,
+): string {
+  if (!isRecord(route.activation) || !isRecord(route.pricing)) return "blocked";
+  if (route.review_state === "unavailable" || route.activation.state === "unavailable") {
+    return "unavailable";
+  }
+  return route.review_state === "current" && route.pricing.state === "current" &&
+    fx.state === "current" && ["current", "not_required"].includes(String(route.activation.state))
+    ? "ready" : "blocked";
 }
 
-function isProviderPricingStatusView(value: unknown): boolean {
-  if (!isRecord(value)) return false;
-  return (
-    hasExactKeys(value, [
-      "effective_at",
-      "expires_at",
-      "fx_source_sha256",
-      "fx_version",
-      "price_source_sha256",
-      "pricing_version",
-      "state",
-    ]) &&
-    enumHas(providerFreshnessStates, value.state) &&
-    isNullableString(value.pricing_version) &&
-    isNullableString(value.fx_version) &&
-    isNullableString(value.effective_at) &&
-    isNullableString(value.expires_at) &&
-    isNullableString(value.price_source_sha256) &&
-    isNullableString(value.fx_source_sha256)
-  );
+function hasTemporalEvidenceState(
+  state: unknown,
+  startsAt: unknown,
+  expiresAt: unknown,
+  generatedAt: string,
+): boolean {
+  if (typeof startsAt !== "string" || typeof expiresAt !== "string") return true;
+  if (state === "not_yet_valid") {
+    return compareAwareRfc3339Timestamps(startsAt, generatedAt) > 0;
+  }
+  if (state === "stale") {
+    return compareAwareRfc3339Timestamps(expiresAt, generatedAt) <= 0;
+  }
+  return compareAwareRfc3339Timestamps(startsAt, generatedAt) <= 0 &&
+    compareAwareRfc3339Timestamps(generatedAt, expiresAt) < 0;
 }
 
-function isProviderHardLimitView(value: unknown): boolean {
-  if (!isRecord(value)) return false;
-  return (
-    hasExactKeys(value, [
-      "currency",
-      "enforcement_status",
-      "interval",
-      "project_identity_state",
-      "runtime_admin_key_present",
-      "runtime_credential_kind",
-      "threshold_micros_usd",
-    ]) &&
-    Number.isSafeInteger(value.threshold_micros_usd) &&
-    value.currency === "USD" &&
-    value.interval === "provider_month" &&
-    value.enforcement_status === "enforcing" &&
-    value.runtime_credential_kind === "project_service_account" &&
-    value.runtime_admin_key_present === false &&
-    value.project_identity_state === "bound"
-  );
+function isDigest(value: unknown): value is string {
+  return typeof value === "string" && digestPattern.test(value) && value !== "0".repeat(64);
 }
 
-function isProviderRouteView(value: unknown): boolean {
-  if (!isRecord(value)) return false;
-  return (
-    hasExactKeys(value, [
-      "availability",
-      "category",
-      "configured_model",
-      "pricing_state",
-      "purpose",
-      "review_state",
-    ]) &&
-    enumHas(providerPurposes, value.purpose) &&
-    enumHas(providerCategories, value.category) &&
-    isString(value.configured_model) &&
-    enumHas(providerAvailabilities, value.availability) &&
-    enumHas(providerReviewStates, value.review_state) &&
-    enumHas(providerFreshnessStates, value.pricing_state)
-  );
+function isBoundedVersion(value: unknown): value is string {
+  if (typeof value !== "string") return false;
+  const points = Array.from(value);
+  return points.length >= 1 && points.length <= 128 && points.every((character) => {
+    const point = character.codePointAt(0);
+    return point !== undefined && point > 31 && (point < 127 || point > 159) &&
+      (point < 0xd800 || point > 0xdfff);
+  });
+}
+
+function isUtcRfc3339Timestamp(value: unknown): value is string {
+  return isAwareRfc3339Timestamp(value) && /(?:Z|\+00:00)$/u.test(value);
+}
+
+function isOwnerBudgetView(value: Record<string, unknown>): boolean {
+  if (!hasExactKeys(value, [
+    "accounting_state", "freeze", "generated_at", "hard_limit_micros_sgd", "month_key",
+    "pricing_state", "projected_micros_sgd", "provider_review_state", "reserved_micros_sgd",
+    "soft_limit_micros_sgd", "spent_micros_sgd", "state", "timezone", "updated_at",
+  ]) || !isUtcRfc3339Timestamp(value.generated_at) || value.timezone !== "Asia/Singapore" ||
+    typeof value.month_key !== "string" || !enumHas(providerPriceStates, value.pricing_state) ||
+    !enumHas(providerReviewStates, value.provider_review_state) ||
+    !enumHas(providerAccountingStates, value.accounting_state) ||
+    !enumHas(providerBudgetStates, value.state) || value.updated_at !== null ||
+    !isBoundedSafeInteger(value.soft_limit_micros_sgd, 0, 150_000_000) ||
+    !isBoundedSafeInteger(value.hard_limit_micros_sgd, 0, 150_000_000) ||
+    Number(value.soft_limit_micros_sgd) > Number(value.hard_limit_micros_sgd) ||
+    !isOwnerBudgetFreezeView(value.freeze)) return false;
+  const generated = new Date(Date.parse(value.generated_at) + 8 * 3_600_000);
+  const expectedMonth = `${generated.getUTCFullYear().toString().padStart(4, "0")}-${(generated.getUTCMonth() + 1).toString().padStart(2, "0")}`;
+  if (value.month_key !== expectedMonth) return false;
+  const amounts = [value.spent_micros_sgd, value.reserved_micros_sgd, value.projected_micros_sgd];
+  const amountValid = (amount: unknown) => amount === null || isBoundedSafeInteger(amount, 0, 9_000_000_000_000_000);
+  if (!amounts.every(amountValid)) return false;
+  if (value.accounting_state === "unavailable") {
+    if (!amounts.every((amount) => amount === null)) return false;
+  } else if (amounts.some((amount) => amount === null) ||
+    Number(value.spent_micros_sgd) + Number(value.reserved_micros_sgd) !== Number(value.projected_micros_sgd)) {
+    return false;
+  }
+  const freeze = value.freeze as Record<string, unknown>;
+  if (typeof freeze.recorded_at === "string" &&
+    compareAwareRfc3339Timestamps(freeze.recorded_at, value.generated_at) > 0) return false;
+  if ((freeze.state === "invalid" ||
+    (freeze.state === "present" && unknownOverageFreezeReasons.has(String(freeze.reason_code)))) &&
+    value.accounting_state === "recorded") return false;
+  const projected = value.projected_micros_sgd;
+  const expectedState = ["invalid", "present"].includes(String(freeze.state)) ? "hard_stopped"
+    : freeze.state === "unavailable" || value.accounting_state !== "recorded" || projected === null
+      ? "unavailable"
+      : Number(projected) > Number(value.hard_limit_micros_sgd) ? "hard_stopped"
+        : value.provider_review_state !== "current" || value.pricing_state !== "current" ? "unavailable"
+          : Number(projected) > Number(value.soft_limit_micros_sgd) ? "soft_warning" : "ok";
+  return value.state === expectedState;
+}
+
+function isOwnerBudgetFreezeView(value: unknown): boolean {
+  if (!isRecord(value) || !hasExactKeys(value, ["reason_code", "recorded_at", "state"]) ||
+    !enumHas(providerFreezeStates, value.state)) return false;
+  if (value.state === "present") {
+    return enumHas(providerFreezeReasons, value.reason_code) &&
+      isUtcRfc3339Timestamp(value.recorded_at);
+  }
+  return value.reason_code === null && value.recorded_at === null;
 }
 
 function hasCommonMemoryKeys(value: Record<string, unknown>): boolean {
   return (
     typeof value.memory_handle === "string" &&
     value.memory_handle.length >= 16 &&
     value.memory_handle.length <= 128 &&
     /^memh_v1_[A-Za-z0-9_]+$/u.test(value.memory_handle) &&
     enumHas(memoryKinds, value.kind) &&
     enumHas(memoryStates, value.state) &&

## apps/admin/src/api/owner-console-client.test.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/admin/src/api/owner-console-client.test.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/owner-console-client.test.ts
index 00df959..4f23906 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/admin/src/api/owner-console-client.test.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/owner-console-client.test.ts
@@ -147,20 +147,111 @@ function searchStatusFixture() {
     pricing_version: "openai-search-pricing-v1",
     provider_review_age_seconds: 60,
     provider_review_version: "openai-search-review-v1",
     reserved_cost_micro_sgd: 2_000,
     schema_version: "1.0",
     search_tool_version: "web-search-v1",
     valid_until: "2026-08-27T09:00:30Z",
   };
 }
 
+function providerListFixture() {
+  const review = {
+    dashboard_sha256: "b".repeat(64),
+    expires_at: "2026-12-19T08:00:00.123456Z",
+    hard_limit_micros_usd: 100_000_000,
+    reviewed_at: "2026-09-20T08:00:00.123456Z",
+    source_sha256: "a".repeat(64),
+    state: "current",
+  };
+  const price = (source: string) => ({
+    effective_at: "2026-09-20T08:00:00Z",
+    expires_at: "2026-10-21T08:00:00Z",
+    pricing_version: "मूल्य-価格-2026-09-21",
+    source_sha256: source.repeat(64),
+    state: "current",
+  });
+  const activation = {
+    expires_at: "2026-09-21T09:00:00Z",
+    issued_at: "2026-09-21T07:00:00Z",
+    state: "current",
+  };
+  return {
+    fx: {
+      effective_at: "2026-09-20T08:00:00Z",
+      expires_at: "2026-09-22T08:00:00Z",
+      fx_version: "मास-汇率-2026-09-21",
+      micros_sgd_per_usd: 1_350_000,
+      source_sha256: "f".repeat(64),
+      state: "current",
+    },
+    generated_at: "2026-09-21T08:00:00Z",
+    providers: [{
+      availability: "ready",
+      configuration_enabled: null,
+      provider: "openai",
+      review,
+      routes: [
+        {
+          activation,
+          availability: "ready",
+          category: "stt",
+          model: "gpt-transcribe",
+          pricing: price("c"),
+          purpose: "cloud_stt",
+          review_state: "current",
+        },
+        {
+          activation: {expires_at: null, issued_at: null, state: "not_required"},
+          availability: "ready",
+          category: "llm",
+          model: "gpt-5.6-sol",
+          pricing: price("d"),
+          purpose: "cloud_reasoning",
+          review_state: "current",
+        },
+        {
+          activation,
+          availability: "ready",
+          category: "tts",
+          model: "tts-1",
+          pricing: price("e"),
+          purpose: "cloud_tts",
+          review_state: "current",
+        },
+      ],
+      toggle_supported: false,
+      updated_at: null,
+    }],
+    runtime_identity_observed_at: "2026-09-21T07:59:59Z",
+  };
+}
+
+function budgetFixture() {
+  return {
+    accounting_state: "recorded",
+    freeze: {reason_code: null, recorded_at: null, state: "none"},
+    generated_at: "2026-09-21T08:00:00Z",
+    hard_limit_micros_sgd: 150_000_000,
+    month_key: "2026-09",
+    pricing_state: "current",
+    projected_micros_sgd: 50_000_000,
+    provider_review_state: "current",
+    reserved_micros_sgd: 10_000_000,
+    soft_limit_micros_sgd: 100_000_000,
+    spent_micros_sgd: 40_000_000,
+    state: "ok",
+    timezone: "Asia/Singapore",
+    updated_at: null,
+  };
+}
+
 function lanSession(): LoopbackSessionView {
   return {
     absolute_expires_at: "2026-08-27T10:00:00Z",
     access_mode: "lan_https",
     csrf_token: csrfToken,
     idle_expires_at: "2026-08-27T09:30:00Z",
     loopback_token: null,
     proof_nonce: null,
   };
 }
@@ -1578,20 +1669,234 @@ describe("owner console browser client", () => {
     });
 
     await expect(client.read("approvals")).rejects.toThrow(
       "approvals response is invalid",
     );
     await expect(client.read("providers")).rejects.toThrow(
       "providers response is invalid",
     );
   });
 
+  it("accepts the exact GET-specific provider and budget projections", async () => {
+    Object.defineProperty(window, "location", {
+      configurable: true,
+      value: new URL("http://127.0.0.1:4173/"),
+    });
+    const providers = providerListFixture();
+    const budget = budgetFixture();
+    const fetchImpl: FetchLike = vi
+      .fn()
+      .mockResolvedValueOnce(jsonResponse(200, providers, secondNonce))
+      .mockResolvedValueOnce(jsonResponse(200, budget, thirdNonce));
+    const client = createAdminApiClient({
+      baseOrigin: "http://127.0.0.1:4173",
+      fetch: fetchImpl,
+      initialSession: session(),
+      signProof: async () => "proof.signature",
+    });
+
+    await expect(client.read("providers")).resolves.toEqual(providers);
+    await expect(client.read("budget")).resolves.toEqual(budget);
+  });
+
+  it("preserves route-specific review facts under the aggregate precedence", async () => {
+    Object.defineProperty(window, "location", {
+      configurable: true,
+      value: new URL("http://127.0.0.1:4173/"),
+    });
+    const providers = structuredClone(providerListFixture());
+    providers.providers[0].availability = "blocked";
+    providers.providers[0].review.state = "not_covered";
+    providers.providers[0].routes[1].availability = "blocked";
+    providers.providers[0].routes[1].review_state = "not_covered";
+    const client = createAdminApiClient({
+      baseOrigin: "http://127.0.0.1:4173",
+      fetch: vi.fn().mockResolvedValueOnce(jsonResponse(200, providers, secondNonce)),
+      initialSession: session(),
+      signProof: async () => "proof.signature",
+    });
+
+    await expect(client.read("providers")).resolves.toEqual(providers);
+  });
+
+  it("accepts known freeze hard stops when accounting is unreadable", async () => {
+    Object.defineProperty(window, "location", {
+      configurable: true,
+      value: new URL("http://127.0.0.1:4173/"),
+    });
+    const freezes = [
+      {reason_code: null, recorded_at: null, state: "invalid"},
+      {
+        reason_code: "provider_usage_partial_unknown_overage",
+        recorded_at: "2026-09-21T07:59:59Z",
+        state: "present",
+      },
+    ];
+    for (const freeze of freezes) {
+      const budget = {
+        ...budgetFixture(),
+        accounting_state: "unavailable",
+        freeze,
+        projected_micros_sgd: null,
+        reserved_micros_sgd: null,
+        spent_micros_sgd: null,
+        state: "hard_stopped",
+      };
+      const client = createAdminApiClient({
+        baseOrigin: "http://127.0.0.1:4173",
+        fetch: vi.fn().mockResolvedValueOnce(jsonResponse(200, budget, secondNonce)),
+        initialSession: session(),
+        signProof: async () => "proof.signature",
+      });
+      await expect(client.read("budget")).resolves.toEqual(budget);
+    }
+  });
+
+  it("rejects provider projections with partial, unknown, or inconsistent evidence", async () => {
+    Object.defineProperty(window, "location", {
+      configurable: true,
+      value: new URL("http://127.0.0.1:4173/"),
+    });
+    const invalidProviders: unknown[] = [];
+    const addMutation = (mutate: (value: ReturnType<typeof providerListFixture>) => void) => {
+      const value = structuredClone(providerListFixture());
+      mutate(value);
+      invalidProviders.push(value);
+    };
+    addMutation((value) => {
+      Object.assign(value, {unknown: true});
+    });
+    addMutation((value) => {
+      delete (value as Partial<typeof value>).runtime_identity_observed_at;
+    });
+    addMutation((value) => {
+      value.runtime_identity_observed_at = null as unknown as string;
+    });
+    addMutation((value) => {
+      value.runtime_identity_observed_at = null as unknown as string;
+      value.providers[0].availability = "blocked";
+      value.providers[0].review.state = "not_covered";
+      value.providers[0].routes[1].availability = "blocked";
+      value.providers[0].routes[1].review_state = "not_covered";
+    });
+    addMutation((value) => {
+      value.providers[0].review.expires_at = "2026-12-19T08:00:00.123457Z";
+    });
+    addMutation((value) => {
+      value.fx.micros_sgd_per_usd = true as unknown as number;
+    });
+    addMutation((value) => {
+      value.fx.micros_sgd_per_usd = 1_350_000.5;
+    });
+    addMutation((value) => {
+      value.fx.state = "stale";
+      value.fx.expires_at = "2026-09-21T07:59:59Z";
+    });
+    addMutation((value) => {
+      value.providers[0].review.source_sha256 = null as unknown as string;
+    });
+    addMutation((value) => {
+      value.providers[0].routes[0].pricing.source_sha256 = "d".repeat(64);
+      value.providers[0].routes[1].pricing.source_sha256 = "d".repeat(64);
+      value.providers[0].routes[1].purpose = "cloud_stt";
+    });
+    addMutation((value) => {
+      value.providers[0].routes[1].activation.state = "current";
+    });
+    addMutation((value) => {
+      value.providers[0].availability = "blocked";
+      value.providers[0].review.state = "not_covered";
+      value.providers[0].routes[0].availability = "blocked";
+      value.providers[0].routes[0].review_state = "stale";
+      value.providers[0].routes[1].availability = "blocked";
+      value.providers[0].routes[1].review_state = "not_covered";
+    });
+    addMutation((value) => {
+      value.providers[0].routes[2].activation.state = "unavailable";
+    });
+    addMutation((value) => {
+      value.providers[0].updated_at = "2026-09-21T08:00:00Z" as unknown as null;
+    });
+
+    for (const invalid of invalidProviders) {
+      const client = createAdminApiClient({
+        baseOrigin: "http://127.0.0.1:4173",
+        fetch: vi.fn().mockResolvedValueOnce(jsonResponse(200, invalid, secondNonce)),
+        initialSession: session(),
+        signProof: async () => "proof.signature",
+      });
+      await expect(client.read("providers")).rejects.toThrow();
+    }
+  });
+
+  it("rejects budget projections with unsafe totals or incoherent state", async () => {
+    Object.defineProperty(window, "location", {
+      configurable: true,
+      value: new URL("http://127.0.0.1:4173/"),
+    });
+    const invalidBudgets: unknown[] = [];
+    const addMutation = (mutate: (value: ReturnType<typeof budgetFixture>) => void) => {
+      const value = structuredClone(budgetFixture());
+      mutate(value);
+      invalidBudgets.push(value);
+    };
+    addMutation((value) => {
+      Object.assign(value, {unknown: true});
+    });
+    addMutation((value) => {
+      value.spent_micros_sgd = true as unknown as number;
+    });
+    addMutation((value) => {
+      value.spent_micros_sgd = 1.5;
+    });
+    addMutation((value) => {
+      value.projected_micros_sgd = 9_000_000_000_000_001;
+    });
+    addMutation((value) => {
+      value.projected_micros_sgd = 49_999_999;
+    });
+    addMutation((value) => {
+      value.accounting_state = "unavailable";
+    });
+    addMutation((value) => {
+      value.freeze = {
+        reason_code: "privacy_shield",
+        recorded_at: "2026-09-21T07:59:59Z",
+        state: "present",
+      } as unknown as typeof value.freeze;
+    });
+    addMutation((value) => {
+      value.freeze = {
+        reason_code: null,
+        recorded_at: null,
+        state: "invalid",
+      } as typeof value.freeze;
+      value.state = "hard_stopped";
+    });
+    addMutation((value) => {
+      value.provider_review_state = "stale";
+    });
+    addMutation((value) => {
+      value.updated_at = "2026-09-21T08:00:00Z" as unknown as null;
+    });
+
+    for (const invalid of invalidBudgets) {
+      const client = createAdminApiClient({
+        baseOrigin: "http://127.0.0.1:4173",
+        fetch: vi.fn().mockResolvedValueOnce(jsonResponse(200, invalid, secondNonce)),
+        initialSession: session(),
+        signProof: async () => "proof.signature",
+      });
+      await expect(client.read("budget")).rejects.toThrow();
+    }
+  });
+
   it("rejects active privacy state without the complete canonical effect registry", async () => {
     Object.defineProperty(window, "location", {
       configurable: true,
       value: new URL("http://127.0.0.1:4173/"),
     });
     const fetchImpl: FetchLike = vi.fn(async () =>
       jsonResponse(
         200,
         {
           edge_acknowledged: true,

## tests/contract/test_owner_provider_budget_read_dtos.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/contract/test_owner_provider_budget_read_dtos.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_owner_provider_budget_read_dtos.py
index e69de29..45e410f 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/contract/test_owner_provider_budget_read_dtos.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_owner_provider_budget_read_dtos.py
@@ -0,0 +1,601 @@
+from __future__ import annotations
+
+from copy import deepcopy
+from datetime import UTC, datetime, timedelta, timezone
+from typing import Any, cast
+
+import pytest
+from pydantic import ValidationError
+from tuntun_core.api.provider_budget_read_dtos import (
+    OWNER_PROVIDER_BUDGET_READ_DTO_MODELS,
+    OwnerActivationEvidenceView,
+    OwnerBudgetFreezeView,
+    OwnerBudgetView,
+    OwnerFxEvidenceView,
+    OwnerPriceEvidenceView,
+    OwnerProviderListView,
+    OwnerProviderView,
+    OwnerReviewEvidenceView,
+)
+
+NOW = datetime(2026, 9, 21, 8, 0, tzinfo=UTC)
+SHA_A = "a" * 64
+SHA_B = "b" * 64
+SHA_C = "c" * 64
+SHA_D = "d" * 64
+SHA_E = "e" * 64
+
+
+def _review(**overrides: Any) -> dict[str, object]:
+    value: dict[str, object] = {
+        "state": "current",
+        "reviewed_at": NOW - timedelta(days=1),
+        "expires_at": NOW + timedelta(days=30),
+        "source_sha256": SHA_A,
+        "dashboard_sha256": SHA_B,
+        "hard_limit_micros_usd": 100_000_000,
+    }
+    value.update(overrides)
+    return value
+
+
+def _price(source: str, **overrides: Any) -> dict[str, object]:
+    value: dict[str, object] = {
+        "state": "current",
+        "pricing_version": "openai-2026-09-21",
+        "effective_at": NOW - timedelta(days=1),
+        "expires_at": NOW + timedelta(days=30),
+        "source_sha256": source,
+    }
+    value.update(overrides)
+    return value
+
+
+def _activation(state: str = "current") -> dict[str, object]:
+    if state == "current":
+        return {
+            "state": state,
+            "issued_at": NOW - timedelta(hours=1),
+            "expires_at": NOW + timedelta(hours=1),
+        }
+    return {"state": state, "issued_at": None, "expires_at": None}
+
+
+def _route(
+    purpose: str,
+    category: str,
+    model: str,
+    source: str,
+    *,
+    availability: str = "ready",
+    review_state: str = "current",
+    activation_state: str = "current",
+    price_overrides: dict[str, object] | None = None,
+) -> dict[str, object]:
+    price = _price(source)
+    if price_overrides:
+        price.update(price_overrides)
+    return {
+        "purpose": purpose,
+        "category": category,
+        "model": model,
+        "availability": availability,
+        "review_state": review_state,
+        "pricing": price,
+        "activation": _activation(activation_state),
+    }
+
+
+def _openai(**overrides: Any) -> dict[str, object]:
+    value: dict[str, object] = {
+        "provider": "openai",
+        "configuration_enabled": None,
+        "toggle_supported": False,
+        "availability": "ready",
+        "review": _review(),
+        "routes": (
+            _route("cloud_stt", "stt", "gpt-transcribe", SHA_C),
+            _route(
+                "cloud_reasoning",
+                "llm",
+                "gpt-5.6-sol",
+                SHA_D,
+                activation_state="not_required",
+            ),
+            _route("cloud_tts", "tts", "tts-1", SHA_E),
+        ),
+        "updated_at": None,
+    }
+    value.update(overrides)
+    return value
+
+
+def _provider_list(**overrides: Any) -> dict[str, object]:
+    value: dict[str, object] = {
+        "generated_at": NOW,
+        "runtime_identity_observed_at": NOW - timedelta(seconds=1),
+        "fx": {
+            "state": "current",
+            "fx_version": "mas-2026-09-21",
+            "effective_at": NOW - timedelta(days=1),
+            "expires_at": NOW + timedelta(days=1),
+            "source_sha256": SHA_A,
+            "micros_sgd_per_usd": 1_350_000,
+        },
+        "providers": (_openai(),),
+    }
+    value.update(overrides)
+    return value
+
+
+def _budget(**overrides: Any) -> dict[str, object]:
+    value: dict[str, object] = {
+        "generated_at": NOW,
+        "month_key": "2026-09",
+        "timezone": "Asia/Singapore",
+        "soft_limit_micros_sgd": 100_000_000,
+        "hard_limit_micros_sgd": 150_000_000,
+        "spent_micros_sgd": 40_000_000,
+        "reserved_micros_sgd": 10_000_000,
+        "projected_micros_sgd": 50_000_000,
+        "accounting_state": "recorded",
+        "freeze": {"state": "none", "reason_code": None, "recorded_at": None},
+        "state": "ok",
+        "provider_review_state": "current",
+        "pricing_state": "current",
+        "updated_at": None,
+    }
+    value.update(overrides)
+    return value
+
+
+def test_read_models_have_exact_fields_and_strict_frozen_contracts() -> None:
+    assert tuple(model.__name__ for model in OWNER_PROVIDER_BUDGET_READ_DTO_MODELS) == (
+        "OwnerReviewEvidenceView",
+        "OwnerPriceEvidenceView",
+        "OwnerFxEvidenceView",
+        "OwnerActivationEvidenceView",
+        "OwnerProviderRouteView",
+        "OwnerProviderView",
+        "OwnerProviderListView",
+        "OwnerBudgetFreezeView",
+        "OwnerBudgetView",
+    )
+    assert tuple(OwnerReviewEvidenceView.model_fields) == (
+        "state",
+        "reviewed_at",
+        "expires_at",
+        "source_sha256",
+        "dashboard_sha256",
+        "hard_limit_micros_usd",
+    )
+    assert tuple(OwnerProviderView.model_fields) == (
+        "provider",
+        "configuration_enabled",
+        "toggle_supported",
+        "availability",
+        "review",
+        "routes",
+        "updated_at",
+    )
+    assert tuple(OwnerBudgetView.model_fields) == (
+        "generated_at",
+        "month_key",
+        "timezone",
+        "soft_limit_micros_sgd",
+        "hard_limit_micros_sgd",
+        "spent_micros_sgd",
+        "reserved_micros_sgd",
+        "projected_micros_sgd",
+        "accounting_state",
+        "freeze",
+        "state",
+        "provider_review_state",
+        "pricing_state",
+        "updated_at",
+    )
+    for model in OWNER_PROVIDER_BUDGET_READ_DTO_MODELS:
+        assert model.model_config.get("strict") is True
+        assert model.model_config.get("extra") == "forbid"
+        assert model.model_config.get("frozen") is True
+
+    parsed = OwnerProviderListView.model_validate(_provider_list())
+    with pytest.raises(ValidationError):
+        parsed.generated_at = NOW + timedelta(seconds=1)
+    with pytest.raises(ValidationError, match="unexpected"):
+        OwnerProviderListView.model_validate(_provider_list(unexpected=True))
+
+
+@pytest.mark.parametrize(
+    ("state", "metadata"),
+    [
+        ("missing", False),
+        ("invalid", False),
+        ("not_yet_valid", True),
+        ("stale", True),
+        ("not_covered", True),
+        ("unavailable", True),
+        ("drifted", True),
+        ("current", True),
+    ],
+)
+def test_review_states_require_truthful_complete_evidence(state: str, metadata: bool) -> None:
+    payload = _review(state=state)
+    if not metadata:
+        payload.update(
+            reviewed_at=None,
+            expires_at=None,
+            source_sha256=None,
+            dashboard_sha256=None,
+            hard_limit_micros_usd=None,
+        )
+    assert OwnerReviewEvidenceView.model_validate(payload).state == state
+
+    broken = deepcopy(payload)
+    broken["source_sha256"] = None if metadata else SHA_A
+    with pytest.raises(ValidationError, match="review evidence"):
+        OwnerReviewEvidenceView.model_validate(broken)
+
+
+def test_evidence_contracts_reject_bad_intervals_values_and_unknown_states() -> None:
+    assert OwnerReviewEvidenceView.model_validate(
+        _review(reviewed_at=NOW, expires_at=NOW + timedelta(days=90))
+    ).expires_at == NOW + timedelta(days=90)
+    with pytest.raises(ValidationError, match="90 days"):
+        OwnerReviewEvidenceView.model_validate(
+            _review(reviewed_at=NOW, expires_at=NOW + timedelta(days=90, microseconds=1))
+        )
+    for bad in (True, 100_000_000.0, 0, 100_000_001):
+        with pytest.raises(ValidationError):
+            OwnerReviewEvidenceView.model_validate(_review(hard_limit_micros_usd=bad))
+    with pytest.raises(ValidationError):
+        OwnerReviewEvidenceView.model_validate(_review(state="rejected"))
+    with pytest.raises(ValidationError):
+        OwnerReviewEvidenceView.model_validate(_review(source_sha256="0" * 64))
+    with pytest.raises(ValidationError, match="UTC"):
+        OwnerReviewEvidenceView.model_validate(
+            _review(reviewed_at=NOW.astimezone(timezone(timedelta(hours=8))))
+        )
+
+    missing_price = {
+        "state": "missing",
+        "pricing_version": None,
+        "effective_at": None,
+        "expires_at": None,
+        "source_sha256": None,
+    }
+    assert OwnerPriceEvidenceView.model_validate(missing_price).state == "missing"
+    assert OwnerPriceEvidenceView.model_validate(missing_price | {"state": "ambiguous"}).state == (
+        "ambiguous"
+    )
+    with pytest.raises(ValidationError, match="price evidence"):
+        OwnerPriceEvidenceView.model_validate(missing_price | {"pricing_version": "v1"})
+
+    fx = _provider_list()["fx"]
+    assert isinstance(fx, dict)
+    for bad in (True, 1_350_000.0, 0, 10_000_001):
+        with pytest.raises(ValidationError):
+            OwnerFxEvidenceView.model_validate(fx | {"micros_sgd_per_usd": bad})
+    with pytest.raises(ValidationError):
+        OwnerFxEvidenceView.model_validate(fx | {"state": "ambiguous"})
+
+
+def test_provider_list_requires_exact_frozen_routes_and_preserves_distinct_price_hashes() -> None:
+    parsed = OwnerProviderListView.model_validate(_provider_list())
+    openai = parsed.providers[0]
+    assert tuple((route.purpose, route.category, route.model) for route in openai.routes) == (
+        ("cloud_stt", "stt", "gpt-transcribe"),
+        ("cloud_reasoning", "llm", "gpt-5.6-sol"),
+        ("cloud_tts", "tts", "tts-1"),
+    )
+    assert tuple(route.pricing.source_sha256 for route in openai.routes) == (
+        SHA_C,
+        SHA_D,
+        SHA_E,
+    )
+    assert openai.updated_at is None
+
+    for routes in (
+        openai.routes[:-1],
+        (openai.routes[0], openai.routes[0], openai.routes[2]),
+        (openai.routes[1], openai.routes[0], openai.routes[2]),
+    ):
+        payload = _provider_list(
+            providers=(_openai(routes=tuple(route.model_dump() for route in routes)),)
+        )
+        with pytest.raises(ValidationError, match="frozen OpenAI route matrix"):
+            OwnerProviderListView.model_validate(payload)
+
+
+def test_route_review_states_preserve_facts_and_use_frozen_aggregate_precedence() -> None:
+    routes = list(cast(tuple[dict[str, object], ...], _openai()["routes"]))
+    routes[1] = routes[1] | {"availability": "blocked", "review_state": "not_covered"}
+    provider = _openai(
+        availability="blocked",
+        review=_review(state="not_covered"),
+        routes=tuple(routes),
+    )
+    parsed = OwnerProviderListView.model_validate(_provider_list(providers=(provider,)))
+    assert tuple(route.review_state for route in parsed.providers[0].routes) == (
+        "current",
+        "not_covered",
+        "current",
+    )
+    with pytest.raises(ValidationError, match="runtime identity"):
+        OwnerProviderListView.model_validate(
+            _provider_list(
+                providers=(provider,),
+                runtime_identity_observed_at=None,
+            )
+        )
+    with pytest.raises(ValidationError, match="aggregate"):
+        OwnerProviderView.model_validate(provider | {"review": _review(state="stale")})
+    contradictory_routes = list(routes)
+    contradictory_routes[0] = contradictory_routes[0] | {
+        "availability": "blocked",
+        "review_state": "stale",
+    }
+    contradictory_provider = _openai(
+        availability="blocked",
+        review=_review(state="not_covered"),
+        routes=tuple(contradictory_routes),
+    )
+    with pytest.raises(ValidationError, match="route review"):
+        OwnerProviderListView.model_validate(_provider_list(providers=(contradictory_provider,)))
+
+
+def test_catalog_versions_and_identity_observation_are_truthful() -> None:
+    value = _provider_list()
+    value["fx"] = value["fx"] | {"fx_version": "मास-汇率-2026-09-21"}  # type: ignore[operator]
+    routes = list(value["providers"][0]["routes"])  # type: ignore[index]
+    routes[0] = routes[0] | {
+        "pricing": routes[0]["pricing"] | {"pricing_version": "मूल्य-価格-2026-09-21"}
+    }
+    value["providers"][0]["routes"] = tuple(routes)  # type: ignore[index]
+    parsed = OwnerProviderListView.model_validate(value)
+    assert parsed.fx.fx_version == "मास-汇率-2026-09-21"
+    with pytest.raises(ValidationError):
+        OwnerProviderListView.model_validate(
+            value | {"fx": value["fx"] | {"fx_version": "bad\nversion"}}  # type: ignore[operator]
+        )
+    with pytest.raises(ValidationError, match="runtime identity"):
+        OwnerProviderListView.model_validate(_provider_list(runtime_identity_observed_at=None))
+
+
+def test_provider_configuration_activation_fx_and_aggregate_states_are_consistent() -> None:
+    qwen_disabled = {
+        "provider": "qwen",
+        "configuration_enabled": False,
+        "toggle_supported": True,
+        "availability": "disabled",
+        "review": None,
+        "routes": (),
+        "updated_at": None,
+    }
+    parsed = OwnerProviderListView.model_validate(
+        _provider_list(providers=(_openai(), qwen_disabled))
+    )
+    assert tuple(provider.provider for provider in parsed.providers) == ("openai", "qwen")
+    with pytest.raises(ValidationError, match="Qwen"):
+        OwnerProviderView.model_validate(qwen_disabled | {"availability": "ready"})
+    with pytest.raises(ValidationError, match="OpenAI"):
+        OwnerProviderView.model_validate(_openai(configuration_enabled=True))
+
+    stale_fx = {
+        "state": "stale",
+        "fx_version": "mas-2026-09-21",
+        "effective_at": NOW - timedelta(days=2),
+        "expires_at": NOW - timedelta(seconds=1),
+        "source_sha256": SHA_A,
+        "micros_sgd_per_usd": 1_350_000,
+    }
+    openai_routes = cast(tuple[dict[str, object], ...], _openai()["routes"])
+    blocked_routes = tuple(route | {"availability": "blocked"} for route in openai_routes)
+    blocked_openai = _openai(availability="blocked", routes=blocked_routes)
+    assert (
+        OwnerProviderListView.model_validate(
+            _provider_list(fx=stale_fx, providers=(blocked_openai,))
+        ).fx.state
+        == "stale"
+    )
+    with pytest.raises(ValidationError, match="blocked route"):
+        OwnerProviderListView.model_validate(_provider_list(fx=stale_fx))
+
+    unavailable_route = _route(
+        "cloud_stt",
+        "stt",
+        "gpt-transcribe",
+        SHA_C,
+        availability="unavailable",
+        activation_state="unavailable",
+    )
+    with pytest.raises(ValidationError, match="aggregate"):
+        OwnerProviderView.model_validate(
+            _openai(routes=(unavailable_route, *_openai()["routes"][1:]))  # type: ignore[index]
+        )
+
+
+def test_provider_list_checks_state_timestamps_against_generation_time() -> None:
+    future_price = _route(
+        "cloud_stt",
+        "stt",
+        "gpt-transcribe",
+        SHA_C,
+        availability="blocked",
+        price_overrides={
+            "state": "not_yet_valid",
+            "effective_at": NOW + timedelta(seconds=1),
+            "expires_at": NOW + timedelta(days=1),
+        },
+    )
+    routes = (future_price, *_openai()["routes"][1:])  # type: ignore[index]
+    assert (
+        OwnerProviderListView.model_validate(
+            _provider_list(providers=(_openai(availability="blocked", routes=routes),))
+        )
+        .providers[0]
+        .routes[0]
+        .pricing.state
+        == "not_yet_valid"
+    )
+
+    invalid_time = deepcopy(_provider_list())
+    invalid_time["providers"][0]["routes"][0]["pricing"]["effective_at"] = NOW + timedelta(  # type: ignore[index]
+        seconds=1
+    )
+    with pytest.raises(ValidationError, match="current price"):
+        OwnerProviderListView.model_validate(invalid_time)
+
+
+def test_budget_allows_exact_aggregate_limit_and_rejects_bool_float_or_wrong_sum() -> None:
+    maximum = 9_000_000_000_000_000
+    parsed = OwnerBudgetView.model_validate(
+        _budget(
+            spent_micros_sgd=maximum - 1,
+            reserved_micros_sgd=1,
+            projected_micros_sgd=maximum,
+            state="hard_stopped",
+        )
+    )
+    assert parsed.projected_micros_sgd == maximum
+    for bad in (True, 1.0, maximum + 1):
+        with pytest.raises(ValidationError):
+            OwnerBudgetView.model_validate(_budget(spent_micros_sgd=bad))
+    with pytest.raises(ValidationError, match="exactly"):
+        OwnerBudgetView.model_validate(_budget(projected_micros_sgd=49_999_999))
+
+
+def test_budget_accounting_freeze_and_precedence_states_are_truthful() -> None:
+    unavailable = OwnerBudgetView.model_validate(
+        _budget(
+            spent_micros_sgd=None,
+            reserved_micros_sgd=None,
+            projected_micros_sgd=None,
+            accounting_state="unavailable",
+            state="unavailable",
+        )
+    )
+    assert unavailable.projected_micros_sgd is None
+    with pytest.raises(ValidationError, match="accounting"):
+        OwnerBudgetView.model_validate(_budget(spent_micros_sgd=None, accounting_state="recorded"))
+
+    freeze = {
+        "state": "present",
+        "reason_code": "privacy_shield",
+        "recorded_at": NOW - timedelta(seconds=1),
+    }
+    assert OwnerBudgetView.model_validate(_budget(freeze=freeze, state="hard_stopped")).state == (
+        "hard_stopped"
+    )
+    with pytest.raises(ValidationError, match="freeze"):
+        OwnerBudgetView.model_validate(_budget(freeze=freeze, state="ok"))
+    with pytest.raises(ValidationError, match="freeze evidence"):
+        OwnerBudgetFreezeView.model_validate(
+            {"state": "invalid", "reason_code": "privacy_shield", "recorded_at": NOW}
+        )
+
+    invalid_freeze = {"state": "invalid", "reason_code": None, "recorded_at": None}
+    with pytest.raises(ValidationError, match="unknown accounting"):
+        OwnerBudgetView.model_validate(_budget(freeze=invalid_freeze, state="hard_stopped"))
+    assert (
+        OwnerBudgetView.model_validate(
+            _budget(
+                accounting_state="unknown",
+                freeze=invalid_freeze,
+                state="hard_stopped",
+            )
+        ).accounting_state
+        == "unknown"
+    )
+    unknown_overage_freeze = {
+        "state": "present",
+        "reason_code": "provider_usage_partial_unknown_overage",
+        "recorded_at": NOW - timedelta(seconds=1),
+    }
+    with pytest.raises(ValidationError, match="unknown accounting"):
+        OwnerBudgetView.model_validate(_budget(freeze=unknown_overage_freeze, state="hard_stopped"))
+    assert (
+        OwnerBudgetView.model_validate(
+            _budget(
+                accounting_state="unknown",
+                freeze=unknown_overage_freeze,
+                state="hard_stopped",
+            )
+        ).accounting_state
+        == "unknown"
+    )
+    for unreadable_freeze in (invalid_freeze, unknown_overage_freeze):
+        unreadable = OwnerBudgetView.model_validate(
+            _budget(
+                accounting_state="unavailable",
+                freeze=unreadable_freeze,
+                projected_micros_sgd=None,
+                reserved_micros_sgd=None,
+                spent_micros_sgd=None,
+                state="hard_stopped",
+            )
+        )
+        assert unreadable.accounting_state == "unavailable"
+        assert unreadable.state == "hard_stopped"
+
+    assert (
+        OwnerBudgetView.model_validate(
+            _budget(spent_micros_sgd=90_000_000, projected_micros_sgd=100_000_000)
+        ).state
+        == "ok"
+    )
+    assert (
+        OwnerBudgetView.model_validate(
+            _budget(
+                spent_micros_sgd=100_000_000,
+                reserved_micros_sgd=1,
+                projected_micros_sgd=100_000_001,
+                state="soft_warning",
+            )
+        ).state
+        == "soft_warning"
+    )
+    assert (
+        OwnerBudgetView.model_validate(
+            _budget(
+                spent_micros_sgd=140_000_000,
+                reserved_micros_sgd=10_000_000,
+                projected_micros_sgd=150_000_000,
+                state="soft_warning",
+            )
+        ).state
+        == "soft_warning"
+    )
+    with pytest.raises(ValidationError, match="provider"):
+        OwnerBudgetView.model_validate(_budget(provider_review_state="stale"))
+
+
+def test_budget_requires_singapore_month_and_null_aggregate_timestamp() -> None:
+    assert OwnerBudgetView.model_validate(_budget()).updated_at is None
+    with pytest.raises(ValidationError):
+        OwnerBudgetView.model_validate(_budget(updated_at=NOW))
+    with pytest.raises(ValidationError, match="month_key"):
+        OwnerBudgetView.model_validate(_budget(month_key="2026-08"))
+    with pytest.raises(ValidationError, match="recorded_at"):
+        OwnerBudgetView.model_validate(
+            _budget(
+                freeze={
+                    "state": "present",
+                    "reason_code": "privacy_shield",
+                    "recorded_at": NOW + timedelta(seconds=1),
+                },
+                state="hard_stopped",
+            )
+        )
+
+
+def test_required_nullable_fields_cannot_be_omitted() -> None:
+    for model, payload, field in (
+        (OwnerReviewEvidenceView, _review(), "hard_limit_micros_usd"),
+        (OwnerActivationEvidenceView, _activation(), "expires_at"),
+        (OwnerProviderListView, _provider_list(), "runtime_identity_observed_at"),
+        (OwnerBudgetView, _budget(), "updated_at"),
+    ):
+        del payload[field]
+        with pytest.raises(ValidationError, match=field):
+            model.model_validate(payload)

## tests/contract/test_owner_api_contract.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/contract/test_owner_api_contract.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_owner_api_contract.py
index 46cf12b..85941c4 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/contract/test_owner_api_contract.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_owner_api_contract.py
@@ -146,29 +146,29 @@ EXPECTED_OWNER_API_V1_ROUTES: tuple[tuple[str, str, str, str], ...] = (
         "/api/v1/approvals/{approval_id}/edit-approve",
         "ApprovalEditDecisionRequest",
         "ApprovalView",
     ),
     (
         "POST",
         "/api/v1/approvals/{approval_id}/reject",
         "ApprovalDecisionRequest",
         "ApprovalView",
     ),
-    ("GET", "/api/v1/providers", "Empty", "ProviderListView"),
+    ("GET", "/api/v1/providers", "Empty", "OwnerProviderListView"),
     ("PATCH", "/api/v1/providers/{provider}", "ProviderPatchRequest", "ProviderView"),
     (
         "POST",
         "/api/v1/providers/{provider}/review",
         "ProviderReviewRequest",
         "ProviderReviewView",
     ),
-    ("GET", "/api/v1/budget", "Empty", "BudgetView"),
+    ("GET", "/api/v1/budget", "Empty", "OwnerBudgetView"),
     ("PATCH", "/api/v1/budget", "BudgetPatchRequest", "BudgetView"),
     ("GET", "/api/v1/reachy", "Empty", "ReachyView"),
     (
         "POST",
         "/api/v1/reachy/gestures/{gesture}/test",
         "GestureTestRequest",
         "AcceptedOperationView",
     ),
     ("GET", "/api/v1/offline", "Empty", "OfflineCapabilityView"),
     (

## tests/contract/test_owner_admin_dtos.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/contract/test_owner_admin_dtos.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_owner_admin_dtos.py
index 571d0d6..cd4607e 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/contract/test_owner_admin_dtos.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_owner_admin_dtos.py
@@ -1,15 +1,17 @@
 from __future__ import annotations
 
 import copy
+import hashlib
 import importlib
 import inspect
+import json
 from datetime import UTC, datetime, timedelta
 from types import ModuleType
 from typing import Any
 from uuid import UUID
 
 import pytest
 from pydantic import ValidationError
 
 SERVER_OWNED_AUTHORITY_FIELDS = frozenset(
     {
@@ -122,40 +124,57 @@ TARGET_OWNER_ADMIN_ROWS = (
         "/api/v1/approvals/{approval_id}/edit-approve",
         "ApprovalEditDecisionRequest",
         "ApprovalView",
     ),
     (
         "POST",
         "/api/v1/approvals/{approval_id}/reject",
         "ApprovalDecisionRequest",
         "ApprovalView",
     ),
-    ("GET", "/api/v1/providers", "Empty", "ProviderListView"),
+    ("GET", "/api/v1/providers", "Empty", "OwnerProviderListView"),
     ("PATCH", "/api/v1/providers/{provider}", "ProviderPatchRequest", "ProviderView"),
     (
         "POST",
         "/api/v1/providers/{provider}/review",
         "ProviderReviewRequest",
         "ProviderReviewView",
     ),
-    ("GET", "/api/v1/budget", "Empty", "BudgetView"),
+    ("GET", "/api/v1/budget", "Empty", "OwnerBudgetView"),
     ("PATCH", "/api/v1/budget", "BudgetPatchRequest", "BudgetView"),
 )
 
 
 def _module(name: str) -> ModuleType:
     try:
         return importlib.import_module(name)
     except ModuleNotFoundError as error:
         raise AssertionError(f"missing public owner API contract module {name}") from error
 
 
+def test_legacy_provider_and_budget_mutation_response_schemas_are_frozen() -> None:
+    admin_dtos = _admin_dtos()
+    expected_hashes = {
+        "ProviderView": "705640ac9aa2f3c11a512ff9c388ccf6f175a2d676318941de04f5caa433410a",
+        "ProviderReviewView": "95c3a5549d7c93e546bc0c19d14809160d2bd01027b5a7d67949ee883f9aedc5",
+        "BudgetView": "b7926b049ff7360a43b672d64d5e41313bcb4f2a9ddaa9e71b9b2c917426b6fa",
+    }
+
+    actual_hashes = {}
+    for name in expected_hashes:
+        schema = getattr(admin_dtos, name).model_json_schema()
+        canonical = json.dumps(schema, sort_keys=True, separators=(",", ":")).encode()
+        actual_hashes[name] = hashlib.sha256(canonical).hexdigest()
+
+    assert actual_hashes == expected_hashes
+
+
 def _admin_dtos() -> ModuleType:
     return _module("tuntun_core.api.owner_admin_dtos")
 
 
 def _route_rows() -> tuple[tuple[str, str, str, str], ...]:
     route_contract = _module("tuntun_core.api.route_contract")
     return tuple(
         (route.method, route.path, route.request, route.response)
         for route in route_contract.OWNER_API_V1_ROUTES
     )
@@ -291,21 +310,24 @@ def test_owner_admin_dtos_cover_exact_route_contract_names_without_duplicates()
     route_names = {
         row[2].removeprefix("text/event-stream ")
         for row in TARGET_OWNER_ADMIN_ROWS
         if row[2] != "Empty"
     } | {
         row[3].removeprefix("text/event-stream ")
         for row in TARGET_OWNER_ADMIN_ROWS
         if row[3] not in {"204", "Empty"}
     }
 
-    assert route_names == set(expected_names)
+    assert route_names == (set(expected_names) - {"ProviderListView"}) | {
+        "OwnerProviderListView",
+        "OwnerBudgetView",
+    }
     assert set(expected_names) <= set(admin_dtos.__all__)
     for name in expected_names:
         assert hasattr(admin_dtos, name)
 
     routed_models = admin_dtos.OWNER_ADMIN_ROUTE_DTO_MODELS
     assert type(routed_models) is tuple
     assert tuple(model.__name__ for model in routed_models) == expected_names
     assert len(routed_models) == len(set(routed_models)) == len(expected_names)
     assert {getattr(admin_dtos, name) for name in expected_names} == set(routed_models)
 

## tests/unit/admin/client-types.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/unit/admin/client-types.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/admin/client-types.ts
index 3656dbb..9d75add 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/unit/admin/client-types.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/admin/client-types.ts
@@ -4,20 +4,22 @@ import {
   TuntunClient,
 } from "../../../apps/admin/src/api/client";
 
 declare const client: TuntunClient;
 declare const stepUp: (required: StepUpRequired) => Promise<string>;
 
 const preparedMutationId = "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588c";
 const idempotencyKey = "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588b";
 
 void client.request("GET", "/api/v1/overview");
+void client.request("GET", "/api/v1/providers");
+void client.request("GET", "/api/v1/budget");
 void client.request("GET", "/api/v1/audit", {query: {limit: 25}});
 void client.request("GET", "/api/v1/backups", {
   query: {cursor: "curh_v1_AAAAAAAAAAAAAAAA"},
 });
 void client.request("GET", "/api/v1/backups", {query: {cursor: null}});
 void client.request("GET", "/api/v1/memories", {
   query: {
     consent_health: [
       "blocked",
       "current",
@@ -47,20 +49,29 @@ void client.request("POST", "/api/v1/auth/step-up/pin", {
   },
 });
 void client.mutate(
   "PATCH",
   "/api/v1/budget",
   {
     body: {hard_limit_micros_sgd: 150_000_000},
   },
   stepUp,
 );
+void client.mutate(
+  "PATCH",
+  "/api/v1/providers/{provider}",
+  {
+    body: {desired_provider: {enabled: false}},
+    path: {provider: "openai"},
+  },
+  stepUp,
+);
 void client.mutate("POST", "/api/v1/privacy/activate", {
   body: {reason_code: "owner_console"},
 });
 void client.raw("GET", "/api/v1/status/events");
 void client.download("/api/v1/downloads/{one_time_token}", {
   path: {one_time_token: "download-token-0000000000000000001"},
 });
 const artifact: Promise<OwnerDownloadArtifact> = client.downloadArtifact(
   "/api/v1/downloads/{one_time_token}",
   {path: {one_time_token: "download-token-0000000000000000001"}},

## tests/unit/admin/owner-console-client-types.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/unit/admin/owner-console-client-types.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/admin/owner-console-client-types.ts
index c03f375..6a0fcc4 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/unit/admin/owner-console-client-types.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/admin/owner-console-client-types.ts
@@ -1,16 +1,18 @@
 import {
+  type AdminReadViews,
   type AdminMutationRequest,
   createAdminApiClient,
   type OwnerDownloadArtifact,
 } from "../../../apps/admin/src/api/owner-console-client";
 import type {ConsentListView} from "../../../apps/admin/src/api/consent-contract";
+import type {components} from "../../../apps/admin/src/api/generated/admin-v1";
 
 declare const client: ReturnType<typeof createAdminApiClient>;
 declare const stepUp: Parameters<typeof client.mutate>[1];
 
 const profileId = "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588f";
 const profileConsents: Promise<ConsentListView> = client.profileConsents(profileId);
 void profileConsents;
 declare const consentList: Awaited<typeof profileConsents>;
 const nullableDecisionTime: string | null = consentList.consents[0].updated_at;
 const closedConsentState:
@@ -47,20 +49,69 @@ const downloadArtifact: Promise<OwnerDownloadArtifact> = client.downloadOneTime(
   "download-token-0000000000000000001",
 );
 void downloadArtifact;
 const firstBackupPage = client.backupPage();
 const nextBackupPage = client.backupPage("curh_v1_AAAAAAAAAAAAAAAA");
 const nullBackupPage = client.backupPage(null);
 void firstBackupPage;
 void nextBackupPage;
 void nullBackupPage;
 
+declare const providerRead: AdminReadViews["providers"];
+const nullableRuntimeIdentityObservation: string | null =
+  providerRead.runtime_identity_observed_at;
+const nullableProviderConfiguration: boolean | null =
+  providerRead.providers[0].configuration_enabled;
+const providerAggregateTimestamp: null = providerRead.providers[0].updated_at;
+const closedReviewState:
+  | "current"
+  | "drifted"
+  | "invalid"
+  | "missing"
+  | "not_covered"
+  | "not_yet_valid"
+  | "stale"
+  | "unavailable" = providerRead.providers[0].routes[0].review_state;
+void nullableRuntimeIdentityObservation;
+void nullableProviderConfiguration;
+void providerAggregateTimestamp;
+void closedReviewState;
+// @ts-expect-error GET provider projections do not expose the legacy mutable enabled field.
+void providerRead.providers[0].enabled;
+
+declare const budgetRead: AdminReadViews["budget"];
+const nullableRecordedAmount: number | null = budgetRead.spent_micros_sgd;
+const budgetAggregateTimestamp: null = budgetRead.updated_at;
+void nullableRecordedAmount;
+void budgetAggregateTimestamp;
+const incompleteBudget: AdminReadViews["budget"] = {
+  ...budgetRead,
+  // @ts-expect-error GET budget projections require an accounting state.
+  accounting_state: undefined,
+};
+void incompleteBudget;
+
+type LegacyProviderMutationView = Omit<
+  components["schemas"]["tuntun_core.api.owner_admin_dtos.ProviderView"],
+  "$defs"
+>;
+type LegacyBudgetMutationView = Omit<
+  components["schemas"]["tuntun_core.api.owner_admin_dtos.BudgetView"],
+  "$defs"
+>;
+declare const legacyProviderMutation: LegacyProviderMutationView;
+declare const legacyBudgetMutation: LegacyBudgetMutationView;
+const preservedProviderEnabled: boolean = legacyProviderMutation.enabled;
+const preservedBudgetUpdatedAt: string = legacyBudgetMutation.updated_at;
+void preservedProviderEnabled;
+void preservedBudgetUpdatedAt;
+
 declare const backupPage: Awaited<typeof firstBackupPage>;
 const nullableSummaryLabel: string | null = backupPage.items[0].confirmation_label;
 void nullableSummaryLabel;
 const sessionRevision: number = client.sessionRevision();
 void sessionRevision;
 const stopSessionChanges = client.subscribeSessionChanges((revision) => {
   const nextRevision: number = revision;
   void nextRevision;
 });
 stopSessionChanges();

## apps/core/src/tuntun_core/adapters/sqlcipher/owner_provider_budget_views.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/owner_provider_budget_views.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/owner_provider_budget_views.py
index e69de29..acd1df4 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/owner_provider_budget_views.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/owner_provider_budget_views.py
@@ -0,0 +1,861 @@
+"""Owner-authorized provider and budget evidence views over one SQLCipher store."""
+
+from __future__ import annotations
+
+import asyncio
+import re
+from collections.abc import Callable
+from datetime import UTC, datetime, timedelta
+from typing import Protocol
+from uuid import UUID
+
+from sqlalchemy.exc import SQLAlchemyError
+from tuntun_contracts.base import parse_contract_json
+from tuntun_contracts.policy import AdminSessionPrincipal
+from tuntun_contracts.ports import ClockPort
+from tuntun_core.api.owner_auth import OwnerRequestContext
+from tuntun_core.api.provider_budget_read_dtos import (
+    AccountingState,
+    ActivationState,
+    BudgetState,
+    FreezeReasonCode,
+    FreezeState,
+    OwnerActivationEvidenceView,
+    OwnerBudgetFreezeView,
+    OwnerBudgetView,
+    OwnerFxEvidenceView,
+    OwnerPriceEvidenceView,
+    OwnerProviderListView,
+    OwnerProviderRouteView,
+    OwnerProviderView,
+    OwnerReviewEvidenceView,
+    PriceState,
+    ProviderAvailability,
+    ProviderCategory,
+    ProviderPurpose,
+    ProviderRouteAvailability,
+    ReviewState,
+)
+from tuntun_core.bootstrap.owner_provider_budget_sources import OwnerProviderBudgetReadSources
+from tuntun_core.services.budget.accounting import (
+    BudgetAccountingUnavailable,
+    read_budget_accounting_snapshot,
+)
+from tuntun_core.services.budget.catalog_assessment import (
+    FxAssessment,
+    PriceAssessment,
+    assess_fx,
+    assess_route_prices,
+)
+from tuntun_core.services.budget.freeze_assessment import (
+    BudgetFreezeAssessment,
+    assess_budget_freeze,
+)
+from tuntun_core.services.budget.guard import BudgetTurnBindingV1
+from tuntun_core.services.budget.month import singapore_month_key
+from tuntun_core.services.providers.openai_speech_activation_commissioning import (
+    require_current_openai_speech_activation,
+    require_current_openai_speech_policy_in_transaction,
+)
+from tuntun_core.services.providers.review import (
+    ProviderReviewAssessment,
+    RuntimeProviderIdentity,
+    assess_openai_review,
+)
+from tuntun_core.services.providers.tts_activation import (
+    parse_cloud_stt_activation_evidence,
+    parse_cloud_tts_activation_evidence,
+)
+from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol
+
+from .async_unit_of_work import AsyncUnitOfWork, AsyncUnitOfWorkFactory
+from .cloud_activation_evidence import CloudActivationEvidenceMissing
+
+_UNAVAILABLE = "owner_provider_budget_unavailable"
+_POLICY_UNAVAILABLE = "owner_provider_budget_policy_unavailable"
+_REVIEW_KEY = "provider.review.openai"
+_FREEZE_PREFIX = "budget.cloud_egress_freeze."
+_BINDING_PREFIX = "budget.turn."
+_MAX_REVIEW_BYTES = 32_768
+_MAX_FREEZE_BYTES = 2_048
+_MAX_BINDING_BYTES = 2_048
+_MONTH = re.compile(r"^[0-9]{4}-(?:0[1-9]|1[0-2])$")
+_ROUTES: tuple[tuple[ProviderPurpose, ProviderCategory, str], ...] = (
+    ("cloud_stt", "stt", "gpt-transcribe"),
+    ("cloud_reasoning", "llm", "gpt-5.6-sol"),
+    ("cloud_tts", "tts", "tts-1"),
+)
+_REVIEW_PRECEDENCE: tuple[ReviewState, ...] = (
+    "invalid",
+    "drifted",
+    "unavailable",
+    "missing",
+    "not_covered",
+    "not_yet_valid",
+    "stale",
+    "current",
+)
+_PRICE_PRECEDENCE: tuple[PriceState, ...] = (
+    "invalid",
+    "ambiguous",
+    "missing",
+    "not_yet_valid",
+    "stale",
+    "current",
+)
+
+
+class OwnerMetadataAuthority(Protocol):
+    async def require_current_in_uow(
+        self,
+        uow: object,
+        context: OwnerRequestContext,
+        now: datetime,
+    ) -> OwnerRequestContext: ...
+
+
+def _utc(value: datetime) -> datetime:
+    if type(value) is not datetime or value.utcoffset() != timedelta(0):
+        raise PermissionError(_UNAVAILABLE)
+    return value.astimezone(UTC)
+
+
+def _later(previous: datetime, current: datetime) -> datetime:
+    normalized = _utc(current)
+    if normalized < previous:
+        raise PermissionError(_UNAVAILABLE)
+    return normalized
+
+
+async def _run_sync_without_detach[ResultT](operation: Callable[[], ResultT]) -> ResultT:
+    """Run blocking source I/O outside SQL ownership and finish it before cancellation."""
+
+    loop = asyncio.get_running_loop()
+    worker = loop.run_in_executor(None, operation)
+    cancellation: asyncio.CancelledError | None = None
+    while not worker.done():
+        try:
+            await asyncio.shield(worker)
+        except asyncio.CancelledError as error:
+            if cancellation is None:
+                cancellation = error
+        except BaseException:
+            pass
+    try:
+        result = worker.result()
+    except BaseException as operation_error:
+        if cancellation is not None:
+            raise cancellation from None
+        raise operation_error
+    if cancellation is not None:
+        raise cancellation
+    return result
+
+
+class SqlOwnerProviderBudgetReader:
+    def __init__(
+        self,
+        *,
+        household_id: UUID,
+        async_uow_factory: AsyncUnitOfWorkFactory,
+        clock: ClockPort,
+        authority: OwnerMetadataAuthority,
+        sources: OwnerProviderBudgetReadSources,
+    ) -> None:
+        if (
+            type(household_id) is not UUID
+            or household_id.int == 0
+            or type(async_uow_factory) is not AsyncUnitOfWorkFactory
+            or not callable(getattr(clock, "now", None))
+            or not callable(getattr(authority, "require_current_in_uow", None))
+            or type(sources) is not OwnerProviderBudgetReadSources
+        ):
+            raise TypeError("owner provider budget composition is incomplete")
+        self._household_id = household_id
+        self._factory = async_uow_factory
+        self._clock = clock
+        self._authority = authority
+        self._sources = sources
+
+    def _context(self, context: OwnerRequestContext) -> None:
+        if (
+            type(context) is not OwnerRequestContext
+            or type(context.principal) is not AdminSessionPrincipal
+        ):
+            raise TypeError("owner provider budget requires exact owner context")
+        principal = context.principal
+        AdminSessionPrincipal.model_validate(principal.model_dump(mode="python"), strict=True)
+        OwnerRequestContext(
+            principal=principal,
+            lan_origin_generation=context.lan_origin_generation,
+        )
+        for value in (principal.admin_session_id, principal.household_id, principal.subject_id):
+            if type(value) is not UUID:
+                raise TypeError("owner provider budget requires exact principal UUIDs")
+        for epoch in (
+            principal.owner_generation,
+            principal.profile_version,
+            principal.session_version,
+        ):
+            if type(epoch) is not int or epoch < 1:
+                raise TypeError("owner provider budget requires exact principal epochs")
+        for timestamp in (
+            principal.authenticated_at,
+            principal.idle_expires_at,
+            principal.absolute_expires_at,
+        ):
+            _utc(timestamp)
+        if principal.household_id != self._household_id:
+            raise PermissionError("owner_provider_budget_household_mismatch")
+
+    async def _authorize(
+        self,
+        uow: AsyncUnitOfWork,
+        context: OwnerRequestContext,
+        now: datetime,
+    ) -> None:
+        current = await self._authority.require_current_in_uow(uow, context, now)
+        if type(current) is not OwnerRequestContext or current != context:
+            raise PermissionError(_POLICY_UNAVAILABLE)
+        principal = current.principal
+        if (
+            not principal.authenticated_at
+            <= now
+            < min(
+                principal.idle_expires_at,
+                principal.absolute_expires_at,
+            )
+        ):
+            raise PermissionError(_POLICY_UNAVAILABLE)
+
+    async def _begin_read(
+        self,
+        context: OwnerRequestContext,
+    ) -> tuple[datetime, RuntimeProviderIdentity | None, datetime | None]:
+        self._context(context)
+        started_at = _utc(self._clock.now())
+        async with self._factory() as uow:
+            await self._authorize(uow, context, started_at)
+            await uow.rollback()
+        after_authorization = _later(started_at, self._clock.now())
+        try:
+            identity = await _run_sync_without_detach(
+                lambda: self._sources.runtime_identities.require_current("openai")
+            )
+        except asyncio.CancelledError:
+            raise
+        except Exception:
+            identity = None
+        identity_completed_at = _later(after_authorization, self._clock.now())
+        if type(identity) is not RuntimeProviderIdentity:
+            return identity_completed_at, None, None
+        return identity_completed_at, identity, identity_completed_at
+
+    async def providers(self, context: OwnerRequestContext) -> OwnerProviderListView:
+        previous, runtime_identity, identity_observed_at = await self._begin_read(context)
+        observed_at = _later(previous, self._clock.now())
+        identity_fields = _identity_fields(runtime_identity)
+        async with self._factory() as uow:
+            await self._authorize(uow, context, observed_at)
+            try:
+                raw, updated_at, activation = await uow.run_sync(
+                    lambda transaction: _provider_storage_snapshot(
+                        transaction,
+                        identity_fields=identity_fields,
+                        observed_at=observed_at,
+                        sources=self._sources,
+                    )
+                )
+            except asyncio.CancelledError:
+                raise
+            except Exception:
+                raise PermissionError(_UNAVAILABLE) from None
+            terminal_at = _later(observed_at, self._clock.now())
+            await self._authorize(uow, context, terminal_at)
+            await uow.rollback()
+        published_at = _later(terminal_at, self._clock.now())
+        try:
+            reviews = _review_assessments(raw, updated_at, observed_at, runtime_identity)
+            prices = _price_assessments(self._sources, observed_at)
+            fx = assess_fx(self._sources.price_catalog, observed_at=observed_at)
+            boundaries = _assessment_boundaries(reviews, prices, fx, activation)
+            self._publication_boundary(context, observed_at, published_at, boundaries)
+            return _provider_view(
+                observed_at=observed_at,
+                identity_observed_at=identity_observed_at,
+                reviews=reviews,
+                prices=prices,
+                fx=fx,
+                activation=activation,
+                sources=self._sources,
+            )
+        except PermissionError:
+            raise
+        except Exception:
+            raise PermissionError(_UNAVAILABLE) from None
+
+    async def budget(self, context: OwnerRequestContext) -> OwnerBudgetView:
+        previous, runtime_identity, _identity_observed_at = await self._begin_read(context)
+        observed_at = _later(previous, self._clock.now())
+        month_key = singapore_month_key(observed_at)
+        async with self._factory() as uow:
+            await self._authorize(uow, context, observed_at)
+            try:
+                raw, updated_at, accounting, freeze = await uow.run_sync(
+                    lambda transaction: _budget_storage_snapshot(
+                        transaction,
+                        household_id=self._household_id,
+                        month_key=month_key,
+                        observed_at=observed_at,
+                    )
+                )
+            except asyncio.CancelledError:
+                raise
+            except Exception:
+                raise PermissionError(_UNAVAILABLE) from None
+            terminal_at = _later(observed_at, self._clock.now())
+            await self._authorize(uow, context, terminal_at)
+            await uow.rollback()
+        published_at = _later(terminal_at, self._clock.now())
+        try:
+            reviews = _review_assessments(raw, updated_at, observed_at, runtime_identity)
+            prices = _price_assessments(self._sources, observed_at)
+            fx = assess_fx(self._sources.price_catalog, observed_at=observed_at)
+            boundaries = _assessment_boundaries(reviews, prices, fx, None)
+            self._publication_boundary(context, observed_at, published_at, boundaries)
+            return _budget_view(
+                observed_at=observed_at,
+                month_key=month_key,
+                accounting=accounting,
+                freeze=freeze,
+                reviews=reviews,
+                prices=prices,
+                fx=fx,
+                sources=self._sources,
+            )
+        except PermissionError:
+            raise
+        except Exception:
+            raise PermissionError(_UNAVAILABLE) from None
+
+    def _publication_boundary(
+        self,
+        context: OwnerRequestContext,
+        observed_at: datetime,
+        published_at: datetime,
+        boundaries: tuple[datetime, ...],
+    ) -> None:
+        principal = context.principal
+        if (
+            singapore_month_key(published_at) != singapore_month_key(observed_at)
+            or not principal.authenticated_at
+            <= published_at
+            < min(principal.idle_expires_at, principal.absolute_expires_at)
+            or any(published_at >= boundary for boundary in boundaries)
+        ):
+            raise PermissionError(_UNAVAILABLE)
+
+
+def _identity_fields(identity: RuntimeProviderIdentity | None) -> tuple[object, ...] | None:
+    if identity is None:
+        return None
+    try:
+        return (
+            identity.project_id_commitment_sha256,
+            identity.credential_kind,
+            identity.admin_key_present,
+            identity.credential_keychain_service,
+            identity.credential_keychain_account,
+        )
+    except (AttributeError, TypeError):
+        return None
+
+
+def _identity_from_fields(fields: tuple[object, ...] | None) -> RuntimeProviderIdentity | None:
+    if fields is None:
+        return None
+    try:
+        return RuntimeProviderIdentity(*fields)  # type: ignore[arg-type]
+    except (TypeError, ValueError):
+        return None
+
+
+def _select_bounded_setting(
+    transaction: UnitOfWorkProtocol,
+    *,
+    key: str,
+    maximum: int,
+) -> tuple[object, object]:
+    row = transaction.exec_driver_sql(
+        "SELECT typeof(value_json),length(CAST(value_json AS BLOB)),"
+        "substr(CAST(value_json AS BLOB),1,?),updated_at "
+        "FROM runtime_settings WHERE key=?",
+        (maximum + 1, key),
+    ).fetchone()
+    if row is None:
+        return (None, None)
+    storage_type, length, value, updated_at = row
+    if (
+        storage_type != "text"
+        or type(length) is not int
+        or not 1 <= length <= maximum
+        or type(value) is not bytes
+        or len(value) != length
+    ):
+        return (b"", None)
+    try:
+        return (value.decode("utf-8", errors="strict"), updated_at)
+    except UnicodeError:
+        return (b"", None)
+
+
+def _provider_storage_snapshot(
+    transaction: UnitOfWorkProtocol,
+    *,
+    identity_fields: tuple[object, ...] | None,
+    observed_at: datetime,
+    sources: OwnerProviderBudgetReadSources,
+) -> tuple[object, object, tuple[ActivationState, datetime | None, datetime | None] | None]:
+    raw, updated_at = _select_bounded_setting(
+        transaction,
+        key=_REVIEW_KEY,
+        maximum=_MAX_REVIEW_BYTES,
+    )
+    identity = _identity_from_fields(identity_fields)
+    activation: tuple[ActivationState, datetime | None, datetime | None]
+    try:
+        if identity is None:
+            raise PermissionError(_UNAVAILABLE)
+        policy = require_current_openai_speech_policy_in_transaction(
+            transaction,
+            runtime_identity=identity,
+            observed_at=observed_at,
+        )
+        stt_raw, tts_raw = sources.activation_evidence.read_current_openai_speech_pair_in_uow(
+            transaction,
+            observed_at=observed_at,
+        )
+        current = require_current_openai_speech_activation(
+            policy,
+            parse_cloud_stt_activation_evidence(stt_raw),
+            parse_cloud_tts_activation_evidence(tts_raw),
+            observed_at=observed_at,
+        )
+        activation = ("current", current.stt.issued_at, current.stt.expires_at)
+    except CloudActivationEvidenceMissing:
+        activation = ("missing", None, None)
+    except Exception:
+        activation = ("unavailable", None, None)
+    return (raw, updated_at, activation)
+
+
+def _review_assessments(
+    raw: object,
+    updated_at: object,
+    observed_at: datetime,
+    identity: RuntimeProviderIdentity | None,
+) -> tuple[ProviderReviewAssessment, ...]:
+    return tuple(
+        assess_openai_review(
+            raw=raw,
+            updated_at=updated_at,
+            model=model,
+            purpose=purpose,
+            observed_at=observed_at,
+            runtime_identity=identity,
+        )
+        for purpose, _category, model in _ROUTES
+    )
+
+
+def _price_assessments(
+    sources: OwnerProviderBudgetReadSources,
+    observed_at: datetime,
+) -> tuple[PriceAssessment, ...]:
+    return tuple(
+        assess_route_prices(
+            sources.price_catalog,
+            provider="openai",
+            model=model,
+            category=category,
+            observed_at=observed_at,
+        )
+        for _purpose, category, model in _ROUTES
+    )
+
+
+def _assessment_boundaries(
+    reviews: tuple[ProviderReviewAssessment, ...],
+    prices: tuple[PriceAssessment, ...],
+    fx: FxAssessment,
+    activation: tuple[ActivationState, datetime | None, datetime | None] | None,
+) -> tuple[datetime, ...]:
+    values = tuple(
+        value
+        for value in (
+            *(assessment.next_change_at for assessment in reviews),
+            *(assessment.next_change_at for assessment in prices),
+            fx.next_change_at,
+            None if activation is None else activation[2],
+        )
+        if value is not None
+    )
+    return tuple(_utc(value) for value in values)
+
+
+def _review_evidence(assessment: ProviderReviewAssessment) -> OwnerReviewEvidenceView:
+    if assessment.review is None or assessment.reviewed_at is None:
+        return OwnerReviewEvidenceView(
+            state=assessment.state,
+            reviewed_at=None,
+            expires_at=None,
+            source_sha256=None,
+            dashboard_sha256=None,
+            hard_limit_micros_usd=None,
+        )
+    review = assessment.review
+    return OwnerReviewEvidenceView(
+        state=assessment.state,
+        reviewed_at=assessment.reviewed_at,
+        expires_at=review.expires_at,
+        source_sha256=review.source_sha256,
+        dashboard_sha256=review.provider_hard_limit.dashboard_evidence_sha256,
+        hard_limit_micros_usd=review.provider_hard_limit.threshold_micros_usd,
+    )
+
+
+def _price_evidence(assessment: PriceAssessment) -> OwnerPriceEvidenceView:
+    record = assessment.records[0] if assessment.records else None
+    return OwnerPriceEvidenceView(
+        state=assessment.state,
+        pricing_version=None if record is None else record.pricing_version,
+        effective_at=None if record is None else record.effective_at,
+        expires_at=None if record is None else record.expires_at,
+        source_sha256=None if record is None else record.source_sha256,
+    )
+
+
+def _fx_evidence(assessment: FxAssessment) -> OwnerFxEvidenceView:
+    record = assessment.record
+    return OwnerFxEvidenceView(
+        state=assessment.state,
+        fx_version=None if record is None else record.fx_version,
+        effective_at=None if record is None else record.effective_at,
+        expires_at=None if record is None else record.expires_at,
+        source_sha256=None if record is None else record.source_sha256,
+        micros_sgd_per_usd=None if record is None else record.micros_sgd_per_usd,
+    )
+
+
+def _aggregate_review(states: tuple[ReviewState, ...]) -> ReviewState:
+    return next(state for state in _REVIEW_PRECEDENCE if state in states)
+
+
+def _aggregate_price(states: tuple[PriceState, ...]) -> PriceState:
+    return next(state for state in _PRICE_PRECEDENCE if state in states)
+
+
+def _provider_view(
+    *,
+    observed_at: datetime,
+    identity_observed_at: datetime | None,
+    reviews: tuple[ProviderReviewAssessment, ...],
+    prices: tuple[PriceAssessment, ...],
+    fx: FxAssessment,
+    activation: tuple[ActivationState, datetime | None, datetime | None] | None,
+    sources: OwnerProviderBudgetReadSources,
+) -> OwnerProviderListView:
+    activation = activation or ("unavailable", None, None)
+    routes: list[OwnerProviderRouteView] = []
+    for index, (purpose, category, model) in enumerate(_ROUTES):
+        activation_state: ActivationState = (
+            "not_required" if purpose == "cloud_reasoning" else activation[0]
+        )
+        issued_at = activation[1] if activation_state == "current" else None
+        expires_at = activation[2] if activation_state == "current" else None
+        review_state = reviews[index].state
+        unavailable = review_state == "unavailable" or activation_state == "unavailable"
+        ready = (
+            review_state == "current"
+            and prices[index].state == "current"
+            and fx.state == "current"
+            and activation_state in {"current", "not_required"}
+        )
+        availability: ProviderRouteAvailability = (
+            "unavailable" if unavailable else "ready" if ready else "blocked"
+        )
+        routes.append(
+            OwnerProviderRouteView(
+                purpose=purpose,
+                category=category,
+                model=model,
+                availability=availability,
+                review_state=review_state,
+                pricing=_price_evidence(prices[index]),
+                activation=OwnerActivationEvidenceView(
+                    state=activation_state,
+                    issued_at=issued_at,
+                    expires_at=expires_at,
+                ),
+            )
+        )
+    route_tuple = tuple(routes)
+    review_state = _aggregate_review(tuple(item.state for item in reviews))
+    selected_review = reviews[tuple(item.state for item in reviews).index(review_state)]
+    route_states = tuple(route.availability for route in route_tuple)
+    openai_availability: ProviderAvailability = (
+        "ready"
+        if all(state == "ready" for state in route_states)
+        else "unavailable"
+        if "unavailable" in route_states
+        else "blocked"
+    )
+    providers: list[OwnerProviderView] = [
+        OwnerProviderView(
+            provider="openai",
+            configuration_enabled=None,
+            toggle_supported=False,
+            availability=openai_availability,
+            review=_review_evidence(selected_review),
+            routes=route_tuple,
+            updated_at=None,
+        )
+    ]
+    qwen = sources.provider_defaults.providers.qwen
+    if qwen is not None:
+        providers.append(
+            OwnerProviderView(
+                provider="qwen",
+                configuration_enabled=qwen.enabled,
+                toggle_supported=True,
+                availability="unavailable" if qwen.enabled else "disabled",
+                review=None,
+                routes=(),
+                updated_at=None,
+            )
+        )
+    return OwnerProviderListView(
+        generated_at=observed_at,
+        runtime_identity_observed_at=identity_observed_at,
+        fx=_fx_evidence(fx),
+        providers=tuple(providers),
+    )
+
+
+def _exact_uuid(value: object) -> UUID:
+    if type(value) is not str:
+        raise PermissionError(_UNAVAILABLE)
+    try:
+        parsed = UUID(value)
+    except ValueError:
+        raise PermissionError(_UNAVAILABLE) from None
+    if parsed.int == 0 or str(parsed) != value:
+        raise PermissionError(_UNAVAILABLE)
+    return parsed
+
+
+def _budget_scope(
+    transaction: UnitOfWorkProtocol,
+    household_id: UUID,
+) -> tuple[dict[UUID, str], dict[UUID, BudgetTurnBindingV1]]:
+    households = transaction.exec_driver_sql(
+        "SELECT id FROM households ORDER BY id LIMIT 2"
+    ).fetchall()
+    if len(households) != 1 or _exact_uuid(households[0][0]) != household_id:
+        raise PermissionError(_POLICY_UNAVAILABLE)
+    reservations: dict[UUID, tuple[UUID, UUID, str]] = {}
+    cursor = transaction.exec_driver_sql(
+        "SELECT id,request_id,attempt_id,month_key FROM budget_reservations ORDER BY id"
+    )
+    try:
+        while rows := cursor.fetchmany(256):
+            for raw_id, raw_request, raw_attempt, month_key in rows:
+                reservation_id = _exact_uuid(raw_id)
+                request_id = _exact_uuid(raw_request)
+                attempt_id = _exact_uuid(raw_attempt)
+                if (
+                    reservation_id in reservations
+                    or type(month_key) is not str
+                    or _MONTH.fullmatch(month_key) is None
+                    or month_key.startswith("0000-")
+                ):
+                    raise PermissionError(_UNAVAILABLE)
+                reservations[reservation_id] = (request_id, attempt_id, month_key)
+    finally:
+        cursor.close()
+    bindings: dict[UUID, BudgetTurnBindingV1] = {}
+    cursor = transaction.exec_driver_sql(
+        "SELECT key,typeof(value_json),length(CAST(value_json AS BLOB)),"
+        "substr(CAST(value_json AS BLOB),1,?) FROM runtime_settings "
+        "WHERE key LIKE 'budget.turn.%' ORDER BY key",
+        (_MAX_BINDING_BYTES + 1,),
+    )
+    try:
+        while rows := cursor.fetchmany(256):
+            for key, storage_type, length, value in rows:
+                if (
+                    type(key) is not str
+                    or not key.startswith(_BINDING_PREFIX)
+                    or storage_type != "text"
+                    or type(length) is not int
+                    or not 1 <= length <= _MAX_BINDING_BYTES
+                    or type(value) is not bytes
+                    or len(value) != length
+                ):
+                    raise PermissionError(_UNAVAILABLE)
+                reservation_id = _exact_uuid(key.removeprefix(_BINDING_PREFIX))
+                try:
+                    binding = parse_contract_json(
+                        BudgetTurnBindingV1,
+                        value,
+                        max_bytes=_MAX_BINDING_BYTES,
+                        require_canonical=True,
+                    )
+                except Exception:
+                    raise PermissionError(_UNAVAILABLE) from None
+                reservation = reservations.get(reservation_id)
+                if (
+                    reservation is None
+                    or reservation_id in bindings
+                    or binding.household_id != household_id
+                    or binding.request_id != reservation[0]
+                    or binding.attempt_id != reservation[1]
+                    or binding.turn_id.int == 0
+                ):
+                    raise PermissionError(_POLICY_UNAVAILABLE)
+                bindings[reservation_id] = binding
+    finally:
+        cursor.close()
+    if set(bindings) != set(reservations):
+        raise PermissionError(_POLICY_UNAVAILABLE)
+    return ({key: value[2] for key, value in reservations.items()}, bindings)
+
+
+def _budget_storage_snapshot(
+    transaction: UnitOfWorkProtocol,
+    *,
+    household_id: UUID,
+    month_key: str,
+    observed_at: datetime,
+) -> tuple[
+    object,
+    object,
+    tuple[int | None, int | None, int | None],
+    tuple[FreezeState, FreezeReasonCode | None, datetime | None, bool],
+]:
+    reservation_months, bindings = _budget_scope(transaction, household_id)
+    raw, updated_at = _select_bounded_setting(
+        transaction,
+        key=_REVIEW_KEY,
+        maximum=_MAX_REVIEW_BYTES,
+    )
+    amounts: tuple[int | None, int | None, int | None]
+    try:
+        accounting = read_budget_accounting_snapshot(transaction, observed_at=observed_at)
+        amounts = (
+            accounting.commitments.settled_charges_micros_sgd,
+            accounting.commitments.outstanding_reservations_micros_sgd,
+            accounting.commitments.committed_micros_sgd,
+        )
+    except (BudgetAccountingUnavailable, TypeError, ValueError, OverflowError, SQLAlchemyError):
+        amounts = (None, None, None)
+    freeze_result: tuple[FreezeState, FreezeReasonCode | None, datetime | None, bool]
+    try:
+        freeze_row = _select_bounded_setting(
+            transaction,
+            key=f"{_FREEZE_PREFIX}{month_key}",
+            maximum=_MAX_FREEZE_BYTES,
+        )
+        row: object = (
+            None
+            if freeze_row == (None, None)
+            else (
+                freeze_row[0],
+                _setting_version(transaction, f"{_FREEZE_PREFIX}{month_key}"),
+                freeze_row[1],
+            )
+        )
+        freeze = assess_budget_freeze(row, month_key=month_key, observed_at=observed_at)
+        if freeze.reservation_id is not None and (
+            reservation_months.get(freeze.reservation_id) != month_key
+            or freeze.reservation_id not in bindings
+        ):
+            freeze = BudgetFreezeAssessment("invalid", None, None, True, None)
+        freeze_result = (
+            freeze.state,
+            freeze.reason_code,
+            freeze.recorded_at,
+            freeze.unknown_accounting,
+        )
+    except SQLAlchemyError:
+        freeze_result = ("unavailable", None, None, True)
+    return (raw, updated_at, amounts, freeze_result)
+
+
+def _setting_version(transaction: UnitOfWorkProtocol, key: str) -> object:
+    row = transaction.exec_driver_sql(
+        "SELECT version FROM runtime_settings WHERE key=?",
+        (key,),
+    ).fetchone()
+    return None if row is None else row[0]
+
+
+def _budget_view(
+    *,
+    observed_at: datetime,
+    month_key: str,
+    accounting: tuple[int | None, int | None, int | None],
+    freeze: tuple[FreezeState, FreezeReasonCode | None, datetime | None, bool],
+    reviews: tuple[ProviderReviewAssessment, ...],
+    prices: tuple[PriceAssessment, ...],
+    fx: FxAssessment,
+    sources: OwnerProviderBudgetReadSources,
+) -> OwnerBudgetView:
+    spent, reserved, projected = accounting
+    freeze_state, reason_code, recorded_at, unknown_accounting = freeze
+    if spent is None or reserved is None or projected is None:
+        accounting_state: AccountingState = "unavailable"
+    elif unknown_accounting:
+        accounting_state = "unknown"
+    else:
+        accounting_state = "recorded"
+    review_state = _aggregate_review(tuple(item.state for item in reviews))
+    price_state = _aggregate_price(
+        (*tuple(item.state for item in prices), fx.state),
+    )
+    budget_defaults = sources.provider_defaults.budget
+    if freeze_state in {"present", "invalid"}:
+        state: BudgetState = "hard_stopped"
+    elif freeze_state == "unavailable" or accounting_state != "recorded" or projected is None:
+        state = "unavailable"
+    elif projected > budget_defaults.hard_limit_micros_sgd:
+        state = "hard_stopped"
+    elif review_state != "current" or price_state != "current":
+        state = "unavailable"
+    elif projected > budget_defaults.soft_limit_micros_sgd:
+        state = "soft_warning"
+    else:
+        state = "ok"
+    return OwnerBudgetView(
+        generated_at=observed_at,
+        month_key=month_key,
+        timezone="Asia/Singapore",
+        soft_limit_micros_sgd=budget_defaults.soft_limit_micros_sgd,
+        hard_limit_micros_sgd=budget_defaults.hard_limit_micros_sgd,
+        spent_micros_sgd=spent,
+        reserved_micros_sgd=reserved,
+        projected_micros_sgd=projected,
+        accounting_state=accounting_state,
+        freeze=OwnerBudgetFreezeView(
+            state=freeze_state,
+            reason_code=reason_code,
+            recorded_at=recorded_at,
+        ),
+        state=state,
+        provider_review_state=review_state,
+        pricing_state=price_state,
+        updated_at=None,
+    )
+
+
+__all__ = ["SqlOwnerProviderBudgetReader"]

## apps/core/src/tuntun_core/adapters/sqlcipher/cloud_activation_evidence.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/cloud_activation_evidence.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/cloud_activation_evidence.py
index 385ce5a..471222e 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/cloud_activation_evidence.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/cloud_activation_evidence.py
@@ -1,33 +1,37 @@
 from __future__ import annotations
 
-from datetime import UTC, datetime
+from datetime import UTC, datetime, timedelta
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
 
 
+class CloudActivationEvidenceMissing(PermissionError):
+    """The current speech activation pair has not been fully commissioned."""
+
+
 class _Clock(Protocol):
     def now(self) -> datetime: ...
 
 
 class SqlCloudActivationEvidenceStore:
     """SQLCipher-backed source/store for current OpenAI cloud activation evidence."""
 
     __slots__ = ("_clock", "_max_age_seconds", "_stt_verifier", "_tts_verifier", "_uow_factory")
 
     def __init__(
@@ -65,28 +69,50 @@ class SqlCloudActivationEvidenceStore:
             if value is None:
                 raise PermissionError(_ERROR)
             return self._verified_canonical_bytes(kind, value, now=now)
         except Exception:
             raise PermissionError(_ERROR) from None
 
     async def read_current_openai_speech_pair(self) -> tuple[bytes, bytes]:
         try:
             async with self._uow_factory() as uow:
                 now = _trusted_now(self._clock)
-                values = await uow.run_sync(_select_current_openai_speech_pair)
+                values = await uow.run_sync(
+                    lambda transaction: self.read_current_openai_speech_pair_in_uow(
+                        transaction,
+                        observed_at=now,
+                    )
+                )
                 await uow.rollback()
-            if values is None:
-                raise PermissionError(_ERROR)
-            stt_value, tts_value = values
-            stt = self._verified_canonical_bytes("stt", stt_value, now=now)
-            tts = self._verified_canonical_bytes("tts", tts_value, now=now)
-            return (stt, tts)
+            return values
+        except Exception:
+            raise PermissionError(_ERROR) from None
+
+    def read_current_openai_speech_pair_in_uow(
+        self,
+        transaction: UnitOfWorkProtocol,
+        *,
+        observed_at: datetime,
+    ) -> tuple[bytes, bytes]:
+        """Read one verified pair without acquiring or completing a transaction."""
+
+        try:
+            now = _trusted_observed_at(observed_at)
+            raw_values = _select_bounded_openai_speech_rows(transaction)
+            verified: dict[Literal["stt", "tts"], bytes] = {}
+            for kind, value in raw_values:
+                verified[kind] = self._verified_canonical_bytes(kind, value, now=now)
+            if len(verified) != 2:
+                raise CloudActivationEvidenceMissing("cloud_activation_evidence_missing")
+            return (verified["stt"], verified["tts"])
+        except CloudActivationEvidenceMissing:
+            raise CloudActivationEvidenceMissing("cloud_activation_evidence_missing") from None
         except Exception:
             raise PermissionError(_ERROR) from None
 
     async def upsert_current(self, key: str, evidence: object) -> None:
         try:
             kind = _require_key(key)
             async with self._uow_factory() as uow:
                 now = _trusted_now(self._clock)
                 canonical = self._verified_canonical_bytes(kind, evidence, now=now)
                 updated_at = utc_storage(now)
@@ -184,43 +210,52 @@ def _select_current(transaction: UnitOfWorkProtocol, key: str) -> str | None:
         "WHERE key = ? AND length(CAST(value_json AS BLOB)) BETWEEN 1 AND ?",
         (key, _MAX_EVIDENCE_BYTES),
     ).fetchone()
     if row is None:
         return None
     if type(row[0]) is not str:
         raise PermissionError(_ERROR)
     return row[0]
 
 
-def _select_current_openai_speech_pair(
+def _select_bounded_openai_speech_rows(
     transaction: UnitOfWorkProtocol,
-) -> tuple[str, str] | None:
+) -> tuple[tuple[Literal["stt", "tts"], bytes], ...]:
     rows = transaction.exec_driver_sql(
-        "SELECT key,value_json FROM runtime_settings "
-        "WHERE key IN (?,?) AND length(CAST(value_json AS BLOB)) BETWEEN 1 AND ?",
-        (_STT_KEY, _TTS_KEY, _MAX_EVIDENCE_BYTES),
+        "SELECT key,typeof(value_json),length(CAST(value_json AS BLOB)),"
+        "substr(CAST(value_json AS BLOB),1,?) FROM runtime_settings WHERE key IN (?,?)",
+        (_MAX_EVIDENCE_BYTES + 1, _STT_KEY, _TTS_KEY),
     ).fetchall()
-    values: dict[str, str] = {}
+    values: dict[str, bytes] = {}
     for row in rows:
         key_value = row[0]
-        value = row[1]
+        storage_type = row[1]
+        byte_length = row[2]
+        value = row[3]
         if (
             type(key_value) is not str
             or key_value not in (_STT_KEY, _TTS_KEY)
             or key_value in values
-            or type(value) is not str
+            or storage_type != "text"
+            or type(byte_length) is not int
+            or not 1 <= byte_length <= _MAX_EVIDENCE_BYTES
+            or type(value) is not bytes
+            or len(value) != byte_length
         ):
             raise PermissionError(_ERROR)
         values[key_value] = value
-    if len(values) != 2:
-        return None
-    return (values[_STT_KEY], values[_TTS_KEY])
+    result: list[tuple[Literal["stt", "tts"], bytes]] = []
+    if _STT_KEY in values:
+        result.append(("stt", values[_STT_KEY]))
+    if _TTS_KEY in values:
+        result.append(("tts", values[_TTS_KEY]))
+    return tuple(result)
 
 
 def _upsert_current(
     transaction: UnitOfWorkProtocol,
     *,
     key: str,
     value: str,
     updated_at: str,
 ) -> bool:
     result = transaction.exec_driver_sql(
@@ -246,17 +281,23 @@ def _upsert_openai_speech_pair(
         updated_at=updated_at,
     ) and _upsert_current(
         transaction,
         key=_TTS_KEY,
         value=tts_value,
         updated_at=updated_at,
     )
 
 
 def _trusted_now(clock: _Clock) -> datetime:
-    now = clock.now()
-    if type(now) is not datetime or now.tzinfo is None or now.utcoffset() is None:
+    value = clock.now()
+    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() is None:
+        raise PermissionError(_ERROR)
+    return value.astimezone(UTC)
+
+
+def _trusted_observed_at(value: datetime) -> datetime:
+    if type(value) is not datetime or value.utcoffset() != timedelta(0):
         raise PermissionError(_ERROR)
-    return now.astimezone(UTC)
+    return value.astimezone(UTC)
 
 
-__all__ = ["SqlCloudActivationEvidenceStore"]
+__all__ = ["CloudActivationEvidenceMissing", "SqlCloudActivationEvidenceStore"]

## apps/core/src/tuntun_core/services/providers/openai_speech_activation_commissioning.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/core/src/tuntun_core/services/providers/openai_speech_activation_commissioning.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/providers/openai_speech_activation_commissioning.py
index 9fd1085..e070761 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/core/src/tuntun_core/services/providers/openai_speech_activation_commissioning.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/providers/openai_speech_activation_commissioning.py
@@ -11,21 +11,25 @@ from decimal import Decimal
 from types import TracebackType
 from typing import Final, Literal, Protocol, Self
 from uuid import UUID, uuid4
 
 from tuntun_contracts.base import (
     canonical_bytes,
     canonical_mapping_bytes,
     parse_bounded_json_value,
     validate_canonical_base64,
 )
-from tuntun_core.services.providers.review import ProviderReviewStore, RuntimeProviderIdentityReader
+from tuntun_core.services.providers.review import (
+    ProviderReviewStore,
+    RuntimeProviderIdentity,
+    RuntimeProviderIdentityReader,
+)
 from tuntun_core.services.providers.tts_activation import (
     CloudRequestBoundSttEvidence,
     CloudRequestBoundTtsEvidence,
     bind_cloud_stt_activation_evidence,
     bind_cloud_tts_activation_evidence,
     encode_cloud_stt_activation_evidence,
     encode_cloud_tts_activation_evidence,
 )
 from tuntun_core.services.transactions.protocols import AsyncUnitOfWorkProtocol, UnitOfWorkProtocol
 
@@ -292,20 +296,43 @@ class OpenAISpeechActivationPolicySnapshot:
                     "review_version": self.review_version,
                     "runtime_admin_key_present": self.runtime_admin_key_present,
                     "runtime_credential_kind": self.runtime_credential_kind,
                     "stt_model": self.stt_model,
                     "tts_model": self.tts_model,
                 }
             )
         ).hexdigest()
 
 
+@dataclass(frozen=True, repr=False, slots=True)
+class CurrentOpenAISpeechActivation:
+    policy: OpenAISpeechActivationPolicySnapshot
+    stt: CloudRequestBoundSttEvidence
+    tts: CloudRequestBoundTtsEvidence
+    authority_id: str
+    generation: int
+    observed_at: datetime
+
+    def __repr__(self) -> str:
+        return "CurrentOpenAISpeechActivation()"
+
+
+@dataclass(frozen=True, repr=False, slots=True)
+class _ObservedRuntimeIdentityReader:
+    identity: RuntimeProviderIdentity
+
+    def require_current(self, provider: str) -> RuntimeProviderIdentity:
+        if provider != _PROVIDER:
+            raise PermissionError(_ERROR)
+        return self.identity
+
+
 @dataclass(frozen=True, slots=True)
 class OpenAISpeechActivationCommissioningResult:
     status: Literal["commissioned"]
     policy: OpenAISpeechActivationPolicySnapshot
     stt_receipt_id: UUID
     tts_receipt_id: UUID
     stt_provider_request_id: str
     tts_provider_request_id: str
     measured_at: datetime
     expires_at: datetime
@@ -383,63 +410,24 @@ class SqlOpenAISpeechActivationPolicyGuard:
         if not callable(getattr(clock, "now", None)):
             raise TypeError("openai speech activation clock required")
         self._uow_factory = uow_factory
         self._runtime_identities = runtime_identities
         self._clock = clock
 
     async def require_current(self) -> OpenAISpeechActivationPolicySnapshot:
         now = _trusted_now(self._clock.now())
 
         def require(transaction: UnitOfWorkProtocol) -> _PolicySnapshotFields:
-            store = ProviderReviewStore(transaction, self._runtime_identities)
-            stt = store.require_current(_PROVIDER, _STT_MODEL, _STT_PURPOSE, now)
-            tts = store.require_current(_PROVIDER, _TTS_MODEL, _TTS_PURPOSE, now)
-            stt_review_canonical_sha256 = hashlib.sha256(canonical_bytes(stt)).hexdigest()
-            tts_review_canonical_sha256 = hashlib.sha256(canonical_bytes(tts)).hexdigest()
-            if not hmac.compare_digest(
-                stt.provider_hard_limit.project_id_commitment_sha256,
-                tts.provider_hard_limit.project_id_commitment_sha256,
-            ):
-                raise PermissionError(_ERROR)
-            if (
-                stt.review_version != tts.review_version
-                or stt.endpoint != tts.endpoint
-                or stt.region != tts.region
-                or stt.source_sha256 != tts.source_sha256
-                or stt.expires_at.astimezone(UTC) != tts.expires_at.astimezone(UTC)
-                or not hmac.compare_digest(
-                    stt_review_canonical_sha256,
-                    tts_review_canonical_sha256,
-                )
-                or stt.provider_hard_limit != tts.provider_hard_limit
-            ):
-                raise PermissionError(_ERROR)
-            hard_limit = stt.provider_hard_limit
-            policy = OpenAISpeechActivationPolicySnapshot(
-                provider=_PROVIDER,
-                endpoint=_ENDPOINT,
-                region=_REGION,
-                review_version=stt.review_version,
-                project_id_commitment_sha256=hard_limit.project_id_commitment_sha256,
-                provider_review_canonical_sha256=stt_review_canonical_sha256,
-                provider_review_source_sha256=stt.source_sha256,
-                provider_review_expires_at=stt.expires_at.astimezone(UTC),
-                hard_limit_settings_commitment_sha256=hard_limit.settings_commitment_sha256,
-                hard_limit_dashboard_evidence_sha256=hard_limit.dashboard_evidence_sha256,
-                hard_limit_threshold_micros_usd=hard_limit.threshold_micros_usd,
-                hard_limit_currency=hard_limit.currency,
-                hard_limit_interval=hard_limit.interval,
-                hard_limit_enforcement_status=hard_limit.enforcement_status,
-                runtime_credential_kind=hard_limit.runtime_credential_kind,
-                runtime_admin_key_present=hard_limit.runtime_admin_key_present,
-                stt_model=_STT_MODEL,
-                tts_model=_TTS_MODEL,
+            policy = _require_current_openai_speech_policy(
+                transaction,
+                runtime_identities=self._runtime_identities,
+                observed_at=now,
             )
             # Validate on the worker, but only transfer immutable data: the public
             # snapshot has methods and cannot cross the strict result boundary.
             return (
                 policy.provider,
                 policy.endpoint,
                 policy.region,
                 policy.review_version,
                 policy.project_id_commitment_sha256,
                 policy.provider_review_canonical_sha256,
@@ -461,20 +449,173 @@ class SqlOpenAISpeechActivationPolicyGuard:
             async with self._uow_factory() as uow:
                 result = await uow.run_sync(require)
                 await uow.rollback()
             return OpenAISpeechActivationPolicySnapshot(*result)
         except asyncio.CancelledError:
             raise
         except Exception:
             raise PermissionError(_ERROR) from None
 
 
+def require_current_openai_speech_policy_in_transaction(
+    transaction: UnitOfWorkProtocol,
+    *,
+    runtime_identity: RuntimeProviderIdentity,
+    observed_at: datetime,
+) -> OpenAISpeechActivationPolicySnapshot:
+    """Validate speech policy in a caller-owned UoW using an observed identity."""
+
+    try:
+        if type(runtime_identity) is not RuntimeProviderIdentity:
+            raise PermissionError(_ERROR)
+        return _require_current_openai_speech_policy(
+            transaction,
+            runtime_identities=_ObservedRuntimeIdentityReader(runtime_identity),
+            observed_at=_trusted_utc_observation(observed_at),
+        )
+    except Exception:
+        raise PermissionError(_ERROR) from None
+
+
+def _require_current_openai_speech_policy(
+    transaction: UnitOfWorkProtocol,
+    *,
+    runtime_identities: RuntimeProviderIdentityReader,
+    observed_at: datetime,
+) -> OpenAISpeechActivationPolicySnapshot:
+    store = ProviderReviewStore(transaction, runtime_identities)
+    stt = store.require_current(_PROVIDER, _STT_MODEL, _STT_PURPOSE, observed_at)
+    tts = store.require_current(_PROVIDER, _TTS_MODEL, _TTS_PURPOSE, observed_at)
+    stt_review_canonical_sha256 = hashlib.sha256(canonical_bytes(stt)).hexdigest()
+    tts_review_canonical_sha256 = hashlib.sha256(canonical_bytes(tts)).hexdigest()
+    if not hmac.compare_digest(
+        stt.provider_hard_limit.project_id_commitment_sha256,
+        tts.provider_hard_limit.project_id_commitment_sha256,
+    ):
+        raise PermissionError(_ERROR)
+    if (
+        stt.review_version != tts.review_version
+        or stt.endpoint != tts.endpoint
+        or stt.region != tts.region
+        or stt.source_sha256 != tts.source_sha256
+        or stt.expires_at.astimezone(UTC) != tts.expires_at.astimezone(UTC)
+        or not hmac.compare_digest(
+            stt_review_canonical_sha256,
+            tts_review_canonical_sha256,
+        )
+        or stt.provider_hard_limit != tts.provider_hard_limit
+    ):
+        raise PermissionError(_ERROR)
+    hard_limit = stt.provider_hard_limit
+    return OpenAISpeechActivationPolicySnapshot(
+        provider=_PROVIDER,
+        endpoint=_ENDPOINT,
+        region=_REGION,
+        review_version=stt.review_version,
+        project_id_commitment_sha256=hard_limit.project_id_commitment_sha256,
+        provider_review_canonical_sha256=stt_review_canonical_sha256,
+        provider_review_source_sha256=stt.source_sha256,
+        provider_review_expires_at=stt.expires_at.astimezone(UTC),
+        hard_limit_settings_commitment_sha256=hard_limit.settings_commitment_sha256,
+        hard_limit_dashboard_evidence_sha256=hard_limit.dashboard_evidence_sha256,
+        hard_limit_threshold_micros_usd=hard_limit.threshold_micros_usd,
+        hard_limit_currency=hard_limit.currency,
+        hard_limit_interval=hard_limit.interval,
+        hard_limit_enforcement_status=hard_limit.enforcement_status,
+        runtime_credential_kind=hard_limit.runtime_credential_kind,
+        runtime_admin_key_present=hard_limit.runtime_admin_key_present,
+        stt_model=_STT_MODEL,
+        tts_model=_TTS_MODEL,
+    )
+
+
+def require_current_openai_speech_activation(
+    policy: OpenAISpeechActivationPolicySnapshot,
+    stt: CloudRequestBoundSttEvidence,
+    tts: CloudRequestBoundTtsEvidence,
+    *,
+    observed_at: datetime,
+) -> CurrentOpenAISpeechActivation:
+    """Bind an atomically read STT/TTS pair to one exact provider policy."""
+
+    try:
+        if (
+            type(policy) is not OpenAISpeechActivationPolicySnapshot
+            or type(stt) is not CloudRequestBoundSttEvidence
+            or type(tts) is not CloudRequestBoundTtsEvidence
+        ):
+            raise PermissionError(_ERROR)
+        observed = _trusted_utc_observation(observed_at)
+        measured_at = _required_matching_time(stt.measured_at, tts.measured_at)
+        issued_at = _required_matching_time(stt.issued_at, tts.issued_at)
+        expires_at = _required_matching_time(stt.expires_at, tts.expires_at)
+        review_id = openai_speech_activation_snapshot_uuid("review", policy)
+        expected_stt_provenance = openai_speech_activation_snapshot_uuid("stt-provenance", policy)
+        expected_tts_provenance = openai_speech_activation_snapshot_uuid("tts-provenance", policy)
+        stt_receipt_id = _required_uuid(stt.receipt_id)
+        tts_receipt_id = _required_uuid(tts.receipt_id)
+        if (
+            observed >= _trusted_now(policy.provider_review_expires_at)
+            or stt.review_receipt_id != review_id
+            or tts.review_receipt_id != review_id
+            or stt.provenance_receipt_id != expected_stt_provenance
+            or tts.provenance_receipt_id != expected_tts_provenance
+            or stt_receipt_id == tts_receipt_id
+            or stt.provider != policy.provider
+            or tts.provider != policy.provider
+            or stt.model != policy.stt_model
+            or tts.model != policy.tts_model
+            or stt.receipt_hmac_key_id != tts.receipt_hmac_key_id
+            or type(stt.receipt_hmac_key_id) is not str
+            or not stt.receipt_hmac_key_id
+            or not measured_at <= issued_at <= observed < expires_at
+        ):
+            raise PermissionError(_ERROR)
+        authority_body = canonical_mapping_bytes(
+            {
+                "expires_at": expires_at,
+                "policy_commitment_sha256": policy.commitment_sha256(),
+                "provider": policy.provider,
+                "review_receipt_id": str(review_id),
+                "review_version": policy.review_version,
+                "stt_receipt_id": str(stt_receipt_id),
+                "tts_receipt_id": str(tts_receipt_id),
+            }
+        )
+        return CurrentOpenAISpeechActivation(
+            policy=policy,
+            stt=stt,
+            tts=tts,
+            authority_id=f"openai-speech:{hashlib.sha256(authority_body).hexdigest()}",
+            generation=policy.review_version,
+            observed_at=observed,
+        )
+    except PermissionError:
+        raise PermissionError(_ERROR) from None
+    except (AttributeError, TypeError, ValueError):
+        raise PermissionError(_ERROR) from None
+
+
+def _required_matching_time(left: object, right: object) -> datetime:
+    left_time = _trusted_now(left)  # type: ignore[arg-type]
+    right_time = _trusted_now(right)  # type: ignore[arg-type]
+    if left_time != right_time:
+        raise PermissionError(_ERROR)
+    return left_time
+
+
+def _trusted_utc_observation(value: datetime) -> datetime:
+    if type(value) is not datetime or value.utcoffset() != timedelta(0):
+        raise PermissionError(_ERROR)
+    return value.astimezone(UTC)
+
+
 class SqlOpenAISpeechActivationCommissioningGateway:
     """Durable owner-commissioning governance before a billable OpenAI probe."""
 
     def __init__(
         self,
         uow_factory: AsyncUnitOfWorkFactory,
         *,
         policy_guard: OpenAISpeechActivationPolicyGuard,
         clock: Clock,
         receipt_id_factory: Callable[[], UUID] = uuid4,
@@ -1278,24 +1419,27 @@ def _snapshot_uuid(
 ) -> UUID:
     return openai_speech_activation_snapshot_uuid(label, policy)
 
 
 def _utc_storage(value: datetime) -> str:
     normalized = _trusted_now(value)
     return normalized.strftime("%Y-%m-%dT%H:%M:%S.%fZ")
 
 
 __all__ = [
+    "CurrentOpenAISpeechActivation",
     "OpenAISpeechActivationCommissioningGateway",
     "OpenAISpeechActivationGovernanceReceipt",
     "OpenAISpeechActivationProviderResponse",
     "OpenAIProviderProbeCapture",
     "OpenAISpeechActivationApproval",
     "OpenAISpeechActivationCommissioner",
     "OpenAISpeechActivationCommissioningResult",
     "OpenAISpeechActivationPolicySnapshot",
     "SqlOpenAISpeechActivationPolicyGuard",
     "SqlOpenAISpeechActivationCommissioningGateway",
     "openai_speech_activation_snapshot_uuid",
+    "require_current_openai_speech_activation",
+    "require_current_openai_speech_policy_in_transaction",
     "require_openai_activation_stt_response",
     "require_openai_activation_tts_pcm",
 ]

## apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py
index 6b345cd..3a0db3d 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py
@@ -1,31 +1,30 @@
 """Installed, fail-closed composition for the supervised OpenAI voice POC."""
 
 from __future__ import annotations
 
 import asyncio
-import hashlib
 import hmac
 import os
 import stat
 import sys
 import time
 from collections.abc import Callable, Coroutine
 from dataclasses import dataclass
 from datetime import UTC, datetime
 from pathlib import Path
 from typing import Any, cast
 from uuid import UUID
 
 from platformdirs import user_data_path
 from sqlalchemy import Engine
-from tuntun_contracts.base import Sensitivity, canonical_mapping_bytes
+from tuntun_contracts.base import Sensitivity
 from tuntun_core.adapters.keychain.macos import MacOSKeychainSecretProvider
 from tuntun_core.adapters.keychain.provider import SECRET_IDS
 from tuntun_core.adapters.local_audio.player import FixedPromptPlayer, PlaybackReceipt
 from tuntun_core.adapters.openai.poc_voice import OpenAILiveVoiceTurnFactory
 from tuntun_core.adapters.openai.runtime_identity import (
     OPENAI_RUNTIME_IDENTITY_RECEIPT_RELATIVE_PATH,
     _FixedPathKeychainRuntimeProviderIdentityReader,
 )
 from tuntun_core.adapters.poc.local_guest_disclosure import (
     LocalGuestDisclosureCollector,
@@ -69,23 +68,24 @@ from tuntun_core.services.identity.runtime import (
     SecretProviderTask1IdentityKeyProvider,
     Task1IdentityKeyBundle,
 )
 from tuntun_core.services.personalized_turn_context import (
     PersonalizedTurnContextProvider,
     SessionLanguageRegistry,
 )
 from tuntun_core.services.poc.production_live_attempts import LiveVoicePolicySnapshot
 from tuntun_core.services.providers.fallback import ProductionReasoningTemplateFactory
 from tuntun_core.services.providers.openai_speech_activation_commissioning import (
+    CurrentOpenAISpeechActivation,
     OpenAISpeechActivationPolicySnapshot,
     SqlOpenAISpeechActivationPolicyGuard,
-    openai_speech_activation_snapshot_uuid,
+    require_current_openai_speech_activation,
 )
 from tuntun_core.services.providers.redactor import Redactor
 from tuntun_core.services.providers.tts_activation import (
     CloudRequestBoundSttEvidence,
     CloudRequestBoundTtsEvidence,
     LocalCloudSttActivationEvidenceProbe,
     LocalCloudTtsActivationEvidenceProbe,
     ProductionCloudSttActivationEvidenceVerifier,
     ProductionCloudTtsActivationEvidenceVerifier,
     SttActivationGate,
@@ -105,31 +105,21 @@ _TTS_EVIDENCE_KEY = "provider.openai.cloud_tts.activation.current"
 class _InstalledPaths:
     root: Path
     data: Path
     database: Path
     models: Path
 
     def __repr__(self) -> str:
         return "_InstalledPaths()"
 
 
-@dataclass(frozen=True, repr=False, slots=True)
-class _CurrentOpenAISpeechActivation:
-    policy: OpenAISpeechActivationPolicySnapshot
-    stt: CloudRequestBoundSttEvidence
-    tts: CloudRequestBoundTtsEvidence
-    authority_id: str
-    generation: int
-    observed_at: datetime
-
-    def __repr__(self) -> str:
-        return "_CurrentOpenAISpeechActivation()"
+_CurrentOpenAISpeechActivation = CurrentOpenAISpeechActivation
 
 
 class _SystemClock:
     def now(self) -> datetime:
         return datetime.now(UTC)
 
     def monotonic(self) -> float:
         return time.monotonic()
 
 
@@ -371,100 +361,31 @@ def _run_without_active_loop[ResultT](
     raise RuntimeError(_EVIDENCE_UNAVAILABLE)
 
 
 def _current_openai_speech_activation(
     policy: OpenAISpeechActivationPolicySnapshot,
     stt: CloudRequestBoundSttEvidence,
     tts: CloudRequestBoundTtsEvidence,
     *,
     observed_at: datetime,
 ) -> _CurrentOpenAISpeechActivation:
-    """Bind an atomically read STT/TTS pair to one exact provider policy."""
-
     try:
-        if (
-            type(policy) is not OpenAISpeechActivationPolicySnapshot
-            or type(stt) is not CloudRequestBoundSttEvidence
-            or type(tts) is not CloudRequestBoundTtsEvidence
-        ):
-            raise PermissionError(_EVIDENCE_UNAVAILABLE)
-        observed = _trusted_time(observed_at)
-        measured_at = _required_matching_time(stt.measured_at, tts.measured_at)
-        issued_at = _required_matching_time(stt.issued_at, tts.issued_at)
-        expires_at = _required_matching_time(stt.expires_at, tts.expires_at)
-        review_id = openai_speech_activation_snapshot_uuid("review", policy)
-        expected_stt_provenance = openai_speech_activation_snapshot_uuid("stt-provenance", policy)
-        expected_tts_provenance = openai_speech_activation_snapshot_uuid("tts-provenance", policy)
-        stt_receipt_id = _required_uuid(stt.receipt_id)
-        tts_receipt_id = _required_uuid(tts.receipt_id)
-        if (
-            observed >= _trusted_time(policy.provider_review_expires_at)
-            or stt.review_receipt_id != review_id
-            or tts.review_receipt_id != review_id
-            or stt.provenance_receipt_id != expected_stt_provenance
-            or tts.provenance_receipt_id != expected_tts_provenance
-            or stt_receipt_id == tts_receipt_id
-            or stt.provider != policy.provider
-            or tts.provider != policy.provider
-            or stt.model != policy.stt_model
-            or tts.model != policy.tts_model
-            or stt.receipt_hmac_key_id != tts.receipt_hmac_key_id
-            or type(stt.receipt_hmac_key_id) is not str
-            or not stt.receipt_hmac_key_id
-            or not measured_at <= issued_at <= observed < expires_at
-        ):
-            raise PermissionError(_EVIDENCE_UNAVAILABLE)
-        authority_body = canonical_mapping_bytes(
-            {
-                "expires_at": expires_at,
-                "policy_commitment_sha256": policy.commitment_sha256(),
-                "provider": policy.provider,
-                "review_receipt_id": str(review_id),
-                "review_version": policy.review_version,
-                "stt_receipt_id": str(stt_receipt_id),
-                "tts_receipt_id": str(tts_receipt_id),
-            }
-        )
-        return _CurrentOpenAISpeechActivation(
-            policy=policy,
-            stt=stt,
-            tts=tts,
-            authority_id=f"openai-speech:{hashlib.sha256(authority_body).hexdigest()}",
-            generation=policy.review_version,
-            observed_at=observed,
+        return require_current_openai_speech_activation(
+            policy,
+            stt,
+            tts,
+            observed_at=observed_at,
         )
-    except PermissionError:
-        raise PermissionError(_EVIDENCE_UNAVAILABLE) from None
-    except (AttributeError, TypeError, ValueError):
+    except Exception:
         raise PermissionError(_EVIDENCE_UNAVAILABLE) from None
 
 
-def _required_matching_time(left: object, right: object) -> datetime:
-    left_time = _trusted_time(left)
-    right_time = _trusted_time(right)
-    if left_time != right_time:
-        raise PermissionError(_EVIDENCE_UNAVAILABLE)
-    return left_time
-
-
-def _trusted_time(value: object) -> datetime:
-    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() is None:
-        raise PermissionError(_EVIDENCE_UNAVAILABLE)
-    return value.astimezone(UTC)
-
-
-def _required_uuid(value: object) -> UUID:
-    if type(value) is not UUID or value.int == 0:
-        raise PermissionError(_EVIDENCE_UNAVAILABLE)
-    return value
-
-
 def _same_activation(
     expected: _CurrentOpenAISpeechActivation,
     actual: _CurrentOpenAISpeechActivation,
 ) -> bool:
     return (
         type(expected) is type(actual) is _CurrentOpenAISpeechActivation
         and hmac.compare_digest(expected.authority_id, actual.authority_id)
         and expected.generation == actual.generation
         and expected.policy == actual.policy
         and expected.stt == actual.stt

## apps/core/src/tuntun_core/services/budget/freeze_assessment.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/core/src/tuntun_core/services/budget/freeze_assessment.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/budget/freeze_assessment.py
index e69de29..74bde17 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/core/src/tuntun_core/services/budget/freeze_assessment.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/budget/freeze_assessment.py
@@ -0,0 +1,145 @@
+"""Bounded interpretation of recorded budget-freeze metadata, never authority."""
+
+from __future__ import annotations
+
+import re
+from dataclasses import dataclass
+from datetime import datetime, timedelta
+from typing import Annotated, Literal, Self
+from uuid import UUID
+
+from pydantic import Field, model_validator
+from tuntun_contracts.base import ContractModel, parse_contract_json
+from tuntun_core.services.budget.pricing import MAX_AGGREGATE_MICROS_SGD
+from tuntun_core.services.providers.defaults import MAX_LOCAL_HARD_LIMIT_MICROS_SGD
+from tuntun_core.services.storage_time import parse_utc_storage
+
+type BudgetFreezeReason = Literal[
+    "provider_usage_partial_unknown_overage",
+    "provider_usage_missing_unknown_overage",
+    "provider_usage_out_of_range_unknown_overage",
+    "budget_total_missing_unknown_overage",
+    "budget_total_invalid_unknown_overage",
+    "hard_cap_actual_exceeded",
+    "estimate_overrun",
+    "privacy_shield",
+    "deployment_lifecycle",
+]
+
+_UNKNOWN_REASONS: frozenset[BudgetFreezeReason] = frozenset(
+    (
+        "provider_usage_partial_unknown_overage",
+        "provider_usage_missing_unknown_overage",
+        "provider_usage_out_of_range_unknown_overage",
+        "budget_total_missing_unknown_overage",
+        "budget_total_invalid_unknown_overage",
+    )
+)
+_LIFECYCLE_REASONS: frozenset[BudgetFreezeReason] = frozenset(
+    ("privacy_shield", "deployment_lifecycle")
+)
+
+
+class _FreezeReceipt(ContractModel):
+    reason_code: BudgetFreezeReason
+    month_key: str
+    overage_known: bool
+    effective_micros_sgd: Annotated[int, Field(ge=0, le=MAX_AGGREGATE_MICROS_SGD)] | None
+    hard_limit_micros_sgd: Annotated[int, Field(ge=0, le=MAX_LOCAL_HARD_LIMIT_MICROS_SGD)] | None
+    reservation_id: UUID | None
+
+    @model_validator(mode="after")
+    def coherent_reason(self) -> Self:
+        if self.reason_code in _LIFECYCLE_REASONS:
+            if self.overage_known or any(
+                value is not None
+                for value in (
+                    self.effective_micros_sgd,
+                    self.hard_limit_micros_sgd,
+                    self.reservation_id,
+                )
+            ):
+                raise ValueError("lifecycle freeze fields are inconsistent")
+            return self
+        if (
+            self.hard_limit_micros_sgd is None
+            or self.reservation_id is None
+            or self.reservation_id.int == 0
+        ):
+            raise ValueError("budget freeze binding is missing")
+        if self.reason_code in _UNKNOWN_REASONS:
+            if self.overage_known or self.effective_micros_sgd is not None:
+                raise ValueError("unknown-overage freeze fields are inconsistent")
+        elif (
+            not self.overage_known
+            or self.effective_micros_sgd is None
+            or (
+                self.reason_code == "hard_cap_actual_exceeded"
+                and self.effective_micros_sgd <= self.hard_limit_micros_sgd
+            )
+        ):
+            raise ValueError("known-overage freeze fields are inconsistent")
+        return self
+
+
+@dataclass(frozen=True, slots=True)
+class BudgetFreezeAssessment:
+    state: Literal["none", "present", "invalid"]
+    reason_code: BudgetFreezeReason | None
+    recorded_at: datetime | None
+    unknown_accounting: bool
+    reservation_id: UUID | None
+
+
+def assess_budget_freeze(
+    row: object,
+    *,
+    month_key: str,
+    observed_at: datetime,
+) -> BudgetFreezeAssessment:
+    """Assess a (value_json, version, updated_at) row without trusting its scope.
+
+    A present but invalid marker still freezes enforcement. A caller must also
+    validate any returned reservation against its authenticated household/month
+    before publishing the recorded metadata. This function does no SQL or I/O.
+    """
+    if (
+        type(month_key) is not str
+        or re.fullmatch(r"[0-9]{4}-(?:0[1-9]|1[0-2])", month_key) is None
+        or month_key.startswith("0000-")
+    ):
+        raise ValueError("budget_freeze_month_invalid")
+    if type(observed_at) is not datetime or observed_at.utcoffset() != timedelta(0):
+        raise ValueError("budget_freeze_observation_invalid")
+    if row is None:
+        return BudgetFreezeAssessment("none", None, None, False, None)
+    try:
+        if type(row) is not tuple or len(row) != 3:
+            raise ValueError("budget_freeze_row_invalid")
+        raw, version, updated_at = row
+        if type(raw) is not str or type(version) is not int or version < 1:
+            raise ValueError("budget_freeze_storage_invalid")
+        # Check character count before UTF-8 encoding to bound allocation too.
+        if not 1 <= len(raw) <= 2048:
+            raise ValueError("budget_freeze_size_invalid")
+        receipt = parse_contract_json(
+            _FreezeReceipt,
+            raw.encode("utf-8", errors="strict"),
+            max_bytes=2048,
+            require_canonical=True,
+        )
+        recorded_at = parse_utc_storage(updated_at)
+        if receipt.month_key != month_key or recorded_at > observed_at:
+            raise ValueError("budget_freeze_scope_invalid")
+        return BudgetFreezeAssessment(
+            "present",
+            receipt.reason_code,
+            recorded_at,
+            receipt.reason_code in _UNKNOWN_REASONS,
+            receipt.reservation_id,
+        )
+    except (TypeError, ValueError, UnicodeError, OverflowError):
+        return BudgetFreezeAssessment("invalid", None, None, True, None)
+
+
+__all__ = ("BudgetFreezeAssessment", "BudgetFreezeReason", "assess_budget_freeze")

## tests/integration/storage/test_owner_provider_budget_views.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/integration/storage/test_owner_provider_budget_views.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_provider_budget_views.py
index e69de29..e5a96a9 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/integration/storage/test_owner_provider_budget_views.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_provider_budget_views.py
@@ -0,0 +1,1326 @@
+from __future__ import annotations
+
+import asyncio
+import hashlib
+import importlib
+import importlib.util
+import json
+from asyncio import Event as AsyncEvent
+from collections.abc import AsyncIterator
+from dataclasses import dataclass, replace
+from datetime import UTC, datetime, timedelta
+from threading import Event
+from typing import Any, Literal
+from uuid import UUID, uuid4
+
+import pytest
+import pytest_asyncio
+import sqlalchemy as sa
+import tuntun_core.adapters.sqlcipher.owner_provider_budget_views as reader_views
+from cryptography.hazmat.primitives.asymmetric import ec
+from tuntun_contracts.base import canonical_bytes
+from tuntun_core.adapters.sqlcipher.cloud_activation_evidence import (
+    SqlCloudActivationEvidenceStore,
+)
+from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
+from tuntun_core.api.owner_auth import OwnerRequestContext
+from tuntun_core.bootstrap.container import build_task1_sqlcipher_uow_factory
+from tuntun_core.bootstrap.owner_provider_budget_sources import (
+    OwnerProviderBudgetReadSources,
+)
+from tuntun_core.services.budget.catalog import FxRecord, PriceCatalog, PriceRecord
+from tuntun_core.services.budget.guard import BudgetTurnBindingV1
+from tuntun_core.services.providers.defaults import ProviderDefaultsDocumentV1
+from tuntun_core.services.providers.openai_speech_activation_commissioning import (
+    openai_speech_activation_snapshot_uuid,
+    require_current_openai_speech_policy_in_transaction,
+)
+from tuntun_core.services.providers.review import (
+    RuntimeProviderIdentity,
+    commission_openai_provider_review_for_owner_attended_ceremony,
+)
+from tuntun_core.services.providers.tts_activation import (
+    ProductionCloudSttActivationEvidenceVerifier,
+    ProductionCloudTtsActivationEvidenceVerifier,
+    encode_cloud_stt_activation_evidence,
+    encode_cloud_tts_activation_evidence,
+)
+from tuntun_core.services.storage_time import utc_storage
+
+from tests.identity_support import task1_test_identity_keys
+from tests.integration.providers import test_sql_cloud_activation_evidence_store as activation
+from tests.integration.storage import test_production_owner_passkeys as auth
+
+pytestmark = pytest.mark.asyncio
+MODULE = "tuntun_core.adapters.sqlcipher.owner_provider_budget_views"
+PROJECT_ID = "proj_synthetic_owner_provider_budget"
+
+
+class Clock(auth._MutableClock):
+    def monotonic(self) -> float:
+        return self.now().timestamp()
+
+
+class RuntimeIdentities:
+    def __init__(self) -> None:
+        self.identity = RuntimeProviderIdentity(
+            project_id_commitment_sha256=hashlib.sha256(PROJECT_ID.encode("ascii")).hexdigest(),
+            credential_kind="project_service_account",
+            admin_key_present=False,
+        )
+        self.calls = 0
+
+    def require_current(self, provider: str) -> RuntimeProviderIdentity:
+        assert provider == "openai"
+        self.calls += 1
+        return self.identity
+
+
+class UnavailableRuntimeIdentities:
+    def __init__(self) -> None:
+        self.calls = 0
+
+    def require_current(self, provider: str) -> RuntimeProviderIdentity:
+        assert provider == "openai"
+        self.calls += 1
+        raise RuntimeError("synthetic credential detail must not escape")
+
+
+class MalformedRuntimeIdentities:
+    def require_current(self, provider: str) -> RuntimeProviderIdentity:
+        assert provider == "openai"
+        return object.__new__(RuntimeProviderIdentity)
+
+
+class BlockingRuntimeIdentities:
+    def __init__(self, identity: RuntimeProviderIdentity) -> None:
+        self.identity = identity
+        self.started = Event()
+        self.release = Event()
+        self.calls = 0
+
+    def require_current(self, provider: str) -> RuntimeProviderIdentity:
+        assert provider == "openai"
+        self.calls += 1
+        self.started.set()
+        assert self.release.wait(timeout=5), "identity test release timed out"
+        return self.identity
+
+
+class ScriptedClock:
+    def __init__(self, *values: datetime) -> None:
+        assert values
+        self.values = list(values)
+        self.last = values[-1]
+
+    def now(self) -> datetime:
+        if self.values:
+            return self.values.pop(0)
+        return self.last
+
+
+class TerminalBlockingAuthority:
+    def __init__(self, delegate: Any) -> None:
+        self.delegate = delegate
+        self.calls = 0
+        self.started = AsyncEvent()
+        self.release = AsyncEvent()
+
+    async def require_current_in_uow(
+        self,
+        uow: object,
+        context: OwnerRequestContext,
+        now: datetime,
+    ) -> OwnerRequestContext:
+        current = await self.delegate.require_current_in_uow(uow, context, now)
+        self.calls += 1
+        if self.calls == 3:
+            self.started.set()
+            await self.release.wait()
+        return current
+
+
+@dataclass
+class Runtime:
+    engine: Any
+    factory: Any
+    clock: Clock
+    household: UUID
+    owner: UUID
+    context: OwnerRequestContext
+    authority: Any
+    identities: RuntimeIdentities
+    sources: OwnerProviderBudgetReadSources
+    statements: list[str]
+
+
+def _reader(
+    rt: Runtime,
+    *,
+    sources: OwnerProviderBudgetReadSources | None = None,
+    clock: Any | None = None,
+    authority: Any | None = None,
+) -> Any:
+    assert importlib.util.find_spec(MODULE) is not None, (
+        "authenticated SQL owner provider/budget reader required"
+    )
+    return importlib.import_module(MODULE).SqlOwnerProviderBudgetReader(
+        household_id=rt.household,
+        async_uow_factory=rt.factory,
+        clock=rt.clock if clock is None else clock,
+        authority=rt.authority if authority is None else authority,
+        sources=rt.sources if sources is None else sources,
+    )
+
+
+def _without_activation(rt: Runtime) -> None:
+    with rt.engine.begin() as transaction:
+        transaction.exec_driver_sql(
+            "DELETE FROM runtime_settings WHERE key IN "
+            "('provider.openai.cloud_stt.activation.current',"
+            "'provider.openai.cloud_tts.activation.current')"
+        )
+
+
+def _retime_context(
+    rt: Runtime,
+    *,
+    idle_expires_at: datetime,
+    absolute_expires_at: datetime,
+) -> OwnerRequestContext:
+    context = OwnerRequestContext(
+        principal=rt.context.principal.model_copy(
+            update={
+                "idle_expires_at": idle_expires_at,
+                "absolute_expires_at": absolute_expires_at,
+            }
+        )
+    )
+    with rt.engine.begin() as transaction:
+        transaction.exec_driver_sql(
+            "UPDATE admin_sessions SET idle_expires_at=?,absolute_expires_at=? WHERE id=?",
+            (
+                utc_storage(idle_expires_at),
+                utc_storage(absolute_expires_at),
+                str(context.principal.admin_session_id),
+            ),
+        )
+    return context
+
+
+def _snapshot_database(engine: Any) -> tuple[tuple[str, tuple[tuple[Any, ...], ...]], ...]:
+    with engine.connect() as connection:
+        tables = tuple(
+            str(row[0])
+            for row in connection.exec_driver_sql(
+                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' "
+                "ORDER BY name"
+            ).fetchall()
+        )
+        return tuple(
+            (
+                table,
+                tuple(
+                    tuple(row)
+                    for row in connection.exec_driver_sql(
+                        f'SELECT * FROM "{table}" ORDER BY rowid'
+                    ).fetchall()
+                ),
+            )
+            for table in tables
+        )
+
+
+def _seed_reservation(
+    rt: Runtime,
+    *,
+    state: Literal["reserved", "settled"],
+    amount: int,
+    turn_id: UUID | None = None,
+) -> UUID:
+    reservation_id, request_id, attempt_id = uuid4(), uuid4(), uuid4()
+    turn_id = uuid4() if turn_id is None else turn_id
+    settled = state == "settled"
+    with rt.engine.begin() as transaction:
+        transaction.exec_driver_sql(
+            "INSERT INTO budget_reservations "
+            "(id,request_id,attempt_id,month_key,category,provider,model,outcome,"
+            "usage_ceiling_json,reserved_micros_sgd,charged_micros_sgd,price_snapshot_json,"
+            "primary_accounting_basis,missing_evidence_policy,pricing_version,"
+            "price_source_sha256,fx_version,fx_source_sha256,pricing_commitment_key_id,"
+            "pricing_commitment_hmac_b64,estimate_overrun,state,gateway_ordering_version,"
+            "transport_phase,created_at,expires_at,settled_at) "
+            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,0,?,1,?,?,?,?)",
+            (
+                str(reservation_id),
+                str(request_id),
+                str(attempt_id),
+                "2026-09",
+                "llm",
+                "openai",
+                "gpt-5.6-sol",
+                "allow",
+                "{}",
+                amount,
+                amount if settled else None,
+                "{}",
+                "provider_reported_exact",
+                "freeze_unknown_overage",
+                "synthetic-llm-2026-09-05",
+                "2" * 64,
+                "synthetic-fx-2026-09-05",
+                "4" * 64,
+                "synthetic-pricing-key",
+                "c3ludGhldGlj",
+                state,
+                "finished" if settled else "not_claimed",
+                utc_storage(rt.clock.now() - timedelta(minutes=1)),
+                utc_storage(rt.clock.now() + timedelta(minutes=4)),
+                utc_storage(rt.clock.now()) if settled else None,
+            ),
+        )
+        transaction.exec_driver_sql(
+            "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
+            (
+                f"budget.turn.{reservation_id}",
+                canonical_bytes(
+                    BudgetTurnBindingV1(
+                        household_id=rt.household,
+                        turn_id=turn_id,
+                        request_id=request_id,
+                        attempt_id=attempt_id,
+                    )
+                ).decode("utf-8"),
+                utc_storage(rt.clock.now()),
+            ),
+        )
+    return reservation_id
+
+
+def _seed_freeze(
+    rt: Runtime,
+    *,
+    reason: str,
+    reservation_id: UUID | None,
+    malformed: bool = False,
+) -> None:
+    lifecycle = reason in {"privacy_shield", "deployment_lifecycle"}
+    unknown = reason.endswith("_unknown_overage")
+    effective = None if unknown or lifecycle else 25_000_000
+    if reason == "hard_cap_actual_exceeded":
+        effective = 150_000_001
+    payload: object = {
+        "reason_code": reason,
+        "month_key": "2026-09",
+        "overage_known": effective is not None,
+        "effective_micros_sgd": effective,
+        "hard_limit_micros_sgd": None if lifecycle else 150_000_000,
+        "reservation_id": None if lifecycle else str(reservation_id),
+    }
+    raw = "{}" if malformed else json.dumps(payload, sort_keys=True, separators=(",", ":"))
+    with rt.engine.begin() as transaction:
+        transaction.exec_driver_sql(
+            "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
+            (
+                "budget.cloud_egress_freeze.2026-09",
+                raw,
+                utc_storage(rt.clock.now()),
+            ),
+        )
+
+
+def _damage_reservation_binding(
+    rt: Runtime,
+    reservation_id: UUID,
+    damage: Literal["missing", "orphan", "request", "attempt", "household"],
+) -> None:
+    key = f"budget.turn.{reservation_id}"
+    with rt.engine.begin() as transaction:
+        if damage == "missing":
+            transaction.exec_driver_sql("DELETE FROM runtime_settings WHERE key=?", (key,))
+            return
+        if damage == "orphan":
+            orphan = uuid4()
+            binding = BudgetTurnBindingV1(
+                household_id=rt.household,
+                turn_id=uuid4(),
+                request_id=uuid4(),
+                attempt_id=uuid4(),
+            )
+            transaction.exec_driver_sql(
+                "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
+                (
+                    f"budget.turn.{orphan}",
+                    canonical_bytes(binding).decode("utf-8"),
+                    utc_storage(rt.clock.now()),
+                ),
+            )
+            return
+        row = transaction.exec_driver_sql(
+            "SELECT value_json FROM runtime_settings WHERE key=?", (key,)
+        ).fetchone()
+        assert row is not None and type(row[0]) is str
+        payload = json.loads(row[0])
+        assert type(payload) is dict
+        payload[damage + "_id"] = str(uuid4())
+        transaction.exec_driver_sql(
+            "UPDATE runtime_settings SET value_json=?,version=version+1,updated_at=? WHERE key=?",
+            (
+                json.dumps(payload, sort_keys=True, separators=(",", ":")),
+                utc_storage(rt.clock.now()),
+                key,
+            ),
+        )
+
+
+def _provider_defaults() -> ProviderDefaultsDocumentV1:
+    return ProviderDefaultsDocumentV1.model_validate(
+        {
+            "schema_version": "tuntun.provider-defaults.v1",
+            "budget": {
+                "timezone": "Asia/Singapore",
+                "soft_limit_micros_sgd": 100_000_000,
+                "hard_limit_micros_sgd": 150_000_000,
+                "reservation_expiry_seconds": 300,
+            },
+            "providers": {
+                "openai": {
+                    "sdk_retries": 0,
+                    "telemetry_enabled": False,
+                    "dedicated_project_required": True,
+                    "provider_hard_limit": {
+                        "currency": "USD",
+                        "interval": "provider_month",
+                        "maximum_threshold_micros_usd": 100_000_000,
+                        "enforcement_status": "enforcing",
+                        "runtime_admin_key_forbidden": True,
+                    },
+                },
+                "qwen": None,
+            },
+        },
+        strict=True,
+    )
+
+
+def _reader_catalog(clock: Clock) -> PriceCatalog:
+    start = clock.now() - timedelta(days=1)
+    end = clock.now() + timedelta(days=1)
+    rows: tuple[
+        tuple[
+            str, str, int, int, int, Literal["provider_reported_exact", "request_bound_exact"], str
+        ],
+        ...,
+    ] = (
+        ("gpt-transcribe", "stt", 0, 0, 4_500, "provider_reported_exact", "1" * 64),
+        ("gpt-5.6-sol", "llm", 4_000_000, 20_000_000, 0, "provider_reported_exact", "2" * 64),
+        ("tts-1", "tts", 15_000_000, 0, 0, "request_bound_exact", "3" * 64),
+    )
+    return PriceCatalog(
+        prices=tuple(
+            PriceRecord(
+                provider="openai",
+                model=model,
+                category=category,
+                native_currency="USD",
+                input_micro_usd_per_million=input_price,
+                output_micro_usd_per_million=output_price,
+                audio_micro_usd_per_minute=audio_price,
+                web_search_micro_usd_per_call=0,
+                primary_accounting_basis=accounting_basis,
+                missing_evidence_policy="freeze_unknown_overage",
+                pricing_version=f"synthetic-{category}-2026-09-05",
+                effective_at=start,
+                expires_at=end,
+                source_url=f"https://example.invalid/{category}",
+                source_sha256=digest,
+            )
+            for (
+                model,
+                category,
+                input_price,
+                output_price,
+                audio_price,
+                accounting_basis,
+                digest,
+            ) in rows
+        ),
+        fx=FxRecord(
+            micros_sgd_per_usd=1_500_000,
+            fx_version="synthetic-fx-2026-09-05",
+            effective_at=start,
+            expires_at=end,
+            source="owner_policy",
+            source_sha256="4" * 64,
+        ),
+    )
+
+
+@pytest_asyncio.fixture
+async def runtime(migrated_database: Any) -> AsyncIterator[Runtime]:
+    engine = migrated_database.engine
+    household, owner = auth._seed_owner_and_passkey(
+        engine,
+        ec.generate_private_key(ec.SECP256R1()),
+    )
+    context = OwnerRequestContext(principal=auth._principal(household, owner))
+    # This is the production persisted authorization path, not a stub authority.
+    auth._seed_admin_session(engine, context.principal)
+    auth._seed_webauthn_session_authority(engine, context.principal)
+    keys, clock = task1_test_identity_keys(), Clock()
+    factory = build_task1_sqlcipher_uow_factory(engine, clock, keys)
+    authority = auth._owner_service(factory, None, clock)
+    identities = RuntimeIdentities()
+    with UnitOfWork(engine) as transaction:
+        commission_openai_provider_review_for_owner_attended_ceremony(
+            transaction,
+            identities,
+            source_capture=b"synthetic owner-reviewed OpenAI policy",
+            hard_limit_response=(
+                b'{"object":"project.spend_limit","threshold_amount":10000,'
+                b'"currency":"USD","interval":"month",'
+                b'"enforcement":{"status":"enforcing"}}'
+            ),
+            observed_project_id=PROJECT_ID,
+            expected_provider_version=1,
+            expires_at=clock.now() + timedelta(days=1),
+            allow_attended_commissioning=True,
+            now=clock.now(),
+        )
+        transaction.commit()
+    identities.calls = 0
+    with UnitOfWork(engine) as transaction:
+        policy = require_current_openai_speech_policy_in_transaction(
+            transaction,
+            runtime_identity=identities.identity,
+            observed_at=clock.now(),
+        )
+        transaction.rollback()
+    review_id = openai_speech_activation_snapshot_uuid("review", policy)
+    stt = activation._bind_stt(
+        activation._cloud_stt_evidence(
+            review_receipt_id=review_id,
+            provenance_receipt_id=openai_speech_activation_snapshot_uuid(
+                "stt-provenance",
+                policy,
+            ),
+            measured_at=clock.now(),
+        ),
+        issued_at=clock.now(),
+        expires_at=clock.now() + timedelta(minutes=5),
+    )
+    tts = activation._bind_tts(
+        activation._cloud_tts_evidence(
+            review_receipt_id=review_id,
+            provenance_receipt_id=openai_speech_activation_snapshot_uuid(
+                "tts-provenance",
+                policy,
+            ),
+            measured_at=clock.now(),
+        ),
+        issued_at=clock.now(),
+        expires_at=clock.now() + timedelta(minutes=5),
+    )
+    activation_store = SqlCloudActivationEvidenceStore(
+        factory,
+        stt_verifier=ProductionCloudSttActivationEvidenceVerifier(
+            commitment_root=activation.ROOT,
+            key_id=activation.KEY_ID,
+        ),
+        tts_verifier=ProductionCloudTtsActivationEvidenceVerifier(
+            commitment_root=activation.ROOT,
+            key_id=activation.KEY_ID,
+        ),
+        clock=clock,
+    )
+    await activation_store.upsert_openai_speech_pair(
+        encode_cloud_stt_activation_evidence(stt),
+        encode_cloud_tts_activation_evidence(tts),
+    )
+    sources = OwnerProviderBudgetReadSources(
+        provider_defaults=_provider_defaults(),
+        price_catalog=_reader_catalog(clock),
+        runtime_identities=identities,
+        activation_evidence=activation_store,
+    )
+    statements: list[str] = []
+
+    def observe(
+        connection: Any,
+        cursor: Any,
+        statement: str,
+        parameters: Any,
+        context: Any,
+        executemany: Any,
+    ) -> None:
+        statements.append(statement)
+
+    sa.event.listen(engine, "before_cursor_execute", observe)
+    try:
+        yield Runtime(
+            engine=engine,
+            factory=factory,
+            clock=clock,
+            household=household,
+            owner=owner,
+            context=context,
+            authority=authority,
+            identities=identities,
+            sources=sources,
+            statements=statements,
+        )
+    finally:
+        sa.event.remove(engine, "before_cursor_execute", observe)
+        await factory.aclose()
+
+
+async def test_reader_interface_red_uses_real_persisted_owner_and_signed_sources(
+    runtime: Runtime,
+) -> None:
+    with runtime.engine.connect() as connection:
+        assert (
+            connection.exec_driver_sql(
+                "SELECT count(*) FROM admin_sessions WHERE id=? AND revoked_at IS NULL",
+                (str(runtime.context.principal.admin_session_id),),
+            ).scalar_one()
+            == 1
+        )
+        assert (
+            connection.exec_driver_sql(
+                "SELECT count(*) FROM webauthn_session_authorities WHERE admin_session_id=?",
+                (str(runtime.context.principal.admin_session_id),),
+            ).scalar_one()
+            == 1
+        )
+    assert runtime.identities.calls == 0
+    assert importlib.util.find_spec(MODULE) is not None, (
+        "authenticated SQL owner provider/budget reader required"
+    )
+
+
+async def test_real_owner_happy_provider_and_budget_projection_is_rollback_only(
+    runtime: Runtime,
+) -> None:
+    _seed_reservation(runtime, state="settled", amount=25_000_000)
+    _seed_reservation(runtime, state="reserved", amount=50_000_000)
+    reader = _reader(runtime)
+    before = _snapshot_database(runtime.engine)
+    runtime.statements.clear()
+
+    providers = await reader.providers(runtime.context)
+    budget = await reader.budget(runtime.context)
+
+    assert providers.generated_at == runtime.clock.now()
+    assert providers.runtime_identity_observed_at == runtime.clock.now()
+    assert tuple(provider.provider for provider in providers.providers) == ("openai",)
+    assert providers.providers[0].availability == "ready"
+    assert tuple(route.availability for route in providers.providers[0].routes) == (
+        "ready",
+        "ready",
+        "ready",
+    )
+    assert budget.month_key == "2026-09"
+    assert budget.spent_micros_sgd == 25_000_000
+    assert budget.reserved_micros_sgd == 50_000_000
+    assert budget.projected_micros_sgd == 75_000_000
+    assert budget.accounting_state == "recorded"
+    assert budget.freeze.state == "none"
+    assert budget.state == "ok"
+    assert not any(
+        statement.lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE"))
+        for statement in runtime.statements
+    )
+    assert _snapshot_database(runtime.engine) == before
+
+
+async def test_wrong_household_and_owner_are_denied_before_runtime_identity(
+    runtime: Runtime,
+) -> None:
+    reader = _reader(runtime)
+    wrong_household = OwnerRequestContext(
+        principal=runtime.context.principal.model_copy(update={"household_id": uuid4()})
+    )
+    runtime.statements.clear()
+
+    with pytest.raises(PermissionError):
+        await reader.providers(wrong_household)
+
+    assert runtime.identities.calls == 0
+    assert runtime.statements == []
+
+    wrong_owner = OwnerRequestContext(
+        principal=runtime.context.principal.model_copy(update={"subject_id": uuid4()})
+    )
+    with pytest.raises(PermissionError):
+        await reader.budget(wrong_owner)
+
+    assert runtime.identities.calls == 0
+
+
+@pytest.mark.parametrize(
+    "damage",
+    ("missing", "orphan", "request", "attempt", "household"),
+)
+async def test_budget_denies_missing_or_orphan_or_mismatched_reservation_binding(
+    runtime: Runtime,
+    damage: Literal["missing", "orphan", "request", "attempt", "household"],
+) -> None:
+    reservation_id = _seed_reservation(runtime, state="settled", amount=25_000_000)
+    _damage_reservation_binding(runtime, reservation_id, damage)
+
+    with pytest.raises(PermissionError):
+        await _reader(runtime).budget(runtime.context)
+
+
+async def test_budget_denies_ambiguous_multi_household_storage(runtime: Runtime) -> None:
+    with runtime.engine.begin() as transaction:
+        transaction.exec_driver_sql(
+            "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
+            "VALUES(?,?,'Asia/Singapore',?)",
+            (str(uuid4()), b"foreign-household", utc_storage(runtime.clock.now())),
+        )
+
+    with pytest.raises(PermissionError):
+        await _reader(runtime).budget(runtime.context)
+
+
+async def test_multiple_valid_reservations_for_one_turn_are_counted_without_writes(
+    runtime: Runtime,
+) -> None:
+    turn_id = uuid4()
+    _seed_reservation(runtime, state="settled", amount=25_000_000, turn_id=turn_id)
+    _seed_reservation(runtime, state="reserved", amount=50_000_000, turn_id=turn_id)
+    before = _snapshot_database(runtime.engine)
+    runtime.statements.clear()
+
+    result = await _reader(runtime).budget(runtime.context)
+
+    assert result.spent_micros_sgd == 25_000_000
+    assert result.reserved_micros_sgd == 50_000_000
+    assert result.projected_micros_sgd == 75_000_000
+    assert result.accounting_state == "recorded"
+    assert not any(
+        statement.lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE"))
+        for statement in runtime.statements
+    )
+    assert _snapshot_database(runtime.engine) == before
+
+
+@pytest.mark.parametrize(
+    ("mutation", "expected_activation", "expected_availability"),
+    (
+        ("missing", "missing", "blocked"),
+        ("malformed", "unavailable", "unavailable"),
+    ),
+)
+async def test_provider_activation_failure_is_truthful_and_does_not_hide_budget_totals(
+    runtime: Runtime,
+    mutation: Literal["missing", "malformed"],
+    expected_activation: str,
+    expected_availability: str,
+) -> None:
+    _seed_reservation(runtime, state="settled", amount=25_000_000)
+    with runtime.engine.begin() as transaction:
+        if mutation == "missing":
+            transaction.exec_driver_sql(
+                "DELETE FROM runtime_settings "
+                "WHERE key='provider.openai.cloud_stt.activation.current'"
+            )
+        else:
+            transaction.exec_driver_sql(
+                "UPDATE runtime_settings SET value_json='{}',version=version+1 "
+                "WHERE key='provider.openai.cloud_stt.activation.current'"
+            )
+
+    reader = _reader(runtime)
+    providers = await reader.providers(runtime.context)
+    budget = await reader.budget(runtime.context)
+
+    openai = providers.providers[0]
+    assert openai.availability == expected_availability
+    assert tuple(route.activation.state for route in openai.routes) == (
+        expected_activation,
+        "not_required",
+        expected_activation,
+    )
+    assert budget.spent_micros_sgd == 25_000_000
+    assert budget.reserved_micros_sgd == 0
+    assert budget.projected_micros_sgd == 25_000_000
+    assert budget.accounting_state == "recorded"
+
+
+async def test_runtime_identity_failure_is_unavailable_without_hiding_budget_totals(
+    runtime: Runtime,
+) -> None:
+    _seed_reservation(runtime, state="settled", amount=25_000_000)
+    identities = UnavailableRuntimeIdentities()
+    sources = replace(runtime.sources, runtime_identities=identities)
+    reader = _reader(runtime, sources=sources)
+
+    providers = await reader.providers(runtime.context)
+    budget = await reader.budget(runtime.context)
+
+    openai = providers.providers[0]
+    assert identities.calls == 2
+    assert openai.availability == "unavailable"
+    assert openai.review is not None and openai.review.state == "unavailable"
+    assert tuple(route.review_state for route in openai.routes) == (
+        "unavailable",
+        "unavailable",
+        "unavailable",
+    )
+    assert tuple(route.activation.state for route in openai.routes) == (
+        "unavailable",
+        "not_required",
+        "unavailable",
+    )
+    assert budget.spent_micros_sgd == 25_000_000
+    assert budget.reserved_micros_sgd == 0
+    assert budget.projected_micros_sgd == 25_000_000
+    assert budget.accounting_state == "recorded"
+    assert budget.provider_review_state == "unavailable"
+    assert budget.state == "unavailable"
+
+
+async def test_partially_initialized_exact_identity_is_explicitly_unavailable(
+    runtime: Runtime,
+) -> None:
+    sources = replace(
+        runtime.sources,
+        runtime_identities=MalformedRuntimeIdentities(),
+    )
+
+    providers = await _reader(runtime, sources=sources).providers(runtime.context)
+
+    openai = providers.providers[0]
+    assert openai.review is not None and openai.review.state == "unavailable"
+    assert tuple(route.review_state for route in openai.routes) == (
+        "unavailable",
+        "unavailable",
+        "unavailable",
+    )
+    assert tuple(route.activation.state for route in openai.routes) == (
+        "unavailable",
+        "not_required",
+        "unavailable",
+    )
+    assert openai.availability == "unavailable"
+
+
+async def test_missing_review_keeps_budget_totals_and_marks_policy_dependent_activation_unavailable(
+    runtime: Runtime,
+) -> None:
+    _seed_reservation(runtime, state="settled", amount=25_000_000)
+    with runtime.engine.begin() as transaction:
+        transaction.exec_driver_sql(
+            "DELETE FROM runtime_settings WHERE key='provider.review.openai'"
+        )
+    reader = _reader(runtime)
+
+    providers = await reader.providers(runtime.context)
+    budget = await reader.budget(runtime.context)
+
+    openai = providers.providers[0]
+    assert openai.review is not None and openai.review.state == "missing"
+    assert tuple(route.review_state for route in openai.routes) == (
+        "missing",
+        "missing",
+        "missing",
+    )
+    assert tuple(route.activation.state for route in openai.routes) == (
+        "unavailable",
+        "not_required",
+        "unavailable",
+    )
+    assert openai.availability == "unavailable"
+    assert budget.projected_micros_sgd == 25_000_000
+    assert budget.accounting_state == "recorded"
+    assert budget.provider_review_state == "missing"
+    assert budget.state == "unavailable"
+
+
+async def test_missing_route_price_blocks_only_that_route_and_preserves_budget_floor(
+    runtime: Runtime,
+) -> None:
+    _seed_reservation(runtime, state="settled", amount=25_000_000)
+    catalog = runtime.sources.price_catalog
+    sources = replace(
+        runtime.sources,
+        price_catalog=PriceCatalog(
+            prices=tuple(record for record in catalog.prices if record.category != "tts"),
+            fx=catalog.fx,
+        ),
+    )
+    reader = _reader(runtime, sources=sources)
+
+    providers = await reader.providers(runtime.context)
+    budget = await reader.budget(runtime.context)
+
+    openai = providers.providers[0]
+    assert tuple(route.pricing.state for route in openai.routes) == (
+        "current",
+        "current",
+        "missing",
+    )
+    assert tuple(route.availability for route in openai.routes) == (
+        "ready",
+        "ready",
+        "blocked",
+    )
+    assert openai.availability == "blocked"
+    assert budget.projected_micros_sgd == 25_000_000
+    assert budget.accounting_state == "recorded"
+    assert budget.pricing_state == "missing"
+    assert budget.state == "unavailable"
+
+
+@pytest.mark.parametrize("mutation", ("price_digest", "price_version", "fx_digest", "fx_version"))
+async def test_nonpublic_catalog_representations_are_invalid_without_metadata(
+    runtime: Runtime,
+    mutation: str,
+) -> None:
+    catalog = runtime.sources.price_catalog
+    assert catalog.fx is not None
+    prices = catalog.prices
+    fx = catalog.fx
+    if mutation == "price_digest":
+        prices = (replace(prices[0], source_sha256="0" * 64), *prices[1:])
+    elif mutation == "price_version":
+        prices = (replace(prices[0], pricing_version="bad\nversion"), *prices[1:])
+    elif mutation == "fx_digest":
+        fx = replace(fx, source_sha256="0" * 64)
+    else:
+        fx = replace(fx, fx_version="bad\nversion")
+    sources = replace(
+        runtime.sources,
+        price_catalog=PriceCatalog(prices=prices, fx=fx),
+    )
+
+    providers = await _reader(runtime, sources=sources).providers(runtime.context)
+
+    if mutation.startswith("price"):
+        evidence = providers.providers[0].routes[0].pricing
+        assert evidence.state == "invalid"
+        assert (
+            evidence.pricing_version,
+            evidence.effective_at,
+            evidence.expires_at,
+            evidence.source_sha256,
+        ) == (None, None, None, None)
+    else:
+        assert providers.fx.state == "invalid"
+        assert (
+            providers.fx.fx_version,
+            providers.fx.effective_at,
+            providers.fx.expires_at,
+            providers.fx.source_sha256,
+            providers.fx.micros_sgd_per_usd,
+        ) == (None, None, None, None, None)
+
+
+async def test_nonpublic_review_digest_is_invalid_without_metadata(runtime: Runtime) -> None:
+    with runtime.engine.begin() as transaction:
+        row = transaction.exec_driver_sql(
+            "SELECT value_json FROM runtime_settings WHERE key='provider.review.openai'"
+        ).fetchone()
+        assert row is not None and type(row[0]) is str
+        payload = json.loads(row[0])
+        assert type(payload) is dict
+        payload["source_sha256"] = "0" * 64
+        transaction.exec_driver_sql(
+            "UPDATE runtime_settings SET value_json=?,version=version+1 WHERE key=?",
+            (
+                json.dumps(payload, sort_keys=True, separators=(",", ":")),
+                "provider.review.openai",
+            ),
+        )
+
+    providers = await _reader(runtime).providers(runtime.context)
+
+    review = providers.providers[0].review
+    assert review is not None and review.state == "invalid"
+    assert (
+        review.reviewed_at,
+        review.expires_at,
+        review.source_sha256,
+        review.dashboard_sha256,
+        review.hard_limit_micros_usd,
+    ) == (None, None, None, None, None)
+
+
+@pytest.mark.parametrize(
+    ("enabled", "availability"),
+    ((False, "disabled"), (True, "unavailable")),
+)
+async def test_optional_qwen_uses_only_actual_configuration_state(
+    runtime: Runtime,
+    enabled: bool,
+    availability: str,
+) -> None:
+    defaults = runtime.sources.provider_defaults.model_dump(mode="python")
+    defaults["providers"]["qwen"] = {
+        "enabled": enabled,
+        "live_shadow": False,
+        "region": "ap-southeast-1",
+        "endpoint_authority_receipt_id": None,
+        "sdk_retries": 0,
+        "runtime_models": ("qwen3.7-plus",),
+        "benchmark_only_models": ("qwen3.7-max",),
+        "maximum_sensitivity": "household",
+    }
+    sources = replace(
+        runtime.sources,
+        provider_defaults=ProviderDefaultsDocumentV1.model_validate(defaults, strict=True),
+    )
+
+    providers = await _reader(runtime, sources=sources).providers(runtime.context)
+
+    assert tuple(provider.provider for provider in providers.providers) == ("openai", "qwen")
+    qwen = providers.providers[1]
+    assert qwen.configuration_enabled is enabled
+    assert qwen.availability == availability
+    assert qwen.toggle_supported is True
+    assert qwen.review is None and qwen.routes == ()
+
+
+async def test_provider_storage_failure_has_constant_private_error(
+    runtime: Runtime,
+    monkeypatch: Any,
+) -> None:
+    def fail(*args: Any, **kwargs: Any) -> None:
+        raise RuntimeError("synthetic stored credential secret")
+
+    monkeypatch.setattr(reader_views, "_provider_storage_snapshot", fail)
+
+    with pytest.raises(PermissionError) as captured:
+        await _reader(runtime).providers(runtime.context)
+
+    assert str(captured.value) == "owner_provider_budget_unavailable"
+    assert captured.value.__cause__ is None
+    assert "credential" not in str(captured.value)
+
+
+async def test_revocation_while_identity_is_observed_is_denied_on_second_authorization(
+    runtime: Runtime,
+) -> None:
+    identities = BlockingRuntimeIdentities(runtime.identities.identity)
+    reader = _reader(
+        runtime,
+        sources=replace(runtime.sources, runtime_identities=identities),
+    )
+    pending = asyncio.create_task(reader.providers(runtime.context))
+    assert await asyncio.to_thread(identities.started.wait, 5)
+    # The external identity read owns no SQL transaction; this real revocation can
+    # complete before the identity worker is released.
+    with runtime.engine.begin() as transaction:
+        transaction.exec_driver_sql(
+            "UPDATE admin_sessions SET revoked_at=? WHERE id=?",
+            (
+                utc_storage(runtime.clock.now()),
+                str(runtime.context.principal.admin_session_id),
+            ),
+        )
+    identities.release.set()
+
+    with pytest.raises(PermissionError):
+        await pending
+
+    assert identities.calls == 1
+
+
+async def test_identity_cancellation_waits_for_worker_and_never_enters_second_uow(
+    runtime: Runtime,
+) -> None:
+    identities = BlockingRuntimeIdentities(runtime.identities.identity)
+    reader = _reader(
+        runtime,
+        sources=replace(runtime.sources, runtime_identities=identities),
+    )
+    runtime.statements.clear()
+    pending = asyncio.create_task(reader.providers(runtime.context))
+    assert await asyncio.to_thread(identities.started.wait, 5)
+    statements_after_initial_authorization = tuple(runtime.statements)
+
+    pending.cancel()
+    await asyncio.sleep(0)
+    assert not pending.done()
+    assert tuple(runtime.statements) == statements_after_initial_authorization
+    identities.release.set()
+    with pytest.raises(asyncio.CancelledError):
+        await pending
+
+    assert tuple(runtime.statements) == statements_after_initial_authorization
+    assert identities.calls == 1
+
+
+async def test_backwards_clock_is_denied_before_external_identity(runtime: Runtime) -> None:
+    now = runtime.clock.now()
+    clock = ScriptedClock(now, now - timedelta(microseconds=1))
+
+    with pytest.raises(PermissionError, match="owner_provider_budget_unavailable"):
+        await _reader(runtime, clock=clock).providers(runtime.context)
+
+    assert runtime.identities.calls == 0
+
+
+async def test_owner_expiry_during_terminal_authority_await_denies_publication(
+    runtime: Runtime,
+) -> None:
+    authority = TerminalBlockingAuthority(runtime.authority)
+    pending = asyncio.create_task(_reader(runtime, authority=authority).budget(runtime.context))
+    await asyncio.wait_for(authority.started.wait(), timeout=5)
+    runtime.clock.current = runtime.context.principal.idle_expires_at
+    authority.release.set()
+
+    with pytest.raises(PermissionError, match="owner_provider_budget_unavailable"):
+        await pending
+
+    assert authority.calls == 3
+
+
+@pytest.mark.parametrize("boundary", ("activation", "price", "fx", "review", "owner"))
+async def test_publication_at_each_expiry_boundary_is_denied(
+    runtime: Runtime,
+    boundary: str,
+) -> None:
+    now = runtime.clock.now()
+    sources = runtime.sources
+    context = runtime.context
+    method = "budget"
+    if boundary == "activation":
+        expires_at = now + timedelta(minutes=5)
+        method = "providers"
+    elif boundary == "price":
+        _without_activation(runtime)
+        expires_at = now + timedelta(minutes=5)
+        catalog = sources.price_catalog
+        sources = replace(
+            sources,
+            price_catalog=PriceCatalog(
+                prices=tuple(
+                    replace(record, expires_at=expires_at) if record.category == "stt" else record
+                    for record in catalog.prices
+                ),
+                fx=catalog.fx,
+            ),
+        )
+    elif boundary == "fx":
+        _without_activation(runtime)
+        expires_at = now + timedelta(minutes=5)
+        catalog = sources.price_catalog
+        assert catalog.fx is not None
+        sources = replace(
+            sources,
+            price_catalog=PriceCatalog(
+                prices=catalog.prices,
+                fx=replace(catalog.fx, expires_at=expires_at),
+            ),
+        )
+    elif boundary == "review":
+        _without_activation(runtime)
+        expires_at = now + timedelta(days=1)
+        context = _retime_context(
+            runtime,
+            idle_expires_at=now + timedelta(days=2),
+            absolute_expires_at=now + timedelta(days=2),
+        )
+        catalog = sources.price_catalog
+        sources = replace(
+            sources,
+            price_catalog=PriceCatalog(
+                prices=tuple(
+                    replace(record, expires_at=now + timedelta(days=2)) for record in catalog.prices
+                ),
+                fx=None
+                if catalog.fx is None
+                else replace(catalog.fx, expires_at=now + timedelta(days=2)),
+            ),
+        )
+    else:
+        _without_activation(runtime)
+        expires_at = context.principal.idle_expires_at
+    clock = ScriptedClock(now, now, now, now, now, expires_at)
+    reader = _reader(runtime, sources=sources, clock=clock)
+
+    with pytest.raises(PermissionError, match="owner_provider_budget_unavailable"):
+        await getattr(reader, method)(context)
+
+
+async def test_singapore_month_rollover_is_a_publication_boundary(runtime: Runtime) -> None:
+    _without_activation(runtime)
+    before_rollover = datetime(2026, 9, 30, 15, 59, 59, tzinfo=UTC)
+    rollover = before_rollover + timedelta(seconds=1)
+    context = _retime_context(
+        runtime,
+        idle_expires_at=rollover + timedelta(hours=2),
+        absolute_expires_at=rollover + timedelta(hours=2),
+    )
+    clock = ScriptedClock(
+        before_rollover,
+        before_rollover,
+        before_rollover,
+        before_rollover,
+        before_rollover,
+        rollover,
+    )
+
+    with pytest.raises(PermissionError, match="owner_provider_budget_unavailable"):
+        await _reader(runtime, clock=clock).budget(context)
+
+
+async def test_unreadable_actual_accounting_is_null_not_zero(runtime: Runtime) -> None:
+    reservation_id = _seed_reservation(runtime, state="settled", amount=25_000_000)
+    with runtime.engine.begin() as transaction:
+        transaction.exec_driver_sql("PRAGMA ignore_check_constraints=ON")
+        transaction.exec_driver_sql(
+            "UPDATE budget_reservations SET charged_micros_sgd=NULL WHERE id=?",
+            (str(reservation_id),),
+        )
+        transaction.exec_driver_sql("PRAGMA ignore_check_constraints=OFF")
+
+    result = await _reader(runtime).budget(runtime.context)
+
+    assert result.spent_micros_sgd is None
+    assert result.reserved_micros_sgd is None
+    assert result.projected_micros_sgd is None
+    assert result.accounting_state == "unavailable"
+    assert result.state == "unavailable"
+
+
+async def test_overflowing_accounting_is_null_not_truncated(
+    runtime: Runtime,
+    monkeypatch: Any,
+) -> None:
+    def overflow(*args: Any, **kwargs: Any) -> None:
+        raise OverflowError("synthetic aggregate overflow detail")
+
+    monkeypatch.setattr(reader_views, "read_budget_accounting_snapshot", overflow)
+
+    result = await _reader(runtime).budget(runtime.context)
+
+    assert result.spent_micros_sgd is None
+    assert result.reserved_micros_sgd is None
+    assert result.projected_micros_sgd is None
+    assert result.accounting_state == "unavailable"
+    assert result.state == "unavailable"
+
+
+async def test_unreadable_accounting_with_invalid_freeze_remains_hard_stopped(
+    runtime: Runtime,
+) -> None:
+    reservation_id = _seed_reservation(runtime, state="settled", amount=25_000_000)
+    _seed_freeze(
+        runtime,
+        reason="estimate_overrun",
+        reservation_id=reservation_id,
+        malformed=True,
+    )
+    with runtime.engine.begin() as transaction:
+        transaction.exec_driver_sql("PRAGMA ignore_check_constraints=ON")
+        transaction.exec_driver_sql(
+            "UPDATE budget_reservations SET charged_micros_sgd=NULL WHERE id=?",
+            (str(reservation_id),),
+        )
+        transaction.exec_driver_sql("PRAGMA ignore_check_constraints=OFF")
+
+    result = await _reader(runtime).budget(runtime.context)
+
+    assert result.spent_micros_sgd is None
+    assert result.projected_micros_sgd is None
+    assert result.accounting_state == "unavailable"
+    assert result.freeze.state == "invalid"
+    assert result.state == "hard_stopped"
+
+
+async def test_freeze_reservation_month_mismatch_is_invalid_and_stopped(
+    runtime: Runtime,
+) -> None:
+    reservation_id = _seed_reservation(runtime, state="settled", amount=25_000_000)
+    with runtime.engine.begin() as transaction:
+        transaction.exec_driver_sql(
+            "UPDATE budget_reservations SET month_key='2026-08' WHERE id=?",
+            (str(reservation_id),),
+        )
+    _seed_freeze(runtime, reason="estimate_overrun", reservation_id=reservation_id)
+
+    result = await _reader(runtime).budget(runtime.context)
+
+    assert result.spent_micros_sgd == 0
+    assert result.projected_micros_sgd == 0
+    assert result.accounting_state == "unknown"
+    assert result.freeze.state == "invalid"
+    assert result.state == "hard_stopped"
+
+
+@pytest.mark.parametrize(
+    ("amount", "expected"),
+    (
+        (100_000_000, "ok"),
+        (150_000_000, "soft_warning"),
+        (150_000_001, "hard_stopped"),
+    ),
+    ids=("soft-equality", "hard-equality", "above-hard"),
+)
+async def test_budget_cap_equality_preserves_guard_comparison(
+    runtime: Runtime,
+    amount: int,
+    expected: str,
+) -> None:
+    _seed_reservation(runtime, state="settled", amount=amount)
+
+    result = await _reader(runtime).budget(runtime.context)
+
+    assert result.projected_micros_sgd == amount
+    assert result.state == expected
+
+
+@pytest.mark.parametrize(
+    "reason",
+    (
+        "provider_usage_partial_unknown_overage",
+        "provider_usage_missing_unknown_overage",
+        "provider_usage_out_of_range_unknown_overage",
+        "budget_total_missing_unknown_overage",
+        "budget_total_invalid_unknown_overage",
+        "hard_cap_actual_exceeded",
+        "estimate_overrun",
+        "privacy_shield",
+        "deployment_lifecycle",
+    ),
+)
+async def test_every_valid_freeze_reason_stops_even_below_cap(
+    runtime: Runtime,
+    reason: str,
+) -> None:
+    reservation_id = _seed_reservation(runtime, state="settled", amount=25_000_000)
+    _seed_freeze(runtime, reason=reason, reservation_id=reservation_id)
+
+    result = await _reader(runtime).budget(runtime.context)
+
+    assert result.projected_micros_sgd == 25_000_000
+    assert result.freeze.state == "present"
+    assert result.freeze.reason_code == reason
+    assert result.state == "hard_stopped"
+    expected_accounting = "unknown" if reason.endswith("_unknown_overage") else "recorded"
+    assert result.accounting_state == expected_accounting
+
+
+async def test_malformed_present_freeze_stops_and_retains_recorded_floor(
+    runtime: Runtime,
+) -> None:
+    reservation_id = _seed_reservation(runtime, state="settled", amount=25_000_000)
+    _seed_freeze(
+        runtime,
+        reason="estimate_overrun",
+        reservation_id=reservation_id,
+        malformed=True,
+    )
+
+    result = await _reader(runtime).budget(runtime.context)
+
+    assert result.spent_micros_sgd == 25_000_000
+    assert result.projected_micros_sgd == 25_000_000
+    assert result.freeze.state == "invalid"
+    assert result.freeze.reason_code is result.freeze.recorded_at is None
+    assert result.accounting_state == "unknown"
+    assert result.state == "hard_stopped"

## tests/unit/budget/test_freeze_assessment.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/unit/budget/test_freeze_assessment.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/budget/test_freeze_assessment.py
index e69de29..0958f55 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/unit/budget/test_freeze_assessment.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/budget/test_freeze_assessment.py
@@ -0,0 +1,242 @@
+from __future__ import annotations
+
+import importlib
+import importlib.util
+import json
+from datetime import UTC, datetime, timedelta
+from typing import Any
+from uuid import UUID
+
+import pytest
+from sqlalchemy import create_engine
+from tuntun_core.services.budget.guard import BudgetGuard
+from tuntun_core.services.storage_time import utc_storage
+
+NOW = datetime(2026, 9, 21, 9, 0, tzinfo=UTC)
+RESERVATION = UUID("bbbbbbbb-1234-4321-1234-123456789012")
+UNKNOWN_REASONS = (
+    "provider_usage_partial_unknown_overage",
+    "provider_usage_missing_unknown_overage",
+    "provider_usage_out_of_range_unknown_overage",
+    "budget_total_missing_unknown_overage",
+    "budget_total_invalid_unknown_overage",
+)
+
+
+def _module() -> Any:
+    name = "tuntun_core.services.budget.freeze_assessment"
+    assert importlib.util.find_spec(name) is not None, "freeze assessment implementation required"
+    return importlib.import_module(name)
+
+
+def _payload(reason: str = "estimate_overrun", **changes: object) -> dict[str, object]:
+    lifecycle = reason in ("privacy_shield", "deployment_lifecycle")
+    unknown = reason in UNKNOWN_REASONS or lifecycle
+    value: dict[str, object] = {
+        "reason_code": reason,
+        "month_key": "2026-09",
+        "overage_known": not unknown,
+        "effective_micros_sgd": None if unknown else 151_000_000,
+        "hard_limit_micros_sgd": None if lifecycle else 150_000_000,
+        "reservation_id": None if lifecycle else str(RESERVATION),
+    }
+    return {**value, **changes}
+
+
+def _row(payload: dict[str, object] | None = None) -> tuple[object, object, object]:
+    return (
+        json.dumps(
+            _payload() if payload is None else payload, sort_keys=True, separators=(",", ":")
+        ),
+        1,
+        utc_storage(NOW - timedelta(minutes=1)),
+    )
+
+
+def _assess(row: object, **changes: object) -> Any:
+    return _module().assess_budget_freeze(
+        row,
+        **{"month_key": "2026-09", "observed_at": NOW, **changes},
+    )
+
+
+def test_missing_row_is_unfrozen_without_manufactured_metadata() -> None:
+    result = _assess(None)
+    assert result.state == "none"
+    assert result.reason_code is result.recorded_at is result.reservation_id is None
+    assert result.unknown_accounting is False
+
+
+@pytest.mark.parametrize(
+    "reason", (*UNKNOWN_REASONS, "hard_cap_actual_exceeded", "estimate_overrun")
+)
+def test_budget_guard_shape_preserves_reason_and_reference_without_claiming_invoice(
+    reason: str,
+) -> None:
+    result = _assess(_row(_payload(reason)))
+    assert result.state == "present"
+    assert result.reason_code == reason
+    assert result.recorded_at == NOW - timedelta(minutes=1)
+    assert result.reservation_id == RESERVATION
+    assert result.unknown_accounting is (reason in UNKNOWN_REASONS)
+
+
+@pytest.mark.parametrize("reason", ("privacy_shield", "deployment_lifecycle"))
+def test_lifecycle_freeze_does_not_imply_unknown_billing(reason: str) -> None:
+    result = _assess(_row(_payload(reason)))
+    assert result.state == "present"
+    assert result.reason_code == reason
+    assert result.reservation_id is None
+    assert result.unknown_accounting is False
+
+
+@pytest.mark.parametrize(
+    "row",
+    [
+        (),
+        (None, 1, utc_storage(NOW)),
+        ("{}", 1, utc_storage(NOW)),
+        (_row()[0], True, utc_storage(NOW)),
+        (_row()[0], 0, utc_storage(NOW)),
+        (_row()[0], -1, utc_storage(NOW)),
+        (_row()[0], 1.0, utc_storage(NOW)),
+        (_row()[0], "1", utc_storage(NOW)),
+        (_row()[0], 1, "2026-09-21T09:00:00Z"),
+        (_row()[0], 1, NOW),
+        (_row()[0], 1, utc_storage(NOW + timedelta(microseconds=1))),
+        (str(_row()[0]) + " ", 1, utc_storage(NOW)),
+        (str(_row()[0]).encode(), 1, utc_storage(NOW)),
+        ("x" * 2049, 1, utc_storage(NOW)),
+        ("\ud800", 1, utc_storage(NOW)),
+        [*_row()],
+    ],
+)
+def test_present_but_unreadable_marker_remains_frozen_and_uncertain(row: object) -> None:
+    result = _assess(row)
+    assert result.state == "invalid"
+    assert result.reason_code is result.recorded_at is result.reservation_id is None
+    assert result.unknown_accounting is True
+
+
+@pytest.mark.parametrize(
+    "changes",
+    [
+        {"reason_code": "unknown_reason"},
+        {"reason_code": "provider_usage_missing_unknown_overage"},
+        {"reason_code": "privacy_shield"},
+        {"month_key": "2026-08"},
+        {"overage_known": 1},
+        {"overage_known": False},
+        {"effective_micros_sgd": None},
+        {"effective_micros_sgd": True},
+        {"effective_micros_sgd": 1.0},
+        {"effective_micros_sgd": "1"},
+        {"effective_micros_sgd": -1},
+        {"effective_micros_sgd": 9_000_000_000_000_001},
+        {"hard_limit_micros_sgd": None},
+        {"hard_limit_micros_sgd": True},
+        {"hard_limit_micros_sgd": 150_000_001},
+        {"reservation_id": None},
+        {"reservation_id": "00000000-0000-0000-0000-000000000000"},
+        {"reservation_id": str(RESERVATION).upper()},
+        {"extra": "private raw marker text"},
+    ],
+)
+def test_semantically_invalid_receipt_never_publishes_untrusted_fields(
+    changes: dict[str, object],
+) -> None:
+    result = _assess(_row(_payload(**changes)))
+    assert result.state == "invalid"
+    assert result.reason_code is result.recorded_at is result.reservation_id is None
+    assert result.unknown_accounting is True
+
+
+def test_duplicate_json_key_is_not_promoted_to_valid_marker() -> None:
+    raw = str(_row()[0])
+    duplicate = raw[:-1] + ',"overage_known":false}'
+    assert _assess((duplicate, 1, utc_storage(NOW))).state == "invalid"
+
+
+@pytest.mark.parametrize("reason", UNKNOWN_REASONS)
+def test_unknown_overage_requires_null_effective_amount(reason: str) -> None:
+    assert _assess(_row(_payload(reason, effective_micros_sgd=0))).state == "invalid"
+
+
+def test_known_hard_cap_freeze_requires_strict_exceed_not_equality() -> None:
+    result = _assess(_row(_payload("hard_cap_actual_exceeded", effective_micros_sgd=150_000_000)))
+    assert result.state == "invalid"
+    valid = _assess(_row(_payload("hard_cap_actual_exceeded", effective_micros_sgd=150_000_001)))
+    assert valid.state == "present"
+
+
+def test_estimate_overrun_may_remain_below_historical_hard_cap() -> None:
+    result = _assess(_row(_payload(effective_micros_sgd=25, hard_limit_micros_sgd=100)))
+    assert result.state == "present"
+    assert result.unknown_accounting is False
+
+
+def test_safe_aggregate_maximum_and_zero_limit_are_not_per_charge_capped() -> None:
+    result = _assess(
+        _row(
+            _payload(
+                "hard_cap_actual_exceeded",
+                effective_micros_sgd=9_000_000_000_000_000,
+                hard_limit_micros_sgd=0,
+            )
+        )
+    )
+    assert result.state == "present"
+
+
+@pytest.mark.parametrize(
+    "changes",
+    [
+        {"month_key": "0000-09"},
+        {"month_key": "2026-13"},
+        {"month_key": 202609},
+        {"observed_at": NOW.replace(tzinfo=None)},
+        {"observed_at": "2026-09-21T09:00:00.000000Z"},
+    ],
+)
+def test_bad_caller_scope_is_not_disguised_as_source_failure(changes: dict[str, object]) -> None:
+    with pytest.raises((TypeError, ValueError)):
+        _assess(None, **changes)
+
+
+@pytest.mark.parametrize(
+    "reason", (*UNKNOWN_REASONS, "hard_cap_actual_exceeded", "estimate_overrun")
+)
+def test_actual_guard_writer_records_are_consumed_without_any_write(reason: str) -> None:
+    engine = create_engine("sqlite:///:memory:")
+    try:
+        with engine.begin() as tx:
+            tx.exec_driver_sql(
+                "CREATE TABLE runtime_settings (key TEXT PRIMARY KEY,value_json TEXT,"
+                "version INTEGER,updated_at TEXT)"
+            )
+            BudgetGuard._record_freeze(
+                tx,
+                month_key="2026-09",
+                reason=reason,
+                total=None if reason in UNKNOWN_REASONS else 151_000_000,
+                hard_limit=150_000_000,
+                reservation_id=RESERVATION,
+                now=NOW,
+            )
+            before = tx.exec_driver_sql("SELECT * FROM runtime_settings ORDER BY key").fetchall()
+            row = tx.exec_driver_sql(
+                "SELECT value_json,version,updated_at FROM runtime_settings WHERE key=?",
+                ("budget.cloud_egress_freeze.2026-09",),
+            ).one()
+            result = _assess(tuple(row))
+            assert result.state == "present"
+            assert result.reason_code == reason
+            assert result.recorded_at == NOW
+            assert result.reservation_id == RESERVATION
+            assert result.unknown_accounting is (reason in UNKNOWN_REASONS)
+            assert (
+                tx.exec_driver_sql("SELECT * FROM runtime_settings ORDER BY key").fetchall()
+                == before
+            )
+    finally:
+        engine.dispose()

## tests/integration/providers/test_sql_cloud_activation_evidence_store.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/integration/providers/test_sql_cloud_activation_evidence_store.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/providers/test_sql_cloud_activation_evidence_store.py
index 3109165..22c2ca4 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/integration/providers/test_sql_cloud_activation_evidence_store.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/providers/test_sql_cloud_activation_evidence_store.py
@@ -1,32 +1,34 @@
 from __future__ import annotations
 
 import asyncio
 import base64
 import json
 from collections.abc import Awaitable, Callable
-from datetime import UTC, datetime, timedelta
+from datetime import UTC, datetime, timedelta, timezone
 from threading import Event, Thread
 from typing import Any, Protocol, cast
 from uuid import uuid4
 
 import pytest
+import tuntun_core.adapters.sqlcipher.cloud_activation_evidence as activation_evidence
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
+from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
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
@@ -843,20 +845,132 @@ async def test_sql_cloud_activation_store_reads_openai_speech_pair_as_exact_tupl
         )
         connection.exec_driver_sql(
             "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
             (TTS_KEY, tts.decode("utf-8"), utc_storage(NOW)),
         )
 
     assert await store.read_current_openai_speech_pair() == (stt, tts)
     assert clock.calls == 1
 
 
+def test_sql_cloud_activation_store_reads_pair_in_caller_transaction_without_clock_or_write(
+    migrated_sqlcipher_engine: EngineFixture,
+) -> None:
+    clock = SingleSampleClock()
+    store = _store(migrated_sqlcipher_engine.engine, clock=clock)
+    stt = _stt_raw()
+    tts = _tts_raw()
+    with migrated_sqlcipher_engine.engine.begin() as connection:
+        connection.exec_driver_sql(
+            "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
+            (STT_KEY, stt.decode("utf-8"), utc_storage(NOW)),
+        )
+        connection.exec_driver_sql(
+            "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
+            (TTS_KEY, tts.decode("utf-8"), utc_storage(NOW)),
+        )
+
+    assert hasattr(
+        store,
+        "read_current_openai_speech_pair_in_uow",
+    ), "caller-UoW OpenAI speech pair reader required"
+    with UnitOfWork(migrated_sqlcipher_engine.engine) as transaction:
+        before = transaction.exec_driver_sql(
+            "SELECT key,value_json,version,updated_at FROM runtime_settings ORDER BY key"
+        ).fetchall()
+        pair = store.read_current_openai_speech_pair_in_uow(transaction, observed_at=NOW)
+        after = transaction.exec_driver_sql(
+            "SELECT key,value_json,version,updated_at FROM runtime_settings ORDER BY key"
+        ).fetchall()
+        transaction.rollback()
+
+    assert pair == (stt, tts)
+    assert after == before
+    assert clock.calls == 0
+
+
+@pytest.mark.parametrize("present_key", (None, STT_KEY, TTS_KEY))
+def test_caller_transaction_pair_read_distinguishes_genuine_absence(
+    migrated_sqlcipher_engine: EngineFixture,
+    present_key: str | None,
+) -> None:
+    store = _store(migrated_sqlcipher_engine.engine)
+    if present_key is not None:
+        raw = _stt_raw() if present_key == STT_KEY else _tts_raw()
+        with migrated_sqlcipher_engine.engine.begin() as connection:
+            connection.exec_driver_sql(
+                "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
+                (present_key, raw.decode("utf-8"), utc_storage(NOW)),
+            )
+    assert hasattr(
+        activation_evidence,
+        "CloudActivationEvidenceMissing",
+    ), "typed cloud activation absence required"
+
+    with UnitOfWork(migrated_sqlcipher_engine.engine) as transaction:
+        with pytest.raises(activation_evidence.CloudActivationEvidenceMissing) as captured:
+            store.read_current_openai_speech_pair_in_uow(transaction, observed_at=NOW)
+        transaction.rollback()
+
+    assert str(captured.value) == "cloud_activation_evidence_missing"
+    assert captured.value.__cause__ is None
+
+
+@pytest.mark.parametrize(
+    "malformed",
+    (
+        "{}",
+        _stt_raw().decode("utf-8") + " ",
+        json.dumps({"value": "x" * 8_193}, separators=(",", ":")),
+    ),
+    ids=("invalid-shape", "noncanonical", "oversize"),
+)
+def test_caller_transaction_pair_read_never_relabels_present_malformed_row_as_missing(
+    migrated_sqlcipher_engine: EngineFixture,
+    malformed: str,
+) -> None:
+    store = _store(migrated_sqlcipher_engine.engine)
+    with migrated_sqlcipher_engine.engine.begin() as connection:
+        connection.exec_driver_sql(
+            "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
+            (STT_KEY, malformed, utc_storage(NOW)),
+        )
+    assert hasattr(
+        store,
+        "read_current_openai_speech_pair_in_uow",
+    ), "caller-UoW OpenAI speech pair reader required"
+
+    with UnitOfWork(migrated_sqlcipher_engine.engine) as transaction:
+        with pytest.raises(PermissionError) as captured:
+            store.read_current_openai_speech_pair_in_uow(transaction, observed_at=NOW)
+        transaction.rollback()
+
+    assert type(captured.value) is PermissionError
+    assert str(captured.value) == "cloud_activation_evidence_unavailable"
+    assert captured.value.__cause__ is None
+
+
+def test_caller_transaction_pair_read_rejects_non_utc_observation_before_absence(
+    migrated_sqlcipher_engine: EngineFixture,
+) -> None:
+    store = _store(migrated_sqlcipher_engine.engine)
+    non_utc = NOW.astimezone(timezone(timedelta(hours=1)))
+
+    with UnitOfWork(migrated_sqlcipher_engine.engine) as transaction:
+        with pytest.raises(PermissionError) as captured:
+            store.read_current_openai_speech_pair_in_uow(transaction, observed_at=non_utc)
+        transaction.rollback()
+
+    assert type(captured.value) is PermissionError
+    assert str(captured.value) == "cloud_activation_evidence_unavailable"
+
+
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

## tests/integration/storage/test_openai_speech_policy_worker_boundary.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/integration/storage/test_openai_speech_policy_worker_boundary.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_openai_speech_policy_worker_boundary.py
index b8bfcef..5214941 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/integration/storage/test_openai_speech_policy_worker_boundary.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_openai_speech_policy_worker_boundary.py
@@ -1,18 +1,19 @@
 from __future__ import annotations
 
 import asyncio
 import hashlib
 from dataclasses import replace
-from datetime import UTC, datetime, timedelta
+from datetime import UTC, datetime, timedelta, timezone
 
 import pytest
+import tuntun_core.services.providers.openai_speech_activation_commissioning as commissioning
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
@@ -71,20 +72,65 @@ def _seed(database: MigratedDatabase, identities: RuntimeIdentities) -> Provider
             expected_provider_version=1,
             expires_at=NOW + timedelta(days=1),
             allow_attended_commissioning=True,
             now=NOW,
         )
         transaction.commit()
     identities.calls = 0
     return review
 
 
+def test_caller_transaction_policy_helper_uses_only_observed_identity(
+    migrated_database: MigratedDatabase,
+) -> None:
+    identities = RuntimeIdentities()
+    review = _seed(migrated_database, identities)
+    assert hasattr(
+        commissioning,
+        "require_current_openai_speech_policy_in_transaction",
+    ), "caller-UoW OpenAI speech policy helper required"
+
+    with UnitOfWork(migrated_database.engine) as transaction:
+        result = commissioning.require_current_openai_speech_policy_in_transaction(
+            transaction,
+            runtime_identity=identities.identity,
+            observed_at=NOW,
+        )
+        transaction.rollback()
+
+    assert result.review_version == review.review_version
+    assert result.project_id_commitment_sha256 == identities.identity.project_id_commitment_sha256
+    assert identities.calls == 0
+
+
+def test_caller_transaction_policy_helper_requires_exact_utc_observation(
+    migrated_database: MigratedDatabase,
+) -> None:
+    identities = RuntimeIdentities()
+    _seed(migrated_database, identities)
+    non_utc = NOW.astimezone(timezone(timedelta(hours=1)))
+
+    with UnitOfWork(migrated_database.engine) as transaction:
+        with pytest.raises(
+            PermissionError,
+            match="^openai_speech_activation_commissioning_unavailable$",
+        ):
+            commissioning.require_current_openai_speech_policy_in_transaction(
+                transaction,
+                runtime_identity=identities.identity,
+                observed_at=non_utc,
+            )
+        transaction.rollback()
+
+    assert identities.calls == 0
+
+
 class TrackedFactory:
     def __init__(self, database: MigratedDatabase) -> None:
         self.factory = AsyncUnitOfWorkFactory(database.engine)
         self.units: list[AsyncUnitOfWork] = []
         self.connections: set[int] = set()
         event.listen(database.engine, "connect", self._connected)
         event.listen(database.engine, "close", self._closed)
 
     def _connected(self, connection: object, record: object) -> None:
         self.connections.add(id(connection))

## tests/unit/poc/test_installed_live_cloud_production.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/unit/poc/test_installed_live_cloud_production.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/poc/test_installed_live_cloud_production.py
index c2772bd..4101509 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/unit/poc/test_installed_live_cloud_production.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/poc/test_installed_live_cloud_production.py
@@ -1,22 +1,23 @@
 from __future__ import annotations
 
 import asyncio
 import base64
 from dataclasses import replace
-from datetime import UTC, datetime, timedelta
+from datetime import UTC, datetime, timedelta, timezone
 from pathlib import Path
 from typing import Any, cast
 from uuid import UUID
 
 import pytest
 import tuntun_core.bootstrap.installed_live_cloud_production as installed_production
+import tuntun_core.services.providers.openai_speech_activation_commissioning as commissioning
 from tuntun_core.bootstrap.installed_live_cloud_production import (
     _current_openai_speech_activation,
     _InstalledAccess,
     _InstalledPaths,
     _PolicyBoundActivationEvidenceSource,
     _read_current_openai_speech_activation,
     _require_existing_installation_root,
     _run_without_active_loop,
 )
 from tuntun_core.bootstrap.live_cloud_poc import run_live_cloud_simulated_managed
@@ -160,20 +161,65 @@ def test_current_speech_activation_requires_one_policy_bound_pair() -> None:
 
     assert current.policy is policy
     assert current.stt is stt
     assert current.tts is tts
     assert current.generation == policy.review_version
     assert current.observed_at == NOW
     assert current.authority_id.startswith("openai-speech:")
     assert "req_" not in current.authority_id
 
 
+def test_shared_current_speech_activation_requires_same_policy_bound_pair() -> None:
+    policy = _policy()
+    stt, tts = _speech_pair(policy)
+    assert hasattr(
+        commissioning,
+        "require_current_openai_speech_activation",
+    ), "shared OpenAI speech activation helper required"
+
+    current = commissioning.require_current_openai_speech_activation(
+        policy,
+        stt,
+        tts,
+        observed_at=NOW,
+    )
+
+    assert hasattr(
+        commissioning,
+        "CurrentOpenAISpeechActivation",
+    ), "shared OpenAI speech activation result required"
+    assert type(current) is commissioning.CurrentOpenAISpeechActivation
+    assert current.policy is policy
+    assert current.stt is stt
+    assert current.tts is tts
+    assert current.generation == policy.review_version
+    assert current.observed_at == NOW
+    assert current.authority_id.startswith("openai-speech:")
+
+
+def test_shared_current_speech_activation_requires_exact_utc_observation() -> None:
+    policy = _policy()
+    stt, tts = _speech_pair(policy)
+    non_utc = NOW.astimezone(timezone(timedelta(hours=1)))
+
+    with pytest.raises(
+        PermissionError,
+        match="openai_speech_activation_commissioning_unavailable",
+    ):
+        commissioning.require_current_openai_speech_activation(
+            policy,
+            stt,
+            tts,
+            observed_at=non_utc,
+        )
+
+
 @pytest.mark.parametrize(
     "mutation",
     (
         lambda policy, stt, tts: (stt, replace(tts, review_receipt_id=UUID(int=901))),
         lambda policy, stt, tts: (
             stt,
             replace(tts, measured_at=tts.measured_at + timedelta(microseconds=1)),
         ),
         lambda policy, stt, tts: (stt, replace(tts, receipt_id=stt.receipt_id)),
         lambda policy, stt, tts: (

## apps/core/src/tuntun_core/bootstrap/owner_provider_budget_sources.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/core/src/tuntun_core/bootstrap/owner_provider_budget_sources.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/owner_provider_budget_sources.py
index e69de29..f0031f4 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/core/src/tuntun_core/bootstrap/owner_provider_budget_sources.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/owner_provider_budget_sources.py
@@ -0,0 +1,38 @@
+"""Production-owned sources for owner provider and budget read projections."""
+
+from __future__ import annotations
+
+from dataclasses import dataclass
+
+from tuntun_core.adapters.sqlcipher.cloud_activation_evidence import (
+    SqlCloudActivationEvidenceStore,
+)
+from tuntun_core.services.budget.catalog import PriceCatalog
+from tuntun_core.services.providers.defaults import ProviderDefaultsDocumentV1
+from tuntun_core.services.providers.review import RuntimeProviderIdentityReader
+
+
+@dataclass(frozen=True, repr=False, slots=True)
+class OwnerProviderBudgetReadSources:
+    """Effective read sources assembled by the production container."""
+
+    provider_defaults: ProviderDefaultsDocumentV1
+    price_catalog: PriceCatalog
+    runtime_identities: RuntimeProviderIdentityReader
+    activation_evidence: SqlCloudActivationEvidenceStore
+
+    def __post_init__(self) -> None:
+        if (
+            type(self.provider_defaults) is not ProviderDefaultsDocumentV1
+            or type(self.price_catalog) is not PriceCatalog
+            or isinstance(self.runtime_identities, type)
+            or not callable(getattr(self.runtime_identities, "require_current", None))
+            or type(self.activation_evidence) is not SqlCloudActivationEvidenceStore
+        ):
+            raise TypeError("owner provider budget read source required")
+
+    def __repr__(self) -> str:
+        return "OwnerProviderBudgetReadSources()"
+
+
+__all__ = ["OwnerProviderBudgetReadSources"]

## apps/core/src/tuntun_core/bootstrap/container.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/core/src/tuntun_core/bootstrap/container.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/container.py
index abbc21e..bd2b030 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/core/src/tuntun_core/bootstrap/container.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/container.py
@@ -68,20 +68,23 @@ from tuntun_core.adapters.reachy.wss_server import (
 from tuntun_core.adapters.reachy.wss_server import (
     ReachyWssServer,
 )
 from tuntun_core.adapters.reachy.wss_server import (
     SessionFactory as ReachySessionFactory,
 )
 from tuntun_core.adapters.reachy.wss_server import (
     TimeIssuer as ReachyTimeIssuer,
 )
 from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
+from tuntun_core.adapters.sqlcipher.cloud_activation_evidence import (
+    SqlCloudActivationEvidenceStore,
+)
 from tuntun_core.adapters.sqlcipher.identity_repositories import (
     SqlBudgetReservationsRevocationPort,
     SqlProviderCallsRevocationPort,
     task1_identity_repository_facades,
 )
 from tuntun_core.adapters.sqlcipher.owner_auth_repositories import (
     owner_auth_repository_facades,
 )
 from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
 from tuntun_core.adapters.sqlcipher.subject_revocation_effect_repository import (
@@ -112,20 +115,23 @@ from tuntun_core.bootstrap.lifecycle import (
     PrivacyPostResponseLifecycle,
     ProductionReachyLifecycle,
     StartupTurnRecovery,
     start_identity_runtime,
 )
 from tuntun_core.bootstrap.local_presence import build_local_presence_service
 from tuntun_core.bootstrap.operational_views import (
     OperationalViews,
     build_production_operational_views,
 )
+from tuntun_core.bootstrap.owner_provider_budget_sources import (
+    OwnerProviderBudgetReadSources,
+)
 from tuntun_core.bootstrap.timers import (
     FixedPromptPlayerPort,
     TimerRuntime,
     TimerRuntimeSupervisor,
     build_sqlcipher_timer_runtime,
     install_timer_action_provider,
 )
 from tuntun_core.config.paths import ApplicationPaths
 from tuntun_core.domain.profile import ConsentPurpose, ConsentReceipt, ProfileClass
 from tuntun_core.offline.actions import (
@@ -301,20 +307,24 @@ from tuntun_core.services.providers.route_authorization import (
     QwenActivationStore as RouteQwenActivationStore,
 )
 from tuntun_core.services.providers.route_authorization import (
     QwenRouteActivationBindingV1,
     RouteAuthorizationService,
     SqlRoutePrerequisites,
 )
 from tuntun_core.services.providers.router import ProviderRouter
 from tuntun_core.services.providers.search_capability_probe import SearchCapabilityProbeRecord
 from tuntun_core.services.providers.search_output_validator import SearchOutputValidator
+from tuntun_core.services.providers.tts_activation import (
+    ProductionCloudSttActivationEvidenceVerifier,
+    ProductionCloudTtsActivationEvidenceVerifier,
+)
 from tuntun_core.services.reachy.stop_loop import ReachyStopLoop
 from tuntun_core.services.resilience import (
     CircuitBreaker,
     ProductionResilienceRuntime,
     ProviderCircuitKey,
     build_production_resilience_runtime,
 )
 from tuntun_core.services.search.mode_policy import CloudPreflight, ProviderReviewRecordPort
 from tuntun_core.services.search.reasoning_execution import (
     SearchReasoningAttemptExecutionAuthority,
@@ -2036,20 +2046,21 @@ class ProductionContainer:
         "controlled_search",
         "action_memory",
         "timer_runtime",
         "timer_lifecycle",
         "operational_views",
         "resilience",
         "readiness_dependencies",
         "simulated_guest_app",
         "_provider_secret_provider",
         "_runtime_provider_identities",
+        "_owner_provider_budget_read_sources",
         "_start_claimed",
         "_stop_requested",
     )
 
     def __init__(
         self,
         *,
         core: CoreContainer,
         core_process_lease: CoreProcessLease,
         budget_reconciler: ExpiredBudgetReconciler,
@@ -2101,20 +2112,21 @@ class ProductionContainer:
         self.task1_identity = task1_identity
         self.identity_lifecycle = identity_lifecycle
         self.privacy_post_response = privacy_post_response
         self.controlled_search = controlled_search
         self.action_memory = action_memory
         self.timer_runtime = timer_runtime
         self.timer_lifecycle = timer_lifecycle
         self.operational_views = operational_views
         self._provider_secret_provider: SecretProvider | None = None
         self._runtime_provider_identities: RuntimeProviderIdentityReader | None = None
+        self._owner_provider_budget_read_sources: OwnerProviderBudgetReadSources | None = None
         self._start_claimed = False
         self._stop_requested = False
         core_resilience = getattr(core, "resilience", None)
         if (
             resilience is not None
             and core_resilience is not None
             and core_resilience is not resilience
         ):
             raise TypeError("production resilience composition mismatch")
         self.resilience = resilience if resilience is not None else core_resilience
@@ -2159,20 +2171,26 @@ class ProductionContainer:
         if timer_lifecycle is not None:
             readiness_dependencies = (*readiness_dependencies, timer_lifecycle)
         self.readiness_dependencies = readiness_dependencies
         self.simulated_guest_app: InstalledSimulatedGuestApp | None = None
 
     def require_operational_views(self) -> OperationalViews:
         if self.operational_views is None:
             raise RuntimeError("production_operational_views_not_configured")
         return self.operational_views
 
+    def require_owner_provider_budget_read_sources(self) -> OwnerProviderBudgetReadSources:
+        sources = self._owner_provider_budget_read_sources
+        if type(sources) is not OwnerProviderBudgetReadSources:
+            raise RuntimeError("production_owner_provider_budget_read_sources_not_configured")
+        return sources
+
     @classmethod
     def build(
         cls,
         *,
         reachy: Any,
         sqlcipher_uow_factory: AsyncUnitOfWorkFactory,
         timer_prompt_player: FixedPromptPlayerPort,
         task1_identity_key_provider: Task1IdentityKeyProviderPort,
         clock: ClockPort,
         price_catalog: PriceCatalog,
@@ -2281,20 +2299,37 @@ class ProductionContainer:
             timer_lifecycle = TimerRuntimeSupervisor(
                 timer_runtime,
                 clock,
                 timer_prompt_player,
                 tick_seconds=timer_tick_seconds,
             )
             runtime_provider_identities = _production_runtime_provider_identities()
             provider_reviews = SqlcipherCurrentProviderReviews(
                 runtime_provider_identities,
             )
+            owner_provider_budget_read_sources = OwnerProviderBudgetReadSources(
+                provider_defaults=provider_defaults,
+                price_catalog=price_catalog,
+                runtime_identities=runtime_provider_identities,
+                activation_evidence=SqlCloudActivationEvidenceStore(
+                    sqlcipher_uow_factory,
+                    stt_verifier=ProductionCloudSttActivationEvidenceVerifier(
+                        commitment_root=task1_keys.receipt.root_key,
+                        key_id=task1_keys.receipt.key_id,
+                    ),
+                    tts_verifier=ProductionCloudTtsActivationEvidenceVerifier(
+                        commitment_root=task1_keys.receipt.root_key,
+                        key_id=task1_keys.receipt.key_id,
+                    ),
+                    clock=clock,
+                ),
+            )
             resilience = build_production_resilience_runtime(
                 clock=clock,
                 transient_provider_errors=(TransientProviderError,),
             )
             qwen_activation_store = SqlQwenActivationStore(
                 commitment_root=task1_keys.receipt.root_key,
                 key_id=task1_keys.receipt.key_id,
                 catalog=price_catalog,
                 action_parameter_root=task1_keys.action_parameters.root_key,
             )
@@ -2520,20 +2555,21 @@ class ProductionContainer:
                 task1_identity=task1_identity,
                 identity_lifecycle=identity_lifecycle,
                 privacy_post_response=privacy_post_response,
                 action_memory=action_memory,
                 timer_runtime=timer_runtime,
                 timer_lifecycle=timer_lifecycle,
                 resilience=resilience,
             )
             container._provider_secret_provider = controlled_search_provider_secret_provider
             container._runtime_provider_identities = runtime_provider_identities
+            container._owner_provider_budget_read_sources = owner_provider_budget_read_sources
             container.operational_views = build_production_operational_views(
                 sqlcipher_uow_factory=sqlcipher_uow_factory,
                 clock=clock,
                 budget_evidence=budget_evidence,
                 price_catalog=price_catalog,
                 soft_cap_micros_sgd=provider_defaults.budget.soft_limit_micros_sgd,
                 hard_cap_micros_sgd=provider_defaults.budget.hard_limit_micros_sgd,
                 audit_chain_keys={
                     task1_keys.audit_chain.key_id: task1_keys.audit_chain.root_key,
                 },

## apps/core/src/tuntun_core/bootstrap/owner_mutations.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/core/src/tuntun_core/bootstrap/owner_mutations.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/owner_mutations.py
index 821a201..9828b59 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/core/src/tuntun_core/bootstrap/owner_mutations.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/owner_mutations.py
@@ -16,20 +16,23 @@ from tuntun_core.api.mutations import MutationCoordinator
 from tuntun_core.api.owner_auth import OwnerAuthPorts, OwnerRequestContext
 from tuntun_core.api.owner_reads import OwnerReadPorts
 from tuntun_core.api.profile_action_mapper import ProfileLifecycleActionMapper
 from tuntun_core.api.profile_mutations import OwnerProfileMutationPorts
 from tuntun_core.api.profile_results import OwnerProfileExportResults
 from tuntun_core.bootstrap.action_memory import (
     ActionMemoryRuntime,
     UuidFactory,
     require_lifecycle_external_action_provider_ready,
 )
+from tuntun_core.bootstrap.owner_provider_budget_sources import (
+    OwnerProviderBudgetReadSources,
+)
 from tuntun_core.bootstrap.owner_read_views import build_owner_read_ports
 from tuntun_core.services.actions.executor import ActionMutationCoordinatorPort
 from tuntun_core.services.auth.local import LocalAuthenticationService
 from tuntun_core.services.auth.owner_passkeys import (
     ProductionOwnerPasskeyAuthService,
     build_production_owner_auth_ports,
 )
 from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty
 from tuntun_core.services.identity.consent import ConsentService
 from tuntun_core.services.identity.runtime import Task1IdentityKeyBundle
@@ -66,36 +69,38 @@ class _HouseholdOwnerAuthority:
 
 def build_owner_profile_mutation_runtime(
     *,
     household_id: UUID,
     async_uow_factory: AsyncUnitOfWorkFactory,
     clock: ClockPort,
     keys: Task1IdentityKeyBundle,
     action_memory: ActionMemoryRuntime,
     authentication: LocalAuthenticationService,
     relying_party: WebAuthnRelyingParty,
+    provider_budget_read_sources: OwnerProviderBudgetReadSources,
 ) -> OwnerProfileMutationRuntime:
     """Compose the existing authenticated action path; never accept an AuthContext.
 
     The caller supplies the already-installed action/lifecycle and identity runtime.
     This builder performs no provider, Keychain, listener, or hardware operations.
     Auth ports and mutation revalidation share one production WebAuthn service;
     issued grants use the same key material as the identity/action runtime.
     """
     if (
         type(household_id) is not UUID
         or type(async_uow_factory) is not AsyncUnitOfWorkFactory
         or type(keys) is not Task1IdentityKeyBundle
         or type(action_memory) is not ActionMemoryRuntime
         or type(action_memory.child_memory_consents) is not ConsentService
         or type(authentication) is not LocalAuthenticationService
         or type(relying_party) is not WebAuthnRelyingParty
+        or type(provider_budget_read_sources) is not OwnerProviderBudgetReadSources
     ):
         raise TypeError("owner profile composition is incomplete")
     require_lifecycle_external_action_provider_ready(action_memory.action_provider_registry)
     ports = build_production_owner_auth_ports(
         uow_factory=async_uow_factory,
         clock=clock,
         relying_party=relying_party,
         local_authentication=authentication,
         binding_root=keys.action_parameters.root_key,
         binding_key_id=keys.action_parameters.key_id,
@@ -107,20 +112,21 @@ def build_owner_profile_mutation_runtime(
         raise TypeError("owner profile composition authority is incomplete")
     reads = build_owner_read_ports(
         household_id=household_id,
         async_uow_factory=async_uow_factory,
         clock=clock,
         keys=keys,
         auth=ports,
         memory_queries=action_memory.memory_queries,
         action_proposals=action_memory.action_proposals,
         consents=action_memory.child_memory_consents,
+        provider_budget_read_sources=provider_budget_read_sources,
     )
     authority = _HouseholdOwnerAuthority(household_id, ports.sessions)
     ids = UuidFactory()
     profiles_mapper = ProfileLifecycleActionMapper(
         authority=authority,
         profile_crypto=ProfileCrypto(keys.profile.root_key, key_id=keys.profile.key_id),
         commitments=action_memory.action_parameter_commitments,
         provenance=action_memory.action_provenance,
         sources=action_memory.local_action_sources,
         clock=clock,

## apps/core/src/tuntun_core/bootstrap/owner_read_views.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/core/src/tuntun_core/bootstrap/owner_read_views.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/owner_read_views.py
index 9deaee7..e3513a9 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/core/src/tuntun_core/bootstrap/owner_read_views.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/owner_read_views.py
@@ -3,51 +3,58 @@ from __future__ import annotations
 from typing import Never
 from uuid import UUID
 
 from tuntun_contracts.ports import ClockPort
 from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
 from tuntun_core.adapters.sqlcipher.local_memory import LocalMemoryQueryService
 from tuntun_core.adapters.sqlcipher.owner_backup_views import SqlOwnerBackupReader
 from tuntun_core.adapters.sqlcipher.owner_consent_views import SqlOwnerConsentReader
 from tuntun_core.adapters.sqlcipher.owner_memory_views import SqlOwnerMemoryReader
 from tuntun_core.adapters.sqlcipher.owner_metadata_views import SqlOwnerMetadataReader
+from tuntun_core.adapters.sqlcipher.owner_provider_budget_views import (
+    SqlOwnerProviderBudgetReader,
+)
 from tuntun_core.api.auth_dtos import PasskeyListView
 from tuntun_core.api.owner_auth import OwnerAuthPorts, OwnerRequestContext
 from tuntun_core.api.owner_reads import OwnerReadPorts
 from tuntun_core.services.actions.proposals import ActionProposalService
 from tuntun_core.services.auth.owner_passkeys import ProductionOwnerPasskeyAuthService
 from tuntun_core.services.identity.consent import ConsentService
 from tuntun_core.services.identity.runtime import Task1IdentityKeyBundle
 
+from .owner_provider_budget_sources import OwnerProviderBudgetReadSources
+
 
 def build_owner_read_ports(
     *,
     household_id: UUID,
     async_uow_factory: AsyncUnitOfWorkFactory,
     clock: ClockPort,
     keys: Task1IdentityKeyBundle,
     auth: OwnerAuthPorts,
     memory_queries: LocalMemoryQueryService,
     action_proposals: ActionProposalService,
     consents: ConsentService,
+    provider_budget_read_sources: OwnerProviderBudgetReadSources,
 ) -> OwnerReadPorts:
     """Compose bounded owner reads over the installed auth and identity runtime."""
 
     if (
         type(household_id) is not UUID
         or type(async_uow_factory) is not AsyncUnitOfWorkFactory
         or not callable(getattr(clock, "now", None))
         or type(keys) is not Task1IdentityKeyBundle
         or type(auth) is not OwnerAuthPorts
         or type(memory_queries) is not LocalMemoryQueryService
         or type(action_proposals) is not ActionProposalService
         or type(consents) is not ConsentService
+        or type(provider_budget_read_sources) is not OwnerProviderBudgetReadSources
     ):
         raise TypeError("owner read composition is incomplete")
     service = auth.sessions
     if type(service) is not ProductionOwnerPasskeyAuthService or any(
         slot is not service
         for slot in (auth.login, auth.loopback_proofs, auth.step_up, auth.credentials)
     ):
         raise TypeError("owner read composition authority is incomplete")
 
     metadata = SqlOwnerMetadataReader(
@@ -73,36 +80,43 @@ def build_owner_read_ports(
         memory_queries=memory_queries,
         action_proposals=action_proposals,
     )
     consent_reader = SqlOwnerConsentReader(
         household_id=household_id,
         async_uow_factory=async_uow_factory,
         clock=clock,
         authority=service,
         consents=consents,
     )
+    provider_budget_reader = SqlOwnerProviderBudgetReader(
+        household_id=household_id,
+        async_uow_factory=async_uow_factory,
+        clock=clock,
+        authority=service,
+        sources=provider_budget_read_sources,
+    )
 
     async def passkeys(context: OwnerRequestContext) -> PasskeyListView:
         if type(context) is not OwnerRequestContext or (
             context.principal.household_id != household_id
         ):
             raise PermissionError("owner_read_household_mismatch")
         return await service.passkeys(context)
 
     async def unavailable(*args: object) -> Never:
         del args
         raise PermissionError("owner_read_source_unavailable")
 
     return OwnerReadPorts(
         overview_reader=unavailable,
-        provider_list_reader=unavailable,
-        budget_reader=unavailable,
+        provider_list_reader=provider_budget_reader.providers,
+        budget_reader=provider_budget_reader.budget,
         reachy_reader=unavailable,
         offline_capability_reader=unavailable,
         privacy_reader=unavailable,
         access_config_reader=unavailable,
         passkey_list_reader=passkeys,
         profile_reader=metadata.profile,
         consent_list_reader=consent_reader.consents,
         enrollment_reader=metadata.enrollment,
         memory_reader=memories.memory,
         backup_list_reader=backups.backups,

## tests/unit/api/test_owner_provider_budget_sources.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/unit/api/test_owner_provider_budget_sources.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_provider_budget_sources.py
index e69de29..c3aa051 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/unit/api/test_owner_provider_budget_sources.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_provider_budget_sources.py
@@ -0,0 +1,108 @@
+from __future__ import annotations
+
+from dataclasses import FrozenInstanceError
+
+import pytest
+from tuntun_core.adapters.sqlcipher.cloud_activation_evidence import (
+    SqlCloudActivationEvidenceStore,
+)
+from tuntun_core.bootstrap.owner_provider_budget_sources import (
+    OwnerProviderBudgetReadSources,
+)
+from tuntun_core.services.budget.catalog import PriceCatalog
+from tuntun_core.services.providers.defaults import ProviderDefaultsDocumentV1
+from tuntun_core.services.providers.review import RuntimeProviderIdentity
+
+
+class _SyntheticRuntimeIdentityReader:
+    def __init__(self) -> None:
+        self.calls = 0
+
+    def require_current(self, provider: str) -> RuntimeProviderIdentity:
+        del provider
+        self.calls += 1
+        return RuntimeProviderIdentity(
+            project_id_commitment_sha256="0" * 64,
+            credential_kind="project_service_account",
+            admin_key_present=False,
+        )
+
+
+class _ProviderDefaultsSubclass(ProviderDefaultsDocumentV1):
+    pass
+
+
+class _PriceCatalogSubclass(PriceCatalog):
+    pass
+
+
+class _ActivationEvidenceSubclass(SqlCloudActivationEvidenceStore):
+    pass
+
+
+def _provider_defaults() -> ProviderDefaultsDocumentV1:
+    return ProviderDefaultsDocumentV1.model_construct()
+
+
+def _activation_evidence() -> SqlCloudActivationEvidenceStore:
+    return object.__new__(SqlCloudActivationEvidenceStore)
+
+
+def test_source_bundle_preserves_exact_sources_without_constructor_io() -> None:
+    provider_defaults = _provider_defaults()
+    price_catalog = PriceCatalog(prices=(), fx=None)
+    runtime_identities = _SyntheticRuntimeIdentityReader()
+    activation_evidence = _activation_evidence()
+
+    sources = OwnerProviderBudgetReadSources(
+        provider_defaults=provider_defaults,
+        price_catalog=price_catalog,
+        runtime_identities=runtime_identities,
+        activation_evidence=activation_evidence,
+    )
+
+    assert sources.provider_defaults is provider_defaults
+    assert sources.price_catalog is price_catalog
+    assert sources.runtime_identities is runtime_identities
+    assert sources.activation_evidence is activation_evidence
+    assert runtime_identities.calls == 0
+
+
+@pytest.mark.parametrize(
+    ("field", "invalid"),
+    (
+        ("provider_defaults", object()),
+        ("provider_defaults", _ProviderDefaultsSubclass.model_construct()),
+        ("price_catalog", object()),
+        ("price_catalog", _PriceCatalogSubclass(prices=(), fx=None)),
+        ("runtime_identities", object()),
+        ("runtime_identities", _SyntheticRuntimeIdentityReader),
+        ("activation_evidence", object()),
+        ("activation_evidence", object.__new__(_ActivationEvidenceSubclass)),
+    ),
+)
+def test_source_bundle_rejects_invalid_source_shapes(field: str, invalid: object) -> None:
+    values: dict[str, object] = {
+        "provider_defaults": _provider_defaults(),
+        "price_catalog": PriceCatalog(prices=(), fx=None),
+        "runtime_identities": _SyntheticRuntimeIdentityReader(),
+        "activation_evidence": _activation_evidence(),
+    }
+    values[field] = invalid
+
+    with pytest.raises(TypeError, match="owner provider budget read source required"):
+        OwnerProviderBudgetReadSources(**values)  # type: ignore[arg-type]
+
+
+def test_source_bundle_is_frozen_slotted_and_repr_redacted() -> None:
+    sources = OwnerProviderBudgetReadSources(
+        provider_defaults=_provider_defaults(),
+        price_catalog=PriceCatalog(prices=(), fx=None),
+        runtime_identities=_SyntheticRuntimeIdentityReader(),
+        activation_evidence=_activation_evidence(),
+    )
+
+    assert repr(sources) == "OwnerProviderBudgetReadSources()"
+    assert not hasattr(sources, "__dict__")
+    with pytest.raises(FrozenInstanceError):
+        sources.price_catalog = PriceCatalog(prices=(), fx=None)  # type: ignore[misc]

## tests/unit/api/test_owner_read_composition.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/unit/api/test_owner_read_composition.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_read_composition.py
index d9c58ed..4a5b0b4 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/unit/api/test_owner_read_composition.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_read_composition.py
@@ -5,36 +5,45 @@ import importlib.util
 import inspect
 from dataclasses import MISSING, fields
 from datetime import UTC, datetime, timedelta
 from types import SimpleNamespace
 from typing import Any, cast
 from uuid import UUID, uuid4
 
 import pytest
 from tuntun_contracts.policy import AdminSessionPrincipal
 from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
+from tuntun_core.adapters.sqlcipher.cloud_activation_evidence import (
+    SqlCloudActivationEvidenceStore,
+)
 from tuntun_core.adapters.sqlcipher.local_memory import LocalMemoryQueryService
 from tuntun_core.api.lifecycle_dtos import BackupFilter
 from tuntun_core.api.owner_auth import OwnerAuthPorts, OwnerRequestContext
 from tuntun_core.api.owner_reads import OwnerReadPorts
 from tuntun_core.bootstrap import owner_mutations
 from tuntun_core.bootstrap.action_memory import ActionMemoryRuntime
 from tuntun_core.bootstrap.owner_mutations import OwnerProfileMutationRuntime
+from tuntun_core.bootstrap.owner_provider_budget_sources import (
+    OwnerProviderBudgetReadSources,
+)
 from tuntun_core.services.actions.proposals import ActionProposalService
 from tuntun_core.services.auth.local import LocalAuthenticationService
 from tuntun_core.services.auth.owner_passkeys import ProductionOwnerPasskeyAuthService
 from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty
+from tuntun_core.services.budget.catalog import PriceCatalog
 from tuntun_core.services.identity.consent import ConsentService
 from tuntun_core.services.identity.runtime import (
     Task1IdentityKeyBundle,
     Task1IdentityKeyMaterial,
 )
+from tuntun_core.services.providers.defaults import ProviderDefaultsDocumentV1
+from tuntun_core.services.providers.review import RuntimeProviderIdentity
 
 _NOW = datetime(2026, 9, 20, 8, 0, tzinfo=UTC)
 
 
 class _Clock:
     def now(self) -> datetime:
         return _NOW
 
     def monotonic(self) -> float:
         return _NOW.timestamp()
@@ -99,37 +108,57 @@ def _auth(service: ProductionOwnerPasskeyAuthService) -> OwnerAuthPorts:
         sessions=service,
         step_up=service,
         credentials=service,
     )
 
 
 def _consents() -> ConsentService:
     return object.__new__(ConsentService)
 
 
+class _RuntimeIdentities:
+    def require_current(self, provider: str) -> RuntimeProviderIdentity:
+        assert provider == "openai"
+        return RuntimeProviderIdentity(
+            project_id_commitment_sha256="0" * 64,
+            credential_kind="project_service_account",
+            admin_key_present=False,
+        )
+
+
+def _provider_budget_sources() -> OwnerProviderBudgetReadSources:
+    return OwnerProviderBudgetReadSources(
+        provider_defaults=ProviderDefaultsDocumentV1.model_construct(),
+        price_catalog=PriceCatalog(prices=(), fx=None),
+        runtime_identities=_RuntimeIdentities(),
+        activation_evidence=object.__new__(SqlCloudActivationEvidenceStore),
+    )
+
+
 def test_owner_profile_runtime_requires_real_read_bundle() -> None:
     runtime_fields = {field.name: field for field in fields(OwnerProfileMutationRuntime)}
 
     assert "reads" in runtime_fields
     assert runtime_fields["reads"].default is MISSING
     assert runtime_fields["reads"].default_factory is MISSING
 
 
 def test_owner_profile_runtime_builds_reads_once_from_existing_sources(
     monkeypatch: pytest.MonkeyPatch,
 ) -> None:
     household_id = uuid4()
     factory = object.__new__(AsyncUnitOfWorkFactory)
     keys = _keys()
     clock = _Clock()
     service = _service_with_passkey_spy([])
     auth = _auth(service)
+    provider_budget_sources = _provider_budget_sources()
     reads = object.__new__(OwnerReadPorts)
     action_memory = object.__new__(ActionMemoryRuntime)
     child_memory_consents = _consents()
     memory_queries = object.__new__(LocalMemoryQueryService)
     action_proposals = object.__new__(ActionProposalService)
     for name in (
         "action_provider_registry",
         "action_results",
         "action_provenance",
         "local_action_sources",
@@ -190,76 +219,81 @@ def test_owner_profile_runtime_builds_reads_once_from_existing_sources(
     object.__setattr__(action_memory, "child_memory_consents", object())
     with pytest.raises(TypeError, match="owner profile composition is incomplete"):
         owner_mutations.build_owner_profile_mutation_runtime(
             household_id=household_id,
             async_uow_factory=factory,
             clock=clock,
             keys=keys,
             action_memory=action_memory,
             authentication=authentication,
             relying_party=relying_party,
+            provider_budget_read_sources=provider_budget_sources,
         )
     assert read_calls == []
     object.__setattr__(action_memory, "child_memory_consents", child_memory_consents)
 
     runtime = owner_mutations.build_owner_profile_mutation_runtime(
         household_id=household_id,
         async_uow_factory=factory,
         clock=clock,
         keys=keys,
         action_memory=action_memory,
         authentication=authentication,
         relying_party=relying_party,
+        provider_budget_read_sources=provider_budget_sources,
     )
 
     assert runtime.auth is auth
     assert runtime.auth.login is service
     assert runtime.auth.loopback_proofs is service
     assert runtime.auth.sessions is service
     assert runtime.auth.step_up is service
     assert runtime.auth.credentials is service
     assert runtime.reads is reads
     assert runtime.memory_approvals is locator
     assert len(read_calls) == 1
     assert read_calls[0] == {
         "household_id": household_id,
         "async_uow_factory": factory,
         "clock": clock,
         "keys": keys,
         "auth": auth,
         "memory_queries": memory_queries,
         "action_proposals": action_proposals,
         "consents": child_memory_consents,
+        "provider_budget_read_sources": provider_budget_sources,
     }
     assert len(locator_calls) == 1
     assert locator_calls[0]["consents"] is child_memory_consents
 
 
 @pytest.mark.asyncio
 async def test_owner_read_builder_reuses_exact_sources_and_fails_closed(
     monkeypatch: pytest.MonkeyPatch,
 ) -> None:
     module = _composition_module()
     household_id = uuid4()
     factory = object.__new__(AsyncUnitOfWorkFactory)
     keys = _keys()
     clock = _Clock()
     passkey_calls: list[OwnerRequestContext] = []
     service = _service_with_passkey_spy(passkey_calls)
     auth = _auth(service)
     memory_queries = object.__new__(LocalMemoryQueryService)
     action_proposals = object.__new__(ActionProposalService)
     consents = _consents()
+    provider_budget_sources = _provider_budget_sources()
     metadata_captured: dict[str, object] = {}
     backup_captured: dict[str, object] = {}
     memory_captured: dict[str, object] = {}
     consent_captured: dict[str, object] = {}
+    provider_budget_captured: dict[str, object] = {}
     backup_result = object()
 
     class _Metadata:
         def __init__(self, **dependencies: object) -> None:
             metadata_captured.update(dependencies)
 
         async def profile(self, context: OwnerRequestContext, profile_id: UUID) -> object:
             return (context, profile_id)
 
         async def profiles(self, context: OwnerRequestContext, filters: object) -> object:
@@ -290,33 +324,45 @@ async def test_owner_read_builder_reuses_exact_sources_and_fails_closed(
         async def memories(self, context: OwnerRequestContext, filters: object) -> object:
             return (context, filters)
 
     class _Consents:
         def __init__(self, **dependencies: object) -> None:
             consent_captured.update(dependencies)
 
         async def consents(self, context: OwnerRequestContext, profile_id: UUID) -> object:
             return (context, profile_id)
 
+    class _ProviderBudget:
+        def __init__(self, **dependencies: object) -> None:
+            provider_budget_captured.update(dependencies)
+
+        async def providers(self, context: OwnerRequestContext) -> object:
+            return ("providers", context)
+
+        async def budget(self, context: OwnerRequestContext) -> object:
+            return ("budget", context)
+
     monkeypatch.setattr(module, "SqlOwnerMetadataReader", _Metadata)
     monkeypatch.setattr(module, "SqlOwnerBackupReader", _Backups, raising=False)
     monkeypatch.setattr(module, "SqlOwnerMemoryReader", _Memories, raising=False)
     monkeypatch.setattr(module, "SqlOwnerConsentReader", _Consents, raising=False)
+    monkeypatch.setattr(module, "SqlOwnerProviderBudgetReader", _ProviderBudget, raising=False)
     reads = module.build_owner_read_ports(
         household_id=household_id,
         async_uow_factory=factory,
         clock=clock,
         keys=keys,
         auth=auth,
         memory_queries=memory_queries,
         action_proposals=action_proposals,
         consents=consents,
+        provider_budget_read_sources=provider_budget_sources,
     )
 
     assert type(reads) is OwnerReadPorts
     expected_dependencies = {
         "household_id": household_id,
         "async_uow_factory": factory,
         "clock": clock,
         "keys": keys,
         "authority": service,
     }
@@ -327,48 +373,55 @@ async def test_owner_read_builder_reuses_exact_sources_and_fails_closed(
         "memory_queries": memory_queries,
         "action_proposals": action_proposals,
     }
     assert consent_captured == {
         "household_id": household_id,
         "async_uow_factory": factory,
         "clock": clock,
         "authority": service,
         "consents": consents,
     }
+    assert provider_budget_captured == {
+        "household_id": household_id,
+        "async_uow_factory": factory,
+        "clock": clock,
+        "authority": service,
+        "sources": provider_budget_sources,
+    }
     assert reads.memory_reader.__self__ is reads.memory_list_reader.__self__
     context = OwnerRequestContext(principal=_principal(household_id))
     await reads.passkeys(context)
     assert passkey_calls == [context]
     filters = BackupFilter()
     assert await reads.backups(context, filters) == (context, filters, backup_result)
     profile_id = uuid4()
     assert await reads.consents(context, profile_id) == (context, profile_id)
+    assert await reads.providers(context) == ("providers", context)
+    assert await reads.budget(context) == ("budget", context)
 
     wrong_context = OwnerRequestContext(principal=_principal(uuid4()))
     with pytest.raises(PermissionError, match="owner_read_household_mismatch"):
         await reads.passkeys(wrong_context)
     assert passkey_calls == [context]
 
     unsupported_calls = (
         (reads.overview_reader, (context,)),
-        (reads.provider_list_reader, (context,)),
-        (reads.budget_reader, (context,)),
         (reads.reachy_reader, (context,)),
         (reads.offline_capability_reader, (context,)),
         (reads.privacy_reader, (context,)),
         (reads.access_config_reader, (context,)),
         (reads.approval_list_reader, (context, object())),
         (reads.owner_search_reader, (context, object())),
         (reads.search_status_reader, (context,)),
         (reads.audit_list_reader, (context, object())),
     )
-    assert len(unsupported_calls) == 11
+    assert len(unsupported_calls) == 9
     for reader, arguments in unsupported_calls:
         with pytest.raises(PermissionError, match="^owner_read_source_unavailable$"):
             await reader(*arguments)
 
 
 @pytest.mark.parametrize(
     "replacement",
     [
         OwnerAuthPorts(login=None, loopback_proofs=None, sessions=None),
         OwnerAuthPorts(
@@ -388,118 +441,143 @@ def test_owner_read_builder_rejects_incomplete_authority_before_source(
     source_calls: list[object] = []
 
     class _Metadata:
         def __init__(self, **dependencies: object) -> None:
             source_calls.append(dependencies)
 
     monkeypatch.setattr(module, "SqlOwnerMetadataReader", _Metadata)
     memory_queries = object.__new__(LocalMemoryQueryService)
     action_proposals = object.__new__(ActionProposalService)
     consents = _consents()
+    provider_budget_sources = _provider_budget_sources()
     with pytest.raises(TypeError, match="owner read composition authority is incomplete"):
         module.build_owner_read_ports(
             household_id=uuid4(),
             async_uow_factory=object.__new__(AsyncUnitOfWorkFactory),
             clock=_Clock(),
             keys=_keys(),
             auth=replacement,
             memory_queries=memory_queries,
             action_proposals=action_proposals,
             consents=consents,
+            provider_budget_read_sources=provider_budget_sources,
         )
     assert source_calls == []
 
 
 def test_owner_read_builder_rejects_split_authority_before_source(
     monkeypatch: pytest.MonkeyPatch,
 ) -> None:
     module = _composition_module()
     service = _service_with_passkey_spy([])
     other = _service_with_passkey_spy([])
     source_calls: list[object] = []
 
     class _Metadata:
         def __init__(self, **dependencies: object) -> None:
             source_calls.append(dependencies)
 
     monkeypatch.setattr(module, "SqlOwnerMetadataReader", _Metadata)
     memory_queries = object.__new__(LocalMemoryQueryService)
     action_proposals = object.__new__(ActionProposalService)
     consents = _consents()
+    provider_budget_sources = _provider_budget_sources()
     split = OwnerAuthPorts(
         login=service,
         loopback_proofs=service,
         sessions=service,
         step_up=other,
         credentials=service,
     )
     with pytest.raises(TypeError, match="owner read composition authority is incomplete"):
         module.build_owner_read_ports(
             household_id=uuid4(),
             async_uow_factory=object.__new__(AsyncUnitOfWorkFactory),
             clock=_Clock(),
             keys=_keys(),
             auth=split,
             memory_queries=memory_queries,
             action_proposals=action_proposals,
             consents=consents,
+            provider_budget_read_sources=provider_budget_sources,
         )
     assert source_calls == []
 
 
 def test_owner_read_builder_requires_exact_runtime_dependencies() -> None:
     module = _composition_module()
     parameters = inspect.signature(module.build_owner_read_ports).parameters
-    for name in ("memory_queries", "action_proposals", "consents"):
+    for name in (
+        "memory_queries",
+        "action_proposals",
+        "consents",
+        "provider_budget_read_sources",
+    ):
         assert name in parameters
         assert parameters[name].kind is inspect.Parameter.KEYWORD_ONLY
         assert parameters[name].default is inspect.Parameter.empty
 
     household_id = uuid4()
     factory = object.__new__(AsyncUnitOfWorkFactory)
     keys = _keys()
     service = _service_with_passkey_spy([])
     auth = _auth(service)
     memory_queries = object.__new__(LocalMemoryQueryService)
     action_proposals = object.__new__(ActionProposalService)
     consents = _consents()
+    provider_budget_sources = _provider_budget_sources()
     with pytest.raises(TypeError):
         module.build_owner_read_ports(
             household_id=household_id,
             async_uow_factory=factory,
             clock=_Clock(),
             keys=keys,
             auth=auth,
         )
     with pytest.raises(TypeError, match="owner read composition is incomplete"):
         module.build_owner_read_ports(
             household_id=household_id,
             async_uow_factory=factory,
             clock=_Clock(),
             keys=keys,
             auth=auth,
             memory_queries=cast(Any, object()),
             action_proposals=action_proposals,
             consents=consents,
+            provider_budget_read_sources=provider_budget_sources,
         )
     with pytest.raises(TypeError, match="owner read composition is incomplete"):
         module.build_owner_read_ports(
             household_id=household_id,
             async_uow_factory=factory,
             clock=_Clock(),
             keys=keys,
             auth=auth,
             memory_queries=memory_queries,
             action_proposals=cast(Any, object()),
             consents=consents,
+            provider_budget_read_sources=provider_budget_sources,
         )
     with pytest.raises(TypeError, match="owner read composition is incomplete"):
         module.build_owner_read_ports(
             household_id=household_id,
             async_uow_factory=factory,
             clock=_Clock(),
             keys=keys,
             auth=auth,
             memory_queries=memory_queries,
             action_proposals=action_proposals,
             consents=cast(Any, object()),
+            provider_budget_read_sources=provider_budget_sources,
+        )
+    with pytest.raises(TypeError, match="owner read composition is incomplete"):
+        module.build_owner_read_ports(
+            household_id=household_id,
+            async_uow_factory=factory,
+            clock=_Clock(),
+            keys=keys,
+            auth=auth,
+            memory_queries=memory_queries,
+            action_proposals=action_proposals,
+            consents=consents,
+            provider_budget_read_sources=cast(Any, object()),
         )

## tests/unit/api/test_owner_profile_composition.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/unit/api/test_owner_profile_composition.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_profile_composition.py
index 74b5454..2fa26ec 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/unit/api/test_owner_profile_composition.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_profile_composition.py
@@ -1,34 +1,46 @@
 from __future__ import annotations
 
+import inspect
 from types import SimpleNamespace
 from uuid import uuid4
 
 import pytest
 from tuntun_core.bootstrap.owner_mutations import build_owner_profile_mutation_runtime
 
 
+def test_owner_profile_composition_requires_provider_budget_sources_keyword() -> None:
+    parameter = inspect.signature(build_owner_profile_mutation_runtime).parameters[
+        "provider_budget_read_sources"
+    ]
+
+    assert parameter.kind is inspect.Parameter.KEYWORD_ONLY
+    assert parameter.default is inspect.Parameter.empty
+
+
 @pytest.mark.parametrize("bad_household", [None, "household", 1])
 def test_owner_profile_composition_requires_exact_household(bad_household):
     with pytest.raises(TypeError, match="owner profile composition"):
         build_owner_profile_mutation_runtime(
             household_id=bad_household,
             async_uow_factory=SimpleNamespace(),
             clock=SimpleNamespace(),
             keys=SimpleNamespace(),
             action_memory=SimpleNamespace(),
             authentication=SimpleNamespace(),
             relying_party=SimpleNamespace(),
+            provider_budget_read_sources=SimpleNamespace(),
         )
 
 
 def test_owner_profile_composition_rejects_incomplete_runtime():
     with pytest.raises(TypeError, match="owner profile composition"):
         build_owner_profile_mutation_runtime(
             household_id=uuid4(),
             async_uow_factory=SimpleNamespace(),
             clock=SimpleNamespace(),
             keys=SimpleNamespace(),
             action_memory=SimpleNamespace(),
             authentication=SimpleNamespace(),
             relying_party=SimpleNamespace(),
+            provider_budget_read_sources=SimpleNamespace(),
         )

## tests/integration/providers/test_gateway_runtime_wiring.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/integration/providers/test_gateway_runtime_wiring.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/providers/test_gateway_runtime_wiring.py
index fa216c2..ee71521 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/integration/providers/test_gateway_runtime_wiring.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/providers/test_gateway_runtime_wiring.py
@@ -95,21 +95,21 @@ class _CountingSecretProvider:
 
 class _UnusedTimerPromptPlayer:
     def require_prompt(self, prompt_id: str) -> None:
         if prompt_id != "timer_due":
             raise ValueError("offline prompt asset unknown")
 
     async def play(self, prompt_id: str, turn_id: object) -> object:
         raise AssertionError((prompt_id, turn_id))
 
 
-_GUEST_DISCLOSURE_VERSION = "c11-route-disclosure-v1"
+_GUEST_DISCLOSURE_VERSION = "phase1-disclosure-v1"
 
 
 def _commitment() -> Commitment:
     return Commitment(
         algorithm="HMAC-SHA-256",
         key_id="route-hmac-v1",
         value_b64="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
     )
 
 
@@ -714,50 +714,65 @@ def test_production_composition_requires_explicit_provider_defaults_contract() -
     assert "provider_defaults" in core_signature.parameters
     assert "hard_limit" not in core_signature.parameters
     assert "soft_limit" not in core_signature.parameters
     assert "provider_secret_provider" not in core_signature.parameters
     assert "allow_test_provider_secret_provider" not in core_signature.parameters
     assert "runtime_provider_identities" not in core_signature.parameters
 
     container_signature = inspect.signature(ProductionContainer)
     assert "provider_secret_provider" not in container_signature.parameters
     assert "runtime_provider_identities" not in container_signature.parameters
+    assert "owner_provider_budget_read_sources" not in container_signature.parameters
 
     build_signature = inspect.signature(ProductionContainer.build)
     provider_defaults_path = build_signature.parameters["provider_defaults_path"]
     assert provider_defaults_path.default is inspect.Parameter.empty
     assert "hard_limit" not in build_signature.parameters
     assert "soft_limit" not in build_signature.parameters
     assert "route_authorizer" not in build_signature.parameters
     assert "configured_state_root" not in build_signature.parameters
     assert "application_paths" not in build_signature.parameters
     assert "provider_secret_provider" not in build_signature.parameters
     assert "allow_test_provider_secret_provider" not in build_signature.parameters
     assert "runtime_provider_identities" not in build_signature.parameters
+    assert "owner_provider_budget_read_sources" not in build_signature.parameters
     assert "test_runtime_provider_identities" not in build_signature.parameters
     assert "allow_test_runtime_provider_identity_reader" not in build_signature.parameters
     assert "build_for_tests" not in vars(ProductionContainer)
     assert "_build_for_tests" not in vars(ProductionContainer)
 
     rejected_production_overrides = {
         "configured_state_root": object(),
         "application_paths": object(),
         "provider_secret_provider": object(),
         "runtime_provider_identities": object(),
         "test_runtime_provider_identities": object(),
         "allow_test_runtime_provider_identity_reader": True,
     }
     for name, value in rejected_production_overrides.items():
         with pytest.raises(TypeError, match=name):
             ProductionContainer.build(**{name: value})  # type: ignore[arg-type]
 
 
+def test_owner_provider_budget_read_sources_are_unavailable_before_real_build() -> None:
+    from tuntun_core.bootstrap.container import ProductionContainer
+
+    unbuilt = object.__new__(ProductionContainer)
+    unbuilt._owner_provider_budget_read_sources = None
+
+    with pytest.raises(
+        RuntimeError,
+        match="production_owner_provider_budget_read_sources_not_configured",
+    ):
+        unbuilt.require_owner_provider_budget_read_sources()
+
+
 def test_production_controlled_search_owns_openai_runtime_identity_and_client() -> None:
     from tuntun_core.bootstrap.container import ProductionContainer
 
     parameters = inspect.signature(ProductionContainer.compose_controlled_search).parameters
 
     assert "runtime_provider_identities" not in parameters
     assert "openai_client" not in parameters
 
 
 def test_production_live_voice_client_uses_container_owned_runtime_identity(
@@ -1544,20 +1559,87 @@ def test_production_container_build_loads_explicit_provider_defaults_path(
         )
     try:
         assert calls == [defaults_path]
         assert production.core.budget_guard._hard_limit == 10
         assert production.core.budget_guard._soft_limit == 5
         assert production.core.budget_guard._reservation_expiry == timedelta(seconds=45)
     finally:
         production.core_process_lease.release_after_shutdown()
 
 
+def test_production_container_owns_exact_provider_budget_read_sources(
+    monkeypatch: pytest.MonkeyPatch,
+    async_uow_factory,
+    route_clock,
+    catalog,
+    budget_evidence,
+    tmp_path,
+) -> None:
+    from tuntun_core.adapters.openai.runtime_identity import (
+        _FixedPathKeychainRuntimeProviderIdentityReader,
+    )
+    from tuntun_core.adapters.sqlcipher.cloud_activation_evidence import (
+        SqlCloudActivationEvidenceStore,
+    )
+    from tuntun_core.bootstrap import container as container_module
+    from tuntun_core.services.providers.tts_activation import (
+        ProductionCloudSttActivationEvidenceVerifier,
+        ProductionCloudTtsActivationEvidenceVerifier,
+    )
+
+    defaults_path = tmp_path / "provider-defaults.yaml"
+    loaded_defaults = _provider_defaults_document(
+        soft_limit=5,
+        hard_limit=10,
+        expiry_seconds=45,
+    )
+    monkeypatch.setattr(
+        container_module,
+        "load_provider_defaults",
+        lambda path: loaded_defaults if path == defaults_path else None,
+    )
+    application_paths = _application_paths(tmp_path, "production-owner-read-state")
+
+    with installed_test_production_openai_runtime_identity(
+        container_module,
+        application_paths,
+    ):
+        production = container_module.ProductionContainer.build(
+            reachy=object(),
+            sqlcipher_uow_factory=async_uow_factory,
+            timer_prompt_player=_UnusedTimerPromptPlayer(),
+            task1_identity_key_provider=StaticTask1IdentityKeyProvider(),
+            clock=route_clock,
+            price_catalog=catalog,
+            budget_evidence=budget_evidence,
+            provider_defaults_path=defaults_path,
+        )
+    try:
+        sources = production.require_owner_provider_budget_read_sources()
+        activation = sources.activation_evidence
+        task1_keys = task1_test_identity_keys()
+
+        assert sources.provider_defaults is loaded_defaults
+        assert sources.price_catalog is catalog
+        assert sources.runtime_identities is production._runtime_provider_identities
+        assert type(sources.runtime_identities) is _FixedPathKeychainRuntimeProviderIdentityReader
+        assert type(activation) is SqlCloudActivationEvidenceStore
+        assert type(activation._stt_verifier) is ProductionCloudSttActivationEvidenceVerifier
+        assert type(activation._tts_verifier) is ProductionCloudTtsActivationEvidenceVerifier
+        assert activation._stt_verifier._root == task1_keys.receipt.root_key
+        assert activation._stt_verifier._key_id == task1_keys.receipt.key_id
+        assert activation._tts_verifier._root == task1_keys.receipt.root_key
+        assert activation._tts_verifier._key_id == task1_keys.receipt.key_id
+    finally:
+        production.core_process_lease.release_after_shutdown()
+
+
 @pytest.mark.asyncio
 async def test_static_provider_defaults_do_not_satisfy_missing_provider_review(
     async_uow_factory,
     route_clock,
     catalog,
     budget_evidence,
     tmp_path,
 ) -> None:
     from tuntun_core.bootstrap.container import ProductionContainer
 

## tests/integration/storage/test_owner_profile_results.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/integration/storage/test_owner_profile_results.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_profile_results.py
index cbdd432..f57c4bc 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/integration/storage/test_owner_profile_results.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_profile_results.py
@@ -7,54 +7,78 @@ import importlib.util
 import json
 from collections.abc import AsyncIterator
 from dataclasses import dataclass, replace
 from datetime import timedelta
 from typing import Any
 from uuid import uuid4
 
 import pytest
 import pytest_asyncio
 from cryptography.hazmat.primitives.asymmetric import ec
+from tuntun_core.adapters.sqlcipher.cloud_activation_evidence import (
+    SqlCloudActivationEvidenceStore,
+)
 from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
 from tuntun_core.api.auth_dtos import BoundActionRequest, BoundPasskeyAssertionRequest
 from tuntun_core.api.owner_auth import OwnerRequestContext
 from tuntun_core.api.profile_action_mapper import ProfileExportIntent
 from tuntun_core.bootstrap.action_memory import (
     build_sqlcipher_action_memory_runtime,
     build_sqlcipher_lifecycle_external_action_provider,
     install_lifecycle_external_action_provider,
 )
 from tuntun_core.bootstrap.container import (
     build_task1_identity_container,
     build_task1_sqlcipher_uow_factory,
 )
 from tuntun_core.bootstrap.owner_mutations import build_owner_profile_mutation_runtime
+from tuntun_core.bootstrap.owner_provider_budget_sources import (
+    OwnerProviderBudgetReadSources,
+)
 from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty
+from tuntun_core.services.budget.catalog import PriceCatalog
 from tuntun_core.services.budget.evidence import BudgetEvidenceService
+from tuntun_core.services.providers.defaults import ProviderDefaultsDocumentV1
+from tuntun_core.services.providers.review import RuntimeProviderIdentity
 from tuntun_core.services.storage_time import utc_storage
 from tuntun_core.services.transactions.mutation_scope import AtomicMutationScope
 
 from tests.integration.data_lifecycle.test_export_delete import (
     _CompletingManagedBackupCatalog,
     _insert_lifecycle_subject,
     _profile_export_verifier,
     _profile_export_writer,
     _task1_test_keys,
 )
 from tests.integration.storage import test_production_owner_passkeys as passkeys
 
 
 class Clock(passkeys._MutableClock):
     def monotonic(self) -> float:
         return self.now().timestamp()
 
 
+class _UnavailableRuntimeIdentities:
+    def require_current(self, provider: str) -> RuntimeProviderIdentity:
+        del provider
+        raise RuntimeError("synthetic runtime identity unavailable")
+
+
+def _provider_budget_sources() -> OwnerProviderBudgetReadSources:
+    return OwnerProviderBudgetReadSources(
+        provider_defaults=ProviderDefaultsDocumentV1.model_construct(),
+        price_catalog=PriceCatalog(prices=(), fx=None),
+        runtime_identities=_UnavailableRuntimeIdentities(),
+        activation_evidence=object.__new__(SqlCloudActivationEvidenceStore),
+    )
+
+
 @dataclass
 class ExportHarness:
     database: Any
     factory: Any
     clock: Any
     owner: Any
     actions: Any
     authentication: Any
     context: OwnerRequestContext
     prepared: Any
@@ -124,20 +148,21 @@ async def exported(migrated_database: Any) -> AsyncIterator[ExportHarness]:
         owner = build_owner_profile_mutation_runtime(
             household_id=household_id,
             async_uow_factory=factory,
             clock=clock,
             keys=keys,
             action_memory=actions,
             authentication=identity.identity_services.authentication,
             relying_party=WebAuthnRelyingParty(
                 rp_id=passkeys._RP_ID, origin=passkeys._ORIGIN, rp_name="Tuntun"
             ),
+            provider_budget_read_sources=_provider_budget_sources(),
         )
         intent = ProfileExportIntent(profile_id=profile_id, exact_label="Shalini")
         idempotency_key = uuid4()
         prepared = await owner.mutations.prepare(context, intent, idempotency_key)
         step_up = owner.auth.step_up
         assert step_up is not None
         options = await step_up.create_passkey_options(
             BoundActionRequest(prepared_mutation_id=prepared.id, idempotency_key=idempotency_key),
             context,
         )

## tests/integration/storage/test_owner_memory_mutations.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/integration/storage/test_owner_memory_mutations.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_memory_mutations.py
index 086714f..2548dae 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/integration/storage/test_owner_memory_mutations.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_memory_mutations.py
@@ -8,20 +8,23 @@ from datetime import timedelta
 from typing import Any
 from uuid import uuid4
 
 import pytest
 from cryptography.hazmat.primitives.asymmetric import ec
 from sqlalchemy import event
 from tuntun_contracts.actions import MemoryActionDraft
 from tuntun_contracts.base import Sensitivity, canonical_bytes
 from tuntun_contracts.commitments import commit_private
 from tuntun_contracts.provider import RouteAuthorization
+from tuntun_core.adapters.sqlcipher.cloud_activation_evidence import (
+    SqlCloudActivationEvidenceStore,
+)
 from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
 from tuntun_core.api.auth_dtos import (
     BoundActionRequest,
     BoundPasskeyAssertionRequest,
     PinChallengeRequest,
     PreparedMutationConfirmationRequest,
 )
 from tuntun_core.api.memory_action_mapper import (
     MemoryApproveIntent,
     MemoryEditApproveIntent,
@@ -31,26 +34,32 @@ from tuntun_core.api.owner_auth import OwnerRequestContext
 from tuntun_core.bootstrap.action_memory import (
     build_sqlcipher_action_memory_runtime,
     build_sqlcipher_lifecycle_external_action_provider,
     install_lifecycle_external_action_provider,
 )
 from tuntun_core.bootstrap.container import (
     build_task1_identity_container,
     build_task1_sqlcipher_uow_factory,
 )
 from tuntun_core.bootstrap.owner_mutations import build_owner_profile_mutation_runtime
+from tuntun_core.bootstrap.owner_provider_budget_sources import (
+    OwnerProviderBudgetReadSources,
+)
 from tuntun_core.domain.profile import ConsentPurpose
 from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty
+from tuntun_core.services.budget.catalog import PriceCatalog
 from tuntun_core.services.budget.evidence import BudgetEvidenceService
+from tuntun_core.services.providers.defaults import ProviderDefaultsDocumentV1
 from tuntun_core.services.providers.output_pipeline import OutputContext, ValidatedAssistantOutput
 from tuntun_core.services.providers.output_validator import AssistantTurn
 from tuntun_core.services.providers.response_receipts import VerifiedProviderResponseReceipt
+from tuntun_core.services.providers.review import RuntimeProviderIdentity
 from tuntun_core.services.storage_time import utc_storage
 
 from tests.identity_support import task1_test_identity_keys
 from tests.integration.data_lifecycle.test_export_delete import (
     _CompletingManagedBackupCatalog,
     _insert_lifecycle_subject,
     _profile_export_verifier,
     _profile_export_writer,
 )
 from tests.integration.storage import test_child_trial_consent as consent_support
@@ -68,20 +77,35 @@ class OwnerMemoryHarness:
     clock: Any
     factory: Any
     identity: Any
     actions: Any
     owner: Any
     consent: Any
     proposal_id: Any
     sign_count: int = 0
 
 
+class _UnavailableRuntimeIdentities:
+    def require_current(self, provider: str) -> RuntimeProviderIdentity:
+        del provider
+        raise RuntimeError("synthetic runtime identity unavailable")
+
+
+def _provider_budget_sources() -> OwnerProviderBudgetReadSources:
+    return OwnerProviderBudgetReadSources(
+        provider_defaults=ProviderDefaultsDocumentV1.model_construct(),
+        price_catalog=PriceCatalog(prices=(), fx=None),
+        runtime_identities=_UnavailableRuntimeIdentities(),
+        activation_evidence=object.__new__(SqlCloudActivationEvidenceStore),
+    )
+
+
 @asynccontextmanager
 async def _owner_memory_runtime(database, profile_class="k2"):
     private_key = ec.generate_private_key(ec.SECP256R1())
     household_id, owner_id = passkeys._seed_owner_and_passkey(database.engine, private_key)
     principal = passkeys._principal(household_id, owner_id)
     context = OwnerRequestContext(principal=principal)
     passkeys._seed_admin_session(database.engine, principal)
     passkeys._seed_webauthn_session_authority(database.engine, principal)
     child_id = uuid4()
     keys, clock = task1_test_identity_keys(), Clock()
@@ -150,20 +174,21 @@ async def _owner_memory_runtime(database, profile_class="k2"):
         owner = build_owner_profile_mutation_runtime(
             household_id=household_id,
             async_uow_factory=factory,
             clock=clock,
             keys=keys,
             action_memory=actions,
             authentication=identity.identity_services.authentication,
             relying_party=WebAuthnRelyingParty(
                 rp_id=passkeys._RP_ID, origin=passkeys._ORIGIN, rp_name="Tuntun"
             ),
+            provider_budget_read_sources=_provider_budget_sources(),
         )
         harness = OwnerMemoryHarness(
             database,
             private_key,
             context,
             child_id,
             keys,
             clock,
             factory,
             identity,

## tests/integration/storage/test_owner_profile_mutations.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/integration/storage/test_owner_profile_mutations.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_profile_mutations.py
index f7107a6..0f35e30 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/integration/storage/test_owner_profile_mutations.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_profile_mutations.py
@@ -1,42 +1,51 @@
 from __future__ import annotations
 
 import base64
 import json
 from typing import Any
 from uuid import UUID, uuid4
 
 import httpx
 import pytest
 from cryptography.hazmat.primitives.asymmetric import ec
+from tuntun_core.adapters.sqlcipher.cloud_activation_evidence import (
+    SqlCloudActivationEvidenceStore,
+)
 from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
 from tuntun_core.api.auth_dtos import BoundActionRequest, BoundPasskeyAssertionRequest
 from tuntun_core.api.middleware import OwnerApiBoundaryConfig
 from tuntun_core.api.owner_app import OwnerAppDependencies, create_owner_app
 from tuntun_core.api.owner_auth import OwnerRequestContext
 from tuntun_core.api.profile_action_mapper import ProfileDeleteIntent, ProfileExportIntent
 from tuntun_core.bootstrap.action_memory import (
     build_sqlcipher_action_memory_runtime,
     build_sqlcipher_lifecycle_external_action_provider,
     install_lifecycle_external_action_provider,
 )
 from tuntun_core.bootstrap.container import (
     build_task1_identity_container,
     build_task1_sqlcipher_uow_factory,
 )
 from tuntun_core.bootstrap.owner_mutations import (
     OwnerProfileMutationRuntime,
     build_owner_profile_mutation_runtime,
 )
+from tuntun_core.bootstrap.owner_provider_budget_sources import (
+    OwnerProviderBudgetReadSources,
+)
 from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty
+from tuntun_core.services.budget.catalog import PriceCatalog
 from tuntun_core.services.budget.evidence import BudgetEvidenceService
 from tuntun_core.services.data_lifecycle.deletion import ManagedBackupReconciliationPending
+from tuntun_core.services.providers.defaults import ProviderDefaultsDocumentV1
+from tuntun_core.services.providers.review import RuntimeProviderIdentity
 
 from tests.integration.api import test_owner_app_composition as api_support
 from tests.integration.data_lifecycle.test_export_delete import (
     _CompletingManagedBackupCatalog,
     _insert_lifecycle_subject,
     _profile_export_verifier,
     _profile_export_writer,
     _task1_test_keys,
 )
 from tests.integration.storage import test_production_owner_passkeys as passkeys
@@ -44,20 +53,35 @@ from tests.security.test_loopback_dpop import _proof
 
 _HTTP_ORIGIN = "http://127.0.0.1:8787"
 _HTTP_RP_ID = "127.0.0.1"
 
 
 class Clock(passkeys._Clock):
     def monotonic(self) -> float:
         return self.now().timestamp()
 
 
+class _UnavailableRuntimeIdentities:
+    def require_current(self, provider: str) -> RuntimeProviderIdentity:
+        del provider
+        raise RuntimeError("synthetic runtime identity unavailable")
+
+
+def _provider_budget_sources() -> OwnerProviderBudgetReadSources:
+    return OwnerProviderBudgetReadSources(
+        provider_defaults=ProviderDefaultsDocumentV1.model_construct(),
+        price_catalog=PriceCatalog(prices=(), fx=None),
+        runtime_identities=_UnavailableRuntimeIdentities(),
+        activation_evidence=object.__new__(SqlCloudActivationEvidenceStore),
+    )
+
+
 class _PendingOnceBackups(_CompletingManagedBackupCatalog):
     def __init__(self):
         self.pending = True
 
     async def delete_all_containing(self, profile_id):
         if self.pending:
             self.pending = False
             raise ManagedBackupReconciliationPending("private backup reconciliation detail")
         return await super().delete_all_containing(profile_id)
 
@@ -137,20 +161,21 @@ async def test_owner_profile_lifecycle_uses_real_admin_session_without_conversat
             async_uow_factory=factory,
             clock=clock,
             keys=keys,
             action_memory=actions,
             authentication=identity.identity_services.authentication,
             relying_party=WebAuthnRelyingParty(
                 rp_id=_HTTP_RP_ID if through_http else passkeys._RP_ID,
                 origin=_HTTP_ORIGIN if through_http else passkeys._ORIGIN,
                 rp_name="Tuntun",
             ),
+            provider_budget_read_sources=_provider_budget_sources(),
         )
         if through_http:
             await _exercise_http_runtime(
                 owner,
                 private_key,
                 household_id,
                 owner_id,
                 profile_id,
                 intent_type,
                 migrated_database.engine,

## tests/integration/storage/test_owner_read_runtime.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/integration/storage/test_owner_read_runtime.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_read_runtime.py
index faee79b..2f1a479 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/integration/storage/test_owner_read_runtime.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_read_runtime.py
@@ -8,40 +8,64 @@ from typing import Any
 from uuid import UUID, uuid4
 
 import httpx
 import pytest
 import sqlalchemy as sa
 from cryptography.hazmat.primitives.asymmetric import ec
 from tuntun_core.adapters.sqlcipher.async_unit_of_work import (
     AsyncUnitOfWork,
     AsyncUnitOfWorkFactory,
 )
+from tuntun_core.adapters.sqlcipher.cloud_activation_evidence import (
+    SqlCloudActivationEvidenceStore,
+)
 from tuntun_core.adapters.sqlcipher.data_lifecycle import SqlManagedBackupCatalog
 from tuntun_core.adapters.sqlcipher.owner_auth_repositories import owner_auth_repository_facades
 from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
 from tuntun_core.api.auth_dtos import PasskeyListView
 from tuntun_core.api.identity_memory_dtos import EnrollmentView
 from tuntun_core.api.lifecycle_dtos import BackupFilter, BackupListView
 from tuntun_core.api.owner_auth import OwnerRequestContext
 from tuntun_core.api.profile_consent_dtos import (
     ConsentListView,
     ProfileFilter,
     ProfileListView,
     ProfileView,
 )
+from tuntun_core.bootstrap.owner_provider_budget_sources import (
+    OwnerProviderBudgetReadSources,
+)
+from tuntun_core.services.budget.catalog import PriceCatalog
+from tuntun_core.services.providers.defaults import ProviderDefaultsDocumentV1
+from tuntun_core.services.providers.review import RuntimeProviderIdentity
 from tuntun_core.services.storage_time import utc_storage
 
 from tests.integration.storage import test_production_owner_passkeys as passkey_support
 
 pytestmark = pytest.mark.asyncio
 
 
+class _UnavailableRuntimeIdentities:
+    def require_current(self, provider: str) -> RuntimeProviderIdentity:
+        del provider
+        raise RuntimeError("synthetic runtime identity unavailable")
+
+
+def _provider_budget_sources() -> OwnerProviderBudgetReadSources:
+    return OwnerProviderBudgetReadSources(
+        provider_defaults=ProviderDefaultsDocumentV1.model_construct(),
+        price_catalog=PriceCatalog(prices=(), fx=None),
+        runtime_identities=_UnavailableRuntimeIdentities(),
+        activation_evidence=object.__new__(SqlCloudActivationEvidenceStore),
+    )
+
+
 async def test_direct_passkey_read_rejects_authority_before_credential_projection() -> None:
     principal = passkey_support._principal(
         passkey_support._uuid(9401),
         passkey_support._uuid(9402),
     )
     context = OwnerRequestContext(principal=principal)
     projection_calls: list[object] = []
 
     class _AdminSessions:
         async def require_principal_in_uow(self, supplied: Any, now: Any) -> Any:
@@ -317,20 +341,21 @@ async def test_owner_mutation_runtime_exposes_real_reads_and_http_routes(
             async_uow_factory=factory,
             clock=clock,
             keys=keys,
             action_memory=actions,
             authentication=identity.identity_services.authentication,
             relying_party=WebAuthnRelyingParty(
                 rp_id=mutation_support._HTTP_RP_ID,
                 origin=mutation_support._HTTP_ORIGIN,
                 rp_name="Tuntun",
             ),
+            provider_budget_read_sources=_provider_budget_sources(),
         )
         backup_store = SqlManagedBackupCatalog(factory, clock=clock.now)
         expected_backup_states: dict[UUID, str] = {}
         for index in range(101):
             backup_id = UUID(int=10_000 + index)
             command = replace(
                 backup_support._create_command(
                     migrated_database.path.parent,
                     backup_id,
                     "owner-recovery-v1",
@@ -371,20 +396,26 @@ async def test_owner_mutation_runtime_exposes_real_reads_and_http_routes(
         assert backups._clock is clock
         assert backups._authority is service
         memories = runtime.reads.memory_reader.__self__
         assert runtime.reads.memory_list_reader.__self__ is memories
         assert memories._household_id == household_id
         assert memories._factory is factory
         assert memories._clock is clock
         assert memories._authority is service
         assert memories._queries is actions.memory_queries
         assert memories._actions is actions.action_proposals
+        provider_budget = runtime.reads.provider_list_reader.__self__
+        assert runtime.reads.budget_reader.__self__ is provider_budget
+        assert provider_budget._household_id == household_id
+        assert provider_budget._factory is factory
+        assert provider_budget._clock is clock
+        assert provider_budget._authority is service
 
         authority_uows: list[object] = []
         authority_contexts: list[OwnerRequestContext] = []
         original_require_current_in_uow = service.require_current_in_uow
 
         async def require_current_in_uow(
             uow: object,
             supplied_context: OwnerRequestContext,
             now: Any,
         ) -> OwnerRequestContext:
@@ -482,32 +513,30 @@ async def test_owner_mutation_runtime_exposes_real_reads_and_http_routes(
         assert profile_result.display_label == profile_label
         assert enrollment_result.profile_id == profile_id
         assert {item.profile_id for item in profile_list_result.profiles} == {
             owner_id,
             profile_id,
             child_id,
         }
 
         unsupported_calls = (
             (runtime.reads.overview_reader, (context,)),
-            (runtime.reads.provider_list_reader, (context,)),
-            (runtime.reads.budget_reader, (context,)),
             (runtime.reads.reachy_reader, (context,)),
             (runtime.reads.offline_capability_reader, (context,)),
             (runtime.reads.privacy_reader, (context,)),
             (runtime.reads.access_config_reader, (context,)),
             (runtime.reads.approval_list_reader, (context, object())),
             (runtime.reads.owner_search_reader, (context, object())),
             (runtime.reads.search_status_reader, (context,)),
             (runtime.reads.audit_list_reader, (context, object())),
         )
-        assert len(unsupported_calls) == 11
+        assert len(unsupported_calls) == 9
         for reader, arguments in unsupported_calls:
             with pytest.raises(PermissionError, match="^owner_read_source_unavailable$"):
                 await reader(*arguments)
 
         app = create_owner_app(
             OwnerAppDependencies(
                 boundary=OwnerApiBoundaryConfig(
                     access_mode="loopback",
                     allowed_host="127.0.0.1:8787",
                     allowed_origin=mutation_support._HTTP_ORIGIN,

## tests/integration/test_owner_provider_budget_http.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/integration/test_owner_provider_budget_http.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_owner_provider_budget_http.py
index e69de29..65c87ac 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/integration/test_owner_provider_budget_http.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_owner_provider_budget_http.py
@@ -0,0 +1,358 @@
+from __future__ import annotations
+
+import base64
+import json
+from datetime import timedelta
+from types import SimpleNamespace
+from typing import Any, cast
+from uuid import uuid4
+
+import httpx
+import pytest
+from cryptography.hazmat.primitives.asymmetric import ec
+from tuntun_core.adapters.sqlcipher.cloud_activation_evidence import (
+    SqlCloudActivationEvidenceStore,
+)
+from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
+from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
+from tuntun_core.api.middleware import OwnerApiBoundaryConfig
+from tuntun_core.api.owner_app import OwnerAppDependencies, create_owner_app
+from tuntun_core.bootstrap.action_memory import (
+    build_sqlcipher_action_memory_runtime,
+    build_sqlcipher_lifecycle_external_action_provider,
+    install_lifecycle_external_action_provider,
+)
+from tuntun_core.bootstrap.container import (
+    build_task1_identity_container,
+    build_task1_sqlcipher_uow_factory,
+)
+from tuntun_core.bootstrap.owner_mutations import build_owner_profile_mutation_runtime
+from tuntun_core.bootstrap.owner_provider_budget_sources import (
+    OwnerProviderBudgetReadSources,
+)
+from tuntun_core.services.auth.local import LocalAuthenticationService
+from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty
+from tuntun_core.services.budget.evidence import BudgetEvidenceService
+from tuntun_core.services.providers.openai_speech_activation_commissioning import (
+    openai_speech_activation_snapshot_uuid,
+    require_current_openai_speech_policy_in_transaction,
+)
+from tuntun_core.services.providers.review import (
+    commission_openai_provider_review_for_owner_attended_ceremony,
+)
+from tuntun_core.services.providers.tts_activation import (
+    ProductionCloudSttActivationEvidenceVerifier,
+    ProductionCloudTtsActivationEvidenceVerifier,
+    encode_cloud_stt_activation_evidence,
+    encode_cloud_tts_activation_evidence,
+)
+
+from tests.identity_support import task1_test_identity_keys
+from tests.integration.data_lifecycle.test_export_delete import (
+    _CompletingManagedBackupCatalog,
+    _profile_export_verifier,
+    _profile_export_writer,
+)
+from tests.integration.providers import test_sql_cloud_activation_evidence_store as activation
+from tests.integration.storage import test_owner_profile_mutations as mutation_support
+from tests.integration.storage import test_owner_provider_budget_views as provider_support
+from tests.integration.storage import test_production_owner_passkeys as passkeys
+from tests.security.test_loopback_dpop import _proof
+
+pytestmark = pytest.mark.asyncio
+pytest_plugins = ("tests.integration.storage.conftest",)
+
+
+async def _sources(
+    *,
+    engine: Any,
+    factory: Any,
+    clock: Any,
+) -> OwnerProviderBudgetReadSources:
+    identities = provider_support.RuntimeIdentities()
+    with UnitOfWork(engine) as transaction:
+        commission_openai_provider_review_for_owner_attended_ceremony(
+            transaction,
+            identities,
+            source_capture=b"synthetic authenticated owner review",
+            hard_limit_response=(
+                b'{"object":"project.spend_limit","threshold_amount":10000,'
+                b'"currency":"USD","interval":"month",'
+                b'"enforcement":{"status":"enforcing"}}'
+            ),
+            observed_project_id=provider_support.PROJECT_ID,
+            expected_provider_version=1,
+            expires_at=clock.now() + timedelta(days=1),
+            allow_attended_commissioning=True,
+            now=clock.now(),
+        )
+        transaction.commit()
+    with UnitOfWork(engine) as transaction:
+        policy = require_current_openai_speech_policy_in_transaction(
+            transaction,
+            runtime_identity=identities.identity,
+            observed_at=clock.now(),
+        )
+        transaction.rollback()
+    review_id = openai_speech_activation_snapshot_uuid("review", policy)
+    stt = activation._bind_stt(
+        activation._cloud_stt_evidence(
+            review_receipt_id=review_id,
+            provenance_receipt_id=openai_speech_activation_snapshot_uuid(
+                "stt-provenance",
+                policy,
+            ),
+            measured_at=clock.now(),
+        ),
+        issued_at=clock.now(),
+        expires_at=clock.now() + timedelta(minutes=5),
+    )
+    tts = activation._bind_tts(
+        activation._cloud_tts_evidence(
+            review_receipt_id=review_id,
+            provenance_receipt_id=openai_speech_activation_snapshot_uuid(
+                "tts-provenance",
+                policy,
+            ),
+            measured_at=clock.now(),
+        ),
+        issued_at=clock.now(),
+        expires_at=clock.now() + timedelta(minutes=5),
+    )
+    activation_store = SqlCloudActivationEvidenceStore(
+        factory,
+        stt_verifier=ProductionCloudSttActivationEvidenceVerifier(
+            commitment_root=activation.ROOT,
+            key_id=activation.KEY_ID,
+        ),
+        tts_verifier=ProductionCloudTtsActivationEvidenceVerifier(
+            commitment_root=activation.ROOT,
+            key_id=activation.KEY_ID,
+        ),
+        clock=clock,
+    )
+    await activation_store.upsert_openai_speech_pair(
+        encode_cloud_stt_activation_evidence(stt),
+        encode_cloud_tts_activation_evidence(tts),
+    )
+    identities.calls = 0
+    return OwnerProviderBudgetReadSources(
+        provider_defaults=provider_support._provider_defaults(),
+        price_catalog=provider_support._reader_catalog(clock),
+        runtime_identities=identities,
+        activation_evidence=activation_store,
+    )
+
+
+async def test_authenticated_provider_budget_reads_expose_real_evidence_and_deny_revocation(
+    migrated_database: Any,
+) -> None:
+    engine = migrated_database.engine
+    private_key = ec.generate_private_key(ec.SECP256R1())
+    household_id, owner_id = passkeys._seed_owner_and_passkey(engine, private_key)
+    keys = task1_test_identity_keys()
+    clock = mutation_support.Clock()
+    with engine.begin() as connection:
+        connection.exec_driver_sql(
+            "UPDATE webauthn_credentials SET rp_id=?,origin=?",
+            (mutation_support._HTTP_RP_ID, mutation_support._HTTP_ORIGIN),
+        )
+        connection.exec_driver_sql(
+            "UPDATE subjects SET encrypted_display_label=? WHERE id=?",
+            (
+                ProfileCrypto(keys.profile.root_key, key_id=keys.profile.key_id).seal_display_label(
+                    household_id,
+                    owner_id,
+                    1,
+                    "Owner",
+                ),
+                str(owner_id),
+            ),
+        )
+    factory = build_task1_sqlcipher_uow_factory(engine, clock, keys)
+    try:
+        identity = build_task1_identity_container(
+            factory,
+            clock,
+            keys,
+            action_authorities_installed=True,
+        )
+        actions = build_sqlcipher_action_memory_runtime(
+            factory,
+            clock,
+            keys,
+            identity_services=identity.identity_services,
+            budget_evidence=BudgetEvidenceService(
+                bytes(range(32)),
+                "budget-evidence-v1",
+                clock,
+            ),
+        )
+        lifecycle = build_sqlcipher_lifecycle_external_action_provider(
+            factory,
+            clock,
+            keys,
+            receipts=actions.action_receipts,
+            action_results=actions.action_results,
+            memory_queries=actions.memory_queries,
+            subject_revocations=identity.subject_revocation_cascade,
+            backups=_CompletingManagedBackupCatalog(),
+            profile_export_verifier=_profile_export_verifier(),
+            profile_export_writer=_profile_export_writer(migrated_database.path.parent),
+        )
+        install_lifecycle_external_action_provider(actions.action_provider_registry, lifecycle)
+        runtime = build_owner_profile_mutation_runtime(
+            household_id=household_id,
+            async_uow_factory=factory,
+            clock=clock,
+            keys=keys,
+            action_memory=actions,
+            authentication=cast(
+                LocalAuthenticationService,
+                identity.identity_services.authentication,
+            ),
+            relying_party=WebAuthnRelyingParty(
+                rp_id=mutation_support._HTTP_RP_ID,
+                origin=mutation_support._HTTP_ORIGIN,
+                rp_name="Tuntun",
+            ),
+            provider_budget_read_sources=await _sources(
+                engine=engine,
+                factory=factory,
+                clock=clock,
+            ),
+        )
+        reservation_runtime = SimpleNamespace(
+            engine=engine,
+            household=household_id,
+            clock=clock,
+        )
+        provider_support._seed_reservation(
+            cast(Any, reservation_runtime),
+            state="settled",
+            amount=25_000_000,
+        )
+        provider_support._seed_reservation(
+            cast(Any, reservation_runtime),
+            state="reserved",
+            amount=50_000_000,
+        )
+        app = create_owner_app(
+            OwnerAppDependencies(
+                boundary=OwnerApiBoundaryConfig(
+                    access_mode="loopback",
+                    allowed_host="127.0.0.1:8787",
+                    allowed_origin=mutation_support._HTTP_ORIGIN,
+                ),
+                auth=runtime.auth,
+                reads=runtime.reads,
+                profile_mutations=runtime.profile_mutations,
+                downloads=runtime.downloads,
+            )
+        )
+        proof_key = ec.generate_private_key(ec.SECP256R1())
+        transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 47000))
+        async with httpx.AsyncClient(
+            transport=transport,
+            base_url=mutation_support._HTTP_ORIGIN,
+            headers={"Origin": mutation_support._HTTP_ORIGIN},
+        ) as client:
+            options = await client.post("/api/v1/auth/login/passkey/options", json={})
+            assert options.status_code == 200, options.text
+            public_key_options = json.loads(
+                base64.b64decode(options.json()["public_key_options_json_b64"])
+            )
+            login = await client.post(
+                "/api/v1/auth/login/passkey/verify",
+                json={
+                    "assertion": passkeys._assertion(
+                        private_key=private_key,
+                        challenge=passkeys._unb64url(public_key_options["challenge"]),
+                        user_handle=passkeys._user_handle(household_id, owner_id),
+                        origin=mutation_support._HTTP_ORIGIN,
+                        rp_id=mutation_support._HTTP_RP_ID,
+                    ).model_dump(mode="json"),
+                    "proof_public_key_p256_jwk_b64": passkeys._proof_public_key_b64(proof_key),
+                },
+            )
+            assert login.status_code == 200, login.text
+            token = login.json()["loopback_token"]
+            nonce = login.json()["proof_nonce"]
+
+            async def signed(path: str, *, expect_nonce: bool = True) -> httpx.Response:
+                nonlocal nonce
+                response = await client.get(
+                    path,
+                    headers={
+                        "Authorization": f"Tuntun {token}",
+                        "DPoP": _proof(
+                            proof_key,
+                            method="GET",
+                            url=mutation_support._HTTP_ORIGIN + path,
+                            body=b"",
+                            token=token,
+                            nonce=nonce,
+                            jti=str(uuid4()),
+                        ),
+                    },
+                )
+                assert response.headers["cache-control"] == "no-store"
+                if expect_nonce:
+                    nonce = response.headers["dpop-nonce"]
+                return response
+
+            providers = await signed("/api/v1/providers")
+            assert providers.status_code == 200, providers.text
+            provider_body = providers.json()
+            assert provider_body["runtime_identity_observed_at"] is not None
+            assert [provider["provider"] for provider in provider_body["providers"]] == ["openai"]
+            assert provider_body["providers"][0]["availability"] == "ready"
+            assert [route["availability"] for route in provider_body["providers"][0]["routes"]] == [
+                "ready",
+                "ready",
+                "ready",
+            ]
+
+            budget = await signed("/api/v1/budget")
+            assert budget.status_code == 200, budget.text
+            assert budget.json() | {"generated_at": None} == {
+                "generated_at": None,
+                "month_key": "2026-09",
+                "timezone": "Asia/Singapore",
+                "soft_limit_micros_sgd": 100_000_000,
+                "hard_limit_micros_sgd": 150_000_000,
+                "spent_micros_sgd": 25_000_000,
+                "reserved_micros_sgd": 50_000_000,
+                "projected_micros_sgd": 75_000_000,
+                "accounting_state": "recorded",
+                "freeze": {"state": "none", "reason_code": None, "recorded_at": None},
+                "state": "ok",
+                "provider_review_state": "current",
+                "pricing_state": "current",
+                "updated_at": None,
+            }
+
+            with engine.begin() as connection:
+                connection.exec_driver_sql(
+                    "UPDATE runtime_settings SET value_json='{}',version=version+1 "
+                    "WHERE key='provider.openai.cloud_stt.activation.current'"
+                )
+            malformed = await signed("/api/v1/providers")
+            assert malformed.status_code == 200, malformed.text
+            malformed_openai = malformed.json()["providers"][0]
+            assert malformed_openai["availability"] == "unavailable"
+            assert [route["activation"]["state"] for route in malformed_openai["routes"]] == [
+                "unavailable",
+                "not_required",
+                "unavailable",
+            ]
+
+            with engine.begin() as connection:
+                connection.exec_driver_sql(
+                    "UPDATE current_owner_authority SET owner_generation=2 WHERE household_id=?",
+                    (str(household_id),),
+                )
+            revoked = await signed("/api/v1/budget", expect_nonce=False)
+            assert revoked.status_code == 401
+    finally:
+        await factory.aclose()

## apps/admin/src/app.tsx

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/admin/src/app.tsx b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/app.tsx
index 52ffc9d..0951132 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/admin/src/app.tsx
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/app.tsx
@@ -20,26 +20,26 @@ import {
   type ManagementViews,
   type OwnerConsoleCapabilitiesView,
   type OwnerSearchView,
   type PrivacyView as ApiPrivacyView,
   type StepUpRequired,
 } from "./api/owner-console-client";
 import {isPrivateLanHost} from "./api/client";
 import {
   formatMessage,
   formatSgdMicrosExactForLocale,
-  formatSgdMicrosForLocale,
   formatTimestampForLocale,
   type Locale,
   type MessageKey,
 } from "./i18n";
 import {LanguageControl} from "./language-control";
+import {BudgetStatusCard, ProviderStatusCards} from "./provider-budget-cards";
 import {
   BackupPagingController,
   type BackupPagingView,
 } from "./backup-paging";
 import {ProfileLifecyclePanel, type ProfileLifecycleClient} from "./profile-lifecycle";
 import {ProfileConsentPanel, type ProfileConsentClient} from "./profile-consents";
 import "./styles/global.css";
 
 export type {ManagementViews} from "./api/owner-console-client";
 
@@ -1896,198 +1896,114 @@ function MemoryView({
               </article>
             ))
           )}
         </div>
       )}
     </section>
   );
 }
 
 function AiBudgetView({
-  actionAuthorityFresh,
-  budget,
-  providers,
-  searchStatus,
-  draft,
-  locale,
-  mutationAvailable,
-  onDraftChange,
-  onRunMutation,
-  t,
+  actionAuthorityFresh, budget, providers, searchStatus, draft, locale,
+  mutationAvailable, onDraftChange, onRunMutation, t,
 }: {
   actionAuthorityFresh: boolean;
   budget: ManagementResource<"budget">;
   providers: ManagementResource<"providers">;
   searchStatus: ManagementResource<"searchStatus">;
   draft: string;
   locale: Locale;
   mutationAvailable: (path: AdminMutationRequest["path"]) => boolean;
   onDraftChange: (value: string) => void;
   onRunMutation: RunPreparedMutation;
   t: Translate;
 }) {
-  const ready = budget.status === "ready" && providers.status === "ready";
+  const budgetReady = budget.status === "ready" && budget.data !== null;
   const budgetWriteAvailable = mutationAvailable("/api/v1/budget");
-  const providerReviewAvailable = mutationAvailable(
-    "/api/v1/providers/{provider}/review",
-  );
+  const providerReviewAvailable = mutationAvailable("/api/v1/providers/{provider}/review");
   const providerToggleAvailable = mutationAvailable("/api/v1/providers/{provider}");
-  const writeControlsAvailable =
-    budgetWriteAvailable || providerReviewAvailable || providerToggleAvailable;
   const hardLimit = budget.data?.hard_limit_micros_sgd ?? 0;
   const hardLimitDisplay = draft || microsToSgdDollars(hardLimit);
   const parsedDraft = Number(draft || microsToSgdDollars(hardLimit));
-  const canStage =
-    budgetWriteAvailable &&
-    actionAuthorityFresh &&
-    ready &&
-    Number.isFinite(parsedDraft) &&
-    parsedDraft > 0;
+  const canStage = budgetWriteAvailable && actionAuthorityFresh && budgetReady &&
+    Number.isFinite(parsedDraft) && parsedDraft > 0;
 
   return (
     <section className="owner-page">
       <div className="page-kicker">{t("common.pricing")}</div>
       <h2>{t("route.aiBudget")}</h2>
       <SearchBoundaryCard locale={locale} resource={searchStatus} t={t} />
-      <ResourceMessage resources={[budget, providers, searchStatus]} t={t} />
-      {ready && budget.data !== null && providers.data !== null && (
-        <div className="management-stack">
-          {!writeControlsAvailable && (
-            <p className="unavailable-state">{t("shell.writeUnavailable")}</p>
-          )}
-          {budgetWriteAvailable && (
-            <div className="form-strip">
-              <label htmlFor="hard-limit">{t("form.hardLimit")}</label>
-              <input
-                id="hard-limit"
-                inputMode="decimal"
-                min="0"
-                step="1"
-                type="number"
-                value={hardLimitDisplay}
-                onChange={(event) => onDraftChange(event.currentTarget.value)}
-              />
-              <button
-                type="button"
-                disabled={!canStage}
-                onClick={() => {
-                  void onRunMutation({
-                    action: t("action.saveBudget"),
-                    method: "PATCH",
-                    path: "/api/v1/budget",
-                    payload: {
-                      hard_limit_micros_sgd: Math.round(parsedDraft * 1_000_000),
-                    },
-                  });
-                }}
-              >
-                {t("action.save")}
-              </button>
-            </div>
+      <ResourceMessage resources={[searchStatus]} t={t} />
+      <div className="management-stack">
+        <section aria-labelledby="monthly-budget-heading">
+          <h3 id="monthly-budget-heading">{t("budget.heading")}</h3>
+          <ResourceMessage resources={[budget]} t={t} />
+          {budgetReady && budget.data !== null && (
+            <BudgetStatusCard budget={budget.data} locale={locale} t={t}>
+              {!budgetWriteAvailable && <p className="unavailable-state">{t("shell.writeUnavailable")}</p>}
+              {budgetWriteAvailable && (
+                <div className="form-strip">
+                  <label htmlFor="hard-limit">{t("form.hardLimit")}</label>
+                  <input id="hard-limit" inputMode="decimal" min="0" step="1" type="number"
+                    value={hardLimitDisplay}
+                    onChange={(event) => onDraftChange(event.currentTarget.value)} />
+                  <button type="button" disabled={!canStage} onClick={() => {
+                    void onRunMutation({
+                      action: t("action.saveBudget"), method: "PATCH", path: "/api/v1/budget",
+                      payload: {hard_limit_micros_sgd: Math.round(parsedDraft * 1_000_000)},
+                    });
+                  }}>{t("action.save")}</button>
+                </div>
+              )}
+            </BudgetStatusCard>
           )}
-          <dl className="detail-grid">
-            <div>
-              <dt>{t("common.month")}</dt>
-              <dd>{budget.data.month_key}</dd>
-            </div>
-            <div>
-              <dt>{t("common.spent")}</dt>
-              <dd>{formatSgdMicros(locale, budget.data.spent_micros_sgd)}</dd>
-            </div>
-            <div>
-              <dt>{t("common.projected")}</dt>
-              <dd>{formatSgdMicros(locale, budget.data.projected_micros_sgd)}</dd>
-            </div>
-            <div>
-              <dt>{t("common.pricing")}</dt>
-              <dd>{budget.data.pricing_state}</dd>
-            </div>
-          </dl>
-          <div className="management-grid">
-            {providers.data.providers.map((provider) => (
-              <article className="management-card" key={provider.provider}>
-                <div className="card-head">
-                  <div>
-                    <p className="eyebrow">{provider.availability}</p>
-                    <h3>{provider.provider}</h3>
-                  </div>
-                  <span className={`state-pill ${provider.review.state}`}>
-                    {provider.review.state}
-                  </span>
+        </section>
+        <section aria-labelledby="provider-status-heading">
+          <h3 id="provider-status-heading">{t("providers.heading")}</h3>
+          <ResourceMessage resources={[providers]} t={t} />
+          {providers.status === "ready" && providers.data !== null && (
+            <ProviderStatusCards providers={providers.data} locale={locale} t={t}
+              renderActions={(provider) => (
+                <div className="action-row">
+                  {providerReviewAvailable && (
+                    <button type="button" disabled={!actionAuthorityFresh} onClick={() => {
+                      void onRunMutation({
+                        action: t("action.reviewProvider"), method: "POST",
+                        path: "/api/v1/providers/{provider}/review",
+                        pathParams: {provider: provider.provider},
+                        payload: {desired_review: {
+                          accept_current_evidence: true,
+                          acknowledge_non_zdr_processing: true,
+                          acknowledge_provider_limit_is_defense_in_depth: true,
+                        }},
+                      });
+                    }}>{t("action.reviewProvider")}</button>
+                  )}
+                  {providerToggleAvailable && provider.toggle_supported && (
+                    <button type="button" disabled={!actionAuthorityFresh} onClick={() => {
+                      void onRunMutation({
+                        action: provider.configuration_enabled
+                          ? t("action.disableProvider") : t("action.enableProvider"),
+                        method: "PATCH", path: "/api/v1/providers/{provider}",
+                        pathParams: {provider: provider.provider},
+                        payload: {desired_provider: {enabled: !provider.configuration_enabled}},
+                      });
+                    }}>{provider.configuration_enabled ? t("action.disableProvider") : t("action.enableProvider")}</button>
+                  )}
+                  {!providerReviewAvailable && !(providerToggleAvailable && provider.toggle_supported) && (
+                    <p className="unavailable-state">{t("shell.writeUnavailable")}</p>
+                  )}
                 </div>
-                <dl className="detail-grid">
-                  <div>
-                    <dt>{t("common.enabled")}</dt>
-                    <dd>{provider.enabled ? t("common.yes") : t("common.no")}</dd>
-                  </div>
-                  <div>
-                    <dt>{t("common.pricing")}</dt>
-                    <dd>{provider.pricing.state}</dd>
-                  </div>
-                  <div>
-                    <dt>{t("common.routes")}</dt>
-                    <dd>{provider.routes.length}</dd>
-                  </div>
-                </dl>
-                {(providerReviewAvailable || providerToggleAvailable) && (
-                  <div className="action-row">
-                    {providerReviewAvailable && (
-                      <button
-                        type="button"
-                        disabled={!actionAuthorityFresh}
-                        onClick={() => {
-                          void onRunMutation({
-                            action: t("action.reviewProvider"),
-                            method: "POST",
-                            path: "/api/v1/providers/{provider}/review",
-                            pathParams: {provider: provider.provider},
-                            payload: {
-                              desired_review: {
-                                accept_current_evidence: true,
-                                acknowledge_non_zdr_processing: true,
-                                acknowledge_provider_limit_is_defense_in_depth: true,
-                              },
-                            },
-                          });
-                        }}
-                      >
-                        {t("action.reviewProvider")}
-                      </button>
-                    )}
-                    {providerToggleAvailable && (
-                      <button
-                        type="button"
-                        disabled={!actionAuthorityFresh}
-                        onClick={() => {
-                          void onRunMutation({
-                            action: provider.enabled
-                              ? t("action.disableProvider")
-                              : t("action.enableProvider"),
-                            method: "PATCH",
-                            path: "/api/v1/providers/{provider}",
-                            pathParams: {provider: provider.provider},
-                            payload: {desired_provider: {enabled: !provider.enabled}},
-                          });
-                        }}
-                      >
-                        {provider.enabled
-                          ? t("action.disableProvider")
-                          : t("action.enableProvider")}
-                      </button>
-                    )}
-                  </div>
-                )}
-              </article>
-            ))}
-          </div>
-        </div>
-      )}
+              )} />
+          )}
+        </section>
+      </div>
     </section>
   );
 }
 
 function SearchBoundaryCard({
   locale,
   resource,
   t,
 }: {
   locale: Locale;
@@ -3109,24 +3025,20 @@ function ResourceMessage({
 }
 
 function formatTimestamp(locale: Locale, value: string): string {
   return formatTimestampForLocale(locale, value);
 }
 
 function microsToSgdDollars(value: number): string {
   return Number.isFinite(value) ? String(value / 1_000_000) : "";
 }
 
-function formatSgdMicros(locale: Locale, value: number): string {
-  return formatSgdMicrosForLocale(locale, value);
-}
-
 function privacyEffectsConfirmed(snapshot: OwnerConsoleSnapshot): boolean {
   return (
     snapshot.privacy === "shield_active" &&
     snapshot.microphone === "muted" &&
     snapshot.cloud === "blocked"
   );
 }
 
 function isOwnerConsoleSnapshot(value: unknown): value is OwnerConsoleSnapshot {
   if (typeof value !== "object" || value === null) return false;

## apps/admin/src/app.test.tsx

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/admin/src/app.test.tsx b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/app.test.tsx
index ac1faad..76ee7cd 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/admin/src/app.test.tsx
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/app.test.tsx
@@ -17,20 +17,22 @@ import {
   type OwnerConsoleSnapshot,
 } from "./app";
 import type {
   FetchLike,
   LoopbackSessionView,
   OwnerConsoleCapabilitiesView,
   OwnerSearchView,
 } from "./api/owner-console-client";
 import {createAdminApiClient} from "./api/owner-console-client";
 import type {StatusEventView} from "./api/status-events";
+import {ownerBudgetView, ownerProviderView, staleBudgetView, staleProviderListView} from "../../../tests/unit/admin/provider-budget-fixtures";
+import referenceRouteStates from "../../../tests/e2e/admin-a11y-localization.spec.ts-snapshots/reference-owner-route-states-chromium-darwin.txt?raw";
 
 const originalCredentials = Object.getOwnPropertyDescriptor(window.navigator, "credentials");
 const originalCreateURL = Object.getOwnPropertyDescriptor(URL, "createObjectURL");
 const originalRevokeURL = Object.getOwnPropertyDescriptor(URL, "revokeObjectURL");
 
 afterEach(() => {
   cleanup();
   vi.restoreAllMocks();
   vi.useRealTimers();
   for (const [target, key, descriptor] of [
@@ -109,20 +111,21 @@ function backupPage(
         integrity_state: metadataAvailable ? "not_verified" : "unavailable",
         manifest_hash_hex: null,
         size_band: metadataAvailable ? "small" : null,
         state: metadataAvailable ? "available" : "creating",
       },
     ],
     next_cursor: nextCursor,
   };
 }
 
+
 function canonicalJson(value: unknown): string {
   if (
     value === null ||
     typeof value === "boolean" ||
     typeof value === "number" ||
     typeof value === "string"
   ) {
     return JSON.stringify(value);
   }
   if (Array.isArray(value)) {
@@ -1563,110 +1566,224 @@ describe("App", () => {
     });
 
     await waitFor(() => {
       expect(searchOwnerConsole).toHaveBeenCalledWith("Front", 8);
     });
     expect(await screen.findByText("Front camera")).toBeVisible();
     fireEvent.click(screen.getByRole("button", {name: "Front camera Recorder status"}));
     expect(screen.getByRole("heading", {name: "Privacy & access"})).toBeVisible();
   });
 
+  it("keeps a valid monthly budget visible when the provider read fails", async () => {
+    render(<App adminClient={unavailableAdminClient()}
+      initialManagementViews={{budget: ownerBudgetView()}} />);
+    fireEvent.click(screen.getByRole("link", {name: "AI & budget"}));
+    const budget = await screen.findByRole("region", {name: "Monthly budget"});
+    expect(within(budget).getByText("2026-08")).toBeVisible();
+    expect(within(budget).getByText(/SGD\s+35\.00/u)).toBeVisible();
+    const providers = screen.getByRole("region", {name: "Provider status"});
+    await waitFor(() => expect(within(providers).getByText("Owner API unavailable")).toBeVisible());
+  });
+
+  it("keeps provider evidence visible when the budget read fails", async () => {
+    render(<App adminClient={unavailableAdminClient()}
+      initialManagementViews={{providers: ownerProviderView()}} />);
+    fireEvent.click(screen.getByRole("link", {name: "AI & budget"}));
+    const providers = await screen.findByRole("region", {name: "Provider status"});
+    expect(within(providers).getByRole("heading", {name: "openai"})).toBeVisible();
+    for (const index of [1, 2, 3]) {
+      expect(within(providers).getByText(`route-price-${index}`)).toBeVisible();
+      expect(within(providers).getByText(String(index).repeat(64))).toBeVisible();
+    }
+    expect(within(providers).getByText("fx-2026-08")).toBeVisible();
+    expect(within(providers).getByText("f".repeat(64))).toBeVisible();
+    expect(within(providers).getByText(/^SGD\s+1\.350000$/u)).toBeVisible();
+    const budget = screen.getByRole("region", {name: "Monthly budget"});
+    await waitFor(() => expect(within(budget).getByText("Owner API unavailable")).toBeVisible());
+  });
+
+  it("renders unknown budget amounts without making them zero", () => {
+    render(<App initialManagementViews={{
+      budget: ownerBudgetView({accounting_state: "unavailable", state: "unavailable",
+        spent_micros_sgd: null, reserved_micros_sgd: null, projected_micros_sgd: null}),
+      providers: ownerProviderView(),
+    }} />);
+    fireEvent.click(screen.getByRole("link", {name: "AI & budget"}));
+    const budget = screen.getByRole("region", {name: "Monthly budget"});
+    expect(within(budget).getAllByText("Unknown").length).toBeGreaterThanOrEqual(3);
+    expect(within(budget).queryByText(/SGD\s+0\.00/u)).not.toBeInTheDocument();
+  });
+
+  it("keeps recorded amounts distinct from unknown final liability", () => {
+    render(<App initialManagementViews={{
+      budget: ownerBudgetView({accounting_state: "unknown", state: "hard_stopped",
+        freeze: {state: "present", reason_code: "provider_usage_missing_unknown_overage",
+          recorded_at: "2026-08-27T08:59:00Z"}}),
+      providers: ownerProviderView(),
+    }} />);
+    fireEvent.click(screen.getByRole("link", {name: "AI & budget"}));
+    const budget = screen.getByRole("region", {name: "Monthly budget"});
+    expect(within(budget).getByText(/SGD\s+35\.00/u)).toBeVisible();
+    expect(within(budget).getByText(/Total liability may be higher/u)).toBeVisible();
+    expect(within(budget).getByText("Cloud spending stopped")).toBeVisible();
+  });
+
+  it("keeps a malformed freeze stopped and distinguishes observation from changes", () => {
+    render(<App initialManagementViews={{
+      budget: ownerBudgetView({accounting_state: "unknown", state: "hard_stopped",
+        freeze: {state: "invalid", reason_code: null, recorded_at: null}}),
+      providers: ownerProviderView(),
+    }} />);
+    fireEvent.click(screen.getByRole("link", {name: "AI & budget"}));
+    const budget = screen.getByRole("region", {name: "Monthly budget"});
+    expect(within(budget).getByText("Cloud spending stopped")).toBeVisible();
+    expect(within(budget).getByText("Invalid stop record — spending remains stopped")).toBeVisible();
+    expect(within(budget).getByText("Observed at")).toBeVisible();
+    expect(within(budget).getByText("Last change time is not available.")).toBeVisible();
+    const providers = screen.getByRole("region", {name: "Provider status"});
+    expect(within(providers).getByText(/not live provider-health checks/u)).toBeVisible();
+    expect(within(providers).getByText("Runtime identity observed at")).toBeVisible();
+  });
+
+  it("offers a provider toggle only for configured Qwen and the existing capability", () => {
+    render(<App initialCapabilities={writeCapabilities(["/api/v1/providers/{provider}"])}
+      initialManagementViews={{providers: ownerProviderView()}} />);
+    fireEvent.click(screen.getByRole("link", {name: "AI & budget"}));
+    const openai = screen.getByRole("article", {name: "openai"});
+    expect(within(openai).queryByRole("button", {name: /provider/u})).toBeNull();
+    expect(within(openai).getByText("No configuration toggle")).toBeVisible();
+    const qwen = screen.getByRole("article", {name: "qwen"});
+    expect(within(qwen).getByRole("button", {name: "Enable provider"})).toBeDisabled();
+  });
+
+  it("hides Qwen controls when the owner API is read-only", () => {
+    render(<App initialCapabilities={readOnlyCapabilities()}
+      initialManagementViews={{providers: ownerProviderView(true)}} />);
+    fireEvent.click(screen.getByRole("link", {name: "AI & budget"}));
+    expect(screen.getByRole("article", {name: "qwen"})).toBeVisible();
+    expect(screen.queryByRole("button", {name: /(?:Enable|Disable) provider/u})).toBeNull();
+  });
+
+  it("localizes budget uncertainty, freeze and route evidence in Hindi", () => {
+    render(<App locale="hi" initialManagementViews={{
+      budget: ownerBudgetView({accounting_state: "unknown", state: "hard_stopped",
+        freeze: {state: "present", reason_code: "provider_usage_missing_unknown_overage",
+          recorded_at: "2026-08-27T08:59:00Z"}}),
+      providers: ownerProviderView(),
+    }} />);
+    fireEvent.click(screen.getByRole("link", {name: "एआई और बजट"}));
+    const budget = screen.getByRole("region", {name: "मासिक बजट"});
+    expect(within(budget).getByText("क्लाउड खर्च बंद है")).toBeVisible();
+    expect(within(budget).getByText("कुल देय राशि दर्ज राशि से अधिक हो सकती है।")).toBeVisible();
+    const providers = screen.getByRole("region", {name: "प्रदाता स्थिति"});
+    expect(within(providers).getAllByText("प्रमाण वर्तमान है").length).toBeGreaterThan(3);
+    expect(within(providers).getByText("आवश्यक नहीं")).toBeVisible();
+    expect(within(providers).queryByText(/^(?:current|ready|disabled|not_required|hard_stopped)$/u)).toBeNull();
+  });
+
+  it("keeps the stale budget reference text aligned with the rendered DOM", async () => {
+    const client: AdminClient = {
+      isAuthenticated: () => true,
+      read: vi.fn(async () => ({active_profile_count: 0, consent_health: "ok",
+        generated_at: "2026-08-27T09:00:00Z", pending_operation_count: 0, profile_count: 0,
+      })) as AdminClient["read"],
+    };
+    render(<App adminClient={client}
+      initialCapabilities={writeCapabilities(["/api/v1/budget",
+        "/api/v1/providers/{provider}", "/api/v1/providers/{provider}/review"])}
+      initialManagementViews={{budget: staleBudgetView(), providers: staleProviderListView(),
+        searchStatus: {
+          actual_cost_micro_sgd: 1_000, citation_status: "validated", cloud_state: "ONLINE_ALLOWED",
+          health: "healthy", latest_receipt_id: null,
+          mode: {controlled_available: true, experimental_available: false,
+            experimental_expires_at: null, pass_cap: 1, reason_code: "search_authorized",
+            schema_version: "1.0", source_cap: 8, web_mode: "controlled"},
+          observed_at: "2026-08-27T09:00:00Z", pricing_version: "openai-search-pricing-v1",
+          provider_review_age_seconds: 60, provider_review_version: "openai-search-review-v1",
+          reserved_cost_micro_sgd: 2_000, schema_version: "1.0", search_tool_version: "web-search-v1",
+          valid_until: "2026-08-27T09:00:30Z",
+        },
+      }} />);
+    await screen.findByText("Core evidence loaded");
+    fireEvent.click(screen.getByRole("link", {name: "AI & budget"}));
+    const workspace = screen.getByRole("main").cloneNode(true) as HTMLElement;
+    workspace.querySelector(".search-boundary-card")?.remove();
+    const normalize = (text: string | null) => (text ?? "").replace(/\s+/gu, " ").trim();
+    const expected = (JSON.parse(referenceRouteStates) as Array<{
+      id: string; workspaceText: string; disabledButtons: string[];
+    }>).find((entry) => entry.id === "stale");
+    expect(expected).toBeDefined();
+    expect(normalize(workspace.textContent).slice(0, 900)).toBe(expected?.workspaceText);
+    expect(Array.from(workspace.querySelectorAll("button:disabled"))
+      .map((button) => normalize(button.textContent)).sort((a, b) => a.localeCompare(b, "en")))
+      .toEqual(expected?.disabledButtons);
+  });
+
+  it("preserves prepared budget changes when provider status is unavailable", async () => {
+    let emitStatus: ((event: StatusEventView) => void) | null = null;
+    const mutate = vi.fn().mockResolvedValue({state: "accepted"});
+    const client: AdminClient = {
+      ...unavailableAdminClient(), mutate,
+      subscribeStatusEvents: vi.fn((onEvent) => {emitStatus = onEvent; return () => {}; }),
+    };
+    render(<App adminClient={client} initialCapabilities={writeCapabilities(["/api/v1/budget"])}
+      initialManagementViews={{budget: ownerBudgetView()}} />);
+    fireEvent.click(screen.getByRole("link", {name: "AI & budget"}));
+    expect(screen.getByRole("button", {name: "Save"})).toBeDisabled();
+    await within(screen.getByRole("region", {name: "Provider status"})).findByText("Owner API unavailable");
+    act(() => emitStatus?.({event_id: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588b",
+      kind: "overview_changed", occurred_at: "2026-08-27T09:00:00Z", profile_class: null,
+      profile_id: null, sequence: 1, summary: "Authority fresh"}));
+    fireEvent.change(screen.getByLabelText("Hard limit"), {target: {value: "120"}});
+    fireEvent.click(screen.getByRole("button", {name: "Save"}));
+    await waitFor(() => expect(mutate).toHaveBeenCalledWith({method: "PATCH", path: "/api/v1/budget",
+      payload: {hard_limit_micros_sgd: 120_000_000}}, expect.any(Function)));
+  });
+
   it("wires provider review and enablement through prepared mutations", async () => {
     let emitStatus: ((event: StatusEventView) => void) | null = null;
     const mutate = vi.fn().mockResolvedValue({state: "accepted"});
     const client: AdminClient = {
       isAuthenticated: vi.fn(() => true),
       mutate,
       read: neverRead(),
       subscribeStatusEvents: vi.fn((onEvent) => {
         emitStatus = onEvent;
         return () => {};
       }),
     };
 
     render(
       <App
         adminClient={client}
         initialCapabilities={writeCapabilities([
           "/api/v1/providers/{provider}/review",
           "/api/v1/providers/{provider}",
         ])}
-        initialManagementViews={{
-          budget: {
-            generated_at: "2026-08-27T09:00:00Z",
-            hard_limit_micros_sgd: 100_000_000,
-            month_key: "2026-08",
-            pricing_state: "current",
-            projected_micros_sgd: 48_000_000,
-            provider_review_state: "current",
-            reserved_micros_sgd: 5_000_000,
-            soft_limit_micros_sgd: 100_000_000,
-            spent_micros_sgd: 30_000_000,
-            state: "ok",
-            timezone: "Asia/Singapore",
-            updated_at: "2026-08-27T09:01:00Z",
-          },
-          providers: {
-            providers: [
-              {
-                availability: "enabled",
-                enabled: true,
-                hard_limit: {
-                  currency: "USD",
-                  enforcement_status: "enforcing",
-                  interval: "provider_month",
-                  project_identity_state: "bound",
-                  runtime_admin_key_present: false,
-                  runtime_credential_kind: "project_service_account",
-                  threshold_micros_usd: 20_000_000,
-                },
-                pricing: {
-                  effective_at: "2026-08-27T00:00:00Z",
-                  expires_at: "2026-09-26T00:00:00Z",
-                  fx_source_sha256: null,
-                  fx_version: "sgd-usd-2026-08-27",
-                  price_source_sha256: null,
-                  pricing_version: "qwen-plus-2026-08-27",
-                  state: "current",
-                },
-                provider: "qwen",
-                review: {
-                  accepted: false,
-                  dashboard_sha256: null,
-                  expires_at: "2026-09-26T00:00:00Z",
-                  reviewed_at: "2026-08-27T00:00:00Z",
-                  source_sha256: null,
-                  state: "stale",
-                },
-                routes: [],
-                updated_at: "2026-08-27T09:00:00Z",
-              },
-            ],
-          },
-        }}
+        initialManagementViews={{budget: ownerBudgetView(), providers: ownerProviderView(true)}}
       />,
     );
 
     fireEvent.click(screen.getByRole("link", {name: "AI & budget"}));
     act(() => {
       emitStatus?.({
         event_id: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588b",
         kind: "overview_changed",
         occurred_at: "2026-08-27T09:00:00Z",
         profile_class: null,
         profile_id: null,
         sequence: 1,
         summary: "Authority fresh",
       });
     });
 
-    fireEvent.click(screen.getByRole("button", {name: "Review provider"}));
+    fireEvent.click(within(screen.getByRole("article", {name: "qwen"})).getByRole("button", {name: "Review provider"}));
     await waitFor(() => expect(screen.getByRole("button", {name: "Disable provider"})).toBeEnabled());
     fireEvent.click(screen.getByRole("button", {name: "Disable provider"}));
 
     await waitFor(() => {
       expect(mutate).toHaveBeenCalledWith(
         {
           method: "POST",
           path: "/api/v1/providers/{provider}/review",
           pathParams: {provider: "qwen"},
           payload: {
@@ -2631,21 +2748,23 @@ describe("App", () => {
       "Memory",
       "AI & budget",
       "Reachy & offline",
       "Privacy & access",
       "Backups",
       "Audit",
     ]) {
       fireEvent.click(screen.getByRole("link", {name: routeName}));
       expect(screen.getByRole("heading", {name: routeName})).toBeVisible();
       await waitFor(() => {
-        expect(screen.getByText("Owner API unavailable")).toBeVisible();
+        for (const message of screen.getAllByText("Owner API unavailable")) {
+          expect(message).toBeVisible();
+        }
       });
     }
 
     for (const forbidden of [
       "Adult subject A",
       "Child subject A",
       "memory-proposal-2026-08-27-a",
       "backup-2026-08-27",
       "Private body sentinel",
       "eligible-generation-p1-r0",

## apps/admin/src/provider-budget-cards.tsx

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/admin/src/provider-budget-cards.tsx b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/provider-budget-cards.tsx
index e69de29..66e9636 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/admin/src/provider-budget-cards.tsx
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/provider-budget-cards.tsx
@@ -0,0 +1,172 @@
+import type {ReactNode} from "react";
+
+import type {ManagementViews} from "./api/owner-console-client";
+import {
+  formatSgdMicrosForLocale,
+  formatSgdMicrosExactForLocale,
+  formatTimestampForLocale,
+  type Locale,
+  type MessageKey,
+} from "./i18n";
+
+type Budget = ManagementViews["budget"];
+type Providers = ManagementViews["providers"];
+type Provider = Providers["providers"][number];
+type Route = Provider["routes"][number];
+type Translate = (key: MessageKey) => string;
+type Display = {locale: Locale; t: Translate};
+type EvidenceState = NonNullable<Provider["review"]>["state"] |
+  Route["pricing"]["state"] | Route["activation"]["state"];
+
+const evidenceMessages = {
+  current: "evidence.current",
+  missing: "evidence.missing",
+  stale: "evidence.stale",
+  not_yet_valid: "evidence.not_yet_valid",
+  invalid: "evidence.invalid",
+  unavailable: "evidence.unavailable",
+  drifted: "evidence.drifted",
+  not_covered: "evidence.not_covered",
+  ambiguous: "evidence.ambiguous",
+  not_required: "evidence.not_required",
+} as const satisfies Record<EvidenceState, MessageKey>;
+
+function Field({label, children}: {label: string; children: ReactNode}) {
+  return <div><dt>{label}</dt><dd>{children}</dd></div>;
+}
+
+function observed(value: string | null, {locale, t}: Display): string {
+  return value === null ? t("evidence.unknown") : formatTimestampForLocale(locale, value);
+}
+
+export function BudgetStatusCard({budget, locale, t, children}: Display & {
+  budget: Budget;
+  children?: ReactNode;
+}) {
+  const amount = (value: number | null) => value === null
+    ? t("evidence.unknown") : formatSgdMicrosForLocale(locale, value);
+  return (
+    <article className="management-card">
+      <p className={`state-pill ${budget.state}`}>{t(`budgetState.${budget.state}`)}</p>
+      <dl className="detail-grid">
+        <Field label={t("common.month")}><span>{budget.month_key}</span> ({budget.timezone})</Field>
+        <Field label={t("budget.spent")}>{amount(budget.spent_micros_sgd)}</Field>
+        <Field label={t("budget.reserved")}>{amount(budget.reserved_micros_sgd)}</Field>
+        <Field label={t("budget.committed")}>{amount(budget.projected_micros_sgd)}</Field>
+        <Field label={t("budget.softLimit")}>{amount(budget.soft_limit_micros_sgd)}</Field>
+        <Field label={t("budget.hardLimit")}>{amount(budget.hard_limit_micros_sgd)}</Field>
+        <Field label={t("budget.accounting")}>{t(`accounting.${budget.accounting_state}`)}</Field>
+        <Field label={t("common.review")}>{t(evidenceMessages[budget.provider_review_state])}</Field>
+        <Field label={t("common.pricing")}>{t(evidenceMessages[budget.pricing_state])}</Field>
+        <Field label={t("budget.freeze")}>{t(`freeze.${budget.freeze.state}`)}</Field>
+        {budget.freeze.reason_code !== null && (
+          <Field label={t("budget.freezeReason")}>{t(`freezeReason.${budget.freeze.reason_code}`)}</Field>
+        )}
+        {budget.freeze.recorded_at !== null && (
+          <Field label={t("budget.freezeTime")}>{observed(budget.freeze.recorded_at, {locale, t})}</Field>
+        )}
+        <Field label={t("evidence.observed")}>{observed(budget.generated_at, {locale, t})}</Field>
+      </dl>
+      <p>{t("evidence.lastChangeUnknown")}</p>
+      <p>{t("budget.recordedOnly")}</p>
+      {budget.accounting_state === "unknown" && <p role="note">{t("budget.unknownLiability")}</p>}
+      {children}
+    </article>
+  );
+}
+
+function PriceEvidence({pricing, locale, t}: Display & {pricing: Route["pricing"]}) {
+  return (
+    <dl className="detail-grid">
+      <Field label={t("common.pricing")}>{t(evidenceMessages[pricing.state])}</Field>
+      <Field label={t("search.pricingVersion")}>{pricing.pricing_version ?? t("evidence.unknown")}</Field>
+      <Field label={t("evidence.effective")}>{observed(pricing.effective_at, {locale, t})}</Field>
+      <Field label={t("common.expires")}>{observed(pricing.expires_at, {locale, t})}</Field>
+      <Field label={t("evidence.sourceHash")}><code>{pricing.source_sha256 ?? t("evidence.unknown")}</code></Field>
+    </dl>
+  );
+}
+
+function ProviderEvidence({provider, locale, t, actions}: Display & {
+  provider: Provider;
+  actions: ReactNode;
+}) {
+  const review = provider.review;
+  return (
+    <article aria-label={provider.provider} className="management-card">
+      <div className="card-head">
+        <h4>{provider.provider}</h4>
+        <span className={`state-pill ${provider.availability}`}>{t(`providerState.${provider.availability}`)}</span>
+      </div>
+      <dl className="detail-grid">
+        <Field label={t("providers.configuration")}>
+          {provider.configuration_enabled === null ? t("providers.noToggle")
+            : t(provider.configuration_enabled ? "common.yes" : "common.no")}
+        </Field>
+        <Field label={t("common.review")}>{review === null ? t("common.notApplicable") : t(evidenceMessages[review.state])}</Field>
+        {review !== null && <>
+          <Field label={t("evidence.reviewed")}>{observed(review.reviewed_at, {locale, t})}</Field>
+          <Field label={t("common.expires")}>{observed(review.expires_at, {locale, t})}</Field>
+          <Field label={t("evidence.sourceHash")}><code>{review.source_sha256 ?? t("evidence.unknown")}</code></Field>
+          <Field label={t("providers.dashboardHash")}><code>{review.dashboard_sha256 ?? t("evidence.unknown")}</code></Field>
+          <Field label={t("providers.reviewLimit")}>
+            {review.hard_limit_micros_usd === null ? t("evidence.unknown") : new Intl.NumberFormat(
+              locale === "hi" ? "hi-IN" : "en-SG", {maximumFractionDigits: 6},
+            ).format(review.hard_limit_micros_usd / 1_000_000)}
+          </Field>
+        </>}
+      </dl>
+      <p>{t("evidence.lastChangeUnknown")}</p>
+      {provider.routes.length === 0 && <p>{t("providers.noRoutes")}</p>}
+      {provider.routes.map((route) => (
+        <section aria-label={route.model} key={route.purpose}>
+          <h5>{route.model}</h5>
+          <p>{t(route.purpose === "cloud_stt" ? "consents.purpose.cloudSpeechRecognition"
+            : route.purpose === "cloud_tts" ? "consents.purpose.cloudSpeechOutput"
+              : "consents.purpose.cloudReasoning")}</p>
+          <p className={`state-pill ${route.availability}`}>{t(`providerState.${route.availability}`)}</p>
+          <dl className="detail-grid">
+            <Field label={t("common.review")}>{t(evidenceMessages[route.review_state])}</Field>
+            <Field label={t("providers.activation")}>{t(evidenceMessages[route.activation.state])}</Field>
+            {route.activation.state === "current" && <>
+              <Field label={t("evidence.issued")}>{observed(route.activation.issued_at, {locale, t})}</Field>
+              <Field label={t("common.expires")}>{observed(route.activation.expires_at, {locale, t})}</Field>
+            </>}
+          </dl>
+          <PriceEvidence pricing={route.pricing} locale={locale} t={t} />
+        </section>
+      ))}
+      {actions}
+    </article>
+  );
+}
+
+export function ProviderStatusCards({providers, locale, t, renderActions}: Display & {
+  providers: Providers;
+  renderActions: (provider: Provider) => ReactNode;
+}) {
+  const fx = providers.fx;
+  return (
+    <div className="management-stack">
+      <p>{t("providers.disclaimer")}</p>
+      <dl className="detail-grid">
+        <Field label={t("evidence.observed")}>{observed(providers.generated_at, {locale, t})}</Field>
+        <Field label={t("providers.identityObserved")}>{observed(providers.runtime_identity_observed_at, {locale, t})}</Field>
+      </dl>
+      <article aria-label={t("providers.fx")} className="management-card">
+        <h4>{t("providers.fx")}</h4>
+        <dl className="detail-grid">
+          <Field label={t("common.state")}>{t(evidenceMessages[fx.state])}</Field>
+          <Field label={t("providers.fxVersion")}>{fx.fx_version ?? t("evidence.unknown")}</Field>
+          <Field label={t("providers.fxRate")}>{fx.micros_sgd_per_usd === null ? t("evidence.unknown")
+            : formatSgdMicrosExactForLocale(locale, fx.micros_sgd_per_usd)}</Field>
+          <Field label={t("evidence.effective")}>{observed(fx.effective_at, {locale, t})}</Field>
+          <Field label={t("common.expires")}>{observed(fx.expires_at, {locale, t})}</Field>
+          <Field label={t("evidence.sourceHash")}><code>{fx.source_sha256 ?? t("evidence.unknown")}</code></Field>
+        </dl>
+      </article>
+      {providers.providers.map((provider) => <ProviderEvidence key={provider.provider}
+        provider={provider} locale={locale} t={t} actions={renderActions(provider)} />)}
+    </div>
+  );
+}

## apps/admin/src/i18n.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/admin/src/i18n.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/i18n.ts
index c8b6579..da60893 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/admin/src/i18n.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/i18n.ts
@@ -46,20 +46,85 @@ const englishMessages = {
   "backups.kicker": "Lifecycle",
   "backups.next": "Next",
   "backups.pageLoadFailed":
     "Could not load this backup page. The current page is still shown.",
   "backups.pagination": "Backup pages",
   "backups.retry": "Retry",
   "backups.typeLabel": "Type {label}",
   "brand.beta": "Local beta",
   "brand.mark": "T",
   "brand.ownerConsole": "Tuntun owner console",
+  "budget.heading": "Monthly budget",
+  "budget.spent": "Recorded settled charges",
+  "budget.reserved": "Outstanding reservations",
+  "budget.committed": "Recorded total commitments",
+  "budget.softLimit": "Soft limit",
+  "budget.hardLimit": "Hard limit (SGD)",
+  "budget.accounting": "Accounting status",
+  "budget.recordedOnly": "Recorded commitments are not a final provider invoice.",
+  "budget.unknownLiability": "Total liability may be higher than the recorded amounts.",
+  "budgetState.ok": "Within recorded limits",
+  "budgetState.soft_warning": "Soft limit exceeded",
+  "budgetState.hard_stopped": "Cloud spending stopped",
+  "budgetState.unavailable": "Spending readiness unavailable",
+  "accounting.recorded": "Recorded amounts available",
+  "accounting.unknown": "Total liability is unknown",
+  "accounting.unavailable": "Recorded amounts unavailable",
+  "budget.freeze": "Spending stop record",
+  "budget.freezeReason": "Recorded stop reason",
+  "budget.freezeTime": "Stop recorded at",
+  "freeze.none": "No stop record",
+  "freeze.present": "Stop record present",
+  "freeze.invalid": "Invalid stop record — spending remains stopped",
+  "freeze.unavailable": "Stop record unavailable",
+  "freezeReason.provider_usage_partial_unknown_overage": "Provider usage is partial; overage is unknown",
+  "freezeReason.provider_usage_missing_unknown_overage": "Provider usage is missing; overage is unknown",
+  "freezeReason.provider_usage_out_of_range_unknown_overage": "Provider usage is outside valid bounds; overage is unknown",
+  "freezeReason.budget_total_missing_unknown_overage": "Budget total is missing; overage is unknown",
+  "freezeReason.budget_total_invalid_unknown_overage": "Budget total is invalid; overage is unknown",
+  "freezeReason.hard_cap_actual_exceeded": "Recorded actual charges exceeded the recorded hard limit",
+  "freezeReason.estimate_overrun": "Actual charges exceeded the estimate",
+  "freezeReason.privacy_shield": "Privacy Shield stopped spending",
+  "freezeReason.deployment_lifecycle": "Deployment lifecycle stopped spending",
+  "providers.heading": "Provider status",
+  "providers.disclaimer": "These are stored administrative evidence observations, not live provider-health checks or permission to make a request.",
+  "providers.configuration": "Configuration enabled",
+  "providers.noToggle": "No configuration toggle",
+  "providers.noRoutes": "No conversation routes configured",
+  "providers.identityObserved": "Runtime identity observed at",
+  "providers.activation": "Speech activation evidence",
+  "providers.fx": "Currency conversion evidence",
+  "providers.fxVersion": "FX version",
+  "providers.fxRate": "SGD per USD",
+  "providers.dashboardHash": "Dashboard evidence hash",
+  "providers.reviewLimit": "Reviewed hard limit (USD)",
+  "providerState.ready": "Stored evidence ready",
+  "providerState.blocked": "Evidence requirements not met",
+  "providerState.disabled": "Disabled by configuration",
+  "providerState.unavailable": "Readiness unavailable",
+  "evidence.current": "Evidence current",
+  "evidence.missing": "Evidence missing",
+  "evidence.stale": "Evidence expired",
+  "evidence.not_yet_valid": "Evidence not yet valid",
+  "evidence.invalid": "Evidence invalid",
+  "evidence.unavailable": "Evidence could not be verified",
+  "evidence.drifted": "Runtime identity has changed",
+  "evidence.not_covered": "Route not covered by review",
+  "evidence.ambiguous": "Pricing evidence is ambiguous",
+  "evidence.not_required": "Not required",
+  "evidence.observed": "Observed at",
+  "evidence.lastChangeUnknown": "Last change time is not available.",
+  "evidence.unknown": "Unknown",
+  "evidence.effective": "Effective at",
+  "evidence.issued": "Issued at",
+  "evidence.reviewed": "Reviewed at",
+  "evidence.sourceHash": "Source evidence hash",
   "common.available": "available",
   "common.catalog": "Catalog",
   "common.chunks": "Chunks",
   "common.consent": "Consent",
   "common.created": "Created",
   "common.doesNotExpire": "Does not expire",
   "common.enabled": "Enabled",
   "common.expires": "Expires",
   "common.hash": "Hash",
   "common.loadingOwnerApi": "Loading owner API",
@@ -391,20 +456,85 @@ const englishMessages = {
   "system.localHost": "Local service host",
   "system.notEvidence": "Expected deployment shape - not runtime evidence.",
   "system.routerBoundary": "Router boundary",
   "system.runtimeEvidence": "Values below are confirmed by Core.",
   "system.storage": "Storage",
 } as const;
 
 export type MessageKey = keyof typeof englishMessages;
 
 const hindiMessages: Record<MessageKey, string> = {
+  "budget.heading": "मासिक बजट",
+  "budget.spent": "दर्ज निपटाए गए शुल्क",
+  "budget.reserved": "बाकी आरक्षित राशि",
+  "budget.committed": "दर्ज कुल प्रतिबद्ध राशि",
+  "budget.softLimit": "चेतावनी सीमा",
+  "budget.hardLimit": "अधिकतम सीमा (SGD)",
+  "budget.accounting": "लेखा स्थिति",
+  "budget.recordedOnly": "दर्ज प्रतिबद्ध राशि प्रदाता का अंतिम बिल नहीं है।",
+  "budget.unknownLiability": "कुल देय राशि दर्ज राशि से अधिक हो सकती है।",
+  "budgetState.ok": "दर्ज सीमाओं के भीतर",
+  "budgetState.soft_warning": "चेतावनी सीमा पार हो गई है",
+  "budgetState.hard_stopped": "क्लाउड खर्च बंद है",
+  "budgetState.unavailable": "खर्च की तैयारी की स्थिति उपलब्ध नहीं है",
+  "accounting.recorded": "दर्ज राशि उपलब्ध है",
+  "accounting.unknown": "कुल देय राशि अज्ञात है",
+  "accounting.unavailable": "दर्ज राशि उपलब्ध नहीं है",
+  "budget.freeze": "खर्च रोकने का अभिलेख",
+  "budget.freezeReason": "दर्ज रोक का कारण",
+  "budget.freezeTime": "रोक दर्ज होने का समय",
+  "freeze.none": "रोक का कोई अभिलेख नहीं",
+  "freeze.present": "रोक का अभिलेख मौजूद है",
+  "freeze.invalid": "रोक का अभिलेख अमान्य है — खर्च बंद रहेगा",
+  "freeze.unavailable": "रोक का अभिलेख उपलब्ध नहीं है",
+  "freezeReason.provider_usage_partial_unknown_overage": "प्रदाता उपयोग अधूरा है; अतिरिक्त खर्च अज्ञात है",
+  "freezeReason.provider_usage_missing_unknown_overage": "प्रदाता उपयोग उपलब्ध नहीं है; अतिरिक्त खर्च अज्ञात है",
+  "freezeReason.provider_usage_out_of_range_unknown_overage": "प्रदाता उपयोग मान्य सीमा से बाहर है; अतिरिक्त खर्च अज्ञात है",
+  "freezeReason.budget_total_missing_unknown_overage": "बजट का कुल योग उपलब्ध नहीं है; अतिरिक्त खर्च अज्ञात है",
+  "freezeReason.budget_total_invalid_unknown_overage": "बजट का कुल योग अमान्य है; अतिरिक्त खर्च अज्ञात है",
+  "freezeReason.hard_cap_actual_exceeded": "दर्ज वास्तविक शुल्क ने दर्ज अधिकतम सीमा पार कर दी",
+  "freezeReason.estimate_overrun": "वास्तविक शुल्क अनुमान से अधिक है",
+  "freezeReason.privacy_shield": "Privacy Shield ने खर्च रोका",
+  "freezeReason.deployment_lifecycle": "परिनियोजन जीवनचक्र ने खर्च रोका",
+  "providers.heading": "प्रदाता स्थिति",
+  "providers.disclaimer": "ये संग्रहीत प्रशासनिक प्रमाण के अवलोकन हैं, प्रदाता की वर्तमान सेवा-जाँच या अनुरोध करने की अनुमति नहीं।",
+  "providers.configuration": "विन्यास में चालू",
+  "providers.noToggle": "विन्यास चालू या बंद करने का नियंत्रण नहीं",
+  "providers.noRoutes": "बातचीत का कोई मार्ग विन्यस्त नहीं है",
+  "providers.identityObserved": "रनटाइम पहचान के अवलोकन का समय",
+  "providers.activation": "वाणी सक्रियण प्रमाण",
+  "providers.fx": "मुद्रा रूपांतरण प्रमाण",
+  "providers.fxVersion": "विनिमय दर संस्करण",
+  "providers.fxRate": "प्रति USD की SGD राशि",
+  "providers.dashboardHash": "प्रदाता डैशबोर्ड प्रमाण हैश",
+  "providers.reviewLimit": "समीक्षित अधिकतम सीमा (USD)",
+  "providerState.ready": "संग्रहीत प्रमाण तैयार है",
+  "providerState.blocked": "प्रमाण की आवश्यकताएँ पूरी नहीं हैं",
+  "providerState.disabled": "विन्यास द्वारा बंद",
+  "providerState.unavailable": "तैयारी की स्थिति उपलब्ध नहीं है",
+  "evidence.current": "प्रमाण वर्तमान है",
+  "evidence.missing": "प्रमाण उपलब्ध नहीं है",
+  "evidence.stale": "प्रमाण की अवधि समाप्त हो गई है",
+  "evidence.not_yet_valid": "प्रमाण अभी मान्य नहीं है",
+  "evidence.invalid": "प्रमाण अमान्य है",
+  "evidence.unavailable": "प्रमाण सत्यापित नहीं किया जा सका",
+  "evidence.drifted": "रनटाइम पहचान बदल गई है",
+  "evidence.not_covered": "मार्ग समीक्षा में शामिल नहीं है",
+  "evidence.ambiguous": "मूल्य प्रमाण अस्पष्ट है",
+  "evidence.not_required": "आवश्यक नहीं",
+  "evidence.observed": "अवलोकन का समय",
+  "evidence.lastChangeUnknown": "अंतिम बदलाव का समय उपलब्ध नहीं है।",
+  "evidence.unknown": "अज्ञात",
+  "evidence.effective": "प्रभावी होने का समय",
+  "evidence.issued": "जारी होने का समय",
+  "evidence.reviewed": "समीक्षा का समय",
+  "evidence.sourceHash": "स्रोत प्रमाण हैश",
   "action.approve": "अनुमोदित करें",
   "action.approveRequest": "अनुमोदन अनुरोध",
   "action.cancel": "रद्द करें",
   "action.close": "बंद करें",
   "action.createBackup": "बैकअप बनाएं",
   "action.deactivateShield": "शील्ड निष्क्रिय करें",
   "action.delete": "मिटाएं",
   "action.disableProvider": "प्रदाता बंद करें",
   "action.enableProvider": "प्रदाता चालू करें",
   "action.enableLanHttps": "LAN HTTPS चालू करें",

## apps/admin/src/i18n.test.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/admin/src/i18n.test.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/i18n.test.ts
index d0b6e17..fb7e88f 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/admin/src/i18n.test.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/i18n.test.ts
@@ -170,20 +170,40 @@ describe("admin i18n catalog", () => {
       }
     }
     expect(messages.en["consents.unavailable"]).not.toBe(
       messages.en["consents.state.missing"],
     );
     expect(messages.hi["consents.unavailable"]).not.toBe(
       messages.hi["consents.state.missing"],
     );
   });
 
+  it("localizes every budget and provider evidence state and stop reason", () => {
+    const keys = [
+      ...["current", "missing", "stale", "not_yet_valid", "invalid", "unavailable",
+        "drifted", "not_covered", "ambiguous", "not_required"].map((state) => `evidence.${state}`),
+      ...["ready", "blocked", "disabled", "unavailable"].map((state) => `providerState.${state}`),
+      ...["ok", "soft_warning", "hard_stopped", "unavailable"].map((state) => `budgetState.${state}`),
+      ...["recorded", "unknown", "unavailable"].map((state) => `accounting.${state}`),
+      ...["none", "present", "invalid", "unavailable"].map((state) => `freeze.${state}`),
+      ...["provider_usage_partial_unknown_overage", "provider_usage_missing_unknown_overage",
+        "provider_usage_out_of_range_unknown_overage", "budget_total_missing_unknown_overage",
+        "budget_total_invalid_unknown_overage", "hard_cap_actual_exceeded", "estimate_overrun",
+        "privacy_shield", "deployment_lifecycle"].map((reason) => `freezeReason.${reason}`),
+    ];
+    for (const key of keys) {
+      expect(Reflect.get(messages.en, key), key).toBeTruthy();
+      expect(Reflect.get(messages.hi, key), key).toMatch(/[\u0900-\u097f]/u);
+      expect(Reflect.get(messages.hi, key), key).not.toBe(Reflect.get(messages.en, key));
+    }
+  });
+
   it("uses Intl for locale-aware timestamps and Singapore-dollar values", () => {
     expect(formatTimestampForLocale("en", "2026-08-27T09:00:00Z")).toContain(
       "Aug",
     );
     expect(formatTimestampForLocale("hi", "2026-08-27T09:00:00Z")).toContain(
       "2026",
     );
     expect(formatSgdMicrosForLocale("en", 150_000_000)).toBe("SGD 150.00");
     expect(formatSgdMicrosForLocale("hi", 150_000_000)).toContain("150.00");
     expect(formatSgdMicrosExactForLocale("en", 2_000)).toBe("SGD 0.002000");

## tests/unit/admin/provider-budget-fixtures.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/unit/admin/provider-budget-fixtures.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/admin/provider-budget-fixtures.ts
index e69de29..e619d5a 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/unit/admin/provider-budget-fixtures.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/admin/provider-budget-fixtures.ts
@@ -0,0 +1,114 @@
+import type {ManagementViews} from "../../../apps/admin/src/api/owner-console-client";
+
+export function staleBudgetView(): ManagementViews["budget"] {
+  return ownerBudgetView({
+    spent_micros_sgd: 80_000_000, reserved_micros_sgd: 5_000_000,
+    projected_micros_sgd: 85_000_000, pricing_state: "stale",
+    provider_review_state: "stale", state: "unavailable",
+  });
+}
+
+export function staleProviderListView(): ManagementViews["providers"] {
+  const data = ownerProviderView();
+  const expired = "2026-08-27T08:00:00Z";
+  data.providers = data.providers.map((provider) => provider.provider === "qwen" ? provider : {
+    ...provider, availability: "blocked",
+    review: provider.review === null ? null : {...provider.review, state: "stale", expires_at: expired},
+    routes: provider.routes.map((route) => ({
+      ...route, availability: "blocked", review_state: "stale",
+      pricing: {...route.pricing, state: "stale", expires_at: expired},
+      activation: route.purpose === "cloud_reasoning" ? route.activation
+        : {state: "missing", issued_at: null, expires_at: null},
+    })),
+  });
+  return data;
+}
+
+export function ownerBudgetView(
+  overrides: Partial<ManagementViews["budget"]> = {},
+): ManagementViews["budget"] {
+  return {
+    generated_at: "2026-08-27T09:00:00Z",
+    month_key: "2026-08",
+    timezone: "Asia/Singapore",
+    soft_limit_micros_sgd: 100_000_000,
+    hard_limit_micros_sgd: 150_000_000,
+    spent_micros_sgd: 30_000_000,
+    reserved_micros_sgd: 5_000_000,
+    projected_micros_sgd: 35_000_000,
+    accounting_state: "recorded",
+    freeze: {state: "none", reason_code: null, recorded_at: null},
+    state: "ok",
+    provider_review_state: "current",
+    pricing_state: "current",
+    updated_at: null,
+    ...overrides,
+  };
+}
+
+export function ownerProviderView(qwenEnabled = false): ManagementViews["providers"] {
+  const routes = [
+    ["cloud_stt", "stt", "gpt-transcribe"],
+    ["cloud_reasoning", "llm", "gpt-5.6-sol"],
+    ["cloud_tts", "tts", "tts-1"],
+  ] as const;
+  return {
+    generated_at: "2026-08-27T09:00:00Z",
+    runtime_identity_observed_at: "2026-08-27T09:00:00Z",
+    fx: {
+      state: "current",
+      fx_version: "fx-2026-08",
+      effective_at: "2026-08-27T00:00:00Z",
+      expires_at: "2026-09-26T00:00:00Z",
+      source_sha256: "f".repeat(64),
+      micros_sgd_per_usd: 1_350_000,
+    },
+    providers: [
+      {
+        provider: "openai",
+        configuration_enabled: null,
+        toggle_supported: false,
+        availability: "ready",
+        review: {
+          state: "current",
+          reviewed_at: "2026-08-27T00:00:00Z",
+          expires_at: "2026-09-26T00:00:00Z",
+          source_sha256: "d".repeat(64),
+          dashboard_sha256: "e".repeat(64),
+          hard_limit_micros_usd: 100_000_000,
+        },
+        routes: routes.map(([purpose, category, model], index) => ({
+          purpose,
+          category,
+          model,
+          availability: "ready" as const,
+          review_state: "current" as const,
+          pricing: {
+            state: "current" as const,
+            pricing_version: `route-price-${index + 1}`,
+            effective_at: "2026-08-27T00:00:00Z",
+            expires_at: "2026-09-26T00:00:00Z",
+            source_sha256: String(index + 1).repeat(64),
+          },
+          activation: purpose === "cloud_reasoning"
+            ? {state: "not_required" as const, issued_at: null, expires_at: null}
+            : {
+                state: "current" as const,
+                issued_at: "2026-08-27T08:59:00Z",
+                expires_at: "2026-08-27T09:04:00Z",
+              },
+        })),
+        updated_at: null,
+      },
+      {
+        provider: "qwen",
+        configuration_enabled: qwenEnabled,
+        toggle_supported: true,
+        availability: qwenEnabled ? "unavailable" : "disabled",
+        review: null,
+        routes: [],
+        updated_at: null,
+      },
+    ],
+  };
+}

## tests/e2e/providers-budget.spec.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/e2e/providers-budget.spec.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/e2e/providers-budget.spec.ts
index ed3613a..98cb135 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/e2e/providers-budget.spec.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/e2e/providers-budget.spec.ts
@@ -1,83 +1,22 @@
 import {expect, test} from "@playwright/test";
 
-import type {ManagementViews} from "../../apps/admin/src/app";
+import {ownerBudgetView, ownerProviderView} from "../unit/admin/provider-budget-fixtures";
 import {
   freshDpopNonceHeaders,
   loginWithMockPasskey,
   mockAdminGet,
 } from "./admin-api-fixtures";
 
-type BudgetView = ManagementViews["budget"];
-type ProviderListView = ManagementViews["providers"];
-
 test("hard-cap and Qwen changes require bound passkey", async ({page}) => {
-  await mockAdminGet(page, "/api/v1/budget", {
-    generated_at: "2026-08-27T09:00:00Z",
-    hard_limit_micros_sgd: 100_000_000,
-    month_key: "2026-08",
-    pricing_state: "current",
-    projected_micros_sgd: 48_000_000,
-    provider_review_state: "current",
-    reserved_micros_sgd: 5_000_000,
-    soft_limit_micros_sgd: 100_000_000,
-    spent_micros_sgd: 30_000_000,
-    state: "ok",
-    timezone: "Asia/Singapore",
-    updated_at: "2026-08-27T09:01:00Z",
-  } satisfies BudgetView);
-  await mockAdminGet(page, "/api/v1/providers", {
-    providers: [
-      {
-        availability: "enabled",
-        enabled: true,
-        hard_limit: {
-          currency: "USD",
-          enforcement_status: "enforcing",
-          interval: "provider_month",
-          project_identity_state: "bound",
-          runtime_admin_key_present: false,
-          runtime_credential_kind: "project_service_account",
-          threshold_micros_usd: 20_000_000,
-        },
-        pricing: {
-          effective_at: "2026-08-27T00:00:00Z",
-          expires_at: "2026-09-26T00:00:00Z",
-          fx_source_sha256: null,
-          fx_version: "sgd-usd-2026-08-27",
-          price_source_sha256: null,
-          pricing_version: "qwen-plus-2026-08-27",
-          state: "current",
-        },
-        provider: "qwen",
-        review: {
-          accepted: true,
-          dashboard_sha256: null,
-          expires_at: "2026-09-26T00:00:00Z",
-          reviewed_at: "2026-08-27T00:00:00Z",
-          source_sha256: null,
-          state: "current",
-        },
-        routes: [
-          {
-            availability: "enabled",
-            category: "llm",
-            configured_model: "qwen-plus",
-            pricing_state: "current",
-            purpose: "cloud_reasoning",
-            review_state: "current",
-          },
-        ],
-        updated_at: "2026-08-27T09:00:00Z",
-      },
-    ],
-  } satisfies ProviderListView);
+  await mockAdminGet(page, "/api/v1/budget", ownerBudgetView({hard_limit_micros_sgd: 100_000_000}));
+  await mockAdminGet(page, "/api/v1/providers", ownerProviderView(true));
   await page.route("**/api/v1/budget", async (route) => {
     if (route.request().method() !== "PATCH") {
       await route.fallback();
       return;
     }
     const idempotencyKey = route.request().headers()["idempotency-key"] ?? "";
     await route.fulfill({
       body: JSON.stringify({
         code: "step_up_required",
         display_text: "Change AI hard limit to S$150.00",

## tests/e2e/admin-a11y-localization.spec.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/e2e/admin-a11y-localization.spec.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/e2e/admin-a11y-localization.spec.ts
index 7c198d7..c50b3b5 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/e2e/admin-a11y-localization.spec.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/e2e/admin-a11y-localization.spec.ts
@@ -1,14 +1,15 @@
 import AxeBuilder from "@axe-core/playwright";
 import {expect, test, type Page} from "@playwright/test";
 
 import type {ManagementViews} from "../../apps/admin/src/app";
+import {staleBudgetView, staleProviderListView} from "../unit/admin/provider-budget-fixtures";
 import type {OwnerSearchView} from "../../apps/admin/src/api/owner-console-client";
 import {
   completePrivacyEffects,
   defaultOwnerCapabilities,
   installMockPasskeyLogin,
   mockAdminGet,
   mockAdminGetFailure,
 } from "./admin-api-fixtures";
 
 const labels = {
@@ -273,21 +274,21 @@ test("captures reference route states without private data", async ({page}) => {
 
   await page.goto("/#/backups");
   await expect(page.getByText("No backups returned by Core.")).toBeVisible();
   referenceStates.push(await captureReferenceState(page, "empty"));
 
   await page.goto("/#/people-identity");
   await expect(page.getByText("Owner API unavailable")).toBeVisible();
   referenceStates.push(await captureReferenceState(page, "error"));
 
   await page.goto("/#/ai-budget");
-  await expect(page.getByText("stale").first()).toBeVisible();
+  await expect(page.getByText("Evidence expired").first()).toBeVisible();
   referenceStates.push(await captureReferenceState(page, "stale"));
 
   await page.goto("/#/privacy-access");
   await expect(page.getByText("Shared display projection")).toBeVisible();
   await expect(page.getByText("unverified")).toBeVisible();
   referenceStates.push(await captureReferenceState(page, "degraded"));
 
   await page.goto("/#/privacy");
   await expect(
     page.getByRole("heading", {exact: true, name: "Privacy Shield active"}),
@@ -314,76 +315,20 @@ type ReferenceState = {
   disabledButtons: string[];
   hash: string;
   id: string;
   mainHeading: string;
   routeLinkText: string;
   searchBoundaryText?: string;
   searchResultText: string;
   workspaceText: string;
 };
 
-function staleBudgetView(): ManagementViews["budget"] {
-  return {
-    generated_at: "2026-08-27T09:00:00Z",
-    hard_limit_micros_sgd: 100_000_000,
-    month_key: "2026-08",
-    pricing_state: "stale",
-    projected_micros_sgd: 89_000_000,
-    provider_review_state: "stale",
-    reserved_micros_sgd: 5_000_000,
-    soft_limit_micros_sgd: 100_000_000,
-    spent_micros_sgd: 80_000_000,
-    state: "soft_warning",
-    timezone: "Asia/Singapore",
-    updated_at: "2026-08-27T09:01:00Z",
-  };
-}
-
-function staleProviderListView(): ManagementViews["providers"] {
-  return {
-    providers: [
-      {
-        availability: "review_required",
-        enabled: false,
-        hard_limit: {
-          currency: "USD",
-          enforcement_status: "enforcing",
-          interval: "provider_month",
-          project_identity_state: "bound",
-          runtime_admin_key_present: false,
-          runtime_credential_kind: "project_service_account",
-          threshold_micros_usd: 20_000_000,
-        },
-        pricing: {
-          effective_at: "2026-08-27T00:00:00Z",
-          expires_at: "2026-09-26T00:00:00Z",
-          fx_source_sha256: null,
-          fx_version: "sgd-usd-2026-08-27",
-          price_source_sha256: null,
-          pricing_version: "qwen-plus-2026-08-27",
-          state: "stale",
-        },
-        provider: "qwen",
-        review: {
-          accepted: false,
-          dashboard_sha256: null,
-          expires_at: "2026-09-26T00:00:00Z",
-          reviewed_at: "2026-08-27T00:00:00Z",
-          source_sha256: null,
-          state: "stale",
-        },
-        routes: [],
-        updated_at: "2026-08-27T09:00:00Z",
-      },
-    ],
-  };
-}
 
 function degradedPrivacyView(): ManagementViews["privacy"] {
   return {
     edge_acknowledged: true,
     local_authority_closed: true,
     missing_acknowledgements: ["outputs"],
     privacy_effects: completePrivacyEffects({
       shared_display_projection: {
         acknowledged_at: null,
         controller: "outputs",

## tests/e2e/admin-a11y-localization.spec.ts-snapshots/reference-owner-route-states-chromium-darwin.txt

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/e2e/admin-a11y-localization.spec.ts-snapshots/reference-owner-route-states-chromium-darwin.txt b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/e2e/admin-a11y-localization.spec.ts-snapshots/reference-owner-route-states-chromium-darwin.txt
index e547b7a..73f0433 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/e2e/admin-a11y-localization.spec.ts-snapshots/reference-owner-route-states-chromium-darwin.txt
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/e2e/admin-a11y-localization.spec.ts-snapshots/reference-owner-route-states-chromium-darwin.txt
@@ -28,28 +28,29 @@
     "mainHeading": "People & identity",
     "routeLinkText": "People & identity",
     "searchResultText": "",
     "workspaceText": "EnvironmentLocal betaRoutePeople & identitySessionactiveRoute originlocalhostAttention0ShieldPrivacy Shield not confirmedFeature manifest and freshnessSearch owner consoleHelp: Identity enrollment never opens a browser camera stream.Core evidence loadedMicrophoneNot verifiedSeenNo evidenceValidNot applicableNo microphone evidence loadedReachyNot verifiedSeenNo evidenceValidNot applicableNo robot evidence loadedCloudNot verifiedSeenNo evidenceValidNot applicableNo route evidence loadedPrivacy modeNot verifiedSeenNo evidenceValidNot applicableNo privacy receipt loadedTimerNot verifiedSeenNo evidenceValidNot applicableNo action evidence loadedSystem healthNot verifiedSeenNo evidenceValidNot applicableNo runtime evidence loadedIdentityPeople & identityOwner passkey plus physical Reachy presenceStart face enrollmentEnrollment disabled until owner authority is fresh.Owner API unavailable"
   },
   {
     "id": "stale",
     "disabledButtons": [
       "Enable provider",
       "Review provider",
+      "Review provider",
       "Save"
     ],
     "hash": "#/ai-budget",
     "mainHeading": "AI & budget",
     "routeLinkText": "AI & budget",
     "searchBoundaryText": "Web boundaryControlled searchHealthyCloud routeOnline allowedWeb modeControlled search8 sources / 1 passProvider reviewopenai-search-review-v1Review age60 secondsPricing versionopenai-search-pricing-v1Search toolweb-search-v1Reserved costSGD 0.002000Actual costSGD 0.001000CitationsValidatedReasonsearch_authorizedSeen27 Aug 2026, 9:00 amValid27 Aug 2026, 9:00 amQueries and page content stay ephemeral. store=false is not Zero Data Retention.Experimental research is not included in this build.",
     "searchResultText": "",
-    "workspaceText": "EnvironmentLocal betaRouteAI & budgetSessionactiveRoute originlocalhostAttention0ShieldPrivacy Shield not confirmedFeature manifest and freshnessSearch owner consoleHelp: AI budgets show only Core-priced provider posture.Core evidence loadedMicrophoneNot verifiedSeenNo evidenceValidNot applicableNo microphone evidence loadedReachyNot verifiedSeenNo evidenceValidNot applicableNo robot evidence loadedCloudNot verifiedSeenNo evidenceValidNot applicableNo route evidence loadedPrivacy modeNot verifiedSeenNo evidenceValidNot applicableNo privacy receipt loadedTimerNot verifiedSeenNo evidenceValidNot applicableNo action evidence loadedSystem healthNot verifiedSeenNo evidenceValidNot applicableNo runtime evidence loadedPricingAI & budgetHard limitSaveMonth2026-08SpentSGD 80.00ProjectedSGD 89.00Pricingstalereview_requiredqwenstaleEnablednoPricingstaleRoutes0Review providerEnable provider"
+    "workspaceText": "EnvironmentLocal betaRouteAI & budgetSessionactiveRoute originlocalhostAttention0ShieldPrivacy Shield not confirmedFeature manifest and freshnessSearch owner consoleHelp: AI budgets show only Core-priced provider posture.Core evidence loadedMicrophoneNot verifiedSeenNo evidenceValidNot applicableNo microphone evidence loadedReachyNot verifiedSeenNo evidenceValidNot applicableNo robot evidence loadedCloudNot verifiedSeenNo evidenceValidNot applicableNo route evidence loadedPrivacy modeNot verifiedSeenNo evidenceValidNot applicableNo privacy receipt loadedTimerNot verifiedSeenNo evidenceValidNot applicableNo action evidence loadedSystem healthNot verifiedSeenNo evidenceValidNot applicableNo runtime evidence loadedPricingAI & budgetMonthly budgetSpending readiness unavailableMonth2026-08 (Asia/Singapore)Recorded settled chargesSGD 80.00Outstanding reservationsSGD 5.00Recorded total commitme"
   },
   {
     "id": "degraded",
     "disabledButtons": [
       "Deactivate shield",
       "Enable LAN HTTPS"
     ],
     "hash": "#/privacy-access",
     "mainHeading": "Privacy & access",
     "routeLinkText": "Privacy & access",

## tests/integration/api/test_owner_app_composition.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/integration/api/test_owner_app_composition.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/api/test_owner_app_composition.py
index ddc18b7..9b1ccea 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/integration/api/test_owner_app_composition.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/api/test_owner_app_composition.py
@@ -75,20 +75,21 @@ from tuntun_core.api.owner_reads import (
 from tuntun_core.api.profile_consent_dtos import (
     ConsentListView,
     ConsentView,
     OverviewView,
     ProfileClass,
     ProfileFilter,
     ProfileListView,
     ProfileSummaryView,
     ProfileView,
 )
+from tuntun_core.api.provider_budget_read_dtos import OwnerBudgetView, OwnerProviderListView
 from tuntun_core.api.search_dtos import SearchModeSummaryV1, SearchStatusV1
 from tuntun_core.domain.profile import ConsentPurpose
 
 type _ReadOverride = (
     OverviewReader
     | ProviderListReader
     | BudgetReader
     | ReachyReader
     | OfflineCapabilityReader
     | PrivacyReader
@@ -236,39 +237,130 @@ class _Reads:
     async def overview(self, context: OwnerRequestContext) -> OverviewView:
         self._record("overview", context)
         return OverviewView(
             generated_at=_NOW,
             profile_count=2,
             active_profile_count=2,
             consent_health="ok",
             pending_operation_count=0,
         )
 
-    async def providers(self, context: OwnerRequestContext) -> ProviderListView:
+    async def providers(self, context: OwnerRequestContext) -> OwnerProviderListView:
         self._record("providers", context)
-        return ProviderListView()
+        return OwnerProviderListView.model_validate(
+            {
+                "generated_at": _NOW,
+                "runtime_identity_observed_at": _NOW - timedelta(seconds=1),
+                "fx": {
+                    "state": "current",
+                    "fx_version": "mas-2026-09-05",
+                    "effective_at": _NOW - timedelta(days=1),
+                    "expires_at": _NOW + timedelta(days=1),
+                    "source_sha256": "f" * 64,
+                    "micros_sgd_per_usd": 1_350_000,
+                },
+                "providers": (
+                    {
+                        "provider": "openai",
+                        "configuration_enabled": None,
+                        "toggle_supported": False,
+                        "availability": "ready",
+                        "review": {
+                            "state": "current",
+                            "reviewed_at": _NOW - timedelta(days=1),
+                            "expires_at": _NOW + timedelta(days=30),
+                            "source_sha256": "a" * 64,
+                            "dashboard_sha256": "b" * 64,
+                            "hard_limit_micros_usd": 100_000_000,
+                        },
+                        "routes": (
+                            {
+                                "purpose": "cloud_stt",
+                                "category": "stt",
+                                "model": "gpt-transcribe",
+                                "availability": "ready",
+                                "review_state": "current",
+                                "pricing": {
+                                    "state": "current",
+                                    "pricing_version": "openai-2026-09-05",
+                                    "effective_at": _NOW - timedelta(days=1),
+                                    "expires_at": _NOW + timedelta(days=1),
+                                    "source_sha256": "c" * 64,
+                                },
+                                "activation": {
+                                    "state": "current",
+                                    "issued_at": _NOW - timedelta(hours=1),
+                                    "expires_at": _NOW + timedelta(hours=1),
+                                },
+                            },
+                            {
+                                "purpose": "cloud_reasoning",
+                                "category": "llm",
+                                "model": "gpt-5.6-sol",
+                                "availability": "ready",
+                                "review_state": "current",
+                                "pricing": {
+                                    "state": "current",
+                                    "pricing_version": "openai-2026-09-05",
+                                    "effective_at": _NOW - timedelta(days=1),
+                                    "expires_at": _NOW + timedelta(days=1),
+                                    "source_sha256": "d" * 64,
+                                },
+                                "activation": {
+                                    "state": "not_required",
+                                    "issued_at": None,
+                                    "expires_at": None,
+                                },
+                            },
+                            {
+                                "purpose": "cloud_tts",
+                                "category": "tts",
+                                "model": "tts-1",
+                                "availability": "ready",
+                                "review_state": "current",
+                                "pricing": {
+                                    "state": "current",
+                                    "pricing_version": "openai-2026-09-05",
+                                    "effective_at": _NOW - timedelta(days=1),
+                                    "expires_at": _NOW + timedelta(days=1),
+                                    "source_sha256": "e" * 64,
+                                },
+                                "activation": {
+                                    "state": "current",
+                                    "issued_at": _NOW - timedelta(hours=1),
+                                    "expires_at": _NOW + timedelta(hours=1),
+                                },
+                            },
+                        ),
+                        "updated_at": None,
+                    },
+                ),
+            }
+        )
 
-    async def budget(self, context: OwnerRequestContext) -> BudgetView:
+    async def budget(self, context: OwnerRequestContext) -> OwnerBudgetView:
         self._record("budget", context)
-        return BudgetView(
+        return OwnerBudgetView(
             generated_at=_NOW,
             month_key="2026-09",
             timezone="Asia/Singapore",
             soft_limit_micros_sgd=100_000_000,
             hard_limit_micros_sgd=150_000_000,
             spent_micros_sgd=1_000_000,
             reserved_micros_sgd=2_000_000,
             projected_micros_sgd=3_000_000,
+            accounting_state="recorded",
+            freeze={"state": "none", "reason_code": None, "recorded_at": None},
             state="ok",
             provider_review_state="current",
             pricing_state="current",
-            updated_at=_NOW,
+            updated_at=None,
         )
 
     async def reachy(self, context: OwnerRequestContext) -> ReachyView:
         self._record("reachy", context)
         return ReachyView(
             state="ready",
             ready=True,
             privacy_blocked=False,
             gesture_tests=REACHY_GESTURE_TEST_REGISTRY,
             updated_at=_NOW,
@@ -1880,25 +1972,25 @@ async def test_owner_read_route_wrong_result_fails_closed_without_detail_leakage
 
     async def wrong_result(context: OwnerRequestContext) -> object:
         reads._record(name, context)
         if failure_kind == "dict":
             return {"private": sentinel}
         raise RuntimeError(sentinel)
 
     async def wrong_overview(context: OwnerRequestContext) -> OverviewView:
         return cast(OverviewView, await wrong_result(context))
 
-    async def wrong_providers(context: OwnerRequestContext) -> ProviderListView:
-        return cast(ProviderListView, await wrong_result(context))
+    async def wrong_providers(context: OwnerRequestContext) -> OwnerProviderListView:
+        return cast(OwnerProviderListView, await wrong_result(context))
 
-    async def wrong_budget(context: OwnerRequestContext) -> BudgetView:
-        return cast(BudgetView, await wrong_result(context))
+    async def wrong_budget(context: OwnerRequestContext) -> OwnerBudgetView:
+        return cast(OwnerBudgetView, await wrong_result(context))
 
     async def wrong_reachy(context: OwnerRequestContext) -> ReachyView:
         return cast(ReachyView, await wrong_result(context))
 
     async def wrong_offline(context: OwnerRequestContext) -> OfflineCapabilityView:
         return cast(OfflineCapabilityView, await wrong_result(context))
 
     async def wrong_privacy(context: OwnerRequestContext) -> PrivacyView:
         return cast(PrivacyView, await wrong_result(context))
 
@@ -1933,20 +2025,73 @@ async def test_owner_read_route_wrong_result_fails_closed_without_detail_leakage
         path,
         headers=_owner_headers(),
     )
 
     assert response.status_code == 503
     assert response.headers["cache-control"] == "no-store"
     assert response.headers["dpop-nonce"] == _NEXT_NONCE
     assert sentinel not in response.text
 
 
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    ("name", "path"),
+    (
+        ("providers", "/api/v1/providers"),
+        ("budget", "/api/v1/budget"),
+    ),
+)
+async def test_owner_provider_budget_reads_reject_legacy_mutation_dtos(
+    name: str,
+    path: str,
+) -> None:
+    reads = _Reads()
+
+    async def legacy_providers(context: OwnerRequestContext) -> OwnerProviderListView:
+        reads._record("providers", context)
+        return cast(OwnerProviderListView, ProviderListView())
+
+    async def legacy_budget(context: OwnerRequestContext) -> OwnerBudgetView:
+        reads._record("budget", context)
+        return cast(
+            OwnerBudgetView,
+            BudgetView(
+                generated_at=_NOW,
+                month_key="2026-09",
+                timezone="Asia/Singapore",
+                soft_limit_micros_sgd=100_000_000,
+                hard_limit_micros_sgd=150_000_000,
+                spent_micros_sgd=1_000_000,
+                reserved_micros_sgd=2_000_000,
+                projected_micros_sgd=3_000_000,
+                state="ok",
+                provider_review_state="current",
+                pricing_state="current",
+                updated_at=_NOW,
+            ),
+        )
+
+    readers: dict[str, _ReadOverride] = {
+        "providers": legacy_providers,
+        "budget": legacy_budget,
+    }
+    app = _app_with_read_ports(_read_ports_with_override(reads, name=name, reader=readers[name]))
+
+    response = await _request(app, "GET", path, headers=_owner_headers())
+
+    assert response.status_code == 503
+    assert response.json() == {"detail": {"code": "owner_read_unavailable"}}
+    assert response.headers["cache-control"] == "no-store"
+    assert response.headers["dpop-nonce"] == _NEXT_NONCE
+    assert name in reads.contexts
+
+
 @pytest.mark.asyncio
 async def test_owner_read_route_subclass_result_fails_closed_without_detail_leakage() -> None:
     reads = _Reads()
     sentinel = "subclass-result-leak"
 
     class _OverviewSubclass(OverviewView):
         pass
 
     async def wrong_overview(context: OwnerRequestContext) -> OverviewView:
         reads._record("overview", context)

## docs/superpowers/specs/2026-09-21-owner-budget-provider-read-design.md

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/docs/superpowers/specs/2026-09-21-owner-budget-provider-read-design.md b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/specs/2026-09-21-owner-budget-provider-read-design.md
index e69de29..ce31352 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/docs/superpowers/specs/2026-09-21-owner-budget-provider-read-design.md
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/specs/2026-09-21-owner-budget-provider-read-design.md
@@ -0,0 +1,254 @@
+# Owner budget and provider status reads
+
+## Purpose and authority
+
+Complete the two currently unavailable owner reads, their real internal runtime
+composition, generated contracts, client validation and English/Hindi console.
+This is one cohesive Phase 1 increment, not an assessment-only deliverable.
+The user has preapproved small design changes. These are read-only projections
+of existing authorities; no new capability, commissioning ceremony or effect is
+introduced. The installed owner listener and household/RP discovery remain
+separate, unfinished work; this increment must not claim an installed console.
+
+Use the existing linked worktree. No Git writes, installations, dependencies,
+network, listener/browser launches, installed database/Keychain, provider calls,
+robot/VPN operations, capture, signing or release actions. Offline tests use
+private synthetic SQLCipher, ephemeral keys and substituted external boundaries.
+Preserve the 306-path `owner-budget-provider` baseline and accepted accounting.
+
+## Design choices
+
+1. **Chosen: GET-specific DTOs and shared source assessment.** Existing PATCH
+   provider/budget and POST review receipt DTOs remain byte-for-byte unchanged.
+   New GET models express missing, invalid, unavailable and temporal states
+   without changing mutation authority or success semantics.
+2. Extending the shared DTOs would widen mutation receipts and retain misleading
+   provider-wide price hashes. Rejected for unnecessary coupling.
+3. Leaving reads unavailable, or returning healthy fixture/default values, would
+   not deliver the console. Rejected. A transient source failure is represented
+   truthfully, while real sources are required in owner composition.
+
+Existing card styles are retained. No visual companion or browser session is
+needed. Clarifications about new authority are not resolved by this design.
+
+## Shared assessment contracts
+
+All times are exact aware UTC datetimes. All numeric facts are exact integers,
+not booleans, strings or floats. Assessment functions are read-only/pure: they do
+not query SQL, read Keychain, invoke providers, load files or mutate enforcement.
+
+`ProviderReviewAssessment` is a frozen slots dataclass with `state`,
+`review: ProviderReviewV1 | None`, `reviewed_at: datetime | None`, and
+`next_change_at: datetime | None`. Define `assess_openai_review(*, raw: object,
+updated_at: object, model: str, purpose: str, observed_at: datetime,
+runtime_identity: RuntimeProviderIdentity | None) -> ProviderReviewAssessment`
+in `services/providers/review.py`, alongside the canonical parser and predicates.
+
+Review states and precedence:
+
+- `missing`: both row values absent; metadata absent.
+- `invalid`: malformed/noncanonical stored review or timestamp, nonpositive or
+  over-90-day interval, malformed/self-inconsistent hard-limit commitment.
+  Metadata absent. An accepted-only record never implies rejection.
+- `not_yet_valid`: structurally valid record, observation before reviewed_at.
+- `stale`: structurally valid record, observation at/after expiry.
+- `not_covered`: valid current record omits the exact configured purpose/model.
+- `unavailable`: record is otherwise current but fresh runtime identity was not
+  available or has an invalid representation.
+- `drifted`: a well-formed observed runtime identity differs from the record's
+  project/credential binding. This is identity drift, not inferred source drift.
+- `current`: existing `_require_current_review_for_identity` accepts the exact
+  route and fresh identity. No invented identity derived from the review itself.
+
+Only missing/invalid omit stored metadata. Future reviewed_at and current expiry
+are next-change boundaries. Unsupported caller route/time is an argument error,
+not a fabricated source state. The only configured tuples are
+`(cloud_stt,gpt-transcribe,stt)`, `(cloud_reasoning,gpt-5.6-sol,llm)` and
+`(cloud_tts,tts-1,tts)`.
+
+Add `services/budget/catalog_assessment.py` with frozen slots
+`PriceAssessment(state, records: tuple[PriceRecord,...], next_change_at)` and
+`FxAssessment(state, record: FxRecord | None, next_change_at)`; functions
+`assess_route_prices(catalog: PriceCatalog, *, provider: str, model: str,
+category: str, observed_at: datetime)` and
+`assess_fx(catalog: PriceCatalog, *, observed_at: datetime)`.
+States are `current | missing | stale | not_yet_valid | ambiguous | invalid`.
+Revalidate exact immutable catalog/record shapes, numeric bounds, strings,
+intervals and existing schedule invariants; dataclass construction alone does
+not prove a subsequently tampered object valid. Reuse `current_prices/current_fx`
+for current selection. Different overlapping schedules are ambiguous, with no
+selected metadata. For no active price schedule, select the uniquely earliest
+future schedule, otherwise the uniquely latest expired schedule; ties are
+ambiguous. No matches means missing. Invalid/missing/ambiguous carry no metadata.
+Each route retains its actual source digest; no synthesized aggregate digest.
+Read-assessment metadata must fit the strict GET representation: versions exclude
+C0/C1/DEL controls while retaining ordinary Unicode, and exposed source/dashboard
+digests are nonzero lowercase SHA-256 hex. A source outside those bounds is invalid
+with absent metadata; it must not assess current then fail DTO reconstruction.
+This projection-only check does not alter existing effect-time enforcement.
+Next-change is the earliest relevant future start/current expiry, including a
+future overlapping schedule's start. FX is assessed independently.
+
+## GET-only public contracts
+
+Create `api/provider_budget_read_dtos.py` using existing strict OwnerApiModel
+patterns. Register its models; change only GET response/port names. Keep every
+legacy mutation model and the provider path parameter's legacy enum unchanged.
+Unknown fields and inconsistent state/metadata combinations are rejected in
+Python and TypeScript. Digests are nonzero; versions exclude C0/C1/DEL controls.
+Digests/versions are bounded, exact UTC and unique frozen
+route tuples are checked. Aggregate totals allow 0..9,000,000,000,000,000 (the
+canonical accounting limit), not the per-charge 1,000,000,000,000 limit.
+
+Exact model fields:
+
+| Model | Fields |
+| --- | --- |
+| OwnerReviewEvidenceView | state (review enum), reviewed_at?, expires_at?, source_sha256?, dashboard_sha256?, hard_limit_micros_usd? |
+| OwnerPriceEvidenceView | state (price enum), pricing_version?, effective_at?, expires_at?, source_sha256? |
+| OwnerFxEvidenceView | state (price enum without ambiguous), fx_version?, effective_at?, expires_at?, source_sha256?, micros_sgd_per_usd? |
+| OwnerActivationEvidenceView | state=current/missing/unavailable/not_required, issued_at?, expires_at? |
+| OwnerProviderRouteView | purpose, category, model, availability=ready/blocked/unavailable, review_state, pricing, activation |
+| OwnerProviderView | provider=openai/qwen, configuration_enabled:bool/null, toggle_supported:bool, availability=ready/blocked/disabled/unavailable, review:OwnerReviewEvidenceView/null, routes, updated_at:null |
+| OwnerProviderListView | generated_at, runtime_identity_observed_at?, fx, providers |
+| OwnerBudgetFreezeView | state=none/present/invalid/unavailable, reason_code?, recorded_at? |
+| OwnerBudgetView | generated_at, month_key, timezone=Asia/Singapore, soft_limit_micros_sgd, hard_limit_micros_sgd, spent_micros_sgd?, reserved_micros_sgd?, projected_micros_sgd?, accounting_state=recorded/unknown/unavailable, freeze, state=ok/soft_warning/hard_stopped/unavailable, provider_review_state, pricing_state, updated_at:null |
+
+Question marks mean required nullable fields, not omitted keys. All metadata in a
+valid evidence group is present together, otherwise all null. Review metadata
+needs positive <=90-day lifetime. Activation has metadata only when current;
+`not_required` is only reasoning. Configuration and aggregate mutation time are
+not invented. OpenAI has configuration_enabled=null, toggle_supported=false,
+exactly the three routes and a review. Optional Qwen is omitted when absent;
+when configured it has its actual enabled flag, toggle_supported=true, no review
+and no routes. False config means disabled; true means unavailable, not healthy.
+No public search route is added merely because its name occurs in a review.
+
+Route `ready` requires current review, price and list FX plus current speech
+activation (reasoning requires `not_required`). `unavailable` means identity or
+activation could not be verified; other failed evidence means blocked. OpenAI
+aggregate: ready if every route ready; otherwise unavailable if any unavailable,
+otherwise blocked. Review aggregate precedence is invalid, drifted, unavailable,
+missing, not_covered, not_yet_valid, stale, current. Price aggregate precedence is
+invalid, ambiguous, missing, not_yet_valid, stale, current, including FX.
+These are administrative evidence observations, never live provider-health probes
+or authorization tokens. UI must say this explicitly.
+
+## Runtime and authenticated transaction
+
+`OwnerProviderBudgetReadSources` is a frozen repr-redacted slots bundle with the
+exact effective `provider_defaults`, `price_catalog`, `runtime_identities`, and
+`activation_evidence`. Define it in `bootstrap/owner_provider_budget_sources.py`.
+ProductionContainer.build constructs it internally from the SAME defaults,
+catalog and runtime identity used by Core/BudgetGuard and a receipt-key-derived
+SQL activation store. Add a private slot and fail-closed accessor; do not add
+identity/bundle injection to ProductionContainer.__init__ or build. The existing
+production identity-ownership invariant remains intact. No private BudgetGuard
+attribute inspection or new defaults-file reload is needed.
+
+Require this bundle in both `build_owner_profile_mutation_runtime` and
+`build_owner_read_ports`. Their already-required household/authentication/RP are
+not guessed from Guest/Reachy state. Wire `SqlOwnerProviderBudgetReader.providers`
+and `.budget` instead of the two unavailable functions. Update existing internal
+composition fixtures with explicit synthetic sources. Other nine unavailable
+sources remain truthful, unchanged. Source bundle exposure does not start a server.
+
+Each read validates exact current owner context/household, performs an initial
+rollback-only owner authorization before any external identity read, then samples
+the real identity off-thread outside the SQL lock. A failed ordinary identity
+read becomes unavailable, not a raw exception or fabricated identity; cancellation
+propagates. Sample its completion UTC time explicitly. Inside a new owner UoW,
+reauthorize, observe review/activation/accounting, reauthorize immediately before
+return, enforce monotonic clocks and every next-change/expiry boundary, and roll
+back. Recheck time after rollback before publication. No blocking identity I/O
+under SQL ownership; no detached tasks or weakened async result boundary. Transfer
+only supported immutable primitives from run_sync and reconstruct public DTOs.
+
+Move existing speech policy/pair binding into shared service helpers; do not
+duplicate/weaken it. Provide `require_current_openai_speech_policy_in_transaction`
+with an already observed immutable identity, and
+`require_current_openai_speech_activation` with existing policy/STT/TTS evidence.
+Installed PTT delegates to the same helpers. Add a public caller-UoW method to
+SqlCloudActivationEvidenceStore returning canonical verified pair bytes, using
+its existing HMAC/currentness verifier; never open/close another UoW there.
+Missing pair rows are missing; any verification/policy/pair failure is unavailable.
+The caller-UoW method raises `CloudActivationEvidenceMissing(PermissionError)`
+for an absent member of an otherwise structurally valid pair; present malformed
+or oversized rows raise ordinary PermissionError. Distinguish absence with a
+bounded metadata/value query, not the old length-filtered query's missing result.
+Current requires actual HMACs, exact policy/provenance binding, matching pair
+times and key ID, distinct receipts and existing maximum age. No fabricated
+subject context, provider request, consent or live health probe.
+
+## Budget ownership, totals and freeze
+
+Before exposing database-wide totals, require exactly one canonical nonzero
+household UUID in storage matching configured and authenticated household, plus
+current owner authority. Stream all budget reservations and their canonical
+`budget.turn.<id>` bindings; require exact reservation/request/attempt/household
+binding and a bijection (including orphan bindings). Do not add household filters
+to global enforcement totals. Scope ambiguity denies the whole budget read.
+No profile labels, private memory or raw provider/credential identifiers appear.
+
+Call the accepted read_budget_accounting_snapshot in that same UoW. Do not re-sum
+ledger UsageView, cap/truncate totals, or change guard comparison/write behavior.
+Amounts are recorded settled charges, outstanding reserved/sent amounts, and
+their exact sum. These are recorded commitments, not a final provider invoice.
+Unreadable/invalid/overflowing accounting yields all three amounts null and
+accounting_state=unavailable. Valid amounts with an unknown-overage or malformed
+freeze retain their known recorded values but accounting_state=unknown; UI labels
+them recorded amounts and says total liability may be higher. Never substitute 0.
+
+Freeze state is presence-first: any marker stops egress. Validate <=2048-byte
+canonical payload, exact keys, selected month, integer row version >=1 and canonical
+nonfuture updated_at. Allowed reasons are provider_usage_partial_unknown_overage,
+provider_usage_missing_unknown_overage, provider_usage_out_of_range_unknown_overage,
+budget_total_missing_unknown_overage, budget_total_invalid_unknown_overage,
+hard_cap_actual_exceeded, estimate_overrun, privacy_shield, deployment_lifecycle.
+Unknown-overage reasons require false overage_known, null effective, bounded
+nonnull hard limit and reservation UUID. Known-overrun reasons require true,
+bounded numeric fields and reservation UUID; hard_cap_actual_exceeded additionally
+requires effective > recorded hard limit. Privacy/lifecycle require false and
+null effective/hard limit/reservation. Reservation-bearing markers must match a
+real reservation/month/household binding. Recorded historical hard limit must NOT
+be compared to today's limit. Marker data is recorded metadata, not an invoice.
+Invalid marker keeps freeze=invalid with null reason/time. SQL failure means
+freeze=unavailable. No marker means none. Valid privacy/lifecycle markers do not
+by themselves make accounting unknown. Do not expose unvalidated payload values.
+
+Budget state precedence: known present/invalid freeze => hard_stopped even below
+cap; otherwise unknown freeze/accounting => unavailable; otherwise committed >
+hard => hard_stopped; otherwise noncurrent review/pricing => unavailable;
+otherwise committed > soft => soft_warning; otherwise ok. Equality at either cap
+preserves existing guard behavior. Use actual runtime defaults for limits,
+0 <= soft <= hard <=150,000,000. Aggregate updated_at is always null. Check Singapore
+month rollover as a publication boundary, not just provider expiries.
+
+## Console and acceptance
+
+Render budget, provider and existing search cards independently. Display explicit
+localized state text, configuration versus activation, observation times, route
+price/FX versions/digests, recorded amounts and uncertainty/freeze reasons. Null
+amounts render unknown; never pass them to the currency formatter. Only Qwen may
+show its existing toggle, additionally guarded by existing mutation capability.
+Keep budget/review mutation flows and effects unchanged, including refresh and
+session invalidation behavior. No new raw enum English in Hindi mode.
+
+Acceptance requires pure assessment truth tables, real synthetic SQLCipher
+ownership/freeze/totals/current-owner/race tests, actual authenticated ASGI GETs,
+unchanged mutation-schema hashes, generated contract consistency, TS validators,
+EN/HI independent-card rendering and the offline guest PTT regression after shared
+activation extraction. Test source faults, missing/future/expired/ambiguous
+evidence, malformed representations, equality bounds, month/expiry/revocation
+races, no commits/writes, no calls under SQL lock, and optional-route absence.
+Independent component and integrated reviews plus root combined verification
+are required before this increment is accepted. Full Phase 1 remains active.
+
+## Design checklist
+
+- [x] Source context and existing alternatives inspected; no visual decision.
+- [x] Small-change authority and major/out-of-scope boundaries distinguished.
+- [x] GET-only compatibility and exact state semantics selected.
+- [x] Self-review: no healthy defaults, fabricated identity, mixed-household
+  totals, aggregate price hash, new production identity injection or live claim.
+- [x] Reader/client/UI implementation and final verification accepted.

## docs/superpowers/plans/2026-09-21-owner-budget-provider-reads.md

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/docs/superpowers/plans/2026-09-21-owner-budget-provider-reads.md b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/plans/2026-09-21-owner-budget-provider-reads.md
index e69de29..a12de95 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/docs/superpowers/plans/2026-09-21-owner-budget-provider-reads.md
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/plans/2026-09-21-owner-budget-provider-reads.md
@@ -0,0 +1,294 @@
+# Owner Budget and Provider Reads Implementation Plan
+
+> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development. Steps use checkbox syntax. Independent handwritten scopes may run in parallel, as explicitly requested by the user; integration waits for accepted interfaces.
+
+**Goal:** Deliver real authenticated provider/budget reads with truthful EN/HI console consumption.
+
+**Architecture:** GET-only DTOs consume shared pure assessment, authenticated rollback-only SQL projections and a production-owned source bundle. Existing mutation results and effect-time authorities remain unchanged.
+
+**Tech Stack:** Existing Python 3.12/SQLCipher/Pydantic, React/TypeScript, pytest/Vitest; no new dependencies.
+
+## Global Constraints
+
+- No Git writes, installations, dependencies, network, listener/browser launches, installed database/Keychain, provider calls, robot/VPN operations, capture, signing or release actions.
+- Preserve the 306-path `owner-budget-provider` baseline and accepted accounting.
+- Existing PATCH provider/budget and POST review receipt DTOs remain byte-for-byte unchanged.
+- The only configured tuples are `(cloud_stt,gpt-transcribe,stt)`, `(cloud_reasoning,gpt-5.6-sol,llm)` and `(cloud_tts,tts-1,tts)`.
+- Optional Qwen is omitted when absent; when configured it has its actual enabled flag and no routes. No public search route is added.
+- All times are exact aware UTC datetimes. All numeric facts are exact integers, not booleans, strings or floats.
+- Aggregate totals allow 0..9,000,000,000,000,000; actual limits satisfy 0 <= soft <= hard <=150,000,000.
+- No blocking identity I/O under SQL ownership; no detached tasks or weakened async result boundary.
+- Source bundle exposure does not start a server. Full Phase 1 and installed/home acceptance remain incomplete.
+
+Full binding design: `docs/superpowers/specs/2026-09-21-owner-budget-provider-read-design.md`.
+Use existing linked worktree at `Project_TunTun/.worktrees/live-cloud-production-composition`.
+All task reports live under `.superpowers/sdd/owner-budget-provider-task-N-report.md`.
+
+### Task 1: Pure review and catalog assessment
+
+**Files:**
+- Modify: `apps/core/src/tuntun_core/services/providers/review.py` (new assessment only; existing enforcement behavior unchanged).
+- Create: `apps/core/src/tuntun_core/services/budget/catalog_assessment.py`.
+- Create: `tests/unit/providers/test_owner_review_assessment.py`.
+- Create: `tests/unit/budget/test_catalog_assessment.py`.
+
+**Interfaces:**
+```python
+@dataclass(frozen=True, slots=True)
+class ProviderReviewAssessment:
+    state: Literal['current','missing','stale','not_yet_valid','invalid',
+                   'unavailable','drifted','not_covered']
+    review: ProviderReviewV1 | None
+    reviewed_at: datetime | None
+    next_change_at: datetime | None
+
+def assess_openai_review(*, raw: object, updated_at: object, model: str,
+                        purpose: str, observed_at: datetime,
+                        runtime_identity: RuntimeProviderIdentity | None
+                        ) -> ProviderReviewAssessment: ...
+
+type CatalogEvidenceState = Literal['current','missing','stale','not_yet_valid',
+                                   'ambiguous','invalid']
+@dataclass(frozen=True, slots=True)
+class PriceAssessment:
+    state: CatalogEvidenceState
+    records: tuple[PriceRecord, ...]
+    next_change_at: datetime | None
+
+@dataclass(frozen=True, slots=True)
+class FxAssessment:
+    state: Literal['current','missing','stale','not_yet_valid','invalid']
+    record: FxRecord | None
+    next_change_at: datetime | None
+
+def assess_route_prices(catalog: PriceCatalog, *, provider: str, model: str,
+                        category: str, observed_at: datetime) -> PriceAssessment: ...
+def assess_fx(catalog: PriceCatalog, *, observed_at: datetime) -> FxAssessment: ...
+```
+
+- [x] Write failing truth-table tests using existing provider fixtures or pure canonical review creation, no real systems. Example:
+  ```python
+  def test_absent_review_is_not_current():
+      result = assess_openai_review(raw=None, updated_at=None,
+          model='gpt-transcribe', purpose='cloud_stt', observed_at=NOW,
+          runtime_identity=IDENTITY)
+      assert (result.state, result.review, result.reviewed_at) == ('missing', None, None)
+  ```
+  Assert current matches existing enforcement, one-us-before/exact expiry, future,
+  malformed/noncanonical JSON/timestamp, invalid hard-limit commitment, missing
+  route coverage, unavailable/malformed identity versus actual mismatch, every
+  metadata/null relationship and caller type errors. For prices cover all three
+  real distinct source digests, missing FX separately, current schedule reuse,
+  current overlap, future overlap boundary, future/latest-expired unique choice,
+  ties, strict numeric types and tampered dataclass/schedule rejection.
+- [x] Run RED: `.venv/bin/pytest tests/unit/providers/test_owner_review_assessment.py tests/unit/budget/test_catalog_assessment.py -q --tb=short`. Use a runtime missing-interface assertion if needed to avoid mistaking import/typo errors for behavioral RED.
+- [x] Implement the signatures and design's precedence. Parse review with existing
+  canonical `_parse_review`/storage parser, validate structure/commitment before
+  temporal classification, and call existing current enforcement for the final
+  current state. Do not catch cancellation/control-flow BaseException. Catalog
+  assessment validates source shape then calls actual current selection. Keep
+  invalid source metadata absent, and report only actual per-route schedules.
+- [x] Run GREEN and coverage:
+  `.venv/bin/pytest tests/unit/providers/test_owner_review_assessment.py tests/unit/budget/test_catalog_assessment.py tests/security/test_provider_review_freshness.py tests/unit/budget/test_pricing.py -q --tb=short`.
+  Run scoped Ruff check/format and strict mypy on the two production files.
+- [x] Self-review, write RED/GREEN/output/file report; root freezes incremental
+  diff/hashes and obtains independent spec/quality review. No commit.
+
+Task1 integration follow-up accepted at v3: C1/zero-digest source assessment
+now matches the strict GET representation, with real DTO RED/GREEN tests,
+79 root-focused passes and independent Spec/Quality Approved. No effect-time
+enforcement change. See the component review ledger for retained diagnostics.
+
+### Task 2: GET contracts, generated schema and strict client
+
+**Files:**
+- Create: `apps/core/src/tuntun_core/api/provider_budget_read_dtos.py`.
+- Modify: `api/route_contract.py`, `api/owner_dto_registry.py`, `api/owner_reads.py`, `api/routes/owner_reads.py` under `apps/core/src/tuntun_core/`.
+- Modify: `packages/contracts/openapi/admin-v1.yaml`, `apps/admin/src/api/generated/admin-v1.ts` (generated only).
+- Modify: `apps/admin/src/api/owner-console-client.ts`, `apps/admin/src/api/owner-console-client.test.ts`.
+- Create: `tests/contract/test_owner_provider_budget_read_dtos.py`.
+- Modify: `tests/contract/test_owner_api_contract.py`, `tests/contract/test_owner_admin_dtos.py` (GET row expectations only), `tests/unit/admin/client-types.ts`, `tests/unit/admin/owner-console-client-types.ts`.
+- Integration fixture follow-up: `tests/integration/api/test_owner_app_composition.py` retains legacy GET result fixtures; migrate provider/budget read fixtures and preserve auth/shape rejection assertions. Root combined gate exposed the two stale cases; no production validator change.
+
+**Interfaces:** exact public models/fields/state enums in the design table.
+GET `/providers` returns OwnerProviderListView; GET `/budget` returns OwnerBudgetView.
+Mutation result types remain legacy, and domain provider/budget fixtures unchanged.
+
+- [x] Capture canonical legacy mutation schemas in tests before changing registry.
+  Write failing Python and TS tests for truthful missing/invalid/unknown models,
+  per-route distinct hashes, null aggregate timestamps, exact-safe aggregate
+  limits, independent FX, exact frozen routes, optional absence, all state
+  relationships, bool/float/unknown-key denial and preserved mutation types.
+  ```python
+  from tuntun_core.api.route_contract import OWNER_API_V1_ROUTES
+  rows = {(row.method, row.path): row.response for row in OWNER_API_V1_ROUTES}
+  assert rows['GET', '/api/v1/budget'] == 'OwnerBudgetView'
+  assert rows['PATCH', '/api/v1/budget'] == 'BudgetView'
+  ```
+  Use actual registry helpers/test fixtures instead of adding production helpers.
+- [x] Run the new focused pytest/Vitest tests and record intended RED before code.
+- [x] Implement strict models and validators, register module, update only GET
+  route/port models. Replace budget/provider runtime validators with exact key
+  sets and cross-field checks mirroring Python; `AdminReadViews` follows generated
+  paths. Do not edit legacy owner_admin_dtos.py or low-level mutation client.
+- [x] Generate using `.venv/bin/python scripts/generate_openapi.py --write` and
+  `node apps/admin/node_modules/openapi-typescript/bin/cli.js packages/contracts/openapi/admin-v1.yaml -o apps/admin/src/api/generated/admin-v1.ts`.
+- [x] Verify focused contracts plus full owner-console-client tests, TypeScript
+  noEmit, scoped Ruff/mypy/ESLint, and `.venv/bin/python scripts/generate_openapi.py --check`.
+  Confirm legacy mutation schema snapshots unchanged. Report and obtain review.
+
+### Task 3: Shared activation and authenticated real readers
+
+**Files:**
+- Create: `apps/core/src/tuntun_core/adapters/sqlcipher/owner_provider_budget_views.py`.
+- Create: `apps/core/src/tuntun_core/services/budget/freeze_assessment.py`.
+- Modify: `apps/core/src/tuntun_core/adapters/sqlcipher/cloud_activation_evidence.py`.
+- Modify: `apps/core/src/tuntun_core/services/providers/openai_speech_activation_commissioning.py`.
+- Modify: `apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py` (delegate existing binding only).
+- Create: `tests/integration/storage/test_owner_provider_budget_views.py`, `tests/unit/budget/test_freeze_assessment.py`.
+- Modify: `tests/integration/providers/test_sql_cloud_activation_evidence_store.py`, `tests/unit/poc/test_installed_live_cloud_production.py` as required by shared helper regression.
+
+**Interfaces:**
+```python
+class SqlOwnerProviderBudgetReader:
+    def __init__(self, *, household_id: UUID,
+                 async_uow_factory: AsyncUnitOfWorkFactory, clock: ClockPort,
+                 authority: OwnerMetadataAuthority,
+                 sources: OwnerProviderBudgetReadSources) -> None: ...
+    async def providers(self, context: OwnerRequestContext) -> OwnerProviderListView: ...
+    async def budget(self, context: OwnerRequestContext) -> OwnerBudgetView: ...
+
+# On SqlCloudActivationEvidenceStore; no transaction ownership changes:
+def read_current_openai_speech_pair_in_uow(self, transaction: UnitOfWorkProtocol,
+       *, observed_at: datetime) -> tuple[bytes, bytes]: ...
+
+class CloudActivationEvidenceMissing(PermissionError):
+    pass
+
+def require_current_openai_speech_policy_in_transaction(
+    transaction: UnitOfWorkProtocol, *, runtime_identity: RuntimeProviderIdentity,
+    observed_at: datetime) -> OpenAISpeechActivationPolicySnapshot: ...
+```
+Move the installed current-pair class/function into the commissioning service as
+`CurrentOpenAISpeechActivation` and `require_current_openai_speech_activation`;
+preserve installed private aliases if tests/imports need compatibility. The new
+policy helper can use a frozen no-I/O identity reader with existing ReviewStore;
+do not edit Task 1's review.py or change its enforcement read/I/O ordering.
+The in-UoW method raises the distinct missing error for 0/1 structurally valid
+rows, ordinary PermissionError for present malformed/oversize/unverified evidence.
+Use bounded presence/metadata selection so the old length-filtered selector does
+not relabel malformed data as absent. Test this difference explicitly.
+Freeze parser returns only the public primitive state/reason/time plus an internal
+unknown-accounting bool; its SQL caller verifies reservation/binding association.
+Its exact interface is `assess_budget_freeze(row: object, *, month_key: str,
+observed_at: datetime) -> BudgetFreezeAssessment`, where a present row is the exact
+tuple `(value_json, version, updated_at)` and absence is None. The frozen slots
+result has `state: Literal['none','present','invalid']`,
+`reason_code: BudgetFreezeReason | None`, `recorded_at: datetime | None`,
+`unknown_accounting: bool`, and `reservation_id: UUID | None` (internal association
+only; never add the reservation UUID to the public DTO).
+
+- [x] Prepare tests against private real SQLCipher and actual owner authority;
+  create missing-interface RED, then real happy projections and failure cases.
+  ```python
+  before = tuple(rt.statements)
+  result = await reader.budget(owner_context)
+  assert result.projected_micros_sgd == settled + reserved
+  new_statements = rt.statements[len(before):]
+  assert not any(sql.lstrip().upper().startswith(('INSERT', 'UPDATE', 'DELETE'))
+                 for sql in new_statements)
+  ```
+  Use the fixture's real transaction sequencing, not two concurrent transactions
+  on one serialized connection. Test multi-household, wrong owner, missing/
+  orphan/mismatched bindings, all freeze reasons and malformed marker, below-cap
+  freeze, overflow/null totals, exact cap equality, month boundary, revoked/expired
+  owner across identity and terminal await, backwards time, all expiry boundaries,
+  unknown liability with nonzero recorded floor, no SQL writes/commit, no nested
+  UoW or Keychain under lock, cancellation and exception privacy.
+  The existing metadata fixture's SQL observer is `rt.statements`; pair the
+  statement assertion with before/after persisted rows to prove read-only state.
+- [x] Run focused RED; implement only after Tasks 1/2 interfaces are accepted.
+- [x] Implement actual assessment/activation/accounting consumption as designed.
+  Reuse existing owner authorization pattern with pre-identity and same-UoW final
+  checks. Keep primitive transfer and source exceptions separated from auth denial.
+  Actual source unavailability must not hide independently valid budget totals.
+- [x] Run focused GREEN, existing activation unit/integration suites and installed
+  guest PTT rehearsal; scoped Ruff/mypy. Report, freeze and independently review.
+
+### Task 4: Production-owned source composition and authenticated route proof
+
+**Files:**
+- Create: `apps/core/src/tuntun_core/bootstrap/owner_provider_budget_sources.py`.
+- Create: `tests/unit/api/test_owner_provider_budget_sources.py`.
+- Modify: `apps/core/src/tuntun_core/bootstrap/container.py`, `bootstrap/owner_mutations.py`, `bootstrap/owner_read_views.py`.
+- Modify: `tests/unit/api/test_owner_read_composition.py`, `tests/unit/api/test_owner_profile_composition.py`, `tests/integration/providers/test_gateway_runtime_wiring.py`.
+- Modify fixtures only: `tests/integration/storage/test_owner_profile_results.py`, `test_owner_memory_mutations.py`, `test_owner_profile_mutations.py`, `test_owner_read_runtime.py`.
+- Create: `tests/integration/test_owner_provider_budget_http.py`.
+
+**Interfaces:**
+```python
+@dataclass(frozen=True, repr=False, slots=True)
+class OwnerProviderBudgetReadSources:
+    provider_defaults: ProviderDefaultsDocumentV1
+    price_catalog: PriceCatalog
+    runtime_identities: RuntimeProviderIdentityReader
+    activation_evidence: SqlCloudActivationEvidenceStore
+
+# Both owner builders require this keyword (no unavailable default):
+provider_budget_read_sources: OwnerProviderBudgetReadSources
+
+# ProductionContainer, internally built only; no constructor override:
+def require_owner_provider_budget_read_sources(self) -> OwnerProviderBudgetReadSources: ...
+```
+The source bundle's structural checks permit a synthetic identity reader offline;
+the production construction site requires the existing exact fixed-path reader.
+No household/auth/RP is part of this bundle. No production listener is introduced.
+
+- [x] Write source identity/wiring failures first: accessor denies before real
+  build, build exposes exact same catalog/defaults/identity and correct receipt
+  key verifiers, no constructor injection surface, owner builders require sources
+  and replace exactly two unavailable ports. No constructor performs I/O.
+- [x] Add actual P256/WebAuthn session and ASGI GET tests, using current owner HTTP
+  test patterns. Expected success contains real seeded data; revocation is denied;
+  malformed source is explicit/unavailable; verify mutation schema/results intact.
+- [x] Run RED; implement internal bundle composition and required propagation.
+  This may start in parallel for tests/bundle only, but reader wiring waits for
+  Task 3. Fixture updates preserve earlier memory/profile/consent assertions.
+- [x] Run route/composition and affected fixture suites, production provider
+  identity ownership tests and offline guest PTT; scoped statics. Report/review.
+
+### Task 5: Independent EN/HI budget and provider cards
+
+**Files:**
+- Modify: `apps/admin/src/app.tsx`, `apps/admin/src/app.test.tsx`, `apps/admin/src/i18n.ts`, `apps/admin/src/i18n.test.ts`.
+- Create: `apps/admin/src/provider-budget-cards.tsx` for read-only evidence rendering; keep mutation orchestration in App.
+- Modify fixture only: `tests/e2e/providers-budget.spec.ts` to consume the new GET models; preserve mutation assertions and do not launch a browser.
+- Modify fixture/reference only: `tests/e2e/admin-a11y-localization.spec.ts` and its `reference-owner-route-states-chromium-darwin.txt` snapshot; verify changed text/disabled controls with the real App in jsdom, not a browser acceptance claim.
+- Create: `tests/unit/admin/provider-budget-fixtures.ts` shared by DOM and e2e tests.
+
+**Interfaces:** consume Task 2's generated GET types and existing mutation facade.
+No generated/client/backend edits. Reuse management-card/detail-grid/state-pill.
+
+- [x] Write failing UI tests: budget failure does not hide valid providers;
+  provider failure does not hide valid budget; unknown total is never SGD0; known
+  floor with unknown liability has explicit copy; malformed freeze remains stopped;
+  all three actual route price digests/versions and FX render; Hindi maps every
+  visible state; OpenAI has no enable toggle; configured Qwen toggle still obeys
+  capability gating. Add observation versus absent last-change assertions.
+- [x] Run Vitest RED, then separate ResourceMessage/ready guards for each section.
+  Use typed localized state maps, no raw English enum output. Show recorded
+  amounts, freeze, uncertainty, configuration/activation and non-live-health
+  disclaimer; keep existing budget/review mutation flow unchanged.
+- [x] Run full admin Vitest, tsc noEmit, ESLint, and Vite build into a new private
+  temporary directory (no dev server). Report/review; no actual browser claim.
+
+## Integration and completion
+
+- [x] Root checks every task's frozen hashes and original dirty-path preservation.
+- [x] Root runs one combined backend selection spanning new assessment/contracts/
+  SQL/HTTP/composition plus existing provider/budget/guest PTT; full admin tests,
+  typing/lint/build and both generator drift checks. Retain diagnostics honestly.
+- [x] Independent final review of the complete incremental package; resolve all
+  Critical/Important findings in one owned fix wave and rerun covering tests.
+- [x] Close only this increment's checkboxes, checkpoint and remaining-work ledger;
+  leave full Phase 1 goal active. No commit/merge/cleanup/deploy.
