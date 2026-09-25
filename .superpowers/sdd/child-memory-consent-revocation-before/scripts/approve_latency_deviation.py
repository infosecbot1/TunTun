from __future__ import annotations

import argparse
import asyncio
import os
import sys
from collections.abc import Mapping
from contextlib import suppress
from dataclasses import dataclass
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from typing import Any, Literal, Protocol, cast
from uuid import UUID, uuid4

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    sys.modules.setdefault("scripts.approve_latency_deviation", sys.modules[__name__])

import rfc8785
from pydantic import ValidationError
from tuntun_contracts.actions import (
    ActionBinding,
    ActionReceipt,
    LatencyDeviationActionDraft,
    latency_deviation_action_parameters,
)
from tuntun_contracts.base import Commitment
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.policy import AssuranceLevel, AuthContext
from tuntun_core.services.actions.claims import ActionExecutionClaim
from tuntun_core.services.actions.parameter_binding import ActionParameterBindingVerifier
from tuntun_core.services.actions.proposals import StagedActionProposal
from tuntun_core.services.actions.providers.external import external_service_action_parameters
from tuntun_core.services.actions.receipts import ActionReceiptValidator
from tuntun_core.services.policy.action_registry import ActionRegistry

from scripts.evidence import (
    MAX_SIGNED_EVIDENCE_BYTES,
    EvidenceSigningService,
    SignedEvidence,
    canonical,
    parse_control_json,
    read_stable_bytes,
)
from scripts.release_async import drain
from scripts.verify_soak_evidence import (
    FIRST_AUDIO_P95_LIMIT_MS,
    RELEASE_LATENCY_ACTION,
    latency_deviation_parameters,
    reconstruct_latency_binding,
)

_SHA256_HEX = frozenset("0123456789abcdef")


class _LatencyUnitOfWorkFactory(Protocol):
    def __call__(self) -> Any: ...


class _ActionProposalReaderPort(Protocol):
    async def reload_validated_in_uow(
        self,
        uow: object,
        proposal_id: UUID,
    ) -> StagedActionProposal: ...


class _ConsumedAuthenticationReaderPort(Protocol):
    async def require_consumed_context_in_uow(
        self,
        uow: object,
        grant_id: UUID,
        binding: object,
    ) -> AuthContext: ...


class _LatencyActionFlowPort(Protocol):
    def execute_latency_deviation(self, request: LatencyDeviationApprovalRequest) -> UUID: ...


@dataclass(frozen=True, slots=True)
class LatencyDeviationApprovalRequest:
    candidate_version: str
    candidate_commit: str
    run_id: UUID
    observed_ms: int
    limit_ms: int
    release_notes_sha256: str
    expires_at: datetime
    approved_at: datetime
    action_name: Literal["release.latency.accept"] = "release.latency.accept"

    @classmethod
    def from_run(
        cls,
        run: Mapping[str, Any],
        *,
        release_notes_sha256: str,
        expires_at: datetime,
        approved_at: datetime,
    ) -> LatencyDeviationApprovalRequest:
        try:
            observed_ms = _require_int(run["first_audio_p95_ms"], name="first_audio_p95_ms")
            request = cls(
                candidate_version=_require_str(run["version"], name="version"),
                candidate_commit=_require_str(run["commit"], name="commit"),
                run_id=UUID(_require_str(run["run_id"], name="run_id")),
                observed_ms=observed_ms,
                limit_ms=FIRST_AUDIO_P95_LIMIT_MS,
                release_notes_sha256=_require_sha256(release_notes_sha256),
                expires_at=_require_aware(expires_at, name="expires_at"),
                approved_at=_require_aware(approved_at, name="approved_at"),
            )
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError("latency deviation request invalid") from error
        if request.observed_ms <= request.limit_ms:
            raise ValueError("latency deviation is not required")
        if request.approved_at >= request.expires_at:
            raise ValueError("latency deviation expiry invalid")
        return request

    def action_parameters(self) -> dict[str, object]:
        return dict(
            latency_deviation_action_parameters(
                {
                    "candidate_commit": self.candidate_commit,
                    "candidate_version": self.candidate_version,
                    "expires_at": self.expires_at,
                    "limit_ms": self.limit_ms,
                    "metric": "first_audio_p95_ms",
                    "observed_ms": self.observed_ms,
                    "release_notes_sha256": self.release_notes_sha256,
                    "run_id": self.run_id,
                }
            )
        )


@dataclass(frozen=True, slots=True)
class LatencyDeviationReceiptApproval:
    receipt_id: UUID
    binding: ActionBinding
    auth: AuthContext


class PersistedLatencyDeviationReceiptVerifier:
    """Reopen the complete persisted authority chain for one latency deviation."""

    def __init__(
        self,
        *,
        uow_factory: _LatencyUnitOfWorkFactory,
        proposals: _ActionProposalReaderPort,
        authentication: _ConsumedAuthenticationReaderPort,
        parameter_verifier: ActionParameterBindingVerifier,
        receipt_validator: ActionReceiptValidator,
        parameter_commitment_root: bytes,
        parameter_commitment_key_id: str,
        action_policy_version: str,
        current_candidate: tuple[str, str] | None = None,
    ) -> None:
        if (
            not callable(uow_factory)
            or not callable(getattr(proposals, "reload_validated_in_uow", None))
            or not callable(getattr(authentication, "require_consumed_context_in_uow", None))
            or type(parameter_verifier) is not ActionParameterBindingVerifier
            or type(receipt_validator) is not ActionReceiptValidator
            or type(parameter_commitment_root) is not bytes
            or len(parameter_commitment_root) != 32
            or type(parameter_commitment_key_id) is not str
            or not parameter_commitment_key_id
            or type(action_policy_version) is not str
            or action_policy_version != ActionRegistry.default().version
            or (
                current_candidate is not None
                and (
                    type(current_candidate) is not tuple
                    or len(current_candidate) != 2
                    or type(current_candidate[0]) is not str
                    or type(current_candidate[1]) is not str
                )
            )
        ):
            raise TypeError("production latency receipt verifier dependencies required")
        self._uow_factory = uow_factory
        self._proposals = proposals
        self._authentication = authentication
        self._parameters = parameter_verifier
        self._receipts = receipt_validator
        self._parameter_commitment_root = parameter_commitment_root
        self._parameter_commitment_key_id = parameter_commitment_key_id
        self._action_policy_version = action_policy_version
        self._current_candidate = current_candidate
        self._runner: asyncio.Runner | None = None
        self._closed = False

    async def aclose(self) -> None:
        if self._closed:
            return
        runner = self._runner
        if runner is not None:
            await drain(asyncio.to_thread(self._close_runner, runner))
            return
        await drain(self._close_dependencies())

    def close(self) -> None:
        if self._closed:
            return
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            runner = self._runner
            if runner is None:
                runner = asyncio.Runner()
            self._close_runner(runner)
            return
        raise RuntimeError("latency deviation verifier close requires aclose inside an event loop")

    async def _close_dependencies(self) -> asyncio.Runner | None:
        if self._closed:
            return None
        try:
            closer = getattr(self._uow_factory, "aclose", None)
            if callable(closer):
                await closer()
            return self._runner
        finally:
            self._closed = True

    def _require_runner(self) -> asyncio.Runner:
        runner = self._runner
        if self._closed:
            raise PermissionError("latency deviation receipt invalid")
        if runner is None:
            runner = asyncio.Runner()
            self._runner = runner
        return runner

    def _close_runner(self, runner: asyncio.Runner) -> None:
        primary: BaseException | None = None
        closed_runner: asyncio.Runner | None = None
        try:
            closed_runner = runner.run(self._close_dependencies())
        except BaseException as error:
            primary = error
        finally:
            if self._runner is runner:
                self._runner = None
            try:
                (closed_runner or runner).close()
            except BaseException as cleanup_error:
                if primary is None:
                    raise
                primary.add_note(
                    "additional latency verifier Runner cleanup failure: "
                    f"{type(cleanup_error).__name__}: {cleanup_error}"
                )
        if primary is not None:
            raise primary

    def commitment(self, purpose: str, parameters: Mapping[str, Any]) -> Commitment:
        if purpose != RELEASE_LATENCY_ACTION:
            raise PermissionError("latency deviation receipt invalid")
        return commit_private(
            self._parameter_commitment_root,
            self._parameter_commitment_key_id,
            "action.parameters",
            rfc8785.dumps(dict(parameters)),
        )

    def verify_owner(
        self,
        receipt_id: UUID,
        expected_binding: ActionBinding,
        approved_at: datetime,
    ) -> AuthContext:
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            return self._require_runner().run(
                self._verify(
                    receipt_id,
                    expected_binding=expected_binding,
                    approved_at=approved_at,
                    request=None,
                )
            )
        raise PermissionError("latency deviation receipt invalid")

    def verify_request_receipt(
        self,
        receipt_id: UUID,
        request: LatencyDeviationApprovalRequest,
    ) -> AuthContext:
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            return self._require_runner().run(
                self._verify(
                    receipt_id,
                    expected_binding=None,
                    approved_at=request.approved_at,
                    request=request,
                )
            )
        raise PermissionError("latency deviation receipt invalid")

    async def _verify(
        self,
        receipt_id: UUID,
        *,
        expected_binding: ActionBinding | None,
        approved_at: datetime,
        request: LatencyDeviationApprovalRequest | None,
    ) -> AuthContext:
        try:
            if self._closed or type(receipt_id) is not UUID or type(approved_at) is not datetime:
                raise PermissionError("latency_deviation_receipt_invalid")
            approved_at = _require_aware(approved_at, name="approved_at")
            async with self._uow_factory() as uow:
                proposal_id = await uow.run_sync(
                    lambda tx: _proposal_id_for_receipt(tx, receipt_id)
                )
                proposal = await self._proposals.reload_validated_in_uow(uow, proposal_id)
                draft = self._require_exact_draft(
                    proposal,
                    expected_binding=expected_binding,
                    request=request,
                )
                claim = await uow.action_execution_claims.get_by_proposal(proposal_id)
                receipt = await uow.action_receipts.get_by_proposal(proposal_id)
                exact_receipt = self._receipts.require_exact(
                    receipt,
                    proposal_id=proposal.proposal_id,
                    household_id=proposal.validated.binding.household_id,
                    action_name=RELEASE_LATENCY_ACTION,
                    resource_scope=proposal.validated.resource_scope,
                    resource_id=proposal.validated.binding.resource_id,
                    idempotency_key=proposal.validated.binding.idempotency_key,
                )
                self._require_execution_chain(
                    proposal,
                    claim,
                    exact_receipt,
                    receipt_id=receipt_id,
                    approved_at=approved_at,
                )
                if claim is None:
                    raise PermissionError("latency_deviation_receipt_invalid")
                auth = await self._authentication.require_consumed_context_in_uow(
                    uow,
                    claim.grant_id,
                    proposal.validated.binding,
                )
                await self._require_auth_chain(uow, auth, claim=claim, receipt=exact_receipt)
                self._parameters.require(
                    proposal.validated.binding,
                    action_name=RELEASE_LATENCY_ACTION,
                    resource_type="soak_run",
                    resource_id=draft.run_id,
                    actor_id=auth.subject_id,
                    parameters=dict(external_service_action_parameters(draft)),
                )
                await uow.rollback()
                return auth
        except PermissionError:
            raise PermissionError("latency deviation receipt invalid") from None
        except (AttributeError, KeyError, RuntimeError, TypeError, ValueError):
            raise PermissionError("latency deviation receipt invalid") from None

    def _require_exact_draft(
        self,
        proposal: object,
        *,
        expected_binding: ActionBinding | None,
        request: LatencyDeviationApprovalRequest | None,
    ) -> LatencyDeviationActionDraft:
        if type(proposal) is not StagedActionProposal:
            raise PermissionError("latency_deviation_receipt_invalid")
        draft = proposal.validated.draft
        binding = proposal.validated.binding
        if (
            type(draft) is not LatencyDeviationActionDraft
            or binding.action_name != RELEASE_LATENCY_ACTION
            or binding.resource_type != "soak_run"
            or binding.resource_id != draft.run_id
            or binding.policy_version != self._action_policy_version
            or draft.action_name != RELEASE_LATENCY_ACTION
            or draft.resource_type != "soak_run"
            or draft.resource_id != draft.run_id
            or draft.metric != "first_audio_p95_ms"
            or draft.limit_ms != FIRST_AUDIO_P95_LIMIT_MS
            or (
                expected_binding is not None
                and canonical(binding.model_dump(mode="json"))
                != canonical(expected_binding.model_dump(mode="json"))
            )
            or (
                self._current_candidate is not None
                and (
                    draft.candidate_version != self._current_candidate[0]
                    or draft.candidate_commit != self._current_candidate[1]
                )
            )
        ):
            raise PermissionError("latency_deviation_receipt_invalid")
        if request is not None and (
            draft.candidate_version != request.candidate_version
            or draft.candidate_commit != request.candidate_commit
            or draft.run_id != request.run_id
            or draft.observed_ms != request.observed_ms
            or draft.limit_ms != request.limit_ms
            or draft.release_notes_sha256 != request.release_notes_sha256
            or draft.expires_at != request.expires_at
        ):
            raise PermissionError("latency_deviation_receipt_invalid")
        return draft

    @staticmethod
    def _require_execution_chain(
        proposal: StagedActionProposal,
        claim: ActionExecutionClaim | None,
        receipt: ActionReceipt,
        *,
        receipt_id: UUID,
        approved_at: datetime,
    ) -> None:
        if (
            type(claim) is not ActionExecutionClaim
            or proposal.status != "executed"
            or proposal.execution_receipt_id != receipt_id
            or claim.proposal_id != proposal.proposal_id
            or claim.state != "succeeded"
            or claim.receipt_id != receipt_id
            or receipt.receipt_id != receipt_id
            or receipt.outcome != "executed"
            or claim.sent_at is None
            or claim.finished_at is None
            or not proposal.created_at
            <= claim.sent_at
            <= receipt.occurred_at
            <= claim.finished_at
            <= approved_at
            or receipt.occurred_at > proposal.expires_at
        ):
            raise PermissionError("latency_deviation_receipt_invalid")

    @staticmethod
    async def _require_auth_chain(
        uow: object,
        auth: AuthContext,
        *,
        claim: ActionExecutionClaim,
        receipt: ActionReceipt,
    ) -> None:
        if (
            type(auth) is not AuthContext
            or auth.grant_id != claim.grant_id
            or auth.assurance is not AssuranceLevel.PASSKEY_VERIFIED
            or auth.assurance_source != "passkey"
            or auth.subject_id is None
            or not auth.consumed_at <= receipt.occurred_at
        ):
            raise PermissionError("latency_deviation_receipt_invalid")
        owner_id = auth.subject_id
        household_id = auth.binding.household_id
        current = await cast(Any, uow).run_sync(
            lambda tx: _current_owner_matches(tx, household_id, owner_id)
        )
        if not current:
            raise PermissionError("latency_deviation_receipt_invalid")


class PersistedLatencyDeviationApprovalService:
    """Execute/reopen a fresh latency action receipt before signing release evidence."""

    def __init__(
        self,
        *,
        action_flow: _LatencyActionFlowPort,
        receipt_verifier: PersistedLatencyDeviationReceiptVerifier,
    ) -> None:
        if (
            not callable(getattr(action_flow, "execute_latency_deviation", None))
            or type(receipt_verifier) is not PersistedLatencyDeviationReceiptVerifier
        ):
            raise TypeError("production latency approval dependencies required")
        self._action_flow = action_flow
        self._receipt_verifier = receipt_verifier
        self._used_receipts: set[UUID] = set()

    @property
    def receipt_verifier(self) -> PersistedLatencyDeviationReceiptVerifier:
        return self._receipt_verifier

    def approve(
        self,
        request: LatencyDeviationApprovalRequest,
    ) -> LatencyDeviationReceiptApproval:
        if type(request) is not LatencyDeviationApprovalRequest:
            raise TypeError("latency deviation approval request required")
        receipt_id = self._action_flow.execute_latency_deviation(request)
        if type(receipt_id) is not UUID or receipt_id in self._used_receipts:
            raise PermissionError("latency deviation receipt invalid")
        auth = self._receipt_verifier.verify_request_receipt(receipt_id, request)
        self._used_receipts.add(receipt_id)
        return LatencyDeviationReceiptApproval(receipt_id, auth.binding, auth)


def approve_latency_deviation(
    run: Mapping[str, Any],
    *,
    release_notes_sha256: str,
    expires_at: datetime,
    approval_service: PersistedLatencyDeviationApprovalService,
    signer: EvidenceSigningService,
    approved_at: datetime,
) -> SignedEvidence:
    if signer.purpose != "latency_deviation":
        raise ValueError("latency_deviation signer required")
    if type(approval_service) is not PersistedLatencyDeviationApprovalService:
        raise TypeError("production latency approval service required")
    request = LatencyDeviationApprovalRequest.from_run(
        run,
        release_notes_sha256=release_notes_sha256,
        expires_at=expires_at,
        approved_at=approved_at,
    )
    approval = approval_service.approve(request)
    if (
        approval.auth.assurance is not AssuranceLevel.PASSKEY_VERIFIED
        or approval.auth.assurance_source != "passkey"
        or approval.auth.subject_id != approval.binding.subject_id
        or canonical(approval.auth.binding.model_dump(mode="json"))
        != canonical(approval.binding.model_dump(mode="json"))
    ):
        raise PermissionError("latency deviation receipt invalid")
    payload = _latency_deviation_payload(
        request,
        auth_receipt_id=approval.receipt_id,
        auth_binding=approval.binding,
    )
    reconstruct_latency_binding(payload, approval_service.receipt_verifier)
    return signer.sign(payload)


def _latency_deviation_payload(
    request: LatencyDeviationApprovalRequest,
    *,
    auth_receipt_id: UUID,
    auth_binding: ActionBinding,
) -> dict[str, object]:
    return {
        "schema_version": "tuntun.latency-deviation.v1",
        "candidate_version": request.candidate_version,
        "candidate_commit": request.candidate_commit,
        "run_id": str(request.run_id),
        "metric": "first_audio_p95_ms",
        "observed_ms": request.observed_ms,
        "limit_ms": request.limit_ms,
        "release_notes_sha256": request.release_notes_sha256,
        "approved_at": _utc_z(request.approved_at),
        "expires_at": _utc_z(request.expires_at),
        "auth_receipt_id": str(auth_receipt_id),
        "auth_binding": auth_binding.model_dump(mode="json"),
    }


def _proposal_id_for_receipt(tx: Any, receipt_id: UUID) -> UUID:
    row = tx.exec_driver_sql(
        "SELECT proposal_id FROM action_receipts WHERE id=?",
        (str(receipt_id),),
    ).fetchone()
    mapping = getattr(row, "_mapping", None)
    if mapping is None:
        raise PermissionError("latency_deviation_receipt_invalid")
    value = mapping.get("proposal_id")
    if type(value) is not str or len(value) != 36:
        raise PermissionError("latency_deviation_receipt_invalid")
    try:
        proposal_id = UUID(value)
    except ValueError:
        raise PermissionError("latency_deviation_receipt_invalid") from None
    if str(proposal_id) != value:
        raise PermissionError("latency_deviation_receipt_invalid")
    return proposal_id


def _current_owner_matches(tx: Any, household_id: UUID, subject_id: UUID) -> bool:
    row = tx.exec_driver_sql(
        "SELECT s.id FROM subjects AS s "
        "JOIN current_owner_authority AS owner "
        "ON owner.household_id=s.household_id AND owner.subject_id=s.id "
        "WHERE s.household_id=? AND s.id=? AND s.profile_class='owner' "
        "AND s.active=1 AND s.revoked_at IS NULL",
        (str(household_id), str(subject_id)),
    ).fetchone()
    mapping = getattr(row, "_mapping", None)
    return mapping is not None and mapping.get("id") == str(subject_id)


def _require_str(value: Any, *, name: str) -> str:
    if type(value) is not str:
        raise ValueError(f"{name} must be a string")
    return value


def _require_int(value: Any, *, name: str) -> int:
    if type(value) is not int:
        raise ValueError(f"{name} must be an integer")
    return value


def _require_sha256(value: str) -> str:
    if type(value) is not str or len(value) != 64 or any(ch not in _SHA256_HEX for ch in value):
        raise ValueError("release notes digest invalid")
    return value


def _require_aware(value: datetime, *, name: str) -> datetime:
    if type(value) is not datetime or value.tzinfo is None:
        raise ValueError(f"{name} must be timezone-aware")
    return value.astimezone(UTC)


def _utc_z(value: datetime) -> str:
    return _require_aware(value, name="datetime").isoformat().replace("+00:00", "Z")


def _load_signed_run(path: Path) -> SignedEvidence:
    try:
        return SignedEvidence.model_validate_json(
            read_stable_bytes(path, max_bytes=MAX_SIGNED_EVIDENCE_BYTES),
            strict=True,
        )
    except ValidationError as error:
        raise ValueError("signed run evidence file invalid") from error


def _signed_run_from_mapping(value: object) -> SignedEvidence:
    try:
        return SignedEvidence.model_validate_json(canonical(value), strict=True)
    except ValidationError as error:
        raise ValueError("failed soak verification record invalid") from error


def _failed_latency_run(
    failed: Mapping[str, Any],
    *,
    version: str,
    commit: str,
) -> SignedEvidence:
    failures = failed.get("failures")
    runs = failed.get("runs")
    if not isinstance(failures, list) or not isinstance(runs, list):
        raise ValueError("failed soak verification record invalid")
    latency_kinds = {
        item.removesuffix(":latency_deviation")
        for item in failures
        if type(item) is str and item.endswith(":latency_deviation")
    }
    if not latency_kinds:
        raise ValueError("failed soak verification record missing latency deviation")
    candidates: list[SignedEvidence] = []
    for item in runs:
        run = _signed_run_from_mapping(item)
        payload = run.payload
        if payload.get("kind") in latency_kinds:
            if (
                payload.get("version") != version
                or payload.get("commit") != commit
                or type(payload.get("run_id")) is not str
                or type(payload.get("first_audio_p95_ms")) is not int
                or payload["first_audio_p95_ms"] <= FIRST_AUDIO_P95_LIMIT_MS
            ):
                raise ValueError("failed soak verification record invalid")
            candidates.append(run)
    if len(candidates) != 1:
        raise ValueError("failed soak verification record invalid")
    return candidates[0]


def _write_atomic_signed(path: Path, envelope: SignedEvidence) -> None:
    raw = canonical(envelope.model_dump(mode="json"))
    if len(raw) > MAX_SIGNED_EVIDENCE_BYTES:
        raise ValueError("signed evidence output too large")
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.{uuid4()}.tmp")
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    fd = os.open(tmp, flags, 0o600)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(raw)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
    except Exception:
        with suppress(FileNotFoundError):
            tmp.unlink()
        raise


def _cmd_approve(args: argparse.Namespace) -> int:
    from scripts.release_ceremony_composition import load_release_ceremony_composition

    failed = parse_control_json(
        args.failed_verification, max_bytes=16 * 1024, require_canonical=False
    )
    if (
        not isinstance(failed, Mapping)
        or failed.get("allowed") is not False
        or not isinstance(failed.get("failures"), list)
    ):
        raise ValueError("failed soak verification record invalid")
    if type(args.version) is not str or not args.version:
        raise ValueError("version")
    if (
        type(args.commit) is not str
        or len(args.commit) != 40
        or any(ch not in _SHA256_HEX for ch in args.commit)
    ):
        raise ValueError("commit")
    run = _failed_latency_run(failed, version=args.version, commit=args.commit)
    release_notes_sha256 = sha256(
        read_stable_bytes(args.release_notes, max_bytes=16 * 1024 * 1024)
    ).hexdigest()
    approved_at = datetime.now(UTC)
    composition = load_release_ceremony_composition()
    try:
        signer = composition.signer(
            args.signer_service,
            "latency_deviation",
            _SystemUtcClock(),
        )
        service = cast(
            PersistedLatencyDeviationApprovalService,
            composition.latency_approval_service(current_candidate=(args.version, args.commit)),
        )
        envelope = approve_latency_deviation(
            run.payload,
            release_notes_sha256=release_notes_sha256,
            expires_at=composition.latency_expires_at(approved_at),
            approval_service=service,
            signer=signer,
            approved_at=approved_at,
        )
        output_path = args.output_dir / f"{run.payload['run_id']}.json"
        _write_atomic_signed(output_path, envelope)
        return 0
    finally:
        composition.close()


class _SystemUtcClock:
    def now(self) -> datetime:
        return datetime.now(UTC)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Approve Phase 1 first-audio latency deviation")
    parser.add_argument("--failed-verification", type=Path, required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--release-notes", type=Path, required=True)
    parser.add_argument("--signer-service", required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    try:
        return _cmd_approve(args)
    except (PermissionError, RuntimeError, TypeError, ValueError) as error:
        print(str(error), file=sys.stderr)
        return 2
    except OSError:
        print("release ceremony file unavailable", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = [
    "LatencyDeviationApprovalRequest",
    "LatencyDeviationReceiptApproval",
    "PersistedLatencyDeviationApprovalService",
    "PersistedLatencyDeviationReceiptVerifier",
    "RELEASE_LATENCY_ACTION",
    "approve_latency_deviation",
    "latency_deviation_parameters",
]
