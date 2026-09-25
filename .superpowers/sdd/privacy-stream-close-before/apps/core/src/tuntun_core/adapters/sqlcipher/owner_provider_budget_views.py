"""Owner-authorized provider and budget evidence views over one SQLCipher store."""

from __future__ import annotations

import asyncio
import re
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Protocol
from uuid import UUID

from sqlalchemy.exc import SQLAlchemyError
from tuntun_contracts.base import parse_contract_json
from tuntun_contracts.policy import AdminSessionPrincipal
from tuntun_contracts.ports import ClockPort
from tuntun_core.api.owner_auth import OwnerRequestContext
from tuntun_core.api.provider_budget_read_dtos import (
    AccountingState,
    ActivationState,
    BudgetState,
    FreezeReasonCode,
    FreezeState,
    OwnerActivationEvidenceView,
    OwnerBudgetFreezeView,
    OwnerBudgetView,
    OwnerFxEvidenceView,
    OwnerPriceEvidenceView,
    OwnerProviderListView,
    OwnerProviderRouteView,
    OwnerProviderView,
    OwnerReviewEvidenceView,
    PriceState,
    ProviderAvailability,
    ProviderCategory,
    ProviderPurpose,
    ProviderRouteAvailability,
    ReviewState,
)
from tuntun_core.bootstrap.owner_provider_budget_sources import OwnerProviderBudgetReadSources
from tuntun_core.services.budget.accounting import (
    BudgetAccountingUnavailable,
    read_budget_accounting_snapshot,
)
from tuntun_core.services.budget.catalog_assessment import (
    FxAssessment,
    PriceAssessment,
    assess_fx,
    assess_route_prices,
)
from tuntun_core.services.budget.freeze_assessment import (
    BudgetFreezeAssessment,
    assess_budget_freeze,
)
from tuntun_core.services.budget.guard import BudgetTurnBindingV1
from tuntun_core.services.budget.month import singapore_month_key
from tuntun_core.services.providers.openai_speech_activation_commissioning import (
    require_current_openai_speech_activation,
    require_current_openai_speech_policy_in_transaction,
)
from tuntun_core.services.providers.review import (
    ProviderReviewAssessment,
    RuntimeProviderIdentity,
    assess_openai_review,
)
from tuntun_core.services.providers.tts_activation import (
    parse_cloud_stt_activation_evidence,
    parse_cloud_tts_activation_evidence,
)
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol

from .async_unit_of_work import AsyncUnitOfWork, AsyncUnitOfWorkFactory
from .cloud_activation_evidence import CloudActivationEvidenceMissing

_UNAVAILABLE = "owner_provider_budget_unavailable"
_POLICY_UNAVAILABLE = "owner_provider_budget_policy_unavailable"
_REVIEW_KEY = "provider.review.openai"
_FREEZE_PREFIX = "budget.cloud_egress_freeze."
_BINDING_PREFIX = "budget.turn."
_MAX_REVIEW_BYTES = 32_768
_MAX_FREEZE_BYTES = 2_048
_MAX_BINDING_BYTES = 2_048
_MONTH = re.compile(r"^[0-9]{4}-(?:0[1-9]|1[0-2])$")
_ROUTES: tuple[tuple[ProviderPurpose, ProviderCategory, str], ...] = (
    ("cloud_stt", "stt", "gpt-transcribe"),
    ("cloud_reasoning", "llm", "gpt-5.6-sol"),
    ("cloud_tts", "tts", "tts-1"),
)
_REVIEW_PRECEDENCE: tuple[ReviewState, ...] = (
    "invalid",
    "drifted",
    "unavailable",
    "missing",
    "not_covered",
    "not_yet_valid",
    "stale",
    "current",
)
_PRICE_PRECEDENCE: tuple[PriceState, ...] = (
    "invalid",
    "ambiguous",
    "missing",
    "not_yet_valid",
    "stale",
    "current",
)


class OwnerMetadataAuthority(Protocol):
    async def require_current_in_uow(
        self,
        uow: object,
        context: OwnerRequestContext,
        now: datetime,
    ) -> OwnerRequestContext: ...


def _utc(value: datetime) -> datetime:
    if type(value) is not datetime or value.utcoffset() != timedelta(0):
        raise PermissionError(_UNAVAILABLE)
    return value.astimezone(UTC)


def _later(previous: datetime, current: datetime) -> datetime:
    normalized = _utc(current)
    if normalized < previous:
        raise PermissionError(_UNAVAILABLE)
    return normalized


async def _run_sync_without_detach[ResultT](operation: Callable[[], ResultT]) -> ResultT:
    """Run blocking source I/O outside SQL ownership and finish it before cancellation."""

    loop = asyncio.get_running_loop()
    worker = loop.run_in_executor(None, operation)
    cancellation: asyncio.CancelledError | None = None
    while not worker.done():
        try:
            await asyncio.shield(worker)
        except asyncio.CancelledError as error:
            if cancellation is None:
                cancellation = error
        except BaseException:
            pass
    try:
        result = worker.result()
    except BaseException as operation_error:
        if cancellation is not None:
            raise cancellation from None
        raise operation_error
    if cancellation is not None:
        raise cancellation
    return result


class SqlOwnerProviderBudgetReader:
    def __init__(
        self,
        *,
        household_id: UUID,
        async_uow_factory: AsyncUnitOfWorkFactory,
        clock: ClockPort,
        authority: OwnerMetadataAuthority,
        sources: OwnerProviderBudgetReadSources,
    ) -> None:
        if (
            type(household_id) is not UUID
            or household_id.int == 0
            or type(async_uow_factory) is not AsyncUnitOfWorkFactory
            or not callable(getattr(clock, "now", None))
            or not callable(getattr(authority, "require_current_in_uow", None))
            or type(sources) is not OwnerProviderBudgetReadSources
        ):
            raise TypeError("owner provider budget composition is incomplete")
        self._household_id = household_id
        self._factory = async_uow_factory
        self._clock = clock
        self._authority = authority
        self._sources = sources

    def _context(self, context: OwnerRequestContext) -> None:
        if (
            type(context) is not OwnerRequestContext
            or type(context.principal) is not AdminSessionPrincipal
        ):
            raise TypeError("owner provider budget requires exact owner context")
        principal = context.principal
        AdminSessionPrincipal.model_validate(principal.model_dump(mode="python"), strict=True)
        OwnerRequestContext(
            principal=principal,
            lan_origin_generation=context.lan_origin_generation,
        )
        for value in (principal.admin_session_id, principal.household_id, principal.subject_id):
            if type(value) is not UUID:
                raise TypeError("owner provider budget requires exact principal UUIDs")
        for epoch in (
            principal.owner_generation,
            principal.profile_version,
            principal.session_version,
        ):
            if type(epoch) is not int or epoch < 1:
                raise TypeError("owner provider budget requires exact principal epochs")
        for timestamp in (
            principal.authenticated_at,
            principal.idle_expires_at,
            principal.absolute_expires_at,
        ):
            _utc(timestamp)
        if principal.household_id != self._household_id:
            raise PermissionError("owner_provider_budget_household_mismatch")

    async def _authorize(
        self,
        uow: AsyncUnitOfWork,
        context: OwnerRequestContext,
        now: datetime,
    ) -> None:
        current = await self._authority.require_current_in_uow(uow, context, now)
        if type(current) is not OwnerRequestContext or current != context:
            raise PermissionError(_POLICY_UNAVAILABLE)
        principal = current.principal
        if (
            not principal.authenticated_at
            <= now
            < min(
                principal.idle_expires_at,
                principal.absolute_expires_at,
            )
        ):
            raise PermissionError(_POLICY_UNAVAILABLE)

    async def _begin_read(
        self,
        context: OwnerRequestContext,
    ) -> tuple[datetime, RuntimeProviderIdentity | None, datetime | None]:
        self._context(context)
        started_at = _utc(self._clock.now())
        async with self._factory() as uow:
            await self._authorize(uow, context, started_at)
            await uow.rollback()
        after_authorization = _later(started_at, self._clock.now())
        try:
            identity = await _run_sync_without_detach(
                lambda: self._sources.runtime_identities.require_current("openai")
            )
        except asyncio.CancelledError:
            raise
        except Exception:
            identity = None
        identity_completed_at = _later(after_authorization, self._clock.now())
        if type(identity) is not RuntimeProviderIdentity:
            return identity_completed_at, None, None
        return identity_completed_at, identity, identity_completed_at

    async def providers(self, context: OwnerRequestContext) -> OwnerProviderListView:
        previous, runtime_identity, identity_observed_at = await self._begin_read(context)
        observed_at = _later(previous, self._clock.now())
        identity_fields = _identity_fields(runtime_identity)
        async with self._factory() as uow:
            await self._authorize(uow, context, observed_at)
            try:
                raw, updated_at, activation = await uow.run_sync(
                    lambda transaction: _provider_storage_snapshot(
                        transaction,
                        identity_fields=identity_fields,
                        observed_at=observed_at,
                        sources=self._sources,
                    )
                )
            except asyncio.CancelledError:
                raise
            except Exception:
                raise PermissionError(_UNAVAILABLE) from None
            terminal_at = _later(observed_at, self._clock.now())
            await self._authorize(uow, context, terminal_at)
            await uow.rollback()
        published_at = _later(terminal_at, self._clock.now())
        try:
            reviews = _review_assessments(raw, updated_at, observed_at, runtime_identity)
            prices = _price_assessments(self._sources, observed_at)
            fx = assess_fx(self._sources.price_catalog, observed_at=observed_at)
            boundaries = _assessment_boundaries(reviews, prices, fx, activation)
            self._publication_boundary(context, observed_at, published_at, boundaries)
            return _provider_view(
                observed_at=observed_at,
                identity_observed_at=identity_observed_at,
                reviews=reviews,
                prices=prices,
                fx=fx,
                activation=activation,
                sources=self._sources,
            )
        except PermissionError:
            raise
        except Exception:
            raise PermissionError(_UNAVAILABLE) from None

    async def budget(self, context: OwnerRequestContext) -> OwnerBudgetView:
        previous, runtime_identity, _identity_observed_at = await self._begin_read(context)
        observed_at = _later(previous, self._clock.now())
        month_key = singapore_month_key(observed_at)
        async with self._factory() as uow:
            await self._authorize(uow, context, observed_at)
            try:
                raw, updated_at, accounting, freeze = await uow.run_sync(
                    lambda transaction: _budget_storage_snapshot(
                        transaction,
                        household_id=self._household_id,
                        month_key=month_key,
                        observed_at=observed_at,
                    )
                )
            except asyncio.CancelledError:
                raise
            except Exception:
                raise PermissionError(_UNAVAILABLE) from None
            terminal_at = _later(observed_at, self._clock.now())
            await self._authorize(uow, context, terminal_at)
            await uow.rollback()
        published_at = _later(terminal_at, self._clock.now())
        try:
            reviews = _review_assessments(raw, updated_at, observed_at, runtime_identity)
            prices = _price_assessments(self._sources, observed_at)
            fx = assess_fx(self._sources.price_catalog, observed_at=observed_at)
            boundaries = _assessment_boundaries(reviews, prices, fx, None)
            self._publication_boundary(context, observed_at, published_at, boundaries)
            return _budget_view(
                observed_at=observed_at,
                month_key=month_key,
                accounting=accounting,
                freeze=freeze,
                reviews=reviews,
                prices=prices,
                fx=fx,
                sources=self._sources,
            )
        except PermissionError:
            raise
        except Exception:
            raise PermissionError(_UNAVAILABLE) from None

    def _publication_boundary(
        self,
        context: OwnerRequestContext,
        observed_at: datetime,
        published_at: datetime,
        boundaries: tuple[datetime, ...],
    ) -> None:
        principal = context.principal
        if (
            singapore_month_key(published_at) != singapore_month_key(observed_at)
            or not principal.authenticated_at
            <= published_at
            < min(principal.idle_expires_at, principal.absolute_expires_at)
            or any(published_at >= boundary for boundary in boundaries)
        ):
            raise PermissionError(_UNAVAILABLE)


def _identity_fields(identity: RuntimeProviderIdentity | None) -> tuple[object, ...] | None:
    if identity is None:
        return None
    try:
        return (
            identity.project_id_commitment_sha256,
            identity.credential_kind,
            identity.admin_key_present,
            identity.credential_keychain_service,
            identity.credential_keychain_account,
        )
    except (AttributeError, TypeError):
        return None


def _identity_from_fields(fields: tuple[object, ...] | None) -> RuntimeProviderIdentity | None:
    if fields is None:
        return None
    try:
        return RuntimeProviderIdentity(*fields)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None


def _select_bounded_setting(
    transaction: UnitOfWorkProtocol,
    *,
    key: str,
    maximum: int,
) -> tuple[object, object]:
    row = transaction.exec_driver_sql(
        "SELECT typeof(value_json),length(CAST(value_json AS BLOB)),"
        "substr(CAST(value_json AS BLOB),1,?),updated_at "
        "FROM runtime_settings WHERE key=?",
        (maximum + 1, key),
    ).fetchone()
    if row is None:
        return (None, None)
    storage_type, length, value, updated_at = row
    if (
        storage_type != "text"
        or type(length) is not int
        or not 1 <= length <= maximum
        or type(value) is not bytes
        or len(value) != length
    ):
        return (b"", None)
    try:
        return (value.decode("utf-8", errors="strict"), updated_at)
    except UnicodeError:
        return (b"", None)


def _provider_storage_snapshot(
    transaction: UnitOfWorkProtocol,
    *,
    identity_fields: tuple[object, ...] | None,
    observed_at: datetime,
    sources: OwnerProviderBudgetReadSources,
) -> tuple[object, object, tuple[ActivationState, datetime | None, datetime | None] | None]:
    raw, updated_at = _select_bounded_setting(
        transaction,
        key=_REVIEW_KEY,
        maximum=_MAX_REVIEW_BYTES,
    )
    identity = _identity_from_fields(identity_fields)
    activation: tuple[ActivationState, datetime | None, datetime | None]
    try:
        if identity is None:
            raise PermissionError(_UNAVAILABLE)
        policy = require_current_openai_speech_policy_in_transaction(
            transaction,
            runtime_identity=identity,
            observed_at=observed_at,
        )
        stt_raw, tts_raw = sources.activation_evidence.read_current_openai_speech_pair_in_uow(
            transaction,
            observed_at=observed_at,
        )
        current = require_current_openai_speech_activation(
            policy,
            parse_cloud_stt_activation_evidence(stt_raw),
            parse_cloud_tts_activation_evidence(tts_raw),
            observed_at=observed_at,
        )
        activation = ("current", current.stt.issued_at, current.stt.expires_at)
    except CloudActivationEvidenceMissing:
        activation = ("missing", None, None)
    except Exception:
        activation = ("unavailable", None, None)
    return (raw, updated_at, activation)


def _review_assessments(
    raw: object,
    updated_at: object,
    observed_at: datetime,
    identity: RuntimeProviderIdentity | None,
) -> tuple[ProviderReviewAssessment, ...]:
    return tuple(
        assess_openai_review(
            raw=raw,
            updated_at=updated_at,
            model=model,
            purpose=purpose,
            observed_at=observed_at,
            runtime_identity=identity,
        )
        for purpose, _category, model in _ROUTES
    )


def _price_assessments(
    sources: OwnerProviderBudgetReadSources,
    observed_at: datetime,
) -> tuple[PriceAssessment, ...]:
    return tuple(
        assess_route_prices(
            sources.price_catalog,
            provider="openai",
            model=model,
            category=category,
            observed_at=observed_at,
        )
        for _purpose, category, model in _ROUTES
    )


def _assessment_boundaries(
    reviews: tuple[ProviderReviewAssessment, ...],
    prices: tuple[PriceAssessment, ...],
    fx: FxAssessment,
    activation: tuple[ActivationState, datetime | None, datetime | None] | None,
) -> tuple[datetime, ...]:
    values = tuple(
        value
        for value in (
            *(assessment.next_change_at for assessment in reviews),
            *(assessment.next_change_at for assessment in prices),
            fx.next_change_at,
            None if activation is None else activation[2],
        )
        if value is not None
    )
    return tuple(_utc(value) for value in values)


def _review_evidence(assessment: ProviderReviewAssessment) -> OwnerReviewEvidenceView:
    if assessment.review is None or assessment.reviewed_at is None:
        return OwnerReviewEvidenceView(
            state=assessment.state,
            reviewed_at=None,
            expires_at=None,
            source_sha256=None,
            dashboard_sha256=None,
            hard_limit_micros_usd=None,
        )
    review = assessment.review
    return OwnerReviewEvidenceView(
        state=assessment.state,
        reviewed_at=assessment.reviewed_at,
        expires_at=review.expires_at,
        source_sha256=review.source_sha256,
        dashboard_sha256=review.provider_hard_limit.dashboard_evidence_sha256,
        hard_limit_micros_usd=review.provider_hard_limit.threshold_micros_usd,
    )


def _price_evidence(assessment: PriceAssessment) -> OwnerPriceEvidenceView:
    record = assessment.records[0] if assessment.records else None
    return OwnerPriceEvidenceView(
        state=assessment.state,
        pricing_version=None if record is None else record.pricing_version,
        effective_at=None if record is None else record.effective_at,
        expires_at=None if record is None else record.expires_at,
        source_sha256=None if record is None else record.source_sha256,
    )


def _fx_evidence(assessment: FxAssessment) -> OwnerFxEvidenceView:
    record = assessment.record
    return OwnerFxEvidenceView(
        state=assessment.state,
        fx_version=None if record is None else record.fx_version,
        effective_at=None if record is None else record.effective_at,
        expires_at=None if record is None else record.expires_at,
        source_sha256=None if record is None else record.source_sha256,
        micros_sgd_per_usd=None if record is None else record.micros_sgd_per_usd,
    )


def _aggregate_review(states: tuple[ReviewState, ...]) -> ReviewState:
    return next(state for state in _REVIEW_PRECEDENCE if state in states)


def _aggregate_price(states: tuple[PriceState, ...]) -> PriceState:
    return next(state for state in _PRICE_PRECEDENCE if state in states)


def _provider_view(
    *,
    observed_at: datetime,
    identity_observed_at: datetime | None,
    reviews: tuple[ProviderReviewAssessment, ...],
    prices: tuple[PriceAssessment, ...],
    fx: FxAssessment,
    activation: tuple[ActivationState, datetime | None, datetime | None] | None,
    sources: OwnerProviderBudgetReadSources,
) -> OwnerProviderListView:
    activation = activation or ("unavailable", None, None)
    routes: list[OwnerProviderRouteView] = []
    for index, (purpose, category, model) in enumerate(_ROUTES):
        activation_state: ActivationState = (
            "not_required" if purpose == "cloud_reasoning" else activation[0]
        )
        issued_at = activation[1] if activation_state == "current" else None
        expires_at = activation[2] if activation_state == "current" else None
        review_state = reviews[index].state
        unavailable = review_state == "unavailable" or activation_state == "unavailable"
        ready = (
            review_state == "current"
            and prices[index].state == "current"
            and fx.state == "current"
            and activation_state in {"current", "not_required"}
        )
        availability: ProviderRouteAvailability = (
            "unavailable" if unavailable else "ready" if ready else "blocked"
        )
        routes.append(
            OwnerProviderRouteView(
                purpose=purpose,
                category=category,
                model=model,
                availability=availability,
                review_state=review_state,
                pricing=_price_evidence(prices[index]),
                activation=OwnerActivationEvidenceView(
                    state=activation_state,
                    issued_at=issued_at,
                    expires_at=expires_at,
                ),
            )
        )
    route_tuple = tuple(routes)
    review_state = _aggregate_review(tuple(item.state for item in reviews))
    selected_review = reviews[tuple(item.state for item in reviews).index(review_state)]
    route_states = tuple(route.availability for route in route_tuple)
    openai_availability: ProviderAvailability = (
        "ready"
        if all(state == "ready" for state in route_states)
        else "unavailable"
        if "unavailable" in route_states
        else "blocked"
    )
    providers: list[OwnerProviderView] = [
        OwnerProviderView(
            provider="openai",
            configuration_enabled=None,
            toggle_supported=False,
            availability=openai_availability,
            review=_review_evidence(selected_review),
            routes=route_tuple,
            updated_at=None,
        )
    ]
    qwen = sources.provider_defaults.providers.qwen
    if qwen is not None:
        providers.append(
            OwnerProviderView(
                provider="qwen",
                configuration_enabled=qwen.enabled,
                toggle_supported=True,
                availability="unavailable" if qwen.enabled else "disabled",
                review=None,
                routes=(),
                updated_at=None,
            )
        )
    return OwnerProviderListView(
        generated_at=observed_at,
        runtime_identity_observed_at=identity_observed_at,
        fx=_fx_evidence(fx),
        providers=tuple(providers),
    )


def _exact_uuid(value: object) -> UUID:
    if type(value) is not str:
        raise PermissionError(_UNAVAILABLE)
    try:
        parsed = UUID(value)
    except ValueError:
        raise PermissionError(_UNAVAILABLE) from None
    if parsed.int == 0 or str(parsed) != value:
        raise PermissionError(_UNAVAILABLE)
    return parsed


def _budget_scope(
    transaction: UnitOfWorkProtocol,
    household_id: UUID,
) -> tuple[dict[UUID, str], dict[UUID, BudgetTurnBindingV1]]:
    households = transaction.exec_driver_sql(
        "SELECT id FROM households ORDER BY id LIMIT 2"
    ).fetchall()
    if len(households) != 1 or _exact_uuid(households[0][0]) != household_id:
        raise PermissionError(_POLICY_UNAVAILABLE)
    reservations: dict[UUID, tuple[UUID, UUID, str]] = {}
    cursor = transaction.exec_driver_sql(
        "SELECT id,request_id,attempt_id,month_key FROM budget_reservations ORDER BY id"
    )
    try:
        while rows := cursor.fetchmany(256):
            for raw_id, raw_request, raw_attempt, month_key in rows:
                reservation_id = _exact_uuid(raw_id)
                request_id = _exact_uuid(raw_request)
                attempt_id = _exact_uuid(raw_attempt)
                if (
                    reservation_id in reservations
                    or type(month_key) is not str
                    or _MONTH.fullmatch(month_key) is None
                    or month_key.startswith("0000-")
                ):
                    raise PermissionError(_UNAVAILABLE)
                reservations[reservation_id] = (request_id, attempt_id, month_key)
    finally:
        cursor.close()
    bindings: dict[UUID, BudgetTurnBindingV1] = {}
    cursor = transaction.exec_driver_sql(
        "SELECT key,typeof(value_json),length(CAST(value_json AS BLOB)),"
        "substr(CAST(value_json AS BLOB),1,?) FROM runtime_settings "
        "WHERE key LIKE 'budget.turn.%' ORDER BY key",
        (_MAX_BINDING_BYTES + 1,),
    )
    try:
        while rows := cursor.fetchmany(256):
            for key, storage_type, length, value in rows:
                if (
                    type(key) is not str
                    or not key.startswith(_BINDING_PREFIX)
                    or storage_type != "text"
                    or type(length) is not int
                    or not 1 <= length <= _MAX_BINDING_BYTES
                    or type(value) is not bytes
                    or len(value) != length
                ):
                    raise PermissionError(_UNAVAILABLE)
                reservation_id = _exact_uuid(key.removeprefix(_BINDING_PREFIX))
                try:
                    binding = parse_contract_json(
                        BudgetTurnBindingV1,
                        value,
                        max_bytes=_MAX_BINDING_BYTES,
                        require_canonical=True,
                    )
                except Exception:
                    raise PermissionError(_UNAVAILABLE) from None
                reservation = reservations.get(reservation_id)
                if (
                    reservation is None
                    or reservation_id in bindings
                    or binding.household_id != household_id
                    or binding.request_id != reservation[0]
                    or binding.attempt_id != reservation[1]
                    or binding.turn_id.int == 0
                ):
                    raise PermissionError(_POLICY_UNAVAILABLE)
                bindings[reservation_id] = binding
    finally:
        cursor.close()
    if set(bindings) != set(reservations):
        raise PermissionError(_POLICY_UNAVAILABLE)
    return ({key: value[2] for key, value in reservations.items()}, bindings)


def _budget_storage_snapshot(
    transaction: UnitOfWorkProtocol,
    *,
    household_id: UUID,
    month_key: str,
    observed_at: datetime,
) -> tuple[
    object,
    object,
    tuple[int | None, int | None, int | None],
    tuple[FreezeState, FreezeReasonCode | None, datetime | None, bool],
]:
    reservation_months, bindings = _budget_scope(transaction, household_id)
    raw, updated_at = _select_bounded_setting(
        transaction,
        key=_REVIEW_KEY,
        maximum=_MAX_REVIEW_BYTES,
    )
    amounts: tuple[int | None, int | None, int | None]
    try:
        accounting = read_budget_accounting_snapshot(transaction, observed_at=observed_at)
        amounts = (
            accounting.commitments.settled_charges_micros_sgd,
            accounting.commitments.outstanding_reservations_micros_sgd,
            accounting.commitments.committed_micros_sgd,
        )
    except (BudgetAccountingUnavailable, TypeError, ValueError, OverflowError, SQLAlchemyError):
        amounts = (None, None, None)
    freeze_result: tuple[FreezeState, FreezeReasonCode | None, datetime | None, bool]
    try:
        freeze_row = _select_bounded_setting(
            transaction,
            key=f"{_FREEZE_PREFIX}{month_key}",
            maximum=_MAX_FREEZE_BYTES,
        )
        row: object = (
            None
            if freeze_row == (None, None)
            else (
                freeze_row[0],
                _setting_version(transaction, f"{_FREEZE_PREFIX}{month_key}"),
                freeze_row[1],
            )
        )
        freeze = assess_budget_freeze(row, month_key=month_key, observed_at=observed_at)
        if freeze.reservation_id is not None and (
            reservation_months.get(freeze.reservation_id) != month_key
            or freeze.reservation_id not in bindings
        ):
            freeze = BudgetFreezeAssessment("invalid", None, None, True, None)
        freeze_result = (
            freeze.state,
            freeze.reason_code,
            freeze.recorded_at,
            freeze.unknown_accounting,
        )
    except SQLAlchemyError:
        freeze_result = ("unavailable", None, None, True)
    return (raw, updated_at, amounts, freeze_result)


def _setting_version(transaction: UnitOfWorkProtocol, key: str) -> object:
    row = transaction.exec_driver_sql(
        "SELECT version FROM runtime_settings WHERE key=?",
        (key,),
    ).fetchone()
    return None if row is None else row[0]


def _budget_view(
    *,
    observed_at: datetime,
    month_key: str,
    accounting: tuple[int | None, int | None, int | None],
    freeze: tuple[FreezeState, FreezeReasonCode | None, datetime | None, bool],
    reviews: tuple[ProviderReviewAssessment, ...],
    prices: tuple[PriceAssessment, ...],
    fx: FxAssessment,
    sources: OwnerProviderBudgetReadSources,
) -> OwnerBudgetView:
    spent, reserved, projected = accounting
    freeze_state, reason_code, recorded_at, unknown_accounting = freeze
    if spent is None or reserved is None or projected is None:
        accounting_state: AccountingState = "unavailable"
    elif unknown_accounting:
        accounting_state = "unknown"
    else:
        accounting_state = "recorded"
    review_state = _aggregate_review(tuple(item.state for item in reviews))
    price_state = _aggregate_price(
        (*tuple(item.state for item in prices), fx.state),
    )
    budget_defaults = sources.provider_defaults.budget
    if freeze_state in {"present", "invalid"}:
        state: BudgetState = "hard_stopped"
    elif freeze_state == "unavailable" or accounting_state != "recorded" or projected is None:
        state = "unavailable"
    elif projected > budget_defaults.hard_limit_micros_sgd:
        state = "hard_stopped"
    elif review_state != "current" or price_state != "current":
        state = "unavailable"
    elif projected > budget_defaults.soft_limit_micros_sgd:
        state = "soft_warning"
    else:
        state = "ok"
    return OwnerBudgetView(
        generated_at=observed_at,
        month_key=month_key,
        timezone="Asia/Singapore",
        soft_limit_micros_sgd=budget_defaults.soft_limit_micros_sgd,
        hard_limit_micros_sgd=budget_defaults.hard_limit_micros_sgd,
        spent_micros_sgd=spent,
        reserved_micros_sgd=reserved,
        projected_micros_sgd=projected,
        accounting_state=accounting_state,
        freeze=OwnerBudgetFreezeView(
            state=freeze_state,
            reason_code=reason_code,
            recorded_at=recorded_at,
        ),
        state=state,
        provider_review_state=review_state,
        pricing_state=price_state,
        updated_at=None,
    )


__all__ = ["SqlOwnerProviderBudgetReader"]
