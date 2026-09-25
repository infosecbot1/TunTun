"""Rollback-only current-owner projection of authenticated approval history."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import cast
from uuid import UUID

from tuntun_contracts.memory import MemoryKind
from tuntun_contracts.policy import AdminSessionPrincipal, AssuranceLevel
from tuntun_contracts.ports import ClockPort
from tuntun_core.api.owner_admin_dtos import (
    ApprovalCountImpact,
    ApprovalFilter,
    ApprovalListView,
    ApprovalSummaryView,
)
from tuntun_core.api.owner_approval_projection import (
    ProjectedApprovalRequest,
    project_approval_requests,
)
from tuntun_core.api.owner_auth import OwnerRequestContext
from tuntun_core.api.profile_consent_dtos import ConsentHealth
from tuntun_core.domain.profile import ConsentPurpose
from tuntun_core.services.auth.owner_passkeys import ProductionOwnerPasskeyAuthService
from tuntun_core.services.identity.consent import ConsentLatestAssessment, ConsentService
from tuntun_core.services.identity.runtime import Task1IdentityKeyBundle
from tuntun_core.services.memory.child_authority import (
    AuthenticatedChildMemoryProposalAuthority,
)
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWork
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol

from .async_unit_of_work import AsyncUnitOfWork, AsyncUnitOfWorkFactory
from .local_memory import (
    _ADULT_PROFILE_CLASSES,
    _CHILD_PROFILE_CLASSES,
    _child_proposal_authority,
    _load_current_active_guardian,
    _load_exact_scoped_profile,
    _ProfileAuthority,
    _proposal_admission_metadata,
)
from .owner_approval_history import (
    ApprovalHistoryVerificationKeys,
    approval_history_snapshot_from_data,
    approval_history_support_selection,
    verify_approval_history,
)
from .owner_approval_snapshots import load_approval_evidence_data, load_approval_support_data
from .owner_approval_tokens import (
    ApprovalCursorTarget,
    ApprovalHandleTarget,
    OwnerApprovalTokenCipher,
)

_UNAVAILABLE = "owner_approval_read_unavailable"
_MAX_INTEGER = 2**53 - 1
_ELEVATED = frozenset(
    {
        AssuranceLevel.CONFIRMED,
        AssuranceLevel.PIN_VERIFIED,
        AssuranceLevel.PASSKEY_VERIFIED,
        AssuranceLevel.RECOVERY_VERIFIED,
    }
)


@dataclass(frozen=True, slots=True)
class _ProfileFacts:
    id: UUID
    household_id: UUID
    guardian_id: UUID | None
    guardian_generation: int
    profile_class: str
    authority_generation: int
    enabled: bool
    revoked_at: datetime | None
    active: bool


@dataclass(frozen=True, slots=True)
class _ProposalFacts:
    proposal_id: UUID
    household_id: UUID
    subject_id: UUID
    version: int
    status: str
    expires_at: datetime
    kind: str | None


@dataclass(frozen=True, slots=True)
class _Presentation:
    summary: str
    consent_health: ConsentHealth
    requires_step_up: bool
    next_change_at: datetime | None


@dataclass(frozen=True, slots=True)
class _Assessment:
    presentation: _Presentation
    proposal: _ProposalFacts | None
    child: _ProfileFacts | None
    guardian: _ProfileFacts | None
    consent: ConsentLatestAssessment | None
    captured: AuthenticatedChildMemoryProposalAuthority | None


def _utc(value: datetime) -> datetime:
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() != timedelta(0):
        raise ValueError("owner approval read requires exact UTC time")
    if parse_utc_storage(utc_storage(value)) != value:
        raise ValueError("owner approval timestamp cannot round trip")
    return value.astimezone(UTC)


def _count_impact(count: int | None) -> ApprovalCountImpact:
    if count is None:
        return "unavailable"
    if type(count) is not int or not 0 <= count <= _MAX_INTEGER:
        raise ValueError("owner approval target count is invalid")
    if count == 0:
        return "none"
    if count == 1:
        return "single"
    return "few" if count < 10 else "many"


def _principal_fingerprint(principal: AdminSessionPrincipal) -> tuple[object, ...]:
    return (
        principal.admin_session_id,
        principal.household_id,
        principal.subject_id,
        principal.owner_generation,
        principal.profile_version,
        principal.session_version,
        principal.access_mode,
        principal.authenticated_at,
        principal.idle_expires_at,
        principal.absolute_expires_at,
    )


def _context_fingerprint(context: OwnerRequestContext) -> tuple[object, ...]:
    if (
        type(context) is not OwnerRequestContext
        or type(context.principal) is not AdminSessionPrincipal
    ):
        raise TypeError("owner approval read requires exact context")
    return (*_principal_fingerprint(context.principal), context.lan_origin_generation)


def _copy_context(context: OwnerRequestContext) -> OwnerRequestContext:
    fingerprint = _context_fingerprint(context)
    principal = AdminSessionPrincipal.model_validate(
        dict(context.principal.__dict__),
        strict=True,
    )
    copied = OwnerRequestContext(
        principal=principal,
        lan_origin_generation=context.lan_origin_generation,
    )
    if _context_fingerprint(copied) != fingerprint:
        raise ValueError("owner approval context representation changed")
    return copied


def _filter_fingerprint(filters: ApprovalFilter) -> tuple[object, ...]:
    if type(filters) is not ApprovalFilter:
        raise TypeError("owner approval filter must be exact")
    return (filters.state, filters.kind, filters.risk, filters.limit, filters.cursor)


def _copy_filter(filters: ApprovalFilter) -> ApprovalFilter:
    fingerprint = _filter_fingerprint(filters)
    copied = ApprovalFilter.model_validate(dict(filters.__dict__), strict=True)
    if _filter_fingerprint(copied) != fingerprint:
        raise ValueError("owner approval filter representation changed")
    return copied


def _key(projected: ProjectedApprovalRequest) -> tuple[datetime, str, bytes, int]:
    request = projected.request
    return (
        request.created_at,
        request.key.namespace,
        request.key.request_id.bytes,
        request.key.version,
    )


def _uuid(value: object, label: str) -> UUID:
    if type(value) is not str:
        raise ValueError(label)
    try:
        parsed = UUID(value)
    except ValueError:
        raise ValueError(label) from None
    if str(parsed) != value:
        raise ValueError(label)
    return parsed


def _optional_uuid(value: object, label: str) -> UUID | None:
    return None if value is None else _uuid(value, label)


def _profile_facts(
    tx: UnitOfWorkProtocol,
    household_id: UUID,
    subject_id: UUID,
) -> _ProfileFacts | None:
    row = (
        tx.exec_driver_sql(
            "SELECT id,household_id,guardian_id,guardian_generation,profile_class,"
            "active,authority_generation,revoked_at FROM subjects "
            "WHERE household_id=? AND id=?",
            (str(household_id), str(subject_id)),
        )
        .mappings()
        .first()
    )
    if row is None:
        return None
    active = row["active"]
    guardian_generation = row["guardian_generation"]
    authority_generation = row["authority_generation"]
    profile_class = row["profile_class"]
    revoked_at = row["revoked_at"]
    if (
        type(active) is not int
        or active not in (0, 1)
        or type(guardian_generation) is not int
        or guardian_generation < 0
        or type(authority_generation) is not int
        or authority_generation < 1
        or type(profile_class) is not str
        or profile_class not in {"owner", "adult", "k2", "n1", "guest"}
        or (revoked_at is not None and type(revoked_at) is not str)
    ):
        raise ValueError("owner approval profile metadata is invalid")
    parsed_revoked_at = None if revoked_at is None else parse_utc_storage(revoked_at)
    return _ProfileFacts(
        id=_uuid(row["id"], "owner approval profile id is invalid"),
        household_id=_uuid(
            row["household_id"],
            "owner approval profile household is invalid",
        ),
        guardian_id=_optional_uuid(
            row["guardian_id"],
            "owner approval profile guardian is invalid",
        ),
        guardian_generation=guardian_generation,
        profile_class=profile_class,
        authority_generation=authority_generation,
        enabled=active == 1,
        revoked_at=parsed_revoked_at,
        active=active == 1 and parsed_revoked_at is None,
    )


def _proposal_facts(raw: dict[str, object]) -> _ProposalFacts:
    if set(raw) != {
        "proposal_id",
        "household_id",
        "subject_id",
        "proposal_version",
        "status",
        "expires_at",
        "kind",
    }:
        raise ValueError("owner approval proposal metadata is invalid")
    version = raw["proposal_version"]
    status = raw["status"]
    kind = raw["kind"]
    if (
        type(version) is not int
        or version != 1
        or type(status) is not str
        or status not in {"pending", "approved", "rejected", "expired"}
        or (
            kind is not None
            and (type(kind) is not str or kind not in {item.value for item in MemoryKind})
        )
        or type(raw["expires_at"]) is not str
    ):
        raise ValueError("owner approval proposal metadata is invalid")
    return _ProposalFacts(
        proposal_id=_uuid(raw["proposal_id"], "owner approval proposal id is invalid"),
        household_id=_uuid(raw["household_id"], "owner approval proposal household is invalid"),
        subject_id=_uuid(raw["subject_id"], "owner approval proposal subject is invalid"),
        version=version,
        status=status,
        expires_at=parse_utc_storage(raw["expires_at"]),
        kind=kind,
    )


def _profile_matches(profile: _ProfileAuthority, facts: _ProfileFacts) -> bool:
    return (
        profile.id,
        profile.household_id,
        profile.guardian_id,
        profile.guardian_generation,
        profile.profile_class,
        profile.authority_generation,
    ) == (
        facts.id,
        facts.household_id,
        facts.guardian_id,
        facts.guardian_generation,
        facts.profile_class,
        facts.authority_generation,
    )


class SqlOwnerApprovalReader:
    def __init__(
        self,
        *,
        household_id: UUID,
        async_uow_factory: AsyncUnitOfWorkFactory,
        clock: ClockPort,
        keys: Task1IdentityKeyBundle,
        authority: ProductionOwnerPasskeyAuthService,
        consents: ConsentService,
        history_keys: ApprovalHistoryVerificationKeys,
    ) -> None:
        if (
            type(household_id) is not UUID
            or type(async_uow_factory) is not AsyncUnitOfWorkFactory
            or not isinstance(clock, ClockPort)
            or type(keys) is not Task1IdentityKeyBundle
            or type(authority) is not ProductionOwnerPasskeyAuthService
            or type(consents) is not ConsentService
            or type(history_keys) is not ApprovalHistoryVerificationKeys
        ):
            raise TypeError("owner approval composition is incomplete")
        authority.require_uow_factory(async_uow_factory)
        if history_keys.request_decision_material is not keys.action_parameters:
            raise TypeError("owner approval history keys mismatch")
        self._household_id = household_id
        self._factory = async_uow_factory
        self._clock = clock
        self._keys = keys
        self._authority = authority
        self._consents = consents
        self._history_keys = history_keys
        self._tokens = OwnerApprovalTokenCipher(
            keys.action_parameters.root_key,
            source_key_id=keys.action_parameters.key_id,
            household_id=household_id,
        )

    def _now(self) -> datetime:
        return _utc(self._clock.now())

    def _check_callers(
        self,
        original_context: OwnerRequestContext,
        context_fingerprint: tuple[object, ...],
        original_filter: ApprovalFilter,
        filter_fingerprint: tuple[object, ...],
    ) -> None:
        if (
            _context_fingerprint(original_context) != context_fingerprint
            or _filter_fingerprint(original_filter) != filter_fingerprint
        ):
            raise PermissionError(_UNAVAILABLE)

    def _window(self, context: OwnerRequestContext, now: datetime, first: datetime) -> None:
        if (
            context.principal.household_id != self._household_id
            or context.principal.access_mode != "loopback"
            or context.lan_origin_generation is not None
            or now < first
            or not context.principal.authenticated_at
            <= now
            < min(
                context.principal.idle_expires_at,
                context.principal.absolute_expires_at,
            )
        ):
            raise PermissionError(_UNAVAILABLE)

    async def approvals(
        self,
        context: OwnerRequestContext,
        filters: ApprovalFilter,
    ) -> ApprovalListView:
        exact_context = _copy_context(context)
        exact_filter = _copy_filter(filters)
        context_fingerprint = _context_fingerprint(context)
        filter_fingerprint = _filter_fingerprint(filters)
        boundary: tuple[datetime, str, bytes, int] | None = None
        projected: tuple[ProjectedApprovalRequest, ...]
        assessments: tuple[_Assessment, ...]
        publication_boundary: datetime | None = None

        async with self._factory() as uow:
            observed_at = self._now()
            self._window(exact_context, observed_at, observed_at)
            current = await self._authority.require_sole_current_owner_in_uow(
                uow,
                exact_context,
                observed_at,
            )
            if type(current) is not OwnerRequestContext or current != exact_context:
                raise PermissionError(_UNAVAILABLE)
            if exact_filter.cursor is not None:
                cursor = self._tokens.open_cursor(
                    exact_context,
                    exact_filter,
                    exact_filter.cursor,
                    now=observed_at,
                )
                boundary = (
                    cursor.created_at,
                    cursor.key.namespace,
                    cursor.key.request_id.bytes,
                    cursor.key.version,
                )
            stage_one = await uow.run_sync(
                lambda tx: load_approval_evidence_data(
                    tx,
                    self._household_id,
                    observed_at,
                )
            )
            first_snapshot = approval_history_snapshot_from_data(stage_one)
            selection = approval_history_support_selection(
                first_snapshot,
                keys=self._history_keys,
            )
            support = await uow.run_sync(lambda tx: load_approval_support_data(tx, selection))
            complete_snapshot = approval_history_snapshot_from_data(
                (stage_one[0], stage_one[1], stage_one[2] + support)
            )
            verified = verify_approval_history(
                complete_snapshot,
                keys=self._history_keys,
            )
            projected = project_approval_requests(verified, now=observed_at)
            assessments = await self._assessments(
                uow,
                exact_context,
                projected,
                observed_at,
            )
            pending_deadlines = tuple(
                item.request.expires_at for item in projected if item.state == "pending"
            )
            consent_deadlines = tuple(
                assessment.presentation.next_change_at
                for assessment in assessments
                if assessment.presentation.next_change_at is not None
            )
            deadlines = pending_deadlines + consent_deadlines
            publication_boundary = min(deadlines) if deadlines else None
            self._check_callers(
                context,
                context_fingerprint,
                filters,
                filter_fingerprint,
            )
            repeated_assessments = await self._assessments(
                uow,
                exact_context,
                projected,
                observed_at,
            )
            if repeated_assessments != assessments:
                raise PermissionError(_UNAVAILABLE)
            reauthenticated_at = self._now()
            self._window(exact_context, reauthenticated_at, observed_at)
            final_context = await self._authority.require_sole_current_owner_in_uow(
                uow,
                exact_context,
                reauthenticated_at,
            )
            if type(final_context) is not OwnerRequestContext or final_context != exact_context:
                raise PermissionError(_UNAVAILABLE)
            self._check_callers(
                context,
                context_fingerprint,
                filters,
                filter_fingerprint,
            )
            await uow.rollback()

        issue_at = self._now()
        self._window(exact_context, issue_at, reauthenticated_at)
        self._check_callers(context, context_fingerprint, filters, filter_fingerprint)
        if publication_boundary is not None and publication_boundary <= issue_at:
            raise PermissionError(_UNAVAILABLE)
        eligible = tuple(
            item
            for item in projected
            if (boundary is None or _key(item) > boundary)
            and (exact_filter.state is None or item.state == exact_filter.state)
            and (exact_filter.kind is None or item.request.kind == exact_filter.kind)
            and (exact_filter.risk is None or item.request.risk == exact_filter.risk)
        )
        selected = eligible[: exact_filter.limit]
        by_key = {
            _key(item): assessment.presentation
            for item, assessment in zip(projected, assessments, strict=True)
        }
        rendered = tuple(
            self._view(exact_context, item, by_key[_key(item)], issue_at) for item in selected
        )
        items = tuple(item for item, _expires_at in rendered)
        minted_expiries = [expires_at for _item, expires_at in rendered]
        next_cursor = None
        if len(eligible) > exact_filter.limit:
            last = selected[-1]
            cursor_expiry = min(
                issue_at + timedelta(minutes=5),
                exact_context.principal.idle_expires_at,
                exact_context.principal.absolute_expires_at,
            )
            next_cursor = self._tokens.seal_cursor(
                exact_context,
                exact_filter,
                ApprovalCursorTarget(
                    created_at=last.request.created_at,
                    key=last.request.key,
                    expires_at=cursor_expiry,
                ),
            )
            minted_expiries.append(cursor_expiry)
        result = ApprovalListView(items=items, next_cursor=next_cursor)
        final_now = self._now()
        self._window(exact_context, final_now, issue_at)
        self._check_callers(context, context_fingerprint, filters, filter_fingerprint)
        if publication_boundary is not None and publication_boundary <= final_now:
            raise PermissionError(_UNAVAILABLE)
        if minted_expiries and min(minted_expiries) <= final_now:
            raise PermissionError(_UNAVAILABLE)
        return result

    def _view(
        self,
        context: OwnerRequestContext,
        projected: ProjectedApprovalRequest,
        presentation: _Presentation,
        now: datetime,
    ) -> tuple[ApprovalSummaryView, datetime]:
        request = projected.request
        pending = projected.state == "pending"
        handle_expiry = min(
            now + timedelta(minutes=5),
            context.principal.idle_expires_at,
            context.principal.absolute_expires_at,
            *(tuple((request.expires_at,)) if pending else ()),
        )
        target_id = (
            request.target_subject_id if request.key.namespace == "memory" else request.resource_id
        )
        handle = self._tokens.seal_request(
            context,
            ApprovalHandleTarget(
                key=request.key,
                target_id=target_id,
                pending_at_issuance=pending,
                expires_at=handle_expiry,
            ),
        )
        return (
            ApprovalSummaryView(
                approval_id=handle,
                kind=request.kind,
                state=projected.state,
                risk=request.risk,
                sensitivity=request.sensitivity,
                summary=presentation.summary,
                created_at=request.created_at,
                reviewed_at=projected.reviewed_at,
                expires_at=request.expires_at,
                storage_impact=request.storage_impact,
                count_impact=_count_impact(request.direct_target_count),
                consent_health=presentation.consent_health,
                requires_step_up=presentation.requires_step_up,
            ),
            handle_expiry,
        )

    async def _assessments(
        self,
        uow: AsyncUnitOfWork,
        context: OwnerRequestContext,
        projected: tuple[ProjectedApprovalRequest, ...],
        observed_at: datetime,
    ) -> tuple[_Assessment, ...]:
        return tuple(
            [await self._assessment(uow, context, item, observed_at) for item in projected]
        )

    async def _assessment(
        self,
        uow: AsyncUnitOfWork,
        context: OwnerRequestContext,
        projected: ProjectedApprovalRequest,
        observed_at: datetime,
    ) -> _Assessment:
        request = projected.request
        proposal: _ProposalFacts | None = None
        child_facts: _ProfileFacts | None = None
        guardian_facts: _ProfileFacts | None = None
        consent: ConsentLatestAssessment | None = None
        captured: AuthenticatedChildMemoryProposalAuthority | None = None

        def assessed(presentation: _Presentation) -> _Assessment:
            return _Assessment(
                presentation,
                proposal,
                child_facts,
                guardian_facts,
                consent,
                captured,
            )

        ordinary_step_up = bool(
            projected.state == "pending"
            and request.key.namespace == "action"
            and request.required_assurance in _ELEVATED
        )
        ordinary = _Presentation(
            projected.summary,
            "unavailable",
            ordinary_step_up,
            None,
        )
        if request.key.namespace != "memory" or request.target_subject_id is None:
            return assessed(ordinary)
        raw = await uow.run_sync(
            lambda tx: _proposal_admission_metadata(tx, request.key.request_id)
        )
        if raw is None:
            return assessed(ordinary)
        proposal = _proposal_facts(raw)
        if (
            proposal.proposal_id != request.key.request_id
            or proposal.version != request.key.version
            or proposal.household_id != request.household_id
            or proposal.household_id != self._household_id
            or proposal.subject_id != request.target_subject_id
            or proposal.expires_at != request.expires_at
        ):
            raise ValueError("owner approval proposal metadata conflicts with history")
        child_facts = await uow.run_sync(
            lambda tx: _profile_facts(tx, self._household_id, proposal.subject_id)
        )
        if child_facts is None or not child_facts.active:
            return assessed(ordinary)
        child = await _load_exact_scoped_profile(
            cast(IdentityUnitOfWork, uow),
            self._household_id,
            proposal.subject_id,
        )
        if not _profile_matches(child, child_facts):
            raise PermissionError(_UNAVAILABLE)
        if child.profile_class not in _CHILD_PROFILE_CLASSES:
            return assessed(ordinary)
        if child.guardian_generation > _MAX_INTEGER:
            return assessed(ordinary)
        guardian_id = child.guardian_id
        if guardian_id is None:
            return assessed(ordinary)
        guardian_facts = await uow.run_sync(
            lambda tx: _profile_facts(tx, self._household_id, guardian_id)
        )
        if guardian_facts is None or not guardian_facts.active:
            return assessed(ordinary)
        guardian = await _load_current_active_guardian(cast(IdentityUnitOfWork, uow), child)
        if not _profile_matches(guardian, guardian_facts):
            raise PermissionError(_UNAVAILABLE)
        if (
            guardian.profile_class not in _ADULT_PROFILE_CLASSES
            or guardian.id != context.principal.subject_id
        ):
            return assessed(ordinary)
        consent = await self._consents.assess_latest_in_uow(
            cast(IdentityUnitOfWork, uow),
            child.id,
            ConsentPurpose.CHILD_DURABLE_MEMORY,
            observed_at,
        )
        if type(consent) is not ConsentLatestAssessment:
            raise TypeError("owner approval consent assessment must be exact")
        consent.__post_init__()
        if consent.observed_at != observed_at:
            raise PermissionError(_UNAVAILABLE)
        health: ConsentHealth = "ok" if consent.state == "granted" else "needs_attention"
        presentation = _Presentation(projected.summary, health, False, consent.next_change_at)
        if (
            projected.state != "pending"
            or proposal.status != "pending"
            or proposal.expires_at <= observed_at
            or request.action not in {"memory.create", "memory.replace"}
            or proposal.kind in {None, MemoryKind.WORKING.value}
            or consent.state != "granted"
            or consent.latest_receipt is None
        ):
            return assessed(presentation)
        captured_json = await uow.run_sync(
            lambda tx: (
                None
                if (
                    value := _child_proposal_authority(
                        tx,
                        proposal.proposal_id,
                        proposal.version,
                    )
                )
                is None
                else value.model_dump_json()
            )
        )
        if captured_json is None:
            raise ValueError("owner approval current child authority is missing")
        captured = AuthenticatedChildMemoryProposalAuthority.model_validate_json(
            captured_json,
            strict=True,
        )
        expected_operation = request.action.removeprefix("memory.")
        if (
            captured.proposal_id != request.key.request_id
            or captured.proposal_id != proposal.proposal_id
            or captured.proposal_version != request.key.version
            or captured.proposal_version != proposal.version
            or captured.household_id != request.household_id
            or captured.household_id != proposal.household_id
            or captured.subject_id != request.target_subject_id
            or captured.subject_id != proposal.subject_id
            or captured.operation != expected_operation
            or captured.target_memory_id != request.resource_id
            or captured.target_memory_version != request.memory_target_version
        ):
            raise ValueError("owner approval captured authority conflicts with history")
        current_authority = (
            captured.child_profile_class == child.profile_class
            and captured.subject_authority_generation == child.authority_generation
            and captured.guardian_id == guardian.id
            and captured.guardian_generation == child.guardian_generation
            and captured.child_consent_receipt_id == consent.latest_receipt.id
        )
        if not current_authority:
            return assessed(presentation)
        return assessed(
            _Presentation(
                "approval.memory.guardian_review",
                "ok",
                True,
                consent.next_change_at,
            )
        )


__all__ = ("SqlOwnerApprovalReader",)
