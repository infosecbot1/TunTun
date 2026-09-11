from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from typing import cast
from uuid import NAMESPACE_URL, UUID, uuid4, uuid5

import pytest
import rfc8785
from rfc8785._impl import _Value as Rfc8785Value
from tuntun_contracts.actions import (
    ACTION_RESOURCE_TYPE_BY_NAME,
    ActionBinding,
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
    security_finding_resource_id,
)
from tuntun_contracts.base import Commitment
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.policy import AssuranceLevel, AuthContext
from tuntun_core.services.actions.parameter_binding import ActionParameterBindingVerifier
from tuntun_core.services.actions.provider_registry import (
    PHASE1_DATABASE_LOCAL_ACTIONS,
    PHASE1_EXTERNAL_POST_COMMIT_ACTIONS,
    ActionProviderRegistry,
)
from tuntun_core.services.actions.providers.external import (
    EXTERNAL_SERVICE_ACTIONS,
    EXTERNAL_SERVICE_DRAFT_BY_ACTION,
    ExternalActionCommandMapper,
    ExternalActionHandler,
    ExternalActionHandlerRegistry,
    ExternalActionOutput,
    ExternalServiceActionCommand,
    ExternalServiceActionProvider,
    build_external_action_handlers,
    external_service_action_parameters,
    register_phase1_external_action_providers,
)
from tuntun_core.services.data_lifecycle.export import LifecycleExternalActionProvider
from tuntun_core.services.policy.action_registry import ActionRegistry

NOW = datetime(2026, 9, 5, 8, 0, tzinfo=UTC)
KEY = b"x" * 32
KEY_ID = "external-service-test-v1"
CANONICAL_EXTERNAL_REASON = f"{ExternalServiceActionProvider.provider_name}.executed"
HARD_LIMIT_MICROS_SGD = 150_000_000
SHA256 = "a" * 64
COMMIT = "b" * 40
SUPPRESSION_EXPIRES_AT = datetime(2026, 10, 5, 8, 0, tzinfo=UTC)


@dataclass(frozen=True, slots=True)
class _Case:
    draft_type: type
    values: Mapping[str, object]
    parameters: Mapping[str, object]


@dataclass(frozen=True, slots=True)
class _LocalProvider:
    provider_name: str
    action_names: frozenset[str]

    async def execute_in_uow(self, uow: object, proposal: object, auth: object) -> None:
        raise AssertionError("not called")


@dataclass(frozen=True, slots=True)
class _LifecycleProvider:
    provider_name: str = LifecycleExternalActionProvider.provider_name
    action_names: frozenset[str] = LifecycleExternalActionProvider.action_names

    async def execute(self, proposal: object, auth: object) -> None:
        raise AssertionError("not called")


class _ReceiptFactory:
    def __init__(self, *, corrupt: bool = False) -> None:
        self.calls: list[tuple[ValidatedActionProposal, str]] = []
        self.corrupt = corrupt

    def executed(
        self,
        proposal: ValidatedActionProposal,
        *,
        provider_name: str,
    ) -> ActionReceipt:
        self.calls.append((proposal, provider_name))
        proposal_id = uuid4() if self.corrupt else proposal.draft.proposal_id
        return ActionReceipt(
            receipt_id=uuid4(),
            proposal_id=proposal_id,
            household_id=proposal.binding.household_id,
            action_name=proposal.draft.action_name,
            resource_scope=proposal.resource_scope,
            resource_id=proposal.draft.resource_id,
            idempotency_key=proposal.draft.idempotency_key,
            outcome="executed",
            reason_code=f"{provider_name}.executed",
            occurred_at=NOW,
        )


class _HandlerSpy:
    def __init__(
        self,
        action_name: str,
        *,
        output: object | None = None,
    ) -> None:
        self.action_name = action_name
        self.output = (
            ExternalActionOutput(reason_code=CANONICAL_EXTERNAL_REASON)
            if output is None
            else output
        )
        self.calls: list[tuple[ExternalServiceActionCommand, AuthContext]] = []

    async def __call__(
        self,
        command: ExternalServiceActionCommand,
        auth: AuthContext,
    ) -> object:
        if type(command) is not ExternalServiceActionCommand or type(auth) is not AuthContext:
            raise AssertionError("handler received non-exact command/auth")
        self.calls.append((command, auth))
        return self.output


class _Service:
    async def deactivate(self, command: object, auth: object) -> ExternalActionOutput:
        del command, auth
        return ExternalActionOutput(reason_code="privacy.off.executed")

    async def unmute(self, command: object, auth: object) -> ExternalActionOutput:
        del command, auth
        return ExternalActionOutput(reason_code="mute.off.executed")

    async def reachy_gesture(self, command: object, auth: object) -> ExternalActionOutput:
        del command, auth
        return ExternalActionOutput(reason_code="reachy.gesture_test.executed")

    async def offline_prompt(self, command: object, auth: object) -> ExternalActionOutput:
        del command, auth
        return ExternalActionOutput(reason_code="offline.prompt_test.executed")

    async def review(self, command: object, auth: object) -> ExternalActionOutput:
        del command, auth
        return ExternalActionOutput(reason_code="provider.review.executed")

    async def configure(self, command: object, auth: object) -> ExternalActionOutput:
        del command, auth
        return ExternalActionOutput(reason_code="provider.configure.executed")

    async def change(self, command: object, auth: object) -> ExternalActionOutput:
        del command, auth
        return ExternalActionOutput(reason_code="external.change.executed")

    async def add_passkey(self, command: object, auth: object) -> ExternalActionOutput:
        del command, auth
        return ExternalActionOutput(reason_code="credential.passkey.add.executed")

    async def revoke_passkey(self, command: object, auth: object) -> ExternalActionOutput:
        del command, auth
        return ExternalActionOutput(reason_code="credential.passkey.revoke.executed")

    async def change_pin(self, command: object, auth: object) -> ExternalActionOutput:
        del command, auth
        return ExternalActionOutput(reason_code="credential.pin.change.executed")

    async def rotate_recovery(self, command: object, auth: object) -> ExternalActionOutput:
        del command, auth
        return ExternalActionOutput(reason_code="credential.recovery.rotate.executed")

    async def export(self, command: object, auth: object) -> ExternalActionOutput:
        del command, auth
        return ExternalActionOutput(reason_code="audit.export.executed")

    async def verify(self, command: object, auth: object) -> ExternalActionOutput:
        del command, auth
        return ExternalActionOutput(reason_code="external.verify.executed")

    async def create_recovery_key(self, command: object, auth: object) -> ExternalActionOutput:
        del command, auth
        return ExternalActionOutput(reason_code="backup.recovery_key.create.executed")

    async def create(self, command: object, auth: object) -> ExternalActionOutput:
        del command, auth
        return ExternalActionOutput(reason_code="backup.create.executed")

    async def restore(self, command: object, auth: object) -> ExternalActionOutput:
        del command, auth
        return ExternalActionOutput(reason_code="backup.restore.executed")

    async def publish_p1r0(self, command: object, auth: object) -> ExternalActionOutput:
        del command, auth
        return ExternalActionOutput(reason_code="release.p1r0.executed")

    async def accept_latency(self, command: object, auth: object) -> ExternalActionOutput:
        del command, auth
        return ExternalActionOutput(reason_code="release.latency.accept.executed")

    async def review_family_stage(self, command: object, auth: object) -> ExternalActionOutput:
        del command, auth
        return ExternalActionOutput(reason_code="release.family_stage.review.executed")

    async def suppress(self, command: object, auth: object) -> ExternalActionOutput:
        del command, auth
        return ExternalActionOutput(reason_code="security.finding.suppress.executed")


class _SyncService:
    def deactivate(self, command: object, auth: object) -> ExternalActionOutput:
        del command, auth
        return ExternalActionOutput(reason_code="privacy.off.executed")


def test_external_service_partition_is_derived_from_frozen_provider_sets() -> None:
    expected = PHASE1_EXTERNAL_POST_COMMIT_ACTIONS - LifecycleExternalActionProvider.action_names

    assert expected == EXTERNAL_SERVICE_ACTIONS
    assert EXTERNAL_SERVICE_ACTIONS.isdisjoint(LifecycleExternalActionProvider.action_names)
    assert {"memory.export", "profile.export", "profile.delete"}.isdisjoint(
        EXTERNAL_SERVICE_ACTIONS
    )
    assert {
        action_name: _case(action_name).draft_type for action_name in expected
    } == EXTERNAL_SERVICE_DRAFT_BY_ACTION


def test_handler_registry_requires_exact_complete_unique_service_partition() -> None:
    registrations = _registrations()

    registry = ExternalActionHandlerRegistry(registrations)

    assert registry.names == EXTERNAL_SERVICE_ACTIONS
    assert registry.require("privacy.off").draft_type is PrivacyReductionActionDraft
    with pytest.raises(ValueError, match="duplicate_external_action_handler"):
        ExternalActionHandlerRegistry((*registrations, registrations[0]))
    with pytest.raises(RuntimeError, match="external_action_handler_registry_incomplete"):
        ExternalActionHandlerRegistry(registrations[1:])
    extra_spy = _HandlerSpy("memory.export")
    extra = ExternalActionHandler(
        "memory.export",
        PrivacyReductionActionDraft,
        extra_spy.__call__,
    )
    with pytest.raises(RuntimeError, match="external_action_handler_registry_incomplete"):
        ExternalActionHandlerRegistry((*registrations, extra))
    privacy_registration = next(
        registration for registration in registrations if registration.action_name == "privacy.off"
    )
    wrong_draft = replace(privacy_registration, draft_type=ProviderActionDraft)
    with pytest.raises(RuntimeError, match="external_action_handler_draft_mismatch"):
        ExternalActionHandlerRegistry(
            tuple(
                wrong_draft if registration.action_name == "privacy.off" else registration
                for registration in registrations
            )
        )


def test_builder_rejects_missing_or_sync_service_methods_before_registration() -> None:
    services = _service_bundle()
    services["privacy"] = object()
    with pytest.raises(TypeError, match="async external action handler required"):
        build_external_action_handlers(**services)

    services = _service_bundle()
    services["privacy"] = _SyncService()
    with pytest.raises(TypeError, match="async external action handler required"):
        build_external_action_handlers(**services)


def test_final_provider_composition_preserves_lifecycle_replay_and_requires_completion() -> None:
    registry = ActionProviderRegistry()
    registry.register_local(_LocalProvider("local", PHASE1_DATABASE_LOCAL_ACTIONS))
    lifecycle_provider = _LifecycleProvider()
    external_provider = _provider(_spies())

    result = register_phase1_external_action_providers(
        registry,
        ActionRegistry.default(),
        lifecycle_provider,
        external_provider,
    )

    assert result is registry
    assert registry.sealed is True
    for action_name in LifecycleExternalActionProvider.action_names:
        registration = registry.get(action_name)
        assert registration.provider_name == LifecycleExternalActionProvider.provider_name
        assert registration.replay_policy == "idempotent_resume"
    for action_name in EXTERNAL_SERVICE_ACTIONS:
        registration = registry.get(action_name)
        assert registration.provider_name == ExternalServiceActionProvider.provider_name
        assert registration.replay_policy == "deny"

    incomplete = ActionProviderRegistry()
    incomplete.register_local(_LocalProvider("local", PHASE1_DATABASE_LOCAL_ACTIONS))
    with pytest.raises(RuntimeError, match="external_action_handler_registry_incomplete"):
        ExternalServiceActionProvider(
            ExternalActionHandlerRegistry(_registrations()[1:]),
            ExternalActionCommandMapper(ActionParameterBindingVerifier(KEY, key_id=KEY_ID)),
            _ReceiptFactory(),
        )


def test_external_action_command_mapper_requires_exact_parameter_verifier() -> None:
    with pytest.raises(TypeError, match="external action parameter verifier required"):
        ExternalActionCommandMapper(cast(ActionParameterBindingVerifier, None))

    with pytest.raises(TypeError, match="external action parameter verifier required"):
        ExternalActionCommandMapper(cast(ActionParameterBindingVerifier, object()))


@pytest.mark.asyncio
@pytest.mark.parametrize("action_name", sorted(EXTERNAL_SERVICE_ACTIONS))
async def test_provider_dispatches_exact_registered_action_after_parameter_verification(
    action_name: str,
) -> None:
    proposal = _proposal(action_name)
    auth = _auth(proposal)
    spies = _spies()
    provider = _provider(spies)

    receipt = await provider.execute(proposal, auth)

    assert receipt.proposal_id == proposal.draft.proposal_id
    assert receipt.action_name == action_name
    assert receipt.reason_code == CANONICAL_EXTERNAL_REASON
    for candidate_name, spy in spies.items():
        expected_calls = 1 if candidate_name == action_name else 0
        assert len(spy.calls) == expected_calls
    command, called_auth = spies[action_name].calls[0]
    assert called_auth is auth
    assert command.action_name == action_name
    assert command.household_id == proposal.binding.household_id
    assert command.proposal_id == proposal.draft.proposal_id
    assert command.idempotency_key == proposal.draft.idempotency_key
    assert command.resource_type == proposal.draft.resource_type
    assert command.resource_id == proposal.draft.resource_id
    assert command.actor_id == proposal.binding.subject_id
    assert command.parameters == _case(action_name).parameters


@pytest.mark.asyncio
async def test_provider_rejects_handler_reason_rewrite_without_result_or_receipt() -> None:
    proposal = _proposal("budget.change")
    receipts = _ReceiptFactory()
    spies = _spies({"budget.change": ExternalActionOutput(reason_code="budget.change.executed")})
    provider = _provider(
        spies,
        receipts=receipts,
    )

    with pytest.raises(PermissionError, match="external_action_reason_mismatch"):
        await provider.execute(proposal, _auth(proposal))

    assert len(spies["budget.change"].calls) == 1
    assert len(receipts.calls) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("document", "error"),
    (
        ({1: "not-text"}, "external action result document keys must be text"),
        ({"nonfinite": float("nan")}, "external action result document must be JSON compatible"),
        ({"oversized": "x" * 16_384}, "external action result document is too large"),
    ),
)
async def test_provider_rejects_non_json_or_unbounded_result_document(
    document: Mapping[object, object],
    error: str,
) -> None:
    proposal = _proposal("audit.export")
    receipts = _ReceiptFactory()
    spies = _spies(
        {
            "audit.export": ExternalActionOutput(
                reason_code=CANONICAL_EXTERNAL_REASON,
                result_document=cast(Mapping[str, object], document),
                result_media_type="application/json",
                result_filename="audit-export.json",
            )
        }
    )
    provider = _provider(spies, receipts=receipts)

    with pytest.raises((TypeError, ValueError), match=error):
        await provider.execute(proposal, _auth(proposal))

    assert len(spies["audit.export"].calls) == 1
    assert len(receipts.calls) == 1


def test_external_action_output_rejects_non_fixed_result_metadata() -> None:
    with pytest.raises(ValueError, match="external action result media type is invalid"):
        ExternalActionOutput(
            reason_code=CANONICAL_EXTERNAL_REASON,
            result_media_type="text/plain",
        )
    with pytest.raises(ValueError, match="external action result filename is invalid"):
        ExternalActionOutput(
            reason_code=CANONICAL_EXTERNAL_REASON,
            result_filename="",
        )
    with pytest.raises(ValueError, match="external action result filename is invalid"):
        ExternalActionOutput(
            reason_code=CANONICAL_EXTERNAL_REASON,
            result_filename=f"{'x' * 129}.json",
        )


@pytest.mark.asyncio
async def test_provider_result_document_becomes_bounded_immutable_completion_envelope() -> None:
    proposal = _proposal("audit.export")
    auth = _auth(proposal)
    source_document: dict[str, object] = {"verified_from_ordinal": 7}
    spies = _spies(
        {
            "audit.export": ExternalActionOutput(
                reason_code=CANONICAL_EXTERNAL_REASON,
                result_document=source_document,
                result_media_type="application/json",
                result_filename="audit-export.json",
            )
        }
    )
    provider = _provider(spies)

    completion = await provider.execute(proposal, auth)

    assert type(completion).__name__ == "ExternalActionCompletion"
    receipt = completion.receipt
    result = completion.result
    assert receipt.action_name == "audit.export"
    assert receipt.reason_code == CANONICAL_EXTERNAL_REASON
    assert result is not None
    assert result.proposal_id == proposal.draft.proposal_id
    assert result.idempotency_key == proposal.draft.idempotency_key
    assert result.subject_id == auth.subject_id
    assert result.grant_id == auth.grant_id
    assert result.receipt_id == receipt.receipt_id
    assert result.receipt == receipt
    assert result.media_type == "application/json"
    assert result.cache_control == "no-store"
    assert result.filename == "audit-export.json"
    assert result.expires_at == receipt.occurred_at + timedelta(minutes=10)
    assert result.document == {"verified_from_ordinal": 7}

    source_document["verified_from_ordinal"] = 99
    assert result.document == {"verified_from_ordinal": 7}
    with pytest.raises(TypeError):
        result.document["verified_from_ordinal"] = 99  # type: ignore[index]


@pytest.mark.asyncio
async def test_provider_accepts_canonical_receipt_reason_without_result_document() -> None:
    proposal = _proposal("audit.verify")
    auth = _auth(proposal)
    spies = _spies({"audit.verify": ExternalActionOutput(reason_code=CANONICAL_EXTERNAL_REASON)})
    provider = _provider(spies)

    receipt = await provider.execute(proposal, auth)

    assert receipt.action_name == "audit.verify"
    assert receipt.reason_code == CANONICAL_EXTERNAL_REASON


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "mutate",
    (
        lambda proposal: proposal.model_copy(update={"resource_scope": "wrong:scope"}),
        lambda proposal: proposal.model_copy(
            update={
                "binding": proposal.binding.model_copy(update={"action_name": "provider.review"})
            }
        ),
        lambda proposal: _proposal(
            proposal.draft.action_name,
            commitment_parameters={"registered_asset_id": "tampered"},
        ),
    ),
)
async def test_provider_rejects_malformed_or_substituted_scope_before_service_call(
    mutate: Callable[[ValidatedActionProposal], ValidatedActionProposal],
) -> None:
    proposal = _proposal("reachy.gesture_test")
    invalid = mutate(proposal)
    spies = _spies()
    receipts = _ReceiptFactory()
    provider = _provider(spies, receipts=receipts)

    with pytest.raises(
        PermissionError,
        match="action_provider_operation_mismatch|action_binding_mismatch|"
        "action_parameter_commitment_mismatch",
    ):
        await provider.execute(invalid, _auth(proposal))

    assert all(spy.calls == [] for spy in spies.values())
    assert receipts.calls == []


@pytest.mark.asyncio
async def test_provider_rejects_subclassed_draft_before_service_call() -> None:
    class _SubPrivacyReductionDraft(PrivacyReductionActionDraft):
        pass

    proposal = _proposal("privacy.off")
    subclassed = _SubPrivacyReductionDraft.model_validate(proposal.draft.model_dump(mode="python"))
    invalid = proposal.model_copy(update={"draft": subclassed})
    spies = _spies()
    provider = _provider(spies)

    with pytest.raises(PermissionError, match="action_provider_operation_mismatch"):
        await provider.execute(invalid, _auth(proposal))

    assert all(spy.calls == [] for spy in spies.values())


@pytest.mark.asyncio
async def test_provider_rejects_corrupt_handler_output_without_result_or_receipt() -> None:
    proposal = _proposal("provider.review")
    spies = _spies({"provider.review": {"reason_code": "provider.review.executed"}})
    receipts = _ReceiptFactory()
    provider = _provider(spies, receipts=receipts)

    with pytest.raises(PermissionError, match="external_action_output_mismatch"):
        await provider.execute(proposal, _auth(proposal))

    assert len(spies["provider.review"].calls) == 1
    assert receipts.calls == []


@pytest.mark.asyncio
async def test_provider_rejects_corrupt_receipt_without_persisting_result() -> None:
    proposal = _proposal("audit.export")
    provider = _provider(
        _spies(
            {
                "audit.export": ExternalActionOutput(
                    reason_code=CANONICAL_EXTERNAL_REASON,
                )
            }
        ),
        receipts=_ReceiptFactory(corrupt=True),
    )

    with pytest.raises(PermissionError, match="action_receipt_mismatch"):
        await provider.execute(proposal, _auth(proposal))


def _service_bundle() -> dict[str, object]:
    service = _Service()
    return {
        "privacy": service,
        "diagnostics": service,
        "provider_admin": service,
        "budget_admin": service,
        "access": service,
        "credentials": service,
        "audit": service,
        "backups": service,
        "releases": service,
        "findings": service,
    }


def _registrations() -> tuple[ExternalActionHandler, ...]:
    registrations: list[ExternalActionHandler] = []
    for action_name in sorted(EXTERNAL_SERVICE_ACTIONS):
        spy = _HandlerSpy(action_name)
        registrations.append(
            ExternalActionHandler(
                action_name,
                cast(type, _case(action_name).draft_type),
                spy.__call__,
            )
        )
    return tuple(registrations)


def _spies(
    outputs: Mapping[str, object] | None = None,
) -> dict[str, _HandlerSpy]:
    return {
        action_name: _HandlerSpy(
            action_name,
            output=None if outputs is None else outputs.get(action_name),
        )
        for action_name in EXTERNAL_SERVICE_ACTIONS
    }


def _provider(
    spies: Mapping[str, _HandlerSpy],
    *,
    receipts: _ReceiptFactory | None = None,
) -> ExternalServiceActionProvider:
    registrations = tuple(
        ExternalActionHandler(
            action_name,
            cast(type, _case(action_name).draft_type),
            spies[action_name].__call__,
        )
        for action_name in EXTERNAL_SERVICE_ACTIONS
    )
    return ExternalServiceActionProvider(
        ExternalActionHandlerRegistry(registrations),
        ExternalActionCommandMapper(ActionParameterBindingVerifier(KEY, key_id=KEY_ID)),
        _ReceiptFactory() if receipts is None else receipts,
    )


def _proposal(
    action_name: str,
    *,
    commitment_parameters: Mapping[str, object] | None = None,
) -> ValidatedActionProposal:
    case = _case(action_name)
    parameters = case.parameters if commitment_parameters is None else commitment_parameters
    commitment = commit_private(
        KEY,
        KEY_ID,
        "action.parameters",
        rfc8785.dumps(cast(Rfc8785Value, parameters)),
    )
    draft = case.draft_type(
        **dict(case.values),
        parameters_commitment=commitment,
    )
    binding = ActionBinding(
        household_id=uuid4(),
        proposal_id=draft.proposal_id,
        turn_id=uuid4(),
        idempotency_key=draft.idempotency_key,
        action_name=draft.action_name,
        resource_type=draft.resource_type,
        resource_id=draft.resource_id,
        parameter_commitment=draft.parameters_commitment,
        policy_version="phase1-test-v1",
        session_id=uuid4(),
        subject_id=uuid4(),
    )
    return ValidatedActionProposal(
        draft=draft,
        binding=binding,
        resource_scope=_resource_scope(draft.resource_type, draft.resource_id),
        required_assurance="confirmed",
    )


def _auth(proposal: ValidatedActionProposal) -> AuthContext:
    return AuthContext(
        grant_id=uuid4(),
        subject_id=proposal.binding.subject_id,
        binding=proposal.binding,
        assurance=AssuranceLevel.CONFIRMED,
        assurance_source="explicit_confirmation",
        consumed_at=NOW,
    )


def _common(
    action_name: str,
    resource_type: str,
    resource_id: UUID | None,
) -> dict[str, object]:
    return {
        "proposal_id": uuid4(),
        "schema_version": "1.0",
        "action_name": action_name,
        "resource_type": resource_type,
        "resource_id": resource_id,
        "uncertainty_micros": 0,
        "expires_at": NOW + timedelta(minutes=5),
        "idempotency_key": uuid4(),
    }


def _case(action_name: str) -> _Case:
    resource_id = _stable_uuid(action_name, "resource")
    if action_name == "privacy.off":
        return _Case(
            PrivacyReductionActionDraft,
            _common(action_name, "privacy", None) | {"typed_confirmation": "TURN OFF PRIVACY"},
            {"typed_confirmation": "TURN OFF PRIVACY"},
        )
    if action_name == "mute.off":
        return _Case(
            PrivacyReductionActionDraft,
            _common(action_name, "mute", None) | {"typed_confirmation": "UNMUTE"},
            {"typed_confirmation": "UNMUTE"},
        )
    if action_name in {"reachy.gesture_test", "offline.prompt_test"}:
        resource_type = cast(str, ACTION_RESOURCE_TYPE_BY_NAME[action_name])
        return _Case(
            DiagnosticActionDraft,
            _common(action_name, resource_type, resource_id)
            | {"registered_asset_id": f"{action_name}.asset.v1"},
            {"registered_asset_id": f"{action_name}.asset.v1"},
        )
    if action_name == "provider.review":
        return _Case(
            ProviderActionDraft,
            _common(action_name, "provider", None)
            | {"provider": "openai", "expected_provider_version": 3},
            {"expected_provider_version": 3, "provider": "openai"},
        )
    if action_name == "provider.configure":
        review_record_id = _stable_uuid(action_name, "review-record")
        return _Case(
            ProviderActionDraft,
            _common(action_name, "provider", None)
            | {
                "provider": "qwen",
                "enabled": True,
                "review_record_id": review_record_id,
                "expected_provider_version": 3,
            },
            {
                "enabled": True,
                "expected_provider_version": 3,
                "provider": "qwen",
                "review_record_id": str(review_record_id),
            },
        )
    if action_name == "budget.change":
        return _Case(
            ProviderActionDraft,
            _common(action_name, "budget", None)
            | {
                "hard_limit_micros_sgd": HARD_LIMIT_MICROS_SGD,
                "expected_budget_version": 2,
            },
            {
                "expected_budget_version": 2,
                "hard_limit_micros_sgd": HARD_LIMIT_MICROS_SGD,
            },
        )
    if action_name == "access.change":
        return _Case(
            ProviderActionDraft,
            _common(action_name, "access", None)
            | {"access_mode": "lan_https", "expected_access_version": 5},
            {"access_mode": "lan_https", "expected_access_version": 5},
        )
    if action_name == "credential.passkey.add":
        credential_id = _stable_uuid(action_name, "credential")
        ceremony_id = _stable_uuid(action_name, "ceremony")
        return _Case(
            CredentialActionDraft,
            _common(action_name, "credential", credential_id)
            | {
                "credential_id": credential_id,
                "capability": "owner_admin",
                "ceremony_id": ceremony_id,
            },
            {
                "capability": "owner_admin",
                "ceremony_id": str(ceremony_id),
                "credential_id": str(credential_id),
            },
        )
    if action_name == "credential.passkey.revoke":
        credential_id = _stable_uuid(action_name, "credential")
        return _Case(
            CredentialActionDraft,
            _common(action_name, "credential", credential_id)
            | {"credential_id": credential_id, "expected_version": 4},
            {"credential_id": str(credential_id), "expected_version": 4},
        )
    if action_name == "credential.pin.change":
        ceremony_id = _stable_uuid(action_name, "ceremony")
        return _Case(
            CredentialActionDraft,
            _common(action_name, "credential", None)
            | {"ceremony_id": ceremony_id, "expected_version": 4},
            {"ceremony_id": str(ceremony_id), "expected_version": 4},
        )
    if action_name == "credential.recovery.rotate":
        return _Case(
            CredentialActionDraft,
            _common(action_name, "credential", None) | {"expected_version": 4},
            {"expected_version": 4},
        )
    if action_name in {"audit.export", "audit.verify"}:
        return _Case(
            AuditActionDraft,
            _common(action_name, "audit", None) | {"from_ordinal": 7},
            {"from_ordinal": 7},
        )
    if action_name == "backup.recovery_key.create":
        return _Case(
            BackupActionDraft,
            _common(action_name, "backup", None) | {"recipient_key_id": "owner-key-v1"},
            {"recipient_key_id": "owner-key-v1"},
        )
    if action_name == "backup.create":
        backup_id = _stable_uuid(action_name, "backup")
        return _Case(
            BackupActionDraft,
            _common(action_name, "backup", backup_id)
            | {"backup_id": backup_id, "recipient_key_id": "owner-key-v1"},
            {"backup_id": str(backup_id), "recipient_key_id": "owner-key-v1"},
        )
    if action_name in {"backup.verify", "backup.restore"}:
        backup_id = _stable_uuid(action_name, "backup")
        return _Case(
            BackupActionDraft,
            _common(action_name, "backup", backup_id)
            | {"backup_id": backup_id, "manifest_sha256": SHA256},
            {"backup_id": str(backup_id), "manifest_sha256": SHA256},
        )
    if action_name == "release.p1r0":
        evidence_commitment = _fixed_commitment("release-evidence-v1")
        return _Case(
            ReleaseP1R0ActionDraft,
            _common(action_name, "release_candidate", None)
            | {
                "candidate_version": "p1-r0",
                "candidate_commit": COMMIT,
                "evidence_commitment": evidence_commitment,
            },
            {
                "candidate_commit": COMMIT,
                "candidate_version": "p1-r0",
                "evidence_commitment": evidence_commitment.model_dump(mode="json"),
                "expires_at": (NOW + timedelta(minutes=5)).isoformat().replace("+00:00", "Z"),
            },
        )
    if action_name == "release.latency.accept":
        run_id = _stable_uuid(action_name, "run")
        return _Case(
            LatencyDeviationActionDraft,
            _common(action_name, "soak_run", run_id)
            | {
                "candidate_version": "p1-r0",
                "candidate_commit": COMMIT,
                "run_id": run_id,
                "metric": "first_audio_p95_ms",
                "observed_ms": 1100,
                "limit_ms": 1000,
                "release_notes_sha256": SHA256,
            },
            {
                "candidate_commit": COMMIT,
                "candidate_version": "p1-r0",
                "expires_at": "2026-09-05T08:05:00Z",
                "limit_ms": 1000,
                "metric": "first_audio_p95_ms",
                "observed_ms": 1100,
                "release_notes_sha256": SHA256,
                "run_id": str(run_id),
            },
        )
    if action_name == "release.family_stage.review":
        return _Case(
            FamilyStageReviewActionDraft,
            _common(action_name, "family_stage", None)
            | {
                "candidate_version": "p1-r0",
                "candidate_commit": COMMIT,
                "reviewed_stage_sha256": SHA256,
                "decision": "proceed",
            },
            {
                "candidate_commit": COMMIT,
                "candidate_version": "p1-r0",
                "decision": "proceed",
                "expires_at": (NOW + timedelta(minutes=5)).isoformat().replace("+00:00", "Z"),
                "reviewed_stage_sha256": SHA256,
            },
        )
    if action_name == "security.finding.suppress":
        finding_id = "finding-001"
        return _Case(
            SecurityFindingActionDraft,
            _common(
                action_name,
                "security_finding",
                security_finding_resource_id(finding_id),
            )
            | {
                "finding_id": finding_id,
                "finding_fingerprint": SHA256,
                "finding_code": "TUNTUN-CRITICAL-001",
                "finding_severity": "critical",
                "candidate_version": "p1-r0",
                "candidate_commit": COMMIT,
                "security_policy_version": "1.0",
                "suppression_issued_at": NOW,
                "suppression_expires_at": SUPPRESSION_EXPIRES_AT,
            },
            {
                "candidate_commit": COMMIT,
                "candidate_version": "p1-r0",
                "finding_code": "TUNTUN-CRITICAL-001",
                "finding_fingerprint": SHA256,
                "finding_id": "finding-001",
                "finding_severity": "critical",
                "security_policy_version": "1.0",
                "suppression_expires_at": "2026-10-05T08:00:00Z",
                "suppression_issued_at": NOW.isoformat().replace("+00:00", "Z"),
            },
        )
    raise AssertionError(f"unhandled external service action: {action_name}")


def _resource_scope(resource_type: str, resource_id: UUID | None) -> str:
    return f"{resource_type}:{'singleton' if resource_id is None else resource_id}"


def _stable_uuid(action_name: str, label: str) -> UUID:
    return uuid5(NAMESPACE_URL, f"https://tuntun.test/{action_name}/{label}")


def _fixed_commitment(key_id: str) -> Commitment:
    return Commitment(
        algorithm="HMAC-SHA-256",
        key_id=key_id,
        value_b64="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
    )


def test_test_fixture_parameters_are_independent_of_production_mapper() -> None:
    for action_name in EXTERNAL_SERVICE_ACTIONS:
        proposal = _proposal(action_name)
        assert external_service_action_parameters(proposal.draft) == _case(action_name).parameters
