from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import TypeAdapter
from tuntun_contracts.actions import (
    ACTION_RESOURCE_TYPE_BY_NAME,
    ActionProposalDraft,
    ConsentActionDraft,
)
from tuntun_core.api.profile_consent_dtos import ConsentGrantFields
from tuntun_core.api.route_contract import OWNER_API_V1_ROUTES
from tuntun_core.config.settings import Settings
from tuntun_core.domain.profile import (
    ConsentPurpose,
    ConsentReceipt,
    GuestConsentPurpose,
    GuestSessionConsentReceipt,
)
from tuntun_core.offline import actions as offline_actions
from tuntun_core.services.policy.action_registry import ActionRegistry

from tests.integration.api.test_owner_app_composition import _app, _owner_headers, _request
from tests.unit.privacy.sqlcipher_support import migrated_sqlcipher_database

_FORBIDDEN = (
    "passive_discovery",
    "identity.discovery.enable",
    "identity.discovery.opt_out",
    "identity.candidate.confirm",
    "identity.candidate.dismiss",
    "unknown_identity_candidates",
)


def _assert_no_passive_identity(surface: object) -> None:
    exported = json.dumps(surface, sort_keys=True)
    for name in _FORBIDDEN:
        assert name not in exported, f"forbidden identity surface exported: {name}"


def _normalize_route_spelling(value: str) -> str:
    normalized = value.casefold()
    for separator in ("/", "-", "_"):
        normalized = normalized.replace(separator, ".")
    return ".".join(part for part in normalized.split(".") if part)


def _assert_no_forbidden_route_spellings(paths: set[str]) -> None:
    forbidden = tuple(_normalize_route_spelling(name) for name in _FORBIDDEN)
    for path in paths:
        normalized = _normalize_route_spelling(path)
        bounded = f".{normalized}."
        for name in forbidden:
            assert f".{name}." not in bounded, f"forbidden identity route exported: {path}"
        segments = set(normalized.split("."))
        assert segments.isdisjoint({"candidate", "candidates"}), f"candidate route exported: {path}"
        assert "reencounter" not in normalized.replace(".", ""), (
            f"reencounter route exported: {path}"
        )


@pytest.mark.parametrize(
    "path",
    (
        "/api/v1/identity-discovery-enable",
        "/api/v1/identity_discovery_opt_out",
        "/api/v1/identity-candidate-confirm",
        "/api/v1/identity_candidate_dismiss",
        "/api/v1/unknown-identity-candidates",
        "/api/v1/identity/candidate",
        "/api/v1/people/candidates",
        "/api/v1/re_encounter",
    ),
)
def test_route_absence_helper_rejects_separator_and_candidate_variants(path: str) -> None:
    with pytest.raises(AssertionError):
        _assert_no_forbidden_route_spellings({path})


def test_runtime_action_and_offline_registries_exclude_passive_identity() -> None:
    action_names = ActionRegistry.default().names()
    action_resources = dict(ACTION_RESOURCE_TYPE_BY_NAME)
    draft_schema = TypeAdapter(ActionProposalDraft).json_schema()
    offline_partitions = (
        (offline_actions.OFFLINE_READ_ONLY_INTENTS, "time_now"),
        (offline_actions.OFFLINE_PREEMPTIVE_INTENTS, "stop"),
        (offline_actions.OFFLINE_MUTATING_INTENTS, "timer_create"),
        (offline_actions.OFFLINE_CONSENT_INTENTS, "cloud_stt_consent_yes"),
    )
    offline_intents = offline_actions._REGISTERED_INTENTS

    assert "identity.enroll" in action_names
    assert action_resources["identity.enroll"] == "identity"
    assert "identity.enroll" in json.dumps(draft_schema)
    for partition, expected_member in offline_partitions:
        assert expected_member in partition
        assert partition <= offline_intents
    assert "no_match" in offline_intents
    _assert_no_passive_identity(
        {
            "registered_actions": sorted(action_names),
            "action_resources": action_resources,
            "draft_schema": draft_schema,
            "offline_intents": sorted(offline_intents),
        }
    )


def test_current_consent_contracts_exclude_discovery_and_candidates() -> None:
    purposes = [purpose.value for purpose in ConsentPurpose]
    guest_purpose_schema = TypeAdapter(GuestConsentPurpose).json_schema()
    schemas = {
        "subject_receipt": ConsentReceipt.model_json_schema(),
        "guest_receipt": GuestSessionConsentReceipt.model_json_schema(),
        "action_draft": ConsentActionDraft.model_json_schema(),
        "owner_grant": ConsentGrantFields.model_json_schema(),
    }

    assert {"face", "voice", "personalization"} <= set(purposes)
    assert guest_purpose_schema["enum"] == ["cloud_stt", "cloud_reasoning", "cloud_tts"]
    assert "purpose" in schemas["subject_receipt"]["properties"]
    assert {
        "challenge_id",
        "presentation_receipt_id",
        "purpose",
    } <= schemas["guest_receipt"]["properties"].keys()
    assert schemas["action_draft"]["properties"]["action_name"]["enum"] == [
        "consent.grant",
        "consent.revoke",
    ]
    assert "purpose" in schemas["action_draft"]["properties"]
    assert "purpose" in schemas["owner_grant"]["properties"]
    _assert_no_passive_identity(
        {"purposes": purposes, "guest_purpose_schema": guest_purpose_schema, **schemas}
    )


def test_live_settings_schema_and_defaults_exclude_passive_identity() -> None:
    schema = Settings.model_json_schema()
    defaults = Settings().model_dump(mode="json")

    assert "identity" in schema["properties"]
    assert defaults["identity"]["child_biometric_hard_expiry_days"] == 365
    assert schema["additionalProperties"] is False
    _assert_no_passive_identity({"schema": schema, "defaults": defaults})


@pytest.mark.asyncio
async def test_composed_owner_routes_and_capabilities_exclude_candidate_surfaces() -> None:
    app, _login, _sessions, _reads = _app()
    schema = app.openapi()
    registered = [
        {
            "path": route.path,
            "methods": sorted(route.methods or ()),
            "name": route.name,
        }
        for route in app._inner.routes
    ]
    contract = [route.model_dump(mode="json") for route in OWNER_API_V1_ROUTES]
    paths = {row["path"] for row in registered}
    contract_paths = {route.path for route in OWNER_API_V1_ROUTES}

    assert "/api/v1/auth/login/passkey/options" in paths
    assert "/api/v1/capabilities" in schema["paths"]
    assert "/api/v1/profiles" in contract_paths
    _assert_no_forbidden_route_spellings(paths | contract_paths)
    _assert_no_passive_identity(
        {"registered_routes": registered, "schema": schema, "route_contract": contract}
    )

    response = await _request(app, "GET", "/api/v1/capabilities", headers=_owner_headers())
    assert response.status_code == 200
    capabilities = response.json()
    assert capabilities["owner_search_available"] is True
    assert capabilities["feature_manifest_available"] is False
    assert "/api/v1/feature-manifest" not in paths
    _assert_no_passive_identity(capabilities)


@pytest.mark.asyncio
async def test_head_migrated_sqlcipher_schema_excludes_unknown_candidates(tmp_path: Path) -> None:
    async with migrated_sqlcipher_database(tmp_path, "identity-absence.sqlite3") as database:
        with database.engine.connect() as connection:
            cipher_version = connection.exec_driver_sql("PRAGMA cipher_version").scalar_one()
            revision = connection.exec_driver_sql(
                "SELECT version_num FROM alembic_version"
            ).scalar_one()
            schema = [
                dict(row)
                for row in connection.exec_driver_sql(
                    "SELECT type,name,tbl_name,sql FROM sqlite_master ORDER BY type,name"
                ).mappings()
            ]

        assert isinstance(cipher_version, str) and cipher_version
        assert revision == "0016_private_beta_child_trial_consent"
        tables = {row["name"] for row in schema if row["type"] == "table"}
        assert {"subjects", "biometric_templates", "enrollment_sessions"} <= tables
        assert "unknown_identity_candidates" not in tables
        _assert_no_passive_identity(schema)
