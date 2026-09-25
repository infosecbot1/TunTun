from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Literal
from uuid import uuid4

import pytest
from tuntun_contracts.actions import (
    ComponentStatusActionDraft,
    SafetyActionDraft,
    TimerCreateActionDraft,
    TimerTargetActionDraft,
)
from tuntun_contracts.audit import AuditDraft
from tuntun_contracts.base import Commitment
from tuntun_contracts.identity import IdentityDecision, IdentityStatus
from tuntun_contracts.memory import ProposalContext
from tuntun_contracts.ports import TurnInput
from tuntun_core.adapters.sqlcipher.action_proposal_crypto import ActionProposalCrypto
from tuntun_core.domain.offline import OfflineMatch, TimerArguments
from tuntun_core.offline.actions import (
    OfflineLocalActionProvenance,
    OfflineTimerDraftMapper,
    OfflineTurnRequestContextFactory,
)
from tuntun_core.services.actions.approval_evidence import ApprovalEvidenceCommitments
from tuntun_core.services.actions.parameter_binding import (
    ActionBindingVerifier,
    ActionResourceScopeBuilder,
)
from tuntun_core.services.actions.proposals import ActionProposalService
from tuntun_core.services.actions.provenance import ActionProposalProvenance
from tuntun_core.services.actions.validator import ActionValidator
from tuntun_core.services.identity.runtime import PrivateCommitmentService
from tuntun_core.services.personalized_turn_context import ActiveSessionContext
from tuntun_core.services.policy.action_registry import ActionRegistry

from tests.identity_support import task1_test_identity_keys

_NOW = datetime(2026, 9, 4, 19, 0, tzinfo=UTC)


class _Clock:
    def now(self) -> datetime:
        return _NOW


class _MutableClock:
    def __init__(self) -> None:
        self.current = _NOW

    def now(self) -> datetime:
        return self.current

    def advance(self, amount: timedelta) -> None:
        self.current += amount


class _Commitments:
    def commit_private(self, purpose: str, payload: bytes) -> Commitment:
        del purpose, payload
        return _commitment()


class _TimerTargets:
    def __init__(self) -> None:
        self.timer_id = uuid4()

    async def require_active_timer_id(self, context: object):
        del context
        return self.timer_id


class _SourceReceipts:
    def __init__(self) -> None:
        self.receipt_ids: list[object] = []

    async def ensure_in_uow(
        self,
        uow: object,
        context: ProposalContext,
        *,
        origin: Literal["local"],
        receipt_id,
    ):
        del uow, context, origin
        self.receipt_ids.append(receipt_id)
        return receipt_id


class _Sessions:
    def __init__(self, session: ActiveSessionContext) -> None:
        self.session = session
        self.turn_ids: list[object] = []

    @asynccontextmanager
    async def active_context_lease(self, turn_id):
        self.turn_ids.append(turn_id)
        yield self.session


class _Identity:
    def __init__(self, subject_id, clock: _MutableClock) -> None:
        self.subject_id = subject_id
        self.clock = clock
        self.turn_ids: list[object] = []

    async def require_current_for_turn(self, turn_id):
        self.turn_ids.append(turn_id)
        return IdentityDecision(
            status=IdentityStatus.VERIFIED,
            subject_id=self.subject_id,
            reason_code="verified",
            expires_at=self.clock.now() + timedelta(hours=1),
        )


class _Profiles:
    def __init__(self, context: ProposalContext) -> None:
        self.context = context
        self.reads = 0
        self.profile = SimpleNamespace(
            household_id=context.household_id,
            id=context.actor_subject_id,
            active=True,
            revoked_at=None,
            authority_generation=7,
        )

    async def get_scoped(self, household_id, subject_id):
        self.reads += 1
        if household_id != self.context.household_id or subject_id != self.context.actor_subject_id:
            raise KeyError(subject_id)
        return self.profile


class _ActionProposals:
    def __init__(self) -> None:
        self.rows_by_scope = {}
        self.rows_by_id = {}
        self.insert_count = 0
        self.lookups = 0

    async def find_scope_locked(self, scope):
        self.lookups += 1
        return self.rows_by_scope.get(scope)

    async def insert(self, row, *, now):
        self.insert_count += 1
        self.rows_by_scope[row.idempotency_scope] = row
        self.rows_by_id[row.proposal_id] = row

    async def lock(self, proposal_id):
        return self.rows_by_id[proposal_id]


class _Evidence:
    def __init__(self) -> None:
        self.calls = []
        self.reject = False

    async def require_exact_source_in_uow(self, uow, attestation, context):
        self.calls.append((uow, attestation, context))
        if self.reject:
            raise PermissionError("action_proposal_source_unverified")


class _AuditMapper:
    def staged(self, proposal):
        return AuditDraft(
            event_id=uuid4(),
            occurred_at=proposal.created_at,
            actor_pseudonym="action-actor",
            action_code="action.proposal.staged",
            outcome="succeeded",
            reason_code="typed_proposal_persisted",
            correlation_id=proposal.proposal_id,
            payload_commitment=Commitment(
                algorithm="HMAC-SHA-256",
                key_id="action-audit-test-v1",
                value_b64="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
            ),
        )


class _Audit:
    def __init__(self) -> None:
        self.rows = []

    async def append(self, uow, draft):
        self.rows.append((uow, draft))


class _Uow:
    def __init__(self, profiles, proposals) -> None:
        self.profiles = profiles
        self.action_proposals = proposals
        self.commits = 0
        self.rollbacks = 0

    async def commit(self):
        self.commits += 1

    async def rollback(self):
        self.rollbacks += 1


class _UowFactory:
    def __init__(self, uow) -> None:
        self.uow = uow

    @asynccontextmanager
    async def __call__(self):
        try:
            yield self.uow
        except BaseException:
            await self.uow.rollback()
            raise


def _context() -> ProposalContext:
    subject_id = uuid4()
    return ProposalContext(
        household_id=uuid4(),
        subject_id=subject_id,
        actor_subject_id=subject_id,
        session_id=uuid4(),
        turn_id=uuid4(),
    )


def _commitment(value_b64: str = "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=") -> Commitment:
    return Commitment(
        algorithm="HMAC-SHA-256",
        key_id="action-parameters-test-v1",
        value_b64=value_b64,
    )


def _draft(*, idempotency_key=None, label: str = "chai") -> TimerCreateActionDraft:
    return TimerCreateActionDraft(
        proposal_id=uuid4(),
        schema_version="1.0",
        action_name="timer.create",
        resource_type="timer",
        resource_id=uuid4(),
        parameters_commitment=_commitment(),
        uncertainty_micros=10_000,
        expires_at=_NOW + timedelta(minutes=5),
        idempotency_key=idempotency_key or uuid4(),
        duration_seconds=60,
        label=label,
    )


def _non_proposal_draft(action_name: str):
    base = {
        "proposal_id": uuid4(),
        "schema_version": "1.0",
        "parameters_commitment": _commitment(),
        "uncertainty_micros": 0,
        "expires_at": _NOW + timedelta(minutes=5),
        "idempotency_key": uuid4(),
    }
    if action_name in {"privacy.on", "mute", "stop"}:
        return SafetyActionDraft(
            **base,
            action_name=action_name,
            resource_type={
                "privacy.on": "privacy",
                "mute": "mute",
                "stop": "stop",
            }[action_name],
            resource_id=None,
            reason_code="spoken_request",
        )
    if action_name == "timer.status":
        timer_id = uuid4()
        return TimerTargetActionDraft(
            **base,
            action_name="timer.status",
            resource_type="timer",
            resource_id=timer_id,
            timer_id=timer_id,
        )
    return ComponentStatusActionDraft(
        **base,
        action_name=action_name,
        resource_type={"system.status": "system", "reachy.status": "reachy"}[action_name],
        resource_id=None,
        component=action_name.removesuffix(".status"),
    )


class _ApprovalEvidence:
    def __init__(self):
        self.requests = {}

    async def put_request_in_uow(self, uow, value):
        self.requests[value.key] = value

    async def require_existing_request_in_uow(self, uow, *, key, household_id):
        value = self.requests.get(key)
        if value is not None and value.household_id != household_id:
            raise ValueError("approval scope mismatch")
        return value


def _service(context: ProposalContext, clock: object | None = None):
    active_clock = _Clock() if clock is None else clock
    proposals = _ActionProposals()
    profiles = _Profiles(context)
    evidence = _Evidence()
    audit = _Audit()
    uow = _Uow(profiles, proposals)
    provenance = ActionProposalProvenance(b"p" * 32, key_id="provenance-test-v1")
    service = ActionProposalService(
        approval_evidence=_ApprovalEvidence(),
        approval_commitments=ApprovalEvidenceCommitments(
            PrivateCommitmentService(task1_test_identity_keys().action_parameters)
        ),
        validator=ActionValidator(
            ActionRegistry.default(),
            ActionResourceScopeBuilder(),
            active_clock,
        ),
        provenance=provenance,
        source_evidence=evidence,
        crypto=ActionProposalCrypto(
            bytes(range(32)),
            source_key_id="action-parameters-root-test-v1",
        ),
        binding_verifier=ActionBindingVerifier(),
        uow_factory=_UowFactory(uow),
        audit=audit,
        audit_mapper=_AuditMapper(),
        clock=active_clock,
    )
    return service, provenance, evidence, audit, uow


@pytest.mark.asyncio
async def test_stage_samples_fresh_time_at_proposal_insert(monkeypatch) -> None:
    context = _context()
    clock = _MutableClock()
    service, provenance, _, _, uow = _service(context, clock)
    draft = _draft()
    provenance.attach_local(draft, context, source_receipt_id=uuid4(), origin="local")
    repository = uow.action_proposals
    original_lookup = repository.find_scope_locked
    original_insert = repository.insert
    observed = []

    async def lookup(scope):
        result = await original_lookup(scope)
        clock.advance(timedelta(seconds=1))
        return result

    async def insert(row, *, now=None):
        observed.append((row.created_at, now))
        await original_insert(row, now=now)

    monkeypatch.setattr(repository, "find_scope_locked", lookup)
    monkeypatch.setattr(repository, "insert", insert)
    await service.stage(draft, context)

    assert observed == [(_NOW, _NOW + timedelta(seconds=1))]
    assert repository.insert_count == 1
    assert uow.commits == 1


@pytest.mark.asyncio
async def test_forged_internal_draft_without_exact_mapper_attestation_is_rejected() -> None:
    context = _context()
    service, _, evidence, _, uow = _service(context)

    with pytest.raises(PermissionError, match="action_proposal_provenance_mismatch"):
        await service.stage(_draft(), context)

    assert evidence.calls == []
    assert uow.profiles.reads == 0
    assert uow.action_proposals.lookups == 0
    assert uow.commits == 0
    assert uow.rollbacks == 1


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "action_name",
    ("privacy.on", "mute", "stop", "timer.status", "system.status", "reachy.status"),
)
async def test_non_proposal_actions_reject_before_staging_provider_or_domain_reads(
    action_name: str,
) -> None:
    context = _context()
    service, provenance, evidence, audit, uow = _service(context)
    draft = _non_proposal_draft(action_name)
    provenance.attach_local(draft, context, source_receipt_id=uuid4(), origin="local")

    with pytest.raises(PermissionError, match="action_not_proposal"):
        await service.stage(draft, context)

    assert evidence.calls == []
    assert uow.profiles.reads == 0
    assert uow.action_proposals.lookups == 0
    assert uow.action_proposals.insert_count == 0
    assert audit.rows == []
    assert uow.commits == 0
    assert uow.rollbacks == 1


@pytest.mark.asyncio
async def test_stage_verifies_source_and_current_authority_then_persists_encrypted() -> None:
    context = _context()
    service, provenance, evidence, audit, uow = _service(context)
    draft = _draft()
    provenance.attach_local(draft, context, source_receipt_id=uuid4(), origin="local")

    staged = await service.stage(draft, context)

    assert staged.validated.draft == draft
    assert staged.status == "pending"
    assert staged.subject_authority_generation == 7
    assert len(evidence.calls) == 1
    assert uow.profiles.reads == 1
    assert uow.action_proposals.insert_count == 1
    persisted = uow.action_proposals.rows_by_id[draft.proposal_id]
    assert b"chai" not in persisted.encrypted_draft.ciphertext
    assert len(audit.rows) == 1
    assert uow.commits == 1

    reloaded = await service.reload_validated_in_uow(uow, draft.proposal_id)
    assert reloaded == staged


@pytest.mark.asyncio
async def test_source_evidence_denial_prevents_profile_read_or_insert() -> None:
    context = _context()
    service, provenance, evidence, audit, uow = _service(context)
    draft = _draft()
    provenance.attach_local(draft, context, source_receipt_id=uuid4(), origin="admin")
    evidence.reject = True

    with pytest.raises(PermissionError, match="action_proposal_source_unverified"):
        await service.stage(draft, context)

    assert uow.profiles.reads == 0
    assert uow.action_proposals.insert_count == 0
    assert audit.rows == []
    assert uow.commits == 0


@pytest.mark.asyncio
async def test_exact_retry_returns_one_persisted_proposal_and_one_audit() -> None:
    context = _context()
    service, provenance, _, audit, uow = _service(context)
    draft = _draft()
    provenance.attach_local(draft, context, source_receipt_id=uuid4(), origin="local")

    first = await service.stage(draft, context)
    second = await service.stage(draft, context)

    assert second == first
    assert uow.action_proposals.insert_count == 1
    assert len(audit.rows) == 1
    assert uow.commits == 2


@pytest.mark.asyncio
async def test_rebuilt_context_timer_retry_reuses_proposal_and_receipt() -> None:
    clock = _MutableClock()
    subject_id = uuid4()
    household_id = uuid4()
    session_id = uuid4()
    turn = TurnInput(turn_id=uuid4(), household_id=household_id, device_id=uuid4())
    context_factory = OfflineTurnRequestContextFactory(
        sessions=_Sessions(ActiveSessionContext(id=session_id, household_id=household_id)),
        identity=_Identity(subject_id, clock),
        clock=clock,
    )
    first_turn_context = await context_factory.build_for_turn(turn)
    first_action_context = first_turn_context.action_context
    assert first_action_context is not None
    proposal_context = first_action_context.proposal_context
    service, provenance, _, audit, uow = _service(proposal_context, clock)
    sources = _SourceReceipts()
    local_provenance = OfflineLocalActionProvenance(
        uow_factory=_UowFactory(uow),
        source_receipts=sources,
        provenance=provenance,
    )
    mapper = OfflineTimerDraftMapper(
        commitments=_Commitments(),
        clock=clock,
        timer_targets=_TimerTargets(),
    )
    match = OfflineMatch(
        intent="timer_create",
        confidence_micros=1_000_000,
        timer=TimerArguments(duration_seconds=60, label="tea"),
    )

    first_draft = await mapper.map(match, first_action_context)
    await local_provenance.attach(first_draft, proposal_context)
    first = await service.stage(first_draft, proposal_context)
    clock.advance(timedelta(seconds=30))
    retry_turn_context = await context_factory.build_for_turn(turn)
    retry_action_context = retry_turn_context.action_context
    assert retry_action_context is not None
    retry_draft = await mapper.map(match, retry_action_context)
    await local_provenance.attach(retry_draft, proposal_context)
    retry = await service.stage(retry_draft, proposal_context)

    assert retry == first
    assert retry.validated.draft == first.validated.draft
    assert retry.provenance_receipt_id == first.provenance_receipt_id
    assert sources.receipt_ids == [first.provenance_receipt_id, first.provenance_receipt_id]
    assert uow.action_proposals.insert_count == 1
    assert len(audit.rows) == 1


@pytest.mark.asyncio
async def test_offline_turn_request_context_factory_bounds_cached_proposal_expiries() -> None:
    clock = _MutableClock()
    household_id = uuid4()
    context_factory = OfflineTurnRequestContextFactory(
        sessions=_Sessions(ActiveSessionContext(id=uuid4(), household_id=household_id)),
        identity=_Identity(uuid4(), clock),
        clock=clock,
        max_cached_proposal_expiries=2,
    )

    for _ in range(3):
        await context_factory.build_for_turn(
            TurnInput(turn_id=uuid4(), household_id=household_id, device_id=uuid4())
        )

    assert len(context_factory._proposal_expiries) == 2


@pytest.mark.asyncio
async def test_offline_turn_request_context_factory_rejects_retry_after_cached_expiry() -> None:
    clock = _MutableClock()
    household_id = uuid4()
    turn = TurnInput(turn_id=uuid4(), household_id=household_id, device_id=uuid4())
    context_factory = OfflineTurnRequestContextFactory(
        sessions=_Sessions(ActiveSessionContext(id=uuid4(), household_id=household_id)),
        identity=_Identity(uuid4(), clock),
        clock=clock,
    )
    await context_factory.build_for_turn(turn)
    clock.advance(timedelta(minutes=5))

    with pytest.raises(PermissionError, match="offline_action_proposal_expired"):
        await context_factory.build_for_turn(turn)


@pytest.mark.asyncio
async def test_factory_restart_timer_retry_fails_closed_on_existing_proposal() -> None:
    clock = _MutableClock()
    subject_id = uuid4()
    household_id = uuid4()
    session_id = uuid4()
    turn = TurnInput(turn_id=uuid4(), household_id=household_id, device_id=uuid4())
    session = ActiveSessionContext(id=session_id, household_id=household_id)
    context_factory = OfflineTurnRequestContextFactory(
        sessions=_Sessions(session),
        identity=_Identity(subject_id, clock),
        clock=clock,
    )
    first_action_context = (await context_factory.build_for_turn(turn)).action_context
    assert first_action_context is not None
    proposal_context = first_action_context.proposal_context
    service, provenance, _, audit, uow = _service(proposal_context, clock)
    sources = _SourceReceipts()
    local_provenance = OfflineLocalActionProvenance(
        uow_factory=_UowFactory(uow),
        source_receipts=sources,
        provenance=provenance,
    )
    mapper = OfflineTimerDraftMapper(
        commitments=_Commitments(),
        clock=clock,
        timer_targets=_TimerTargets(),
    )
    match = OfflineMatch(
        intent="timer_create",
        confidence_micros=1_000_000,
        timer=TimerArguments(duration_seconds=60, label="tea"),
    )
    first_draft = await mapper.map(match, first_action_context)
    await local_provenance.attach(first_draft, proposal_context)
    await service.stage(first_draft, proposal_context)
    clock.advance(timedelta(seconds=30))
    restarted_factory = OfflineTurnRequestContextFactory(
        sessions=_Sessions(session),
        identity=_Identity(subject_id, clock),
        clock=clock,
    )
    retry_action_context = (await restarted_factory.build_for_turn(turn)).action_context
    assert retry_action_context is not None
    retry_draft = await mapper.map(match, retry_action_context)
    await local_provenance.attach(retry_draft, proposal_context)

    with pytest.raises(PermissionError, match="action_proposal_idempotency_conflict"):
        await service.stage(retry_draft, proposal_context)
    assert uow.action_proposals.insert_count == 1
    assert len(audit.rows) == 1


@pytest.mark.asyncio
async def test_same_idempotency_scope_with_changed_draft_is_rejected() -> None:
    context = _context()
    service, provenance, _, audit, uow = _service(context)
    first = _draft()
    provenance.attach_local(first, context, source_receipt_id=uuid4(), origin="local")
    await service.stage(first, context)
    changed = first.model_copy(update={"proposal_id": uuid4(), "label": "coffee"})
    provenance.attach_local(changed, context, source_receipt_id=uuid4(), origin="local")

    with pytest.raises(PermissionError, match="action_proposal_idempotency_conflict"):
        await service.stage(changed, context)

    assert uow.action_proposals.insert_count == 1
    assert len(audit.rows) == 1


@pytest.mark.asyncio
async def test_inactive_or_generation_changed_subject_denies_current_pending_proposal() -> None:
    context = _context()
    service, provenance, _, _, uow = _service(context)
    draft = _draft()
    provenance.attach_local(draft, context, source_receipt_id=uuid4(), origin="local")
    staged = await service.stage(draft, context)
    uow.profiles.profile = SimpleNamespace(
        household_id=context.household_id,
        id=context.actor_subject_id,
        active=True,
        revoked_at=None,
        authority_generation=8,
    )

    with pytest.raises(PermissionError, match="current_subject_authority_required"):
        await service.require_pending_current_in_uow(
            uow,
            draft.proposal_id,
            staged.validated.binding,
        )


@pytest.mark.asyncio
async def test_action_context_cannot_split_subject_from_actor() -> None:
    context = _context().model_copy(update={"subject_id": uuid4()})
    service, provenance, evidence, _, uow = _service(context)
    draft = _draft()
    provenance.attach_local(draft, context, source_receipt_id=uuid4(), origin="admin")

    with pytest.raises(PermissionError, match="action_proposal_context_mismatch"):
        await service.stage(draft, context)

    assert evidence.calls == []
    assert uow.profiles.reads == 0
