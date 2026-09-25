# owner-memory-readers incremental review task-4-v1

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_views.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_views.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_views.py
index e69de29..36c338a 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_views.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_views.py
@@ -0,0 +1,623 @@
+"""Current-owner memory projections through the canonical authority, without writes."""
+
+from __future__ import annotations
+
+from dataclasses import dataclass, fields
+from datetime import UTC, datetime, timedelta
+from functools import partial
+from typing import cast
+from uuid import UUID
+
+from tuntun_contracts.memory import (
+    EpisodicContent,
+    MemoryReadContext,
+    MemoryRecord,
+    PolicyContent,
+    PreferenceContent,
+    ProceduralContent,
+    RelationalContent,
+    SemanticContent,
+    WorkingContent,
+)
+from tuntun_contracts.policy import AdminSessionPrincipal
+from tuntun_contracts.ports import ClockPort
+from tuntun_core.api.identity_memory_dtos import (
+    EpisodicMemoryContentView,
+    MemoryBodyView,
+    MemoryConsentHealthView,
+    MemoryContentView,
+    MemoryCountImpactView,
+    MemoryFilter,
+    MemoryLifecycleState,
+    MemoryListView,
+    MemorySensitivityBand,
+    MemoryStorageImpactView,
+    MemoryView,
+    OpaqueAdminMemoryView,
+    PolicyMemoryContentView,
+    PreferenceMemoryContentView,
+    ProceduralMemoryContentView,
+    RelationalMemoryContentView,
+    SemanticMemoryContentView,
+    WorkingMemoryContentView,
+)
+from tuntun_core.api.owner_auth import OwnerRequestContext
+from tuntun_core.services.actions.proposals import ActionProposalService
+from tuntun_core.services.identity.runtime import Task1IdentityKeyBundle
+from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
+from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWork
+
+from .async_unit_of_work import AsyncUnitOfWork, AsyncUnitOfWorkFactory
+from .local_memory import LocalMemoryQueryService
+from .memory_projection import MemoryProjectionAuthorization, MemoryReadMetadata
+from .owner_memory_snapshots import (
+    MemoryPendingFacts,
+    load_memory_pending_facts_in_uow,
+    select_memory_candidate_rows,
+)
+from .owner_memory_tokens import MemoryHandleTarget, MemoryPageBoundary, OwnerMemoryTokenCipher
+from .owner_metadata_views import OwnerMetadataAuthority
+
+_UNAVAILABLE = "owner_memory_read_unavailable"
+_BATCH_SIZE = 128
+_MAX_INTEGER = 2**53 - 1
+
+
+def _utc(value: datetime) -> datetime:
+    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() != timedelta(0):
+        raise ValueError("owner memory requires exact UTC time")
+    # Also reject datetime representations outside the canonical storage domain.
+    if parse_utc_storage(utc_storage(value)) != value:
+        raise ValueError("owner memory timestamp cannot round trip")
+    return value.astimezone(UTC)
+
+
+def _earliest(*values: datetime | None) -> datetime | None:
+    present = tuple(value for value in values if value is not None)
+    return min(present) if present else None
+
+
+def _guard(boundary: datetime | None, now: datetime) -> None:
+    if boundary is not None and boundary <= now:
+        raise PermissionError(_UNAVAILABLE)
+
+
+@dataclass(frozen=True, slots=True)
+class _Snapshot:
+    decision: MemoryProjectionAuthorization
+    pending: MemoryPendingFacts
+
+    @property
+    def metadata(self) -> MemoryReadMetadata:
+        return self.decision.metadata
+
+    def fingerprint(self) -> tuple[object, ...]:
+        # Every canonical decision field participates except observation time.
+        return tuple(
+            getattr(self.decision, field.name)
+            for field in fields(MemoryProjectionAuthorization)
+            if field.name != "checked_at"
+        ) + (self.pending,)
+
+    def next_change(self) -> datetime | None:
+        expiry = self.metadata.valid_until
+        return _earliest(
+            self.decision.next_change_at,
+            self.pending.next_change_at,
+            expiry if expiry is not None and expiry > self.decision.checked_at else None,
+        )
+
+
+@dataclass(frozen=True, slots=True)
+class _Selection:
+    snapshots: tuple[_Snapshot, ...]
+    next_change_at: datetime | None
+    checked_at: datetime
+
+
+def _state(snapshot: _Snapshot, now: datetime) -> MemoryLifecycleState:
+    if snapshot.pending.pending_erasure:
+        return "pending_delete"
+    expiry = snapshot.metadata.valid_until
+    return "expired" if expiry is not None and expiry <= now else "active"
+
+
+def _band(metadata: MemoryReadMetadata) -> MemorySensitivityBand:
+    if metadata.sensitivity.value in {"public", "household"}:
+        return "low"
+    return "personal" if metadata.sensitivity.value == "personal" else "high"
+
+
+def _validate_lifecycle(snapshot: _Snapshot) -> None:
+    expiry = snapshot.metadata.valid_until
+    if expiry is not None and expiry < snapshot.metadata.created_at:
+        raise ValueError("memory expiry precedes creation")
+
+
+class SqlOwnerMemoryReader:
+    def __init__(
+        self,
+        *,
+        household_id: UUID,
+        async_uow_factory: AsyncUnitOfWorkFactory,
+        clock: ClockPort,
+        keys: Task1IdentityKeyBundle,
+        authority: OwnerMetadataAuthority,
+        memory_queries: LocalMemoryQueryService,
+        action_proposals: ActionProposalService,
+    ) -> None:
+        if (
+            type(household_id) is not UUID
+            or type(async_uow_factory) is not AsyncUnitOfWorkFactory
+            or type(keys) is not Task1IdentityKeyBundle
+            or not isinstance(clock, ClockPort)
+            or not callable(getattr(authority, "require_current_in_uow", None))
+            or type(memory_queries) is not LocalMemoryQueryService
+            or type(action_proposals) is not ActionProposalService
+        ):
+            raise TypeError("owner memory composition is incomplete")
+        self._household_id = household_id
+        self._factory = async_uow_factory
+        self._clock = clock
+        self._authority = authority
+        self._queries = memory_queries
+        self._actions = action_proposals
+        self._tokens = OwnerMemoryTokenCipher(
+            keys.profile.root_key, source_key_id=keys.profile.key_id, household_id=household_id
+        )
+
+    def _now(self) -> datetime:
+        return _utc(self._clock.now())
+
+    def _context(self, context: OwnerRequestContext) -> None:
+        if (
+            type(context) is not OwnerRequestContext
+            or type(context.principal) is not AdminSessionPrincipal
+        ):
+            raise TypeError("owner memory requires exact context")
+        principal = context.principal
+        validated = AdminSessionPrincipal.model_validate(
+            principal.model_dump(mode="python", warnings=False), strict=True
+        )
+        if validated != principal:
+            raise ValueError("owner principal representation changed")
+        OwnerRequestContext(
+            principal=principal, lan_origin_generation=context.lan_origin_generation
+        )
+        for value in (principal.admin_session_id, principal.household_id, principal.subject_id):
+            if type(value) is not UUID:
+                raise TypeError("owner principal UUID must be exact")
+        for generation in (
+            principal.owner_generation,
+            principal.profile_version,
+            principal.session_version,
+        ):
+            if type(generation) is not int or not 1 <= generation <= _MAX_INTEGER:
+                raise ValueError("owner principal version must be exact and bounded")
+        for timestamp in (
+            principal.authenticated_at,
+            principal.idle_expires_at,
+            principal.absolute_expires_at,
+        ):
+            _utc(timestamp)
+        if principal.household_id != self._household_id:
+            raise PermissionError(_UNAVAILABLE)
+
+    def _window(self, context: OwnerRequestContext, now: datetime) -> None:
+        self._context(context)
+        principal = context.principal
+        if (
+            not principal.authenticated_at
+            <= now
+            < min(principal.idle_expires_at, principal.absolute_expires_at)
+        ):
+            raise PermissionError(_UNAVAILABLE)
+
+    async def _authorize(self, uow: AsyncUnitOfWork, context: OwnerRequestContext) -> datetime:
+        now = self._now()
+        self._window(context, now)
+        current = await self._authority.require_current_in_uow(uow, context, now)
+        self._context(context)
+        self._context(current)
+        if current != context:
+            raise PermissionError(_UNAVAILABLE)
+        final_now = self._now()
+        self._window(current, final_now)
+        return final_now
+
+    def _filters(self, filters: MemoryFilter) -> MemoryFilter:
+        if type(filters) is not MemoryFilter:
+            raise TypeError("owner memory filter must be exact")
+        validated = MemoryFilter.model_validate(
+            filters.model_dump(mode="python", warnings=False), strict=True
+        )
+        if validated != filters:
+            raise ValueError("owner memory filter representation changed")
+        values = validated.model_dump(mode="python")
+        for field in ("created_after", "created_before", "review_before", "expires_before"):
+            timestamp = values[field]
+            if timestamp is not None:
+                if type(timestamp) is not datetime or timestamp.tzinfo is None:
+                    raise ValueError("owner memory filters require aware instants")
+                values[field] = _utc(timestamp.astimezone(UTC))
+        return MemoryFilter.model_validate(values, strict=True)
+
+    async def _decision(
+        self, uow: AsyncUnitOfWork, context: OwnerRequestContext, metadata: MemoryReadMetadata
+    ) -> MemoryProjectionAuthorization:
+        metadata.__post_init__()
+        read_context = MemoryReadContext(
+            household_id=self._household_id, actor_subject_id=context.principal.subject_id
+        )
+        now = self._now()
+        decision = await self._queries.authorize_metadata_in_uow(
+            cast(IdentityUnitOfWork, uow), metadata, read_context, purpose="owner_browser", now=now
+        )
+        if type(decision) is not MemoryProjectionAuthorization:
+            raise TypeError("owner memory decision must be exact")
+        decision.__post_init__()
+        if (
+            decision.metadata != metadata
+            or decision.context != read_context
+            or decision.purpose != "owner_browser"
+            or decision.checked_at != now
+        ):
+            raise PermissionError(_UNAVAILABLE)
+        return decision
+
+    async def _pending(
+        self, uow: AsyncUnitOfWork, decision: MemoryProjectionAuthorization
+    ) -> _Snapshot:
+        if decision.visibility not in {"body", "opaque"}:
+            raise PermissionError(_UNAVAILABLE)
+        pending = await load_memory_pending_facts_in_uow(
+            uow, decision.metadata, now=self._now(), action_proposals=self._actions
+        )
+        if type(pending) is not MemoryPendingFacts:
+            raise TypeError("owner memory pending facts must be exact")
+        pending.__post_init__()
+        snapshot = _Snapshot(decision, pending)
+        _validate_lifecycle(snapshot)
+        return snapshot
+
+    async def _exact_snapshot(
+        self, uow: AsyncUnitOfWork, context: OwnerRequestContext, target: MemoryHandleTarget
+    ) -> _Snapshot:
+        metadata = await self._queries.load_metadata_in_uow(
+            cast(IdentityUnitOfWork, uow), target.memory_id
+        )
+        if type(metadata) is not MemoryReadMetadata:
+            raise PermissionError(_UNAVAILABLE)
+        metadata.__post_init__()
+        if (metadata.memory_id, metadata.subject_id, metadata.version, metadata.household_id) != (
+            target.memory_id,
+            target.subject_id,
+            target.version,
+            self._household_id,
+        ):
+            raise PermissionError(_UNAVAILABLE)
+        return await self._pending(uow, await self._decision(uow, context, metadata))
+
+    async def memory(self, context: OwnerRequestContext, memory_handle: str) -> MemoryView:
+        try:
+            self._context(context)
+            async with self._factory() as uow:
+                await self._authorize(uow, context)
+                target = self._tokens.open_memory(context, memory_handle)
+                initial = await self._exact_snapshot(uow, context, target)
+                _guard(initial.next_change(), await self._authorize(uow, context))
+                await uow.rollback()
+            content: MemoryContentView | None = None
+            if initial.decision.visibility == "body":
+                async with self._factory() as uow:
+                    now = await self._authorize(uow, context)
+                    _guard(initial.next_change(), now)
+                    record = await self._queries.read_authorized_body_in_uow(
+                        cast(IdentityUnitOfWork, uow), initial.decision, now=now
+                    )
+                    if type(record) is not MemoryRecord:
+                        raise PermissionError(_UNAVAILABLE)
+                    exact = MemoryRecord.model_validate(
+                        record.model_dump(mode="python", warnings=False), strict=True
+                    )
+                    metadata = initial.metadata
+                    if exact != record or (
+                        record.memory_id,
+                        record.household_id,
+                        record.subject_id,
+                        record.version,
+                        record.audience,
+                        record.sensitivity,
+                        record.valid_until,
+                        record.content.kind,
+                    ) != (
+                        metadata.memory_id,
+                        metadata.household_id,
+                        metadata.subject_id,
+                        metadata.version,
+                        metadata.audience,
+                        metadata.sensitivity,
+                        metadata.valid_until,
+                        metadata.kind.value,
+                    ):
+                        raise PermissionError(_UNAVAILABLE)
+                    content = self._content(context, target, record)
+                    _guard(initial.next_change(), await self._authorize(uow, context))
+                    await uow.rollback()
+            async with self._factory() as uow:
+                await self._authorize(uow, context)
+                final = await self._exact_snapshot(uow, context, target)
+                if final.fingerprint() != initial.fingerprint():
+                    raise PermissionError(_UNAVAILABLE)
+                now = await self._authorize(uow, context)
+                boundary = _earliest(initial.next_change(), final.next_change())
+                _guard(boundary, now)
+                result = (
+                    self._opaque(final, memory_handle, now)
+                    if content is None
+                    else self._body(final, memory_handle, content, now)
+                )
+                self._window(context, self._now())
+                _guard(boundary, self._now())
+                await uow.rollback()
+            return result
+        except Exception as error:
+            raise PermissionError(_UNAVAILABLE) from error
+
+    async def memories(self, context: OwnerRequestContext, filters: MemoryFilter) -> MemoryListView:
+        try:
+            self._context(context)
+            normalized = self._filters(filters)
+            # Cursor decoding occurs inside the first session-checked phase.
+            first, boundary = await self._select(context, normalized, None, None)
+            final, _ = await self._select(context, normalized, boundary, first)
+            now = self._now()
+            self._window(context, now)
+            _guard(_earliest(first.next_change_at, final.next_change_at), now)
+            returned = final.snapshots[: normalized.limit]
+            items = tuple(
+                self._opaque(
+                    snapshot, self._tokens.seal_memory(context, self._target(snapshot)), now
+                )
+                for snapshot in returned
+            )
+            cursor = None
+            if len(final.snapshots) > normalized.limit:
+                last = returned[-1].metadata
+                cursor = self._tokens.seal_cursor(
+                    context, normalized, MemoryPageBoundary(last.created_at, last.memory_id)
+                )
+            result = MemoryListView(items=items, next_cursor=cursor)
+            self._window(context, self._now())
+            _guard(_earliest(first.next_change_at, final.next_change_at), self._now())
+            return result
+        except Exception as error:
+            raise PermissionError(_UNAVAILABLE) from error
+
+    async def _select(
+        self,
+        context: OwnerRequestContext,
+        filters: MemoryFilter,
+        original_boundary: MemoryPageBoundary | None,
+        expected: _Selection | None,
+    ) -> tuple[_Selection, MemoryPageBoundary | None]:
+        async with self._factory() as uow:
+            await self._authorize(uow, context)
+            if expected is None and filters.cursor is not None:
+                original_boundary = self._tokens.open_cursor(context, filters, filters.cursor)
+            boundary = original_boundary
+            kept: list[_Snapshot] = []
+            count = 0
+            earliest: datetime | None = None
+            while count <= filters.limit:
+                batch = await uow.run_sync(
+                    partial(
+                        select_memory_candidate_rows,
+                        household_id=self._household_id,
+                        filters=filters,
+                        boundary=boundary,
+                        batch_size=_BATCH_SIZE,
+                    )
+                )
+                if type(batch) is not tuple or len(batch) > _BATCH_SIZE:
+                    raise TypeError("memory candidate batch must be bounded scalar tuples")
+                for row in batch:
+                    if (
+                        type(row) is not tuple
+                        or len(row) != 2
+                        or any(type(value) is not str for value in row)
+                    ):
+                        raise TypeError("memory candidate must be exact text pair")
+                    raw_id, raw_time = row
+                    memory_id, created_at = UUID(raw_id), parse_utc_storage(raw_time)
+                    if str(memory_id) != raw_id or utc_storage(created_at) != raw_time:
+                        raise ValueError("memory candidate encoding must be canonical")
+                    candidate = MemoryPageBoundary(created_at, memory_id)
+                    if boundary is not None and (created_at, raw_id) <= (
+                        boundary.created_at,
+                        str(boundary.memory_id),
+                    ):
+                        raise ValueError("memory candidate order did not advance")
+                    boundary = candidate
+                    metadata = await self._queries.load_metadata_in_uow(
+                        cast(IdentityUnitOfWork, uow), memory_id
+                    )
+                    if type(metadata) is not MemoryReadMetadata:
+                        raise PermissionError(_UNAVAILABLE)
+                    metadata.__post_init__()
+                    if (
+                        metadata.memory_id != memory_id
+                        or metadata.created_at != created_at
+                        or metadata.household_id != self._household_id
+                    ):
+                        raise PermissionError(_UNAVAILABLE)
+                    decision = await self._decision(uow, context, metadata)
+                    earliest = _earliest(earliest, decision.next_change_at)
+                    if decision.visibility == "none":
+                        continue
+                    snapshot = await self._pending(uow, decision)
+                    earliest = _earliest(earliest, snapshot.next_change())
+                    if not self._matches(snapshot, filters, decision.checked_at):
+                        continue
+                    if expected is None:
+                        kept.append(snapshot)
+                    elif (
+                        count >= len(expected.snapshots)
+                        or snapshot.fingerprint() != expected.snapshots[count].fingerprint()
+                    ):
+                        raise PermissionError(_UNAVAILABLE)
+                    count += 1
+                    if count > filters.limit:
+                        break
+                if len(batch) < _BATCH_SIZE:
+                    break
+            now = await self._authorize(uow, context)
+            _guard(earliest, now)
+            if expected is not None:
+                _guard(expected.next_change_at, now)
+                if count != len(expected.snapshots):
+                    raise PermissionError(_UNAVAILABLE)
+            snapshots = tuple(kept) if expected is None else expected.snapshots
+            selection = _Selection(snapshots, earliest, now)
+            await uow.rollback()
+        return selection, original_boundary
+
+    @staticmethod
+    def _target(snapshot: _Snapshot) -> MemoryHandleTarget:
+        metadata = snapshot.metadata
+        return MemoryHandleTarget(metadata.memory_id, metadata.subject_id, metadata.version)
+
+    @staticmethod
+    def _matches(snapshot: _Snapshot, filters: MemoryFilter, now: datetime) -> bool:
+        metadata = snapshot.metadata
+        return (
+            (filters.profile_id is None or metadata.subject_id == filters.profile_id)
+            and (not filters.kinds or metadata.kind.value in filters.kinds)
+            and (not filters.states or _state(snapshot, now) in filters.states)
+            and (not filters.sensitivity_bands or _band(metadata) in filters.sensitivity_bands)
+            and (
+                not filters.consent_health
+                or snapshot.decision.consent.state in filters.consent_health
+            )
+            and (filters.created_after is None or metadata.created_at > filters.created_after)
+            and (filters.created_before is None or metadata.created_at < filters.created_before)
+            and (
+                filters.expires_before is None
+                or (
+                    metadata.valid_until is not None
+                    and metadata.valid_until < filters.expires_before
+                )
+            )
+            and filters.review_before is None
+        )
+
+    @staticmethod
+    def _storage(snapshot: _Snapshot) -> MemoryStorageImpactView:
+        return MemoryStorageImpactView(
+            storage_band="unavailable", pending_erasure=snapshot.pending.pending_erasure
+        )
+
+    @staticmethod
+    def _count(snapshot: _Snapshot) -> MemoryCountImpactView:
+        return MemoryCountImpactView(
+            related_count_band="unavailable",
+            pending_lifecycle_actions=snapshot.pending.pending_lifecycle_actions,
+        )
+
+    @staticmethod
+    def _consent(snapshot: _Snapshot) -> MemoryConsentHealthView:
+        return MemoryConsentHealthView(state=snapshot.decision.consent.state, next_review_at=None)
+
+    def _opaque(self, snapshot: _Snapshot, handle: str, now: datetime) -> OpaqueAdminMemoryView:
+        metadata = snapshot.metadata
+        return OpaqueAdminMemoryView(
+            projection_kind="opaque_admin",
+            memory_handle=handle,
+            kind=metadata.kind.value,
+            state=_state(snapshot, now),
+            sensitivity_band=_band(metadata),
+            created_at=metadata.created_at,
+            review_at=None,
+            expires_at=metadata.valid_until,
+            storage_impact=self._storage(snapshot),
+            count_impact=self._count(snapshot),
+            consent_health=self._consent(snapshot),
+        )
+
+    def _body(
+        self, snapshot: _Snapshot, handle: str, content: MemoryContentView, now: datetime
+    ) -> MemoryBodyView:
+        metadata = snapshot.metadata
+        return MemoryBodyView(
+            projection_kind="authorized_body",
+            memory_handle=handle,
+            kind=metadata.kind.value,
+            state=_state(snapshot, now),
+            audience=metadata.audience.value,
+            sensitivity=metadata.sensitivity.value,
+            created_at=metadata.created_at,
+            review_at=None,
+            expires_at=metadata.valid_until,
+            storage_impact=self._storage(snapshot),
+            count_impact=self._count(snapshot),
+            consent_health=self._consent(snapshot),
+            content=content,
+        )
+
+    def _content(
+        self, context: OwnerRequestContext, target: MemoryHandleTarget, record: MemoryRecord
+    ) -> MemoryContentView:
+        content = record.content
+        if type(content) is WorkingContent:
+            return WorkingMemoryContentView(
+                kind="working",
+                state_summary=content.state_summary,
+                unresolved_intents=content.unresolved_intents,
+            )
+        if type(content) is EpisodicContent:
+            return EpisodicMemoryContentView(
+                kind="episodic",
+                event_summary=content.event_summary,
+                occurred_at=content.occurred_at,
+                participant_handles=tuple(
+                    self._tokens.participant_ref(context, target, value)
+                    for value in content.participant_ids
+                ),
+            )
+        if type(content) is SemanticContent:
+            return SemanticMemoryContentView(
+                kind="semantic",
+                subject=content.subject,
+                predicate=content.predicate,
+                object=content.object,
+            )
+        if type(content) is PreferenceContent:
+            return PreferenceMemoryContentView(
+                kind="preference",
+                category=content.category,
+                key=content.key,
+                value=content.value,
+                strength_micros=content.strength_micros,
+            )
+        if type(content) is ProceduralContent:
+            return ProceduralMemoryContentView(
+                kind="procedural",
+                name=content.name,
+                steps=content.steps,
+                tool_label=content.tool_label,
+            )
+        if type(content) is RelationalContent:
+            return RelationalMemoryContentView(
+                kind="relational",
+                subject_profile_handle=self._tokens.profile_ref(
+                    context, target, content.subject_id
+                ),
+                relation=content.relation,
+                object_profile_handle=self._tokens.profile_ref(
+                    context, target, content.object_subject_id
+                ),
+                note=content.note,
+            )
+        if type(content) is PolicyContent:
+            return PolicyMemoryContentView(kind="policy", key=content.key, value=content.value)
+        raise TypeError("owner memory content requires an exact supported variant")

## tests/integration/storage/test_owner_memory_views.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/tests/integration/storage/test_owner_memory_views.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_memory_views.py
index e69de29..d9e16e2 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/tests/integration/storage/test_owner_memory_views.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_memory_views.py
@@ -0,0 +1,1592 @@
+from __future__ import annotations
+
+import json
+from collections.abc import Iterator
+from contextlib import asynccontextmanager, contextmanager
+from dataclasses import dataclass
+from datetime import timedelta, timezone
+from hashlib import sha256
+from types import SimpleNamespace
+from typing import Any
+from uuid import UUID, uuid4
+
+import pytest
+import pytest_asyncio
+from cryptography.hazmat.primitives.asymmetric import ec
+from sqlalchemy import event
+from tuntun_contracts.base import Sensitivity
+from tuntun_contracts.memory import (
+    ApprovedMemory,
+    MemoryAudience,
+    MemoryReadContext,
+    WorkingContent,
+)
+from tuntun_core.adapters.sqlcipher.local_memory import (
+    _proposal_context_from_row,
+    _proposal_draft_from_row,
+)
+from tuntun_core.adapters.sqlcipher.memory_repository import SqlMemoryRepository
+from tuntun_core.adapters.sqlcipher.owner_memory_tokens import (
+    MemoryHandleTarget,
+    MemoryPageBoundary,
+    OwnerMemoryTokenCipher,
+)
+from tuntun_core.api.identity_memory_dtos import MemoryBodyView, MemoryFilter, MemoryListView
+from tuntun_core.api.owner_auth import OwnerRequestContext
+from tuntun_core.services.storage_time import utc_storage
+
+from tests.integration.data_lifecycle.test_export_delete import _insert_lifecycle_subject
+from tests.integration.memory.test_child_memory_decisions import _contents
+from tests.integration.memory.test_child_memory_proposal_authority import _alter_draft
+from tests.integration.storage.test_owner_memory_mutations import (
+    _owner_memory_runtime,
+    _prepare,
+    _stage_preference,
+    _verify,
+)
+from tests.integration.storage.test_owner_memory_snapshots import _stage_direct_deletes
+from tests.integration.storage.test_production_owner_passkeys import (
+    _cose_p256_public_key,
+    _seed_admin_session,
+    _user_handle,
+)
+
+
+async def _approve_prepared(h: Any) -> UUID:
+    intent, key, prepared = await _prepare(h)
+    grant = await _verify(h, prepared, key)
+    receipt = await h.owner.mutations.execute(h.context, intent, key, grant.step_up_grant_id)
+    assert receipt.outcome == "executed"
+    memory_id = prepared.proposal.draft.child_decision_evidence.result_memory_id
+    assert type(memory_id) is UUID
+    return memory_id
+
+
+@pytest_asyncio.fixture
+async def owner_memory_reader_runtime(migrated_database: Any):
+    async with _owner_memory_runtime(migrated_database) as h:
+        memory_id = await _approve_prepared(h)
+        yield h, memory_id
+
+
+def _reader(h: Any, **overrides):
+    # Deferred import keeps the real fixture proof runnable before Task 4 production.
+    from tuntun_core.adapters.sqlcipher.owner_memory_views import SqlOwnerMemoryReader
+
+    parameters = {
+        "household_id": h.context.principal.household_id,
+        "async_uow_factory": h.factory,
+        "clock": h.clock,
+        "keys": h.keys,
+        "authority": h.owner.auth.sessions,
+        "memory_queries": h.actions.memory_queries,
+        "action_proposals": h.actions.action_proposals,
+    }
+    return SqlOwnerMemoryReader(**{**parameters, **overrides})
+
+
+def _unsafe_context(context, **updates):
+    result = object.__new__(OwnerRequestContext)
+    object.__setattr__(result, "principal", context.principal.model_copy(update=updates))
+    object.__setattr__(result, "lan_origin_generation", None)
+    return result
+
+
+def _tokens(h: Any) -> OwnerMemoryTokenCipher:
+    return OwnerMemoryTokenCipher(
+        h.keys.profile.root_key,
+        source_key_id=h.keys.profile.key_id,
+        household_id=h.context.principal.household_id,
+    )
+
+
+def _handle(h: Any, memory_id: UUID, subject_id: UUID | None = None) -> str:
+    return _tokens(h).seal_memory(
+        h.context, MemoryHandleTarget(memory_id, subject_id or h.child_id, 1)
+    )
+
+
+def _content_cases(h: Any) -> dict[str, Any]:
+    base = _contents(
+        SimpleNamespace(
+            child_id=h.child_id, guardian_id=h.context.principal.subject_id, clock=h.clock
+        )
+    )
+    changes = {
+        "episodic": {
+            "event_summary": "e" * 2000,
+            "participant_ids": tuple(uuid4() for _ in range(16)),
+        },
+        "semantic": {"subject": "s" * 256, "predicate": "p" * 128, "object": "o" * 2000},
+        "preference": {
+            "category": "c" * 128,
+            "key": "k" * 128,
+            "value": "v" * 2000,
+            "strength_micros": 1000000,
+        },
+        "procedural": {
+            "name": "n" * 256,
+            "steps": tuple(f"{index:02d}" + "s" * 510 for index in range(32)),
+            "tool_label": "t" * 128,
+        },
+        "relational": {"relation": "r" * 128, "note": "n" * 1000},
+        "policy": {"key": "k" * 128, "value": "v" * 2000},
+    }
+    result = {
+        kind: type(content).model_validate(
+            {**content.model_dump(mode="python"), **changes[kind]}, strict=True
+        )
+        for kind, content in base.items()
+    }
+    result["policy_bool"] = type(base["policy"])(kind="policy", key="boolean", value=False)
+    result["policy_int"] = type(base["policy"])(kind="policy", key="integer", value=0)
+    return result
+
+
+async def _approve_child_content(
+    h: Any, content: Any, *, audience=MemoryAudience.GUARDIAN_CHILD
+) -> UUID:
+    if h.sign_count and h.sign_count % 4 == 0:
+        # Preserve real WebAuthn rate admission between two-request ceremonies.
+        current = h.clock.now() + timedelta(seconds=61)
+        h.clock.now = lambda: current
+    # Reuse the actual mapped/source-bound proposal as the all-kind writer tests
+    # do, then let production staging capture and sign the changed proposal.
+    with h.database.engine.connect() as db:
+        row = (
+            db.exec_driver_sql(
+                "SELECT * FROM memory_proposals WHERE proposal_id=?", (str(h.proposal_id),)
+            )
+            .mappings()
+            .one()
+        )
+        draft, context = _proposal_draft_from_row(row), _proposal_context_from_row(row)
+    changed = _alter_draft(
+        draft, proposal_id=uuid4(), idempotency_key=uuid4(), content=content, audience=audience
+    )
+    staged = await h.actions.memory_proposals.stage(changed, context)
+    assert staged.status == "pending"
+    h.proposal_id = changed.proposal_id
+    return await _approve_prepared(h)
+
+
+async def _create_adult_content(
+    h: Any,
+    content: Any,
+    *,
+    subject_id=None,
+    audience=MemoryAudience.SUBJECT_PRIVATE,
+    memory_id=None,
+    valid_until=None,
+    sensitivity=Sensitivity.PERSONAL,
+    created_at=None,
+) -> UUID:
+    with h.database.engine.connect() as db:
+        row = (
+            db.exec_driver_sql(
+                "SELECT * FROM memory_proposals WHERE proposal_id=?", (str(h.proposal_id),)
+            )
+            .mappings()
+            .one()
+        )
+        source = _proposal_draft_from_row(row)
+    clock = h.clock if created_at is None else SimpleNamespace(now=lambda: created_at)
+    record = await SqlMemoryRepository(h.factory, clock).create(
+        ApprovedMemory(
+            memory_id=memory_id or uuid4(),
+            household_id=h.context.principal.household_id,
+            subject_id=subject_id or h.context.principal.subject_id,
+            content=content,
+            audience=audience,
+            sensitivity=sensitivity,
+            approved_proposal_id=uuid4(),
+            source_receipt_ids=source.source_receipt_ids,
+            valid_until=valid_until,
+        )
+    )
+    return record.memory_id
+
+
+@asynccontextmanager
+async def _paging_runtime(database):
+    async with _owner_memory_runtime(database) as h:
+        now = h.clock.now()
+        created_at = now - timedelta(days=1)
+        content = _content_cases(h)["preference"]
+        denied, nonmatching, eligible, tail = [], [], [], []
+        groups = ((denied, 129), (nonmatching, 129), (eligible, 3), (tail, 4))
+        index = 0
+        for group, count in groups:
+            for _ in range(count):
+                index += 1
+                memory_id = await _create_adult_content(
+                    h,
+                    content,
+                    memory_id=UUID(int=700000 + index),
+                    valid_until=now if group is eligible else None,
+                    created_at=created_at,
+                )
+                group.append(memory_id)
+        with h.database.engine.begin() as db:
+            for memory_id in denied + tail:
+                db.exec_driver_sql(
+                    "UPDATE memory_records SET updated_at=? WHERE memory_id=?",
+                    (utc_storage(now + timedelta(minutes=1)), str(memory_id)),
+                )
+        yield (
+            h,
+            SimpleNamespace(
+                denied=tuple(denied),
+                nonmatching=tuple(nonmatching),
+                eligible=tuple(eligible),
+                tail=tuple(tail),
+                created_at=created_at,
+            ),
+        )
+
+
+@asynccontextmanager
+async def _pending_runtime(database, count):
+    async with _owner_memory_runtime(database) as h:
+        memory_id = await _approve_prepared(h)
+        stale = await _stage_direct_deletes(
+            h, memory_id, proposal_ids=(uuid4(),), expected_version=2
+        )
+        wrong_subject = await _stage_direct_deletes(
+            h,
+            memory_id,
+            proposal_ids=(uuid4(),),
+            target_subject_id=h.context.principal.subject_id,
+        )
+        exact_ids = tuple(uuid4() for _ in range(count))
+        exact = await _stage_direct_deletes(h, memory_id, proposal_ids=exact_ids)
+        assert len(stale) == len(wrong_subject) == 1 and len(exact) == count
+        yield h, memory_id, exact_ids
+
+
+@asynccontextmanager
+async def _content_runtime(database, profile_class="k2"):
+    async with _owner_memory_runtime(database, profile_class) as h:
+        records = []
+        for case, content in _content_cases(h).items():
+            memory_id = await _approve_child_content(h, content)
+            records.append((case, MemoryHandleTarget(memory_id, h.child_id, 1), content))
+        working = WorkingContent(
+            kind="working",
+            state_summary="w" * 2000,
+            unresolved_intents=tuple(f"{index:02d}" + "i" * 254 for index in range(8)),
+        )
+        adult_id = await _create_adult_content(h, working)
+        records.append(
+            ("working", MemoryHandleTarget(adult_id, h.context.principal.subject_id, 1), working)
+        )
+        yield h, tuple(records)
+
+
+@asynccontextmanager
+async def _incompatible_runtime(database):
+    async with _owner_memory_runtime(database) as h:
+        base = _contents(
+            SimpleNamespace(
+                child_id=h.child_id, guardian_id=h.context.principal.subject_id, clock=h.clock
+            )
+        )
+        cases = (
+            ("semantic_empty", base["semantic"], {"subject": ""}),
+            ("preference_control", base["preference"], {"value": "first\nsecond"}),
+            ("policy_long", base["policy"], {"value": "p" * 2001}),
+            ("episodic_empty", base["episodic"], {"event_summary": ""}),
+            ("relational_control", base["relational"], {"note": "tab\tnote"}),
+        )
+        records = []
+        for case, original, changes in cases:
+            content = type(original).model_validate(
+                {**original.model_dump(mode="python"), **changes}, strict=True
+            )
+            memory_id = await _approve_child_content(h, content)
+            records.append((case, MemoryHandleTarget(memory_id, h.child_id, 1), content))
+        for case, content in (
+            (
+                "working_duplicate",
+                WorkingContent(
+                    kind="working", state_summary="state", unresolved_intents=("same", "same")
+                ),
+            ),
+            (
+                "working_empty",
+                WorkingContent(kind="working", state_summary="", unresolved_intents=()),
+            ),
+        ):
+            memory_id = await _create_adult_content(h, content)
+            records.append(
+                (case, MemoryHandleTarget(memory_id, h.context.principal.subject_id, 1), content)
+            )
+        yield h, tuple(records)
+
+
+def _expected_content(h, target, content):
+    expected = content.model_dump(mode="python")
+    if content.kind == "episodic":
+        expected["participant_handles"] = tuple(
+            _tokens(h).participant_ref(h.context, target, participant)
+            for participant in expected.pop("participant_ids")
+        )
+    elif content.kind == "relational":
+        expected["subject_profile_handle"] = _tokens(h).profile_ref(
+            h.context, target, expected.pop("subject_id")
+        )
+        expected["object_profile_handle"] = _tokens(h).profile_ref(
+            h.context, target, expected.pop("object_subject_id")
+        )
+    return expected
+
+
+def _seed_successor_owner(h):
+    # This is synthetic current-session setup, like the base harness. Child
+    # authority remains entirely writer-produced under its unchanged guardian.
+    previous = h.context.principal
+    owner_id, credential_id = uuid4(), uuid4()
+    credential_bytes = uuid4().bytes + uuid4().bytes
+    private_key = ec.generate_private_key(ec.SECP256R1())
+    principal = previous.model_copy(
+        update={"admin_session_id": uuid4(), "subject_id": owner_id, "owner_generation": 2}
+    )
+    with h.database.engine.begin() as db:
+        db.exec_driver_sql(
+            "UPDATE subjects SET profile_class='adult' WHERE id=?", (str(previous.subject_id),)
+        )
+        _insert_lifecycle_subject(
+            db,
+            household_id=previous.household_id,
+            subject_id=owner_id,
+            profile_class="owner",
+            authority_generation=2,
+            version=1,
+        )
+        db.exec_driver_sql(
+            "UPDATE current_owner_authority SET subject_id=?,owner_generation=2,changed_at=? "
+            "WHERE household_id=?",
+            (str(owner_id), utc_storage(h.clock.now()), str(previous.household_id)),
+        )
+        db.exec_driver_sql(
+            "INSERT INTO webauthn_credentials "
+            "(id,household_id,subject_id,capability,credential_id_bytes,credential_id_sha256,"
+            "public_key_cose,user_handle,sign_count,transports_json,rp_id,origin,"
+            "owner_generation,profile_version,credential_version,aaguid,attestation_format,"
+            "device_type,backed_up,created_at,last_used_at,revoked_at) "
+            "SELECT ?,household_id,?,capability,?,?,?,?,0,transports_json,rp_id,origin,"
+            "2,1,1,aaguid,attestation_format,device_type,backed_up,?,NULL,NULL "
+            "FROM webauthn_credentials WHERE subject_id=?",
+            (
+                str(credential_id),
+                str(owner_id),
+                credential_bytes,
+                sha256(credential_bytes).digest(),
+                _cose_p256_public_key(private_key),
+                _user_handle(previous.household_id, owner_id),
+                utc_storage(h.clock.now()),
+                str(previous.subject_id),
+            ),
+        )
+    _seed_admin_session(h.database.engine, principal)
+    with h.database.engine.begin() as db:
+        db.exec_driver_sql(
+            "INSERT INTO webauthn_session_authorities "
+            "(admin_session_id,credential_id,credential_version,created_at) VALUES (?,?,1,?)",
+            (str(principal.admin_session_id), str(credential_id), utc_storage(h.clock.now())),
+        )
+    h.context = OwnerRequestContext(principal=principal)
+    return previous.subject_id
+
+
+def _renew_synthetic_owner_session(h, now):
+    previous = h.context.principal
+    principal = previous.model_copy(
+        update={
+            "admin_session_id": uuid4(),
+            "authenticated_at": now,
+            "idle_expires_at": now + timedelta(minutes=15),
+            "absolute_expires_at": now + timedelta(hours=8),
+        }
+    )
+    _seed_admin_session(h.database.engine, principal)
+    with h.database.engine.begin() as db:
+        db.exec_driver_sql(
+            "UPDATE admin_sessions SET authenticated_at=? WHERE id=?",
+            (utc_storage(now), str(principal.admin_session_id)),
+        )
+        db.exec_driver_sql(
+            "INSERT INTO webauthn_session_authorities "
+            "(admin_session_id,credential_id,credential_version,created_at) "
+            "SELECT ?,credential_id,credential_version,? FROM webauthn_session_authorities "
+            "WHERE admin_session_id=?",
+            (str(principal.admin_session_id), utc_storage(now), str(previous.admin_session_id)),
+        )
+    h.context = OwnerRequestContext(principal=principal)
+    h.clock.now = lambda: now
+
+
+@asynccontextmanager
+async def _retained_child_runtime(database):
+    async with _owner_memory_runtime(database) as h:
+        content = _content_cases(h)["episodic"]
+        memory_id = await _approve_child_content(h, content)
+        async with h.factory() as uow:
+            metadata = await h.actions.memory_queries.load_metadata_in_uow(uow, memory_id)
+            await uow.rollback()
+        assert metadata.valid_until is not None and metadata.valid_until < h.consent.expires_at
+        _renew_synthetic_owner_session(h, metadata.valid_until)
+        yield h, memory_id, content, metadata.valid_until
+
+
+@asynccontextmanager
+async def _audience_runtime(database, profile_class="k2"):
+    async with _owner_memory_runtime(database, profile_class) as h:
+        contents = _content_cases(h)
+        records = []
+        for case, content, audience, visibility in (
+            ("child_private", contents["preference"], MemoryAudience.GUARDIAN_CHILD, "opaque"),
+            ("child_shared", contents["semantic"], MemoryAudience.HOUSEHOLD_ALL, "body"),
+            ("child_policy", contents["policy_bool"], MemoryAudience.GUARDIAN_CHILD, "body"),
+        ):
+            memory_id = await _approve_child_content(h, content, audience=audience)
+            records.append(
+                (case, MemoryHandleTarget(memory_id, h.child_id, 1), content, visibility, "current")
+            )
+        previous_owner = _seed_successor_owner(h)
+        for case, subject, audience, visibility in (
+            (
+                "owner_private",
+                h.context.principal.subject_id,
+                MemoryAudience.SUBJECT_PRIVATE,
+                "body",
+            ),
+            ("adult_private", previous_owner, MemoryAudience.SUBJECT_PRIVATE, "opaque"),
+            ("adult_adults", previous_owner, MemoryAudience.HOUSEHOLD_ADULTS, "body"),
+            ("adult_all", previous_owner, MemoryAudience.HOUSEHOLD_ALL, "body"),
+        ):
+            content = contents["preference"]
+            memory_id = await _create_adult_content(
+                h, content, subject_id=subject, audience=audience
+            )
+            records.append(
+                (
+                    case,
+                    MemoryHandleTarget(memory_id, subject, 1),
+                    content,
+                    visibility,
+                    "unavailable",
+                )
+            )
+        yield h, tuple(records)
+
+
+@dataclass
+class _ReadEvents:
+    statements: list[str]
+    rollbacks: int = 0
+
+    @property
+    def body_selects(self) -> list[str]:
+        result = []
+        for statement in self.statements:
+            if not statement.startswith(("select ", "with ")):
+                continue
+            if not any(table in statement for table in ("memory_records", "memory_proposals")):
+                continue
+            projection = statement.split(" from ", maxsplit=1)[0]
+            if "content_json" in projection or "*" in projection:
+                result.append(statement)
+        return result
+
+    @property
+    def writes(self) -> list[str]:
+        return [
+            statement
+            for statement in self.statements
+            if statement.startswith(("insert ", "update ", "delete ", "replace "))
+        ]
+
+
+@contextmanager
+def _observe_reads(h: Any) -> Iterator[_ReadEvents]:
+    result = _ReadEvents([])
+
+    def statement(_connection, _cursor, sql, _parameters, _context, _many):
+        result.statements.append(" ".join(sql.lower().split()))
+
+    def rollback(_connection):
+        result.rollbacks += 1
+
+    event.listen(h.database.engine, "before_cursor_execute", statement)
+    event.listen(h.database.engine, "rollback", rollback)
+    try:
+        yield result
+    finally:
+        event.remove(h.database.engine, "before_cursor_execute", statement)
+        event.remove(h.database.engine, "rollback", rollback)
+
+
+def _read_state(h: Any) -> tuple:
+    with h.database.engine.connect() as db:
+        return tuple(
+            tuple(tuple(row) for row in db.exec_driver_sql(f"SELECT * FROM {table}"))
+            for table in (
+                "admin_sessions",
+                "consent_receipts",
+                "memory_records",
+                "memory_proposals",
+                "action_proposals",
+                "audit_receipts",
+            )
+        )
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("profile_class", ("k2", "n1"))
+async def test_fixture_proves_actual_owner_p256_child_writer_authority(
+    migrated_database, profile_class
+):
+    async with _owner_memory_runtime(migrated_database, profile_class) as h:
+        memory_id = await _approve_prepared(h)
+        before = _read_state(h)
+        with _observe_reads(h) as observed:
+            async with h.factory() as uow:
+                assert (
+                    await h.owner.auth.sessions.require_current_in_uow(
+                        uow, h.context, h.clock.now()
+                    )
+                    == h.context
+                )
+                metadata = await h.actions.memory_queries.load_metadata_in_uow(uow, memory_id)
+                assert metadata is not None
+                decision = await h.actions.memory_queries.authorize_metadata_in_uow(
+                    uow,
+                    metadata,
+                    MemoryReadContext(
+                        household_id=h.context.principal.household_id,
+                        actor_subject_id=h.context.principal.subject_id,
+                    ),
+                    purpose="owner_browser",
+                    now=h.clock.now(),
+                )
+                assert decision.visibility == "body"
+                assert decision.consent.receipt_id == h.consent.id
+                assert decision.current_owner_generation == h.context.principal.owner_generation
+                record = await h.actions.memory_queries.read_authorized_body_in_uow(
+                    uow, decision, now=h.clock.now()
+                )
+                await uow.rollback()
+        assert record is not None and record.content.value == "brief"
+        assert h.sign_count == 1
+        assert len(observed.body_selects) == 1
+        assert not observed.writes
+        assert observed.rollbacks == 1
+        assert _read_state(h) == before
+
+
+@pytest.mark.asyncio
+async def test_list_is_opaque_and_exact_detail_returns_real_child_body(owner_memory_reader_runtime):
+    h, memory_id = owner_memory_reader_runtime
+    reader = _reader(h)
+    before = _read_state(h)
+    with _observe_reads(h) as observed:
+        listed = await reader.memories(h.context, MemoryFilter(profile_id=h.child_id))
+    assert type(listed) is MemoryListView
+    assert len(listed.items) == 1 and listed.next_cursor is None
+    item = listed.items[0]
+    assert item.projection_kind == "opaque_admin"
+    assert item.consent_health.state == "current"
+    assert item.review_at is item.consent_health.next_review_at is None
+    assert item.storage_impact.storage_band == "unavailable"
+    assert item.count_impact.related_count_band == "unavailable"
+    assert item.count_impact.pending_lifecycle_actions == 0
+    assert not item.storage_impact.pending_erasure
+    assert observed.body_selects == observed.writes == []
+    assert observed.rollbacks == 2
+    handle = item.memory_handle
+    assert _tokens(h).open_memory(h.context, handle).memory_id == memory_id
+    assert str(memory_id) not in listed.model_dump_json()
+    with _observe_reads(h) as observed:
+        detailed = await reader.memory(h.context, handle)
+    assert type(detailed) is MemoryBodyView
+    assert detailed.memory_handle == handle
+    assert detailed.content.model_dump(mode="python") == {
+        "kind": "preference",
+        "category": "voice",
+        "key": "detail",
+        "value": "brief",
+        "strength_micros": 900000,
+    }
+    assert detailed.consent_health.state == "current"
+    assert len(observed.body_selects) == 1
+    assert not observed.writes and observed.rollbacks == 3
+    assert _read_state(h) == before
+
+
+@pytest.mark.asyncio
+async def test_legacy_child_detail_is_opaque_and_never_selects_body(owner_memory_reader_runtime):
+    h, memory_id = owner_memory_reader_runtime
+    with h.database.engine.begin() as db:
+        db.exec_driver_sql(
+            "DELETE FROM memory_record_child_authorities WHERE memory_id=?", (str(memory_id),)
+        )
+    reader, handle = _reader(h), _handle(h, memory_id)
+    before = _read_state(h)
+    with _observe_reads(h) as observed:
+        detailed = await reader.memory(h.context, handle)
+    assert detailed.projection_kind == "opaque_admin"
+    assert detailed.memory_handle == handle
+    assert detailed.consent_health.state == "blocked"
+    assert not hasattr(detailed, "content")
+    assert observed.body_selects == observed.writes == []
+    assert observed.rollbacks == 2
+    assert _read_state(h) == before
+
+
+@pytest.mark.asyncio
+async def test_filters_use_safe_current_metadata_and_strict_time_bounds(
+    owner_memory_reader_runtime,
+):
+    h, _memory_id = owner_memory_reader_runtime
+    reader, now = _reader(h), h.clock.now()
+    cases = (
+        (
+            MemoryFilter(
+                profile_id=h.child_id,
+                kinds=("semantic", "preference"),
+                states=("active",),
+                sensitivity_bands=("personal",),
+                consent_health=("current",),
+            ),
+            1,
+        ),
+        (MemoryFilter(profile_id=uuid4()), 0),
+        (MemoryFilter(kinds=("episodic",)), 0),
+        (MemoryFilter(states=("suspended",)), 0),
+        (MemoryFilter(consent_health=("unavailable",)), 0),
+        (MemoryFilter(review_before=now + timedelta(days=1)), 0),
+        (MemoryFilter(created_after=now), 0),
+        (MemoryFilter(created_before=now), 0),
+        (
+            MemoryFilter(
+                created_after=now - timedelta(microseconds=1),
+                created_before=now + timedelta(microseconds=1),
+            ),
+            1,
+        ),
+    )
+    for filters, expected in cases:
+        with _observe_reads(h) as observed:
+            result = await reader.memories(h.context, filters)
+        assert len(result.items) == expected and result.next_cursor is None
+        assert observed.body_selects == observed.writes == []
+
+
+@pytest.mark.asyncio
+async def test_equal_creation_keyset_pages_preserve_exact_last_returned_boundary(
+    owner_memory_reader_runtime,
+):
+    h, first_id = owner_memory_reader_runtime
+    h.proposal_id = await _stage_preference(h)
+    second_id = await _approve_prepared(h)
+    reader = _reader(h)
+    filters = MemoryFilter(profile_id=h.child_id, limit=1)
+    with _observe_reads(h) as observed:
+        first = await reader.memories(h.context, filters)
+        assert len(first.items) == 1 and first.next_cursor is not None
+        second = await reader.memories(
+            h.context, filters.model_copy(update={"cursor": first.next_cursor})
+        )
+    assert len(second.items) == 1 and second.next_cursor is None
+    actual = tuple(
+        _tokens(h).open_memory(h.context, page.items[0].memory_handle).memory_id
+        for page in (first, second)
+    )
+    assert actual == tuple(sorted((first_id, second_id), key=str))
+    assert observed.body_selects == observed.writes == []
+    assert observed.rollbacks == 4
+
+
+@pytest.mark.asyncio
+async def test_inactive_child_hidden_from_list_and_exact_detail(owner_memory_reader_runtime):
+    h, memory_id = owner_memory_reader_runtime
+    with h.database.engine.begin() as db:
+        db.exec_driver_sql("UPDATE subjects SET active=0 WHERE id=?", (str(h.child_id),))
+    reader = _reader(h)
+    with _observe_reads(h) as observed:
+        listed = await reader.memories(h.context, MemoryFilter(profile_id=h.child_id))
+        with pytest.raises(PermissionError):
+            await reader.memory(h.context, _handle(h, memory_id))
+    assert listed.items == () and listed.next_cursor is None
+    assert observed.body_selects == observed.writes == []
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("profile_class", ("k2", "n1"))
+async def test_fixture_proves_full_content_from_real_writers(migrated_database, profile_class):
+    async with _content_runtime(migrated_database, profile_class) as (h, records):
+        assert len(records) == 9 and h.sign_count == 8
+        context = MemoryReadContext(
+            household_id=h.context.principal.household_id,
+            actor_subject_id=h.context.principal.subject_id,
+        )
+        for case, target, content in records:
+            async with h.factory() as uow:
+                assert (
+                    await h.owner.auth.sessions.require_current_in_uow(
+                        uow, h.context, h.clock.now()
+                    )
+                    == h.context
+                )
+                metadata = await h.actions.memory_queries.load_metadata_in_uow(
+                    uow, target.memory_id
+                )
+                decision = await h.actions.memory_queries.authorize_metadata_in_uow(
+                    uow, metadata, context, purpose="owner_browser", now=h.clock.now()
+                )
+                assert decision.visibility == "body"
+                assert decision.consent.state == ("unavailable" if case == "working" else "current")
+                body = await h.actions.memory_queries.read_authorized_body_in_uow(
+                    uow, decision, now=h.clock.now()
+                )
+                await uow.rollback()
+            assert body.content == content
+            if case in {"policy_bool", "policy_int"}:
+                assert type(body.content.value) is type(content.value)
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("profile_class", ("k2", "n1"))
+async def test_all_content_is_complete_ordered_and_uses_bound_opaque_references(
+    migrated_database, profile_class
+):
+    async with _content_runtime(migrated_database, profile_class) as (h, records):
+        reader = _reader(h)
+        for case, target, content in records:
+            handle = _tokens(h).seal_memory(h.context, target)
+            with _observe_reads(h) as observed:
+                result = await reader.memory(h.context, handle)
+            assert type(result) is MemoryBodyView
+            assert result.memory_handle == handle
+            assert result.content.model_dump(mode="python") == _expected_content(h, target, content)
+            assert result.consent_health.state == (
+                "unavailable" if case == "working" else "current"
+            )
+            if case in {"policy_bool", "policy_int"}:
+                assert type(result.content.value) is type(content.value)
+            if case == "episodic":
+                assert all(
+                    str(participant) not in result.model_dump_json()
+                    for participant in content.participant_ids
+                )
+            if case == "relational":
+                assert str(content.subject_id) not in result.model_dump_json()
+                assert str(content.object_subject_id) not in result.model_dump_json()
+            assert len(observed.body_selects) == 1 and not observed.writes
+
+
+@pytest.mark.asyncio
+async def test_fixture_proves_dto_incompatible_contents_have_valid_canonical_bodies(
+    migrated_database,
+):
+    from pydantic import TypeAdapter, ValidationError
+    from tuntun_core.api.identity_memory_dtos import MemoryContentView
+
+    async with _incompatible_runtime(migrated_database) as (h, records):
+        assert len(records) == 7 and h.sign_count == 5
+        adapter = TypeAdapter(MemoryContentView)
+        context = MemoryReadContext(
+            household_id=h.context.principal.household_id,
+            actor_subject_id=h.context.principal.subject_id,
+        )
+        for _case, target, content in records:
+            async with h.factory() as uow:
+                metadata = await h.actions.memory_queries.load_metadata_in_uow(
+                    uow, target.memory_id
+                )
+                decision = await h.actions.memory_queries.authorize_metadata_in_uow(
+                    uow, metadata, context, purpose="owner_browser", now=h.clock.now()
+                )
+                assert decision.visibility == "body"
+                body = await h.actions.memory_queries.read_authorized_body_in_uow(
+                    uow, decision, now=h.clock.now()
+                )
+                await uow.rollback()
+            assert body.content == content
+            with pytest.raises(ValidationError):
+                adapter.validate_python(_expected_content(h, target, content), strict=True)
+
+
+@pytest.mark.asyncio
+async def test_incompatible_full_content_fails_detail_without_opaque_fallback(migrated_database):
+    async with _incompatible_runtime(migrated_database) as (h, records):
+        reader = _reader(h)
+        for _case, target, _content in records:
+            handle = _tokens(h).seal_memory(h.context, target)
+            with _observe_reads(h) as observed, pytest.raises(PermissionError):
+                await reader.memory(h.context, handle)
+            assert len(observed.body_selects) == 1 and not observed.writes
+        with _observe_reads(h) as observed:
+            listed = await reader.memories(h.context, MemoryFilter())
+        assert len(listed.items) == len(records)
+        assert all(item.projection_kind == "opaque_admin" for item in listed.items)
+        assert observed.body_selects == observed.writes == []
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("profile_class", ("k2", "n1"))
+async def test_fixture_proves_current_successor_owner_and_canonical_audience_matrix(
+    migrated_database, profile_class
+):
+    async with _audience_runtime(migrated_database, profile_class) as (h, records):
+        context = MemoryReadContext(
+            household_id=h.context.principal.household_id,
+            actor_subject_id=h.context.principal.subject_id,
+        )
+        assert len(records) == 7 and h.sign_count == 3
+        for _case, target, content, visibility, consent in records:
+            with _observe_reads(h) as observed:
+                async with h.factory() as uow:
+                    assert (
+                        await h.owner.auth.sessions.require_current_in_uow(
+                            uow, h.context, h.clock.now()
+                        )
+                        == h.context
+                    )
+                    metadata = await h.actions.memory_queries.load_metadata_in_uow(
+                        uow, target.memory_id
+                    )
+                    decision = await h.actions.memory_queries.authorize_metadata_in_uow(
+                        uow, metadata, context, purpose="owner_browser", now=h.clock.now()
+                    )
+                    assert decision.visibility == visibility
+                    assert decision.consent.state == consent
+                    assert decision.current_owner_generation == 2
+                    if visibility == "body":
+                        body = await h.actions.memory_queries.read_authorized_body_in_uow(
+                            uow, decision, now=h.clock.now()
+                        )
+                        assert body.content == content
+                    await uow.rollback()
+            assert len(observed.body_selects) == (1 if visibility == "body" else 0)
+            assert not observed.writes and observed.rollbacks == 1
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("profile_class", ("k2", "n1"))
+async def test_actual_non_guardian_owner_gets_exact_audience_and_consent_projections(
+    migrated_database, profile_class
+):
+    async with _audience_runtime(migrated_database, profile_class) as (h, records):
+        reader = _reader(h)
+        before = _read_state(h)
+        with _observe_reads(h) as observed:
+            listed = await reader.memories(h.context, MemoryFilter())
+        assert len(listed.items) == 7 and listed.next_cursor is None
+        assert all(item.projection_kind == "opaque_admin" for item in listed.items)
+        assert observed.body_selects == observed.writes == [] and observed.rollbacks == 2
+        for _case, target, content, visibility, consent in records:
+            handle = _tokens(h).seal_memory(h.context, target)
+            with _observe_reads(h) as observed:
+                result = await reader.memory(h.context, handle)
+            assert result.memory_handle == handle
+            assert result.consent_health.state == consent
+            assert result.projection_kind == (
+                "authorized_body" if visibility == "body" else "opaque_admin"
+            )
+            if visibility == "body":
+                assert result.content.model_dump(mode="python") == _expected_content(
+                    h, target, content
+                )
+            else:
+                assert not hasattr(result, "content")
+                assert not hasattr(result, "audience")
+                assert not hasattr(result, "sensitivity")
+            assert len(observed.body_selects) == (1 if visibility == "body" else 0)
+            assert not observed.writes
+            assert observed.rollbacks == (3 if visibility == "body" else 2)
+        assert _read_state(h) == before
+
+
+@pytest.mark.asyncio
+async def test_fixture_proves_bulk_repository_rows_cross_candidate_batches(migrated_database):
+    from tuntun_core.adapters.sqlcipher.owner_memory_snapshots import select_memory_candidate_rows
+    from tuntun_core.services.storage_time import parse_utc_storage
+
+    async with _paging_runtime(migrated_database) as (h, rows):
+        boundary, scanned, batches = None, [], []
+        context = MemoryReadContext(
+            household_id=h.context.principal.household_id,
+            actor_subject_id=h.context.principal.subject_id,
+        )
+        filters = MemoryFilter(profile_id=h.context.principal.subject_id, states=("expired",))
+        with _observe_reads(h) as observed:
+            async with h.factory() as uow:
+                while True:
+                    batch = await uow.run_sync(
+                        lambda tx, boundary=boundary: select_memory_candidate_rows(
+                            tx, context.household_id, filters, boundary
+                        )
+                    )
+                    batches.append(len(batch))
+                    for raw_id, raw_time in batch:
+                        memory_id = UUID(raw_id)
+                        metadata = await h.actions.memory_queries.load_metadata_in_uow(
+                            uow, memory_id
+                        )
+                        decision = await h.actions.memory_queries.authorize_metadata_in_uow(
+                            uow, metadata, context, purpose="owner_browser", now=h.clock.now()
+                        )
+                        assert decision.visibility == (
+                            "none" if memory_id in rows.denied + rows.tail else "body"
+                        )
+                        if memory_id in rows.eligible:
+                            assert metadata.valid_until == h.clock.now()
+                        scanned.append(memory_id)
+                        boundary = MemoryPageBoundary(parse_utc_storage(raw_time), memory_id)
+                    if len(batch) < 128:
+                        break
+                await uow.rollback()
+        assert batches == [128, 128, 9]
+        assert tuple(scanned) == rows.denied + rows.nonmatching + rows.eligible + rows.tail
+        assert observed.body_selects == observed.writes == []
+
+
+@pytest.mark.asyncio
+async def test_paging_scans_long_denied_and_nonmatching_prefix_and_denied_tail(
+    migrated_database, monkeypatch
+):
+    async with _paging_runtime(migrated_database) as (h, rows):
+        reader, tokens = _reader(h), _tokens(h)
+        filters = MemoryFilter(
+            profile_id=h.context.principal.subject_id, states=("expired",), limit=2
+        )
+        minted = []
+        original = OwnerMemoryTokenCipher.seal_memory
+
+        def observe_mint(self, context, target):
+            minted.append(target.memory_id)
+            return original(self, context, target)
+
+        monkeypatch.setattr(OwnerMemoryTokenCipher, "seal_memory", observe_mint)
+        with _observe_reads(h) as observed:
+            first = await reader.memories(h.context, filters)
+            assert len(first.items) == 2 and first.next_cursor is not None
+            assert tokens.open_cursor(h.context, filters, first.next_cursor) == MemoryPageBoundary(
+                rows.created_at, rows.eligible[1]
+            )
+            last = await reader.memories(
+                h.context, filters.model_copy(update={"cursor": first.next_cursor})
+            )
+        assert len(last.items) == 1 and last.next_cursor is None
+        actual = tuple(
+            tokens.open_memory(h.context, item.memory_handle).memory_id
+            for item in first.items + last.items
+        )
+        assert actual == rows.eligible
+        assert tuple(minted) == rows.eligible  # Not NONE, nonmatching, or eligible lookahead.
+        assert all(item.state == "expired" for item in first.items + last.items)
+        assert observed.body_selects == observed.writes == [] and observed.rollbacks == 4
+        candidate_batches = [
+            sql for sql in observed.statements if sql.startswith("select m.memory_id,m.created_at")
+        ]
+        assert len(candidate_batches) >= 8
+
+
+@pytest.mark.asyncio
+async def test_fixture_proves_authenticated_current_version_pending_count_and_overflow(
+    migrated_database,
+):
+    from tuntun_core.adapters.sqlcipher.owner_memory_snapshots import (
+        load_memory_pending_facts_in_uow,
+    )
+
+    async with _pending_runtime(migrated_database, 64) as (h, memory_id, exact_ids):
+        with _observe_reads(h) as observed:
+            async with h.factory() as uow:
+                metadata = await h.actions.memory_queries.load_metadata_in_uow(uow, memory_id)
+                facts = await load_memory_pending_facts_in_uow(
+                    uow, metadata, now=h.clock.now(), action_proposals=h.actions.action_proposals
+                )
+                await uow.rollback()
+        assert len(exact_ids) == facts.pending_lifecycle_actions == 64
+        assert facts.pending_erasure and facts.next_change_at == h.clock.now() + timedelta(
+            minutes=5
+        )
+        assert observed.body_selects == observed.writes == []
+        assert any("select * from action_proposals" in sql for sql in observed.statements)
+        await _stage_direct_deletes(h, memory_id, proposal_ids=(uuid4(),))
+        with _observe_reads(h) as observed:
+            async with h.factory() as uow:
+                with pytest.raises(ValueError, match="64"):
+                    await load_memory_pending_facts_in_uow(
+                        uow,
+                        metadata,
+                        now=h.clock.now(),
+                        action_proposals=h.actions.action_proposals,
+                    )
+                await uow.rollback()
+        assert observed.body_selects == observed.writes == []
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("count", (1, 64, 65))
+async def test_pending_delete_exact_counts_state_filters_and_overflow(migrated_database, count):
+    async with _pending_runtime(migrated_database, count) as (h, memory_id, _ids):
+        reader = _reader(h)
+        handle = _handle(h, memory_id)
+        before = _read_state(h)
+        with _observe_reads(h) as observed:
+            if count == 65:
+                with pytest.raises(PermissionError):
+                    await reader.memory(h.context, handle)
+                with pytest.raises(PermissionError):
+                    await reader.memories(
+                        h.context, MemoryFilter(profile_id=h.child_id, states=("active",))
+                    )
+                assert observed.body_selects == []
+            else:
+                listed = await reader.memories(
+                    h.context, MemoryFilter(profile_id=h.child_id, states=("pending_delete",))
+                )
+                assert len(listed.items) == 1 and listed.next_cursor is None
+                assert observed.body_selects == []
+                detailed = await reader.memory(h.context, handle)
+                for item in (listed.items[0], detailed):
+                    assert item.state == "pending_delete"
+                    assert item.storage_impact.pending_erasure
+                    assert item.count_impact.pending_lifecycle_actions == count
+                assert len(observed.body_selects) == 1
+                active = await reader.memories(
+                    h.context, MemoryFilter(profile_id=h.child_id, states=("active",))
+                )
+                assert active.items == () and active.next_cursor is None
+        assert observed.writes == [] and _read_state(h) == before
+
+
+@pytest.mark.asyncio
+async def test_filter_matrix_uses_projected_state_sensitivity_consent_and_strict_expiry(
+    migrated_database,
+):
+    async with _owner_memory_runtime(migrated_database) as h:
+        now, created = h.clock.now(), h.clock.now() - timedelta(days=1)
+        preference = _content_cases(h)["preference"]
+        working = WorkingContent(
+            kind="working", state_summary="ordinary adult", unresolved_intents=()
+        )
+        ids = []
+        for sensitivity, expiry, content in (
+            (Sensitivity.PUBLIC, now - timedelta(seconds=1), preference),
+            (Sensitivity.HOUSEHOLD, now, preference),
+            (Sensitivity.PERSONAL, now + timedelta(seconds=10), preference),
+            (Sensitivity.SENSITIVE, None, preference),
+            (Sensitivity.RESTRICTED, now + timedelta(seconds=20), working),
+        ):
+            ids.append(
+                await _create_adult_content(
+                    h, content, sensitivity=sensitivity, valid_until=expiry, created_at=created
+                )
+            )
+        reader = _reader(h)
+        all_ids = set(ids)
+        cases = (
+            ({}, all_ids),
+            ({"kinds": (), "states": (), "sensitivity_bands": (), "consent_health": ()}, all_ids),
+            ({"states": ("active", "expired")}, all_ids),
+            ({"states": ("expired",)}, set(ids[:2])),
+            ({"states": ("active",)}, set(ids[2:])),
+            ({"states": ("pending_delete", "suspended")}, set()),
+            ({"sensitivity_bands": ("low", "high")}, {ids[0], ids[1], ids[3], ids[4]}),
+            ({"sensitivity_bands": ("personal",)}, {ids[2]}),
+            (
+                {
+                    "kinds": ("working", "semantic"),
+                    "sensitivity_bands": ("high",),
+                    "states": ("active",),
+                    "consent_health": ("unavailable",),
+                },
+                {ids[4]},
+            ),
+            ({"consent_health": ("current", "blocked")}, set()),
+            ({"consent_health": ("current", "unavailable")}, all_ids),
+            ({"created_after": created}, set()),
+            ({"created_before": created}, set()),
+            (
+                {
+                    "created_after": created - timedelta(microseconds=1),
+                    "created_before": created + timedelta(microseconds=1),
+                },
+                all_ids,
+            ),
+            ({"expires_before": now}, {ids[0]}),
+            ({"expires_before": now + timedelta(microseconds=1)}, set(ids[:2])),
+            ({"expires_before": now + timedelta(days=1)}, {ids[0], ids[1], ids[2], ids[4]}),
+            ({"review_before": now + timedelta(days=1)}, set()),
+            ({"profile_id": uuid4()}, set()),
+        )
+        before = _read_state(h)
+        for values, expected in cases:
+            with _observe_reads(h) as observed:
+                result = await reader.memories(h.context, MemoryFilter(**values))
+            actual = {
+                _tokens(h).open_memory(h.context, item.memory_handle).memory_id
+                for item in result.items
+            }
+            assert actual == expected, values
+            assert result.next_cursor is None
+            assert observed.body_selects == observed.writes == [] and observed.rollbacks == 2
+        assert _read_state(h) == before
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "changed_filter", ({"limit": 1}, {"states": ("expired",)}, {"kinds": ("working",)})
+)
+async def test_cursor_rejects_any_changed_exact_filter(owner_memory_reader_runtime, changed_filter):
+    h, memory_id = owner_memory_reader_runtime
+    tokens = _tokens(h)
+    original = MemoryFilter(profile_id=h.child_id, limit=2)
+    cursor = tokens.seal_cursor(h.context, original, MemoryPageBoundary(h.clock.now(), memory_id))
+    request = original.model_copy(update={**changed_filter, "cursor": cursor})
+    reader = _reader(h)
+    with _observe_reads(h) as observed, pytest.raises(PermissionError):
+        await reader.memories(h.context, request)
+    assert observed.body_selects == observed.writes == []
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "dependency",
+    (
+        "household_id",
+        "async_uow_factory",
+        "clock",
+        "keys",
+        "authority",
+        "memory_queries",
+        "action_proposals",
+    ),
+)
+async def test_constructor_rejects_incomplete_composition(migrated_database, dependency):
+    async with _owner_memory_runtime(migrated_database) as h:
+        with _observe_reads(h) as observed, pytest.raises((TypeError, ValueError)):
+            _reader(h, **{dependency: None})
+        assert observed.statements == []
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "case",
+    (
+        "context_type",
+        "principal_type",
+        "uuid_text",
+        "owner_bool",
+        "owner_zero",
+        "owner_overflow",
+        "profile_float",
+        "session_negative",
+        "household",
+        "lan",
+        "naive_auth",
+        "offset_idle",
+        "future_auth",
+        "idle_equal",
+        "absolute_equal",
+        "lan_generation",
+    ),
+)
+async def test_exact_context_boundary_rejects_constructed_invalid_principals(
+    owner_memory_reader_runtime, case
+):
+    h, memory_id = owner_memory_reader_runtime
+    reader, handle, now = _reader(h), _handle(h, memory_id), h.clock.now()
+    updates = {
+        "uuid_text": {"subject_id": str(h.context.principal.subject_id)},
+        "owner_bool": {"owner_generation": True},
+        "owner_zero": {"owner_generation": 0},
+        "owner_overflow": {"owner_generation": 2**53},
+        "profile_float": {"profile_version": 1.0},
+        "session_negative": {"session_version": -1},
+        "household": {"household_id": uuid4()},
+        "lan": {"access_mode": "lan_https"},
+        "naive_auth": {"authenticated_at": now.replace(tzinfo=None)},
+        "offset_idle": {
+            "idle_expires_at": h.context.principal.idle_expires_at.astimezone(
+                timezone(timedelta(hours=8))
+            )
+        },
+        "future_auth": {"authenticated_at": now + timedelta(seconds=1)},
+        "idle_equal": {"idle_expires_at": now},
+        "absolute_equal": {"absolute_expires_at": now},
+    }
+    context = _unsafe_context(h.context, **updates.get(case, {}))
+    if case == "context_type":
+        context = SimpleNamespace(principal=h.context.principal, lan_origin_generation=None)
+    elif case == "principal_type":
+        object.__setattr__(
+            context, "principal", SimpleNamespace(**h.context.principal.model_dump())
+        )
+    elif case == "lan_generation":
+        object.__setattr__(context, "lan_origin_generation", 1)
+    with _observe_reads(h) as observed:
+        with pytest.raises(PermissionError):
+            await reader.memory(context, handle)
+        with pytest.raises(PermissionError):
+            await reader.memories(context, MemoryFilter())
+    assert observed.body_selects == observed.writes == []
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "case",
+    (
+        "type",
+        "profile_text",
+        "kinds_list",
+        "duplicate",
+        "kind_unknown",
+        "state_unknown",
+        "consent_unknown",
+        "limit_bool",
+        "limit_zero",
+        "limit_101",
+        "naive",
+        "inverted",
+        "cursor_type",
+    ),
+)
+async def test_filter_boundary_revalidates_constructed_values(owner_memory_reader_runtime, case):
+    h, _memory_id = owner_memory_reader_runtime
+    reader, now = _reader(h), h.clock.now()
+    updates = {
+        "profile_text": {"profile_id": str(h.child_id)},
+        "kinds_list": {"kinds": ["preference"]},
+        "duplicate": {"states": ("active", "active")},
+        "kind_unknown": {"kinds": ("secret",)},
+        "state_unknown": {"states": ("deleted",)},
+        "consent_unknown": {"consent_health": ("healthy",)},
+        "limit_bool": {"limit": True},
+        "limit_zero": {"limit": 0},
+        "limit_101": {"limit": 101},
+        "naive": {"created_after": now.replace(tzinfo=None)},
+        "inverted": {"created_after": now, "created_before": now - timedelta(seconds=1)},
+        "cursor_type": {"cursor": b"not text"},
+    }
+    filters = object() if case == "type" else MemoryFilter.model_construct(**updates[case])
+    with _observe_reads(h) as observed, pytest.raises(PermissionError):
+        await reader.memories(h.context, filters)
+    assert observed.body_selects == observed.writes == []
+
+
+@pytest.mark.asyncio
+async def test_filter_timezone_equivalent_instants_share_cursor_scope(owner_memory_reader_runtime):
+    h, memory_id = owner_memory_reader_runtime
+    h.proposal_id = await _stage_preference(h)
+    await _approve_prepared(h)
+    reader, now = _reader(h), h.clock.now()
+    filters = MemoryFilter(
+        profile_id=h.child_id,
+        limit=1,
+        created_after=now - timedelta(seconds=1),
+        created_before=now + timedelta(seconds=1),
+    )
+    first = await reader.memories(h.context, filters)
+    assert first.next_cursor is not None
+    changed = filters.model_copy(
+        update={
+            "created_after": filters.created_after.astimezone(timezone(timedelta(hours=8))),
+            "created_before": filters.created_before.astimezone(timezone(timedelta(hours=-5))),
+            "cursor": first.next_cursor,
+        }
+    )
+    with _observe_reads(h) as observed:
+        last = await reader.memories(h.context, changed)
+    assert len(last.items) == 1 and last.next_cursor is None
+    assert observed.body_selects == observed.writes == []
+    assert memory_id in {
+        _tokens(h).open_memory(h.context, item.memory_handle).memory_id
+        for item in first.items + last.items
+    }
+
+
+@pytest.mark.asyncio
+async def test_fixture_proves_retained_child_body_with_current_new_session(migrated_database):
+    async with _retained_child_runtime(migrated_database) as (h, memory_id, content, expiry):
+        with _observe_reads(h) as observed:
+            async with h.factory() as uow:
+                assert (
+                    await h.owner.auth.sessions.require_current_in_uow(
+                        uow, h.context, h.clock.now()
+                    )
+                    == h.context
+                )
+                metadata = await h.actions.memory_queries.load_metadata_in_uow(uow, memory_id)
+                context = MemoryReadContext(
+                    household_id=h.context.principal.household_id,
+                    actor_subject_id=h.context.principal.subject_id,
+                )
+                decision = await h.actions.memory_queries.authorize_metadata_in_uow(
+                    uow, metadata, context, purpose="owner_browser", now=h.clock.now()
+                )
+                assert decision.visibility == "body" and decision.consent.state == "current"
+                body = await h.actions.memory_queries.read_authorized_body_in_uow(
+                    uow, decision, now=h.clock.now()
+                )
+                assert body.content == content and metadata.valid_until == expiry == h.clock.now()
+                await uow.rollback()
+        assert len(observed.body_selects) == 1 and observed.writes == []
+
+
+@pytest.mark.asyncio
+async def test_retained_child_expiry_is_exact_and_pending_delete_takes_precedence(
+    migrated_database,
+):
+    async with _retained_child_runtime(migrated_database) as (h, memory_id, content, expiry):
+        reader = _reader(h)
+        handle = _handle(h, memory_id)
+        result = await reader.memory(h.context, handle)
+        assert result.state == "expired" and result.expires_at == expiry
+        assert result.content.model_dump(mode="python") == _expected_content(
+            h, MemoryHandleTarget(memory_id, h.child_id, 1), content
+        )
+        await _stage_direct_deletes(h, memory_id, proposal_ids=(uuid4(),))
+        with _observe_reads(h) as observed:
+            result = await reader.memory(h.context, handle)
+        assert result.state == "pending_delete" and result.expires_at == expiry
+        assert result.storage_impact.pending_erasure
+        assert result.count_impact.pending_lifecycle_actions == 1
+        assert len(observed.body_selects) == 1 and observed.writes == []
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "case", ("inactive", "revoked", "deleted", "future_created", "future_updated", "child_working")
+)
+async def test_hidden_child_cases_never_select_body(owner_memory_reader_runtime, case):
+    h, memory_id = owner_memory_reader_runtime
+    with h.database.engine.begin() as db:
+        if case == "inactive":
+            db.exec_driver_sql("UPDATE subjects SET active=0 WHERE id=?", (str(h.child_id),))
+        elif case == "revoked":
+            db.exec_driver_sql(
+                "UPDATE subjects SET active=0,revoked_at=? WHERE id=?",
+                (utc_storage(h.clock.now()), str(h.child_id)),
+            )
+        elif case == "deleted":
+            db.exec_driver_sql(
+                "UPDATE memory_records SET deleted_at=?,deleted_by_subject_id=?,"
+                "deleted_proposal_id=? WHERE memory_id=?",
+                (
+                    utc_storage(h.clock.now()),
+                    str(h.context.principal.subject_id),
+                    str(uuid4()),
+                    str(memory_id),
+                ),
+            )
+        elif case in {"future_created", "future_updated"}:
+            assignments = (
+                "created_at=?,updated_at=?" if case == "future_created" else "updated_at=?"
+            )
+            future = utc_storage(h.clock.now() + timedelta(seconds=10))
+            db.exec_driver_sql(
+                f"UPDATE memory_records SET {assignments} WHERE memory_id=?",
+                (future, future, str(memory_id))
+                if case == "future_created"
+                else (future, str(memory_id)),
+            )
+        else:
+            db.exec_driver_sql(
+                "DELETE FROM memory_record_child_authorities WHERE memory_id=?", (str(memory_id),)
+            )
+            db.exec_driver_sql(
+                "UPDATE memory_records SET kind='working' WHERE memory_id=?", (str(memory_id),)
+            )
+    reader = _reader(h)
+    with _observe_reads(h) as observed:
+        listed = await reader.memories(h.context, MemoryFilter(profile_id=h.child_id))
+        with pytest.raises(PermissionError):
+            await reader.memory(h.context, _handle(h, memory_id))
+    assert listed.items == () and listed.next_cursor is None
+    assert observed.body_selects == observed.writes == []
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("case", ("signature", "signed_metadata", "receipt_hmac"))
+async def test_corrupt_child_evidence_is_unavailable_not_opaque(owner_memory_reader_runtime, case):
+    h, memory_id = owner_memory_reader_runtime
+    with h.database.engine.begin() as db:
+        if case == "signature":
+            db.exec_driver_sql("DROP TRIGGER memory_record_child_authorities_no_update")
+            db.exec_driver_sql(
+                "UPDATE memory_record_child_authorities SET "
+                "commitment_json=json_set(commitment_json,'$.key_id','substituted-key') "
+                "WHERE memory_id=?",
+                (str(memory_id),),
+            )
+        elif case == "signed_metadata":
+            db.exec_driver_sql(
+                "UPDATE memory_records SET audience='household_all' WHERE memory_id=?",
+                (str(memory_id),),
+            )
+        else:
+            db.exec_driver_sql(
+                "UPDATE consent_receipts SET receipt_hmac=? WHERE id=?",
+                (b"x" * 32, str(h.consent.id)),
+            )
+    reader = _reader(h)
+    with _observe_reads(h) as observed:
+        with pytest.raises(PermissionError):
+            await reader.memory(h.context, _handle(h, memory_id))
+        with pytest.raises(PermissionError):
+            await reader.memories(h.context, MemoryFilter(profile_id=h.child_id))
+    assert observed.body_selects == observed.writes == []
+
+
+@pytest.mark.asyncio
+async def test_expiry_before_creation_fails_without_repair_or_silent_omission(
+    owner_memory_reader_runtime,
+):
+    h, _child_id = owner_memory_reader_runtime
+    memory_id = await _create_adult_content(
+        h, _content_cases(h)["preference"], valid_until=h.clock.now() - timedelta(seconds=1)
+    )
+    reader = _reader(h)
+    with _observe_reads(h) as observed:
+        with pytest.raises(PermissionError):
+            await reader.memory(h.context, _handle(h, memory_id, h.context.principal.subject_id))
+        with pytest.raises(PermissionError):
+            await reader.memories(
+                h.context, MemoryFilter(profile_id=h.context.principal.subject_id)
+            )
+    assert len(observed.body_selects) <= 1 and observed.writes == []
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "case", ("participant_uuid", "policy_float", "strength_bool", "content_kind")
+)
+async def test_invalid_stored_body_types_fail_detail_but_never_poison_metadata_list(
+    owner_memory_reader_runtime, case
+):
+    h, _child_id = owner_memory_reader_runtime
+    kind = {
+        "participant_uuid": "episodic",
+        "policy_float": "policy",
+        "strength_bool": "preference",
+        "content_kind": "preference",
+    }[case]
+    content = _content_cases(h)[kind]
+    memory_id = await _create_adult_content(h, content)
+    payload = content.model_dump(mode="json")
+    if case == "participant_uuid":
+        payload["participant_ids"] = ["not-a-uuid"]
+    elif case == "policy_float":
+        payload["value"] = 1.5
+    elif case == "strength_bool":
+        payload["strength_micros"] = True
+    else:
+        payload["kind"] = "unknown"
+    with h.database.engine.begin() as db:
+        db.exec_driver_sql(
+            "UPDATE memory_records SET content_json=? WHERE memory_id=?",
+            (json.dumps(payload), str(memory_id)),
+        )
+    reader = _reader(h)
+    with _observe_reads(h) as observed:
+        listed = await reader.memories(
+            h.context, MemoryFilter(profile_id=h.context.principal.subject_id)
+        )
+    assert len(listed.items) == 1 and listed.items[0].projection_kind == "opaque_admin"
+    assert observed.body_selects == observed.writes == []
+    with _observe_reads(h) as observed, pytest.raises(PermissionError):
+        await reader.memory(h.context, _handle(h, memory_id, h.context.principal.subject_id))
+    assert len(observed.body_selects) == 1 and observed.writes == []
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "field,value",
+    (
+        ("memory_id", "not-a-uuid"),
+        ("created_at", "2026-09-05 12:00:00"),
+        ("updated_at", "2026-09-05T12:00:00+00:00"),
+    ),
+)
+async def test_scalar_metadata_storage_is_strictly_reconstructed(
+    owner_memory_reader_runtime, field, value
+):
+    h, _child_id = owner_memory_reader_runtime
+    memory_id = await _create_adult_content(h, _content_cases(h)["preference"])
+    with h.database.engine.begin() as db:
+        # Exercise reader reconstruction of damaged storage beyond schema checks.
+        db.exec_driver_sql("PRAGMA ignore_check_constraints=ON")
+        try:
+            db.exec_driver_sql(
+                f"UPDATE memory_records SET {field}=? WHERE memory_id=?", (value, str(memory_id))
+            )
+        finally:
+            db.exec_driver_sql("PRAGMA ignore_check_constraints=OFF")
+    reader = _reader(h)
+    with _observe_reads(h) as observed, pytest.raises(PermissionError):
+        await reader.memories(h.context, MemoryFilter(profile_id=h.context.principal.subject_id))
+    assert observed.body_selects == observed.writes == []
+
+
+@pytest.mark.asyncio
+async def test_cross_household_profile_and_handle_never_reveal_body(owner_memory_reader_runtime):
+    h, _child_id = owner_memory_reader_runtime
+    household_id, subject_id = uuid4(), uuid4()
+    with h.database.engine.begin() as db:
+        db.exec_driver_sql(
+            "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
+            "VALUES(?,?,?,?)",
+            (
+                str(household_id),
+                b"synthetic other household",
+                "Asia/Singapore",
+                utc_storage(h.clock.now()),
+            ),
+        )
+        _insert_lifecycle_subject(db, household_id=household_id, subject_id=subject_id)
+    record = await SqlMemoryRepository(h.factory, h.clock).create(
+        ApprovedMemory(
+            memory_id=uuid4(),
+            household_id=household_id,
+            subject_id=subject_id,
+            content=_content_cases(h)["preference"],
+            audience=MemoryAudience.SUBJECT_PRIVATE,
+            sensitivity=Sensitivity.PERSONAL,
+            approved_proposal_id=uuid4(),
+            source_receipt_ids=(uuid4(),),
+            valid_until=None,
+        )
+    )
+    reader = _reader(h)
+    with _observe_reads(h) as observed:
+        result = await reader.memories(h.context, MemoryFilter(profile_id=subject_id))
+        with pytest.raises(PermissionError):
+            await reader.memory(h.context, _handle(h, record.memory_id, subject_id))
+    assert result.items == () and result.next_cursor is None
+    assert observed.body_selects == observed.writes == []
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("case", ("subject", "version", "plaintext", "tampered", "type"))
+async def test_detail_requires_authenticated_exact_handle_target(owner_memory_reader_runtime, case):
+    h, memory_id = owner_memory_reader_runtime
+    target = MemoryHandleTarget(
+        memory_id, uuid4() if case == "subject" else h.child_id, 2 if case == "version" else 1
+    )
+    handle = _tokens(h).seal_memory(h.context, target)
+    if case == "plaintext":
+        handle = str(memory_id)
+    elif case == "tampered":
+        handle = handle[:-1] + ("A" if handle[-1] != "A" else "B")
+    elif case == "type":
+        handle = handle.encode()
+    reader = _reader(h)
+    with _observe_reads(h) as observed, pytest.raises(PermissionError):
+        await reader.memory(h.context, handle)
+    assert observed.body_selects == observed.writes == []

## tests/integration/storage/test_owner_memory_read_races.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/tests/integration/storage/test_owner_memory_read_races.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_memory_read_races.py
index e69de29..6b199bb 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/tests/integration/storage/test_owner_memory_read_races.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_memory_read_races.py
@@ -0,0 +1,719 @@
+from __future__ import annotations
+
+import inspect
+import json
+from datetime import timedelta
+from types import SimpleNamespace
+from uuid import uuid4
+
+import pytest
+from tuntun_contracts.memory import MemoryReadContext
+from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
+from tuntun_core.adapters.sqlcipher.local_memory import LocalMemoryQueryService
+from tuntun_core.api.identity_memory_dtos import MemoryFilter
+from tuntun_core.domain.profile import ConsentPurpose
+from tuntun_core.services.actions.proposals import ActionProposalService
+from tuntun_core.services.storage_time import utc_storage
+
+from tests.integration.memory.test_owner_memory_projection import _resign_receipt
+from tests.integration.storage import test_child_trial_consent as consent_support
+from tests.integration.storage.test_owner_memory_mutations import _owner_memory_runtime
+from tests.integration.storage.test_owner_memory_snapshots import _stage_direct_deletes
+from tests.integration.storage.test_owner_memory_views import (
+    _approve_prepared,
+    _content_cases,
+    _create_adult_content,
+    _handle,
+    _observe_reads,
+    _pending_runtime,
+    _reader,
+    _renew_synthetic_owner_session,
+    _seed_successor_owner,
+    owner_memory_reader_runtime,
+)
+
+__all__ = ["owner_memory_reader_runtime"]
+
+
+def _after_phase(monkeypatch, phase, change):
+    """Inject a committed change after a real reader transaction fully closes."""
+    original = AsyncUnitOfWork.__aexit__
+    completed = []
+    injecting = False
+
+    async def after(self, exc_type, exc, traceback):
+        nonlocal injecting
+        result = await original(self, exc_type, exc, traceback)
+        if injecting:
+            return result
+        completed.append(self)
+        if len(completed) == phase:
+            injecting = True
+            try:
+                changed = change()
+                if inspect.isawaitable(changed):
+                    await changed
+            finally:
+                injecting = False
+        return result
+
+    monkeypatch.setattr(AsyncUnitOfWork, "__aexit__", after)
+    return completed
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("operation,phase", (("detail", 1), ("detail", 2), ("list", 1)))
+@pytest.mark.parametrize(
+    "change",
+    (
+        "session",
+        "session_version",
+        "owner",
+        "owner_handover",
+        "subject",
+        "subject_revoked",
+        "subject_generation",
+        "guardian_generation",
+        "signed_corruption",
+        "version",
+        "delete",
+    ),
+)
+async def test_detail_rechecks_committed_authority_and_exact_row_between_phases(
+    owner_memory_reader_runtime, monkeypatch, operation, phase, change
+):
+    h, memory_id = owner_memory_reader_runtime
+    reader, handle = _reader(h), _handle(h, memory_id)
+    if change == "signed_corruption":
+        # Private damaged-storage test: permit corruption of the real binding.
+        with h.database.engine.begin() as db:
+            db.exec_driver_sql("DROP TRIGGER memory_record_child_authorities_no_update")
+    changes = {
+        "session": (
+            "UPDATE admin_sessions SET revoked_at=? WHERE id=?",
+            (utc_storage(h.clock.now()), str(h.context.principal.admin_session_id)),
+        ),
+        "session_version": (
+            "UPDATE admin_sessions SET session_version=2 WHERE id=?",
+            (str(h.context.principal.admin_session_id),),
+        ),
+        "owner": (
+            "UPDATE current_owner_authority SET owner_generation=2 WHERE household_id=?",
+            (str(h.context.principal.household_id),),
+        ),
+        "subject": ("UPDATE subjects SET active=0 WHERE id=?", (str(h.child_id),)),
+        "subject_revoked": (
+            "UPDATE subjects SET active=0,revoked_at=? WHERE id=?",
+            (utc_storage(h.clock.now()), str(h.child_id)),
+        ),
+        "subject_generation": (
+            "UPDATE subjects SET authority_generation=2 WHERE id=?",
+            (str(h.child_id),),
+        ),
+        "guardian_generation": (
+            "UPDATE subjects SET guardian_generation=2 WHERE id=?",
+            (str(h.child_id),),
+        ),
+        "signed_corruption": (
+            "UPDATE memory_record_child_authorities SET "
+            "commitment_json=json_set(commitment_json,'$.key_id','substituted-key') "
+            "WHERE memory_id=?",
+            (str(memory_id),),
+        ),
+        "version": ("UPDATE memory_records SET version=2 WHERE memory_id=?", (str(memory_id),)),
+        "delete": (
+            "UPDATE memory_records SET deleted_at=?,deleted_by_subject_id=?,"
+            "deleted_proposal_id=? WHERE memory_id=?",
+            (
+                utc_storage(h.clock.now()),
+                str(h.context.principal.subject_id),
+                str(uuid4()),
+                str(memory_id),
+            ),
+        ),
+    }
+
+    def mutate():
+        if change == "owner_handover":
+            _seed_successor_owner(h)
+            return
+        with h.database.engine.begin() as db:
+            db.exec_driver_sql(*changes[change])
+
+    completed = _after_phase(monkeypatch, phase, mutate)
+    with _observe_reads(h) as observed, pytest.raises(PermissionError) as failure:
+        if operation == "detail":
+            await reader.memory(h.context, handle)
+        else:
+            await reader.memories(h.context, MemoryFilter(profile_id=h.child_id))
+    assert len(completed) >= phase + 1, repr(failure.value.__cause__)
+    assert observed.rollbacks == len(completed)
+    assert len(observed.body_selects) == (0 if phase == 1 else 1)
+    # The injection itself is the only permitted write; read phases never refresh.
+    assert len(observed.writes) > 1 if change == "owner_handover" else len(observed.writes) == 1
+
+
+@pytest.mark.asyncio
+async def test_list_final_selection_reconsiders_previously_hidden_candidate(
+    owner_memory_reader_runtime, monkeypatch
+):
+    h, _memory_id = owner_memory_reader_runtime
+    reader = _reader(h)
+    with h.database.engine.begin() as db:
+        db.exec_driver_sql("UPDATE subjects SET active=0 WHERE id=?", (str(h.child_id),))
+
+    def restore():
+        with h.database.engine.begin() as db:
+            db.exec_driver_sql("UPDATE subjects SET active=1 WHERE id=?", (str(h.child_id),))
+
+    completed = _after_phase(monkeypatch, 1, restore)
+    with _observe_reads(h) as observed, pytest.raises(PermissionError):
+        await reader.memories(h.context, MemoryFilter(profile_id=h.child_id))
+    assert len(completed) == 2
+    assert observed.body_selects == []
+    assert len(observed.writes) == 1
+
+
+def _temporal_adult_record(h, case):
+    now, memory_id = h.clock.now(), uuid4()
+    created = now + timedelta(seconds=1) if case == "future_none" else now - timedelta(days=1)
+    updated = now + timedelta(seconds=1) if case == "future_updated" else created
+    expiry = now + timedelta(seconds=1) if case == "expiry_nonmatching" else None
+    with h.database.engine.begin() as db:
+        db.exec_driver_sql(
+            "INSERT INTO memory_records (memory_id,household_id,subject_id,version,kind,audience,"
+            "sensitivity,content_json,approved_proposal_id,source_receipt_ids_json,valid_until,"
+            "created_at,updated_at) "
+            "VALUES(?,?,?,1,'preference','subject_private','personal',?,?,'[]',?,?,?)",
+            (
+                str(memory_id),
+                str(h.context.principal.household_id),
+                str(h.context.principal.subject_id),
+                json.dumps(
+                    {
+                        "kind": "preference",
+                        "category": "voice",
+                        "key": "length",
+                        "value": "complete",
+                        "strength_micros": 1000000,
+                    }
+                ),
+                str(uuid4()),
+                None if expiry is None else utc_storage(expiry),
+                utc_storage(created),
+                utc_storage(updated),
+            ),
+        )
+    return memory_id
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("case", ("future_none", "future_updated", "expiry_nonmatching"))
+async def test_final_scan_tracks_time_boundaries_of_none_and_nonmatching_rows(
+    owner_memory_reader_runtime, monkeypatch, case
+):
+    h, _child_memory_id = owner_memory_reader_runtime
+    memory_id = _temporal_adult_record(h, case)
+    reader = _reader(h)
+    original = LocalMemoryQueryService.authorize_metadata_in_uow
+    observed_target = []
+    start = h.clock.now()
+
+    async def cross_time(self, uow, metadata, context, *, purpose, now):
+        decision = await original(self, uow, metadata, context, purpose=purpose, now=now)
+        if metadata.memory_id == memory_id:
+            observed_target.append(decision)
+            if len(observed_target) == 2:
+                monkeypatch.setattr(h.clock, "now", lambda: start + timedelta(seconds=2))
+        return decision
+
+    monkeypatch.setattr(LocalMemoryQueryService, "authorize_metadata_in_uow", cross_time)
+    filters = MemoryFilter(
+        profile_id=h.context.principal.subject_id,
+        states=("expired",) if case == "expiry_nonmatching" else (),
+    )
+    with _observe_reads(h) as observed, pytest.raises(PermissionError):
+        await reader.memories(h.context, filters)
+    assert len(observed_target) == 2
+    assert observed.body_selects == observed.writes == []
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("change", ("lookahead_version", "lookahead_delete", "lookahead_pending"))
+async def test_list_final_selection_compares_eligible_lookahead(
+    owner_memory_reader_runtime, monkeypatch, change
+):
+    h, _child_memory_id = owner_memory_reader_runtime
+    ids = tuple(
+        sorted(
+            [await _create_adult_content(h, _content_cases(h)["preference"]) for _ in range(3)],
+            key=str,
+        )
+    )
+    proposal_id = uuid4()
+    if change == "lookahead_pending":
+        await _stage_direct_deletes(
+            h, ids[1], proposal_ids=(proposal_id,), target_subject_id=h.context.principal.subject_id
+        )
+        with h.database.engine.begin() as db:
+            db.exec_driver_sql(
+                "UPDATE action_proposals SET status='expired' WHERE id=?", (str(proposal_id),)
+            )
+    reader = _reader(h)
+
+    def mutate():
+        with h.database.engine.begin() as db:
+            if change == "lookahead_version":
+                db.exec_driver_sql(
+                    "UPDATE memory_records SET version=2 WHERE memory_id=?", (str(ids[1]),)
+                )
+            elif change == "lookahead_delete":
+                db.exec_driver_sql(
+                    "UPDATE memory_records SET deleted_at=?,deleted_by_subject_id=?,"
+                    "deleted_proposal_id=? WHERE memory_id=?",
+                    (
+                        utc_storage(h.clock.now()),
+                        str(h.context.principal.subject_id),
+                        str(uuid4()),
+                        str(ids[1]),
+                    ),
+                )
+            else:
+                db.exec_driver_sql(
+                    "UPDATE action_proposals SET status='pending' WHERE id=?", (str(proposal_id),)
+                )
+
+    completed = _after_phase(monkeypatch, 1, mutate)
+    with _observe_reads(h) as observed, pytest.raises(PermissionError):
+        await reader.memories(
+            h.context, MemoryFilter(profile_id=h.context.principal.subject_id, limit=1)
+        )
+    assert len(completed) == 2
+    assert observed.body_selects == [] and len(observed.writes) == 1
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("phase", (1, 2))
+@pytest.mark.parametrize("change", ("create", "count", "erasure"))
+async def test_detail_final_snapshot_compares_exact_pending_facts(
+    migrated_database, monkeypatch, phase, change
+):
+    async with _pending_runtime(migrated_database, 2 if change == "count" else 1) as (
+        h,
+        memory_id,
+        proposal_ids,
+    ):
+        if change == "create":
+            with h.database.engine.begin() as db:
+                db.exec_driver_sql(
+                    "UPDATE action_proposals SET status='expired' WHERE id=?",
+                    (str(proposal_ids[0]),),
+                )
+        reader, handle = _reader(h), _handle(h, memory_id)
+
+        def mutate():
+            with h.database.engine.begin() as db:
+                db.exec_driver_sql(
+                    "UPDATE action_proposals SET status=? WHERE id=?",
+                    ("pending" if change == "create" else "expired", str(proposal_ids[0])),
+                )
+
+        completed = _after_phase(monkeypatch, phase, mutate)
+        with _observe_reads(h) as observed, pytest.raises(PermissionError):
+            await reader.memory(h.context, handle)
+        assert len(completed) >= phase + 1
+        assert len(observed.body_selects) <= 1
+        assert len(observed.writes) == 1
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("change", ("create", "count", "erasure"))
+async def test_list_final_selection_compares_exact_pending_facts(
+    migrated_database, monkeypatch, change
+):
+    async with _pending_runtime(migrated_database, 2 if change == "count" else 1) as (
+        h,
+        _memory_id,
+        proposal_ids,
+    ):
+        if change == "create":
+            with h.database.engine.begin() as db:
+                db.exec_driver_sql(
+                    "UPDATE action_proposals SET status='expired' WHERE id=?",
+                    (str(proposal_ids[0]),),
+                )
+        reader = _reader(h)
+
+        def mutate():
+            with h.database.engine.begin() as db:
+                db.exec_driver_sql(
+                    "UPDATE action_proposals SET status=? WHERE id=?",
+                    ("pending" if change == "create" else "expired", str(proposal_ids[0])),
+                )
+
+        completed = _after_phase(monkeypatch, 1, mutate)
+        with _observe_reads(h) as observed, pytest.raises(PermissionError):
+            await reader.memories(h.context, MemoryFilter(profile_id=h.child_id))
+        assert len(completed) == 2
+        assert observed.body_selects == [] and len(observed.writes) == 1
+
+
+async def _change_opaque_child_authority(h, change):
+    if change in {"receipt", "revoke"}:
+        later = h.clock.now() + timedelta(seconds=1)
+        h.clock.now = lambda: later
+        if change == "revoke":
+            command = consent_support._runtime_revoke_command(
+                h.keys,
+                household_id=h.context.principal.household_id,
+                guardian_id=h.consent.guardian_id,
+                child_id=h.child_id,
+                current=h.consent,
+            )
+            receipt = await h.identity.identity_services.consents.revoke(
+                command, consent_support._runtime_auth(command, later)
+            )
+            assert not receipt.granted
+            return
+        command = consent_support._runtime_grant_command(
+            h.keys,
+            household_id=h.context.principal.household_id,
+            guardian_id=h.consent.guardian_id,
+            child_id=h.child_id,
+            purpose=ConsentPurpose.CHILD_DURABLE_MEMORY,
+            expected_latest_receipt_id=h.consent.id,
+        )
+        receipt = await h.identity.identity_services.consents.grant(
+            command, consent_support._runtime_auth(command, later)
+        )
+        assert receipt.id != h.consent.id
+        assert (
+            await h.identity.identity_services.consents.require_current(
+                h.child_id, ConsentPurpose.CHILD_DURABLE_MEMORY, later
+            )
+            == receipt
+        )
+        return
+    with h.database.engine.begin() as db:
+        if change == "subject_generation":
+            db.exec_driver_sql(
+                "UPDATE subjects SET authority_generation=2 WHERE id=?", (str(h.child_id),)
+            )
+        elif change == "guardian_generation":
+            db.exec_driver_sql(
+                "UPDATE subjects SET guardian_generation=2 WHERE id=?", (str(h.child_id),)
+            )
+        elif change == "guardian":
+            db.exec_driver_sql(
+                "UPDATE subjects SET guardian_id=?,guardian_generation=2 WHERE id=?",
+                (str(h.context.principal.subject_id), str(h.child_id)),
+            )
+        else:
+            assert change == "adult_class"
+            db.exec_driver_sql(
+                "UPDATE subjects SET profile_class='adult',guardian_id=NULL,"
+                "guardian_generation=0,authority_generation=2 WHERE id=?",
+                (str(h.child_id),),
+            )
+
+
+async def _canonical_decision(h, memory_id):
+    async with h.factory() as uow:
+        metadata = await h.actions.memory_queries.load_metadata_in_uow(uow, memory_id)
+        result = await h.actions.memory_queries.authorize_metadata_in_uow(
+            uow,
+            metadata,
+            MemoryReadContext(
+                household_id=h.context.principal.household_id,
+                actor_subject_id=h.context.principal.subject_id,
+            ),
+            purpose="owner_browser",
+            now=h.clock.now(),
+        )
+        await uow.rollback()
+        return result
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "change",
+    ("receipt", "revoke", "subject_generation", "guardian_generation", "guardian", "adult_class"),
+)
+async def test_fixture_proves_authority_change_preserves_opaque_visibility(
+    migrated_database, change
+):
+    async with _owner_memory_runtime(migrated_database) as h:
+        memory_id = await _approve_prepared(h)
+        _seed_successor_owner(h)
+        before = await _canonical_decision(h, memory_id)
+        assert before.visibility == "opaque" and before.consent.state == "current"
+        await _change_opaque_child_authority(h, change)
+        after = await _canonical_decision(h, memory_id)
+        assert after.visibility == "opaque" and after.consent.state == "blocked"
+        assert after != before
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("operation", ("detail", "list"))
+@pytest.mark.parametrize(
+    "change",
+    ("receipt", "revoke", "subject_generation", "guardian_generation", "guardian", "adult_class"),
+)
+async def test_final_snapshot_rejects_changed_authority_with_same_visibility(
+    migrated_database, monkeypatch, operation, change
+):
+    async with _owner_memory_runtime(migrated_database) as h:
+        memory_id = await _approve_prepared(h)
+        _seed_successor_owner(h)
+        reader, handle = _reader(h), _handle(h, memory_id)
+        before = await _canonical_decision(h, memory_id)
+        assert before.visibility == "opaque" and before.consent.state == "current"
+        completed = _after_phase(monkeypatch, 1, lambda: _change_opaque_child_authority(h, change))
+        with _observe_reads(h) as observed, pytest.raises(PermissionError):
+            if operation == "detail":
+                await reader.memory(h.context, handle)
+            else:
+                await reader.memories(h.context, MemoryFilter(profile_id=h.child_id))
+        assert len(completed) == 2 and observed.body_selects == []
+        assert observed.writes  # Only the explicit committed authority mutation.
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("phase", (1, 2))
+@pytest.mark.parametrize("expiry", ("idle_expires_at", "absolute_expires_at"))
+async def test_detail_session_expiry_between_phases_is_uniform_unavailable(
+    owner_memory_reader_runtime, monkeypatch, phase, expiry
+):
+    h, memory_id = owner_memory_reader_runtime
+    reader, handle = _reader(h), _handle(h, memory_id)
+    boundary = getattr(h.context.principal, expiry)
+    completed = _after_phase(
+        monkeypatch, phase, lambda: monkeypatch.setattr(h.clock, "now", lambda: boundary)
+    )
+    with _observe_reads(h) as observed, pytest.raises(PermissionError):
+        await reader.memory(h.context, handle)
+    assert len(completed) == phase + 1
+    assert len(observed.body_selects) == (0 if phase == 1 else 1)
+    assert observed.writes == []
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("expiry", ("idle_expires_at", "absolute_expires_at"))
+async def test_final_detail_rechecks_fresh_clock_after_last_authority_await(
+    owner_memory_reader_runtime, monkeypatch, expiry
+):
+    h, memory_id = owner_memory_reader_runtime
+    reader, handle = _reader(h), _handle(h, memory_id)
+    authority_type = type(h.owner.auth.sessions)
+    original = authority_type.require_current_in_uow
+    phases, calls, changed = [], {}, []
+
+    async def advance_after_real_authority(self, uow, context, now):
+        result = await original(self, uow, context, now)
+        if uow not in phases:
+            phases.append(uow)
+        calls[uow] = calls.get(uow, 0) + 1
+        if len(phases) == 3 and calls[uow] == 2:
+            boundary = getattr(context.principal, expiry)
+            monkeypatch.setattr(h.clock, "now", lambda: boundary)
+            changed.append(True)
+        return result
+
+    monkeypatch.setattr(authority_type, "require_current_in_uow", advance_after_real_authority)
+    with _observe_reads(h) as observed, pytest.raises(PermissionError):
+        await reader.memory(h.context, handle)
+    assert changed == [True] and len(phases) == 3
+    assert len(observed.body_selects) == 1 and observed.writes == []
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("phase", (1, 3))
+@pytest.mark.parametrize(
+    "field,value", (("owner_generation", True), ("profile_version", 0), ("session_version", 1.0))
+)
+async def test_detail_revalidates_actual_context_after_authority_await(
+    owner_memory_reader_runtime, monkeypatch, phase, field, value
+):
+    h, memory_id = owner_memory_reader_runtime
+    reader, handle = _reader(h), _handle(h, memory_id)
+    authority_type = type(h.owner.auth.sessions)
+    original = authority_type.require_current_in_uow
+    phases, changed = [], []
+
+    async def mutate_after_real_authority(self, uow, context, now):
+        result = await original(self, uow, context, now)
+        if uow not in phases:
+            phases.append(uow)
+        if len(phases) == phase and not changed:
+            object.__setattr__(result.principal, field, value)
+            changed.append(True)
+        return result
+
+    monkeypatch.setattr(authority_type, "require_current_in_uow", mutate_after_real_authority)
+    with _observe_reads(h) as observed, pytest.raises(PermissionError):
+        await reader.memory(h.context, handle)
+    assert changed == [True]
+    assert len(observed.body_selects) == (0 if phase == 1 else 1)
+    assert observed.writes == []
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("operation", ("detail", "list"))
+@pytest.mark.parametrize("case", ("expiry", "future_creation"))
+async def test_final_phase_captures_pending_temporal_boundaries_after_actual_reload(
+    owner_memory_reader_runtime, monkeypatch, operation, case
+):
+    h, memory_id = owner_memory_reader_runtime
+    proposal_id, start = uuid4(), h.clock.now()
+    await _stage_direct_deletes(
+        h,
+        memory_id,
+        proposal_ids=(proposal_id,),
+        expires_in=timedelta(seconds=1 if case == "expiry" else 30),
+    )
+    if case == "future_creation":
+        with h.database.engine.begin() as db:
+            db.exec_driver_sql(
+                "UPDATE action_proposals SET created_at=? WHERE id=?",
+                (utc_storage(start + timedelta(seconds=1)), str(proposal_id)),
+            )
+    reader, handle = _reader(h), _handle(h, memory_id)
+    original = ActionProposalService.reload_validated_in_uow
+    reloads = []
+
+    async def cross_after_authenticated_envelope(self, uow, target_id):
+        result = await original(self, uow, target_id)
+        if target_id == proposal_id:
+            reloads.append(result)
+            if len(reloads) == 2:
+                monkeypatch.setattr(h.clock, "now", lambda: start + timedelta(seconds=2))
+        return result
+
+    monkeypatch.setattr(
+        ActionProposalService, "reload_validated_in_uow", cross_after_authenticated_envelope
+    )
+    with _observe_reads(h) as observed, pytest.raises(PermissionError):
+        if operation == "detail":
+            await reader.memory(h.context, handle)
+        else:
+            # The future creation currently fails this projected state filter.
+            await reader.memories(
+                h.context, MemoryFilter(profile_id=h.child_id, states=("pending_delete",))
+            )
+    assert len(reloads) == 2
+    assert len(observed.body_selects) == (1 if operation == "detail" else 0)
+    assert observed.writes == []
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("phase", (1, 2))
+async def test_list_rechecks_session_window_after_each_selection(
+    owner_memory_reader_runtime, monkeypatch, phase
+):
+    h, _memory_id = owner_memory_reader_runtime
+    reader = _reader(h)
+    authority_type = type(h.owner.auth.sessions)
+    original = authority_type.require_current_in_uow
+    phases, calls, crossed = [], {}, []
+
+    async def expire_after_real_authority(self, uow, context, now):
+        result = await original(self, uow, context, now)
+        if uow not in phases:
+            phases.append(uow)
+        calls[uow] = calls.get(uow, 0) + 1
+        if len(phases) == phase and calls[uow] == 2:
+            monkeypatch.setattr(h.clock, "now", lambda: context.principal.idle_expires_at)
+            crossed.append(True)
+        return result
+
+    monkeypatch.setattr(authority_type, "require_current_in_uow", expire_after_real_authority)
+    with _observe_reads(h) as observed, pytest.raises(PermissionError):
+        await reader.memories(h.context, MemoryFilter(profile_id=h.child_id))
+    assert crossed == [True] and len(phases) == phase
+    assert observed.body_selects == observed.writes == []
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("operation", ("detail", "list"))
+@pytest.mark.parametrize("case", ("expiry", "future_creation"))
+async def test_final_phase_consumes_exact_consent_time_boundary(
+    owner_memory_reader_runtime, monkeypatch, operation, case
+):
+    h, memory_id = owner_memory_reader_runtime
+    if case == "expiry":
+        start = h.consent.expires_at - timedelta(seconds=1)
+        _renew_synthetic_owner_session(h, start)
+    else:
+        start = h.clock.now()
+        future = start + timedelta(seconds=1)
+        # Keep the real writer's child binding unchanged; the canonical fixture
+        # authenticates only the synthetic receipt's changed temporal fields.
+        _resign_receipt(
+            SimpleNamespace(
+                engine=h.database.engine,
+                household_id=h.context.principal.household_id,
+                child_id=h.child_id,
+                guardian_id=h.consent.guardian_id,
+                current_consent_id=h.consent.id,
+            ),
+            created_at=future,
+            expires_at=h.consent.expires_at,
+        )
+    decision = await _canonical_decision(h, memory_id)
+    assert decision.visibility == ("body" if case == "expiry" else "opaque")
+    assert decision.consent.state == ("current" if case == "expiry" else "blocked")
+    assert decision.next_change_at == start + timedelta(seconds=1)
+    reader, handle = _reader(h), _handle(h, memory_id)
+    original = LocalMemoryQueryService.authorize_metadata_in_uow
+    decisions = []
+
+    async def cross_after_real_consent(self, uow, metadata, context, *, purpose, now):
+        result = await original(self, uow, metadata, context, purpose=purpose, now=now)
+        if metadata.memory_id == memory_id:
+            decisions.append(result)
+            if len(decisions) == (3 if operation == "detail" and case == "expiry" else 2):
+                monkeypatch.setattr(h.clock, "now", lambda: start + timedelta(seconds=2))
+        return result
+
+    monkeypatch.setattr(
+        LocalMemoryQueryService, "authorize_metadata_in_uow", cross_after_real_consent
+    )
+    with _observe_reads(h) as observed, pytest.raises(PermissionError):
+        if operation == "detail":
+            await reader.memory(h.context, handle)
+        else:
+            # This row currently fails the filter, then crosses into eligibility.
+            await reader.memories(
+                h.context,
+                MemoryFilter(
+                    profile_id=h.child_id,
+                    consent_health=("blocked" if case == "expiry" else "current",),
+                ),
+            )
+    assert len(decisions) == (3 if operation == "detail" and case == "expiry" else 2)
+    assert len(observed.body_selects) == (1 if operation == "detail" and case == "expiry" else 0)
+    assert observed.writes == []
+
+
+@pytest.mark.asyncio
+async def test_interrupted_selection_never_returns_accumulated_partial_page(
+    owner_memory_reader_runtime, monkeypatch
+):
+    h, _child_id = owner_memory_reader_runtime
+    await _create_adult_content(h, _content_cases(h)["preference"])
+    reader = _reader(h)
+    original = LocalMemoryQueryService.authorize_metadata_in_uow
+    assessed = []
+
+    async def interrupted(self, uow, metadata, context, *, purpose, now):
+        decision = await original(self, uow, metadata, context, purpose=purpose, now=now)
+        assessed.append(decision)
+        if len(assessed) == 2:
+            raise RuntimeError("synthetic selection budget interrupted")
+        return decision
+
+    monkeypatch.setattr(LocalMemoryQueryService, "authorize_metadata_in_uow", interrupted)
+    with _observe_reads(h) as observed, pytest.raises(PermissionError):
+        await reader.memories(h.context, MemoryFilter())
+    assert len(assessed) == 2 and observed.rollbacks == 1
+    assert observed.body_selects == observed.writes == []
