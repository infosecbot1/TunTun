from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol, cast
from uuid import UUID

from tuntun_contracts.base import Sensitivity
from tuntun_contracts.memory import (
    MemoryAudience,
    MemoryKind,
    MemoryQuery,
    MemoryReadContext,
    MemoryRecord,
)
from tuntun_contracts.ports import ClockPort
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.child_memory_decisions import child_memory_record_authority
from tuntun_core.adapters.sqlcipher.memory_repository import (
    _memory_content_from_json,
    _sensitivity_values_up_to,
)
from tuntun_core.domain.profile import ConsentPurpose, ConsentReceipt
from tuntun_core.services.identity.consent import ConsentDenied
from tuntun_core.services.memory.child_authority import (
    AuthenticatedChildMemoryRecordAuthority,
    MemoryChildAuthorityCommitments,
)
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWork
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol

MemoryProjectionPurpose = Literal["recall", "profile_export", "single_export"]
_PURPOSES = frozenset({"recall", "profile_export", "single_export"})
_CHILDREN = frozenset({"k2", "n1"})
_ADULTS = frozenset({"owner", "adult"})


class ChildMemoryConsentVerifierPort(Protocol):
    async def require_current_in_uow(
        self, uow: IdentityUnitOfWork, subject_id: UUID, purpose: ConsentPurpose, now: datetime
    ) -> ConsentReceipt: ...


@dataclass(frozen=True, slots=True)
class MemoryReadMetadata:
    memory_id: UUID
    household_id: UUID
    subject_id: UUID
    version: int
    kind: MemoryKind
    audience: MemoryAudience
    sensitivity: Sensitivity
    valid_until: datetime | None
    child_authority: AuthenticatedChildMemoryRecordAuthority | None
    created_at: datetime
    updated_at: datetime
    approved_proposal_id: UUID
    source_receipt_ids: tuple[UUID, ...]
    historically_child_bound: bool

    def __post_init__(self) -> None:
        if (
            any(
                type(value) is not UUID
                for value in (
                    self.memory_id,
                    self.household_id,
                    self.subject_id,
                    self.approved_proposal_id,
                )
            )
            or type(self.version) is not int
            or self.version < 1
            or type(self.kind) is not MemoryKind
            or type(self.audience) is not MemoryAudience
            or type(self.sensitivity) is not Sensitivity
            or type(self.source_receipt_ids) is not tuple
            or any(type(value) is not UUID for value in self.source_receipt_ids)
            or type(self.historically_child_bound) is not bool
            or (
                self.child_authority is not None
                and type(self.child_authority) is not AuthenticatedChildMemoryRecordAuthority
            )
        ):
            raise TypeError("memory metadata requires exact immutable values")
        utc_storage(self.created_at)
        utc_storage(self.updated_at)
        if self.valid_until is not None:
            utc_storage(self.valid_until)


@dataclass(frozen=True, slots=True)
class MemoryProjectionAuthorization:
    may_read_body: bool
    metadata: MemoryReadMetadata
    context: MemoryReadContext
    purpose: MemoryProjectionPurpose
    checked_at: datetime
    current_child_consent_receipt_id: UUID | None
    current_subject_authority_generation: int
    current_guardian_generation: int | None


def current_memory_owner_generation(
    tx: UnitOfWorkProtocol, household_id: UUID, actor_id: UUID
) -> int | None:
    row = (
        tx.exec_driver_sql(
            "SELECT o.owner_generation,s.authority_generation,s.active,"
            "s.revoked_at,s.profile_class "
            "FROM current_owner_authority o JOIN subjects s "
            "ON s.id=o.subject_id AND s.household_id=o.household_id "
            "WHERE o.household_id=? AND o.subject_id=?",
            (str(household_id), str(actor_id)),
        )
        .mappings()
        .first()
    )
    if row is None:
        return None
    if type(row["owner_generation"]) is not int or type(row["authority_generation"]) is not int:
        raise ValueError("memory owner authority corrupt")
    if (
        row["owner_generation"] < 1
        or row["owner_generation"] != row["authority_generation"]
        or row["profile_class"] != "owner"
        or row["active"] != 1
        or row["revoked_at"] is not None
    ):
        return None
    return row["owner_generation"]


def _metadata_json(tx: UnitOfWorkProtocol, memory_id: UUID) -> str | None:
    # The exact-version join never treats retained history as current evidence.
    row = (
        tx.exec_driver_sql(
            "SELECT m.memory_id,m.household_id,m.subject_id,m.version,m.kind,m.audience,"
            "m.sensitivity,m.valid_until,m.created_at,m.updated_at,m.approved_proposal_id,"
            "m.source_receipt_ids_json,a.memory_version AS authority_version,"
            "(EXISTS(SELECT 1 FROM memory_record_child_authorities h WHERE "
            "h.memory_id=m.memory_id) "
            "OR EXISTS(SELECT 1 FROM memory_proposal_child_authorities p "
            "WHERE p.proposal_id=m.approved_proposal_id)) AS historically_child_bound "
            "FROM memory_records m LEFT JOIN memory_record_child_authorities a "
            "ON a.memory_id=m.memory_id AND a.memory_version=m.version "
            "WHERE m.memory_id=? AND m.deleted_at IS NULL",
            (str(memory_id),),
        )
        .mappings()
        .first()
    )
    if row is None:
        return None
    snapshot = dict(row)
    authority = child_memory_record_authority(tx, memory_id, snapshot["version"])
    if (authority is None) != (snapshot.pop("authority_version") is None):
        raise ValueError("memory record authority join corrupt")
    snapshot["child_authority"] = None if authority is None else authority.model_dump(mode="json")
    return json.dumps(snapshot)


def _metadata_from_json(snapshot: str) -> MemoryReadMetadata:
    row = json.loads(snapshot)
    version = row["version"]
    if type(version) is not int or version < 1:
        raise ValueError("memory record version corrupt")
    authority = row["child_authority"]
    receipts = json.loads(row["source_receipt_ids_json"])
    if type(receipts) is not list or not all(type(value) is str for value in receipts):
        raise ValueError("memory source receipts corrupt")
    return MemoryReadMetadata(
        memory_id=UUID(row["memory_id"]),
        household_id=UUID(row["household_id"]),
        subject_id=UUID(row["subject_id"]),
        version=version,
        kind=MemoryKind(row["kind"]),
        audience=MemoryAudience(row["audience"]),
        sensitivity=Sensitivity(row["sensitivity"]),
        valid_until=None if row["valid_until"] is None else parse_utc_storage(row["valid_until"]),
        child_authority=None
        if authority is None
        else AuthenticatedChildMemoryRecordAuthority.model_validate_json(
            json.dumps(authority), strict=True
        ),
        created_at=parse_utc_storage(row["created_at"]),
        updated_at=parse_utc_storage(row["updated_at"]),
        approved_proposal_id=UUID(row["approved_proposal_id"]),
        source_receipt_ids=tuple(UUID(value) for value in receipts),
        historically_child_bound=bool(row["historically_child_bound"]),
    )


def _profile_json(tx: UnitOfWorkProtocol, household_id: UUID, subject_id: UUID) -> str | None:
    row = (
        tx.exec_driver_sql(
            "SELECT id,household_id,profile_class,guardian_id,guardian_generation,"
            "authority_generation,active,revoked_at FROM subjects WHERE household_id=? AND id=?",
            (str(household_id), str(subject_id)),
        )
        .mappings()
        .first()
    )
    if row is None or row["active"] != 1 or row["revoked_at"] is not None:
        return None
    return json.dumps(dict(row))


class MemoryProjectionReader:
    """Shared metadata-first SQL boundary; authorizations are expected snapshots only."""

    def __init__(
        self,
        uow_factory: AsyncUnitOfWorkFactory,
        clock: ClockPort,
        *,
        child_memory_consents: ChildMemoryConsentVerifierPort | None = None,
        child_authority_commitments: MemoryChildAuthorityCommitments | None = None,
    ) -> None:
        self._uow_factory = uow_factory
        self._clock = clock
        self._child_memory_consents = child_memory_consents
        self._child_authority_commitments = child_authority_commitments

    async def load_metadata_in_uow(
        self, uow: IdentityUnitOfWork, memory_id: UUID
    ) -> MemoryReadMetadata | None:
        if type(memory_id) is not UUID:
            raise TypeError("memory metadata requires exact UUID")
        snapshot = await uow.run_sync(lambda tx: _metadata_json(tx, memory_id))
        if snapshot is None:
            return None
        metadata = _metadata_from_json(snapshot)
        if metadata.child_authority is not None:
            if self._child_authority_commitments is None:
                raise PermissionError("child memory record verifier unavailable")
            self._child_authority_commitments.require_record(metadata.child_authority)
        return metadata

    async def authorize_metadata_in_uow(
        self,
        uow: IdentityUnitOfWork,
        metadata: MemoryReadMetadata,
        context: MemoryReadContext,
        *,
        purpose: MemoryProjectionPurpose,
        now: datetime,
    ) -> MemoryProjectionAuthorization:
        if type(metadata) is not MemoryReadMetadata or type(context) is not MemoryReadContext:
            raise TypeError("memory metadata authorization requires exact values")
        MemoryReadContext.model_validate(context.model_dump(mode="python"), strict=True)
        utc_storage(now)
        if purpose not in _PURPOSES:
            raise ValueError("memory projection purpose invalid")
        receipt_id: UUID | None = None
        generation = 0
        guardian_generation: int | None = None

        def result(allowed: bool) -> MemoryProjectionAuthorization:
            return MemoryProjectionAuthorization(
                allowed,
                metadata,
                context,
                purpose,
                now,
                receipt_id,
                generation,
                guardian_generation,
            )

        if metadata.household_id != context.household_id:
            return result(False)
        current = await self.load_metadata_in_uow(uow, metadata.memory_id)
        if current != metadata:
            return result(False)
        if (
            metadata.created_at > now
            or metadata.updated_at > now
            or (metadata.valid_until is not None and metadata.valid_until <= now)
        ):
            return result(False)
        actor_json, target_json = await uow.run_sync(
            lambda tx: (
                _profile_json(tx, context.household_id, context.actor_subject_id),
                _profile_json(tx, metadata.household_id, metadata.subject_id),
            )
        )
        if actor_json is None or target_json is None:
            return result(False)
        actor, target = json.loads(actor_json), json.loads(target_json)
        generation = target["authority_generation"]
        if type(generation) is not int or generation < 1:
            raise ValueError("memory subject authority corrupt")
        actor_class, target_class = actor["profile_class"], target["profile_class"]
        if actor_class not in _ADULTS | _CHILDREN:
            return result(False)
        signed = metadata.child_authority
        is_child = (
            target_class in _CHILDREN or metadata.historically_child_bound or signed is not None
        )
        if is_child:
            if signed is None:
                return result(False)
            if self._child_authority_commitments is None:
                raise PermissionError("child memory record verifier unavailable")
            authority = self._child_authority_commitments.require_record(signed)
            if (
                authority.memory_id != metadata.memory_id
                or authority.memory_version != metadata.version
                or authority.household_id != metadata.household_id
                or authority.subject_id != metadata.subject_id
                or authority.kind != metadata.kind.value
                or authority.audience != metadata.audience.value
                or authority.sensitivity != metadata.sensitivity
                or authority.valid_until != metadata.valid_until
                or authority.proposal_id != metadata.approved_proposal_id
                or authority.source_receipt_ids != metadata.source_receipt_ids
                or authority.approved_at != metadata.updated_at
            ):
                raise PermissionError("child memory record metadata integrity failure")
            guardian_generation = target["guardian_generation"]
            if (
                target_class not in _CHILDREN
                or authority.approved_at > now
                or generation != authority.subject_authority_generation
                or target["guardian_id"] != str(authority.guardian_id)
                or guardian_generation != authority.guardian_generation
            ):
                return result(False)
            guardian_json = await uow.run_sync(
                lambda tx: _profile_json(tx, metadata.household_id, authority.guardian_id)
            )
            if guardian_json is None or json.loads(guardian_json)["profile_class"] not in _ADULTS:
                return result(False)
            if self._child_memory_consents is None:
                raise PermissionError("child memory consent verifier unavailable")
            try:
                receipt = await self._child_memory_consents.require_current_in_uow(
                    uow, metadata.subject_id, ConsentPurpose.CHILD_DURABLE_MEMORY, now
                )
            except ConsentDenied as error:
                if str(error) in {
                    "current_consent_required",
                    "current_primary_guardian_consent_required",
                }:
                    return result(False)
                raise
            if type(receipt) is not ConsentReceipt:
                raise TypeError("child memory consent verifier returned invalid receipt")
            receipt_id = receipt.id
            if (
                receipt_id != authority.child_consent_receipt_id
                or receipt.household_id != metadata.household_id
                or receipt.subject_id != metadata.subject_id
                or receipt.guardian_id != authority.guardian_id
                or receipt.actor_id != authority.guardian_id
                or receipt.guardian_generation != authority.guardian_generation
            ):
                return result(False)
        if metadata.kind is MemoryKind.POLICY:
            owner = await uow.run_sync(
                lambda tx: current_memory_owner_generation(
                    tx, context.household_id, context.actor_subject_id
                )
            )
            return result(owner is not None)
        same_subject = context.actor_subject_id == metadata.subject_id
        if actor_class in _CHILDREN and not same_subject:
            return result(False)
        if is_child:
            if metadata.audience is MemoryAudience.GUARDIAN_CHILD:
                return result(
                    same_subject or str(context.actor_subject_id) == target["guardian_id"]
                )
            return result(metadata.audience is MemoryAudience.HOUSEHOLD_ALL)
        if metadata.audience is MemoryAudience.SUBJECT_PRIVATE:
            return result(same_subject)
        return result(
            actor_class in _ADULTS
            and metadata.audience in {MemoryAudience.HOUSEHOLD_ADULTS, MemoryAudience.HOUSEHOLD_ALL}
        )

    async def read_authorized_body_in_uow(
        self,
        uow: IdentityUnitOfWork,
        authorization: MemoryProjectionAuthorization,
        *,
        now: datetime,
    ) -> MemoryRecord | None:
        if type(authorization) is not MemoryProjectionAuthorization:
            raise TypeError("memory body requires exact authorization snapshot")
        current = await self.authorize_metadata_in_uow(
            uow,
            authorization.metadata,
            authorization.context,
            purpose=authorization.purpose,
            now=now,
        )
        if not current.may_read_body:
            return None
        metadata = current.metadata

        def body_in_tx(tx: UnitOfWorkProtocol) -> str | None:
            row = (
                tx.exec_driver_sql(
                    "SELECT content_json FROM memory_records WHERE memory_id=? AND version=? "
                    "AND household_id=? AND subject_id=? AND kind=? AND audience=? AND "
                    "sensitivity=? "
                    "AND valid_until IS ? AND updated_at=? AND created_at=? "
                    "AND approved_proposal_id=? AND json(source_receipt_ids_json)=? "
                    "AND deleted_at IS NULL AND (valid_until IS NULL OR valid_until>?)",
                    (
                        str(metadata.memory_id),
                        metadata.version,
                        str(metadata.household_id),
                        str(metadata.subject_id),
                        metadata.kind.value,
                        metadata.audience.value,
                        metadata.sensitivity.value,
                        None if metadata.valid_until is None else utc_storage(metadata.valid_until),
                        utc_storage(metadata.updated_at),
                        utc_storage(metadata.created_at),
                        str(metadata.approved_proposal_id),
                        json.dumps(
                            [str(value) for value in metadata.source_receipt_ids],
                            separators=(",", ":"),
                        ),
                        utc_storage(now),
                    ),
                )
                .mappings()
                .first()
            )
            if row is None:
                return None
            value = row["content_json"]
            if type(value) is not str:
                raise ValueError("memory body corrupt")
            return value

        body = await uow.run_sync(body_in_tx)
        if body is None:
            return None
        content = _memory_content_from_json(body)
        if content.kind != metadata.kind.value:
            raise ValueError("memory body kind corrupt")
        if metadata.child_authority is not None:
            assert self._child_authority_commitments is not None
            authority = self._child_authority_commitments.require_record(metadata.child_authority)
            self._child_authority_commitments.require_final_claim(content, authority)
        return MemoryRecord(
            memory_id=metadata.memory_id,
            household_id=metadata.household_id,
            subject_id=metadata.subject_id,
            version=metadata.version,
            content=content,
            audience=metadata.audience,
            sensitivity=metadata.sensitivity,
            valid_until=metadata.valid_until,
        )

    async def revalidate_profile_export_records_in_uow(
        self,
        uow: IdentityUnitOfWork,
        fingerprints: tuple[MemoryReadMetadata, ...],
        context: MemoryReadContext,
        *,
        revalidate_profile: Callable[[UnitOfWorkProtocol], None],
        now: datetime,
    ) -> tuple[tuple[UUID, int], ...]:
        if type(fingerprints) is not tuple or len(fingerprints) > 64:
            raise TypeError("memory profile export requires bounded metadata")
        await uow.run_sync(revalidate_profile)
        keys = []
        for metadata in fingerprints:
            authorization = await self.authorize_metadata_in_uow(
                uow, metadata, context, purpose="profile_export", now=now
            )
            if authorization.may_read_body:
                keys.append((metadata.memory_id, metadata.version))
        return tuple(keys)

    async def _project_candidates(
        self,
        candidates: tuple[MemoryReadMetadata, ...],
        context: MemoryReadContext,
        purpose: MemoryProjectionPurpose,
        limit: int,
    ) -> tuple[tuple[MemoryRecord, MemoryReadMetadata], ...]:
        projected: list[tuple[MemoryRecord, MemoryReadMetadata]] = []
        for metadata in candidates:
            async with self._uow_factory() as raw_uow:
                uow = cast(IdentityUnitOfWork, raw_uow)
                authorization = await self.authorize_metadata_in_uow(
                    uow, metadata, context, purpose=purpose, now=self._clock.now()
                )
                await raw_uow.rollback()
            if not authorization.may_read_body:
                continue
            async with self._uow_factory() as raw_uow:
                record = await self.read_authorized_body_in_uow(
                    cast(IdentityUnitOfWork, raw_uow), authorization, now=self._clock.now()
                )
                await raw_uow.rollback()
            if record is not None:
                projected.append((record, authorization.metadata))
                if len(projected) == limit:
                    break
        async with self._uow_factory() as raw_uow:
            allowed = []
            for record, metadata in projected:
                authorization = await self.authorize_metadata_in_uow(
                    cast(IdentityUnitOfWork, raw_uow),
                    metadata,
                    context,
                    purpose=purpose,
                    now=self._clock.now(),
                )
                if authorization.may_read_body:
                    allowed.append((record, metadata))
            await raw_uow.rollback()
        return tuple(allowed)

    async def query(
        self, query: MemoryQuery, context: MemoryReadContext
    ) -> tuple[MemoryRecord, ...]:
        if type(query) is not MemoryQuery or type(context) is not MemoryReadContext:
            raise TypeError("memory query service requires exact contract values")
        MemoryQuery.model_validate(query.model_dump(mode="python"), strict=True)
        if query.household_id != context.household_id:
            raise PermissionError("memory query authorization denied")
        sensitivities = _sensitivity_values_up_to(query.maximum_sensitivity)

        def candidates(tx: UnitOfWorkProtocol) -> tuple[str, ...]:
            rows = tx.exec_driver_sql(
                "SELECT memory_id FROM memory_records WHERE household_id=? AND subject_id=? "
                f"AND kind IN ({','.join('?' for _ in query.kinds)}) "
                f"AND sensitivity IN ({','.join('?' for _ in sensitivities)}) "
                "AND deleted_at IS NULL AND (valid_until IS NULL OR valid_until>?) "
                "ORDER BY updated_at DESC,memory_id DESC",
                (
                    str(query.household_id),
                    str(query.subject_id),
                    *(kind.value for kind in query.kinds),
                    *sensitivities,
                    utc_storage(self._clock.now()),
                ),
            ).fetchall()
            snapshots = tuple(_metadata_json(tx, UUID(row[0])) for row in rows)
            return tuple(value for value in snapshots if value is not None)

        async with self._uow_factory() as uow:
            snapshots = await uow.run_sync(candidates)
            await uow.rollback()
        return tuple(
            record
            for record, _ in await self._project_candidates(
                tuple(_metadata_from_json(value) for value in snapshots),
                context,
                "recall",
                query.limit,
            )
        )

    async def profile_export_projection(
        self,
        *,
        household_id: UUID,
        subject_id: UUID,
        actor_subject_id: UUID,
        limit: int = 64,
    ) -> tuple[tuple[MemoryRecord, MemoryReadMetadata], ...]:
        if any(type(value) is not UUID for value in (household_id, subject_id, actor_subject_id)):
            raise TypeError("memory profile export requires exact UUID values")
        if type(limit) is not int or not 1 <= limit <= 64:
            raise ValueError("memory profile export limit invalid")

        def candidates(tx: UnitOfWorkProtocol) -> tuple[str, ...]:
            snapshots = tuple(
                _metadata_json(tx, UUID(row[0]))
                for row in tx.exec_driver_sql(
                    "SELECT memory_id FROM memory_records WHERE household_id=? AND subject_id=? "
                    "AND deleted_at IS NULL AND (valid_until IS NULL OR valid_until>?) "
                    "ORDER BY updated_at DESC,memory_id DESC LIMIT ?",
                    (str(household_id), str(subject_id), utc_storage(self._clock.now()), limit),
                ).fetchall()
            )
            return tuple(value for value in snapshots if value is not None)

        async with self._uow_factory() as uow:
            snapshots = await uow.run_sync(candidates)
            await uow.rollback()
        return await self._project_candidates(
            tuple(_metadata_from_json(value) for value in snapshots),
            MemoryReadContext(household_id=household_id, actor_subject_id=actor_subject_id),
            "profile_export",
            limit,
        )

    async def query_for_profile_export(
        self,
        *,
        household_id: UUID,
        subject_id: UUID,
        actor_subject_id: UUID,
        limit: int = 64,
    ) -> tuple[MemoryRecord, ...]:
        return tuple(
            record
            for record, _ in await self.profile_export_projection(
                household_id=household_id,
                subject_id=subject_id,
                actor_subject_id=actor_subject_id,
                limit=limit,
            )
        )

    async def project_exact(
        self,
        *,
        household_id: UUID,
        subject_id: UUID,
        memory_id: UUID,
        expected_version: int,
        context: MemoryReadContext,
    ) -> MemoryRecord:
        async with self._uow_factory() as raw_uow:
            uow = cast(IdentityUnitOfWork, raw_uow)
            metadata = await self.load_metadata_in_uow(uow, memory_id)
            if metadata is None or (
                metadata.household_id,
                metadata.subject_id,
                metadata.version,
            ) != (household_id, subject_id, expected_version):
                raise PermissionError("memory_export_scope_mismatch")
            authorization = await self.authorize_metadata_in_uow(
                uow, metadata, context, purpose="single_export", now=self._clock.now()
            )
            await raw_uow.rollback()
        if not authorization.may_read_body:
            raise PermissionError("memory_export_not_authorized")
        async with self._uow_factory() as raw_uow:
            record = await self.read_authorized_body_in_uow(
                cast(IdentityUnitOfWork, raw_uow), authorization, now=self._clock.now()
            )
            await raw_uow.rollback()
        if record is None:
            raise PermissionError("memory_export_not_authorized")
        async with self._uow_factory() as raw_uow:
            final = await self.authorize_metadata_in_uow(
                cast(IdentityUnitOfWork, raw_uow),
                authorization.metadata,
                context,
                purpose="single_export",
                now=self._clock.now(),
            )
            await raw_uow.rollback()
        if not final.may_read_body:
            raise PermissionError("memory_export_not_authorized")
        return record
