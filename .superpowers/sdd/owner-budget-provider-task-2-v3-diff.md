# owner-budget-provider incremental review task-2-v3

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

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
