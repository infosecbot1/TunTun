from __future__ import annotations

from typing import Literal
from uuid import uuid4

import pytest
from tuntun_contracts.base import Commitment
from tuntun_contracts.memory import ProposalContext
from tuntun_core.services.actions.evidence import ActionSourceEvidenceService
from tuntun_core.services.actions.provenance import ActionProvenanceAttestation


class _ProviderEvidence:
    def __init__(self) -> None:
        self.calls = []

    async def require_persisted_scope_in_uow(self, uow, receipt_id, **scope):
        self.calls.append((uow, receipt_id, scope))
        return object()


class _LocalEvidence:
    def __init__(self) -> None:
        self.calls = []

    async def require_persisted_source_in_uow(self, uow, receipt_id, *, origin, **scope):
        self.calls.append((uow, receipt_id, origin, scope))


def _context() -> ProposalContext:
    subject_id = uuid4()
    return ProposalContext(
        household_id=uuid4(),
        subject_id=subject_id,
        actor_subject_id=subject_id,
        session_id=uuid4(),
        turn_id=uuid4(),
    )


def _attestation(
    context: ProposalContext,
    origin: Literal["provider", "admin", "local"],
) -> ActionProvenanceAttestation:
    return ActionProvenanceAttestation(
        origin=origin,
        source_receipt_id=uuid4(),
        household_id=context.household_id,
        subject_id=context.subject_id,
        actor_subject_id=context.actor_subject_id,
        session_id=context.session_id,
        turn_id=context.turn_id,
        commitment=Commitment(
            algorithm="HMAC-SHA-256",
            key_id="provenance-test-v1",
            value_b64="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
        ),
    )


@pytest.mark.asyncio
async def test_provider_source_is_reverified_by_durable_provider_receipt() -> None:
    context = _context()
    attestation = _attestation(context, "provider")
    provider = _ProviderEvidence()
    local = _LocalEvidence()
    service = ActionSourceEvidenceService(provider, local)
    uow = object()

    await service.require_exact_source_in_uow(uow, attestation, context)

    assert provider.calls == [
        (
            uow,
            attestation.source_receipt_id,
            {
                "household_id": context.household_id,
                "subject_id": context.subject_id,
                "session_id": context.session_id,
                "turn_id": context.turn_id,
            },
        )
    ]
    assert local.calls == []


@pytest.mark.asyncio
@pytest.mark.parametrize("origin", ("admin", "local"))
async def test_local_source_is_reverified_by_exact_origin_receipt(origin: str) -> None:
    context = _context()
    attestation = _attestation(context, origin)
    provider = _ProviderEvidence()
    local = _LocalEvidence()
    service = ActionSourceEvidenceService(provider, local)
    uow = object()

    await service.require_exact_source_in_uow(uow, attestation, context)

    assert provider.calls == []
    assert local.calls == [
        (
            uow,
            attestation.source_receipt_id,
            origin,
            {
                "household_id": context.household_id,
                "subject_id": context.subject_id,
                "session_id": context.session_id,
                "turn_id": context.turn_id,
            },
        )
    ]


@pytest.mark.asyncio
async def test_source_evidence_rejects_attestation_scope_substitution_before_lookup() -> None:
    context = _context()
    attestation = _attestation(context, "provider").model_copy(update={"turn_id": uuid4()})
    provider = _ProviderEvidence()
    local = _LocalEvidence()
    service = ActionSourceEvidenceService(provider, local)

    with pytest.raises(PermissionError, match="action_proposal_source_scope_mismatch"):
        await service.require_exact_source_in_uow(object(), attestation, context)

    assert provider.calls == []
    assert local.calls == []


def test_source_evidence_dependencies_are_mandatory() -> None:
    with pytest.raises(TypeError, match="provider source verifier"):
        ActionSourceEvidenceService(object(), _LocalEvidence())
    with pytest.raises(TypeError, match="local source verifier"):
        ActionSourceEvidenceService(_ProviderEvidence(), object())
