from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Literal, Protocol
from uuid import UUID, uuid4

from pydantic import ValidationError
from tuntun_contracts.actions import (
    ActionBinding,
    ActionReceipt,
    MemoryActionDraft,
    ProfileActionDraft,
    ValidatedActionProposal,
)
from tuntun_contracts.policy import AuthContext
from tuntun_core.services.actions.parameter_binding import (
    ActionBindingVerifier,
    ActionParameterBindingVerifier,
)
from tuntun_core.services.actions.providers.timer import ActionReceiptFactoryPort

from .deletion import (
    ProfileDeletionCommand,
    ProfileDeletionOutcome,
    profile_delete_parameters,
)

ExportFormat = Literal["json"]


@dataclass(frozen=True, slots=True)
class MemoryExportCommand:
    household_id: UUID
    proposal_id: UUID
    idempotency_key: UUID
    subject_id: UUID
    memory_id: UUID
    expected_version: int
    export_format: ExportFormat
    binding: ActionBinding

    def __post_init__(self) -> None:
        if self.expected_version < 1:
            raise ValueError("memory export expected version must be positive")


@dataclass(frozen=True, slots=True)
class ProfileExportCommand:
    household_id: UUID
    proposal_id: UUID
    idempotency_key: UUID
    profile_id: UUID
    expected_version: int
    binding: ActionBinding

    def __post_init__(self) -> None:
        if self.expected_version < 1:
            raise ValueError("profile export expected version must be positive")


@dataclass(frozen=True, slots=True)
class MemoryExportAuthorization:
    may_decrypt_body: bool


@dataclass(frozen=True, slots=True)
class ActionResult:
    proposal_id: UUID
    media_type: str
    cache_control: Literal["no-store"]
    document: Mapping[str, object]
    expires_at: datetime
    memory_id: UUID | None = None
    memory_version: int | None = None
    profile_id: UUID | None = None
    result_id: UUID = field(default_factory=uuid4)

    def __post_init__(self) -> None:
        if self.cache_control != "no-store":
            raise ValueError("action result cache control must be no-store")
        if not self.media_type:
            raise ValueError("action result media type is required")


class ClockPort(Protocol):
    def now(self) -> datetime: ...


class MemoryExportRepositoryPort(Protocol):
    async def get_exact_scoped(
        self,
        *,
        household_id: UUID,
        subject_id: UUID,
        memory_id: UUID,
        expected_version: int,
    ) -> object: ...


class MemoryProjectionPolicyPort(Protocol):
    async def authorize_encrypted_metadata(
        self,
        encrypted: object,
        auth: AuthContext,
    ) -> MemoryExportAuthorization: ...


class MemoryBodyDecryptorPort(Protocol):
    async def decrypt_exact(
        self,
        encrypted: object,
        memory_id: UUID,
        expected_version: int,
    ) -> object: ...


class ActionResultStorePort(Protocol):
    async def publish_once(self, result: ActionResult) -> ActionResult: ...


class ProfileExportSourcePort(Protocol):
    async def export_profile(
        self,
        profile_id: UUID,
        expected_version: int,
        auth: AuthContext,
    ) -> Mapping[str, object]: ...


class ProfileDeletionServicePort(Protocol):
    async def delete_or_resume(
        self,
        command: ProfileDeletionCommand,
        auth: AuthContext,
    ) -> ProfileDeletionOutcome: ...


class LifecycleActionCommandMapper:
    def __init__(
        self,
        parameter_verifier: ActionParameterBindingVerifier | None = None,
    ) -> None:
        self._binding_verifier = ActionBindingVerifier()
        self._parameter_verifier = parameter_verifier

    def memory_export(
        self,
        draft: object,
        binding: ActionBinding,
    ) -> MemoryExportCommand:
        if type(draft) is not MemoryActionDraft or draft.action_name != "memory.export":
            raise PermissionError("action_provider_operation_mismatch")
        if (
            draft.memory_id is None
            or draft.expected_version is None
            or draft.export_format != "json"
        ):
            raise PermissionError("action_provider_operation_mismatch")
        command = MemoryExportCommand(
            household_id=binding.household_id,
            proposal_id=draft.proposal_id,
            idempotency_key=draft.idempotency_key,
            subject_id=draft.subject_id,
            memory_id=draft.memory_id,
            expected_version=draft.expected_version,
            export_format=draft.export_format,
            binding=binding,
        )
        self._require_memory_export_binding(command, actor_id=binding.subject_id)
        return command

    def profile_export(
        self,
        draft: object,
        binding: ActionBinding,
    ) -> ProfileExportCommand:
        if type(draft) is not ProfileActionDraft or draft.action_name != "profile.export":
            raise PermissionError("action_provider_operation_mismatch")
        if draft.expected_version is None:
            raise PermissionError("action_provider_operation_mismatch")
        command = ProfileExportCommand(
            household_id=binding.household_id,
            proposal_id=draft.proposal_id,
            idempotency_key=draft.idempotency_key,
            profile_id=draft.subject_id,
            expected_version=draft.expected_version,
            binding=binding,
        )
        self._require_profile_export_binding(command, actor_id=binding.subject_id)
        return command

    def profile_delete(
        self,
        draft: object,
        binding: ActionBinding,
    ) -> ProfileDeletionCommand:
        if type(draft) is not ProfileActionDraft or draft.action_name != "profile.delete":
            raise PermissionError("action_provider_operation_mismatch")
        if draft.expected_version is None:
            raise PermissionError("action_provider_operation_mismatch")
        command = ProfileDeletionCommand(
            household_id=binding.household_id,
            proposal_id=draft.proposal_id,
            idempotency_key=draft.idempotency_key,
            profile_id=draft.subject_id,
            expected_version=draft.expected_version,
            binding=binding,
        )
        self._require_profile_delete_binding(command, actor_id=binding.subject_id)
        return command

    def lifecycle(
        self,
        draft: object,
        binding: ActionBinding,
    ) -> MemoryExportCommand | ProfileExportCommand | ProfileDeletionCommand:
        if type(draft) is MemoryActionDraft and draft.action_name == "memory.export":
            return self.memory_export(draft, binding)
        if type(draft) is ProfileActionDraft and draft.action_name == "profile.export":
            return self.profile_export(draft, binding)
        if type(draft) is ProfileActionDraft and draft.action_name == "profile.delete":
            return self.profile_delete(draft, binding)
        raise PermissionError("action_provider_operation_mismatch")

    def _require_memory_export_binding(
        self,
        command: MemoryExportCommand,
        *,
        actor_id: UUID | None,
    ) -> None:
        self._binding_verifier.require_parts(
            command.binding,
            household_id=command.household_id,
            proposal_id=command.proposal_id,
            turn_id=command.binding.turn_id,
            idempotency_key=command.idempotency_key,
            action_name="memory.export",
            resource_type="memory",
            resource_id=command.memory_id,
            parameter_commitment=command.binding.parameter_commitment,
            policy_version=command.binding.policy_version,
            session_id=command.binding.session_id,
            subject_id=actor_id,
        )
        if self._parameter_verifier is not None:
            self._parameter_verifier.require(
                command.binding,
                action_name="memory.export",
                resource_type="memory",
                resource_id=command.memory_id,
                actor_id=actor_id,
                parameters=memory_export_parameters(
                    subject_id=command.subject_id,
                    memory_id=command.memory_id,
                    expected_version=command.expected_version,
                    export_format=command.export_format,
                ),
            )

    def _require_profile_export_binding(
        self,
        command: ProfileExportCommand,
        *,
        actor_id: UUID | None,
    ) -> None:
        self._binding_verifier.require_parts(
            command.binding,
            household_id=command.household_id,
            proposal_id=command.proposal_id,
            turn_id=command.binding.turn_id,
            idempotency_key=command.idempotency_key,
            action_name="profile.export",
            resource_type="profile",
            resource_id=command.profile_id,
            parameter_commitment=command.binding.parameter_commitment,
            policy_version=command.binding.policy_version,
            session_id=command.binding.session_id,
            subject_id=actor_id,
        )
        if self._parameter_verifier is not None:
            self._parameter_verifier.require(
                command.binding,
                action_name="profile.export",
                resource_type="profile",
                resource_id=command.profile_id,
                actor_id=actor_id,
                parameters=profile_export_parameters(
                    profile_id=command.profile_id,
                    expected_version=command.expected_version,
                ),
            )

    def _require_profile_delete_binding(
        self,
        command: ProfileDeletionCommand,
        *,
        actor_id: UUID | None,
    ) -> None:
        self._binding_verifier.require_parts(
            command.binding,
            household_id=command.household_id,
            proposal_id=command.proposal_id,
            turn_id=command.binding.turn_id,
            idempotency_key=command.idempotency_key,
            action_name="profile.delete",
            resource_type="profile",
            resource_id=command.profile_id,
            parameter_commitment=command.binding.parameter_commitment,
            policy_version=command.binding.policy_version,
            session_id=command.binding.session_id,
            subject_id=actor_id,
        )
        if self._parameter_verifier is not None:
            self._parameter_verifier.require(
                command.binding,
                action_name="profile.delete",
                resource_type="profile",
                resource_id=command.profile_id,
                actor_id=actor_id,
                parameters=profile_delete_parameters(
                    profile_id=command.profile_id,
                    expected_version=command.expected_version,
                ),
            )


class MemoryExportService:
    def __init__(
        self,
        *,
        memories: MemoryExportRepositoryPort,
        projection_policy: MemoryProjectionPolicyPort,
        decryptor: MemoryBodyDecryptorPort,
        action_results: ActionResultStorePort,
        binding_verifier: ActionBindingVerifier,
        parameter_verifier: ActionParameterBindingVerifier | None,
        clock: ClockPort,
    ) -> None:
        self._memories = memories
        self._projection_policy = projection_policy
        self._decryptor = decryptor
        self._action_results = action_results
        self._binding_verifier = binding_verifier
        self._parameter_verifier = parameter_verifier
        self._clock = clock

    async def create_one(
        self,
        command: MemoryExportCommand,
        auth: AuthContext,
    ) -> ActionResult:
        self._require_authorized(command, auth)
        encrypted = await self._memories.get_exact_scoped(
            household_id=command.household_id,
            subject_id=command.subject_id,
            memory_id=command.memory_id,
            expected_version=command.expected_version,
        )
        authorization = await self._projection_policy.authorize_encrypted_metadata(
            encrypted,
            auth,
        )
        if (
            type(authorization) is not MemoryExportAuthorization
            or not authorization.may_decrypt_body
        ):
            raise PermissionError("memory_export_not_authorized")
        body = await self._decryptor.decrypt_exact(
            encrypted,
            command.memory_id,
            command.expected_version,
        )
        return await self._action_results.publish_once(
            ActionResult(
                proposal_id=command.proposal_id,
                media_type="application/json",
                cache_control="no-store",
                document=_one_memory_document(encrypted, body),
                expires_at=self._clock.now() + timedelta(minutes=10),
                memory_id=command.memory_id,
                memory_version=command.expected_version,
            )
        )

    def _require_authorized(
        self,
        command: MemoryExportCommand,
        auth: AuthContext,
    ) -> None:
        if type(command) is not MemoryExportCommand or type(auth) is not AuthContext:
            raise TypeError("memory export requires exact command and auth values")
        self._binding_verifier.require_exact(command.binding, auth.binding)
        LifecycleActionCommandMapper(self._parameter_verifier)._require_memory_export_binding(
            command,
            actor_id=auth.subject_id,
        )


class ProfileExportService:
    def __init__(
        self,
        *,
        profiles: ProfileExportSourcePort,
        action_results: ActionResultStorePort,
        binding_verifier: ActionBindingVerifier,
        parameter_verifier: ActionParameterBindingVerifier | None,
        clock: ClockPort,
    ) -> None:
        self._profiles = profiles
        self._action_results = action_results
        self._binding_verifier = binding_verifier
        self._parameter_verifier = parameter_verifier
        self._clock = clock

    async def create(
        self,
        command: ProfileExportCommand,
        auth: AuthContext,
    ) -> ActionResult:
        self._require_authorized(command, auth)
        document = dict(
            await self._profiles.export_profile(
                command.profile_id,
                command.expected_version,
                auth,
            )
        )
        for key in (
            "provider_credentials",
            "tls_private_keys",
            "passkey_private_keys",
            "recovery_private_key",
        ):
            document[key] = None
        return await self._action_results.publish_once(
            ActionResult(
                proposal_id=command.proposal_id,
                media_type="application/json",
                cache_control="no-store",
                document=document,
                expires_at=self._clock.now() + timedelta(minutes=10),
                profile_id=command.profile_id,
            )
        )

    def _require_authorized(
        self,
        command: ProfileExportCommand,
        auth: AuthContext,
    ) -> None:
        if type(command) is not ProfileExportCommand or type(auth) is not AuthContext:
            raise TypeError("profile export requires exact command and auth values")
        self._binding_verifier.require_exact(command.binding, auth.binding)
        LifecycleActionCommandMapper(self._parameter_verifier)._require_profile_export_binding(
            command,
            actor_id=auth.subject_id,
        )


class LifecycleExternalActionProvider:
    provider_name = "lifecycle"
    action_names = frozenset({"memory.export", "profile.export", "profile.delete"})

    def __init__(
        self,
        *,
        memory_exports: MemoryExportService,
        profile_exports: ProfileExportService,
        profile_deletions: ProfileDeletionServicePort,
        command_mapper: LifecycleActionCommandMapper,
        receipts: ActionReceiptFactoryPort,
    ) -> None:
        self._memory_exports = memory_exports
        self._profile_exports = profile_exports
        self._profile_deletions = profile_deletions
        self._command_mapper = command_mapper
        self._receipts = receipts

    async def execute(
        self,
        proposal: ValidatedActionProposal,
        auth: AuthContext,
    ) -> ActionReceipt:
        closed = self._require_closed_operation(proposal)
        command = self._command_mapper.lifecycle(closed.draft, closed.binding)
        if type(command) is MemoryExportCommand:
            await self._memory_exports.create_one(command, auth)
        elif type(command) is ProfileExportCommand:
            await self._profile_exports.create(command, auth)
        elif type(command) is ProfileDeletionCommand:
            await self._profile_deletions.delete_or_resume(command, auth)
        else:
            raise PermissionError("action_provider_operation_mismatch")
        return self._receipts.executed(closed, provider_name=self.provider_name)

    @staticmethod
    def _require_closed_operation(
        proposal: ValidatedActionProposal,
    ) -> ValidatedActionProposal:
        if type(proposal) is not ValidatedActionProposal:
            raise PermissionError("action_provider_operation_mismatch")
        try:
            closed = ValidatedActionProposal.model_validate(
                proposal.model_dump(mode="python"),
                strict=True,
            )
        except (TypeError, ValueError, ValidationError) as exc:
            raise PermissionError("action_provider_operation_mismatch") from exc
        draft = closed.draft
        if draft.action_name not in LifecycleExternalActionProvider.action_names:
            raise PermissionError("action_provider_operation_mismatch")
        if (
            draft.action_name == "memory.export"
            and type(draft) is not MemoryActionDraft
            or draft.action_name in {"profile.export", "profile.delete"}
            and type(draft) is not ProfileActionDraft
        ):
            raise PermissionError("action_provider_operation_mismatch")
        resource_suffix = "singleton" if draft.resource_id is None else str(draft.resource_id)
        if closed.resource_scope != f"{draft.resource_type}:{resource_suffix}":
            raise PermissionError("action_provider_operation_mismatch")
        return closed


def memory_export_parameters(
    *,
    subject_id: UUID,
    memory_id: UUID,
    expected_version: int,
    export_format: ExportFormat,
) -> dict[str, object]:
    return {
        "expected_version": expected_version,
        "export_format": export_format,
        "memory_id": str(memory_id),
        "subject_id": str(subject_id),
    }


def profile_export_parameters(
    *,
    profile_id: UUID,
    expected_version: int,
) -> dict[str, object]:
    return {
        "expected_version": expected_version,
        "subject_id": str(profile_id),
    }


def _one_memory_document(encrypted: object, body: object) -> Mapping[str, object]:
    return {
        "memories": (
            {
                "memory_id": str(_attribute(encrypted, "memory_id")),
                "version": _attribute(encrypted, "version"),
                "kind": _enum_value(_attribute(body, "kind")),
                "audience": _enum_value(_attribute(encrypted, "audience")),
                "sensitivity": _enum_value(_attribute(encrypted, "sensitivity")),
                "content": _model_document(body),
            },
        )
    }


def _model_document(value: object) -> object:
    model_dump = getattr(value, "model_dump", None)
    if callable(model_dump):
        return model_dump(mode="json")
    return value


def _attribute(value: object, name: str) -> object:
    return getattr(value, name)


def _enum_value(value: object) -> object:
    if isinstance(value, Enum):
        return value.value
    return value


__all__ = [
    "ActionResult",
    "LifecycleActionCommandMapper",
    "LifecycleExternalActionProvider",
    "MemoryExportAuthorization",
    "MemoryExportCommand",
    "MemoryExportService",
    "ProfileExportCommand",
    "ProfileExportService",
    "memory_export_parameters",
    "profile_delete_parameters",
    "profile_export_parameters",
]
