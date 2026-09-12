from __future__ import annotations

import base64
import hmac
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
import rfc8785
from pydantic import ValidationError
from tuntun_contracts.actions import ActionBinding, ActionReceipt
from tuntun_contracts.base import Commitment, canonical_bytes, parse_contract_json
from tuntun_contracts.budget import LlmUsageUnits
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.qwen import QwenEndpointAuthorityV1, QwenWorkspaceProbeReceiptV1
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.services.budget.catalog import FxRecord, PriceCatalog, PriceRecord
from tuntun_core.services.budget.pricing import Pricing
from tuntun_core.services.providers.defaults import load_provider_defaults
from tuntun_core.services.providers.qwen_activation import (
    QwenActivationMaterialVerifier,
    QwenEvaluationReportReceiptV1,
    QwenOwnerPasskeyActivationReceiptV1,
    SqlQwenActivationStore,
    SqlQwenEvaluationReportStore,
    SqlQwenOwnerPasskeyActivationReceiptStore,
    SqlQwenWorkspaceProbeStore,
)
from tuntun_core.services.providers.route_authorization import QwenRouteActivationBindingV1
from tuntun_core.services.storage_time import utc_storage

from evals.scorers.provider_comparison import QwenEvaluationReportV1

pytest_plugins = ("tests.fixtures.provider_routes",)

_ROOT = b"q" * 32
_KEY_ID = "qwen-activation-v1"
_ACTION_PARAMETERS_ROOT = b"a" * 32
_ACTION_PARAMETERS_KEY_ID = "action-parameters-test-v1"
_NOW = datetime(2026, 9, 5, 4, 0, tzinfo=UTC)
_PRICE_SOURCE = "https://www.alibabacloud.com/help/en/model-studio/model-pricing"
_COMPAT_SOURCE = (
    "https://www.alibabacloud.com/help/en/model-studio/compatibility-of-openai-with-dashscope"
)
_TERMS_SOURCE = (
    "https://www.alibabacloud.com/help/en/model-studio/faq-about-alibaba-cloud-model-studio"
)
_SOURCE_DIGEST = "9e74a6f75da4c0aa74fecf5cbe587c0426bf673c99bed58e264f95bd0f44c3d7"
_TERMS_DIGEST = "c4580cfe48e8b37a1c0d05ad135fb281a53862429b1a3bb00e3030d332c1e5b7"


class Clock:
    def now(self) -> datetime:
        return _NOW


class _ActionBoundOwnerPasskeyActivationStore:
    def __init__(
        self,
        receipt: QwenOwnerPasskeyActivationReceiptV1 | None = None,
        *,
        action_receipt_error: str | None = None,
    ) -> None:
        self._receipt = receipt
        self._action_receipt_error = action_receipt_error
        self.action_receipt_checks: list[
            tuple[
                QwenOwnerPasskeyActivationReceiptV1,
                QwenEndpointAuthorityV1,
                datetime,
            ]
        ] = []

    def require_current_exact(
        self,
        authority: QwenEndpointAuthorityV1,
        now: datetime,
    ) -> QwenOwnerPasskeyActivationReceiptV1:
        del now
        return self._receipt or _owner_passkey_receipt(authority)

    def require_authenticated_action_receipt(
        self,
        receipt: QwenOwnerPasskeyActivationReceiptV1,
        authority: QwenEndpointAuthorityV1,
        now: datetime,
    ) -> None:
        self.action_receipt_checks.append((receipt, authority, now))
        if self._action_receipt_error is not None:
            raise PermissionError(self._action_receipt_error)


def _commit(purpose: str, value: object) -> Commitment:
    return commit_private(_ROOT, _KEY_ID, purpose, rfc8785.dumps(value))


def _provider_configure_parameters(
    *,
    review_record_id: str,
    expected_provider_version: int,
) -> dict[str, object]:
    return {
        "enabled": True,
        "expected_provider_version": expected_provider_version,
        "provider": "qwen",
        "review_record_id": review_record_id,
    }


def _action_parameters_commitment(
    *,
    review_record_id: str,
    expected_provider_version: int,
) -> Commitment:
    return commit_private(
        _ACTION_PARAMETERS_ROOT,
        _ACTION_PARAMETERS_KEY_ID,
        "action.parameters",
        rfc8785.dumps(
            _provider_configure_parameters(
                review_record_id=review_record_id,
                expected_provider_version=expected_provider_version,
            )
        ),
    )


def _commitment_digest(commitment: Commitment) -> bytes:
    return base64.b64decode(commitment.value_b64, validate=True)


def _binding_hmac(binding: ActionBinding) -> bytes:
    return hmac.new(
        _ACTION_PARAMETERS_ROOT,
        b"auth.binding\0" + canonical_bytes(binding),
        "sha256",
    ).digest()


def _seed_owner_action_scope(
    transaction: object,
    *,
    household_id: object,
    subject_id: object,
    session_id: object,
    profile_class: str = "owner",
    authority_generation: int = 7,
) -> None:
    device_id = uuid4()
    connection = transaction.exec_driver_sql
    connection(
        "INSERT INTO households (id,display_label_ciphertext,timezone,created_at) VALUES (?,?,?,?)",
        (str(household_id), b"encrypted-household", "Asia/Singapore", utc_storage(_NOW)),
    )
    connection(
        "INSERT INTO devices "
        "(id,household_id,kind,certificate_fingerprint,signing_public_key,"
        "signing_key_id,last_sequence,paired_at,revoked_at) "
        "VALUES (?,?,?,?,?,?,0,?,NULL)",
        (
            str(device_id),
            str(household_id),
            "reachy-mini",
            f"fixture-{device_id}",
            b"p" * 32,
            "reachy-signing-test-v1",
            utc_storage(_NOW),
        ),
    )
    connection(
        "INSERT INTO subjects "
        "(id,household_id,guardian_id,guardian_generation,profile_class,"
        "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
        "active,authority_generation,version,next_reenrollment_reminder_at,"
        "created_at,updated_at,revoked_at) "
        "VALUES (?,?,NULL,0,?,?,NULL,?,1,?,1,NULL,?,?,NULL)",
        (
            str(subject_id),
            str(household_id),
            profile_class,
            b"encrypted-profile-label-fixture-v1",
            b"[]",
            authority_generation,
            utc_storage(_NOW),
            utc_storage(_NOW),
        ),
    )
    connection(
        "INSERT INTO sessions "
        "(id,household_id,device_id,state,speaker_subject_id,opened_at,"
        "last_activity_at,closed_at) VALUES (?,?,?,?,?,?,?,NULL)",
        (
            str(session_id),
            str(household_id),
            str(device_id),
            "active",
            str(subject_id),
            utc_storage(_NOW),
            utc_storage(_NOW),
        ),
    )


def _insert_qwen_provider_configure_action_receipt(
    transaction: object,
    receipt: QwenOwnerPasskeyActivationReceiptV1,
    *,
    profile_class: str = "owner",
    grant_consumed_at: datetime | None = _NOW - timedelta(minutes=3),
    grant_expires_at: datetime = _NOW + timedelta(minutes=2),
    parameter_commitment: Commitment | None = None,
    binding: ActionBinding | None = None,
) -> None:
    proposal_id = uuid4()
    turn_id = uuid4()
    idempotency_key = uuid4()
    parameter_commitment = parameter_commitment or receipt.action_parameters_commitment
    binding = binding or ActionBinding(
        household_id=receipt.household_id,
        proposal_id=proposal_id,
        turn_id=turn_id,
        idempotency_key=idempotency_key,
        action_name="provider.configure",
        resource_type="provider",
        resource_id=None,
        parameter_commitment=parameter_commitment,
        policy_version="phase1-v1",
        session_id=receipt.session_id,
        subject_id=receipt.owner_subject_id,
    )
    _seed_owner_action_scope(
        transaction,
        household_id=receipt.household_id,
        subject_id=receipt.owner_subject_id,
        session_id=receipt.session_id,
        profile_class=profile_class,
    )
    binding_bytes = canonical_bytes(binding)
    binding_hmac = _binding_hmac(binding)
    challenge_id = uuid4()
    grant_id = uuid4()
    action_receipt = ActionReceipt(
        receipt_id=receipt.action_receipt_id,
        proposal_id=proposal_id,
        household_id=receipt.household_id,
        action_name="provider.configure",
        resource_scope="provider:singleton",
        resource_id=None,
        idempotency_key=idempotency_key,
        outcome="executed",
        reason_code="provider.configure.executed",
        occurred_at=_NOW - timedelta(minutes=2),
    )
    sealed_receipt = commit_private(
        _ROOT,
        _KEY_ID,
        "action.receipt.v1",
        canonical_bytes(action_receipt),
    )
    connection = transaction.exec_driver_sql
    connection(
        "INSERT INTO authentication_challenges "
        "(id,household_id,subject_id,credential_id,binding_json,binding_hmac_key_id,"
        "binding_hmac,requested_assurance,factor,state,issued_at,expires_at,verified_at) "
        "VALUES (?,?,?,NULL,?,?,?,?,?,?,?,?,?)",
        (
            str(challenge_id),
            str(receipt.household_id),
            str(receipt.owner_subject_id),
            binding_bytes,
            _ACTION_PARAMETERS_KEY_ID,
            binding_hmac,
            "passkey_verified",
            "passkey",
            "verified",
            utc_storage(_NOW - timedelta(minutes=4)),
            utc_storage(grant_expires_at),
            utc_storage(_NOW - timedelta(minutes=3, seconds=30)),
        ),
    )
    connection(
        "INSERT INTO authentication_grants "
        "(id,challenge_id,household_id,subject_id,binding_json,binding_hmac_key_id,"
        "binding_hmac,assurance,assurance_source,subject_authority_generation,"
        "issued_at,expires_at,consumed_at) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            str(grant_id),
            str(challenge_id),
            str(receipt.household_id),
            str(receipt.owner_subject_id),
            binding_bytes,
            _ACTION_PARAMETERS_KEY_ID,
            binding_hmac,
            "passkey_verified",
            "passkey",
            7,
            utc_storage(_NOW - timedelta(minutes=4)),
            utc_storage(grant_expires_at),
            None if grant_consumed_at is None else utc_storage(grant_consumed_at),
        ),
    )
    connection(
        "INSERT INTO action_proposals "
        "(id,household_id,subject_id,subject_authority_generation,session_id,turn_id,"
        "origin,schema_version,action_name,resource_type,resource_id,resource_scope,"
        "draft_ciphertext,draft_nonce,wrapped_dek,root_key_id,"
        "parameter_commitment_key_id,parameter_commitment_hmac,"
        "draft_commitment_key_id,draft_commitment_hmac,provenance_receipt_id,"
        "provenance_commitment_key_id,provenance_commitment_hmac,uncertainty_micros,"
        "idempotency_key,policy_version,required_assurance,status,execution_receipt_id,"
        "created_at,expires_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,"
        "?,?,?,?,?,?,?)",
        (
            str(proposal_id),
            str(receipt.household_id),
            str(receipt.owner_subject_id),
            7,
            str(receipt.session_id),
            str(turn_id),
            "admin",
            "1.0",
            "provider.configure",
            "provider",
            None,
            "provider:singleton",
            b"encrypted-provider-configure-draft",
            b"n" * 24,
            b"w" * 48,
            "action-parameters-test-v1",
            parameter_commitment.key_id,
            _commitment_digest(parameter_commitment),
            "draft-commitment-test-v1",
            b"d" * 32,
            str(uuid4()),
            "provenance-test-v1",
            b"v" * 32,
            0,
            str(idempotency_key),
            "phase1-v1",
            "passkey_verified",
            "executed",
            str(receipt.action_receipt_id),
            utc_storage(_NOW - timedelta(minutes=5)),
            utc_storage(_NOW + timedelta(minutes=5)),
        ),
    )
    connection(
        "INSERT INTO action_receipts "
        "(id,proposal_id,household_id,action_name,resource_scope,resource_id,"
        "idempotency_key,outcome,reason_code,receipt_hmac_key_id,receipt_hmac,occurred_at) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            str(action_receipt.receipt_id),
            str(action_receipt.proposal_id),
            str(action_receipt.household_id),
            action_receipt.action_name,
            action_receipt.resource_scope,
            None,
            str(action_receipt.idempotency_key),
            action_receipt.outcome,
            action_receipt.reason_code,
            sealed_receipt.key_id,
            _commitment_digest(sealed_receipt),
            utc_storage(action_receipt.occurred_at),
        ),
    )
    connection(
        "INSERT INTO action_execution_claims "
        "(id,proposal_id,grant_id,provider_name,state,receipt_id,claim_hmac_key_id,"
        "claim_hmac,created_at,sent_at,finished_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (
            str(uuid4()),
            str(proposal_id),
            str(grant_id),
            "phase1_external_services",
            "succeeded",
            str(receipt.action_receipt_id),
            _KEY_ID,
            b"c" * 32,
            utc_storage(_NOW - timedelta(minutes=3)),
            utc_storage(_NOW - timedelta(minutes=2, seconds=30)),
            utc_storage(_NOW - timedelta(minutes=2)),
        ),
    )


def _evaluation_report_commitment() -> Commitment:
    return _evaluation_report().report_commitment


def _evaluation_report(**changes: object) -> QwenEvaluationReportV1:
    body = {
        "schema_version": "tuntun.qwen-evaluation-report.v1",
        "manifest_commitment": _commit(
            "qwen.evaluation-manifest.v1",
            {"case_count": 240, "corpus_sha256": "a" * 64},
        ).model_dump(mode="json"),
        "corpus_sha256": "a" * 64,
        "candidate_snapshot": "qwen3.7-plus-2026-05-26",
        "prompt_sha256": "f" * 64,
        "policy_sha256": "c" * 64,
        "scorer_sha256": "d" * 64,
        "case_count": 240,
        "language_pass_count": 240,
        "critical_failures": 0,
        "schema_pass_count": 240,
        "relevance_delta_sum_micros": 0,
        "correctness_delta_sum_micros": 0,
        "personality_delta_sum_micros": 0,
        "p95_ratio_ppm": 1_000_000,
        "cost_ratio_ppm": 200_000,
        "accepted": True,
        "evaluated_at": (_NOW - timedelta(hours=1)).isoformat().replace("+00:00", "Z"),
        "expires_at": (_NOW + timedelta(days=1)).isoformat().replace("+00:00", "Z"),
    }
    body.update(changes)
    body["report_commitment"] = _commit("qwen.evaluation-report.v1", body).model_dump(mode="json")
    return QwenEvaluationReportV1.model_validate_json(rfc8785.dumps(body), strict=True)


def _parse_probe(**changes: object) -> QwenWorkspaceProbeReceiptV1:
    return QwenWorkspaceProbeReceiptV1.model_validate_json(
        rfc8785.dumps(_probe_dict(**changes)),
        strict=True,
    )


def _parse_authority(**changes: object) -> QwenEndpointAuthorityV1:
    return QwenEndpointAuthorityV1.model_validate_json(
        rfc8785.dumps(_authority_dict(**changes)),
        strict=True,
    )


def _probe_dict(**changes: object) -> dict[str, object]:
    body = {
        "schema_version": "tuntun.qwen-workspace-probe-receipt.v1",
        "receipt_id": str(uuid4()),
        "generation": 1,
        "workspace_id": "llm-owner",
        "base_url": "https://llm-owner.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1",
        "region": "ap-southeast-1",
        "model": "qwen3.7-plus",
        "resolved_model_snapshot": "qwen3.7-plus-2026-05-26",
        "probe_kind": "authenticated_content_free_models_check",
        "probed_at": (_NOW - timedelta(hours=1)).isoformat().replace("+00:00", "Z"),
        "expires_at": (_NOW + timedelta(days=6)).isoformat().replace("+00:00", "Z"),
    }
    body.update(changes)
    body["receipt_commitment"] = _commit("qwen.workspace-probe.v1", body).model_dump(mode="json")
    return body


def _authority_dict(**changes: object) -> dict[str, object]:
    probe = _parse_probe()
    body = {
        "schema_version": "tuntun.qwen-endpoint-authority.v1",
        "workspace_id": "llm-owner",
        "base_url": "https://llm-owner.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1",
        "region": "ap-southeast-1",
        "model": "qwen3.7-plus",
        "resolved_model_snapshot": "qwen3.7-plus-2026-05-26",
        "workspace_probe_receipt_id": str(probe.receipt_id),
        "workspace_probe_generation": probe.generation,
        "workspace_probe_commitment": probe.receipt_commitment.model_dump(mode="json"),
        "workspace_probe_expires_at": probe.expires_at.isoformat().replace("+00:00", "Z"),
        "owner_passkey_receipt_id": str(uuid4()),
        "endpoint_review_version": 1,
        "endpoint_source_url": _COMPAT_SOURCE,
        "endpoint_source_sha256": _SOURCE_DIGEST,
        "terms_review_version": 2,
        "terms_reviewed_at": (_NOW - timedelta(hours=1)).isoformat().replace("+00:00", "Z"),
        "terms_source_url": _TERMS_SOURCE,
        "terms_source_sha256": _TERMS_DIGEST,
        "evaluation_report_commitment": _evaluation_report_commitment().model_dump(mode="json"),
        "evaluation_report_expires_at": (_NOW + timedelta(days=1))
        .isoformat()
        .replace(
            "+00:00",
            "Z",
        ),
        "evaluation_prompt_version": "qwen-eval-prompt-v1",
        "evaluation_prompt_sha256": "f" * 64,
        "pricing_version": "qwen3.7-plus-sg-2026-09-05",
        "price_source_url": _PRICE_SOURCE,
        "price_source_sha256": _SOURCE_DIGEST,
        "pricing_schedule_commitment": _commit(
            "qwen.pricing-schedule.v1", _price_rows()
        ).model_dump(mode="json"),
        "fx_micros_sgd_per_usd": 1_500_000,
        "fx_version": "owner-signed-current-fx-2026-09-05",
        "fx_source": "owner_signed_bank_rate",
        "fx_source_sha256": "e" * 64,
        "fx_effective_at": (_NOW - timedelta(hours=1)).isoformat().replace("+00:00", "Z"),
        "fx_expires_at": (_NOW + timedelta(days=1)).isoformat().replace("+00:00", "Z"),
        "fx_record_commitment": _commit("qwen.fx-record.v1", _fx_body()).model_dump(mode="json"),
        "reviewed_at": (_NOW - timedelta(hours=1)).isoformat().replace("+00:00", "Z"),
        "expires_at": (_NOW + timedelta(days=1)).isoformat().replace("+00:00", "Z"),
    }
    body.update(changes)
    body["authority_commitment"] = _commit("qwen.endpoint-authority.v1", body).model_dump(
        mode="json"
    )
    return body


def _evaluation_report_receipt(
    authority: QwenEndpointAuthorityV1,
    **changes: object,
) -> QwenEvaluationReportReceiptV1:
    body = {
        "schema_version": "tuntun.qwen-evaluation-report-receipt.v1",
        "report_commitment": authority.evaluation_report_commitment.model_dump(mode="json"),
        "accepted": True,
        "case_count": 240,
        "candidate_snapshot": authority.resolved_model_snapshot,
        "prompt_version": authority.evaluation_prompt_version,
        "prompt_sha256": authority.evaluation_prompt_sha256,
        "policy_version": "phase1-qwen-eval-v1",
        "scorer_version": "provider-comparison-v1",
        "issued_at": (_NOW - timedelta(hours=1)).isoformat().replace("+00:00", "Z"),
        "expires_at": authority.evaluation_report_expires_at.isoformat().replace("+00:00", "Z"),
    }
    body.update(changes)
    body["receipt_commitment"] = _commit("qwen.evaluation-report-receipt.v1", body).model_dump(
        mode="json"
    )
    return QwenEvaluationReportReceiptV1.model_validate_json(rfc8785.dumps(body), strict=True)


def _owner_passkey_receipt(
    authority: QwenEndpointAuthorityV1,
    **changes: object,
) -> QwenOwnerPasskeyActivationReceiptV1:
    provider_review_record_id = str(changes.get("provider_review_record_id") or uuid4())
    expected_provider_version = int(changes.get("expected_provider_version") or 3)
    body = {
        "schema_version": "tuntun.qwen-owner-passkey-activation.v1",
        "receipt_id": str(authority.owner_passkey_receipt_id),
        "action_receipt_id": str(uuid4()),
        "action_name": "provider.configure",
        "provider": "qwen",
        "purpose": "cloud_reasoning",
        "provider_review_record_id": provider_review_record_id,
        "expected_provider_version": expected_provider_version,
        "action_parameters_commitment": _action_parameters_commitment(
            review_record_id=provider_review_record_id,
            expected_provider_version=expected_provider_version,
        ).model_dump(mode="json"),
        "household_id": str(uuid4()),
        "owner_subject_id": str(uuid4()),
        "session_id": str(uuid4()),
        "owner_activation_commitment": authority.authority_commitment.model_dump(mode="json"),
        "endpoint_authority_commitment": authority.authority_commitment.model_dump(mode="json"),
        "evaluation_report_commitment": authority.evaluation_report_commitment.model_dump(
            mode="json"
        ),
        "pricing_schedule_commitment": authority.pricing_schedule_commitment.model_dump(
            mode="json"
        ),
        "workspace_probe_commitment": authority.workspace_probe_commitment.model_dump(mode="json"),
        "fx_record_commitment": authority.fx_record_commitment.model_dump(mode="json"),
        "terms_review_version": authority.terms_review_version,
        "terms_reviewed_at": authority.terms_reviewed_at.isoformat().replace("+00:00", "Z"),
        "terms_source_sha256": authority.terms_source_sha256,
        "issued_at": (_NOW - timedelta(minutes=5)).isoformat().replace("+00:00", "Z"),
        "expires_at": authority.expires_at.isoformat().replace("+00:00", "Z"),
        "consumed_at": None,
    }
    body.update(changes)
    body["receipt_commitment"] = _commit(
        "qwen.owner-passkey-activation.v1",
        body,
    ).model_dump(mode="json")
    return QwenOwnerPasskeyActivationReceiptV1.model_validate_json(
        rfc8785.dumps(body),
        strict=True,
    )


def _price_rows() -> tuple[dict[str, object], dict[str, object]]:
    return (
        {
            "provider": "qwen",
            "model": "qwen3.7-plus",
            "category": "llm",
            "native_currency": "USD",
            "tier_basis": "llm_input_tokens",
            "tier_min_input_tokens": 0,
            "tier_max_input_tokens": 256_000,
            "input_micro_usd_per_million": 400_000,
            "output_micro_usd_per_million": 1_600_000,
            "audio_micro_usd_per_minute": 0,
            "web_search_micro_usd_per_call": 0,
            "primary_accounting_basis": "provider_reported_exact",
            "missing_evidence_policy": "freeze_unknown_overage",
            "source_url": _PRICE_SOURCE,
            "source_sha256": _SOURCE_DIGEST,
        },
        {
            "provider": "qwen",
            "model": "qwen3.7-plus",
            "category": "llm",
            "native_currency": "USD",
            "tier_basis": "llm_input_tokens",
            "tier_min_input_tokens": 256_001,
            "tier_max_input_tokens": 1_000_000,
            "input_micro_usd_per_million": 1_200_000,
            "output_micro_usd_per_million": 4_800_000,
            "audio_micro_usd_per_minute": 0,
            "web_search_micro_usd_per_call": 0,
            "primary_accounting_basis": "provider_reported_exact",
            "missing_evidence_policy": "freeze_unknown_overage",
            "source_url": _PRICE_SOURCE,
            "source_sha256": _SOURCE_DIGEST,
        },
    )


def _fx_body() -> dict[str, object]:
    return {
        "micros_sgd_per_usd": 1_500_000,
        "fx_version": "owner-signed-current-fx-2026-09-05",
        "source": "owner_signed_bank_rate",
        "source_sha256": "e" * 64,
        "effective_at": utc_storage(_NOW - timedelta(hours=1)),
        "expires_at": utc_storage(_NOW + timedelta(days=1)),
    }


def _catalog(**row_changes: object) -> PriceCatalog:
    start = _NOW - timedelta(days=1)
    end = _NOW + timedelta(days=30)
    rows = []
    for row in _price_rows():
        row = row | row_changes
        rows.append(
            PriceRecord(
                provider=row["provider"],
                model=row["model"],
                category=row["category"],
                native_currency=row["native_currency"],
                input_micro_usd_per_million=row["input_micro_usd_per_million"],
                output_micro_usd_per_million=row["output_micro_usd_per_million"],
                audio_micro_usd_per_minute=row["audio_micro_usd_per_minute"],
                web_search_micro_usd_per_call=row["web_search_micro_usd_per_call"],
                primary_accounting_basis=row["primary_accounting_basis"],
                missing_evidence_policy=row["missing_evidence_policy"],
                pricing_version="qwen3.7-plus-sg-2026-09-05",
                effective_at=start,
                expires_at=end,
                source_url=row["source_url"],
                source_sha256=row["source_sha256"],
                tier_basis=row["tier_basis"],
                tier_min_input_tokens=row["tier_min_input_tokens"],
                tier_max_input_tokens=row["tier_max_input_tokens"],
            )
        )
    return PriceCatalog(
        prices=tuple(rows),
        fx=FxRecord(
            micros_sgd_per_usd=1_500_000,
            fx_version="owner-signed-current-fx-2026-09-05",
            effective_at=_NOW - timedelta(hours=1),
            expires_at=_NOW + timedelta(days=1),
            source="owner_signed_bank_rate",
            source_sha256="e" * 64,
        ),
    )


@pytest.fixture
def qwen_authority() -> QwenEndpointAuthorityV1:
    return _parse_authority()


@pytest.fixture
def qwen_material_verifier() -> QwenActivationMaterialVerifier:
    return QwenActivationMaterialVerifier(
        commitment_root=_ROOT,
        key_id=_KEY_ID,
        owner_passkey_activations=_ActionBoundOwnerPasskeyActivationStore(),
        workspace_probes=SimpleNamespace(
            require_current_exact=lambda authority, now: _parse_probe(
                receipt_id=str(authority.workspace_probe_receipt_id),
                generation=authority.workspace_probe_generation,
            )
        ),
        evaluation_reports=SimpleNamespace(
            require_current_exact=lambda _authority, _now: _evaluation_report()
        ),
    )


def test_qwen_material_verifier_requires_independent_owner_passkey_receipt(
    qwen_authority: QwenEndpointAuthorityV1,
) -> None:
    verifier = QwenActivationMaterialVerifier(
        commitment_root=_ROOT,
        key_id=_KEY_ID,
        owner_passkey_activations=SimpleNamespace(
            require_current_exact=lambda _authority, _now: (_ for _ in ()).throw(
                PermissionError("qwen_owner_passkey_activation_not_current")
            )
        ),
        workspace_probes=SimpleNamespace(
            require_current_exact=lambda authority, now: _parse_probe(
                receipt_id=str(authority.workspace_probe_receipt_id),
                generation=authority.workspace_probe_generation,
            )
        ),
        evaluation_reports=SimpleNamespace(
            require_current_exact=lambda _authority, _now: _evaluation_report()
        ),
    )

    with pytest.raises(PermissionError, match="qwen_activation_material_not_current"):
        verifier.require_current(qwen_authority, _catalog(), _NOW)


@pytest.mark.parametrize(
    "action_receipt_error",
    (
        "qwen_owner_passkey_action_receipt_missing",
        "qwen_owner_passkey_action_receipt_not_owner_scope",
        "qwen_owner_passkey_action_receipt_stale_or_replayed",
        "qwen_owner_passkey_action_receipt_material_mismatch",
    ),
)
def test_qwen_material_verifier_reopens_action_bound_owner_passkey_receipt(
    qwen_authority: QwenEndpointAuthorityV1,
    action_receipt_error: str,
) -> None:
    receipt = _owner_passkey_receipt(qwen_authority)
    owner_passkeys = _ActionBoundOwnerPasskeyActivationStore(
        receipt,
        action_receipt_error=action_receipt_error,
    )
    verifier = QwenActivationMaterialVerifier(
        commitment_root=_ROOT,
        key_id=_KEY_ID,
        owner_passkey_activations=owner_passkeys,
        workspace_probes=SimpleNamespace(
            require_current_exact=lambda authority, now: _parse_probe(
                receipt_id=str(authority.workspace_probe_receipt_id),
                generation=authority.workspace_probe_generation,
            )
        ),
        evaluation_reports=SimpleNamespace(
            require_current_exact=lambda _authority, _now: _evaluation_report()
        ),
    )

    with pytest.raises(PermissionError, match="qwen_activation_material_not_current"):
        verifier.require_current(qwen_authority, _catalog(), _NOW)

    assert owner_passkeys.action_receipt_checks == [(receipt, qwen_authority, _NOW)]


def test_qwen_owner_passkey_receipt_must_bind_exact_activation_material(
    qwen_authority: QwenEndpointAuthorityV1,
) -> None:
    receipt = _owner_passkey_receipt(
        qwen_authority,
        pricing_schedule_commitment=_commit(
            "qwen.pricing-schedule.v1",
            ("different",),
        ).model_dump(mode="json"),
    )
    verifier = QwenActivationMaterialVerifier(
        commitment_root=_ROOT,
        key_id=_KEY_ID,
        owner_passkey_activations=_ActionBoundOwnerPasskeyActivationStore(receipt),
        workspace_probes=SimpleNamespace(
            require_current_exact=lambda authority, now: _parse_probe(
                receipt_id=str(authority.workspace_probe_receipt_id),
                generation=authority.workspace_probe_generation,
            )
        ),
        evaluation_reports=SimpleNamespace(
            require_current_exact=lambda _authority, _now: _evaluation_report()
        ),
    )

    with pytest.raises(PermissionError, match="qwen_activation_material_not_current"):
        verifier.require_current(qwen_authority, _catalog(), _NOW)


@pytest.mark.parametrize(
    "changes",
    (
        {
            "expires_at": (_NOW - timedelta(minutes=1)).isoformat().replace("+00:00", "Z"),
        },
        {
            "consumed_at": (_NOW - timedelta(minutes=1)).isoformat().replace("+00:00", "Z"),
        },
    ),
)
def test_qwen_owner_passkey_receipt_must_be_current_and_unused(
    qwen_authority: QwenEndpointAuthorityV1,
    changes: dict[str, object],
) -> None:
    receipt = _owner_passkey_receipt(qwen_authority, **changes)
    verifier = QwenActivationMaterialVerifier(
        commitment_root=_ROOT,
        key_id=_KEY_ID,
        owner_passkey_activations=_ActionBoundOwnerPasskeyActivationStore(receipt),
        workspace_probes=SimpleNamespace(
            require_current_exact=lambda authority, now: _parse_probe(
                receipt_id=str(authority.workspace_probe_receipt_id),
                generation=authority.workspace_probe_generation,
            )
        ),
        evaluation_reports=SimpleNamespace(
            require_current_exact=lambda _authority, _now: _evaluation_report()
        ),
    )

    with pytest.raises(PermissionError, match="qwen_activation_material_not_current"):
        verifier.require_current(qwen_authority, _catalog(), _NOW)


@pytest.mark.parametrize(
    "workspace_id",
    ("", "-llm-a", "llm-a-", "LLM-a", "llm_a", "a" * 64, "trial", "token-plan", "dashscope-intl"),
)
def test_workspace_id_is_one_closed_non_shared_dns_label(workspace_id: str) -> None:
    with pytest.raises(ValidationError, match="qwen_workspace_or_endpoint_invalid"):
        _parse_authority(workspace_id=workspace_id)


@pytest.mark.parametrize(
    "base_url",
    (
        "https://dashscope-intl.aliyuncs.com/compatible-mode/v1",
        "https://trial.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1",
        "https://llm-owner.ap-northeast-1.maas.aliyuncs.com/compatible-mode/v1",
        "https://llm-owner.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1/",
        "https://llm-owner.ap-southeast-1.maas.aliyuncs.com:443/compatible-mode/v1",
        "https://llm-owner.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1?x=1",
        "http://llm-owner.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1",
        "https://other.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1",
    ),
)
def test_legacy_cross_region_or_substituted_endpoint_is_rejected(base_url: str) -> None:
    with pytest.raises(ValidationError, match="qwen_workspace_or_endpoint_invalid"):
        _parse_authority(base_url=base_url)


def test_current_qwen_schedule_has_exact_singapore_list_tiers(
    qwen_authority: QwenEndpointAuthorityV1,
    qwen_material_verifier: QwenActivationMaterialVerifier,
) -> None:
    catalog = _catalog()
    verified = qwen_material_verifier.require_current(qwen_authority, catalog, _NOW)
    assert verified.model == "qwen3.7-plus"
    assert verified.resolved_model_snapshot == "qwen3.7-plus-2026-05-26"
    assert [
        (
            row.tier_min_input_tokens,
            row.tier_max_input_tokens,
            row.input_micro_usd_per_million,
            row.output_micro_usd_per_million,
        )
        for row in verified.price_schedule
    ] == [(0, 256_000, 400_000, 1_600_000), (256_001, 1_000_000, 1_200_000, 4_800_000)]
    pricing = Pricing(catalog, Clock())
    assert (
        pricing.quote(
            "qwen",
            "qwen3.7-plus",
            LlmUsageUnits(category="llm", input_tokens=256_000, output_tokens=1),
        ).selected_tier_max_input_tokens
        == 256_000
    )
    assert (
        pricing.quote(
            "qwen",
            "qwen3.7-plus",
            LlmUsageUnits(category="llm", input_tokens=256_001, output_tokens=1),
        ).selected_tier_min_input_tokens
        == 256_001
    )


def test_qwen_authority_binds_owner_passkey_terms_and_evaluation_prompt() -> None:
    authority = _parse_authority(endpoint_review_version=5, terms_review_version=9)
    assert authority.owner_passkey_receipt_id is not None
    assert authority.endpoint_review_version == 5
    assert authority.terms_review_version == 9
    assert authority.terms_review_version != authority.endpoint_review_version
    assert authority.evaluation_prompt_version == "qwen-eval-prompt-v1"
    assert authority.evaluation_prompt_sha256 == "f" * 64


@pytest.mark.parametrize("field", ("reviewed_at", "terms_reviewed_at"))
def test_future_dated_qwen_authority_review_material_is_not_current(
    qwen_material_verifier: QwenActivationMaterialVerifier,
    field: str,
) -> None:
    authority = _parse_authority(
        **{field: (_NOW + timedelta(hours=1)).isoformat().replace("+00:00", "Z")}
    )

    with pytest.raises(PermissionError, match="qwen_activation_material_not_current"):
        qwen_material_verifier.require_current(authority, _catalog(), _NOW)


def test_future_dated_qwen_workspace_probe_is_not_current(
    qwen_authority: QwenEndpointAuthorityV1,
) -> None:
    future_probe = _parse_probe(
        receipt_id=str(qwen_authority.workspace_probe_receipt_id),
        generation=qwen_authority.workspace_probe_generation,
        probed_at=(_NOW + timedelta(hours=1)).isoformat().replace("+00:00", "Z"),
    )
    verifier = QwenActivationMaterialVerifier(
        commitment_root=_ROOT,
        key_id=_KEY_ID,
        owner_passkey_activations=_ActionBoundOwnerPasskeyActivationStore(),
        workspace_probes=SimpleNamespace(
            require_current_exact=lambda _authority, _now: future_probe
        ),
        evaluation_reports=SimpleNamespace(
            require_current_exact=lambda _authority, _now: _evaluation_report()
        ),
    )

    with pytest.raises(PermissionError, match="qwen_activation_material_not_current"):
        verifier.require_current(qwen_authority, _catalog(), _NOW)


@pytest.mark.asyncio
async def test_sql_evaluation_report_store_requires_current_signed_report(
    route_uow_factory: AsyncUnitOfWorkFactory,
) -> None:
    authority = _parse_authority()
    report = _evaluation_report()
    async with route_uow_factory() as uow:
        await uow.run_sync(
            lambda transaction: SqlQwenEvaluationReportStore(
                transaction,
                commitment_root=_ROOT,
            ).put_current_exact(report, _NOW)
        )
        await uow.commit()

    async with route_uow_factory() as uow:
        current_raw = await uow.run_sync(
            lambda transaction: canonical_bytes(
                SqlQwenEvaluationReportStore(
                    transaction,
                    commitment_root=_ROOT,
                ).require_current_exact(authority, _NOW)
            ).decode("utf-8")
        )
        current = QwenEvaluationReportV1.model_validate_json(current_raw, strict=True)
        assert current.report_commitment == authority.evaluation_report_commitment
        await uow.rollback()

    async with route_uow_factory() as uow:
        await uow.run_sync(
            lambda transaction: (
                transaction.exec_driver_sql(
                    "UPDATE runtime_settings SET value_json=replace(value_json,?,?) WHERE key=?",
                    (
                        f'"prompt_sha256":"{authority.evaluation_prompt_sha256}"',
                        f'"prompt_sha256":"{"0" * 64}"',
                        "provider.qwen.evaluation-report.current",
                    ),
                ).rowcount
            )
        )
        await uow.commit()

    async with route_uow_factory() as uow:
        with pytest.raises(PermissionError, match="qwen_evaluation_report_not_current"):
            await uow.run_sync(
                lambda transaction: SqlQwenEvaluationReportStore(
                    transaction,
                    commitment_root=_ROOT,
                ).require_current_exact(authority, _NOW)
            )
        await uow.rollback()


@pytest.mark.asyncio
async def test_sql_evaluation_report_store_rejects_legacy_receipt_without_full_report_body(
    route_uow_factory: AsyncUnitOfWorkFactory,
) -> None:
    authority = _parse_authority()
    receipt = _evaluation_report_receipt(authority)
    timestamp = _NOW.strftime("%Y-%m-%dT%H:%M:%S.%fZ")
    async with route_uow_factory() as uow:
        await uow.run_sync(
            lambda transaction: (
                transaction.exec_driver_sql(
                    "INSERT INTO runtime_settings(key,value_json,version,updated_at) "
                    "VALUES(?,?,1,?)",
                    (
                        "provider.qwen.evaluation-report.current",
                        canonical_bytes(receipt).decode("utf-8"),
                        timestamp,
                    ),
                ).rowcount
            )
        )
        await uow.commit()

    async with route_uow_factory() as uow:
        with pytest.raises(PermissionError, match="qwen_evaluation_report_not_current"):
            await uow.run_sync(
                lambda transaction: SqlQwenEvaluationReportStore(
                    transaction,
                    commitment_root=_ROOT,
                ).require_current_exact(authority, _NOW)
            )
        await uow.rollback()


@pytest.mark.asyncio
async def test_sql_evaluation_report_store_rejects_future_dated_report_receipt(
    route_uow_factory: AsyncUnitOfWorkFactory,
) -> None:
    report = _evaluation_report(
        evaluated_at=(_NOW + timedelta(hours=1)).isoformat().replace("+00:00", "Z"),
    )

    async with route_uow_factory() as uow:
        with pytest.raises(PermissionError, match="qwen_evaluation_report_not_current"):
            await uow.run_sync(
                lambda transaction: SqlQwenEvaluationReportStore(
                    transaction,
                    commitment_root=_ROOT,
                ).put_current_exact(report, _NOW)
            )
        await uow.rollback()


@pytest.mark.asyncio
async def test_sql_activation_store_commissions_and_requires_current_authority_in_transaction(
    route_uow_factory: AsyncUnitOfWorkFactory,
) -> None:
    authority = _parse_authority()
    probe = _parse_probe(
        receipt_id=str(authority.workspace_probe_receipt_id),
        generation=authority.workspace_probe_generation,
    )
    report = _evaluation_report()
    store = SqlQwenActivationStore(
        commitment_root=_ROOT,
        key_id=_KEY_ID,
        catalog=_catalog(),
        action_parameter_root=_ACTION_PARAMETERS_ROOT,
    )
    owner_passkey_receipt = _owner_passkey_receipt(authority)

    async with route_uow_factory() as uow:
        await uow.run_sync(
            lambda transaction: SqlQwenWorkspaceProbeStore(
                transaction,
                commitment_root=_ROOT,
            ).put_current_exact(probe, _NOW)
        )
        await uow.run_sync(
            lambda transaction: SqlQwenEvaluationReportStore(
                transaction,
                commitment_root=_ROOT,
            ).put_current_exact(report, _NOW)
        )
        await uow.run_sync(
            lambda transaction: _insert_qwen_provider_configure_action_receipt(
                transaction,
                owner_passkey_receipt,
            )
        )
        await uow.run_sync(
            lambda transaction: SqlQwenOwnerPasskeyActivationReceiptStore(
                transaction,
                commitment_root=_ROOT,
                action_parameter_root=_ACTION_PARAMETERS_ROOT,
            ).put_current_exact(owner_passkey_receipt, _NOW)
        )
        await uow.run_sync(
            lambda transaction: canonical_bytes(
                store.put_current_authority_in_transaction(
                    transaction,
                    authority=authority,
                    now=_NOW,
                )
            ).decode("utf-8")
        )
        await uow.commit()

    async with route_uow_factory() as uow:
        binding_raw = await uow.run_sync(
            lambda transaction: canonical_bytes(
                store.require_current_in_transaction(
                    transaction,
                    model="qwen3.7-plus",
                    purpose="cloud_reasoning",
                    expected=None,
                    now=_NOW,
                )
            ).decode("utf-8")
        )
        await uow.rollback()
    binding = parse_contract_json(
        QwenRouteActivationBindingV1,
        binding_raw.encode("utf-8"),
        max_bytes=131_072,
        require_canonical=True,
    )

    assert binding.owner_passkey_receipt_id == authority.owner_passkey_receipt_id
    assert binding.terms_review_version == authority.terms_review_version
    assert binding.evaluation_prompt_sha256 == authority.evaluation_prompt_sha256


@pytest.mark.asyncio
async def test_sql_activation_store_rejects_owner_passkey_receipt_missing_action_receipt(
    route_uow_factory: AsyncUnitOfWorkFactory,
) -> None:
    authority = _parse_authority()
    probe = _parse_probe(
        receipt_id=str(authority.workspace_probe_receipt_id),
        generation=authority.workspace_probe_generation,
    )
    owner_passkey_receipt = _owner_passkey_receipt(authority)
    store = SqlQwenActivationStore(
        commitment_root=_ROOT,
        key_id=_KEY_ID,
        catalog=_catalog(),
        action_parameter_root=_ACTION_PARAMETERS_ROOT,
    )

    async with route_uow_factory() as uow:
        await uow.run_sync(
            lambda transaction: SqlQwenWorkspaceProbeStore(
                transaction,
                commitment_root=_ROOT,
            ).put_current_exact(probe, _NOW)
        )
        await uow.run_sync(
            lambda transaction: SqlQwenEvaluationReportStore(
                transaction,
                commitment_root=_ROOT,
            ).put_current_exact(_evaluation_report(), _NOW)
        )
        await uow.run_sync(
            lambda transaction: SqlQwenOwnerPasskeyActivationReceiptStore(
                transaction,
                commitment_root=_ROOT,
                action_parameter_root=_ACTION_PARAMETERS_ROOT,
            ).put_current_exact(owner_passkey_receipt, _NOW)
        )

        with pytest.raises(PermissionError, match="qwen_activation_material_not_current"):
            await uow.run_sync(
                lambda transaction: store.put_current_authority_in_transaction(
                    transaction,
                    authority=authority,
                    now=_NOW,
                )
            )
        await uow.rollback()


@pytest.mark.asyncio
async def test_sql_activation_store_rejects_non_owner_action_receipt_scope(
    route_uow_factory: AsyncUnitOfWorkFactory,
) -> None:
    authority = _parse_authority()
    probe = _parse_probe(
        receipt_id=str(authority.workspace_probe_receipt_id),
        generation=authority.workspace_probe_generation,
    )
    owner_passkey_receipt = _owner_passkey_receipt(authority)
    store = SqlQwenActivationStore(
        commitment_root=_ROOT,
        key_id=_KEY_ID,
        catalog=_catalog(),
        action_parameter_root=_ACTION_PARAMETERS_ROOT,
    )

    async with route_uow_factory() as uow:
        await uow.run_sync(
            lambda transaction: SqlQwenWorkspaceProbeStore(
                transaction,
                commitment_root=_ROOT,
            ).put_current_exact(probe, _NOW)
        )
        await uow.run_sync(
            lambda transaction: SqlQwenEvaluationReportStore(
                transaction,
                commitment_root=_ROOT,
            ).put_current_exact(_evaluation_report(), _NOW)
        )
        await uow.run_sync(
            lambda transaction: _insert_qwen_provider_configure_action_receipt(
                transaction,
                owner_passkey_receipt,
                profile_class="adult",
            )
        )
        await uow.run_sync(
            lambda transaction: SqlQwenOwnerPasskeyActivationReceiptStore(
                transaction,
                commitment_root=_ROOT,
                action_parameter_root=_ACTION_PARAMETERS_ROOT,
            ).put_current_exact(owner_passkey_receipt, _NOW)
        )

        with pytest.raises(PermissionError, match="qwen_activation_material_not_current"):
            await uow.run_sync(
                lambda transaction: store.put_current_authority_in_transaction(
                    transaction,
                    authority=authority,
                    now=_NOW,
                )
            )
        await uow.rollback()


@pytest.mark.parametrize(
    ("grant_consumed_at", "grant_expires_at"),
    (
        (None, _NOW + timedelta(minutes=2)),
        (_NOW - timedelta(minutes=1), _NOW - timedelta(minutes=2)),
    ),
)
@pytest.mark.asyncio
async def test_sql_activation_store_rejects_unconsumed_or_stale_passkey_grant(
    route_uow_factory: AsyncUnitOfWorkFactory,
    grant_consumed_at: datetime | None,
    grant_expires_at: datetime,
) -> None:
    authority = _parse_authority()
    probe = _parse_probe(
        receipt_id=str(authority.workspace_probe_receipt_id),
        generation=authority.workspace_probe_generation,
    )
    owner_passkey_receipt = _owner_passkey_receipt(authority)
    store = SqlQwenActivationStore(
        commitment_root=_ROOT,
        key_id=_KEY_ID,
        catalog=_catalog(),
        action_parameter_root=_ACTION_PARAMETERS_ROOT,
    )

    async with route_uow_factory() as uow:
        await uow.run_sync(
            lambda transaction: SqlQwenWorkspaceProbeStore(
                transaction,
                commitment_root=_ROOT,
            ).put_current_exact(probe, _NOW)
        )
        await uow.run_sync(
            lambda transaction: SqlQwenEvaluationReportStore(
                transaction,
                commitment_root=_ROOT,
            ).put_current_exact(_evaluation_report(), _NOW)
        )
        await uow.run_sync(
            lambda transaction: _insert_qwen_provider_configure_action_receipt(
                transaction,
                owner_passkey_receipt,
                grant_consumed_at=grant_consumed_at,
                grant_expires_at=grant_expires_at,
            )
        )
        await uow.run_sync(
            lambda transaction: SqlQwenOwnerPasskeyActivationReceiptStore(
                transaction,
                commitment_root=_ROOT,
                action_parameter_root=_ACTION_PARAMETERS_ROOT,
            ).put_current_exact(owner_passkey_receipt, _NOW)
        )

        with pytest.raises(PermissionError, match="qwen_activation_material_not_current"):
            await uow.run_sync(
                lambda transaction: store.put_current_authority_in_transaction(
                    transaction,
                    authority=authority,
                    now=_NOW,
                )
            )
        await uow.rollback()


@pytest.mark.asyncio
async def test_sql_activation_store_rejects_recovery_grant_before_binding_parse(
    route_uow_factory: AsyncUnitOfWorkFactory,
) -> None:
    authority = _parse_authority()
    owner_passkey_receipt = _owner_passkey_receipt(authority)

    def tag_action_grant_as_recovery(transaction: object) -> None:
        transaction.exec_driver_sql(
            "UPDATE authentication_grants "
            "SET assurance='recovery_verified',assurance_source='recovery',binding_json=?",
            (b"not-a-plain-action-binding",),
        )

    async with route_uow_factory() as uow:
        await uow.run_sync(
            lambda transaction: _insert_qwen_provider_configure_action_receipt(
                transaction,
                owner_passkey_receipt,
            )
        )
        await uow.run_sync(tag_action_grant_as_recovery)
        with pytest.raises(
            PermissionError,
            match="qwen_owner_passkey_action_receipt_not_current",
        ) as exc_info:
            await uow.run_sync(
                lambda transaction: SqlQwenOwnerPasskeyActivationReceiptStore(
                    transaction,
                    commitment_root=_ROOT,
                    action_parameter_root=_ACTION_PARAMETERS_ROOT,
                ).require_authenticated_action_receipt(
                    owner_passkey_receipt,
                    authority,
                    _NOW,
                )
            )
        assert isinstance(exc_info.value.__cause__, PermissionError)
        assert "qwen_owner_passkey_action_receipt_not_owner_scope" in str(exc_info.value.__cause__)
        await uow.rollback()


@pytest.mark.asyncio
async def test_sql_activation_store_rejects_configure_action_for_other_qwen_material(
    route_uow_factory: AsyncUnitOfWorkFactory,
) -> None:
    authority = _parse_authority()
    probe = _parse_probe(
        receipt_id=str(authority.workspace_probe_receipt_id),
        generation=authority.workspace_probe_generation,
    )
    owner_passkey_receipt = _owner_passkey_receipt(authority)
    other_material_commitment = _action_parameters_commitment(
        review_record_id=str(uuid4()),
        expected_provider_version=owner_passkey_receipt.expected_provider_version,
    )
    store = SqlQwenActivationStore(
        commitment_root=_ROOT,
        key_id=_KEY_ID,
        catalog=_catalog(),
        action_parameter_root=_ACTION_PARAMETERS_ROOT,
    )

    async with route_uow_factory() as uow:
        await uow.run_sync(
            lambda transaction: SqlQwenWorkspaceProbeStore(
                transaction,
                commitment_root=_ROOT,
            ).put_current_exact(probe, _NOW)
        )
        await uow.run_sync(
            lambda transaction: SqlQwenEvaluationReportStore(
                transaction,
                commitment_root=_ROOT,
            ).put_current_exact(_evaluation_report(), _NOW)
        )
        await uow.run_sync(
            lambda transaction: _insert_qwen_provider_configure_action_receipt(
                transaction,
                owner_passkey_receipt,
                parameter_commitment=other_material_commitment,
            )
        )
        await uow.run_sync(
            lambda transaction: SqlQwenOwnerPasskeyActivationReceiptStore(
                transaction,
                commitment_root=_ROOT,
                action_parameter_root=_ACTION_PARAMETERS_ROOT,
            ).put_current_exact(owner_passkey_receipt, _NOW)
        )

        with pytest.raises(PermissionError, match="qwen_activation_material_not_current"):
            await uow.run_sync(
                lambda transaction: store.put_current_authority_in_transaction(
                    transaction,
                    authority=authority,
                    now=_NOW,
                )
            )
        await uow.rollback()


@pytest.mark.asyncio
async def test_sql_activation_store_rejects_authority_without_owner_passkey_receipt(
    route_uow_factory: AsyncUnitOfWorkFactory,
) -> None:
    authority = _parse_authority()
    probe = _parse_probe(
        receipt_id=str(authority.workspace_probe_receipt_id),
        generation=authority.workspace_probe_generation,
    )
    store = SqlQwenActivationStore(
        commitment_root=_ROOT,
        key_id=_KEY_ID,
        catalog=_catalog(),
        action_parameter_root=_ACTION_PARAMETERS_ROOT,
    )

    async with route_uow_factory() as uow:
        await uow.run_sync(
            lambda transaction: SqlQwenWorkspaceProbeStore(
                transaction,
                commitment_root=_ROOT,
            ).put_current_exact(probe, _NOW)
        )
        await uow.run_sync(
            lambda transaction: SqlQwenEvaluationReportStore(
                transaction,
                commitment_root=_ROOT,
            ).put_current_exact(_evaluation_report(), _NOW)
        )
        with pytest.raises(PermissionError, match="qwen_activation_material_not_current"):
            await uow.run_sync(
                lambda transaction: store.put_current_authority_in_transaction(
                    transaction,
                    authority=authority,
                    now=_NOW,
                )
            )
        await uow.rollback()


@pytest.mark.asyncio
async def test_sql_activation_store_rejects_owner_passkey_receipt_for_other_material(
    route_uow_factory: AsyncUnitOfWorkFactory,
) -> None:
    authority = _parse_authority()
    probe = _parse_probe(
        receipt_id=str(authority.workspace_probe_receipt_id),
        generation=authority.workspace_probe_generation,
    )
    store = SqlQwenActivationStore(
        commitment_root=_ROOT,
        key_id=_KEY_ID,
        catalog=_catalog(),
        action_parameter_root=_ACTION_PARAMETERS_ROOT,
    )
    mismatched_receipt = _owner_passkey_receipt(
        authority,
        evaluation_report_commitment=_commit(
            "qwen.evaluation-report.v1",
            {"case_count": 239},
        ).model_dump(mode="json"),
    )

    async with route_uow_factory() as uow:
        await uow.run_sync(
            lambda transaction: SqlQwenWorkspaceProbeStore(
                transaction,
                commitment_root=_ROOT,
            ).put_current_exact(probe, _NOW)
        )
        await uow.run_sync(
            lambda transaction: SqlQwenEvaluationReportStore(
                transaction,
                commitment_root=_ROOT,
            ).put_current_exact(_evaluation_report(), _NOW)
        )
        await uow.run_sync(
            lambda transaction: SqlQwenOwnerPasskeyActivationReceiptStore(
                transaction,
                commitment_root=_ROOT,
                action_parameter_root=_ACTION_PARAMETERS_ROOT,
            ).put_current_exact(mismatched_receipt, _NOW)
        )
        with pytest.raises(PermissionError, match="qwen_activation_material_not_current"):
            await uow.run_sync(
                lambda transaction: store.put_current_authority_in_transaction(
                    transaction,
                    authority=authority,
                    now=_NOW,
                )
            )
        await uow.rollback()


@pytest.mark.parametrize(
    "mutation",
    (
        "expired_at_equality",
        "price_source_digest",
        "pricing_version",
        "missing_low_tier",
        "missing_high_tier",
        "extra_tier",
        "tier_gap",
        "tier_overlap",
        "row_provider",
        "row_model",
        "native_currency",
        "accounting_basis",
        "missing_evidence_policy",
        "input_rate",
        "output_rate",
        "price_source_url",
        "model_snapshot",
        "authority_commitment",
        "evaluation_report_commitment",
        "evaluation_report_expired",
        "workspace_probe_missing",
        "workspace_probe_generation",
        "workspace_probe_commitment",
        "workspace_probe_endpoint",
        "workspace_probe_snapshot",
        "workspace_probe_expiry_equality",
        "fx_expired",
        "fx_expiry_equality",
        "fx_version",
        "fx_source_digest",
        "fx_rate",
        "fx_source",
        "fx_record_commitment",
    ),
)
def test_stale_or_substituted_qwen_activation_material_denies_before_transport(
    qwen_authority: QwenEndpointAuthorityV1,
    mutation: str,
) -> None:
    catalog = _catalog()
    try:
        authority = qwen_authority
        probe = _parse_probe()
        workspace_probes = SimpleNamespace(require_current_exact=lambda _authority, _now: probe)
        now = _NOW
        if mutation == "expired_at_equality":
            authority = _parse_authority(expires_at=_NOW.isoformat().replace("+00:00", "Z"))
        elif mutation == "price_source_digest":
            authority = _parse_authority(price_source_sha256="f" * 64)
        elif mutation == "pricing_version":
            authority = _parse_authority(pricing_version="other")
        elif mutation == "missing_low_tier":
            catalog = replace(catalog, prices=(catalog.prices[1],))
        elif mutation == "missing_high_tier":
            catalog = replace(catalog, prices=(catalog.prices[0],))
        elif mutation == "extra_tier":
            catalog = replace(
                catalog,
                prices=(
                    *catalog.prices,
                    replace(
                        catalog.prices[1],
                        tier_min_input_tokens=1_000_001,
                        tier_max_input_tokens=2_000_000,
                    ),
                ),
            )
        elif mutation == "tier_gap":
            catalog = replace(
                catalog,
                prices=(
                    catalog.prices[0],
                    replace(catalog.prices[1], tier_min_input_tokens=256_002),
                ),
            )
        elif mutation == "tier_overlap":
            catalog = replace(
                catalog,
                prices=(
                    catalog.prices[0],
                    replace(catalog.prices[1], tier_min_input_tokens=256_000),
                ),
            )
        elif mutation == "row_provider":
            catalog = _catalog(provider="openai")
        elif mutation == "row_model":
            catalog = _catalog(model="qwen3.7-max")
        elif mutation == "native_currency":
            catalog = _catalog(native_currency="EUR")
        elif mutation == "accounting_basis":
            catalog = _catalog(primary_accounting_basis="request_bound_exact")
        elif mutation == "missing_evidence_policy":
            catalog = _catalog(missing_evidence_policy="conservative_full_reservation")
        elif mutation == "input_rate":
            catalog = _catalog(input_micro_usd_per_million=1)
        elif mutation == "output_rate":
            catalog = _catalog(output_micro_usd_per_million=1)
        elif mutation == "price_source_url":
            catalog = _catalog(source_url="https://example.com/pricing")
        elif mutation == "model_snapshot":
            authority = _parse_authority(resolved_model_snapshot="qwen3.7-plus-2026-01-01")
        elif mutation == "authority_commitment":
            authority = _parse_authority(
                authority_commitment=_commit(
                    "qwen.endpoint-authority.v1",
                    {"bad": True},
                ).model_dump(mode="json")
            )
        elif mutation == "evaluation_report_commitment":
            authority = _parse_authority(
                evaluation_report_commitment=_commit(
                    "qwen.evaluation-report.v1",
                    {"bad": True},
                ).model_dump(mode="json")
            )
        elif mutation == "evaluation_report_expired":
            authority = _parse_authority(
                evaluation_report_expires_at=_NOW.isoformat().replace("+00:00", "Z")
            )
        elif mutation == "workspace_probe_missing":
            workspace_probes = SimpleNamespace(require_current_exact=lambda _authority, _now: None)
        elif mutation == "workspace_probe_generation":
            probe = _parse_probe(generation=2)
        elif mutation == "workspace_probe_commitment":
            probe = _parse_probe(
                receipt_commitment=_commit(
                    "qwen.workspace-probe.v1",
                    {"bad": True},
                ).model_dump(mode="json")
            )
        elif mutation == "workspace_probe_endpoint":
            probe = _parse_probe(workspace_id="other")
        elif mutation == "workspace_probe_snapshot":
            probe = _parse_probe(resolved_model_snapshot="qwen3.7-plus-2026-01-01")
        elif mutation == "workspace_probe_expiry_equality":
            probe = _parse_probe(expires_at=_NOW.isoformat().replace("+00:00", "Z"))
        elif mutation == "fx_expired":
            catalog = replace(
                catalog, fx=replace(catalog.fx, expires_at=_NOW - timedelta(seconds=1))
            )
        elif mutation == "fx_expiry_equality":
            catalog = replace(catalog, fx=replace(catalog.fx, expires_at=_NOW))
        elif mutation == "fx_version":
            authority = _parse_authority(fx_version="other")
        elif mutation == "fx_source_digest":
            authority = _parse_authority(fx_source_sha256="f" * 64)
        elif mutation == "fx_rate":
            authority = _parse_authority(fx_micros_sgd_per_usd=1)
        elif mutation == "fx_source":
            authority = _parse_authority(fx_source="other")
        elif mutation == "fx_record_commitment":
            authority = _parse_authority(
                fx_record_commitment=_commit("qwen.fx-record.v1", {"bad": True}).model_dump(
                    mode="json"
                )
            )
    except (ValidationError, ValueError):
        return

    verifier = QwenActivationMaterialVerifier(
        commitment_root=_ROOT,
        key_id=_KEY_ID,
        owner_passkey_activations=_ActionBoundOwnerPasskeyActivationStore(),
        workspace_probes=workspace_probes,
        evaluation_reports=SimpleNamespace(
            require_current_exact=lambda _authority, _now: _evaluation_report()
        ),
    )
    with pytest.raises(PermissionError, match="qwen_activation_material_not_current"):
        verifier.require_current(authority, catalog, now)


def test_default_install_has_no_endpoint_authority_and_is_disabled(tmp_path: Path) -> None:
    path = tmp_path / "defaults.yaml"
    path.write_text(Path("config/providers/default.yaml").read_text(), encoding="utf-8")
    defaults = load_provider_defaults(path)
    assert defaults.providers.qwen.enabled is False
    assert defaults.providers.qwen.endpoint_authority_receipt_id is None
    assert defaults.providers.qwen.live_shadow is False
    assert defaults.providers.qwen.sdk_retries == 0
    assert not hasattr(defaults.providers.qwen, "endpoint")
