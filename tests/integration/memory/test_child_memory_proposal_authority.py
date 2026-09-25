from __future__ import annotations

from collections.abc import AsyncIterator, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Protocol, cast
from uuid import UUID, uuid4

import pytest
import pytest_asyncio
from alembic import command
from alembic.config import Config
from pydantic import BaseModel, ValidationError
from sqlalchemy import Engine, event
from tuntun_contracts.actions import ActionBinding
from tuntun_contracts.base import Commitment, Sensitivity, canonical_bytes, canonical_mapping_bytes
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.memory import (
    ApprovedMemory,
    DecideMemoryProposal,
    MemoryAudience,
    MemoryProposal,
    MemoryProposalDraft,
    PreferenceContent,
    ProposalContext,
    WorkingContent,
)
from tuntun_contracts.policy import AssuranceLevel, AuthContext
from tuntun_contracts.provider import RouteAuthorization
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.adapters.sqlcipher.local_memory import _child_proposal_authority
from tuntun_core.adapters.sqlcipher.memory_repository import SqlMemoryRepository
from tuntun_core.bootstrap.action_memory import (
    ActionMemoryRuntime,
    build_sqlcipher_action_memory_runtime,
)
from tuntun_core.bootstrap.container import (
    build_task1_identity_container,
)
from tuntun_core.domain.profile import ConsentPurpose, ConsentReceipt, GrantConsent
from tuntun_core.services.budget.evidence import BudgetEvidenceService
from tuntun_core.services.identity.consent import ConsentService, _subject_consent_receipt_fields
from tuntun_core.services.identity.runtime import HmacReceiptSigner
from tuntun_core.services.memory.child_authority import AuthenticatedChildMemoryProposalAuthority
from tuntun_core.services.providers.output_pipeline import OutputContext, ValidatedAssistantOutput
from tuntun_core.services.providers.output_validator import AssistantTurn
from tuntun_core.services.providers.response_receipts import VerifiedProviderResponseReceipt
from tuntun_core.services.storage_time import utc_storage
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol

from tests.identity_support import (
    build_test_task1_accounting_factory,
    task1_test_identity_keys,
)

_DATABASE_KEY = bytes(range(32))
_NOW = datetime(2026, 9, 20, 5, 0, tzinfo=UTC)


class _Clock:
    current: datetime = _NOW

    def now(self) -> datetime:
        return self.current

    def monotonic(self) -> float:
        return _NOW.timestamp()


class _Row(Protocol):
    @property
    def _mapping(self) -> Mapping[str, object]: ...


@dataclass(frozen=True, slots=True)
class _Harness:
    engine: Engine
    factory: Any
    runtime: ActionMemoryRuntime
    household_id: UUID
    guardian_id: UUID
    child_id: UUID
    current_consent_id: UUID
    session_id: UUID
    turn_id: UUID
    clock: _Clock
    consents: ConsentService


def _migration_config(path: Path) -> Config:
    config = Config("apps/core/alembic.ini")
    config.attributes["sqlcipher_path"] = path
    config.attributes["sqlcipher_key"] = _DATABASE_KEY
    return config


@pytest_asyncio.fixture(params=("k2", "n1"))
async def child_runtime(tmp_path: Path, request: pytest.FixtureRequest) -> AsyncIterator[_Harness]:
    private = tmp_path / "private"
    private.mkdir(mode=0o700)
    path = private / "child-authority.db"
    command.upgrade(_migration_config(path), "head")
    engine = create_sqlcipher_engine(path, _DATABASE_KEY)
    keys = task1_test_identity_keys()
    clock = _Clock()
    household_id, guardian_id, child_id = uuid4(), uuid4(), uuid4()
    current_consent_id, session_id, turn_id = uuid4(), uuid4(), uuid4()
    expires_at = _NOW + timedelta(days=365)
    signer = HmacReceiptSigner(keys.receipt.root_key, key_id=keys.receipt.key_id)
    commitment_key_id, receipt_hmac = signer.sign_fields(
        "subject_consent_receipt",
        _subject_consent_receipt_fields(
            household_id=household_id,
            subject_id=child_id,
            purpose=ConsentPurpose.CHILD_DURABLE_MEMORY,
            actor_id=guardian_id,
            guardian_id=guardian_id,
            guardian_generation=1,
            granted=True,
            policy_version="phase1-v1",
            disclosure_version="phase1-disclosure-v1",
            created_at=_NOW,
            expires_at=expires_at,
        ),
    )
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
            "VALUES(?,?,?,?)",
            (str(household_id), b"household", "Asia/Singapore", utc_storage(_NOW)),
        )
        for subject_id, profile_class, parent_id, parent_generation in (
            (guardian_id, "adult", None, 0),
            (child_id, cast(str, request.param), guardian_id, 1),
        ):
            connection.exec_driver_sql(
                "INSERT INTO subjects "
                "(id,household_id,guardian_id,guardian_generation,profile_class,"
                "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
                "active,authority_generation,version,next_reenrollment_reminder_at,"
                "created_at,updated_at,revoked_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    str(subject_id),
                    str(household_id),
                    None if parent_id is None else str(parent_id),
                    parent_generation,
                    profile_class,
                    b"p" * 28,
                    None,
                    b"[]",
                    1,
                    1,
                    1,
                    None,
                    utc_storage(_NOW),
                    utc_storage(_NOW),
                    None,
                ),
            )
        connection.exec_driver_sql(
            "INSERT INTO consent_receipts "
            "(id,household_id,subject_id,actor_id,guardian_id,guardian_generation,purpose,"
            "granted,policy_version,disclosure_version,commitment_key_id,receipt_hmac,"
            "created_at,expires_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                str(current_consent_id),
                str(household_id),
                str(child_id),
                str(guardian_id),
                str(guardian_id),
                1,
                ConsentPurpose.CHILD_DURABLE_MEMORY.value,
                1,
                "phase1-v1",
                "phase1-disclosure-v1",
                commitment_key_id,
                receipt_hmac,
                utc_storage(_NOW),
                utc_storage(expires_at),
            ),
        )
        connection.exec_driver_sql(
            "UPDATE subjects SET current_consent_receipt_ids=? WHERE id=?",
            (f'["{current_consent_id}"]'.encode("ascii"), str(child_id)),
        )
    factory, factory_budget_guard = build_test_task1_accounting_factory(engine, clock, keys)
    identity = build_task1_identity_container(
        factory,
        clock,
        keys,
        budget_guard=factory_budget_guard,
        action_authorities_installed=True,
    )
    runtime = build_sqlcipher_action_memory_runtime(
        factory,
        clock,
        keys,
        identity_services=identity.identity_services,
        budget_evidence=BudgetEvidenceService(bytes(range(32)), "budget-evidence-v1", clock),
    )
    try:
        yield _Harness(
            engine,
            factory,
            runtime,
            household_id,
            guardian_id,
            child_id,
            current_consent_id,
            session_id,
            turn_id,
            clock,
            identity.identity_services.consents,
        )
    finally:
        await factory.aclose()
        engine.dispose()


async def _actual_provider_output(
    harness: _Harness,
) -> tuple[ValidatedAssistantOutput, OutputContext]:
    keys = task1_test_identity_keys()
    route = RouteAuthorization(
        authorization_id=uuid4(),
        request_id=uuid4(),
        attempt_id=uuid4(),
        purpose="cloud_reasoning",
        household_id=harness.household_id,
        subject_id=harness.child_id,
        session_id=harness.session_id,
        turn_id=harness.turn_id,
        provider="openai",
        model="gpt-5.6-sol",
        request_commitment=commit_private(
            keys.action_parameters.root_key,
            keys.action_parameters.key_id,
            "test.request",
            b"request",
        ),
        max_input_bytes=32_000,
        max_input_units=8_000,
        privacy_receipt_id=uuid4(),
        consent_receipt_ids=(harness.current_consent_id,),
        budget_reservation_id=uuid4(),
        maximum_sensitivity=Sensitivity.PERSONAL,
        expires_at=_NOW + timedelta(minutes=5),
    )
    turn = AssistantTurn.model_validate(
        {
            "answer_text": "Okay",
            "answer_language": "en",
            "memory_proposals": (
                {
                    "kind": "remember_preference",
                    "subject_ref": "subject:current",
                    "category": "voice",
                    "key": "detail",
                    "value": "brief",
                    "confidence_micros": 900_000,
                    "reason": "asked",
                },
            ),
            "action_proposals": (),
            "uncertainty_micros": 100_000,
        }
    )
    response_commitment = commit_private(
        keys.receipt.root_key,
        keys.receipt.key_id,
        "provider.response.assistant-turn.v1",
        canonical_bytes(turn),
    )
    receipt = harness.runtime.provider_response_receipts._build_receipt(  # type: ignore[attr-defined]
        route,
        response_commitment,
        _NOW,
    )
    # Provider-call persistence is outside this test's memory boundary. Seed a real,
    # production-signed receipt while deliberately omitting the unrelated call graph.
    raw = harness.engine.raw_connection()
    try:
        raw.execute("PRAGMA foreign_keys=OFF")
        raw.execute(
            "INSERT INTO provider_response_receipts "
            "(id,request_id,attempt_id,authorization_id,household_id,subject_id,session_id,"
            "turn_id,provider,model,output_schema_version,response_hmac_key_id,"
            "response_hmac_b64,receipt_hmac_key_id,receipt_hmac_b64,produced_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                str(receipt.receipt_id),
                str(receipt.request_id),
                str(receipt.attempt_id),
                str(receipt.authorization_id),
                str(receipt.household_id),
                str(receipt.subject_id),
                str(receipt.session_id),
                str(receipt.turn_id),
                receipt.provider,
                receipt.model,
                receipt.output_schema_version,
                receipt.response_commitment.key_id,
                receipt.response_commitment.value_b64,
                receipt.receipt_hmac_key_id,
                receipt.receipt_hmac_b64,
                utc_storage(receipt.produced_at),
            ),
        )
        raw.commit()
    finally:
        raw.close()
    return (
        ValidatedAssistantOutput(
            turn=turn,
            route=route,
            response_receipt=VerifiedProviderResponseReceipt(receipt),
        ),
        OutputContext(
            household_id=harness.household_id,
            subject_id=harness.child_id,
            session_id=harness.session_id,
            turn_id=harness.turn_id,
        ),
    )


async def _actual_mapped_draft(
    harness: _Harness,
    output: ValidatedAssistantOutput,
    context: OutputContext,
) -> tuple[MemoryProposalDraft, ProposalContext]:
    async with harness.factory() as uow:
        verified = await harness.runtime.provider_response_receipts.require_exact_turn_in_uow(
            uow,
            output.response_receipt.receipt_id,
            output.route,
            output.turn,
        )
        mapper = await harness.runtime.proposal_stager._mapper_factory.create(  # type: ignore[attr-defined]
            uow,
            verified,
            output,
            context,
        )
        draft = mapper.map_memory(
            output.turn.memory_proposals[0],
            context.household_id,
            context.subject_id,
            context.session_id,
            context.turn_id,
            index=0,
        )
        await uow.rollback()
    return draft, ProposalContext(
        household_id=context.household_id,
        subject_id=context.subject_id,
        actor_subject_id=context.subject_id,
        session_id=context.session_id,
        turn_id=context.turn_id,
    )


def _read_proposal_authority_rows(tx: UnitOfWorkProtocol) -> tuple[dict[str, object], ...]:
    return tuple(
        dict(cast(_Row, row)._mapping)
        for row in tx.exec_driver_sql(
            "SELECT proposal_id,subject_id,child_consent_receipt_id,guardian_id,"
            "guardian_generation,subject_authority_generation "
            "FROM memory_proposal_child_authorities"
        ).fetchall()
    )


def _frozen_rows(harness: _Harness) -> tuple[tuple[tuple[object, ...], ...], ...]:
    with harness.engine.connect() as connection:
        return tuple(
            tuple(tuple(row) for row in connection.exec_driver_sql(f"SELECT * FROM {table}"))
            for table in ("memory_proposals", "memory_proposal_child_authorities", "memory_records")
        )


def _alter_draft(draft: MemoryProposalDraft, **changes: object) -> MemoryProposalDraft:
    return MemoryProposalDraft.model_validate(
        {**draft.model_dump(mode="python"), **changes}, strict=True
    )


async def _replace_consent_through_real_service(
    harness: _Harness, guardian_id: UUID, guardian_generation: int
) -> ConsentReceipt:
    keys = task1_test_identity_keys()
    parameters = {
        "disclosure_version": "phase1-disclosure-v1",
        "expected_latest_receipt_id": str(harness.current_consent_id),
        "guardian_generation": guardian_generation,
        "policy_version": "phase1-v1",
        "purpose": ConsentPurpose.CHILD_DURABLE_MEMORY.value,
        "subject_id": str(harness.child_id),
    }
    binding = ActionBinding(
        household_id=harness.household_id,
        proposal_id=uuid4(),
        turn_id=harness.turn_id,
        idempotency_key=uuid4(),
        action_name="consent.grant",
        resource_type="consent",
        resource_id=harness.child_id,
        parameter_commitment=commit_private(
            keys.action_parameters.root_key,
            keys.action_parameters.key_id,
            "action.parameters",
            canonical_mapping_bytes(parameters),
        ),
        policy_version="phase1-v1",
        session_id=harness.session_id,
        subject_id=guardian_id,
    )
    command = GrantConsent(
        subject_id=harness.child_id,
        actor_id=guardian_id,
        purpose=ConsentPurpose.CHILD_DURABLE_MEMORY,
        expected_latest_receipt_id=harness.current_consent_id,
        guardian_generation=guardian_generation,
        action_binding=binding,
    )
    # Credential-boundary fixture only. Consent binding verification, HMAC signing,
    # persistence and currentness are real; this is not child-memory approval.
    auth = AuthContext(
        grant_id=uuid4(),
        subject_id=guardian_id,
        binding=binding,
        assurance=AssuranceLevel.PASSKEY_VERIFIED,
        assurance_source="passkey",
        consumed_at=harness.clock.now(),
    )
    receipt = await harness.consents.grant(command, auth)
    assert type(receipt) is ConsentReceipt
    assert receipt.id != harness.current_consent_id
    assert (
        await harness.consents.require_current(
            harness.child_id, ConsentPurpose.CHILD_DURABLE_MEMORY, harness.clock.now()
        )
        == receipt
    )
    return receipt


@pytest.mark.asyncio
@pytest.mark.parametrize("authority_change", ("receipt", "guardian_generation", "guardian_id"))
async def test_retry_with_real_replacement_consent_reaches_frozen_authority_comparison(
    child_runtime: _Harness,
    authority_change: str,
) -> None:
    output, output_context = await _actual_provider_output(child_runtime)
    draft, context = await _actual_mapped_draft(child_runtime, output, output_context)
    await child_runtime.runtime.proposal_stager.stage(output, output_context)
    before = _frozen_rows(child_runtime)
    child_runtime.clock.current += timedelta(minutes=1)
    guardian_id = child_runtime.guardian_id
    guardian_generation = 1 if authority_change == "receipt" else 2
    with child_runtime.engine.begin() as connection:
        if authority_change == "guardian_id":
            guardian_id = uuid4()
            connection.exec_driver_sql(
                "INSERT INTO subjects SELECT ?,household_id,guardian_id,guardian_generation,"
                "profile_class,encrypted_display_label,encrypted_persona_traits,"
                "current_consent_receipt_ids,active,authority_generation,version,"
                "next_reenrollment_reminder_at,created_at,updated_at,revoked_at "
                "FROM subjects WHERE id=?",
                (str(guardian_id), str(child_runtime.guardian_id)),
            )
        if authority_change != "receipt":
            connection.exec_driver_sql(
                "UPDATE subjects SET guardian_id=?,guardian_generation=? WHERE id=?",
                (str(guardian_id), guardian_generation, str(child_runtime.child_id)),
            )
    receipt = await _replace_consent_through_real_service(
        child_runtime, guardian_id, guardian_generation
    )
    assert receipt.guardian_id == guardian_id
    assert receipt.guardian_generation == guardian_generation
    assert _frozen_rows(child_runtime) == before

    with pytest.raises(PermissionError, match="^child memory proposal authority changed$"):
        await child_runtime.runtime.memory_proposals.stage(draft, context)

    assert _frozen_rows(child_runtime) == before


@pytest.mark.asyncio
async def test_retry_allows_current_child_class_transition_preserving_original_envelope(
    child_runtime: _Harness,
) -> None:
    output, output_context = await _actual_provider_output(child_runtime)
    draft, context = await _actual_mapped_draft(child_runtime, output, output_context)
    await child_runtime.runtime.proposal_stager.stage(output, output_context)
    before = _frozen_rows(child_runtime)
    with child_runtime.engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE subjects SET profile_class=CASE profile_class "
            "WHEN 'k2' THEN 'n1' ELSE 'k2' END WHERE id=?",
            (str(child_runtime.child_id),),
        )
    current = await child_runtime.consents.require_current(
        child_runtime.child_id, ConsentPurpose.CHILD_DURABLE_MEMORY, child_runtime.clock.now()
    )
    assert current.id == child_runtime.current_consent_id

    try:
        result = await child_runtime.runtime.memory_proposals.stage(draft, context)
        assert result.status == "pending"
    finally:
        assert _frozen_rows(child_runtime) == before


@pytest.mark.asyncio
async def test_captured_child_retry_cannot_bypass_authority_after_current_adult_transition(
    child_runtime: _Harness,
) -> None:
    output, output_context = await _actual_provider_output(child_runtime)
    draft, context = await _actual_mapped_draft(child_runtime, output, output_context)
    await child_runtime.runtime.proposal_stager.stage(output, output_context)
    before = _frozen_rows(child_runtime)
    with child_runtime.engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE subjects SET profile_class='adult',guardian_id=NULL,guardian_generation=0 "
            "WHERE id=?",
            (str(child_runtime.child_id),),
        )

    with pytest.raises(PermissionError, match="^child memory proposal authority changed$"):
        await child_runtime.runtime.memory_proposals.stage(draft, context)

    assert _frozen_rows(child_runtime) == before


@pytest.mark.asyncio
async def test_ordinary_adult_retry_preserves_rows_without_child_authority(
    child_runtime: _Harness,
) -> None:
    output, output_context = await _actual_provider_output(child_runtime)
    mapped, child_context = await _actual_mapped_draft(child_runtime, output, output_context)
    draft = _alter_draft(
        mapped, subject_id=child_runtime.guardian_id, audience=MemoryAudience.SUBJECT_PRIVATE
    )
    context = ProposalContext.model_validate(
        {
            **child_context.model_dump(mode="python"),
            "subject_id": child_runtime.guardian_id,
            "actor_subject_id": child_runtime.guardian_id,
        },
        strict=True,
    )
    first = await child_runtime.runtime.memory_proposals.stage(draft, context)
    before = _frozen_rows(child_runtime)
    assert before[1] == ()
    child_runtime.clock.current += timedelta(minutes=1)
    retry = await child_runtime.runtime.memory_proposals.stage(draft, context)
    assert retry == first
    assert _frozen_rows(child_runtime) == before


@pytest.mark.asyncio
async def test_actual_assistant_stager_captures_exact_child_authority_without_memory_write(
    child_runtime: _Harness,
) -> None:
    output, context = await _actual_provider_output(child_runtime)

    result = await child_runtime.runtime.proposal_stager.stage(output, context)

    (proposal_id,) = result.memory_proposal_ids
    async with child_runtime.factory() as uow:
        rows = await uow.run_sync(_read_proposal_authority_rows)
        memory_count = await uow.run_sync(
            lambda tx: int(tx.exec_driver_sql("SELECT count(*) FROM memory_records").scalar_one())
        )
        grant_count = await uow.run_sync(
            lambda tx: int(
                tx.exec_driver_sql("SELECT count(*) FROM authentication_grants").scalar_one()
            )
        )
        await uow.rollback()
    assert len(rows) == 1
    assert rows[0]["proposal_id"] == str(proposal_id)
    assert rows[0]["subject_id"] == str(child_runtime.child_id)
    assert rows[0]["child_consent_receipt_id"] == str(child_runtime.current_consent_id)
    assert rows[0]["guardian_id"] == str(child_runtime.guardian_id)
    assert rows[0]["guardian_generation"] == 1
    assert rows[0]["subject_authority_generation"] == 1
    assert memory_count == 0
    assert grant_count == 0


@pytest.mark.asyncio
async def test_unchanged_retry_preserves_every_stored_field_after_capture_clock_advances(
    child_runtime: _Harness,
) -> None:
    output, output_context = await _actual_provider_output(child_runtime)
    draft, context = await _actual_mapped_draft(child_runtime, output, output_context)
    await child_runtime.runtime.proposal_stager.stage(output, output_context)
    before = _frozen_rows(child_runtime)
    child_runtime.clock.current += timedelta(minutes=1)
    assert child_runtime.clock.now() < draft.expires_at
    current = await child_runtime.consents.require_current(
        child_runtime.child_id, ConsentPurpose.CHILD_DURABLE_MEMORY, child_runtime.clock.now()
    )
    assert current.id == child_runtime.current_consent_id

    result = await child_runtime.runtime.memory_proposals.stage(draft, context)

    assert result.status == "pending"
    assert result.draft == draft
    assert _frozen_rows(child_runtime) == before


@pytest.mark.asyncio
async def test_isolated_child_generation_retry_reaches_frozen_authority_comparison(
    child_runtime: _Harness,
) -> None:
    output, output_context = await _actual_provider_output(child_runtime)
    draft, context = await _actual_mapped_draft(child_runtime, output, output_context)
    await child_runtime.runtime.proposal_stager.stage(output, output_context)
    before = _frozen_rows(child_runtime)
    with child_runtime.engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE subjects SET authority_generation=2 WHERE id=?",
            (str(child_runtime.child_id),),
        )
    current = await child_runtime.consents.require_current(
        child_runtime.child_id, ConsentPurpose.CHILD_DURABLE_MEMORY, child_runtime.clock.now()
    )
    assert current.id == child_runtime.current_consent_id
    assert current.guardian_generation == 1
    with pytest.raises(PermissionError, match="^child memory proposal authority changed$"):
        await child_runtime.runtime.memory_proposals.stage(draft, context)
    assert _frozen_rows(child_runtime) == before


@pytest.mark.asyncio
async def test_production_envelope_serialization_and_stage_result_are_detached_immutable_data(
    child_runtime: _Harness,
) -> None:
    output, output_context = await _actual_provider_output(child_runtime)
    draft, context = await _actual_mapped_draft(child_runtime, output, output_context)
    await child_runtime.runtime.proposal_stager.stage(output, output_context)

    def read_production_envelope_json(tx: UnitOfWorkProtocol) -> str:
        envelope = _child_proposal_authority(tx, draft.proposal_id, 1)
        assert type(envelope) is AuthenticatedChildMemoryProposalAuthority
        commitments = child_runtime.runtime.memory_proposals._child_authority_commitments
        assert commitments is not None
        commitments.require_proposal(draft, context, envelope)
        # Internal BaseModels stay inside the worker. Only immutable serialized
        # data crosses this boundary; the actual parser and HMAC verifier are used.
        return envelope.model_dump_json()

    async with child_runtime.factory() as uow:
        serialized = await uow.run_sync(read_production_envelope_json)
        staged = await child_runtime.runtime.memory_proposals.stage_in_uow(uow, draft, context)
        await uow.rollback()
    assert type(serialized) is str
    envelope = AuthenticatedChildMemoryProposalAuthority.model_validate_json(
        serialized, strict=True
    )
    assert type(envelope) is AuthenticatedChildMemoryProposalAuthority
    assert type(staged) is MemoryProposal
    assert type(staged.draft) is MemoryProposalDraft
    assert staged.draft == draft

    def require_data_only(value: object) -> None:
        if isinstance(value, BaseModel):
            assert type(value) in {AuthenticatedChildMemoryProposalAuthority, Commitment}
            assert value.model_config["frozen"] is True
            for field in type(value).model_fields:
                require_data_only(getattr(value, field))
        else:
            assert type(value) in {UUID, datetime, int, str, type(None)}

    require_data_only(envelope)
    original = envelope.model_dump_json()
    with pytest.raises(ValidationError, match="frozen_instance"):
        envelope.guardian_generation = 2
    with pytest.raises(ValidationError, match="frozen_instance"):
        envelope.commitment.key_id = "changed"
    assert envelope.model_dump_json() == original
    assert envelope.child_consent_receipt_id == child_runtime.current_consent_id
    with pytest.raises(ValidationError, match="frozen_instance"):
        staged.status = "approved"
    with pytest.raises(ValidationError, match="frozen_instance"):
        staged.draft.reason = "changed"


def _approved_memory(
    harness: _Harness,
    *,
    memory_id: UUID | None = None,
    subject_id: UUID | None = None,
) -> ApprovedMemory:
    return ApprovedMemory(
        memory_id=memory_id or uuid4(),
        household_id=harness.household_id,
        subject_id=subject_id or harness.child_id,
        content=PreferenceContent(
            kind="preference",
            category="voice",
            key="detail",
            value="brief",
            strength_micros=900_000,
        ),
        audience=(
            MemoryAudience.GUARDIAN_CHILD
            if subject_id in {None, harness.child_id}
            else MemoryAudience.SUBJECT_PRIVATE
        ),
        sensitivity=Sensitivity.PERSONAL,
        approved_proposal_id=uuid4(),
        source_receipt_ids=(uuid4(),),
        valid_until=None,
    )


def _insert_legacy_child_memory_fixture_sql(
    harness: _Harness,
    memory: ApprovedMemory,
) -> None:
    with harness.engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO memory_records "
            "(memory_id,household_id,subject_id,version,kind,audience,sensitivity,content_json,"
            "approved_proposal_id,source_receipt_ids_json,valid_until,created_at,updated_at,"
            "deleted_at,deleted_by_subject_id,deleted_proposal_id) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                str(memory.memory_id),
                str(memory.household_id),
                str(memory.subject_id),
                1,
                "preference",
                memory.audience.value,
                memory.sensitivity.value,
                memory.content.model_dump_json(),
                str(memory.approved_proposal_id),
                f'["{memory.source_receipt_ids[0]}"]',
                None,
                utc_storage(_NOW),
                utc_storage(_NOW),
                None,
                None,
                None,
            ),
        )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "target_state", ("matching", "missing", "deleted", "wrong_child", "wrong_household", "stale")
)
async def test_child_replacement_stage_checks_exact_target_metadata_before_body_or_writes(
    child_runtime: _Harness,
    target_state: str,
) -> None:
    output, output_context = await _actual_provider_output(child_runtime)
    mapped, context = await _actual_mapped_draft(child_runtime, output, output_context)
    target = _approved_memory(child_runtime)
    # Historical raw SQL fixture only: no successful child approval is claimed.
    if target_state != "missing":
        _insert_legacy_child_memory_fixture_sql(child_runtime, target)
        with child_runtime.engine.begin() as connection:
            if target_state == "deleted":
                connection.exec_driver_sql(
                    "UPDATE memory_records SET deleted_at=?,deleted_by_subject_id=?,"
                    "deleted_proposal_id=? WHERE memory_id=?",
                    (
                        utc_storage(_NOW),
                        str(child_runtime.guardian_id),
                        str(uuid4()),
                        str(target.memory_id),
                    ),
                )
            elif target_state == "wrong_child":
                other_child_id = uuid4()
                connection.exec_driver_sql(
                    "INSERT INTO subjects SELECT ?,household_id,guardian_id,guardian_generation,"
                    "profile_class,encrypted_display_label,encrypted_persona_traits,"
                    "current_consent_receipt_ids,active,authority_generation,version,"
                    "next_reenrollment_reminder_at,created_at,updated_at,revoked_at "
                    "FROM subjects WHERE id=?",
                    (str(other_child_id), str(child_runtime.child_id)),
                )
                connection.exec_driver_sql(
                    "UPDATE memory_records SET subject_id=? WHERE memory_id=?",
                    (str(other_child_id), str(target.memory_id)),
                )
            elif target_state == "wrong_household":
                other_household_id = uuid4()
                connection.exec_driver_sql(
                    "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
                    "VALUES(?,?,?,?)",
                    (str(other_household_id), b"elsewhere", "Asia/Singapore", utc_storage(_NOW)),
                )
                connection.exec_driver_sql(
                    "UPDATE memory_records SET household_id=? WHERE memory_id=?",
                    (str(other_household_id), str(target.memory_id)),
                )
            elif target_state == "stale":
                connection.exec_driver_sql(
                    "UPDATE memory_records SET version=2 WHERE memory_id=?",
                    (str(target.memory_id),),
                )
    draft = _alter_draft(
        mapped, operation="replace", target_memory_id=target.memory_id, expected_version=1
    )
    before = _frozen_rows(child_runtime)
    target_reads: list[str] = []

    def require_metadata_query(
        _connection: object,
        _cursor: object,
        statement: str,
        _parameters: object,
        _execution_context: object,
        _executemany: bool,
    ) -> None:
        if "FROM memory_records" in statement:
            target_reads.append(statement)
            assert statement == (
                "SELECT household_id,subject_id,version FROM memory_records "
                "WHERE memory_id=? AND deleted_at IS NULL"
            ), "replacement staging must not access the legacy memory body"

    event.listen(child_runtime.engine, "before_cursor_execute", require_metadata_query)
    try:
        if target_state == "matching":
            staged = await child_runtime.runtime.memory_proposals.stage(draft, context)
            assert staged.status == "pending"
        else:
            with pytest.raises(PermissionError, match="^child memory replacement target invalid$"):
                await child_runtime.runtime.memory_proposals.stage(draft, context)
    finally:
        event.remove(child_runtime.engine, "before_cursor_execute", require_metadata_query)
    assert len(target_reads) == 1
    after = _frozen_rows(child_runtime)
    if target_state == "matching":
        assert len(after[0]) == len(after[1]) == 1
        assert after[2] == before[2]
        with child_runtime.engine.connect() as connection:
            authority_target = connection.exec_driver_sql(
                "SELECT target_memory_id,target_memory_version "
                "FROM memory_proposal_child_authorities"
            ).one()
            assert tuple(authority_target) == (str(target.memory_id), 1)
    else:
        assert after == before


def _auth(harness: _Harness, action_name: str, resource_id: UUID) -> AuthContext:
    commitment = Commitment(
        algorithm="HMAC-SHA-256",
        key_id="child-negative-test-v1",
        value_b64="A" * 43 + "=",
    )
    proposal_id = uuid4()
    return AuthContext(
        grant_id=uuid4(),
        subject_id=harness.child_id,
        binding=ActionBinding(
            household_id=harness.household_id,
            proposal_id=proposal_id,
            turn_id=harness.turn_id,
            idempotency_key=uuid4(),
            action_name=action_name,
            resource_type="memory",
            resource_id=resource_id,
            parameter_commitment=commitment,
            policy_version="phase1-v1",
            session_id=harness.session_id,
            subject_id=harness.child_id,
        ),
        assurance=AssuranceLevel.CONFIRMED,
        assurance_source="explicit_confirmation",
        consumed_at=_NOW,
    )


@pytest.mark.asyncio
async def test_public_repository_denies_child_create_replace_and_delete_without_mutation(
    child_runtime: _Harness,
) -> None:
    repository = SqlMemoryRepository(child_runtime.factory, _Clock())
    new_child = _approved_memory(child_runtime)
    with pytest.raises(PermissionError, match="action-backed approval"):
        await repository.create(new_child)

    stored = _approved_memory(child_runtime)
    _insert_legacy_child_memory_fixture_sql(child_runtime, stored)
    supplied_adult = _approved_memory(
        child_runtime,
        memory_id=stored.memory_id,
        subject_id=child_runtime.guardian_id,
    )
    with child_runtime.engine.connect() as connection:
        before = connection.exec_driver_sql(
            "SELECT * FROM memory_records WHERE memory_id=?",
            (str(stored.memory_id),),
        ).one()
    with pytest.raises(PermissionError, match="action-backed approval"):
        await repository.replace(stored.memory_id, 1, supplied_adult)
    with pytest.raises(PermissionError, match="action-backed approval"):
        await repository.delete(
            stored.memory_id,
            1,
            _auth(child_runtime, "memory.delete", stored.memory_id),
            uuid4(),
        )
    with child_runtime.engine.connect() as connection:
        after = connection.exec_driver_sql(
            "SELECT * FROM memory_records WHERE memory_id=?",
            (str(stored.memory_id),),
        ).one()
        total = connection.exec_driver_sql("SELECT count(*) FROM memory_records").scalar_one()
    assert after == before
    assert total == 1


@pytest.mark.asyncio
async def test_legacy_child_decide_denies_before_status_or_record_mutation(
    child_runtime: _Harness,
) -> None:
    output, context = await _actual_provider_output(child_runtime)
    result = await child_runtime.runtime.proposal_stager.stage(output, context)
    (proposal_id,) = result.memory_proposal_ids

    with pytest.raises(PermissionError, match="action-backed approval"):
        await child_runtime.runtime.memory_proposals.decide(
            DecideMemoryProposal(
                proposal_id=proposal_id,
                decision="approve",
                edited_content=None,
                expected_version=1,
            ),
            _auth(child_runtime, "memory.approve", proposal_id),
        )

    with child_runtime.engine.connect() as connection:
        status = connection.exec_driver_sql(
            "SELECT status FROM memory_proposals WHERE proposal_id=?",
            (str(proposal_id),),
        ).scalar_one()
        count = connection.exec_driver_sql("SELECT count(*) FROM memory_records").scalar_one()
    assert status == "pending"
    assert count == 0


@pytest.mark.asyncio
async def test_retry_denies_changed_guardian_authority_without_rewriting_snapshot(
    child_runtime: _Harness,
) -> None:
    output, context = await _actual_provider_output(child_runtime)
    await child_runtime.runtime.proposal_stager.stage(output, context)
    with child_runtime.engine.connect() as connection:
        before = connection.exec_driver_sql("SELECT * FROM memory_proposal_child_authorities").one()
    with child_runtime.engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE subjects SET guardian_generation=2,authority_generation=2 WHERE id=?",
            (str(child_runtime.child_id),),
        )

    with pytest.raises(PermissionError, match="^child durable memory consent required$"):
        await child_runtime.runtime.proposal_stager.stage(output, context)

    with child_runtime.engine.connect() as connection:
        after = connection.exec_driver_sql("SELECT * FROM memory_proposal_child_authorities").one()
    assert after == before


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "consent_failure",
    (
        "missing",
        "expired",
        "revoked",
        "bad_hmac",
        "guardian_inactive",
        "guardian_wrong_household",
        "guardian_ineligible",
    ),
)
async def test_new_child_stage_denies_invalid_current_authority_without_writes(
    child_runtime: _Harness,
    consent_failure: str,
) -> None:
    output, context = await _actual_provider_output(child_runtime)
    with child_runtime.engine.begin() as connection:
        if consent_failure == "missing":
            connection.exec_driver_sql(
                "DELETE FROM consent_receipts WHERE id=?",
                (str(child_runtime.current_consent_id),),
            )
        elif consent_failure == "expired":
            connection.exec_driver_sql(
                "UPDATE consent_receipts SET expires_at=? WHERE id=?",
                (
                    utc_storage(_NOW),
                    str(child_runtime.current_consent_id),
                ),
            )
        elif consent_failure == "revoked":
            connection.exec_driver_sql(
                "UPDATE consent_receipts SET granted=0 WHERE id=?",
                (str(child_runtime.current_consent_id),),
            )
        elif consent_failure == "bad_hmac":
            connection.exec_driver_sql(
                "UPDATE consent_receipts SET receipt_hmac=? WHERE id=?",
                (b"x" * 32, str(child_runtime.current_consent_id)),
            )
        elif consent_failure == "guardian_inactive":
            connection.exec_driver_sql(
                "UPDATE subjects SET active=0,revoked_at=? WHERE id=?",
                (utc_storage(_NOW), str(child_runtime.guardian_id)),
            )
        elif consent_failure == "guardian_wrong_household":
            household_id = uuid4()
            connection.exec_driver_sql(
                "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
                "VALUES(?,?,?,?)",
                (str(household_id), b"elsewhere", "Asia/Singapore", utc_storage(_NOW)),
            )
            connection.exec_driver_sql(
                "UPDATE subjects SET household_id=? WHERE id=?",
                (str(household_id), str(child_runtime.guardian_id)),
            )
        else:
            connection.exec_driver_sql(
                "UPDATE subjects SET profile_class='k2',guardian_id=?,guardian_generation=1 "
                "WHERE id=?",
                (str(child_runtime.child_id), str(child_runtime.guardian_id)),
            )

    if consent_failure in {"guardian_wrong_household", "guardian_inactive"}:
        denial = "^memory proposal authorization denied$"
    elif consent_failure == "guardian_ineligible":
        denial = "^current active child guardian required$"
    else:
        denial = "^child durable memory consent required$"
    with pytest.raises(PermissionError, match=denial):
        await child_runtime.runtime.proposal_stager.stage(output, context)

    with child_runtime.engine.connect() as connection:
        assert connection.exec_driver_sql("SELECT count(*) FROM memory_proposals").scalar_one() == 0
        assert (
            connection.exec_driver_sql(
                "SELECT count(*) FROM memory_proposal_child_authorities"
            ).scalar_one()
            == 0
        )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "invalid_kind",
    ("working", "subject_private", "household_adults", "delete"),
)
async def test_child_draft_scope_denials_leave_no_proposal_or_authority(
    child_runtime: _Harness,
    invalid_kind: str,
) -> None:
    output, output_context = await _actual_provider_output(child_runtime)
    draft, context = await _actual_mapped_draft(child_runtime, output, output_context)
    if invalid_kind == "working":
        draft = _alter_draft(
            draft,
            content=WorkingContent(
                kind="working",
                state_summary="transient",
                unresolved_intents=(),
            ),
        )
    elif invalid_kind == "delete":
        draft = _alter_draft(
            draft,
            operation="delete",
            content=None,
            audience=None,
            target_memory_id=uuid4(),
            expected_version=1,
        )
    else:
        draft = _alter_draft(draft, audience=MemoryAudience(invalid_kind))

    with pytest.raises(PermissionError, match="child memory proposal authorization denied"):
        await child_runtime.runtime.memory_proposals.stage(draft, context)

    with child_runtime.engine.connect() as connection:
        assert connection.exec_driver_sql("SELECT count(*) FROM memory_proposals").scalar_one() == 0
        assert (
            connection.exec_driver_sql(
                "SELECT count(*) FROM memory_proposal_child_authorities"
            ).scalar_one()
            == 0
        )


@pytest.mark.asyncio
@pytest.mark.parametrize("snapshot_failure", ("missing", "commitment", "draft", "historical_class"))
async def test_child_retry_denies_missing_tampered_or_changed_original_snapshot(
    child_runtime: _Harness,
    snapshot_failure: str,
) -> None:
    output, output_context = await _actual_provider_output(child_runtime)
    draft, context = await _actual_mapped_draft(child_runtime, output, output_context)
    await child_runtime.runtime.proposal_stager.stage(output, output_context)
    with child_runtime.engine.connect() as connection:
        before_proposal = connection.exec_driver_sql("SELECT * FROM memory_proposals").one()
    if snapshot_failure == "missing":
        with child_runtime.engine.begin() as connection:
            connection.exec_driver_sql("DELETE FROM memory_proposal_child_authorities")
    elif snapshot_failure == "commitment":
        with child_runtime.engine.begin() as connection:
            commitment = Commitment(
                algorithm="HMAC-SHA-256",
                key_id=task1_test_identity_keys().action_parameters.key_id,
                value_b64="A" * 43 + "=",
            )
            connection.exec_driver_sql(
                "UPDATE memory_proposal_child_authorities SET commitment_json=?",
                (commitment.model_dump_json(),),
            )
    elif snapshot_failure == "historical_class":
        with child_runtime.engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE memory_proposal_child_authorities SET child_profile_class="
                "CASE child_profile_class WHEN 'k2' THEN 'n1' ELSE 'k2' END"
            )
    else:
        draft = _alter_draft(draft, reason="modified provider claim")
    before_attempt = _frozen_rows(child_runtime)

    message = (
        "^child memory proposal authority invalid$"
        if snapshot_failure == "historical_class"
        else None
    )
    with pytest.raises(PermissionError, match=message):
        await child_runtime.runtime.memory_proposals.stage(draft, context)
    assert _frozen_rows(child_runtime) == before_attempt

    with child_runtime.engine.connect() as connection:
        after_proposal = connection.exec_driver_sql("SELECT * FROM memory_proposals").one()
        memory_count = connection.exec_driver_sql(
            "SELECT count(*) FROM memory_records"
        ).scalar_one()
    assert after_proposal == before_proposal
    assert memory_count == 0


@pytest.mark.asyncio
async def test_expired_new_child_draft_and_caller_rollback_leave_no_rows(
    child_runtime: _Harness,
) -> None:
    output, output_context = await _actual_provider_output(child_runtime)
    draft, context = await _actual_mapped_draft(child_runtime, output, output_context)
    expired = _alter_draft(draft, proposal_id=uuid4(), expires_at=_NOW)
    proposal = await child_runtime.runtime.memory_proposals.stage(expired, context)
    assert proposal.status == "expired"

    rolled_back = _alter_draft(draft, proposal_id=uuid4(), idempotency_key=uuid4())
    async with child_runtime.factory() as uow:
        await child_runtime.runtime.memory_proposals.stage_in_uow(uow, rolled_back, context)
        in_transaction = await uow.run_sync(
            lambda tx: (
                int(tx.exec_driver_sql("SELECT count(*) FROM memory_proposals").scalar_one()),
                int(
                    tx.exec_driver_sql(
                        "SELECT count(*) FROM memory_proposal_child_authorities"
                    ).scalar_one()
                ),
            )
        )
        await uow.rollback()
    assert in_transaction == (1, 1)
    with child_runtime.engine.connect() as connection:
        assert connection.exec_driver_sql("SELECT count(*) FROM memory_proposals").scalar_one() == 0
        assert (
            connection.exec_driver_sql(
                "SELECT count(*) FROM memory_proposal_child_authorities"
            ).scalar_one()
            == 0
        )


@pytest.mark.asyncio
async def test_exception_after_both_stage_inserts_automatically_rolls_back_caller_uow(
    child_runtime: _Harness,
) -> None:
    output, output_context = await _actual_provider_output(child_runtime)
    draft, context = await _actual_mapped_draft(child_runtime, output, output_context)
    before = _frozen_rows(child_runtime)
    with pytest.raises(RuntimeError, match="caller failed after both inserts"):
        async with child_runtime.factory() as uow:
            await child_runtime.runtime.memory_proposals.stage_in_uow(uow, draft, context)
            counts = await uow.run_sync(
                lambda tx: tuple(
                    int(tx.exec_driver_sql(f"SELECT count(*) FROM {table}").scalar_one())
                    for table in ("memory_proposals", "memory_proposal_child_authorities")
                )
            )
            assert counts == (1, 1)
            raise RuntimeError("caller failed after both inserts")
    assert _frozen_rows(child_runtime) == before
