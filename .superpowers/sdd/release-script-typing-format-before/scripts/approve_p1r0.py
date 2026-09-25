"""Create the P1R0 owner decision from one fully verified evidence set."""

from __future__ import annotations

import argparse
import asyncio
import re
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import MappingProxyType
from typing import Any, Protocol, TypeGuard
from uuid import UUID

from tuntun_contracts.actions import ActionBinding
from tuntun_contracts.base import Commitment
from tuntun_contracts.policy import AssuranceLevel, AuthContext

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    sys.modules.setdefault("scripts.approve_p1r0", sys.modules[__name__])

import jsonschema  # type: ignore[import-untyped]

from scripts.evidence import (
    MAX_SIGNED_EVIDENCE_BYTES,
    EvidenceSigningService,
    SignedEvidence,
    SignerRegistry,
    canonical,
    parse_control_json,
    write_new_private_file,
)
from scripts.evidence_schema_paths import load_evidence_schema_paths
from scripts.release_action_approval import ReleaseActionExecution
from scripts.release_async import drain
from scripts.release_evidence_async import (
    AsyncEvidenceVerification,
    verify_evidence_set_async,
)
from scripts.release_evidence_gate import VerifiedEvidenceSet
from scripts.verify_p1r0 import (
    P1R0BindingContext,
    P1R0PasskeyReceiptVerifier,
    build_p1r0_binding,
    verify_p1r0,
)

_EVIDENCE_KEYS = frozenset(
    {
        "acceptance_report_sha256",
        "security_evidence_sha256",
        "soak_evidence_sha256",
        "family_trial_sha256",
    }
)
_DIGEST_CHARS = frozenset("0123456789abcdef")
_VERSION = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+-]{0,127}$")
_COMMIT = re.compile(r"^[0-9a-f]{40,64}$")
_CEREMONY_WINDOW = timedelta(minutes=5)


@dataclass(frozen=True, slots=True)
class P1R0ApprovalRequest:
    candidate_version: str
    candidate_commit: str
    evidence_hashes: Mapping[str, str]
    expires_at: datetime

    def __post_init__(self) -> None:
        if (
            type(self.candidate_version) is not str
            or _VERSION.fullmatch(self.candidate_version) is None
            or type(self.candidate_commit) is not str
            or _COMMIT.fullmatch(self.candidate_commit) is None
            or not _aware(self.expires_at)
            or not isinstance(self.evidence_hashes, Mapping)
            or set(self.evidence_hashes) != _EVIDENCE_KEYS
        ):
            raise ValueError("P1R0 approval request rejected")
        checked: dict[str, str] = {}
        for key in sorted(_EVIDENCE_KEYS):
            value = self.evidence_hashes[key]
            if (
                type(value) is not str
                or len(value) != 64
                or any(character not in _DIGEST_CHARS for character in value)
            ):
                raise ValueError("P1R0 approval request rejected")
            checked[key] = value
        object.__setattr__(self, "evidence_hashes", MappingProxyType(checked))


@dataclass(frozen=True, slots=True)
class P1R0ReceiptApproval:
    receipt_id: UUID
    binding: ActionBinding
    auth: AuthContext


class P1R0ApprovalService(P1R0PasskeyReceiptVerifier, Protocol):
    async def approve(
        self,
        request: P1R0ApprovalRequest,
        expected_binding: ActionBinding,
    ) -> P1R0ReceiptApproval: ...


class _P1R0ActionFlow(Protocol):
    async def execute_p1r0(
        self,
        request: P1R0ApprovalRequest,
        expected_binding: ActionBinding,
    ) -> object: ...


class _P1R0ReceiptVerifier(Protocol):
    def commitment(self, purpose: str, parameters: dict[str, Any]) -> Commitment: ...

    async def verify(
        self,
        receipt_id: UUID,
        expected_binding: ActionBinding,
        approved_at: datetime,
    ) -> object: ...


def _is_p1r0_flow(value: object) -> TypeGuard[_P1R0ActionFlow]:
    return callable(getattr(value, "execute_p1r0", None))


def _is_p1r0_receipt_verifier(value: object) -> TypeGuard[_P1R0ReceiptVerifier]:
    return callable(getattr(value, "commitment", None)) and callable(
        getattr(value, "verify", None)
    )


class PersistedP1R0ApprovalService:
    """Execute and reopen one persisted P1R0 owner action before signing."""

    def __init__(self, action_flow: object, receipt_verifier: object) -> None:
        if (
            not _is_p1r0_flow(action_flow)
            or not _is_p1r0_receipt_verifier(receipt_verifier)
        ):
            raise TypeError("production P1R0 approval dependencies required")
        self._action_flow = action_flow
        self._receipt_verifier = receipt_verifier
        self._used_receipts: set[UUID] = set()

    def commitment(self, purpose: str, parameters: dict[str, Any]) -> Commitment:
        return self._receipt_verifier.commitment(purpose, parameters)

    async def approve(
        self,
        request: P1R0ApprovalRequest,
        expected_binding: ActionBinding,
    ) -> P1R0ReceiptApproval:
        if type(request) is not P1R0ApprovalRequest or type(expected_binding) is not ActionBinding:
            raise TypeError("P1R0 approval request rejected")
        execution = await self._action_flow.execute_p1r0(request, expected_binding)
        if (
            type(execution) is not ReleaseActionExecution
            or execution.receipt_id in self._used_receipts
        ):
            raise PermissionError("P1R0 receipt rejected")
        auth = await self.verify(execution.receipt_id, expected_binding, execution.consumed_at)
        self._used_receipts.add(execution.receipt_id)
        return P1R0ReceiptApproval(execution.receipt_id, expected_binding, auth)

    async def verify(
        self,
        receipt_id: UUID,
        expected_binding: ActionBinding,
        approved_at: datetime,
    ) -> AuthContext:
        value = await self._receipt_verifier.verify(receipt_id, expected_binding, approved_at)
        if type(value) is not AuthContext:
            raise PermissionError("P1R0 receipt rejected")
        return value


async def approve_p1r0(
    paths: Mapping[str, Path],
    schemas: Mapping[str, Mapping[str, Any]],
    registry: SignerRegistry,
    *,
    version: str,
    commit: str,
    now: datetime,
    expires_at: datetime,
    verification_dependencies: AsyncEvidenceVerification,
    binding_context: P1R0BindingContext,
    approval_service: P1R0ApprovalService,
    signer: EvidenceSigningService,
) -> SignedEvidence:
    if signer.purpose != "p1r0_approval":
        raise ValueError("p1r0_approval signer required")
    if (
        not callable(getattr(approval_service, "commitment", None))
        or not callable(getattr(approval_service, "approve", None))
        or not callable(getattr(approval_service, "verify", None))
        or type(binding_context) is not P1R0BindingContext
        or not _aware(now)
        or not _aware(expires_at)
        or not now < expires_at <= now + _CEREMONY_WINDOW
    ):
        raise ValueError("P1R0 ceremony context rejected")
    try:
        p1r0_schema = schemas["p1r0_approval"]
    except (KeyError, TypeError) as error:
        raise ValueError("P1R0 approval schema required") from error
    verified = await verify_evidence_set_async(
        paths,
        schemas,
        registry,
        version,
        commit,
        now,
        verification_dependencies,
    )
    if (
        type(verified) is not VerifiedEvidenceSet
        or verified.version != version
        or verified.commit != commit
    ):
        raise PermissionError("P1R0 verified evidence set rejected")
    request = P1R0ApprovalRequest(
        candidate_version=verified.version,
        candidate_commit=verified.commit,
        evidence_hashes=verified.evidence_hashes,
        expires_at=expires_at.astimezone(UTC),
    )
    expected_binding = build_p1r0_binding(
        request.candidate_version,
        request.candidate_commit,
        request.evidence_hashes,
        binding_context,
        approval_service,
        expires_at=request.expires_at,
    )
    approval = await approval_service.approve(request, expected_binding)
    if type(approval) is not P1R0ReceiptApproval:
        raise PermissionError("P1R0 receipt rejected")
    auth = approval.auth
    if (
        type(approval.receipt_id) is not UUID
        or approval.receipt_id.int == 0
        or type(approval.binding) is not ActionBinding
        or approval.binding != expected_binding
        or type(auth) is not AuthContext
        or auth.grant_id is None
        or auth.subject_id != binding_context.owner_subject_id
        or auth.binding != expected_binding
        or auth.assurance is not AssuranceLevel.PASSKEY_VERIFIED
        or auth.assurance_source != "passkey"
        or not _aware(auth.consumed_at)
        or not now <= auth.consumed_at < request.expires_at
    ):
        raise PermissionError("P1R0 receipt rejected")
    try:
        persisted_auth = await approval_service.verify(
            approval.receipt_id,
            expected_binding,
            auth.consumed_at,
        )
    except (AttributeError, PermissionError, RuntimeError, TypeError, ValueError):
        raise PermissionError("P1R0 receipt rejected") from None
    if type(persisted_auth) is not AuthContext or persisted_auth != auth:
        raise PermissionError("P1R0 receipt rejected")
    payload: dict[str, Any] = {
        "schema_version": "tuntun.p1r0-approval.v1",
        "decision": "approve",
        "candidate_version": request.candidate_version,
        "candidate_commit": request.candidate_commit,
        **dict(request.evidence_hashes),
        "approved_at": _utc_z(auth.consumed_at),
        "expires_at": _utc_z(request.expires_at),
        "auth_receipt_id": str(approval.receipt_id),
        "auth_binding": expected_binding.model_dump(mode="json"),
    }
    signed = signer.sign(payload)
    if (
        type(signed) is not SignedEvidence
        or signed.protected.purpose != "p1r0_approval"
        or not auth.consumed_at <= signed.protected.signed_at <= auth.consumed_at + _CEREMONY_WINDOW
        or signed.protected.signed_at >= request.expires_at
    ):
        raise PermissionError("P1R0 signing time rejected")
    decision = await verify_p1r0(
        signed,
        p1r0_schema,
        registry,
        request.evidence_hashes,
        request.candidate_version,
        request.candidate_commit,
        signed.protected.signed_at,
        approval_service,
        binding_context,
    )
    if not decision.allowed:
        raise PermissionError("P1R0 signed decision rejected: " + ",".join(decision.failures))
    return signed


def _aware(value: object) -> bool:
    return (
        isinstance(value, datetime) and value.tzinfo is not None and value.utcoffset() is not None
    )


def _utc_z(value: datetime) -> str:
    if not _aware(value):
        raise ValueError("P1R0 timestamp rejected")
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


class _SystemUtcClock:
    def now(self) -> datetime:
        return datetime.now(UTC)


def _load_schemas(paths: Mapping[str, Path]) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    for role, path in paths.items():
        value = parse_control_json(path, max_bytes=512 * 1024, require_canonical=False)
        if type(value) is not dict:
            raise ValueError("release evidence schema rejected")
        jsonschema.Draft202012Validator.check_schema(value)
        result[role] = value
    return result


async def _run_p1r0_approval(args: argparse.Namespace) -> SignedEvidence:
    from scripts.release_ceremony_composition import load_release_ceremony_composition

    if args.decision != "approve":
        raise ValueError("P1R0 decision rejected")
    composition = load_release_ceremony_composition()
    try:
        now = datetime.now(UTC)
        schema_paths = load_evidence_schema_paths(
            args.evidence_schema_paths,
            args.evidence_schema_paths_schema,
        )
        composition.require_release_schema_paths(schema_paths)
        composition.require_signer_registry_paths(
            args.signer_registry,
            args.signer_registry_schema,
        )
        schemas = _load_schemas(schema_paths)
        registry = composition.signer_registry()
        dependencies = composition.async_release_verification_dependencies(
            current_candidate=(args.version, args.commit),
            now=now,
        )
        service = composition.p1r0_approval_service(current_candidate=(args.version, args.commit))
        envelope = await approve_p1r0(
            {
                "security": args.security,
                "acceptance": args.acceptance,
                "soak_bundle": args.soak_bundle,
                "family_trial": args.trial,
            },
            schemas,
            registry,
            version=args.version,
            commit=args.commit,
            now=now,
            expires_at=composition.p1r0_expires_at(now),
            verification_dependencies=dependencies,
            binding_context=composition.p1r0_binding_context(),
            approval_service=service,
            signer=composition.signer(
                args.signer_service,
                "p1r0_approval",
                _SystemUtcClock(),
            ),
        )
    except BaseException as primary:
        try:
            await drain(composition.aclose())
        except BaseException as cleanup:
            raise primary from cleanup
        raise
    await drain(composition.aclose())
    return envelope


def _cmd_approve(args: argparse.Namespace) -> int:
    envelope = asyncio.run(_run_p1r0_approval(args))
    write_new_private_file(
        args.output,
        canonical(envelope.model_dump(mode="json")),
        max_bytes=MAX_SIGNED_EVIDENCE_BYTES,
    )
    return 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Approve one exact Phase 1 P1R0 candidate")
    parser.add_argument("--version", required=True)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--security", type=Path, required=True)
    parser.add_argument("--acceptance", type=Path, required=True)
    parser.add_argument("--soak-bundle", type=Path, required=True)
    parser.add_argument("--trial", type=Path, required=True)
    parser.add_argument("--evidence-schema-paths", type=Path, required=True)
    parser.add_argument("--evidence-schema-paths-schema", type=Path, required=True)
    parser.add_argument("--signer-registry", type=Path, required=True)
    parser.add_argument("--signer-registry-schema", type=Path, required=True)
    parser.add_argument("--signer-service", required=True)
    parser.add_argument("--decision", choices=("approve",), required=True)
    parser.add_argument("--output", type=Path, required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        return _cmd_approve(args)
    except (
        PermissionError,
        RuntimeError,
        TypeError,
        ValueError,
        jsonschema.ValidationError,
    ) as error:
        print(str(error), file=sys.stderr)
        return 2
    except OSError:
        print("P1R0 ceremony file unavailable", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = [
    "P1R0ApprovalRequest",
    "P1R0ApprovalService",
    "P1R0ReceiptApproval",
    "PersistedP1R0ApprovalService",
    "approve_p1r0",
]
