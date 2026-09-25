from __future__ import annotations

import hmac
from dataclasses import dataclass
from datetime import UTC, datetime
from types import TracebackType
from typing import Protocol, Self
from uuid import UUID, uuid5

from tuntun_contracts.audit import AuditDraft, AuditReceipt
from tuntun_contracts.base import (
    JCS_MAX_SAFE_INTEGER,
    ContractParseError,
    canonical_bytes,
    canonical_mapping_bytes,
    parse_contract_json,
)
from tuntun_contracts.commitments import commit_private
from tuntun_core.services.privacy.post_response_jobs import (
    PrivacyPostResponseEffectReceipt,
    PrivacyPostResponseJobClaim,
    PrivacyPostResponseJobRow,
    privacy_effect_idempotency_key,
)
from tuntun_core.services.storage_time import utc_storage
from tuntun_core.services.transactions.protocols import (
    AsyncUnitOfWorkProtocol,
    UnitOfWorkProtocol,
)

_AUDIT_EFFECT_MARKER_MAX_BYTES = 8_192
_AUDIT_PAYLOAD_PURPOSE_V2 = "privacy.audit.payload.v2"
_LEGACY_AUDIT_PAYLOAD_PURPOSE_V1 = "privacy.audit.payload.v1"


class AsyncUnitOfWorkContext(AsyncUnitOfWorkProtocol, Protocol):
    async def __aenter__(self) -> Self: ...

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> bool: ...


class AsyncUnitOfWorkFactory(Protocol):
    def __call__(self) -> AsyncUnitOfWorkContext: ...


class Clock(Protocol):
    def now(self) -> datetime: ...


class AsyncAuditAppender(Protocol):
    async def append(
        self,
        uow: AsyncUnitOfWorkProtocol,
        draft: AuditDraft,
    ) -> AuditReceipt: ...


@dataclass(frozen=True, slots=True)
class _AuditMarkerBinding:
    receipt: AuditReceipt
    canonical_body_json: str


class PrivacyAuditReceiptAdapter:
    def __init__(
        self,
        uow_factory: AsyncUnitOfWorkFactory,
        audit: AsyncAuditAppender,
        *,
        clock: Clock,
        audit_commitment_root: bytes,
        audit_commitment_key_id: str,
    ) -> None:
        commit_private(
            audit_commitment_root,
            audit_commitment_key_id,
            _AUDIT_PAYLOAD_PURPOSE_V2,
            b"{}",
        )
        self._uow_factory = uow_factory
        self._audit = audit
        self._clock = clock
        self._audit_commitment_root = audit_commitment_root
        self._audit_commitment_key_id = audit_commitment_key_id

    async def append_privacy_audit(
        self,
        claim: PrivacyPostResponseJobClaim,
    ) -> PrivacyPostResponseEffectReceipt:
        if type(claim) is not PrivacyPostResponseJobClaim:
            raise TypeError("privacy post-response job claim must be exact")
        return await self.append_privacy_once(
            claim.job,
            idempotency_key=privacy_effect_idempotency_key(claim.job.job_id, "audit"),
        )

    async def append_privacy_once(
        self,
        job: PrivacyPostResponseJobRow,
        *,
        idempotency_key: str,
    ) -> PrivacyPostResponseEffectReceipt:
        if type(job) is not PrivacyPostResponseJobRow:
            raise TypeError("privacy post-response job row must be exact")
        expected_key = privacy_effect_idempotency_key(job.job_id, "audit")
        if type(idempotency_key) is not str or idempotency_key != expected_key:
            raise ValueError("privacy_audit_idempotency_key")
        marker_key = _marker_key(job.job_id)
        async with self._uow_factory() as uow:
            existing = await uow.run_sync(
                lambda transaction: _load_bound_audit_marker(transaction, marker_key)
            )
            if existing is not None:
                self._require_audit_body_matches_job(
                    job,
                    existing.receipt,
                    existing.canonical_body_json,
                )
                await uow.rollback()
                return _effect_receipt(job, existing.receipt.receipt_id)
            draft = self._audit_draft(job, occurred_at=_trusted_now(self._clock))
            receipt = await self._audit.append(uow, draft)
            if type(receipt) is not AuditReceipt:
                raise RuntimeError("privacy_audit_receipt_contract")
            await uow.run_sync(
                lambda transaction: _insert_bound_audit_marker(
                    transaction,
                    marker_key,
                    receipt,
                    canonical_bytes(draft).decode("utf-8"),
                    _trusted_now(self._clock),
                )
            )
            await uow.commit()
            return _effect_receipt(job, receipt.receipt_id)
        raise AssertionError("unreachable privacy audit receipt path")

    def _audit_draft(
        self,
        job: PrivacyPostResponseJobRow,
        *,
        occurred_at: datetime,
    ) -> AuditDraft:
        payload = {
            "schema_version": "tuntun.privacy-audit-payload.v2",
            "job_id": job.job_id,
            "activation_receipt_id": job.activation_receipt_id,
            "authority_generation": _authority_generation_text(job.authority_generation),
            "source": job.activation.source,
            "turn_id": job.activation.turn_id,
            "receipt_state": job.receipt_state,
            "local_authority_closed": job.local_authority_closed,
            "edge_acknowledged": job.edge_acknowledged,
            "missing_ack_codes": job.missing_ack_codes,
            "recovery_state": job.recovery_state,
            "created_at": job.created_at,
        }
        return AuditDraft(
            event_id=_event_id(job),
            occurred_at=occurred_at,
            actor_pseudonym="privacy-shield",
            action_code="privacy.post_response.request_recorded",
            outcome=job.receipt_state,
            reason_code=f"privacy_post_response:{job.recovery_state}",
            correlation_id=job.job_id,
            payload_commitment=commit_private(
                self._audit_commitment_root,
                self._audit_commitment_key_id,
                _AUDIT_PAYLOAD_PURPOSE_V2,
                canonical_mapping_bytes(payload),
            ),
        )

    def _legacy_v1_audit_draft(
        self,
        job: PrivacyPostResponseJobRow,
        *,
        occurred_at: datetime,
        transport_reconciled: bool,
        transport_receipt_id: UUID | None,
        budget_reconciled: bool,
        budget_receipt_id: UUID | None,
    ) -> AuditDraft:
        payload = {
            "schema_version": "tuntun.privacy-audit-payload.v1",
            "job_id": job.job_id,
            "activation_receipt_id": job.activation_receipt_id,
            "authority_generation": job.authority_generation,
            "source": job.activation.source,
            "turn_id": job.activation.turn_id,
            "receipt_state": job.receipt_state,
            "local_authority_closed": job.local_authority_closed,
            "edge_acknowledged": job.edge_acknowledged,
            "missing_ack_codes": job.missing_ack_codes,
            "transport_reconciled": transport_reconciled,
            "transport_receipt_id": transport_receipt_id,
            "budget_reconciled": budget_reconciled,
            "budget_receipt_id": budget_receipt_id,
            "recovery_state": job.recovery_state,
        }
        return AuditDraft(
            event_id=_event_id(job),
            occurred_at=occurred_at,
            actor_pseudonym="privacy-shield",
            action_code="privacy.post_response.reconciled",
            outcome=job.receipt_state,
            reason_code=f"privacy_post_response:{job.recovery_state}",
            correlation_id=job.job_id,
            payload_commitment=commit_private(
                self._audit_commitment_root,
                self._audit_commitment_key_id,
                _LEGACY_AUDIT_PAYLOAD_PURPOSE_V1,
                canonical_mapping_bytes(payload),
            ),
        )

    def _require_audit_body_matches_job(
        self,
        job: PrivacyPostResponseJobRow,
        receipt: AuditReceipt,
        canonical_body_json: str,
    ) -> None:
        expected_v2 = self._audit_draft(job, occurred_at=receipt.occurred_at)
        if hmac.compare_digest(
            canonical_body_json,
            canonical_bytes(expected_v2).decode("utf-8"),
        ):
            return
        if _legacy_generation_is_representable(job.authority_generation):
            for transport_pair in _legacy_effect_pairs(
                job.transport_reconciled,
                job.transport_receipt_id,
            ):
                for budget_pair in _legacy_effect_pairs(
                    job.budget_reconciled,
                    job.budget_receipt_id,
                ):
                    expected_v1 = self._legacy_v1_audit_draft(
                        job,
                        occurred_at=receipt.occurred_at,
                        transport_reconciled=transport_pair[0],
                        transport_receipt_id=transport_pair[1],
                        budget_reconciled=budget_pair[0],
                        budget_receipt_id=budget_pair[1],
                    )
                    if hmac.compare_digest(
                        canonical_body_json,
                        canonical_bytes(expected_v1).decode("utf-8"),
                    ):
                        return
        raise PermissionError("privacy_audit_receipt_binding")


def _effect_receipt(
    job: PrivacyPostResponseJobRow,
    downstream_receipt_id: UUID,
) -> PrivacyPostResponseEffectReceipt:
    return PrivacyPostResponseEffectReceipt.for_job(
        job.job_id,
        "audit",
        authority_generation=job.authority_generation,
        downstream_receipt_id=downstream_receipt_id,
    )


def _authority_generation_text(value: object) -> str:
    if type(value) is not int or value < 1:
        raise ValueError("privacy authority generation must be positive")
    return str(value)


def _legacy_generation_is_representable(value: object) -> bool:
    return type(value) is int and 1 <= value <= JCS_MAX_SAFE_INTEGER


def _legacy_effect_pairs(
    reconciled: object,
    receipt_id: object,
) -> tuple[tuple[bool, UUID | None], ...]:
    if type(reconciled) is not bool:
        raise PermissionError("privacy_audit_receipt_binding")
    if reconciled:
        if type(receipt_id) is not UUID:
            raise PermissionError("privacy_audit_receipt_binding")
        return ((False, None), (True, receipt_id))
    if receipt_id is not None:
        raise PermissionError("privacy_audit_receipt_binding")
    return ((False, None),)


def _event_id(job: PrivacyPostResponseJobRow) -> UUID:
    return uuid5(
        job.job_id,
        f"privacy-audit:{job.authority_generation}:{job.activation_receipt_id}",
    )


def _load_bound_audit_marker(
    transaction: UnitOfWorkProtocol,
    key: str,
) -> _AuditMarkerBinding | None:
    raw = _select_text_setting(transaction, key)
    if raw is None:
        return None
    receipt = _parse_audit_marker(raw)
    canonical_body_json = _require_matching_audit_receipt(transaction, receipt)
    return _AuditMarkerBinding(receipt=receipt, canonical_body_json=canonical_body_json)


def _insert_bound_audit_marker(
    transaction: UnitOfWorkProtocol,
    key: str,
    receipt: AuditReceipt,
    expected_body_json: str,
    now: datetime,
) -> None:
    if type(receipt) is not AuditReceipt:
        raise RuntimeError("privacy_audit_receipt_contract")
    canonical_body_json = _require_matching_audit_receipt(transaction, receipt)
    if not hmac.compare_digest(canonical_body_json, expected_body_json):
        raise PermissionError("privacy_audit_receipt_binding")
    result = transaction.exec_driver_sql(
        "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
        (key, canonical_bytes(receipt).decode("utf-8"), utc_storage(now)),
    )
    if result.rowcount != 1:
        raise PermissionError("privacy_audit_receipt_binding")


def _parse_audit_marker(raw: object) -> AuditReceipt:
    if type(raw) is not str:
        raise PermissionError("privacy_audit_receipt_binding")
    try:
        return parse_contract_json(
            AuditReceipt,
            raw.encode("utf-8"),
            max_bytes=_AUDIT_EFFECT_MARKER_MAX_BYTES,
            require_canonical=True,
        )
    except (ContractParseError, UnicodeError, ValueError):
        raise PermissionError("privacy_audit_receipt_binding") from None


def _require_matching_audit_receipt(
    transaction: UnitOfWorkProtocol,
    receipt: AuditReceipt,
) -> str:
    row = transaction.exec_driver_sql(
        "SELECT ordinal,public_hash_hex,hmac_key_id,hmac_b64,occurred_at,canonical_body_json "
        "FROM audit_receipts WHERE id=?",
        (str(receipt.receipt_id),),
    ).fetchone()
    if row is None:
        raise PermissionError("privacy_audit_receipt_binding")
    canonical_body_json = row[5]
    if type(canonical_body_json) is not str:
        raise PermissionError("privacy_audit_receipt_binding")
    if (
        row[0] != receipt.ordinal
        or row[1] != receipt.public_hash_hex
        or row[2] != receipt.hmac_key_id
        or row[3] != receipt.hmac_b64
        or row[4] != utc_storage(receipt.occurred_at.astimezone(UTC))
    ):
        raise PermissionError("privacy_audit_receipt_binding")
    return canonical_body_json


def _select_text_setting(transaction: UnitOfWorkProtocol, key: str) -> str | None:
    row = transaction.exec_driver_sql(
        "SELECT value_json FROM runtime_settings WHERE key=?",
        (key,),
    ).fetchone()
    if row is None:
        return None
    value = row[0]
    if type(value) is not str:
        raise PermissionError("privacy_audit_receipt_binding")
    return value


def _marker_key(job_id: UUID) -> str:
    return f"privacy.audit_effect.{job_id}"


def _trusted_now(clock: Clock) -> datetime:
    value = clock.now()
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() is None:
        raise RuntimeError("privacy audit clock must return an aware datetime")
    return value.astimezone(UTC)
