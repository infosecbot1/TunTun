from __future__ import annotations

import hashlib
import hmac
import secrets
from dataclasses import dataclass
from typing import Annotated, Literal, Self

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from pydantic import Field, field_validator, model_validator
from tuntun_contracts.base import (
    ContractModel,
    ContractParseError,
    canonical_bytes,
    canonical_mapping_bytes,
    parse_contract_json,
    validate_canonical_base64,
)
from tuntun_edge.transport.commissioning import (
    REACHY_GENERATOR_CLEANUP_STATE_ID,
    ArtifactHandle,
    Ed25519KeyId,
    GeneratedReachyMaterialV1,
    IssuedClientMaterialV1,
    MacAddress,
    OwnerOnlyArtifactStorePort,
    ReachyCommissioningRequestV1,
    ReachyCoreEndpointV1,
    Sha256Hex,
    _artifact_handle,
    _b64,
    _canonical_rfc1918_ipv4,
    _canonical_unicast_mac,
    _derive_synthetic_frame_hmac_root,
    _digest_hex,
    _pem,
    _public_ed25519_key_id,
    _synthetic_public_bytes,
    _SyntheticCommissioningAssuranceCapability,
)

CANONICAL_UUID_PATTERN = r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"
SYNTHETIC_ISSUER_STATE_ID = "synthetic-core-issuer-state.v1"
SYNTHETIC_ISSUER_CLEANUP_STATE_ID = "synthetic-core-issuer-cleanup.v1"
MAX_SYNTHETIC_ISSUER_STATE_BYTES = 16_384
MAX_SYNTHETIC_ISSUER_CLEANUP_STATE_BYTES = 16_384
MAX_SYNTHETIC_ISSUER_PENDING_DELETIONS = 64
_RESERVED_COMMISSIONING_ARTIFACT_STATE_IDS = frozenset(
    {
        SYNTHETIC_ISSUER_STATE_ID,
        SYNTHETIC_ISSUER_CLEANUP_STATE_ID,
        REACHY_GENERATOR_CLEANUP_STATE_ID,
    }
)


class PreparedCoreMaterialV1(ContractModel):
    schema_version: Literal["tuntun.core-prepared-commissioning-material.v1"]
    generation: Annotated[int, Field(ge=1)]
    commissioning_uuid: Annotated[str, Field(pattern=CANONICAL_UUID_PATTERN)]
    core_ipv4: Annotated[str, Field(min_length=7, max_length=15)]
    core_link_address: MacAddress
    port: Literal[7443]
    boot_identity_sha256: Sha256Hex
    capability_evidence_sha256: Sha256Hex
    dhcp_reservation_receipt_sha256: Sha256Hex
    household_ca_sha256: Sha256Hex
    certificate_generation: Annotated[int, Field(ge=1)]
    server_key_generation: Annotated[int, Field(ge=1)]
    trust_digest_generation: Annotated[int, Field(ge=1)]
    server_leaf_sha256: Sha256Hex
    server_key_id: Ed25519KeyId
    server_private_key_handle: ArtifactHandle
    server_public_key_sha256: Sha256Hex
    core_hmac_agreement_public_key_b64: Annotated[str, Field(min_length=44, max_length=44)]
    core_hmac_agreement_public_key_sha256: Sha256Hex

    @field_validator("core_ipv4")
    @classmethod
    def canonical_rfc1918_core_ipv4(cls, value: str) -> str:
        return _canonical_rfc1918_ipv4(value, label="core endpoint")

    @field_validator("core_link_address")
    @classmethod
    def canonical_unicast_link_address(cls, value: str) -> str:
        return _canonical_unicast_mac(value, label="core link address")

    @field_validator("core_hmac_agreement_public_key_b64")
    @classmethod
    def canonical_core_public_key_b64(cls, value: str) -> str:
        return validate_canonical_base64(value, expected_bytes=32, label="Core public key")

    @field_validator("server_private_key_handle")
    @classmethod
    def server_private_key_handle_is_not_reserved(cls, value: str) -> str:
        if value in _RESERVED_COMMISSIONING_ARTIFACT_STATE_IDS:
            raise ValueError("synthetic issuer state identifier is reserved")
        return value

    @model_validator(mode="after")
    def generations_match(self) -> Self:
        if {
            self.generation,
            self.certificate_generation,
            self.server_key_generation,
            self.trust_digest_generation,
        } != {self.generation}:
            raise ValueError("core commissioning material contains mixed generations")
        return self


class LegacyPreparedCoreMaterialV1(ContractModel):
    schema_version: Literal["tuntun.core-prepared-commissioning-material.v1"]
    generation: Annotated[int, Field(ge=1)]
    commissioning_uuid: Annotated[str, Field(pattern=CANONICAL_UUID_PATTERN)]
    core_ipv4: Annotated[str, Field(min_length=7, max_length=15)]
    core_link_address: MacAddress
    port: Literal[7443]
    boot_identity_sha256: Sha256Hex
    capability_evidence_sha256: Sha256Hex
    dhcp_reservation_receipt_sha256: Sha256Hex
    household_ca_sha256: Sha256Hex
    certificate_generation: Annotated[int, Field(ge=1)]
    server_key_generation: Annotated[int, Field(ge=1)]
    trust_digest_generation: Annotated[int, Field(ge=1)]
    server_leaf_sha256: Sha256Hex
    server_key_id: ArtifactHandle
    server_public_key_sha256: Sha256Hex
    core_hmac_agreement_public_key_b64: Annotated[str, Field(min_length=44, max_length=44)]
    core_hmac_agreement_public_key_sha256: Sha256Hex

    @field_validator("core_ipv4")
    @classmethod
    def canonical_rfc1918_core_ipv4(cls, value: str) -> str:
        return _canonical_rfc1918_ipv4(value, label="core endpoint")

    @field_validator("core_link_address")
    @classmethod
    def canonical_unicast_link_address(cls, value: str) -> str:
        return _canonical_unicast_mac(value, label="core link address")

    @field_validator("core_hmac_agreement_public_key_b64")
    @classmethod
    def canonical_core_public_key_b64(cls, value: str) -> str:
        return validate_canonical_base64(value, expected_bytes=32, label="Core public key")

    @model_validator(mode="after")
    def generations_match(self) -> Self:
        if {
            self.generation,
            self.certificate_generation,
            self.server_key_generation,
            self.trust_digest_generation,
        } != {self.generation}:
            raise ValueError("core commissioning material contains mixed generations")
        return self


class SyntheticCoreIssuerLifecycleV1(ContractModel):
    schema_version: Literal["tuntun.synthetic-core-issuer-lifecycle.v1"]
    active_generation: Annotated[int, Field(ge=1)] | None
    staged_generations: tuple[PreparedCoreMaterialV1, ...] = ()
    revoked_generations: tuple[Annotated[int, Field(ge=1)], ...] = ()

    @field_validator("staged_generations")
    @classmethod
    def staged_generations_are_unique(
        cls,
        value: tuple[PreparedCoreMaterialV1, ...],
    ) -> tuple[PreparedCoreMaterialV1, ...]:
        generations = tuple(item.generation for item in value)
        if len(set(generations)) != len(generations):
            raise ValueError("synthetic issuer staged generations must be unique")
        if tuple(sorted(generations)) != generations:
            raise ValueError("synthetic issuer staged generations must be sorted")
        handles = tuple(item.server_private_key_handle for item in value)
        if len(set(handles)) != len(handles):
            raise ValueError("synthetic issuer staged private key handles must be unique")
        return value

    @field_validator("revoked_generations")
    @classmethod
    def revoked_generations_are_unique(cls, value: tuple[int, ...]) -> tuple[int, ...]:
        if len(set(value)) != len(value):
            raise ValueError("synthetic issuer revoked generations must be unique")
        if tuple(sorted(value)) != value:
            raise ValueError("synthetic issuer revoked generations must be sorted")
        return value

    @model_validator(mode="after")
    def active_generation_is_staged(self) -> Self:
        staged_generations = {item.generation for item in self.staged_generations}
        revoked_generations = set(self.revoked_generations)
        if self.active_generation is not None and self.active_generation not in staged_generations:
            raise ValueError("synthetic issuer active generation must be staged")
        if staged_generations & revoked_generations:
            raise ValueError("synthetic issuer revoked generations must not be staged")
        if self.active_generation is not None and self.active_generation in revoked_generations:
            raise ValueError("synthetic issuer active generation must not be revoked")
        return self


class SyntheticCoreIssuerCleanupV1(ContractModel):
    schema_version: Literal["tuntun.synthetic-core-issuer-cleanup.v1"]
    pending_private_key_deletions: Annotated[
        tuple[ArtifactHandle, ...],
        Field(max_length=MAX_SYNTHETIC_ISSUER_PENDING_DELETIONS),
    ] = ()

    @field_validator("pending_private_key_deletions")
    @classmethod
    def pending_private_key_deletions_are_unique_and_sorted(
        cls,
        value: tuple[str, ...],
    ) -> tuple[str, ...]:
        if any(handle in _RESERVED_COMMISSIONING_ARTIFACT_STATE_IDS for handle in value):
            raise ValueError("synthetic issuer state identifiers are reserved")
        if len(set(value)) != len(value):
            raise ValueError("synthetic issuer pending private key deletions must be unique")
        if tuple(sorted(value)) != value:
            raise ValueError("synthetic issuer pending private key deletions must be sorted")
        return value


class LegacySyntheticCoreIssuerLifecycleV1(ContractModel):
    schema_version: Literal["tuntun.synthetic-core-issuer-lifecycle.v1"]
    active_generation: Annotated[int, Field(ge=1)] | None
    staged_generations: tuple[LegacyPreparedCoreMaterialV1, ...] = ()
    revoked_generations: tuple[Annotated[int, Field(ge=1)], ...] = ()

    @field_validator("staged_generations")
    @classmethod
    def staged_generations_are_unique(
        cls,
        value: tuple[LegacyPreparedCoreMaterialV1, ...],
    ) -> tuple[LegacyPreparedCoreMaterialV1, ...]:
        generations = tuple(item.generation for item in value)
        if len(set(generations)) != len(generations):
            raise ValueError("synthetic issuer staged generations must be unique")
        if tuple(sorted(generations)) != generations:
            raise ValueError("synthetic issuer staged generations must be sorted")
        return value

    @field_validator("revoked_generations")
    @classmethod
    def revoked_generations_are_unique(cls, value: tuple[int, ...]) -> tuple[int, ...]:
        if len(set(value)) != len(value):
            raise ValueError("synthetic issuer revoked generations must be unique")
        if tuple(sorted(value)) != value:
            raise ValueError("synthetic issuer revoked generations must be sorted")
        return value

    @model_validator(mode="after")
    def active_generation_is_staged(self) -> Self:
        staged_generations = {item.generation for item in self.staged_generations}
        revoked_generations = set(self.revoked_generations)
        if self.active_generation is not None and self.active_generation not in staged_generations:
            raise ValueError("synthetic issuer active generation must be staged")
        if staged_generations & revoked_generations:
            raise ValueError("synthetic issuer revoked generations must not be staged")
        if self.active_generation is not None and self.active_generation in revoked_generations:
            raise ValueError("synthetic issuer active generation must not be revoked")
        return self


@dataclass(frozen=True, slots=True)
class _LoadedSyntheticCoreIssuerLifecycle:
    active_generation: int | None
    staged_generations: tuple[PreparedCoreMaterialV1, ...]
    legacy_staged_generations: tuple[LegacyPreparedCoreMaterialV1, ...]
    revoked_generations: tuple[int, ...]
    storage_bytes: bytes | None


@dataclass(frozen=True, slots=True)
class _ProposedSyntheticCoreIssuerLifecycle:
    active_generation: int | None
    staged_generations: tuple[PreparedCoreMaterialV1, ...]
    legacy_staged_generations: tuple[LegacyPreparedCoreMaterialV1, ...]
    revoked_generations: tuple[int, ...]
    lifecycle: SyntheticCoreIssuerLifecycleV1


@dataclass(frozen=True, slots=True)
class _PendingSyntheticCoreIssuerLifecycleUpdate:
    proposed: _ProposedSyntheticCoreIssuerLifecycle
    lifecycle_bytes: bytes
    cleanup_private_key_handles: tuple[str, ...]
    not_published_private_key_handles: tuple[str, ...]


class SyntheticCoreCommissioningIssuer:
    def __init__(self, *, state_store: OwnerOnlyArtifactStorePort | None = None) -> None:
        self._state_store = state_store
        lifecycle = self._load_lifecycle()
        self.active_generation: int | None = lifecycle.active_generation
        self.staged_generations: dict[int, PreparedCoreMaterialV1] = {
            prepared.generation: prepared for prepared in lifecycle.staged_generations
        }
        self._legacy_staged_generations: dict[int, LegacyPreparedCoreMaterialV1] = {
            prepared.generation: prepared for prepared in lifecycle.legacy_staged_generations
        }
        self.revoked_generations: list[int] = list(lifecycle.revoked_generations)
        self._lifecycle_storage_bytes = lifecycle.storage_bytes
        self._pending_private_key_deletions = self._load_pending_private_key_deletions()
        self._pending_lifecycle_update: _PendingSyntheticCoreIssuerLifecycleUpdate | None = None

    def begin_generation(
        self,
        *,
        request: ReachyCommissioningRequestV1,
        generation: int,
    ) -> PreparedCoreMaterialV1:
        state_store = self._require_state_store()
        self._reconcile_pending_lifecycle_update()
        self._drain_pending_private_key_deletions()
        suffix = secrets.token_hex(8)
        core_public = _synthetic_public_bytes("core-hmac-agreement", generation, suffix)
        server_private_key = Ed25519PrivateKey.generate()
        server_private = server_private_key.private_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PrivateFormat.Raw,
            encryption_algorithm=serialization.NoEncryption(),
        )
        server_public = server_private_key.public_key().public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw,
        )
        server_private_key_handle = _artifact_handle("reachy-server", generation, suffix)
        prepared = PreparedCoreMaterialV1(
            schema_version="tuntun.core-prepared-commissioning-material.v1",
            generation=generation,
            commissioning_uuid=request.commissioning_uuid,
            core_ipv4=request.core_ipv4,
            core_link_address=request.core_link_address,
            port=request.port,
            boot_identity_sha256=request.boot_identity_sha256,
            capability_evidence_sha256=request.capability_evidence_sha256,
            dhcp_reservation_receipt_sha256=request.dhcp_reservation_receipt_sha256,
            household_ca_sha256=_digest_hex("household-ca", generation, suffix),
            certificate_generation=generation,
            server_key_generation=generation,
            trust_digest_generation=generation,
            server_leaf_sha256=_digest_hex("server-leaf", generation, suffix),
            server_key_id=_public_ed25519_key_id("reachy-server", generation),
            server_private_key_handle=server_private_key_handle,
            server_public_key_sha256=hashlib.sha256(server_public).hexdigest(),
            core_hmac_agreement_public_key_b64=_b64(core_public),
            core_hmac_agreement_public_key_sha256=hashlib.sha256(core_public).hexdigest(),
        )
        self._queue_private_key_deletions((server_private_key_handle,))
        state_store.write(server_private_key_handle, server_private)
        previous_prepared = self.staged_generations.get(generation)
        proposed_staged = dict(self.staged_generations)
        proposed_legacy_staged = dict(self._legacy_staged_generations)
        proposed_staged[generation] = prepared
        proposed_legacy_staged.pop(generation, None)
        proposed = self._propose_lifecycle(
            active_generation=self.active_generation,
            staged_generations=proposed_staged,
            legacy_staged_generations=proposed_legacy_staged,
            revoked_generations=self.revoked_generations,
        )
        cleanup_handles = (
            () if previous_prepared is None else (previous_prepared.server_private_key_handle,)
        )
        self._publish_lifecycle_update(
            proposed,
            cleanup_private_key_handles=cleanup_handles,
            not_published_private_key_handles=(server_private_key_handle,),
        )
        return prepared

    def complete_generation(
        self,
        *,
        prepared: PreparedCoreMaterialV1,
        reachy_material: GeneratedReachyMaterialV1,
    ) -> IssuedClientMaterialV1:
        if type(prepared) is not PreparedCoreMaterialV1:
            raise PermissionError("commissioning_generation_not_staged")
        if prepared.generation != reachy_material.generation:
            raise PermissionError("commissioning_public_material_generation_mismatch")
        if self.staged_generations.get(prepared.generation) != prepared:
            raise PermissionError("commissioning_generation_not_staged")
        request = ReachyCommissioningRequestV1(
            schema_version="tuntun.reachy-commissioning-request.v1",
            commissioning_uuid=prepared.commissioning_uuid,
            core_ipv4=prepared.core_ipv4,
            core_link_address=prepared.core_link_address,
            port=prepared.port,
            boot_identity_sha256=prepared.boot_identity_sha256,
            capability_evidence_sha256=prepared.capability_evidence_sha256,
            dhcp_reservation_receipt_sha256=prepared.dhcp_reservation_receipt_sha256,
        )
        hmac_root = _derive_synthetic_frame_hmac_root(
            request=request,
            generation=prepared.generation,
            core_public_key_b64=prepared.core_hmac_agreement_public_key_b64,
            reachy_public_key_b64=reachy_material.hmac_agreement_public_key_b64,
        )
        hmac_key_sha256 = hashlib.sha256(hmac_root).hexdigest()
        if not hmac.compare_digest(hmac_key_sha256, reachy_material.hmac_key_sha256):
            raise PermissionError("commissioning_hmac_derivation_mismatch")
        certificate_payload = canonical_mapping_bytes(
            {
                "client_tls_public_key_sha256": reachy_material.client_tls_public_key_sha256,
                "generation": reachy_material.generation,
                "issuer_server_key_id": prepared.server_key_id,
            }
        )
        certificate_pem = _pem("CERTIFICATE", certificate_payload)
        return IssuedClientMaterialV1(
            schema_version="tuntun.issued-client-commissioning-material.v1",
            generation=prepared.generation,
            client_certificate_pem=certificate_pem,
            client_certificate_sha256=hashlib.sha256(certificate_payload).hexdigest(),
            hmac_key_sha256=hmac_key_sha256,
        )

    def activate_staged_generation(
        self,
        *,
        generation: int,
        endpoint: ReachyCoreEndpointV1,
    ) -> None:
        if endpoint.generation != generation:
            raise PermissionError("endpoint_generation_mismatch")
        self._reconcile_pending_lifecycle_update()
        self._drain_pending_private_key_deletions()
        prepared = self.staged_generations.get(generation)
        legacy_prepared = self._legacy_staged_generations.get(generation)
        if prepared is not None:
            _require_endpoint_matches_prepared_core_material(prepared, endpoint)
        elif legacy_prepared is not None:
            _require_endpoint_matches_prepared_core_material(legacy_prepared, endpoint)
            raise PermissionError("legacy_staged_activation_recommission_required")
        else:
            raise PermissionError("commissioning_generation_not_staged")
        retired_prepared = {
            staged_generation: staged
            for staged_generation, staged in self.staged_generations.items()
            if staged_generation < generation
        }
        retired_legacy_prepared = {
            staged_generation: staged
            for staged_generation, staged in self._legacy_staged_generations.items()
            if staged_generation < generation
        }
        proposed_staged = dict(self.staged_generations)
        proposed_legacy_staged = dict(self._legacy_staged_generations)
        proposed_revoked_generations = list(self.revoked_generations)
        for staged_generation in retired_prepared:
            proposed_staged.pop(staged_generation, None)
        for staged_generation in retired_legacy_prepared:
            proposed_legacy_staged.pop(staged_generation, None)
        for staged_generation in (*retired_prepared, *retired_legacy_prepared):
            if staged_generation not in proposed_revoked_generations:
                proposed_revoked_generations.append(staged_generation)
        proposed_revoked_generations.sort()
        proposed = self._propose_lifecycle(
            active_generation=generation,
            staged_generations=proposed_staged,
            legacy_staged_generations=proposed_legacy_staged,
            revoked_generations=proposed_revoked_generations,
        )
        self._publish_lifecycle_update(
            proposed,
            cleanup_private_key_handles=tuple(
                retired.server_private_key_handle for retired in retired_prepared.values()
            ),
        )

    def abort_staged_generation(self, generation: int) -> None:
        self._reconcile_pending_lifecycle_update()
        self._drain_pending_private_key_deletions()
        if self.active_generation == generation:
            return
        prepared = self.staged_generations.get(generation)
        legacy_prepared = self._legacy_staged_generations.get(generation)
        if prepared is None and legacy_prepared is None:
            return
        proposed_staged = dict(self.staged_generations)
        proposed_legacy_staged = dict(self._legacy_staged_generations)
        proposed_staged.pop(generation, None)
        proposed_legacy_staged.pop(generation, None)
        proposed = self._propose_lifecycle(
            active_generation=self.active_generation,
            staged_generations=proposed_staged,
            legacy_staged_generations=proposed_legacy_staged,
            revoked_generations=self.revoked_generations,
        )
        cleanup_handles = () if prepared is None else (prepared.server_private_key_handle,)
        self._publish_lifecycle_update(
            proposed,
            cleanup_private_key_handles=cleanup_handles,
        )

    def prepare_revoke_generation(self, *, endpoint: ReachyCoreEndpointV1) -> None:
        self._reconcile_pending_lifecycle_update()
        self._drain_pending_private_key_deletions()
        prepared = self.staged_generations.get(endpoint.generation)
        legacy_prepared = self._legacy_staged_generations.get(endpoint.generation)
        if prepared is not None:
            _require_endpoint_matches_prepared_core_material(prepared, endpoint)
            self._queue_private_key_deletions((prepared.server_private_key_handle,))
            return
        if legacy_prepared is not None:
            _require_endpoint_matches_prepared_core_material(legacy_prepared, endpoint)
            return
        if (
            endpoint.generation in self.revoked_generations
            and self.active_generation != endpoint.generation
        ):
            return
        raise PermissionError("commissioning_generation_not_staged")

    def revoke_generation(self, *, endpoint: ReachyCoreEndpointV1) -> None:
        self._reconcile_pending_lifecycle_update()
        self._drain_pending_private_key_deletions()
        previous_active_generation = self.active_generation
        prepared = self.staged_generations.get(endpoint.generation)
        legacy_prepared = self._legacy_staged_generations.get(endpoint.generation)
        if prepared is not None:
            _require_endpoint_matches_prepared_core_material(prepared, endpoint)
        elif legacy_prepared is not None:
            _require_endpoint_matches_prepared_core_material(legacy_prepared, endpoint)
        else:
            if (
                endpoint.generation in self.revoked_generations
                and self.active_generation != endpoint.generation
            ):
                return
            raise PermissionError("commissioning_generation_not_staged")
        if endpoint.generation not in self.revoked_generations:
            proposed_revoked_generations = [*self.revoked_generations, endpoint.generation]
            proposed_revoked_generations.sort()
        else:
            proposed_revoked_generations = list(self.revoked_generations)
        proposed_active_generation = previous_active_generation
        if proposed_active_generation == endpoint.generation:
            proposed_active_generation = None
        proposed_staged = dict(self.staged_generations)
        proposed_legacy_staged = dict(self._legacy_staged_generations)
        proposed_staged.pop(endpoint.generation, None)
        proposed_legacy_staged.pop(endpoint.generation, None)
        proposed = self._propose_lifecycle(
            active_generation=proposed_active_generation,
            staged_generations=proposed_staged,
            legacy_staged_generations=proposed_legacy_staged,
            revoked_generations=proposed_revoked_generations,
        )
        cleanup_handles = () if prepared is None else (prepared.server_private_key_handle,)
        self._publish_lifecycle_update(
            proposed,
            cleanup_private_key_handles=cleanup_handles,
        )

    def commissioning_assurance(self) -> object:
        return _SyntheticCommissioningAssuranceCapability()

    def _load_lifecycle(self) -> _LoadedSyntheticCoreIssuerLifecycle:
        if self._state_store is None:
            return _LoadedSyntheticCoreIssuerLifecycle(
                active_generation=None,
                staged_generations=(),
                legacy_staged_generations=(),
                revoked_generations=(),
                storage_bytes=None,
            )
        try:
            raw = self._state_store.read(SYNTHETIC_ISSUER_STATE_ID)
        except FileNotFoundError:
            return _LoadedSyntheticCoreIssuerLifecycle(
                active_generation=None,
                staged_generations=(),
                legacy_staged_generations=(),
                revoked_generations=(),
                storage_bytes=None,
            )
        try:
            lifecycle = parse_contract_json(
                SyntheticCoreIssuerLifecycleV1,
                raw,
                max_bytes=MAX_SYNTHETIC_ISSUER_STATE_BYTES,
                require_canonical=True,
            )
        except ContractParseError as current_error:
            try:
                legacy = parse_contract_json(
                    LegacySyntheticCoreIssuerLifecycleV1,
                    raw,
                    max_bytes=MAX_SYNTHETIC_ISSUER_STATE_BYTES,
                    require_canonical=True,
                )
            except ContractParseError:
                raise current_error from None
            return _LoadedSyntheticCoreIssuerLifecycle(
                active_generation=legacy.active_generation,
                staged_generations=(),
                legacy_staged_generations=legacy.staged_generations,
                revoked_generations=legacy.revoked_generations,
                storage_bytes=raw,
            )
        for prepared in lifecycle.staged_generations:
            _require_synthetic_core_server_private_key(self._state_store, prepared)
        return _LoadedSyntheticCoreIssuerLifecycle(
            active_generation=lifecycle.active_generation,
            staged_generations=lifecycle.staged_generations,
            legacy_staged_generations=(),
            revoked_generations=lifecycle.revoked_generations,
            storage_bytes=raw,
        )

    def _load_pending_private_key_deletions(self) -> set[str]:
        if self._state_store is None:
            return set()
        try:
            raw = self._state_store.read(SYNTHETIC_ISSUER_CLEANUP_STATE_ID)
        except FileNotFoundError:
            return set()
        cleanup = parse_contract_json(
            SyntheticCoreIssuerCleanupV1,
            raw,
            max_bytes=MAX_SYNTHETIC_ISSUER_CLEANUP_STATE_BYTES,
            require_canonical=True,
        )
        return set(cleanup.pending_private_key_deletions)

    def _persist_lifecycle(
        self,
        lifecycle: SyntheticCoreIssuerLifecycleV1 | None = None,
    ) -> None:
        if self._state_store is None:
            return
        if lifecycle is None:
            lifecycle = self._current_lifecycle()
        lifecycle_bytes = canonical_bytes(lifecycle)
        self._state_store.write(SYNTHETIC_ISSUER_STATE_ID, lifecycle_bytes)
        self._lifecycle_storage_bytes = lifecycle_bytes

    def _current_lifecycle(self) -> SyntheticCoreIssuerLifecycleV1:
        return self._propose_lifecycle(
            active_generation=self.active_generation,
            staged_generations=self.staged_generations,
            legacy_staged_generations=self._legacy_staged_generations,
            revoked_generations=self.revoked_generations,
        ).lifecycle

    def _propose_lifecycle(
        self,
        *,
        active_generation: int | None,
        staged_generations: dict[int, PreparedCoreMaterialV1],
        legacy_staged_generations: dict[int, LegacyPreparedCoreMaterialV1],
        revoked_generations: list[int] | tuple[int, ...],
    ) -> _ProposedSyntheticCoreIssuerLifecycle:
        if active_generation is None or active_generation in staged_generations:
            lifecycle_active_generation = active_generation
        elif active_generation in legacy_staged_generations:
            lifecycle_active_generation = None
        else:
            raise ValueError("synthetic issuer active generation must be staged")
        staged = tuple(staged_generations[generation] for generation in sorted(staged_generations))
        legacy_staged = tuple(
            legacy_staged_generations[generation]
            for generation in sorted(legacy_staged_generations)
        )
        revoked = tuple(revoked_generations)
        lifecycle = SyntheticCoreIssuerLifecycleV1(
            schema_version="tuntun.synthetic-core-issuer-lifecycle.v1",
            active_generation=lifecycle_active_generation,
            staged_generations=staged,
            revoked_generations=revoked,
        )
        return _ProposedSyntheticCoreIssuerLifecycle(
            active_generation=active_generation,
            staged_generations=staged,
            legacy_staged_generations=legacy_staged,
            revoked_generations=revoked,
            lifecycle=lifecycle,
        )

    def _publish_lifecycle_update(
        self,
        proposed: _ProposedSyntheticCoreIssuerLifecycle,
        *,
        cleanup_private_key_handles: tuple[str, ...] = (),
        not_published_private_key_handles: tuple[str, ...] = (),
    ) -> None:
        lifecycle_bytes = canonical_bytes(proposed.lifecycle)
        queued_private_key_handles = tuple(
            sorted({*cleanup_private_key_handles, *not_published_private_key_handles})
        )
        pending = _PendingSyntheticCoreIssuerLifecycleUpdate(
            proposed=proposed,
            lifecycle_bytes=lifecycle_bytes,
            cleanup_private_key_handles=cleanup_private_key_handles,
            not_published_private_key_handles=not_published_private_key_handles,
        )
        self._pending_lifecycle_update = pending
        try:
            self._queue_private_key_deletions(queued_private_key_handles)
        except Exception:
            self._pending_lifecycle_update = None
            self._delete_private_key_handles(not_published_private_key_handles)
            raise
        try:
            self._persist_lifecycle(proposed.lifecycle)
        except Exception as publish_error:
            status = self._persisted_lifecycle_status(proposed.lifecycle)
            if status == "published":
                self._apply_proposed_lifecycle(proposed, lifecycle_bytes)
                self._pending_lifecycle_update = None
                try:
                    self._drain_pending_private_key_deletions()
                except Exception as cleanup_error:
                    publish_error.add_note(
                        f"synthetic core private key cleanup failed: {cleanup_error}"
                    )
            elif status == "not_published":
                try:
                    self._drain_pending_private_key_deletions()
                except Exception as cleanup_error:
                    publish_error.add_note(
                        f"synthetic core cleanup journal update failed: {cleanup_error}"
                    )
                else:
                    self._pending_lifecycle_update = None
            raise
        self._apply_proposed_lifecycle(proposed, lifecycle_bytes)
        self._pending_lifecycle_update = None
        self._drain_pending_private_key_deletions()

    def _reconcile_pending_lifecycle_update(self) -> None:
        pending = self._pending_lifecycle_update
        if pending is None:
            return
        status = self._persisted_lifecycle_status(pending.proposed.lifecycle)
        if status == "published":
            self._apply_proposed_lifecycle(pending.proposed, pending.lifecycle_bytes)
            self._pending_lifecycle_update = None
            self._drain_pending_private_key_deletions()
            return
        if status == "not_published":
            self._drain_pending_private_key_deletions()
            self._pending_lifecycle_update = None
            return
        raise OSError("synthetic_core_issuer_lifecycle_reconciliation_ambiguous")

    def _apply_proposed_lifecycle(
        self,
        proposed: _ProposedSyntheticCoreIssuerLifecycle,
        storage_bytes: bytes,
    ) -> None:
        self.active_generation = proposed.active_generation
        self.staged_generations = {
            prepared.generation: prepared for prepared in proposed.staged_generations
        }
        self._legacy_staged_generations = {
            prepared.generation: prepared for prepared in proposed.legacy_staged_generations
        }
        self.revoked_generations = list(proposed.revoked_generations)
        self._lifecycle_storage_bytes = storage_bytes

    def _queue_private_key_deletions(self, handles: tuple[str, ...]) -> None:
        if not handles:
            return
        updated = self._pending_private_key_deletions | set(handles)
        self._persist_pending_private_key_deletions(updated)
        self._pending_private_key_deletions = updated

    def _unqueue_private_key_deletions(self, handles: tuple[str, ...]) -> None:
        if not handles:
            return
        updated = self._pending_private_key_deletions - set(handles)
        self._persist_pending_private_key_deletions(updated)
        self._pending_private_key_deletions = updated

    def _persist_pending_private_key_deletions(self, handles: set[str]) -> None:
        if self._state_store is None:
            return
        if not handles:
            self._state_store.delete(SYNTHETIC_ISSUER_CLEANUP_STATE_ID)
            return
        cleanup = SyntheticCoreIssuerCleanupV1(
            schema_version="tuntun.synthetic-core-issuer-cleanup.v1",
            pending_private_key_deletions=tuple(sorted(handles)),
        )
        self._state_store.write(SYNTHETIC_ISSUER_CLEANUP_STATE_ID, canonical_bytes(cleanup))

    def _drain_pending_private_key_deletions(self) -> None:
        if not self._pending_private_key_deletions:
            return
        referenced_handles = {
            prepared.server_private_key_handle for prepared in self.staged_generations.values()
        }
        state_store = self._require_state_store()
        remaining = set(self._pending_private_key_deletions)
        for handle in sorted(self._pending_private_key_deletions):
            if handle in referenced_handles:
                continue
            state_store.delete(handle)
            remaining.remove(handle)
        self._persist_pending_private_key_deletions(remaining)
        self._pending_private_key_deletions = remaining

    def _delete_private_key_handles(self, handles: tuple[str, ...]) -> None:
        if not handles:
            return
        state_store = self._require_state_store()
        for handle in handles:
            state_store.delete(handle)

    def _persisted_lifecycle_status(
        self,
        lifecycle: SyntheticCoreIssuerLifecycleV1,
    ) -> Literal["published", "not_published", "ambiguous"]:
        if self._state_store is None:
            return "not_published"
        expected = canonical_bytes(lifecycle)
        try:
            visible = self._state_store.read(SYNTHETIC_ISSUER_STATE_ID)
        except FileNotFoundError:
            if self._lifecycle_storage_bytes is None:
                return "not_published"
            return "ambiguous"
        except Exception:
            return "ambiguous"
        if hmac.compare_digest(visible, expected):
            return "published"
        if self._lifecycle_storage_bytes is not None and hmac.compare_digest(
            visible,
            self._lifecycle_storage_bytes,
        ):
            return "not_published"
        return "ambiguous"

    def _require_state_store(self) -> OwnerOnlyArtifactStorePort:
        if self._state_store is None:
            raise RuntimeError("synthetic_core_issuer_state_store_required")
        return self._state_store


def _require_endpoint_matches_prepared_core_material(
    prepared: PreparedCoreMaterialV1 | LegacyPreparedCoreMaterialV1,
    endpoint: ReachyCoreEndpointV1,
) -> None:
    expected_values = {
        "commissioning_uuid": prepared.commissioning_uuid,
        "generation": prepared.generation,
        "certificate_generation": prepared.certificate_generation,
        "server_key_generation": prepared.server_key_generation,
        "trust_digest_generation": prepared.trust_digest_generation,
        "core_ipv4": prepared.core_ipv4,
        "core_link_address": prepared.core_link_address,
        "port": prepared.port,
        "household_ca_sha256": prepared.household_ca_sha256,
        "server_leaf_sha256": prepared.server_leaf_sha256,
        "server_key_id": prepared.server_key_id,
        "server_public_key_sha256": prepared.server_public_key_sha256,
        "dhcp_reservation_receipt_sha256": prepared.dhcp_reservation_receipt_sha256,
        "boot_identity_sha256": prepared.boot_identity_sha256,
        "capability_evidence_sha256": prepared.capability_evidence_sha256,
    }
    for field_name, expected in expected_values.items():
        if getattr(endpoint, field_name) != expected:
            raise PermissionError("commissioning_staged_endpoint_mismatch")


def _require_synthetic_core_server_private_key(
    state_store: OwnerOnlyArtifactStorePort,
    prepared: PreparedCoreMaterialV1,
) -> None:
    try:
        private_bytes = state_store.read(prepared.server_private_key_handle)
    except FileNotFoundError as error:
        raise PermissionError("synthetic_core_server_private_key_missing") from error
    if type(private_bytes) is not bytes or len(private_bytes) != 32:
        raise PermissionError("synthetic_core_server_private_key_invalid")
    try:
        private_key = Ed25519PrivateKey.from_private_bytes(private_bytes)
    except ValueError as error:
        raise PermissionError("synthetic_core_server_private_key_invalid") from error
    public_bytes = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    if not hmac.compare_digest(
        hashlib.sha256(public_bytes).hexdigest(),
        prepared.server_public_key_sha256,
    ):
        raise PermissionError("synthetic_core_server_private_key_public_digest_mismatch")
