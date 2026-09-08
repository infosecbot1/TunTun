from __future__ import annotations

import asyncio
import hashlib
from collections.abc import Mapping
from uuid import UUID

import pytest
import tuntun_core.adapters.reachy.production_a05 as production_a05
from tuntun_contracts.base import canonical_bytes, canonical_mapping_bytes
from tuntun_contracts.poc.framing import PttInputMode
from tuntun_core.adapters.reachy.commissioning import ReachyA05StateStatus
from tuntun_core.adapters.reachy.deploy_a05 import (
    ReachyA05BundleDescriptor,
    ReachyA05DeploymentError,
)
from tuntun_core.adapters.reachy.production_a05 import ReachyA05PhysicalRuntime
from tuntun_core.adapters.reachy.ssh_forced import (
    DispatchVerb,
    SshDispatcherResponse,
    SshDispatchReconciliation,
    SshDispatchReconciliationResult,
)

from tests.fixtures.reachy_a05_commissioning import (
    private_repository,
    publish_initial_state,
)

_MANIFEST = b"{}"
_MANIFEST_RECORD: dict[str, object] = {
    "path": "manifest.json",
    "size": len(_MANIFEST),
    "sha256": hashlib.sha256(_MANIFEST).hexdigest(),
    "executable": False,
}
_BUNDLE_SHA256 = hashlib.sha256(
    canonical_mapping_bytes(
        {
            "schema_version": "tuntun.reachy-a05-bundle.v1",
            "manifest_sha256": _MANIFEST_RECORD["sha256"],
            "artifacts": [_MANIFEST_RECORD],
        }
    )
).hexdigest()


def _bundle(state: object) -> ReachyA05BundleDescriptor:
    deployment = state.deployment
    return ReachyA05BundleDescriptor(
        schema_version="tuntun.reachy-a05-bundle.v1",
        bundle_sha256=_BUNDLE_SHA256,
        source_commit="a" * 40,
        capability_report_sha256=deployment.capability_report_sha256,
        commissioning_state_sha256=hashlib.sha256(canonical_bytes(state)).hexdigest(),
        runtime_inventory_sha256=deployment.runtime.runtime_inventory_sha256,
        dispatcher_sha256=deployment.dispatcher_sha256,
        archive_sha256="c" * 64,
        artifact_bytes_sha256=hashlib.sha256(_MANIFEST).hexdigest(),
        stage_payload={
            "bundle_sha256": _BUNDLE_SHA256,
            "artifacts": [_MANIFEST_RECORD],
        },
    )


class _LifecycleBridge:
    def __init__(self) -> None:
        self.calls: list[tuple[DispatchVerb, int]] = []

    async def dispatch(
        self,
        verb: DispatchVerb,
        *,
        operation_id: UUID,
        expected_generation: int,
        payload: Mapping[str, object],
        artifact_bytes: bytes = b"",
    ) -> SshDispatcherResponse:
        self.calls.append((verb, expected_generation))
        if verb is DispatchVerb.STAGE:
            assert artifact_bytes == _MANIFEST
            status = "staged"
            response_payload = {
                "active_bundle_sha256": None,
                "staged_bundle_sha256": payload["bundle_sha256"],
            }
        elif verb is DispatchVerb.ACTIVATE:
            assert artifact_bytes == b""
            status = "active"
            response_payload = {
                "active_bundle_sha256": payload["bundle_sha256"],
                "staged_bundle_sha256": None,
            }
        else:
            raise AssertionError(f"unexpected verb {verb}")
        return SshDispatcherResponse(
            version=1,
            operation_id=operation_id,
            ok=True,
            state_generation=expected_generation + 1,
            status=status,
            payload=response_payload,
        )


@pytest.mark.asyncio
async def test_physical_runtime_deploys_and_atomically_mirrors_each_remote_generation(
    tmp_path,
) -> None:
    repository = private_repository(tmp_path)
    commissioned = publish_initial_state(repository)
    bridge = _LifecycleBridge()
    runtime = ReachyA05PhysicalRuntime(
        repository,
        bridge_factory=lambda _repository, _recorder: bridge,
    )

    result = await runtime.deploy(bundle=_bundle(commissioned), artifact_bytes=_MANIFEST)

    observed = repository.observe_current_bound_state()
    assert result.status.value == "active"
    assert result.state_generation == commissioned.deployment.state_generation + 2
    assert observed.deployment.status.value == "active"
    assert observed.deployment.state_generation == result.state_generation
    assert observed.deployment.active_bundle_sha256 == _BUNDLE_SHA256
    assert observed.deployment.staged_bundle_sha256 is None
    assert bridge.calls == [
        (DispatchVerb.STAGE, commissioned.deployment.state_generation),
        (DispatchVerb.ACTIVATE, commissioned.deployment.state_generation + 1),
    ]
    assert observed.deployment.ptt_input_mode is PttInputMode.REACHY_LOCAL


@pytest.mark.asyncio
async def test_physical_runtime_rejects_foreign_bundle_before_constructing_ssh_bridge(
    tmp_path,
) -> None:
    repository = private_repository(tmp_path)
    commissioned = publish_initial_state(repository)
    descriptor = _bundle(commissioned).model_copy(update={"capability_report_sha256": "f" * 64})
    bridge_built = False

    def build_bridge(_repository, _recorder):
        nonlocal bridge_built
        bridge_built = True
        return _LifecycleBridge()

    runtime = ReachyA05PhysicalRuntime(repository, bridge_factory=build_bridge)

    with pytest.raises(PermissionError, match="^reachy-a05-deploy-rejected$"):
        await runtime.deploy(bundle=descriptor, artifact_bytes=_MANIFEST)

    assert bridge_built is False
    assert repository.observe_current_bound_state() == commissioned


@pytest.mark.asyncio
async def test_physical_runtime_does_not_activate_after_stage_process_cleanup_failure(
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository = private_repository(tmp_path)
    commissioned = publish_initial_state(repository)
    spawned: list[DispatchVerb] = []

    class Process:
        async def dispatch(
            self,
            verb: DispatchVerb,
            *,
            operation_id: UUID,
            expected_generation: int,
            payload: Mapping[str, object],
            artifact_bytes: bytes = b"",
        ) -> SshDispatcherResponse:
            spawned.append(verb)
            status = "staged" if verb is DispatchVerb.STAGE else "active"
            return SshDispatcherResponse(
                version=1,
                operation_id=operation_id,
                ok=True,
                state_generation=expected_generation + 1,
                status=status,
                payload={
                    "active_bundle_sha256": (
                        payload["bundle_sha256"] if verb is DispatchVerb.ACTIVATE else None
                    ),
                    "staged_bundle_sha256": (
                        payload["bundle_sha256"] if verb is DispatchVerb.STAGE else None
                    ),
                },
            )

        async def close(self) -> None:
            if len(spawned) == 1:
                raise RuntimeError("synthetic cleanup failure")

    async def spawn(*_args: object, **_kwargs: object) -> Process:
        return Process()

    monkeypatch.setattr(production_a05.SshForcedCommandProcess, "spawn", spawn)
    runtime = ReachyA05PhysicalRuntime(repository)

    with pytest.raises(ReachyA05DeploymentError, match="^reachy-a05-deploy-rejected$"):
        await runtime.deploy(bundle=_bundle(commissioned), artifact_bytes=_MANIFEST)

    observed = repository.observe_current_bound_state()
    assert observed.deployment.status is ReachyA05StateStatus.STAGED
    assert observed.deployment.state_generation == commissioned.deployment.state_generation + 1
    assert spawned == [DispatchVerb.STAGE]


@pytest.mark.asyncio
async def test_physical_runtime_reconciles_cancelled_stage_before_propagating_cancellation(
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository = private_repository(tmp_path)
    commissioned = publish_initial_state(repository)
    calls: list[tuple[DispatchVerb | str, int]] = []

    class Process:
        async def dispatch(
            self,
            verb: DispatchVerb,
            *,
            operation_id: UUID,
            expected_generation: int,
            payload: Mapping[str, object],
            artifact_bytes: bytes = b"",
        ) -> SshDispatcherResponse:
            calls.append((verb, expected_generation))
            raise asyncio.CancelledError

        async def close(self) -> None:
            calls.append(("close", 0))

    async def spawn(*_args: object, **_kwargs: object) -> Process:
        return Process()

    async def reconcile_spawned(*_args: object, **kwargs: object) -> SshDispatchReconciliation:
        assert kwargs["verb"] is DispatchVerb.STAGE
        assert kwargs["expected_generation"] == commissioned.deployment.state_generation
        calls.append(("reconcile", commissioned.deployment.state_generation))
        return SshDispatchReconciliation(
            status_operation_id=UUID("71000000-0000-4000-8000-00000000f00d"),
            result=SshDispatchReconciliationResult.COMMITTED,
            state_generation=commissioned.deployment.state_generation + 1,
            status=ReachyA05StateStatus.STAGED,
        )

    monkeypatch.setattr(production_a05.SshForcedCommandProcess, "spawn", spawn)
    monkeypatch.setattr(
        production_a05.SshForcedCommandProcess,
        "reconcile_spawned",
        staticmethod(reconcile_spawned),
        raising=False,
    )
    runtime = ReachyA05PhysicalRuntime(repository)

    with pytest.raises(asyncio.CancelledError):
        await runtime.deploy(bundle=_bundle(commissioned), artifact_bytes=_MANIFEST)

    observed = repository.observe_current_bound_state()
    assert observed.deployment.status is ReachyA05StateStatus.STAGED
    assert observed.deployment.state_generation == commissioned.deployment.state_generation + 1
    assert observed.deployment.staged_bundle_sha256 == _BUNDLE_SHA256
    assert calls == [
        (DispatchVerb.STAGE, commissioned.deployment.state_generation),
        ("close", 0),
        ("reconcile", commissioned.deployment.state_generation),
    ]
