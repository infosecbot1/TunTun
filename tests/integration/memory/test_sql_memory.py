from __future__ import annotations

import asyncio
import sys
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Protocol, cast
from uuid import UUID, uuid4

import pytest
import rfc8785
from alembic import command
from alembic.config import Config
from rfc8785._impl import _Value as Rfc8785Value
from sqlalchemy import Engine, event
from sqlcipher3 import dbapi2 as sqlcipher3  # type: ignore[import-untyped]
from tuntun_contracts.actions import ActionBinding
from tuntun_contracts.base import Commitment, Sensitivity
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.memory import (
    ApprovedMemory,
    DecideMemoryProposal,
    EpisodicContent,
    MemoryAudience,
    MemoryContent,
    MemoryKind,
    MemoryProposal,
    MemoryProposalDraft,
    MemoryQuery,
    MemoryReadContext,
    MemoryRecord,
    PolicyContent,
    PreferenceContent,
    ProceduralContent,
    ProposalContext,
    RelationalContent,
    SemanticContent,
    WorkingContent,
)
from tuntun_contracts.policy import (
    AssuranceLevel,
    AuthContext,
    AuthenticationRequest,
    AuthenticationResponse,
)
from tuntun_contracts.provider import ProviderResponseReceipt, RouteAuthorization
from tuntun_core.adapters.sqlcipher import local_memory as memory_local
from tuntun_core.adapters.sqlcipher.approval_evidence import ApprovalEvidenceRepository
from tuntun_core.adapters.sqlcipher.async_unit_of_work import (
    AsyncUnitOfWork,
    AsyncUnitOfWorkFactory,
)
from tuntun_core.adapters.sqlcipher.connection import open_sqlcipher
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.adapters.sqlcipher.identity_repositories import _consent_from_row
from tuntun_core.adapters.sqlcipher.local_memory import LocalMemoryProposalService
from tuntun_core.adapters.sqlcipher.memory_repository import SqlMemoryRepository
from tuntun_core.domain.profile import ConsentPurpose
from tuntun_core.services.actions.approval_closures import ApprovalClosureHistory
from tuntun_core.services.actions.approval_evidence import (
    ApprovalClosureEvidence,
    ApprovalEvidenceCommitments,
    ApprovalRequestKey,
    CommitmentValue,
    SealedApprovalEvidence,
)
from tuntun_core.services.actions.parameter_binding import (
    ActionBindingVerifier,
    ActionParameterBindingVerifier,
)
from tuntun_core.services.auth.local import LocalAuthenticationService
from tuntun_core.services.identity.consent import _subject_consent_receipt_fields
from tuntun_core.services.identity.runtime import HmacReceiptSigner, PrivateCommitmentService
from tuntun_core.services.identity.subject_revocation import MemorySubjectAuthorityRevocationHandler
from tuntun_core.services.memory.direct_approval_history import DirectMemoryApprovalHistory
from tuntun_core.services.providers.output_pipeline import OutputContext, ValidatedAssistantOutput
from tuntun_core.services.providers.output_validator import AssistantTurn
from tuntun_core.services.providers.proposal_staging import AssistantProposalStager
from tuntun_core.services.providers.response_receipts import VerifiedProviderResponseReceipt
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWork
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol

from tests.identity_support import task1_test_identity_keys

KEY = bytes(range(32))
WRONG_KEY = bytes(reversed(range(32)))
NOW = datetime(2026, 9, 4, 12, 0, tzinfo=UTC)
HOUSEHOLD_ID = UUID("10000000-0000-4000-8000-000000000001")
SUBJECT_ID = UUID("20000000-0000-4000-8000-000000000001")
OTHER_SUBJECT_ID = UUID("20000000-0000-4000-8000-000000000002")
OWNER_SUBJECT_ID = UUID("20000000-0000-4000-8000-000000000010")
CHILD_SUBJECT_ID = UUID("20000000-0000-4000-8000-000000000011")
SESSION_ID = UUID("30000000-0000-4000-8000-000000000001")
TURN_ID = UUID("40000000-0000-4000-8000-000000000001")
SOURCE_RECEIPT_ID = UUID("50000000-0000-4000-8000-000000000001")
PROPOSAL_ID = UUID("60000000-0000-4000-8000-000000000001")
COMMITMENT = Commitment(
    algorithm="HMAC-SHA-256",
    key_id="memory-test",
    value_b64="A" * 43 + "=",
)
OTHER_COMMITMENT = Commitment(
    algorithm="HMAC-SHA-256",
    key_id="memory-test-alt",
    value_b64="AQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQE=",
)


def _test_root(seed: int) -> bytes:
    return bytes(((seed + index) % 251) + 1 for index in range(32))


ACTION_PARAMETER_ROOT = _test_root(65)
ACTION_PARAMETER_KEY_ID = "task1-action-parameters-test-v1"
RECEIPT_ROOT = _test_root(33)
RECEIPT_KEY_ID = "task1-receipt-test-v1"


def _proposal_service(factory, repository, clock, **kwargs):
    commitments = ApprovalEvidenceCommitments(
        PrivateCommitmentService(task1_test_identity_keys().action_parameters)
    )
    approval_evidence = ApprovalEvidenceRepository(commitments=commitments)
    authentication = LocalAuthenticationService(
        factory,
        clock,
        ActionBindingVerifier(),
        _decision_verifier(),
        secret_root=RECEIPT_ROOT,
        secret_key_id=RECEIPT_KEY_ID,
        binding_root=ACTION_PARAMETER_ROOT,
        binding_key_id=ACTION_PARAMETER_KEY_ID,
    )
    return LocalMemoryProposalService(
        factory,
        repository,
        clock,
        approval_evidence=approval_evidence,
        approval_commitments=commitments,
        authentication=authentication,
        direct_history=DirectMemoryApprovalHistory(
            evidence=approval_evidence,
            commitments=commitments,
        ),
        **kwargs,
    )


class _Clock:
    def __init__(self, now: datetime = NOW) -> None:
        self.current = now

    def now(self) -> datetime:
        return self.current

    def monotonic(self) -> float:
        return self.current.timestamp()


@dataclass(frozen=True, slots=True)
class _MemoryDatabase:
    path: Path
    engine: Engine


class _RowMappingSource(Protocol):
    @property
    def _mapping(self) -> Mapping[str, object]: ...


class _ChildMemoryConsentVerifier:
    def __init__(self, database: _MemoryDatabase) -> None:
        self._database = database
        self.calls = 0

    async def require_current_hmac_valid(
        self,
        household_id: UUID,
        subject_id: UUID,
        purpose: ConsentPurpose,
        now: datetime,
    ) -> object:
        self.calls += 1
        with self._database.engine.connect() as connection:
            row = connection.exec_driver_sql(
                "SELECT * FROM consent_receipts "
                "WHERE household_id=? AND subject_id=? AND purpose=? "
                "ORDER BY created_at DESC, id DESC LIMIT 1",
                (str(household_id), str(subject_id), purpose.value),
            ).fetchone()
        current = None if row is None else dict(cast(_RowMappingSource, row)._mapping)
        validated = self._validate(current, household_id, subject_id, purpose, now)
        return _consent_from_row(cast(Mapping[str, object], validated))

    async def require_current_in_uow(
        self,
        uow: IdentityUnitOfWork,
        subject_id: UUID,
        purpose: ConsentPurpose,
        now: datetime,
    ) -> object:
        self.calls += 1

        def read_current(tx: UnitOfWorkProtocol) -> dict[str, object] | None:
            row = tx.exec_driver_sql(
                "SELECT * FROM consent_receipts "
                "WHERE household_id=? AND subject_id=? AND purpose=? "
                "ORDER BY created_at DESC, id DESC LIMIT 1",
                (str(HOUSEHOLD_ID), str(subject_id), purpose.value),
            ).fetchone()
            return None if row is None else dict(cast(_RowMappingSource, row)._mapping)

        row = await uow.run_sync(read_current)
        return self._validate(row, HOUSEHOLD_ID, subject_id, purpose, now)

    def _validate(
        self,
        current: Mapping[str, object] | None,
        household_id: UUID,
        subject_id: UUID,
        purpose: ConsentPurpose,
        now: datetime,
    ) -> object:
        if current is None:
            raise PermissionError("child durable memory consent required")
        created_at = parse_utc_storage(str(current["created_at"]))
        expires_at = (
            None if current["expires_at"] is None else parse_utc_storage(str(current["expires_at"]))
        )
        if (
            int(str(current["granted"])) != 1
            or created_at > now
            or expires_at is None
            or expires_at <= now
        ):
            raise PermissionError("child durable memory consent required")
        fields = _subject_consent_receipt_fields(
            household_id=UUID(str(current["household_id"])),
            subject_id=UUID(str(current["subject_id"])),
            purpose=ConsentPurpose(str(current["purpose"])),
            actor_id=UUID(str(current["actor_id"])),
            guardian_id=(
                None if current["guardian_id"] is None else UUID(str(current["guardian_id"]))
            ),
            guardian_generation=(
                None
                if current["guardian_generation"] is None
                else int(str(current["guardian_generation"]))
            ),
            granted=bool(int(str(current["granted"]))),
            policy_version=str(current["policy_version"]),
            disclosure_version=str(current["disclosure_version"]),
            created_at=created_at,
            expires_at=expires_at,
        )
        if not HmacReceiptSigner(RECEIPT_ROOT, key_id=RECEIPT_KEY_ID).verify_fields(
            "subject_consent_receipt",
            str(current["commitment_key_id"]),
            fields,
            cast(bytes, current["receipt_hmac"]),
        ):
            raise PermissionError("child durable memory consent required")
        return current


class _RevokingAfterVerificationChildMemoryConsentVerifier(_ChildMemoryConsentVerifier):
    def _revoke_on_another_connection(self, subject_id: UUID, purpose: ConsentPurpose) -> None:
        connection = open_sqlcipher(self._database.path, KEY)
        try:
            connection.execute("PRAGMA busy_timeout=0")
            connection.execute("BEGIN IMMEDIATE")
            connection.execute(
                "UPDATE consent_receipts SET granted=0 "
                "WHERE household_id=? AND subject_id=? AND purpose=?",
                (str(HOUSEHOLD_ID), str(subject_id), purpose.value),
            )
            connection.commit()
        finally:
            connection.close()

    async def require_current_hmac_valid(
        self,
        household_id: UUID,
        subject_id: UUID,
        purpose: ConsentPurpose,
        now: datetime,
    ) -> object:
        current = await super().require_current_hmac_valid(
            household_id,
            subject_id,
            purpose,
            now,
        )
        self._revoke_on_another_connection(subject_id, purpose)
        return current

    async def require_current_in_uow(
        self,
        uow: IdentityUnitOfWork,
        subject_id: UUID,
        purpose: ConsentPurpose,
        now: datetime,
    ) -> object:
        current = await super().require_current_in_uow(uow, subject_id, purpose, now)
        self._revoke_on_another_connection(subject_id, purpose)
        return current


class _ReassigningGuardianInUowChildMemoryConsentVerifier(_ChildMemoryConsentVerifier):
    async def require_current_hmac_valid(
        self,
        household_id: UUID,
        subject_id: UUID,
        purpose: ConsentPurpose,
        now: datetime,
    ) -> object:
        current = await super().require_current_hmac_valid(
            household_id,
            subject_id,
            purpose,
            now,
        )
        with self._database.engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE subjects SET guardian_id=?,guardian_generation=? WHERE id=?",
                (str(SUBJECT_ID), 2, str(subject_id)),
            )
        return current

    async def require_current_in_uow(
        self,
        uow: IdentityUnitOfWork,
        subject_id: UUID,
        purpose: ConsentPurpose,
        now: datetime,
    ) -> object:
        current = await super().require_current_in_uow(uow, subject_id, purpose, now)

        def reassign_guardian(tx: UnitOfWorkProtocol) -> None:
            tx.exec_driver_sql(
                "UPDATE subjects SET guardian_id=?,guardian_generation=? WHERE id=?",
                (str(SUBJECT_ID), 2, str(subject_id)),
            )

        await uow.run_sync(reassign_guardian)
        return current


class _SoftDeletingAfterVerificationChildMemoryConsentVerifier(_ChildMemoryConsentVerifier):
    def __init__(self, database: _MemoryDatabase, memory_id: UUID) -> None:
        super().__init__(database)
        self._memory_id = memory_id

    async def require_current_hmac_valid(
        self,
        household_id: UUID,
        subject_id: UUID,
        purpose: ConsentPurpose,
        now: datetime,
    ) -> object:
        current = await super().require_current_hmac_valid(
            household_id,
            subject_id,
            purpose,
            now,
        )
        with self._database.engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE memory_records SET deleted_at=?,deleted_by_subject_id=?,"
                "deleted_proposal_id=?,updated_at=? WHERE memory_id=?",
                (
                    utc_storage(now),
                    str(CHILD_SUBJECT_ID),
                    str(uuid4()),
                    utc_storage(now),
                    str(self._memory_id),
                ),
            )
        return current

    async def require_current_in_uow(
        self,
        uow: IdentityUnitOfWork,
        subject_id: UUID,
        purpose: ConsentPurpose,
        now: datetime,
    ) -> object:
        current = await super().require_current_in_uow(uow, subject_id, purpose, now)

        def soft_delete_memory(tx: UnitOfWorkProtocol) -> None:
            tx.exec_driver_sql(
                "UPDATE memory_records SET deleted_at=?,deleted_by_subject_id=?,"
                "deleted_proposal_id=?,updated_at=? WHERE memory_id=?",
                (
                    utc_storage(now),
                    str(CHILD_SUBJECT_ID),
                    str(uuid4()),
                    utc_storage(now),
                    str(self._memory_id),
                ),
            )

        await uow.run_sync(soft_delete_memory)
        return current


class _RowcountResult:
    def __init__(self, rowcount: int) -> None:
        self.rowcount = rowcount


class _RowcountTx:
    def __init__(self, rowcount: int) -> None:
        self._rowcount = rowcount

    def exec_driver_sql(self, statement: str, values: tuple[object, ...]) -> _RowcountResult:
        del statement, values
        return _RowcountResult(self._rowcount)


def _private_path(tmp_path: Path, name: str) -> Path:
    root = Path(tmp_path) / "private"
    root.mkdir(mode=0o700)
    root.chmod(0o700)
    return root / name


def _config(path: Path, key: bytes = KEY) -> Config:
    config = Config("apps/core/alembic.ini")
    config.attributes["sqlcipher_path"] = path
    config.attributes["sqlcipher_key"] = key
    return config


@pytest.fixture
def memory_database(tmp_path: Path) -> Iterator[_MemoryDatabase]:
    path = _private_path(tmp_path, "memory.db")
    command.upgrade(_config(path), "head")
    engine = create_sqlcipher_engine(path, KEY)
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
            "VALUES(?,?,?,?)",
            (
                str(HOUSEHOLD_ID),
                b"memory-test-household-label",
                "Asia/Singapore",
                utc_storage(NOW),
            ),
        )
        for subject_id in (SUBJECT_ID, OTHER_SUBJECT_ID):
            connection.exec_driver_sql(
                "INSERT INTO subjects "
                "(id,household_id,guardian_id,guardian_generation,profile_class,"
                "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
                "active,authority_generation,version,next_reenrollment_reminder_at,"
                "created_at,updated_at,revoked_at) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    str(subject_id),
                    str(HOUSEHOLD_ID),
                    None,
                    0,
                    "adult",
                    b"memory-test-subject-label",
                    None,
                    b"[]",
                    1,
                    1,
                    1,
                    None,
                    utc_storage(NOW),
                    utc_storage(NOW),
                    None,
                ),
            )
    try:
        yield _MemoryDatabase(path, engine)
    finally:
        engine.dispose()


def _uow_factory(database: _MemoryDatabase) -> AsyncUnitOfWorkFactory:
    return AsyncUnitOfWorkFactory(database.engine)


def _repository(database: _MemoryDatabase, clock: _Clock | None = None) -> SqlMemoryRepository:
    return SqlMemoryRepository(_uow_factory(database), clock or _Clock())


def _content(kind: MemoryKind, index: int) -> MemoryContent:
    if kind is MemoryKind.WORKING:
        return WorkingContent(
            kind="working",
            state_summary=f"working-{index}",
            unresolved_intents=(),
        )
    if kind is MemoryKind.EPISODIC:
        return EpisodicContent(
            kind="episodic",
            event_summary=f"event-{index}",
            occurred_at=NOW - timedelta(minutes=index),
            participant_ids=(SUBJECT_ID,),
        )
    if kind is MemoryKind.SEMANTIC:
        return SemanticContent(kind="semantic", subject="tea", predicate="likes", object="ginger")
    if kind is MemoryKind.PREFERENCE:
        return PreferenceContent(
            category="voice",
            key="detail",
            value="brief",
            strength_micros=900_000,
        )
    if kind is MemoryKind.PROCEDURAL:
        return ProceduralContent(kind="procedural", name="school-morning", steps=("pack snack",))
    if kind is MemoryKind.RELATIONAL:
        return RelationalContent(
            kind="relational",
            subject_id=SUBJECT_ID,
            relation="parent",
            object_subject_id=OTHER_SUBJECT_ID,
            note="synthetic",
        )
    if kind is MemoryKind.POLICY:
        return PolicyContent(kind="policy", key="search", value=False)
    raise AssertionError(f"unhandled memory kind: {kind}")


def _approved_memory(
    kind: MemoryKind = MemoryKind.PREFERENCE,
    *,
    memory_id: UUID | None = None,
    household_id: UUID = HOUSEHOLD_ID,
    subject_id: UUID = SUBJECT_ID,
    audience: MemoryAudience = MemoryAudience.SUBJECT_PRIVATE,
    valid_until: datetime | None = None,
    sensitivity: Sensitivity = Sensitivity.PERSONAL,
) -> ApprovedMemory:
    return ApprovedMemory(
        memory_id=memory_id or uuid4(),
        household_id=household_id,
        subject_id=subject_id,
        content=_content(kind, int(kind == MemoryKind.PREFERENCE)),
        audience=audience,
        sensitivity=sensitivity,
        approved_proposal_id=uuid4(),
        source_receipt_ids=(SOURCE_RECEIPT_ID,),
        valid_until=valid_until,
    )


def _insert_child_memory_record_fixture_sql(
    database: _MemoryDatabase,
    memory: ApprovedMemory,
) -> MemoryRecord:
    """Seed pre-boundary child data for read/export tests; not an approval path."""
    with database.engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO memory_records "
            "(memory_id,household_id,subject_id,version,kind,audience,sensitivity,"
            "content_json,approved_proposal_id,source_receipt_ids_json,valid_until,"
            "created_at,updated_at,deleted_at,deleted_by_subject_id,deleted_proposal_id) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                str(memory.memory_id),
                str(memory.household_id),
                str(memory.subject_id),
                1,
                memory_local._memory_kind(memory.content).value,
                memory.audience.value,
                memory.sensitivity.value,
                memory.content.model_dump_json(),
                str(memory.approved_proposal_id),
                memory_local._receipt_ids_json(memory.source_receipt_ids),
                None if memory.valid_until is None else utc_storage(memory.valid_until),
                utc_storage(NOW),
                utc_storage(NOW),
                None,
                None,
                None,
            ),
        )
    return MemoryRecord(
        memory_id=memory.memory_id,
        household_id=memory.household_id,
        subject_id=memory.subject_id,
        version=1,
        content=memory.content,
        audience=memory.audience,
        sensitivity=memory.sensitivity,
        valid_until=memory.valid_until,
    )


def _query(*, subject_id: UUID = SUBJECT_ID, limit: int = 6) -> MemoryQuery:
    return MemoryQuery(
        household_id=HOUSEHOLD_ID,
        subject_id=subject_id,
        kinds=tuple(MemoryKind),
        maximum_sensitivity=Sensitivity.RESTRICTED,
        limit=limit,
    )


_EXPECTED_SENSITIVITY_LEVELS = {
    Sensitivity.PUBLIC: frozenset({Sensitivity.PUBLIC}),
    Sensitivity.HOUSEHOLD: frozenset({Sensitivity.PUBLIC, Sensitivity.HOUSEHOLD}),
    Sensitivity.PERSONAL: frozenset(
        {Sensitivity.PUBLIC, Sensitivity.HOUSEHOLD, Sensitivity.PERSONAL}
    ),
    Sensitivity.SENSITIVE: frozenset(
        {
            Sensitivity.PUBLIC,
            Sensitivity.HOUSEHOLD,
            Sensitivity.PERSONAL,
            Sensitivity.SENSITIVE,
        }
    ),
    Sensitivity.RESTRICTED: frozenset(
        {
            Sensitivity.PUBLIC,
            Sensitivity.HOUSEHOLD,
            Sensitivity.PERSONAL,
            Sensitivity.SENSITIVE,
            Sensitivity.RESTRICTED,
        }
    ),
}


def _binding(
    action_name: str,
    subject_id: UUID | None = SUBJECT_ID,
    proposal_id: UUID = PROPOSAL_ID,
    resource_id: UUID | None = None,
    parameter_commitment: Commitment = COMMITMENT,
) -> ActionBinding:
    return ActionBinding(
        household_id=HOUSEHOLD_ID,
        proposal_id=proposal_id,
        turn_id=TURN_ID,
        idempotency_key=uuid4(),
        action_name=action_name,
        resource_type="memory",
        resource_id=proposal_id if resource_id is None else resource_id,
        parameter_commitment=parameter_commitment,
        policy_version="phase1-v1",
        session_id=SESSION_ID,
        subject_id=subject_id,
    )


def _auth(
    action_name: str = "memory.approve",
    *,
    subject_id: UUID | None = SUBJECT_ID,
    assurance: AssuranceLevel = AssuranceLevel.CONFIRMED,
    proposal_id: UUID = PROPOSAL_ID,
    resource_id: UUID | None = None,
    parameter_commitment: Commitment = COMMITMENT,
) -> AuthContext:
    source = "explicit_confirmation" if assurance is AssuranceLevel.CONFIRMED else "identity"
    return AuthContext(
        grant_id=uuid4() if subject_id is not None and source != "identity" else None,
        subject_id=subject_id,
        binding=_binding(
            action_name,
            subject_id,
            proposal_id,
            resource_id,
            parameter_commitment,
        ),
        assurance=assurance,
        assurance_source=source,  # type: ignore[arg-type]
        consumed_at=NOW,
    )


def _decision_parameters(command: DecideMemoryProposal) -> dict[str, object]:
    return {
        "decision": command.decision,
        "edited_content": None
        if command.edited_content is None
        else command.edited_content.model_dump(mode="json"),
        "expected_version": command.expected_version,
        "proposal_id": str(command.proposal_id),
    }


def _decision_commitment(command: DecideMemoryProposal) -> Commitment:
    return commit_private(
        ACTION_PARAMETER_ROOT,
        ACTION_PARAMETER_KEY_ID,
        "action.parameters",
        rfc8785.dumps(cast(Rfc8785Value, _decision_parameters(command))),
    )


def _decision_verifier() -> ActionParameterBindingVerifier:
    return ActionParameterBindingVerifier(
        ACTION_PARAMETER_ROOT,
        key_id=ACTION_PARAMETER_KEY_ID,
    )


async def _consumed_direct_auth(
    service: LocalMemoryProposalService,
    candidate: AuthContext,
) -> AuthContext:
    authentication = service._authentication
    assert candidate.subject_id is not None
    assert candidate.assurance is AssuranceLevel.CONFIRMED
    challenge = await authentication.start(
        AuthenticationRequest(
            subject_id=candidate.subject_id,
            binding=candidate.binding,
            requested_assurance=AssuranceLevel.CONFIRMED,
        )
    )
    grant = await authentication.verify(
        AuthenticationResponse(
            challenge_id=challenge.challenge_id,
            response="CONFIRM",
            occurred_at=service._clock.now(),
        )
    )
    async with service._uow_factory() as uow:
        context = await authentication.consume_in_uow(
            cast(IdentityUnitOfWork, uow), grant.grant_id, candidate.binding
        )
        await uow.commit()
    return context


def _draft(
    *,
    proposal_id: UUID = PROPOSAL_ID,
    operation: str = "create",
    subject_id: UUID = SUBJECT_ID,
    expires_at: datetime = NOW + timedelta(minutes=5),
    idempotency_key: UUID | None = None,
) -> MemoryProposalDraft:
    return MemoryProposalDraft(
        proposal_id=proposal_id,
        schema_version="1.0",
        operation=operation,  # type: ignore[arg-type]
        household_id=HOUSEHOLD_ID,
        subject_id=subject_id,
        session_id=SESSION_ID,
        turn_id=TURN_ID,
        idempotency_key=idempotency_key or uuid4(),
        content=_content(MemoryKind.PREFERENCE, 1) if operation != "delete" else None,
        audience=MemoryAudience.SUBJECT_PRIVATE if operation != "delete" else None,
        target_memory_id=None if operation == "create" else uuid4(),
        expected_version=None if operation == "create" else 1,
        sensitivity=Sensitivity.PERSONAL,
        confidence_micros=900_000,
        reason="synthetic preference",
        claim_commitment=COMMITMENT,
        source_receipt_ids=(SOURCE_RECEIPT_ID,),
        expires_at=expires_at,
    )


def _context(actor_subject_id: UUID | None = SUBJECT_ID) -> ProposalContext:
    return ProposalContext(
        household_id=HOUSEHOLD_ID,
        subject_id=SUBJECT_ID,
        session_id=SESSION_ID,
        turn_id=TURN_ID,
        actor_subject_id=actor_subject_id,
    )


async def _approve_expiry_test_draft(
    service: LocalMemoryProposalService,
    draft: MemoryProposalDraft,
    edited_content: MemoryContent | None = None,
) -> MemoryProposal:
    await service.stage(draft, _context())
    command = DecideMemoryProposal(
        proposal_id=draft.proposal_id,
        decision="approve",
        edited_content=edited_content,
        expected_version=1,
    )
    if edited_content is None:
        candidate = _auth("memory.approve", proposal_id=draft.proposal_id)
        return await service.decide(
            command,
            await _consumed_direct_auth(service, candidate),
        )
    commitment = _decision_commitment(command)
    candidate = _auth(
        "memory.edit_approve",
        proposal_id=draft.proposal_id,
        parameter_commitment=commitment,
    )
    return await service.decide(
        command.model_copy(update={"decision_parameter_commitment": commitment}),
        await _consumed_direct_auth(service, candidate),
    )


def _insert_subject(
    database: _MemoryDatabase,
    subject_id: UUID,
    *,
    profile_class: str,
    guardian_id: UUID | None = None,
    guardian_generation: int = 0,
) -> None:
    with database.engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO subjects "
            "(id,household_id,guardian_id,guardian_generation,profile_class,"
            "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
            "active,authority_generation,version,next_reenrollment_reminder_at,"
            "created_at,updated_at,revoked_at) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                str(subject_id),
                str(HOUSEHOLD_ID),
                None if guardian_id is None else str(guardian_id),
                guardian_generation,
                profile_class,
                b"memory-test-subject-label",
                None,
                b"[]",
                1,
                1,
                1,
                None,
                utc_storage(NOW),
                utc_storage(NOW),
                None,
            ),
        )


def _insert_child_durable_memory_consent(
    database: _MemoryDatabase,
    *,
    child_id: UUID = CHILD_SUBJECT_ID,
    guardian_id: UUID = OTHER_SUBJECT_ID,
    guardian_generation: int = 1,
    tamper_hmac: bool = False,
) -> None:
    expires_at = NOW + timedelta(days=90)
    receipt_key_id, receipt_hmac = HmacReceiptSigner(
        RECEIPT_ROOT,
        key_id=RECEIPT_KEY_ID,
    ).sign_fields(
        "subject_consent_receipt",
        _subject_consent_receipt_fields(
            household_id=HOUSEHOLD_ID,
            subject_id=child_id,
            purpose=ConsentPurpose.CHILD_DURABLE_MEMORY,
            actor_id=guardian_id,
            guardian_id=guardian_id,
            guardian_generation=guardian_generation,
            granted=True,
            policy_version="phase1-v1",
            disclosure_version="phase1-disclosure-v1",
            created_at=NOW,
            expires_at=expires_at,
        ),
    )
    if tamper_hmac:
        receipt_hmac = bytes([receipt_hmac[0] ^ 1]) + receipt_hmac[1:]
    with database.engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO consent_receipts "
            "(id,household_id,subject_id,actor_id,guardian_id,guardian_generation,purpose,"
            "granted,policy_version,disclosure_version,commitment_key_id,receipt_hmac,"
            "created_at,expires_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                str(uuid4()),
                str(HOUSEHOLD_ID),
                str(child_id),
                str(guardian_id),
                str(guardian_id),
                guardian_generation,
                ConsentPurpose.CHILD_DURABLE_MEMORY.value,
                1,
                "phase1-v1",
                "phase1-disclosure-v1",
                receipt_key_id,
                receipt_hmac,
                utc_storage(NOW),
                utc_storage(expires_at),
            ),
        )


def test_memory_local_persistence_helpers_fail_closed_on_corrupt_rows() -> None:
    with pytest.raises(ValueError, match="memory proposal id corrupt"):
        memory_local._uuid_field("short", "memory proposal id corrupt")
    with pytest.raises(ValueError, match="memory proposal id corrupt"):
        memory_local._uuid_field("z" * 36, "memory proposal id corrupt")
    with pytest.raises(ValueError, match="memory proposal commitment corrupt"):
        memory_local._json_field("", "memory proposal commitment corrupt")
    with pytest.raises(ValueError, match="pending proposal status cannot be written"):
        memory_local._update_proposal_status(
            cast(Any, _RowcountTx(1)),
            _draft(),
            _auth("memory.reject"),
            "pending",
            utc_storage(NOW),
        )
    with pytest.raises(PermissionError, match="memory decision authorization denied"):
        memory_local._update_proposal_status(
            cast(Any, _RowcountTx(0)),
            _draft(),
            _auth("memory.reject"),
            "rejected",
            utc_storage(NOW),
        )


def test_memory_local_rejects_malformed_approved_decision_shapes() -> None:
    approve_with_edit = DecideMemoryProposal(
        proposal_id=PROPOSAL_ID,
        decision="approve",
        edited_content=_content(MemoryKind.SEMANTIC, 1),
        expected_version=1,
    )
    approve_without_edit = DecideMemoryProposal(
        proposal_id=PROPOSAL_ID,
        decision="approve",
        edited_content=None,
        expected_version=1,
    )

    with pytest.raises(PermissionError, match="memory decision authorization denied"):
        memory_local._apply_approved_memory_decision(
            cast(Any, object()),
            _draft(operation="delete"),
            approve_with_edit,
            utc_storage(NOW),
        )
    with pytest.raises(PermissionError, match="memory decision authorization denied"):
        memory_local._apply_approved_memory_decision(
            cast(Any, object()),
            _draft().model_copy(update={"content": None}),
            approve_without_edit,
            utc_storage(NOW),
        )
    with pytest.raises(PermissionError, match="memory decision authorization denied"):
        memory_local._apply_approved_memory_decision(
            cast(Any, object()),
            _draft(operation="replace").model_copy(update={"target_memory_id": None}),
            approve_without_edit,
            utc_storage(NOW),
        )
    with pytest.raises(PermissionError, match="memory decision authorization denied"):
        memory_local._apply_approved_memory_decision(
            cast(Any, object()),
            _draft(operation="replace").model_copy(update={"expected_version": None}),
            approve_without_edit,
            utc_storage(NOW),
        )
    with pytest.raises(PermissionError, match="memory decision authorization denied"):
        memory_local._delete_memory_from_approved_proposal(
            cast(Any, object()),
            _draft(operation="delete").model_copy(update={"target_memory_id": None}),
            utc_storage(NOW),
        )


@pytest.mark.asyncio
async def test_memory_local_rows_return_none_for_missing_persistence(
    memory_database: _MemoryDatabase,
) -> None:
    async with _uow_factory(memory_database)() as uow:
        assert await uow.run_sync(lambda tx: memory_local._proposal_row(tx, uuid4())) is None
        await uow.rollback()


@pytest.mark.asyncio
@pytest.mark.parametrize("edited", [False, True], ids=["approve", "edit-approve"])
@pytest.mark.parametrize(
    "deadline",
    [NOW + timedelta(days=90), NOW - timedelta(seconds=1), None],
    ids=["future-deadline", "past-deadline", "null-deadline"],
)
@pytest.mark.parametrize(
    "replacement_kind",
    [MemoryKind.PREFERENCE, MemoryKind.EPISODIC],
    ids=["unchanged-kind", "changed-kind"],
)
async def test_memory_proposal_replacement_preserves_expiry_deadline(
    memory_database: _MemoryDatabase,
    edited: bool,
    deadline: datetime | None,
    replacement_kind: MemoryKind,
) -> None:
    clock = _Clock()
    factory = _uow_factory(memory_database)
    repository = SqlMemoryRepository(factory, clock)
    service = _proposal_service(
        factory,
        repository,
        clock,
        decision_parameter_verifier=_decision_verifier(),
    )
    queries = memory_local.LocalMemoryQueryService(factory, clock)
    try:
        original = await repository.create(_approved_memory(valid_until=deadline))
        content = _content(replacement_kind, 2)
        draft = _draft(proposal_id=uuid4(), operation="replace").model_copy(
            update={
                "target_memory_id": original.memory_id,
                "expected_version": original.version,
                "content": content,
            }
        )

        result = await _approve_expiry_test_draft(
            service,
            draft,
            content if edited else None,
        )
        record = await repository.get_exact_scoped(
            household_id=HOUSEHOLD_ID,
            subject_id=SUBJECT_ID,
            memory_id=original.memory_id,
            expected_version=2,
        )
        with memory_database.engine.connect() as connection:
            row = connection.exec_driver_sql(
                "SELECT version,content_json,valid_until,created_at FROM memory_records "
                "WHERE memory_id=?",
                (str(original.memory_id),),
            ).one()

        assert result.status == "approved"
        assert record.content == content
        assert record.valid_until == deadline
        assert row == (
            2,
            content.model_dump_json(),
            None if deadline is None else utc_storage(deadline),
            utc_storage(NOW),
        )
        if deadline is not None:
            clock.current = max(NOW, deadline)
            assert await repository.query(_query()) == ()
            assert (
                await queries.query(
                    _query(),
                    MemoryReadContext(
                        household_id=HOUSEHOLD_ID,
                        actor_subject_id=SUBJECT_ID,
                    ),
                )
                == ()
            )
    finally:
        await factory.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("draft_kind", "edited_kind", "expected_kind"),
    [
        (MemoryKind.EPISODIC, None, MemoryKind.EPISODIC),
        (MemoryKind.PREFERENCE, MemoryKind.EPISODIC, MemoryKind.EPISODIC),
        (MemoryKind.EPISODIC, MemoryKind.PREFERENCE, MemoryKind.PREFERENCE),
        (MemoryKind.PREFERENCE, None, MemoryKind.PREFERENCE),
    ],
    ids=[
        "episodic-unchanged",
        "preference-edited-to-episodic",
        "episodic-edited-to-preference",
        "preference-unchanged",
    ],
)
async def test_memory_proposal_create_expiry_uses_approved_kind_and_decision_time(
    memory_database: _MemoryDatabase,
    draft_kind: MemoryKind,
    edited_kind: MemoryKind | None,
    expected_kind: MemoryKind,
) -> None:
    clock = _Clock()
    factory = _uow_factory(memory_database)
    repository = SqlMemoryRepository(factory, clock)
    service = _proposal_service(
        factory,
        repository,
        clock,
        decision_parameter_verifier=_decision_verifier(),
    )
    queries = memory_local.LocalMemoryQueryService(factory, clock)
    try:
        draft = _draft(proposal_id=uuid4()).model_copy(update={"content": _content(draft_kind, 1)})
        await service.stage(draft, _context())
        clock.current = NOW + timedelta(minutes=1)
        edited_content = None if edited_kind is None else _content(edited_kind, 2)
        command = DecideMemoryProposal(
            proposal_id=draft.proposal_id,
            decision="approve",
            edited_content=edited_content,
            expected_version=1,
        )
        if edited_content is None:
            candidate = _auth("memory.approve", proposal_id=draft.proposal_id)
            result = await service.decide(
                command,
                await _consumed_direct_auth(service, candidate),
            )
        else:
            commitment = _decision_commitment(command)
            candidate = _auth(
                "memory.edit_approve",
                proposal_id=draft.proposal_id,
                parameter_commitment=commitment,
            )
            result = await service.decide(
                command.model_copy(update={"decision_parameter_commitment": commitment}),
                await _consumed_direct_auth(service, candidate),
            )
        expected_deadline = (
            clock.current + timedelta(days=180) if expected_kind is MemoryKind.EPISODIC else None
        )
        with memory_database.engine.connect() as connection:
            row = connection.exec_driver_sql(
                "SELECT memory_id,version,kind,created_at,valid_until FROM memory_records "
                "WHERE approved_proposal_id=?",
                (str(draft.proposal_id),),
            ).one()
        record = await repository.get_exact_scoped(
            household_id=HOUSEHOLD_ID,
            subject_id=SUBJECT_ID,
            memory_id=UUID(row.memory_id),
            expected_version=1,
        )

        assert result.status == "approved"
        assert MemoryKind(record.content.kind) is expected_kind
        assert record.valid_until == expected_deadline
        assert row == (
            row.memory_id,
            1,
            expected_kind.value,
            utc_storage(NOW + timedelta(minutes=1)),
            None if expected_deadline is None else utc_storage(expected_deadline),
        )
        if expected_deadline is not None:
            clock.current = expected_deadline
            assert (
                await queries.query(
                    _query(),
                    MemoryReadContext(
                        household_id=HOUSEHOLD_ID,
                        actor_subject_id=SUBJECT_ID,
                    ),
                )
                == ()
            )
    finally:
        await factory.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "failure",
    ["stale", "deleted", "cross-subject", "proposal-status-cas"],
)
async def test_memory_proposal_failed_replacement_preserves_expiry_deadline_and_pending_state(
    memory_database: _MemoryDatabase,
    failure: str,
) -> None:
    clock = _Clock()
    factory = _uow_factory(memory_database)
    repository = SqlMemoryRepository(factory, clock)
    service = _proposal_service(
        factory,
        repository,
        clock,
        decision_parameter_verifier=_decision_verifier(),
    )
    deadline = NOW + timedelta(days=90)
    try:
        original = await repository.create(
            _approved_memory(
                subject_id=OTHER_SUBJECT_ID if failure == "cross-subject" else SUBJECT_ID,
                valid_until=deadline,
            )
        )
        draft = _draft(proposal_id=uuid4(), operation="replace").model_copy(
            update={
                "target_memory_id": original.memory_id,
                "expected_version": original.version,
                "content": _content(MemoryKind.EPISODIC, 2),
            }
        )
        await service.stage(draft, _context())
        expected_version = original.version
        expected_content = original.content
        expected_deleted_at = None
        if failure == "stale":
            concurrent = await repository.replace(
                original.memory_id,
                original.version,
                _approved_memory(
                    MemoryKind.SEMANTIC,
                    memory_id=original.memory_id,
                    valid_until=deadline,
                ),
            )
            expected_version = concurrent.version
            expected_content = concurrent.content
        elif failure == "deleted":
            expected_deleted_at = utc_storage(NOW)
            with memory_database.engine.begin() as connection:
                connection.exec_driver_sql(
                    "UPDATE memory_records SET deleted_at=?,deleted_by_subject_id=?,"
                    "deleted_proposal_id=?,updated_at=? WHERE memory_id=?",
                    (
                        expected_deleted_at,
                        str(SUBJECT_ID),
                        str(uuid4()),
                        utc_storage(NOW),
                        str(original.memory_id),
                    ),
                )
        elif failure == "proposal-status-cas":
            with memory_database.engine.begin() as connection:
                connection.exec_driver_sql(
                    "CREATE TRIGGER fail_memory_proposal_status_cas "
                    "AFTER UPDATE OF version ON memory_records "
                    f"WHEN NEW.approved_proposal_id='{draft.proposal_id}' BEGIN "
                    "UPDATE memory_proposals SET status='rejected',decided_at=NEW.updated_at,"
                    f"decided_by_subject_id='{SUBJECT_ID}' "
                    f"WHERE proposal_id='{draft.proposal_id}'; END"
                )

        command = DecideMemoryProposal(
            proposal_id=draft.proposal_id,
            decision="approve",
            edited_content=None,
            expected_version=1,
        )
        expected_error = (
            "memory decision authorization denied"
            if failure == "proposal-status-cas"
            else "memory record authorization denied"
        )
        with pytest.raises(PermissionError, match=expected_error):
            candidate = _auth("memory.approve", proposal_id=draft.proposal_id)
            await service.decide(
                command,
                await _consumed_direct_auth(service, candidate),
            )

        with memory_database.engine.connect() as connection:
            row = connection.exec_driver_sql(
                "SELECT version,content_json,valid_until,deleted_at FROM memory_records "
                "WHERE memory_id=?",
                (str(original.memory_id),),
            ).one()
            proposal_status = connection.exec_driver_sql(
                "SELECT status FROM memory_proposals WHERE proposal_id=?",
                (str(draft.proposal_id),),
            ).scalar_one()

        assert row == (
            expected_version,
            expected_content.model_dump_json(),
            utc_storage(deadline),
            expected_deleted_at,
        )
        assert proposal_status == "pending"
    finally:
        await factory.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("decision", ["reject", "expire"])
async def test_memory_rejected_or_expired_replacement_preserves_expiry_deadline(
    memory_database: _MemoryDatabase,
    decision: str,
) -> None:
    clock = _Clock()
    factory = _uow_factory(memory_database)
    repository = SqlMemoryRepository(factory, clock)
    service = _proposal_service(
        factory,
        repository,
        clock,
        decision_parameter_verifier=_decision_verifier(),
    )
    deadline = NOW + timedelta(days=90)
    try:
        original = await repository.create(_approved_memory(valid_until=deadline))
        draft = _draft(
            proposal_id=uuid4(),
            operation="replace",
            expires_at=NOW + timedelta(seconds=1),
        ).model_copy(
            update={
                "target_memory_id": original.memory_id,
                "expected_version": original.version,
                "content": _content(MemoryKind.EPISODIC, 2),
            }
        )
        await service.stage(draft, _context())
        if decision == "expire":
            clock.current = NOW + timedelta(seconds=2)
        command = DecideMemoryProposal(
            proposal_id=draft.proposal_id,
            decision="reject" if decision == "reject" else "approve",
            edited_content=None,
            expected_version=1,
        )
        candidate = _auth(
            "memory.reject" if decision == "reject" else "memory.approve",
            proposal_id=draft.proposal_id,
        )
        result = await service.decide(
            command,
            await _consumed_direct_auth(service, candidate),
        )

        with memory_database.engine.connect() as connection:
            row = connection.exec_driver_sql(
                "SELECT version,content_json,valid_until,created_at FROM memory_records "
                "WHERE memory_id=?",
                (str(original.memory_id),),
            ).one()
            proposal_status = connection.exec_driver_sql(
                "SELECT status FROM memory_proposals WHERE proposal_id=?",
                (str(draft.proposal_id),),
            ).scalar_one()

        assert result.status == ("rejected" if decision == "reject" else "expired")
        assert row == (
            original.version,
            original.content.model_dump_json(),
            utc_storage(deadline),
            utc_storage(NOW),
        )
        assert proposal_status == result.status
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_memory_proposal_service_expires_and_rejects_malformed_commands(
    memory_database: _MemoryDatabase,
) -> None:
    clock = _Clock()
    factory = _uow_factory(memory_database)
    repository = SqlMemoryRepository(factory, clock)
    service = _proposal_service(factory, repository, clock)
    try:
        with pytest.raises(TypeError, match="memory proposal stage requires exact contract values"):
            await service.stage(cast(Any, object()), _context())

        expired_stage = await service.stage(
            _draft(proposal_id=uuid4(), expires_at=NOW - timedelta(seconds=1)),
            _context(),
        )

        with memory_database.engine.connect() as connection:
            staged_count = connection.exec_driver_sql(
                "SELECT count(*) FROM memory_proposals",
            ).scalar_one()

        unknown_proposal_id = uuid4()
        with pytest.raises(
            TypeError, match="memory proposal decision requires exact contract values"
        ):
            await service.decide(cast(Any, object()), _auth())
        with pytest.raises(PermissionError, match="memory decision authorization denied"):
            await service.decide(
                DecideMemoryProposal(
                    proposal_id=unknown_proposal_id,
                    decision="approve",
                    edited_content=None,
                    expected_version=1,
                ),
                _auth("memory.approve", proposal_id=unknown_proposal_id),
            )

        draft = _draft(proposal_id=uuid4(), expires_at=NOW + timedelta(seconds=1))
        await service.stage(draft, _context())
        clock.current = NOW + timedelta(seconds=2)
        command = DecideMemoryProposal(
            proposal_id=draft.proposal_id,
            decision="approve",
            edited_content=None,
            expected_version=1,
        )
        candidate = _auth("memory.approve", proposal_id=draft.proposal_id)
        expired_decision = await service.decide(
            command,
            await _consumed_direct_auth(service, candidate),
        )

        with pytest.raises(PermissionError, match="memory decision authorization denied"):
            await service.decide(
                DecideMemoryProposal(
                    proposal_id=draft.proposal_id,
                    decision="reject",
                    edited_content=None,
                    expected_version=1,
                ),
                _auth("memory.reject", proposal_id=draft.proposal_id),
            )

        assert expired_stage.status == "expired"
        assert staged_count == 0
        assert expired_decision.status == "expired"
        assert await repository.query(_query()) == ()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_memory_proposal_service_applies_replace_and_delete_decisions_atomically(
    memory_database: _MemoryDatabase,
) -> None:
    clock = _Clock()
    factory = _uow_factory(memory_database)
    repository = SqlMemoryRepository(factory, clock)
    service = _proposal_service(factory, repository, clock)
    try:
        created = await repository.create(_approved_memory(MemoryKind.PREFERENCE))
        replacement_content = SemanticContent(
            kind="semantic",
            subject="tea",
            predicate="likes",
            object="mint",
        )
        replace_draft = _draft(proposal_id=uuid4(), operation="replace").model_copy(
            update={
                "target_memory_id": created.memory_id,
                "expected_version": created.version,
                "content": replacement_content,
            }
        )
        await service.stage(replace_draft, _context())
        replace_command = DecideMemoryProposal(
            proposal_id=replace_draft.proposal_id,
            decision="approve",
            edited_content=None,
            expected_version=1,
        )
        replace_candidate = _auth("memory.approve", proposal_id=replace_draft.proposal_id)
        replaced_proposal = await service.decide(
            replace_command,
            await _consumed_direct_auth(service, replace_candidate),
        )
        records = await repository.query(_query())
        replaced = next(record for record in records if record.memory_id == created.memory_id)

        delete_draft = _draft(proposal_id=uuid4(), operation="delete").model_copy(
            update={"target_memory_id": created.memory_id, "expected_version": replaced.version}
        )
        await service.stage(delete_draft, _context())
        delete_command = DecideMemoryProposal(
            proposal_id=delete_draft.proposal_id,
            decision="approve",
            edited_content=None,
            expected_version=1,
        )
        delete_candidate = _auth("memory.approve", proposal_id=delete_draft.proposal_id)
        deleted_proposal = await service.decide(
            delete_command,
            await _consumed_direct_auth(service, delete_candidate),
        )

        stale_record = await repository.create(_approved_memory())
        missing_draft = _draft(proposal_id=uuid4(), operation="delete").model_copy(
            update={
                "target_memory_id": stale_record.memory_id,
                "expected_version": stale_record.version,
            }
        )
        await service.stage(missing_draft, _context())
        with memory_database.engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE memory_records SET deleted_at=?,deleted_by_subject_id=?,"
                "deleted_proposal_id=?,updated_at=? WHERE memory_id=?",
                (
                    utc_storage(NOW),
                    str(SUBJECT_ID),
                    str(uuid4()),
                    utc_storage(NOW),
                    str(stale_record.memory_id),
                ),
            )
        with pytest.raises(PermissionError, match="memory record authorization denied"):
            missing_candidate = _auth("memory.approve", proposal_id=missing_draft.proposal_id)
            await service.decide(
                DecideMemoryProposal(
                    proposal_id=missing_draft.proposal_id,
                    decision="approve",
                    edited_content=None,
                    expected_version=1,
                ),
                await _consumed_direct_auth(service, missing_candidate),
            )

        other_record = await repository.create(_approved_memory(subject_id=OTHER_SUBJECT_ID))
        mismatch_draft = _draft(proposal_id=uuid4(), operation="delete").model_copy(
            update={
                "target_memory_id": other_record.memory_id,
                "expected_version": other_record.version,
            }
        )
        await service.stage(mismatch_draft, _context())
        with pytest.raises(PermissionError, match="memory record authorization denied"):
            mismatch_candidate = _auth("memory.approve", proposal_id=mismatch_draft.proposal_id)
            await service.decide(
                DecideMemoryProposal(
                    proposal_id=mismatch_draft.proposal_id,
                    decision="approve",
                    edited_content=None,
                    expected_version=1,
                ),
                await _consumed_direct_auth(service, mismatch_candidate),
            )

        assert replaced_proposal.status == "approved"
        assert replaced.version == 2
        assert replaced.content == replacement_content
        assert deleted_proposal.status == "approved"
        assert await repository.query(_query()) == ()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_memory_query_service_rejects_bad_contexts_and_inactive_profiles(
    memory_database: _MemoryDatabase,
) -> None:
    repository = _repository(memory_database)
    service = memory_local.LocalMemoryQueryService(_uow_factory(memory_database), _Clock())
    record = await repository.create(_approved_memory())
    context = MemoryReadContext(household_id=HOUSEHOLD_ID, actor_subject_id=SUBJECT_ID)
    other_private_record = await repository.create(
        _approved_memory(subject_id=OTHER_SUBJECT_ID, audience=MemoryAudience.SUBJECT_PRIVATE)
    )

    with pytest.raises(TypeError, match="memory query service requires exact contract values"):
        await service.query(cast(Any, object()), context)
    with pytest.raises(PermissionError, match="memory query authorization denied"):
        await service.query(
            _query().model_copy(update={"household_id": uuid4()}),
            context,
        )
    assert (
        await service.query(
            _query(), MemoryReadContext(household_id=HOUSEHOLD_ID, actor_subject_id=uuid4())
        )
        == ()
    )
    async with _uow_factory(memory_database)() as uow:
        metadata = await service.load_metadata_in_uow(uow, record.memory_id)
        other_metadata = await service.load_metadata_in_uow(uow, other_private_record.memory_id)
        assert metadata is not None and other_metadata is not None
        with pytest.raises(TypeError, match="memory metadata authorization requires exact"):
            await service.authorize_metadata_in_uow(
                uow, cast(Any, object()), context, purpose="recall", now=NOW
            )
        assert (
            await service.authorize_metadata_in_uow(
                uow, metadata, context, purpose="recall", now=NOW
            )
        ).may_read_body
        assert not (
            await service.authorize_metadata_in_uow(
                uow, other_metadata, context, purpose="recall", now=NOW
            )
        ).may_read_body
        await uow.rollback()
    with memory_database.engine.begin() as connection:
        connection.exec_driver_sql("UPDATE subjects SET active=0 WHERE id=?", (str(SUBJECT_ID),))
    assert await service.query(_query(), context) == ()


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
    _insert_child_memory_record_fixture_sql(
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
        _Clock(),
        child_memory_consents=child_consents,
    )

    assert (
        await service.query(
            _query(subject_id=CHILD_SUBJECT_ID),
            MemoryReadContext(household_id=HOUSEHOLD_ID, actor_subject_id=OTHER_SUBJECT_ID),
        )
        == ()
    )
    assert (
        await service.query(
            _query(subject_id=CHILD_SUBJECT_ID),
            MemoryReadContext(household_id=HOUSEHOLD_ID, actor_subject_id=CHILD_SUBJECT_ID),
        )
        == ()
    )
    assert child_consents.calls == 0


@pytest.mark.asyncio
async def test_memory_query_service_rechecks_child_audience_after_consent_verification(
    memory_database: _MemoryDatabase,
) -> None:
    _insert_subject(
        memory_database,
        CHILD_SUBJECT_ID,
        profile_class="k2",
        guardian_id=OTHER_SUBJECT_ID,
        guardian_generation=1,
    )
    _insert_child_memory_record_fixture_sql(
        memory_database,
        _approved_memory(
            MemoryKind.PROCEDURAL,
            subject_id=CHILD_SUBJECT_ID,
            audience=MemoryAudience.GUARDIAN_CHILD,
        ),
    )
    _insert_child_durable_memory_consent(memory_database)
    service = memory_local.LocalMemoryQueryService(
        _uow_factory(memory_database),
        _Clock(),
        child_memory_consents=_ReassigningGuardianInUowChildMemoryConsentVerifier(memory_database),
    )

    assert (
        await service.query(
            _query(subject_id=CHILD_SUBJECT_ID),
            MemoryReadContext(household_id=HOUSEHOLD_ID, actor_subject_id=OTHER_SUBJECT_ID),
        )
        == ()
    )


@pytest.mark.asyncio
async def test_memory_record_body_authorization_rechecks_authority_and_liveness(
    memory_database: _MemoryDatabase,
) -> None:
    _insert_subject(
        memory_database,
        CHILD_SUBJECT_ID,
        profile_class="k2",
        guardian_id=OTHER_SUBJECT_ID,
        guardian_generation=1,
    )
    child_record = _insert_child_memory_record_fixture_sql(
        memory_database,
        _approved_memory(
            MemoryKind.PROCEDURAL,
            subject_id=CHILD_SUBJECT_ID,
            audience=MemoryAudience.GUARDIAN_CHILD,
        ),
    )
    _insert_child_durable_memory_consent(memory_database)
    context = MemoryReadContext(household_id=HOUSEHOLD_ID, actor_subject_id=OTHER_SUBJECT_ID)

    service = memory_local.LocalMemoryQueryService(
        _uow_factory(memory_database),
        _Clock(),
        child_memory_consents=_ChildMemoryConsentVerifier(memory_database),
    )
    async with _uow_factory(memory_database)() as uow:
        metadata = await service.load_metadata_in_uow(uow, child_record.memory_id)
        assert metadata is not None
        authorization = await service.authorize_metadata_in_uow(
            uow,
            metadata,
            context,
            purpose="recall",
            now=NOW,
        )
        assert not authorization.may_read_body
        assert await service.read_authorized_body_in_uow(uow, authorization, now=NOW) is None
        await uow.rollback()


@pytest.mark.asyncio
async def test_memory_repository_persists_all_seven_kinds_and_filters_expiry(
    memory_database: _MemoryDatabase,
) -> None:
    clock = _Clock()
    repository = _repository(memory_database, clock)
    expired_id = uuid4()
    episodic_id = uuid4()
    expected_kinds: set[MemoryKind] = set()
    for kind in MemoryKind:
        supplied_expiry = NOW - timedelta(seconds=1) if kind is MemoryKind.WORKING else None
        record = await repository.create(
            _approved_memory(
                kind,
                valid_until=supplied_expiry,
            )
        )
        assert record.valid_until == supplied_expiry
        if kind is MemoryKind.WORKING:
            expired_id = record.memory_id
        else:
            expected_kinds.add(kind)
        if kind is MemoryKind.EPISODIC:
            episodic_id = record.memory_id

    reopened = SqlMemoryRepository(
        AsyncUnitOfWorkFactory(create_sqlcipher_engine(memory_database.path, KEY)),
        clock,
    )
    records = await reopened.query(_query(limit=6))

    assert expired_id not in {record.memory_id for record in records}
    assert {MemoryKind(record.content.kind) for record in records} == expected_kinds
    assert all(record.valid_until is None for record in records)
    assert all(
        record.household_id == HOUSEHOLD_ID and record.subject_id == SUBJECT_ID
        for record in records
    )
    with memory_database.engine.connect() as connection:
        episodic_expiry = connection.exec_driver_sql(
            "SELECT valid_until FROM memory_records WHERE memory_id=?",
            (str(episodic_id),),
        ).one()
    assert episodic_expiry == (None,)


@pytest.mark.asyncio
async def test_memory_repository_isolates_subjects_and_sensitivity(
    memory_database: _MemoryDatabase,
) -> None:
    repository = _repository(memory_database)
    own = await repository.create(
        _approved_memory(MemoryKind.SEMANTIC, sensitivity=Sensitivity.PERSONAL)
    )
    await repository.create(
        _approved_memory(
            MemoryKind.POLICY,
            subject_id=OTHER_SUBJECT_ID,
            sensitivity=Sensitivity.PERSONAL,
        )
    )
    await repository.create(
        _approved_memory(MemoryKind.PROCEDURAL, sensitivity=Sensitivity.RESTRICTED)
    )

    visible = await repository.query(
        MemoryQuery(
            household_id=HOUSEHOLD_ID,
            subject_id=SUBJECT_ID,
            kinds=tuple(MemoryKind),
            maximum_sensitivity=Sensitivity.PERSONAL,
            limit=6,
        )
    )

    assert [record.memory_id for record in visible] == [own.memory_id]


@pytest.mark.asyncio
async def test_memory_repository_replaces_and_soft_deletes_with_bound_auth(
    memory_database: _MemoryDatabase,
) -> None:
    repository = _repository(memory_database)
    created = await repository.create(_approved_memory(MemoryKind.PREFERENCE))
    replacement = await repository.replace(
        created.memory_id,
        1,
        _approved_memory(MemoryKind.SEMANTIC, memory_id=created.memory_id),
    )
    delete_proposal_id = uuid4()

    with pytest.raises(PermissionError, match="memory decision authorization denied"):
        await repository.delete(
            created.memory_id,
            2,
            _auth(
                "memory.delete",
                subject_id=OTHER_SUBJECT_ID,
                proposal_id=delete_proposal_id,
                resource_id=created.memory_id,
            ),
            delete_proposal_id,
        )
    await repository.delete(
        created.memory_id,
        2,
        _auth("memory.delete", proposal_id=delete_proposal_id, resource_id=created.memory_id),
        delete_proposal_id,
    )

    assert replacement.version == 2
    assert isinstance(replacement.content, SemanticContent)
    assert await repository.query(_query()) == ()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("initial_deadline", "replacement_deadline"),
    [
        (None, NOW + timedelta(days=30)),
        (NOW + timedelta(days=90), None),
        (NOW + timedelta(days=30), NOW + timedelta(days=90)),
    ],
    ids=["set-finite-deadline", "clear-deadline", "change-finite-deadline"],
)
async def test_memory_repository_replacement_honors_explicit_expiry_deadline(
    memory_database: _MemoryDatabase,
    initial_deadline: datetime | None,
    replacement_deadline: datetime | None,
) -> None:
    clock = _Clock()
    factory = _uow_factory(memory_database)
    repository = SqlMemoryRepository(factory, clock)
    try:
        created = await repository.create(_approved_memory(valid_until=initial_deadline))
        replacement = await repository.replace(
            created.memory_id,
            created.version,
            _approved_memory(
                MemoryKind.SEMANTIC,
                memory_id=created.memory_id,
                valid_until=replacement_deadline,
            ),
        )
        with memory_database.engine.connect() as connection:
            row = connection.exec_driver_sql(
                "SELECT version,valid_until,created_at FROM memory_records WHERE memory_id=?",
                (str(created.memory_id),),
            ).one()

        assert replacement.version == 2
        assert replacement.valid_until == replacement_deadline
        assert row == (
            2,
            None if replacement_deadline is None else utc_storage(replacement_deadline),
            utc_storage(NOW),
        )
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_memory_repository_persists_metadata_and_rejects_tampered_content(
    memory_database: _MemoryDatabase,
) -> None:
    repository = _repository(memory_database)
    approved = _approved_memory(
        MemoryKind.PROCEDURAL,
        valid_until=NOW + timedelta(days=90),
        sensitivity=Sensitivity.SENSITIVE,
    )
    record = await repository.create(approved)

    with memory_database.engine.begin() as connection:
        row = connection.exec_driver_sql(
            "SELECT approved_proposal_id,source_receipt_ids_json,created_at,updated_at,"
            "valid_until,sensitivity,content_json FROM memory_records WHERE memory_id=?",
            (str(record.memory_id),),
        ).one()
        connection.exec_driver_sql(
            "UPDATE memory_records SET kind=? WHERE memory_id=?",
            (MemoryKind.SEMANTIC.value, str(record.memory_id)),
        )

    assert row.approved_proposal_id == str(approved.approved_proposal_id)
    assert row.source_receipt_ids_json == f'["{SOURCE_RECEIPT_ID}"]'
    assert row.created_at == utc_storage(NOW)
    assert row.updated_at == utc_storage(NOW)
    assert row.valid_until == utc_storage(NOW + timedelta(days=90))
    assert row.sensitivity == Sensitivity.SENSITIVE.value
    assert '"procedural"' in row.content_json
    with pytest.raises(ValueError, match="memory kind corrupt"):
        await repository.query(_query())
    with memory_database.engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE memory_records SET kind=?,content_json=? WHERE memory_id=?",
            (
                MemoryKind.PROCEDURAL.value,
                '{"kind":"procedural","name":"broken","steps":[]}',
                str(record.memory_id),
            ),
        )
    with pytest.raises(ValueError):
        await repository.query(_query())


@pytest.mark.asyncio
async def test_memory_repository_fails_closed_for_unknown_subject(
    memory_database: _MemoryDatabase,
) -> None:
    repository = _repository(memory_database)
    unknown_subject = UUID("20000000-0000-4000-8000-000000000099")

    with pytest.raises(PermissionError, match="memory subject authorization denied"):
        await repository.create(_approved_memory(subject_id=unknown_subject))
    with pytest.raises(PermissionError, match="memory subject authorization denied"):
        await repository.query(_query(subject_id=unknown_subject))


def test_memory_database_rejects_wrong_sqlcipher_key(memory_database: _MemoryDatabase) -> None:
    with pytest.raises(sqlcipher3.DatabaseError):
        db = open_sqlcipher(memory_database.path, WRONG_KEY)
        try:
            db.execute("SELECT count(*) FROM memory_records").fetchall()
        finally:
            db.close()


@pytest.mark.asyncio
async def test_memory_proposal_service_approves_and_rejects_with_identity_gates(
    memory_database: _MemoryDatabase,
) -> None:
    clock = _Clock()
    factory = _uow_factory(memory_database)
    repository = SqlMemoryRepository(factory, clock)
    service = _proposal_service(factory, repository, clock)
    try:
        draft = _draft()
        proposal = await service.stage(draft, _context())
        repeated = await service.stage(draft, _context())
        approve_command = DecideMemoryProposal(
            proposal_id=proposal.draft.proposal_id,
            decision="approve",
            edited_content=None,
            expected_version=1,
        )
        approved = await service.decide(
            approve_command,
            await _consumed_direct_auth(service, _auth("memory.approve")),
        )
        rejected = await service.stage(_draft(proposal_id=uuid4()), _context())
        reject_command = DecideMemoryProposal(
            proposal_id=rejected.draft.proposal_id,
            decision="reject",
            edited_content=None,
            expected_version=1,
        )
        reject_candidate = _auth("memory.reject", proposal_id=rejected.draft.proposal_id)
        rejected = await service.decide(
            reject_command,
            await _consumed_direct_auth(service, reject_candidate),
        )

        assert repeated == proposal
        assert approved.status == "approved"
        assert rejected.status == "rejected"
        assert len(await repository.query(_query())) == 1
        with pytest.raises(PermissionError, match="memory proposal authorization denied"):
            await service.stage(_draft(subject_id=OTHER_SUBJECT_ID), _context())
        with pytest.raises(PermissionError, match="memory proposal authorization denied"):
            await service.stage(_draft(proposal_id=uuid4()), _context(actor_subject_id=None))
        wrong_commitment = await service.stage(_draft(proposal_id=uuid4()), _context())
        with pytest.raises(PermissionError, match="memory decision authorization denied"):
            await service.decide(
                DecideMemoryProposal(
                    proposal_id=wrong_commitment.draft.proposal_id,
                    decision="approve",
                    edited_content=None,
                    expected_version=1,
                ),
                _auth(
                    "memory.approve",
                    proposal_id=wrong_commitment.draft.proposal_id,
                    parameter_commitment=OTHER_COMMITMENT,
                ),
            )
        wrong_subject = await service.stage(_draft(proposal_id=uuid4()), _context())
        with pytest.raises(PermissionError, match="memory decision authorization denied"):
            await service.decide(
                DecideMemoryProposal(
                    proposal_id=wrong_subject.draft.proposal_id,
                    decision="approve",
                    edited_content=None,
                    expected_version=1,
                ),
                _auth(
                    "memory.approve",
                    subject_id=OTHER_SUBJECT_ID,
                    proposal_id=wrong_subject.draft.proposal_id,
                ),
            )
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_memory_proposal_stage_in_uow_obeys_caller_commit_boundary(
    memory_database: _MemoryDatabase,
) -> None:
    factory = _uow_factory(memory_database)
    service = _proposal_service(factory, _repository(memory_database), _Clock())
    draft = _draft()

    async with factory() as uow:
        staged = await service.stage_in_uow(uow, draft, _context())
        in_transaction = await uow.run_sync(
            lambda tx: tx.exec_driver_sql(
                "SELECT count(*) FROM memory_proposals WHERE proposal_id=?",
                (str(draft.proposal_id),),
            ).scalar_one()
        )
        await uow.rollback()

    with memory_database.engine.connect() as connection:
        after_rollback = connection.exec_driver_sql(
            "SELECT count(*) FROM memory_proposals WHERE proposal_id=?",
            (str(draft.proposal_id),),
        ).scalar_one()

    async with factory() as uow:
        repeated = await service.stage_in_uow(uow, draft, _context())
        await uow.commit()

    with memory_database.engine.connect() as connection:
        after_commit = connection.exec_driver_sql(
            "SELECT count(*) FROM memory_proposals WHERE proposal_id=?",
            (str(draft.proposal_id),),
        ).scalar_one()

    assert staged == repeated
    assert in_transaction == 1
    assert after_rollback == 0
    assert after_commit == 1


@pytest.mark.asyncio
async def test_memory_proposal_stage_rejects_changed_idempotent_replay(
    memory_database: _MemoryDatabase,
) -> None:
    factory = _uow_factory(memory_database)
    service = _proposal_service(factory, _repository(memory_database), _Clock())
    draft = _draft()

    await service.stage(draft, _context())

    with pytest.raises(PermissionError, match="memory proposal idempotency conflict"):
        await service.stage(
            draft.model_copy(update={"reason": "different provider output"}),
            _context(),
        )


@pytest.mark.asyncio
async def test_assistant_proposal_stager_rolls_back_real_memory_stage_on_action_failure(
    memory_database: _MemoryDatabase,
) -> None:
    factory = _uow_factory(memory_database)
    memory_service = _proposal_service(
        factory,
        _repository(memory_database),
        _Clock(),
    )
    draft = _draft()
    action_id = uuid4()
    route = RouteAuthorization(
        authorization_id=uuid4(),
        request_id=uuid4(),
        attempt_id=uuid4(),
        purpose="cloud_reasoning",
        household_id=HOUSEHOLD_ID,
        subject_id=SUBJECT_ID,
        session_id=SESSION_ID,
        turn_id=TURN_ID,
        provider="openai",
        model="gpt-5.6-sol",
        request_commitment=COMMITMENT,
        max_input_bytes=32_000,
        max_input_units=8_000,
        privacy_receipt_id=uuid4(),
        consent_receipt_ids=(uuid4(),),
        budget_reservation_id=uuid4(),
        maximum_sensitivity=Sensitivity.PERSONAL,
        expires_at=NOW + timedelta(minutes=5),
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
            "action_proposals": (
                {
                    "kind": "timer_create",
                    "duration_seconds": 60,
                    "label": "tea",
                    "confidence_micros": 900_000,
                    "reason": "asked",
                },
            ),
            "uncertainty_micros": 100_000,
        }
    )
    receipt = VerifiedProviderResponseReceipt(
        ProviderResponseReceipt(
            receipt_id=SOURCE_RECEIPT_ID,
            request_id=route.request_id,
            attempt_id=route.attempt_id,
            authorization_id=route.authorization_id,
            household_id=HOUSEHOLD_ID,
            subject_id=SUBJECT_ID,
            session_id=SESSION_ID,
            turn_id=TURN_ID,
            provider="openai",
            model="gpt-5.6-sol",
            output_schema_version="assistant-turn-v1",
            response_commitment=COMMITMENT,
            receipt_hmac_key_id="memory-test",
            receipt_hmac_b64="A" * 43 + "=",
            produced_at=NOW,
        )
    )
    output = ValidatedAssistantOutput(turn=turn, route=route, response_receipt=receipt)
    context = OutputContext(
        household_id=HOUSEHOLD_ID,
        subject_id=SUBJECT_ID,
        session_id=SESSION_ID,
        turn_id=TURN_ID,
    )

    class ReceiptVerifier:
        async def require_exact_turn_in_uow(self, uow, receipt_id, actual_route, actual_turn):
            del uow
            assert receipt_id == receipt.receipt_id
            assert actual_route == route
            assert actual_turn == turn
            return receipt

    class Mapper:
        def map_memory(self, intent, *scope, index):
            del intent, scope
            assert index == 0
            return draft

        def map_action(self, intent, *scope, index):
            del intent, scope
            assert index == 0
            return SimpleNamespace(proposal_id=action_id)

    class MapperFactory:
        async def create(self, uow, verified, actual_output, actual_context):
            del uow
            assert verified == receipt
            assert actual_output == output
            assert actual_context == context
            return Mapper()

    class FailingActions:
        async def stage_in_uow(self, uow, action_draft, proposal_context):
            del uow, action_draft, proposal_context
            raise PermissionError("synthetic action stage failure")

    try:
        with pytest.raises(PermissionError, match="synthetic action stage failure"):
            await AssistantProposalStager(
                uow_factory=factory,
                provider_receipts=ReceiptVerifier(),
                mapper_factory=MapperFactory(),
                memory_proposals=memory_service,
                action_proposals=FailingActions(),
            ).stage(output, context)

        with memory_database.engine.connect() as connection:
            persisted = connection.exec_driver_sql(
                "SELECT count(*) FROM memory_proposals WHERE proposal_id=?",
                (str(draft.proposal_id),),
            ).scalar_one()
        assert persisted == 0
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_memory_edit_approve_rejects_original_claim_commitment_for_edited_content(
    memory_database: _MemoryDatabase,
) -> None:
    repository = _repository(memory_database)
    service = _proposal_service(_uow_factory(memory_database), repository, _Clock())
    proposal = await service.stage(_draft(), _context())

    with pytest.raises(PermissionError, match="memory decision authorization denied"):
        await service.decide(
            DecideMemoryProposal(
                proposal_id=proposal.draft.proposal_id,
                decision="approve",
                edited_content=SemanticContent(
                    kind="semantic",
                    subject="tea",
                    predicate="likes",
                    object="mint",
                ),
                expected_version=1,
            ),
            _auth("memory.edit_approve"),
        )

    assert await repository.query(_query()) == ()


@pytest.mark.asyncio
async def test_memory_edit_approve_requires_matching_decision_commitment(
    memory_database: _MemoryDatabase,
) -> None:
    clock = _Clock()
    factory = _uow_factory(memory_database)
    repository = SqlMemoryRepository(factory, clock)
    service = _proposal_service(
        factory,
        repository,
        clock,
        decision_parameter_verifier=_decision_verifier(),
    )
    try:
        mismatch = await service.stage(_draft(), _context())
        edited = SemanticContent(
            kind="semantic",
            subject="tea",
            predicate="likes",
            object="mint",
        )
        mismatch_command = DecideMemoryProposal(
            proposal_id=mismatch.draft.proposal_id,
            decision="approve",
            edited_content=edited,
            expected_version=1,
        )
        mismatch_commitment = _decision_commitment(mismatch_command)

        with pytest.raises(PermissionError, match="memory decision authorization denied"):
            await service.decide(
                DecideMemoryProposal(
                    proposal_id=mismatch.draft.proposal_id,
                    decision="approve",
                    edited_content=edited,
                    decision_parameter_commitment=mismatch_commitment,
                    expected_version=1,
                ),
                _auth("memory.edit_approve", proposal_id=mismatch.draft.proposal_id),
            )

        matched = await service.stage(_draft(proposal_id=uuid4()), _context())
        matched_command = DecideMemoryProposal(
            proposal_id=matched.draft.proposal_id,
            decision="approve",
            edited_content=edited,
            expected_version=1,
        )
        matched_commitment = _decision_commitment(matched_command)
        exact_command = matched_command.model_copy(
            update={"decision_parameter_commitment": matched_commitment}
        )
        candidate = _auth(
            "memory.edit_approve",
            proposal_id=matched.draft.proposal_id,
            parameter_commitment=matched_commitment,
        )
        approved = await service.decide(
            exact_command,
            await _consumed_direct_auth(service, candidate),
        )

        records = await repository.query(_query())
        assert approved.status == "approved"
        assert len(records) == 1
        assert records[0].content == edited
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_memory_edit_approve_recomputes_hmac_and_rejects_content_substitution(
    memory_database: _MemoryDatabase,
) -> None:
    repository = _repository(memory_database)
    service = _proposal_service(
        _uow_factory(memory_database),
        repository,
        _Clock(),
        decision_parameter_verifier=_decision_verifier(),
    )
    proposal = await service.stage(_draft(), _context())
    authorized_content = SemanticContent(
        kind="semantic",
        subject="tea",
        predicate="likes",
        object="mint",
    )
    substituted_content = SemanticContent(
        kind="semantic",
        subject="tea",
        predicate="likes",
        object="jasmine",
    )
    authorized_command = DecideMemoryProposal(
        proposal_id=proposal.draft.proposal_id,
        decision="approve",
        edited_content=authorized_content,
        expected_version=1,
    )
    authorized_commitment = _decision_commitment(authorized_command)

    with pytest.raises(PermissionError, match="action_parameter_commitment_mismatch"):
        await service.decide(
            DecideMemoryProposal(
                proposal_id=proposal.draft.proposal_id,
                decision="approve",
                edited_content=substituted_content,
                decision_parameter_commitment=authorized_commitment,
                expected_version=1,
            ),
            _auth(
                "memory.edit_approve",
                proposal_id=proposal.draft.proposal_id,
                parameter_commitment=authorized_commitment,
            ),
        )

    assert await repository.query(_query()) == ()


@pytest.mark.asyncio
async def test_memory_subject_revocation_expires_pending_proposals_transactionally(
    memory_database: _MemoryDatabase,
) -> None:
    clock = _Clock()
    factory = _uow_factory(memory_database)
    signer = ApprovalEvidenceCommitments(
        PrivateCommitmentService(task1_test_identity_keys().action_parameters)
    )
    handler = MemorySubjectAuthorityRevocationHandler(
        closures=ApprovalClosureHistory(
            evidence=ApprovalEvidenceRepository(commitments=signer),
            commitments=signer,
        )
    )

    def load_evidence(tx: UnitOfWorkProtocol):
        request = tuple(
            tx.exec_driver_sql(
                "SELECT payload,key_id,mac FROM memory_approval_request_evidence "
                "WHERE request_id=? AND request_version=1",
                (str(PROPOSAL_ID),),
            ).one()
        )
        events = tuple(
            tuple(row)
            for row in tx.exec_driver_sql(
                "SELECT record_kind,payload,key_id,mac FROM memory_approval_event_evidence "
                "WHERE request_id=? AND request_version=1 ORDER BY record_kind",
                (str(PROPOSAL_ID),),
            )
        )
        return request, events

    def require_closure(rows) -> ApprovalClosureEvidence:
        request_row, events = rows
        assert len(events) == 1, "subject revocation must retain its signed closure"
        kind, payload, key_id, mac = events[0]
        assert kind == "closure"
        request = signer.open_request(
            SealedApprovalEvidence(
                request_row[0],
                CommitmentValue("HMAC-SHA-256", request_row[1], request_row[2]),
            )
        )
        closure = signer.open_closure(
            SealedApprovalEvidence(payload, CommitmentValue("HMAC-SHA-256", key_id, mac))
        )
        assert closure.key == ApprovalRequestKey("memory", PROPOSAL_ID, 1)
        assert closure.household_id == HOUSEHOLD_ID
        assert closure.request_commitment == signer.seal_request(request).commitment
        assert closure.cause == "subject_revoked"
        assert closure.actor_subject_id is None
        assert closure.closed_at == NOW
        return closure

    try:
        repository = SqlMemoryRepository(factory, clock)
        service = _proposal_service(factory, repository, clock)
        proposal = await service.stage(_draft(), _context())
        async with factory() as uow:
            await handler.revoke_in_uow(
                cast(IdentityUnitOfWork, uow),
                household_id=HOUSEHOLD_ID,
                subject_id=SUBJECT_ID,
                through_generation=1,
                reason="test",
                now=NOW,
            )
            first = require_closure(await uow.run_sync(load_evidence))

        with memory_database.engine.connect() as connection:
            assert connection.exec_driver_sql(
                "SELECT status,decided_at,decided_by_subject_id "
                "FROM memory_proposals WHERE proposal_id=?",
                (str(proposal.draft.proposal_id),),
            ).one() == ("pending", None, None)
            assert load_evidence(connection)[1] == ()

        async with factory() as uow:
            await handler.revoke_in_uow(
                cast(IdentityUnitOfWork, uow),
                household_id=HOUSEHOLD_ID,
                subject_id=SUBJECT_ID,
                through_generation=1,
                reason="test",
                now=NOW,
            )
            assert require_closure(await uow.run_sync(load_evidence)) == first
            await uow.commit()

        with memory_database.engine.connect() as connection:
            assert connection.exec_driver_sql(
                "SELECT status,decided_at,decided_by_subject_id "
                "FROM memory_proposals WHERE proposal_id=?",
                (str(proposal.draft.proposal_id),),
            ).one() == ("expired", utc_storage(NOW), str(SUBJECT_ID))
            assert require_closure(load_evidence(connection)) == first
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_memory_subject_revocation_damaged_selected_request_rolls_back_source(
    memory_database: _MemoryDatabase,
) -> None:
    clock = _Clock()
    factory = _uow_factory(memory_database)
    signer = ApprovalEvidenceCommitments(
        PrivateCommitmentService(task1_test_identity_keys().action_parameters)
    )
    handler = MemorySubjectAuthorityRevocationHandler(
        closures=ApprovalClosureHistory(
            evidence=ApprovalEvidenceRepository(commitments=signer),
            commitments=signer,
        )
    )

    def snapshot() -> dict[str, tuple[tuple[object, ...], ...]]:
        with memory_database.engine.connect() as connection:
            return {
                table: tuple(
                    sorted(
                        (
                            tuple(row)
                            for row in connection.exec_driver_sql(f"SELECT * FROM {table}")
                        ),
                        key=repr,
                    )
                )
                for table in (
                    "memory_proposals",
                    "memory_approval_request_evidence",
                    "memory_approval_event_evidence",
                )
            }

    try:
        repository = SqlMemoryRepository(factory, clock)
        service = _proposal_service(factory, repository, clock)
        proposal = await service.stage(_draft(), _context())
        with memory_database.engine.begin() as connection:
            payload, key_id, _mac = connection.exec_driver_sql(
                "SELECT payload,key_id,mac FROM memory_approval_request_evidence "
                "WHERE request_id=? AND request_version=1",
                (str(proposal.draft.proposal_id),),
            ).one()
            connection.exec_driver_sql(
                "DELETE FROM memory_approval_request_evidence "
                "WHERE request_id=? AND request_version=1",
                (str(proposal.draft.proposal_id),),
            )
            connection.exec_driver_sql(
                "INSERT INTO memory_approval_request_evidence "
                "(request_id,request_version,payload,key_id,mac) VALUES (?,1,?,?,?)",
                (str(proposal.draft.proposal_id), payload, key_id, "A" * 43 + "="),
            )
        baseline = snapshot()
        witnessed: list[tuple[str, int]] = []

        def witness_source_update(
            connection,
            _cursor,
            statement,
            _parameters,
            _context,
            _executemany,
        ) -> None:
            if not statement.startswith("UPDATE memory_proposals SET status='expired'"):
                return
            witnessed.append(
                (
                    connection.exec_driver_sql(
                        "SELECT status FROM memory_proposals WHERE proposal_id=?",
                        (str(proposal.draft.proposal_id),),
                    ).scalar_one(),
                    connection.exec_driver_sql(
                        "SELECT count(*) FROM memory_approval_event_evidence WHERE request_id=?",
                        (str(proposal.draft.proposal_id),),
                    ).scalar_one(),
                )
            )

        event.listen(memory_database.engine, "after_cursor_execute", witness_source_update)
        try:
            with pytest.raises(ValueError, match="^invalid approval evidence$"):
                async with factory() as uow:
                    await handler.revoke_in_uow(
                        cast(IdentityUnitOfWork, uow),
                        household_id=HOUSEHOLD_ID,
                        subject_id=SUBJECT_ID,
                        through_generation=1,
                        reason="test",
                        now=NOW,
                    )
        finally:
            event.remove(
                memory_database.engine,
                "after_cursor_execute",
                witness_source_update,
            )

        assert witnessed == [("expired", 0)]
        assert snapshot() == baseline
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_memory_subject_revocation_cancellation_after_callback_commits_nothing(
    memory_database: _MemoryDatabase,
    monkeypatch,
) -> None:
    clock = _Clock()
    factory = _uow_factory(memory_database)
    signer = ApprovalEvidenceCommitments(
        PrivateCommitmentService(task1_test_identity_keys().action_parameters)
    )
    handler = MemorySubjectAuthorityRevocationHandler(
        closures=ApprovalClosureHistory(
            evidence=ApprovalEvidenceRepository(commitments=signer),
            commitments=signer,
        )
    )

    def snapshot() -> dict[str, tuple[tuple[object, ...], ...]]:
        with memory_database.engine.connect() as connection:
            return {
                table: tuple(
                    sorted(
                        (
                            tuple(row)
                            for row in connection.exec_driver_sql(f"SELECT * FROM {table}")
                        ),
                        key=repr,
                    )
                )
                for table in (
                    "memory_proposals",
                    "memory_approval_request_evidence",
                    "memory_approval_event_evidence",
                )
            }

    task: asyncio.Task[None] | None = None
    waiter: asyncio.Task[bool] | None = None
    callback_returned = asyncio.Event()
    release = asyncio.Event()
    observed: list[tuple[str, int]] = []
    original_run_sync = AsyncUnitOfWork.run_sync
    try:
        repository = SqlMemoryRepository(factory, clock)
        service = _proposal_service(factory, repository, clock)
        proposal = await service.stage(_draft(), _context())
        baseline = snapshot()

        async def pause_after_expiry(self, operation):
            result = await original_run_sync(self, operation)
            if operation.__name__ == "expire_pending":
                observed.append(
                    await original_run_sync(
                        self,
                        lambda tx: (
                            tx.exec_driver_sql(
                                "SELECT status FROM memory_proposals WHERE proposal_id=?",
                                (str(proposal.draft.proposal_id),),
                            ).scalar_one(),
                            tx.exec_driver_sql(
                                "SELECT count(*) FROM memory_approval_event_evidence "
                                "WHERE request_id=? AND record_kind='closure'",
                                (str(proposal.draft.proposal_id),),
                            ).scalar_one(),
                        ),
                    )
                )
                callback_returned.set()
                await release.wait()
            return result

        monkeypatch.setattr(AsyncUnitOfWork, "run_sync", pause_after_expiry)

        async def revoke_and_commit() -> None:
            async with factory() as uow:
                await handler.revoke_in_uow(
                    cast(IdentityUnitOfWork, uow),
                    household_id=HOUSEHOLD_ID,
                    subject_id=SUBJECT_ID,
                    through_generation=1,
                    reason="test",
                    now=NOW,
                )
                await uow.commit()

        task = asyncio.create_task(revoke_and_commit())
        waiter = asyncio.create_task(callback_returned.wait())
        done, _pending = await asyncio.wait(
            {task, waiter},
            timeout=5,
            return_when=asyncio.FIRST_COMPLETED,
        )
        if not done:
            pytest.fail("subject closure callback gate timed out")
        if task in done:
            result = task.result()
            pytest.fail(f"subject revocation completed before closure gate: {result!r}")
        assert waiter in done and waiter.result() is True
        assert observed == [("expired", 1)]
        task.cancel()
    finally:
        primary_error = sys.exception()
        cleanup_errors: list[BaseException] = []
        release.set()
        for owned in (waiter, task):
            if owned is not None and not owned.done():
                owned.cancel()
        for owned in (waiter, task):
            if owned is not None:
                try:
                    await owned
                except asyncio.CancelledError:
                    pass
                except BaseException as cleanup_error:
                    if cleanup_error is not primary_error:
                        cleanup_errors.append(cleanup_error)
        try:
            await factory.aclose()
        except BaseException as cleanup_error:
            cleanup_errors.append(cleanup_error)
        if cleanup_errors:
            if primary_error is not None:
                for cleanup_error in cleanup_errors:
                    primary_error.add_note(
                        "additional subject cancellation cleanup failure: "
                        f"{type(cleanup_error).__name__}: {cleanup_error}"
                    )
            else:
                cleanup_error = cleanup_errors[0]
                for additional_error in cleanup_errors[1:]:
                    cleanup_error.add_note(
                        "additional subject cancellation cleanup failure: "
                        f"{type(additional_error).__name__}: {additional_error}"
                    )
                raise cleanup_error

    assert task is not None
    if not task.cancelled():
        result = task.result()
        pytest.fail(f"subject revocation escaped cancellation: {result!r}")
    assert task.cancelled()
    assert snapshot() == baseline


@pytest.mark.asyncio
async def test_memory_query_service_enforces_audience_and_child_consent(
    memory_database: _MemoryDatabase,
) -> None:
    _insert_subject(memory_database, OWNER_SUBJECT_ID, profile_class="owner")
    _insert_subject(
        memory_database,
        CHILD_SUBJECT_ID,
        profile_class="k2",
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
    _insert_child_memory_record_fixture_sql(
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
        _Clock(),
        child_memory_consents=child_consents,
    )
    read_context = MemoryReadContext

    self_records = await service.query(
        _query(subject_id=SUBJECT_ID),
        read_context(household_id=HOUSEHOLD_ID, actor_subject_id=SUBJECT_ID),
    )
    other_adult_records = await service.query(
        _query(subject_id=SUBJECT_ID),
        read_context(household_id=HOUSEHOLD_ID, actor_subject_id=OTHER_SUBJECT_ID),
    )
    owner_records = await service.query(
        _query(subject_id=SUBJECT_ID),
        read_context(household_id=HOUSEHOLD_ID, actor_subject_id=OWNER_SUBJECT_ID),
    )

    # Policy bodies require actual current owner authority, regardless of audience.
    assert {record.memory_id for record in self_records} == {private.memory_id}
    assert other_adult_records == owner_records == ()
    with memory_database.engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO current_owner_authority "
            "(household_id,subject_id,owner_generation,changed_at) "
            "VALUES (?,?,1,?)",
            (str(HOUSEHOLD_ID), str(OWNER_SUBJECT_ID), utc_storage(NOW)),
        )
    owner_records = await service.query(
        _query(subject_id=SUBJECT_ID),
        read_context(household_id=HOUSEHOLD_ID, actor_subject_id=OWNER_SUBJECT_ID),
    )
    assert [record.memory_id for record in owner_records] == [adult_shared.memory_id]
    assert (
        await service.query(
            _query(subject_id=CHILD_SUBJECT_ID),
            read_context(household_id=HOUSEHOLD_ID, actor_subject_id=OTHER_SUBJECT_ID),
        )
        == ()
    )
    _insert_child_durable_memory_consent(memory_database)
    assert (
        await service.query(
            _query(subject_id=CHILD_SUBJECT_ID),
            read_context(household_id=HOUSEHOLD_ID, actor_subject_id=OTHER_SUBJECT_ID),
        )
        == ()
    )
    assert child_consents.calls == 0


@pytest.mark.asyncio
async def test_memory_query_service_denies_consent_revoked_between_check_and_body_read(
    memory_database: _MemoryDatabase,
) -> None:
    _insert_subject(
        memory_database,
        CHILD_SUBJECT_ID,
        profile_class="k2",
        guardian_id=OTHER_SUBJECT_ID,
        guardian_generation=1,
    )
    _insert_child_memory_record_fixture_sql(
        memory_database,
        _approved_memory(
            MemoryKind.PROCEDURAL,
            subject_id=CHILD_SUBJECT_ID,
            audience=MemoryAudience.GUARDIAN_CHILD,
        ),
    )
    _insert_child_durable_memory_consent(memory_database)
    child_consents = _RevokingAfterVerificationChildMemoryConsentVerifier(memory_database)
    service = memory_local.LocalMemoryQueryService(
        _uow_factory(memory_database),
        _Clock(),
        child_memory_consents=child_consents,
    )

    assert (
        await service.query(
            _query(subject_id=CHILD_SUBJECT_ID),
            MemoryReadContext(household_id=HOUSEHOLD_ID, actor_subject_id=OTHER_SUBJECT_ID),
        )
        == ()
    )


@pytest.mark.asyncio
async def test_memory_query_service_uses_canonical_sensitivity_rank(
    memory_database: _MemoryDatabase,
) -> None:
    repository = _repository(memory_database)
    stored: dict[Sensitivity, MemoryRecord] = {}
    for sensitivity in Sensitivity:
        stored[sensitivity] = await repository.create(
            _approved_memory(MemoryKind.PREFERENCE, sensitivity=sensitivity)
        )
    service = memory_local.LocalMemoryQueryService(_uow_factory(memory_database), _Clock())
    context = MemoryReadContext(
        household_id=HOUSEHOLD_ID,
        actor_subject_id=SUBJECT_ID,
    )

    for maximum, expected_sensitivities in _EXPECTED_SENSITIVITY_LEVELS.items():
        records = await service.query(
            _query().model_copy(update={"maximum_sensitivity": maximum}),
            context,
        )

        assert {record.sensitivity for record in records} == expected_sensitivities
        assert {record.memory_id for record in records} == {
            stored[sensitivity].memory_id for sensitivity in expected_sensitivities
        }


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("maximum", "poisoned"),
    (
        (Sensitivity.PUBLIC, Sensitivity.HOUSEHOLD),
        (Sensitivity.HOUSEHOLD, Sensitivity.PERSONAL),
        (Sensitivity.PERSONAL, Sensitivity.SENSITIVE),
        (Sensitivity.SENSITIVE, Sensitivity.RESTRICTED),
    ),
)
async def test_memory_query_service_filters_disallowed_sensitivity_before_body_read(
    memory_database: _MemoryDatabase,
    maximum: Sensitivity,
    poisoned: Sensitivity,
) -> None:
    repository = _repository(memory_database)
    public_record = await repository.create(
        _approved_memory(MemoryKind.PREFERENCE, sensitivity=Sensitivity.PUBLIC)
    )
    poisoned_record = await repository.create(
        _approved_memory(MemoryKind.PROCEDURAL, sensitivity=poisoned)
    )
    with memory_database.engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE memory_records SET content_json=? WHERE memory_id=?",
            (
                '{"kind":"procedural","name":"poison","steps":[]}',
                str(poisoned_record.memory_id),
            ),
        )
    service = memory_local.LocalMemoryQueryService(_uow_factory(memory_database), _Clock())

    records = await service.query(
        _query().model_copy(update={"maximum_sensitivity": maximum}),
        MemoryReadContext(
            household_id=HOUSEHOLD_ID,
            actor_subject_id=SUBJECT_ID,
        ),
    )

    assert [record.memory_id for record in records] == [public_record.memory_id]


@pytest.mark.asyncio
async def test_query_filter_snapshot_cannot_rebind_after_candidate_selection(
    memory_database,
    monkeypatch,
):
    from sqlalchemy import event

    repository = _repository(memory_database)
    record = await repository.create(
        _approved_memory().model_copy(update={"sensitivity": Sensitivity.PUBLIC})
    )
    service = memory_local.LocalMemoryQueryService(_uow_factory(memory_database), _Clock())
    original = memory_local.LocalMemoryQueryService._project_candidates

    async def change_before_projection(self, candidates, context, purpose, limit):
        with memory_database.engine.begin() as db:
            db.exec_driver_sql(
                "UPDATE memory_records SET sensitivity='restricted' WHERE memory_id=?",
                (str(record.memory_id),),
            )
        return await original(self, candidates, context, purpose, limit)

    monkeypatch.setattr(
        memory_local.LocalMemoryQueryService, "_project_candidates", change_before_projection
    )
    statements = []

    def observe(_connection, _cursor, statement, _parameters, _context, _executemany):
        if statement.lower().startswith("select") and "content_json" in statement:
            statements.append(statement)

    event.listen(memory_database.engine, "before_cursor_execute", observe)
    try:
        records = await service.query(
            _query().model_copy(update={"maximum_sensitivity": Sensitivity.PUBLIC}),
            MemoryReadContext(household_id=HOUSEHOLD_ID, actor_subject_id=SUBJECT_ID),
        )
    finally:
        event.remove(memory_database.engine, "before_cursor_execute", observe)
    assert (records, statements) == ((), [])


@pytest.mark.asyncio
async def test_recall_preserves_six_limit_exact_order_and_expiry(memory_database):
    repository = _repository(memory_database)
    records = [await repository.create(_approved_memory()) for _ in range(9)]
    with memory_database.engine.begin() as db:
        db.exec_driver_sql(
            "UPDATE memory_records SET valid_until=? WHERE memory_id=?",
            (utc_storage(NOW), str(records[0].memory_id)),
        )
        expected = tuple(
            UUID(row[0])
            for row in db.exec_driver_sql(
                "SELECT memory_id FROM memory_records WHERE valid_until IS NULL ORDER BY "
                "updated_at DESC,memory_id DESC LIMIT 6"
            ).fetchall()
        )
    service = memory_local.LocalMemoryQueryService(_uow_factory(memory_database), _Clock())
    actual = await service.query(
        _query(), MemoryReadContext(household_id=HOUSEHOLD_ID, actor_subject_id=SUBJECT_ID)
    )
    assert tuple(record.memory_id for record in actual) == expected
    assert len(actual) == 6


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
    )
    stored = _insert_child_memory_record_fixture_sql(
        memory_database,
        _approved_memory(
            MemoryKind.PROCEDURAL,
            subject_id=CHILD_SUBJECT_ID,
            audience=MemoryAudience.GUARDIAN_CHILD,
        ),
    )
    _insert_child_durable_memory_consent(memory_database, tamper_hmac=True)
    with memory_database.engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE memory_records SET content_json=? WHERE memory_id=?",
            (
                '{"kind":"procedural","name":"broken","steps":[]}',
                str(stored.memory_id),
            ),
        )
    child_consents = _ChildMemoryConsentVerifier(memory_database)
    service = memory_local.LocalMemoryQueryService(
        _uow_factory(memory_database),
        _Clock(),
        child_memory_consents=child_consents,
    )

    assert (
        await service.query(
            _query(subject_id=CHILD_SUBJECT_ID),
            MemoryReadContext(household_id=HOUSEHOLD_ID, actor_subject_id=OTHER_SUBJECT_ID),
        )
        == ()
    )

    assert child_consents.calls == 0


@pytest.mark.asyncio
async def test_memory_failed_decision_rolls_back_without_record_side_effect(
    memory_database: _MemoryDatabase,
) -> None:
    repository = _repository(memory_database)
    service = _proposal_service(_uow_factory(memory_database), repository, _Clock())
    proposal = await service.stage(_draft(), _context())

    with pytest.raises(PermissionError, match="memory proposal version mismatch"):
        await service.decide(
            DecideMemoryProposal(
                proposal_id=proposal.draft.proposal_id,
                decision="approve",
                edited_content=None,
                expected_version=2,
            ),
            _auth("memory.approve"),
        )

    assert await repository.query(_query()) == ()
