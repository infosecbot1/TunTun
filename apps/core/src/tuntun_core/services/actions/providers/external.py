from __future__ import annotations

import inspect
import json
from collections.abc import Awaitable, Callable, Iterable, Mapping
from dataclasses import dataclass
from datetime import timedelta
from types import MappingProxyType
from typing import Literal, Protocol, cast, get_args
from uuid import UUID

from pydantic import BaseModel, ValidationError
from tuntun_contracts.actions import (
    ACTION_RESOURCE_TYPE_BY_NAME,
    ActionBinding,
    ActionDraftBase,
    ActionProposalDraft,
    ActionReceipt,
    AuditActionDraft,
    BackupActionDraft,
    CredentialActionDraft,
    DiagnosticActionDraft,
    FamilyStageReviewActionDraft,
    LatencyDeviationActionDraft,
    PrivacyReductionActionDraft,
    ProviderActionDraft,
    ReleaseP1R0ActionDraft,
    SecurityFindingActionDraft,
    ValidatedActionProposal,
)
from tuntun_contracts.policy import AuthContext
from tuntun_core.services.actions.executor import ExternalActionCompletion
from tuntun_core.services.actions.parameter_binding import (
    ActionBindingVerifier,
    ActionParameterBindingVerifier,
)
from tuntun_core.services.actions.provider_registry import (
    PHASE1_EXTERNAL_POST_COMMIT_ACTIONS,
    ActionProviderRegistry,
)
from tuntun_core.services.actions.receipts import ActionReceiptValidator
from tuntun_core.services.data_lifecycle.export import ActionResult, LifecycleExternalActionProvider

LIFECYCLE_EXTERNAL_ACTIONS = LifecycleExternalActionProvider.action_names
EXTERNAL_SERVICE_ACTIONS = PHASE1_EXTERNAL_POST_COMMIT_ACTIONS - LIFECYCLE_EXTERNAL_ACTIONS
_EXTERNAL_RESULT_TTL = timedelta(minutes=10)
_EXTERNAL_RESULT_MEDIA_TYPE = "application/json"
_MAX_EXTERNAL_RESULT_DOCUMENT_BYTES = 16_384
_MAX_EXTERNAL_RESULT_FILENAME_CHARS = 128

if not LIFECYCLE_EXTERNAL_ACTIONS <= PHASE1_EXTERNAL_POST_COMMIT_ACTIONS:
    raise RuntimeError("lifecycle external actions differ from the Phase 1 partition")


def _closed_draft_adapters() -> Mapping[str, type[ActionDraftBase]]:
    annotated_union = get_args(ActionProposalDraft)[0]
    result: dict[str, type[ActionDraftBase]] = {}
    for candidate in get_args(annotated_union):
        if (
            not isinstance(candidate, type)
            or not issubclass(candidate, BaseModel)
            or not issubclass(candidate, ActionDraftBase)
        ):
            raise RuntimeError("action proposal union contains a non-draft member")
        action_names = get_args(candidate.model_fields["action_name"].annotation)
        if not action_names:
            raise RuntimeError("action proposal model has no literal action names")
        for action_name in action_names:
            if type(action_name) is not str or action_name in result:
                raise RuntimeError("action proposal model mapping is not closed and unique")
            result[action_name] = candidate
    if frozenset(result) != frozenset(ACTION_RESOURCE_TYPE_BY_NAME):
        raise RuntimeError("action resource and draft registries differ")
    return MappingProxyType(result)


_DRAFT_ADAPTERS = _closed_draft_adapters()
EXTERNAL_SERVICE_DRAFT_BY_ACTION: Mapping[str, type[ActionDraftBase]] = MappingProxyType(
    {action_name: _DRAFT_ADAPTERS[action_name] for action_name in EXTERNAL_SERVICE_ACTIONS}
)


class _ActionReceiptFactoryPort(Protocol):
    def executed(
        self,
        proposal: ValidatedActionProposal,
        *,
        provider_name: str,
    ) -> ActionReceipt: ...


class PrivacyAuthorityPort(Protocol):
    def require_open(self) -> None: ...


ExternalActionCallable = Callable[
    ["ExternalServiceActionCommand", AuthContext],
    Awaitable["ExternalActionOutput"],
]


@dataclass(frozen=True, slots=True)
class ExternalActionOutput:
    reason_code: str
    result_document: Mapping[str, object] | None = None
    result_media_type: str = "application/json"
    result_filename: str = "action-result.json"

    def __post_init__(self) -> None:
        if type(self.reason_code) is not str or not 1 <= len(self.reason_code) <= 128:
            raise ValueError("external action output reason code is invalid")
        if self.result_document is not None and not isinstance(self.result_document, Mapping):
            raise TypeError("external action result document must be a mapping")
        if self.result_media_type != _EXTERNAL_RESULT_MEDIA_TYPE:
            raise ValueError("external action result media type is invalid")
        if (
            type(self.result_filename) is not str
            or not 1 <= len(self.result_filename) <= _MAX_EXTERNAL_RESULT_FILENAME_CHARS
        ):
            raise ValueError("external action result filename is invalid")


@dataclass(frozen=True, slots=True)
class ExternalServiceActionCommand:
    action_name: str
    household_id: UUID
    proposal_id: UUID
    idempotency_key: UUID
    resource_type: str
    resource_id: UUID | None
    actor_id: UUID | None
    parameters: Mapping[str, object]
    binding: ActionBinding

    def __post_init__(self) -> None:
        if (
            type(self.action_name) is not str
            or type(self.household_id) is not UUID
            or type(self.proposal_id) is not UUID
            or type(self.idempotency_key) is not UUID
            or type(self.resource_type) is not str
            or (self.resource_id is not None and type(self.resource_id) is not UUID)
            or (self.actor_id is not None and type(self.actor_id) is not UUID)
            or not isinstance(self.parameters, Mapping)
            or type(self.binding) is not ActionBinding
        ):
            raise TypeError("external action command fields must be exact typed values")


@dataclass(frozen=True, slots=True)
class ExternalActionHandler:
    action_name: str
    draft_type: type[ActionDraftBase]
    execute: ExternalActionCallable


class ExternalActionHandlerRegistry:
    def __init__(self, registrations: Iterable[ExternalActionHandler]) -> None:
        items = tuple(registrations)
        by_name: dict[str, ExternalActionHandler] = {}
        for item in items:
            if type(item) is not ExternalActionHandler:
                raise TypeError("external action handler registration must be exact")
            if type(item.action_name) is not str:
                raise RuntimeError("external_action_handler_registry_incomplete")
            if item.action_name in by_name:
                raise ValueError("duplicate_external_action_handler")
            by_name[item.action_name] = item
        if frozenset(by_name) != EXTERNAL_SERVICE_ACTIONS:
            raise RuntimeError("external_action_handler_registry_incomplete")
        for action_name, item in by_name.items():
            if item.draft_type is not EXTERNAL_SERVICE_DRAFT_BY_ACTION[action_name]:
                raise RuntimeError("external_action_handler_draft_mismatch")
            if not _is_async_callable(item.execute):
                raise TypeError("async external action handler required")
        self._by_name = MappingProxyType(by_name)

    @property
    def names(self) -> frozenset[str]:
        return frozenset(self._by_name)

    def require(self, action_name: str) -> ExternalActionHandler:
        if type(action_name) is not str:
            raise PermissionError("action_provider_operation_mismatch")
        handler = self._by_name.get(action_name)
        if handler is None:
            raise PermissionError("action_provider_operation_mismatch")
        return handler


class ExternalActionCommandMapper:
    def __init__(self, parameter_verifier: ActionParameterBindingVerifier) -> None:
        if type(parameter_verifier) is not ActionParameterBindingVerifier:
            raise TypeError("external action parameter verifier required")
        self._binding_verifier = ActionBindingVerifier()
        self._parameter_verifier = parameter_verifier

    def external(
        self,
        draft: object,
        binding: object,
    ) -> ExternalServiceActionCommand:
        if type(binding) is not ActionBinding:
            raise PermissionError("action_provider_operation_mismatch")
        action_name = getattr(draft, "action_name", None)
        if type(action_name) is not str:
            raise PermissionError("action_provider_operation_mismatch")
        expected_draft_type = EXTERNAL_SERVICE_DRAFT_BY_ACTION.get(action_name)
        if expected_draft_type is None or type(draft) is not expected_draft_type:
            raise PermissionError("action_provider_operation_mismatch")
        try:
            closed = expected_draft_type.model_validate(
                draft.model_dump(mode="python"),
                strict=True,
            )
        except (AttributeError, TypeError, ValueError, ValidationError) as exc:
            raise PermissionError("action_provider_operation_mismatch") from exc
        if closed != draft:
            raise PermissionError("action_provider_operation_mismatch")
        parameters = dict(external_service_action_parameters(closed))
        self._binding_verifier.require_parts(
            binding,
            household_id=binding.household_id,
            proposal_id=closed.proposal_id,
            turn_id=binding.turn_id,
            idempotency_key=closed.idempotency_key,
            action_name=action_name,
            resource_type=closed.resource_type,
            resource_id=closed.resource_id,
            parameter_commitment=closed.parameters_commitment,
            policy_version=binding.policy_version,
            session_id=binding.session_id,
            subject_id=binding.subject_id,
        )
        self._parameter_verifier.require(
            binding,
            action_name=action_name,
            resource_type=closed.resource_type,
            resource_id=closed.resource_id,
            actor_id=binding.subject_id,
            parameters=parameters,
        )
        return ExternalServiceActionCommand(
            action_name=action_name,
            household_id=binding.household_id,
            proposal_id=closed.proposal_id,
            idempotency_key=closed.idempotency_key,
            resource_type=closed.resource_type,
            resource_id=closed.resource_id,
            actor_id=binding.subject_id,
            parameters=MappingProxyType(parameters),
            binding=binding,
        )


class ExternalServiceActionProvider:
    provider_name = "phase1_external_services"
    action_names = EXTERNAL_SERVICE_ACTIONS

    def __init__(
        self,
        handlers: ExternalActionHandlerRegistry,
        command_mapper: ExternalActionCommandMapper,
        receipts: _ActionReceiptFactoryPort,
        *,
        privacy_authority: PrivacyAuthorityPort | None = None,
    ) -> None:
        if type(handlers) is not ExternalActionHandlerRegistry:
            raise TypeError("external action handlers must be exact")
        if type(command_mapper) is not ExternalActionCommandMapper:
            raise TypeError("external action command mapper must be exact")
        if handlers.names != self.action_names:
            raise RuntimeError("external_action_handler_registry_incomplete")
        self._handlers = handlers
        self._commands = command_mapper
        self._receipts = receipts
        self._binding_verifier = ActionBindingVerifier()
        self._receipt_validator = ActionReceiptValidator()
        if privacy_authority is not None and not callable(
            getattr(privacy_authority, "require_open", None)
        ):
            raise TypeError("privacy authority must expose require_open")
        self._privacy_authority = privacy_authority

    async def execute(
        self,
        proposal: ValidatedActionProposal,
        auth: AuthContext,
    ) -> ActionReceipt | ExternalActionCompletion:
        closed = self._require_closed_operation(proposal)
        self._require_exact_auth(closed, auth)
        self._require_privacy_open()
        draft = closed.draft
        handler = self._handlers.require(draft.action_name)
        if type(draft) is not handler.draft_type:
            raise PermissionError("action_provider_operation_mismatch")
        command = self._commands.external(draft, closed.binding)
        output = await handler.execute(command, auth)
        self._require_privacy_open()
        if type(output) is not ExternalActionOutput:
            raise PermissionError("external_action_output_mismatch")
        receipt = self._receipt_for_output(closed, output)
        if output.result_document is not None:
            return ExternalActionCompletion(
                receipt=receipt,
                result=self._result_for_output(closed, auth, receipt, output),
            )
        return receipt

    def _receipt_for_output(
        self,
        proposal: ValidatedActionProposal,
        output: ExternalActionOutput,
    ) -> ActionReceipt:
        receipt = self._receipts.executed(proposal, provider_name=self.provider_name)
        if receipt.reason_code != output.reason_code:
            raise PermissionError("external_action_reason_mismatch")
        return self._receipt_validator.require_exact(
            receipt,
            proposal_id=proposal.draft.proposal_id,
            household_id=proposal.binding.household_id,
            action_name=proposal.draft.action_name,
            resource_scope=proposal.resource_scope,
            resource_id=proposal.draft.resource_id,
            idempotency_key=proposal.draft.idempotency_key,
        )

    def _result_for_output(
        self,
        proposal: ValidatedActionProposal,
        auth: AuthContext,
        receipt: ActionReceipt,
        output: ExternalActionOutput,
    ) -> ActionResult:
        if type(auth.subject_id) is not UUID or type(auth.grant_id) is not UUID:
            raise PermissionError("auth_context_mismatch")
        if output.result_document is None:
            raise PermissionError("external_action_result_document_required")
        document = _result_document_snapshot(output.result_document)
        return ActionResult(
            proposal_id=proposal.draft.proposal_id,
            idempotency_key=proposal.draft.idempotency_key,
            subject_id=auth.subject_id,
            grant_id=auth.grant_id,
            receipt_id=receipt.receipt_id,
            receipt=receipt,
            media_type=_EXTERNAL_RESULT_MEDIA_TYPE,
            cache_control="no-store",
            document=document,
            expires_at=receipt.occurred_at + _EXTERNAL_RESULT_TTL,
            filename=output.result_filename,
        )

    def _require_exact_auth(
        self,
        proposal: ValidatedActionProposal,
        auth: object,
    ) -> AuthContext:
        if type(auth) is not AuthContext:
            raise PermissionError("auth_context_mismatch")
        self._binding_verifier.require_exact(proposal.binding, auth.binding)
        if auth.subject_id != proposal.binding.subject_id or type(auth.grant_id) is not UUID:
            raise PermissionError("auth_context_mismatch")
        return auth

    def _require_privacy_open(self) -> None:
        if self._privacy_authority is not None:
            self._privacy_authority.require_open()

    def _require_closed_operation(
        self,
        proposal: object,
    ) -> ValidatedActionProposal:
        if type(proposal) is not ValidatedActionProposal:
            raise PermissionError("action_provider_operation_mismatch")
        draft = proposal.draft
        action_name = getattr(draft, "action_name", None)
        if type(action_name) is not str or action_name not in self.action_names:
            raise PermissionError("action_provider_operation_mismatch")
        handler = self._handlers.require(action_name)
        if type(draft) is not handler.draft_type:
            raise PermissionError("action_provider_operation_mismatch")
        try:
            closed = ValidatedActionProposal.model_validate(
                proposal.model_dump(mode="python"),
                strict=True,
            )
        except (AttributeError, TypeError, ValueError, ValidationError) as exc:
            raise PermissionError("action_provider_operation_mismatch") from exc
        if closed != proposal or type(closed.draft) is not handler.draft_type:
            raise PermissionError("action_provider_operation_mismatch")
        if closed.resource_scope != _resource_scope(closed.draft):
            raise PermissionError("action_provider_operation_mismatch")
        return closed


def external_service_action_parameters(draft: object) -> Mapping[str, object]:
    if type(draft) is PrivacyReductionActionDraft:
        return MappingProxyType({"typed_confirmation": draft.typed_confirmation})
    if type(draft) is DiagnosticActionDraft:
        return MappingProxyType({"registered_asset_id": draft.registered_asset_id})
    if type(draft) is ProviderActionDraft:
        return MappingProxyType(_provider_action_parameters(draft))
    if type(draft) is CredentialActionDraft:
        return MappingProxyType(_credential_action_parameters(draft))
    if type(draft) is AuditActionDraft:
        if draft.from_ordinal is None:
            raise PermissionError("action_provider_operation_mismatch")
        return MappingProxyType({"from_ordinal": draft.from_ordinal})
    if type(draft) is BackupActionDraft:
        return MappingProxyType(_backup_action_parameters(draft))
    if type(draft) is ReleaseP1R0ActionDraft:
        dumped = draft.model_dump(mode="json")
        return MappingProxyType(
            {
                "candidate_commit": dumped["candidate_commit"],
                "candidate_version": dumped["candidate_version"],
                "evidence_commitment": dumped["evidence_commitment"],
            }
        )
    if type(draft) is LatencyDeviationActionDraft:
        dumped = draft.model_dump(mode="json")
        return MappingProxyType(
            {
                "candidate_commit": dumped["candidate_commit"],
                "candidate_version": dumped["candidate_version"],
                "limit_ms": dumped["limit_ms"],
                "metric": dumped["metric"],
                "observed_ms": dumped["observed_ms"],
                "release_notes_sha256": dumped["release_notes_sha256"],
                "run_id": dumped["run_id"],
            }
        )
    if type(draft) is FamilyStageReviewActionDraft:
        dumped = draft.model_dump(mode="json")
        return MappingProxyType(
            {
                "candidate_commit": dumped["candidate_commit"],
                "candidate_version": dumped["candidate_version"],
                "decision": dumped["decision"],
                "reviewed_stage_sha256": dumped["reviewed_stage_sha256"],
            }
        )
    if type(draft) is SecurityFindingActionDraft:
        dumped = draft.model_dump(mode="json")
        return MappingProxyType(
            {
                "candidate_commit": dumped["candidate_commit"],
                "candidate_version": dumped["candidate_version"],
                "finding_code": dumped["finding_code"],
                "finding_fingerprint": dumped["finding_fingerprint"],
                "finding_id": dumped["finding_id"],
                "finding_severity": dumped["finding_severity"],
                "security_policy_version": dumped["security_policy_version"],
                "suppression_expires_at": dumped["suppression_expires_at"],
                "suppression_issued_at": dumped["suppression_issued_at"],
            }
        )
    raise PermissionError("action_provider_operation_mismatch")


def build_external_action_handlers(
    *,
    privacy: object,
    diagnostics: object,
    provider_admin: object,
    budget_admin: object,
    access: object,
    credentials: object,
    audit: object,
    backups: object,
    releases: object,
    findings: object,
) -> ExternalActionHandlerRegistry:
    return ExternalActionHandlerRegistry(
        (
            _handler("privacy.off", PrivacyReductionActionDraft, privacy, "deactivate"),
            _handler("mute.off", PrivacyReductionActionDraft, privacy, "unmute"),
            _handler(
                "reachy.gesture_test",
                DiagnosticActionDraft,
                diagnostics,
                "reachy_gesture",
            ),
            _handler(
                "offline.prompt_test",
                DiagnosticActionDraft,
                diagnostics,
                "offline_prompt",
            ),
            _handler("provider.review", ProviderActionDraft, provider_admin, "review"),
            _handler("provider.configure", ProviderActionDraft, provider_admin, "configure"),
            _handler("budget.change", ProviderActionDraft, budget_admin, "change"),
            _handler("access.change", ProviderActionDraft, access, "change"),
            _handler("credential.passkey.add", CredentialActionDraft, credentials, "add_passkey"),
            _handler(
                "credential.passkey.revoke",
                CredentialActionDraft,
                credentials,
                "revoke_passkey",
            ),
            _handler("credential.pin.change", CredentialActionDraft, credentials, "change_pin"),
            _handler(
                "credential.recovery.rotate",
                CredentialActionDraft,
                credentials,
                "rotate_recovery",
            ),
            _handler("audit.export", AuditActionDraft, audit, "export"),
            _handler("audit.verify", AuditActionDraft, audit, "verify"),
            _handler(
                "backup.recovery_key.create",
                BackupActionDraft,
                backups,
                "create_recovery_key",
            ),
            _handler("backup.create", BackupActionDraft, backups, "create"),
            _handler("backup.verify", BackupActionDraft, backups, "verify"),
            _handler("backup.restore", BackupActionDraft, backups, "restore"),
            _handler("release.p1r0", ReleaseP1R0ActionDraft, releases, "publish_p1r0"),
            _handler(
                "release.latency.accept",
                LatencyDeviationActionDraft,
                releases,
                "accept_latency",
            ),
            _handler(
                "release.family_stage.review",
                FamilyStageReviewActionDraft,
                releases,
                "review_family_stage",
            ),
            _handler(
                "security.finding.suppress",
                SecurityFindingActionDraft,
                findings,
                "suppress",
            ),
        )
    )


def register_phase1_external_action_providers(
    registry: ActionProviderRegistry,
    policy_registry: object,
    lifecycle_export_provider: object,
    external_service_provider: ExternalServiceActionProvider,
) -> ActionProviderRegistry:
    if type(registry) is not ActionProviderRegistry:
        raise TypeError("phase1 action provider registry must be exact")
    if type(external_service_provider) is not ExternalServiceActionProvider:
        raise TypeError("external service action provider must be exact")
    policy_names = getattr(policy_registry, "names", None)
    if not callable(policy_names):
        raise TypeError("phase1 policy registry names are required")
    registry.register_external(lifecycle_export_provider, replay_policy="idempotent_resume")
    registry.register_external(external_service_provider, replay_policy="deny")
    registry.require_phase1_complete(policy_names())
    return registry


def _provider_action_parameters(draft: ProviderActionDraft) -> dict[str, object]:
    dumped = draft.model_dump(mode="json")
    if draft.action_name == "provider.review":
        return {
            "expected_provider_version": dumped["expected_provider_version"],
            "provider": dumped["provider"],
        }
    if draft.action_name == "provider.configure":
        return {
            "enabled": dumped["enabled"],
            "expected_provider_version": dumped["expected_provider_version"],
            "provider": dumped["provider"],
            "review_record_id": dumped["review_record_id"],
        }
    if draft.action_name == "budget.change":
        return {
            "expected_budget_version": dumped["expected_budget_version"],
            "hard_limit_micros_sgd": dumped["hard_limit_micros_sgd"],
        }
    if draft.action_name == "access.change":
        return {
            "access_mode": dumped["access_mode"],
            "expected_access_version": dumped["expected_access_version"],
        }
    raise PermissionError("action_provider_operation_mismatch")


def _credential_action_parameters(draft: CredentialActionDraft) -> dict[str, object]:
    dumped = draft.model_dump(mode="json")
    if draft.action_name == "credential.passkey.add":
        return {
            "capability": dumped["capability"],
            "ceremony_id": dumped["ceremony_id"],
            "credential_id": dumped["credential_id"],
        }
    if draft.action_name == "credential.passkey.revoke":
        return {
            "credential_id": dumped["credential_id"],
            "expected_version": dumped["expected_version"],
        }
    if draft.action_name == "credential.pin.change":
        return {
            "ceremony_id": dumped["ceremony_id"],
            "expected_version": dumped["expected_version"],
        }
    if draft.action_name == "credential.recovery.rotate":
        return {"expected_version": dumped["expected_version"]}
    raise PermissionError("action_provider_operation_mismatch")


def _backup_action_parameters(draft: BackupActionDraft) -> dict[str, object]:
    dumped = draft.model_dump(mode="json")
    if draft.action_name == "backup.recovery_key.create":
        return {"recipient_key_id": dumped["recipient_key_id"]}
    if draft.action_name == "backup.create":
        return {
            "backup_id": dumped["backup_id"],
            "recipient_key_id": dumped["recipient_key_id"],
        }
    if draft.action_name in {"backup.verify", "backup.restore"}:
        return {
            "backup_id": dumped["backup_id"],
            "manifest_sha256": dumped["manifest_sha256"],
        }
    raise PermissionError("action_provider_operation_mismatch")


def _handler(
    action_name: Literal[
        "privacy.off",
        "mute.off",
        "reachy.gesture_test",
        "offline.prompt_test",
        "provider.review",
        "provider.configure",
        "budget.change",
        "access.change",
        "credential.passkey.add",
        "credential.passkey.revoke",
        "credential.pin.change",
        "credential.recovery.rotate",
        "audit.export",
        "audit.verify",
        "backup.recovery_key.create",
        "backup.create",
        "backup.verify",
        "backup.restore",
        "release.p1r0",
        "release.latency.accept",
        "release.family_stage.review",
        "security.finding.suppress",
    ],
    draft_type: type[ActionDraftBase],
    service: object,
    method_name: str,
) -> ExternalActionHandler:
    method = getattr(service, method_name, None)
    if not _is_async_callable(method):
        raise TypeError("async external action handler required")
    return ExternalActionHandler(action_name, draft_type, cast(ExternalActionCallable, method))


def _is_async_callable(value: object) -> bool:
    if not callable(value):
        return False
    return inspect.iscoroutinefunction(value)


def _resource_scope(draft: ActionDraftBase) -> str:
    suffix = "singleton" if draft.resource_id is None else str(draft.resource_id)
    return f"{draft.resource_type}:{suffix}"


def _result_document_snapshot(document: Mapping[str, object]) -> Mapping[str, object]:
    plain = _plain_json_value(document)
    if not isinstance(plain, dict):
        raise TypeError("external action result document must be a JSON object")
    try:
        encoded = json.dumps(
            plain,
            allow_nan=False,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise TypeError("external action result document must be JSON compatible") from exc
    if len(encoded) > _MAX_EXTERNAL_RESULT_DOCUMENT_BYTES:
        raise ValueError("external action result document is too large")
    return cast(Mapping[str, object], _freeze_json_value(plain))


def _plain_json_value(value: object) -> object:
    if type(value) in {str, int, float, bool} or value is None:
        return value
    if isinstance(value, Mapping):
        result: dict[str, object] = {}
        for key, item in value.items():
            if type(key) is not str:
                raise TypeError("external action result document keys must be text")
            result[key] = _plain_json_value(item)
        return result
    if type(value) is tuple:
        return [_plain_json_value(item) for item in cast(tuple[object, ...], value)]
    if type(value) is list:
        return [_plain_json_value(item) for item in cast(list[object], value)]
    raise TypeError("external action result document must be JSON compatible")


def _freeze_json_value(value: object) -> object:
    if isinstance(value, Mapping):
        return MappingProxyType({key: _freeze_json_value(item) for key, item in value.items()})
    if type(value) is list:
        return tuple(_freeze_json_value(item) for item in cast(list[object], value))
    return value


__all__ = [
    "EXTERNAL_SERVICE_ACTIONS",
    "EXTERNAL_SERVICE_DRAFT_BY_ACTION",
    "ExternalActionCommandMapper",
    "ExternalActionHandler",
    "ExternalActionHandlerRegistry",
    "ExternalActionOutput",
    "ExternalServiceActionCommand",
    "ExternalServiceActionProvider",
    "build_external_action_handlers",
    "external_service_action_parameters",
    "register_phase1_external_action_providers",
]
