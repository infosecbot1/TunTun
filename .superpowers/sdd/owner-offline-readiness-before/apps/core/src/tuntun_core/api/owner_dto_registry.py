from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Final, Literal

from tuntun_core.api import (
    auth_dtos,
    identity_memory_dtos,
    lifecycle_dtos,
    operational_dtos,
    operational_read_dtos,
    owner_admin_dtos,
    profile_consent_dtos,
    provider_budget_read_dtos,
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
    StepUpGrantView,
    StepUpRequiredView,
)
from tuntun_core.api.route_contract import OWNER_API_V1_ROUTES, OwnerApiMethod

_EVENT_STREAM_SENTINEL_NAME: Final = "text/event-stream StatusEventView"
_EVENT_STREAM_SENTINEL_MEDIA_TYPE: Final = "text/event-stream"
_ATTACHMENT_STREAM_SENTINEL_MEDIA_TYPES: Final = (
    "application/json",
    "application/octet-stream",
)

type OwnerApiRouteSentinelKind = Literal[
    "empty_body",
    "no_content",
    "event_stream",
    "attachment_stream",
]
type OwnerApiRouteSentinelName = Literal[
    "Empty",
    "204",
    "text/event-stream StatusEventView",
    "bounded no-store attachment stream",
]


@dataclass(frozen=True, slots=True)
class OwnerApiRouteDtoTarget:
    """A route target that resolves to one concrete strict owner DTO class."""

    name: str
    model: type[OwnerApiModel]

    def __post_init__(self) -> None:
        if self.name != self.model.__name__:
            raise ValueError("route DTO target name must match its DTO class")
        _ensure_strict_owner_model(self.model)


@dataclass(frozen=True, slots=True)
class OwnerApiRouteUnionTarget:
    """A route target whose public wire name is a closed discriminated DTO union."""

    name: str
    discriminator: str
    variants: tuple[type[OwnerApiModel], ...]

    def __post_init__(self) -> None:
        if not self.name:
            raise ValueError("route union target requires a public wire name")
        if not self.discriminator:
            raise ValueError("route union target requires a discriminator")
        if not self.variants:
            raise ValueError("route union target requires at least one variant")
        if len(self.variants) != len(set(self.variants)):
            raise ValueError("route union target variants must be nonduplicated")
        for variant in self.variants:
            _ensure_strict_owner_model(variant)


@dataclass(frozen=True, slots=True)
class OwnerApiRouteSentinel:
    """A closed non-DTO route target such as an empty body or bounded stream."""

    name: OwnerApiRouteSentinelName
    kind: OwnerApiRouteSentinelKind
    media_type: str | None = None
    media_types: tuple[str, ...] = ()
    payload_model: type[OwnerApiModel] | None = None

    def __post_init__(self) -> None:
        if self.kind == "event_stream":
            if self.name != _EVENT_STREAM_SENTINEL_NAME:
                raise ValueError("event stream sentinel must use the frozen wire name")
            payload_model = self.payload_model
            if (
                self.media_type != _EVENT_STREAM_SENTINEL_MEDIA_TYPE
                or self.media_types
                or payload_model is None
            ):
                raise ValueError(
                    "event stream sentinel requires explicit media type and payload DTO"
                )
            _ensure_strict_owner_model(payload_model)
            if payload_model is not profile_consent_dtos.StatusEventView:
                raise ValueError(
                    "event stream sentinel payload must be profile_consent_dtos.StatusEventView"
                )
            return
        if self.payload_model is not None:
            raise ValueError("non-event sentinels must not carry a payload DTO")
        if self.kind == "attachment_stream" and (
            self.media_type is not None
            or self.media_types != _ATTACHMENT_STREAM_SENTINEL_MEDIA_TYPES
        ):
            raise ValueError("attachment stream sentinel requires exact download media types")
        if self.kind in {"empty_body", "no_content"} and (
            self.media_type is not None or self.media_types
        ):
            raise ValueError("empty and no-content sentinels must not carry media types")


type OwnerApiRouteTarget = OwnerApiRouteDtoTarget | OwnerApiRouteUnionTarget | OwnerApiRouteSentinel


@dataclass(frozen=True, slots=True)
class OwnerApiRouteDtoBinding:
    """A route contract row bound to closed request/response registry targets."""

    method: OwnerApiMethod
    path: str
    request: OwnerApiRouteTarget
    response: OwnerApiRouteTarget


def _frozen_mapping[K, V](items: Iterable[tuple[K, V]]) -> Mapping[K, V]:
    return MappingProxyType(dict(items))


def _owner_model_tuple(
    models: tuple[type[OwnerApiModel], ...],
) -> tuple[type[OwnerApiModel], ...]:
    return models


def _ensure_strict_owner_model(model: type[OwnerApiModel]) -> None:
    if not isinstance(model, type) or not issubclass(model, OwnerApiModel):
        raise RuntimeError(f"{model!r} is not an owner API DTO class")
    if model.model_config.get("strict") is not True:
        raise RuntimeError(f"{model.__name__} must be a strict owner API DTO")
    if model.model_config.get("extra") != "forbid":
        raise RuntimeError(f"{model.__name__} must forbid unexpected fields")
    if model.model_config.get("frozen") is not True:
        raise RuntimeError(f"{model.__name__} must be frozen")


def _unique_model_registry(
    models: Iterable[type[OwnerApiModel]],
) -> tuple[tuple[type[OwnerApiModel], ...], Mapping[str, type[OwnerApiModel]]]:
    ordered: list[type[OwnerApiModel]] = []
    by_name: dict[str, type[OwnerApiModel]] = {}
    seen_classes: set[type[OwnerApiModel]] = set()
    for model in models:
        _ensure_strict_owner_model(model)
        existing = by_name.get(model.__name__)
        if existing is not None:
            if existing is not model:
                raise RuntimeError(f"duplicate owner API DTO name: {model.__name__}")
            continue
        if model in seen_classes:
            continue
        seen_classes.add(model)
        ordered.append(model)
        by_name[model.__name__] = model
    return tuple(ordered), _frozen_mapping(by_name.items())


def _sentinels_by_name(
    sentinels: Iterable[OwnerApiRouteSentinel],
) -> Mapping[str, OwnerApiRouteSentinel]:
    by_name: dict[str, OwnerApiRouteSentinel] = {}
    for sentinel in sentinels:
        if sentinel.name in by_name:
            raise RuntimeError(f"duplicate owner API route sentinel: {sentinel.name}")
        by_name[sentinel.name] = sentinel
    return _frozen_mapping(by_name.items())


def _union_targets_by_name(
    union_targets: Iterable[OwnerApiRouteUnionTarget],
) -> Mapping[str, OwnerApiRouteUnionTarget]:
    by_name: dict[str, OwnerApiRouteUnionTarget] = {}
    for target in union_targets:
        if target.name in by_name:
            raise RuntimeError(f"duplicate owner API route union target: {target.name}")
        by_name[target.name] = target
    return _frozen_mapping(by_name.items())


def _format_name_list(names: Iterable[str]) -> str:
    return ", ".join(sorted(names))


def _ensure_disjoint_route_target_names(
    concrete_models_by_name: Mapping[str, type[OwnerApiModel]],
    union_targets_by_name: Mapping[str, OwnerApiRouteUnionTarget],
    sentinels_by_name: Mapping[str, OwnerApiRouteSentinel],
) -> None:
    concrete_names = set(concrete_models_by_name)
    union_names = set(union_targets_by_name)
    sentinel_names = set(sentinels_by_name)

    concrete_union_collisions = concrete_names & union_names
    if concrete_union_collisions:
        raise RuntimeError(
            "owner API route target names collide between concrete DTOs and union targets: "
            f"{_format_name_list(concrete_union_collisions)}"
        )

    concrete_sentinel_collisions = concrete_names & sentinel_names
    if concrete_sentinel_collisions:
        raise RuntimeError(
            "owner API route target names collide between concrete DTOs and sentinels: "
            f"{_format_name_list(concrete_sentinel_collisions)}"
        )

    union_sentinel_collisions = union_names & sentinel_names
    if union_sentinel_collisions:
        raise RuntimeError(
            "owner API route target names collide between union targets and sentinels: "
            f"{_format_name_list(union_sentinel_collisions)}"
        )


def _flatten_model_sources(
    sources: Iterable[tuple[type[OwnerApiModel], ...]],
) -> tuple[type[OwnerApiModel], ...]:
    return tuple(model for source in sources for model in source)


def _route_target_names() -> tuple[str, ...]:
    return tuple(
        dict.fromkeys(
            name for route in OWNER_API_V1_ROUTES for name in (route.request, route.response)
        )
    )


def _build_route_dto_registry(
    route_names: Iterable[str],
    concrete_models_by_name: Mapping[str, type[OwnerApiModel]],
    union_targets_by_name: Mapping[str, OwnerApiRouteUnionTarget],
    sentinels_by_name: Mapping[str, OwnerApiRouteSentinel],
) -> tuple[tuple[type[OwnerApiModel], ...], Mapping[str, type[OwnerApiModel]]]:
    _ensure_disjoint_route_target_names(
        concrete_models_by_name,
        union_targets_by_name,
        sentinels_by_name,
    )
    models_by_name: dict[str, type[OwnerApiModel]] = {}
    for name in route_names:
        if name in sentinels_by_name or name in union_targets_by_name:
            continue
        model = concrete_models_by_name.get(name)
        if model is None:
            raise RuntimeError(f"missing owner API DTO model for route target: {name}")
        models_by_name[name] = model
    return tuple(models_by_name.values()), _frozen_mapping(models_by_name.items())


def _build_route_targets(
    route_names: Iterable[str],
    direct_models_by_name: Mapping[str, type[OwnerApiModel]],
    union_targets_by_name: Mapping[str, OwnerApiRouteUnionTarget],
    sentinels_by_name: Mapping[str, OwnerApiRouteSentinel],
) -> Mapping[str, OwnerApiRouteTarget]:
    targets: dict[str, OwnerApiRouteTarget] = {}
    for name in route_names:
        sentinel = sentinels_by_name.get(name)
        if sentinel is not None:
            targets[name] = sentinel
            continue
        union_target = union_targets_by_name.get(name)
        if union_target is not None:
            targets[name] = union_target
            continue
        model = direct_models_by_name.get(name)
        if model is None:
            raise RuntimeError(f"missing owner API route target: {name}")
        targets[name] = OwnerApiRouteDtoTarget(name=name, model=model)
    return _frozen_mapping(targets.items())


def _build_route_bindings(
    targets_by_name: Mapping[str, OwnerApiRouteTarget],
) -> tuple[OwnerApiRouteDtoBinding, ...]:
    bindings: list[OwnerApiRouteDtoBinding] = []
    for route in OWNER_API_V1_ROUTES:
        request = targets_by_name.get(route.request)
        response = targets_by_name.get(route.response)
        if request is None:
            raise RuntimeError(f"missing owner API request target: {route.request}")
        if response is None:
            raise RuntimeError(f"missing owner API response target: {route.response}")
        bindings.append(
            OwnerApiRouteDtoBinding(
                method=route.method,
                path=route.path,
                request=request,
                response=response,
            )
        )
    return tuple(bindings)


def _build_bindings_by_key(
    bindings: Iterable[OwnerApiRouteDtoBinding],
) -> Mapping[tuple[OwnerApiMethod, str], OwnerApiRouteDtoBinding]:
    by_key: dict[tuple[OwnerApiMethod, str], OwnerApiRouteDtoBinding] = {}
    for binding in bindings:
        key = (binding.method, binding.path)
        if key in by_key:
            raise RuntimeError(f"duplicate owner API route key: {key}")
        by_key[key] = binding
    return _frozen_mapping(by_key.items())


OWNER_API_SHARED_BASE_DTO_MODELS: Final[tuple[type[OwnerApiModel], ...]] = (
    OwnerApiModel,
    BoundMutationRequest,
    PreemptivePrivacyMutationRequest,
)

OWNER_API_ROUTE_SENTINELS: Final[tuple[OwnerApiRouteSentinel, ...]] = (
    OwnerApiRouteSentinel(
        name="Empty",
        kind="empty_body",
    ),
    OwnerApiRouteSentinel(
        name="204",
        kind="no_content",
    ),
    OwnerApiRouteSentinel(
        name="text/event-stream StatusEventView",
        kind="event_stream",
        media_type="text/event-stream",
        payload_model=profile_consent_dtos.StatusEventView,
    ),
    OwnerApiRouteSentinel(
        name="bounded no-store attachment stream",
        kind="attachment_stream",
        media_types=_ATTACHMENT_STREAM_SENTINEL_MEDIA_TYPES,
    ),
)
OWNER_API_ROUTE_SENTINELS_BY_NAME: Final[Mapping[str, OwnerApiRouteSentinel]] = _sentinels_by_name(
    OWNER_API_ROUTE_SENTINELS
)

OWNER_API_ROUTE_UNION_TARGETS: Final[tuple[OwnerApiRouteUnionTarget, ...]] = (
    OwnerApiRouteUnionTarget(
        name="MemoryView",
        discriminator="projection_kind",
        variants=(
            identity_memory_dtos.OpaqueAdminMemoryView,
            identity_memory_dtos.MemoryBodyView,
        ),
    ),
)
OWNER_API_ROUTE_UNIONS_BY_NAME: Final[Mapping[str, OwnerApiRouteUnionTarget]] = (
    _union_targets_by_name(OWNER_API_ROUTE_UNION_TARGETS)
)

_CONCRETE_DTO_MODEL_SOURCES: Final[tuple[tuple[type[OwnerApiModel], ...], ...]] = (
    (
        *DOMAIN_MUTATION_REQUEST_MODELS,
        *PREEMPTIVE_PRIVACY_REQUEST_MODELS,
        StepUpRequiredView,
        StepUpGrantView,
        AcceptedOperationView,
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
    _owner_model_tuple(provider_budget_read_dtos.OWNER_PROVIDER_BUDGET_READ_DTO_MODELS),
    _owner_model_tuple(search_dtos.SEARCH_OWNER_DTO_MODELS),
    _owner_model_tuple(operational_dtos.OPERATIONAL_OWNER_DTO_MODELS),
    _owner_model_tuple(operational_read_dtos.OWNER_OPERATIONAL_READ_DTO_MODELS),
    _owner_model_tuple(lifecycle_dtos.LIFECYCLE_PUBLIC_DTO_MODELS),
)

OWNER_API_CONCRETE_DTO_MODELS, OWNER_API_CONCRETE_DTO_MODELS_BY_NAME = _unique_model_registry(
    _flatten_model_sources(_CONCRETE_DTO_MODEL_SOURCES)
)

_ROUTE_TARGET_NAMES: Final[tuple[str, ...]] = _route_target_names()
OWNER_API_ROUTE_DTO_MODELS, OWNER_API_ROUTE_DTO_MODELS_BY_NAME = _build_route_dto_registry(
    _ROUTE_TARGET_NAMES,
    OWNER_API_CONCRETE_DTO_MODELS_BY_NAME,
    OWNER_API_ROUTE_UNIONS_BY_NAME,
    OWNER_API_ROUTE_SENTINELS_BY_NAME,
)
OWNER_API_ROUTE_TARGETS_BY_NAME: Final[Mapping[str, OwnerApiRouteTarget]] = _build_route_targets(
    _ROUTE_TARGET_NAMES,
    OWNER_API_ROUTE_DTO_MODELS_BY_NAME,
    OWNER_API_ROUTE_UNIONS_BY_NAME,
    OWNER_API_ROUTE_SENTINELS_BY_NAME,
)
OWNER_API_ROUTE_BINDINGS: Final[tuple[OwnerApiRouteDtoBinding, ...]] = _build_route_bindings(
    OWNER_API_ROUTE_TARGETS_BY_NAME
)
OWNER_API_ROUTE_BINDINGS_BY_KEY: Final[
    Mapping[tuple[OwnerApiMethod, str], OwnerApiRouteDtoBinding]
] = _build_bindings_by_key(OWNER_API_ROUTE_BINDINGS)

OWNER_API_DOMAIN_MUTATION_REQUEST_MODEL_SOURCES: Final[
    Mapping[str, tuple[type[OwnerApiModel], ...]]
] = _frozen_mapping(
    (
        ("shared", DOMAIN_MUTATION_REQUEST_MODELS),
        (
            "auth_credentials",
            _owner_model_tuple(auth_dtos.AUTH_CREDENTIAL_DOMAIN_MUTATION_REQUEST_MODELS),
        ),
        (
            "profile_consent",
            _owner_model_tuple(profile_consent_dtos.PROFILE_CONSENT_DOMAIN_MUTATION_REQUEST_MODELS),
        ),
        (
            "identity_memory",
            _owner_model_tuple(identity_memory_dtos.IDENTITY_MEMORY_DOMAIN_MUTATION_REQUEST_MODELS),
        ),
        (
            "owner_admin",
            _owner_model_tuple(owner_admin_dtos.OWNER_ADMIN_DOMAIN_MUTATION_REQUEST_MODELS),
        ),
        (
            "operational",
            _owner_model_tuple(operational_dtos.OPERATIONAL_DOMAIN_MUTATION_REQUEST_MODELS),
        ),
        ("lifecycle", _owner_model_tuple(lifecycle_dtos.LIFECYCLE_DOMAIN_MUTATION_REQUEST_MODELS)),
    )
)
OWNER_API_DOMAIN_MUTATION_REQUEST_MODELS, _DOMAIN_MUTATION_MODELS_BY_NAME = _unique_model_registry(
    model for source in OWNER_API_DOMAIN_MUTATION_REQUEST_MODEL_SOURCES.values() for model in source
)

_route_target_name_set = frozenset(_ROUTE_TARGET_NAMES)
if set(OWNER_API_ROUTE_TARGETS_BY_NAME) != _route_target_name_set:
    raise RuntimeError("owner API route target registry drift")
if len(OWNER_API_ROUTE_BINDINGS) != len(OWNER_API_V1_ROUTES):
    raise RuntimeError("owner API route binding registry drift")


def resolve_owner_api_route_target(name: str) -> OwnerApiRouteTarget:
    try:
        return OWNER_API_ROUTE_TARGETS_BY_NAME[name]
    except KeyError as error:
        raise KeyError(f"unknown owner API route target: {name}") from error


def resolve_owner_api_concrete_dto(name: str) -> type[OwnerApiModel]:
    try:
        return OWNER_API_CONCRETE_DTO_MODELS_BY_NAME[name]
    except KeyError as error:
        raise KeyError(f"unknown owner API concrete DTO: {name}") from error


__all__ = (
    "OWNER_API_CONCRETE_DTO_MODELS",
    "OWNER_API_CONCRETE_DTO_MODELS_BY_NAME",
    "OWNER_API_DOMAIN_MUTATION_REQUEST_MODEL_SOURCES",
    "OWNER_API_DOMAIN_MUTATION_REQUEST_MODELS",
    "OWNER_API_ROUTE_BINDINGS",
    "OWNER_API_ROUTE_BINDINGS_BY_KEY",
    "OWNER_API_ROUTE_DTO_MODELS",
    "OWNER_API_ROUTE_DTO_MODELS_BY_NAME",
    "OWNER_API_ROUTE_SENTINELS",
    "OWNER_API_ROUTE_SENTINELS_BY_NAME",
    "OWNER_API_ROUTE_TARGETS_BY_NAME",
    "OWNER_API_ROUTE_UNION_TARGETS",
    "OWNER_API_ROUTE_UNIONS_BY_NAME",
    "OWNER_API_SHARED_BASE_DTO_MODELS",
    "OwnerApiRouteDtoBinding",
    "OwnerApiRouteDtoTarget",
    "OwnerApiRouteSentinel",
    "OwnerApiRouteSentinelKind",
    "OwnerApiRouteSentinelName",
    "OwnerApiRouteTarget",
    "OwnerApiRouteUnionTarget",
    "resolve_owner_api_concrete_dto",
    "resolve_owner_api_route_target",
)
