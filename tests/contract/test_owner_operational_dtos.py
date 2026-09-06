from __future__ import annotations

import copy
import importlib
from datetime import UTC, datetime
from types import ModuleType
from typing import cast
from uuid import UUID

import pytest
from pydantic import ValidationError
from tuntun_contracts.base import ContractModel

TARGET_OPERATIONAL_ROWS = (
    ("GET", "/api/v1/reachy", "Empty", "ReachyView"),
    (
        "POST",
        "/api/v1/reachy/gestures/{gesture}/test",
        "GestureTestRequest",
        "AcceptedOperationView",
    ),
    ("GET", "/api/v1/offline", "Empty", "OfflineCapabilityView"),
    (
        "POST",
        "/api/v1/offline/prompts/test",
        "OfflinePromptTestRequest",
        "AcceptedOperationView",
    ),
    ("GET", "/api/v1/privacy", "Empty", "PrivacyView"),
    ("POST", "/api/v1/privacy/activate", "PrivacyActivateRequest", "PrivacyView"),
    ("POST", "/api/v1/privacy/deactivate", "PrivacyDeactivateRequest", "PrivacyView"),
    ("GET", "/api/v1/access", "Empty", "AccessConfigView"),
    ("PATCH", "/api/v1/access", "AccessConfigPatchRequest", "AccessConfigView"),
)

SERVER_OWNED_AUTHORITY_FIELDS = frozenset(
    {
        "action_binding",
        "action_name",
        "actor_subject_id",
        "audience_authority",
        "consent_generation",
        "current_object_generation",
        "draft_commitment",
        "expected_access_version",
        "expected_budget_version",
        "expected_consent_receipt_id",
        "expected_feature_version",
        "expected_guardian_generation",
        "expected_lan_origin_generation",
        "expected_latest_receipt_id",
        "expected_object_generation",
        "expected_pricing_version",
        "expected_profile_version",
        "expected_provider_version",
        "expected_version",
        "expected_web_consent_receipt_id",
        "feature_generation",
        "guardian_generation",
        "household_id",
        "intent_commitment",
        "lan_origin_generation",
        "manifest_sha256",
        "owner_generation",
        "parameter_commitment",
        "parameters_commitment",
        "policy_version",
        "pricing_version",
        "privacy_generation",
        "profile_version",
        "proposal_id",
        "provider_generation",
        "provider_review_version",
        "registered_asset_id",
        "resource_id",
        "resource_scope",
        "session_id",
        "session_version",
        "subject_id",
        "target_profile_class",
        "turn_id",
    }
)

PRIVATE_OPERATIONAL_CONTENT_FIELDS = frozenset(
    {
        "api_key",
        "audio",
        "audio_b64",
        "camera",
        "camera_frame",
        "credential_hash",
        "face",
        "frame",
        "frame_b64",
        "operator_state",
        "pcm",
        "provider_body",
        "raw_reachy_payload",
        "reachy_ipv4",
        "secret",
        "ssh_target",
        "ssh_username",
        "transcript",
    }
)

UNSAFE_ACCESS_FIELDS = frozenset(
    {
        "allowed_host",
        "allowed_origin",
        "allow_public",
        "bind_host",
        "bind_port",
        "client_ip",
        "cookie_domain",
        "cors_origin",
        "host",
        "lan_origin",
        "origin",
        "port",
        "port_forward",
        "proxy_trust",
        "public_url",
        "scheme",
        "trusted_proxy",
        "wildcard",
    }
)


def _module(name: str) -> ModuleType:
    try:
        return importlib.import_module(name)
    except ModuleNotFoundError as error:
        raise AssertionError(f"missing public owner API contract module {name}") from error


def _dtos() -> ModuleType:
    return _module("tuntun_core.api.dtos")


def _operational_dtos() -> ModuleType:
    return _module("tuntun_core.api.operational_dtos")


def _route_rows() -> tuple[tuple[str, str, str, str], ...]:
    route_contract = _module("tuntun_core.api.route_contract")
    return tuple(
        (route.method, route.path, route.request, route.response)
        for route in route_contract.OWNER_API_V1_ROUTES
    )


def _uuid(value: int) -> UUID:
    return UUID(int=value)


def _resolve_model(name: str) -> type[ContractModel]:
    matches: list[type[ContractModel]] = []
    for module in (_dtos(), _operational_dtos()):
        candidate = getattr(module, name, None)
        if (
            isinstance(candidate, type)
            and issubclass(candidate, ContractModel)
            and candidate not in matches
        ):
            matches.append(candidate)
    assert len(matches) == 1, f"{name} must resolve to one public operational DTO"
    return matches[0]


def _valid_payloads(operational_dtos: ModuleType) -> dict[str, dict[str, object]]:
    now = datetime(2026, 8, 27, 12, 0, tzinfo=UTC)
    return {
        "ReachyView": {
            "state": "ready",
            "ready": True,
            "privacy_blocked": False,
            "gesture_tests": ({"gesture": "nod", "display_text": "Nod once."},),
            "updated_at": now,
        },
        "GestureTestRequest": {
            "idempotency_key": _uuid(101),
            "step_up_grant_id": None,
        },
        "AcceptedOperationView": {
            "operation_id": _uuid(102),
            "state": "accepted",
        },
        "OfflineCapabilityView": {
            "state": "ready",
            "offline_asr_available": True,
            "prompt_catalog_version": "guest-1",
            "prompt_tests": (
                {
                    "prompt_id": "guest_cloud_stt",
                    "language": "en",
                    "catalog_version": "guest-1",
                    "display_text": "Cloud STT consent prompt.",
                },
                {
                    "prompt_id": "guest_cloud_tts",
                    "language": "hinglish",
                    "catalog_version": "guest-1",
                    "display_text": "Cloud TTS consent prompt.",
                },
            ),
            "updated_at": now,
        },
        "OfflinePromptTestRequest": {
            "idempotency_key": _uuid(103),
            "step_up_grant_id": _uuid(104),
        },
        "PrivacyView": {
            "state": "active",
            "local_authority_closed": True,
            "edge_acknowledged": True,
            "missing_acknowledgements": (),
            "privacy_effects": (
                {
                    "effect_id": "p1.conversation_capture",
                    "privacy_generation": 42,
                    "state": "physically_verified",
                    "authority_revoked_at": now,
                    "stop_requested_at": now,
                    "acknowledged_at": now,
                    "physically_verified_at": now,
                    "deadline_at": now,
                    "controller": "reachy_core",
                    "reason_code": "privacy_shield",
                    "safe_message_id": "privacy.effect.conversation_capture",
                },
            ),
            "updated_at": now,
        },
        "PrivacyActivateRequest": {
            "idempotency_key": _uuid(105),
            "step_up_grant_id": None,
            "reason_code": "owner_console",
        },
        "PrivacyDeactivateRequest": {
            "idempotency_key": _uuid(106),
            "step_up_grant_id": _uuid(107),
        },
        "AccessConfigView": {
            "access_mode": "loopback",
            "lan_https": None,
            "updated_at": now,
        },
        "AccessConfigPatchRequest": {
            "idempotency_key": _uuid(108),
            "step_up_grant_id": _uuid(109),
            "desired_access": {"access_mode": "lan_https"},
        },
    }


def test_operational_slice_route_rows_are_exact_and_stop_before_audit() -> None:
    rows = _route_rows()
    start = rows.index(TARGET_OPERATIONAL_ROWS[0])
    end = rows.index(("GET", "/api/v1/audit", "AuditFilter", "AuditListView"))
    assert rows[start:end] == TARGET_OPERATIONAL_ROWS


def test_operational_route_dtos_cover_exact_route_contract_names_without_duplicates() -> None:
    operational_dtos = _operational_dtos()
    expected_names = (
        "ReachyView",
        "GestureTestRequest",
        "AcceptedOperationView",
        "OfflineCapabilityView",
        "OfflinePromptTestRequest",
        "PrivacyView",
        "PrivacyActivateRequest",
        "PrivacyDeactivateRequest",
        "AccessConfigView",
        "AccessConfigPatchRequest",
    )
    route_names = {row[2] for row in TARGET_OPERATIONAL_ROWS if row[2] != "Empty"} | {
        row[3] for row in TARGET_OPERATIONAL_ROWS if row[3] not in {"204", "Empty"}
    }
    assert route_names == set(expected_names)
    assert set(expected_names) <= set(operational_dtos.__all__)

    routed_models = operational_dtos.OPERATIONAL_ROUTE_DTO_MODELS
    assert type(routed_models) is tuple
    assert tuple(model.__name__ for model in routed_models) == expected_names
    assert len(routed_models) == len(set(routed_models)) == len(expected_names)
    assert {getattr(operational_dtos, name) for name in expected_names} == set(routed_models)
    assert routed_models.count(operational_dtos.AcceptedOperationView) == 1
    assert routed_models.count(operational_dtos.PrivacyActivateRequest) == 1
    assert routed_models.count(operational_dtos.PrivacyDeactivateRequest) == 1


def test_operational_public_dtos_are_strict_frozen_extra_forbid_and_registered() -> None:
    operational_dtos = _operational_dtos()
    assert (
        operational_dtos.OwnerApiModel,
        operational_dtos.BoundMutationRequest,
        operational_dtos.PreemptivePrivacyMutationRequest,
    ) == operational_dtos.OPERATIONAL_SHARED_BASE_MODELS
    assert operational_dtos.OPERATIONAL_OWNER_DTO_MODELS == (
        operational_dtos.OPERATIONAL_ROUTE_DTO_MODELS
        + operational_dtos.OPERATIONAL_SUPPORTING_DTO_MODELS
    )
    assert len(operational_dtos.OPERATIONAL_OWNER_DTO_MODELS) == len(
        set(operational_dtos.OPERATIONAL_OWNER_DTO_MODELS)
    )

    expected_supporting = (
        "ReachyGestureOptionView",
        "OfflinePromptOptionView",
        "OfflinePromptSelection",
        "PrivacyEffectStatusView",
        "LanHttpsAccessView",
        "AccessConfigSelection",
    )
    assert (
        tuple(model.__name__ for model in operational_dtos.OPERATIONAL_SUPPORTING_DTO_MODELS)
        == expected_supporting
    )

    valid_payloads = _valid_payloads(operational_dtos)
    for name, payload in valid_payloads.items():
        model = _resolve_model(name)
        assert issubclass(model, operational_dtos.OwnerApiModel)
        assert model.model_config.get("strict") is True
        assert model.model_config.get("extra") == "forbid"
        assert model.model_config.get("frozen") is True
        assert SERVER_OWNED_AUTHORITY_FIELDS.isdisjoint(model.model_fields)
        assert PRIVATE_OPERATIONAL_CONTENT_FIELDS.isdisjoint(model.model_fields)

        instance = model.model_validate(payload)
        with pytest.raises(ValidationError):
            instance.__class__.model_validate(payload | {"unexpected": "field"})
        with pytest.raises(ValidationError):
            instance.__class__.model_validate(payload | {"subject_id": _uuid(999)})
        with pytest.raises(ValidationError):
            instance.__class__.model_validate(payload | {"transcript": "hello"})

    with pytest.raises(ValidationError):
        valid_payloads["ReachyView"]["gesture_tests"] = ()
        operational_dtos.ReachyView.model_validate(valid_payloads["ReachyView"])


def test_offline_capability_accepts_truthful_asr_state_matrix() -> None:
    operational_dtos = _operational_dtos()
    valid = _valid_payloads(operational_dtos)["OfflineCapabilityView"]

    for state, offline_asr_available in (
        ("ready", True),
        ("privacy_blocked", True),
        ("unavailable", False),
    ):
        view = operational_dtos.OfflineCapabilityView.model_validate(
            valid | {"state": state, "offline_asr_available": offline_asr_available}
        )

        assert view.state == state
        assert view.offline_asr_available is offline_asr_available


@pytest.mark.parametrize(
    ("state", "offline_asr_available"),
    (
        ("ready", False),
        ("privacy_blocked", False),
        ("unavailable", True),
    ),
)
def test_offline_capability_rejects_untruthful_asr_state_matrix(
    state: str,
    offline_asr_available: bool,
) -> None:
    operational_dtos = _operational_dtos()
    valid = _valid_payloads(operational_dtos)["OfflineCapabilityView"]

    with pytest.raises(ValidationError, match="truthful"):
        operational_dtos.OfflineCapabilityView.model_validate(
            valid | {"state": state, "offline_asr_available": offline_asr_available}
        )


def test_operational_mutations_require_idempotency_and_nullable_step_up_grants() -> None:
    operational_dtos = _operational_dtos()
    ordinary_models = operational_dtos.OPERATIONAL_BOUND_MUTATION_REQUEST_MODELS
    all_models = operational_dtos.OPERATIONAL_DOMAIN_MUTATION_REQUEST_MODELS
    assert type(ordinary_models) is tuple
    assert type(all_models) is tuple
    assert ordinary_models == (
        operational_dtos.GestureTestRequest,
        operational_dtos.OfflinePromptTestRequest,
        operational_dtos.PrivacyDeactivateRequest,
        operational_dtos.AccessConfigPatchRequest,
    )
    assert all_models == (
        operational_dtos.GestureTestRequest,
        operational_dtos.OfflinePromptTestRequest,
        operational_dtos.PrivacyActivateRequest,
        operational_dtos.PrivacyDeactivateRequest,
        operational_dtos.AccessConfigPatchRequest,
    )

    valid_payloads = _valid_payloads(operational_dtos)
    for model in ordinary_models:
        assert issubclass(model, operational_dtos.BoundMutationRequest)
        assert model.model_fields["idempotency_key"].is_required()
        assert model.model_fields["step_up_grant_id"].is_required()
        payload = valid_payloads[model.__name__]
        assert model.model_validate(payload).idempotency_key == payload["idempotency_key"]

        missing_grant = dict(payload)
        missing_grant.pop("step_up_grant_id")
        with pytest.raises(ValidationError, match="step_up_grant_id"):
            model.model_validate(missing_grant)

    activate = operational_dtos.PrivacyActivateRequest.model_validate(
        valid_payloads["PrivacyActivateRequest"]
    )
    assert activate.step_up_grant_id is None
    with pytest.raises(ValidationError, match="step_up_grant_id"):
        operational_dtos.PrivacyActivateRequest.model_validate(
            valid_payloads["PrivacyActivateRequest"] | {"step_up_grant_id": _uuid(110)}
        )


def test_operational_mutations_reject_authority_content_and_internal_network_fields_recursively(
    operational_dtos: ModuleType | None = None,
) -> None:
    if operational_dtos is None:
        operational_dtos = _operational_dtos()
    valid_payloads = _valid_payloads(operational_dtos)
    nested_payload_fields = {
        operational_dtos.AccessConfigPatchRequest: "desired_access",
    }

    for model in operational_dtos.OPERATIONAL_DOMAIN_MUTATION_REQUEST_MODELS:
        payload = valid_payloads[model.__name__]
        for forbidden_field in (
            SERVER_OWNED_AUTHORITY_FIELDS
            | PRIVATE_OPERATIONAL_CONTENT_FIELDS
            | UNSAFE_ACCESS_FIELDS
        ):
            with pytest.raises(ValidationError):
                model.model_validate(dict(payload) | {forbidden_field: "client-controlled"})

        nested_field = nested_payload_fields.get(model)
        if nested_field is None:
            continue
        for forbidden_field in (
            SERVER_OWNED_AUTHORITY_FIELDS
            | PRIVATE_OPERATIONAL_CONTENT_FIELDS
            | UNSAFE_ACCESS_FIELDS
        ):
            nested_payload = copy.deepcopy(payload)
            desired = nested_payload[nested_field]
            assert isinstance(desired, dict)
            desired[forbidden_field] = "client-controlled"
            with pytest.raises(ValidationError):
                model.model_validate(nested_payload)


def test_reachy_gesture_registry_is_closed_bounded_and_not_raw_robot_payloads() -> None:
    operational_dtos = _operational_dtos()
    registry = operational_dtos.REACHY_GESTURE_TEST_REGISTRY
    assert type(registry) is tuple
    assert tuple(option.gesture for option in registry) == ("nod",)
    assert len(registry) == len({option.gesture for option in registry})

    valid = _valid_payloads(operational_dtos)["ReachyView"]
    for unsafe_option in (
        {"gesture": "dance", "display_text": "Dance."},
        {"gesture": "nod", "display_text": ""},
        {"gesture": "nod", "display_text": "x" * 257},
        {"gesture": "nod", "display_text": "Move arm\nnow."},
        {"gesture": "nod", "display_text": "Nod.", "raw_reachy_payload": {}},
    ):
        with pytest.raises(ValidationError):
            operational_dtos.ReachyView.model_validate(valid | {"gesture_tests": (unsafe_option,)})

    with pytest.raises(ValidationError):
        operational_dtos.GestureTestRequest.model_validate(
            {
                "idempotency_key": _uuid(201),
                "step_up_grant_id": None,
                "registered_asset_id": "gesture-wave-v1",
            }
        )


def test_offline_prompt_registry_is_closed_and_request_cannot_carry_transcripts_or_text() -> None:
    operational_dtos = _operational_dtos()
    registry = operational_dtos.OFFLINE_PROMPT_TEST_REGISTRY
    assert type(registry) is tuple
    assert len(registry) == 9
    assert len({(item.prompt_id, item.language) for item in registry}) == len(registry)
    assert {item.prompt_id for item in registry} == {
        "guest_cloud_stt",
        "guest_cloud_reasoning",
        "guest_cloud_tts",
    }
    assert {item.language for item in registry} == {"en", "hi", "hinglish"}
    assert {item.catalog_version for item in registry} == {"guest-1"}

    valid = _valid_payloads(operational_dtos)["OfflinePromptTestRequest"]
    for unsafe_field in ("desired_prompt", "prompt_id", "language", "prompt_text", "transcript"):
        with pytest.raises(ValidationError):
            operational_dtos.OfflinePromptTestRequest.model_validate(
                valid | {unsafe_field: "client-controlled"}
            )


def test_privacy_view_matches_runtime_acknowledgement_vocabulary_and_truthful_states() -> None:
    operational_dtos = _operational_dtos()
    now = datetime(2026, 8, 27, 12, 0, tzinfo=UTC)
    all_missing = (
        "reachy",
        "stt",
        "llm",
        "tts",
        "outputs",
        "graph",
        "ephemeral",
        "identity_buffers",
        "admin_cache",
    )
    degraded = operational_dtos.PrivacyView(
        state="degraded_local_blocked",
        local_authority_closed=True,
        edge_acknowledged=False,
        missing_acknowledgements=all_missing,
        privacy_effects=(
            {
                "effect_id": "p1.conversation_capture",
                "privacy_generation": 42,
                "state": "unverified",
                "authority_revoked_at": now,
                "stop_requested_at": now,
                "acknowledged_at": None,
                "physically_verified_at": None,
                "deadline_at": now,
                "controller": "reachy_core",
                "reason_code": "privacy_timeout",
                "safe_message_id": "privacy.effect.conversation_capture",
            },
        ),
        updated_at=now,
    )
    assert degraded.missing_acknowledgements == all_missing

    for invalid in (
        {
            "state": "active",
            "local_authority_closed": True,
            "edge_acknowledged": False,
            "missing_acknowledgements": (),
            "privacy_effects": (
                {
                    "effect_id": "p1.conversation_capture",
                    "privacy_generation": 42,
                    "state": "physically_verified",
                    "authority_revoked_at": now,
                    "stop_requested_at": now,
                    "acknowledged_at": now,
                    "physically_verified_at": now,
                    "deadline_at": now,
                    "controller": "reachy_core",
                    "reason_code": "privacy_shield",
                    "safe_message_id": "privacy.effect.conversation_capture",
                },
            ),
            "updated_at": now,
        },
        {
            "state": "degraded_local_blocked",
            "local_authority_closed": True,
            "edge_acknowledged": True,
            "missing_acknowledgements": ("reachy",),
            "privacy_effects": (
                {
                    "effect_id": "p1.conversation_capture",
                    "privacy_generation": 42,
                    "state": "unverified",
                    "authority_revoked_at": now,
                    "stop_requested_at": now,
                    "acknowledged_at": None,
                    "physically_verified_at": None,
                    "deadline_at": now,
                    "controller": "reachy_core",
                    "reason_code": "privacy_timeout",
                    "safe_message_id": "privacy.effect.conversation_capture",
                },
            ),
            "updated_at": now,
        },
        {
            "state": "degraded_local_blocked",
            "local_authority_closed": True,
            "edge_acknowledged": True,
            "missing_acknowledgements": ("stt", "stt"),
            "privacy_effects": (
                {
                    "effect_id": "p1.conversation_capture",
                    "privacy_generation": 42,
                    "state": "unverified",
                    "authority_revoked_at": now,
                    "stop_requested_at": now,
                    "acknowledged_at": None,
                    "physically_verified_at": None,
                    "deadline_at": now,
                    "controller": "reachy_core",
                    "reason_code": "privacy_timeout",
                    "safe_message_id": "privacy.effect.conversation_capture",
                },
            ),
            "updated_at": now,
        },
        {
            "state": "degraded_local_blocked",
            "local_authority_closed": True,
            "edge_acknowledged": True,
            "missing_acknowledgements": ("llm", "stt"),
            "privacy_effects": (
                {
                    "effect_id": "p1.conversation_capture",
                    "privacy_generation": 42,
                    "state": "unverified",
                    "authority_revoked_at": now,
                    "stop_requested_at": now,
                    "acknowledged_at": None,
                    "physically_verified_at": None,
                    "deadline_at": now,
                    "controller": "reachy_core",
                    "reason_code": "privacy_timeout",
                    "safe_message_id": "privacy.effect.conversation_capture",
                },
            ),
            "updated_at": now,
        },
    ):
        with pytest.raises(ValidationError):
            operational_dtos.PrivacyView.model_validate(invalid)


def test_privacy_view_requires_independent_effect_statuses() -> None:
    operational_dtos = _operational_dtos()
    now = datetime(2026, 8, 27, 12, 0, tzinfo=UTC)
    effect = {
        "effect_id": "p1.conversation_capture",
        "privacy_generation": 42,
        "state": "physically_verified",
        "authority_revoked_at": now,
        "stop_requested_at": now,
        "acknowledged_at": now,
        "physically_verified_at": now,
        "deadline_at": now,
        "controller": "reachy_core",
        "reason_code": "privacy_shield",
        "safe_message_id": "privacy.effect.conversation_capture",
    }

    view = operational_dtos.PrivacyView(
        state="active",
        local_authority_closed=True,
        edge_acknowledged=True,
        missing_acknowledgements=(),
        privacy_effects=(effect,),
        updated_at=now,
    )

    assert view.privacy_effects[0].effect_id == "p1.conversation_capture"
    assert view.privacy_effects[0].state == "physically_verified"

    for invalid in (
        {
            "state": "active",
            "local_authority_closed": True,
            "edge_acknowledged": True,
            "missing_acknowledgements": (),
            "privacy_effects": (),
            "updated_at": now,
        },
        {
            "state": "active",
            "local_authority_closed": True,
            "edge_acknowledged": True,
            "missing_acknowledgements": (),
            "privacy_effects": (effect | {"state": "acknowledged", "acknowledged_at": None},),
            "updated_at": now,
        },
        {
            "state": "inactive",
            "local_authority_closed": False,
            "edge_acknowledged": False,
            "missing_acknowledgements": (),
            "privacy_effects": (effect,),
            "updated_at": now,
        },
    ):
        with pytest.raises(ValidationError):
            operational_dtos.PrivacyView.model_validate(invalid)


def test_privacy_view_accepts_every_spec_registered_independent_effect_status() -> None:
    operational_dtos = _operational_dtos()
    now = datetime(2026, 8, 27, 12, 0, tzinfo=UTC)
    effect_ids = (
        "p1.conversation_capture",
        "p2.tuntun_home_dispatch",
        "p3.camera_outcomes",
        "p4.room_media_display",
        "p5.private_ai_desktop_robot",
        "p6.remote_plugin",
        "shared_display_projection",
    )
    effects = tuple(
        {
            "effect_id": effect_id,
            "privacy_generation": 42,
            "state": "physically_verified",
            "authority_revoked_at": now,
            "stop_requested_at": now,
            "acknowledged_at": now,
            "physically_verified_at": now,
            "deadline_at": now,
            "controller": "privacy_controller",
            "reason_code": "privacy_shield",
            "safe_message_id": f"privacy.effect.{effect_id}",
        }
        for effect_id in effect_ids
    )

    view = operational_dtos.PrivacyView(
        state="active",
        local_authority_closed=True,
        edge_acknowledged=True,
        missing_acknowledgements=(),
        privacy_effects=effects,
        updated_at=now,
    )

    assert tuple(effect.effect_id for effect in view.privacy_effects) == effect_ids


def test_access_config_is_loopback_by_default_and_lan_patch_cannot_express_public_networks() -> (
    None
):
    operational_dtos = _operational_dtos()
    now = datetime(2026, 8, 27, 12, 0, tzinfo=UTC)
    loopback = operational_dtos.AccessConfigView(updated_at=now)
    assert loopback.access_mode == "loopback"
    assert loopback.lan_https is None

    lan = operational_dtos.AccessConfigView(
        access_mode="lan_https",
        lan_https={
            "https_required": True,
            "passkey_required": True,
            "csrf_required": True,
        },
        updated_at=now,
    )
    assert lan.lan_https.https_required is True
    assert lan.lan_https.passkey_required is True
    assert lan.lan_https.csrf_required is True

    valid = _valid_payloads(operational_dtos)["AccessConfigPatchRequest"]
    operational_dtos.AccessConfigPatchRequest.model_validate(
        valid | {"desired_access": {"access_mode": "loopback"}}
    )
    for desired_access in (
        {"access_mode": "remote"},
        {"access_mode": "lan_https", "allowed_origin": "*"},
        {"access_mode": "lan_https", "public_url": "https://example.com"},
        {"access_mode": "lan_https", "port_forward": True},
        {"access_mode": "lan_https", "proxy_trust": True},
        {"access_mode": "lan_https", "https_required": False},
        {"access_mode": "lan_https", "passkey_required": False},
    ):
        with pytest.raises(ValidationError):
            operational_dtos.AccessConfigPatchRequest.model_validate(
                valid | {"desired_access": desired_access}
            )

    for unsafe_view in (
        {"access_mode": "loopback", "lan_https": {"https_required": True}, "updated_at": now},
        {"access_mode": "lan_https", "lan_https": None, "updated_at": now},
        {
            "access_mode": "lan_https",
            "lan_https": {
                "https_required": False,
                "passkey_required": True,
                "csrf_required": True,
            },
            "updated_at": now,
        },
    ):
        with pytest.raises(ValidationError):
            operational_dtos.AccessConfigView.model_validate(unsafe_view)


def test_operational_views_reject_coercion_naive_times_and_over_bound_collections() -> None:
    operational_dtos = _operational_dtos()
    valid_payloads = _valid_payloads(operational_dtos)
    prompt_tests = cast(
        tuple[object, ...],
        valid_payloads["OfflineCapabilityView"]["prompt_tests"],
    )

    with pytest.raises(ValidationError):
        operational_dtos.ReachyView.model_validate(valid_payloads["ReachyView"] | {"ready": 1})
    with pytest.raises(ValidationError, match="truthful"):
        operational_dtos.ReachyView.model_validate(
            valid_payloads["ReachyView"] | {"privacy_blocked": True}
        )
    with pytest.raises(ValidationError, match="unique"):
        operational_dtos.ReachyView.model_validate(
            valid_payloads["ReachyView"]
            | {
                "gesture_tests": (
                    {"gesture": "nod", "display_text": "Nod once."},
                    {"gesture": "nod", "display_text": "Nod again."},
                )
            }
        )
    with pytest.raises(ValidationError):
        operational_dtos.PrivacyView.model_validate(
            valid_payloads["PrivacyView"] | {"updated_at": datetime(2026, 8, 27, 12, 0)}
        )
    with pytest.raises(ValidationError):
        operational_dtos.OfflineCapabilityView.model_validate(
            valid_payloads["OfflineCapabilityView"] | {"prompt_tests": prompt_tests * 7}
        )
    with pytest.raises(ValidationError, match="unique"):
        operational_dtos.OfflineCapabilityView.model_validate(
            valid_payloads["OfflineCapabilityView"] | {"prompt_tests": prompt_tests * 2}
        )
    with pytest.raises(ValidationError):
        operational_dtos.PrivacyView.model_validate(
            valid_payloads["PrivacyView"]
            | {"missing_acknowledgements": tuple("reachy" for _ in range(9))}
        )
    with pytest.raises(ValidationError):
        operational_dtos.AcceptedOperationView.model_validate(
            {"operation_id": str(_uuid(102)), "state": "accepted"}
        )
