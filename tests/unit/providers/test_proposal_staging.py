from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import cast
from uuid import UUID, uuid4

import pytest
from tuntun_contracts.base import Commitment, Sensitivity
from tuntun_contracts.memory import MemoryProposal, ProposalContext
from tuntun_contracts.provider import ProviderResponseReceipt, RouteAuthorization
from tuntun_core.services.providers.output_pipeline import OutputContext, ValidatedAssistantOutput
from tuntun_core.services.providers.output_validator import AssistantTurn
from tuntun_core.services.providers.proposal_staging import (
    AssistantProposalStager,
    CurrentTurnProposalMapperFactory,
)
from tuntun_core.services.providers.response_receipts import VerifiedProviderResponseReceipt

_UNSET = object()


def _commitment() -> Commitment:
    return Commitment(
        algorithm="HMAC-SHA-256",
        key_id="provider-response-v1",
        value_b64="A" * 43 + "=",
    )


def _route(*, subject_id: UUID | None | object = _UNSET) -> RouteAuthorization:
    route_subject_id = uuid4() if subject_id is _UNSET else cast(UUID | None, subject_id)
    return RouteAuthorization(
        authorization_id=uuid4(),
        request_id=uuid4(),
        attempt_id=uuid4(),
        purpose="cloud_reasoning",
        household_id=uuid4(),
        subject_id=route_subject_id,
        session_id=uuid4(),
        turn_id=uuid4(),
        provider="openai",
        model="gpt-5.6-sol",
        request_commitment=_commitment(),
        max_input_bytes=32_000,
        max_input_units=8_000,
        privacy_receipt_id=uuid4(),
        consent_receipt_ids=(uuid4(),),
        budget_reservation_id=uuid4(),
        maximum_sensitivity=Sensitivity.PERSONAL,
        expires_at=datetime(2026, 8, 27, 0, 1, tzinfo=UTC),
    )


def _receipt(route: RouteAuthorization) -> ProviderResponseReceipt:
    return ProviderResponseReceipt(
        receipt_id=uuid4(),
        request_id=route.request_id,
        attempt_id=route.attempt_id,
        authorization_id=route.authorization_id,
        household_id=route.household_id,
        subject_id=route.subject_id,
        session_id=route.session_id,
        turn_id=route.turn_id,
        provider=route.provider,
        model=route.model,
        output_schema_version="assistant-turn-v1",
        response_commitment=_commitment(),
        receipt_hmac_key_id="provider-response-v1",
        receipt_hmac_b64="A" * 43 + "=",
        produced_at=datetime(2026, 8, 27, tzinfo=UTC),
    )


def _assistant_turn(*, with_memory: bool = True, with_action: bool = True) -> AssistantTurn:
    return AssistantTurn(
        answer_text="I can remember that and prepare a timer.",
        answer_language="hinglish",
        memory_proposals=(
            {
                "kind": "remember_preference",
                "subject_ref": "subject:current",
                "category": "answer_style",
                "key": "detail",
                "value": "brief",
                "confidence_micros": 900_000,
                "reason": "speaker requested it",
            },
        )
        if with_memory
        else (),
        action_proposals=(
            {
                "kind": "timer_create",
                "duration_seconds": 60,
                "label": "tea",
                "confidence_micros": 900_000,
                "reason": "speaker requested it",
            },
        )
        if with_action
        else (),
        uncertainty_micros=100_000,
    )


@dataclass(slots=True)
class _Factory:
    uow: _Uow

    def __call__(self) -> _Uow:
        return self.uow


class _Profiles:
    def __init__(self, events: list[str], profile) -> None:
        self._events = events
        self._profile = profile

    async def get_scoped(self, household_id: UUID, subject_id: UUID):
        del household_id, subject_id
        self._events.append("profile")
        return self._profile


class _Uow:
    def __init__(self, profile) -> None:
        self.events: list[str] = []
        self.profiles = _Profiles(self.events, profile)

    async def __aenter__(self) -> _Uow:
        self.events.append("enter")
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        del exc_type, exc, tb
        self.events.append("exit")

    async def run_sync(self, operation):
        return operation(object())

    def signal_after_commit(self, name: str) -> None:
        self.events.append(f"signal:{name}")

    async def commit(self) -> None:
        self.events.append("commit")

    async def rollback(self) -> None:
        self.events.append("rollback")


class _ResponseReceipts:
    def __init__(self, verified: VerifiedProviderResponseReceipt) -> None:
        self.verified = verified

    async def require_exact_turn_in_uow(
        self,
        uow: _Uow,
        receipt_id: UUID,
        route: RouteAuthorization,
        turn: AssistantTurn,
    ) -> VerifiedProviderResponseReceipt:
        assert receipt_id == self.verified.receipt_id
        receipt = self.verified.receipt
        assert (
            route.request_id,
            route.attempt_id,
            route.authorization_id,
            route.household_id,
            route.subject_id,
            route.session_id,
            route.turn_id,
            route.provider,
            route.model,
            route.purpose,
        ) == (
            receipt.request_id,
            receipt.attempt_id,
            receipt.authorization_id,
            receipt.household_id,
            receipt.subject_id,
            receipt.session_id,
            receipt.turn_id,
            receipt.provider,
            receipt.model,
            "cloud_reasoning",
        )
        assert type(turn) is AssistantTurn
        uow.events.append("receipt")
        return self.verified


class _MemoryProposals:
    def __init__(self) -> None:
        self.calls: list[tuple[object, ProposalContext, _Uow]] = []

    async def stage_in_uow(self, uow: _Uow, draft: object, context: ProposalContext):
        uow.events.append("memory")
        self.calls.append((draft, context, uow))
        return MemoryProposal(draft=draft, status="pending")


class _ActionProposals:
    def __init__(self, *, fail: bool = False) -> None:
        self.calls: list[tuple[object, ProposalContext, _Uow]] = []
        self.fail = fail

    async def stage_in_uow(self, uow: _Uow, draft: object, context: ProposalContext):
        uow.events.append("action")
        self.calls.append((draft, context, uow))
        if self.fail:
            raise PermissionError("action stage failed")
        return SimpleNamespace(proposal_id=draft.proposal_id)


class _Provenance:
    def __init__(self) -> None:
        self.attached: list[tuple[object, VerifiedProviderResponseReceipt]] = []

    def attach(self, draft: object, receipt: VerifiedProviderResponseReceipt) -> None:
        self.attached.append((draft, receipt))


def _route_from_receipt(receipt: ProviderResponseReceipt) -> RouteAuthorization:
    return RouteAuthorization(
        authorization_id=receipt.authorization_id,
        request_id=receipt.request_id,
        attempt_id=receipt.attempt_id,
        purpose="cloud_reasoning",
        household_id=receipt.household_id,
        subject_id=receipt.subject_id,
        session_id=receipt.session_id,
        turn_id=receipt.turn_id,
        provider=receipt.provider,
        model=receipt.model,
        request_commitment=_commitment(),
        max_input_bytes=32_000,
        max_input_units=8_000,
        privacy_receipt_id=uuid4(),
        consent_receipt_ids=(uuid4(),),
        budget_reservation_id=uuid4(),
        maximum_sensitivity=Sensitivity.PERSONAL,
        expires_at=datetime(2026, 8, 27, 0, 1, tzinfo=UTC),
    )


@pytest.mark.asyncio
async def test_stager_commits_memory_and_action_with_one_uow_after_exact_receipt() -> None:
    route = _route()
    turn = _assistant_turn()
    verified = VerifiedProviderResponseReceipt(_receipt(route))
    output = ValidatedAssistantOutput(turn=turn, route=route, response_receipt=verified)
    context = OutputContext(
        household_id=route.household_id,
        subject_id=route.subject_id,
        session_id=route.session_id,
        turn_id=route.turn_id,
    )
    profile = SimpleNamespace(profile_class="adult", active=True, revoked_at=None)
    uow = _Uow(profile)
    memory = _MemoryProposals()
    actions = _ActionProposals()
    provenance = _Provenance()

    result = await AssistantProposalStager(
        uow_factory=_Factory(uow),
        provider_receipts=_ResponseReceipts(verified),
        mapper_factory=CurrentTurnProposalMapperFactory(
            provenance=provenance,
            commitment_root=b"k" * 32,
            key_id="proposal-hmac-v1",
            clock=SimpleNamespace(now=lambda: datetime(2026, 8, 27, tzinfo=UTC)),
        ),
        memory_proposals=memory,
        action_proposals=actions,
    ).stage(output, context)

    assert uow.events == ["enter", "receipt", "profile", "memory", "action", "commit", "exit"]
    assert result.response_receipt_id == verified.receipt_id
    assert result.memory_proposal_ids == (memory.calls[0][0].proposal_id,)
    assert result.action_proposal_ids == (actions.calls[0][0].proposal_id,)
    assert memory.calls[0][2] is uow
    assert actions.calls[0][2] is uow
    assert memory.calls[0][1] == actions.calls[0][1]
    assert memory.calls[0][0].audience.value == "subject_private"
    assert provenance.attached == [(actions.calls[0][0], verified)]


@pytest.mark.asyncio
async def test_stager_does_not_commit_partial_memory_when_action_staging_fails() -> None:
    route = _route()
    verified = VerifiedProviderResponseReceipt(_receipt(route))
    output = ValidatedAssistantOutput(
        turn=_assistant_turn(),
        route=route,
        response_receipt=verified,
    )
    context = OutputContext(
        household_id=route.household_id,
        subject_id=route.subject_id,
        session_id=route.session_id,
        turn_id=route.turn_id,
    )
    uow = _Uow(SimpleNamespace(profile_class="adult", active=True, revoked_at=None))
    memory = _MemoryProposals()

    with pytest.raises(PermissionError, match="action stage failed"):
        await AssistantProposalStager(
            uow_factory=_Factory(uow),
            provider_receipts=_ResponseReceipts(verified),
            mapper_factory=CurrentTurnProposalMapperFactory(
                provenance=_Provenance(),
                commitment_root=b"k" * 32,
                key_id="proposal-hmac-v1",
                clock=SimpleNamespace(now=lambda: datetime(2026, 8, 27, tzinfo=UTC)),
            ),
            memory_proposals=memory,
            action_proposals=_ActionProposals(fail=True),
        ).stage(output, context)

    assert uow.events == ["enter", "receipt", "profile", "memory", "action", "exit"]
    assert len(memory.calls) == 1


@pytest.mark.asyncio
async def test_stager_rejects_memory_proposal_without_identified_subject() -> None:
    route = _route(subject_id=None)
    verified = VerifiedProviderResponseReceipt(_receipt(route))
    output = ValidatedAssistantOutput(
        turn=_assistant_turn(with_action=False),
        route=route,
        response_receipt=verified,
    )
    context = OutputContext(
        household_id=route.household_id,
        subject_id=None,
        session_id=route.session_id,
        turn_id=route.turn_id,
    )
    uow = _Uow(SimpleNamespace(profile_class="guest", active=True, revoked_at=None))
    memory = _MemoryProposals()

    with pytest.raises(PermissionError, match="memory_proposal_subject_required"):
        await AssistantProposalStager(
            uow_factory=_Factory(uow),
            provider_receipts=_ResponseReceipts(verified),
            mapper_factory=CurrentTurnProposalMapperFactory(
                provenance=_Provenance(),
                commitment_root=b"k" * 32,
                key_id="proposal-hmac-v1",
                clock=SimpleNamespace(now=lambda: datetime(2026, 8, 27, tzinfo=UTC)),
            ),
            memory_proposals=memory,
            action_proposals=_ActionProposals(),
        ).stage(output, context)

    assert uow.events == ["enter", "receipt", "exit"]
    assert memory.calls == []


@pytest.mark.parametrize(
    "profile",
    (
        SimpleNamespace(profile_class="adult", active=False, revoked_at=None),
        SimpleNamespace(
            profile_class="adult",
            active=True,
            revoked_at=datetime(2026, 8, 27, tzinfo=UTC),
        ),
        None,
    ),
)
@pytest.mark.asyncio
async def test_stager_rejects_memory_for_non_current_profile(profile: object) -> None:
    route = _route()
    verified = VerifiedProviderResponseReceipt(_receipt(route))
    output = ValidatedAssistantOutput(
        turn=_assistant_turn(with_action=False),
        route=route,
        response_receipt=verified,
    )
    context = OutputContext(
        household_id=route.household_id,
        subject_id=route.subject_id,
        session_id=route.session_id,
        turn_id=route.turn_id,
    )
    uow = _Uow(profile)
    memory = _MemoryProposals()

    with pytest.raises(PermissionError, match="current_subject_authority_required"):
        await AssistantProposalStager(
            uow_factory=_Factory(uow),
            provider_receipts=_ResponseReceipts(verified),
            mapper_factory=CurrentTurnProposalMapperFactory(
                provenance=_Provenance(),
                commitment_root=b"k" * 32,
                key_id="proposal-hmac-v1",
                clock=SimpleNamespace(now=lambda: datetime(2026, 8, 27, tzinfo=UTC)),
            ),
            memory_proposals=memory,
            action_proposals=_ActionProposals(),
        ).stage(output, context)

    assert uow.events == ["enter", "receipt", "profile", "exit"]
    assert memory.calls == []


@pytest.mark.asyncio
async def test_stager_rejects_unresolved_stored_timer_reference_without_committing() -> None:
    route = _route()
    verified = VerifiedProviderResponseReceipt(_receipt(route))
    turn = AssistantTurn.model_validate(
        {
            "answer_text": "I could not identify that timer.",
            "answer_language": "en",
            "memory_proposals": (),
            "action_proposals": (
                {
                    "kind": "timer_cancel",
                    "timer_ref": "timer:tea",
                    "confidence_micros": 900_000,
                    "reason": "asked",
                },
            ),
            "uncertainty_micros": 100_000,
        }
    )
    output = ValidatedAssistantOutput(turn=turn, route=route, response_receipt=verified)
    context = OutputContext(
        household_id=route.household_id,
        subject_id=route.subject_id,
        session_id=route.session_id,
        turn_id=route.turn_id,
    )
    uow = _Uow(SimpleNamespace(profile_class="adult", active=True, revoked_at=None))

    with pytest.raises(PermissionError, match="unknown_turn_reference"):
        await AssistantProposalStager(
            uow_factory=_Factory(uow),
            provider_receipts=_ResponseReceipts(verified),
            mapper_factory=CurrentTurnProposalMapperFactory(
                provenance=_Provenance(),
                commitment_root=b"k" * 32,
                key_id="proposal-hmac-v1",
                clock=SimpleNamespace(now=lambda: datetime(2026, 8, 27, tzinfo=UTC)),
            ),
            memory_proposals=_MemoryProposals(),
            action_proposals=_ActionProposals(),
        ).stage(output, context)

    assert uow.events == ["enter", "receipt", "exit"]


@pytest.mark.asyncio
async def test_stager_rejects_non_contract_values_before_opening_uow() -> None:
    route = _route()
    verified = VerifiedProviderResponseReceipt(_receipt(route))
    output = ValidatedAssistantOutput(
        turn=_assistant_turn(),
        route=route,
        response_receipt=verified,
    )
    context = OutputContext(
        household_id=route.household_id,
        subject_id=route.subject_id,
        session_id=route.session_id,
        turn_id=route.turn_id,
    )
    uow = _Uow(SimpleNamespace(profile_class="adult", active=True, revoked_at=None))
    stager = AssistantProposalStager(
        uow_factory=_Factory(uow),
        provider_receipts=_ResponseReceipts(verified),
        mapper_factory=CurrentTurnProposalMapperFactory(
            provenance=_Provenance(),
            commitment_root=b"k" * 32,
            key_id="proposal-hmac-v1",
            clock=SimpleNamespace(now=lambda: datetime(2026, 8, 27, tzinfo=UTC)),
        ),
        memory_proposals=_MemoryProposals(),
        action_proposals=_ActionProposals(),
    )

    with pytest.raises(TypeError, match="exact contract values"):
        await stager.stage(cast(ValidatedAssistantOutput, object()), context)
    with pytest.raises(TypeError, match="exact contract values"):
        await stager.stage(output, cast(OutputContext, object()))

    assert uow.events == []
