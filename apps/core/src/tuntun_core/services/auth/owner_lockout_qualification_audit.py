"""Pure canonical audit mapping for first actual ordinary DPoP qualification."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from uuid import UUID

from tuntun_contracts.audit import AuditDraft
from tuntun_contracts.base import Commitment, canonical_mapping_bytes
from tuntun_core.services.auth.owner_lockout_records import (
    OwnerLockoutLoginEvidenceV1,
    OwnerLockoutRun,
)
from tuntun_core.services.storage_time import utc_storage

QUALIFICATION_AUDIT_PURPOSE = "auth.owner-lockout.qualification-audit.v1"


def qualification_audit_payload(
    run: OwnerLockoutRun,
    login: OwnerLockoutLoginEvidenceV1,
    *,
    login_proof_jti_sha256: bytes,
    verified_at: datetime,
) -> bytes:
    if type(run) is not OwnerLockoutRun or type(login) is not OwnerLockoutLoginEvidenceV1:
        raise TypeError("owner_lockout_exact_qualification_audit_records_required")
    if type(login_proof_jti_sha256) is not bytes or len(login_proof_jti_sha256) != 32:
        raise TypeError("owner_lockout_qualification_audit_jti_invalid")
    proof_time = utc_storage(verified_at)
    replacement = run.replacement
    if (
        run.state not in {"replacement_committed", "replacement_login_verified"}
        or replacement is None
        or run.factors is None
    ):
        raise PermissionError("owner_lockout_qualification_audit_state_mismatch")
    if (
        login.run_id != str(run.run_id)
        or login.replacement_credential_id != replacement.replacement_credential_id
        or login.replacement_credential_id_sha256 != replacement.replacement_credential_id_sha256
        or login.replacement_credential_version != replacement.replacement_credential_version
        or login.recovery_generation != replacement.recovery_generation_after
        or login.authenticated_at < replacement.committed_at
        or proof_time < max(run.updated_at, login.authenticated_at)
        or (run.state == "replacement_login_verified" and proof_time != run.updated_at)
    ):
        raise PermissionError("owner_lockout_qualification_audit_link_mismatch")
    return canonical_mapping_bytes(
        {
            "schema_version": "tuntun.owner-lockout.qualification-audit.v1",
            "run_id": str(run.run_id),
            "login_admin_session_id": login.admin_session_id,
            "login_challenge_id": login.login_challenge_id,
            "login_proof_key_sha256": login.session_proof_key_sha256,
            "login_proof_jti_sha256": login_proof_jti_sha256.hex(),
            "recovery_generation": login.recovery_generation,
            "replacement_evidence_commitment": login.run_replacement_evidence_commitment,
            "login_proof_verified_at": proof_time,
        }
    )


def qualification_audit_draft(
    run: OwnerLockoutRun,
    login: OwnerLockoutLoginEvidenceV1,
    *,
    login_proof_jti_sha256: bytes,
    verified_at: datetime,
    event_id: UUID,
    commit_payload: Callable[[str, bytes], Commitment],
) -> AuditDraft:
    if type(event_id) is not UUID or event_id.int == 0:
        raise TypeError("owner_lockout_exact_qualification_audit_id_required")
    if not callable(commit_payload):
        raise TypeError("owner_lockout_audit_commitments_required")
    body = qualification_audit_payload(
        run,
        login,
        login_proof_jti_sha256=login_proof_jti_sha256,
        verified_at=verified_at,
    )
    return AuditDraft(
        event_id=event_id,
        occurred_at=verified_at,
        actor_pseudonym=f"subject:{run.scope.owner_subject_id}",
        action_code="auth.owner_lockout.replacement_login_verified",
        outcome="allow",
        reason_code="owner_lockout_recovery",
        correlation_id=run.run_id,
        payload_commitment=commit_payload(QUALIFICATION_AUDIT_PURPOSE, body),
    )
