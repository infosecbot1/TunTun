from __future__ import annotations

from contextlib import contextmanager
from dataclasses import replace
from datetime import timedelta
from uuid import uuid4

import pytest
from sqlalchemy import event
from tuntun_contracts.base import Sensitivity
from tuntun_contracts.memory import MemoryAudience, MemoryKind, MemoryQuery, MemoryReadContext
from tuntun_core.services.storage_time import utc_storage

from tests.integration.memory.test_child_memory_decisions import (
    _contents,
    _make_current_owner,
    _prepare,
)
from tests.integration.memory.test_child_memory_proposal_authority import (
    _actual_mapped_draft,
    _actual_provider_output,
    _alter_draft,
    _Harness,
    _replace_consent_through_real_service,
    child_runtime,
)

__all__ = ["child_runtime"]


@contextmanager
def _statements(harness):
    statements = []

    def observe(_connection, _cursor, statement, _parameters, _context, _executemany):
        normalized = " ".join(statement.lower().split())
        if normalized.startswith("select"):
            statements.append(normalized)

    event.listen(harness.engine, "before_cursor_execute", observe)
    try:
        yield statements
    finally:
        event.remove(harness.engine, "before_cursor_execute", observe)


async def _approve(harness, *, kind="preference", audience=MemoryAudience.GUARDIAN_CHILD):
    output, output_context = await _actual_provider_output(harness)
    draft, context = await _actual_mapped_draft(harness, output, output_context)
    draft = _alter_draft(draft, content=_contents(harness)[kind], audience=audience)
    staged, grant, memory_id, _ = await _prepare(harness, proposal=draft, context=context)
    await harness.runtime.action_mutations.execute(staged.proposal_id, grant)
    return memory_id


async def _authorization(harness, memory_id, actor_id=None):
    queries = harness.runtime.memory_queries
    async with harness.factory() as uow:
        metadata = await queries.load_metadata_in_uow(uow, memory_id)
        assert metadata is not None
        auth = await queries.authorize_metadata_in_uow(
            uow,
            metadata,
            MemoryReadContext(
                household_id=harness.household_id,
                actor_subject_id=actor_id or harness.guardian_id,
            ),
            purpose="recall",
            now=harness.clock.now(),
        )
        await uow.rollback()
    return auth


def _add_actor(harness, profile_class):
    actor_id = uuid4()
    with harness.engine.begin() as db:
        db.exec_driver_sql(
            "INSERT INTO subjects (id,household_id,guardian_id,guardian_generation,profile_class,"
            "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
            "active,authority_generation,version,next_reenrollment_reminder_at,created_at,"
            "updated_at,revoked_at) SELECT ?,household_id,guardian_id,guardian_generation,?,"
            "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
            "active,authority_generation,version,next_reenrollment_reminder_at,created_at,"
            "updated_at,revoked_at FROM subjects WHERE id=?",
            (
                str(actor_id),
                profile_class,
                str(harness.child_id if profile_class in {"k2", "n1"} else harness.guardian_id),
            ),
        )
    return actor_id


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "kind", ("episodic", "semantic", "preference", "procedural", "relational", "policy")
)
@pytest.mark.parametrize("audience", (MemoryAudience.GUARDIAN_CHILD, MemoryAudience.HOUSEHOLD_ALL))
async def test_real_writer_all_durable_kinds_verify_metadata_before_exact_body(
    child_runtime, kind, audience
):
    _make_current_owner(child_runtime)
    memory_id = await _approve(child_runtime, kind=kind, audience=audience)
    with _statements(child_runtime) as statements:
        auth = await _authorization(child_runtime, memory_id)
        assert auth.may_read_body
        async with child_runtime.factory() as uow:
            record = await child_runtime.runtime.memory_queries.read_authorized_body_in_uow(
                uow,
                auth,
                now=child_runtime.clock.now(),
            )
            await uow.rollback()
    assert record is not None and record.memory_id == memory_id
    assert record.content == _contents(child_runtime)[kind]
    body = [i for i, value in enumerate(statements) if "content_json" in value]
    assert body == [len(statements) - 1]
    assert any("memory_record_child_authorities" in value for value in statements[: body[0]])
    assert any("consent_receipts" in value for value in statements[: body[0]])


@pytest.mark.asyncio
@pytest.mark.parametrize("audience", (MemoryAudience.GUARDIAN_CHILD, MemoryAudience.HOUSEHOLD_ALL))
@pytest.mark.parametrize("actor", ("guardian", "child", "adult", "owner", "guest", "other_child"))
async def test_per_record_child_audience_matrix(child_runtime, audience, actor):
    memory_id = await _approve(child_runtime, audience=audience)
    actor_id = (
        child_runtime.guardian_id
        if actor == "guardian"
        else child_runtime.child_id
        if actor == "child"
        else uuid4()
        if actor == "guest"
        else _add_actor(child_runtime, "k2" if actor == "other_child" else actor)
    )
    allowed = actor in {"guardian", "child"} or (
        audience is MemoryAudience.HOUSEHOLD_ALL and actor in {"adult", "owner"}
    )
    with _statements(child_runtime) as statements:
        auth = await _authorization(child_runtime, memory_id, actor_id)
        # A fabricated True cannot turn an authorization snapshot into a capability.
        async with child_runtime.factory() as uow:
            record = await child_runtime.runtime.memory_queries.read_authorized_body_in_uow(
                uow,
                replace(auth, visibility="body") if auth.consent.state == "current" else auth,
                now=child_runtime.clock.now(),
            )
            await uow.rollback()
    assert auth.may_read_body is allowed
    assert (record is not None) is allowed
    assert sum("content_json" in value for value in statements) == int(allowed)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "change",
    (
        "new_receipt",
        "revoke",
        "regrant",
        "guardian",
        "child_generation",
        "guardian_inactive",
        "version",
        "deletion",
        "expiry",
        "class_adult",
        "class_transition",
        "evidence_hmac",
        "receipt_hmac",
        "final_claim",
    ),
)
async def test_committed_change_between_metadata_and_body_is_rechecked(child_runtime, change):
    memory_id = await _approve(child_runtime)
    authorization = await _authorization(child_runtime, memory_id)
    assert authorization.may_read_body
    if change == "new_receipt":
        child_runtime.clock.current += timedelta(seconds=1)
        await _replace_consent_through_real_service(child_runtime, child_runtime.guardian_id, 1)
    elif change in {"revoke", "regrant"}:
        from tests.integration.memory.test_child_memory_consent_revocation import (
            _grant_child_memory_consent,
            _revoke_child_memory_consent,
        )

        child_runtime.clock.current += timedelta(seconds=1)
        revoked = await _revoke_child_memory_consent(child_runtime)
        if change == "regrant":
            child_runtime.clock.current += timedelta(seconds=1)
            await _grant_child_memory_consent(child_runtime, revoked.id)
    else:
        new_guardian = _add_actor(child_runtime, "adult") if change == "guardian" else None
        with child_runtime.engine.begin() as db:
            if change == "guardian":
                db.exec_driver_sql(
                    "UPDATE subjects SET guardian_id=?,guardian_generation=2 WHERE id=?",
                    (str(new_guardian), str(child_runtime.child_id)),
                )
            elif change == "child_generation":
                db.exec_driver_sql(
                    "UPDATE subjects SET authority_generation=2 WHERE id=?",
                    (str(child_runtime.child_id),),
                )
            elif change == "guardian_inactive":
                db.exec_driver_sql(
                    "UPDATE subjects SET active=0 WHERE id=?", (str(child_runtime.guardian_id),)
                )
            elif change == "version":
                db.exec_driver_sql(
                    "UPDATE memory_records SET version=2 WHERE memory_id=?", (str(memory_id),)
                )
            elif change == "deletion":
                db.exec_driver_sql(
                    "UPDATE memory_records SET "
                    "deleted_at=?,deleted_by_subject_id=?,deleted_proposal_id=? WHERE memory_id=?",
                    (
                        utc_storage(child_runtime.clock.now()),
                        str(child_runtime.guardian_id),
                        str(uuid4()),
                        str(memory_id),
                    ),
                )
            elif change == "expiry":
                db.exec_driver_sql(
                    "UPDATE memory_records SET valid_until=? WHERE memory_id=?",
                    (utc_storage(child_runtime.clock.now()), str(memory_id)),
                )
            elif change in {"class_adult", "class_transition"}:
                target = (
                    "adult"
                    if change == "class_adult"
                    else "n1"
                    if authorization.metadata.child_authority.child_profile_class == "k2"
                    else "k2"
                )
                if change == "class_adult":
                    db.exec_driver_sql(
                        "UPDATE subjects SET "
                        "profile_class=?,guardian_id=NULL,guardian_generation=0 WHERE id=?",
                        (target, str(child_runtime.child_id)),
                    )
                else:
                    db.exec_driver_sql(
                        "UPDATE subjects SET profile_class=? WHERE id=?",
                        (target, str(child_runtime.child_id)),
                    )
            elif change == "evidence_hmac":
                db.exec_driver_sql("DROP TRIGGER memory_record_child_authorities_no_update")
                db.exec_driver_sql(
                    "UPDATE memory_record_child_authorities SET "
                    "decision_policy_version='substitution' WHERE memory_id=?",
                    (str(memory_id),),
                )
            elif change == "receipt_hmac":
                db.exec_driver_sql(
                    "UPDATE consent_receipts SET receipt_hmac=? WHERE id=?",
                    (b"x" * 32, str(child_runtime.current_consent_id)),
                )
            elif change == "final_claim":
                db.exec_driver_sql(
                    "UPDATE memory_records SET "
                    "content_json=replace(content_json,'short','altered') WHERE memory_id=?",
                    (str(memory_id),),
                )
    with _statements(child_runtime) as statements:
        if change in {"receipt_hmac", "final_claim", "evidence_hmac"}:
            from tuntun_core.services.identity.consent import ConsentDenied

            with pytest.raises((PermissionError, ConsentDenied)):
                async with child_runtime.factory() as uow:
                    await child_runtime.runtime.memory_queries.read_authorized_body_in_uow(
                        uow, authorization, now=child_runtime.clock.now()
                    )
        else:
            async with child_runtime.factory() as uow:
                record = await child_runtime.runtime.memory_queries.read_authorized_body_in_uow(
                    uow, authorization, now=child_runtime.clock.now()
                )
                await uow.rollback()
            assert (record is not None) is (change == "class_transition")
    assert sum("content_json" in value for value in statements) == int(
        change in {"class_transition", "final_claim"}
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("change", ("owner_lost", "consent_changed", "legacy"))
async def test_child_policy_requires_current_owner_and_current_child_authority(
    child_runtime, change
):
    _make_current_owner(child_runtime)
    memory_id = await _approve(child_runtime, kind="policy")
    if change == "consent_changed":
        child_runtime.clock.current += timedelta(seconds=1)
        await _replace_consent_through_real_service(child_runtime, child_runtime.guardian_id, 1)
    else:
        with child_runtime.engine.begin() as db:
            if change == "owner_lost":
                db.exec_driver_sql(
                    "DELETE FROM current_owner_authority WHERE household_id=?",
                    (str(child_runtime.household_id),),
                )
            else:
                db.exec_driver_sql(
                    "DELETE FROM memory_record_child_authorities WHERE memory_id=?",
                    (str(memory_id),),
                )
    with _statements(child_runtime) as statements:
        auth = await _authorization(child_runtime, memory_id)
        assert not auth.may_read_body
    assert not any("content_json" in value for value in statements)


@pytest.mark.asyncio
async def test_recall_final_batch_excludes_earlier_body_changed_during_later_await(
    child_runtime, monkeypatch
):
    from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
    from tuntun_core.adapters.sqlcipher.local_memory import LocalMemoryQueryService

    first = await _approve(child_runtime)
    second = await _approve(child_runtime)
    seen = []
    original = LocalMemoryQueryService.read_authorized_body_in_uow
    original_rollback = AsyncUnitOfWork.rollback
    pending = set()

    async def after_body(self, uow, authorization, *, now):
        record = await original(self, uow, authorization, now=now)
        assert record is not None
        seen.append(record.memory_id)
        if len(seen) == 2:
            pending.add(id(uow))
        return record

    async def after_body_transaction(self):
        await original_rollback(self)
        if id(self) in pending:
            pending.remove(id(self))
            with child_runtime.engine.begin() as db:
                db.exec_driver_sql(
                    "UPDATE memory_records SET version=2 WHERE memory_id=?", (str(seen[0]),)
                )

    monkeypatch.setattr(LocalMemoryQueryService, "read_authorized_body_in_uow", after_body)
    monkeypatch.setattr(AsyncUnitOfWork, "rollback", after_body_transaction)
    records, body_selects = await _query_with_body_select_observer(child_runtime)
    assert set(seen) == {first, second}
    assert tuple(record.memory_id for record in records) == (seen[1],)
    assert len(body_selects) == 2


@pytest.mark.asyncio
@pytest.mark.parametrize("corruption", ("partial", "child_safe", "sources", "key"))
async def test_corrupt_record_evidence_raises_before_any_body(child_runtime, corruption):
    import json

    memory_id = await _approve(child_runtime, audience=MemoryAudience.HOUSEHOLD_ALL)
    with child_runtime.engine.begin() as db:
        db.exec_driver_sql("DROP TRIGGER memory_record_child_authorities_no_update")
        # Bypass only schema checks to exercise the strict reader against damaged storage.
        db.exec_driver_sql("PRAGMA ignore_check_constraints=ON")
        if corruption == "partial":
            db.exec_driver_sql(
                "UPDATE memory_record_child_authorities SET final_claim_commitment_json='{}' "
                "WHERE memory_id=?",
                (str(memory_id),),
            )
        elif corruption == "child_safe":
            db.exec_driver_sql(
                "UPDATE memory_record_child_authorities "
                "SET child_safe_audience_approval_grant_id=NULL "
                "WHERE memory_id=?",
                (str(memory_id),),
            )
        elif corruption == "sources":
            db.exec_driver_sql(
                "UPDATE memory_record_child_authorities SET source_receipt_ids_json=? "
                "WHERE memory_id=?",
                (json.dumps([str(uuid4())]), str(memory_id)),
            )
        else:
            commitment = json.loads(
                db.exec_driver_sql(
                    "SELECT commitment_json FROM memory_record_child_authorities WHERE memory_id=?",
                    (str(memory_id),),
                ).scalar_one()
            )
            commitment["key_id"] = "substituted-key"
            db.exec_driver_sql(
                "UPDATE memory_record_child_authorities SET commitment_json=? WHERE memory_id=?",
                (json.dumps(commitment), str(memory_id)),
            )
    with _statements(child_runtime) as statements, pytest.raises((PermissionError, ValueError)):
        await _query_with_body_select_observer(child_runtime)
    assert not any("content_json" in value for value in statements)


@pytest.mark.asyncio
async def test_original_consent_expiry_equality_denies_body(child_runtime):
    memory_id = await _approve(child_runtime)
    authorization = await _authorization(child_runtime, memory_id)
    assert authorization.may_read_body
    child_runtime.clock.current += timedelta(days=365)
    with _statements(child_runtime) as statements:
        async with child_runtime.factory() as uow:
            record = await child_runtime.runtime.memory_queries.read_authorized_body_in_uow(
                uow,
                authorization,
                now=child_runtime.clock.now(),
            )
            await uow.rollback()
    assert record is None
    assert not any("content_json" in value for value in statements)


@pytest.mark.asyncio
@pytest.mark.parametrize("missing", ("consent", "commitments"))
async def test_reader_requires_real_verifiers_for_signed_child_record(child_runtime, missing):
    from tuntun_core.adapters.sqlcipher.local_memory import LocalMemoryQueryService
    from tuntun_core.services.memory.child_authority import MemoryChildAuthorityCommitments

    memory_id = await _approve(child_runtime)
    queries = LocalMemoryQueryService(
        child_runtime.factory,
        child_runtime.clock,
        child_memory_consents=None if missing == "consent" else child_runtime.consents,
        child_authority_commitments=None
        if missing == "commitments"
        else MemoryChildAuthorityCommitments(child_runtime.runtime.action_parameter_commitments),
    )
    with (
        _statements(child_runtime) as statements,
        pytest.raises(PermissionError, match="verifier unavailable"),
    ):
        await queries.project_exact(
            household_id=child_runtime.household_id,
            subject_id=child_runtime.child_id,
            memory_id=memory_id,
            expected_version=1,
            context=MemoryReadContext(
                household_id=child_runtime.household_id,
                actor_subject_id=child_runtime.guardian_id,
            ),
        )
    assert not any("content_json" in value for value in statements)


@pytest.mark.asyncio
async def test_real_replacement_uses_current_version_authority_and_preserves_history(child_runtime):
    memory_id = await _approve(child_runtime)
    prior = await _authorization(child_runtime, memory_id)
    output, output_context = await _actual_provider_output(child_runtime)
    draft, context = await _actual_mapped_draft(child_runtime, output, output_context)
    draft = _alter_draft(draft, operation="replace", target_memory_id=memory_id, expected_version=1)
    staged, grant, result_id, _ = await _prepare(child_runtime, proposal=draft, context=context)
    await child_runtime.runtime.action_mutations.execute(staged.proposal_id, grant)
    assert result_id == memory_id
    with _statements(child_runtime) as statements:
        async with child_runtime.factory() as uow:
            assert (
                await child_runtime.runtime.memory_queries.read_authorized_body_in_uow(
                    uow,
                    prior,
                    now=child_runtime.clock.now(),
                )
                is None
            )
            await uow.rollback()
    assert not any("content_json" in value for value in statements)
    current, _ = await _query_with_body_select_observer(child_runtime)
    assert len(current) == 1 and current[0].version == 2
    with child_runtime.engine.connect() as db:
        assert db.exec_driver_sql(
            "SELECT memory_version FROM memory_record_child_authorities "
            "WHERE memory_id=? ORDER BY memory_version",
            (str(memory_id),),
        ).fetchall() == [(1,), (2,)]


async def _query_with_body_select_observer(
    harness: _Harness,
) -> tuple[tuple[object, ...], tuple[str, ...]]:
    body_selects: list[str] = []

    def observe(
        _connection: object,
        _cursor: object,
        statement: str,
        _parameters: object,
        _context: object,
        _executemany: bool,
    ) -> None:
        normalized = " ".join(statement.lower().split())
        if normalized.startswith("select") and "content_json" in normalized:
            body_selects.append(normalized)

    event.listen(harness.engine, "before_cursor_execute", observe)
    try:
        records = await harness.runtime.memory_queries.query(
            MemoryQuery(
                household_id=harness.household_id,
                subject_id=harness.child_id,
                kinds=(MemoryKind.PREFERENCE,),
                maximum_sensitivity=Sensitivity.RESTRICTED,
                limit=6,
            ),
            MemoryReadContext(
                household_id=harness.household_id,
                actor_subject_id=harness.guardian_id,
            ),
        )
    finally:
        event.remove(harness.engine, "before_cursor_execute", observe)
    return records, tuple(body_selects)


@pytest.mark.asyncio
async def test_recall_denies_before_body_after_new_child_consent_replaces_record_receipt(
    child_runtime: _Harness,
) -> None:
    staged, grant_id, _result_id, _proposal = await _prepare(child_runtime)
    await child_runtime.runtime.action_mutations.execute(staged.proposal_id, grant_id)

    child_runtime.clock.current += timedelta(seconds=1)
    replacement = await _replace_consent_through_real_service(
        child_runtime,
        child_runtime.guardian_id,
        1,
    )
    assert replacement.id != child_runtime.current_consent_id

    records, body_selects = await _query_with_body_select_observer(child_runtime)

    assert (records, body_selects) == ((), ())


@pytest.mark.asyncio
async def test_recall_denies_before_body_when_child_record_authority_is_missing(
    child_runtime: _Harness,
) -> None:
    staged, grant_id, result_id, _proposal = await _prepare(child_runtime)
    await child_runtime.runtime.action_mutations.execute(staged.proposal_id, grant_id)
    assert result_id is not None
    with child_runtime.engine.begin() as connection:
        deleted = connection.exec_driver_sql(
            "DELETE FROM memory_record_child_authorities WHERE memory_id=?",
            (str(result_id),),
        )
        assert deleted.rowcount == 1

    records, body_selects = await _query_with_body_select_observer(child_runtime)

    assert (records, body_selects) == ((), ())
