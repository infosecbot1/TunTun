# child-memory-approved-followon incremental review shared-projection-v1

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## apps/core/src/tuntun_core/adapters/sqlcipher/memory_projection.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/memory_projection.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/memory_projection.py
index e69de29..d3de196 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/memory_projection.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/memory_projection.py
@@ -0,0 +1,663 @@
+from __future__ import annotations
+
+import json
+from collections.abc import Callable
+from dataclasses import dataclass
+from datetime import datetime
+from typing import Literal, Protocol, cast
+from uuid import UUID
+
+from tuntun_contracts.base import Sensitivity
+from tuntun_contracts.memory import (
+    MemoryAudience,
+    MemoryKind,
+    MemoryQuery,
+    MemoryReadContext,
+    MemoryRecord,
+)
+from tuntun_contracts.ports import ClockPort
+from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
+from tuntun_core.adapters.sqlcipher.child_memory_decisions import child_memory_record_authority
+from tuntun_core.adapters.sqlcipher.memory_repository import (
+    _memory_content_from_json,
+    _sensitivity_values_up_to,
+)
+from tuntun_core.domain.profile import ConsentPurpose, ConsentReceipt
+from tuntun_core.services.identity.consent import ConsentDenied
+from tuntun_core.services.memory.child_authority import (
+    AuthenticatedChildMemoryRecordAuthority,
+    MemoryChildAuthorityCommitments,
+)
+from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
+from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWork
+from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol
+
+MemoryProjectionPurpose = Literal["recall", "profile_export", "single_export"]
+_PURPOSES = frozenset({"recall", "profile_export", "single_export"})
+_CHILDREN = frozenset({"k2", "n1"})
+_ADULTS = frozenset({"owner", "adult"})
+
+
+class ChildMemoryConsentVerifierPort(Protocol):
+    async def require_current_in_uow(
+        self, uow: IdentityUnitOfWork, subject_id: UUID, purpose: ConsentPurpose, now: datetime
+    ) -> ConsentReceipt: ...
+
+
+@dataclass(frozen=True, slots=True)
+class MemoryReadMetadata:
+    memory_id: UUID
+    household_id: UUID
+    subject_id: UUID
+    version: int
+    kind: MemoryKind
+    audience: MemoryAudience
+    sensitivity: Sensitivity
+    valid_until: datetime | None
+    child_authority: AuthenticatedChildMemoryRecordAuthority | None
+    created_at: datetime
+    updated_at: datetime
+    approved_proposal_id: UUID
+    source_receipt_ids: tuple[UUID, ...]
+    historically_child_bound: bool
+
+    def __post_init__(self) -> None:
+        if (
+            any(
+                type(value) is not UUID
+                for value in (
+                    self.memory_id,
+                    self.household_id,
+                    self.subject_id,
+                    self.approved_proposal_id,
+                )
+            )
+            or type(self.version) is not int
+            or self.version < 1
+            or type(self.kind) is not MemoryKind
+            or type(self.audience) is not MemoryAudience
+            or type(self.sensitivity) is not Sensitivity
+            or type(self.source_receipt_ids) is not tuple
+            or any(type(value) is not UUID for value in self.source_receipt_ids)
+            or type(self.historically_child_bound) is not bool
+            or (
+                self.child_authority is not None
+                and type(self.child_authority) is not AuthenticatedChildMemoryRecordAuthority
+            )
+        ):
+            raise TypeError("memory metadata requires exact immutable values")
+        utc_storage(self.created_at)
+        utc_storage(self.updated_at)
+        if self.valid_until is not None:
+            utc_storage(self.valid_until)
+
+
+@dataclass(frozen=True, slots=True)
+class MemoryProjectionAuthorization:
+    may_read_body: bool
+    metadata: MemoryReadMetadata
+    context: MemoryReadContext
+    purpose: MemoryProjectionPurpose
+    checked_at: datetime
+    current_child_consent_receipt_id: UUID | None
+    current_subject_authority_generation: int
+    current_guardian_generation: int | None
+
+
+def current_memory_owner_generation(
+    tx: UnitOfWorkProtocol, household_id: UUID, actor_id: UUID
+) -> int | None:
+    row = (
+        tx.exec_driver_sql(
+            "SELECT o.owner_generation,s.authority_generation,s.active,"
+            "s.revoked_at,s.profile_class "
+            "FROM current_owner_authority o JOIN subjects s "
+            "ON s.id=o.subject_id AND s.household_id=o.household_id "
+            "WHERE o.household_id=? AND o.subject_id=?",
+            (str(household_id), str(actor_id)),
+        )
+        .mappings()
+        .first()
+    )
+    if row is None:
+        return None
+    if type(row["owner_generation"]) is not int or type(row["authority_generation"]) is not int:
+        raise ValueError("memory owner authority corrupt")
+    if (
+        row["owner_generation"] < 1
+        or row["owner_generation"] != row["authority_generation"]
+        or row["profile_class"] != "owner"
+        or row["active"] != 1
+        or row["revoked_at"] is not None
+    ):
+        return None
+    return row["owner_generation"]
+
+
+def _metadata_json(tx: UnitOfWorkProtocol, memory_id: UUID) -> str | None:
+    # The exact-version join never treats retained history as current evidence.
+    row = (
+        tx.exec_driver_sql(
+            "SELECT m.memory_id,m.household_id,m.subject_id,m.version,m.kind,m.audience,"
+            "m.sensitivity,m.valid_until,m.created_at,m.updated_at,m.approved_proposal_id,"
+            "m.source_receipt_ids_json,a.memory_version AS authority_version,"
+            "(EXISTS(SELECT 1 FROM memory_record_child_authorities h WHERE "
+            "h.memory_id=m.memory_id) "
+            "OR EXISTS(SELECT 1 FROM memory_proposal_child_authorities p "
+            "WHERE p.proposal_id=m.approved_proposal_id)) AS historically_child_bound "
+            "FROM memory_records m LEFT JOIN memory_record_child_authorities a "
+            "ON a.memory_id=m.memory_id AND a.memory_version=m.version "
+            "WHERE m.memory_id=? AND m.deleted_at IS NULL",
+            (str(memory_id),),
+        )
+        .mappings()
+        .first()
+    )
+    if row is None:
+        return None
+    snapshot = dict(row)
+    authority = child_memory_record_authority(tx, memory_id, snapshot["version"])
+    if (authority is None) != (snapshot.pop("authority_version") is None):
+        raise ValueError("memory record authority join corrupt")
+    snapshot["child_authority"] = None if authority is None else authority.model_dump(mode="json")
+    return json.dumps(snapshot)
+
+
+def _metadata_from_json(snapshot: str) -> MemoryReadMetadata:
+    row = json.loads(snapshot)
+    version = row["version"]
+    if type(version) is not int or version < 1:
+        raise ValueError("memory record version corrupt")
+    authority = row["child_authority"]
+    receipts = json.loads(row["source_receipt_ids_json"])
+    if type(receipts) is not list or not all(type(value) is str for value in receipts):
+        raise ValueError("memory source receipts corrupt")
+    return MemoryReadMetadata(
+        memory_id=UUID(row["memory_id"]),
+        household_id=UUID(row["household_id"]),
+        subject_id=UUID(row["subject_id"]),
+        version=version,
+        kind=MemoryKind(row["kind"]),
+        audience=MemoryAudience(row["audience"]),
+        sensitivity=Sensitivity(row["sensitivity"]),
+        valid_until=None if row["valid_until"] is None else parse_utc_storage(row["valid_until"]),
+        child_authority=None
+        if authority is None
+        else AuthenticatedChildMemoryRecordAuthority.model_validate_json(
+            json.dumps(authority), strict=True
+        ),
+        created_at=parse_utc_storage(row["created_at"]),
+        updated_at=parse_utc_storage(row["updated_at"]),
+        approved_proposal_id=UUID(row["approved_proposal_id"]),
+        source_receipt_ids=tuple(UUID(value) for value in receipts),
+        historically_child_bound=bool(row["historically_child_bound"]),
+    )
+
+
+def _profile_json(tx: UnitOfWorkProtocol, household_id: UUID, subject_id: UUID) -> str | None:
+    row = (
+        tx.exec_driver_sql(
+            "SELECT id,household_id,profile_class,guardian_id,guardian_generation,"
+            "authority_generation,active,revoked_at FROM subjects WHERE household_id=? AND id=?",
+            (str(household_id), str(subject_id)),
+        )
+        .mappings()
+        .first()
+    )
+    if row is None or row["active"] != 1 or row["revoked_at"] is not None:
+        return None
+    return json.dumps(dict(row))
+
+
+class MemoryProjectionReader:
+    """Shared metadata-first SQL boundary; authorizations are expected snapshots only."""
+
+    def __init__(
+        self,
+        uow_factory: AsyncUnitOfWorkFactory,
+        clock: ClockPort,
+        *,
+        child_memory_consents: ChildMemoryConsentVerifierPort | None = None,
+        child_authority_commitments: MemoryChildAuthorityCommitments | None = None,
+    ) -> None:
+        self._uow_factory = uow_factory
+        self._clock = clock
+        self._child_memory_consents = child_memory_consents
+        self._child_authority_commitments = child_authority_commitments
+
+    async def load_metadata_in_uow(
+        self, uow: IdentityUnitOfWork, memory_id: UUID
+    ) -> MemoryReadMetadata | None:
+        if type(memory_id) is not UUID:
+            raise TypeError("memory metadata requires exact UUID")
+        snapshot = await uow.run_sync(lambda tx: _metadata_json(tx, memory_id))
+        if snapshot is None:
+            return None
+        metadata = _metadata_from_json(snapshot)
+        if metadata.child_authority is not None:
+            if self._child_authority_commitments is None:
+                raise PermissionError("child memory record verifier unavailable")
+            self._child_authority_commitments.require_record(metadata.child_authority)
+        return metadata
+
+    async def authorize_metadata_in_uow(
+        self,
+        uow: IdentityUnitOfWork,
+        metadata: MemoryReadMetadata,
+        context: MemoryReadContext,
+        *,
+        purpose: MemoryProjectionPurpose,
+        now: datetime,
+    ) -> MemoryProjectionAuthorization:
+        if type(metadata) is not MemoryReadMetadata or type(context) is not MemoryReadContext:
+            raise TypeError("memory metadata authorization requires exact values")
+        MemoryReadContext.model_validate(context.model_dump(mode="python"), strict=True)
+        utc_storage(now)
+        if purpose not in _PURPOSES:
+            raise ValueError("memory projection purpose invalid")
+        receipt_id: UUID | None = None
+        generation = 0
+        guardian_generation: int | None = None
+
+        def result(allowed: bool) -> MemoryProjectionAuthorization:
+            return MemoryProjectionAuthorization(
+                allowed,
+                metadata,
+                context,
+                purpose,
+                now,
+                receipt_id,
+                generation,
+                guardian_generation,
+            )
+
+        if metadata.household_id != context.household_id:
+            return result(False)
+        current = await self.load_metadata_in_uow(uow, metadata.memory_id)
+        if current != metadata:
+            return result(False)
+        if (
+            metadata.created_at > now
+            or metadata.updated_at > now
+            or (metadata.valid_until is not None and metadata.valid_until <= now)
+        ):
+            return result(False)
+        actor_json, target_json = await uow.run_sync(
+            lambda tx: (
+                _profile_json(tx, context.household_id, context.actor_subject_id),
+                _profile_json(tx, metadata.household_id, metadata.subject_id),
+            )
+        )
+        if actor_json is None or target_json is None:
+            return result(False)
+        actor, target = json.loads(actor_json), json.loads(target_json)
+        generation = target["authority_generation"]
+        if type(generation) is not int or generation < 1:
+            raise ValueError("memory subject authority corrupt")
+        actor_class, target_class = actor["profile_class"], target["profile_class"]
+        if actor_class not in _ADULTS | _CHILDREN:
+            return result(False)
+        signed = metadata.child_authority
+        is_child = (
+            target_class in _CHILDREN or metadata.historically_child_bound or signed is not None
+        )
+        if is_child:
+            if signed is None:
+                return result(False)
+            if self._child_authority_commitments is None:
+                raise PermissionError("child memory record verifier unavailable")
+            authority = self._child_authority_commitments.require_record(signed)
+            if (
+                authority.memory_id != metadata.memory_id
+                or authority.memory_version != metadata.version
+                or authority.household_id != metadata.household_id
+                or authority.subject_id != metadata.subject_id
+                or authority.kind != metadata.kind.value
+                or authority.audience != metadata.audience.value
+                or authority.sensitivity != metadata.sensitivity
+                or authority.valid_until != metadata.valid_until
+                or authority.proposal_id != metadata.approved_proposal_id
+                or authority.source_receipt_ids != metadata.source_receipt_ids
+                or authority.approved_at != metadata.updated_at
+            ):
+                raise PermissionError("child memory record metadata integrity failure")
+            guardian_generation = target["guardian_generation"]
+            if (
+                target_class not in _CHILDREN
+                or authority.approved_at > now
+                or generation != authority.subject_authority_generation
+                or target["guardian_id"] != str(authority.guardian_id)
+                or guardian_generation != authority.guardian_generation
+            ):
+                return result(False)
+            guardian_json = await uow.run_sync(
+                lambda tx: _profile_json(tx, metadata.household_id, authority.guardian_id)
+            )
+            if guardian_json is None or json.loads(guardian_json)["profile_class"] not in _ADULTS:
+                return result(False)
+            if self._child_memory_consents is None:
+                raise PermissionError("child memory consent verifier unavailable")
+            try:
+                receipt = await self._child_memory_consents.require_current_in_uow(
+                    uow, metadata.subject_id, ConsentPurpose.CHILD_DURABLE_MEMORY, now
+                )
+            except ConsentDenied as error:
+                if str(error) in {
+                    "current_consent_required",
+                    "current_primary_guardian_consent_required",
+                }:
+                    return result(False)
+                raise
+            if type(receipt) is not ConsentReceipt:
+                raise TypeError("child memory consent verifier returned invalid receipt")
+            receipt_id = receipt.id
+            if (
+                receipt_id != authority.child_consent_receipt_id
+                or receipt.household_id != metadata.household_id
+                or receipt.subject_id != metadata.subject_id
+                or receipt.guardian_id != authority.guardian_id
+                or receipt.actor_id != authority.guardian_id
+                or receipt.guardian_generation != authority.guardian_generation
+            ):
+                return result(False)
+        if metadata.kind is MemoryKind.POLICY:
+            owner = await uow.run_sync(
+                lambda tx: current_memory_owner_generation(
+                    tx, context.household_id, context.actor_subject_id
+                )
+            )
+            return result(owner is not None)
+        same_subject = context.actor_subject_id == metadata.subject_id
+        if actor_class in _CHILDREN and not same_subject:
+            return result(False)
+        if is_child:
+            if metadata.audience is MemoryAudience.GUARDIAN_CHILD:
+                return result(
+                    same_subject or str(context.actor_subject_id) == target["guardian_id"]
+                )
+            return result(metadata.audience is MemoryAudience.HOUSEHOLD_ALL)
+        if metadata.audience is MemoryAudience.SUBJECT_PRIVATE:
+            return result(same_subject)
+        return result(
+            actor_class in _ADULTS
+            and metadata.audience in {MemoryAudience.HOUSEHOLD_ADULTS, MemoryAudience.HOUSEHOLD_ALL}
+        )
+
+    async def read_authorized_body_in_uow(
+        self,
+        uow: IdentityUnitOfWork,
+        authorization: MemoryProjectionAuthorization,
+        *,
+        now: datetime,
+    ) -> MemoryRecord | None:
+        if type(authorization) is not MemoryProjectionAuthorization:
+            raise TypeError("memory body requires exact authorization snapshot")
+        current = await self.authorize_metadata_in_uow(
+            uow,
+            authorization.metadata,
+            authorization.context,
+            purpose=authorization.purpose,
+            now=now,
+        )
+        if not current.may_read_body:
+            return None
+        metadata = current.metadata
+
+        def body_in_tx(tx: UnitOfWorkProtocol) -> str | None:
+            row = (
+                tx.exec_driver_sql(
+                    "SELECT content_json FROM memory_records WHERE memory_id=? AND version=? "
+                    "AND household_id=? AND subject_id=? AND kind=? AND audience=? AND "
+                    "sensitivity=? "
+                    "AND valid_until IS ? AND updated_at=? AND created_at=? "
+                    "AND approved_proposal_id=? AND json(source_receipt_ids_json)=? "
+                    "AND deleted_at IS NULL AND (valid_until IS NULL OR valid_until>?)",
+                    (
+                        str(metadata.memory_id),
+                        metadata.version,
+                        str(metadata.household_id),
+                        str(metadata.subject_id),
+                        metadata.kind.value,
+                        metadata.audience.value,
+                        metadata.sensitivity.value,
+                        None if metadata.valid_until is None else utc_storage(metadata.valid_until),
+                        utc_storage(metadata.updated_at),
+                        utc_storage(metadata.created_at),
+                        str(metadata.approved_proposal_id),
+                        json.dumps(
+                            [str(value) for value in metadata.source_receipt_ids],
+                            separators=(",", ":"),
+                        ),
+                        utc_storage(now),
+                    ),
+                )
+                .mappings()
+                .first()
+            )
+            if row is None:
+                return None
+            value = row["content_json"]
+            if type(value) is not str:
+                raise ValueError("memory body corrupt")
+            return value
+
+        body = await uow.run_sync(body_in_tx)
+        if body is None:
+            return None
+        content = _memory_content_from_json(body)
+        if content.kind != metadata.kind.value:
+            raise ValueError("memory body kind corrupt")
+        if metadata.child_authority is not None:
+            assert self._child_authority_commitments is not None
+            authority = self._child_authority_commitments.require_record(metadata.child_authority)
+            self._child_authority_commitments.require_final_claim(content, authority)
+        return MemoryRecord(
+            memory_id=metadata.memory_id,
+            household_id=metadata.household_id,
+            subject_id=metadata.subject_id,
+            version=metadata.version,
+            content=content,
+            audience=metadata.audience,
+            sensitivity=metadata.sensitivity,
+            valid_until=metadata.valid_until,
+        )
+
+    async def revalidate_profile_export_records_in_uow(
+        self,
+        uow: IdentityUnitOfWork,
+        fingerprints: tuple[MemoryReadMetadata, ...],
+        context: MemoryReadContext,
+        *,
+        revalidate_profile: Callable[[UnitOfWorkProtocol], None],
+        now: datetime,
+    ) -> tuple[tuple[UUID, int], ...]:
+        if type(fingerprints) is not tuple or len(fingerprints) > 64:
+            raise TypeError("memory profile export requires bounded metadata")
+        await uow.run_sync(revalidate_profile)
+        keys = []
+        for metadata in fingerprints:
+            authorization = await self.authorize_metadata_in_uow(
+                uow, metadata, context, purpose="profile_export", now=now
+            )
+            if authorization.may_read_body:
+                keys.append((metadata.memory_id, metadata.version))
+        return tuple(keys)
+
+    async def _project_candidates(
+        self,
+        candidates: tuple[MemoryReadMetadata, ...],
+        context: MemoryReadContext,
+        purpose: MemoryProjectionPurpose,
+        limit: int,
+    ) -> tuple[tuple[MemoryRecord, MemoryReadMetadata], ...]:
+        projected: list[tuple[MemoryRecord, MemoryReadMetadata]] = []
+        for metadata in candidates:
+            async with self._uow_factory() as raw_uow:
+                uow = cast(IdentityUnitOfWork, raw_uow)
+                authorization = await self.authorize_metadata_in_uow(
+                    uow, metadata, context, purpose=purpose, now=self._clock.now()
+                )
+                await raw_uow.rollback()
+            if not authorization.may_read_body:
+                continue
+            async with self._uow_factory() as raw_uow:
+                record = await self.read_authorized_body_in_uow(
+                    cast(IdentityUnitOfWork, raw_uow), authorization, now=self._clock.now()
+                )
+                await raw_uow.rollback()
+            if record is not None:
+                projected.append((record, authorization.metadata))
+                if len(projected) == limit:
+                    break
+        async with self._uow_factory() as raw_uow:
+            allowed = []
+            for record, metadata in projected:
+                authorization = await self.authorize_metadata_in_uow(
+                    cast(IdentityUnitOfWork, raw_uow),
+                    metadata,
+                    context,
+                    purpose=purpose,
+                    now=self._clock.now(),
+                )
+                if authorization.may_read_body:
+                    allowed.append((record, metadata))
+            await raw_uow.rollback()
+        return tuple(allowed)
+
+    async def query(
+        self, query: MemoryQuery, context: MemoryReadContext
+    ) -> tuple[MemoryRecord, ...]:
+        if type(query) is not MemoryQuery or type(context) is not MemoryReadContext:
+            raise TypeError("memory query service requires exact contract values")
+        MemoryQuery.model_validate(query.model_dump(mode="python"), strict=True)
+        if query.household_id != context.household_id:
+            raise PermissionError("memory query authorization denied")
+        sensitivities = _sensitivity_values_up_to(query.maximum_sensitivity)
+
+        def candidates(tx: UnitOfWorkProtocol) -> tuple[str, ...]:
+            rows = tx.exec_driver_sql(
+                "SELECT memory_id FROM memory_records WHERE household_id=? AND subject_id=? "
+                f"AND kind IN ({','.join('?' for _ in query.kinds)}) "
+                f"AND sensitivity IN ({','.join('?' for _ in sensitivities)}) "
+                "AND deleted_at IS NULL AND (valid_until IS NULL OR valid_until>?) "
+                "ORDER BY updated_at DESC,memory_id DESC",
+                (
+                    str(query.household_id),
+                    str(query.subject_id),
+                    *(kind.value for kind in query.kinds),
+                    *sensitivities,
+                    utc_storage(self._clock.now()),
+                ),
+            ).fetchall()
+            snapshots = tuple(_metadata_json(tx, UUID(row[0])) for row in rows)
+            return tuple(value for value in snapshots if value is not None)
+
+        async with self._uow_factory() as uow:
+            snapshots = await uow.run_sync(candidates)
+            await uow.rollback()
+        return tuple(
+            record
+            for record, _ in await self._project_candidates(
+                tuple(_metadata_from_json(value) for value in snapshots),
+                context,
+                "recall",
+                query.limit,
+            )
+        )
+
+    async def profile_export_projection(
+        self,
+        *,
+        household_id: UUID,
+        subject_id: UUID,
+        actor_subject_id: UUID,
+        limit: int = 64,
+    ) -> tuple[tuple[MemoryRecord, MemoryReadMetadata], ...]:
+        if any(type(value) is not UUID for value in (household_id, subject_id, actor_subject_id)):
+            raise TypeError("memory profile export requires exact UUID values")
+        if type(limit) is not int or not 1 <= limit <= 64:
+            raise ValueError("memory profile export limit invalid")
+
+        def candidates(tx: UnitOfWorkProtocol) -> tuple[str, ...]:
+            snapshots = tuple(
+                _metadata_json(tx, UUID(row[0]))
+                for row in tx.exec_driver_sql(
+                    "SELECT memory_id FROM memory_records WHERE household_id=? AND subject_id=? "
+                    "AND deleted_at IS NULL AND (valid_until IS NULL OR valid_until>?) "
+                    "ORDER BY updated_at DESC,memory_id DESC LIMIT ?",
+                    (str(household_id), str(subject_id), utc_storage(self._clock.now()), limit),
+                ).fetchall()
+            )
+            return tuple(value for value in snapshots if value is not None)
+
+        async with self._uow_factory() as uow:
+            snapshots = await uow.run_sync(candidates)
+            await uow.rollback()
+        return await self._project_candidates(
+            tuple(_metadata_from_json(value) for value in snapshots),
+            MemoryReadContext(household_id=household_id, actor_subject_id=actor_subject_id),
+            "profile_export",
+            limit,
+        )
+
+    async def query_for_profile_export(
+        self,
+        *,
+        household_id: UUID,
+        subject_id: UUID,
+        actor_subject_id: UUID,
+        limit: int = 64,
+    ) -> tuple[MemoryRecord, ...]:
+        return tuple(
+            record
+            for record, _ in await self.profile_export_projection(
+                household_id=household_id,
+                subject_id=subject_id,
+                actor_subject_id=actor_subject_id,
+                limit=limit,
+            )
+        )
+
+    async def project_exact(
+        self,
+        *,
+        household_id: UUID,
+        subject_id: UUID,
+        memory_id: UUID,
+        expected_version: int,
+        context: MemoryReadContext,
+    ) -> MemoryRecord:
+        async with self._uow_factory() as raw_uow:
+            uow = cast(IdentityUnitOfWork, raw_uow)
+            metadata = await self.load_metadata_in_uow(uow, memory_id)
+            if metadata is None or (
+                metadata.household_id,
+                metadata.subject_id,
+                metadata.version,
+            ) != (household_id, subject_id, expected_version):
+                raise PermissionError("memory_export_scope_mismatch")
+            authorization = await self.authorize_metadata_in_uow(
+                uow, metadata, context, purpose="single_export", now=self._clock.now()
+            )
+            await raw_uow.rollback()
+        if not authorization.may_read_body:
+            raise PermissionError("memory_export_not_authorized")
+        async with self._uow_factory() as raw_uow:
+            record = await self.read_authorized_body_in_uow(
+                cast(IdentityUnitOfWork, raw_uow), authorization, now=self._clock.now()
+            )
+            await raw_uow.rollback()
+        if record is None:
+            raise PermissionError("memory_export_not_authorized")
+        async with self._uow_factory() as raw_uow:
+            final = await self.authorize_metadata_in_uow(
+                cast(IdentityUnitOfWork, raw_uow),
+                authorization.metadata,
+                context,
+                purpose="single_export",
+                now=self._clock.now(),
+            )
+            await raw_uow.rollback()
+        if not final.may_read_body:
+            raise PermissionError("memory_export_not_authorized")
+        return record

## apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py
index 309c881..a1b4ef1 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py
@@ -1,53 +1,58 @@
 from __future__ import annotations
 
-from collections.abc import Callable, Mapping
-from contextlib import suppress
+from collections.abc import Mapping
 from dataclasses import dataclass
 from datetime import datetime
 from typing import Literal, Protocol, cast
 from uuid import UUID, uuid4
 
 from tuntun_contracts.actions import ValidatedActionProposal
 from tuntun_contracts.base import Commitment, Sensitivity
 from tuntun_contracts.memory import (
     ApprovedMemory,
     DecideMemoryProposal,
     MemoryAudience,
     MemoryContent,
     MemoryKind,
     MemoryProposal,
     MemoryProposalDraft,
-    MemoryQuery,
-    MemoryReadContext,
-    MemoryRecord,
     ProposalContext,
 )
 from tuntun_contracts.policy import AuthContext
 from tuntun_contracts.ports import ClockPort, MemoryRepositoryPort
 from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
+from tuntun_core.adapters.sqlcipher.memory_projection import (
+    MemoryProjectionAuthorization as MemoryProjectionAuthorization,
+)
+from tuntun_core.adapters.sqlcipher.memory_projection import (
+    MemoryProjectionPurpose as MemoryProjectionPurpose,
+)
+from tuntun_core.adapters.sqlcipher.memory_projection import (
+    MemoryProjectionReader,
+)
+from tuntun_core.adapters.sqlcipher.memory_projection import (
+    MemoryReadMetadata as MemoryReadMetadata,
+)
 from tuntun_core.adapters.sqlcipher.memory_repository import (
-    _RECORD_COLUMNS,
     _ensure_active_subject,
     _insert_memory_record,
     _memory_content_from_json,
     _memory_content_json,
     _memory_kind,
-    _memory_row_to_record,
     _optional_uuid_field,
     _receipt_ids_from_json,
     _receipt_ids_json,
     _replace_memory_record,
     _require_elevated_memory_auth,
     _require_non_child_memory_target,
     _require_non_child_subject,
-    _sensitivity_values_up_to,
 )
 from tuntun_core.domain.profile import ConsentPurpose, ConsentReceipt, ProfileClass
 from tuntun_core.services.actions.parameter_binding import ActionParameterBindingVerifier
 from tuntun_core.services.data_lifecycle.retention import default_memory_lifecycle
 from tuntun_core.services.memory.child_authority import (
     AuthenticatedChildMemoryProposalAuthority,
     ChildMemoryProposalAuthority,
     MemoryChildAuthorityCommitments,
 )
 from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
@@ -58,38 +63,20 @@ _ProposalStatus = Literal["pending", "approved", "rejected", "expired"]
 _ProposalOperation = Literal["create", "replace", "delete"]
 _PROPOSAL_COLUMNS = (
     "proposal_id,proposal_version,status,operation,household_id,subject_id,"
     "session_id,turn_id,actor_subject_id,idempotency_key,target_memory_id,"
     "expected_memory_version,kind,audience,sensitivity,content_json,"
     "confidence_micros,reason,claim_commitment_json,source_receipt_ids_json,"
     "expires_at,created_at,decided_at,decided_by_subject_id,decision_grant_id"
 )
 _ADULT_PROFILE_CLASSES = frozenset({ProfileClass.OWNER.value, ProfileClass.ADULT.value})
 _CHILD_PROFILE_CLASSES = frozenset({ProfileClass.K2.value, ProfileClass.N1.value})
-_SUBJECT_PROFILE_COLUMNS = (
-    "id,household_id,profile_class,guardian_id,guardian_generation,active,revoked_at"
-)
-_MEMORY_EXPORT_METADATA_COLUMNS = (
-    "memory_id,household_id,subject_id,version,kind,audience,sensitivity,valid_until"
-)
-
-
-@dataclass(frozen=True, slots=True)
-class _MemoryExportRecordMetadata:
-    memory_id: UUID
-    household_id: UUID
-    subject_id: UUID
-    version: int
-    kind: MemoryKind
-    audience: MemoryAudience
-    sensitivity: Sensitivity
-    valid_until: datetime | None
 
 
 @dataclass(frozen=True, slots=True)
 class _ProfileAuthority:
     id: UUID
     household_id: UUID
     guardian_id: UUID | None
     guardian_generation: int
     profile_class: str
     authority_generation: int
@@ -346,450 +333,22 @@ class LocalMemoryProposalService:
             _apply_approved_memory_decision(tx, draft, command, now_text)
             _update_proposal_status(tx, draft, auth, "approved", now_text)
             return MemoryProposal(draft=draft, status="approved")
 
         async with self._uow_factory() as uow:
             proposal = await uow.run_sync(decide_in_tx)
             await uow.commit()
         return proposal
 
 
-class LocalMemoryQueryService:
-    """Authorized memory projection service.
-
-    ``SqlMemoryRepository.query`` is storage-internal: this service is the public
-    read boundary that evaluates actor profile, target profile, audience, and
-    child durable-memory consent before any memory body is returned.
-    """
-
-    def __init__(
-        self,
-        uow_factory: AsyncUnitOfWorkFactory,
-        clock: ClockPort,
-        *,
-        child_memory_consents: ChildMemoryConsentVerifierPort | None = None,
-    ) -> None:
-        self._uow_factory = uow_factory
-        self._clock = clock
-        self._child_memory_consents = child_memory_consents
-
-    async def query(
-        self,
-        query: MemoryQuery,
-        context: MemoryReadContext,
-    ) -> tuple[MemoryRecord, ...]:
-        if type(query) is not MemoryQuery or type(context) is not MemoryReadContext:
-            raise TypeError("memory query service requires exact contract values")
-        if query.household_id != context.household_id:
-            raise PermissionError("memory query authorization denied")
-        now = self._clock.now()
-        now_text = utc_storage(now)
-
-        def authorize_in_tx(
-            tx: UnitOfWorkProtocol,
-        ) -> tuple[tuple[MemoryAudience, ...], UUID | None]:
-            actor = _subject_profile_row(tx, context.household_id, context.actor_subject_id)
-            target = _subject_profile_row(tx, query.household_id, query.subject_id)
-            if actor is None or target is None:
-                raise PermissionError("memory query authorization denied")
-            _require_active_profile(actor)
-            _require_active_profile(target)
-            return _memory_query_authorization(actor, target)
-
-        def query_in_tx(tx: UnitOfWorkProtocol) -> tuple[MemoryRecord, ...]:
-            actor = _subject_profile_row(tx, context.household_id, context.actor_subject_id)
-            target = _subject_profile_row(tx, query.household_id, query.subject_id)
-            if actor is None or target is None:
-                raise PermissionError("memory query authorization denied")
-            _require_active_profile(actor)
-            _require_active_profile(target)
-            current_audiences, current_child_consent_subject_id = _memory_query_authorization(
-                actor,
-                target,
-            )
-            if current_child_consent_subject_id is not None and child_consent_subject_id is None:
-                raise PermissionError("child durable memory consent required")
-            if not current_audiences:
-                return ()
-            kind_placeholders = ",".join("?" for _ in query.kinds)
-            audience_placeholders = ",".join("?" for _ in current_audiences)
-            sensitivity_values = _sensitivity_values_up_to(query.maximum_sensitivity)
-            sensitivity_placeholders = ",".join("?" for _ in sensitivity_values)
-            rows = tx.exec_driver_sql(
-                f"SELECT {_RECORD_COLUMNS} FROM memory_records "
-                "WHERE household_id=? AND subject_id=? AND deleted_at IS NULL "
-                f"AND kind IN ({kind_placeholders}) "
-                f"AND audience IN ({audience_placeholders}) "
-                f"AND sensitivity IN ({sensitivity_placeholders}) "
-                "AND (valid_until IS NULL OR valid_until > ?) "
-                "ORDER BY updated_at DESC, memory_id DESC LIMIT ?",
-                (
-                    str(query.household_id),
-                    str(query.subject_id),
-                    *(kind.value for kind in query.kinds),
-                    *(audience.value for audience in current_audiences),
-                    *sensitivity_values,
-                    now_text,
-                    query.limit,
-                ),
-            ).fetchall()
-            return tuple(
-                _memory_row_to_record(cast(_RowMappingSource, row)._mapping) for row in rows
-            )
-
-        async with self._uow_factory() as uow:
-            allowed_audiences, child_consent_subject_id = await uow.run_sync(authorize_in_tx)
-            if child_consent_subject_id is not None:
-                await _require_child_memory_consent(
-                    self._child_memory_consents,
-                    uow=cast(IdentityUnitOfWork, uow),
-                    child_subject_id=child_consent_subject_id,
-                    now=now,
-                )
-            if not allowed_audiences:
-                await uow.rollback()
-                return ()
-            records = await uow.run_sync(query_in_tx)
-            await uow.rollback()
-        return records
-
-    async def query_for_profile_export(
-        self,
-        *,
-        household_id: UUID,
-        subject_id: UUID,
-        actor_subject_id: UUID,
-        limit: int = 64,
-    ) -> tuple[MemoryRecord, ...]:
-        if (
-            type(household_id) is not UUID
-            or type(subject_id) is not UUID
-            or type(actor_subject_id) is not UUID
-        ):
-            raise TypeError("memory profile export requires exact UUID values")
-        if type(limit) is not int or not 1 <= limit <= 64:
-            raise ValueError("memory profile export limit invalid")
-        now = self._clock.now()
-        child_consent: ConsentReceipt | None = None
-
-        def authorize_in_tx(
-            tx: UnitOfWorkProtocol,
-        ) -> tuple[tuple[MemoryAudience, ...], UUID | None]:
-            actor = _subject_profile_row(tx, household_id, actor_subject_id)
-            target = _subject_profile_row(tx, household_id, subject_id)
-            if actor is None or target is None:
-                raise PermissionError("memory query authorization denied")
-            _require_active_profile(actor)
-            _require_active_profile(target)
-            return _memory_query_authorization(actor, target)
-
-        def query_in_tx(tx: UnitOfWorkProtocol) -> tuple[_MemoryExportRecordMetadata, ...]:
-            current_time = self._clock.now()
-            now_text = utc_storage(current_time)
-            actor = _subject_profile_row(tx, household_id, actor_subject_id)
-            target = _subject_profile_row(tx, household_id, subject_id)
-            if actor is None or target is None:
-                raise PermissionError("memory query authorization denied")
-            _require_active_profile(actor)
-            _require_active_profile(target)
-            current_audiences, current_child_consent_subject_id = _memory_query_authorization(
-                actor,
-                target,
-            )
-            if current_child_consent_subject_id is not None and child_consent_subject_id is None:
-                raise PermissionError("child durable memory consent required")
-            if current_child_consent_subject_id is not None and not _child_consent_matches_in_tx(
-                tx, target, child_consent, current_time
-            ):
-                return ()
-            if not current_audiences:
-                return ()
-            audience_placeholders = ",".join("?" for _ in current_audiences)
-            sensitivity_values = _sensitivity_values_up_to(Sensitivity.RESTRICTED)
-            sensitivity_placeholders = ",".join("?" for _ in sensitivity_values)
-            rows = tx.exec_driver_sql(
-                f"SELECT {_MEMORY_EXPORT_METADATA_COLUMNS} FROM memory_records "
-                "WHERE household_id=? AND subject_id=? AND deleted_at IS NULL "
-                f"AND audience IN ({audience_placeholders}) "
-                f"AND sensitivity IN ({sensitivity_placeholders}) "
-                "AND (valid_until IS NULL OR valid_until > ?) "
-                "ORDER BY updated_at DESC, memory_id DESC LIMIT ?",
-                (
-                    str(household_id),
-                    str(subject_id),
-                    *(audience.value for audience in current_audiences),
-                    *sensitivity_values,
-                    now_text,
-                    limit,
-                ),
-            ).fetchall()
-            return tuple(
-                _memory_export_metadata_from_row(cast(_RowMappingSource, row)._mapping)
-                for row in rows
-            )
-
-        async with self._uow_factory() as uow:
-            allowed_audiences, child_consent_subject_id = await uow.run_sync(authorize_in_tx)
-            await uow.rollback()
-        if child_consent_subject_id is not None:
-            child_consent = await _require_child_memory_consent_detached(
-                self._child_memory_consents,
-                household_id=household_id,
-                child_subject_id=child_consent_subject_id,
-                now=now,
-            )
-        async with self._uow_factory() as uow:
-            if not allowed_audiences:
-                await uow.rollback()
-                return ()
-            metadata_rows = await uow.run_sync(query_in_tx)
-            await uow.rollback()
-        records: list[MemoryRecord] = []
-        for metadata in metadata_rows:
-            record = await self._read_profile_export_record_body(
-                metadata,
-                actor_subject_id=actor_subject_id,
-            )
-            if record is not None:
-                records.append(record)
-        return tuple(records)
-
-    async def _read_profile_export_record_body(
-        self,
-        metadata: _MemoryExportRecordMetadata,
-        *,
-        actor_subject_id: UUID,
-    ) -> MemoryRecord | None:
-        now = self._clock.now()
-        child_consent: ConsentReceipt | None = None
-
-        def authorize_in_tx(tx: UnitOfWorkProtocol) -> tuple[bool, UUID | None]:
-            actor = _subject_profile_row(tx, metadata.household_id, actor_subject_id)
-            target = _subject_profile_row(tx, metadata.household_id, metadata.subject_id)
-            if actor is None or target is None:
-                return False, None
-            _require_active_profile(actor)
-            _require_active_profile(target)
-            audiences, child_consent_subject_id = _memory_query_authorization(actor, target)
-            return metadata.audience in audiences, child_consent_subject_id
-
-        def recheck_and_read_in_tx(tx: UnitOfWorkProtocol) -> MemoryRecord | None:
-            current_time = self._clock.now()
-            now_text = utc_storage(current_time)
-            actor = _subject_profile_row(tx, metadata.household_id, actor_subject_id)
-            target = _subject_profile_row(tx, metadata.household_id, metadata.subject_id)
-            if actor is None or target is None:
-                return None
-            _require_active_profile(actor)
-            _require_active_profile(target)
-            current_audiences, current_child_consent_subject_id = _memory_query_authorization(
-                actor,
-                target,
-            )
-            if current_child_consent_subject_id is not None and child_consent_subject_id is None:
-                return None
-            if current_child_consent_subject_id is not None and not _child_consent_matches_in_tx(
-                tx, target, child_consent, current_time
-            ):
-                return None
-            if metadata.audience not in current_audiences:
-                return None
-            row = tx.exec_driver_sql(
-                f"SELECT {_MEMORY_EXPORT_METADATA_COLUMNS} FROM memory_records "
-                "WHERE household_id=? AND subject_id=? AND memory_id=? AND version=? "
-                "AND deleted_at IS NULL AND (valid_until IS NULL OR valid_until>?)",
-                (
-                    str(metadata.household_id),
-                    str(metadata.subject_id),
-                    str(metadata.memory_id),
-                    metadata.version,
-                    now_text,
-                ),
-            ).fetchone()
-            if row is None:
-                return None
-            current_metadata = _memory_export_metadata_from_row(
-                cast(_RowMappingSource, row)._mapping,
-            )
-            if not _memory_export_metadata_matches(current_metadata, metadata):
-                return None
-            valid_until_clause = (
-                "valid_until IS NULL" if metadata.valid_until is None else "valid_until=?"
-            )
-            valid_until_params: tuple[object, ...] = (
-                () if metadata.valid_until is None else (utc_storage(metadata.valid_until),)
-            )
-            body_row = tx.exec_driver_sql(
-                "SELECT content_json FROM memory_records "
-                "WHERE household_id=? AND subject_id=? AND memory_id=? AND version=? "
-                "AND kind=? AND audience=? AND sensitivity=? "
-                f"AND {valid_until_clause} "
-                "AND deleted_at IS NULL AND (valid_until IS NULL OR valid_until>?)",
-                (
-                    str(metadata.household_id),
-                    str(metadata.subject_id),
-                    str(metadata.memory_id),
-                    metadata.version,
-                    metadata.kind.value,
-                    metadata.audience.value,
-                    metadata.sensitivity.value,
-                    *valid_until_params,
-                    now_text,
-                ),
-            ).fetchone()
-            if body_row is None:
-                return None
-            body = cast(_RowMappingSource, body_row)._mapping
-            try:
-                return _memory_row_to_record(
-                    _memory_export_record_row(metadata, body["content_json"])
-                )
-            except ValueError:
-                return None
-
-        async with self._uow_factory() as uow:
-            may_read, child_consent_subject_id = await uow.run_sync(authorize_in_tx)
-            await uow.rollback()
-        if not may_read:
-            return None
-        if child_consent_subject_id is not None:
-            try:
-                child_consent = await _require_child_memory_consent_detached(
-                    self._child_memory_consents,
-                    household_id=metadata.household_id,
-                    child_subject_id=child_consent_subject_id,
-                    now=now,
-                )
-            except PermissionError:
-                return None
-        async with self._uow_factory() as uow:
-            record = await uow.run_sync(recheck_and_read_in_tx)
-            await uow.rollback()
-        return record
-
-    async def authorize_record_body(
-        self,
-        record: MemoryRecord,
-        context: MemoryReadContext,
-    ) -> bool:
-        """Authorize body decryption for one already-selected memory record.
-
-        Export reads a single encrypted row before decrypting its body.  This
-        method reuses the same actor/target/audience/child-consent policy as
-        ``query`` and then rechecks that the exact record version is still live
-        before the caller is allowed to decrypt the previously fetched body.
-        """
-        if type(record) is not MemoryRecord or type(context) is not MemoryReadContext:
-            raise TypeError("memory record authorization requires exact contract values")
-        if record.household_id != context.household_id:
-            raise PermissionError("memory query authorization denied")
-        now = self._clock.now()
-        expected_metadata = _memory_export_metadata_from_record(record)
-        child_consent: ConsentReceipt | None = None
-
-        def authorize_in_tx(tx: UnitOfWorkProtocol) -> tuple[bool, UUID | None]:
-            actor = _subject_profile_row(tx, context.household_id, context.actor_subject_id)
-            target = _subject_profile_row(tx, record.household_id, record.subject_id)
-            if actor is None or target is None:
-                raise PermissionError("memory query authorization denied")
-            _require_active_profile(actor)
-            _require_active_profile(target)
-            audiences, child_consent_subject_id = _memory_query_authorization(actor, target)
-            return record.audience in audiences, child_consent_subject_id
-
-        def recheck_in_tx(tx: UnitOfWorkProtocol) -> bool:
-            return _memory_export_record_current_in_tx(
-                tx, expected_metadata, context, child_consent, self._clock.now()
-            )
-
-        async with self._uow_factory() as uow:
-            may_read, child_consent_subject_id = await uow.run_sync(authorize_in_tx)
-            await uow.rollback()
-        if not may_read:
-            return False
-        if child_consent_subject_id is not None:
-            child_consent = await _require_child_memory_consent_detached(
-                self._child_memory_consents,
-                household_id=record.household_id,
-                child_subject_id=child_consent_subject_id,
-                now=now,
-            )
-        async with self._uow_factory() as uow:
-            may_read_after_recheck = await uow.run_sync(recheck_in_tx)
-            await uow.rollback()
-        return may_read_after_recheck
-
-    async def authorize_profile_export_records(
-        self,
-        records: tuple[MemoryRecord, ...],
-        context: MemoryReadContext,
-        *,
-        revalidate_profile: Callable[[UnitOfWorkProtocol], None],
-    ) -> tuple[MemoryRecord, ...]:
-        """Validate the whole selected set in one snapshot after detached policy work."""
-        if (
-            type(context) is not MemoryReadContext
-            or type(records) is not tuple
-            or len(records) > 64
-        ):
-            raise TypeError("memory profile export authorization requires bounded exact values")
-        if any(type(record) is not MemoryRecord for record in records):
-            raise TypeError("memory profile export authorization requires exact records")
-        if any(record.household_id != context.household_id for record in records):
-            raise PermissionError("memory query authorization denied")
-
-        def consent_subjects_in_tx(tx: UnitOfWorkProtocol) -> tuple[UUID | None, ...]:
-            actor = _subject_profile_row(tx, context.household_id, context.actor_subject_id)
-            if actor is None:
-                raise PermissionError("memory query authorization denied")
-            _require_active_profile(actor)
-            subjects: list[UUID | None] = []
-            for record in records:
-                target = _subject_profile_row(tx, record.household_id, record.subject_id)
-                if target is None:
-                    raise PermissionError("memory query authorization denied")
-                _require_active_profile(target)
-                _, child_id = _memory_query_authorization(actor, target)
-                subjects.append(child_id)
-            return tuple(subjects)
-
-        async with self._uow_factory() as uow:
-            consent_subjects = await uow.run_sync(consent_subjects_in_tx)
-            await uow.rollback()
-        consents: list[ConsentReceipt | None] = []
-        for child_id in consent_subjects:
-            consent = None
-            if child_id is not None:
-                with suppress(PermissionError):
-                    consent = await _require_child_memory_consent_detached(
-                        self._child_memory_consents,
-                        household_id=context.household_id,
-                        child_subject_id=child_id,
-                        now=self._clock.now(),
-                    )
-            consents.append(consent)
-
-        def recheck_records_in_tx(tx: UnitOfWorkProtocol) -> tuple[MemoryRecord, ...]:
-            now = self._clock.now()
-            revalidate_profile(tx)
-            return tuple(
-                record
-                for record, consent in zip(records, consents, strict=True)
-                if _memory_export_record_current_in_tx(
-                    tx, _memory_export_metadata_from_record(record), context, consent, now
-                )
-            )
-
-        async with self._uow_factory() as uow:
-            current_records = await uow.run_sync(recheck_records_in_tx)
-            await uow.rollback()
-        return current_records
+class LocalMemoryQueryService(MemoryProjectionReader):
+    """Canonical shared metadata-first memory query and export boundary."""
 
 
 def _proposal_row(
     tx: UnitOfWorkProtocol,
     proposal_id: UUID,
 ) -> dict[str, object] | None:
     row = tx.exec_driver_sql(
         f"SELECT {_PROPOSAL_COLUMNS} FROM memory_proposals WHERE proposal_id=?",
         (str(proposal_id),),
     ).fetchone()
@@ -1058,207 +617,32 @@ def _require_current_stored_child_authority(
         exclude=ignored,
     ):
         raise PermissionError("child memory proposal authority changed")
 
 
 class _RowMappingSource(Protocol):
     @property
     def _mapping(self) -> Mapping[str, object]: ...
 
 
-def _memory_export_metadata_from_record(record: MemoryRecord) -> _MemoryExportRecordMetadata:
-    return _MemoryExportRecordMetadata(
-        memory_id=record.memory_id,
-        household_id=record.household_id,
-        subject_id=record.subject_id,
-        version=record.version,
-        kind=_memory_kind(record.content),
-        audience=record.audience,
-        sensitivity=record.sensitivity,
-        valid_until=record.valid_until,
-    )
-
-
-def _memory_export_metadata_from_row(
-    row: Mapping[str, object],
-) -> _MemoryExportRecordMetadata:
-    reason = "memory export metadata corrupt"
-    return _MemoryExportRecordMetadata(
-        memory_id=_uuid_field(row["memory_id"], reason),
-        household_id=_uuid_field(row["household_id"], reason),
-        subject_id=_uuid_field(row["subject_id"], reason),
-        version=_positive_int_field(row["version"], reason),
-        kind=_memory_kind_field(row["kind"], reason),
-        audience=_memory_audience_field(row["audience"], reason),
-        sensitivity=_sensitivity_field(row["sensitivity"], reason),
-        valid_until=_optional_utc_field(row["valid_until"], reason),
-    )
-
-
-def _memory_export_record_row(
-    metadata: _MemoryExportRecordMetadata,
-    content_json: object,
-) -> Mapping[str, object]:
-    return {
-        "memory_id": str(metadata.memory_id),
-        "household_id": str(metadata.household_id),
-        "subject_id": str(metadata.subject_id),
-        "version": metadata.version,
-        "kind": metadata.kind.value,
-        "audience": metadata.audience.value,
-        "sensitivity": metadata.sensitivity.value,
-        "content_json": content_json,
-        "valid_until": None if metadata.valid_until is None else utc_storage(metadata.valid_until),
-    }
-
-
-def _memory_export_metadata_matches(
-    current: _MemoryExportRecordMetadata,
-    expected: _MemoryExportRecordMetadata,
-) -> bool:
-    return (
-        current.memory_id == expected.memory_id
-        and current.household_id == expected.household_id
-        and current.subject_id == expected.subject_id
-        and current.version == expected.version
-        and current.kind == expected.kind
-        and current.audience == expected.audience
-        and current.sensitivity == expected.sensitivity
-        and current.valid_until == expected.valid_until
-    )
-
-
-def _memory_export_record_current_in_tx(
-    tx: UnitOfWorkProtocol,
-    metadata: _MemoryExportRecordMetadata,
-    context: MemoryReadContext,
-    child_consent: ConsentReceipt | None,
-    now: datetime,
-) -> bool:
-    actor = _subject_profile_row(tx, context.household_id, context.actor_subject_id)
-    target = _subject_profile_row(tx, metadata.household_id, metadata.subject_id)
-    if actor is None or target is None:
-        return False
-    _require_active_profile(actor)
-    _require_active_profile(target)
-    audiences, child_id = _memory_query_authorization(actor, target)
-    if metadata.audience not in audiences:
-        return False
-    if child_id is not None and not _child_consent_matches_in_tx(tx, target, child_consent, now):
-        return False
-    row = tx.exec_driver_sql(
-        f"SELECT {_MEMORY_EXPORT_METADATA_COLUMNS} FROM memory_records "
-        "WHERE household_id=? AND subject_id=? AND memory_id=? AND version=? "
-        "AND deleted_at IS NULL AND (valid_until IS NULL OR valid_until>?)",
-        (
-            str(metadata.household_id),
-            str(metadata.subject_id),
-            str(metadata.memory_id),
-            metadata.version,
-            utc_storage(now),
-        ),
-    ).fetchone()
-    return row is not None and _memory_export_metadata_matches(
-        _memory_export_metadata_from_row(cast(_RowMappingSource, row)._mapping), metadata
-    )
-
-
-def _child_consent_matches_in_tx(
-    tx: UnitOfWorkProtocol,
-    target: Mapping[str, object],
-    receipt: ConsentReceipt | None,
-    now: datetime,
-) -> bool:
-    if (
-        receipt is None
-        or receipt.household_id != _uuid_field(target["household_id"], "memory subject corrupt")
-        or receipt.subject_id != _uuid_field(target["id"], "memory subject corrupt")
-        or receipt.purpose is not ConsentPurpose.CHILD_DURABLE_MEMORY
-        or not receipt.granted
-        or receipt.created_at > now
-        or (receipt.expires_at is not None and receipt.expires_at <= now)
-        or receipt.guardian_id
-        != _optional_uuid_field(target["guardian_id"], "memory guardian corrupt")
-        or receipt.actor_id != receipt.guardian_id
-        or receipt.guardian_generation
-        != _positive_int_field(target["guardian_generation"], "memory guardian corrupt")
-    ):
-        return False
-    # Retain and compare the verifier's evidence privately; none of these fields enter exports.
-    expected: dict[str, object] = {
-        "id": str(receipt.id),
-        "household_id": str(receipt.household_id),
-        "subject_id": str(receipt.subject_id),
-        "actor_id": str(receipt.actor_id),
-        "guardian_id": None if receipt.guardian_id is None else str(receipt.guardian_id),
-        "guardian_generation": receipt.guardian_generation,
-        "purpose": receipt.purpose.value,
-        "granted": 1,
-        "policy_version": receipt.policy_version,
-        "disclosure_version": receipt.disclosure_version,
-        "commitment_key_id": receipt.commitment_key_id,
-        "receipt_hmac": receipt.receipt_hmac,
-        "created_at": utc_storage(receipt.created_at),
-        "expires_at": None if receipt.expires_at is None else utc_storage(receipt.expires_at),
-    }
-    row = tx.exec_driver_sql(
-        f"SELECT {','.join(expected)} FROM consent_receipts "
-        "WHERE household_id=? AND subject_id=? AND purpose=? ORDER BY created_at DESC LIMIT 1",
-        (str(receipt.household_id), str(receipt.subject_id), receipt.purpose.value),
-    ).fetchone()
-    return row is not None and dict(cast(_RowMappingSource, row)._mapping) == expected
-
-
 def _positive_int_field(value: object, reason: str) -> int:
     if type(value) is bool:
         raise ValueError(reason)
     try:
         result = int(str(value))
     except ValueError:
         raise ValueError(reason) from None
     if result < 1:
         raise ValueError(reason)
     return result
 
 
-def _memory_kind_field(value: object, reason: str) -> MemoryKind:
-    try:
-        return MemoryKind(str(value))
-    except ValueError:
-        raise ValueError(reason) from None
-
-
-def _memory_audience_field(value: object, reason: str) -> MemoryAudience:
-    try:
-        return MemoryAudience(str(value))
-    except ValueError:
-        raise ValueError(reason) from None
-
-
-def _sensitivity_field(value: object, reason: str) -> Sensitivity:
-    try:
-        return Sensitivity(str(value))
-    except ValueError:
-        raise ValueError(reason) from None
-
-
-def _optional_utc_field(value: object, reason: str) -> datetime | None:
-    if value is None:
-        return None
-    if type(value) is not str:
-        raise ValueError(reason)
-    try:
-        return parse_utc_storage(value)
-    except ValueError:
-        raise ValueError(reason) from None
-
-
 def _proposal_draft_from_row(row: Mapping[str, object]) -> MemoryProposalDraft:
     content: MemoryContent | None = (
         None if row["content_json"] is None else _memory_content_from_json(row["content_json"])
     )
     return MemoryProposalDraft(
         proposal_id=_uuid_field(row["proposal_id"], "memory proposal id corrupt"),
         schema_version="1.0",
         operation=cast(_ProposalOperation, str(row["operation"])),
         household_id=_uuid_field(row["household_id"], "memory proposal household id corrupt"),
         subject_id=_uuid_field(row["subject_id"], "memory proposal subject id corrupt"),
@@ -1463,118 +847,10 @@ def _delete_memory_from_approved_proposal(
             now_text,
             str(draft.subject_id),
             str(draft.proposal_id),
             now_text,
             str(draft.target_memory_id),
             draft.expected_version,
         ),
     )
     if updated.rowcount != 1:
         raise PermissionError("memory record authorization denied")
-
-
-def _subject_profile_row(
-    tx: UnitOfWorkProtocol,
-    household_id: UUID,
-    subject_id: UUID,
-) -> dict[str, object] | None:
-    row = tx.exec_driver_sql(
-        f"SELECT {_SUBJECT_PROFILE_COLUMNS} FROM subjects WHERE household_id=? AND id=?",
-        (str(household_id), str(subject_id)),
-    ).fetchone()
-    if row is None:
-        return None
-    return dict(cast(_RowMappingSource, row)._mapping)
-
-
-def _require_active_profile(row: Mapping[str, object]) -> None:
-    if int(str(row["active"])) != 1 or row["revoked_at"] is not None:
-        raise PermissionError("memory query authorization denied")
-
-
-async def _require_child_memory_consent(
-    verifier: ChildMemoryConsentVerifierPort | None,
-    *,
-    uow: IdentityUnitOfWork,
-    child_subject_id: UUID,
-    now: datetime,
-) -> None:
-    if verifier is None:
-        raise PermissionError("child durable memory consent required")
-    try:
-        await verifier.require_current_in_uow(
-            uow,
-            child_subject_id,
-            ConsentPurpose.CHILD_DURABLE_MEMORY,
-            now,
-        )
-    except Exception as error:
-        raise PermissionError("child durable memory consent required") from error
-
-
-async def _require_child_memory_consent_detached(
-    verifier: ChildMemoryConsentVerifierPort | None,
-    *,
-    household_id: UUID,
-    child_subject_id: UUID,
-    now: datetime,
-) -> ConsentReceipt:
-    if verifier is None:
-        raise PermissionError("child durable memory consent required")
-    try:
-        require_current_hmac_valid = getattr(verifier, "require_current_hmac_valid", None)
-        if callable(require_current_hmac_valid):
-            receipt = await require_current_hmac_valid(
-                household_id,
-                child_subject_id,
-                ConsentPurpose.CHILD_DURABLE_MEMORY,
-                now,
-            )
-        else:
-            require_current = getattr(verifier, "require_current", None)
-            if not callable(require_current):
-                raise PermissionError("child durable memory consent required")
-            receipt = await require_current(
-                child_subject_id, ConsentPurpose.CHILD_DURABLE_MEMORY, now
-            )
-        if (
-            type(receipt) is not ConsentReceipt
-            or receipt.household_id != household_id
-            or receipt.subject_id != child_subject_id
-            or receipt.purpose is not ConsentPurpose.CHILD_DURABLE_MEMORY
-        ):
-            raise PermissionError("child durable memory consent required")
-        return receipt
-    except Exception as error:
-        raise PermissionError("child durable memory consent required") from error
-
-
-def _memory_query_authorization(
-    actor: Mapping[str, object],
-    target: Mapping[str, object],
-) -> tuple[tuple[MemoryAudience, ...], UUID | None]:
-    actor_id = _uuid_field(actor["id"], "memory query actor id corrupt")
-    target_id = _uuid_field(target["id"], "memory query target id corrupt")
-    actor_class = str(actor["profile_class"])
-    target_class = str(target["profile_class"])
-    target_is_child = target_class in _CHILD_PROFILE_CLASSES
-    actor_is_adult = actor_class in _ADULT_PROFILE_CLASSES
-    same_subject = actor_id == target_id
-    audiences: list[MemoryAudience] = []
-
-    if same_subject:
-        audiences.append(MemoryAudience.SUBJECT_PRIVATE)
-    if not target_is_child:
-        if same_subject or actor_is_adult:
-            audiences.append(MemoryAudience.HOUSEHOLD_ADULTS)
-        audiences.append(MemoryAudience.HOUSEHOLD_ALL)
-    elif same_subject:
-        audiences.append(MemoryAudience.HOUSEHOLD_ALL)
-    elif _is_exact_current_guardian(actor_id, target):
-        audiences.extend((MemoryAudience.GUARDIAN_CHILD, MemoryAudience.HOUSEHOLD_ALL))
-
-    return tuple(dict.fromkeys(audiences)), target_id if target_is_child else None
-
-
-def _is_exact_current_guardian(actor_id: UUID, target: Mapping[str, object]) -> bool:
-    guardian_id = _optional_uuid_field(target["guardian_id"], "memory query guardian id corrupt")
-    return guardian_id == actor_id and int(str(target["guardian_generation"])) >= 1

## apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py
index 0b2e29c..8777f93 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py
@@ -25,20 +25,21 @@ from pydantic import ValidationError
 from sqlalchemy import Engine
 from sqlalchemy.exc import IntegrityError as SqlAlchemyIntegrityError
 from sqlalchemy.exc import OperationalError as SqlAlchemyOperationalError
 from tuntun_contracts.actions import ActionReceipt
 from tuntun_contracts.memory import MemoryReadContext, MemoryRecord
 from tuntun_contracts.policy import AuthContext
 from tuntun_contracts.ports import ClockPort
 from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
 from tuntun_core.adapters.sqlcipher.connection import _registry_snapshot, open_sqlcipher
 from tuntun_core.adapters.sqlcipher.local_memory import LocalMemoryQueryService
+from tuntun_core.adapters.sqlcipher.memory_projection import current_memory_owner_generation
 from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
 from tuntun_core.config.secure_paths import ensure_private_directory
 from tuntun_core.domain.profile import Profile
 from tuntun_core.services.data_lifecycle.backup import (
     BackupCreateCommand,
     BackupIntegrityState,
     BackupLifecycleState,
     BackupRestoreReceipt,
     FailedBackupCreation,
     ManagedBackup,
@@ -55,21 +56,21 @@ from tuntun_core.services.data_lifecycle.deletion import (
     ManagedBackupReconciliationPending,
     PostDeletionBackup,
     ProfileDeletionCommand,
     ProfileDeletionJob,
     post_deletion_backup_id,
 )
 from tuntun_core.services.data_lifecycle.export import (
     ACTION_RESULT_MAX_PAYLOAD_BYTES,
     ActionResult,
     ActionResultMetadata,
-    MemoryExportAuthorization,
+    MemoryExportCommand,
     _receipt_matches_result,
     _sanitize_result_filename,
 )
 from tuntun_core.services.identity.subject_revocation import SubjectAuthorityRevocationCascade
 from tuntun_core.services.search.route_authorization import (
     release_and_delete_proven_unsent_search_routes_in_transaction,
 )
 from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
 from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWork
 from tuntun_core.services.transactions.protocols import AsyncUnitOfWorkProtocol, UnitOfWorkProtocol
@@ -268,48 +269,22 @@ def _profile_export_summary(*, available: bool, count: int) -> Mapping[str, obje
 
 
 def _require_profile_export_current_owner_authority(
     tx: UnitOfWorkProtocol,
     *,
     household_id: UUID,
     actor_id: UUID,
 ) -> int:
     if not _table_exists(tx, "current_owner_authority"):
         raise PermissionError("profile_export_not_authorized")
-    row = _row_to_dict(
-        tx.exec_driver_sql(
-            "SELECT owner.owner_generation,subject.authority_generation,"
-            "subject.active,subject.revoked_at,subject.profile_class "
-            "FROM current_owner_authority AS owner "
-            "JOIN subjects AS subject ON subject.id=owner.subject_id "
-            "AND subject.household_id=owner.household_id "
-            "WHERE owner.household_id=? AND owner.subject_id=?",
-            (str(household_id), str(actor_id)),
-        ).fetchone()
-    )
-    if row is None:
-        raise PermissionError("profile_export_not_authorized")
-    owner_generation = _int_field(row["owner_generation"], "profile owner authority row corrupt")
-    authority_generation = _int_field(
-        row["authority_generation"], "profile owner authority row corrupt"
-    )
-    if (
-        _text_field(
-            row["profile_class"],
-            "profile owner authority row corrupt",
-            maximum=16,
-        )
-        != "owner"
-        or _int_field(row["active"], "profile owner authority row corrupt") != 1
-        or row["revoked_at"] is not None
-        or owner_generation != authority_generation
-    ):
+    owner_generation = current_memory_owner_generation(tx, household_id, actor_id)
+    if owner_generation is None:
         raise PermissionError("profile_export_not_authorized")
     return owner_generation
 
 
 def _profile_export_unique_rows(
     rows: tuple[Mapping[str, object], ...],
     *,
     identity_field: str,
     duplicate_reason: str,
 ) -> tuple[Mapping[str, object], ...]:
@@ -2592,74 +2567,57 @@ class SqlProfileExportSource:
         encrypted_persona_traits = snapshot["encrypted_persona_traits"]
         if encrypted_persona_traits is not None:
             persona_traits = self._profile_crypto.open_traits(
                 household_id,
                 profile_id,
                 expected_version,
                 cast(bytes, encrypted_persona_traits),
             ).model_dump(mode="json")
         memory_records: tuple[Mapping[str, object], ...] = ()
         redacted_record_count = 0
-        await revalidate_current_profile_export_authority()
-        try:
-            authorized_records = await self._memory_queries.query_for_profile_export(
-                household_id=household_id,
-                subject_id=profile_id,
-                actor_subject_id=auth.subject_id,
-                limit=64,
-            )
-        except PermissionError as exc:
-            if str(exc) != "child durable memory consent required":
-                raise
-            authorized_records = ()
-        authorized_by_snapshot: dict[
-            tuple[str, int, str, str, str, str | None],
-            MemoryRecord,
-        ] = {}
-        for record in authorized_records:
+        projected = await self._memory_queries.profile_export_projection(
+            household_id=household_id,
+            subject_id=profile_id,
+            actor_subject_id=actor_id,
+            limit=64,
+        )
+        authorized_by_snapshot = {}
+        for record, metadata in projected:
             key = _profile_export_memory_record_key(record)
             if key in authorized_by_snapshot:
                 raise PermissionError("profile_export_memory_projection_corrupt")
-            authorized_by_snapshot[key] = record
-        visible_records: list[MemoryRecord] = []
+            authorized_by_snapshot[key] = (record, metadata)
+        selected = []
         for row in cast(tuple[Mapping[str, object], ...], snapshot["memory_metadata"]):
             candidate = authorized_by_snapshot.get(_profile_export_memory_snapshot_key(row))
             if candidate is None:
                 redacted_record_count += 1
-                continue
-            try:
-                may_emit_body = await self._memory_queries.authorize_record_body(
-                    candidate,
-                    MemoryReadContext(
-                        household_id=household_id,
-                        actor_subject_id=actor_id,
-                    ),
-                )
-            except PermissionError as exc:
-                if str(exc) != "child durable memory consent required":
-                    raise
-                may_emit_body = False
-            if not may_emit_body:
-                redacted_record_count += 1
-                continue
-            visible_records.append(candidate)
-
-        await revalidate_current_profile_export_authority()
-        final_visible_records = await self._memory_queries.authorize_profile_export_records(
-            tuple(visible_records),
-            MemoryReadContext(household_id=household_id, actor_subject_id=actor_id),
-            revalidate_profile=revalidate_in_tx,
-        )
-        redacted_record_count += len(visible_records) - len(final_visible_records)
-        memory_records = tuple(
-            _profile_export_memory_record(record) for record in final_visible_records
-        )
+            else:
+                selected.append(candidate)
+        # One fresh final batch checks the original profile authority and every
+        # exact metadata fingerprint; no body is an authorization input.
+        async with self._uow_factory() as uow:
+            final_keys = await self._memory_queries.revalidate_profile_export_records_in_uow(
+                cast(IdentityUnitOfWork, uow),
+                tuple(metadata for _, metadata in selected),
+                MemoryReadContext(household_id=household_id, actor_subject_id=actor_id),
+                revalidate_profile=revalidate_in_tx,
+                now=self._clock.now(),
+            )
+            final_visible_records = tuple(
+                record for record, _ in selected if (record.memory_id, record.version) in final_keys
+            )
+            redacted_record_count += len(selected) - len(final_visible_records)
+            memory_records = tuple(
+                _profile_export_memory_record(record) for record in final_visible_records
+            )
+            await uow.rollback()
 
         return {
             "schema_version": "tuntun.profile-export.v1",
             "exported_at": exported_at_text,
             "profile": {
                 "account_state": {
                     "active": True,
                     "active_session_count": snapshot["active_session_count"],
                     "admin_sessions": snapshot["admin_sessions"],
                     "audit_summary": _profile_export_summary(available=False, count=0),
@@ -2712,68 +2670,56 @@ class SqlProfileExportSource:
             "memories": {
                 "embedding_summary": _profile_export_summary(available=False, count=0),
                 "records": memory_records,
                 "proposals": snapshot["memory_proposals"],
                 "redacted_record_count": redacted_record_count,
                 "revision_summary": _profile_export_summary(available=False, count=0),
             },
         }
 
 
-class SqlMemoryExportProjectionPolicy:
+class SqlMemoryExportProjector:
     def __init__(self, memory_queries: LocalMemoryQueryService) -> None:
         if type(memory_queries) is not LocalMemoryQueryService:
-            raise TypeError("memory export projection requires canonical memory query service")
+            raise TypeError("memory export requires canonical query service")
         self._memory_queries = memory_queries
 
-    async def authorize_encrypted_metadata(
+    async def project_exact(
         self,
-        encrypted: object,
+        command: MemoryExportCommand,
         auth: AuthContext,
-    ) -> MemoryExportAuthorization:
-        if type(auth) is not AuthContext:
-            raise TypeError("memory export auth must be exact")
-        if type(encrypted) is not MemoryRecord or auth.subject_id is None:
-            return MemoryExportAuthorization(may_decrypt_body=False)
+    ) -> MemoryRecord:
+        if type(command) is not MemoryExportCommand or type(auth) is not AuthContext:
+            raise TypeError("memory export requires exact command and auth")
         binding = auth.binding
         if (
-            binding.action_name != "memory.export"
-            or binding.household_id != encrypted.household_id
-            or binding.resource_id != encrypted.memory_id
+            command.binding != binding
+            or auth.subject_id is None
+            or binding.subject_id != auth.subject_id
+            or binding.action_name != "memory.export"
+            or binding.household_id != command.household_id
+            or binding.resource_id != command.memory_id
+            or binding.resource_type != "memory"
+            or binding.proposal_id != command.proposal_id
+            or binding.idempotency_key != command.idempotency_key
         ):
-            return MemoryExportAuthorization(may_decrypt_body=False)
-        may_decrypt = await self._memory_queries.authorize_record_body(
-            encrypted,
-            MemoryReadContext(
-                household_id=encrypted.household_id,
+            raise PermissionError("memory_export_scope_mismatch")
+        return await self._memory_queries.project_exact(
+            household_id=command.household_id,
+            subject_id=command.subject_id,
+            memory_id=command.memory_id,
+            expected_version=command.expected_version,
+            context=MemoryReadContext(
+                household_id=command.household_id,
                 actor_subject_id=auth.subject_id,
             ),
         )
-        return MemoryExportAuthorization(
-            may_decrypt_body=may_decrypt,
-        )
-
-
-class SqlMemoryBodyDecryptor:
-    async def decrypt_exact(
-        self,
-        encrypted: object,
-        memory_id: UUID,
-        expected_version: int,
-    ) -> object:
-        if (
-            type(encrypted) is not MemoryRecord
-            or encrypted.memory_id != memory_id
-            or encrypted.version != expected_version
-        ):
-            raise PermissionError("memory_export_scope_mismatch")
-        return encrypted.content
 
 
 class SqlProfileSessionRevocations:
     def __init__(self, uow_factory: AsyncUnitOfWorkFactory, clock: ClockPort) -> None:
         self._uow_factory = uow_factory
         self._clock = clock
 
     async def revoke_subject(self, profile_id: UUID) -> None:
         if type(profile_id) is not UUID:
             raise TypeError("profile session revocation requires exact profile id")
@@ -4291,19 +4237,18 @@ def _fsync_parent_directory(path: Path) -> None:
         os.close(parent_fd)
 
 
 __all__ = [
     "SqlBackupRecipientRepository",
     "SqlBackupRestoreSwitcher",
     "SqlCipherBackupContentIndexer",
     "SqlDatabaseMaintenance",
     "SqlManagedBackupCatalog",
     "SqlActionResultRepository",
-    "SqlMemoryBodyDecryptor",
-    "SqlMemoryExportProjectionPolicy",
+    "SqlMemoryExportProjector",
     "SqlOneTimeActionResultStore",
     "SqlProfileDataDestroyer",
     "SqlProfileDeletionJobRepository",
     "SqlProfileExportSource",
     "SqlProfileSessionRevocations",
     "action_result_repository_facades",
 ]

## apps/core/src/tuntun_core/services/data_lifecycle/export.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/apps/core/src/tuntun_core/services/data_lifecycle/export.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/data_lifecycle/export.py
index d2d3fb6..89cda64 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/apps/core/src/tuntun_core/services/data_lifecycle/export.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/data_lifecycle/export.py
@@ -21,21 +21,21 @@ from tuntun_contracts.actions import (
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
-from tuntun_contracts.memory import MemoryContent
+from tuntun_contracts.memory import MemoryContent, MemoryRecord
 from tuntun_contracts.policy import AuthContext
 from tuntun_core.services.actions.claims import ActionExecutionClaim
 from tuntun_core.services.actions.completion import ExternalActionCompletion
 from tuntun_core.services.actions.parameter_binding import (
     ActionBindingVerifier,
     ActionParameterBindingVerifier,
 )
 from tuntun_core.services.actions.providers.timer import ActionReceiptFactoryPort
 
 from .backup_format import (
@@ -295,25 +295,20 @@ class ProfileExportCommand:
     idempotency_key: UUID
     profile_id: UUID
     expected_version: int
     binding: ActionBinding
 
     def __post_init__(self) -> None:
         if self.expected_version < 1:
             raise ValueError("profile export expected version must be positive")
 
 
-@dataclass(frozen=True, slots=True)
-class MemoryExportAuthorization:
-    may_decrypt_body: bool
-
-
 class PrivacyAuthorityPort(Protocol):
     def require_open(self) -> None: ...
 
 
 @dataclass(frozen=True, slots=True)
 class ActionResultMetadata:
     """Payload-free routing metadata; never an authorization credential."""
 
     proposal_id: UUID
     household_id: UUID
@@ -675,46 +670,26 @@ class OneTimeActionResultStore:
                 and self._proposal_tombstones.get(tombstone.proposal_id) is tombstone
             ):
                 self._proposal_tombstones.pop(tombstone.proposal_id, None)
             self._entries_by_token.pop(token, None)
 
 
 class ClockPort(Protocol):
     def now(self) -> datetime: ...
 
 
-class MemoryExportRepositoryPort(Protocol):
-    async def get_exact_scoped(
+class MemoryExportProjectorPort(Protocol):
+    async def project_exact(
         self,
-        *,
-        household_id: UUID,
-        subject_id: UUID,
-        memory_id: UUID,
-        expected_version: int,
-    ) -> object: ...
-
-
-class MemoryProjectionPolicyPort(Protocol):
-    async def authorize_encrypted_metadata(
-        self,
-        encrypted: object,
+        command: MemoryExportCommand,
         auth: AuthContext,
-    ) -> MemoryExportAuthorization: ...
-
-
-class MemoryBodyDecryptorPort(Protocol):
-    async def decrypt_exact(
-        self,
-        encrypted: object,
-        memory_id: UUID,
-        expected_version: int,
-    ) -> object: ...
+    ) -> MemoryRecord: ...
 
 
 def _authorized_result_subject(auth: AuthContext) -> UUID:
     subject_id = auth.subject_id
     if type(subject_id) is not UUID:
         raise PermissionError("action_result_actor_required")
     return subject_id
 
 
 class ProfileExportSourcePort(Protocol):
@@ -1074,77 +1049,65 @@ class LifecycleActionCommandMapper:
                     profile_id=command.profile_id,
                     expected_version=command.expected_version,
                 ),
             )
 
 
 class MemoryExportService:
     def __init__(
         self,
         *,
-        memories: MemoryExportRepositoryPort,
-        projection_policy: MemoryProjectionPolicyPort,
-        decryptor: MemoryBodyDecryptorPort,
+        projector: MemoryExportProjectorPort,
         binding_verifier: ActionBindingVerifier,
         parameter_verifier: ActionParameterBindingVerifier | None,
         clock: ClockPort,
     ) -> None:
-        self._memories = memories
-        self._projection_policy = projection_policy
-        self._decryptor = decryptor
+        self._projector = projector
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
-        encrypted = await self._memories.get_exact_scoped(
-            household_id=command.household_id,
-            subject_id=command.subject_id,
-            memory_id=command.memory_id,
-            expected_version=command.expected_version,
-        )
-        authorization = await self._projection_policy.authorize_encrypted_metadata(
-            encrypted,
-            auth,
-        )
+        record = await self._projector.project_exact(command, auth)
         if (
-            type(authorization) is not MemoryExportAuthorization
-            or not authorization.may_decrypt_body
+            type(record) is not MemoryRecord
+            or record.household_id != command.household_id
+            or record.subject_id != command.subject_id
+            or record.memory_id != command.memory_id
+            or record.version != command.expected_version
         ):
+            raise PermissionError("memory_export_scope_mismatch")
+        record = MemoryRecord.model_validate(record.model_dump(mode="python"), strict=True)
+        if record.valid_until is not None and record.valid_until <= self._clock.now():
             raise PermissionError("memory_export_not_authorized")
-        body = await self._decryptor.decrypt_exact(
-            encrypted,
-            command.memory_id,
-            command.expected_version,
-        )
         return ActionResult(
             proposal_id=command.proposal_id,
             idempotency_key=command.idempotency_key,
             subject_id=actor_id,
             media_type="application/json",
             cache_control="no-store",
-            document=_immutable_json_object(_one_memory_document(encrypted, body)),
+            document=_immutable_json_object(_one_memory_document(record, record.content)),
             expires_at=_result_expires_at(self._clock, receipt),
             grant_id=auth.grant_id,
             receipt_id=receipt_id,
             receipt=receipt,
             memory_id=command.memory_id,
             memory_version=command.expected_version,
             profile_id=command.subject_id,
             filename="memory-export.json",
         )
 
@@ -2371,21 +2334,21 @@ def _safe_result_extension(filename: str) -> str:
     if extension.isascii() and extension.isalnum() and 1 <= len(extension) <= 12:
         return f".{extension}"
     return ".json"
 
 
 __all__ = [
     "ActionResult",
     "ACTION_RESULT_MAX_PAYLOAD_BYTES",
     "LifecycleActionCommandMapper",
     "LifecycleExternalActionProvider",
-    "MemoryExportAuthorization",
+    "MemoryExportProjectorPort",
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

## apps/core/src/tuntun_core/services/data_lifecycle/__init__.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/apps/core/src/tuntun_core/services/data_lifecycle/__init__.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/data_lifecycle/__init__.py
index 6c74de7..0e5a90a 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/apps/core/src/tuntun_core/services/data_lifecycle/__init__.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/data_lifecycle/__init__.py
@@ -5,38 +5,38 @@ from .deletion import (
     ManagedBackupReconciliationPending,
     ProfileDeletionCommand,
     ProfileDeletionJob,
     ProfileDeletionOutcome,
     ProfileDeletionService,
 )
 from .export import (
     ActionResult,
     LifecycleActionCommandMapper,
     LifecycleExternalActionProvider,
-    MemoryExportAuthorization,
     MemoryExportCommand,
+    MemoryExportProjectorPort,
     MemoryExportService,
     OneTimeActionResultStore,
     ProfileExportCommand,
     ProfileExportService,
 )
 from .recovery import DataLifecycleStartupReconciler, StartupReconciliationResult
 from .retention import RetentionCandidate, RetentionPlan, RetentionPlanner
 
 __all__ = [
     "ActionResult",
     "DataLifecycleStartupReconciler",
     "LifecycleActionCommandMapper",
     "LifecycleExternalActionProvider",
     "ManagedBackupCatalog",
     "ManagedBackupReconciliationPending",
-    "MemoryExportAuthorization",
+    "MemoryExportProjectorPort",
     "MemoryExportCommand",
     "MemoryExportService",
     "OneTimeActionResultStore",
     "ProfileDeletionCommand",
     "ProfileDeletionJob",
     "ProfileDeletionOutcome",
     "ProfileDeletionService",
     "ProfileExportCommand",
     "ProfileExportService",
     "RetentionCandidate",

## apps/core/src/tuntun_core/bootstrap/action_memory.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/apps/core/src/tuntun_core/bootstrap/action_memory.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/action_memory.py
index 90bf5a0..4e2f8be 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/apps/core/src/tuntun_core/bootstrap/action_memory.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/action_memory.py
@@ -23,30 +23,30 @@ from tuntun_core.adapters.sqlcipher.action_repositories import (
     action_repository_facades,
 )
 from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
 from tuntun_core.adapters.sqlcipher.child_memory_decisions import SqlChildMemoryDecisionService
 from tuntun_core.adapters.sqlcipher.data_lifecycle import (
     SqlBackupRecipientRepository,
     SqlBackupRestoreSwitcher,
     SqlCipherBackupContentIndexer,
     SqlDatabaseMaintenance,
     SqlManagedBackupCatalog,
-    SqlMemoryBodyDecryptor,
-    SqlMemoryExportProjectionPolicy,
+    SqlMemoryExportProjector,
     SqlOneTimeActionResultStore,
     SqlProfileDataDestroyer,
     SqlProfileDeletionJobRepository,
     SqlProfileExportSource,
     SqlProfileSessionRevocations,
     action_result_repository_facades,
 )
 from tuntun_core.adapters.sqlcipher.local_memory import (
+    ChildMemoryConsentVerifierPort,
     LocalMemoryProposalService,
     LocalMemoryQueryService,
 )
 from tuntun_core.adapters.sqlcipher.memory_repository import SqlMemoryRepository
 from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
 from tuntun_core.bootstrap.local_presence import build_local_presence_service
 from tuntun_core.services.actions.claim_audit import ActionClaimAuditMapper
 from tuntun_core.services.actions.claims import (
     ActionExecutionClaimAuthenticator,
     ActionExecutionClaimAuthorityService,
@@ -258,20 +258,21 @@ class ActionMemoryRuntime:
     action_receipts: ProductionActionReceiptFactory
     action_results: SqlOneTimeActionResultStore
     action_provenance: ActionProposalProvenance
     local_action_sources: AuditActionSourceReceiptService
     action_proposals: ActionProposalService
     action_parameter_commitments: PrivateCommitmentService
     action_policy_requests: ActionPolicyRequestFactory
     action_mutations: ActionMutationCoordinator
     memory_proposals: LocalMemoryProposalService
     memory_queries: LocalMemoryQueryService
+    child_memory_consents: ChildMemoryConsentVerifierPort
     provider_response_receipts: ProviderResponseReceiptService
     proposal_stager: AssistantProposalStager
 
 
 def install_lifecycle_external_action_provider(
     registry: ActionProviderRegistry,
     provider: LifecycleExternalActionProvider,
 ) -> LifecycleExternalActionProvider:
     if type(registry) is not ActionProviderRegistry:
         raise TypeError("lifecycle action provider registry must be exact")
@@ -465,25 +466,22 @@ def build_sqlcipher_lifecycle_external_action_provider(
         or type(action_results) is not SqlOneTimeActionResultStore
         or type(memory_queries) is not LocalMemoryQueryService
         or type(subject_revocations) is not SubjectAuthorityRevocationCascade
     ):
         raise TypeError("lifecycle provider production composition incomplete")
     binding_verifier = ActionBindingVerifier()
     parameter_verifier = ActionParameterBindingVerifier(
         keys.action_parameters.root_key,
         key_id=keys.action_parameters.key_id,
     )
-    memory_repository = SqlMemoryRepository(async_uow_factory, clock)
     memory_exports = MemoryExportService(
-        memories=memory_repository,
-        projection_policy=SqlMemoryExportProjectionPolicy(memory_queries),
-        decryptor=SqlMemoryBodyDecryptor(),
+        projector=SqlMemoryExportProjector(memory_queries),
         binding_verifier=binding_verifier,
         parameter_verifier=parameter_verifier,
         clock=clock,
     )
     if profile_export_writer is None:
         if secret_provider is None:
             raise TypeError("lifecycle provider profile export composition incomplete")
         profile_export_writer = ProfileExportTtbkWriter(
             keys=SecretProviderProfileExportKeyProvider(secret_provider),
             recipients=_NoProfileExportRecoveryRecipients(),
@@ -684,20 +682,21 @@ def build_sqlcipher_action_memory_runtime(
             pseudonyms=pseudonyms,
         ),
     )
     action_provider_registry.register_local(
         MemoryLocalActionProvider(memory_proposals, action_receipts)
     )
     memory_queries = LocalMemoryQueryService(
         async_uow_factory,
         clock,
         child_memory_consents=identity_services.consents,
+        child_authority_commitments=MemoryChildAuthorityCommitments(action_parameter_commitments),
     )
     proposal_stager = AssistantProposalStager(
         uow_factory=async_uow_factory,
         provider_receipts=cast(
             ProviderResponseReceiptVerifierPort,
             provider_response_receipts,
         ),
         mapper_factory=cast(
             AssistantProposalMapperFactoryPort,
             CurrentTurnProposalMapperFactory(
@@ -715,20 +714,21 @@ def build_sqlcipher_action_memory_runtime(
         action_receipts=action_receipts,
         action_results=action_results,
         action_provenance=action_provenance,
         local_action_sources=local_sources,
         action_proposals=action_proposals,
         action_parameter_commitments=action_parameter_commitments,
         action_policy_requests=action_policy_requests,
         action_mutations=action_mutations,
         memory_proposals=memory_proposals,
         memory_queries=memory_queries,
+        child_memory_consents=identity_services.consents,
         provider_response_receipts=provider_response_receipts,
         proposal_stager=proposal_stager,
     )
 
 
 def _require_utc_now(value: object) -> datetime:
     if type(value) is not datetime or value.tzinfo is None or value.utcoffset() is None:
         raise RuntimeError("action receipt clock invalid")
     if value.utcoffset() != timedelta(0):
         raise RuntimeError("action receipt clock invalid")

## tests/integration/memory/test_child_memory_projection.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/tests/integration/memory/test_child_memory_projection.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/memory/test_child_memory_projection.py
index 274696f..ba9f962 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/tests/integration/memory/test_child_memory_projection.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/memory/test_child_memory_projection.py
@@ -1,29 +1,492 @@
 from __future__ import annotations
 
+from contextlib import contextmanager
+from dataclasses import replace
 from datetime import timedelta
+from uuid import uuid4
 
 import pytest
 from sqlalchemy import event
 from tuntun_contracts.base import Sensitivity
-from tuntun_contracts.memory import MemoryKind, MemoryQuery, MemoryReadContext
+from tuntun_contracts.memory import MemoryAudience, MemoryKind, MemoryQuery, MemoryReadContext
+from tuntun_core.services.storage_time import utc_storage
 
-from tests.integration.memory.test_child_memory_decisions import _prepare
+from tests.integration.memory.test_child_memory_decisions import (
+    _contents,
+    _make_current_owner,
+    _prepare,
+)
 from tests.integration.memory.test_child_memory_proposal_authority import (
+    _actual_mapped_draft,
+    _actual_provider_output,
+    _alter_draft,
     _Harness,
     _replace_consent_through_real_service,
     child_runtime,
 )
 
 __all__ = ["child_runtime"]
 
 
+@contextmanager
+def _statements(harness):
+    statements = []
+
+    def observe(_connection, _cursor, statement, _parameters, _context, _executemany):
+        normalized = " ".join(statement.lower().split())
+        if normalized.startswith("select"):
+            statements.append(normalized)
+
+    event.listen(harness.engine, "before_cursor_execute", observe)
+    try:
+        yield statements
+    finally:
+        event.remove(harness.engine, "before_cursor_execute", observe)
+
+
+async def _approve(harness, *, kind="preference", audience=MemoryAudience.GUARDIAN_CHILD):
+    output, output_context = await _actual_provider_output(harness)
+    draft, context = await _actual_mapped_draft(harness, output, output_context)
+    draft = _alter_draft(draft, content=_contents(harness)[kind], audience=audience)
+    staged, grant, memory_id, _ = await _prepare(harness, proposal=draft, context=context)
+    await harness.runtime.action_mutations.execute(staged.proposal_id, grant)
+    return memory_id
+
+
+async def _authorization(harness, memory_id, actor_id=None):
+    queries = harness.runtime.memory_queries
+    async with harness.factory() as uow:
+        metadata = await queries.load_metadata_in_uow(uow, memory_id)
+        assert metadata is not None
+        auth = await queries.authorize_metadata_in_uow(
+            uow,
+            metadata,
+            MemoryReadContext(
+                household_id=harness.household_id,
+                actor_subject_id=actor_id or harness.guardian_id,
+            ),
+            purpose="recall",
+            now=harness.clock.now(),
+        )
+        await uow.rollback()
+    return auth
+
+
+def _add_actor(harness, profile_class):
+    actor_id = uuid4()
+    with harness.engine.begin() as db:
+        db.exec_driver_sql(
+            "INSERT INTO subjects (id,household_id,guardian_id,guardian_generation,profile_class,"
+            "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
+            "active,authority_generation,version,next_reenrollment_reminder_at,created_at,"
+            "updated_at,revoked_at) SELECT ?,household_id,guardian_id,guardian_generation,?,"
+            "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
+            "active,authority_generation,version,next_reenrollment_reminder_at,created_at,"
+            "updated_at,revoked_at FROM subjects WHERE id=?",
+            (
+                str(actor_id),
+                profile_class,
+                str(harness.child_id if profile_class in {"k2", "n1"} else harness.guardian_id),
+            ),
+        )
+    return actor_id
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "kind", ("episodic", "semantic", "preference", "procedural", "relational", "policy")
+)
+@pytest.mark.parametrize("audience", (MemoryAudience.GUARDIAN_CHILD, MemoryAudience.HOUSEHOLD_ALL))
+async def test_real_writer_all_durable_kinds_verify_metadata_before_exact_body(
+    child_runtime, kind, audience
+):
+    _make_current_owner(child_runtime)
+    memory_id = await _approve(child_runtime, kind=kind, audience=audience)
+    with _statements(child_runtime) as statements:
+        auth = await _authorization(child_runtime, memory_id)
+        assert auth.may_read_body
+        async with child_runtime.factory() as uow:
+            record = await child_runtime.runtime.memory_queries.read_authorized_body_in_uow(
+                uow,
+                auth,
+                now=child_runtime.clock.now(),
+            )
+            await uow.rollback()
+    assert record is not None and record.memory_id == memory_id
+    assert record.content == _contents(child_runtime)[kind]
+    body = [i for i, value in enumerate(statements) if "content_json" in value]
+    assert body == [len(statements) - 1]
+    assert any("memory_record_child_authorities" in value for value in statements[: body[0]])
+    assert any("consent_receipts" in value for value in statements[: body[0]])
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("audience", (MemoryAudience.GUARDIAN_CHILD, MemoryAudience.HOUSEHOLD_ALL))
+@pytest.mark.parametrize("actor", ("guardian", "child", "adult", "owner", "guest", "other_child"))
+async def test_per_record_child_audience_matrix(child_runtime, audience, actor):
+    memory_id = await _approve(child_runtime, audience=audience)
+    actor_id = (
+        child_runtime.guardian_id
+        if actor == "guardian"
+        else child_runtime.child_id
+        if actor == "child"
+        else uuid4()
+        if actor == "guest"
+        else _add_actor(child_runtime, "k2" if actor == "other_child" else actor)
+    )
+    allowed = actor in {"guardian", "child"} or (
+        audience is MemoryAudience.HOUSEHOLD_ALL and actor in {"adult", "owner"}
+    )
+    with _statements(child_runtime) as statements:
+        auth = await _authorization(child_runtime, memory_id, actor_id)
+        # A fabricated True cannot turn an authorization snapshot into a capability.
+        async with child_runtime.factory() as uow:
+            record = await child_runtime.runtime.memory_queries.read_authorized_body_in_uow(
+                uow,
+                replace(auth, may_read_body=True),
+                now=child_runtime.clock.now(),
+            )
+            await uow.rollback()
+    assert auth.may_read_body is allowed
+    assert (record is not None) is allowed
+    assert sum("content_json" in value for value in statements) == int(allowed)
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "change",
+    (
+        "new_receipt",
+        "revoke",
+        "regrant",
+        "guardian",
+        "child_generation",
+        "guardian_inactive",
+        "version",
+        "deletion",
+        "expiry",
+        "class_adult",
+        "class_transition",
+        "evidence_hmac",
+        "receipt_hmac",
+        "final_claim",
+    ),
+)
+async def test_committed_change_between_metadata_and_body_is_rechecked(child_runtime, change):
+    memory_id = await _approve(child_runtime)
+    authorization = await _authorization(child_runtime, memory_id)
+    assert authorization.may_read_body
+    if change == "new_receipt":
+        child_runtime.clock.current += timedelta(seconds=1)
+        await _replace_consent_through_real_service(child_runtime, child_runtime.guardian_id, 1)
+    elif change in {"revoke", "regrant"}:
+        from tests.integration.memory.test_child_memory_consent_revocation import (
+            _grant_child_memory_consent,
+            _revoke_child_memory_consent,
+        )
+
+        child_runtime.clock.current += timedelta(seconds=1)
+        revoked = await _revoke_child_memory_consent(child_runtime)
+        if change == "regrant":
+            child_runtime.clock.current += timedelta(seconds=1)
+            await _grant_child_memory_consent(child_runtime, revoked.id)
+    else:
+        new_guardian = _add_actor(child_runtime, "adult") if change == "guardian" else None
+        with child_runtime.engine.begin() as db:
+            if change == "guardian":
+                db.exec_driver_sql(
+                    "UPDATE subjects SET guardian_id=?,guardian_generation=2 WHERE id=?",
+                    (str(new_guardian), str(child_runtime.child_id)),
+                )
+            elif change == "child_generation":
+                db.exec_driver_sql(
+                    "UPDATE subjects SET authority_generation=2 WHERE id=?",
+                    (str(child_runtime.child_id),),
+                )
+            elif change == "guardian_inactive":
+                db.exec_driver_sql(
+                    "UPDATE subjects SET active=0 WHERE id=?", (str(child_runtime.guardian_id),)
+                )
+            elif change == "version":
+                db.exec_driver_sql(
+                    "UPDATE memory_records SET version=2 WHERE memory_id=?", (str(memory_id),)
+                )
+            elif change == "deletion":
+                db.exec_driver_sql(
+                    "UPDATE memory_records SET "
+                    "deleted_at=?,deleted_by_subject_id=?,deleted_proposal_id=? WHERE memory_id=?",
+                    (
+                        utc_storage(child_runtime.clock.now()),
+                        str(child_runtime.guardian_id),
+                        str(uuid4()),
+                        str(memory_id),
+                    ),
+                )
+            elif change == "expiry":
+                db.exec_driver_sql(
+                    "UPDATE memory_records SET valid_until=? WHERE memory_id=?",
+                    (utc_storage(child_runtime.clock.now()), str(memory_id)),
+                )
+            elif change in {"class_adult", "class_transition"}:
+                target = (
+                    "adult"
+                    if change == "class_adult"
+                    else "n1"
+                    if authorization.metadata.child_authority.child_profile_class == "k2"
+                    else "k2"
+                )
+                if change == "class_adult":
+                    db.exec_driver_sql(
+                        "UPDATE subjects SET "
+                        "profile_class=?,guardian_id=NULL,guardian_generation=0 WHERE id=?",
+                        (target, str(child_runtime.child_id)),
+                    )
+                else:
+                    db.exec_driver_sql(
+                        "UPDATE subjects SET profile_class=? WHERE id=?",
+                        (target, str(child_runtime.child_id)),
+                    )
+            elif change == "evidence_hmac":
+                db.exec_driver_sql("DROP TRIGGER memory_record_child_authorities_no_update")
+                db.exec_driver_sql(
+                    "UPDATE memory_record_child_authorities SET "
+                    "decision_policy_version='substitution' WHERE memory_id=?",
+                    (str(memory_id),),
+                )
+            elif change == "receipt_hmac":
+                db.exec_driver_sql(
+                    "UPDATE consent_receipts SET receipt_hmac=? WHERE id=?",
+                    (b"x" * 32, str(child_runtime.current_consent_id)),
+                )
+            elif change == "final_claim":
+                db.exec_driver_sql(
+                    "UPDATE memory_records SET "
+                    "content_json=replace(content_json,'short','altered') WHERE memory_id=?",
+                    (str(memory_id),),
+                )
+    with _statements(child_runtime) as statements:
+        if change in {"receipt_hmac", "final_claim", "evidence_hmac"}:
+            from tuntun_core.services.identity.consent import ConsentDenied
+
+            with pytest.raises((PermissionError, ConsentDenied)):
+                async with child_runtime.factory() as uow:
+                    await child_runtime.runtime.memory_queries.read_authorized_body_in_uow(
+                        uow, authorization, now=child_runtime.clock.now()
+                    )
+        else:
+            async with child_runtime.factory() as uow:
+                record = await child_runtime.runtime.memory_queries.read_authorized_body_in_uow(
+                    uow, authorization, now=child_runtime.clock.now()
+                )
+                await uow.rollback()
+            assert (record is not None) is (change == "class_transition")
+    assert sum("content_json" in value for value in statements) == int(
+        change in {"class_transition", "final_claim"}
+    )
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("change", ("owner_lost", "consent_changed", "legacy"))
+async def test_child_policy_requires_current_owner_and_current_child_authority(
+    child_runtime, change
+):
+    _make_current_owner(child_runtime)
+    memory_id = await _approve(child_runtime, kind="policy")
+    if change == "consent_changed":
+        child_runtime.clock.current += timedelta(seconds=1)
+        await _replace_consent_through_real_service(child_runtime, child_runtime.guardian_id, 1)
+    else:
+        with child_runtime.engine.begin() as db:
+            if change == "owner_lost":
+                db.exec_driver_sql(
+                    "DELETE FROM current_owner_authority WHERE household_id=?",
+                    (str(child_runtime.household_id),),
+                )
+            else:
+                db.exec_driver_sql(
+                    "DELETE FROM memory_record_child_authorities WHERE memory_id=?",
+                    (str(memory_id),),
+                )
+    with _statements(child_runtime) as statements:
+        auth = await _authorization(child_runtime, memory_id)
+        assert not auth.may_read_body
+    assert not any("content_json" in value for value in statements)
+
+
+@pytest.mark.asyncio
+async def test_recall_final_batch_excludes_earlier_body_changed_during_later_await(
+    child_runtime, monkeypatch
+):
+    from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
+    from tuntun_core.adapters.sqlcipher.local_memory import LocalMemoryQueryService
+
+    first = await _approve(child_runtime)
+    second = await _approve(child_runtime)
+    seen = []
+    original = LocalMemoryQueryService.read_authorized_body_in_uow
+    original_rollback = AsyncUnitOfWork.rollback
+    pending = set()
+
+    async def after_body(self, uow, authorization, *, now):
+        record = await original(self, uow, authorization, now=now)
+        assert record is not None
+        seen.append(record.memory_id)
+        if len(seen) == 2:
+            pending.add(id(uow))
+        return record
+
+    async def after_body_transaction(self):
+        await original_rollback(self)
+        if id(self) in pending:
+            pending.remove(id(self))
+            with child_runtime.engine.begin() as db:
+                db.exec_driver_sql(
+                    "UPDATE memory_records SET version=2 WHERE memory_id=?", (str(seen[0]),)
+                )
+
+    monkeypatch.setattr(LocalMemoryQueryService, "read_authorized_body_in_uow", after_body)
+    monkeypatch.setattr(AsyncUnitOfWork, "rollback", after_body_transaction)
+    records, body_selects = await _query_with_body_select_observer(child_runtime)
+    assert set(seen) == {first, second}
+    assert tuple(record.memory_id for record in records) == (seen[1],)
+    assert len(body_selects) == 2
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("corruption", ("partial", "child_safe", "sources", "key"))
+async def test_corrupt_record_evidence_raises_before_any_body(child_runtime, corruption):
+    import json
+
+    memory_id = await _approve(child_runtime, audience=MemoryAudience.HOUSEHOLD_ALL)
+    with child_runtime.engine.begin() as db:
+        db.exec_driver_sql("DROP TRIGGER memory_record_child_authorities_no_update")
+        # Bypass only schema checks to exercise the strict reader against damaged storage.
+        db.exec_driver_sql("PRAGMA ignore_check_constraints=ON")
+        if corruption == "partial":
+            db.exec_driver_sql(
+                "UPDATE memory_record_child_authorities SET final_claim_commitment_json='{}' "
+                "WHERE memory_id=?",
+                (str(memory_id),),
+            )
+        elif corruption == "child_safe":
+            db.exec_driver_sql(
+                "UPDATE memory_record_child_authorities "
+                "SET child_safe_audience_approval_grant_id=NULL "
+                "WHERE memory_id=?",
+                (str(memory_id),),
+            )
+        elif corruption == "sources":
+            db.exec_driver_sql(
+                "UPDATE memory_record_child_authorities SET source_receipt_ids_json=? "
+                "WHERE memory_id=?",
+                (json.dumps([str(uuid4())]), str(memory_id)),
+            )
+        else:
+            commitment = json.loads(
+                db.exec_driver_sql(
+                    "SELECT commitment_json FROM memory_record_child_authorities WHERE memory_id=?",
+                    (str(memory_id),),
+                ).scalar_one()
+            )
+            commitment["key_id"] = "substituted-key"
+            db.exec_driver_sql(
+                "UPDATE memory_record_child_authorities SET commitment_json=? WHERE memory_id=?",
+                (json.dumps(commitment), str(memory_id)),
+            )
+    with _statements(child_runtime) as statements, pytest.raises((PermissionError, ValueError)):
+        await _query_with_body_select_observer(child_runtime)
+    assert not any("content_json" in value for value in statements)
+
+
+@pytest.mark.asyncio
+async def test_original_consent_expiry_equality_denies_body(child_runtime):
+    memory_id = await _approve(child_runtime)
+    authorization = await _authorization(child_runtime, memory_id)
+    assert authorization.may_read_body
+    child_runtime.clock.current += timedelta(days=365)
+    with _statements(child_runtime) as statements:
+        async with child_runtime.factory() as uow:
+            record = await child_runtime.runtime.memory_queries.read_authorized_body_in_uow(
+                uow,
+                authorization,
+                now=child_runtime.clock.now(),
+            )
+            await uow.rollback()
+    assert record is None
+    assert not any("content_json" in value for value in statements)
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("missing", ("consent", "commitments"))
+async def test_reader_requires_real_verifiers_for_signed_child_record(child_runtime, missing):
+    from tuntun_core.adapters.sqlcipher.local_memory import LocalMemoryQueryService
+    from tuntun_core.services.memory.child_authority import MemoryChildAuthorityCommitments
+
+    memory_id = await _approve(child_runtime)
+    queries = LocalMemoryQueryService(
+        child_runtime.factory,
+        child_runtime.clock,
+        child_memory_consents=None if missing == "consent" else child_runtime.consents,
+        child_authority_commitments=None
+        if missing == "commitments"
+        else MemoryChildAuthorityCommitments(child_runtime.runtime.action_parameter_commitments),
+    )
+    with (
+        _statements(child_runtime) as statements,
+        pytest.raises(PermissionError, match="verifier unavailable"),
+    ):
+        await queries.project_exact(
+            household_id=child_runtime.household_id,
+            subject_id=child_runtime.child_id,
+            memory_id=memory_id,
+            expected_version=1,
+            context=MemoryReadContext(
+                household_id=child_runtime.household_id,
+                actor_subject_id=child_runtime.guardian_id,
+            ),
+        )
+    assert not any("content_json" in value for value in statements)
+
+
+@pytest.mark.asyncio
+async def test_real_replacement_uses_current_version_authority_and_preserves_history(child_runtime):
+    memory_id = await _approve(child_runtime)
+    prior = await _authorization(child_runtime, memory_id)
+    output, output_context = await _actual_provider_output(child_runtime)
+    draft, context = await _actual_mapped_draft(child_runtime, output, output_context)
+    draft = _alter_draft(draft, operation="replace", target_memory_id=memory_id, expected_version=1)
+    staged, grant, result_id, _ = await _prepare(child_runtime, proposal=draft, context=context)
+    await child_runtime.runtime.action_mutations.execute(staged.proposal_id, grant)
+    assert result_id == memory_id
+    with _statements(child_runtime) as statements:
+        async with child_runtime.factory() as uow:
+            assert (
+                await child_runtime.runtime.memory_queries.read_authorized_body_in_uow(
+                    uow,
+                    prior,
+                    now=child_runtime.clock.now(),
+                )
+                is None
+            )
+            await uow.rollback()
+    assert not any("content_json" in value for value in statements)
+    current, _ = await _query_with_body_select_observer(child_runtime)
+    assert len(current) == 1 and current[0].version == 2
+    with child_runtime.engine.connect() as db:
+        assert db.exec_driver_sql(
+            "SELECT memory_version FROM memory_record_child_authorities "
+            "WHERE memory_id=? ORDER BY memory_version",
+            (str(memory_id),),
+        ).fetchall() == [(1,), (2,)]
+
+
 async def _query_with_body_select_observer(
     harness: _Harness,
 ) -> tuple[tuple[object, ...], tuple[str, ...]]:
     body_selects: list[str] = []
 
     def observe(
         _connection: object,
         _cursor: object,
         statement: str,
         _parameters: object,

## tests/integration/memory/test_sql_memory.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/tests/integration/memory/test_sql_memory.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/memory/test_sql_memory.py
index 44d7098..f23df0e 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/tests/integration/memory/test_sql_memory.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/memory/test_sql_memory.py
@@ -878,43 +878,26 @@ def test_memory_local_rejects_malformed_approved_decision_shapes() -> None:
             utc_storage(NOW),
         )
     with pytest.raises(PermissionError, match="memory decision authorization denied"):
         memory_local._delete_memory_from_approved_proposal(
             cast(Any, object()),
             _draft(operation="delete").model_copy(update={"target_memory_id": None}),
             utc_storage(NOW),
         )
 
 
-@pytest.mark.asyncio
-async def test_memory_local_requires_child_consent_verifier_for_child_reads() -> None:
-    with pytest.raises(PermissionError, match="child durable memory consent required"):
-        await memory_local._require_child_memory_consent(
-            None,
-            uow=cast(Any, object()),
-            child_subject_id=CHILD_SUBJECT_ID,
-            now=NOW,
-        )
-
-
 @pytest.mark.asyncio
 async def test_memory_local_rows_return_none_for_missing_persistence(
     memory_database: _MemoryDatabase,
 ) -> None:
     async with _uow_factory(memory_database)() as uow:
         assert await uow.run_sync(lambda tx: memory_local._proposal_row(tx, uuid4())) is None
-        assert (
-            await uow.run_sync(
-                lambda tx: memory_local._subject_profile_row(tx, HOUSEHOLD_ID, uuid4())
-            )
-            is None
-        )
         await uow.rollback()
 
 
 @pytest.mark.asyncio
 @pytest.mark.parametrize("edited", [False, True], ids=["approve", "edit-approve"])
 @pytest.mark.parametrize(
     "deadline",
     [NOW + timedelta(days=90), NOW - timedelta(seconds=1), None],
     ids=["future-deadline", "past-deadline", "null-deadline"],
 )
@@ -1458,63 +1441,64 @@ async def test_memory_query_service_rejects_bad_contexts_and_inactive_profiles(
         _approved_memory(subject_id=OTHER_SUBJECT_ID, audience=MemoryAudience.SUBJECT_PRIVATE)
     )
 
     with pytest.raises(TypeError, match="memory query service requires exact contract values"):
         await service.query(cast(Any, object()), context)
     with pytest.raises(PermissionError, match="memory query authorization denied"):
         await service.query(
             _query().model_copy(update={"household_id": uuid4()}),
             context,
         )
-    with pytest.raises(PermissionError, match="memory query authorization denied"):
+    assert (
         await service.query(
-            _query(),
-            MemoryReadContext(household_id=HOUSEHOLD_ID, actor_subject_id=uuid4()),
+            _query(), MemoryReadContext(household_id=HOUSEHOLD_ID, actor_subject_id=uuid4())
         )
-    with pytest.raises(
-        TypeError, match="memory record authorization requires exact contract values"
-    ):
-        await service.authorize_record_body(cast(Any, object()), context)
-    with pytest.raises(PermissionError, match="memory query authorization denied"):
-        await service.authorize_record_body(
-            record.model_copy(update={"household_id": uuid4()}),
-            context,
-        )
-    with pytest.raises(PermissionError, match="memory query authorization denied"):
-        await service.authorize_record_body(
-            record,
-            MemoryReadContext(household_id=HOUSEHOLD_ID, actor_subject_id=uuid4()),
-        )
-    assert await service.authorize_record_body(record, context) is True
-    assert await service.authorize_record_body(other_private_record, context) is False
-
+        == ()
+    )
+    async with _uow_factory(memory_database)() as uow:
+        metadata = await service.load_metadata_in_uow(uow, record.memory_id)
+        other_metadata = await service.load_metadata_in_uow(uow, other_private_record.memory_id)
+        assert metadata is not None and other_metadata is not None
+        with pytest.raises(TypeError, match="memory metadata authorization requires exact"):
+            await service.authorize_metadata_in_uow(
+                uow, cast(Any, object()), context, purpose="recall", now=NOW
+            )
+        assert (
+            await service.authorize_metadata_in_uow(
+                uow, metadata, context, purpose="recall", now=NOW
+            )
+        ).may_read_body
+        assert not (
+            await service.authorize_metadata_in_uow(
+                uow, other_metadata, context, purpose="recall", now=NOW
+            )
+        ).may_read_body
+        await uow.rollback()
     with memory_database.engine.begin() as connection:
         connection.exec_driver_sql("UPDATE subjects SET active=0 WHERE id=?", (str(SUBJECT_ID),))
-
-    with pytest.raises(PermissionError, match="memory query authorization denied"):
-        await service.query(_query(), context)
+    assert await service.query(_query(), context) == ()
 
 
 @pytest.mark.asyncio
 async def test_memory_query_service_returns_empty_without_current_child_audience(
     memory_database: _MemoryDatabase,
 ) -> None:
     _insert_subject(memory_database, OWNER_SUBJECT_ID, profile_class="owner")
     _insert_subject(
         memory_database,
         CHILD_SUBJECT_ID,
         profile_class="k2",
         guardian_id=OWNER_SUBJECT_ID,
         guardian_generation=1,
     )
     _insert_child_durable_memory_consent(memory_database, guardian_id=OWNER_SUBJECT_ID)
-    household_record = _insert_child_memory_record_fixture_sql(
+    _insert_child_memory_record_fixture_sql(
         memory_database,
         _approved_memory(
             MemoryKind.PROCEDURAL,
             subject_id=CHILD_SUBJECT_ID,
             audience=MemoryAudience.HOUSEHOLD_ALL,
         ),
     )
     child_consents = _ChildMemoryConsentVerifier(memory_database)
     service = memory_local.LocalMemoryQueryService(
         _uow_factory(memory_database),
@@ -1522,25 +1506,28 @@ async def test_memory_query_service_returns_empty_without_current_child_audience
         child_memory_consents=child_consents,
     )
 
     assert (
         await service.query(
             _query(subject_id=CHILD_SUBJECT_ID),
             MemoryReadContext(household_id=HOUSEHOLD_ID, actor_subject_id=OTHER_SUBJECT_ID),
         )
         == ()
     )
-    assert await service.query(
-        _query(subject_id=CHILD_SUBJECT_ID),
-        MemoryReadContext(household_id=HOUSEHOLD_ID, actor_subject_id=CHILD_SUBJECT_ID),
-    ) == (household_record,)
-    assert child_consents.calls == 2
+    assert (
+        await service.query(
+            _query(subject_id=CHILD_SUBJECT_ID),
+            MemoryReadContext(household_id=HOUSEHOLD_ID, actor_subject_id=CHILD_SUBJECT_ID),
+        )
+        == ()
+    )
+    assert child_consents.calls == 0
 
 
 @pytest.mark.asyncio
 async def test_memory_query_service_rechecks_child_audience_after_consent_verification(
     memory_database: _MemoryDatabase,
 ) -> None:
     _insert_subject(
         memory_database,
         CHILD_SUBJECT_ID,
         profile_class="k2",
@@ -1586,41 +1573,38 @@ async def test_memory_record_body_authorization_rechecks_authority_and_liveness(
         memory_database,
         _approved_memory(
             MemoryKind.PROCEDURAL,
             subject_id=CHILD_SUBJECT_ID,
             audience=MemoryAudience.GUARDIAN_CHILD,
         ),
     )
     _insert_child_durable_memory_consent(memory_database)
     context = MemoryReadContext(household_id=HOUSEHOLD_ID, actor_subject_id=OTHER_SUBJECT_ID)
 
-    assert (
-        await memory_local.LocalMemoryQueryService(
-            _uow_factory(memory_database),
-            _Clock(),
-            child_memory_consents=_ReassigningGuardianInUowChildMemoryConsentVerifier(
-                memory_database,
-            ),
-        ).authorize_record_body(child_record, context)
-        is False
-    )
-    assert (
-        await memory_local.LocalMemoryQueryService(
-            _uow_factory(memory_database),
-            _Clock(),
-            child_memory_consents=_SoftDeletingAfterVerificationChildMemoryConsentVerifier(
-                memory_database,
-                child_record.memory_id,
-            ),
-        ).authorize_record_body(child_record, context)
-        is False
+    service = memory_local.LocalMemoryQueryService(
+        _uow_factory(memory_database),
+        _Clock(),
+        child_memory_consents=_ChildMemoryConsentVerifier(memory_database),
     )
+    async with _uow_factory(memory_database)() as uow:
+        metadata = await service.load_metadata_in_uow(uow, child_record.memory_id)
+        assert metadata is not None
+        authorization = await service.authorize_metadata_in_uow(
+            uow,
+            metadata,
+            context,
+            purpose="recall",
+            now=NOW,
+        )
+        assert not authorization.may_read_body
+        assert await service.read_authorized_body_in_uow(uow, authorization, now=NOW) is None
+        await uow.rollback()
 
 
 @pytest.mark.asyncio
 async def test_memory_repository_persists_all_seven_kinds_and_filters_expiry(
     memory_database: _MemoryDatabase,
 ) -> None:
     clock = _Clock()
     repository = _repository(memory_database, clock)
     expired_id = uuid4()
     episodic_id = uuid4()
@@ -2312,21 +2296,21 @@ async def test_memory_query_service_enforces_audience_and_child_consent(
         guardian_id=OTHER_SUBJECT_ID,
         guardian_generation=1,
     )
     repository = _repository(memory_database)
     private = await repository.create(
         _approved_memory(MemoryKind.SEMANTIC, audience=MemoryAudience.SUBJECT_PRIVATE)
     )
     adult_shared = await repository.create(
         _approved_memory(MemoryKind.POLICY, audience=MemoryAudience.HOUSEHOLD_ADULTS)
     )
-    child_guardian = _insert_child_memory_record_fixture_sql(
+    _insert_child_memory_record_fixture_sql(
         memory_database,
         _approved_memory(
             MemoryKind.PROCEDURAL,
             subject_id=CHILD_SUBJECT_ID,
             audience=MemoryAudience.GUARDIAN_CHILD,
         ),
     )
     child_consents = _ChildMemoryConsentVerifier(memory_database)
     service = memory_local.LocalMemoryQueryService(
         _uow_factory(memory_database),
@@ -2341,42 +2325,51 @@ async def test_memory_query_service_enforces_audience_and_child_consent(
     )
     other_adult_records = await service.query(
         _query(subject_id=SUBJECT_ID),
         read_context(household_id=HOUSEHOLD_ID, actor_subject_id=OTHER_SUBJECT_ID),
     )
     owner_records = await service.query(
         _query(subject_id=SUBJECT_ID),
         read_context(household_id=HOUSEHOLD_ID, actor_subject_id=OWNER_SUBJECT_ID),
     )
 
-    assert {record.memory_id for record in self_records} == {
-        private.memory_id,
-        adult_shared.memory_id,
-    }
-    assert [record.memory_id for record in other_adult_records] == [adult_shared.memory_id]
+    # Policy bodies require actual current owner authority, regardless of audience.
+    assert {record.memory_id for record in self_records} == {private.memory_id}
+    assert other_adult_records == owner_records == ()
+    with memory_database.engine.begin() as connection:
+        connection.exec_driver_sql(
+            "INSERT INTO current_owner_authority "
+            "(household_id,subject_id,owner_generation,changed_at) "
+            "VALUES (?,?,1,?)",
+            (str(HOUSEHOLD_ID), str(OWNER_SUBJECT_ID), utc_storage(NOW)),
+        )
+    owner_records = await service.query(
+        _query(subject_id=SUBJECT_ID),
+        read_context(household_id=HOUSEHOLD_ID, actor_subject_id=OWNER_SUBJECT_ID),
+    )
     assert [record.memory_id for record in owner_records] == [adult_shared.memory_id]
-    assert child_consents.calls == 0
-    with pytest.raises(PermissionError, match="child durable memory consent required"):
+    assert (
         await service.query(
             _query(subject_id=CHILD_SUBJECT_ID),
             read_context(household_id=HOUSEHOLD_ID, actor_subject_id=OTHER_SUBJECT_ID),
         )
-
+        == ()
+    )
     _insert_child_durable_memory_consent(memory_database)
-
-    guardian_records = await service.query(
-        _query(subject_id=CHILD_SUBJECT_ID),
-        read_context(household_id=HOUSEHOLD_ID, actor_subject_id=OTHER_SUBJECT_ID),
+    assert (
+        await service.query(
+            _query(subject_id=CHILD_SUBJECT_ID),
+            read_context(household_id=HOUSEHOLD_ID, actor_subject_id=OTHER_SUBJECT_ID),
+        )
+        == ()
     )
-
-    assert [record.memory_id for record in guardian_records] == [child_guardian.memory_id]
-    assert child_consents.calls == 2
+    assert child_consents.calls == 0
 
 
 @pytest.mark.asyncio
 async def test_memory_query_service_denies_consent_revoked_between_check_and_body_read(
     memory_database: _MemoryDatabase,
 ) -> None:
     _insert_subject(
         memory_database,
         CHILD_SUBJECT_ID,
         profile_class="k2",
@@ -2392,28 +2385,27 @@ async def test_memory_query_service_denies_consent_revoked_between_check_and_bod
         ),
     )
     _insert_child_durable_memory_consent(memory_database)
     child_consents = _RevokingAfterVerificationChildMemoryConsentVerifier(memory_database)
     service = memory_local.LocalMemoryQueryService(
         _uow_factory(memory_database),
         _Clock(),
         child_memory_consents=child_consents,
     )
 
-    with pytest.raises(PermissionError, match="child durable memory consent required"):
+    assert (
         await service.query(
             _query(subject_id=CHILD_SUBJECT_ID),
-            MemoryReadContext(
-                household_id=HOUSEHOLD_ID,
-                actor_subject_id=OTHER_SUBJECT_ID,
-            ),
+            MemoryReadContext(household_id=HOUSEHOLD_ID, actor_subject_id=OTHER_SUBJECT_ID),
         )
+        == ()
+    )
 
 
 @pytest.mark.asyncio
 async def test_memory_query_service_uses_canonical_sensitivity_rank(
     memory_database: _MemoryDatabase,
 ) -> None:
     repository = _repository(memory_database)
     stored: dict[Sensitivity, MemoryRecord] = {}
     for sensitivity in Sensitivity:
         stored[sensitivity] = await repository.create(
@@ -2473,20 +2465,86 @@ async def test_memory_query_service_filters_disallowed_sensitivity_before_body_r
         _query().model_copy(update={"maximum_sensitivity": maximum}),
         MemoryReadContext(
             household_id=HOUSEHOLD_ID,
             actor_subject_id=SUBJECT_ID,
         ),
     )
 
     assert [record.memory_id for record in records] == [public_record.memory_id]
 
 
+@pytest.mark.asyncio
+async def test_query_filter_snapshot_cannot_rebind_after_candidate_selection(
+    memory_database,
+    monkeypatch,
+):
+    from sqlalchemy import event
+
+    repository = _repository(memory_database)
+    record = await repository.create(
+        _approved_memory().model_copy(update={"sensitivity": Sensitivity.PUBLIC})
+    )
+    service = memory_local.LocalMemoryQueryService(_uow_factory(memory_database), _Clock())
+    original = memory_local.LocalMemoryQueryService._project_candidates
+
+    async def change_before_projection(self, candidates, context, purpose, limit):
+        with memory_database.engine.begin() as db:
+            db.exec_driver_sql(
+                "UPDATE memory_records SET sensitivity='restricted' WHERE memory_id=?",
+                (str(record.memory_id),),
+            )
+        return await original(self, candidates, context, purpose, limit)
+
+    monkeypatch.setattr(
+        memory_local.LocalMemoryQueryService, "_project_candidates", change_before_projection
+    )
+    statements = []
+
+    def observe(_connection, _cursor, statement, _parameters, _context, _executemany):
+        if statement.lower().startswith("select") and "content_json" in statement:
+            statements.append(statement)
+
+    event.listen(memory_database.engine, "before_cursor_execute", observe)
+    try:
+        records = await service.query(
+            _query().model_copy(update={"maximum_sensitivity": Sensitivity.PUBLIC}),
+            MemoryReadContext(household_id=HOUSEHOLD_ID, actor_subject_id=SUBJECT_ID),
+        )
+    finally:
+        event.remove(memory_database.engine, "before_cursor_execute", observe)
+    assert (records, statements) == ((), [])
+
+
+@pytest.mark.asyncio
+async def test_recall_preserves_six_limit_exact_order_and_expiry(memory_database):
+    repository = _repository(memory_database)
+    records = [await repository.create(_approved_memory()) for _ in range(9)]
+    with memory_database.engine.begin() as db:
+        db.exec_driver_sql(
+            "UPDATE memory_records SET valid_until=? WHERE memory_id=?",
+            (utc_storage(NOW), str(records[0].memory_id)),
+        )
+        expected = tuple(
+            UUID(row[0])
+            for row in db.exec_driver_sql(
+                "SELECT memory_id FROM memory_records WHERE valid_until IS NULL ORDER BY "
+                "updated_at DESC,memory_id DESC LIMIT 6"
+            ).fetchall()
+        )
+    service = memory_local.LocalMemoryQueryService(_uow_factory(memory_database), _Clock())
+    actual = await service.query(
+        _query(), MemoryReadContext(household_id=HOUSEHOLD_ID, actor_subject_id=SUBJECT_ID)
+    )
+    assert tuple(record.memory_id for record in actual) == expected
+    assert len(actual) == 6
+
+
 @pytest.mark.asyncio
 async def test_memory_query_service_denies_tampered_child_consent_before_body_read(
     memory_database: _MemoryDatabase,
 ) -> None:
     _insert_subject(
         memory_database,
         CHILD_SUBJECT_ID,
         profile_class="k2",
         guardian_id=OTHER_SUBJECT_ID,
         guardian_generation=1,
@@ -2508,30 +2566,29 @@ async def test_memory_query_service_denies_tampered_child_consent_before_body_re
                 str(stored.memory_id),
             ),
         )
     child_consents = _ChildMemoryConsentVerifier(memory_database)
     service = memory_local.LocalMemoryQueryService(
         _uow_factory(memory_database),
         _Clock(),
         child_memory_consents=child_consents,
     )
 
-    with pytest.raises(PermissionError, match="child durable memory consent required"):
+    assert (
         await service.query(
             _query(subject_id=CHILD_SUBJECT_ID),
-            MemoryReadContext(
-                household_id=HOUSEHOLD_ID,
-                actor_subject_id=OTHER_SUBJECT_ID,
-            ),
+            MemoryReadContext(household_id=HOUSEHOLD_ID, actor_subject_id=OTHER_SUBJECT_ID),
         )
+        == ()
+    )
 
-    assert child_consents.calls == 1
+    assert child_consents.calls == 0
 
 
 @pytest.mark.asyncio
 async def test_memory_failed_decision_rolls_back_without_record_side_effect(
     memory_database: _MemoryDatabase,
 ) -> None:
     repository = _repository(memory_database)
     service = LocalMemoryProposalService(_uow_factory(memory_database), repository, _Clock())
     proposal = await service.stage(_draft(), _context())
 

## tests/integration/data_lifecycle/test_export_delete.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/tests/integration/data_lifecycle/test_export_delete.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/data_lifecycle/test_export_delete.py
index 2265031..c04a044 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/tests/integration/data_lifecycle/test_export_delete.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/data_lifecycle/test_export_delete.py
@@ -49,22 +49,21 @@ from tuntun_contracts.search import SearchRouteAuthorization
 from tuntun_core.adapters.keychain.provider import SECRET_IDS, InMemorySecretProvider
 from tuntun_core.adapters.sqlcipher.async_unit_of_work import (
     AsyncUnitOfWork,
     AsyncUnitOfWorkFactory,
 )
 from tuntun_core.adapters.sqlcipher.connection import open_sqlcipher
 from tuntun_core.adapters.sqlcipher.data_lifecycle import (
     SqlCipherBackupContentIndexer,
     SqlDatabaseMaintenance,
     SqlManagedBackupCatalog,
-    SqlMemoryBodyDecryptor,
-    SqlMemoryExportProjectionPolicy,
+    SqlMemoryExportProjector,
     SqlOneTimeActionResultStore,
     SqlProfileDataDestroyer,
     SqlProfileDeletionJobRepository,
     SqlProfileExportSource,
     SqlProfileSessionRevocations,
     _post_deletion_backup_id,
     _profile_deletion_tombstone_id,
 )
 from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
 from tuntun_core.adapters.sqlcipher.identity_repositories import _consent_from_row
@@ -117,21 +116,21 @@ from tuntun_core.services.data_lifecycle.deletion import (
     ProfileDeletionJob,
     ProfileDeletionOutcome,
     ProfileDeletionService,
     post_deletion_backup_id,
 )
 from tuntun_core.services.data_lifecycle.export import (
     ACTION_RESULT_MAX_PAYLOAD_BYTES,
     ActionResult,
     LifecycleActionCommandMapper,
     LifecycleExternalActionProvider,
-    MemoryExportAuthorization,
+    MemoryExportCommand,
     MemoryExportService,
     OneTimeActionResultStore,
     ProfileExportArchiveWriterPort,
     ProfileExportArtifact,
     ProfileExportService,
     ProfileExportTtbkVerifier,
     ProfileExportTtbkWriter,
     memory_export_parameters,
     profile_delete_parameters,
     profile_export_parameters,
@@ -352,75 +351,43 @@ class _ReceiptFactory:
             reason_code=f"{provider_name}_executed",
             occurred_at=NOW,
         )
 
 
 class _MemoryRepository:
     def __init__(self, record: MemoryRecord) -> None:
         self.record = record
         self.read_count = 0
 
-    async def get_exact_scoped(
+    async def project_exact(
         self,
-        *,
-        household_id: UUID,
-        subject_id: UUID,
-        memory_id: UUID,
-        expected_version: int,
+        command: MemoryExportCommand,
+        auth: AuthContext,
     ) -> MemoryRecord:
+        household_id, subject_id = command.household_id, command.subject_id
+        memory_id, expected_version = command.memory_id, command.expected_version
         self.read_count += 1
         if (
             household_id,
             subject_id,
             memory_id,
             expected_version,
         ) != (
             self.record.household_id,
             self.record.subject_id,
             self.record.memory_id,
             self.record.version,
         ):
             raise PermissionError("memory_export_scope_mismatch")
         return self.record
 
 
-class _ProjectionPolicy:
-    def __init__(self, *, may_decrypt_body: bool = True) -> None:
-        self.calls = 0
-        self.may_decrypt_body = may_decrypt_body
-
-    async def authorize_encrypted_metadata(
-        self,
-        encrypted: MemoryRecord,
-        auth: AuthContext,
-    ) -> MemoryExportAuthorization:
-        assert encrypted.memory_id == auth.binding.resource_id
-        self.calls += 1
-        return MemoryExportAuthorization(may_decrypt_body=self.may_decrypt_body)
-
-
-class _MemoryDecryptor:
-    def __init__(self) -> None:
-        self.calls: list[tuple[UUID, int]] = []
-
-    async def decrypt_exact(
-        self,
-        encrypted: MemoryRecord,
-        memory_id: UUID,
-        expected_version: int,
-    ) -> PreferenceContent:
-        self.calls.append((memory_id, expected_version))
-        content = encrypted.content
-        assert type(content) is PreferenceContent
-        return content
-
-
 class _ProfileBundleSource:
     def __init__(self) -> None:
         self.calls: list[tuple[UUID, int]] = []
 
     async def export_profile(
         self,
         profile_id: UUID,
         expected_version: int,
         auth: AuthContext,
     ) -> Mapping[str, object]:
@@ -1200,29 +1167,27 @@ def _insert_child_lifecycle_memory_fixture_sql(
 
 def _sql_memory_export_service(
     database: _LifecycleDatabase,
     *,
     clock: _Clock | _MutableClock,
     child_memory_consents: _SqlChildMemoryConsentVerifier | None = None,
 ) -> tuple[AsyncUnitOfWorkFactory, MemoryExportService, OneTimeActionResultStore]:
     factory = AsyncUnitOfWorkFactory(database.engine)
     action_results = OneTimeActionResultStore(clock=clock, token_factory=lambda: uuid4().hex)
     service = MemoryExportService(
-        memories=SqlMemoryRepository(factory, clock),
-        projection_policy=SqlMemoryExportProjectionPolicy(
+        projector=SqlMemoryExportProjector(
             LocalMemoryQueryService(
                 factory,
                 clock,
                 child_memory_consents=child_memory_consents,
             )
         ),
-        decryptor=SqlMemoryBodyDecryptor(),
         binding_verifier=ActionBindingVerifier(),
         parameter_verifier=ActionParameterBindingVerifier(PARAMETER_ROOT, key_id=PARAMETER_KEY_ID),
         clock=clock,
     )
     return factory, service, action_results
 
 
 async def _execute_memory_export(
     service: MemoryExportService,
     record: MemoryRecord,
@@ -2120,23 +2085,21 @@ def _provider(
     memory_repository: _MemoryRepository | None = None,
     deletion_service: _DeletionService | ProfileDeletionService | None = None,
     receipts: _ReceiptFactory | None = None,
     profile_source: _ProfileBundleSource | None = None,
     profile_export_writer: ProfileExportArchiveWriterPort | None = None,
     profile_export_verifier: object | None = None,
 ) -> LifecycleExternalActionProvider:
     parameter_verifier = ActionParameterBindingVerifier(PARAMETER_ROOT, key_id=PARAMETER_KEY_ID)
     record = memory_repository or _MemoryRepository(_memory_record())
     memory_exports = MemoryExportService(
-        memories=record,
-        projection_policy=_ProjectionPolicy(),
-        decryptor=_MemoryDecryptor(),
+        projector=record,
         binding_verifier=ActionBindingVerifier(),
         parameter_verifier=parameter_verifier,
         clock=_Clock(),
     )
     profile_exports = ProfileExportService(
         profiles=profile_source or _ProfileBundleSource(),
         archive_writer=profile_export_writer or _SyntheticProfileExportWriter(),
         archive_verifier=profile_export_verifier or _profile_export_verifier(),
         binding_verifier=ActionBindingVerifier(),
         parameter_verifier=parameter_verifier,
@@ -2947,26 +2910,23 @@ async def test_profile_export_coordinator_replay_recovers_sql_result_after_resta
         "token": None,
         "token_sha256": None,
     }
 
 
 @pytest.mark.asyncio
 async def test_memory_export_is_one_exact_projected_record_and_no_store() -> None:
     record = _memory_record()
     action_results = _ActionResults()
     memory_repository = _MemoryRepository(record)
-    decryptor = _MemoryDecryptor()
     parameter_verifier = ActionParameterBindingVerifier(PARAMETER_ROOT, key_id=PARAMETER_KEY_ID)
     memory_exports = MemoryExportService(
-        memories=memory_repository,
-        projection_policy=_ProjectionPolicy(),
-        decryptor=decryptor,
+        projector=memory_repository,
         binding_verifier=ActionBindingVerifier(),
         parameter_verifier=parameter_verifier,
         clock=_Clock(),
     )
     provider = LifecycleExternalActionProvider(
         memory_exports=memory_exports,
         profile_exports=ProfileExportService(
             profiles=_ProfileBundleSource(),
             archive_writer=_SyntheticProfileExportWriter(),
             archive_verifier=_profile_export_verifier(),
@@ -3004,21 +2964,21 @@ async def test_memory_export_is_one_exact_projected_record_and_no_store() -> Non
     assert view.document["memories"] == (
         {
             "memory_id": str(record.memory_id),
             "version": record.version,
             "kind": "preference",
             "audience": "subject_private",
             "sensitivity": "personal",
             "content": record.content.model_dump(mode="json"),
         },
     )
-    assert decryptor.calls == [(record.memory_id, record.version)]
+    assert memory_repository.read_count == 1
     with pytest.raises(PermissionError, match="action_result_consumed"):
         await action_results.consume_authenticated_once(receipt, _auth(proposal.binding))
 
 
 @pytest.mark.asyncio
 @pytest.mark.parametrize("field", ["memory_id", "expected_version", "subject_id"])
 async def test_memory_export_substitution_denies_before_memory_read(field: str) -> None:
     record = _memory_record()
     proposal = _memory_export_proposal(record)
     draft_updates: dict[str, object] = {}
@@ -3190,38 +3150,38 @@ async def test_sql_memory_export_requires_guardian_and_child_durable_consent(
         clock=_Clock(),
         child_memory_consents=consent_verifier,
     )
     try:
         with pytest.raises(PermissionError, match="memory_export_not_authorized"):
             await _execute_memory_export(
                 service,
                 child_memory,
                 actor_id=unrelated_adult_id,
             )
-        with pytest.raises(PermissionError, match="child durable memory consent required"):
+        with pytest.raises(PermissionError, match="memory_export_not_authorized"):
             await _execute_memory_export(service, child_memory, actor_id=guardian_id)
 
         with lifecycle_database.engine.begin() as connection:
             _insert_child_memory_consent(
                 connection,
                 household_id=household_id,
                 child_id=child_id,
                 guardian_id=guardian_id,
                 guardian_generation=7,
             )
-        allowed = await _execute_memory_export(service, child_memory, actor_id=guardian_id)
+        # Consent alone cannot authorize a legacy row without approved record evidence.
+        with pytest.raises(PermissionError, match="memory_export_not_authorized"):
+            await _execute_memory_export(service, child_memory, actor_id=guardian_id)
     finally:
         await factory.aclose()
 
-    assert allowed.memory_id == child_memory.memory_id
-    assert allowed.profile_id == child_id
-    assert consent_verifier.calls >= 1
+    assert consent_verifier.calls == 0
 
 
 @pytest.mark.asyncio
 async def test_lifecycle_export_completion_replay_candidate_is_not_published_by_provider() -> None:
     record = _memory_record()
     store = OneTimeActionResultStore(
         clock=_MutableClock(NOW),
         token_factory=lambda: "replay-token",
     )
     proposal = _memory_export_proposal(record)
@@ -4669,32 +4629,28 @@ async def test_sql_profile_export_omits_unauthorized_memory_body_before_deserial
         subject_id=profile_id,
         audience=MemoryAudience.SUBJECT_PRIVATE,
         content=PreferenceContent(
             category="voice",
             key="detail",
             value="PRIVATE-BODY-MUST-NOT-DESERIALIZE",
             strength_micros=900_000,
         ),
     )
 
-    import tuntun_core.adapters.sqlcipher.local_memory as local_memory_module
-
-    original_row_to_record = local_memory_module._memory_row_to_record
+    import tuntun_core.adapters.sqlcipher.memory_projection as projection_module
 
-    def forbidden_private_body_deserialize(row: Mapping[str, object]) -> MemoryRecord:
-        if row.get("memory_id") == str(memory_record.memory_id):
-            raise AssertionError("unauthorized private body was deserialized")
-        return original_row_to_record(row)
+    def forbidden_private_body_deserialize(raw: object) -> object:
+        raise AssertionError("unauthorized private body was deserialized")
 
     monkeypatch.setattr(
-        local_memory_module,
-        "_memory_row_to_record",
+        projection_module,
+        "_memory_content_from_json",
         forbidden_private_body_deserialize,
     )
     proposal = _profile_proposal(
         action_name="profile.export",
         profile_id=profile_id,
         household_id=household_id,
         actor_id=actor_id,
     )
     command = LifecycleActionCommandMapper(
         ActionParameterBindingVerifier(PARAMETER_ROOT, key_id=PARAMETER_KEY_ID)
@@ -4735,21 +4691,21 @@ async def test_sql_profile_export_omits_unauthorized_memory_body_before_deserial
     )
     decrypted = json.loads(verified.path.read_text("utf-8"))
 
     assert decrypted["memories"]["records"] == []
     assert decrypted["memories"]["redacted_record_count"] == 1
     assert str(memory_record.memory_id) not in verified.path.read_text("utf-8")
     assert "PRIVATE-BODY-MUST-NOT-DESERIALIZE" not in verified.path.read_text("utf-8")
 
 
 @pytest.mark.asyncio
-async def test_sql_profile_export_redacts_authorized_schema_invalid_memory_body(
+async def test_sql_profile_export_raises_for_authorized_schema_invalid_memory_body(
     lifecycle_database: _LifecycleDatabase,
 ) -> None:
     household_id = uuid4()
     profile_id = uuid4()
     keys = _task1_test_keys()
     with lifecycle_database.engine.begin() as connection:
         _insert_lifecycle_household(connection, household_id=household_id)
         _insert_lifecycle_subject(
             connection,
             household_id=household_id,
@@ -4786,35 +4742,32 @@ async def test_sql_profile_export_redacts_authorized_schema_invalid_memory_body(
                         "strength_micros": 900_000,
                         "value": 123,
                     },
                     separators=(",", ":"),
                     sort_keys=True,
                 ),
                 str(memory_record.memory_id),
             ),
         )
 
-    document = await _export_sql_profile_source_document(
-        lifecycle_database,
-        household_id=household_id,
-        profile_id=profile_id,
-        actor_id=profile_id,
-        keys=keys,
-    )
-
-    assert document["memories"]["records"] == ()  # type: ignore[index]
-    assert document["memories"]["redacted_record_count"] == 1  # type: ignore[index]
-    assert "VALID-BODY-BEFORE-CORRUPTION" not in json.dumps(document)
+    with pytest.raises(ValueError):
+        await _export_sql_profile_source_document(
+            lifecycle_database,
+            household_id=household_id,
+            profile_id=profile_id,
+            actor_id=profile_id,
+            keys=keys,
+        )
 
 
 @pytest.mark.asyncio
-async def test_sql_profile_export_final_body_revalidation_rechecks_child_consent(
+async def test_sql_profile_export_legacy_row_stays_hidden_after_consent_change(
     lifecycle_database: _LifecycleDatabase,
     monkeypatch: pytest.MonkeyPatch,
 ) -> None:
     household_id = uuid4()
     child_id = uuid4()
     guardian_id = uuid4()
     keys = _task1_test_keys()
     with lifecycle_database.engine.begin() as connection:
         _insert_lifecycle_household(connection, household_id=household_id)
         _insert_lifecycle_subject(
@@ -4838,64 +4791,51 @@ async def test_sql_profile_export_final_body_revalidation_rechecks_child_consent
             "(household_id,subject_id,owner_generation,changed_at) VALUES (?,?,1,?)",
             (str(household_id), str(guardian_id), utc_storage(NOW)),
         )
         _insert_child_memory_consent(
             connection,
             household_id=household_id,
             child_id=child_id,
             guardian_id=guardian_id,
             guardian_generation=1,
         )
-    memory_record = _insert_child_lifecycle_memory_fixture_sql(
+    _insert_child_lifecycle_memory_fixture_sql(
         lifecycle_database,
         household_id=household_id,
         subject_id=child_id,
         audience=MemoryAudience.GUARDIAN_CHILD,
         content=PreferenceContent(
             category="routine",
             key="bedtime",
             value="CONSENT-REVOKED-AFTER-AUTHORIZATION-MUST-NOT-EXPORT",
             strength_micros=900_000,
         ),
     )
-    original_authorize = LocalMemoryQueryService.authorize_record_body
+    original_projection = LocalMemoryQueryService.profile_export_projection
     revoked_after_authorization = False
 
-    async def revoke_child_consent_after_first_authorization(
-        self: LocalMemoryQueryService,
-        record: MemoryRecord,
-        context: object,
-    ) -> bool:
+    async def revoke_after_legacy_projection(self, **kwargs):
         nonlocal revoked_after_authorization
-        may_read = await original_authorize(self, record, context)  # type: ignore[arg-type]
-        if (
-            may_read
-            and record.memory_id == memory_record.memory_id
-            and not revoked_after_authorization
-        ):
-            revoked_after_authorization = True
-            with lifecycle_database.engine.begin() as connection:
-                connection.exec_driver_sql(
-                    "UPDATE consent_receipts SET granted=0 "
-                    "WHERE household_id=? AND subject_id=? AND purpose=?",
-                    (
-                        str(household_id),
-                        str(child_id),
-                        ConsentPurpose.CHILD_DURABLE_MEMORY.value,
-                    ),
-                )
-        return may_read
+        projected = await original_projection(self, **kwargs)
+        assert projected == ()
+        revoked_after_authorization = True
+        with lifecycle_database.engine.begin() as connection:
+            connection.exec_driver_sql(
+                "UPDATE consent_receipts SET granted=0 WHERE household_id=? AND subject_id=?",
+                (str(household_id), str(child_id)),
+            )
+        return projected
 
     monkeypatch.setattr(
         LocalMemoryQueryService,
-        "authorize_record_body",
-        revoke_child_consent_after_first_authorization,
+        "profile_export_projection",
+        revoke_after_legacy_projection,
     )
     proposal = _profile_proposal(
         action_name="profile.export",
         profile_id=child_id,
         household_id=household_id,
         actor_id=guardian_id,
     )
     profile_key = keys.profile
     factory = AsyncUnitOfWorkFactory(lifecycle_database.engine)
     try:
@@ -4916,21 +4856,21 @@ async def test_sql_profile_export_final_body_revalidation_rechecks_child_consent
     finally:
         await factory.aclose()
 
     assert revoked_after_authorization is True
     assert document["memories"]["records"] == ()  # type: ignore[index]
     assert document["memories"]["redacted_record_count"] == 1  # type: ignore[index]
     assert "CONSENT-REVOKED-AFTER-AUTHORIZATION-MUST-NOT-EXPORT" not in json.dumps(document)
 
 
 @pytest.mark.asyncio
-async def test_profile_export_memory_body_authorization_uses_detached_child_consent(
+async def test_profile_export_legacy_metadata_denial_needs_no_detached_consent(
     lifecycle_database: _LifecycleDatabase,
 ) -> None:
     household_id = uuid4()
     child_id = uuid4()
     guardian_id = uuid4()
     with lifecycle_database.engine.begin() as connection:
         _insert_lifecycle_household(connection, household_id=household_id)
         _insert_lifecycle_subject(
             connection,
             household_id=household_id,
@@ -4972,30 +4912,38 @@ async def test_profile_export_memory_body_authorization_uses_detached_child_cons
         service = LocalMemoryQueryService(
             factory,
             _Clock(),
             child_memory_consents=verifier,
         )
         records = await service.query_for_profile_export(
             household_id=household_id,
             subject_id=child_id,
             actor_subject_id=guardian_id,
         )
-        may_read = await service.authorize_record_body(
-            memory_record,
-            MemoryReadContext(household_id=household_id, actor_subject_id=guardian_id),
-        )
+        async with factory() as uow:
+            metadata = await service.load_metadata_in_uow(uow, memory_record.memory_id)
+            assert metadata is not None
+            authorization = await service.authorize_metadata_in_uow(
+                uow,
+                metadata,
+                MemoryReadContext(household_id=household_id, actor_subject_id=guardian_id),
+                purpose="profile_export",
+                now=NOW,
+            )
+            may_read = authorization.may_read_body
+            await uow.rollback()
     finally:
         await factory.aclose()
 
-    assert records == (memory_record,)
-    assert may_read is True
-    assert verifier.detached_calls >= 3
+    assert records == ()
+    assert may_read is False
+    assert verifier.detached_calls == 0
     assert verifier.in_uow_calls == 0
 
 
 @pytest.mark.asyncio
 async def test_sql_profile_export_omits_memory_replaced_after_profile_snapshot(
     lifecycle_database: _LifecycleDatabase,
     monkeypatch: pytest.MonkeyPatch,
 ) -> None:
     household_id = uuid4()
     profile_id = uuid4()
@@ -5020,20 +4968,21 @@ async def test_sql_profile_export_omits_memory_replaced_after_profile_snapshot(
         subject_id=profile_id,
         audience=MemoryAudience.SUBJECT_PRIVATE,
         content=PreferenceContent(
             category="voice",
             key="detail",
             value="ORIGINAL-MEMORY-BODY",
             strength_micros=900_000,
         ),
     )
     replaced = False
+    original_projection = LocalMemoryQueryService.profile_export_projection
 
     async def replace_before_query(
         self: LocalMemoryQueryService,
         *,
         household_id: UUID,
         subject_id: UUID,
         actor_subject_id: UUID,
         limit: int = 64,
     ) -> tuple[MemoryRecord, ...]:
         nonlocal replaced
@@ -5057,27 +5006,32 @@ async def test_sql_profile_export_omits_memory_replaced_after_profile_snapshot(
                     ),
                     audience=MemoryAudience.SUBJECT_PRIVATE,
                     sensitivity=Sensitivity.PERSONAL,
                     approved_proposal_id=uuid4(),
                     source_receipt_ids=(uuid4(),),
                     valid_until=None,
                 ),
             )
         finally:
             await factory.aclose()
-        del self, actor_subject_id, limit
         assert replacement.version == 2
-        return (replacement,)
+        return await original_projection(
+            self,
+            household_id=household_id,
+            subject_id=subject_id,
+            actor_subject_id=actor_subject_id,
+            limit=limit,
+        )
 
     monkeypatch.setattr(
         LocalMemoryQueryService,
-        "query_for_profile_export",
+        "profile_export_projection",
         replace_before_query,
     )
 
     document = await _export_sql_profile_source_document(
         lifecycle_database,
         household_id=household_id,
         profile_id=profile_id,
         actor_id=profile_id,
         keys=keys,
     )
@@ -5124,45 +5078,54 @@ async def test_sql_profile_export_rechecks_audience_after_body_selection(
         subject_id=profile_id,
         audience=MemoryAudience.HOUSEHOLD_ADULTS,
         content=PreferenceContent(
             category="voice",
             key="detail",
             value="AUDIENCE-DRIFT-BODY-MUST-NOT-EXPORT",
             strength_micros=900_000,
         ),
     )
 
+    original_projection = LocalMemoryQueryService.profile_export_projection
+
     async def drift_after_query(
         self: LocalMemoryQueryService,
         *,
         household_id: UUID,
         subject_id: UUID,
         actor_subject_id: UUID,
         limit: int = 64,
     ) -> tuple[MemoryRecord, ...]:
-        del self, actor_subject_id, limit
+        projected = await original_projection(
+            self,
+            household_id=household_id,
+            subject_id=subject_id,
+            actor_subject_id=actor_subject_id,
+            limit=limit,
+        )
+        assert projected
         assert household_id == memory_record.household_id
         assert subject_id == memory_record.subject_id
         with lifecycle_database.engine.begin() as connection:
             connection.exec_driver_sql(
                 "UPDATE memory_records SET audience=?,updated_at=? WHERE memory_id=?",
                 (
                     MemoryAudience.SUBJECT_PRIVATE.value,
                     utc_storage(NOW + timedelta(seconds=1)),
                     str(memory_record.memory_id),
                 ),
             )
-        return (memory_record,)
+        return projected
 
     monkeypatch.setattr(
         LocalMemoryQueryService,
-        "query_for_profile_export",
+        "profile_export_projection",
         drift_after_query,
     )
 
     document = await _export_sql_profile_source_document(
         lifecycle_database,
         household_id=household_id,
         profile_id=profile_id,
         actor_id=owner_id,
         keys=keys,
     )
@@ -5196,21 +5159,21 @@ async def test_sql_profile_export_child_memory_requires_current_guardian_consent
             profile_class="k2",
             guardian_id=guardian_id,
             guardian_generation=1,
             version=3,
         )
         connection.exec_driver_sql(
             "INSERT INTO current_owner_authority "
             "(household_id,subject_id,owner_generation,changed_at) VALUES (?,?,1,?)",
             (str(household_id), str(guardian_id), utc_storage(NOW)),
         )
-    memory_record = _insert_child_lifecycle_memory_fixture_sql(
+    _insert_child_lifecycle_memory_fixture_sql(
         lifecycle_database,
         household_id=household_id,
         subject_id=child_id,
         audience=MemoryAudience.GUARDIAN_CHILD,
         content=PreferenceContent(
             category="routine",
             key="bedtime",
             value="CHILD-GUARDIAN-BODY-SENTINEL",
             strength_micros=900_000,
         ),
@@ -5254,40 +5217,22 @@ async def test_sql_profile_export_child_memory_requires_current_guardian_consent
     with lifecycle_database.engine.begin() as connection:
         _insert_child_memory_consent(
             connection,
             household_id=household_id,
             child_id=child_id,
             guardian_id=guardian_id,
             guardian_generation=1,
         )
 
     with_consent = await export_document()
-    assert with_consent["memories"]["redacted_record_count"] == 0
-    assert with_consent["memories"]["records"] == (
-        {
-            "audience": "guardian_child",
-            "body": {
-                "category": "routine",
-                "key": "bedtime",
-                "kind": "preference",
-                "strength_micros": 900000,
-                "value": "CHILD-GUARDIAN-BODY-SENTINEL",
-            },
-            "body_redaction_reason": None,
-            "body_visible": True,
-            "kind": "preference",
-            "memory_id": str(memory_record.memory_id),
-            "sensitivity": "personal",
-            "valid_until": None,
-            "version": 1,
-        },
-    )
+    assert with_consent["memories"]["redacted_record_count"] == 1
+    assert with_consent["memories"]["records"] == ()
 
 
 @pytest.mark.asyncio
 async def test_profile_export_result_requires_authorized_actor_grant_and_receipt() -> None:
     target_profile_id = uuid4()
     household_id = uuid4()
     actor_id = uuid4()
     action_results = OneTimeActionResultStore(
         clock=_MutableClock(NOW),
         token_factory=lambda: "actor-bound-token",

## tests/integration/data_lifecycle/test_memory_export_projection.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/tests/integration/data_lifecycle/test_memory_export_projection.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/data_lifecycle/test_memory_export_projection.py
index e69de29..7799e13 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/tests/integration/data_lifecycle/test_memory_export_projection.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/data_lifecycle/test_memory_export_projection.py
@@ -0,0 +1,181 @@
+from __future__ import annotations
+
+from dataclasses import replace
+from datetime import timedelta
+from uuid import uuid4
+
+import pytest
+from tuntun_core.adapters.sqlcipher.data_lifecycle import SqlMemoryExportProjector
+from tuntun_core.adapters.sqlcipher.local_memory import LocalMemoryQueryService
+from tuntun_core.services.actions.parameter_binding import (
+    ActionBindingVerifier,
+    ActionParameterBindingVerifier,
+)
+from tuntun_core.services.data_lifecycle.export import (
+    LifecycleActionCommandMapper,
+    MemoryExportService,
+)
+
+from tests.integration.data_lifecycle import test_export_delete as lifecycle
+from tests.integration.memory.test_child_memory_projection import _approve, _statements
+from tests.integration.memory.test_child_memory_proposal_authority import (
+    _replace_consent_through_real_service,
+    child_runtime,
+)
+
+__all__ = ["child_runtime"]
+
+
+async def _command(harness):
+    await _approve(harness)
+    records = await harness.runtime.memory_queries.query_for_profile_export(
+        household_id=harness.household_id,
+        subject_id=harness.child_id,
+        actor_subject_id=harness.guardian_id,
+    )
+    assert len(records) == 1
+    record = records[0]
+    proposal = lifecycle._memory_export_proposal(record, actor_id=harness.guardian_id)
+    verifier = ActionParameterBindingVerifier(
+        lifecycle.PARAMETER_ROOT, key_id=lifecycle.PARAMETER_KEY_ID
+    )
+    command = LifecycleActionCommandMapper(verifier).memory_export(proposal.draft, proposal.binding)
+    return record, command, lifecycle._auth(proposal.binding), verifier
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "change",
+    (
+        "none",
+        "new_receipt",
+        "after_body",
+        "expiry",
+        "wrong_version",
+        "wrong_subject",
+        "wrong_household",
+    ),
+)
+async def test_single_export_real_projection_rechecks_exact_child_authority(
+    child_runtime, change, monkeypatch
+):
+    record, command, auth, verifier = await _command(child_runtime)
+    projector = SqlMemoryExportProjector(child_runtime.runtime.memory_queries)
+    service = MemoryExportService(
+        projector=projector,
+        binding_verifier=ActionBindingVerifier(),
+        parameter_verifier=verifier,
+        clock=child_runtime.clock,
+    )
+    if change == "new_receipt":
+        child_runtime.clock.current += timedelta(seconds=1)
+        await _replace_consent_through_real_service(child_runtime, child_runtime.guardian_id, 1)
+    elif change == "expiry":
+        with child_runtime.engine.begin() as db:
+            from tuntun_core.services.storage_time import utc_storage
+
+            db.exec_driver_sql(
+                "UPDATE memory_records SET valid_until=? WHERE memory_id=?",
+                (utc_storage(child_runtime.clock.now()), str(record.memory_id)),
+            )
+    elif change.startswith("wrong_"):
+        command = replace(
+            command,
+            **{
+                "expected_version"
+                if change == "wrong_version"
+                else "subject_id"
+                if change == "wrong_subject"
+                else "household_id": 2 if change == "wrong_version" else uuid4()
+            },
+        )
+    elif change == "after_body":
+        from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
+
+        original = LocalMemoryQueryService.read_authorized_body_in_uow
+        original_rollback = AsyncUnitOfWork.rollback
+        pending = set()
+
+        async def change_after_body(self, uow, authorization, *, now):
+            result = await original(self, uow, authorization, now=now)
+            assert result is not None
+            pending.add(id(uow))
+            return result
+
+        async def after_body_transaction(self):
+            await original_rollback(self)
+            if id(self) in pending:
+                pending.remove(id(self))
+                with child_runtime.engine.begin() as db:
+                    db.exec_driver_sql(
+                        "UPDATE subjects SET authority_generation=2 WHERE id=?",
+                        (str(child_runtime.child_id),),
+                    )
+
+        monkeypatch.setattr(
+            LocalMemoryQueryService, "read_authorized_body_in_uow", change_after_body
+        )
+        monkeypatch.setattr(AsyncUnitOfWork, "rollback", after_body_transaction)
+    with _statements(child_runtime) as statements:
+        if change == "none":
+            result = await service.create_one(command, auth)
+            assert result.filename == "memory-export.json"
+            assert result.cache_control == "no-store"
+            assert result.memory_id == record.memory_id
+            assert result.memory_version == record.version
+            assert result.profile_id == child_runtime.child_id
+            assert result.grant_id == auth.grant_id
+            assert result.document["memories"][0]["content"] == record.content.model_dump(
+                mode="json"
+            )
+        else:
+            with pytest.raises(PermissionError):
+                await service.create_one(command, auth)
+    assert sum("content_json" in value for value in statements) == int(
+        change in {"none", "after_body"}
+    )
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "substitution", ("object", "household", "subject", "id", "version", "expired", "constructed")
+)
+async def test_export_service_rejects_malformed_projector_result(substitution):
+    record = lifecycle._memory_record()
+    proposal = lifecycle._memory_export_proposal(record)
+    verifier = ActionParameterBindingVerifier(
+        lifecycle.PARAMETER_ROOT, key_id=lifecycle.PARAMETER_KEY_ID
+    )
+    command = LifecycleActionCommandMapper(verifier).memory_export(proposal.draft, proposal.binding)
+
+    class Projector:
+        async def project_exact(self, command, auth):
+            if substitution == "object":
+                return object()
+            field = {
+                "household": "household_id",
+                "subject": "subject_id",
+                "id": "memory_id",
+                "version": "version",
+                "expired": "valid_until",
+                "constructed": "version",
+            }[substitution]
+            value = (
+                record.version + 1
+                if substitution == "version"
+                else lifecycle.NOW
+                if substitution == "expired"
+                else True
+                if substitution == "constructed"
+                else uuid4()
+            )
+            return record.model_copy(update={field: value})
+
+    service = MemoryExportService(
+        projector=Projector(),
+        binding_verifier=ActionBindingVerifier(),
+        parameter_verifier=verifier,
+        clock=lifecycle._Clock(),
+    )
+    with pytest.raises((PermissionError, ValueError)):
+        await service.create_one(command, lifecycle._auth(proposal.binding))

## tests/integration/data_lifecycle/test_profile_export_authority_gate.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/tests/integration/data_lifecycle/test_profile_export_authority_gate.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/data_lifecycle/test_profile_export_authority_gate.py
index 35e8a4f..39357d7 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/tests/integration/data_lifecycle/test_profile_export_authority_gate.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/data_lifecycle/test_profile_export_authority_gate.py
@@ -1,251 +1,126 @@
 from __future__ import annotations
 
-from collections.abc import Callable, Mapping
-from datetime import datetime, timedelta
-from uuid import UUID, uuid4
+from datetime import timedelta
 
 import pytest
-from tuntun_contracts.memory import MemoryAudience, MemoryReadContext, MemoryRecord
-from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
 from tuntun_core.adapters.sqlcipher.data_lifecycle import SqlProfileExportSource
-from tuntun_core.adapters.sqlcipher.identity_repositories import _consent_from_row
 from tuntun_core.adapters.sqlcipher.local_memory import LocalMemoryQueryService
 from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
-from tuntun_core.domain.profile import ConsentPurpose, ConsentReceipt
-from tuntun_core.services.storage_time import utc_storage
 
+from tests.identity_support import task1_test_identity_keys
 from tests.integration.data_lifecycle import test_export_delete as lifecycle
-
-lifecycle_database = lifecycle.lifecycle_database
-
-
-class _ReceiptVerifier(lifecycle._DetachedChildMemoryConsentVerifier):
-    def __init__(
-        self,
-        database: lifecycle._LifecycleDatabase,
-        household_id: UUID,
-        after_verified: Callable[[int], None],
-    ) -> None:
-        super().__init__(database, household_id)
-        self._after_verified = after_verified
-
-    async def require_current(
-        self,
-        subject_id: UUID,
-        purpose: ConsentPurpose,
-        now: datetime,
-    ) -> ConsentReceipt:
-        await super().require_current(subject_id, purpose, now)
-        with self._database.engine.connect() as connection:
-            row = connection.exec_driver_sql(
-                "SELECT * FROM consent_receipts WHERE household_id=? AND subject_id=? "
-                "AND purpose=? ORDER BY created_at DESC LIMIT 1",
-                (str(self.household_id), str(subject_id), purpose.value),
-            ).one()
-        receipt = _consent_from_row(dict(row._mapping))
-        self._after_verified(self.detached_calls)
-        return receipt
-
-
-async def _child_records(
-    database: lifecycle._LifecycleDatabase,
-    count: int = 1,
-) -> tuple[UUID, UUID, UUID, tuple[MemoryRecord, ...]]:
-    household_id, guardian_id, child_id = uuid4(), uuid4(), uuid4()
-    with database.engine.begin() as connection:
-        lifecycle._insert_lifecycle_household(connection, household_id=household_id)
-        lifecycle._insert_lifecycle_subject(
-            connection,
-            household_id=household_id,
-            subject_id=guardian_id,
-            profile_class="owner",
-            version=3,
-        )
-        lifecycle._insert_lifecycle_subject(
-            connection,
-            household_id=household_id,
-            subject_id=child_id,
-            profile_class="k2",
-            guardian_id=guardian_id,
-            guardian_generation=1,
-            version=3,
-        )
-        connection.exec_driver_sql(
-            "INSERT INTO current_owner_authority "
-            "(household_id,subject_id,owner_generation,changed_at) VALUES (?,?,1,?)",
-            (str(household_id), str(guardian_id), utc_storage(lifecycle.NOW)),
-        )
-        lifecycle._insert_child_memory_consent(
-            connection,
-            household_id=household_id,
-            child_id=child_id,
-            guardian_id=guardian_id,
-            guardian_generation=1,
+from tests.integration.memory.test_child_memory_decisions import _make_current_owner
+from tests.integration.memory.test_child_memory_projection import _approve, _statements
+from tests.integration.memory.test_child_memory_proposal_authority import (
+    _replace_consent_through_real_service,
+    child_runtime,
+)
+
+__all__ = ["child_runtime"]
+
+
+def _source(harness):
+    keys = task1_test_identity_keys()
+    crypto = ProfileCrypto(keys.profile.root_key, key_id=keys.profile.key_id)
+    with harness.engine.begin() as db:
+        db.exec_driver_sql(
+            "UPDATE subjects SET encrypted_display_label=? WHERE id=?",
+            (
+                crypto.seal_display_label(harness.household_id, harness.child_id, 1, "Child"),
+                str(harness.child_id),
+            ),
         )
-    records = tuple(
-        [
-            await lifecycle._create_lifecycle_memory(
-                database,
-                household_id=household_id,
-                subject_id=child_id,
-                audience=MemoryAudience.GUARDIAN_CHILD,
-            )
-            for _ in range(count)
-        ]
+    proposal = lifecycle._profile_proposal(
+        action_name="profile.export",
+        profile_id=harness.child_id,
+        household_id=harness.household_id,
+        actor_id=harness.guardian_id,
+        expected_version=1,
     )
-    return household_id, guardian_id, child_id, records
+    return SqlProfileExportSource(
+        harness.factory,
+        crypto,
+        memory_queries=harness.runtime.memory_queries,
+        clock=harness.clock,
+    ), lifecycle._auth(proposal.binding)
 
 
 @pytest.mark.asyncio
-@pytest.mark.parametrize("operation", ["body_read", "authorization"])
-@pytest.mark.parametrize("change", ["replacement", "expiry", "receipt_fields"])
-async def test_child_memory_gate_revalidates_verified_receipt(
-    lifecycle_database: lifecycle._LifecycleDatabase,
-    operation: str,
-    change: str,
-    monkeypatch: pytest.MonkeyPatch,
-) -> None:
-    household_id, guardian_id, child_id, (record,) = await _child_records(lifecycle_database)
-    clock = lifecycle._MutableClock(lifecycle.NOW)
+@pytest.mark.parametrize(
+    "change", ("unchanged", "consent", "owner_generation", "profile_version", "earlier_record")
+)
+async def test_profile_export_final_gate_revalidates_real_writer_authority(
+    child_runtime,
+    change,
+    monkeypatch,
+):
+    _make_current_owner(child_runtime)
+    first = await _approve(child_runtime)
+    second = await _approve(child_runtime)
+    source, auth = _source(child_runtime)
+    original = LocalMemoryQueryService.profile_export_projection
     changed = False
-    body_reads: list[object] = []
 
-    def change_after_verification(calls: int) -> None:
+    async def after_projection(self, **kwargs):
         nonlocal changed
-        if calls != (2 if operation == "body_read" else 1):
-            return
+        projected = await original(self, **kwargs)
+        assert {record.memory_id for record, _ in projected} == {first, second}
         changed = True
-        if change == "expiry":
-            clock.advance(timedelta(days=31))
-            return
-        with lifecycle_database.engine.begin() as connection:
-            if change == "replacement":
-                connection.exec_driver_sql(
-                    "INSERT INTO consent_receipts SELECT ?,household_id,subject_id,actor_id,"
-                    "guardian_id,guardian_generation,purpose,granted,policy_version,"
-                    "disclosure_version,commitment_key_id,receipt_hmac,?,expires_at "
-                    "FROM consent_receipts WHERE subject_id=?",
-                    (
-                        str(uuid4()),
-                        utc_storage(lifecycle.NOW + timedelta(seconds=1)),
-                        str(child_id),
-                    ),
-                )
-            else:
-                connection.exec_driver_sql(
-                    "UPDATE consent_receipts SET disclosure_version=? WHERE subject_id=?",
-                    ("changed-disclosure", str(child_id)),
-                )
-
-    from tuntun_core.adapters.sqlcipher import local_memory
-
-    original_read = local_memory._memory_row_to_record
-
-    def read_body(row: Mapping[str, object]) -> MemoryRecord:
-        body_reads.append(row["memory_id"])
-        return original_read(row)
-
-    monkeypatch.setattr(local_memory, "_memory_row_to_record", read_body)
-    factory = AsyncUnitOfWorkFactory(lifecycle_database.engine)
-    try:
-        queries = LocalMemoryQueryService(
-            factory,
-            clock,
-            child_memory_consents=_ReceiptVerifier(
-                lifecycle_database,
-                household_id,
-                change_after_verification,
-            ),
-        )
-        if operation == "body_read":
-            assert (
-                await queries.query_for_profile_export(
-                    household_id=household_id,
-                    subject_id=child_id,
-                    actor_subject_id=guardian_id,
-                )
-                == ()
-            )
+        if change == "consent":
+            child_runtime.clock.current += timedelta(seconds=1)
+            await _replace_consent_through_real_service(child_runtime, child_runtime.guardian_id, 1)
+        elif change != "unchanged":
+            with child_runtime.engine.begin() as db:
+                if change == "owner_generation":
+                    db.exec_driver_sql(
+                        "UPDATE current_owner_authority SET owner_generation=2 WHERE "
+                        "household_id=?",
+                        (str(child_runtime.household_id),),
+                    )
+                    db.exec_driver_sql(
+                        "UPDATE subjects SET authority_generation=2 WHERE id=?",
+                        (str(child_runtime.guardian_id),),
+                    )
+                elif change == "profile_version":
+                    db.exec_driver_sql(
+                        "UPDATE subjects SET version=2 WHERE id=?", (str(child_runtime.child_id),)
+                    )
+                else:
+                    db.exec_driver_sql(
+                        "UPDATE memory_records SET version=2 WHERE memory_id=?", (str(first),)
+                    )
+        return projected
+
+    monkeypatch.setattr(LocalMemoryQueryService, "profile_export_projection", after_projection)
+    with _statements(child_runtime) as statements:
+        if change in {"owner_generation", "profile_version"}:
+            with pytest.raises(PermissionError, match="profile_export_not_authorized"):
+                await source.export_profile(child_runtime.child_id, 1, auth)
         else:
-            assert not await queries.authorize_record_body(
-                record,
-                MemoryReadContext(household_id=household_id, actor_subject_id=guardian_id),
+            document = await source.export_profile(child_runtime.child_id, 1, auth)
+            rows = document["memories"]["records"]
+            expected = (
+                {first, second}
+                if change == "unchanged"
+                else {second}
+                if change == "earlier_record"
+                else set()
             )
-    finally:
-        await factory.aclose()
+            assert {row["memory_id"] for row in rows} == {str(value) for value in expected}
+            assert document["memories"]["redacted_record_count"] == 2 - len(expected)
     assert changed
-    assert body_reads == []
+    assert sum("content_json" in value for value in statements) == 2
 
 
 @pytest.mark.asyncio
-@pytest.mark.parametrize("change", ["owner_generation", "profile_version", "earlier_record"])
-async def test_profile_export_final_gate_revalidates_all_selected_authority(
-    lifecycle_database: lifecycle._LifecycleDatabase,
-    change: str,
-) -> None:
-    count = 2 if change == "earlier_record" else 1
-    household_id, guardian_id, child_id, records = await _child_records(lifecycle_database, count)
-    first_record = max(records, key=lambda record: str(record.memory_id))
-    changed = False
-
-    def change_after_final_verification(calls: int) -> None:
-        nonlocal changed
-        if calls != (7 if change == "earlier_record" else 4):
-            return
-        changed = True
-        with lifecycle_database.engine.begin() as connection:
-            if change == "owner_generation":
-                connection.exec_driver_sql(
-                    "UPDATE current_owner_authority SET owner_generation=2 WHERE household_id=?",
-                    (str(household_id),),
-                )
-                connection.exec_driver_sql(
-                    "UPDATE subjects SET authority_generation=2 WHERE id=?",
-                    (str(guardian_id),),
-                )
-            elif change == "profile_version":
-                connection.exec_driver_sql(
-                    "UPDATE subjects SET version=4 WHERE id=?",
-                    (str(child_id),),
-                )
-            else:
-                connection.exec_driver_sql(
-                    "UPDATE memory_records SET version=version+1 WHERE memory_id=?",
-                    (str(first_record.memory_id),),
-                )
-
-    factory = AsyncUnitOfWorkFactory(lifecycle_database.engine)
-    keys = lifecycle._task1_test_keys()
-    proposal = lifecycle._profile_proposal(
-        action_name="profile.export",
-        profile_id=child_id,
-        household_id=household_id,
-        actor_id=guardian_id,
-    )
-    try:
-        source = SqlProfileExportSource(
-            factory,
-            ProfileCrypto(keys.profile.root_key, key_id=keys.profile.key_id),
-            memory_queries=LocalMemoryQueryService(
-                factory,
-                lifecycle._Clock(),
-                child_memory_consents=_ReceiptVerifier(
-                    lifecycle_database,
-                    household_id,
-                    change_after_final_verification,
-                ),
-            ),
-            clock=lifecycle._Clock(),
-        )
-        if change == "earlier_record":
-            document = await source.export_profile(child_id, 3, lifecycle._auth(proposal.binding))
-            assert str(first_record.memory_id) not in {
-                row["memory_id"] for row in document["memories"]["records"]
-            }
-            assert document["memories"]["redacted_record_count"] == 1
-        else:
-            with pytest.raises(PermissionError, match="profile_export_not_authorized"):
-                await source.export_profile(child_id, 3, lifecycle._auth(proposal.binding))
-    finally:
-        await factory.aclose()
-    assert changed
+async def test_profile_export_new_receipt_denies_before_body(child_runtime):
+    _make_current_owner(child_runtime)
+    await _approve(child_runtime)
+    source, auth = _source(child_runtime)
+    child_runtime.clock.current += timedelta(seconds=1)
+    await _replace_consent_through_real_service(child_runtime, child_runtime.guardian_id, 1)
+    with _statements(child_runtime) as statements:
+        document = await source.export_profile(child_runtime.child_id, 1, auth)
+    assert document["memories"]["records"] == ()
+    assert document["memories"]["redacted_record_count"] == 1
+    assert not any("content_json" in value for value in statements)

## tests/integration/data_lifecycle/test_profile_export_source_bounds.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/tests/integration/data_lifecycle/test_profile_export_source_bounds.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/data_lifecycle/test_profile_export_source_bounds.py
index 6778377..52ded86 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/tests/integration/data_lifecycle/test_profile_export_source_bounds.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/data_lifecycle/test_profile_export_source_bounds.py
@@ -137,21 +137,21 @@ async def test_profile_export_source_bounds_precede_decryption_and_archive_creat
     source_list: SourceList,
     cap: int,
     overflow: bool,
 ) -> None:
     household_id, profile_id = _seed_source_list(
         lifecycle_database, source_list, cap + int(overflow)
     )
     calls: list[str] = []
     original_display = ProfileCrypto.open_display_label
     original_traits = ProfileCrypto.open_traits
-    original_query = LocalMemoryQueryService.query_for_profile_export
+    original_query = LocalMemoryQueryService.profile_export_projection
     original_writer = ProfileExportTtbkWriter.write_profile_export
     documents: list[Mapping[str, object]] = []
 
     def display(self: ProfileCrypto, *args: Any, **kwargs: Any) -> str:
         calls.append("display")
         return original_display(self, *args, **kwargs)
 
     def traits(self: ProfileCrypto, *args: Any, **kwargs: Any) -> Any:
         calls.append("traits")
         return original_traits(self, *args, **kwargs)
@@ -160,21 +160,21 @@ async def test_profile_export_source_bounds_precede_decryption_and_archive_creat
         calls.append("memory-query")
         return await original_query(self, *args, **kwargs)
 
     async def writer(self: ProfileExportTtbkWriter, *args: Any, **kwargs: Any) -> Any:
         calls.append("archive")
         documents.append(kwargs["document"])
         return await original_writer(self, *args, **kwargs)
 
     monkeypatch.setattr(ProfileCrypto, "open_display_label", display)
     monkeypatch.setattr(ProfileCrypto, "open_traits", traits)
-    monkeypatch.setattr(LocalMemoryQueryService, "query_for_profile_export", query)
+    monkeypatch.setattr(LocalMemoryQueryService, "profile_export_projection", query)
     monkeypatch.setattr(ProfileExportTtbkWriter, "write_profile_export", writer)
     proposal = helpers._profile_proposal(
         action_name="profile.export",
         profile_id=profile_id,
         household_id=household_id,
         actor_id=profile_id,
     )
     parameter_verifier = ActionParameterBindingVerifier(
         helpers.PARAMETER_ROOT, key_id=helpers.PARAMETER_KEY_ID
     )
