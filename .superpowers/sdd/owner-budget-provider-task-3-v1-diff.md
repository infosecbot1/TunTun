# owner-budget-provider incremental review task-3-v1

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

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
