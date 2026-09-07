from __future__ import annotations

import importlib
from collections.abc import Iterator
from types import ModuleType
from typing import Annotated, Any, TypeAliasType, get_args, get_origin

import pytest
from pydantic import ConfigDict
from tuntun_contracts.base import ContractModel
from tuntun_core.api.auth_dtos import AuthCredentialRouteModel

from tests.contract.test_owner_api_contract import FORBIDDEN_CLIENT_AUTHORITY_FIELDS

OWNER_API_ROUTE_SENTINEL_NAMES = frozenset(
    {
        "Empty",
        "204",
        "text/event-stream StatusEventView",
        "bounded no-store attachment stream",
    }
)
OWNER_API_ROUTE_UNION_NAMES = frozenset({"MemoryView"})


def _module(module_name: str) -> ModuleType:
    return importlib.import_module(module_name)


def _route_rows() -> tuple[tuple[str, str, str, str], ...]:
    route_contract = _module("tuntun_core.api.route_contract")
    return tuple(
        (route.method, route.path, route.request, route.response)
        for route in route_contract.OWNER_API_V1_ROUTES
    )


def _route_names() -> tuple[str, ...]:
    return tuple(
        dict.fromkeys(
            name for row in _route_rows() for name in row[2:] if name not in {"Empty", "204"}
        )
    )


def _direct_route_dto_names() -> tuple[str, ...]:
    return tuple(
        name
        for name in _route_names()
        if name not in OWNER_API_ROUTE_SENTINEL_NAMES | OWNER_API_ROUTE_UNION_NAMES
    )


def _is_contract_model_class(candidate: Any) -> bool:
    return isinstance(candidate, type) and issubclass(candidate, ContractModel)


def _contract_models_from_annotation(annotation: Any) -> Iterator[type[ContractModel]]:
    if isinstance(annotation, TypeAliasType):
        yield from _contract_models_from_annotation(annotation.__value__)
        return
    origin = get_origin(annotation)
    if origin is Annotated:
        args = get_args(annotation)
        if args:
            yield from _contract_models_from_annotation(args[0])
        return
    if _is_contract_model_class(annotation):
        yield annotation
        return
    for arg in get_args(annotation):
        yield from _contract_models_from_annotation(arg)


def _model_and_nested_models(model: type[ContractModel]) -> Iterator[type[ContractModel]]:
    seen: set[type[ContractModel]] = set()
    stack = [model]
    while stack:
        candidate = stack.pop()
        if candidate in seen:
            continue
        seen.add(candidate)
        yield candidate
        for field in candidate.model_fields.values():
            stack.extend(_contract_models_from_annotation(field.rebuild_annotation()))


def test_owner_api_aggregate_route_registry_covers_every_route_name_exactly() -> None:
    registry = _module("tuntun_core.api.owner_dto_registry")

    route_names = set(_route_names())
    assert set(registry.OWNER_API_ROUTE_TARGETS_BY_NAME) == (
        route_names | {"Empty", "204", "bounded no-store attachment stream"}
    )
    assert set(registry.OWNER_API_ROUTE_DTO_MODELS_BY_NAME) == set(_direct_route_dto_names())
    assert set(registry.OWNER_API_ROUTE_UNIONS_BY_NAME) == {"MemoryView"}
    assert set(registry.OWNER_API_ROUTE_SENTINELS_BY_NAME) == OWNER_API_ROUTE_SENTINEL_NAMES

    assert (
        tuple(
            (binding.method, binding.path, binding.request.name, binding.response.name)
            for binding in registry.OWNER_API_ROUTE_BINDINGS
        )
        == _route_rows()
    )
    assert len(registry.OWNER_API_ROUTE_BINDINGS) == 61
    assert len(registry.OWNER_API_ROUTE_BINDINGS_BY_KEY) == 61
    for binding in registry.OWNER_API_ROUTE_BINDINGS:
        assert registry.OWNER_API_ROUTE_BINDINGS_BY_KEY[(binding.method, binding.path)] is binding


def test_owner_api_aggregate_direct_route_dtos_are_strict_unique_existing_classes() -> None:
    registry = _module("tuntun_core.api.owner_dto_registry")

    assert tuple(registry.OWNER_API_ROUTE_DTO_MODELS_BY_NAME) == _direct_route_dto_names()
    assert tuple(model.__name__ for model in registry.OWNER_API_ROUTE_DTO_MODELS) == (
        _direct_route_dto_names()
    )
    assert len(registry.OWNER_API_ROUTE_DTO_MODELS) == len(set(registry.OWNER_API_ROUTE_DTO_MODELS))

    for name, model in registry.OWNER_API_ROUTE_DTO_MODELS_BY_NAME.items():
        target = registry.resolve_owner_api_route_target(name)
        assert target.name == name
        assert target.model is model
        assert issubclass(model, ContractModel)
        assert model.model_config.get("strict") is True
        assert model.model_config.get("extra") == "forbid"
        assert model.model_config.get("frozen") is True


def test_owner_api_aggregate_route_sentinels_are_closed_explicit_values() -> None:
    registry = _module("tuntun_core.api.owner_dto_registry")
    profile_dtos = _module("tuntun_core.api.profile_consent_dtos")

    assert (
        registry.OwnerApiRouteSentinel(
            name="Empty",
            kind="empty_body",
        ),
        registry.OwnerApiRouteSentinel(
            name="204",
            kind="no_content",
        ),
        registry.OwnerApiRouteSentinel(
            name="text/event-stream StatusEventView",
            kind="event_stream",
            media_type="text/event-stream",
            payload_model=profile_dtos.StatusEventView,
        ),
        registry.OwnerApiRouteSentinel(
            name="bounded no-store attachment stream",
            kind="attachment_stream",
            media_types=("application/json", "application/octet-stream"),
        ),
    ) == registry.OWNER_API_ROUTE_SENTINELS

    for sentinel in registry.OWNER_API_ROUTE_SENTINELS:
        assert registry.OWNER_API_ROUTE_SENTINELS_BY_NAME[sentinel.name] is sentinel
        assert registry.resolve_owner_api_route_target(sentinel.name) is sentinel


def test_owner_api_aggregate_memory_view_is_explicit_closed_union_not_guessed_class() -> None:
    registry = _module("tuntun_core.api.owner_dto_registry")
    identity_dtos = _module("tuntun_core.api.identity_memory_dtos")

    target = registry.resolve_owner_api_route_target("MemoryView")
    assert target == registry.OwnerApiRouteUnionTarget(
        name="MemoryView",
        discriminator="projection_kind",
        variants=(identity_dtos.OpaqueAdminMemoryView, identity_dtos.MemoryBodyView),
    )
    assert {"MemoryView": target} == registry.OWNER_API_ROUTE_UNIONS_BY_NAME
    for variant in target.variants:
        assert issubclass(variant, identity_dtos.IdentityMemoryOwnerApiModel)
        assert variant.model_config.get("strict") is True
        assert variant.model_config.get("extra") == "forbid"
        assert variant.model_config.get("frozen") is True


def test_owner_api_aggregate_rejects_concrete_union_route_name_collision() -> None:
    registry = _module("tuntun_core.api.owner_dto_registry")

    class MemoryView(AuthCredentialRouteModel):
        display_text: str

    with pytest.raises(RuntimeError, match="concrete DTOs and union targets: MemoryView"):
        registry._build_route_dto_registry(
            ("MemoryView",),
            {"MemoryView": MemoryView},
            registry.OWNER_API_ROUTE_UNIONS_BY_NAME,
            registry.OWNER_API_ROUTE_SENTINELS_BY_NAME,
        )


def test_owner_api_aggregate_rejects_concrete_sentinel_route_name_collision() -> None:
    registry = _module("tuntun_core.api.owner_dto_registry")

    class Empty(AuthCredentialRouteModel):
        display_text: str

    with pytest.raises(RuntimeError, match="concrete DTOs and sentinels: Empty"):
        registry._build_route_dto_registry(
            ("Empty",),
            {"Empty": Empty},
            registry.OWNER_API_ROUTE_UNIONS_BY_NAME,
            registry.OWNER_API_ROUTE_SENTINELS_BY_NAME,
        )


def test_owner_api_aggregate_rejects_loose_event_stream_payload() -> None:
    registry = _module("tuntun_core.api.owner_dto_registry")

    class LooseStatusEventView(AuthCredentialRouteModel):
        model_config = ConfigDict(strict=False, extra="allow", frozen=False)

        display_text: str

    with pytest.raises(RuntimeError, match="LooseStatusEventView must be a strict owner API DTO"):
        registry.OwnerApiRouteSentinel(
            name="text/event-stream StatusEventView",
            kind="event_stream",
            media_type="text/event-stream",
            payload_model=LooseStatusEventView,
        )


def test_owner_api_aggregate_rejects_wrong_strict_event_stream_payload() -> None:
    registry = _module("tuntun_core.api.owner_dto_registry")

    StatusEventView = type(
        "StatusEventView",
        (AuthCredentialRouteModel,),
        {"__annotations__": {"display_text": str}, "__module__": __name__},
    )

    with pytest.raises(
        ValueError,
        match="event stream sentinel payload must be profile_consent_dtos.StatusEventView",
    ):
        registry.OwnerApiRouteSentinel(
            name="text/event-stream StatusEventView",
            kind="event_stream",
            media_type="text/event-stream",
            payload_model=StatusEventView,
        )


@pytest.mark.parametrize(
    "media_type,media_types",
    (
        ("application/octet-stream", ()),
        (None, ("application/octet-stream",)),
        (None, ("application/json",)),
        (None, ("application/octet-stream", "application/json")),
        (None, ("application/json", "application/octet-stream", "text/plain")),
    ),
)
def test_owner_api_attachment_sentinel_requires_exact_download_media_types(
    media_type: str | None,
    media_types: tuple[str, ...],
) -> None:
    registry = _module("tuntun_core.api.owner_dto_registry")

    with pytest.raises(
        ValueError,
        match="attachment stream sentinel requires exact download media types",
    ):
        registry.OwnerApiRouteSentinel(
            name="bounded no-store attachment stream",
            kind="attachment_stream",
            media_type=media_type,
            media_types=media_types,
        )


def test_owner_api_aggregate_mutation_registry_covers_all_slice_mutation_registries() -> None:
    registry = _module("tuntun_core.api.owner_dto_registry")
    shared_dtos = _module("tuntun_core.api.dtos")
    auth_dtos = _module("tuntun_core.api.auth_dtos")
    profile_dtos = _module("tuntun_core.api.profile_consent_dtos")
    identity_dtos = _module("tuntun_core.api.identity_memory_dtos")
    admin_dtos = _module("tuntun_core.api.owner_admin_dtos")
    operational_dtos = _module("tuntun_core.api.operational_dtos")
    lifecycle_dtos = _module("tuntun_core.api.lifecycle_dtos")

    sources = dict(registry.OWNER_API_DOMAIN_MUTATION_REQUEST_MODEL_SOURCES)
    assert sources == {
        "shared": shared_dtos.DOMAIN_MUTATION_REQUEST_MODELS,
        "auth_credentials": auth_dtos.AUTH_CREDENTIAL_DOMAIN_MUTATION_REQUEST_MODELS,
        "profile_consent": profile_dtos.PROFILE_CONSENT_DOMAIN_MUTATION_REQUEST_MODELS,
        "identity_memory": identity_dtos.IDENTITY_MEMORY_DOMAIN_MUTATION_REQUEST_MODELS,
        "owner_admin": admin_dtos.OWNER_ADMIN_DOMAIN_MUTATION_REQUEST_MODELS,
        "operational": operational_dtos.OPERATIONAL_DOMAIN_MUTATION_REQUEST_MODELS,
        "lifecycle": lifecycle_dtos.LIFECYCLE_DOMAIN_MUTATION_REQUEST_MODELS,
    }
    expected = tuple(dict.fromkeys(model for models in sources.values() for model in models))
    assert expected == registry.OWNER_API_DOMAIN_MUTATION_REQUEST_MODELS
    assert len(registry.OWNER_API_DOMAIN_MUTATION_REQUEST_MODELS) == len(
        set(registry.OWNER_API_DOMAIN_MUTATION_REQUEST_MODELS)
    )

    for model in registry.OWNER_API_DOMAIN_MUTATION_REQUEST_MODELS:
        assert model.__name__ in registry.OWNER_API_CONCRETE_DTO_MODELS_BY_NAME
        assert {"idempotency_key", "step_up_grant_id"} <= set(model.model_fields)
        assert model.model_fields["idempotency_key"].is_required()
        assert model.model_fields["step_up_grant_id"].is_required()


def test_owner_api_aggregate_request_models_reject_server_authority_fields_recursively() -> None:
    registry = _module("tuntun_core.api.owner_dto_registry")

    request_models = {
        binding.request.model
        for binding in registry.OWNER_API_ROUTE_BINDINGS
        if hasattr(binding.request, "model")
    }
    request_models.update(registry.OWNER_API_DOMAIN_MUTATION_REQUEST_MODELS)

    for model in sorted(request_models, key=lambda item: item.__name__):
        for nested_model in _model_and_nested_models(model):
            assert FORBIDDEN_CLIENT_AUTHORITY_FIELDS.isdisjoint(nested_model.model_fields), (
                f"{model.__name__} exposes server authority fields through {nested_model.__name__}"
            )


def test_owner_api_aggregate_resolvers_are_closed_to_stale_or_dynamic_names(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    registry = _module("tuntun_core.api.owner_dto_registry")
    auth_dtos = _module("tuntun_core.api.auth_dtos")

    class AccidentalDynamicView(AuthCredentialRouteModel):
        display_text: str

    monkeypatch.setattr(auth_dtos, "AccidentalDynamicView", AccidentalDynamicView, raising=False)

    with pytest.raises(KeyError, match="unknown owner API route target"):
        registry.resolve_owner_api_route_target("AccidentalDynamicView")
    with pytest.raises(KeyError, match="unknown owner API concrete DTO"):
        registry.resolve_owner_api_concrete_dto("AccidentalDynamicView")
