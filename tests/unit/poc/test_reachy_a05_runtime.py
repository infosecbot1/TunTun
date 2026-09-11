from __future__ import annotations

import asyncio
import hashlib
from collections.abc import Mapping
from uuid import UUID

import pytest
import tuntun_core.adapters.reachy.production_a05 as production_a05
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from tuntun_contracts.base import canonical_bytes, canonical_mapping_bytes
from tuntun_contracts.poc.framing import PttInputMode
from tuntun_core.adapters.reachy.commissioning import (
    ReachyA05CommissioningStateV1,
    ReachyA05RevokedStateExpectation,
    ReachyA05RevokedTombstoneV1,
    ReachyA05StateStatus,
)
from tuntun_core.adapters.reachy.deploy_a05 import (
    ReachyA05BundleDescriptor,
    ReachyA05DeploymentError,
)
from tuntun_core.adapters.reachy.production_a05 import (
    ReachyA05DecommissionObservation,
    ReachyA05DecommissionProof,
    ReachyA05LocalCeremonyCommandObserver,
    ReachyA05PhysicalRuntime,
    ReachyA05ProofFileDecommissioner,
    ReachyA05SignedCeremonyDecommissioner,
    build_reachy_a05_decommission_statement,
    sign_reachy_a05_decommission_proof_file,
)
from tuntun_core.adapters.reachy.ssh_forced import (
    DispatchVerb,
    SshDispatcherResponse,
    SshDispatchReconciliation,
    SshDispatchReconciliationResult,
)

from tests.fixtures.reachy_a05_commissioning import (
    PINNED_HOST_KEY_BLOB,
    fixed_repository_time,
    private_repository,
    publish_initial_state,
    publish_state_with_status,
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
_CEREMONY_PRIVATE_KEY = Ed25519PrivateKey.from_private_bytes(b"H" * 32)
_CEREMONY_KEY_ID = "ed25519:reachy-a05-ceremony:v1"


def _ceremony_public_key_bytes(
    private_key: Ed25519PrivateKey = _CEREMONY_PRIVATE_KEY,
) -> bytes:
    return private_key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)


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


class _RecordingDecommissioner:
    def __init__(
        self,
        *,
        authorized_key_removed: bool = True,
        dedicated_key_rejected: bool = True,
        remote_root_removed: bool = True,
        dispatcher_absent: bool = True,
        official_daemon_healthy: bool = True,
        wrong_operation_id: bool = False,
        proof_sha256: str = "d" * 64,
    ) -> None:
        self.authorized_key_removed = authorized_key_removed
        self.dedicated_key_rejected = dedicated_key_rejected
        self.remote_root_removed = remote_root_removed
        self.dispatcher_absent = dispatcher_absent
        self.official_daemon_healthy = official_daemon_healthy
        self.wrong_operation_id = wrong_operation_id
        self.proof_sha256 = proof_sha256
        self.calls: list[tuple[ReachyA05CommissioningStateV1, UUID]] = []

    async def decommission(
        self,
        *,
        state: ReachyA05CommissioningStateV1,
        operation_id: UUID,
    ) -> ReachyA05DecommissionProof:
        self.calls.append((state, operation_id))
        observed_operation_id = (
            UUID("71000000-0000-4000-8000-000000000077")
            if self.wrong_operation_id
            else operation_id
        )
        return ReachyA05DecommissionProof(
            commissioning_id=state.deployment.commissioning_id,
            state_generation=state.deployment.state_generation,
            operation_id=observed_operation_id,
            revocation_proof_sha256=self.proof_sha256,
            remote_absence_proof_sha256=self.proof_sha256,
            transcript_sha256=self.proof_sha256,
            verifier_key_id=_CEREMONY_KEY_ID,
            verifier_public_key_sha256=hashlib.sha256(PINNED_HOST_KEY_BLOB).hexdigest(),
            authorized_key_removed=self.authorized_key_removed,
            dedicated_key_rejected=self.dedicated_key_rejected,
            remote_root_removed=self.remote_root_removed,
            dispatcher_absent=self.dispatcher_absent,
            official_daemon_healthy=self.official_daemon_healthy,
        )


class _RecordingCeremonyObserver:
    def __init__(
        self,
        *,
        authorized_key_removed: bool = True,
        dedicated_key_rejected: bool = True,
        remote_root_removed: bool = True,
        dispatcher_absent: bool = True,
        official_daemon_healthy: bool = True,
        wrong_operation_id: bool = False,
    ) -> None:
        self.authorized_key_removed = authorized_key_removed
        self.dedicated_key_rejected = dedicated_key_rejected
        self.remote_root_removed = remote_root_removed
        self.dispatcher_absent = dispatcher_absent
        self.official_daemon_healthy = official_daemon_healthy
        self.wrong_operation_id = wrong_operation_id
        self.calls: list[tuple[ReachyA05CommissioningStateV1, UUID]] = []

    async def observe_decommission(
        self,
        *,
        state: ReachyA05CommissioningStateV1,
        operation_id: UUID,
    ) -> ReachyA05DecommissionObservation:
        self.calls.append((state, operation_id))
        observed_operation_id = (
            UUID("71000000-0000-4000-8000-000000000077")
            if self.wrong_operation_id
            else operation_id
        )
        return ReachyA05DecommissionObservation(
            operation_id=observed_operation_id,
            remote_absence_proof_sha256="d" * 64,
            transcript_sha256="e" * 64,
            authorized_key_removed=self.authorized_key_removed,
            dedicated_key_rejected=self.dedicated_key_rejected,
            remote_root_removed=self.remote_root_removed,
            dispatcher_absent=self.dispatcher_absent,
            official_daemon_healthy=self.official_daemon_healthy,
        )


class _CeremonyProcess:
    def __init__(
        self,
        *,
        stdout: bytes,
        stderr: bytes = b"",
        returncode: int = 0,
    ) -> None:
        self._stdout = stdout
        self._stderr = stderr
        self.returncode = returncode
        self.input: bytes | None = None

    async def communicate(self, input: bytes | None = None) -> tuple[bytes, bytes]:
        self.input = input
        return self._stdout, self._stderr


class _CeremonyProcessFactory:
    def __init__(
        self,
        *,
        stdout: bytes,
        stderr: bytes = b"",
        returncode: int = 0,
    ) -> None:
        self.process = _CeremonyProcess(
            stdout=stdout,
            stderr=stderr,
            returncode=returncode,
        )
        self.argv: tuple[str, ...] | None = None
        self.kwargs: dict[str, object] | None = None

    async def __call__(self, *argv: str, **kwargs: object) -> _CeremonyProcess:
        self.argv = argv
        self.kwargs = kwargs
        return self.process


def _revoked_expectation(
    tombstone: ReachyA05RevokedTombstoneV1,
) -> ReachyA05RevokedStateExpectation:
    return ReachyA05RevokedStateExpectation.model_validate(
        {
            "commissioning_id": tombstone.commissioning_id,
            "state_generation": tombstone.state_generation,
            "prior_deployment_sha256": tombstone.prior_deployment_sha256,
            "revocation_proof_sha256": tombstone.revocation_proof_sha256,
            "state_sha256": hashlib.sha256(canonical_bytes(tombstone)).hexdigest(),
        }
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
async def test_physical_runtime_decommissions_removed_state_and_publishes_tombstone(
    tmp_path,
) -> None:
    repository = private_repository(tmp_path)
    removed = publish_state_with_status(repository, ReachyA05StateStatus.REMOVED)
    decommissioner = _RecordingDecommissioner()
    runtime = ReachyA05PhysicalRuntime(
        repository,
        decommissioner_factory=lambda _repository: decommissioner,
    )

    result = await runtime.decommission()

    assert result.status is ReachyA05StateStatus.REVOKED
    assert result.state_generation == removed.deployment.state_generation + 1
    assert result.revocation_proof_sha256 == "d" * 64
    assert result.decommission == "passed"
    assert result.daemon_health == "passed"
    assert result.already_decommissioned is False
    assert len(decommissioner.calls) == 1
    assert decommissioner.calls[0][0] == removed
    assert type(decommissioner.calls[0][1]) is UUID
    assert not (repository.root / "identity").exists()
    assert not (repository.root / "known_hosts").exists()
    tombstone = ReachyA05RevokedTombstoneV1.model_validate(
        {
            "schema_version": "tuntun.reachy-a05-operator-state.v1",
            "record_kind": "revoked",
            "commissioning_id": removed.deployment.commissioning_id,
            "state_generation": removed.deployment.state_generation + 1,
            "status": ReachyA05StateStatus.REVOKED,
            "revoked_at": fixed_repository_time(),
            "prior_deployment_sha256": hashlib.sha256(
                canonical_bytes(removed.deployment)
            ).hexdigest(),
            "revocation_proof_sha256": "d" * 64,
        }
    )
    assert repository.require_current(expectation=_revoked_expectation(tombstone)) == tombstone


def test_proof_file_decommissioner_is_intentionally_unavailable_even_for_private_input(
    tmp_path,
) -> None:
    repository = private_repository(tmp_path)
    removed = publish_state_with_status(repository, ReachyA05StateStatus.REMOVED)
    self_attested = canonical_mapping_bytes(
        {
            "schema_version": "tuntun.reachy-a05-decommission-proof.v1",
            "commissioning_id": str(removed.deployment.commissioning_id),
            "state_generation": removed.deployment.state_generation,
            "prior_deployment_sha256": hashlib.sha256(
                canonical_bytes(removed.deployment)
            ).hexdigest(),
            "authorized_key_line_sha256": removed.deployment.authorized_key_line_sha256,
            "dispatcher_sha256": removed.deployment.dispatcher_sha256,
            "remote_absence_proof_sha256": "d" * 64,
            "authorized_key_removed": True,
            "dedicated_key_rejected": True,
            "remote_root_removed": True,
            "dispatcher_absent": True,
            "official_daemon_healthy": True,
        }
    )

    with pytest.raises(ReachyA05DeploymentError, match="^reachy-a05-deploy-rejected$"):
        ReachyA05ProofFileDecommissioner(
            self_attested,
            verifier_public_key_bytes=_ceremony_public_key_bytes(),
        )


def test_decommission_proof_signing_helper_is_intentionally_unavailable(
    tmp_path,
) -> None:
    repository = private_repository(tmp_path)
    removed = publish_state_with_status(repository, ReachyA05StateStatus.REMOVED)
    statement = build_reachy_a05_decommission_statement(
        removed,
        remote_absence_proof_sha256="d" * 64,
        transcript_sha256="e" * 64,
    )

    with pytest.raises(ReachyA05DeploymentError, match="^reachy-a05-deploy-rejected$"):
        sign_reachy_a05_decommission_proof_file(
            statement,
            signer=_CEREMONY_PRIVATE_KEY,
            verifier_key_id=_CEREMONY_KEY_ID,
        )


def test_signed_ceremony_decommissioner_is_intentionally_unavailable_before_observing(
    tmp_path,
) -> None:
    repository = private_repository(tmp_path)
    publish_state_with_status(repository, ReachyA05StateStatus.REMOVED)
    observer = _RecordingCeremonyObserver()

    with pytest.raises(ReachyA05DeploymentError, match="^reachy-a05-deploy-rejected$"):
        ReachyA05SignedCeremonyDecommissioner(
            observer=observer,
            signer=_CEREMONY_PRIVATE_KEY,
            verifier_key_id=_CEREMONY_KEY_ID,
        )

    assert observer.calls == []


def test_local_ceremony_command_observer_rejects_arbitrary_runner_before_spawn() -> None:
    factory = _CeremonyProcessFactory(stdout=b"{}")

    with pytest.raises(ReachyA05DeploymentError, match="^reachy-a05-deploy-rejected$"):
        ReachyA05LocalCeremonyCommandObserver(
            ("/usr/local/bin/reachy-a05-decommission-ceremony", "--json"),
            process_factory=factory,
            timeout_seconds=1.0,
        )

    assert factory.argv is None


@pytest.mark.asyncio
async def test_physical_runtime_decommission_is_idempotent_after_tombstone(
    tmp_path,
) -> None:
    repository = private_repository(tmp_path)
    removed = publish_state_with_status(repository, ReachyA05StateStatus.REMOVED)
    decommissioner = _RecordingDecommissioner()
    runtime = ReachyA05PhysicalRuntime(
        repository,
        decommissioner_factory=lambda _repository: decommissioner,
    )
    first = await runtime.decommission()

    second = await runtime.decommission()

    assert first.status is ReachyA05StateStatus.REVOKED
    assert second.status is ReachyA05StateStatus.REVOKED
    assert second.state_generation == removed.deployment.state_generation + 1
    assert second.revocation_proof_sha256 == "d" * 64
    assert second.already_decommissioned is True
    assert len(decommissioner.calls) == 1


@pytest.mark.asyncio
async def test_physical_runtime_decommission_recovers_partial_local_artifact_deletion(
    tmp_path,
) -> None:
    repository = private_repository(tmp_path)
    removed = publish_state_with_status(repository, ReachyA05StateStatus.REMOVED)
    (repository.root / "identity").unlink()
    decommissioner = _RecordingDecommissioner()
    runtime = ReachyA05PhysicalRuntime(
        repository,
        decommissioner_factory=lambda _repository: decommissioner,
    )

    result = await runtime.decommission()

    assert result.status is ReachyA05StateStatus.REVOKED
    assert result.state_generation == removed.deployment.state_generation + 1
    assert not (repository.root / "identity").exists()
    assert not (repository.root / "known_hosts").exists()


@pytest.mark.asyncio
async def test_physical_runtime_decommission_rejects_active_state_before_remote_effect(
    tmp_path,
) -> None:
    repository = private_repository(tmp_path)
    active = publish_state_with_status(repository, ReachyA05StateStatus.ACTIVE)
    decommissioner = _RecordingDecommissioner()
    runtime = ReachyA05PhysicalRuntime(
        repository,
        decommissioner_factory=lambda _repository: decommissioner,
    )

    with pytest.raises(ReachyA05DeploymentError, match="^reachy-a05-deploy-rejected$"):
        await runtime.decommission()

    assert decommissioner.calls == []
    assert repository.observe_current_bound_state() == active


@pytest.mark.parametrize(
    "missing_observation",
    (
        "authorized_key_removed",
        "dedicated_key_rejected",
        "remote_root_removed",
        "dispatcher_absent",
        "official_daemon_healthy",
        "wrong_operation_id",
    ),
)
@pytest.mark.asyncio
async def test_physical_runtime_decommission_rejects_missing_observation_without_local_delete(
    tmp_path,
    missing_observation: str,
) -> None:
    repository = private_repository(tmp_path)
    removed = publish_state_with_status(repository, ReachyA05StateStatus.REMOVED)
    decommissioners = {
        "authorized_key_removed": _RecordingDecommissioner(authorized_key_removed=False),
        "dedicated_key_rejected": _RecordingDecommissioner(dedicated_key_rejected=False),
        "remote_root_removed": _RecordingDecommissioner(remote_root_removed=False),
        "dispatcher_absent": _RecordingDecommissioner(dispatcher_absent=False),
        "official_daemon_healthy": _RecordingDecommissioner(official_daemon_healthy=False),
        "wrong_operation_id": _RecordingDecommissioner(wrong_operation_id=True),
    }
    decommissioner = decommissioners[missing_observation]
    runtime = ReachyA05PhysicalRuntime(
        repository,
        decommissioner_factory=lambda _repository: decommissioner,
    )

    with pytest.raises(ReachyA05DeploymentError, match="^reachy-a05-deploy-rejected$"):
        await runtime.decommission()

    assert len(decommissioner.calls) == 1
    assert (repository.root / "identity").exists()
    assert (repository.root / "known_hosts").exists()
    assert repository.observe_current_bound_state() == removed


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
