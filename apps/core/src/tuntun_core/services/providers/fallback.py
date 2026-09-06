from __future__ import annotations

import json
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from types import TracebackType
from typing import Literal, Protocol, Self, cast
from uuid import UUID, uuid4

from tuntun_contracts.base import Sensitivity, canonical_mapping_bytes
from tuntun_contracts.budget import LlmUsageUnits
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.provider import (
    ProviderName,
    ProviderResponse,
    RouteAuthorization,
    SanitizedProviderMessage,
    SanitizedProviderRequest,
)
from tuntun_core.services.providers.attempts import AttemptTemplate
from tuntun_core.services.providers.output_validator import AssistantTurn
from tuntun_core.services.providers.reasoning_wire import (
    build_openai_reasoning_wire_request,
    build_qwen_reasoning_wire_request,
)
from tuntun_core.services.storage_time import utc_storage
from tuntun_core.services.transactions.protocols import AsyncUnitOfWorkProtocol, UnitOfWorkProtocol

ProviderRouteState = Literal[
    "openai:claimed",
    "openai:proven_unsent",
    "openai:succeeded",
    "openai:ambiguous",
    "qwen:claimed",
    "qwen:authorized",
    "qwen:succeeded",
    "qwen:ambiguous",
]


class GatewayBackedReasoningClient(Protocol):
    gateway_boundary: Literal["ProviderGateway"]

    async def complete(self, request: SanitizedProviderRequest) -> ProviderResponse: ...


class ProviderRouteClaimStore(Protocol):
    async def begin_or_recover_primary(
        self,
        request_id: UUID,
        provider: Literal["openai"],
    ) -> ProviderRouteClaim | None: ...

    async def claim_primary_once(
        self,
        request_id: UUID,
        provider: Literal["openai"],
    ) -> ProviderRouteClaim | None: ...

    async def mark_primary_proven_unsent(
        self,
        generation_id: UUID,
        provider: Literal["openai"],
    ) -> bool: ...

    async def mark_ambiguous(
        self,
        generation_id: UUID,
        provider: Literal["openai"],
    ) -> None: ...

    async def transition_proven_unsent(
        self,
        generation_id: UUID,
        *,
        from_provider: Literal["openai"],
        to_provider: Literal["qwen"],
        fallback_template: AttemptTemplate,
        expires_at: datetime,
    ) -> ProviderRouteClaim | None: ...

    async def complete_if_current(
        self,
        generation_id: UUID,
        provider: Literal["openai", "qwen"],
    ) -> bool: ...


class ReasoningTemplateFactory(Protocol):
    def reasoning(
        self,
        draft: ReasoningRequestDraft,
        *,
        provider: Literal["openai", "qwen"],
        model: str,
    ) -> AttemptTemplate: ...


class Clock(Protocol):
    def now(self) -> datetime: ...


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


@dataclass(frozen=True, slots=True)
class ProviderRouteClaim:
    id: UUID
    request_id: UUID
    provider: Literal["openai", "qwen"]
    state: ProviderRouteState
    qwen_fallback_claim_id: UUID | None = None
    expires_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class ReasoningRequestDraft:
    request_id: UUID
    household_id: UUID
    subject_id: UUID | None
    session_id: UUID
    turn_id: UUID
    messages: tuple[tuple[Literal["system", "user", "assistant"], str], ...]
    allowed_tools: tuple[str, ...]
    max_output_tokens: int
    store: Literal[False]
    redaction_receipt_id: UUID
    consent_receipt_ids: tuple[UUID, ...]
    maximum_sensitivity: Sensitivity
    month_key: str
    max_input_bytes: int
    max_input_units: int
    timeout_ms: int

    def __post_init__(self) -> None:
        if (
            type(self.request_id) is not UUID
            or type(self.household_id) is not UUID
            or (self.subject_id is not None and type(self.subject_id) is not UUID)
            or type(self.session_id) is not UUID
            or type(self.turn_id) is not UUID
            or type(self.messages) is not tuple
            or not 1 <= len(self.messages) <= 32
            or type(self.allowed_tools) is not tuple
            or any(type(name) is not str or not name for name in self.allowed_tools)
            or type(self.max_output_tokens) is not int
            or not 1 <= self.max_output_tokens <= 16_384
            or self.store is not False
            or type(self.redaction_receipt_id) is not UUID
            or type(self.consent_receipt_ids) is not tuple
            or any(type(receipt_id) is not UUID for receipt_id in self.consent_receipt_ids)
            or len(set(self.consent_receipt_ids)) != len(self.consent_receipt_ids)
            or type(self.maximum_sensitivity) is not Sensitivity
            or type(self.month_key) is not str
            or not self.month_key
            or type(self.max_input_bytes) is not int
            or not 1 <= self.max_input_bytes <= 8_388_608
            or type(self.max_input_units) is not int
            or self.max_input_units < 1
            or type(self.timeout_ms) is not int
            or not 1_000 <= self.timeout_ms <= 120_000
        ):
            raise ValueError("reasoning_request_draft_invalid")
        for role, content in self.messages:
            if role not in {"system", "user", "assistant"} or type(content) is not str:
                raise ValueError("reasoning_request_draft_invalid")
            if not 1 <= len(content.encode("utf-8")) <= 32_000:
                raise ValueError("reasoning_request_draft_invalid")

    def to_provider_request(self, route: RouteAuthorization) -> SanitizedProviderRequest:
        if type(route) is not RouteAuthorization:
            raise TypeError("route must be an exact RouteAuthorization")
        if route.request_id != self.request_id:
            raise PermissionError("provider_request_route_mismatch")
        if self.allowed_tools:
            raise PermissionError("provider_request_tools_forbidden")
        return SanitizedProviderRequest(
            request_id=self.request_id,
            provider=ProviderName(route.provider),
            model=route.model,
            messages=tuple(
                SanitizedProviderMessage(role=role, content=content)
                for role, content in self.messages
            ),
            allowed_tools=(),
            max_output_tokens=self.max_output_tokens,
            store=False,
            redaction_receipt_id=self.redaction_receipt_id,
            route=route,
            timeout_ms=self.timeout_ms,
        )


def build_qwen_fallback_template(primary_template: AttemptTemplate) -> AttemptTemplate:
    if type(primary_template) is not AttemptTemplate:
        raise TypeError("primary_template must be an exact AttemptTemplate")
    if primary_template.purpose != "cloud_reasoning" or primary_template.category != "llm":
        raise ValueError("qwen fallback supports only reasoning templates")
    return replace(
        primary_template,
        provider="qwen",
        model="qwen3.7-plus",
    )


class ProductionReasoningTemplateFactory:
    def __init__(self, *, commitment_root: bytes, key_id: str) -> None:
        if type(commitment_root) is not bytes or len(commitment_root) != 32:
            raise ValueError("reasoning template commitment root must be 32 bytes")
        if type(key_id) is not str or not key_id:
            raise ValueError("reasoning template key id required")
        self._root = commitment_root
        self._key_id = key_id

    def reasoning(
        self,
        draft: ReasoningRequestDraft,
        *,
        provider: Literal["openai", "qwen"],
        model: str,
    ) -> AttemptTemplate:
        if type(draft) is not ReasoningRequestDraft:
            raise TypeError("draft must be an exact ReasoningRequestDraft")
        if draft.allowed_tools:
            raise PermissionError("reasoning_tools_forbidden")
        messages = tuple(
            SanitizedProviderMessage(role=role, content=content)
            for role, content in draft.messages
        )
        sanitized_input_commitment = commit_private(
            self._root,
            self._key_id,
            "provider.sanitized-input.v1",
            canonical_mapping_bytes(
                {
                    "allowed_tools": list(draft.allowed_tools),
                    "messages": [message.model_dump(mode="json") for message in messages],
                    "store": False,
                }
            ),
        )
        if provider == "openai":
            _, body = build_openai_reasoning_wire_request(
                model=model,
                messages=messages,
                allowed_tools=(),
                max_output_tokens=draft.max_output_tokens,
                store=draft.store,
                output_schema=AssistantTurn.model_json_schema(),
            )
        elif provider == "qwen":
            _, body = build_qwen_reasoning_wire_request(
                model=model,
                messages=messages,
                allowed_tools=(),
                max_output_tokens=draft.max_output_tokens,
                store=draft.store,
            )
        else:
            raise PermissionError("reasoning_provider_not_allowed")
        input_bytes = len(body)
        return AttemptTemplate(
            request_id=draft.request_id,
            purpose="cloud_reasoning",
            household_id=draft.household_id,
            subject_id=draft.subject_id,
            session_id=draft.session_id,
            turn_id=draft.turn_id,
            provider=provider,
            model=model,
            request_commitment=commit_private(
                self._root,
                self._key_id,
                "provider.request.cloud_reasoning",
                body,
            ),
            max_input_bytes=draft.max_input_bytes,
            max_input_units=draft.max_input_units,
            input_bytes=input_bytes,
            input_units=min(draft.max_input_units, input_bytes),
            privacy_receipt_id=draft.redaction_receipt_id,
            consent_receipt_ids=draft.consent_receipt_ids,
            maximum_sensitivity=draft.maximum_sensitivity,
            month_key=draft.month_key,
            category="llm",
            usage_ceiling=LlmUsageUnits(
                category="llm",
                input_tokens=draft.max_input_units,
                output_tokens=draft.max_output_tokens,
            ),
            sanitized_input_commitment=sanitized_input_commitment,
        )


class StaticReasoningTemplateFactory:
    def __init__(self, primary_template: AttemptTemplate) -> None:
        if type(primary_template) is not AttemptTemplate:
            raise TypeError("primary_template must be an exact AttemptTemplate")
        self._primary_template = primary_template

    def reasoning(
        self,
        draft: ReasoningRequestDraft,
        *,
        provider: Literal["openai", "qwen"],
        model: str,
    ) -> AttemptTemplate:
        if type(draft) is not ReasoningRequestDraft:
            raise TypeError("draft must be an exact ReasoningRequestDraft")
        if draft.request_id != self._primary_template.request_id:
            raise PermissionError("request_template_mismatch")
        return replace(self._primary_template, provider=provider, model=model)


def _claim_key(request_id: UUID) -> str:
    if type(request_id) is not UUID:
        raise TypeError("request_id must be an exact UUID")
    return f"provider.route-generation.{request_id}"


def _claim_json(
    *,
    generation_id: UUID,
    request_id: UUID,
    provider: Literal["openai", "qwen"],
    state: ProviderRouteState,
    now: datetime,
    extra: dict[str, object] | None = None,
) -> str:
    value: dict[str, object] = {
        "generation_id": str(generation_id),
        "provider": provider,
        "request_id": str(request_id),
        "schema_version": "tuntun.provider-route-generation.v1",
        "state": state,
        "updated_at": utc_storage(now.astimezone(UTC)),
    }
    if extra is not None:
        value.update(extra)
    return json.dumps(
        value,
        allow_nan=False,
        sort_keys=True,
        separators=(",", ":"),
    )


def _claim_mapping(value_json: object) -> dict[str, object]:
    if type(value_json) is not str:
        raise PermissionError("provider_route_claim_corrupt")
    try:
        value = json.loads(value_json)
        if not isinstance(value, dict):
            raise ValueError("not an object")
    except Exception:
        raise PermissionError("provider_route_claim_corrupt") from None
    return cast(dict[str, object], value)


def _parse_optional_uuid(value: object) -> UUID | None:
    if value is None:
        return None
    try:
        return UUID(str(value))
    except Exception:
        raise PermissionError("provider_route_claim_corrupt") from None


def _parse_optional_datetime(value: object) -> datetime | None:
    if value is None:
        return None
    if type(value) is not str:
        raise PermissionError("provider_route_claim_corrupt")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise PermissionError("provider_route_claim_corrupt") from None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise PermissionError("provider_route_claim_corrupt")
    return parsed.astimezone(UTC)


def _load_claim(value_json: object) -> ProviderRouteClaim:
    value = _claim_mapping(value_json)
    try:
        generation_id = UUID(str(value["generation_id"]))
        request_id = UUID(str(value["request_id"]))
        provider = value["provider"]
        state = value["state"]
    except Exception:
        raise PermissionError("provider_route_claim_corrupt") from None
    if provider not in {"openai", "qwen"} or state not in {
        "openai:claimed",
        "openai:proven_unsent",
        "openai:succeeded",
        "openai:ambiguous",
        "qwen:claimed",
        "qwen:authorized",
        "qwen:succeeded",
        "qwen:ambiguous",
    }:
        raise PermissionError("provider_route_claim_corrupt")
    return ProviderRouteClaim(
        id=generation_id,
        request_id=request_id,
        provider=cast(Literal["openai", "qwen"], provider),
        state=cast(ProviderRouteState, state),
        qwen_fallback_claim_id=_parse_optional_uuid(value.get("qwen_fallback_claim_id")),
        expires_at=_parse_optional_datetime(value.get("expires_at")),
    )


def _qwen_claim_extra(
    template: AttemptTemplate,
    *,
    qwen_fallback_claim_id: UUID,
    expires_at: datetime,
) -> dict[str, object]:
    if (
        type(template) is not AttemptTemplate
        or template.provider != "qwen"
        or template.model != "qwen3.7-plus"
        or template.purpose != "cloud_reasoning"
        or template.sanitized_input_commitment is None
    ):
        raise PermissionError("provider_route_claim_invalid")
    if (
        type(expires_at) is not datetime
        or expires_at.tzinfo is None
        or expires_at.utcoffset() is None
    ):
        raise TypeError("qwen claim expiry must be timezone-aware")
    return {
        "expires_at": utc_storage(expires_at.astimezone(UTC)),
        "household_id": str(template.household_id),
        "model": template.model,
        "qwen_fallback_claim_id": str(qwen_fallback_claim_id),
        "request_commitment": template.request_commitment.model_dump(mode="json"),
        "sanitized_input_commitment": template.sanitized_input_commitment.model_dump(mode="json"),
        "session_id": str(template.session_id),
        "subject_id": None if template.subject_id is None else str(template.subject_id),
        "turn_id": str(template.turn_id),
    }


class SqlProviderRouteClaimStore:
    def __init__(self, uow_factory: AsyncUnitOfWorkFactory, clock: Clock) -> None:
        self._uow_factory = uow_factory
        self._clock = clock

    async def claim_primary_once(
        self,
        request_id: UUID,
        provider: Literal["openai"],
    ) -> ProviderRouteClaim | None:
        if provider != "openai":
            raise PermissionError("provider_route_claim_invalid")
        existing = await self._require_by_request_id(request_id)
        if existing is not None:
            return None
        generation_id = uuid4()
        now = self._now()
        value = _claim_json(
            generation_id=generation_id,
            request_id=request_id,
            provider=provider,
            state="openai:claimed",
            now=now,
        )
        async with self._uow_factory() as uow:
            inserted = await uow.run_sync(
                lambda tx: (
                    tx.exec_driver_sql(
                        "INSERT INTO runtime_settings(key,value_json,version,updated_at) "
                        "VALUES(?,?,1,?) ON CONFLICT(key) DO NOTHING",
                        (_claim_key(request_id), value, utc_storage(now)),
                    ).rowcount
                )
            )
            await uow.commit()
        if inserted != 1:
            return None
        return ProviderRouteClaim(
            id=generation_id,
            request_id=request_id,
            provider="openai",
            state="openai:claimed",
        )

    async def begin_or_recover_primary(
        self,
        request_id: UUID,
        provider: Literal["openai"],
    ) -> ProviderRouteClaim | None:
        if provider != "openai":
            raise PermissionError("provider_route_claim_invalid")
        claimed = await self.claim_primary_once(request_id, provider)
        if claimed is not None:
            return claimed
        existing = await self._require_by_request_id(request_id)
        if existing is None:
            raise PermissionError("provider_route_claim_corrupt")
        if existing.state == "openai:proven_unsent":
            return existing
        if existing.state == "openai:claimed":
            await self._transition_by_generation(
                existing.id,
                expected_state="openai:claimed",
                new_provider="openai",
                new_state="openai:ambiguous",
            )
            return None
        if existing.state in {"qwen:claimed", "qwen:authorized"}:
            await self._transition_by_generation(
                existing.id,
                expected_state=existing.state,
                new_provider="qwen",
                new_state="qwen:ambiguous",
            )
            return None
        return None

    async def mark_primary_proven_unsent(
        self,
        generation_id: UUID,
        provider: Literal["openai"],
    ) -> bool:
        if provider != "openai":
            raise PermissionError("provider_route_claim_invalid")
        return await self._transition_by_generation(
            generation_id,
            expected_state="openai:claimed",
            new_provider="openai",
            new_state="openai:proven_unsent",
        )

    async def mark_ambiguous(
        self,
        generation_id: UUID,
        provider: Literal["openai"],
    ) -> None:
        if provider != "openai":
            raise PermissionError("provider_route_claim_invalid")
        await self._transition_by_generation(
            generation_id,
            expected_state="openai:claimed",
            new_provider="openai",
            new_state="openai:ambiguous",
        )

    async def transition_proven_unsent(
        self,
        generation_id: UUID,
        *,
        from_provider: Literal["openai"],
        to_provider: Literal["qwen"],
        fallback_template: AttemptTemplate,
        expires_at: datetime,
    ) -> ProviderRouteClaim | None:
        if (from_provider, to_provider) != ("openai", "qwen"):
            raise PermissionError("provider_route_claim_invalid")
        qwen_fallback_claim_id = uuid4()
        extra = _qwen_claim_extra(
            fallback_template,
            qwen_fallback_claim_id=qwen_fallback_claim_id,
            expires_at=expires_at,
        )
        changed = await self._transition_by_generation(
            generation_id,
            expected_state="openai:proven_unsent",
            new_provider="qwen",
            new_state="qwen:claimed",
            extra=extra,
        )
        if not changed:
            return None
        claim = await self._require_generation(generation_id)
        if claim.state != "qwen:claimed" or claim.qwen_fallback_claim_id != qwen_fallback_claim_id:
            raise PermissionError("provider_route_claim_corrupt")
        return claim

    async def complete_if_current(
        self,
        generation_id: UUID,
        provider: Literal["openai", "qwen"],
    ) -> bool:
        expected_state: ProviderRouteState = (
            "openai:claimed" if provider == "openai" else "qwen:authorized"
        )
        new_state: ProviderRouteState = (
            "openai:succeeded" if provider == "openai" else "qwen:succeeded"
        )
        return await self._transition_by_generation(
            generation_id,
            expected_state=expected_state,
            new_provider=provider,
            new_state=new_state,
        )

    async def _require_generation(self, generation_id: UUID) -> ProviderRouteClaim:
        async with self._uow_factory() as uow:
            value_json = await uow.run_sync(lambda tx: self._select_claim_json(tx, generation_id))
            await uow.rollback()
        if value_json is None:
            raise PermissionError("provider_route_claim_corrupt")
        return _load_claim(value_json)

    async def _require_by_request_id(self, request_id: UUID) -> ProviderRouteClaim | None:
        async with self._uow_factory() as uow:
            value_json = await uow.run_sync(
                lambda tx: self._select_claim_json_by_request_id(tx, request_id)
            )
            await uow.rollback()
        if value_json is None:
            return None
        return _load_claim(value_json)

    @staticmethod
    def _select_claim_json(
        transaction: UnitOfWorkProtocol,
        generation_id: UUID,
    ) -> str | None:
        row = transaction.exec_driver_sql(
            "SELECT value_json FROM runtime_settings "
            "WHERE json_extract(value_json,'$.generation_id')=?",
            (str(generation_id),),
        ).fetchone()
        if row is None:
            return None
        if type(row[0]) is not str:
            raise PermissionError("provider_route_claim_corrupt")
        return row[0]

    @staticmethod
    def _select_claim_json_by_request_id(
        transaction: UnitOfWorkProtocol,
        request_id: UUID,
    ) -> str | None:
        row = transaction.exec_driver_sql(
            "SELECT value_json FROM runtime_settings WHERE key=?",
            (_claim_key(request_id),),
        ).fetchone()
        if row is None:
            return None
        if type(row[0]) is not str:
            raise PermissionError("provider_route_claim_corrupt")
        return row[0]

    async def _transition_by_generation(
        self,
        generation_id: UUID,
        *,
        expected_state: ProviderRouteState,
        new_provider: Literal["openai", "qwen"],
        new_state: ProviderRouteState,
        extra: dict[str, object] | None = None,
    ) -> bool:
        now = self._now()
        async with self._uow_factory() as uow:
            changed = await uow.run_sync(
                lambda tx: self._update_locked(
                    tx,
                    generation_id=generation_id,
                    expected_state=expected_state,
                    new_provider=new_provider,
                    new_state=new_state,
                    now=now,
                    extra=extra,
                )
            )
            await uow.commit()
        return changed

    @staticmethod
    def _update_locked(
        transaction: UnitOfWorkProtocol,
        *,
        generation_id: UUID,
        expected_state: ProviderRouteState,
        new_provider: Literal["openai", "qwen"],
        new_state: ProviderRouteState,
        now: datetime,
        extra: dict[str, object] | None = None,
    ) -> bool:
        row = transaction.exec_driver_sql(
            "SELECT key,value_json FROM runtime_settings "
            "WHERE json_extract(value_json,'$.generation_id')=?",
            (str(generation_id),),
        ).fetchone()
        if row is None:
            return False
        current = _load_claim(row[1])
        if current.state != expected_state:
            return False
        current_mapping = _claim_mapping(row[1])
        preserved = {
            key: value
            for key, value in current_mapping.items()
            if key
            not in {
                "generation_id",
                "provider",
                "request_id",
                "schema_version",
                "state",
                "updated_at",
            }
        }
        if extra is not None:
            preserved.update(extra)
        value = _claim_json(
            generation_id=current.id,
            request_id=current.request_id,
            provider=new_provider,
            state=new_state,
            now=now,
            extra=preserved,
        )
        changed = transaction.exec_driver_sql(
            "UPDATE runtime_settings SET value_json=?,version=version+1,updated_at=? "
            "WHERE key=? AND value_json=?",
            (value, utc_storage(now), row[0], row[1]),
        ).rowcount
        return changed == 1

    def _now(self) -> datetime:
        now = self._clock.now()
        if type(now) is not datetime or now.tzinfo is None or now.utcoffset() is None:
            raise RuntimeError("provider route claim clock must return an aware datetime")
        return now.astimezone(UTC)


def require_gateway_backed_client(value: object) -> GatewayBackedReasoningClient:
    complete = getattr(value, "complete", None)
    if getattr(value, "gateway_boundary", None) != "ProviderGateway" or not callable(complete):
        raise TypeError("expected a gateway-backed provider client")
    return cast(GatewayBackedReasoningClient, value)
