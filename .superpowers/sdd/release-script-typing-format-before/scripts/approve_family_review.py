"""Create a stage-bound owner review only after an exact passkey action receipt."""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from typing import Any, Literal, Protocol, TypeGuard
from uuid import NAMESPACE_URL, UUID, uuid5

from tuntun_contracts.actions import ActionBinding, FamilyStageReviewActionDraft
from tuntun_contracts.base import Commitment
from tuntun_contracts.policy import AssuranceLevel, AuthContext

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    sys.modules.setdefault("scripts.approve_family_review", sys.modules[__name__])

from pydantic import ValidationError

from scripts.evidence import (
    MAX_SIGNED_EVIDENCE_BYTES,
    EvidenceSigningService,
    SignedEvidence,
    SignerRegistry,
    canonical,
    read_stable_bytes,
    write_new_private_file,
)
from scripts.record_family_stage import (
    VerifiedFamilyStage,
    family_stage_resource_id,
    reconstruct_review_binding,
    verify_family_stage,
)
from scripts.release_action_approval import ReleaseActionExecution

_VERSION = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+-]{0,127}$")
_COMMIT = re.compile(r"^[0-9a-f]{40,64}$")
_DIGEST = re.compile(r"^[0-9a-f]{64}$")
_POLICY_VERSION = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+-]{0,127}$")
_SIGNING_WINDOW = timedelta(minutes=5)


@dataclass(frozen=True, slots=True)
class FamilyReviewBindingContext:
    household_id: UUID
    policy_version: str
    owner_session_id: UUID
    owner_subject_id: UUID

    def __post_init__(self) -> None:
        if (
            type(self.household_id) is not UUID
            or self.household_id.int == 0
            or type(self.owner_session_id) is not UUID
            or self.owner_session_id.int == 0
            or type(self.owner_subject_id) is not UUID
            or self.owner_subject_id.int == 0
            or type(self.policy_version) is not str
            or _POLICY_VERSION.fullmatch(self.policy_version) is None
        ):
            raise ValueError("family review binding context rejected")


@dataclass(frozen=True, slots=True)
class FamilyReviewApprovalRequest:
    candidate_version: str
    candidate_commit: str
    reviewed_stage_sha256: str
    decision: Literal["proceed", "stop"]
    expires_at: datetime

    def __post_init__(self) -> None:
        if (
            type(self.candidate_version) is not str
            or _VERSION.fullmatch(self.candidate_version) is None
            or type(self.candidate_commit) is not str
            or _COMMIT.fullmatch(self.candidate_commit) is None
            or type(self.reviewed_stage_sha256) is not str
            or _DIGEST.fullmatch(self.reviewed_stage_sha256) is None
            or self.decision not in {"proceed", "stop"}
            or not _aware(self.expires_at)
        ):
            raise ValueError("family review approval request rejected")

    def action_parameters(self) -> dict[str, Any]:
        return {
            "candidate_version": self.candidate_version,
            "candidate_commit": self.candidate_commit,
            "reviewed_stage_sha256": self.reviewed_stage_sha256,
            "decision": self.decision,
            "expires_at": _utc_z(self.expires_at),
        }


@dataclass(frozen=True, slots=True)
class FamilyReviewReceiptApproval:
    receipt_id: UUID
    binding: ActionBinding
    auth: AuthContext


class FamilyReviewApprovalService(Protocol):
    def commitment(self, purpose: str, parameters: dict[str, Any]) -> Commitment: ...

    def verify_owner(
        self,
        receipt_id: UUID,
        expected_binding: ActionBinding,
        approved_at: datetime,
    ) -> AuthContext: ...

    def approve(
        self,
        request: FamilyReviewApprovalRequest,
        expected_binding: ActionBinding,
    ) -> FamilyReviewReceiptApproval: ...


class _FamilyReviewActionFlow(Protocol):
    def execute_family_review(
        self,
        request: FamilyReviewApprovalRequest,
        expected_binding: ActionBinding,
    ) -> object: ...


class _FamilyReviewReceiptVerifier(Protocol):
    def commitment(self, purpose: str, parameters: dict[str, Any]) -> object: ...

    def verify_owner(
        self,
        receipt_id: UUID,
        expected_binding: ActionBinding,
        approved_at: datetime,
    ) -> object: ...


def _is_family_review_flow(value: object) -> TypeGuard[_FamilyReviewActionFlow]:
    return callable(getattr(value, "execute_family_review", None))


def _is_family_review_receipt_verifier(
    value: object,
) -> TypeGuard[_FamilyReviewReceiptVerifier]:
    return callable(getattr(value, "commitment", None)) and callable(
        getattr(value, "verify_owner", None)
    )


class PersistedFamilyReviewApprovalService:
    """Execute and reopen the persisted owner action before review signing."""

    def __init__(self, action_flow: object, receipt_verifier: object) -> None:
        if (
            not _is_family_review_flow(action_flow)
            or not _is_family_review_receipt_verifier(receipt_verifier)
        ):
            raise TypeError("production family review approval dependencies required")
        self._action_flow = action_flow
        self._receipt_verifier = receipt_verifier
        self._used_receipts: set[UUID] = set()

    def commitment(self, purpose: str, parameters: dict[str, Any]) -> Commitment:
        value = self._receipt_verifier.commitment(purpose, parameters)
        if type(value) is not Commitment:
            raise PermissionError("family review receipt rejected")
        return value

    def approve(
        self,
        request: FamilyReviewApprovalRequest,
        expected_binding: ActionBinding,
    ) -> FamilyReviewReceiptApproval:
        if (
            type(request) is not FamilyReviewApprovalRequest
            or type(expected_binding) is not ActionBinding
        ):
            raise TypeError("family review approval request rejected")
        execution = self._action_flow.execute_family_review(request, expected_binding)
        if (
            type(execution) is not ReleaseActionExecution
            or execution.receipt_id in self._used_receipts
        ):
            raise PermissionError("family review receipt rejected")
        auth = self.verify_owner(execution.receipt_id, expected_binding, execution.consumed_at)
        self._used_receipts.add(execution.receipt_id)
        return FamilyReviewReceiptApproval(execution.receipt_id, expected_binding, auth)

    def verify_owner(
        self,
        receipt_id: UUID,
        expected_binding: ActionBinding,
        approved_at: datetime,
    ) -> AuthContext:
        value = self._receipt_verifier.verify_owner(receipt_id, expected_binding, approved_at)
        if type(value) is not AuthContext:
            raise PermissionError("family review receipt rejected")
        return value


def build_family_review_binding(
    stage: VerifiedFamilyStage,
    request: FamilyReviewApprovalRequest,
    context: FamilyReviewBindingContext,
    commitment_service: FamilyReviewApprovalService,
) -> ActionBinding:
    if (
        type(stage) is not VerifiedFamilyStage
        or type(request) is not FamilyReviewApprovalRequest
        or type(context) is not FamilyReviewBindingContext
        or stage.candidate_version != request.candidate_version
        or stage.candidate_commit != request.candidate_commit
        or stage.envelope_sha256 != request.reviewed_stage_sha256
    ):
        raise ValueError("family review binding input rejected")
    parameters = request.action_parameters()
    commitment = commitment_service.commitment("release.family_stage.review", parameters)
    if type(commitment) is not Commitment:
        raise ValueError("family review parameter commitment rejected")
    release_key_hash = sha256(canonical(parameters)).hexdigest()

    def stable(kind: str) -> UUID:
        return uuid5(NAMESPACE_URL, f"tuntun:family-stage-review:{kind}:{release_key_hash}")

    draft = FamilyStageReviewActionDraft(
        proposal_id=stable("proposal"),
        schema_version="1.0",
        resource_type="family_stage",
        resource_id=family_stage_resource_id(stage.envelope_sha256),
        parameters_commitment=commitment,
        uncertainty_micros=0,
        expires_at=request.expires_at.astimezone(UTC),
        idempotency_key=stable("idempotency"),
        action_name="release.family_stage.review",
        candidate_version=request.candidate_version,
        candidate_commit=request.candidate_commit,
        reviewed_stage_sha256=request.reviewed_stage_sha256,
        decision=request.decision,
    )
    return ActionBinding(
        household_id=context.household_id,
        proposal_id=draft.proposal_id,
        turn_id=stable("turn"),
        idempotency_key=draft.idempotency_key,
        action_name=draft.action_name,
        resource_type=draft.resource_type,
        resource_id=draft.resource_id,
        parameter_commitment=draft.parameters_commitment,
        policy_version=context.policy_version,
        session_id=context.owner_session_id,
        subject_id=context.owner_subject_id,
    )


def approve_family_review(
    stage_envelope: SignedEvidence,
    stage_schema: dict[str, Any],
    registry: SignerRegistry,
    *,
    version: str,
    commit: str,
    now: datetime,
    expires_at: datetime,
    decision: Literal["proceed", "stop"],
    binding_context: FamilyReviewBindingContext,
    approval_service: FamilyReviewApprovalService,
    signer: EvidenceSigningService,
) -> SignedEvidence:
    if signer.purpose != "family_review":
        raise ValueError("family_review signer required")
    if (
        not callable(getattr(approval_service, "commitment", None))
        or not callable(getattr(approval_service, "approve", None))
        or not callable(getattr(approval_service, "verify_owner", None))
        or type(binding_context) is not FamilyReviewBindingContext
    ):
        raise TypeError("family review production approval service required")
    verified_stage = verify_family_stage(
        stage_envelope,
        stage_schema,
        registry,
        version,
        commit,
        now,
    )
    if not _aware(now) or not _aware(expires_at) or now >= expires_at:
        raise ValueError("family review ceremony time rejected")
    request = FamilyReviewApprovalRequest(
        candidate_version=version,
        candidate_commit=commit,
        reviewed_stage_sha256=verified_stage.envelope_sha256,
        decision=decision,
        expires_at=expires_at,
    )
    expected_binding = build_family_review_binding(
        verified_stage,
        request,
        binding_context,
        approval_service,
    )
    approval = approval_service.approve(request, expected_binding)
    if type(approval) is not FamilyReviewReceiptApproval:
        raise PermissionError("family review receipt rejected")
    auth = approval.auth
    if (
        type(approval.receipt_id) is not UUID
        or approval.receipt_id.int == 0
        or type(approval.binding) is not ActionBinding
        or approval.binding != expected_binding
        or type(auth) is not AuthContext
        or auth.grant_id is None
        or auth.subject_id != binding_context.owner_subject_id
        or auth.assurance is not AssuranceLevel.PASSKEY_VERIFIED
        or auth.assurance_source != "passkey"
        or auth.binding != expected_binding
    ):
        raise PermissionError("family review receipt rejected")
    approved_at = auth.consumed_at
    if (
        not _aware(approved_at)
        or not now <= approved_at < request.expires_at
        or approved_at < verified_stage.ended_at
    ):
        raise PermissionError("family review receipt rejected")
    try:
        persisted_auth = approval_service.verify_owner(
            approval.receipt_id,
            expected_binding,
            approved_at,
        )
    except (AttributeError, PermissionError, RuntimeError, TypeError, ValueError):
        raise PermissionError("family review receipt rejected") from None
    if type(persisted_auth) is not AuthContext or persisted_auth != auth:
        raise PermissionError("family review receipt rejected")
    payload = {
        "schema_version": "tuntun.family-review.v1",
        "candidate_version": request.candidate_version,
        "candidate_commit": request.candidate_commit,
        "reviewed_stage_sha256": request.reviewed_stage_sha256,
        "decision": request.decision,
        "approved_at": _utc_z(approved_at),
        "expires_at": _utc_z(request.expires_at),
        "auth_receipt_id": str(approval.receipt_id),
        "auth_binding": expected_binding.model_dump(mode="json"),
    }
    reconstruct_review_binding(payload, request.reviewed_stage_sha256, approval_service)
    signed = signer.sign(payload)
    if (
        type(signed) is not SignedEvidence
        or signed.protected.purpose != "family_review"
        or not approved_at <= signed.protected.signed_at <= approved_at + _SIGNING_WINDOW
        or signed.protected.signed_at >= request.expires_at
    ):
        raise PermissionError("family review signing time rejected")
    return signed


def _aware(value: object) -> bool:
    return (
        isinstance(value, datetime) and value.tzinfo is not None and value.utcoffset() is not None
    )


def _utc_z(value: datetime) -> str:
    if not _aware(value):
        raise ValueError("family review timestamp rejected")
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


class _SystemUtcClock:
    def now(self) -> datetime:
        return datetime.now(UTC)


def _load_signed(path: Path) -> SignedEvidence:
    try:
        return SignedEvidence.model_validate_json(
            read_stable_bytes(path, max_bytes=MAX_SIGNED_EVIDENCE_BYTES),
            strict=True,
        )
    except ValidationError as error:
        raise ValueError("family stage evidence file invalid") from error


def _cmd_approve(args: argparse.Namespace) -> int:
    from scripts.record_family_stage import _load_schema
    from scripts.release_ceremony_composition import load_release_ceremony_composition

    composition = load_release_ceremony_composition()
    try:
        now = datetime.now(UTC)
        service = composition.family_review_approval_service(
            current_candidate=(args.version, args.commit)
        )
        envelope = approve_family_review(
            _load_signed(args.stage),
            _load_schema(composition.evidence_schema_path("family_stage")),
            composition.signer_registry(),
            version=args.version,
            commit=args.commit,
            now=now,
            expires_at=composition.family_review_expires_at(now),
            decision=args.decision,
            binding_context=composition.family_review_binding_context(),
            approval_service=service,
            signer=composition.signer(
                args.signer_service,
                "family_review",
                _SystemUtcClock(),
            ),
        )
        write_new_private_file(
            args.output,
            canonical(envelope.model_dump(mode="json")),
            max_bytes=MAX_SIGNED_EVIDENCE_BYTES,
        )
        return 0
    finally:
        composition.close()


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Approve one Phase 1 family-stage transition")
    parser.add_argument("--stage", type=Path, required=True)
    parser.add_argument("--decision", choices=("proceed", "stop"), required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--signer-service", required=True)
    parser.add_argument("--output", type=Path, required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        return _cmd_approve(args)
    except (PermissionError, RuntimeError, TypeError, ValueError) as error:
        print(str(error), file=sys.stderr)
        return 2
    except OSError:
        print("family review ceremony file unavailable", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = [
    "FamilyReviewApprovalRequest",
    "FamilyReviewApprovalService",
    "FamilyReviewBindingContext",
    "FamilyReviewReceiptApproval",
    "PersistedFamilyReviewApprovalService",
    "approve_family_review",
    "build_family_review_binding",
]
