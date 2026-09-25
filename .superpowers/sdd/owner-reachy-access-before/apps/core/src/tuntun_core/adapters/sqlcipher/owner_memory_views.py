"""Current-owner memory projections through the canonical authority, without writes."""

from __future__ import annotations

from dataclasses import dataclass, fields
from datetime import UTC, datetime, timedelta
from functools import partial
from typing import cast
from uuid import UUID

from tuntun_contracts.memory import (
    EpisodicContent,
    MemoryReadContext,
    MemoryRecord,
    PolicyContent,
    PreferenceContent,
    ProceduralContent,
    RelationalContent,
    SemanticContent,
    WorkingContent,
)
from tuntun_contracts.policy import AdminSessionPrincipal
from tuntun_contracts.ports import ClockPort
from tuntun_core.api.identity_memory_dtos import (
    EpisodicMemoryContentView,
    MemoryBodyView,
    MemoryConsentHealthView,
    MemoryContentView,
    MemoryCountImpactView,
    MemoryFilter,
    MemoryLifecycleState,
    MemoryListView,
    MemorySensitivityBand,
    MemoryStorageImpactView,
    MemoryView,
    OpaqueAdminMemoryView,
    PolicyMemoryContentView,
    PreferenceMemoryContentView,
    ProceduralMemoryContentView,
    RelationalMemoryContentView,
    SemanticMemoryContentView,
    WorkingMemoryContentView,
)
from tuntun_core.api.owner_auth import OwnerRequestContext
from tuntun_core.services.actions.proposals import ActionProposalService
from tuntun_core.services.identity.runtime import Task1IdentityKeyBundle
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWork

from .async_unit_of_work import AsyncUnitOfWork, AsyncUnitOfWorkFactory
from .local_memory import LocalMemoryQueryService
from .memory_projection import MemoryProjectionAuthorization, MemoryReadMetadata
from .owner_memory_snapshots import (
    MemoryPendingFacts,
    load_memory_pending_facts_in_uow,
    select_memory_candidate_rows,
)
from .owner_memory_tokens import MemoryHandleTarget, MemoryPageBoundary, OwnerMemoryTokenCipher
from .owner_metadata_views import OwnerMetadataAuthority

_UNAVAILABLE = "owner_memory_read_unavailable"
_BATCH_SIZE = 128
_MAX_INTEGER = 2**53 - 1


def _utc(value: datetime) -> datetime:
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() != timedelta(0):
        raise ValueError("owner memory requires exact UTC time")
    # Also reject datetime representations outside the canonical storage domain.
    if parse_utc_storage(utc_storage(value)) != value:
        raise ValueError("owner memory timestamp cannot round trip")
    return value.astimezone(UTC)


def _earliest(*values: datetime | None) -> datetime | None:
    present = tuple(value for value in values if value is not None)
    return min(present) if present else None


def _guard(boundary: datetime | None, now: datetime) -> None:
    if boundary is not None and boundary <= now:
        raise PermissionError(_UNAVAILABLE)


@dataclass(frozen=True, slots=True)
class _Snapshot:
    decision: MemoryProjectionAuthorization
    pending: MemoryPendingFacts

    @property
    def metadata(self) -> MemoryReadMetadata:
        return self.decision.metadata

    def fingerprint(self) -> tuple[object, ...]:
        # Every canonical decision field participates except observation time.
        return tuple(
            getattr(self.decision, field.name)
            for field in fields(MemoryProjectionAuthorization)
            if field.name != "checked_at"
        ) + (self.pending,)

    def next_change(self) -> datetime | None:
        expiry = self.metadata.valid_until
        return _earliest(
            self.decision.next_change_at,
            self.pending.next_change_at,
            expiry if expiry is not None and expiry > self.decision.checked_at else None,
        )


@dataclass(frozen=True, slots=True)
class _Selection:
    snapshots: tuple[_Snapshot, ...]
    next_change_at: datetime | None
    checked_at: datetime


def _state(snapshot: _Snapshot, now: datetime) -> MemoryLifecycleState:
    if snapshot.pending.pending_erasure:
        return "pending_delete"
    expiry = snapshot.metadata.valid_until
    return "expired" if expiry is not None and expiry <= now else "active"


def _band(metadata: MemoryReadMetadata) -> MemorySensitivityBand:
    if metadata.sensitivity.value in {"public", "household"}:
        return "low"
    return "personal" if metadata.sensitivity.value == "personal" else "high"


def _validate_lifecycle(snapshot: _Snapshot) -> None:
    expiry = snapshot.metadata.valid_until
    if expiry is not None and expiry < snapshot.metadata.created_at:
        raise ValueError("memory expiry precedes creation")


class SqlOwnerMemoryReader:
    def __init__(
        self,
        *,
        household_id: UUID,
        async_uow_factory: AsyncUnitOfWorkFactory,
        clock: ClockPort,
        keys: Task1IdentityKeyBundle,
        authority: OwnerMetadataAuthority,
        memory_queries: LocalMemoryQueryService,
        action_proposals: ActionProposalService,
    ) -> None:
        if (
            type(household_id) is not UUID
            or type(async_uow_factory) is not AsyncUnitOfWorkFactory
            or type(keys) is not Task1IdentityKeyBundle
            or not isinstance(clock, ClockPort)
            or not callable(getattr(authority, "require_current_in_uow", None))
            or type(memory_queries) is not LocalMemoryQueryService
            or type(action_proposals) is not ActionProposalService
        ):
            raise TypeError("owner memory composition is incomplete")
        self._household_id = household_id
        self._factory = async_uow_factory
        self._clock = clock
        self._authority = authority
        self._queries = memory_queries
        self._actions = action_proposals
        self._tokens = OwnerMemoryTokenCipher(
            keys.profile.root_key, source_key_id=keys.profile.key_id, household_id=household_id
        )

    def _now(self) -> datetime:
        return _utc(self._clock.now())

    def _context(self, context: OwnerRequestContext) -> None:
        if (
            type(context) is not OwnerRequestContext
            or type(context.principal) is not AdminSessionPrincipal
        ):
            raise TypeError("owner memory requires exact context")
        principal = context.principal
        validated = AdminSessionPrincipal.model_validate(
            principal.model_dump(mode="python", warnings=False), strict=True
        )
        if validated != principal:
            raise ValueError("owner principal representation changed")
        OwnerRequestContext(
            principal=principal, lan_origin_generation=context.lan_origin_generation
        )
        for value in (principal.admin_session_id, principal.household_id, principal.subject_id):
            if type(value) is not UUID:
                raise TypeError("owner principal UUID must be exact")
        for generation in (
            principal.owner_generation,
            principal.profile_version,
            principal.session_version,
        ):
            if type(generation) is not int or not 1 <= generation <= _MAX_INTEGER:
                raise ValueError("owner principal version must be exact and bounded")
        for timestamp in (
            principal.authenticated_at,
            principal.idle_expires_at,
            principal.absolute_expires_at,
        ):
            _utc(timestamp)
        if principal.household_id != self._household_id:
            raise PermissionError(_UNAVAILABLE)

    def _window(self, context: OwnerRequestContext, now: datetime) -> None:
        self._context(context)
        principal = context.principal
        if (
            not principal.authenticated_at
            <= now
            < min(principal.idle_expires_at, principal.absolute_expires_at)
        ):
            raise PermissionError(_UNAVAILABLE)

    async def _authorize(self, uow: AsyncUnitOfWork, context: OwnerRequestContext) -> datetime:
        now = self._now()
        self._window(context, now)
        current = await self._authority.require_current_in_uow(uow, context, now)
        self._context(context)
        self._context(current)
        if current != context:
            raise PermissionError(_UNAVAILABLE)
        final_now = self._now()
        self._window(current, final_now)
        return final_now

    def _filters(self, filters: MemoryFilter) -> MemoryFilter:
        if type(filters) is not MemoryFilter:
            raise TypeError("owner memory filter must be exact")
        validated = MemoryFilter.model_validate(
            filters.model_dump(mode="python", warnings=False), strict=True
        )
        if validated != filters:
            raise ValueError("owner memory filter representation changed")
        values = validated.model_dump(mode="python")
        for field in ("created_after", "created_before", "review_before", "expires_before"):
            timestamp = values[field]
            if timestamp is not None:
                if type(timestamp) is not datetime or timestamp.tzinfo is None:
                    raise ValueError("owner memory filters require aware instants")
                values[field] = _utc(timestamp.astimezone(UTC))
        return MemoryFilter.model_validate(values, strict=True)

    async def _decision(
        self, uow: AsyncUnitOfWork, context: OwnerRequestContext, metadata: MemoryReadMetadata
    ) -> MemoryProjectionAuthorization:
        metadata.__post_init__()
        read_context = MemoryReadContext(
            household_id=self._household_id, actor_subject_id=context.principal.subject_id
        )
        now = self._now()
        decision = await self._queries.authorize_metadata_in_uow(
            cast(IdentityUnitOfWork, uow), metadata, read_context, purpose="owner_browser", now=now
        )
        if type(decision) is not MemoryProjectionAuthorization:
            raise TypeError("owner memory decision must be exact")
        decision.__post_init__()
        if (
            decision.metadata != metadata
            or decision.context != read_context
            or decision.purpose != "owner_browser"
            or decision.checked_at != now
        ):
            raise PermissionError(_UNAVAILABLE)
        return decision

    async def _pending(
        self, uow: AsyncUnitOfWork, decision: MemoryProjectionAuthorization
    ) -> _Snapshot:
        if decision.visibility not in {"body", "opaque"}:
            raise PermissionError(_UNAVAILABLE)
        pending = await load_memory_pending_facts_in_uow(
            uow, decision.metadata, now=self._now(), action_proposals=self._actions
        )
        if type(pending) is not MemoryPendingFacts:
            raise TypeError("owner memory pending facts must be exact")
        pending.__post_init__()
        snapshot = _Snapshot(decision, pending)
        _validate_lifecycle(snapshot)
        return snapshot

    async def _exact_snapshot(
        self, uow: AsyncUnitOfWork, context: OwnerRequestContext, target: MemoryHandleTarget
    ) -> _Snapshot:
        metadata = await self._queries.load_metadata_in_uow(
            cast(IdentityUnitOfWork, uow), target.memory_id
        )
        if type(metadata) is not MemoryReadMetadata:
            raise PermissionError(_UNAVAILABLE)
        metadata.__post_init__()
        if (metadata.memory_id, metadata.subject_id, metadata.version, metadata.household_id) != (
            target.memory_id,
            target.subject_id,
            target.version,
            self._household_id,
        ):
            raise PermissionError(_UNAVAILABLE)
        return await self._pending(uow, await self._decision(uow, context, metadata))

    async def memory(self, context: OwnerRequestContext, memory_handle: str) -> MemoryView:
        try:
            self._context(context)
            async with self._factory() as uow:
                await self._authorize(uow, context)
                target = self._tokens.open_memory(context, memory_handle)
                initial = await self._exact_snapshot(uow, context, target)
                _guard(initial.next_change(), await self._authorize(uow, context))
                await uow.rollback()
            content: MemoryContentView | None = None
            if initial.decision.visibility == "body":
                async with self._factory() as uow:
                    now = await self._authorize(uow, context)
                    _guard(initial.next_change(), now)
                    record = await self._queries.read_authorized_body_in_uow(
                        cast(IdentityUnitOfWork, uow), initial.decision, now=now
                    )
                    if type(record) is not MemoryRecord:
                        raise PermissionError(_UNAVAILABLE)
                    exact = MemoryRecord.model_validate(
                        record.model_dump(mode="python", warnings=False), strict=True
                    )
                    metadata = initial.metadata
                    if exact != record or (
                        record.memory_id,
                        record.household_id,
                        record.subject_id,
                        record.version,
                        record.audience,
                        record.sensitivity,
                        record.valid_until,
                        record.content.kind,
                    ) != (
                        metadata.memory_id,
                        metadata.household_id,
                        metadata.subject_id,
                        metadata.version,
                        metadata.audience,
                        metadata.sensitivity,
                        metadata.valid_until,
                        metadata.kind.value,
                    ):
                        raise PermissionError(_UNAVAILABLE)
                    content = self._content(context, target, record)
                    _guard(initial.next_change(), await self._authorize(uow, context))
                    await uow.rollback()
            async with self._factory() as uow:
                await self._authorize(uow, context)
                final = await self._exact_snapshot(uow, context, target)
                if final.fingerprint() != initial.fingerprint():
                    raise PermissionError(_UNAVAILABLE)
                now = await self._authorize(uow, context)
                boundary = _earliest(initial.next_change(), final.next_change())
                _guard(boundary, now)
                result = (
                    self._opaque(final, memory_handle, now)
                    if content is None
                    else self._body(final, memory_handle, content, now)
                )
                self._window(context, self._now())
                _guard(boundary, self._now())
                await uow.rollback()
            return result
        except Exception as error:
            raise PermissionError(_UNAVAILABLE) from error

    async def memories(self, context: OwnerRequestContext, filters: MemoryFilter) -> MemoryListView:
        try:
            self._context(context)
            normalized = self._filters(filters)
            # Cursor decoding occurs inside the first session-checked phase.
            first, boundary = await self._select(context, normalized, None, None)
            final, _ = await self._select(context, normalized, boundary, first)
            now = self._now()
            self._window(context, now)
            _guard(_earliest(first.next_change_at, final.next_change_at), now)
            returned = final.snapshots[: normalized.limit]
            items = tuple(
                self._opaque(
                    snapshot, self._tokens.seal_memory(context, self._target(snapshot)), now
                )
                for snapshot in returned
            )
            cursor = None
            if len(final.snapshots) > normalized.limit:
                last = returned[-1].metadata
                cursor = self._tokens.seal_cursor(
                    context, normalized, MemoryPageBoundary(last.created_at, last.memory_id)
                )
            result = MemoryListView(items=items, next_cursor=cursor)
            self._window(context, self._now())
            _guard(_earliest(first.next_change_at, final.next_change_at), self._now())
            return result
        except Exception as error:
            raise PermissionError(_UNAVAILABLE) from error

    async def _select(
        self,
        context: OwnerRequestContext,
        filters: MemoryFilter,
        original_boundary: MemoryPageBoundary | None,
        expected: _Selection | None,
    ) -> tuple[_Selection, MemoryPageBoundary | None]:
        async with self._factory() as uow:
            await self._authorize(uow, context)
            if expected is None and filters.cursor is not None:
                original_boundary = self._tokens.open_cursor(context, filters, filters.cursor)
            boundary = original_boundary
            kept: list[_Snapshot] = []
            count = 0
            earliest: datetime | None = None
            while count <= filters.limit:
                batch = await uow.run_sync(
                    partial(
                        select_memory_candidate_rows,
                        household_id=self._household_id,
                        filters=filters,
                        boundary=boundary,
                        batch_size=_BATCH_SIZE,
                    )
                )
                if type(batch) is not tuple or len(batch) > _BATCH_SIZE:
                    raise TypeError("memory candidate batch must be bounded scalar tuples")
                for row in batch:
                    if (
                        type(row) is not tuple
                        or len(row) != 2
                        or any(type(value) is not str for value in row)
                    ):
                        raise TypeError("memory candidate must be exact text pair")
                    raw_id, raw_time = row
                    memory_id, created_at = UUID(raw_id), parse_utc_storage(raw_time)
                    if str(memory_id) != raw_id or utc_storage(created_at) != raw_time:
                        raise ValueError("memory candidate encoding must be canonical")
                    candidate = MemoryPageBoundary(created_at, memory_id)
                    if boundary is not None and (created_at, raw_id) <= (
                        boundary.created_at,
                        str(boundary.memory_id),
                    ):
                        raise ValueError("memory candidate order did not advance")
                    boundary = candidate
                    metadata = await self._queries.load_metadata_in_uow(
                        cast(IdentityUnitOfWork, uow), memory_id
                    )
                    if type(metadata) is not MemoryReadMetadata:
                        raise PermissionError(_UNAVAILABLE)
                    metadata.__post_init__()
                    if (
                        metadata.memory_id != memory_id
                        or metadata.created_at != created_at
                        or metadata.household_id != self._household_id
                    ):
                        raise PermissionError(_UNAVAILABLE)
                    decision = await self._decision(uow, context, metadata)
                    earliest = _earliest(earliest, decision.next_change_at)
                    if decision.visibility == "none":
                        continue
                    snapshot = await self._pending(uow, decision)
                    earliest = _earliest(earliest, snapshot.next_change())
                    if not self._matches(snapshot, filters, decision.checked_at):
                        continue
                    if expected is None:
                        kept.append(snapshot)
                    elif (
                        count >= len(expected.snapshots)
                        or snapshot.fingerprint() != expected.snapshots[count].fingerprint()
                    ):
                        raise PermissionError(_UNAVAILABLE)
                    count += 1
                    if count > filters.limit:
                        break
                if len(batch) < _BATCH_SIZE:
                    break
            now = await self._authorize(uow, context)
            _guard(earliest, now)
            if expected is not None:
                _guard(expected.next_change_at, now)
                if count != len(expected.snapshots):
                    raise PermissionError(_UNAVAILABLE)
            snapshots = tuple(kept) if expected is None else expected.snapshots
            selection = _Selection(snapshots, earliest, now)
            await uow.rollback()
        return selection, original_boundary

    @staticmethod
    def _target(snapshot: _Snapshot) -> MemoryHandleTarget:
        metadata = snapshot.metadata
        return MemoryHandleTarget(metadata.memory_id, metadata.subject_id, metadata.version)

    @staticmethod
    def _matches(snapshot: _Snapshot, filters: MemoryFilter, now: datetime) -> bool:
        metadata = snapshot.metadata
        return (
            (filters.profile_id is None or metadata.subject_id == filters.profile_id)
            and (not filters.kinds or metadata.kind.value in filters.kinds)
            and (not filters.states or _state(snapshot, now) in filters.states)
            and (not filters.sensitivity_bands or _band(metadata) in filters.sensitivity_bands)
            and (
                not filters.consent_health
                or snapshot.decision.consent.state in filters.consent_health
            )
            and (filters.created_after is None or metadata.created_at > filters.created_after)
            and (filters.created_before is None or metadata.created_at < filters.created_before)
            and (
                filters.expires_before is None
                or (
                    metadata.valid_until is not None
                    and metadata.valid_until < filters.expires_before
                )
            )
            and filters.review_before is None
        )

    @staticmethod
    def _storage(snapshot: _Snapshot) -> MemoryStorageImpactView:
        return MemoryStorageImpactView(
            storage_band="unavailable", pending_erasure=snapshot.pending.pending_erasure
        )

    @staticmethod
    def _count(snapshot: _Snapshot) -> MemoryCountImpactView:
        return MemoryCountImpactView(
            related_count_band="unavailable",
            pending_lifecycle_actions=snapshot.pending.pending_lifecycle_actions,
        )

    @staticmethod
    def _consent(snapshot: _Snapshot) -> MemoryConsentHealthView:
        return MemoryConsentHealthView(state=snapshot.decision.consent.state, next_review_at=None)

    def _opaque(self, snapshot: _Snapshot, handle: str, now: datetime) -> OpaqueAdminMemoryView:
        metadata = snapshot.metadata
        return OpaqueAdminMemoryView(
            projection_kind="opaque_admin",
            memory_handle=handle,
            kind=metadata.kind.value,
            state=_state(snapshot, now),
            sensitivity_band=_band(metadata),
            created_at=metadata.created_at,
            review_at=None,
            expires_at=metadata.valid_until,
            storage_impact=self._storage(snapshot),
            count_impact=self._count(snapshot),
            consent_health=self._consent(snapshot),
        )

    def _body(
        self, snapshot: _Snapshot, handle: str, content: MemoryContentView, now: datetime
    ) -> MemoryBodyView:
        metadata = snapshot.metadata
        return MemoryBodyView(
            projection_kind="authorized_body",
            memory_handle=handle,
            kind=metadata.kind.value,
            state=_state(snapshot, now),
            audience=metadata.audience.value,
            sensitivity=metadata.sensitivity.value,
            created_at=metadata.created_at,
            review_at=None,
            expires_at=metadata.valid_until,
            storage_impact=self._storage(snapshot),
            count_impact=self._count(snapshot),
            consent_health=self._consent(snapshot),
            content=content,
        )

    def _content(
        self, context: OwnerRequestContext, target: MemoryHandleTarget, record: MemoryRecord
    ) -> MemoryContentView:
        content = record.content
        if type(content) is WorkingContent:
            return WorkingMemoryContentView(
                kind="working",
                state_summary=content.state_summary,
                unresolved_intents=content.unresolved_intents,
            )
        if type(content) is EpisodicContent:
            return EpisodicMemoryContentView(
                kind="episodic",
                event_summary=content.event_summary,
                occurred_at=content.occurred_at,
                participant_handles=tuple(
                    self._tokens.participant_ref(context, target, value)
                    for value in content.participant_ids
                ),
            )
        if type(content) is SemanticContent:
            return SemanticMemoryContentView(
                kind="semantic",
                subject=content.subject,
                predicate=content.predicate,
                object=content.object,
            )
        if type(content) is PreferenceContent:
            return PreferenceMemoryContentView(
                kind="preference",
                category=content.category,
                key=content.key,
                value=content.value,
                strength_micros=content.strength_micros,
            )
        if type(content) is ProceduralContent:
            return ProceduralMemoryContentView(
                kind="procedural",
                name=content.name,
                steps=content.steps,
                tool_label=content.tool_label,
            )
        if type(content) is RelationalContent:
            return RelationalMemoryContentView(
                kind="relational",
                subject_profile_handle=self._tokens.profile_ref(
                    context, target, content.subject_id
                ),
                relation=content.relation,
                object_profile_handle=self._tokens.profile_ref(
                    context, target, content.object_subject_id
                ),
                note=content.note,
            )
        if type(content) is PolicyContent:
            return PolicyMemoryContentView(kind="policy", key=content.key, value=content.value)
        raise TypeError("owner memory content requires an exact supported variant")
