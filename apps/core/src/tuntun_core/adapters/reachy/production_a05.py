"""Production composition for the disposable Reachy A0.5 lifecycle."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from uuid import UUID, uuid5

from tuntun_core.adapters.reachy.commissioning import (
    ReachyA05CommissioningRepository,
    ReachyA05CommissioningStateV1,
    ReachyA05CommitReconciliation,
    ReachyA05CommitUnknown,
    ReachyA05PostCommitError,
    ReachyA05RemoteStateV1,
    ReachyA05RepositoryError,
    ReachyA05StateExpectation,
    ReachyA05StateStatus,
    state_expectation,
)
from tuntun_core.adapters.reachy.deploy_a05 import (
    ReachyA05BundleDescriptor,
    ReachyA05DeploymentError,
    ReachyA05DeploymentResult,
    ReachyA05DeploymentService,
    ReachyA05DispatcherBridge,
)
from tuntun_core.adapters.reachy.ssh_forced import (
    DispatchVerb,
    ProcessFactory,
    SshDispatcherResponse,
    SshDispatchReconciliation,
    SshForcedCommandProcess,
)

_OPERATION_NAMESPACE = UUID("48a0ae6e-1e63-53e8-8d76-57360835e907")


class _RepositoryTransitionRecorder:
    def __init__(
        self,
        repository: ReachyA05CommissioningRepository,
        state: ReachyA05CommissioningStateV1,
    ) -> None:
        if (
            type(repository) is not ReachyA05CommissioningRepository
            or type(state) is not ReachyA05CommissioningStateV1
        ):
            raise ReachyA05DeploymentError
        self._repository = repository
        self._state = state

    @property
    def current_state(self) -> ReachyA05CommissioningStateV1:
        return self._state

    def record(self, result: ReachyA05DeploymentResult) -> None:
        if type(result) is not ReachyA05DeploymentResult:
            raise ReachyA05DeploymentError
        current = self._state
        deployment = current.deployment
        successor = {
            ReachyA05StateStatus.COMMISSIONED: ReachyA05StateStatus.STAGED,
            ReachyA05StateStatus.STAGED: ReachyA05StateStatus.ACTIVE,
            ReachyA05StateStatus.ACTIVE: ReachyA05StateStatus.REMOVED,
            ReachyA05StateStatus.REMOVED: None,
        }[deployment.status]
        if (
            result.status is not successor
            or result.state_generation != deployment.state_generation + 1
        ):
            raise ReachyA05DeploymentError

        staged_bundle_sha256: str | None = None
        active_bundle_sha256: str | None = None
        if result.status is ReachyA05StateStatus.STAGED:
            staged_bundle_sha256 = result.bundle_sha256
        elif result.status is ReachyA05StateStatus.ACTIVE:
            if deployment.staged_bundle_sha256 != result.bundle_sha256:
                raise ReachyA05DeploymentError
            active_bundle_sha256 = result.bundle_sha256
        elif result.status is ReachyA05StateStatus.REMOVED:
            if deployment.active_bundle_sha256 != result.bundle_sha256:
                raise ReachyA05DeploymentError
        else:
            raise ReachyA05DeploymentError

        deployment_payload = deployment.model_dump(mode="python", warnings="error")
        deployment_payload.update(
            {
                "state_generation": result.state_generation,
                "status": result.status.value,
                "staged_bundle_sha256": staged_bundle_sha256,
                "active_bundle_sha256": active_bundle_sha256,
            }
        )
        state_payload = current.model_dump(mode="python", warnings="error")
        state_payload["deployment"] = deployment_payload
        try:
            candidate = ReachyA05CommissioningStateV1.model_validate(state_payload, strict=True)
            remote = ReachyA05RemoteStateV1(
                schema_version="tuntun.reachy-a05-remote-state.v1",
                deployment=candidate.deployment,
            )
            prior_expectation = state_expectation(current)
            self._publish_candidate(
                candidate,
                prior_expectation=prior_expectation,
                remote=remote,
            )
            if (
                self._repository.require_current(expectation=state_expectation(candidate))
                != candidate
            ):
                raise ReachyA05DeploymentError
        except ReachyA05DeploymentError:
            raise
        except (ReachyA05RepositoryError, TypeError, ValueError):
            raise ReachyA05DeploymentError from None
        self._state = candidate

    def _publish_candidate(
        self,
        candidate: ReachyA05CommissioningStateV1,
        *,
        prior_expectation: ReachyA05StateExpectation,
        remote: ReachyA05RemoteStateV1,
    ) -> None:
        try:
            self._repository.replace_atomic(
                candidate,
                expected_generation=prior_expectation.state_generation,
                expected_current=prior_expectation,
                matching_remote_state=remote,
            )
            return
        except (ReachyA05CommitUnknown, ReachyA05PostCommitError) as uncertainty:
            reconciliation = self._repository.reconcile_commit_unknown(
                uncertainty,
                candidate=candidate,
                expected_current=prior_expectation,
            )
        if reconciliation is ReachyA05CommitReconciliation.COMMITTED:
            return
        if reconciliation is not ReachyA05CommitReconciliation.NOT_COMMITTED:
            raise ReachyA05DeploymentError
        self._repository.replace_atomic(
            candidate,
            expected_generation=prior_expectation.state_generation,
            expected_current=prior_expectation,
            matching_remote_state=remote,
        )


class _SpawnPerDispatchSshBridge:
    """Use one fresh, state-bound forced-command SSH process per dispatcher verb."""

    def __init__(
        self,
        repository: ReachyA05CommissioningRepository,
        recorder: _RepositoryTransitionRecorder,
        *,
        process_factory: ProcessFactory | None = None,
    ) -> None:
        self._repository = repository
        self._recorder = recorder
        self._process_factory = process_factory
        self.cleanup_failed = False

    async def dispatch(
        self,
        verb: DispatchVerb,
        *,
        operation_id: UUID,
        expected_generation: int,
        payload: Mapping[str, object],
        artifact_bytes: bytes = b"",
    ) -> SshDispatcherResponse:
        if self.cleanup_failed:
            raise ReachyA05DeploymentError
        process = await SshForcedCommandProcess.spawn(
            self._repository,
            expectation=state_expectation(self._recorder.current_state),
            process_factory=self._process_factory,
        )
        try:
            response = await process.dispatch(
                verb,
                operation_id=operation_id,
                expected_generation=expected_generation,
                payload=payload,
                artifact_bytes=artifact_bytes,
            )
        except BaseException as primary:
            try:
                await process.close()
            except BaseException:
                primary.add_note("additional Reachy SSH cleanup failure")
            raise
        try:
            await process.close()
        except BaseException:
            self.cleanup_failed = True
        return response

    async def reconcile_uncertain_dispatch(
        self,
        verb: DispatchVerb,
        *,
        operation_id: UUID,
        expected_generation: int,
        payload: Mapping[str, object],
    ) -> SshDispatchReconciliation:
        if self.cleanup_failed:
            raise ReachyA05DeploymentError
        return await SshForcedCommandProcess.reconcile_spawned(
            self._repository,
            expectation=state_expectation(self._recorder.current_state),
            process_factory=self._process_factory,
            verb=verb,
            operation_id=operation_id,
            expected_generation=expected_generation,
            payload=payload,
        )


BridgeFactory = Callable[
    [ReachyA05CommissioningRepository, _RepositoryTransitionRecorder],
    ReachyA05DispatcherBridge,
]


class ReachyA05PhysicalRuntime:
    """Bind validated private state, SSH dispatch, and local CAS mirroring."""

    def __init__(
        self,
        repository: ReachyA05CommissioningRepository,
        *,
        bridge_factory: BridgeFactory | None = None,
        process_factory: ProcessFactory | None = None,
    ) -> None:
        if type(repository) is not ReachyA05CommissioningRepository:
            raise TypeError("invalid Reachy A0.5 repository")
        if bridge_factory is not None and not callable(bridge_factory):
            raise TypeError("invalid Reachy A0.5 bridge factory")
        self._repository = repository
        self._process_factory = process_factory
        self._bridge_factory = bridge_factory
        self._service = ReachyA05DeploymentService()

    @classmethod
    def from_login_home(cls) -> ReachyA05PhysicalRuntime:
        return cls(ReachyA05CommissioningRepository.from_login_home())

    async def deploy(
        self,
        *,
        bundle: ReachyA05BundleDescriptor,
        artifact_bytes: bytes,
    ) -> ReachyA05DeploymentResult:
        try:
            state = self._repository.observe_current_bound_state()
            self._service.validate_deploy_inputs(
                state=state,
                bundle=bundle,
                input_mode=state.deployment.ptt_input_mode,
                artifact_bytes=artifact_bytes,
            )
            recorder = _RepositoryTransitionRecorder(self._repository, state)
            bridge = self._make_bridge(recorder)
            result = await self._service.deploy(
                state=state,
                bundle=bundle,
                bridge=bridge,
                operation_id=_operation_id("deploy", state, bundle.bundle_sha256),
                input_mode=state.deployment.ptt_input_mode,
                artifact_bytes=artifact_bytes,
                transition_recorder=recorder,
            )
            if getattr(bridge, "cleanup_failed", False) is not False:
                raise ReachyA05DeploymentError
            return result
        except ReachyA05DeploymentError:
            raise
        except (ReachyA05RepositoryError, TypeError, ValueError):
            raise ReachyA05DeploymentError from None

    async def remove(self, *, bundle_sha256: str) -> ReachyA05DeploymentResult:
        try:
            state = self._repository.observe_current_bound_state()
            if (
                state.deployment.status is not ReachyA05StateStatus.ACTIVE
                or state.deployment.active_bundle_sha256 != bundle_sha256
            ):
                raise ReachyA05DeploymentError
            recorder = _RepositoryTransitionRecorder(self._repository, state)
            bridge = self._make_bridge(recorder)
            result = await self._service.remove(
                state=state,
                bundle_sha256=bundle_sha256,
                bridge=bridge,
                operation_id=_operation_id("remove", state, bundle_sha256),
                transition_recorder=recorder,
            )
            if getattr(bridge, "cleanup_failed", False) is not False:
                raise ReachyA05DeploymentError
            return result
        except ReachyA05DeploymentError:
            raise
        except (ReachyA05RepositoryError, TypeError, ValueError):
            raise ReachyA05DeploymentError from None

    def _make_bridge(
        self,
        recorder: _RepositoryTransitionRecorder,
    ) -> ReachyA05DispatcherBridge:
        if self._bridge_factory is not None:
            bridge = self._bridge_factory(self._repository, recorder)
        else:
            bridge = _SpawnPerDispatchSshBridge(
                self._repository,
                recorder,
                process_factory=self._process_factory,
            )
        if not callable(getattr(bridge, "dispatch", None)):
            raise ReachyA05DeploymentError
        return bridge


def _operation_id(
    operation: str,
    state: ReachyA05CommissioningStateV1,
    bundle_sha256: str,
) -> UUID:
    if operation not in {"deploy", "remove"}:
        raise ReachyA05DeploymentError
    return uuid5(
        _OPERATION_NAMESPACE,
        (
            f"tuntun.reachy-a05.physical.v1:{operation}:"
            f"{state.deployment.commissioning_id}:{state.deployment.state_generation}:"
            f"{bundle_sha256}"
        ),
    )


__all__ = ["ReachyA05PhysicalRuntime"]
