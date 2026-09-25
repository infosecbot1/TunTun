from __future__ import annotations

import asyncio
import hashlib
import hmac
import secrets
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path
from types import MappingProxyType
from typing import Annotated, Literal, Protocol, Self, cast
from unicodedata import normalize
from uuid import NAMESPACE_URL, UUID, uuid4, uuid5

from pydantic import AwareDatetime, Field, TypeAdapter, ValidationError, model_validator
from tuntun_contracts.actions import (
    ActionBinding,
    ActionReceipt,
    MemoryActionDraft,
    ProfileActionDraft,
    ValidatedActionProposal,
)
from tuntun_contracts.base import (
    JCS_MAX_SAFE_INTEGER,
    ContractModel,
    ContractParseError,
    canonical_mapping_bytes,
)
from tuntun_contracts.memory import MemoryContent
from tuntun_contracts.policy import AuthContext
from tuntun_core.services.actions.claims import ActionExecutionClaim
from tuntun_core.services.actions.completion import ExternalActionCompletion
from tuntun_core.services.actions.parameter_binding import (
    ActionBindingVerifier,
    ActionParameterBindingVerifier,
)
from tuntun_core.services.actions.providers.timer import ActionReceiptFactoryPort

from .backup_format import (
    BackupIdentity,
    BackupKeyBundle,
    BackupManifest,
    BackupRecipient,
    BackupWriter,
    validate_ttbk_archive_bytes,
    verify_ttbk_archive_bytes,
)
from .deletion import (
    ProfileDeletionCommand,
    ProfileDeletionOutcome,
    profile_delete_parameters,
)

ExportFormat = Literal["json"]
_PROFILE_TRANSFER_SECTIONS = ("profile", "persona", "consents", "memories")
_PROFILE_TRANSFER_EXCLUDED_SECRETS = (
    "provider_credentials",
    "tls_private_keys",
    "passkey_private_keys",
    "recovery_private_key",
)
_PROFILE_EXPORT_DOCUMENT_KEYS = frozenset(
    {
        "schema_version",
        "exported_at",
        "profile",
        "persona",
        "consents",
        "memories",
    }
)
_PROFILE_EXPORT_PROFILE_KEYS = frozenset(
    {
        "account_state",
        "created_at",
        "display_label",
        "guardian_id",
        "household_id",
        "profile_class",
        "profile_id",
        "profile_version",
        "updated_at",
    }
)
_PROFILE_EXPORT_ACCOUNT_STATE_KEYS = frozenset(
    {
        "active",
        "active_session_count",
        "admin_sessions",
        "audit_summary",
        "authentication_challenges",
        "authority_generation",
        "backup_summary",
        "biometric_templates",
        "biometric_template_count",
        "challenge_count",
        "credentials",
        "credential_count",
        "enrollment_sessions",
        "enrollment_session_count",
        "export_warnings",
        "guardian_generation",
        "lifecycle_summary",
        "next_reenrollment_reminder_at",
        "provider_summary",
        "timers",
        "timer_count",
    }
)
_PROFILE_EXPORT_PERSONA_KEYS = frozenset({"traits"})
_PROFILE_EXPORT_PERSONA_TRAIT_KEYS = frozenset({"context", "depth", "learning_level", "tone"})
_PROFILE_EXPORT_CONSENT_KEYS = frozenset({"active_receipt_count", "receipts"})
_PROFILE_EXPORT_CONSENT_RECEIPT_KEYS = frozenset(
    {
        "actor_id",
        "created_at",
        "expires_at",
        "granted",
        "guardian_generation",
        "guardian_id",
        "policy_version",
        "purpose",
        "receipt_id",
        "disclosure_version",
    }
)
_PROFILE_EXPORT_SUMMARY_KEYS = frozenset({"available", "count"})
_PROFILE_EXPORT_ENROLLMENT_SESSION_KEYS = frozenset(
    {
        "closed_at",
        "created_at",
        "enrollment_id",
        "expires_at",
        "modality",
        "reenrollment_days",
        "state",
    }
)
_PROFILE_EXPORT_BIOMETRIC_TEMPLATE_KEYS = frozenset(
    {
        "created_at",
        "expires_at",
        "modality",
        "model_version",
        "revoked_at",
        "status",
        "template_id",
    }
)
_PROFILE_EXPORT_CREDENTIAL_KEYS = frozenset(
    {
        "active",
        "authority_generation",
        "capability",
        "created_at",
        "credential_id",
        "factor",
        "failed_attempts",
        "last_failed_at",
        "revoked_at",
        "throttle_until",
        "version",
    }
)
_PROFILE_EXPORT_AUTH_CHALLENGE_KEYS = frozenset(
    {
        "challenge_id",
        "credential_id",
        "expires_at",
        "factor",
        "issued_at",
        "requested_assurance",
        "state",
        "verified_at",
    }
)
_PROFILE_EXPORT_ADMIN_SESSION_KEYS = frozenset(
    {
        "absolute_expires_at",
        "access_mode",
        "admin_session_id",
        "authenticated_at",
        "idle_expires_at",
        "owner_generation",
        "profile_version",
        "revoked_at",
        "session_version",
    }
)
_PROFILE_EXPORT_TIMER_KEYS = frozenset(
    {
        "created_at",
        "due_at",
        "duration_seconds",
        "state",
        "terminal_at",
        "timer_id",
        "version",
    }
)
_PROFILE_EXPORT_MEMORIES_KEYS = frozenset(
    {
        "embedding_summary",
        "records",
        "proposals",
        "redacted_record_count",
        "revision_summary",
    }
)
_PROFILE_EXPORT_MEMORY_RECORD_KEYS = frozenset(
    {
        "audience",
        "body",
        "body_redaction_reason",
        "body_visible",
        "kind",
        "memory_id",
        "sensitivity",
        "valid_until",
        "version",
    }
)
_PROFILE_EXPORT_MEMORY_PROPOSAL_KEYS = frozenset(
    {
        "created_at",
        "expires_at",
        "operation",
        "proposal_id",
        "status",
        "target_memory_id",
    }
)
_PROFILE_EXPORT_MAX_DOCUMENT_BYTES = 1_048_576
ACTION_RESULT_MAX_PAYLOAD_BYTES = 2 << 20
_ACTION_RESULT_MAX_PAYLOAD_BYTES = ACTION_RESULT_MAX_PAYLOAD_BYTES
_PROFILE_EXPORT_SCHEMA = "tuntun.profile-export.v1"
_PROFILE_EXPORT_SCOPE = "whole-profile"
_PROFILE_EXPORT_WARNING_CODE = "owner_export_copy_not_revocable"
_PROFILE_EXPORT_WARNING_TEXT = "Owner-exported profile copies cannot be remotely revoked."
_PROFILE_EXPORT_LOCAL_SLOT_RECIPIENT_ID = "local-slot"
_PROFILE_EXPORT_LOCAL_SLOT_KEY_ID = "local-slot-v1"
_PROFILE_EXPORT_PAYLOAD_ONLY_DESTINATION = Path("profile-export-payload-only.ttbk")
_MEMORY_CONTENT_ADAPTER: TypeAdapter[MemoryContent] = TypeAdapter(MemoryContent)
_PROFILE_DELETION_ACTION_RECEIPT_NAMESPACE = uuid5(
    NAMESPACE_URL,
    "https://tuntun.local/action-receipt/profile-deletion/v1",
)


class ProfileTransferManifest(ContractModel):
    """Closed, content-addressed envelope for profile transfer payloads."""

    schema_version: Literal["tuntun.profile-transfer.v1"]
    profile_id: UUID
    profile_version: Annotated[int, Field(ge=1, le=JCS_MAX_SAFE_INTEGER)]
    exported_at: AwareDatetime
    document_sha256: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    document_bytes: Annotated[int, Field(ge=1, le=1_048_576)]
    sections: Annotated[tuple[str, ...], Field(min_length=1, max_length=4)]
    excluded_secrets: Annotated[tuple[str, ...], Field(min_length=4, max_length=4)]

    @model_validator(mode="after")
    def exact_transfer_surface(self) -> Self:
        if (
            len(self.sections) != len(set(self.sections))
            or any(section not in _PROFILE_TRANSFER_SECTIONS for section in self.sections)
            or self.excluded_secrets != _PROFILE_TRANSFER_EXCLUDED_SECRETS
        ):
            raise ValueError("profile transfer manifest surface invalid")
        return self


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


class PrivacyAuthorityPort(Protocol):
    def require_open(self) -> None: ...


@dataclass(frozen=True, slots=True)
class ActionResultMetadata:
    """Payload-free routing metadata; never an authorization credential."""

    proposal_id: UUID
    household_id: UUID
    idempotency_key: UUID
    subject_id: UUID
    grant_id: UUID
    receipt_id: UUID
    action_name: str
    resource_scope: str
    resource_id: UUID
    profile_id: UUID
    created_at: datetime
    last_seen_at: datetime
    expires_at: datetime

    def __post_init__(self) -> None:
        identities = (
            self.proposal_id,
            self.household_id,
            self.idempotency_key,
            self.subject_id,
            self.grant_id,
            self.receipt_id,
            self.resource_id,
            self.profile_id,
        )
        if any(type(value) is not UUID for value in identities):
            raise TypeError("action result metadata identities must be exact")
        for value, maximum in ((self.action_name, 128), (self.resource_scope, 256)):
            if type(value) is not str or not 1 <= len(value) <= maximum:
                raise ValueError("action result metadata scope invalid")
        for observed_at in (self.created_at, self.last_seen_at, self.expires_at):
            if type(observed_at) is not datetime or observed_at.utcoffset() != timedelta(0):
                raise ValueError("action result metadata times must be UTC")
        if not self.created_at <= self.last_seen_at < self.expires_at:
            raise ValueError("action result metadata lifetime invalid")


@dataclass(frozen=True, slots=True)
class ActionResult:
    proposal_id: UUID
    idempotency_key: UUID
    subject_id: UUID
    media_type: str
    cache_control: Literal["no-store"]
    document: Mapping[str, object]
    expires_at: datetime
    payload: bytes | None = None
    grant_id: UUID | None = None
    receipt_id: UUID | None = None
    receipt: ActionReceipt | None = None
    memory_id: UUID | None = None
    memory_version: int | None = None
    profile_id: UUID | None = None
    filename: str = "action-result.json"
    token: str | None = None
    content_disposition: str | None = None
    result_id: UUID = field(default_factory=uuid4)

    def __post_init__(self) -> None:
        if (
            type(self.proposal_id) is not UUID
            or type(self.idempotency_key) is not UUID
            or type(self.subject_id) is not UUID
        ):
            raise TypeError("action result identity fields require exact UUID values")
        if self.grant_id is not None and type(self.grant_id) is not UUID:
            raise TypeError("action result grant id must be exact UUID when set")
        if self.receipt_id is not None and type(self.receipt_id) is not UUID:
            raise TypeError("action result receipt id must be exact UUID when set")
        if self.receipt is not None:
            if type(self.receipt) is not ActionReceipt:
                raise TypeError("action result receipt must be exact receipt when set")
            if self.receipt_id != self.receipt.receipt_id or not _receipt_matches_result(
                self.receipt,
                self,
            ):
                raise ValueError("action result receipt binding mismatch")
        if self.cache_control != "no-store":
            raise ValueError("action result cache control must be no-store")
        if not self.media_type:
            raise ValueError("action result media type is required")
        if self.payload is not None:
            if (
                type(self.payload) is not bytes
                or not 1 <= len(self.payload) <= _ACTION_RESULT_MAX_PAYLOAD_BYTES
            ):
                raise ValueError("action result payload size is invalid")
            if self.media_type != "application/octet-stream":
                raise ValueError("action result payload requires octet-stream media type")
        elif self.media_type == "application/octet-stream":
            raise ValueError("octet-stream action result requires a payload")
        if (
            type(self.expires_at) is not datetime
            or self.expires_at.tzinfo is None
            or self.expires_at.utcoffset() is None
        ):
            raise ValueError("action result expiry must be timezone-aware")
        if type(self.filename) is not str or not self.filename:
            raise ValueError("action result filename is required")


ActionResultState = Literal["available", "consumed", "cancelled", "expired"]
TerminalActionResultState = Literal["consumed", "cancelled", "expired"]


@dataclass(frozen=True, slots=True)
class _ActionResultTombstone:
    proposal_id: UUID
    idempotency_key: UUID
    result_id: UUID
    subject_id: UUID
    grant_id: UUID | None
    receipt_id: UUID | None
    state: TerminalActionResultState
    expires_at: datetime


@dataclass(frozen=True, slots=True)
class _StoredActionResult:
    result: ActionResult | None
    state: ActionResultState
    tombstone: _ActionResultTombstone | None = None


def _opaque_result_token() -> str:
    return secrets.token_urlsafe(32)


def _receipt_matches_result(receipt: ActionReceipt | None, result: ActionResult) -> bool:
    if type(receipt) is not ActionReceipt:
        return False
    if (
        receipt.receipt_id != result.receipt_id
        or receipt.proposal_id != result.proposal_id
        or receipt.idempotency_key != result.idempotency_key
        or receipt.outcome != "executed"
    ):
        return False
    if result.memory_id is not None:
        return (
            receipt.action_name == "memory.export"
            and receipt.resource_id == result.memory_id
            and receipt.resource_scope == f"memory:{result.memory_id}"
        )
    if result.profile_id is not None:
        return (
            receipt.action_name == "profile.export"
            and receipt.resource_id == result.profile_id
            and receipt.resource_scope == f"profile:{result.profile_id}"
        )
    return True


class OneTimeActionResultStore:
    def __init__(
        self,
        *,
        clock: ClockPort,
        token_factory: Callable[[], str] = _opaque_result_token,
        tombstone_limit: int = 1024,
    ) -> None:
        if type(tombstone_limit) is not int or tombstone_limit < 1:
            raise ValueError("action result tombstone limit must be positive")
        self._clock = clock
        self._token_factory = token_factory
        self._tombstone_limit = tombstone_limit
        self._lock = asyncio.Lock()
        self._tokens_by_proposal: dict[UUID, str] = {}
        self._entries_by_token: dict[str, _StoredActionResult] = {}
        self._proposal_tombstones: dict[UUID, _ActionResultTombstone] = {}
        self._terminal_tokens: list[str] = []

    async def publish_once(self, result: ActionResult) -> ActionResult:
        if type(result) is not ActionResult:
            raise TypeError("action result store requires exact action result")
        async with self._lock:
            tombstone = self._proposal_tombstones.get(result.proposal_id)
            if tombstone is not None:
                raise PermissionError(f"action_result_{tombstone.state}")
            existing_token = self._tokens_by_proposal.get(result.proposal_id)
            if existing_token is not None:
                existing_entry = self._entry_for_token(existing_token)
                existing_entry = self._expire_if_due(existing_token, existing_entry)
                if existing_entry.state != "available":
                    raise PermissionError(f"action_result_{existing_entry.state}")
                existing_result = existing_entry.result
                if existing_result is None:
                    raise PermissionError("action_result_token_unknown")
                return existing_result
            token = self._new_token()
            published = replace(
                result,
                token=token,
                filename=_sanitize_result_filename(result.filename),
            )
            published = replace(
                published,
                content_disposition=f'attachment; filename="{published.filename}"',
            )
            self._tokens_by_proposal[published.proposal_id] = token
            self._entries_by_token[token] = _StoredActionResult(
                result=published,
                state="available",
            )
            return published

    async def consume_authenticated_once(
        self,
        token: str,
        auth: AuthContext,
        *,
        receipt: ActionReceipt | None = None,
    ) -> ActionResult:
        if type(token) is not str or type(auth) is not AuthContext:
            raise PermissionError("action_result_token_invalid")
        async with self._lock:
            entry = self._entry_for_token(token)
            entry = self._expire_if_due(token, entry)
            if entry.state != "available":
                raise PermissionError(f"action_result_{entry.state}")
            result = entry.result
            if result is None:
                raise PermissionError("action_result_token_unknown")
            if (
                auth.subject_id != result.subject_id
                or auth.binding.proposal_id != result.proposal_id
                or auth.binding.idempotency_key != result.idempotency_key
            ):
                raise PermissionError("action_result_auth_mismatch")
            if result.grant_id is not None and auth.grant_id != result.grant_id:
                raise PermissionError("action_result_grant_mismatch")
            if result.receipt_id is not None and not _receipt_matches_result(
                receipt,
                result,
            ):
                raise PermissionError("action_result_receipt_mismatch")
            if result.receipt is not None and (
                auth.binding.household_id != result.receipt.household_id
                or auth.binding.action_name != result.receipt.action_name
                or auth.binding.resource_id != result.receipt.resource_id
            ):
                raise PermissionError("action_result_auth_mismatch")
            self._terminalize(token, entry, "consumed")
            return result

    async def cancel_for_logout(self, subject_id: UUID) -> tuple[str, ...]:
        return await self._cancel_subject(subject_id)

    async def cancel_for_privacy_activation(self, subject_id: UUID) -> tuple[str, ...]:
        return await self._cancel_subject(subject_id)

    async def cancel_for_disconnect(self, subject_id: UUID) -> tuple[str, ...]:
        return await self._cancel_subject(subject_id)

    async def cancel_available_for_deleted_profile(self, profile_id: UUID) -> tuple[str, ...]:
        if type(profile_id) is not UUID:
            raise TypeError("action result profile cancellation requires exact UUID")
        cancelled: list[str] = []
        async with self._lock:
            for token, entry in tuple(self._entries_by_token.items()):
                result = entry.result
                if entry.state != "available" or result is None or result.profile_id != profile_id:
                    continue
                self._terminalize(token, entry, "cancelled")
                cancelled.append(token)
        return tuple(cancelled)

    async def cleanup_orphaned_results(self, *, limit: int) -> tuple[str, ...]:
        if type(limit) is not int or limit < 1:
            raise ValueError("action result cleanup limit must be positive")
        expired: list[str] = []
        async with self._lock:
            for token, entry in tuple(self._entries_by_token.items()):
                if len(expired) >= limit:
                    break
                if entry.state != "available":
                    continue
                result = entry.result
                if result is not None and self._clock.now() >= result.expires_at:
                    self._terminalize(token, entry, "expired")
                    expired.append(token)
        return tuple(expired)

    def _new_token(self) -> str:
        for _attempt in range(8):
            token = self._token_factory()
            if type(token) is not str or not token:
                raise RuntimeError("action_result_token_factory_invalid")
            if token not in self._entries_by_token:
                return token
        raise RuntimeError("action_result_token_collision")

    def _entry_for_token(self, token: str) -> _StoredActionResult:
        entry = self._entries_by_token.get(token)
        if entry is None:
            raise PermissionError("action_result_token_unknown")
        return entry

    def _expire_if_due(self, token: str, entry: _StoredActionResult) -> _StoredActionResult:
        result = entry.result
        if (
            entry.state == "available"
            and result is not None
            and self._clock.now() >= result.expires_at
        ):
            entry = self._terminalize(token, entry, "expired")
        return entry

    async def _cancel_subject(self, subject_id: UUID) -> tuple[str, ...]:
        if type(subject_id) is not UUID:
            raise TypeError("action result cancellation subject must be exact UUID")
        cancelled: list[str] = []
        async with self._lock:
            for token, entry in tuple(self._entries_by_token.items()):
                result = entry.result
                if entry.state != "available" or result is None or result.subject_id != subject_id:
                    continue
                self._terminalize(token, entry, "cancelled")
                cancelled.append(token)
        return tuple(cancelled)

    def _terminalize(
        self,
        token: str,
        entry: _StoredActionResult,
        state: TerminalActionResultState,
    ) -> _StoredActionResult:
        result = entry.result
        if result is None:
            return entry
        tombstone = _ActionResultTombstone(
            proposal_id=result.proposal_id,
            idempotency_key=result.idempotency_key,
            result_id=result.result_id,
            subject_id=result.subject_id,
            grant_id=result.grant_id,
            receipt_id=result.receipt_id,
            state=state,
            expires_at=result.expires_at,
        )
        self._tokens_by_proposal.pop(result.proposal_id, None)
        self._proposal_tombstones[result.proposal_id] = tombstone
        terminal = _StoredActionResult(result=None, state=state, tombstone=tombstone)
        self._entries_by_token[token] = terminal
        self._terminal_tokens.append(token)
        self._prune_terminal_tombstones()
        return terminal

    def _prune_terminal_tombstones(self) -> None:
        while len(self._terminal_tokens) > self._tombstone_limit:
            token = self._terminal_tokens.pop(0)
            entry = self._entries_by_token.get(token)
            if entry is None or entry.state == "available":
                continue
            tombstone = entry.tombstone
            if (
                tombstone is not None
                and self._proposal_tombstones.get(tombstone.proposal_id) is tombstone
            ):
                self._proposal_tombstones.pop(tombstone.proposal_id, None)
            self._entries_by_token.pop(token, None)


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


def _authorized_result_subject(auth: AuthContext) -> UUID:
    subject_id = auth.subject_id
    if type(subject_id) is not UUID:
        raise PermissionError("action_result_actor_required")
    return subject_id


class ProfileExportSourcePort(Protocol):
    async def export_profile(
        self,
        profile_id: UUID,
        expected_version: int,
        auth: AuthContext,
    ) -> Mapping[str, object]: ...


@dataclass(frozen=True, slots=True)
class ProfileExportArtifact:
    payload: bytes
    manifest: BackupManifest

    def __post_init__(self) -> None:
        if type(self.payload) is not bytes:
            raise ValueError("profile export artifact must be TTBK1 bytes")
        if type(self.manifest) is not BackupManifest:
            raise TypeError("profile export artifact manifest must be exact")
        parsed_manifest = validate_ttbk_archive_bytes(
            self.payload,
            max_archive_bytes=_ACTION_RESULT_MAX_PAYLOAD_BYTES,
        )
        if parsed_manifest != self.manifest:
            raise ValueError("profile export artifact manifest mismatch")


class ProfileExportArchiveWriterPort(Protocol):
    async def write_profile_export(
        self,
        *,
        proposal_id: UUID,
        profile_id: UUID,
        profile_version: int,
        document: Mapping[str, object],
    ) -> ProfileExportArtifact: ...


class ProfileExportVerifierIdentityProviderPort(Protocol):
    async def local_profile_export_identity(self) -> BackupIdentity: ...


class ProfileExportArchiveVerifierPort(Protocol):
    async def verify_profile_export(
        self,
        *,
        payload: bytes,
        expected_plaintext: bytes,
        manifest: BackupManifest,
    ) -> BackupManifest: ...


class ProfileExportTtbkVerifier:
    def __init__(
        self,
        identity_provider: ProfileExportVerifierIdentityProviderPort,
    ) -> None:
        if not callable(getattr(identity_provider, "local_profile_export_identity", None)):
            raise TypeError("profile export identity provider is invalid")
        self._identity_provider = identity_provider

    async def verify_profile_export(
        self,
        *,
        payload: bytes,
        expected_plaintext: bytes,
        manifest: BackupManifest,
    ) -> BackupManifest:
        if type(payload) is not bytes or type(expected_plaintext) is not bytes:
            raise TypeError("profile export verifier requires exact bytes")
        if type(manifest) is not BackupManifest:
            raise TypeError("profile export verifier requires exact manifest")
        _require_profile_export_manifest_matches_plaintext(expected_plaintext, manifest)
        identity = await self._identity_provider.local_profile_export_identity()
        verified = verify_ttbk_archive_bytes(
            payload,
            identity,
            max_archive_bytes=_ACTION_RESULT_MAX_PAYLOAD_BYTES,
        )
        if verified.manifest != manifest:
            raise PermissionError("profile_export_manifest_mismatch")
        _require_profile_export_manifest_matches_plaintext(expected_plaintext, verified.manifest)
        if not hmac.compare_digest(verified.plaintext, expected_plaintext):
            raise PermissionError("profile_export_manifest_mismatch")
        return verified.manifest


class ProfileExportBackupKeyProviderPort(Protocol):
    async def required_profile_export_data_key_bundle(
        self,
    ) -> BackupKeyBundle: ...


class ProfileExportRecipientRepositoryPort(Protocol):
    async def active_recipients(self) -> Sequence[BackupRecipient]: ...


class ProfileExportTtbkWriter:
    def __init__(
        self,
        *,
        root: Path | None = None,
        keys: ProfileExportBackupKeyProviderPort,
        recipients: ProfileExportRecipientRepositoryPort,
        writer_factory: Callable[[Path], BackupWriter] = BackupWriter,
    ) -> None:
        if root is not None and not isinstance(root, Path):
            raise TypeError("profile export root must be a Path")
        if not callable(writer_factory):
            raise TypeError("profile export writer factory must be callable")
        if not callable(getattr(keys, "required_profile_export_data_key_bundle", None)):
            raise TypeError("profile export key provider is invalid")
        if not callable(getattr(recipients, "active_recipients", None)):
            raise TypeError("profile export recipient repository is invalid")
        self._keys = keys
        self._recipients = recipients
        self._writer_factory = writer_factory

    async def write_profile_export(
        self,
        *,
        proposal_id: UUID,
        profile_id: UUID,
        profile_version: int,
        document: Mapping[str, object],
    ) -> ProfileExportArtifact:
        if type(proposal_id) is not UUID or type(profile_id) is not UUID:
            raise TypeError("profile export artifact identity requires exact UUIDs")
        if type(profile_version) is not int or profile_version < 1:
            raise ValueError("profile export artifact version must be positive")
        plaintext = _profile_export_json_bytes(document)
        if not 1 <= len(plaintext) <= _PROFILE_EXPORT_MAX_DOCUMENT_BYTES:
            raise ValueError("profile export document size is invalid")
        key_bundle = await self._keys.required_profile_export_data_key_bundle()
        recipients = await self._profile_export_recipients()
        manifest, payload = self._writer_factory(
            _PROFILE_EXPORT_PAYLOAD_ONLY_DESTINATION
        ).write_payload_bytes(
            plaintext,
            recipients,
            key_bundle,
            max_plaintext_bytes=_PROFILE_EXPORT_MAX_DOCUMENT_BYTES,
        )
        if not 1 <= len(payload) <= _ACTION_RESULT_MAX_PAYLOAD_BYTES:
            raise ValueError("profile export artifact size is invalid")
        return ProfileExportArtifact(payload=payload, manifest=manifest)

    async def _profile_export_recipients(self) -> tuple[BackupRecipient, ...]:
        external = tuple(await self._recipients.active_recipients())
        if any(type(item) is not BackupRecipient for item in external):
            raise TypeError("profile export recipients must be exact")
        if external:
            raise PermissionError("profile_export_external_recipients_unsupported")
        return (
            BackupRecipient.local_slot(
                _PROFILE_EXPORT_LOCAL_SLOT_RECIPIENT_ID,
                _PROFILE_EXPORT_LOCAL_SLOT_KEY_ID,
            ),
        )


class ProfileDeletionServicePort(Protocol):
    async def delete_or_resume(
        self,
        command: ProfileDeletionCommand,
        auth: AuthContext,
    ) -> ProfileDeletionOutcome: ...

    async def reconcile_pending(self) -> tuple[ProfileDeletionOutcome, ...]: ...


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
        binding_verifier: ActionBindingVerifier,
        parameter_verifier: ActionParameterBindingVerifier | None,
        clock: ClockPort,
    ) -> None:
        self._memories = memories
        self._projection_policy = projection_policy
        self._decryptor = decryptor
        self._binding_verifier = binding_verifier
        self._parameter_verifier = parameter_verifier
        self._clock = clock

    async def create_one(
        self,
        command: MemoryExportCommand,
        auth: AuthContext,
        *,
        receipt_id: UUID | None = None,
        receipt: ActionReceipt | None = None,
    ) -> ActionResult:
        self._require_authorized(command, auth)
        if receipt is not None:
            if type(receipt) is not ActionReceipt:
                raise PermissionError("memory_export_receipt_mismatch")
            if receipt_id is not None and receipt_id != receipt.receipt_id:
                raise PermissionError("memory_export_receipt_mismatch")
            receipt_id = receipt.receipt_id
        actor_id = _authorized_result_subject(auth)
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
        return ActionResult(
            proposal_id=command.proposal_id,
            idempotency_key=command.idempotency_key,
            subject_id=actor_id,
            media_type="application/json",
            cache_control="no-store",
            document=_immutable_json_object(_one_memory_document(encrypted, body)),
            expires_at=_result_expires_at(self._clock, receipt),
            grant_id=auth.grant_id,
            receipt_id=receipt_id,
            receipt=receipt,
            memory_id=command.memory_id,
            memory_version=command.expected_version,
            profile_id=command.subject_id,
            filename="memory-export.json",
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
        archive_writer: ProfileExportArchiveWriterPort,
        archive_verifier: ProfileExportArchiveVerifierPort,
        binding_verifier: ActionBindingVerifier,
        parameter_verifier: ActionParameterBindingVerifier | None,
        clock: ClockPort,
    ) -> None:
        self._profiles = profiles
        self._archive_writer = archive_writer
        self._archive_verifier = archive_verifier
        self._binding_verifier = binding_verifier
        self._parameter_verifier = parameter_verifier
        self._clock = clock

    async def create(
        self,
        command: ProfileExportCommand,
        auth: AuthContext,
        *,
        receipt_id: UUID | None = None,
        receipt: ActionReceipt | None = None,
    ) -> ActionResult:
        self._require_authorized(command, auth)
        if receipt is not None:
            if type(receipt) is not ActionReceipt:
                raise PermissionError("profile_export_receipt_mismatch")
            if receipt_id is not None and receipt_id != receipt.receipt_id:
                raise PermissionError("profile_export_receipt_mismatch")
            receipt_id = receipt.receipt_id
        actor_id = _authorized_result_subject(auth)
        document = _profile_export_document(
            await self._profiles.export_profile(
                command.profile_id,
                command.expected_version,
                auth,
            )
        )
        _require_profile_export_source_binding(command, document)
        artifact = await self._archive_writer.write_profile_export(
            proposal_id=command.proposal_id,
            profile_id=command.profile_id,
            profile_version=command.expected_version,
            document=document,
        )
        if type(artifact) is not ProfileExportArtifact:
            raise TypeError("profile export artifact must be exact")
        plaintext = _profile_export_json_bytes(document)
        manifest = await self._archive_verifier.verify_profile_export(
            payload=artifact.payload,
            expected_plaintext=plaintext,
            manifest=artifact.manifest,
        )
        return ActionResult(
            proposal_id=command.proposal_id,
            idempotency_key=command.idempotency_key,
            subject_id=actor_id,
            media_type="application/octet-stream",
            cache_control="no-store",
            document=_immutable_json_object(
                {
                    "archive_id": manifest.archive_id,
                    "chunk_count": manifest.chunk_count,
                    "format": "TTBK1",
                    "manifest_sha256": manifest.manifest_sha256,
                    "plaintext_sha256": manifest.plaintext_sha256,
                    "profile_id": str(command.profile_id),
                    "profile_export_schema": _PROFILE_EXPORT_SCHEMA,
                    "profile_export_scope": _PROFILE_EXPORT_SCOPE,
                    "profile_export_warning_codes": (_PROFILE_EXPORT_WARNING_CODE,),
                    "profile_version": command.expected_version,
                    "total_plaintext_bytes": manifest.total_plaintext_bytes,
                }
            ),
            payload=artifact.payload,
            expires_at=_result_expires_at(self._clock, receipt),
            grant_id=auth.grant_id,
            receipt_id=receipt_id,
            receipt=receipt,
            profile_id=command.profile_id,
            filename="profile-export.ttbk",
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
        privacy_authority: PrivacyAuthorityPort | None = None,
    ) -> None:
        self._memory_exports = memory_exports
        self._profile_exports = profile_exports
        self._profile_deletions = profile_deletions
        self._command_mapper = command_mapper
        self._receipts = receipts
        if privacy_authority is not None and not callable(
            getattr(privacy_authority, "require_open", None)
        ):
            raise TypeError("privacy authority must expose require_open")
        self._privacy_authority = privacy_authority

    @property
    def profile_deletions(self) -> ProfileDeletionServicePort:
        return self._profile_deletions

    async def execute(
        self,
        proposal: ValidatedActionProposal,
        auth: AuthContext,
    ) -> ActionReceipt | ExternalActionCompletion:
        closed = self._require_closed_operation(proposal)
        self._require_privacy_open()
        command = self._command_mapper.lifecycle(closed.draft, closed.binding)
        if type(command) is MemoryExportCommand:
            receipt = self._receipts.executed(closed, provider_name=self.provider_name)
            result = await self._memory_exports.create_one(
                command,
                auth,
                receipt=receipt,
            )
            if result.receipt is None:
                raise PermissionError("memory_export_receipt_mismatch")
            self._require_privacy_open()
            return ExternalActionCompletion(receipt=receipt, result=result)
        elif type(command) is ProfileExportCommand:
            receipt = self._receipts.executed(closed, provider_name=self.provider_name)
            result = await self._profile_exports.create(
                command,
                auth,
                receipt=receipt,
            )
            if result.receipt is None:
                raise PermissionError("profile_export_receipt_mismatch")
            self._require_privacy_open()
            return ExternalActionCompletion(receipt=receipt, result=result)
        elif type(command) is ProfileDeletionCommand:
            outcome = await self._profile_deletions.delete_or_resume(command, auth)
            if type(outcome) is not ProfileDeletionOutcome:
                raise PermissionError("profile_deletion_completion_proof_required")
            self._require_privacy_open()
            return self._profile_deletion_receipt(closed, command, outcome)
        else:
            raise PermissionError("action_provider_operation_mismatch")

    def _require_privacy_open(self) -> None:
        if self._privacy_authority is not None:
            self._privacy_authority.require_open()

    async def recover_receipt_after_authority_loss_in_uow(
        self,
        uow: object,
        proposal: ValidatedActionProposal,
        auth: AuthContext,
        claim: ActionExecutionClaim,
    ) -> ActionReceipt:
        closed = self._require_closed_operation(proposal)
        command = self._command_mapper.lifecycle(closed.draft, closed.binding)
        if type(command) is not ProfileDeletionCommand:
            raise PermissionError("current_subject_authority_required")
        if (
            type(auth) is not AuthContext
            or type(claim) is not ActionExecutionClaim
            or claim.state not in {"sent", "ambiguous"}
            or claim.grant_id != auth.grant_id
            or auth.subject_id != command.profile_id
        ):
            raise PermissionError("current_subject_authority_required")
        recovery = getattr(self._profile_deletions, "completed_self_delete_outcome_in_uow", None)
        if not callable(recovery):
            raise PermissionError("current_subject_authority_required")
        outcome = await recovery(uow, command, auth)
        if type(outcome) is not ProfileDeletionOutcome:
            raise PermissionError("profile_deletion_completion_proof_required")
        return self._profile_deletion_receipt(closed, command, outcome)

    def _profile_deletion_receipt(
        self,
        proposal: ValidatedActionProposal,
        command: ProfileDeletionCommand,
        outcome: ProfileDeletionOutcome,
    ) -> ActionReceipt:
        receipt = self._receipts.executed(proposal, provider_name=self.provider_name)
        return receipt.model_copy(
            update={
                "receipt_id": _profile_deletion_action_receipt_id(
                    command,
                    outcome,
                )
            }
        )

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


def _profile_deletion_action_receipt_id(
    command: ProfileDeletionCommand,
    outcome: ProfileDeletionOutcome,
) -> UUID:
    return uuid5(
        _PROFILE_DELETION_ACTION_RECEIPT_NAMESPACE,
        f"{command.proposal_id}:{command.profile_id}:{command.idempotency_key}:"
        f"{outcome.job_id}:{outcome.post_deletion_backup_id}",
    )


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


def _result_expires_at(clock: ClockPort, receipt: ActionReceipt | None) -> datetime:
    if receipt is not None:
        return receipt.occurred_at + timedelta(minutes=10)
    return clock.now() + timedelta(minutes=10)


def _profile_export_document(value: Mapping[str, object]) -> Mapping[str, object]:
    document = _profile_export_object(
        value,
        "document",
        _PROFILE_EXPORT_DOCUMENT_KEYS,
    )
    schema_version = _profile_export_text(
        document["schema_version"],
        "schema_version",
        maximum=64,
    )
    if schema_version != _PROFILE_EXPORT_SCHEMA:
        raise PermissionError("profile_export_document_invalid_schema_version")
    return {
        "schema_version": schema_version,
        "exported_at": _profile_export_timestamp_text(document["exported_at"], "exported_at"),
        "profile": _profile_export_profile(document["profile"]),
        "persona": _profile_export_persona(document["persona"]),
        "consents": _profile_export_consents(document["consents"]),
        "memories": _profile_export_memories(document["memories"]),
    }


def _profile_export_json_bytes(value: Mapping[str, object]) -> bytes:
    try:
        return canonical_mapping_bytes(_profile_export_document(value))
    except (ContractParseError, TypeError, ValueError) as exc:
        raise PermissionError("profile_export_document_invalid_json") from exc


def _profile_export_object(
    value: object,
    field: str,
    allowed_keys: frozenset[str],
) -> Mapping[str, object]:
    if type(value) is not dict:
        raise PermissionError(f"profile_export_document_invalid_{field}")
    keys: set[str] = set()
    for key in value:
        if type(key) is not str:
            raise TypeError("profile export document keys must be text")
        keys.add(key)
    if keys != allowed_keys:
        raise PermissionError("profile_export_document_unapproved_field")
    return cast(Mapping[str, object], value)


def _profile_export_profile(value: object) -> Mapping[str, object]:
    profile = _profile_export_object(value, "profile", _PROFILE_EXPORT_PROFILE_KEYS)
    return {
        "account_state": _profile_export_account_state(profile["account_state"]),
        "created_at": _profile_export_timestamp_text(profile["created_at"], "created_at"),
        "display_label": _profile_export_text(
            profile["display_label"], "display_label", maximum=128
        ),
        "guardian_id": _profile_export_optional_uuid_text(profile["guardian_id"], "guardian_id"),
        "household_id": _profile_export_uuid_text(profile["household_id"], "household_id"),
        "profile_class": _profile_export_literal(
            profile["profile_class"],
            "profile_class",
            {"owner", "adult", "k2", "n1", "guest"},
        ),
        "profile_id": _profile_export_uuid_text(profile["profile_id"], "profile_id"),
        "profile_version": _profile_export_positive_int(
            profile["profile_version"], "profile_version"
        ),
        "updated_at": _profile_export_timestamp_text(profile["updated_at"], "updated_at"),
    }


def _profile_export_account_state(value: object) -> Mapping[str, object]:
    state = _profile_export_object(
        value,
        "account_state",
        _PROFILE_EXPORT_ACCOUNT_STATE_KEYS,
    )
    return {
        "active": _profile_export_bool(state["active"], "active"),
        "active_session_count": _profile_export_non_negative_int(
            state["active_session_count"], "active_session_count"
        ),
        "admin_sessions": _profile_export_sorted_unique(
            tuple(
                _profile_export_admin_session(item)
                for item in _profile_export_sequence(
                    state["admin_sessions"], "admin_sessions", maximum=32
                )
            ),
            identity_field="admin_session_id",
            duplicate_reason="duplicate_admin_session",
        ),
        "audit_summary": _profile_export_summary(state["audit_summary"], "audit_summary"),
        "authentication_challenges": _profile_export_sorted_unique(
            tuple(
                _profile_export_auth_challenge(item)
                for item in _profile_export_sequence(
                    state["authentication_challenges"],
                    "authentication_challenges",
                    maximum=32,
                )
            ),
            identity_field="challenge_id",
            duplicate_reason="duplicate_authentication_challenge",
        ),
        "authority_generation": _profile_export_non_negative_int(
            state["authority_generation"], "authority_generation"
        ),
        "backup_summary": _profile_export_summary(state["backup_summary"], "backup_summary"),
        "biometric_templates": _profile_export_sorted_unique(
            tuple(
                _profile_export_biometric_template(item)
                for item in _profile_export_sequence(
                    state["biometric_templates"], "biometric_templates", maximum=16
                )
            ),
            identity_field="template_id",
            duplicate_reason="duplicate_biometric_template",
        ),
        "biometric_template_count": _profile_export_non_negative_int(
            state["biometric_template_count"], "biometric_template_count"
        ),
        "challenge_count": _profile_export_non_negative_int(
            state["challenge_count"], "challenge_count"
        ),
        "credentials": _profile_export_sorted_unique(
            tuple(
                _profile_export_credential(item)
                for item in _profile_export_sequence(
                    state["credentials"], "credentials", maximum=32
                )
            ),
            identity_field="credential_id",
            duplicate_reason="duplicate_credential",
        ),
        "credential_count": _profile_export_non_negative_int(
            state["credential_count"], "credential_count"
        ),
        "enrollment_sessions": _profile_export_sorted_unique(
            tuple(
                _profile_export_enrollment_session(item)
                for item in _profile_export_sequence(
                    state["enrollment_sessions"], "enrollment_sessions", maximum=16
                )
            ),
            identity_field="enrollment_id",
            duplicate_reason="duplicate_enrollment_session",
        ),
        "enrollment_session_count": _profile_export_non_negative_int(
            state["enrollment_session_count"], "enrollment_session_count"
        ),
        "export_warnings": _profile_export_warnings(state["export_warnings"]),
        "guardian_generation": _profile_export_non_negative_int(
            state["guardian_generation"], "guardian_generation"
        ),
        "lifecycle_summary": _profile_export_summary(
            state["lifecycle_summary"], "lifecycle_summary"
        ),
        "next_reenrollment_reminder_at": _profile_export_optional_timestamp_text(
            state["next_reenrollment_reminder_at"],
            "next_reenrollment_reminder_at",
        ),
        "provider_summary": _profile_export_summary(state["provider_summary"], "provider_summary"),
        "timers": _profile_export_sorted_unique(
            tuple(
                _profile_export_timer(item)
                for item in _profile_export_sequence(state["timers"], "timers", maximum=32)
            ),
            identity_field="timer_id",
            duplicate_reason="duplicate_timer",
        ),
        "timer_count": _profile_export_non_negative_int(state["timer_count"], "timer_count"),
    }


def _profile_export_summary(value: object, field: str) -> Mapping[str, object]:
    summary = _profile_export_object(value, field, _PROFILE_EXPORT_SUMMARY_KEYS)
    return {
        "available": _profile_export_bool(summary["available"], f"{field}_available"),
        "count": _profile_export_non_negative_int(summary["count"], f"{field}_count"),
    }


def _profile_export_sorted_unique(
    values: tuple[Mapping[str, object], ...],
    *,
    identity_field: str,
    duplicate_reason: str,
) -> tuple[Mapping[str, object], ...]:
    identities = tuple(cast(str, item[identity_field]) for item in values)
    if len(set(identities)) != len(identities):
        raise PermissionError(f"profile_export_document_{duplicate_reason}")
    return tuple(sorted(values, key=lambda item: cast(str, item[identity_field])))


def _profile_export_enrollment_session(value: object) -> Mapping[str, object]:
    enrollment = _profile_export_object(
        value,
        "enrollment_session",
        _PROFILE_EXPORT_ENROLLMENT_SESSION_KEYS,
    )
    return {
        "closed_at": _profile_export_optional_timestamp_text(
            enrollment["closed_at"], "enrollment_closed_at"
        ),
        "created_at": _profile_export_timestamp_text(
            enrollment["created_at"], "enrollment_created_at"
        ),
        "enrollment_id": _profile_export_uuid_text(enrollment["enrollment_id"], "enrollment_id"),
        "expires_at": _profile_export_timestamp_text(
            enrollment["expires_at"], "enrollment_expires_at"
        ),
        "modality": _profile_export_literal(
            enrollment["modality"], "enrollment_modality", {"face", "voice"}
        ),
        "reenrollment_days": _profile_export_positive_int(
            enrollment["reenrollment_days"], "reenrollment_days"
        ),
        "state": _profile_export_literal(
            enrollment["state"],
            "enrollment_state",
            {"requested", "capturing", "calibrating", "approved", "cancelled", "expired"},
        ),
    }


def _profile_export_biometric_template(value: object) -> Mapping[str, object]:
    template = _profile_export_object(
        value,
        "biometric_template",
        _PROFILE_EXPORT_BIOMETRIC_TEMPLATE_KEYS,
    )
    return {
        "created_at": _profile_export_timestamp_text(
            template["created_at"], "biometric_created_at"
        ),
        "expires_at": _profile_export_optional_timestamp_text(
            template["expires_at"], "biometric_expires_at"
        ),
        "modality": _profile_export_literal(
            template["modality"], "biometric_modality", {"face", "voice"}
        ),
        "model_version": _profile_export_text(
            template["model_version"], "biometric_model_version", maximum=128
        ),
        "revoked_at": _profile_export_optional_timestamp_text(
            template["revoked_at"], "biometric_revoked_at"
        ),
        "status": _profile_export_literal(
            template["status"], "biometric_status", {"active", "expired", "revoked"}
        ),
        "template_id": _profile_export_uuid_text(template["template_id"], "template_id"),
    }


def _profile_export_credential(value: object) -> Mapping[str, object]:
    credential = _profile_export_object(value, "credential", _PROFILE_EXPORT_CREDENTIAL_KEYS)
    return {
        "active": _profile_export_bool(credential["active"], "credential_active"),
        "authority_generation": _profile_export_non_negative_int(
            credential["authority_generation"], "credential_authority_generation"
        ),
        "capability": _profile_export_literal(
            credential["capability"],
            "credential_capability",
            {"owner_admin", "adult_self_consent", "profile_persona"},
        ),
        "created_at": _profile_export_timestamp_text(
            credential["created_at"], "credential_created_at"
        ),
        "credential_id": _profile_export_uuid_text(credential["credential_id"], "credential_id"),
        "factor": _profile_export_literal(
            credential["factor"], "credential_factor", {"pin", "passkey", "recovery"}
        ),
        "failed_attempts": _profile_export_non_negative_int(
            credential["failed_attempts"], "credential_failed_attempts"
        ),
        "last_failed_at": _profile_export_optional_timestamp_text(
            credential["last_failed_at"], "credential_last_failed_at"
        ),
        "revoked_at": _profile_export_optional_timestamp_text(
            credential["revoked_at"], "credential_revoked_at"
        ),
        "throttle_until": _profile_export_optional_timestamp_text(
            credential["throttle_until"], "credential_throttle_until"
        ),
        "version": _profile_export_positive_int(credential["version"], "credential_version"),
    }


def _profile_export_auth_challenge(value: object) -> Mapping[str, object]:
    challenge = _profile_export_object(
        value,
        "authentication_challenge",
        _PROFILE_EXPORT_AUTH_CHALLENGE_KEYS,
    )
    return {
        "challenge_id": _profile_export_uuid_text(challenge["challenge_id"], "challenge_id"),
        "credential_id": _profile_export_optional_uuid_text(
            challenge["credential_id"], "challenge_credential_id"
        ),
        "expires_at": _profile_export_timestamp_text(
            challenge["expires_at"], "challenge_expires_at"
        ),
        "factor": _profile_export_literal(
            challenge["factor"],
            "challenge_factor",
            {"confirmation", "pin", "passkey", "recovery"},
        ),
        "issued_at": _profile_export_timestamp_text(challenge["issued_at"], "challenge_issued_at"),
        "requested_assurance": _profile_export_literal(
            challenge["requested_assurance"],
            "challenge_requested_assurance",
            {"confirmed", "pin_verified", "passkey_verified", "recovery_verified"},
        ),
        "state": _profile_export_literal(
            challenge["state"], "challenge_state", {"open", "verified", "denied", "expired"}
        ),
        "verified_at": _profile_export_optional_timestamp_text(
            challenge["verified_at"], "challenge_verified_at"
        ),
    }


def _profile_export_admin_session(value: object) -> Mapping[str, object]:
    session = _profile_export_object(
        value,
        "admin_session",
        _PROFILE_EXPORT_ADMIN_SESSION_KEYS,
    )
    return {
        "absolute_expires_at": _profile_export_timestamp_text(
            session["absolute_expires_at"], "admin_session_absolute_expires_at"
        ),
        "access_mode": _profile_export_literal(
            session["access_mode"], "admin_session_access_mode", {"loopback", "lan_https"}
        ),
        "admin_session_id": _profile_export_uuid_text(
            session["admin_session_id"], "admin_session_id"
        ),
        "authenticated_at": _profile_export_timestamp_text(
            session["authenticated_at"], "admin_session_authenticated_at"
        ),
        "idle_expires_at": _profile_export_timestamp_text(
            session["idle_expires_at"], "admin_session_idle_expires_at"
        ),
        "owner_generation": _profile_export_non_negative_int(
            session["owner_generation"], "admin_session_owner_generation"
        ),
        "profile_version": _profile_export_positive_int(
            session["profile_version"], "admin_session_profile_version"
        ),
        "revoked_at": _profile_export_optional_timestamp_text(
            session["revoked_at"], "admin_session_revoked_at"
        ),
        "session_version": _profile_export_positive_int(
            session["session_version"], "admin_session_session_version"
        ),
    }


def _profile_export_timer(value: object) -> Mapping[str, object]:
    timer = _profile_export_object(value, "timer", _PROFILE_EXPORT_TIMER_KEYS)
    return {
        "created_at": _profile_export_timestamp_text(timer["created_at"], "timer_created_at"),
        "due_at": _profile_export_timestamp_text(timer["due_at"], "timer_due_at"),
        "duration_seconds": _profile_export_positive_int(
            timer["duration_seconds"], "timer_duration_seconds"
        ),
        "state": _profile_export_literal(
            timer["state"],
            "timer_state",
            {"scheduled", "announcing", "announced", "missed", "cancelled"},
        ),
        "terminal_at": _profile_export_optional_timestamp_text(
            timer["terminal_at"], "timer_terminal_at"
        ),
        "timer_id": _profile_export_uuid_text(timer["timer_id"], "timer_id"),
        "version": _profile_export_positive_int(timer["version"], "timer_version"),
    }


def _profile_export_persona(value: object) -> Mapping[str, object]:
    persona = _profile_export_object(value, "persona", _PROFILE_EXPORT_PERSONA_KEYS)
    traits = persona["traits"]
    if traits is None:
        return {"traits": None}
    traits_object = _profile_export_object(
        traits,
        "persona_traits",
        _PROFILE_EXPORT_PERSONA_TRAIT_KEYS,
    )
    return {
        "traits": {
            "context": _profile_export_literal(
                traits_object["context"],
                "persona_context",
                {"general", "technical_security", "household_practical", "early_learning"},
            ),
            "depth": _profile_export_literal(
                traits_object["depth"], "persona_depth", {"brief", "standard", "detailed"}
            ),
            "learning_level": _profile_export_literal(
                traits_object["learning_level"], "persona_learning_level", {"none", "k2", "n1"}
            ),
            "tone": _profile_export_literal(
                traits_object["tone"], "persona_tone", {"neutral", "precise", "practical", "warm"}
            ),
        }
    }


def _profile_export_consents(value: object) -> Mapping[str, object]:
    consents = _profile_export_object(value, "consents", _PROFILE_EXPORT_CONSENT_KEYS)
    receipts = tuple(
        _profile_export_consent_receipt(item)
        for item in _profile_export_sequence(consents["receipts"], "consent_receipts", maximum=32)
    )
    receipt_ids = tuple(item["receipt_id"] for item in receipts)
    if len(set(receipt_ids)) != len(receipt_ids):
        raise PermissionError("profile_export_document_duplicate_consent_receipt")
    return {
        "active_receipt_count": _profile_export_non_negative_int(
            consents["active_receipt_count"], "active_receipt_count"
        ),
        "receipts": tuple(
            sorted(
                receipts,
                key=lambda item: (
                    cast(str, item["created_at"]),
                    cast(str, item["receipt_id"]),
                ),
            )
        ),
    }


def _profile_export_consent_receipt(value: object) -> Mapping[str, object]:
    receipt = _profile_export_object(
        value,
        "consent_receipt",
        _PROFILE_EXPORT_CONSENT_RECEIPT_KEYS,
    )
    return {
        "actor_id": _profile_export_uuid_text(receipt["actor_id"], "consent_actor_id"),
        "created_at": _profile_export_timestamp_text(receipt["created_at"], "consent_created_at"),
        "expires_at": _profile_export_optional_timestamp_text(
            receipt["expires_at"], "consent_expires_at"
        ),
        "granted": _profile_export_bool(receipt["granted"], "consent_granted"),
        "guardian_generation": _profile_export_optional_non_negative_int(
            receipt["guardian_generation"], "consent_guardian_generation"
        ),
        "guardian_id": _profile_export_optional_uuid_text(
            receipt["guardian_id"], "consent_guardian_id"
        ),
        "policy_version": _profile_export_text(
            receipt["policy_version"], "consent_policy_version", maximum=128
        ),
        "purpose": _profile_export_literal(
            receipt["purpose"],
            "consent_purpose",
            {
                "face",
                "voice",
                "personalization",
                "cloud_stt",
                "cloud_reasoning",
                "cloud_tts",
                "child_durable_memory_v1",
                "web_search",
                "private_beta_child_trial",
            },
        ),
        "receipt_id": _profile_export_uuid_text(receipt["receipt_id"], "consent_receipt_id"),
        "disclosure_version": _profile_export_text(
            receipt["disclosure_version"], "consent_disclosure_version", maximum=128
        ),
    }


def _profile_export_memories(value: object) -> Mapping[str, object]:
    memories = _profile_export_object(value, "memories", _PROFILE_EXPORT_MEMORIES_KEYS)
    records = tuple(
        _profile_export_memory_record(item)
        for item in _profile_export_sequence(memories["records"], "memory_records", maximum=64)
    )
    proposals = tuple(
        _profile_export_memory_proposal(item)
        for item in _profile_export_sequence(memories["proposals"], "memory_proposals", maximum=64)
    )
    record_ids = tuple(item["memory_id"] for item in records)
    proposal_ids = tuple(item["proposal_id"] for item in proposals)
    if len(set(record_ids)) != len(record_ids):
        raise PermissionError("profile_export_document_duplicate_memory_record")
    if len(set(proposal_ids)) != len(proposal_ids):
        raise PermissionError("profile_export_document_duplicate_memory_proposal")
    return {
        "embedding_summary": _profile_export_summary(
            memories["embedding_summary"], "embedding_summary"
        ),
        "proposals": tuple(sorted(proposals, key=lambda item: cast(str, item["proposal_id"]))),
        "redacted_record_count": _profile_export_non_negative_int(
            memories["redacted_record_count"], "redacted_record_count"
        ),
        "records": tuple(
            sorted(
                records,
                key=lambda item: (
                    cast(str, item["memory_id"]),
                    cast(int, item["version"]),
                ),
            )
        ),
        "revision_summary": _profile_export_summary(
            memories["revision_summary"], "revision_summary"
        ),
    }


def _profile_export_memory_record(value: object) -> Mapping[str, object]:
    record = _profile_export_object(
        value,
        "memory_record",
        _PROFILE_EXPORT_MEMORY_RECORD_KEYS,
    )
    body_visible = _profile_export_bool(record["body_visible"], "memory_body_visible")
    memory_kind = _profile_export_literal(
        record["kind"],
        "memory_kind",
        {"working", "episodic", "semantic", "preference", "procedural", "relational", "policy"},
    )
    if body_visible:
        body = _profile_export_memory_body(record["body"], memory_kind)
    elif record["body"] is not None:
        raise PermissionError("profile_export_document_invalid_memory_body")
    else:
        body = None
    body_redaction_reason = _profile_export_optional_text(
        record["body_redaction_reason"],
        "memory_body_redaction_reason",
        required=False,
        maximum=64,
    )
    if body_visible and body_redaction_reason is not None:
        raise PermissionError("profile_export_document_invalid_memory_body_redaction_reason")
    if not body_visible and body_redaction_reason != "memory_body_not_authorized":
        raise PermissionError("profile_export_document_invalid_memory_body_redaction_reason")
    return {
        "audience": _profile_export_literal(
            record["audience"],
            "memory_audience",
            {"subject_private", "guardian_child", "household_adults", "household_all"},
        ),
        "body": body,
        "body_redaction_reason": body_redaction_reason,
        "body_visible": body_visible,
        "kind": memory_kind,
        "memory_id": _profile_export_uuid_text(record["memory_id"], "memory_id"),
        "sensitivity": _profile_export_literal(
            record["sensitivity"],
            "memory_sensitivity",
            {"public", "household", "personal", "sensitive", "restricted"},
        ),
        "valid_until": _profile_export_optional_timestamp_text(
            record["valid_until"], "memory_valid_until"
        ),
        "version": _profile_export_positive_int(record["version"], "memory_version"),
    }


def _profile_export_memory_body(value: object, record_kind: str) -> object:
    if type(value) is not dict:
        raise PermissionError("profile_export_document_invalid_memory_body")
    try:
        content = _MEMORY_CONTENT_ADAPTER.validate_json(
            canonical_mapping_bytes(cast(Mapping[str, object], value)),
            strict=True,
        )
    except (TypeError, ValueError) as exc:
        raise PermissionError("profile_export_document_invalid_memory_body") from exc
    if str(content.kind) != record_kind:
        raise PermissionError("profile_export_document_invalid_memory_body")
    return _profile_export_json_value(
        content.model_dump(mode="json"),
        "memory_body",
        maximum_text=2_000,
        depth=0,
        nodes=[0],
    )


def _profile_export_memory_proposal(value: object) -> Mapping[str, object]:
    proposal = _profile_export_object(
        value,
        "memory_proposal",
        _PROFILE_EXPORT_MEMORY_PROPOSAL_KEYS,
    )
    return {
        "created_at": _profile_export_timestamp_text(
            proposal["created_at"], "memory_proposal_created_at"
        ),
        "expires_at": _profile_export_timestamp_text(
            proposal["expires_at"], "memory_proposal_expires_at"
        ),
        "operation": _profile_export_literal(
            proposal["operation"],
            "memory_proposal_operation",
            {"create", "replace", "delete"},
        ),
        "proposal_id": _profile_export_uuid_text(proposal["proposal_id"], "memory_proposal_id"),
        "status": _profile_export_literal(
            proposal["status"],
            "memory_proposal_status",
            {"pending", "approved", "rejected", "expired"},
        ),
        "target_memory_id": _profile_export_optional_uuid_text(
            proposal["target_memory_id"], "memory_proposal_target_memory_id"
        ),
    }


def _profile_export_bool(value: object, field: str) -> bool:
    if type(value) is not bool:
        raise PermissionError(f"profile_export_document_invalid_{field}")
    return value


def _profile_export_literal(value: object, field: str, allowed: set[str]) -> str:
    if type(value) is not str or value not in allowed:
        raise PermissionError(f"profile_export_document_invalid_{field}")
    return value


def _profile_export_warnings(value: object) -> tuple[Mapping[str, object], ...]:
    warnings = _profile_export_sequence(value, "export_warnings", maximum=1)
    if len(warnings) != 1:
        raise PermissionError("profile_export_document_invalid_export_warnings")
    warning = _profile_export_object(
        warnings[0],
        "export_warning",
        frozenset({"code", "text"}),
    )
    if (
        warning["code"] != _PROFILE_EXPORT_WARNING_CODE
        or warning["text"] != _PROFILE_EXPORT_WARNING_TEXT
    ):
        raise PermissionError("profile_export_document_invalid_export_warnings")
    return ({"code": _PROFILE_EXPORT_WARNING_CODE, "text": _PROFILE_EXPORT_WARNING_TEXT},)


def _profile_export_sequence(value: object, field: str, *, maximum: int) -> tuple[object, ...]:
    if type(value) not in {tuple, list}:
        raise PermissionError(f"profile_export_document_invalid_{field}")
    sequence = tuple(cast(Sequence[object], value))
    if len(sequence) > maximum:
        raise PermissionError(f"profile_export_document_invalid_{field}")
    return sequence


def _profile_export_json_value(
    value: object,
    field: str,
    *,
    maximum_text: int,
    depth: int,
    nodes: list[int],
) -> object:
    nodes[0] += 1
    if depth > 8 or nodes[0] > 256:
        raise PermissionError(f"profile_export_document_invalid_{field}")
    if value is None or type(value) is bool:
        return value
    if type(value) is str:
        return _profile_export_text(value, field, maximum=maximum_text)
    if type(value) is int:
        if value < -JCS_MAX_SAFE_INTEGER or value > JCS_MAX_SAFE_INTEGER:
            raise PermissionError(f"profile_export_document_invalid_{field}")
        return value
    if type(value) is dict:
        keys: set[str] = set()
        ready: dict[str, object] = {}
        for key, item in value.items():
            if type(key) is not str:
                raise PermissionError(f"profile_export_document_invalid_{field}")
            normalized_key = _profile_export_text(key, field, maximum=128)
            if normalized_key in keys:
                raise PermissionError(f"profile_export_document_invalid_{field}")
            keys.add(normalized_key)
            ready[normalized_key] = _profile_export_json_value(
                item,
                field,
                maximum_text=maximum_text,
                depth=depth + 1,
                nodes=nodes,
            )
        if len(ready) > 32:
            raise PermissionError(f"profile_export_document_invalid_{field}")
        return {key: ready[key] for key in sorted(ready)}
    if type(value) in {tuple, list}:
        sequence = _profile_export_sequence(value, field, maximum=32)
        return tuple(
            _profile_export_json_value(
                item,
                field,
                maximum_text=maximum_text,
                depth=depth + 1,
                nodes=nodes,
            )
            for item in sequence
        )
    raise PermissionError(f"profile_export_document_invalid_{field}")


def _require_profile_export_source_binding(
    command: ProfileExportCommand,
    document: Mapping[str, object],
) -> None:
    if type(command) is not ProfileExportCommand:
        raise TypeError("profile export source binding requires exact command")
    if (
        type(document.get("profile")) is not dict
        or cast(Mapping[str, object], document["profile"])["profile_id"] != str(command.profile_id)
        or cast(Mapping[str, object], document["profile"])["profile_version"]
        != command.expected_version
        or cast(Mapping[str, object], document["profile"])["household_id"]
        != str(command.household_id)
    ):
        raise PermissionError("profile_export_source_binding_mismatch")


def _require_profile_export_artifact_matches_document(
    document: Mapping[str, object],
    artifact: ProfileExportArtifact,
) -> None:
    _require_profile_export_manifest_matches_plaintext(
        _profile_export_json_bytes(document),
        artifact.manifest,
    )


def _require_profile_export_manifest_matches_plaintext(
    plaintext: bytes,
    manifest: BackupManifest,
) -> None:
    if manifest.total_plaintext_bytes != len(plaintext) or not hmac.compare_digest(
        manifest.plaintext_sha256,
        hashlib.sha256(plaintext).hexdigest(),
    ):
        raise PermissionError("profile_export_manifest_mismatch")


def _profile_export_positive_int(value: object, field: str) -> int:
    if type(value) is not int or value < 1 or value > JCS_MAX_SAFE_INTEGER:
        raise PermissionError(f"profile_export_document_invalid_{field}")
    return value


def _profile_export_non_negative_int(value: object, field: str) -> int:
    if type(value) is not int or value < 0 or value > JCS_MAX_SAFE_INTEGER:
        raise PermissionError(f"profile_export_document_invalid_{field}")
    return value


def _profile_export_optional_non_negative_int(value: object, field: str) -> int | None:
    if value is None:
        return None
    return _profile_export_non_negative_int(value, field)


def _profile_export_uuid_text(value: object, field: str) -> str:
    if type(value) is not str:
        raise PermissionError(f"profile_export_document_invalid_{field}")
    try:
        canonical = str(UUID(value))
    except (TypeError, ValueError) as exc:
        raise PermissionError(f"profile_export_document_invalid_{field}") from exc
    if canonical != value:
        raise PermissionError(f"profile_export_document_invalid_{field}")
    return canonical


def _profile_export_optional_uuid_text(value: object, field: str) -> str | None:
    if value is None:
        return None
    return _profile_export_uuid_text(value, field)


def _profile_export_timestamp_text(value: object, field: str) -> str:
    text = _profile_export_text(value, field, maximum=64)
    if (
        len(text) != 27
        or text[4] != "-"
        or text[7] != "-"
        or text[10] != "T"
        or text[13] != ":"
        or text[16] != ":"
        or text[19] != "."
        or text[26] != "Z"
    ):
        raise PermissionError(f"profile_export_document_invalid_{field}")
    try:
        parsed = datetime.fromisoformat(f"{text[:26]}+00:00")
    except ValueError as exc:
        raise PermissionError(f"profile_export_document_invalid_{field}") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None or parsed.microsecond < 0:
        raise PermissionError(f"profile_export_document_invalid_{field}")
    return text


def _profile_export_optional_timestamp_text(value: object, field: str) -> str | None:
    if value is None:
        return None
    return _profile_export_timestamp_text(value, field)


def _profile_export_text(value: object, field: str, *, maximum: int) -> str:
    if type(value) is not str or not 1 <= len(value) <= maximum:
        raise PermissionError(f"profile_export_document_invalid_{field}")
    normalized = normalize("NFC", value)
    if not 1 <= len(normalized) <= maximum:
        raise PermissionError(f"profile_export_document_invalid_{field}")
    return normalized


def _profile_export_optional_text(
    value: object,
    field: str,
    *,
    required: bool,
    maximum: int = 128,
) -> str | None:
    if value is None:
        if required:
            raise PermissionError(f"profile_export_document_invalid_{field}")
        return None
    return _profile_export_text(value, field, maximum=maximum)


def _immutable_json_object(value: Mapping[str, object]) -> Mapping[str, object]:
    snapshot = _immutable_json_value(value)
    if not isinstance(snapshot, Mapping):
        raise TypeError("action result document must be a JSON object")
    return cast(Mapping[str, object], snapshot)


def _immutable_json_value(value: object) -> object:
    if type(value) in {str, int, float, bool} or value is None:
        return value
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, Mapping):
        frozen: dict[str, object] = {}
        for key, item in value.items():
            if type(key) is not str:
                raise TypeError("action result document keys must be text")
            frozen[key] = _immutable_json_value(item)
        return MappingProxyType(frozen)
    if type(value) is tuple:
        return tuple(_immutable_json_value(item) for item in value)
    if type(value) is list:
        return tuple(_immutable_json_value(item) for item in value)
    model_dump = getattr(value, "model_dump", None)
    if callable(model_dump):
        return _immutable_json_value(model_dump(mode="json"))
    raise TypeError("action result document must be JSON compatible")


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


def _sanitize_result_filename(filename: str) -> str:
    extension = _safe_result_extension(filename)
    first_line = filename.splitlines()[0] if filename.splitlines() else ""
    leaf = first_line.replace("\\", "/").rsplit("/", maxsplit=1)[-1]
    stem = leaf.rsplit(".", maxsplit=1)[0] if "." in leaf else leaf
    safe_stem = "".join(
        character if character.isascii() and (character.isalnum() or character in "._-") else "_"
        for character in stem
    ).strip("._-")
    if not safe_stem:
        safe_stem = "action-result"
    safe_stem = safe_stem[:96].rstrip("._-") or "action-result"
    return f"{safe_stem}{extension}"


def _safe_result_extension(filename: str) -> str:
    leaf = filename.replace("\\", "/").rsplit("/", maxsplit=1)[-1]
    if "." not in leaf:
        return ".json"
    extension = leaf.rsplit(".", maxsplit=1)[1].lower()
    if extension.isascii() and extension.isalnum() and 1 <= len(extension) <= 12:
        return f".{extension}"
    return ".json"


__all__ = [
    "ActionResult",
    "ACTION_RESULT_MAX_PAYLOAD_BYTES",
    "LifecycleActionCommandMapper",
    "LifecycleExternalActionProvider",
    "MemoryExportAuthorization",
    "MemoryExportCommand",
    "MemoryExportService",
    "OneTimeActionResultStore",
    "ProfileExportArtifact",
    "ProfileExportArchiveVerifierPort",
    "ProfileExportArchiveWriterPort",
    "ProfileExportBackupKeyProviderPort",
    "ProfileExportCommand",
    "ProfileExportRecipientRepositoryPort",
    "ProfileExportService",
    "ProfileExportTtbkVerifier",
    "ProfileExportVerifierIdentityProviderPort",
    "ProfileTransferManifest",
    "ProfileExportTtbkWriter",
    "memory_export_parameters",
    "profile_delete_parameters",
    "profile_export_parameters",
]
