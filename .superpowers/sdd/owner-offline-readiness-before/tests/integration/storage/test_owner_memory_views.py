from __future__ import annotations

import json
from collections.abc import Iterator
from contextlib import asynccontextmanager, contextmanager
from dataclasses import dataclass
from datetime import timedelta, timezone
from hashlib import sha256
from types import SimpleNamespace
from typing import Any
from uuid import UUID, uuid4

import pytest
import pytest_asyncio
from cryptography.hazmat.primitives.asymmetric import ec
from sqlalchemy import event
from tuntun_contracts.base import Sensitivity
from tuntun_contracts.memory import (
    ApprovedMemory,
    MemoryAudience,
    MemoryReadContext,
    WorkingContent,
)
from tuntun_core.adapters.sqlcipher.local_memory import (
    _proposal_context_from_row,
    _proposal_draft_from_row,
)
from tuntun_core.adapters.sqlcipher.memory_repository import SqlMemoryRepository
from tuntun_core.adapters.sqlcipher.owner_memory_tokens import (
    MemoryHandleTarget,
    MemoryPageBoundary,
    OwnerMemoryTokenCipher,
)
from tuntun_core.api.identity_memory_dtos import MemoryBodyView, MemoryFilter, MemoryListView
from tuntun_core.api.owner_auth import OwnerRequestContext
from tuntun_core.services.storage_time import utc_storage

from tests.integration.data_lifecycle.test_export_delete import _insert_lifecycle_subject
from tests.integration.memory.test_child_memory_decisions import _contents
from tests.integration.memory.test_child_memory_proposal_authority import _alter_draft
from tests.integration.storage.test_owner_memory_mutations import (
    _owner_memory_runtime,
    _prepare,
    _stage_preference,
    _verify,
)
from tests.integration.storage.test_owner_memory_snapshots import _stage_direct_deletes
from tests.integration.storage.test_production_owner_passkeys import (
    _cose_p256_public_key,
    _seed_admin_session,
    _user_handle,
)


async def _approve_prepared(h: Any) -> UUID:
    intent, key, prepared = await _prepare(h)
    grant = await _verify(h, prepared, key)
    receipt = await h.owner.mutations.execute(h.context, intent, key, grant.step_up_grant_id)
    assert receipt.outcome == "executed"
    memory_id = prepared.proposal.draft.child_decision_evidence.result_memory_id
    assert type(memory_id) is UUID
    return memory_id


@pytest_asyncio.fixture
async def owner_memory_reader_runtime(migrated_database: Any):
    async with _owner_memory_runtime(migrated_database) as h:
        memory_id = await _approve_prepared(h)
        yield h, memory_id


def _reader(h: Any, **overrides):
    # Deferred import keeps the real fixture proof runnable before Task 4 production.
    from tuntun_core.adapters.sqlcipher.owner_memory_views import SqlOwnerMemoryReader

    parameters = {
        "household_id": h.context.principal.household_id,
        "async_uow_factory": h.factory,
        "clock": h.clock,
        "keys": h.keys,
        "authority": h.owner.auth.sessions,
        "memory_queries": h.actions.memory_queries,
        "action_proposals": h.actions.action_proposals,
    }
    return SqlOwnerMemoryReader(**{**parameters, **overrides})


def _unsafe_context(context, **updates):
    result = object.__new__(OwnerRequestContext)
    object.__setattr__(result, "principal", context.principal.model_copy(update=updates))
    object.__setattr__(result, "lan_origin_generation", None)
    return result


def _tokens(h: Any) -> OwnerMemoryTokenCipher:
    return OwnerMemoryTokenCipher(
        h.keys.profile.root_key,
        source_key_id=h.keys.profile.key_id,
        household_id=h.context.principal.household_id,
    )


def _handle(h: Any, memory_id: UUID, subject_id: UUID | None = None) -> str:
    return _tokens(h).seal_memory(
        h.context, MemoryHandleTarget(memory_id, subject_id or h.child_id, 1)
    )


def _content_cases(h: Any) -> dict[str, Any]:
    base = _contents(
        SimpleNamespace(
            child_id=h.child_id, guardian_id=h.context.principal.subject_id, clock=h.clock
        )
    )
    changes = {
        "episodic": {
            "event_summary": "e" * 2000,
            "participant_ids": tuple(uuid4() for _ in range(16)),
        },
        "semantic": {"subject": "s" * 256, "predicate": "p" * 128, "object": "o" * 2000},
        "preference": {
            "category": "c" * 128,
            "key": "k" * 128,
            "value": "v" * 2000,
            "strength_micros": 1000000,
        },
        "procedural": {
            "name": "n" * 256,
            "steps": tuple(f"{index:02d}" + "s" * 510 for index in range(32)),
            "tool_label": "t" * 128,
        },
        "relational": {"relation": "r" * 128, "note": "n" * 1000},
        "policy": {"key": "k" * 128, "value": "v" * 2000},
    }
    result = {
        kind: type(content).model_validate(
            {**content.model_dump(mode="python"), **changes[kind]}, strict=True
        )
        for kind, content in base.items()
    }
    result["policy_bool"] = type(base["policy"])(kind="policy", key="boolean", value=False)
    result["policy_int"] = type(base["policy"])(kind="policy", key="integer", value=0)
    return result


async def _approve_child_content(
    h: Any, content: Any, *, audience=MemoryAudience.GUARDIAN_CHILD
) -> UUID:
    if h.sign_count and h.sign_count % 4 == 0:
        # Preserve real WebAuthn rate admission between two-request ceremonies.
        current = h.clock.now() + timedelta(seconds=61)
        h.clock.now = lambda: current
    # Reuse the actual mapped/source-bound proposal as the all-kind writer tests
    # do, then let production staging capture and sign the changed proposal.
    with h.database.engine.connect() as db:
        row = (
            db.exec_driver_sql(
                "SELECT * FROM memory_proposals WHERE proposal_id=?", (str(h.proposal_id),)
            )
            .mappings()
            .one()
        )
        draft, context = _proposal_draft_from_row(row), _proposal_context_from_row(row)
    changed = _alter_draft(
        draft, proposal_id=uuid4(), idempotency_key=uuid4(), content=content, audience=audience
    )
    staged = await h.actions.memory_proposals.stage(changed, context)
    assert staged.status == "pending"
    h.proposal_id = changed.proposal_id
    return await _approve_prepared(h)


async def _create_adult_content(
    h: Any,
    content: Any,
    *,
    subject_id=None,
    audience=MemoryAudience.SUBJECT_PRIVATE,
    memory_id=None,
    valid_until=None,
    sensitivity=Sensitivity.PERSONAL,
    created_at=None,
) -> UUID:
    with h.database.engine.connect() as db:
        row = (
            db.exec_driver_sql(
                "SELECT * FROM memory_proposals WHERE proposal_id=?", (str(h.proposal_id),)
            )
            .mappings()
            .one()
        )
        source = _proposal_draft_from_row(row)
    clock = h.clock if created_at is None else SimpleNamespace(now=lambda: created_at)
    record = await SqlMemoryRepository(h.factory, clock).create(
        ApprovedMemory(
            memory_id=memory_id or uuid4(),
            household_id=h.context.principal.household_id,
            subject_id=subject_id or h.context.principal.subject_id,
            content=content,
            audience=audience,
            sensitivity=sensitivity,
            approved_proposal_id=uuid4(),
            source_receipt_ids=source.source_receipt_ids,
            valid_until=valid_until,
        )
    )
    return record.memory_id


@asynccontextmanager
async def _paging_runtime(database):
    async with _owner_memory_runtime(database) as h:
        now = h.clock.now()
        created_at = now - timedelta(days=1)
        content = _content_cases(h)["preference"]
        denied, nonmatching, eligible, tail = [], [], [], []
        groups = ((denied, 129), (nonmatching, 129), (eligible, 3), (tail, 4))
        index = 0
        for group, count in groups:
            for _ in range(count):
                index += 1
                memory_id = await _create_adult_content(
                    h,
                    content,
                    memory_id=UUID(int=700000 + index),
                    valid_until=now if group is eligible else None,
                    created_at=created_at,
                )
                group.append(memory_id)
        with h.database.engine.begin() as db:
            for memory_id in denied + tail:
                db.exec_driver_sql(
                    "UPDATE memory_records SET updated_at=? WHERE memory_id=?",
                    (utc_storage(now + timedelta(minutes=1)), str(memory_id)),
                )
        yield (
            h,
            SimpleNamespace(
                denied=tuple(denied),
                nonmatching=tuple(nonmatching),
                eligible=tuple(eligible),
                tail=tuple(tail),
                created_at=created_at,
            ),
        )


@asynccontextmanager
async def _pending_runtime(database, count):
    async with _owner_memory_runtime(database) as h:
        memory_id = await _approve_prepared(h)
        stale = await _stage_direct_deletes(
            h, memory_id, proposal_ids=(uuid4(),), expected_version=2
        )
        wrong_subject = await _stage_direct_deletes(
            h,
            memory_id,
            proposal_ids=(uuid4(),),
            target_subject_id=h.context.principal.subject_id,
        )
        exact_ids = tuple(uuid4() for _ in range(count))
        exact = await _stage_direct_deletes(h, memory_id, proposal_ids=exact_ids)
        assert len(stale) == len(wrong_subject) == 1 and len(exact) == count
        yield h, memory_id, exact_ids


@asynccontextmanager
async def _content_runtime(database, profile_class="k2"):
    async with _owner_memory_runtime(database, profile_class) as h:
        records = []
        for case, content in _content_cases(h).items():
            memory_id = await _approve_child_content(h, content)
            records.append((case, MemoryHandleTarget(memory_id, h.child_id, 1), content))
        working = WorkingContent(
            kind="working",
            state_summary="w" * 2000,
            unresolved_intents=tuple(f"{index:02d}" + "i" * 254 for index in range(8)),
        )
        adult_id = await _create_adult_content(h, working)
        records.append(
            ("working", MemoryHandleTarget(adult_id, h.context.principal.subject_id, 1), working)
        )
        yield h, tuple(records)


@asynccontextmanager
async def _incompatible_runtime(database):
    async with _owner_memory_runtime(database) as h:
        base = _contents(
            SimpleNamespace(
                child_id=h.child_id, guardian_id=h.context.principal.subject_id, clock=h.clock
            )
        )
        cases = (
            ("semantic_empty", base["semantic"], {"subject": ""}),
            ("preference_control", base["preference"], {"value": "first\nsecond"}),
            ("policy_long", base["policy"], {"value": "p" * 2001}),
            ("episodic_empty", base["episodic"], {"event_summary": ""}),
            ("relational_control", base["relational"], {"note": "tab\tnote"}),
        )
        records = []
        for case, original, changes in cases:
            content = type(original).model_validate(
                {**original.model_dump(mode="python"), **changes}, strict=True
            )
            memory_id = await _approve_child_content(h, content)
            records.append((case, MemoryHandleTarget(memory_id, h.child_id, 1), content))
        for case, content in (
            (
                "working_duplicate",
                WorkingContent(
                    kind="working", state_summary="state", unresolved_intents=("same", "same")
                ),
            ),
            (
                "working_empty",
                WorkingContent(kind="working", state_summary="", unresolved_intents=()),
            ),
        ):
            memory_id = await _create_adult_content(h, content)
            records.append(
                (case, MemoryHandleTarget(memory_id, h.context.principal.subject_id, 1), content)
            )
        yield h, tuple(records)


def _expected_content(h, target, content):
    expected = content.model_dump(mode="python")
    if content.kind == "episodic":
        expected["participant_handles"] = tuple(
            _tokens(h).participant_ref(h.context, target, participant)
            for participant in expected.pop("participant_ids")
        )
    elif content.kind == "relational":
        expected["subject_profile_handle"] = _tokens(h).profile_ref(
            h.context, target, expected.pop("subject_id")
        )
        expected["object_profile_handle"] = _tokens(h).profile_ref(
            h.context, target, expected.pop("object_subject_id")
        )
    return expected


def _seed_successor_owner(h):
    # This is synthetic current-session setup, like the base harness. Child
    # authority remains entirely writer-produced under its unchanged guardian.
    previous = h.context.principal
    owner_id, credential_id = uuid4(), uuid4()
    credential_bytes = uuid4().bytes + uuid4().bytes
    private_key = ec.generate_private_key(ec.SECP256R1())
    principal = previous.model_copy(
        update={"admin_session_id": uuid4(), "subject_id": owner_id, "owner_generation": 2}
    )
    with h.database.engine.begin() as db:
        db.exec_driver_sql(
            "UPDATE subjects SET profile_class='adult' WHERE id=?", (str(previous.subject_id),)
        )
        _insert_lifecycle_subject(
            db,
            household_id=previous.household_id,
            subject_id=owner_id,
            profile_class="owner",
            authority_generation=2,
            version=1,
        )
        db.exec_driver_sql(
            "UPDATE current_owner_authority SET subject_id=?,owner_generation=2,changed_at=? "
            "WHERE household_id=?",
            (str(owner_id), utc_storage(h.clock.now()), str(previous.household_id)),
        )
        db.exec_driver_sql(
            "INSERT INTO webauthn_credentials "
            "(id,household_id,subject_id,capability,credential_id_bytes,credential_id_sha256,"
            "public_key_cose,user_handle,sign_count,transports_json,rp_id,origin,"
            "owner_generation,profile_version,credential_version,aaguid,attestation_format,"
            "device_type,backed_up,created_at,last_used_at,revoked_at) "
            "SELECT ?,household_id,?,capability,?,?,?,?,0,transports_json,rp_id,origin,"
            "2,1,1,aaguid,attestation_format,device_type,backed_up,?,NULL,NULL "
            "FROM webauthn_credentials WHERE subject_id=?",
            (
                str(credential_id),
                str(owner_id),
                credential_bytes,
                sha256(credential_bytes).digest(),
                _cose_p256_public_key(private_key),
                _user_handle(previous.household_id, owner_id),
                utc_storage(h.clock.now()),
                str(previous.subject_id),
            ),
        )
    _seed_admin_session(h.database.engine, principal)
    with h.database.engine.begin() as db:
        db.exec_driver_sql(
            "INSERT INTO webauthn_session_authorities "
            "(admin_session_id,credential_id,credential_version,created_at) VALUES (?,?,1,?)",
            (str(principal.admin_session_id), str(credential_id), utc_storage(h.clock.now())),
        )
    h.context = OwnerRequestContext(principal=principal)
    return previous.subject_id


def _renew_synthetic_owner_session(h, now):
    previous = h.context.principal
    principal = previous.model_copy(
        update={
            "admin_session_id": uuid4(),
            "authenticated_at": now,
            "idle_expires_at": now + timedelta(minutes=15),
            "absolute_expires_at": now + timedelta(hours=8),
        }
    )
    _seed_admin_session(h.database.engine, principal)
    with h.database.engine.begin() as db:
        db.exec_driver_sql(
            "UPDATE admin_sessions SET authenticated_at=? WHERE id=?",
            (utc_storage(now), str(principal.admin_session_id)),
        )
        db.exec_driver_sql(
            "INSERT INTO webauthn_session_authorities "
            "(admin_session_id,credential_id,credential_version,created_at) "
            "SELECT ?,credential_id,credential_version,? FROM webauthn_session_authorities "
            "WHERE admin_session_id=?",
            (str(principal.admin_session_id), utc_storage(now), str(previous.admin_session_id)),
        )
    h.context = OwnerRequestContext(principal=principal)
    h.clock.now = lambda: now


@asynccontextmanager
async def _retained_child_runtime(database):
    async with _owner_memory_runtime(database) as h:
        content = _content_cases(h)["episodic"]
        memory_id = await _approve_child_content(h, content)
        async with h.factory() as uow:
            metadata = await h.actions.memory_queries.load_metadata_in_uow(uow, memory_id)
            await uow.rollback()
        assert metadata.valid_until is not None and metadata.valid_until < h.consent.expires_at
        _renew_synthetic_owner_session(h, metadata.valid_until)
        yield h, memory_id, content, metadata.valid_until


@asynccontextmanager
async def _audience_runtime(database, profile_class="k2"):
    async with _owner_memory_runtime(database, profile_class) as h:
        contents = _content_cases(h)
        records = []
        for case, content, audience, visibility in (
            ("child_private", contents["preference"], MemoryAudience.GUARDIAN_CHILD, "opaque"),
            ("child_shared", contents["semantic"], MemoryAudience.HOUSEHOLD_ALL, "body"),
            ("child_policy", contents["policy_bool"], MemoryAudience.GUARDIAN_CHILD, "body"),
        ):
            memory_id = await _approve_child_content(h, content, audience=audience)
            records.append(
                (case, MemoryHandleTarget(memory_id, h.child_id, 1), content, visibility, "current")
            )
        previous_owner = _seed_successor_owner(h)
        for case, subject, audience, visibility in (
            (
                "owner_private",
                h.context.principal.subject_id,
                MemoryAudience.SUBJECT_PRIVATE,
                "body",
            ),
            ("adult_private", previous_owner, MemoryAudience.SUBJECT_PRIVATE, "opaque"),
            ("adult_adults", previous_owner, MemoryAudience.HOUSEHOLD_ADULTS, "body"),
            ("adult_all", previous_owner, MemoryAudience.HOUSEHOLD_ALL, "body"),
        ):
            content = contents["preference"]
            memory_id = await _create_adult_content(
                h, content, subject_id=subject, audience=audience
            )
            records.append(
                (
                    case,
                    MemoryHandleTarget(memory_id, subject, 1),
                    content,
                    visibility,
                    "unavailable",
                )
            )
        yield h, tuple(records)


@dataclass
class _ReadEvents:
    statements: list[str]
    rollbacks: int = 0

    @property
    def body_selects(self) -> list[str]:
        result = []
        for statement in self.statements:
            if not statement.startswith(("select ", "with ")):
                continue
            if not any(table in statement for table in ("memory_records", "memory_proposals")):
                continue
            projection = statement.split(" from ", maxsplit=1)[0]
            if "content_json" in projection or "*" in projection:
                result.append(statement)
        return result

    @property
    def writes(self) -> list[str]:
        return [
            statement
            for statement in self.statements
            if statement.startswith(("insert ", "update ", "delete ", "replace "))
        ]


@contextmanager
def _observe_reads(h: Any) -> Iterator[_ReadEvents]:
    result = _ReadEvents([])

    def statement(_connection, _cursor, sql, _parameters, _context, _many):
        result.statements.append(" ".join(sql.lower().split()))

    def rollback(_connection):
        result.rollbacks += 1

    event.listen(h.database.engine, "before_cursor_execute", statement)
    event.listen(h.database.engine, "rollback", rollback)
    try:
        yield result
    finally:
        event.remove(h.database.engine, "before_cursor_execute", statement)
        event.remove(h.database.engine, "rollback", rollback)


def _read_state(h: Any) -> tuple:
    with h.database.engine.connect() as db:
        return tuple(
            tuple(tuple(row) for row in db.exec_driver_sql(f"SELECT * FROM {table}"))
            for table in (
                "admin_sessions",
                "consent_receipts",
                "memory_records",
                "memory_proposals",
                "action_proposals",
                "audit_receipts",
            )
        )


@pytest.mark.asyncio
@pytest.mark.parametrize("profile_class", ("k2", "n1"))
async def test_fixture_proves_actual_owner_p256_child_writer_authority(
    migrated_database, profile_class
):
    async with _owner_memory_runtime(migrated_database, profile_class) as h:
        memory_id = await _approve_prepared(h)
        before = _read_state(h)
        with _observe_reads(h) as observed:
            async with h.factory() as uow:
                assert (
                    await h.owner.auth.sessions.require_current_in_uow(
                        uow, h.context, h.clock.now()
                    )
                    == h.context
                )
                metadata = await h.actions.memory_queries.load_metadata_in_uow(uow, memory_id)
                assert metadata is not None
                decision = await h.actions.memory_queries.authorize_metadata_in_uow(
                    uow,
                    metadata,
                    MemoryReadContext(
                        household_id=h.context.principal.household_id,
                        actor_subject_id=h.context.principal.subject_id,
                    ),
                    purpose="owner_browser",
                    now=h.clock.now(),
                )
                assert decision.visibility == "body"
                assert decision.consent.receipt_id == h.consent.id
                assert decision.current_owner_generation == h.context.principal.owner_generation
                record = await h.actions.memory_queries.read_authorized_body_in_uow(
                    uow, decision, now=h.clock.now()
                )
                await uow.rollback()
        assert record is not None and record.content.value == "brief"
        assert h.sign_count == 1
        assert len(observed.body_selects) == 1
        assert not observed.writes
        assert observed.rollbacks == 1
        assert _read_state(h) == before


@pytest.mark.asyncio
async def test_list_is_opaque_and_exact_detail_returns_real_child_body(owner_memory_reader_runtime):
    h, memory_id = owner_memory_reader_runtime
    reader = _reader(h)
    before = _read_state(h)
    with _observe_reads(h) as observed:
        listed = await reader.memories(h.context, MemoryFilter(profile_id=h.child_id))
    assert type(listed) is MemoryListView
    assert len(listed.items) == 1 and listed.next_cursor is None
    item = listed.items[0]
    assert item.projection_kind == "opaque_admin"
    assert item.consent_health.state == "current"
    assert item.review_at is item.consent_health.next_review_at is None
    assert item.storage_impact.storage_band == "unavailable"
    assert item.count_impact.related_count_band == "unavailable"
    assert item.count_impact.pending_lifecycle_actions == 0
    assert not item.storage_impact.pending_erasure
    assert observed.body_selects == observed.writes == []
    assert observed.rollbacks == 2
    handle = item.memory_handle
    assert _tokens(h).open_memory(h.context, handle).memory_id == memory_id
    assert str(memory_id) not in listed.model_dump_json()
    with _observe_reads(h) as observed:
        detailed = await reader.memory(h.context, handle)
    assert type(detailed) is MemoryBodyView
    assert detailed.memory_handle == handle
    assert detailed.content.model_dump(mode="python") == {
        "kind": "preference",
        "category": "voice",
        "key": "detail",
        "value": "brief",
        "strength_micros": 900000,
    }
    assert detailed.consent_health.state == "current"
    assert len(observed.body_selects) == 1
    assert not observed.writes and observed.rollbacks == 3
    assert _read_state(h) == before


@pytest.mark.asyncio
async def test_legacy_child_detail_is_opaque_and_never_selects_body(owner_memory_reader_runtime):
    h, memory_id = owner_memory_reader_runtime
    with h.database.engine.begin() as db:
        db.exec_driver_sql(
            "DELETE FROM memory_record_child_authorities WHERE memory_id=?", (str(memory_id),)
        )
    reader, handle = _reader(h), _handle(h, memory_id)
    before = _read_state(h)
    with _observe_reads(h) as observed:
        detailed = await reader.memory(h.context, handle)
    assert detailed.projection_kind == "opaque_admin"
    assert detailed.memory_handle == handle
    assert detailed.consent_health.state == "blocked"
    assert not hasattr(detailed, "content")
    assert observed.body_selects == observed.writes == []
    assert observed.rollbacks == 2
    assert _read_state(h) == before


@pytest.mark.asyncio
async def test_filters_use_safe_current_metadata_and_strict_time_bounds(
    owner_memory_reader_runtime,
):
    h, _memory_id = owner_memory_reader_runtime
    reader, now = _reader(h), h.clock.now()
    cases = (
        (
            MemoryFilter(
                profile_id=h.child_id,
                kinds=("semantic", "preference"),
                states=("active",),
                sensitivity_bands=("personal",),
                consent_health=("current",),
            ),
            1,
        ),
        (MemoryFilter(profile_id=uuid4()), 0),
        (MemoryFilter(kinds=("episodic",)), 0),
        (MemoryFilter(states=("suspended",)), 0),
        (MemoryFilter(consent_health=("unavailable",)), 0),
        (MemoryFilter(review_before=now + timedelta(days=1)), 0),
        (MemoryFilter(created_after=now), 0),
        (MemoryFilter(created_before=now), 0),
        (
            MemoryFilter(
                created_after=now - timedelta(microseconds=1),
                created_before=now + timedelta(microseconds=1),
            ),
            1,
        ),
    )
    for filters, expected in cases:
        with _observe_reads(h) as observed:
            result = await reader.memories(h.context, filters)
        assert len(result.items) == expected and result.next_cursor is None
        assert observed.body_selects == observed.writes == []


@pytest.mark.asyncio
async def test_equal_creation_keyset_pages_preserve_exact_last_returned_boundary(
    owner_memory_reader_runtime,
):
    h, first_id = owner_memory_reader_runtime
    h.proposal_id = await _stage_preference(h)
    second_id = await _approve_prepared(h)
    reader = _reader(h)
    filters = MemoryFilter(profile_id=h.child_id, limit=1)
    with _observe_reads(h) as observed:
        first = await reader.memories(h.context, filters)
        assert len(first.items) == 1 and first.next_cursor is not None
        second = await reader.memories(
            h.context, filters.model_copy(update={"cursor": first.next_cursor})
        )
    assert len(second.items) == 1 and second.next_cursor is None
    actual = tuple(
        _tokens(h).open_memory(h.context, page.items[0].memory_handle).memory_id
        for page in (first, second)
    )
    assert actual == tuple(sorted((first_id, second_id), key=str))
    assert observed.body_selects == observed.writes == []
    assert observed.rollbacks == 4


@pytest.mark.asyncio
async def test_inactive_child_hidden_from_list_and_exact_detail(owner_memory_reader_runtime):
    h, memory_id = owner_memory_reader_runtime
    with h.database.engine.begin() as db:
        db.exec_driver_sql("UPDATE subjects SET active=0 WHERE id=?", (str(h.child_id),))
    reader = _reader(h)
    with _observe_reads(h) as observed:
        listed = await reader.memories(h.context, MemoryFilter(profile_id=h.child_id))
        with pytest.raises(PermissionError):
            await reader.memory(h.context, _handle(h, memory_id))
    assert listed.items == () and listed.next_cursor is None
    assert observed.body_selects == observed.writes == []


@pytest.mark.asyncio
@pytest.mark.parametrize("profile_class", ("k2", "n1"))
async def test_fixture_proves_full_content_from_real_writers(migrated_database, profile_class):
    async with _content_runtime(migrated_database, profile_class) as (h, records):
        assert len(records) == 9 and h.sign_count == 8
        context = MemoryReadContext(
            household_id=h.context.principal.household_id,
            actor_subject_id=h.context.principal.subject_id,
        )
        for case, target, content in records:
            async with h.factory() as uow:
                assert (
                    await h.owner.auth.sessions.require_current_in_uow(
                        uow, h.context, h.clock.now()
                    )
                    == h.context
                )
                metadata = await h.actions.memory_queries.load_metadata_in_uow(
                    uow, target.memory_id
                )
                decision = await h.actions.memory_queries.authorize_metadata_in_uow(
                    uow, metadata, context, purpose="owner_browser", now=h.clock.now()
                )
                assert decision.visibility == "body"
                assert decision.consent.state == ("unavailable" if case == "working" else "current")
                body = await h.actions.memory_queries.read_authorized_body_in_uow(
                    uow, decision, now=h.clock.now()
                )
                await uow.rollback()
            assert body.content == content
            if case in {"policy_bool", "policy_int"}:
                assert type(body.content.value) is type(content.value)


@pytest.mark.asyncio
@pytest.mark.parametrize("profile_class", ("k2", "n1"))
async def test_all_content_is_complete_ordered_and_uses_bound_opaque_references(
    migrated_database, profile_class
):
    async with _content_runtime(migrated_database, profile_class) as (h, records):
        reader = _reader(h)
        for case, target, content in records:
            handle = _tokens(h).seal_memory(h.context, target)
            with _observe_reads(h) as observed:
                result = await reader.memory(h.context, handle)
            assert type(result) is MemoryBodyView
            assert result.memory_handle == handle
            assert result.content.model_dump(mode="python") == _expected_content(h, target, content)
            assert result.consent_health.state == (
                "unavailable" if case == "working" else "current"
            )
            if case in {"policy_bool", "policy_int"}:
                assert type(result.content.value) is type(content.value)
            if case == "episodic":
                assert all(
                    str(participant) not in result.model_dump_json()
                    for participant in content.participant_ids
                )
            if case == "relational":
                assert str(content.subject_id) not in result.model_dump_json()
                assert str(content.object_subject_id) not in result.model_dump_json()
            assert len(observed.body_selects) == 1 and not observed.writes


@pytest.mark.asyncio
async def test_fixture_proves_dto_incompatible_contents_have_valid_canonical_bodies(
    migrated_database,
):
    from pydantic import TypeAdapter, ValidationError
    from tuntun_core.api.identity_memory_dtos import MemoryContentView

    async with _incompatible_runtime(migrated_database) as (h, records):
        assert len(records) == 7 and h.sign_count == 5
        adapter = TypeAdapter(MemoryContentView)
        context = MemoryReadContext(
            household_id=h.context.principal.household_id,
            actor_subject_id=h.context.principal.subject_id,
        )
        for _case, target, content in records:
            async with h.factory() as uow:
                metadata = await h.actions.memory_queries.load_metadata_in_uow(
                    uow, target.memory_id
                )
                decision = await h.actions.memory_queries.authorize_metadata_in_uow(
                    uow, metadata, context, purpose="owner_browser", now=h.clock.now()
                )
                assert decision.visibility == "body"
                body = await h.actions.memory_queries.read_authorized_body_in_uow(
                    uow, decision, now=h.clock.now()
                )
                await uow.rollback()
            assert body.content == content
            with pytest.raises(ValidationError):
                adapter.validate_python(_expected_content(h, target, content), strict=True)


@pytest.mark.asyncio
async def test_incompatible_full_content_fails_detail_without_opaque_fallback(migrated_database):
    async with _incompatible_runtime(migrated_database) as (h, records):
        reader = _reader(h)
        for _case, target, _content in records:
            handle = _tokens(h).seal_memory(h.context, target)
            with _observe_reads(h) as observed, pytest.raises(PermissionError):
                await reader.memory(h.context, handle)
            assert len(observed.body_selects) == 1 and not observed.writes
        with _observe_reads(h) as observed:
            listed = await reader.memories(h.context, MemoryFilter())
        assert len(listed.items) == len(records)
        assert all(item.projection_kind == "opaque_admin" for item in listed.items)
        assert observed.body_selects == observed.writes == []


@pytest.mark.asyncio
@pytest.mark.parametrize("profile_class", ("k2", "n1"))
async def test_fixture_proves_current_successor_owner_and_canonical_audience_matrix(
    migrated_database, profile_class
):
    async with _audience_runtime(migrated_database, profile_class) as (h, records):
        context = MemoryReadContext(
            household_id=h.context.principal.household_id,
            actor_subject_id=h.context.principal.subject_id,
        )
        assert len(records) == 7 and h.sign_count == 3
        for _case, target, content, visibility, consent in records:
            with _observe_reads(h) as observed:
                async with h.factory() as uow:
                    assert (
                        await h.owner.auth.sessions.require_current_in_uow(
                            uow, h.context, h.clock.now()
                        )
                        == h.context
                    )
                    metadata = await h.actions.memory_queries.load_metadata_in_uow(
                        uow, target.memory_id
                    )
                    decision = await h.actions.memory_queries.authorize_metadata_in_uow(
                        uow, metadata, context, purpose="owner_browser", now=h.clock.now()
                    )
                    assert decision.visibility == visibility
                    assert decision.consent.state == consent
                    assert decision.current_owner_generation == 2
                    if visibility == "body":
                        body = await h.actions.memory_queries.read_authorized_body_in_uow(
                            uow, decision, now=h.clock.now()
                        )
                        assert body.content == content
                    await uow.rollback()
            assert len(observed.body_selects) == (1 if visibility == "body" else 0)
            assert not observed.writes and observed.rollbacks == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("profile_class", ("k2", "n1"))
async def test_actual_non_guardian_owner_gets_exact_audience_and_consent_projections(
    migrated_database, profile_class
):
    async with _audience_runtime(migrated_database, profile_class) as (h, records):
        reader = _reader(h)
        before = _read_state(h)
        with _observe_reads(h) as observed:
            listed = await reader.memories(h.context, MemoryFilter())
        assert len(listed.items) == 7 and listed.next_cursor is None
        assert all(item.projection_kind == "opaque_admin" for item in listed.items)
        assert observed.body_selects == observed.writes == [] and observed.rollbacks == 2
        for _case, target, content, visibility, consent in records:
            handle = _tokens(h).seal_memory(h.context, target)
            with _observe_reads(h) as observed:
                result = await reader.memory(h.context, handle)
            assert result.memory_handle == handle
            assert result.consent_health.state == consent
            assert result.projection_kind == (
                "authorized_body" if visibility == "body" else "opaque_admin"
            )
            if visibility == "body":
                assert result.content.model_dump(mode="python") == _expected_content(
                    h, target, content
                )
            else:
                assert not hasattr(result, "content")
                assert not hasattr(result, "audience")
                assert not hasattr(result, "sensitivity")
            assert len(observed.body_selects) == (1 if visibility == "body" else 0)
            assert not observed.writes
            assert observed.rollbacks == (3 if visibility == "body" else 2)
        assert _read_state(h) == before


@pytest.mark.asyncio
async def test_fixture_proves_bulk_repository_rows_cross_candidate_batches(migrated_database):
    from tuntun_core.adapters.sqlcipher.owner_memory_snapshots import select_memory_candidate_rows
    from tuntun_core.services.storage_time import parse_utc_storage

    async with _paging_runtime(migrated_database) as (h, rows):
        boundary, scanned, batches = None, [], []
        context = MemoryReadContext(
            household_id=h.context.principal.household_id,
            actor_subject_id=h.context.principal.subject_id,
        )
        filters = MemoryFilter(profile_id=h.context.principal.subject_id, states=("expired",))
        with _observe_reads(h) as observed:
            async with h.factory() as uow:
                while True:
                    batch = await uow.run_sync(
                        lambda tx, boundary=boundary: select_memory_candidate_rows(
                            tx, context.household_id, filters, boundary
                        )
                    )
                    batches.append(len(batch))
                    for raw_id, raw_time in batch:
                        memory_id = UUID(raw_id)
                        metadata = await h.actions.memory_queries.load_metadata_in_uow(
                            uow, memory_id
                        )
                        decision = await h.actions.memory_queries.authorize_metadata_in_uow(
                            uow, metadata, context, purpose="owner_browser", now=h.clock.now()
                        )
                        assert decision.visibility == (
                            "none" if memory_id in rows.denied + rows.tail else "body"
                        )
                        if memory_id in rows.eligible:
                            assert metadata.valid_until == h.clock.now()
                        scanned.append(memory_id)
                        boundary = MemoryPageBoundary(parse_utc_storage(raw_time), memory_id)
                    if len(batch) < 128:
                        break
                await uow.rollback()
        assert batches == [128, 128, 9]
        assert tuple(scanned) == rows.denied + rows.nonmatching + rows.eligible + rows.tail
        assert observed.body_selects == observed.writes == []


@pytest.mark.asyncio
async def test_paging_scans_long_denied_and_nonmatching_prefix_and_denied_tail(
    migrated_database, monkeypatch
):
    async with _paging_runtime(migrated_database) as (h, rows):
        reader, tokens = _reader(h), _tokens(h)
        filters = MemoryFilter(
            profile_id=h.context.principal.subject_id, states=("expired",), limit=2
        )
        minted = []
        original = OwnerMemoryTokenCipher.seal_memory

        def observe_mint(self, context, target):
            minted.append(target.memory_id)
            return original(self, context, target)

        monkeypatch.setattr(OwnerMemoryTokenCipher, "seal_memory", observe_mint)
        with _observe_reads(h) as observed:
            first = await reader.memories(h.context, filters)
            assert len(first.items) == 2 and first.next_cursor is not None
            assert tokens.open_cursor(h.context, filters, first.next_cursor) == MemoryPageBoundary(
                rows.created_at, rows.eligible[1]
            )
            last = await reader.memories(
                h.context, filters.model_copy(update={"cursor": first.next_cursor})
            )
        assert len(last.items) == 1 and last.next_cursor is None
        actual = tuple(
            tokens.open_memory(h.context, item.memory_handle).memory_id
            for item in first.items + last.items
        )
        assert actual == rows.eligible
        assert tuple(minted) == rows.eligible  # Not NONE, nonmatching, or eligible lookahead.
        assert all(item.state == "expired" for item in first.items + last.items)
        assert observed.body_selects == observed.writes == [] and observed.rollbacks == 4
        candidate_batches = [
            sql for sql in observed.statements if sql.startswith("select m.memory_id,m.created_at")
        ]
        assert len(candidate_batches) >= 8


@pytest.mark.asyncio
async def test_fixture_proves_authenticated_current_version_pending_count_and_overflow(
    migrated_database,
):
    from tuntun_core.adapters.sqlcipher.owner_memory_snapshots import (
        load_memory_pending_facts_in_uow,
    )

    async with _pending_runtime(migrated_database, 64) as (h, memory_id, exact_ids):
        with _observe_reads(h) as observed:
            async with h.factory() as uow:
                metadata = await h.actions.memory_queries.load_metadata_in_uow(uow, memory_id)
                facts = await load_memory_pending_facts_in_uow(
                    uow, metadata, now=h.clock.now(), action_proposals=h.actions.action_proposals
                )
                await uow.rollback()
        assert len(exact_ids) == facts.pending_lifecycle_actions == 64
        assert facts.pending_erasure and facts.next_change_at == h.clock.now() + timedelta(
            minutes=5
        )
        assert observed.body_selects == observed.writes == []
        assert any("select * from action_proposals" in sql for sql in observed.statements)
        await _stage_direct_deletes(h, memory_id, proposal_ids=(uuid4(),))
        with _observe_reads(h) as observed:
            async with h.factory() as uow:
                with pytest.raises(ValueError, match="64"):
                    await load_memory_pending_facts_in_uow(
                        uow,
                        metadata,
                        now=h.clock.now(),
                        action_proposals=h.actions.action_proposals,
                    )
                await uow.rollback()
        assert observed.body_selects == observed.writes == []


@pytest.mark.asyncio
@pytest.mark.parametrize("count", (1, 64, 65))
async def test_pending_delete_exact_counts_state_filters_and_overflow(migrated_database, count):
    async with _pending_runtime(migrated_database, count) as (h, memory_id, _ids):
        reader = _reader(h)
        handle = _handle(h, memory_id)
        before = _read_state(h)
        with _observe_reads(h) as observed:
            if count == 65:
                with pytest.raises(PermissionError):
                    await reader.memory(h.context, handle)
                with pytest.raises(PermissionError):
                    await reader.memories(
                        h.context, MemoryFilter(profile_id=h.child_id, states=("active",))
                    )
                assert observed.body_selects == []
            else:
                listed = await reader.memories(
                    h.context, MemoryFilter(profile_id=h.child_id, states=("pending_delete",))
                )
                assert len(listed.items) == 1 and listed.next_cursor is None
                assert observed.body_selects == []
                detailed = await reader.memory(h.context, handle)
                for item in (listed.items[0], detailed):
                    assert item.state == "pending_delete"
                    assert item.storage_impact.pending_erasure
                    assert item.count_impact.pending_lifecycle_actions == count
                assert len(observed.body_selects) == 1
                active = await reader.memories(
                    h.context, MemoryFilter(profile_id=h.child_id, states=("active",))
                )
                assert active.items == () and active.next_cursor is None
        assert observed.writes == [] and _read_state(h) == before


@pytest.mark.asyncio
async def test_filter_matrix_uses_projected_state_sensitivity_consent_and_strict_expiry(
    migrated_database,
):
    async with _owner_memory_runtime(migrated_database) as h:
        now, created = h.clock.now(), h.clock.now() - timedelta(days=1)
        preference = _content_cases(h)["preference"]
        working = WorkingContent(
            kind="working", state_summary="ordinary adult", unresolved_intents=()
        )
        ids = []
        for sensitivity, expiry, content in (
            (Sensitivity.PUBLIC, now - timedelta(seconds=1), preference),
            (Sensitivity.HOUSEHOLD, now, preference),
            (Sensitivity.PERSONAL, now + timedelta(seconds=10), preference),
            (Sensitivity.SENSITIVE, None, preference),
            (Sensitivity.RESTRICTED, now + timedelta(seconds=20), working),
        ):
            ids.append(
                await _create_adult_content(
                    h, content, sensitivity=sensitivity, valid_until=expiry, created_at=created
                )
            )
        reader = _reader(h)
        all_ids = set(ids)
        cases = (
            ({}, all_ids),
            ({"kinds": (), "states": (), "sensitivity_bands": (), "consent_health": ()}, all_ids),
            ({"states": ("active", "expired")}, all_ids),
            ({"states": ("expired",)}, set(ids[:2])),
            ({"states": ("active",)}, set(ids[2:])),
            ({"states": ("pending_delete", "suspended")}, set()),
            ({"sensitivity_bands": ("low", "high")}, {ids[0], ids[1], ids[3], ids[4]}),
            ({"sensitivity_bands": ("personal",)}, {ids[2]}),
            (
                {
                    "kinds": ("working", "semantic"),
                    "sensitivity_bands": ("high",),
                    "states": ("active",),
                    "consent_health": ("unavailable",),
                },
                {ids[4]},
            ),
            ({"consent_health": ("current", "blocked")}, set()),
            ({"consent_health": ("current", "unavailable")}, all_ids),
            ({"created_after": created}, set()),
            ({"created_before": created}, set()),
            (
                {
                    "created_after": created - timedelta(microseconds=1),
                    "created_before": created + timedelta(microseconds=1),
                },
                all_ids,
            ),
            ({"expires_before": now}, {ids[0]}),
            ({"expires_before": now + timedelta(microseconds=1)}, set(ids[:2])),
            ({"expires_before": now + timedelta(days=1)}, {ids[0], ids[1], ids[2], ids[4]}),
            ({"review_before": now + timedelta(days=1)}, set()),
            ({"profile_id": uuid4()}, set()),
        )
        before = _read_state(h)
        for values, expected in cases:
            with _observe_reads(h) as observed:
                result = await reader.memories(h.context, MemoryFilter(**values))
            actual = {
                _tokens(h).open_memory(h.context, item.memory_handle).memory_id
                for item in result.items
            }
            assert actual == expected, values
            assert result.next_cursor is None
            assert observed.body_selects == observed.writes == [] and observed.rollbacks == 2
        assert _read_state(h) == before


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "changed_filter", ({"limit": 1}, {"states": ("expired",)}, {"kinds": ("working",)})
)
async def test_cursor_rejects_any_changed_exact_filter(owner_memory_reader_runtime, changed_filter):
    h, memory_id = owner_memory_reader_runtime
    tokens = _tokens(h)
    original = MemoryFilter(profile_id=h.child_id, limit=2)
    cursor = tokens.seal_cursor(h.context, original, MemoryPageBoundary(h.clock.now(), memory_id))
    request = original.model_copy(update={**changed_filter, "cursor": cursor})
    reader = _reader(h)
    with _observe_reads(h) as observed, pytest.raises(PermissionError):
        await reader.memories(h.context, request)
    assert observed.body_selects == observed.writes == []


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "dependency",
    (
        "household_id",
        "async_uow_factory",
        "clock",
        "keys",
        "authority",
        "memory_queries",
        "action_proposals",
    ),
)
async def test_constructor_rejects_incomplete_composition(migrated_database, dependency):
    async with _owner_memory_runtime(migrated_database) as h:
        with _observe_reads(h) as observed, pytest.raises((TypeError, ValueError)):
            _reader(h, **{dependency: None})
        assert observed.statements == []


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "case",
    (
        "context_type",
        "principal_type",
        "uuid_text",
        "owner_bool",
        "owner_zero",
        "owner_overflow",
        "profile_float",
        "session_negative",
        "household",
        "lan",
        "naive_auth",
        "offset_idle",
        "future_auth",
        "idle_equal",
        "absolute_equal",
        "lan_generation",
    ),
)
async def test_exact_context_boundary_rejects_constructed_invalid_principals(
    owner_memory_reader_runtime, case
):
    h, memory_id = owner_memory_reader_runtime
    reader, handle, now = _reader(h), _handle(h, memory_id), h.clock.now()
    updates = {
        "uuid_text": {"subject_id": str(h.context.principal.subject_id)},
        "owner_bool": {"owner_generation": True},
        "owner_zero": {"owner_generation": 0},
        "owner_overflow": {"owner_generation": 2**53},
        "profile_float": {"profile_version": 1.0},
        "session_negative": {"session_version": -1},
        "household": {"household_id": uuid4()},
        "lan": {"access_mode": "lan_https"},
        "naive_auth": {"authenticated_at": now.replace(tzinfo=None)},
        "offset_idle": {
            "idle_expires_at": h.context.principal.idle_expires_at.astimezone(
                timezone(timedelta(hours=8))
            )
        },
        "future_auth": {"authenticated_at": now + timedelta(seconds=1)},
        "idle_equal": {"idle_expires_at": now},
        "absolute_equal": {"absolute_expires_at": now},
    }
    context = _unsafe_context(h.context, **updates.get(case, {}))
    if case == "context_type":
        context = SimpleNamespace(principal=h.context.principal, lan_origin_generation=None)
    elif case == "principal_type":
        object.__setattr__(
            context, "principal", SimpleNamespace(**h.context.principal.model_dump())
        )
    elif case == "lan_generation":
        object.__setattr__(context, "lan_origin_generation", 1)
    with _observe_reads(h) as observed:
        with pytest.raises(PermissionError):
            await reader.memory(context, handle)
        with pytest.raises(PermissionError):
            await reader.memories(context, MemoryFilter())
    assert observed.body_selects == observed.writes == []


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "case",
    (
        "type",
        "profile_text",
        "kinds_list",
        "duplicate",
        "kind_unknown",
        "state_unknown",
        "consent_unknown",
        "limit_bool",
        "limit_zero",
        "limit_101",
        "naive",
        "inverted",
        "cursor_type",
    ),
)
async def test_filter_boundary_revalidates_constructed_values(owner_memory_reader_runtime, case):
    h, _memory_id = owner_memory_reader_runtime
    reader, now = _reader(h), h.clock.now()
    updates = {
        "profile_text": {"profile_id": str(h.child_id)},
        "kinds_list": {"kinds": ["preference"]},
        "duplicate": {"states": ("active", "active")},
        "kind_unknown": {"kinds": ("secret",)},
        "state_unknown": {"states": ("deleted",)},
        "consent_unknown": {"consent_health": ("healthy",)},
        "limit_bool": {"limit": True},
        "limit_zero": {"limit": 0},
        "limit_101": {"limit": 101},
        "naive": {"created_after": now.replace(tzinfo=None)},
        "inverted": {"created_after": now, "created_before": now - timedelta(seconds=1)},
        "cursor_type": {"cursor": b"not text"},
    }
    filters = object() if case == "type" else MemoryFilter.model_construct(**updates[case])
    with _observe_reads(h) as observed, pytest.raises(PermissionError):
        await reader.memories(h.context, filters)
    assert observed.body_selects == observed.writes == []


@pytest.mark.asyncio
async def test_filter_timezone_equivalent_instants_share_cursor_scope(owner_memory_reader_runtime):
    h, memory_id = owner_memory_reader_runtime
    h.proposal_id = await _stage_preference(h)
    await _approve_prepared(h)
    reader, now = _reader(h), h.clock.now()
    filters = MemoryFilter(
        profile_id=h.child_id,
        limit=1,
        created_after=now - timedelta(seconds=1),
        created_before=now + timedelta(seconds=1),
    )
    first = await reader.memories(h.context, filters)
    assert first.next_cursor is not None
    changed = filters.model_copy(
        update={
            "created_after": filters.created_after.astimezone(timezone(timedelta(hours=8))),
            "created_before": filters.created_before.astimezone(timezone(timedelta(hours=-5))),
            "cursor": first.next_cursor,
        }
    )
    with _observe_reads(h) as observed:
        last = await reader.memories(h.context, changed)
    assert len(last.items) == 1 and last.next_cursor is None
    assert observed.body_selects == observed.writes == []
    assert memory_id in {
        _tokens(h).open_memory(h.context, item.memory_handle).memory_id
        for item in first.items + last.items
    }


@pytest.mark.asyncio
async def test_fixture_proves_retained_child_body_with_current_new_session(migrated_database):
    async with _retained_child_runtime(migrated_database) as (h, memory_id, content, expiry):
        with _observe_reads(h) as observed:
            async with h.factory() as uow:
                assert (
                    await h.owner.auth.sessions.require_current_in_uow(
                        uow, h.context, h.clock.now()
                    )
                    == h.context
                )
                metadata = await h.actions.memory_queries.load_metadata_in_uow(uow, memory_id)
                context = MemoryReadContext(
                    household_id=h.context.principal.household_id,
                    actor_subject_id=h.context.principal.subject_id,
                )
                decision = await h.actions.memory_queries.authorize_metadata_in_uow(
                    uow, metadata, context, purpose="owner_browser", now=h.clock.now()
                )
                assert decision.visibility == "body" and decision.consent.state == "current"
                body = await h.actions.memory_queries.read_authorized_body_in_uow(
                    uow, decision, now=h.clock.now()
                )
                assert body.content == content and metadata.valid_until == expiry == h.clock.now()
                await uow.rollback()
        assert len(observed.body_selects) == 1 and observed.writes == []


@pytest.mark.asyncio
async def test_retained_child_expiry_is_exact_and_pending_delete_takes_precedence(
    migrated_database,
):
    async with _retained_child_runtime(migrated_database) as (h, memory_id, content, expiry):
        reader = _reader(h)
        handle = _handle(h, memory_id)
        result = await reader.memory(h.context, handle)
        assert result.state == "expired" and result.expires_at == expiry
        assert result.content.model_dump(mode="python") == _expected_content(
            h, MemoryHandleTarget(memory_id, h.child_id, 1), content
        )
        await _stage_direct_deletes(h, memory_id, proposal_ids=(uuid4(),))
        with _observe_reads(h) as observed:
            result = await reader.memory(h.context, handle)
        assert result.state == "pending_delete" and result.expires_at == expiry
        assert result.storage_impact.pending_erasure
        assert result.count_impact.pending_lifecycle_actions == 1
        assert len(observed.body_selects) == 1 and observed.writes == []


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "case", ("inactive", "revoked", "deleted", "future_created", "future_updated", "child_working")
)
async def test_hidden_child_cases_never_select_body(owner_memory_reader_runtime, case):
    h, memory_id = owner_memory_reader_runtime
    with h.database.engine.begin() as db:
        if case == "inactive":
            db.exec_driver_sql("UPDATE subjects SET active=0 WHERE id=?", (str(h.child_id),))
        elif case == "revoked":
            db.exec_driver_sql(
                "UPDATE subjects SET active=0,revoked_at=? WHERE id=?",
                (utc_storage(h.clock.now()), str(h.child_id)),
            )
        elif case == "deleted":
            db.exec_driver_sql(
                "UPDATE memory_records SET deleted_at=?,deleted_by_subject_id=?,"
                "deleted_proposal_id=? WHERE memory_id=?",
                (
                    utc_storage(h.clock.now()),
                    str(h.context.principal.subject_id),
                    str(uuid4()),
                    str(memory_id),
                ),
            )
        elif case in {"future_created", "future_updated"}:
            assignments = (
                "created_at=?,updated_at=?" if case == "future_created" else "updated_at=?"
            )
            future = utc_storage(h.clock.now() + timedelta(seconds=10))
            db.exec_driver_sql(
                f"UPDATE memory_records SET {assignments} WHERE memory_id=?",
                (future, future, str(memory_id))
                if case == "future_created"
                else (future, str(memory_id)),
            )
        else:
            db.exec_driver_sql(
                "DELETE FROM memory_record_child_authorities WHERE memory_id=?", (str(memory_id),)
            )
            db.exec_driver_sql(
                "UPDATE memory_records SET kind='working' WHERE memory_id=?", (str(memory_id),)
            )
    reader = _reader(h)
    with _observe_reads(h) as observed:
        listed = await reader.memories(h.context, MemoryFilter(profile_id=h.child_id))
        with pytest.raises(PermissionError):
            await reader.memory(h.context, _handle(h, memory_id))
    assert listed.items == () and listed.next_cursor is None
    assert observed.body_selects == observed.writes == []


@pytest.mark.asyncio
@pytest.mark.parametrize("case", ("signature", "signed_metadata", "receipt_hmac"))
async def test_corrupt_child_evidence_is_unavailable_not_opaque(owner_memory_reader_runtime, case):
    h, memory_id = owner_memory_reader_runtime
    with h.database.engine.begin() as db:
        if case == "signature":
            db.exec_driver_sql("DROP TRIGGER memory_record_child_authorities_no_update")
            db.exec_driver_sql(
                "UPDATE memory_record_child_authorities SET "
                "commitment_json=json_set(commitment_json,'$.key_id','substituted-key') "
                "WHERE memory_id=?",
                (str(memory_id),),
            )
        elif case == "signed_metadata":
            db.exec_driver_sql(
                "UPDATE memory_records SET audience='household_all' WHERE memory_id=?",
                (str(memory_id),),
            )
        else:
            db.exec_driver_sql(
                "UPDATE consent_receipts SET receipt_hmac=? WHERE id=?",
                (b"x" * 32, str(h.consent.id)),
            )
    reader = _reader(h)
    with _observe_reads(h) as observed:
        with pytest.raises(PermissionError):
            await reader.memory(h.context, _handle(h, memory_id))
        with pytest.raises(PermissionError):
            await reader.memories(h.context, MemoryFilter(profile_id=h.child_id))
    assert observed.body_selects == observed.writes == []


@pytest.mark.asyncio
async def test_expiry_before_creation_fails_without_repair_or_silent_omission(
    owner_memory_reader_runtime,
):
    h, _child_id = owner_memory_reader_runtime
    memory_id = await _create_adult_content(
        h, _content_cases(h)["preference"], valid_until=h.clock.now() - timedelta(seconds=1)
    )
    reader = _reader(h)
    with _observe_reads(h) as observed:
        with pytest.raises(PermissionError):
            await reader.memory(h.context, _handle(h, memory_id, h.context.principal.subject_id))
        with pytest.raises(PermissionError):
            await reader.memories(
                h.context, MemoryFilter(profile_id=h.context.principal.subject_id)
            )
    assert len(observed.body_selects) <= 1 and observed.writes == []


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "case", ("participant_uuid", "policy_float", "strength_bool", "content_kind")
)
async def test_invalid_stored_body_types_fail_detail_but_never_poison_metadata_list(
    owner_memory_reader_runtime, case
):
    h, _child_id = owner_memory_reader_runtime
    kind = {
        "participant_uuid": "episodic",
        "policy_float": "policy",
        "strength_bool": "preference",
        "content_kind": "preference",
    }[case]
    content = _content_cases(h)[kind]
    memory_id = await _create_adult_content(h, content)
    payload = content.model_dump(mode="json")
    if case == "participant_uuid":
        payload["participant_ids"] = ["not-a-uuid"]
    elif case == "policy_float":
        payload["value"] = 1.5
    elif case == "strength_bool":
        payload["strength_micros"] = True
    else:
        payload["kind"] = "unknown"
    with h.database.engine.begin() as db:
        db.exec_driver_sql(
            "UPDATE memory_records SET content_json=? WHERE memory_id=?",
            (json.dumps(payload), str(memory_id)),
        )
    reader = _reader(h)
    with _observe_reads(h) as observed:
        listed = await reader.memories(
            h.context, MemoryFilter(profile_id=h.context.principal.subject_id)
        )
    assert len(listed.items) == 1 and listed.items[0].projection_kind == "opaque_admin"
    assert observed.body_selects == observed.writes == []
    with _observe_reads(h) as observed, pytest.raises(PermissionError):
        await reader.memory(h.context, _handle(h, memory_id, h.context.principal.subject_id))
    assert len(observed.body_selects) == 1 and observed.writes == []


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "field,value",
    (
        ("memory_id", "not-a-uuid"),
        ("created_at", "2026-09-05 12:00:00"),
        ("updated_at", "2026-09-05T12:00:00+00:00"),
    ),
)
async def test_scalar_metadata_storage_is_strictly_reconstructed(
    owner_memory_reader_runtime, field, value
):
    h, _child_id = owner_memory_reader_runtime
    memory_id = await _create_adult_content(h, _content_cases(h)["preference"])
    with h.database.engine.begin() as db:
        # Exercise reader reconstruction of damaged storage beyond schema checks.
        db.exec_driver_sql("PRAGMA ignore_check_constraints=ON")
        try:
            db.exec_driver_sql(
                f"UPDATE memory_records SET {field}=? WHERE memory_id=?", (value, str(memory_id))
            )
        finally:
            db.exec_driver_sql("PRAGMA ignore_check_constraints=OFF")
    reader = _reader(h)
    with _observe_reads(h) as observed, pytest.raises(PermissionError):
        await reader.memories(h.context, MemoryFilter(profile_id=h.context.principal.subject_id))
    assert observed.body_selects == observed.writes == []


@pytest.mark.asyncio
async def test_cross_household_profile_and_handle_never_reveal_body(owner_memory_reader_runtime):
    h, _child_id = owner_memory_reader_runtime
    household_id, subject_id = uuid4(), uuid4()
    with h.database.engine.begin() as db:
        db.exec_driver_sql(
            "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
            "VALUES(?,?,?,?)",
            (
                str(household_id),
                b"synthetic other household",
                "Asia/Singapore",
                utc_storage(h.clock.now()),
            ),
        )
        _insert_lifecycle_subject(db, household_id=household_id, subject_id=subject_id)
    record = await SqlMemoryRepository(h.factory, h.clock).create(
        ApprovedMemory(
            memory_id=uuid4(),
            household_id=household_id,
            subject_id=subject_id,
            content=_content_cases(h)["preference"],
            audience=MemoryAudience.SUBJECT_PRIVATE,
            sensitivity=Sensitivity.PERSONAL,
            approved_proposal_id=uuid4(),
            source_receipt_ids=(uuid4(),),
            valid_until=None,
        )
    )
    reader = _reader(h)
    with _observe_reads(h) as observed:
        result = await reader.memories(h.context, MemoryFilter(profile_id=subject_id))
        with pytest.raises(PermissionError):
            await reader.memory(h.context, _handle(h, record.memory_id, subject_id))
    assert result.items == () and result.next_cursor is None
    assert observed.body_selects == observed.writes == []


@pytest.mark.asyncio
@pytest.mark.parametrize("case", ("subject", "version", "plaintext", "tampered", "type"))
async def test_detail_requires_authenticated_exact_handle_target(owner_memory_reader_runtime, case):
    h, memory_id = owner_memory_reader_runtime
    target = MemoryHandleTarget(
        memory_id, uuid4() if case == "subject" else h.child_id, 2 if case == "version" else 1
    )
    handle = _tokens(h).seal_memory(h.context, target)
    if case == "plaintext":
        handle = str(memory_id)
    elif case == "tampered":
        handle = handle[:-1] + ("A" if handle[-1] != "A" else "B")
    elif case == "type":
        handle = handle.encode()
    reader = _reader(h)
    with _observe_reads(h) as observed, pytest.raises(PermissionError):
        await reader.memory(h.context, handle)
    assert observed.body_selects == observed.writes == []
