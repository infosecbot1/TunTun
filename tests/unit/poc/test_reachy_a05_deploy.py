from __future__ import annotations

import hashlib
from uuid import UUID

import pytest
from tuntun_contracts.base import canonical_bytes
from tuntun_contracts.poc.framing import PttInputMode
from tuntun_core.adapters.reachy.commissioning import ReachyA05StateStatus
from tuntun_core.adapters.reachy.deploy_a05 import (
    ReachyA05BundleDescriptor,
    ReachyA05DeploymentError,
    ReachyA05DeploymentService,
)
from tuntun_core.adapters.reachy.ssh_forced import DispatchVerb, SshDispatcherResponse

from tests.fixtures.reachy_a05_commissioning import deployment_for_status, valid_commissioning_state

OPERATION_ID = UUID("71000000-0000-4000-8000-000000000001")
BUNDLE_SHA256 = "b" * 64


class _RecordingBridge:
    def __init__(self) -> None:
        self.calls: list[tuple[DispatchVerb, int, dict[str, object], bytes]] = []

    async def dispatch(
        self,
        verb: DispatchVerb,
        *,
        operation_id: UUID,
        expected_generation: int,
        payload: dict[str, object],
        artifact_bytes: bytes = b"",
    ) -> SshDispatcherResponse:
        self.calls.append((verb, expected_generation, dict(payload), artifact_bytes))
        if verb is DispatchVerb.STAGE:
            return _response(
                operation_id,
                generation=expected_generation + 1,
                status=ReachyA05StateStatus.STAGED,
                payload={
                    "active_bundle_sha256": None,
                    "staged_bundle_sha256": payload["bundle_sha256"],
                },
            )
        if verb is DispatchVerb.ACTIVATE:
            return _response(
                operation_id,
                generation=expected_generation + 1,
                status=ReachyA05StateStatus.ACTIVE,
                payload={
                    "active_bundle_sha256": payload["bundle_sha256"],
                    "staged_bundle_sha256": None,
                },
            )
        if verb is DispatchVerb.REMOVE:
            return _response(
                operation_id,
                generation=expected_generation + 1,
                status=ReachyA05StateStatus.REMOVED,
                payload={
                    "active_bundle_sha256": None,
                    "staged_bundle_sha256": None,
                    "verified_absent": payload["bundle_sha256"],
                },
            )
        if verb is DispatchVerb.VERIFY_ABSENT:
            return _response(
                operation_id,
                generation=expected_generation,
                status=ReachyA05StateStatus.REMOVED,
                payload={
                    "active_bundle_sha256": None,
                    "staged_bundle_sha256": None,
                    "verified_absent": payload["bundle_sha256"],
                },
            )
        raise AssertionError(f"unexpected verb {verb}")


class _WrongOperationIdBridge(_RecordingBridge):
    async def dispatch(
        self,
        verb: DispatchVerb,
        *,
        operation_id: UUID,
        expected_generation: int,
        payload: dict[str, object],
        artifact_bytes: bytes = b"",
    ) -> SshDispatcherResponse:
        response = await super().dispatch(
            verb,
            operation_id=operation_id,
            expected_generation=expected_generation,
            payload=payload,
            artifact_bytes=artifact_bytes,
        )
        return response.model_copy(
            update={"operation_id": UUID("71000000-0000-4000-8000-000000009999")}
        )


def _response(
    operation_id: UUID,
    *,
    generation: int,
    status: ReachyA05StateStatus,
    payload: dict[str, object],
) -> SshDispatcherResponse:
    return SshDispatcherResponse(
        version=1,
        operation_id=operation_id,
        ok=True,
        state_generation=generation,
        status=status.value,
        payload=payload,
    )


def _descriptor(
    *,
    capability_report_sha256: str = "c" * 64,
    commissioning_state_sha256: str = "d" * 64,
    runtime_inventory_sha256: str = "e" * 64,
    dispatcher_sha256: str = "f" * 64,
) -> ReachyA05BundleDescriptor:
    return ReachyA05BundleDescriptor.model_validate(
        {
            "schema_version": "tuntun.reachy-a05-bundle.v1",
            "bundle_sha256": BUNDLE_SHA256,
            "source_commit": "a" * 40,
            "capability_report_sha256": capability_report_sha256,
            "commissioning_state_sha256": commissioning_state_sha256,
            "runtime_inventory_sha256": runtime_inventory_sha256,
            "dispatcher_sha256": dispatcher_sha256,
            "artifact_bytes_sha256": hashlib.sha256(b"{}").hexdigest(),
            "stage_payload": {
                "bundle_sha256": BUNDLE_SHA256,
                "artifacts": [
                    {
                        "path": "manifest.json",
                        "size": 2,
                        "sha256": "2" * 64,
                        "executable": False,
                    }
                ],
            },
        }
    )


@pytest.mark.asyncio
async def test_deploy_stages_then_activates_through_task0_dispatcher() -> None:
    bridge = _RecordingBridge()
    state = valid_commissioning_state(
        deployment=deployment_for_status(
            generation=3,
            status=ReachyA05StateStatus.COMMISSIONED,
            ptt_input_mode=PttInputMode.CORE_TERMINAL_TOGGLE,
        )
    )
    state_sha256 = hashlib.sha256(canonical_bytes(state)).hexdigest()
    bundle = _descriptor(
        capability_report_sha256=state.deployment.capability_report_sha256,
        commissioning_state_sha256=state_sha256,
        runtime_inventory_sha256=state.deployment.runtime.runtime_inventory_sha256,
        dispatcher_sha256=state.deployment.dispatcher_sha256,
    )
    service = ReachyA05DeploymentService()

    result = await service.deploy(
        state=state,
        bundle=bundle,
        bridge=bridge,
        operation_id=OPERATION_ID,
        input_mode=PttInputMode.CORE_TERMINAL_TOGGLE,
        artifact_bytes=b"{}",
    )

    assert result.status is ReachyA05StateStatus.ACTIVE
    assert result.state_generation == 5
    assert result.bundle_sha256 == BUNDLE_SHA256
    assert [(call[0], call[1]) for call in bridge.calls] == [
        (DispatchVerb.STAGE, 3),
        (DispatchVerb.ACTIVATE, 4),
    ]
    assert bridge.calls[0][2] == bundle.stage_payload
    assert bridge.calls[0][3] == b"{}"
    assert bridge.calls[1][2] == {"bundle_sha256": BUNDLE_SHA256}


@pytest.mark.asyncio
async def test_deploy_rejects_wrong_dispatcher_operation_id_before_activate() -> None:
    bridge = _WrongOperationIdBridge()
    state = valid_commissioning_state(
        deployment=deployment_for_status(
            generation=3,
            status=ReachyA05StateStatus.COMMISSIONED,
            ptt_input_mode=PttInputMode.CORE_TERMINAL_TOGGLE,
        )
    )
    state_sha256 = hashlib.sha256(canonical_bytes(state)).hexdigest()
    bundle = _descriptor(
        capability_report_sha256=state.deployment.capability_report_sha256,
        commissioning_state_sha256=state_sha256,
        runtime_inventory_sha256=state.deployment.runtime.runtime_inventory_sha256,
        dispatcher_sha256=state.deployment.dispatcher_sha256,
    )

    with pytest.raises(ReachyA05DeploymentError, match="^reachy-a05-deploy-rejected$"):
        await ReachyA05DeploymentService().deploy(
            state=state,
            bundle=bundle,
            bridge=bridge,
            operation_id=OPERATION_ID,
            input_mode=PttInputMode.CORE_TERMINAL_TOGGLE,
            artifact_bytes=b"{}",
        )

    assert [(call[0], call[1]) for call in bridge.calls] == [(DispatchVerb.STAGE, 3)]


@pytest.mark.asyncio
async def test_deploy_rejects_foreign_commissioning_state_before_ssh() -> None:
    bridge = _RecordingBridge()
    state = valid_commissioning_state(
        deployment=deployment_for_status(
            generation=3,
            status=ReachyA05StateStatus.COMMISSIONED,
            ptt_input_mode=PttInputMode.CORE_TERMINAL_TOGGLE,
        )
    )
    bundle = _descriptor(
        capability_report_sha256=state.deployment.capability_report_sha256,
        commissioning_state_sha256="d" * 64,
        runtime_inventory_sha256=state.deployment.runtime.runtime_inventory_sha256,
        dispatcher_sha256=state.deployment.dispatcher_sha256,
    )

    with pytest.raises(ReachyA05DeploymentError, match="^reachy-a05-deploy-rejected$"):
        await ReachyA05DeploymentService().deploy(
            state=state,
            bundle=bundle,
            bridge=bridge,
            operation_id=OPERATION_ID,
            input_mode=PttInputMode.CORE_TERMINAL_TOGGLE,
            artifact_bytes=b"{}",
        )

    assert bridge.calls == []


@pytest.mark.asyncio
async def test_deploy_rejects_input_mode_override_before_ssh() -> None:
    bridge = _RecordingBridge()
    state = valid_commissioning_state(
        deployment=deployment_for_status(
            generation=3,
            status=ReachyA05StateStatus.COMMISSIONED,
            ptt_input_mode=PttInputMode.REACHY_LOCAL,
        )
    )

    with pytest.raises(ReachyA05DeploymentError, match="^reachy-a05-deploy-rejected$"):
        await ReachyA05DeploymentService().deploy(
            state=state,
            bundle=_descriptor(),
            bridge=bridge,
            operation_id=OPERATION_ID,
            input_mode=PttInputMode.CORE_TERMINAL_TOGGLE,
            artifact_bytes=b"{}",
        )

    assert bridge.calls == []


@pytest.mark.asyncio
async def test_remove_requires_verified_absence_after_remove() -> None:
    bridge = _RecordingBridge()
    state = valid_commissioning_state(
        deployment=deployment_for_status(
            generation=9,
            status=ReachyA05StateStatus.ACTIVE,
            ptt_input_mode=PttInputMode.REACHY_LOCAL,
        )
    )

    result = await ReachyA05DeploymentService().remove(
        state=state,
        bundle_sha256=BUNDLE_SHA256,
        bridge=bridge,
        operation_id=OPERATION_ID,
    )

    assert result.status is ReachyA05StateStatus.REMOVED
    assert result.state_generation == 10
    assert [(call[0], call[1], call[2]) for call in bridge.calls] == [
        (DispatchVerb.REMOVE, 9, {"bundle_sha256": BUNDLE_SHA256}),
        (DispatchVerb.VERIFY_ABSENT, 10, {"bundle_sha256": BUNDLE_SHA256}),
    ]
