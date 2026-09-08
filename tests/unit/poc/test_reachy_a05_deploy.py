from __future__ import annotations

import asyncio
import hashlib
import traceback
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from uuid import UUID

import pytest
from tuntun_contracts.base import canonical_bytes, canonical_mapping_bytes
from tuntun_contracts.poc.framing import PttInputMode
from tuntun_core.adapters.reachy.commissioning import ReachyA05StateStatus
from tuntun_core.adapters.reachy.deploy_a05 import (
    ReachyA05BundleDescriptor,
    ReachyA05DeploymentError,
    ReachyA05DeploymentResult,
    ReachyA05DeploymentService,
)
from tuntun_core.adapters.reachy.ssh_forced import (
    DispatchVerb,
    SshBridgeError,
    SshBridgeErrorCode,
    SshDispatcherResponse,
    SshDispatchReconciliation,
    SshDispatchReconciliationResult,
)

from tests.fixtures.reachy_a05_commissioning import (
    deployment_for_status as _fixture_deployment_for_status,
)
from tests.fixtures.reachy_a05_commissioning import valid_commissioning_state

OPERATION_ID = UUID("71000000-0000-4000-8000-000000000001")
TEST_MANIFEST_BYTES = b"{}"
TEST_MANIFEST_RECORD: dict[str, object] = {
    "path": "manifest.json",
    "size": len(TEST_MANIFEST_BYTES),
    "sha256": hashlib.sha256(TEST_MANIFEST_BYTES).hexdigest(),
    "executable": False,
}
BUNDLE_SHA256 = hashlib.sha256(
    canonical_mapping_bytes(
        {
            "schema_version": "tuntun.reachy-a05-bundle.v1",
            "manifest_sha256": TEST_MANIFEST_RECORD["sha256"],
            "artifacts": [TEST_MANIFEST_RECORD],
        }
    )
).hexdigest()


def deployment_for_status(**kwargs: object):
    deployment = _fixture_deployment_for_status(**kwargs)
    status = kwargs["status"]
    if status is ReachyA05StateStatus.STAGED:
        return deployment.model_copy(update={"staged_bundle_sha256": BUNDLE_SHA256})
    if status is ReachyA05StateStatus.ACTIVE:
        return deployment.model_copy(update={"active_bundle_sha256": BUNDLE_SHA256})
    return deployment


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


class _RecordingTransition:
    def __init__(self) -> None:
        self.results: list[ReachyA05DeploymentResult] = []

    def record(self, result: ReachyA05DeploymentResult) -> None:
        self.results.append(result)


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


@dataclass(frozen=True, slots=True)
class _ScriptedStep:
    verb: DispatchVerb
    action: (
        Callable[
            [UUID, int, Mapping[str, object], bytes],
            Awaitable[SshDispatcherResponse] | SshDispatcherResponse,
        ]
        | SshBridgeError
    )


class _ScriptedBridge:
    def __init__(self, steps: list[_ScriptedStep]) -> None:
        self.steps = steps
        self.calls: list[tuple[DispatchVerb, UUID, int, dict[str, object], bytes]] = []

    async def dispatch(
        self,
        verb: DispatchVerb,
        *,
        operation_id: UUID,
        expected_generation: int,
        payload: Mapping[str, object],
        artifact_bytes: bytes = b"",
    ) -> SshDispatcherResponse:
        self.calls.append((verb, operation_id, expected_generation, dict(payload), artifact_bytes))
        if not self.steps:
            raise AssertionError(f"unexpected extra dispatch {verb}")
        step = self.steps.pop(0)
        assert step.verb is verb
        if isinstance(step.action, SshBridgeError):
            raise step.action
        response = step.action(operation_id, expected_generation, payload, artifact_bytes)
        if isinstance(response, SshDispatcherResponse):
            return response
        return await response


class _CancellingAfterAdmissionBridge(_RecordingBridge):
    def __init__(
        self,
        cancelled_verb: DispatchVerb,
        reconciliation: SshDispatchReconciliation,
    ) -> None:
        super().__init__()
        self.cancelled_verb = cancelled_verb
        self.reconciliation = reconciliation
        self.reconciliation_calls: list[tuple[DispatchVerb, UUID, int, dict[str, object]]] = []

    async def dispatch(
        self,
        verb: DispatchVerb,
        *,
        operation_id: UUID,
        expected_generation: int,
        payload: dict[str, object],
        artifact_bytes: bytes = b"",
    ) -> SshDispatcherResponse:
        if verb is self.cancelled_verb:
            self.calls.append((verb, expected_generation, dict(payload), artifact_bytes))
            raise asyncio.CancelledError
        return await super().dispatch(
            verb,
            operation_id=operation_id,
            expected_generation=expected_generation,
            payload=payload,
            artifact_bytes=artifact_bytes,
        )

    async def reconcile_uncertain_dispatch(
        self,
        verb: DispatchVerb,
        *,
        operation_id: UUID,
        expected_generation: int,
        payload: Mapping[str, object],
    ) -> SshDispatchReconciliation:
        self.reconciliation_calls.append(
            (verb, operation_id, expected_generation, dict(payload))
        )
        return self.reconciliation


class _CancellingAtReconciliationCompletionBridge(_CancellingAfterAdmissionBridge):
    def __init__(
        self,
        cancelled_verb: DispatchVerb,
        reconciliation: SshDispatchReconciliation,
        task_to_cancel: asyncio.Task[object],
    ) -> None:
        super().__init__(cancelled_verb, reconciliation)
        self.task_to_cancel = task_to_cancel

    async def reconcile_uncertain_dispatch(
        self,
        verb: DispatchVerb,
        *,
        operation_id: UUID,
        expected_generation: int,
        payload: Mapping[str, object],
    ) -> SshDispatchReconciliation:
        self.reconciliation_calls.append(
            (verb, operation_id, expected_generation, dict(payload))
        )
        self.task_to_cancel.cancel()
        return self.reconciliation


class _FailingCancelledReconciliationBridge(_CancellingAfterAdmissionBridge):
    def __init__(
        self,
        cancelled_verb: DispatchVerb,
        exception: Exception,
    ) -> None:
        super().__init__(
            cancelled_verb,
            SshDispatchReconciliation(
                status_operation_id=UUID("71000000-0000-4000-8000-00000000f00d"),
                result=SshDispatchReconciliationResult.COMMITTED,
                state_generation=4,
                status=ReachyA05StateStatus.STAGED,
            ),
        )
        self.exception = exception

    async def reconcile_uncertain_dispatch(
        self,
        verb: DispatchVerb,
        *,
        operation_id: UUID,
        expected_generation: int,
        payload: Mapping[str, object],
    ) -> SshDispatchReconciliation:
        self.reconciliation_calls.append(
            (verb, operation_id, expected_generation, dict(payload))
        )
        raise self.exception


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


def _uncertain(
    *,
    result: SshDispatchReconciliationResult,
    generation: int,
    status: ReachyA05StateStatus,
) -> SshBridgeError:
    return SshBridgeError(
        SshBridgeErrorCode.UNCERTAIN_DISPATCH,
        reconciliation=SshDispatchReconciliation(
            status_operation_id=UUID("71000000-0000-4000-8000-00000000f00d"),
            result=result,
            state_generation=generation,
            status=status,
        ),
    )


def _valid_bundle_for(state: object) -> ReachyA05BundleDescriptor:
    assert hasattr(state, "deployment")
    deployment = state.deployment
    return _descriptor(
        capability_report_sha256=deployment.capability_report_sha256,
        commissioning_state_sha256=hashlib.sha256(canonical_bytes(state)).hexdigest(),
        runtime_inventory_sha256=deployment.runtime.runtime_inventory_sha256,
        dispatcher_sha256=deployment.dispatcher_sha256,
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
            "archive_sha256": hashlib.sha256(TEST_MANIFEST_BYTES).hexdigest(),
            "artifact_bytes_sha256": hashlib.sha256(TEST_MANIFEST_BYTES).hexdigest(),
            "stage_payload": {
                "bundle_sha256": BUNDLE_SHA256,
                "artifacts": [dict(TEST_MANIFEST_RECORD)],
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


@pytest.mark.asyncio
async def test_deploy_resumes_existing_same_bundle_staged_without_repeating_stage() -> None:
    state = valid_commissioning_state(
        deployment=deployment_for_status(
            generation=4,
            status=ReachyA05StateStatus.STAGED,
            ptt_input_mode=PttInputMode.CORE_TERMINAL_TOGGLE,
        )
    )
    bundle = _valid_bundle_for(state)
    bridge = _RecordingBridge()

    result = await ReachyA05DeploymentService().deploy(
        state=state,
        bundle=bundle,
        bridge=bridge,
        operation_id=OPERATION_ID,
        input_mode=PttInputMode.CORE_TERMINAL_TOGGLE,
        artifact_bytes=b"{}",
    )

    assert result.status is ReachyA05StateStatus.ACTIVE
    assert [(call[0], call[1]) for call in bridge.calls] == [(DispatchVerb.ACTIVATE, 4)]


@pytest.mark.asyncio
async def test_deploy_returns_existing_same_bundle_active_without_dispatch() -> None:
    state = valid_commissioning_state(
        deployment=deployment_for_status(
            generation=5,
            status=ReachyA05StateStatus.ACTIVE,
            ptt_input_mode=PttInputMode.CORE_TERMINAL_TOGGLE,
        )
    )
    bundle = _valid_bundle_for(state)
    bridge = _RecordingBridge()

    result = await ReachyA05DeploymentService().deploy(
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
    assert bridge.calls == []


@pytest.mark.asyncio
async def test_uncertain_committed_stage_reconciliation_resumes_activation() -> None:
    state = valid_commissioning_state(
        deployment=deployment_for_status(
            generation=3,
            status=ReachyA05StateStatus.COMMISSIONED,
            ptt_input_mode=PttInputMode.CORE_TERMINAL_TOGGLE,
        )
    )
    bridge = _ScriptedBridge(
        [
            _ScriptedStep(
                DispatchVerb.STAGE,
                _uncertain(
                    result=SshDispatchReconciliationResult.COMMITTED,
                    generation=4,
                    status=ReachyA05StateStatus.STAGED,
                ),
            ),
            _ScriptedStep(
                DispatchVerb.ACTIVATE,
                lambda op, gen, payload, _artifact: _response(
                    op,
                    generation=gen + 1,
                    status=ReachyA05StateStatus.ACTIVE,
                    payload={
                        "active_bundle_sha256": payload["bundle_sha256"],
                        "staged_bundle_sha256": None,
                    },
                ),
            ),
        ]
    )

    result = await ReachyA05DeploymentService().deploy(
        state=state,
        bundle=_valid_bundle_for(state),
        bridge=bridge,
        operation_id=OPERATION_ID,
        input_mode=PttInputMode.CORE_TERMINAL_TOGGLE,
        artifact_bytes=b"{}",
    )

    assert result.status is ReachyA05StateStatus.ACTIVE
    assert [(call[0], call[2]) for call in bridge.calls] == [
        (DispatchVerb.STAGE, 3),
        (DispatchVerb.ACTIVATE, 4),
    ]


@pytest.mark.asyncio
async def test_uncertain_not_committed_stage_retries_before_activation() -> None:
    state = valid_commissioning_state(
        deployment=deployment_for_status(
            generation=3,
            status=ReachyA05StateStatus.COMMISSIONED,
            ptt_input_mode=PttInputMode.CORE_TERMINAL_TOGGLE,
        )
    )
    bridge = _ScriptedBridge(
        [
            _ScriptedStep(
                DispatchVerb.STAGE,
                _uncertain(
                    result=SshDispatchReconciliationResult.NOT_COMMITTED,
                    generation=3,
                    status=ReachyA05StateStatus.COMMISSIONED,
                ),
            ),
            _ScriptedStep(
                DispatchVerb.STAGE,
                lambda op, gen, payload, artifact: _response(
                    op,
                    generation=gen + 1,
                    status=ReachyA05StateStatus.STAGED,
                    payload={
                        "active_bundle_sha256": None,
                        "staged_bundle_sha256": payload["bundle_sha256"],
                    },
                ),
            ),
            _ScriptedStep(
                DispatchVerb.ACTIVATE,
                lambda op, gen, payload, _artifact: _response(
                    op,
                    generation=gen + 1,
                    status=ReachyA05StateStatus.ACTIVE,
                    payload={
                        "active_bundle_sha256": payload["bundle_sha256"],
                        "staged_bundle_sha256": None,
                    },
                ),
            ),
        ]
    )

    result = await ReachyA05DeploymentService().deploy(
        state=state,
        bundle=_valid_bundle_for(state),
        bridge=bridge,
        operation_id=OPERATION_ID,
        input_mode=PttInputMode.CORE_TERMINAL_TOGGLE,
        artifact_bytes=b"{}",
    )

    assert result.status is ReachyA05StateStatus.ACTIVE
    assert [call[0] for call in bridge.calls] == [
        DispatchVerb.STAGE,
        DispatchVerb.STAGE,
        DispatchVerb.ACTIVATE,
    ]


@pytest.mark.asyncio
async def test_uncertain_committed_activate_reconciliation_returns_active() -> None:
    state = valid_commissioning_state(
        deployment=deployment_for_status(
            generation=3,
            status=ReachyA05StateStatus.COMMISSIONED,
            ptt_input_mode=PttInputMode.CORE_TERMINAL_TOGGLE,
        )
    )
    bridge = _ScriptedBridge(
        [
            _ScriptedStep(
                DispatchVerb.STAGE,
                lambda op, gen, payload, artifact: _response(
                    op,
                    generation=gen + 1,
                    status=ReachyA05StateStatus.STAGED,
                    payload={
                        "active_bundle_sha256": None,
                        "staged_bundle_sha256": payload["bundle_sha256"],
                    },
                ),
            ),
            _ScriptedStep(
                DispatchVerb.ACTIVATE,
                _uncertain(
                    result=SshDispatchReconciliationResult.COMMITTED,
                    generation=5,
                    status=ReachyA05StateStatus.ACTIVE,
                ),
            ),
        ]
    )

    result = await ReachyA05DeploymentService().deploy(
        state=state,
        bundle=_valid_bundle_for(state),
        bridge=bridge,
        operation_id=OPERATION_ID,
        input_mode=PttInputMode.CORE_TERMINAL_TOGGLE,
        artifact_bytes=b"{}",
    )

    assert result.status is ReachyA05StateStatus.ACTIVE
    assert result.state_generation == 5


@pytest.mark.asyncio
async def test_uncertain_not_committed_activate_retries_activate() -> None:
    state = valid_commissioning_state(
        deployment=deployment_for_status(
            generation=4,
            status=ReachyA05StateStatus.STAGED,
            ptt_input_mode=PttInputMode.CORE_TERMINAL_TOGGLE,
        )
    )
    bridge = _ScriptedBridge(
        [
            _ScriptedStep(
                DispatchVerb.ACTIVATE,
                _uncertain(
                    result=SshDispatchReconciliationResult.NOT_COMMITTED,
                    generation=4,
                    status=ReachyA05StateStatus.STAGED,
                ),
            ),
            _ScriptedStep(
                DispatchVerb.ACTIVATE,
                lambda op, gen, payload, _artifact: _response(
                    op,
                    generation=gen + 1,
                    status=ReachyA05StateStatus.ACTIVE,
                    payload={
                        "active_bundle_sha256": payload["bundle_sha256"],
                        "staged_bundle_sha256": None,
                    },
                ),
            ),
        ]
    )

    result = await ReachyA05DeploymentService().deploy(
        state=state,
        bundle=_valid_bundle_for(state),
        bridge=bridge,
        operation_id=OPERATION_ID,
        input_mode=PttInputMode.CORE_TERMINAL_TOGGLE,
        artifact_bytes=b"{}",
    )

    assert result.status is ReachyA05StateStatus.ACTIVE
    assert [call[0] for call in bridge.calls] == [DispatchVerb.ACTIVATE, DispatchVerb.ACTIVATE]


@pytest.mark.asyncio
async def test_uncertain_committed_remove_reconciliation_returns_removed() -> None:
    state = valid_commissioning_state(
        deployment=deployment_for_status(
            generation=9,
            status=ReachyA05StateStatus.ACTIVE,
            ptt_input_mode=PttInputMode.REACHY_LOCAL,
        )
    )
    bridge = _ScriptedBridge(
        [
            _ScriptedStep(
                DispatchVerb.REMOVE,
                _uncertain(
                    result=SshDispatchReconciliationResult.COMMITTED,
                    generation=10,
                    status=ReachyA05StateStatus.REMOVED,
                ),
            )
        ]
    )

    result = await ReachyA05DeploymentService().remove(
        state=state,
        bundle_sha256=BUNDLE_SHA256,
        bridge=bridge,
        operation_id=OPERATION_ID,
    )

    assert result.status is ReachyA05StateStatus.REMOVED
    assert result.state_generation == 10
    assert [call[0] for call in bridge.calls] == [DispatchVerb.REMOVE]


@pytest.mark.asyncio
async def test_uncertain_not_committed_remove_retries_then_verifies_absent() -> None:
    state = valid_commissioning_state(
        deployment=deployment_for_status(
            generation=9,
            status=ReachyA05StateStatus.ACTIVE,
            ptt_input_mode=PttInputMode.REACHY_LOCAL,
        )
    )
    bridge = _ScriptedBridge(
        [
            _ScriptedStep(
                DispatchVerb.REMOVE,
                _uncertain(
                    result=SshDispatchReconciliationResult.NOT_COMMITTED,
                    generation=9,
                    status=ReachyA05StateStatus.ACTIVE,
                ),
            ),
            _ScriptedStep(
                DispatchVerb.REMOVE,
                lambda op, gen, payload, _artifact: _response(
                    op,
                    generation=gen + 1,
                    status=ReachyA05StateStatus.REMOVED,
                    payload={
                        "active_bundle_sha256": None,
                        "staged_bundle_sha256": None,
                        "verified_absent": payload["bundle_sha256"],
                    },
                ),
            ),
            _ScriptedStep(
                DispatchVerb.VERIFY_ABSENT,
                lambda op, gen, payload, _artifact: _response(
                    op,
                    generation=gen,
                    status=ReachyA05StateStatus.REMOVED,
                    payload={
                        "active_bundle_sha256": None,
                        "staged_bundle_sha256": None,
                        "verified_absent": payload["bundle_sha256"],
                    },
                ),
            ),
        ]
    )

    result = await ReachyA05DeploymentService().remove(
        state=state,
        bundle_sha256=BUNDLE_SHA256,
        bridge=bridge,
        operation_id=OPERATION_ID,
    )

    assert result.status is ReachyA05StateStatus.REMOVED
    assert [call[0] for call in bridge.calls] == [
        DispatchVerb.REMOVE,
        DispatchVerb.REMOVE,
        DispatchVerb.VERIFY_ABSENT,
    ]


@pytest.mark.asyncio
async def test_cancelled_stage_after_admission_records_reconciled_stage_before_cancelling() -> None:
    state = valid_commissioning_state(
        deployment=deployment_for_status(
            generation=3,
            status=ReachyA05StateStatus.COMMISSIONED,
            ptt_input_mode=PttInputMode.CORE_TERMINAL_TOGGLE,
        )
    )
    recorder = _RecordingTransition()
    bridge = _CancellingAfterAdmissionBridge(
        DispatchVerb.STAGE,
        SshDispatchReconciliation(
            status_operation_id=UUID("71000000-0000-4000-8000-00000000f00d"),
            result=SshDispatchReconciliationResult.COMMITTED,
            state_generation=4,
            status=ReachyA05StateStatus.STAGED,
        ),
    )

    with pytest.raises(asyncio.CancelledError):
        await ReachyA05DeploymentService().deploy(
            state=state,
            bundle=_valid_bundle_for(state),
            bridge=bridge,
            operation_id=OPERATION_ID,
            input_mode=PttInputMode.CORE_TERMINAL_TOGGLE,
            artifact_bytes=b"{}",
            transition_recorder=recorder,
        )

    assert [(item.status, item.state_generation) for item in recorder.results] == [
        (ReachyA05StateStatus.STAGED, 4)
    ]
    assert [call[0] for call in bridge.calls] == [DispatchVerb.STAGE]
    assert [(call[0], call[2]) for call in bridge.reconciliation_calls] == [
        (DispatchVerb.STAGE, 3)
    ]


@pytest.mark.asyncio
async def test_second_cancel_at_reconciliation_completion_still_records_stage() -> None:
    state = valid_commissioning_state(
        deployment=deployment_for_status(
            generation=3,
            status=ReachyA05StateStatus.COMMISSIONED,
            ptt_input_mode=PttInputMode.CORE_TERMINAL_TOGGLE,
        )
    )
    parent_task = asyncio.current_task()
    assert parent_task is not None
    recorder = _RecordingTransition()
    bridge = _CancellingAtReconciliationCompletionBridge(
        DispatchVerb.STAGE,
        SshDispatchReconciliation(
            status_operation_id=UUID("71000000-0000-4000-8000-00000000f00d"),
            result=SshDispatchReconciliationResult.COMMITTED,
            state_generation=4,
            status=ReachyA05StateStatus.STAGED,
        ),
        parent_task,
    )

    try:
        with pytest.raises(asyncio.CancelledError):
            await ReachyA05DeploymentService().deploy(
                state=state,
                bundle=_valid_bundle_for(state),
                bridge=bridge,
                operation_id=OPERATION_ID,
                input_mode=PttInputMode.CORE_TERMINAL_TOGGLE,
                artifact_bytes=b"{}",
                transition_recorder=recorder,
            )
    finally:
        while parent_task.cancelling():
            parent_task.uncancel()

    assert [(item.status, item.state_generation) for item in recorder.results] == [
        (ReachyA05StateStatus.STAGED, 4)
    ]
    assert [call[0] for call in bridge.calls] == [DispatchVerb.STAGE]
    assert [(call[0], call[2]) for call in bridge.reconciliation_calls] == [
        (DispatchVerb.STAGE, 3)
    ]


@pytest.mark.asyncio
async def test_cancelled_reconciliation_hook_failure_is_content_free() -> None:
    state = valid_commissioning_state(
        deployment=deployment_for_status(
            generation=3,
            status=ReachyA05StateStatus.COMMISSIONED,
            ptt_input_mode=PttInputMode.CORE_TERMINAL_TOGGLE,
        )
    )
    private_detail = "private-reconciliation-secret"
    bridge = _FailingCancelledReconciliationBridge(
        DispatchVerb.STAGE,
        KeyError(private_detail),
    )

    with pytest.raises(ReachyA05DeploymentError, match="^reachy-a05-deploy-rejected$") as error:
        await ReachyA05DeploymentService().deploy(
            state=state,
            bundle=_valid_bundle_for(state),
            bridge=bridge,
            operation_id=OPERATION_ID,
            input_mode=PttInputMode.CORE_TERMINAL_TOGGLE,
            artifact_bytes=b"{}",
        )

    rendered = "".join(
        traceback.format_exception(
            type(error.value),
            error.value,
            error.value.__traceback__,
        )
    )
    assert private_detail not in rendered
    assert str(error.value) == "reachy-a05-deploy-rejected"


@pytest.mark.asyncio
async def test_cancelled_activate_after_admission_records_active_before_cancelling() -> None:
    state = valid_commissioning_state(
        deployment=deployment_for_status(
            generation=4,
            status=ReachyA05StateStatus.STAGED,
            ptt_input_mode=PttInputMode.CORE_TERMINAL_TOGGLE,
        )
    )
    recorder = _RecordingTransition()
    bridge = _CancellingAfterAdmissionBridge(
        DispatchVerb.ACTIVATE,
        SshDispatchReconciliation(
            status_operation_id=UUID("71000000-0000-4000-8000-00000000f00d"),
            result=SshDispatchReconciliationResult.COMMITTED,
            state_generation=5,
            status=ReachyA05StateStatus.ACTIVE,
        ),
    )

    with pytest.raises(asyncio.CancelledError):
        await ReachyA05DeploymentService().deploy(
            state=state,
            bundle=_valid_bundle_for(state),
            bridge=bridge,
            operation_id=OPERATION_ID,
            input_mode=PttInputMode.CORE_TERMINAL_TOGGLE,
            artifact_bytes=b"{}",
            transition_recorder=recorder,
        )

    assert [(item.status, item.state_generation) for item in recorder.results] == [
        (ReachyA05StateStatus.ACTIVE, 5)
    ]
    assert [call[0] for call in bridge.calls] == [DispatchVerb.ACTIVATE]
    assert [(call[0], call[2]) for call in bridge.reconciliation_calls] == [
        (DispatchVerb.ACTIVATE, 4)
    ]


@pytest.mark.asyncio
async def test_cancelled_remove_after_admission_records_removal_before_cancelling() -> None:
    state = valid_commissioning_state(
        deployment=deployment_for_status(
            generation=9,
            status=ReachyA05StateStatus.ACTIVE,
            ptt_input_mode=PttInputMode.REACHY_LOCAL,
        )
    )
    recorder = _RecordingTransition()
    bridge = _CancellingAfterAdmissionBridge(
        DispatchVerb.REMOVE,
        SshDispatchReconciliation(
            status_operation_id=UUID("71000000-0000-4000-8000-00000000f00d"),
            result=SshDispatchReconciliationResult.COMMITTED,
            state_generation=10,
            status=ReachyA05StateStatus.REMOVED,
        ),
    )

    with pytest.raises(asyncio.CancelledError):
        await ReachyA05DeploymentService().remove(
            state=state,
            bundle_sha256=BUNDLE_SHA256,
            bridge=bridge,
            operation_id=OPERATION_ID,
            transition_recorder=recorder,
        )

    assert [(item.status, item.state_generation) for item in recorder.results] == [
        (ReachyA05StateStatus.REMOVED, 10)
    ]
    assert [call[0] for call in bridge.calls] == [DispatchVerb.REMOVE]
    assert [(call[0], call[2]) for call in bridge.reconciliation_calls] == [
        (DispatchVerb.REMOVE, 9)
    ]


@pytest.mark.asyncio
async def test_deploy_records_each_validated_remote_transition_before_the_next_dispatch() -> None:
    state = valid_commissioning_state(
        deployment=deployment_for_status(
            generation=3,
            status=ReachyA05StateStatus.COMMISSIONED,
            ptt_input_mode=PttInputMode.CORE_TERMINAL_TOGGLE,
        )
    )
    bridge = _RecordingBridge()
    recorder = _RecordingTransition()

    result = await ReachyA05DeploymentService().deploy(
        state=state,
        bundle=_valid_bundle_for(state),
        bridge=bridge,
        operation_id=OPERATION_ID,
        input_mode=PttInputMode.CORE_TERMINAL_TOGGLE,
        artifact_bytes=b"{}",
        transition_recorder=recorder,
    )

    assert result.status is ReachyA05StateStatus.ACTIVE
    assert [(item.status, item.state_generation) for item in recorder.results] == [
        (ReachyA05StateStatus.STAGED, 4),
        (ReachyA05StateStatus.ACTIVE, 5),
    ]


@pytest.mark.asyncio
async def test_remove_does_not_record_removed_until_verify_absent_is_validated() -> None:
    state = valid_commissioning_state(
        deployment=deployment_for_status(
            generation=9,
            status=ReachyA05StateStatus.ACTIVE,
            ptt_input_mode=PttInputMode.REACHY_LOCAL,
        )
    )
    recorder = _RecordingTransition()
    bridge = _ScriptedBridge(
        [
            _ScriptedStep(
                DispatchVerb.REMOVE,
                lambda op, gen, payload, _artifact: _response(
                    op,
                    generation=gen + 1,
                    status=ReachyA05StateStatus.REMOVED,
                    payload={
                        "active_bundle_sha256": None,
                        "staged_bundle_sha256": None,
                        "verified_absent": payload["bundle_sha256"],
                    },
                ),
            ),
            _ScriptedStep(
                DispatchVerb.VERIFY_ABSENT,
                lambda op, gen, payload, _artifact: _response(
                    UUID("71000000-0000-4000-8000-000000009999"),
                    generation=gen,
                    status=ReachyA05StateStatus.REMOVED,
                    payload={
                        "active_bundle_sha256": None,
                        "staged_bundle_sha256": None,
                        "verified_absent": payload["bundle_sha256"],
                    },
                ),
            ),
        ]
    )

    with pytest.raises(ReachyA05DeploymentError, match="^reachy-a05-deploy-rejected$"):
        await ReachyA05DeploymentService().remove(
            state=state,
            bundle_sha256=BUNDLE_SHA256,
            bridge=bridge,
            operation_id=OPERATION_ID,
            transition_recorder=recorder,
        )

    assert recorder.results == []


@pytest.mark.asyncio
async def test_deploy_rejects_success_response_that_skips_a_remote_generation() -> None:
    state = valid_commissioning_state(
        deployment=deployment_for_status(
            generation=3,
            status=ReachyA05StateStatus.COMMISSIONED,
            ptt_input_mode=PttInputMode.CORE_TERMINAL_TOGGLE,
        )
    )
    bridge = _ScriptedBridge(
        [
            _ScriptedStep(
                DispatchVerb.STAGE,
                lambda op, gen, payload, _artifact: _response(
                    op,
                    generation=gen + 2,
                    status=ReachyA05StateStatus.STAGED,
                    payload={
                        "active_bundle_sha256": None,
                        "staged_bundle_sha256": payload["bundle_sha256"],
                    },
                ),
            )
        ]
    )

    with pytest.raises(ReachyA05DeploymentError, match="^reachy-a05-deploy-rejected$"):
        await ReachyA05DeploymentService().deploy(
            state=state,
            bundle=_valid_bundle_for(state),
            bridge=bridge,
            operation_id=OPERATION_ID,
            input_mode=PttInputMode.CORE_TERMINAL_TOGGLE,
            artifact_bytes=b"{}",
        )

    assert [call[0] for call in bridge.calls] == [DispatchVerb.STAGE]


@pytest.mark.asyncio
async def test_deploy_rejects_committed_reconciliation_that_skips_a_generation() -> None:
    state = valid_commissioning_state(
        deployment=deployment_for_status(
            generation=4,
            status=ReachyA05StateStatus.STAGED,
            ptt_input_mode=PttInputMode.CORE_TERMINAL_TOGGLE,
        )
    )
    bridge = _ScriptedBridge(
        [
            _ScriptedStep(
                DispatchVerb.ACTIVATE,
                _uncertain(
                    result=SshDispatchReconciliationResult.COMMITTED,
                    generation=6,
                    status=ReachyA05StateStatus.ACTIVE,
                ),
            )
        ]
    )

    with pytest.raises(ReachyA05DeploymentError, match="^reachy-a05-deploy-rejected$"):
        await ReachyA05DeploymentService().deploy(
            state=state,
            bundle=_valid_bundle_for(state),
            bridge=bridge,
            operation_id=OPERATION_ID,
            input_mode=PttInputMode.CORE_TERMINAL_TOGGLE,
            artifact_bytes=b"{}",
        )


@pytest.mark.asyncio
async def test_deploy_rejects_response_with_uncommitted_payload_fields_before_activate() -> None:
    state = valid_commissioning_state(
        deployment=deployment_for_status(
            generation=3,
            status=ReachyA05StateStatus.COMMISSIONED,
            ptt_input_mode=PttInputMode.CORE_TERMINAL_TOGGLE,
        )
    )
    bridge = _ScriptedBridge(
        [
            _ScriptedStep(
                DispatchVerb.STAGE,
                lambda op, gen, payload, _artifact: _response(
                    op,
                    generation=gen + 1,
                    status=ReachyA05StateStatus.STAGED,
                    payload={
                        "active_bundle_sha256": None,
                        "staged_bundle_sha256": payload["bundle_sha256"],
                        "uncommitted_extension": "must-not-be-accepted",
                    },
                ),
            )
        ]
    )

    with pytest.raises(ReachyA05DeploymentError, match="^reachy-a05-deploy-rejected$"):
        await ReachyA05DeploymentService().deploy(
            state=state,
            bundle=_valid_bundle_for(state),
            bridge=bridge,
            operation_id=OPERATION_ID,
            input_mode=PttInputMode.CORE_TERMINAL_TOGGLE,
            artifact_bytes=b"{}",
        )

    assert [call[0] for call in bridge.calls] == [DispatchVerb.STAGE]


@pytest.mark.parametrize(
    "artifacts",
    [
        [
            {
                "path": "manifest.json",
                "size": 1,
                "sha256": "1" * 64,
                "executable": False,
            },
            {
                "path": "manifest.json",
                "size": 1,
                "sha256": "2" * 64,
                "executable": False,
            },
        ],
        [
            {
                "path": "manifest.json" if index == 0 else f"artifact-{index}.whl",
                "size": 32 * 1024 * 1024,
                "sha256": f"{index + 1:x}" * 64,
                "executable": False,
            }
            for index in range(9)
        ],
    ],
    ids=("duplicate-path", "aggregate-over-256-mib"),
)
def test_bundle_descriptor_rejects_ambiguous_or_oversized_artifact_sets(
    artifacts: list[dict[str, object]],
) -> None:
    bundle_sha256 = hashlib.sha256(
        canonical_mapping_bytes(
            {
                "schema_version": "tuntun.reachy-a05-bundle.v1",
                "manifest_sha256": artifacts[0]["sha256"],
                "artifacts": artifacts,
            }
        )
    ).hexdigest()

    with pytest.raises(ValueError):
        ReachyA05BundleDescriptor.model_validate(
            {
                "schema_version": "tuntun.reachy-a05-bundle.v1",
                "bundle_sha256": bundle_sha256,
                "source_commit": "a" * 40,
                "capability_report_sha256": "b" * 64,
                "commissioning_state_sha256": "c" * 64,
                "runtime_inventory_sha256": "d" * 64,
                "dispatcher_sha256": "e" * 64,
                "archive_sha256": "f" * 64,
                "artifact_bytes_sha256": "1" * 64,
                "stage_payload": {
                    "bundle_sha256": bundle_sha256,
                    "artifacts": artifacts,
                },
            }
        )
