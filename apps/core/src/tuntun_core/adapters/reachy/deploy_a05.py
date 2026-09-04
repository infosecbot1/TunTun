"""Pure Reachy A0.5 deployment orchestration over the Task-0 dispatcher."""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Annotated, Literal, Protocol
from uuid import UUID, uuid5

from pydantic import Field, field_validator, model_validator
from tuntun_contracts.base import (
    JCS_MAX_SAFE_INTEGER,
    ContractModel,
    canonical_bytes,
    canonical_mapping_bytes,
)
from tuntun_contracts.poc.framing import PttInputMode

from .commissioning import ReachyA05CommissioningStateV1, ReachyA05StateStatus
from .ssh_forced import (
    DispatchVerb,
    SshBridgeError,
    SshBridgeErrorCode,
    SshDispatcherResponse,
    SshDispatchReconciliation,
    SshDispatchReconciliationResult,
)

Sha256 = Annotated[str, Field(min_length=64, max_length=64, pattern=r"^[0-9a-f]{64}$")]
CommitSha = Annotated[str, Field(min_length=40, max_length=40, pattern=r"^[0-9a-f]{40}$")]
_OPERATION_NAMESPACE = UUID("2c3347ab-ed30-5602-b672-8958fe6ba057")
_MAX_MUTATING_DISPATCH_ATTEMPTS = 2
_BUNDLE_DESCRIPTOR_SCHEMA_VERSION = "tuntun.reachy-a05-bundle.v1"


class ReachyA05DeploymentError(PermissionError):
    """Content-free deployment rejection."""

    def __init__(self) -> None:
        super().__init__("reachy-a05-deploy-rejected")

    def __repr__(self) -> str:
        return "ReachyA05DeploymentError()"


class ReachyA05ArtifactDescriptor(ContractModel):
    path: Annotated[
        str,
        Field(
            min_length=1,
            max_length=512,
            pattern=r"^[A-Za-z0-9._+/-]+$",
        ),
    ]
    size: Annotated[int, Field(ge=1, le=32 * 1024 * 1024)]
    sha256: Sha256
    executable: bool

    @field_validator("path")
    @classmethod
    def relative_portable_path(cls, value: str) -> str:
        if (
            value.startswith("/")
            or value.endswith("/")
            or "//" in value
            or any(part in {"", ".", ".."} for part in value.split("/"))
        ):
            raise ValueError("artifact path is not portable")
        return value


class ReachyA05StagePayload(ContractModel):
    bundle_sha256: Sha256
    artifacts: Annotated[
        tuple[ReachyA05ArtifactDescriptor, ...], Field(min_length=1, max_length=32)
    ]

    @field_validator("artifacts", mode="before")
    @classmethod
    def tuple_artifacts(cls, value: object) -> object:
        if type(value) is list:
            return tuple(value)
        return value

    def as_dispatch_payload(self) -> dict[str, object]:
        return {
            "bundle_sha256": self.bundle_sha256,
            "artifacts": [
                artifact.model_dump(mode="python", warnings="error") for artifact in self.artifacts
            ],
        }

    @property
    def dispatch_bundle_sha256(self) -> str:
        return _stage_payload_bundle_sha256(self)


class ReachyA05BundleDescriptor(ContractModel):
    schema_version: Literal["tuntun.reachy-a05-bundle.v1"]
    bundle_sha256: Sha256
    source_commit: CommitSha
    capability_report_sha256: Sha256
    commissioning_state_sha256: Sha256
    runtime_inventory_sha256: Sha256
    dispatcher_sha256: Sha256
    archive_sha256: Sha256
    artifact_bytes_sha256: Sha256
    stage_payload: dict[str, object]

    @field_validator("stage_payload")
    @classmethod
    def canonical_stage_payload(cls, value: dict[str, object]) -> dict[str, object]:
        try:
            canonical_mapping_bytes(value)
            ReachyA05StagePayload.model_validate(value)
        except Exception:
            raise ValueError("invalid stage payload") from None
        return dict(value)

    @model_validator(mode="after")
    def bundle_matches_stage_payload(self) -> ReachyA05BundleDescriptor:
        payload = ReachyA05StagePayload.model_validate(self.stage_payload)
        if (
            payload.bundle_sha256 != self.bundle_sha256
            or payload.dispatch_bundle_sha256 != self.bundle_sha256
        ):
            raise ValueError("bundle digest mismatch")
        return self

    @property
    def parsed_stage_payload(self) -> ReachyA05StagePayload:
        return ReachyA05StagePayload.model_validate(self.stage_payload)


@dataclass(frozen=True, slots=True)
class ReachyA05DeploymentResult:
    status: ReachyA05StateStatus
    state_generation: int
    bundle_sha256: str


@dataclass(frozen=True, slots=True)
class _MutationDispatchOutcome:
    result: ReachyA05DeploymentResult
    committed_reconciliation: bool


class ReachyA05DispatcherBridge(Protocol):
    async def dispatch(
        self,
        verb: DispatchVerb,
        *,
        operation_id: UUID,
        expected_generation: int,
        payload: Mapping[str, object],
        artifact_bytes: bytes = b"",
    ) -> SshDispatcherResponse: ...


class ReachyA05DeploymentService:
    """Stage, activate, and remove one content-addressed A0.5 bundle."""

    async def deploy(
        self,
        *,
        state: ReachyA05CommissioningStateV1,
        bundle: ReachyA05BundleDescriptor,
        bridge: ReachyA05DispatcherBridge,
        operation_id: UUID,
        input_mode: PttInputMode,
        artifact_bytes: bytes,
    ) -> ReachyA05DeploymentResult:
        self._require_common_inputs(
            state=state,
            bundle=bundle,
            operation_id=operation_id,
            bridge=bridge,
        )
        if (
            type(input_mode) is not PttInputMode
            or input_mode is not state.deployment.ptt_input_mode
        ):
            raise ReachyA05DeploymentError
        if (
            type(artifact_bytes) is not bytes
            or not artifact_bytes
            or bundle.artifact_bytes_sha256 != hashlib.sha256(artifact_bytes).hexdigest()
        ):
            raise ReachyA05DeploymentError

        if state.deployment.status is ReachyA05StateStatus.ACTIVE:
            if state.deployment.active_bundle_sha256 != bundle.bundle_sha256:
                raise ReachyA05DeploymentError
            return ReachyA05DeploymentResult(
                status=ReachyA05StateStatus.ACTIVE,
                state_generation=state.deployment.state_generation,
                bundle_sha256=bundle.bundle_sha256,
            )
        if state.deployment.status is ReachyA05StateStatus.STAGED:
            if state.deployment.staged_bundle_sha256 != bundle.bundle_sha256:
                raise ReachyA05DeploymentError
            staged = ReachyA05DeploymentResult(
                status=ReachyA05StateStatus.STAGED,
                state_generation=state.deployment.state_generation,
                bundle_sha256=bundle.bundle_sha256,
            )
        elif state.deployment.status is ReachyA05StateStatus.COMMISSIONED:
            staged = (
                await self._dispatch_mutation(
                    bridge=bridge,
                    verb=DispatchVerb.STAGE,
                    operation_id=operation_id,
                    expected_generation=state.deployment.state_generation,
                    payload=bundle.stage_payload,
                    artifact_bytes=artifact_bytes,
                    expected_status=ReachyA05StateStatus.STAGED,
                    original_status=ReachyA05StateStatus.COMMISSIONED,
                    bundle_sha256=bundle.bundle_sha256,
                )
            ).result
        else:
            raise ReachyA05DeploymentError
        activate_operation_id = _child_operation_id(
            operation_id, DispatchVerb.ACTIVATE, bundle.bundle_sha256
        )
        return (
            await self._dispatch_mutation(
                bridge=bridge,
                verb=DispatchVerb.ACTIVATE,
                operation_id=activate_operation_id,
                expected_generation=staged.state_generation,
                payload={"bundle_sha256": bundle.bundle_sha256},
                expected_status=ReachyA05StateStatus.ACTIVE,
                original_status=ReachyA05StateStatus.STAGED,
                bundle_sha256=bundle.bundle_sha256,
            )
        ).result

    async def remove(
        self,
        *,
        state: ReachyA05CommissioningStateV1,
        bundle_sha256: str,
        bridge: ReachyA05DispatcherBridge,
        operation_id: UUID,
    ) -> ReachyA05DeploymentResult:
        if (
            type(state) is not ReachyA05CommissioningStateV1
            or type(operation_id) is not UUID
            or not _is_sha256(bundle_sha256)
            or not callable(getattr(bridge, "dispatch", None))
            or state.deployment.status is not ReachyA05StateStatus.ACTIVE
            or state.deployment.active_bundle_sha256 != bundle_sha256
        ):
            raise ReachyA05DeploymentError
        removed = await self._dispatch_mutation(
            bridge=bridge,
            verb=DispatchVerb.REMOVE,
            operation_id=operation_id,
            expected_generation=state.deployment.state_generation,
            payload={"bundle_sha256": bundle_sha256},
            expected_status=ReachyA05StateStatus.REMOVED,
            original_status=ReachyA05StateStatus.ACTIVE,
            bundle_sha256=bundle_sha256,
            require_verified_absent=True,
        )
        if removed.committed_reconciliation:
            return removed.result
        verify_operation_id = _child_operation_id(
            operation_id, DispatchVerb.VERIFY_ABSENT, bundle_sha256
        )
        try:
            verify_response = await bridge.dispatch(
                DispatchVerb.VERIFY_ABSENT,
                operation_id=verify_operation_id,
                expected_generation=removed.result.state_generation,
                payload={"bundle_sha256": bundle_sha256},
            )
        except BaseException:
            raise ReachyA05DeploymentError from None
        return self._require_response(
            verify_response,
            expected_operation_id=verify_operation_id,
            expected_status=ReachyA05StateStatus.REMOVED,
            bundle_sha256=bundle_sha256,
            require_verified_absent=True,
        )

    def _require_common_inputs(
        self,
        *,
        state: ReachyA05CommissioningStateV1,
        bundle: ReachyA05BundleDescriptor,
        operation_id: UUID,
        bridge: ReachyA05DispatcherBridge,
    ) -> None:
        if (
            type(state) is not ReachyA05CommissioningStateV1
            or type(bundle) is not ReachyA05BundleDescriptor
            or type(operation_id) is not UUID
            or not callable(getattr(bridge, "dispatch", None))
        ):
            raise ReachyA05DeploymentError
        deployment = state.deployment
        state_sha256 = hashlib.sha256(canonical_bytes(state)).hexdigest()
        commissioning_state_matches = (
            deployment.status is not ReachyA05StateStatus.COMMISSIONED
            or bundle.commissioning_state_sha256 == state_sha256
        )
        if (
            bundle.capability_report_sha256 != deployment.capability_report_sha256
            or not commissioning_state_matches
            or bundle.runtime_inventory_sha256 != deployment.runtime.runtime_inventory_sha256
            or bundle.dispatcher_sha256 != deployment.dispatcher_sha256
        ):
            raise ReachyA05DeploymentError
        ReachyA05StagePayload.model_validate(bundle.stage_payload)

    async def _dispatch_mutation(
        self,
        *,
        bridge: ReachyA05DispatcherBridge,
        verb: DispatchVerb,
        operation_id: UUID,
        expected_generation: int,
        payload: Mapping[str, object],
        expected_status: ReachyA05StateStatus,
        original_status: ReachyA05StateStatus,
        bundle_sha256: str,
        artifact_bytes: bytes = b"",
        require_verified_absent: bool = False,
    ) -> _MutationDispatchOutcome:
        for _attempt in range(_MAX_MUTATING_DISPATCH_ATTEMPTS):
            try:
                response = await bridge.dispatch(
                    verb,
                    operation_id=operation_id,
                    expected_generation=expected_generation,
                    payload=payload,
                    artifact_bytes=artifact_bytes,
                )
            except SshBridgeError as error:
                reconciled = self._reconcile_uncertain_dispatch(
                    error,
                    expected_generation=expected_generation,
                    expected_status=expected_status,
                    original_status=original_status,
                    bundle_sha256=bundle_sha256,
                )
                if reconciled is None:
                    continue
                return _MutationDispatchOutcome(
                    result=reconciled,
                    committed_reconciliation=True,
                )
            except BaseException:
                raise ReachyA05DeploymentError from None
            return _MutationDispatchOutcome(
                result=self._require_response(
                    response,
                    expected_operation_id=operation_id,
                    expected_status=expected_status,
                    bundle_sha256=bundle_sha256,
                    require_verified_absent=require_verified_absent,
                ),
                committed_reconciliation=False,
            )
        raise ReachyA05DeploymentError

    def _reconcile_uncertain_dispatch(
        self,
        error: SshBridgeError,
        *,
        expected_generation: int,
        expected_status: ReachyA05StateStatus,
        original_status: ReachyA05StateStatus,
        bundle_sha256: str,
    ) -> ReachyA05DeploymentResult | None:
        if error.code is not SshBridgeErrorCode.UNCERTAIN_DISPATCH:
            raise ReachyA05DeploymentError
        reconciliation = error.reconciliation
        if type(reconciliation) is not SshDispatchReconciliation:
            raise ReachyA05DeploymentError
        if reconciliation.result is SshDispatchReconciliationResult.COMMITTED:
            if (
                reconciliation.status is not expected_status
                or type(reconciliation.state_generation) is not int
                or not 1 <= reconciliation.state_generation <= JCS_MAX_SAFE_INTEGER
            ):
                raise ReachyA05DeploymentError
            return ReachyA05DeploymentResult(
                status=expected_status,
                state_generation=reconciliation.state_generation,
                bundle_sha256=bundle_sha256,
            )
        if reconciliation.result is SshDispatchReconciliationResult.NOT_COMMITTED:
            if (
                reconciliation.status is not original_status
                or reconciliation.state_generation != expected_generation
            ):
                raise ReachyA05DeploymentError
            return None
        raise ReachyA05DeploymentError

    def _require_response(
        self,
        response: SshDispatcherResponse,
        *,
        expected_operation_id: UUID,
        expected_status: ReachyA05StateStatus,
        bundle_sha256: str,
        require_verified_absent: bool = False,
    ) -> ReachyA05DeploymentResult:
        if (
            type(response) is not SshDispatcherResponse
            or response.ok is not True
            or response.operation_id != expected_operation_id
        ):
            raise ReachyA05DeploymentError
        try:
            status = ReachyA05StateStatus(response.status)
        except ValueError:
            raise ReachyA05DeploymentError from None
        if (
            status is not expected_status
            or not 1 <= response.state_generation <= JCS_MAX_SAFE_INTEGER
        ):
            raise ReachyA05DeploymentError
        payload = response.payload
        if status is ReachyA05StateStatus.STAGED:
            valid = (
                payload.get("staged_bundle_sha256") == bundle_sha256
                and payload.get("active_bundle_sha256") is None
            )
        elif status is ReachyA05StateStatus.ACTIVE:
            valid = (
                payload.get("active_bundle_sha256") == bundle_sha256
                and payload.get("staged_bundle_sha256") is None
            )
        elif status is ReachyA05StateStatus.REMOVED:
            valid = (
                payload.get("active_bundle_sha256") is None
                and payload.get("staged_bundle_sha256") is None
                and (not require_verified_absent or payload.get("verified_absent") == bundle_sha256)
            )
        else:
            valid = False
        if not valid:
            raise ReachyA05DeploymentError
        return ReachyA05DeploymentResult(
            status=status,
            state_generation=response.state_generation,
            bundle_sha256=bundle_sha256,
        )


def _child_operation_id(parent: UUID, verb: DispatchVerb, bundle_sha256: str) -> UUID:
    if type(parent) is not UUID or type(verb) is not DispatchVerb or not _is_sha256(bundle_sha256):
        raise ReachyA05DeploymentError
    return uuid5(
        _OPERATION_NAMESPACE,
        f"tuntun.reachy-a05.deploy.v1:{parent}:{verb.value}:{bundle_sha256}",
    )


def _stage_payload_bundle_sha256(payload: ReachyA05StagePayload) -> str:
    artifacts = [
        artifact.model_dump(mode="python", warnings="error") for artifact in payload.artifacts
    ]
    if not artifacts or artifacts[0].get("path") != "manifest.json":
        raise ValueError("bundle manifest artifact missing")
    descriptor = {
        "schema_version": _BUNDLE_DESCRIPTOR_SCHEMA_VERSION,
        "manifest_sha256": artifacts[0]["sha256"],
        "artifacts": artifacts,
    }
    try:
        raw = canonical_mapping_bytes(descriptor)
    except Exception:
        raise ValueError("invalid bundle descriptor") from None
    return hashlib.sha256(raw).hexdigest()


def _is_sha256(value: object) -> bool:
    return (
        type(value) is str
        and len(value) == 64
        and all(character in "0123456789abcdef" for character in value)
    )


__all__ = [
    "ReachyA05ArtifactDescriptor",
    "ReachyA05BundleDescriptor",
    "ReachyA05DeploymentError",
    "ReachyA05DeploymentResult",
    "ReachyA05DeploymentService",
    "ReachyA05StagePayload",
]
