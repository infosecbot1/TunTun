"""Production composition for the disposable Reachy A0.5 lifecycle."""

from __future__ import annotations

import asyncio
import base64
import binascii
import hashlib
import hmac
import re
import subprocess
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from typing import Annotated, Literal, Protocol, cast
from uuid import UUID, uuid5

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)
from cryptography.hazmat.primitives.serialization import (
    Encoding,
    NoEncryption,
    PrivateFormat,
    PublicFormat,
)
from pydantic import Field, field_validator
from tuntun_contracts.base import (
    JCS_MAX_SAFE_INTEGER,
    ContractModel,
    ContractParseError,
    canonical_bytes,
    parse_contract_json,
    validate_canonical_base64,
)
from tuntun_core.adapters.reachy.commissioning import (
    ReachyA05CommissioningRepository,
    ReachyA05CommissioningStateV1,
    ReachyA05CommitReconciliation,
    ReachyA05CommitUnknown,
    ReachyA05PostCommitError,
    ReachyA05RemoteStateV1,
    ReachyA05RepositoryError,
    ReachyA05RevokedStateExpectation,
    ReachyA05RevokedTombstoneV1,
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
_MAX_DECOMMISSION_PROOF_BYTES = 4096
_MAX_DECOMMISSION_OBSERVATION_BYTES = 4096
_MAX_DECOMMISSION_CEREMONY_REQUEST_BYTES = 8192
_MAX_CEREMONY_ARGV = 8
_MAX_CEREMONY_ARG_BYTES = 256
_CEREMONY_TIMEOUT_SECONDS = 60.0
_CEREMONY_ENV = {"LANG": "C", "LC_ALL": "C"}
_EMPTY_SIGNATURE_B64 = base64.b64encode(bytes(64)).decode("ascii")
_PROOF_SIGNING_CONTEXT = b"tuntun:reachy-a05-decommission-proof:v1\0"
_ED25519_KEY_ID_PATTERN = re.compile(r"^ed25519:[a-z0-9][a-z0-9._-]{0,63}:v[1-9][0-9]{0,8}$")
Sha256 = Annotated[str, Field(min_length=64, max_length=64, pattern=r"^[0-9a-f]{64}$")]
Ed25519KeyId = Annotated[
    str,
    Field(
        min_length=12,
        max_length=83,
        pattern=r"^ed25519:[a-z0-9][a-z0-9._-]{0,63}:v[1-9][0-9]{0,8}$",
    ),
]


class _CeremonyProcessProtocol(Protocol):
    returncode: int | None

    async def communicate(self, input: bytes | None = None) -> tuple[bytes, bytes]: ...


CeremonyProcessFactory = Callable[..., Awaitable[_CeremonyProcessProtocol]]


@dataclass(frozen=True, slots=True)
class ReachyA05DecommissionProof:
    commissioning_id: UUID
    state_generation: int
    operation_id: UUID
    revocation_proof_sha256: str
    remote_absence_proof_sha256: str
    transcript_sha256: str
    verifier_key_id: str
    verifier_public_key_sha256: str
    authorized_key_removed: bool
    dedicated_key_rejected: bool
    remote_root_removed: bool
    dispatcher_absent: bool
    official_daemon_healthy: bool


@dataclass(frozen=True, slots=True)
class ReachyA05DecommissionObservation:
    operation_id: UUID
    remote_absence_proof_sha256: str
    transcript_sha256: str
    authorized_key_removed: bool
    dedicated_key_rejected: bool
    remote_root_removed: bool
    dispatcher_absent: bool
    official_daemon_healthy: bool


class ReachyA05DecommissionStatementV1(ContractModel):
    schema_version: Literal["tuntun.reachy-a05-decommission-statement.v1"]
    ceremony: Literal["attended_vendor_local"]
    commissioning_id: UUID
    state_generation: Annotated[int, Field(ge=1, le=JCS_MAX_SAFE_INTEGER)]
    operation_id: UUID
    removed_operator_state_sha256: Sha256
    prior_deployment_sha256: Sha256
    identity_public_key_sha256: Sha256
    pinned_host_key_sha256: Sha256
    authorized_key_line_sha256: Sha256
    dispatcher_sha256: Sha256
    remote_absence_proof_sha256: Sha256
    transcript_sha256: Sha256
    authorized_key_removed: Literal[True]
    dedicated_key_rejected: Literal[True]
    remote_root_removed: Literal[True]
    dispatcher_absent: Literal[True]
    official_daemon_healthy: Literal[True]


class ReachyA05DecommissionCeremonyRequestV1(ContractModel):
    schema_version: Literal["tuntun.reachy-a05-decommission-request.v1"]
    commissioning_id: UUID
    state_generation: Annotated[int, Field(ge=1, le=JCS_MAX_SAFE_INTEGER)]
    operation_id: UUID
    removed_operator_state_sha256: Sha256
    prior_deployment_sha256: Sha256
    reachy_ipv4: str
    ssh_principal: str
    remote_root: str
    dispatcher_path: str
    identity_public_key_sha256: Sha256
    pinned_host_key_sha256: Sha256
    authorized_key_line_sha256: Sha256
    dispatcher_sha256: Sha256


class ReachyA05DecommissionObservationV1(ContractModel):
    schema_version: Literal["tuntun.reachy-a05-decommission-observation.v1"]
    operation_id: UUID
    remote_absence_proof_sha256: Sha256
    transcript_sha256: Sha256
    authorized_key_removed: bool
    dedicated_key_rejected: bool
    remote_root_removed: bool
    dispatcher_absent: bool
    official_daemon_healthy: bool

    def as_runtime_observation(self) -> ReachyA05DecommissionObservation:
        return ReachyA05DecommissionObservation(
            operation_id=self.operation_id,
            remote_absence_proof_sha256=self.remote_absence_proof_sha256,
            transcript_sha256=self.transcript_sha256,
            authorized_key_removed=self.authorized_key_removed,
            dedicated_key_rejected=self.dedicated_key_rejected,
            remote_root_removed=self.remote_root_removed,
            dispatcher_absent=self.dispatcher_absent,
            official_daemon_healthy=self.official_daemon_healthy,
        )


class ReachyA05DecommissionProofFile(ContractModel):
    schema_version: Literal["tuntun.reachy-a05-signed-decommission-proof.v1"]
    statement: ReachyA05DecommissionStatementV1
    verifier_key_id: Ed25519KeyId
    verifier_public_key_sha256: Sha256
    signature_b64: Annotated[
        str,
        Field(
            min_length=88,
            max_length=88,
            pattern=r"^[A-Za-z0-9+/]{86}==$",
        ),
    ]

    @field_validator("signature_b64")
    @classmethod
    def canonical_ed25519_signature(cls, value: str) -> str:
        return validate_canonical_base64(value, expected_bytes=64, label="signature")

    def signing_bytes(self) -> bytes:
        unsigned = self.model_copy(update={"signature_b64": _EMPTY_SIGNATURE_B64})
        return _PROOF_SIGNING_CONTEXT + canonical_bytes(unsigned)

    def as_runtime_proof(
        self,
        *,
        state: ReachyA05CommissioningStateV1,
        operation_id: UUID,
        verifier_public_key_bytes: bytes,
    ) -> ReachyA05DecommissionProof:
        public_key, verifier_public_key_sha256 = _ed25519_public_key_from_raw(
            verifier_public_key_bytes
        )
        if not hmac.compare_digest(
            self.verifier_public_key_sha256,
            verifier_public_key_sha256,
        ) or not hmac.compare_digest(
            self.verifier_public_key_sha256,
            state.pinned_host_key_sha256,
        ):
            raise ReachyA05DeploymentError
        _verify_decommission_proof_signature(public_key, self)
        statement = self.statement
        deployment = state.deployment
        if (
            deployment.status is not ReachyA05StateStatus.REMOVED
            or statement.ceremony != "attended_vendor_local"
            or statement.commissioning_id != deployment.commissioning_id
            or statement.state_generation != deployment.state_generation
            or statement.operation_id != operation_id
            or statement.removed_operator_state_sha256
            != hashlib.sha256(canonical_bytes(state)).hexdigest()
            or statement.prior_deployment_sha256
            != hashlib.sha256(canonical_bytes(deployment)).hexdigest()
            or statement.identity_public_key_sha256 != state.identity_public_key_sha256
            or statement.pinned_host_key_sha256 != state.pinned_host_key_sha256
            or statement.authorized_key_line_sha256 != deployment.authorized_key_line_sha256
            or statement.dispatcher_sha256 != deployment.dispatcher_sha256
        ):
            raise ReachyA05DeploymentError
        return ReachyA05DecommissionProof(
            commissioning_id=statement.commissioning_id,
            state_generation=statement.state_generation,
            operation_id=statement.operation_id,
            revocation_proof_sha256=hashlib.sha256(canonical_bytes(self)).hexdigest(),
            remote_absence_proof_sha256=statement.remote_absence_proof_sha256,
            transcript_sha256=statement.transcript_sha256,
            verifier_key_id=self.verifier_key_id,
            verifier_public_key_sha256=self.verifier_public_key_sha256,
            authorized_key_removed=statement.authorized_key_removed,
            dedicated_key_rejected=statement.dedicated_key_rejected,
            remote_root_removed=statement.remote_root_removed,
            dispatcher_absent=statement.dispatcher_absent,
            official_daemon_healthy=statement.official_daemon_healthy,
        )


def build_reachy_a05_decommission_statement(
    state: ReachyA05CommissioningStateV1,
    *,
    operation_id: UUID | None = None,
    remote_absence_proof_sha256: str,
    transcript_sha256: str,
    authorized_key_removed: bool = True,
    dedicated_key_rejected: bool = True,
    remote_root_removed: bool = True,
    dispatcher_absent: bool = True,
    official_daemon_healthy: bool = True,
) -> ReachyA05DecommissionStatementV1:
    expected_operation_id = _decommission_operation_id(state)
    if (
        type(state) is not ReachyA05CommissioningStateV1
        or state.deployment.status is not ReachyA05StateStatus.REMOVED
        or (operation_id is not None and operation_id != expected_operation_id)
        or not _is_sha256(remote_absence_proof_sha256)
        or not _is_sha256(transcript_sha256)
        or authorized_key_removed is not True
        or dedicated_key_rejected is not True
        or remote_root_removed is not True
        or dispatcher_absent is not True
        or official_daemon_healthy is not True
    ):
        raise ReachyA05DeploymentError
    deployment = state.deployment
    return ReachyA05DecommissionStatementV1(
        schema_version="tuntun.reachy-a05-decommission-statement.v1",
        ceremony="attended_vendor_local",
        commissioning_id=deployment.commissioning_id,
        state_generation=deployment.state_generation,
        operation_id=expected_operation_id,
        removed_operator_state_sha256=hashlib.sha256(canonical_bytes(state)).hexdigest(),
        prior_deployment_sha256=hashlib.sha256(canonical_bytes(deployment)).hexdigest(),
        identity_public_key_sha256=state.identity_public_key_sha256,
        pinned_host_key_sha256=state.pinned_host_key_sha256,
        authorized_key_line_sha256=deployment.authorized_key_line_sha256,
        dispatcher_sha256=deployment.dispatcher_sha256,
        remote_absence_proof_sha256=remote_absence_proof_sha256,
        transcript_sha256=transcript_sha256,
        authorized_key_removed=authorized_key_removed,
        dedicated_key_rejected=dedicated_key_rejected,
        remote_root_removed=remote_root_removed,
        dispatcher_absent=dispatcher_absent,
        official_daemon_healthy=official_daemon_healthy,
    )


def build_reachy_a05_decommission_ceremony_request(
    state: ReachyA05CommissioningStateV1,
    *,
    operation_id: UUID | None = None,
) -> ReachyA05DecommissionCeremonyRequestV1:
    expected_operation_id = _decommission_operation_id(state)
    if (
        type(state) is not ReachyA05CommissioningStateV1
        or state.deployment.status is not ReachyA05StateStatus.REMOVED
        or (operation_id is not None and operation_id != expected_operation_id)
    ):
        raise ReachyA05DeploymentError
    deployment = state.deployment
    return ReachyA05DecommissionCeremonyRequestV1(
        schema_version="tuntun.reachy-a05-decommission-request.v1",
        commissioning_id=deployment.commissioning_id,
        state_generation=deployment.state_generation,
        operation_id=expected_operation_id,
        removed_operator_state_sha256=hashlib.sha256(canonical_bytes(state)).hexdigest(),
        prior_deployment_sha256=hashlib.sha256(canonical_bytes(deployment)).hexdigest(),
        reachy_ipv4=state.reachy_ipv4,
        ssh_principal=deployment.ssh_principal,
        remote_root=deployment.remote_root,
        dispatcher_path=deployment.dispatcher_path,
        identity_public_key_sha256=state.identity_public_key_sha256,
        pinned_host_key_sha256=state.pinned_host_key_sha256,
        authorized_key_line_sha256=deployment.authorized_key_line_sha256,
        dispatcher_sha256=deployment.dispatcher_sha256,
    )


def sign_reachy_a05_decommission_proof_file(
    statement: ReachyA05DecommissionStatementV1,
    *,
    signer: Ed25519PrivateKey,
    verifier_key_id: str,
) -> ReachyA05DecommissionProofFile:
    trusted_signer = _require_ed25519_private_key(signer)
    raw_public = trusted_signer.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    unsigned = ReachyA05DecommissionProofFile(
        schema_version="tuntun.reachy-a05-signed-decommission-proof.v1",
        statement=statement,
        verifier_key_id=verifier_key_id,
        verifier_public_key_sha256=hashlib.sha256(_ssh_ed25519_public_blob(raw_public)).hexdigest(),
        signature_b64=_EMPTY_SIGNATURE_B64,
    )
    signature_b64 = base64.b64encode(trusted_signer.sign(unsigned.signing_bytes())).decode("ascii")
    return unsigned.model_copy(update={"signature_b64": signature_b64})


@dataclass(frozen=True, slots=True)
class ReachyA05DecommissionResult:
    status: ReachyA05StateStatus
    state_generation: int
    revocation_proof_sha256: str
    decommission: Literal["passed"]
    daemon_health: Literal["passed"]
    already_decommissioned: bool


class ReachyA05Decommissioner(Protocol):
    async def decommission(
        self,
        *,
        state: ReachyA05CommissioningStateV1,
        operation_id: UUID,
    ) -> ReachyA05DecommissionProof: ...


class ReachyA05DecommissionCeremonyObserver(Protocol):
    async def observe_decommission(
        self,
        *,
        state: ReachyA05CommissioningStateV1,
        operation_id: UUID,
    ) -> ReachyA05DecommissionObservation: ...


DecommissionerFactory = Callable[
    [ReachyA05CommissioningRepository],
    ReachyA05Decommissioner,
]


class _UnavailablePhysicalDecommissioner:
    async def decommission(
        self,
        *,
        state: ReachyA05CommissioningStateV1,
        operation_id: UUID,
    ) -> ReachyA05DecommissionProof:
        del state, operation_id
        raise ReachyA05DeploymentError


class ReachyA05LocalCeremonyCommandObserver:
    """Run an explicitly supplied attended local decommission ceremony command."""

    def __init__(
        self,
        argv: tuple[str, ...],
        *,
        process_factory: CeremonyProcessFactory | None = None,
        timeout_seconds: float = _CEREMONY_TIMEOUT_SECONDS,
    ) -> None:
        self._argv = _require_ceremony_argv(argv)
        if process_factory is not None and not callable(process_factory):
            raise ReachyA05DeploymentError
        if type(timeout_seconds) not in {float, int} or not 0 < timeout_seconds <= 600:
            raise ReachyA05DeploymentError
        self._process_factory = process_factory or _create_ceremony_process
        self._timeout_seconds = float(timeout_seconds)

    async def observe_decommission(
        self,
        *,
        state: ReachyA05CommissioningStateV1,
        operation_id: UUID,
    ) -> ReachyA05DecommissionObservation:
        try:
            request = build_reachy_a05_decommission_ceremony_request(
                state,
                operation_id=operation_id,
            )
            raw_request = canonical_bytes(request)
            if not 1 <= len(raw_request) <= _MAX_DECOMMISSION_CEREMONY_REQUEST_BYTES:
                raise ReachyA05DeploymentError
            process = await self._process_factory(
                *self._argv,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                env=_CEREMONY_ENV,
            )
            stdout, stderr = await asyncio.wait_for(
                process.communicate(raw_request),
                timeout=self._timeout_seconds,
            )
            if (
                type(stdout) is not bytes
                or type(stderr) is not bytes
                or process.returncode != 0
                or stderr != b""
                or not 1 <= len(stdout) <= _MAX_DECOMMISSION_OBSERVATION_BYTES
            ):
                raise ReachyA05DeploymentError
            observation = parse_contract_json(
                ReachyA05DecommissionObservationV1,
                stdout,
                max_bytes=_MAX_DECOMMISSION_OBSERVATION_BYTES,
                require_canonical=True,
            )
            if observation.operation_id != operation_id:
                raise ReachyA05DeploymentError
            return observation.as_runtime_observation()
        except ReachyA05DeploymentError:
            raise
        except (TimeoutError, ContractParseError, OSError, RuntimeError, TypeError, ValueError):
            raise ReachyA05DeploymentError from None


class ReachyA05SignedCeremonyDecommissioner:
    """Generate a signed proof only after a concrete attended observer reports success."""

    def __init__(
        self,
        *,
        observer: ReachyA05DecommissionCeremonyObserver,
        signer: Ed25519PrivateKey,
        verifier_key_id: str,
    ) -> None:
        if not callable(getattr(observer, "observe_decommission", None)):
            raise ReachyA05DeploymentError
        if not _is_ed25519_key_id(verifier_key_id):
            raise ReachyA05DeploymentError
        self._observer = observer
        self._signer = _require_ed25519_private_key(signer)
        self._verifier_key_id = verifier_key_id
        self._verifier_public_key_bytes = self._signer.public_key().public_bytes(
            Encoding.Raw,
            PublicFormat.Raw,
        )

    async def decommission(
        self,
        *,
        state: ReachyA05CommissioningStateV1,
        operation_id: UUID,
    ) -> ReachyA05DecommissionProof:
        if type(state) is not ReachyA05CommissioningStateV1 or type(operation_id) is not UUID:
            raise ReachyA05DeploymentError
        _, verifier_public_key_sha256 = _ed25519_public_key_from_raw(
            self._verifier_public_key_bytes
        )
        if not hmac.compare_digest(verifier_public_key_sha256, state.pinned_host_key_sha256):
            raise ReachyA05DeploymentError
        observation = await self._observer.observe_decommission(
            state=state,
            operation_id=operation_id,
        )
        if type(observation) is not ReachyA05DecommissionObservation:
            raise ReachyA05DeploymentError
        statement = build_reachy_a05_decommission_statement(
            state,
            operation_id=operation_id,
            remote_absence_proof_sha256=observation.remote_absence_proof_sha256,
            transcript_sha256=observation.transcript_sha256,
            authorized_key_removed=observation.authorized_key_removed,
            dedicated_key_rejected=observation.dedicated_key_rejected,
            remote_root_removed=observation.remote_root_removed,
            dispatcher_absent=observation.dispatcher_absent,
            official_daemon_healthy=observation.official_daemon_healthy,
        )
        if statement.operation_id != observation.operation_id:
            raise ReachyA05DeploymentError
        signed = sign_reachy_a05_decommission_proof_file(
            statement,
            signer=self._signer,
            verifier_key_id=self._verifier_key_id,
        )
        return signed.as_runtime_proof(
            state=state,
            operation_id=operation_id,
            verifier_public_key_bytes=self._verifier_public_key_bytes,
        )


class ReachyA05ProofFileDecommissioner:
    """Validate an attended, sanitized decommission proof captured outside this process."""

    def __init__(
        self,
        proof_bytes: bytes,
        *,
        verifier_public_key_bytes: bytes,
    ) -> None:
        if (
            type(proof_bytes) is not bytes
            or not 1 <= len(proof_bytes) <= _MAX_DECOMMISSION_PROOF_BYTES
        ):
            raise ReachyA05DeploymentError
        _ed25519_public_key_from_raw(verifier_public_key_bytes)
        self._proof_bytes = proof_bytes
        self._verifier_public_key_bytes = verifier_public_key_bytes

    async def decommission(
        self,
        *,
        state: ReachyA05CommissioningStateV1,
        operation_id: UUID,
    ) -> ReachyA05DecommissionProof:
        if type(state) is not ReachyA05CommissioningStateV1 or type(operation_id) is not UUID:
            raise ReachyA05DeploymentError
        try:
            proof = parse_contract_json(
                ReachyA05DecommissionProofFile,
                self._proof_bytes,
                max_bytes=_MAX_DECOMMISSION_PROOF_BYTES,
                require_canonical=True,
            )
        except (ContractParseError, RecursionError, ValueError):
            raise ReachyA05DeploymentError from None
        return proof.as_runtime_proof(
            state=state,
            operation_id=operation_id,
            verifier_public_key_bytes=self._verifier_public_key_bytes,
        )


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
        decommissioner_factory: DecommissionerFactory | None = None,
        process_factory: ProcessFactory | None = None,
    ) -> None:
        if type(repository) is not ReachyA05CommissioningRepository:
            raise TypeError("invalid Reachy A0.5 repository")
        if bridge_factory is not None and not callable(bridge_factory):
            raise TypeError("invalid Reachy A0.5 bridge factory")
        if decommissioner_factory is not None and not callable(decommissioner_factory):
            raise TypeError("invalid Reachy A0.5 decommissioner factory")
        self._repository = repository
        self._process_factory = process_factory
        self._bridge_factory = bridge_factory
        self._decommissioner_factory = decommissioner_factory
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

    async def decommission(self) -> ReachyA05DecommissionResult:
        try:
            current = self._repository.observe_current_decommission_state()
            if type(current) is ReachyA05RevokedTombstoneV1:
                return ReachyA05DecommissionResult(
                    status=ReachyA05StateStatus.REVOKED,
                    state_generation=current.state_generation,
                    revocation_proof_sha256=current.revocation_proof_sha256,
                    decommission="passed",
                    daemon_health="passed",
                    already_decommissioned=True,
                )
            state = cast(ReachyA05CommissioningStateV1, current)
            if state.deployment.status is not ReachyA05StateStatus.REMOVED:
                raise ReachyA05DeploymentError
            expected_current = state_expectation(state)
            decommissioner = self._make_decommissioner()
            proof = await decommissioner.decommission(
                state=state,
                operation_id=_decommission_operation_id(state),
            )
            _require_decommission_proof(proof, state=state)
            self._repository.remove_local_artifacts_for_revocation(
                expected_current=expected_current
            )
            tombstone = _revoked_tombstone(
                state,
                revocation_proof_sha256=proof.revocation_proof_sha256,
                revoked_at=self._repository._current_time(),
            )
            _publish_revoked_tombstone(
                self._repository,
                tombstone=tombstone,
                expected_current=expected_current,
                revocation_proof_sha256=proof.revocation_proof_sha256,
            )
            restored = self._repository.require_current(expectation=_revoked_expectation(tombstone))
            if restored != tombstone:
                raise ReachyA05DeploymentError
            return ReachyA05DecommissionResult(
                status=ReachyA05StateStatus.REVOKED,
                state_generation=tombstone.state_generation,
                revocation_proof_sha256=tombstone.revocation_proof_sha256,
                decommission="passed",
                daemon_health="passed",
                already_decommissioned=False,
            )
        except ReachyA05DeploymentError:
            raise
        except (
            OSError,
            PermissionError,
            ReachyA05RepositoryError,
            RuntimeError,
            TypeError,
            ValueError,
        ):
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

    def _make_decommissioner(self) -> ReachyA05Decommissioner:
        if self._decommissioner_factory is None:
            return _UnavailablePhysicalDecommissioner()
        decommissioner = self._decommissioner_factory(self._repository)
        if not callable(getattr(decommissioner, "decommission", None)):
            raise ReachyA05DeploymentError
        return decommissioner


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


def _decommission_operation_id(state: ReachyA05CommissioningStateV1) -> UUID:
    if (
        type(state) is not ReachyA05CommissioningStateV1
        or state.deployment.status is not ReachyA05StateStatus.REMOVED
    ):
        raise ReachyA05DeploymentError
    return uuid5(
        _OPERATION_NAMESPACE,
        (
            "tuntun.reachy-a05.physical.v1:decommission:"
            f"{state.deployment.commissioning_id}:{state.deployment.state_generation}:"
            f"{hashlib.sha256(canonical_bytes(state.deployment)).hexdigest()}"
        ),
    )


def _require_decommission_proof(
    proof: ReachyA05DecommissionProof,
    *,
    state: ReachyA05CommissioningStateV1,
) -> None:
    deployment = state.deployment
    if (
        type(proof) is not ReachyA05DecommissionProof
        or proof.commissioning_id != deployment.commissioning_id
        or proof.state_generation != deployment.state_generation
        or proof.operation_id != _decommission_operation_id(state)
        or not _is_sha256(proof.revocation_proof_sha256)
        or not _is_sha256(proof.remote_absence_proof_sha256)
        or not _is_sha256(proof.transcript_sha256)
        or not _is_sha256(proof.verifier_public_key_sha256)
        or not _is_ed25519_key_id(proof.verifier_key_id)
        or proof.authorized_key_removed is not True
        or proof.dedicated_key_rejected is not True
        or proof.remote_root_removed is not True
        or proof.dispatcher_absent is not True
        or proof.official_daemon_healthy is not True
    ):
        raise ReachyA05DeploymentError


def _revoked_tombstone(
    state: ReachyA05CommissioningStateV1,
    *,
    revocation_proof_sha256: str,
    revoked_at: object,
) -> ReachyA05RevokedTombstoneV1:
    if state.deployment.status is not ReachyA05StateStatus.REMOVED:
        raise ReachyA05DeploymentError
    return ReachyA05RevokedTombstoneV1.model_validate(
        {
            "schema_version": "tuntun.reachy-a05-operator-state.v1",
            "record_kind": "revoked",
            "commissioning_id": state.deployment.commissioning_id,
            "state_generation": state.deployment.state_generation + 1,
            "status": ReachyA05StateStatus.REVOKED,
            "revoked_at": revoked_at,
            "prior_deployment_sha256": hashlib.sha256(
                canonical_bytes(state.deployment)
            ).hexdigest(),
            "revocation_proof_sha256": revocation_proof_sha256,
        }
    )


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


def _publish_revoked_tombstone(
    repository: ReachyA05CommissioningRepository,
    *,
    tombstone: ReachyA05RevokedTombstoneV1,
    expected_current: ReachyA05StateExpectation,
    revocation_proof_sha256: str,
) -> None:
    try:
        repository.publish_revoked_tombstone(
            tombstone,
            expected_current=expected_current,
            remote_absence_proof_sha256=revocation_proof_sha256,
        )
        return
    except (ReachyA05CommitUnknown, ReachyA05PostCommitError) as uncertainty:
        reconciliation = repository.reconcile_commit_unknown(
            uncertainty,
            candidate=tombstone,
            expected_current=expected_current,
        )
    if reconciliation is ReachyA05CommitReconciliation.COMMITTED:
        return
    if reconciliation is not ReachyA05CommitReconciliation.NOT_COMMITTED:
        raise ReachyA05DeploymentError
    repository.publish_revoked_tombstone(
        tombstone,
        expected_current=expected_current,
        remote_absence_proof_sha256=revocation_proof_sha256,
    )


def _is_sha256(value: object) -> bool:
    return (
        type(value) is str
        and len(value) == 64
        and all(character in "0123456789abcdef" for character in value)
    )


def _is_ed25519_key_id(value: object) -> bool:
    return type(value) is str and _ED25519_KEY_ID_PATTERN.fullmatch(value) is not None


def _require_ceremony_argv(argv: tuple[str, ...]) -> tuple[str, ...]:
    if type(argv) is not tuple or not 1 <= len(argv) <= _MAX_CEREMONY_ARGV:
        raise ReachyA05DeploymentError
    normalized: list[str] = []
    for index, argument in enumerate(argv):
        if (
            type(argument) is not str
            or argument == ""
            or len(argument.encode("utf-8")) > _MAX_CEREMONY_ARG_BYTES
            or any(character in argument for character in ("\x00", "\r", "\n"))
            or (index == 0 and not argument.startswith("/"))
        ):
            raise ReachyA05DeploymentError
        normalized.append(argument)
    return tuple(normalized)


async def _create_ceremony_process(
    *argv: str,
    stdin: int,
    stdout: int,
    stderr: int,
    env: Mapping[str, str],
) -> _CeremonyProcessProtocol:
    return cast(
        _CeremonyProcessProtocol,
        await asyncio.create_subprocess_exec(
            *argv,
            stdin=stdin,
            stdout=stdout,
            stderr=stderr,
            env=dict(env),
        ),
    )


def _require_ed25519_private_key(value: object) -> Ed25519PrivateKey:
    if not isinstance(value, Ed25519PrivateKey):
        raise TypeError("Reachy A0.5 decommission signer must be Ed25519")
    try:
        raw_private = value.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption())
    except ValueError as error:
        raise ValueError("invalid Reachy A0.5 decommission signer") from error
    if type(raw_private) is not bytes or len(raw_private) != 32:
        raise ValueError("invalid Reachy A0.5 decommission signer")
    return Ed25519PrivateKey.from_private_bytes(raw_private)


def _ed25519_public_key_from_raw(value: bytes) -> tuple[Ed25519PublicKey, str]:
    if type(value) is not bytes or len(value) != 32:
        raise ReachyA05DeploymentError
    try:
        public_key = Ed25519PublicKey.from_public_bytes(value)
        raw_public = public_key.public_bytes(Encoding.Raw, PublicFormat.Raw)
    except (TypeError, ValueError):
        raise ReachyA05DeploymentError from None
    if type(raw_public) is not bytes or len(raw_public) != 32:
        raise ReachyA05DeploymentError
    return public_key, hashlib.sha256(_ssh_ed25519_public_blob(raw_public)).hexdigest()


def _ssh_ed25519_public_blob(raw_public_key: bytes) -> bytes:
    if type(raw_public_key) is not bytes or len(raw_public_key) != 32:
        raise ReachyA05DeploymentError
    key_type = b"ssh-ed25519"
    return (
        len(key_type).to_bytes(4, "big")
        + key_type
        + len(raw_public_key).to_bytes(4, "big")
        + raw_public_key
    )


def _verify_decommission_proof_signature(
    public_key: Ed25519PublicKey,
    proof: ReachyA05DecommissionProofFile,
) -> None:
    try:
        signature = base64.b64decode(proof.signature_b64, validate=True)
    except (ValueError, binascii.Error):
        raise ReachyA05DeploymentError from None
    if len(signature) != 64 or base64.b64encode(signature).decode("ascii") != proof.signature_b64:
        raise ReachyA05DeploymentError
    try:
        public_key.verify(signature, proof.signing_bytes())
    except (InvalidSignature, TypeError, ValueError):
        raise ReachyA05DeploymentError from None


__all__ = [
    "build_reachy_a05_decommission_ceremony_request",
    "build_reachy_a05_decommission_statement",
    "ReachyA05DecommissionCeremonyObserver",
    "ReachyA05DecommissionCeremonyRequestV1",
    "ReachyA05DecommissionObservation",
    "ReachyA05DecommissionObservationV1",
    "ReachyA05DecommissionProofFile",
    "ReachyA05DecommissionProof",
    "ReachyA05DecommissionResult",
    "ReachyA05DecommissionStatementV1",
    "ReachyA05Decommissioner",
    "ReachyA05LocalCeremonyCommandObserver",
    "ReachyA05PhysicalRuntime",
    "ReachyA05ProofFileDecommissioner",
    "ReachyA05SignedCeremonyDecommissioner",
    "sign_reachy_a05_decommission_proof_file",
]
