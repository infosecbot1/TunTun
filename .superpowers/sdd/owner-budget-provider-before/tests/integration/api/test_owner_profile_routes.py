from __future__ import annotations

import asyncio
import base64
import json
from dataclasses import replace
from datetime import timedelta
from uuid import UUID, uuid4

import httpx
import pytest
from tuntun_contracts.actions import (
    ActionBinding,
    ActionReceipt,
    ProfileActionDraft,
    ValidatedActionProposal,
)
from tuntun_contracts.base import Commitment
from tuntun_core.api.dtos import OneTimeDownloadView
from tuntun_core.api.mutations import PreparedMutation
from tuntun_core.api.owner_app import create_owner_app
from tuntun_core.api.owner_auth import OwnerRequestContext
from tuntun_core.api.profile_action_mapper import ProfileDeleteIntent, ProfileExportIntent
from tuntun_core.api.profile_mutations import OwnerProfileMutationPorts
from tuntun_core.services.data_lifecycle.deletion import ManagedBackupReconciliationPending

from tests.integration.api import test_owner_app_composition as owner_support


class Coordinator:
    def __init__(self):
        self.calls = []
        self.error = None
        self.proposal_id = uuid4()
        self.prepared_id = uuid4()
        self.receipt_id = uuid4()

    async def prepare(self, context, intent, idempotency_key):
        self.calls.append(("prepare", context, intent, idempotency_key))
        if self.error is not None:
            raise self.error
        commitment = Commitment(
            algorithm="HMAC-SHA-256",
            key_id="test-key",
            value_b64=base64.b64encode(bytes(32)).decode(),
        )
        draft = ProfileActionDraft(
            proposal_id=self.proposal_id,
            schema_version="1.0",
            action_name=intent.action_name,
            resource_type="profile",
            resource_id=intent.profile_id,
            subject_id=intent.profile_id,
            expected_version=1,
            parameters_commitment=commitment,
            uncertainty_micros=0,
            expires_at=owner_support._NOW + timedelta(minutes=4),
            idempotency_key=idempotency_key,
        )
        binding = ActionBinding(
            household_id=context.principal.household_id,
            proposal_id=draft.proposal_id,
            turn_id=uuid4(),
            idempotency_key=idempotency_key,
            action_name=intent.action_name,
            resource_type="profile",
            resource_id=intent.profile_id,
            parameter_commitment=commitment,
            policy_version="phase1-v1",
            session_id=context.principal.admin_session_id,
            subject_id=context.principal.subject_id,
        )
        return PreparedMutation(
            id=self.prepared_id,
            proposal=ValidatedActionProposal(
                draft=draft,
                binding=binding,
                resource_scope=f"profile:{intent.profile_id}",
                required_assurance="passkey_verified",
            ),
            display_text=f"Confirm {intent.exact_label}",
            expires_at=draft.expires_at,
        )

    async def execute(self, context, intent, idempotency_key, grant_id):
        self.calls.append(("execute", context, intent, idempotency_key, grant_id))
        if self.error is not None:
            raise self.error
        return ActionReceipt(
            receipt_id=self.receipt_id,
            proposal_id=self.proposal_id,
            household_id=context.principal.household_id,
            action_name=intent.action_name,
            resource_scope=f"profile:{intent.profile_id}",
            resource_id=intent.profile_id,
            idempotency_key=idempotency_key,
            outcome="executed",
            reason_code="executed",
            occurred_at=owner_support._NOW,
        )


@pytest.fixture
def fixture():
    coordinator = Coordinator()
    exports = []

    async def export_view(context, receipt):
        exports.append((context, receipt))
        return OneTimeDownloadView(one_time_token="x" * 43, expires_in_seconds=60)

    dependencies = owner_support._dependencies(
        login=owner_support._Login(),
        sessions=owner_support._Sessions(),
        reads=owner_support._read_ports(owner_support._Reads()),
    )
    ports = OwnerProfileMutationPorts(mutations=coordinator, export_view=export_view)
    app = create_owner_app(replace(dependencies, profile_mutations=ports))
    return app, coordinator, exports


def payload(export, *, grant=None):
    result = {
        "idempotency_key": str(uuid4()),
        "step_up_grant_id": grant,
        "exact_label": "Cafe\u0301",
    }
    if export:
        result["desired_export"] = {"format": "ttbk", "scope": "whole_profile"}
    return result


async def request(
    app,
    body,
    *,
    export,
    headers=None,
    raw=None,
    query="",
    omit_key=False,
    duplicate_key=False,
    profile_id=None,
):
    all_headers = {
        "Authorization": f"Tuntun {owner_support._TOKEN}",
        "DPoP": owner_support._PROOF,
        "Origin": "http://127.0.0.1:8787",
        "Content-Type": "application/json",
        "Idempotency-Key": body["idempotency_key"],
    }
    if headers is not None:
        all_headers.update(headers)
    if omit_key:
        del all_headers["Idempotency-Key"]
    header_pairs = list(all_headers.items())
    if duplicate_key:
        header_pairs.append(("Idempotency-Key", body["idempotency_key"]))
    path = f"/api/v1/profiles/{profile_id or owner_support._PROFILE_ID}" + (
        "/exports" if export else ""
    )
    transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 47000))
    async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1:8787") as client:
        return await client.request(
            "POST" if export else "DELETE",
            path + query,
            headers=header_pairs,
            content=raw if raw is not None else json.dumps(body, ensure_ascii=False).encode(),
        )


@pytest.mark.asyncio
@pytest.mark.parametrize("export", [True, False])
async def test_profile_routes_prepare_then_execute_exact_intent(fixture, export):
    app, coordinator, exports = fixture
    body = payload(export)
    first = await request(app, body, export=export)
    assert first.status_code == 428, first.text
    assert first.headers["cache-control"] == "no-store"
    assert first.json() == {
        "code": "step_up_required",
        "prepared_mutation_id": str(coordinator.prepared_id),
        "idempotency_key": body["idempotency_key"],
        "required_assurance": "passkey_verified",
        "display_text": "Confirm Cafe\u0301",
    }
    assert first.headers["dpop-nonce"] == owner_support._NEXT_NONCE
    assert len(coordinator.calls) == 1
    grant = uuid4()
    body["step_up_grant_id"] = str(grant)
    second = await request(app, body, export=export)
    assert second.status_code == 200, second.text
    assert second.headers["cache-control"] == "no-store"
    assert len(coordinator.calls) == 2
    kind, context, intent, key, grant_id = coordinator.calls[-1]
    assert kind == "execute" and type(context) is OwnerRequestContext
    assert type(intent) is (ProfileExportIntent if export else ProfileDeleteIntent)
    assert intent.exact_label.encode() == b"Cafe\xcc\x81"
    assert intent.profile_id == owner_support._PROFILE_ID
    assert key == UUID(body["idempotency_key"]) and grant_id == grant
    assert coordinator.calls[0][2] == intent
    if export:
        assert second.json() == {"one_time_token": "x" * 43, "expires_in_seconds": 60}
        assert exports[0][0] == context and exports[0][1].receipt_id == coordinator.receipt_id
    else:
        assert second.json() == {"operation_id": str(coordinator.receipt_id), "state": "executed"}
        assert exports == []


@pytest.mark.asyncio
@pytest.mark.parametrize("export", [True, False])
@pytest.mark.parametrize(
    "change",
    [
        "missing_label",
        "missing_grant",
        "authority",
        "wrong_header",
        "query",
        "duplicate",
        "control",
    ],
)
async def test_profile_routes_reject_untrusted_request_before_mapping(fixture, export, change):
    app, coordinator, _ = fixture
    body = payload(export)
    headers = None
    raw = None
    query = ""
    if change == "missing_label":
        del body["exact_label"]
    elif change == "missing_grant":
        del body["step_up_grant_id"]
    elif change == "authority":
        body["owner_generation"] = 123
    elif change == "wrong_header":
        headers = {"Idempotency-Key": str(uuid4())}
    elif change == "query":
        query = "?profile_id=other"
    elif change == "duplicate":
        raw = json.dumps(body).encode()[:-1] + b',"exact_label":"other"}'
    elif change == "control":
        body["exact_label"] = "private\u0085label"
    response = await request(app, body, export=export, headers=headers, raw=raw, query=query)
    assert response.status_code == 422, response.text
    assert coordinator.calls == []
    assert "private" not in response.text and "other" not in response.text


@pytest.mark.asyncio
async def test_profile_routes_authenticate_before_mapping(fixture):
    app, coordinator, _ = fixture
    response = await request(
        app, payload(True), export=True, headers={"Authorization": "Tuntun wrong"}
    )
    assert response.status_code == 401
    assert coordinator.calls == []


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "error,status",
    [
        (PermissionError("profile_confirmation_label_mismatch"), 403),
        (PermissionError("prepared_mutation_intent_mismatch"), 409),
        (KeyError("private lookup"), 409),
        (RuntimeError("private crash"), 503),
        (ManagedBackupReconciliationPending("private backup"), 503),
        (PermissionError("execution_ambiguous_requires_reconciliation"), 503),
    ],
)
async def test_profile_route_errors_are_content_free_and_not_success(fixture, error, status):
    app, coordinator, exports = fixture
    coordinator.error = error
    response = await request(app, payload(False, grant=str(uuid4())), export=False)
    assert response.status_code == status
    assert "private" not in response.text
    assert exports == []


@pytest.mark.asyncio
async def test_profile_route_preserves_cancellation(fixture):
    app, coordinator, _ = fixture
    coordinator.error = asyncio.CancelledError()
    with pytest.raises(asyncio.CancelledError):
        await request(app, payload(True), export=True)


def test_profile_route_openapi_documents_body_header_and_step_up(fixture):
    app, _, _ = fixture
    document = app.openapi()
    for method, path in [
        ("delete", "/api/v1/profiles/{profile_id}"),
        ("post", "/api/v1/profiles/{profile_id}/exports"),
    ]:
        operation = document["paths"][path][method]
        assert operation["requestBody"]["required"] is True
        schema = operation["requestBody"]["content"]["application/json"]["schema"]
        assert {"exact_label", "idempotency_key", "step_up_grant_id"} <= set(schema["required"])
        assert any(
            item["name"] == "Idempotency-Key" and item["required"]
            for item in operation["parameters"]
        )
        assert "428" in operation["responses"]


@pytest.mark.asyncio
@pytest.mark.parametrize("execute", [True, False])
@pytest.mark.parametrize("export", [True, False])
async def test_profile_routes_revalidate_before_publication(fixture, execute, export):
    app, coordinator, _ = fixture
    sessions = app._inner.state.owner_auth_ports.sessions
    sessions.reject_current_principal_after = 2
    response = await request(
        app, payload(export, grant=str(uuid4()) if execute else None), export=export
    )
    assert response.status_code == 401, response.text
    assert len(coordinator.calls) == 1
    assert sessions.current_principal_calls == 2
    assert "prepared_mutation_id" not in response.text and "one_time_token" not in response.text


@pytest.mark.asyncio
@pytest.mark.parametrize("variant", ["missing", "duplicate", "compact_path", "braced_path"])
async def test_profile_routes_require_canonical_path_and_single_key(fixture, variant):
    app, coordinator, _ = fixture
    profile_id = None
    if variant == "compact_path":
        profile_id = owner_support._PROFILE_ID.hex
    if variant == "braced_path":
        profile_id = "{" + str(owner_support._PROFILE_ID) + "}"
    response = await request(
        app,
        payload(True),
        export=True,
        omit_key=variant == "missing",
        duplicate_key=variant == "duplicate",
        profile_id=profile_id,
    )
    assert response.status_code == (400 if variant == "braced_path" else 422), response.text
    assert coordinator.calls == []


@pytest.mark.asyncio
@pytest.mark.parametrize("export", [True, False])
async def test_missing_profile_ports_cannot_prepare(fixture, export):
    app, coordinator, _ = fixture
    app._inner.state.owner_profile_mutation_ports = OwnerProfileMutationPorts()
    response = await request(app, payload(export), export=export)
    assert response.status_code == 503
    assert coordinator.calls == []


@pytest.mark.asyncio
async def test_export_without_result_port_cannot_prepare(fixture):
    app, coordinator, _ = fixture
    app._inner.state.owner_profile_mutation_ports = OwnerProfileMutationPorts(mutations=coordinator)
    response = await request(app, payload(True), export=True)
    assert response.status_code == 503
    assert coordinator.calls == []
