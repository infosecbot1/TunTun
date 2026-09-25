from __future__ import annotations

from datetime import timedelta
from types import SimpleNamespace
from uuid import uuid4

import pytest
from tuntun_contracts.actions import ConsentActionDraft, IdentityActionDraft
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_contracts.policy import AuthContext
from tuntun_core.domain.profile import ConsentPurpose, GrantConsent
from tuntun_core.services.actions.parameter_binding import (
    consent_parameters,
    enrollment_request_parameters,
)
from tuntun_core.services.actions.providers.identity import IdentityLocalActionProvider
from tuntun_core.services.storage_time import utc_storage

from tests.fixtures.owner_lockout_custody import owner_custody_for, owner_original
from tests.fixtures.owner_lockout_family import (
    fresh_passkey_grant,
    observe_family_writer,
    qualified_family,
    read_grant,
    require_writer_released,
)
from tests.owner_lockout_support import _canonical_await

pytest_plugins = ("tests.owner_lockout_support",)
pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.parametrize("lockout_case", ["reservation_inputs"], indirect=True),
]


async def _current_owner_and_face(case, ready):
    principal = ready.context.principal

    async def read():
        async with owner_original(case.factory) as original:
            owner = await original.profiles.get_scoped(principal.household_id, principal.subject_id)
            latest = await original.consent_receipts.latest_for_update(
                owner.id, ConsentPurpose.FACE
            )
            await original.rollback()
        assert original.terminal_release_complete and original.transaction_outcome.exit_complete
        return owner, latest

    return await _canonical_await(case.factory, read())


async def _grant_current_owner_face(case, ready, monkeypatch):
    owner, latest = await _current_owner_and_face(case, ready)
    fields = SimpleNamespace(
        subject_id=owner.id,
        actor_id=ready.context.principal.subject_id,
        purpose=ConsentPurpose.FACE,
        expected_latest_receipt_id=None if latest is None else latest.id,
        guardian_generation=None,
        policy_version="phase1-v1",
        disclosure_version="phase1-disclosure-v1",
    )
    draft = ConsentActionDraft(
        proposal_id=uuid4(),
        schema_version="1.0",
        action_name="consent.grant",
        resource_type="consent",
        resource_id=owner.id,
        subject_id=owner.id,
        purpose=fields.purpose.value,
        expected_latest_receipt_id=fields.expected_latest_receipt_id,
        guardian_generation=None,
        policy_version=fields.policy_version,
        disclosure_version=fields.disclosure_version,
        parameters_commitment=case.actions.parameters.commit_private(
            "action.parameters", canonical_mapping_bytes(consent_parameters(fields))
        ),
        uncertainty_micros=0,
        expires_at=case.clock.now() + timedelta(seconds=120),
        idempotency_key=uuid4(),
    )
    prepared = await fresh_passkey_grant(ready, monkeypatch, draft, sign_count=2)
    command = GrantConsent(
        subject_id=fields.subject_id,
        actor_id=fields.actor_id,
        purpose=fields.purpose,
        expected_latest_receipt_id=fields.expected_latest_receipt_id,
        guardian_generation=None,
        policy_version=fields.policy_version,
        disclosure_version=fields.disclosure_version,
        action_binding=prepared.staged.validated.binding,
    )
    receipt = await _canonical_await(
        case.factory,
        case.services.mutations.grant_consent(command, prepared.grant.step_up_grant_id),
    )
    assert receipt.granted and receipt.subject_id == receipt.actor_id == owner.id
    assert receipt.purpose is ConsentPurpose.FACE
    consumed = await read_grant(case, prepared.grant.step_up_grant_id)
    assert consumed == {**prepared.row, "consumed_at": utc_storage(case.clock.now())}
    if receipt.created_at > case.clock.now():
        # The real consent service may order a replacement receipt one
        # microsecond after the previous receipt. Advance, never backdate it.
        case.clock.advance(receipt.created_at - case.clock.now())
    owner, latest = await _current_owner_and_face(case, ready)
    assert latest == receipt

    async def authenticate_consent():
        async with owner_original(case.factory) as original:
            actual = await case.services.consents.require_current_in_uow(
                original, owner.id, ConsentPurpose.FACE, case.clock.now()
            )
            await original.rollback()
        assert original.terminal_release_complete and original.transaction_outcome.exit_complete
        return actual

    assert await _canonical_await(case.factory, authenticate_consent()) == receipt
    return owner, receipt


async def test_genuine_phase5_fresh_passkey_enrolls_through_actual_local_action_coordinator(
    lockout_case, monkeypatch
):
    case = lockout_case
    ready = await qualified_family(case, monkeypatch)
    owner, consent = await _grant_current_owner_face(case, ready, monkeypatch)
    fields = SimpleNamespace(
        subject_id=owner.id,
        modality="face",
        expected_profile_version=owner.version,
        expected_consent_receipt_id=consent.id,
        reenrollment_days=180,
    )
    draft = IdentityActionDraft(
        proposal_id=uuid4(),
        schema_version="1.0",
        action_name="identity.enroll",
        resource_type="identity",
        resource_id=owner.id,
        subject_id=owner.id,
        modality=fields.modality,
        expected_profile_version=fields.expected_profile_version,
        expected_consent_receipt_id=fields.expected_consent_receipt_id,
        reenrollment_days=fields.reenrollment_days,
        parameters_commitment=case.actions.parameters.commit_private(
            "action.parameters", canonical_mapping_bytes(enrollment_request_parameters(fields))
        ),
        uncertainty_micros=0,
        expires_at=case.clock.now() + timedelta(seconds=120),
        idempotency_key=uuid4(),
    )
    prepared = await fresh_passkey_grant(ready, monkeypatch, draft, sign_count=3)
    custody = owner_custody_for(case.factory)
    start = len(custody["originals"])
    providers = []
    external_calls = list(case.actions.endpoint.calls)
    provider_execute = IdentityLocalActionProvider.execute_in_uow
    with monkeypatch.context() as patch:
        observed = observe_family_writer(ready, prepared, patch, kind="enrollment")

        async def observe_provider(provider, original, proposal, auth):
            assert provider._enrollments is case.services.enrollments
            assert original is observed.originals[0]
            assert proposal == prepared.staged.validated
            assert type(auth) is AuthContext and auth == observed.consumed[0][1]
            result = await provider_execute(provider, original, proposal, auth)
            providers.append((original, result))
            return result

        patch.setattr(IdentityLocalActionProvider, "execute_in_uow", observe_provider)
        receipt = await _canonical_await(
            case.factory,
            case.actions.coordinator.execute(
                prepared.staged.proposal_id, prepared.grant.step_up_grant_id
            ),
        )
        require_writer_released(case, observed, start)
        assert len(providers) == 1 and providers[0][0] is observed.originals[0]
        session = observed.inserts[0][1]
        assert providers[0][1].enrollment_id == session.id
        assert providers[0][1].receipt == receipt
    assert receipt.outcome == "executed"
    assert session.state == "requested" and session.subject_id == owner.id
    assert session.consent_receipt_id == consent.id
    assert case.actions.endpoint.calls == external_calls
    after_grant = await read_grant(case, prepared.grant.step_up_grant_id)
    assert after_grant == {**prepared.row, "consumed_at": utc_storage(case.clock.now())}

    async def read_durable():
        async with owner_original(case.factory) as original:
            await case.actions.coordinator.require_durable_acceptance_in_uow(
                original,
                proposal_id=prepared.staged.proposal_id,
                grant_id=prepared.grant.step_up_grant_id,
                claim_id=None,
                provider_name=None,
                receipt=receipt,
            )
            row = await original.run_sync(
                lambda tx: tuple(
                    tx.exec_driver_sql(
                        "SELECT id,subject_id,auth_receipt_id,consent_receipt_id,state "
                        "FROM enrollment_sessions WHERE id=?",
                        (str(session.id),),
                    ).one()
                )
            )
            qualification = await original.owner_lockout.require_current_qualification_in_uow(
                ready.qualified.run.scope, now=case.clock.now()
            )
            await original.rollback()
        assert original.terminal_release_complete and original.transaction_outcome.exit_complete
        return row, qualification

    row, qualification = await _canonical_await(case.factory, read_durable())
    assert row == (
        str(session.id),
        str(owner.id),
        str(prepared.grant.step_up_grant_id),
        str(consent.id),
        "requested",
    )
    assert qualification == ready.qualified.receipt
    assert ready.qualified.run.scope.execution_provenance == "offline_fixture"
