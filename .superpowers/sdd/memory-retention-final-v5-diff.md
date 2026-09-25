# memory-retention incremental review final-v5

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/memory-retention-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py
index 1bbc14b..99df391 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/memory-retention-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py
@@ -34,20 +34,21 @@ from tuntun_core.adapters.sqlcipher.memory_repository import (
     _memory_row_to_record,
     _optional_uuid_field,
     _receipt_ids_from_json,
     _receipt_ids_json,
     _replace_memory_record,
     _require_elevated_memory_auth,
     _sensitivity_values_up_to,
 )
 from tuntun_core.domain.profile import ConsentPurpose, ConsentReceipt, ProfileClass
 from tuntun_core.services.actions.parameter_binding import ActionParameterBindingVerifier
+from tuntun_core.services.data_lifecycle.retention import default_memory_lifecycle
 from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
 from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWork
 from tuntun_core.services.transactions.protocols import AsyncUnitOfWorkProtocol, UnitOfWorkProtocol
 
 _ProposalStatus = Literal["pending", "approved", "rejected", "expired"]
 _ProposalOperation = Literal["create", "replace", "delete"]
 _PROPOSAL_COLUMNS = (
     "proposal_id,proposal_version,status,operation,household_id,subject_id,"
     "session_id,turn_id,actor_subject_id,idempotency_key,target_memory_id,"
     "expected_memory_version,kind,audience,sensitivity,content_json,"
@@ -1029,45 +1030,51 @@ def _apply_approved_memory_decision(
         return
     content = command.edited_content or draft.content
     if content is None or draft.audience is None:
         raise PermissionError("memory decision authorization denied")
     if draft.operation == "replace":
         if draft.target_memory_id is None:
             raise PermissionError("memory decision authorization denied")
         memory_id = draft.target_memory_id
     else:
         memory_id = uuid4()
+    valid_until = None
+    if draft.operation == "create" and content.kind == "episodic":
+        valid_until = default_memory_lifecycle(
+            "episodic", created_at=parse_utc_storage(now_text)
+        ).expires_at
     memory = ApprovedMemory(
         memory_id=memory_id,
         household_id=draft.household_id,
         subject_id=draft.subject_id,
         content=content,
         audience=draft.audience,
         sensitivity=draft.sensitivity,
         approved_proposal_id=draft.proposal_id,
         source_receipt_ids=draft.source_receipt_ids,
-        valid_until=None,
+        valid_until=valid_until,
     )
     if draft.operation == "create":
         _insert_memory_record(tx, memory, now_text=now_text)
         return
     if (
         draft.operation == "replace"
         and draft.target_memory_id is not None
         and draft.expected_version is not None
     ):
         _replace_memory_record(
             tx,
             draft.target_memory_id,
             draft.expected_version,
             memory,
             now_text=now_text,
+            preserve_valid_until=True,
         )
         return
     raise PermissionError("memory decision authorization denied")
 
 
 def _delete_memory_from_approved_proposal(
     tx: UnitOfWorkProtocol,
     draft: MemoryProposalDraft,
     now_text: str,
 ) -> None:

## apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/memory-retention-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py
index 9a086f4..ee72379 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/memory-retention-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py
@@ -239,67 +239,69 @@ def _insert_memory_record(
     )
 
 
 def _replace_memory_record(
     tx: UnitOfWorkProtocol,
     memory_id: UUID,
     expected_version: int,
     memory: ApprovedMemory,
     *,
     now_text: str,
+    preserve_valid_until: bool = False,
 ) -> MemoryRecord:
     row = _row_to_dict(
         tx.exec_driver_sql(
-            "SELECT memory_id,household_id,subject_id,version FROM memory_records "
+            "SELECT memory_id,household_id,subject_id,version,valid_until FROM memory_records "
             "WHERE memory_id=? AND deleted_at IS NULL",
             (str(memory_id),),
         ).fetchone()
     )
     if row is None:
         raise PermissionError("memory record authorization denied")
     if (
         _uuid_field(row["household_id"], "memory household id corrupt") != memory.household_id
         or _uuid_field(row["subject_id"], "memory subject id corrupt") != memory.subject_id
         or int(str(row["version"])) != expected_version
     ):
         raise PermissionError("memory record authorization denied")
+    valid_until = _optional_time(row["valid_until"]) if preserve_valid_until else memory.valid_until
     kind = _memory_kind(memory.content)
     next_version = expected_version + 1
     updated = tx.exec_driver_sql(
         "UPDATE memory_records SET version=?,kind=?,audience=?,sensitivity=?,content_json=?,"
         "approved_proposal_id=?,source_receipt_ids_json=?,valid_until=?,updated_at=? "
         "WHERE memory_id=? AND version=? AND deleted_at IS NULL",
         (
             next_version,
             kind.value,
             memory.audience.value,
             memory.sensitivity.value,
             _memory_content_json(memory.content),
             str(memory.approved_proposal_id),
             _receipt_ids_json(memory.source_receipt_ids),
-            _stored_optional_time(memory.valid_until),
+            _stored_optional_time(valid_until),
             now_text,
             str(memory_id),
             expected_version,
         ),
     )
     if updated.rowcount != 1:
         raise PermissionError("memory record authorization denied")
     return MemoryRecord(
         memory_id=memory_id,
         household_id=memory.household_id,
         subject_id=memory.subject_id,
         version=next_version,
         content=memory.content,
         audience=memory.audience,
         sensitivity=memory.sensitivity,
-        valid_until=memory.valid_until,
+        valid_until=valid_until,
     )
 
 
 def _soft_delete_memory_record(
     tx: UnitOfWorkProtocol,
     memory_id: UUID,
     expected_version: int,
     *,
     auth: AuthContext,
     approved_proposal_id: UUID,

## tests/integration/memory/test_sql_memory.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/memory-retention-review-before/tests/integration/memory/test_sql_memory.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/memory/test_sql_memory.py
index c51995e..f2dc085 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/memory-retention-review-before/tests/integration/memory/test_sql_memory.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/memory/test_sql_memory.py
@@ -18,20 +18,21 @@ from sqlcipher3 import dbapi2 as sqlcipher3  # type: ignore[import-untyped]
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
+    MemoryProposal,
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
@@ -640,20 +641,48 @@ def _draft(
 def _context(actor_subject_id: UUID | None = SUBJECT_ID) -> ProposalContext:
     return ProposalContext(
         household_id=HOUSEHOLD_ID,
         subject_id=SUBJECT_ID,
         session_id=SESSION_ID,
         turn_id=TURN_ID,
         actor_subject_id=actor_subject_id,
     )
 
 
+async def _approve_expiry_test_draft(
+    service: LocalMemoryProposalService,
+    draft: MemoryProposalDraft,
+    edited_content: MemoryContent | None = None,
+) -> MemoryProposal:
+    await service.stage(draft, _context())
+    command = DecideMemoryProposal(
+        proposal_id=draft.proposal_id,
+        decision="approve",
+        edited_content=edited_content,
+        expected_version=1,
+    )
+    if edited_content is None:
+        return await service.decide(
+            command,
+            _auth("memory.approve", proposal_id=draft.proposal_id),
+        )
+    commitment = _decision_commitment(command)
+    return await service.decide(
+        command.model_copy(update={"decision_parameter_commitment": commitment}),
+        _auth(
+            "memory.edit_approve",
+            proposal_id=draft.proposal_id,
+            parameter_commitment=commitment,
+        ),
+    )
+
+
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
@@ -832,20 +861,385 @@ async def test_memory_local_rows_return_none_for_missing_persistence(
         assert await uow.run_sync(lambda tx: memory_local._proposal_row(tx, uuid4())) is None
         assert (
             await uow.run_sync(
                 lambda tx: memory_local._subject_profile_row(tx, HOUSEHOLD_ID, uuid4())
             )
             is None
         )
         await uow.rollback()
 
 
+@pytest.mark.asyncio
+@pytest.mark.parametrize("edited", [False, True], ids=["approve", "edit-approve"])
+@pytest.mark.parametrize(
+    "deadline",
+    [NOW + timedelta(days=90), NOW - timedelta(seconds=1), None],
+    ids=["future-deadline", "past-deadline", "null-deadline"],
+)
+@pytest.mark.parametrize(
+    "replacement_kind",
+    [MemoryKind.PREFERENCE, MemoryKind.EPISODIC],
+    ids=["unchanged-kind", "changed-kind"],
+)
+async def test_memory_proposal_replacement_preserves_expiry_deadline(
+    memory_database: _MemoryDatabase,
+    edited: bool,
+    deadline: datetime | None,
+    replacement_kind: MemoryKind,
+) -> None:
+    clock = _Clock()
+    factory = _uow_factory(memory_database)
+    repository = SqlMemoryRepository(factory, clock)
+    service = LocalMemoryProposalService(
+        factory,
+        repository,
+        clock,
+        decision_parameter_verifier=_decision_verifier(),
+    )
+    queries = memory_local.LocalMemoryQueryService(factory, clock)
+    try:
+        original = await repository.create(_approved_memory(valid_until=deadline))
+        content = _content(replacement_kind, 2)
+        draft = _draft(proposal_id=uuid4(), operation="replace").model_copy(
+            update={
+                "target_memory_id": original.memory_id,
+                "expected_version": original.version,
+                "content": content,
+            }
+        )
+
+        result = await _approve_expiry_test_draft(
+            service,
+            draft,
+            content if edited else None,
+        )
+        record = await repository.get_exact_scoped(
+            household_id=HOUSEHOLD_ID,
+            subject_id=SUBJECT_ID,
+            memory_id=original.memory_id,
+            expected_version=2,
+        )
+        with memory_database.engine.connect() as connection:
+            row = connection.exec_driver_sql(
+                "SELECT version,content_json,valid_until,created_at FROM memory_records "
+                "WHERE memory_id=?",
+                (str(original.memory_id),),
+            ).one()
+
+        assert result.status == "approved"
+        assert record.content == content
+        assert record.valid_until == deadline
+        assert row == (
+            2,
+            content.model_dump_json(),
+            None if deadline is None else utc_storage(deadline),
+            utc_storage(NOW),
+        )
+        if deadline is not None:
+            clock.current = max(NOW, deadline)
+            assert await repository.query(_query()) == ()
+            assert (
+                await queries.query(
+                    _query(),
+                    MemoryReadContext(
+                        household_id=HOUSEHOLD_ID,
+                        actor_subject_id=SUBJECT_ID,
+                    ),
+                )
+                == ()
+            )
+    finally:
+        await factory.aclose()
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    ("draft_kind", "edited_kind", "expected_kind"),
+    [
+        (MemoryKind.EPISODIC, None, MemoryKind.EPISODIC),
+        (MemoryKind.PREFERENCE, MemoryKind.EPISODIC, MemoryKind.EPISODIC),
+        (MemoryKind.EPISODIC, MemoryKind.PREFERENCE, MemoryKind.PREFERENCE),
+        (MemoryKind.PREFERENCE, None, MemoryKind.PREFERENCE),
+    ],
+    ids=[
+        "episodic-unchanged",
+        "preference-edited-to-episodic",
+        "episodic-edited-to-preference",
+        "preference-unchanged",
+    ],
+)
+async def test_memory_proposal_create_expiry_uses_approved_kind_and_decision_time(
+    memory_database: _MemoryDatabase,
+    draft_kind: MemoryKind,
+    edited_kind: MemoryKind | None,
+    expected_kind: MemoryKind,
+) -> None:
+    clock = _Clock()
+    factory = _uow_factory(memory_database)
+    repository = SqlMemoryRepository(factory, clock)
+    service = LocalMemoryProposalService(
+        factory,
+        repository,
+        clock,
+        decision_parameter_verifier=_decision_verifier(),
+    )
+    queries = memory_local.LocalMemoryQueryService(factory, clock)
+    try:
+        draft = _draft(proposal_id=uuid4()).model_copy(update={"content": _content(draft_kind, 1)})
+        await service.stage(draft, _context())
+        clock.current = NOW + timedelta(minutes=1)
+        edited_content = None if edited_kind is None else _content(edited_kind, 2)
+        command = DecideMemoryProposal(
+            proposal_id=draft.proposal_id,
+            decision="approve",
+            edited_content=edited_content,
+            expected_version=1,
+        )
+        if edited_content is None:
+            result = await service.decide(
+                command,
+                _auth("memory.approve", proposal_id=draft.proposal_id),
+            )
+        else:
+            commitment = _decision_commitment(command)
+            result = await service.decide(
+                command.model_copy(update={"decision_parameter_commitment": commitment}),
+                _auth(
+                    "memory.edit_approve",
+                    proposal_id=draft.proposal_id,
+                    parameter_commitment=commitment,
+                ),
+            )
+        expected_deadline = (
+            clock.current + timedelta(days=180) if expected_kind is MemoryKind.EPISODIC else None
+        )
+        with memory_database.engine.connect() as connection:
+            row = connection.exec_driver_sql(
+                "SELECT memory_id,version,kind,created_at,valid_until FROM memory_records "
+                "WHERE approved_proposal_id=?",
+                (str(draft.proposal_id),),
+            ).one()
+        record = await repository.get_exact_scoped(
+            household_id=HOUSEHOLD_ID,
+            subject_id=SUBJECT_ID,
+            memory_id=UUID(row.memory_id),
+            expected_version=1,
+        )
+
+        assert result.status == "approved"
+        assert MemoryKind(record.content.kind) is expected_kind
+        assert record.valid_until == expected_deadline
+        assert row == (
+            row.memory_id,
+            1,
+            expected_kind.value,
+            utc_storage(NOW + timedelta(minutes=1)),
+            None if expected_deadline is None else utc_storage(expected_deadline),
+        )
+        if expected_deadline is not None:
+            clock.current = expected_deadline
+            assert (
+                await queries.query(
+                    _query(),
+                    MemoryReadContext(
+                        household_id=HOUSEHOLD_ID,
+                        actor_subject_id=SUBJECT_ID,
+                    ),
+                )
+                == ()
+            )
+    finally:
+        await factory.aclose()
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "failure",
+    ["stale", "deleted", "cross-subject", "proposal-status-cas"],
+)
+async def test_memory_proposal_failed_replacement_preserves_expiry_deadline_and_pending_state(
+    memory_database: _MemoryDatabase,
+    failure: str,
+) -> None:
+    clock = _Clock()
+    factory = _uow_factory(memory_database)
+    repository = SqlMemoryRepository(factory, clock)
+    service = LocalMemoryProposalService(
+        factory,
+        repository,
+        clock,
+        decision_parameter_verifier=_decision_verifier(),
+    )
+    deadline = NOW + timedelta(days=90)
+    try:
+        original = await repository.create(
+            _approved_memory(
+                subject_id=OTHER_SUBJECT_ID if failure == "cross-subject" else SUBJECT_ID,
+                valid_until=deadline,
+            )
+        )
+        draft = _draft(proposal_id=uuid4(), operation="replace").model_copy(
+            update={
+                "target_memory_id": original.memory_id,
+                "expected_version": original.version,
+                "content": _content(MemoryKind.EPISODIC, 2),
+            }
+        )
+        await service.stage(draft, _context())
+        expected_version = original.version
+        expected_content = original.content
+        expected_deleted_at = None
+        if failure == "stale":
+            concurrent = await repository.replace(
+                original.memory_id,
+                original.version,
+                _approved_memory(
+                    MemoryKind.SEMANTIC,
+                    memory_id=original.memory_id,
+                    valid_until=deadline,
+                ),
+            )
+            expected_version = concurrent.version
+            expected_content = concurrent.content
+        elif failure == "deleted":
+            expected_deleted_at = utc_storage(NOW)
+            with memory_database.engine.begin() as connection:
+                connection.exec_driver_sql(
+                    "UPDATE memory_records SET deleted_at=?,deleted_by_subject_id=?,"
+                    "deleted_proposal_id=?,updated_at=? WHERE memory_id=?",
+                    (
+                        expected_deleted_at,
+                        str(SUBJECT_ID),
+                        str(uuid4()),
+                        utc_storage(NOW),
+                        str(original.memory_id),
+                    ),
+                )
+        elif failure == "proposal-status-cas":
+            with memory_database.engine.begin() as connection:
+                connection.exec_driver_sql(
+                    "CREATE TRIGGER fail_memory_proposal_status_cas "
+                    "AFTER UPDATE OF version ON memory_records "
+                    f"WHEN NEW.approved_proposal_id='{draft.proposal_id}' BEGIN "
+                    "UPDATE memory_proposals SET status='rejected',decided_at=NEW.updated_at,"
+                    f"decided_by_subject_id='{SUBJECT_ID}' "
+                    f"WHERE proposal_id='{draft.proposal_id}'; END"
+                )
+
+        command = DecideMemoryProposal(
+            proposal_id=draft.proposal_id,
+            decision="approve",
+            edited_content=None,
+            expected_version=1,
+        )
+        expected_error = (
+            "memory decision authorization denied"
+            if failure == "proposal-status-cas"
+            else "memory record authorization denied"
+        )
+        with pytest.raises(PermissionError, match=expected_error):
+            await service.decide(
+                command,
+                _auth("memory.approve", proposal_id=draft.proposal_id),
+            )
+
+        with memory_database.engine.connect() as connection:
+            row = connection.exec_driver_sql(
+                "SELECT version,content_json,valid_until,deleted_at FROM memory_records "
+                "WHERE memory_id=?",
+                (str(original.memory_id),),
+            ).one()
+            proposal_status = connection.exec_driver_sql(
+                "SELECT status FROM memory_proposals WHERE proposal_id=?",
+                (str(draft.proposal_id),),
+            ).scalar_one()
+
+        assert row == (
+            expected_version,
+            expected_content.model_dump_json(),
+            utc_storage(deadline),
+            expected_deleted_at,
+        )
+        assert proposal_status == "pending"
+    finally:
+        await factory.aclose()
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("decision", ["reject", "expire"])
+async def test_memory_rejected_or_expired_replacement_preserves_expiry_deadline(
+    memory_database: _MemoryDatabase,
+    decision: str,
+) -> None:
+    clock = _Clock()
+    factory = _uow_factory(memory_database)
+    repository = SqlMemoryRepository(factory, clock)
+    service = LocalMemoryProposalService(
+        factory,
+        repository,
+        clock,
+        decision_parameter_verifier=_decision_verifier(),
+    )
+    deadline = NOW + timedelta(days=90)
+    try:
+        original = await repository.create(_approved_memory(valid_until=deadline))
+        draft = _draft(
+            proposal_id=uuid4(),
+            operation="replace",
+            expires_at=NOW + timedelta(seconds=1),
+        ).model_copy(
+            update={
+                "target_memory_id": original.memory_id,
+                "expected_version": original.version,
+                "content": _content(MemoryKind.EPISODIC, 2),
+            }
+        )
+        await service.stage(draft, _context())
+        if decision == "expire":
+            clock.current = NOW + timedelta(seconds=2)
+        command = DecideMemoryProposal(
+            proposal_id=draft.proposal_id,
+            decision="reject" if decision == "reject" else "approve",
+            edited_content=None,
+            expected_version=1,
+        )
+        result = await service.decide(
+            command,
+            _auth(
+                "memory.reject" if decision == "reject" else "memory.approve",
+                proposal_id=draft.proposal_id,
+            ),
+        )
+
+        with memory_database.engine.connect() as connection:
+            row = connection.exec_driver_sql(
+                "SELECT version,content_json,valid_until,created_at FROM memory_records "
+                "WHERE memory_id=?",
+                (str(original.memory_id),),
+            ).one()
+            proposal_status = connection.exec_driver_sql(
+                "SELECT status FROM memory_proposals WHERE proposal_id=?",
+                (str(draft.proposal_id),),
+            ).scalar_one()
+
+        assert result.status == ("rejected" if decision == "reject" else "expired")
+        assert row == (
+            original.version,
+            original.content.model_dump_json(),
+            utc_storage(deadline),
+            utc_storage(NOW),
+        )
+        assert proposal_status == result.status
+    finally:
+        await factory.aclose()
+
+
 @pytest.mark.asyncio
 async def test_memory_proposal_service_expires_and_rejects_malformed_commands(
     memory_database: _MemoryDatabase,
 ) -> None:
     clock = _Clock()
     repository = _repository(memory_database, clock)
     service = LocalMemoryProposalService(_uow_factory(memory_database), repository, clock)
 
     with pytest.raises(TypeError, match="memory proposal stage requires exact contract values"):
         await service.stage(cast(Any, object()), _context())
@@ -1179,45 +1573,57 @@ async def test_memory_record_body_authorization_rechecks_authority_and_liveness(
     )
 
 
 @pytest.mark.asyncio
 async def test_memory_repository_persists_all_seven_kinds_and_filters_expiry(
     memory_database: _MemoryDatabase,
 ) -> None:
     clock = _Clock()
     repository = _repository(memory_database, clock)
     expired_id = uuid4()
+    episodic_id = uuid4()
     expected_kinds: set[MemoryKind] = set()
     for kind in MemoryKind:
+        supplied_expiry = NOW - timedelta(seconds=1) if kind is MemoryKind.WORKING else None
         record = await repository.create(
             _approved_memory(
                 kind,
-                valid_until=NOW - timedelta(seconds=1) if kind is MemoryKind.WORKING else None,
+                valid_until=supplied_expiry,
             )
         )
+        assert record.valid_until == supplied_expiry
         if kind is MemoryKind.WORKING:
             expired_id = record.memory_id
         else:
             expected_kinds.add(kind)
+        if kind is MemoryKind.EPISODIC:
+            episodic_id = record.memory_id
 
     reopened = SqlMemoryRepository(
         AsyncUnitOfWorkFactory(create_sqlcipher_engine(memory_database.path, KEY)),
         clock,
     )
     records = await reopened.query(_query(limit=6))
 
     assert expired_id not in {record.memory_id for record in records}
     assert {MemoryKind(record.content.kind) for record in records} == expected_kinds
+    assert all(record.valid_until is None for record in records)
     assert all(
         record.household_id == HOUSEHOLD_ID and record.subject_id == SUBJECT_ID
         for record in records
     )
+    with memory_database.engine.connect() as connection:
+        episodic_expiry = connection.exec_driver_sql(
+            "SELECT valid_until FROM memory_records WHERE memory_id=?",
+            (str(episodic_id),),
+        ).one()
+    assert episodic_expiry == (None,)
 
 
 @pytest.mark.asyncio
 async def test_memory_repository_isolates_subjects_and_sensitivity(
     memory_database: _MemoryDatabase,
 ) -> None:
     repository = _repository(memory_database)
     own = await repository.create(
         _approved_memory(MemoryKind.SEMANTIC, sensitivity=Sensitivity.PERSONAL)
     )
@@ -1275,20 +1681,66 @@ async def test_memory_repository_replaces_and_soft_deletes_with_bound_auth(
         2,
         _auth("memory.delete", proposal_id=delete_proposal_id, resource_id=created.memory_id),
         delete_proposal_id,
     )
 
     assert replacement.version == 2
     assert isinstance(replacement.content, SemanticContent)
     assert await repository.query(_query()) == ()
 
 
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    ("initial_deadline", "replacement_deadline"),
+    [
+        (None, NOW + timedelta(days=30)),
+        (NOW + timedelta(days=90), None),
+        (NOW + timedelta(days=30), NOW + timedelta(days=90)),
+    ],
+    ids=["set-finite-deadline", "clear-deadline", "change-finite-deadline"],
+)
+async def test_memory_repository_replacement_honors_explicit_expiry_deadline(
+    memory_database: _MemoryDatabase,
+    initial_deadline: datetime | None,
+    replacement_deadline: datetime | None,
+) -> None:
+    clock = _Clock()
+    factory = _uow_factory(memory_database)
+    repository = SqlMemoryRepository(factory, clock)
+    try:
+        created = await repository.create(_approved_memory(valid_until=initial_deadline))
+        replacement = await repository.replace(
+            created.memory_id,
+            created.version,
+            _approved_memory(
+                MemoryKind.SEMANTIC,
+                memory_id=created.memory_id,
+                valid_until=replacement_deadline,
+            ),
+        )
+        with memory_database.engine.connect() as connection:
+            row = connection.exec_driver_sql(
+                "SELECT version,valid_until,created_at FROM memory_records WHERE memory_id=?",
+                (str(created.memory_id),),
+            ).one()
+
+        assert replacement.version == 2
+        assert replacement.valid_until == replacement_deadline
+        assert row == (
+            2,
+            None if replacement_deadline is None else utc_storage(replacement_deadline),
+            utc_storage(NOW),
+        )
+    finally:
+        await factory.aclose()
+
+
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

## docs/superpowers/specs/2026-09-20-memory-expiry-repair-design.md

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/memory-retention-review-before/docs/superpowers/specs/2026-09-20-memory-expiry-repair-design.md b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/specs/2026-09-20-memory-expiry-repair-design.md
index e69de29..9330c1c 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/memory-retention-review-before/docs/superpowers/specs/2026-09-20-memory-expiry-repair-design.md
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/specs/2026-09-20-memory-expiry-repair-design.md
@@ -0,0 +1,66 @@
+# Memory proposal expiry repair
+
+## Purpose and authority
+
+Repair two demonstrated writer defects in the existing composed
+`LocalMemoryProposalService`: approving a replacement erases a finite deadline,
+and approving a new episodic memory omits the accepted 180-day default. The
+private SQLCipher reproduction is recorded in
+`.superpowers/sdd/memory-retention-reproduction.md`.
+
+The anchor design sections 10.1 and 11.3 already specify episodic retention of
+180 days unless explicitly changed, and prohibit silent extension. The current
+proposal/decision contract carries content edits, not a retention change. The
+user authorized small implementation/design corrections without another pause.
+This repair introduces no new retention policy or owner authority.
+
+## Approach
+
+Keep lifecycle decisions in the writer, not in a reader that would invent expiry
+facts. For a create whose finally approved content is episodic, obtain the expiry
+from `default_memory_lifecycle` using the actual approval/creation timestamp.
+Other create kinds retain their current expiry behavior in this bounded repair.
+
+For replacement, preserve the exact existing nullable deadline in the same
+serialized SQLCipher transaction that verifies target household, subject and
+version and updates the content. Add a private keyword option to the existing
+replacement helper, defaulting to its current explicit-value behavior; the
+proposal service opts into preservation. Direct `SqlMemoryRepository.replace`
+continues to honor an explicitly supplied `ApprovedMemory.valid_until`, including
+`None`. No additional transaction, body decode, external I/O or read-then-write
+race is introduced.
+
+Alternatives considered: a reader-derived default would lie about persistence
+and would not repair retrieval; changing all repository replacement semantics
+would remove the existing explicit lifecycle interface. The proposal-specific
+option repairs the real caller while preserving that interface.
+
+## Required behavior
+
+- An ordinary or edit-approved replacement preserves future, already-expired and
+  null deadlines, including a change of content kind. It does not restart a
+  retention clock or reinterpret historical nulls as accidental versus pinned.
+- New episodic creates expire 180 days after approval, not event occurrence,
+  proposal staging or process time. Edited content determines the resulting kind.
+- Expired records remain excluded by existing production memory-query policy
+  after replacement; equality with the deadline counts as expired.
+- Invalid scope, stale version, deleted target or invalid authorization still
+  fails closed and does not commit a memory change or approved proposal state.
+- The direct repository's explicit finite/null expiry behavior remains intact.
+- No schema, contract, dependency, reader, UI, default annual-review persistence,
+  working-session lifecycle, maintenance-worker, historical backfill or pinning
+  interface is added. Missing review dates remain missing, not fabricated.
+- No installs, git writes, live listeners, subprocess app tests, installed data,
+  Keychain, provider, VPN, recording or robot access. Tests use private synthetic
+  SQLCipher databases and test keys only. Preserve prior dirty work.
+
+## Verification
+
+Permanent regressions exercise public stage/decide with the real action-parameter
+verifier and private SQLCipher. Cover ordinary/edit approvals, future/past/null
+expiry, changed kind, delayed approval, edit-to/from episodic, explicit repository
+updates and rejected/mismatched decisions. Inspect both the durable row and the
+public query at the boundary. Run the existing memory, retention, proposal-fuzz,
+approval and composed-runtime regression tests after inspecting their fixtures.
+Independent task and integrated reviews plus a root-run final test batch gate
+acceptance. Offline acceptance is not installed/home-play readiness.

## docs/superpowers/plans/2026-09-20-memory-expiry-repair.md

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/memory-retention-review-before/docs/superpowers/plans/2026-09-20-memory-expiry-repair.md b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/plans/2026-09-20-memory-expiry-repair.md
index e69de29..b2f0cf3 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/memory-retention-review-before/docs/superpowers/plans/2026-09-20-memory-expiry-repair.md
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/plans/2026-09-20-memory-expiry-repair.md
@@ -0,0 +1,190 @@
+# Memory Expiry Repair Implementation Plan
+
+> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox syntax for tracking.
+
+**Goal:** Preserve existing memory deadlines during content replacement and persist the accepted episodic-create default at approval.
+
+**Architecture:** The proposal writer chooses create defaults and requests deadline-preserving replacement inside its current SQLCipher UoW. The repository's explicit expiry interface remains unchanged.
+
+**Tech Stack:** Existing Python 3.12, SQLCipher, pytest, Pydantic and asynchronous UoW; no dependency changes.
+
+## Global Constraints
+
+- An ordinary or edit-approved replacement preserves future, already-expired and null deadlines, including a change of content kind. It does not restart a retention clock or reinterpret historical nulls as accidental versus pinned.
+- New episodic creates expire 180 days after approval, not event occurrence, proposal staging or process time. Edited content determines the resulting kind.
+- Expired records remain excluded by existing production memory-query policy after replacement; equality with the deadline counts as expired.
+- Invalid scope, stale version, deleted target or invalid authorization still fails closed and does not commit a memory change or approved proposal state.
+- The direct repository's explicit finite/null expiry behavior remains intact.
+- No schema, contract, dependency, reader, UI, default annual-review persistence, working-session lifecycle, maintenance-worker, historical backfill or pinning interface is added. Missing review dates remain missing, not fabricated.
+- No installs, git writes, live listeners, subprocess app tests, installed data, Keychain, provider, VPN, recording or robot access. Tests use private synthetic SQLCipher databases and test keys only. Preserve prior dirty work.
+
+---
+
+### Task 1: Repair proposal expiry selection and preservation
+
+**Files:**
+- Modify: `apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py`
+- Modify: `apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py`
+- Test: `tests/integration/memory/test_sql_memory.py`
+
+**Interfaces:**
+- Existing `LocalMemoryProposalService.stage/decide`, `_apply_approved_memory_decision(tx, draft, command, now_text)` and `_replace_memory_record(..., *, now_text)`.
+- Existing `default_memory_lifecycle(kind, *, created_at, session_ended_at=None)` returns `MemoryLifecycle.expires_at`.
+- New private helper keyword `preserve_valid_until: bool = False`; no public contract or repository-method signature changes.
+
+- [x] **Step 1: Add permanent failing regressions using existing real SQL fixtures.**
+
+Reuse `_uow_factory`, `_approved_memory`, `_content`, `_draft`, `_context`,
+`_auth`, `_decision_verifier`, `_decision_commitment`, `_query` and mutable `_Clock`.
+Create one owned factory/repository/service per test and close the factory in a
+`finally` block. This complete helper may reduce repeated decision setup:
+
+```python
+async def _approve_expiry_test_draft(service, draft, edited_content=None):
+    await service.stage(draft, _context())
+    command = DecideMemoryProposal(
+        proposal_id=draft.proposal_id,
+        decision="approve",
+        edited_content=edited_content,
+        expected_version=1,
+    )
+    if edited_content is None:
+        return await service.decide(
+            command,
+            _auth(
+                "memory.approve",
+                proposal_id=draft.proposal_id,
+                parameter_commitment=draft.claim_commitment,
+            ),
+        )
+    commitment = _decision_commitment(command)
+    return await service.decide(
+        command.model_copy(update={"decision_parameter_commitment": commitment}),
+        _auth(
+            "memory.edit_approve",
+            proposal_id=draft.proposal_id,
+            parameter_commitment=commitment,
+        ),
+    )
+```
+
+Ordinary approval uses the draft claim commitment; only an edited decision uses
+the separate decision HMAC. Give helper parameters/return value their existing
+concrete annotations. Add a
+parameterized public-service replacement test for both decision routes, a future
+deadline `NOW + timedelta(days=90)`, past deadline `NOW - timedelta(seconds=1)`
+and `None`, and unchanged versus changed content kind. Its core is:
+
+```python
+clock = _Clock()
+factory = _uow_factory(memory_database)
+repository = SqlMemoryRepository(factory, clock)
+service = LocalMemoryProposalService(
+    factory, repository, clock, decision_parameter_verifier=_decision_verifier()
+)
+try:
+    original = await repository.create(_approved_memory(valid_until=deadline))
+    content = _content(replacement_kind, 2)
+    draft = _draft(operation="replace").model_copy(update={
+        "target_memory_id": original.memory_id,
+        "expected_version": original.version,
+        "content": content,
+    })
+    result = await _approve_expiry_test_draft(
+        service, draft, content if edited else None
+    )
+    record = await repository.get_exact_scoped(
+        household_id=HOUSEHOLD_ID, subject_id=SUBJECT_ID,
+        memory_id=original.memory_id, expected_version=2,
+    )
+    assert result.status == "approved"
+    assert record.content == content
+    assert record.valid_until == deadline
+    if deadline is not None:
+        clock.current = max(NOW, deadline)
+        assert await repository.query(_query()) == ()
+finally:
+    await factory.aclose()
+```
+
+Read the raw SQL row too: deadline and original `created_at` must survive while
+version advances. Include a real `LocalMemoryQueryService` assertion showing the
+expired body is not returned, using the diagnostic's setup.
+
+Add create cases for episodic unchanged, preference edited into episodic,
+episodic edited into preference, and ordinary preference. Stage at `NOW`, advance
+the test clock by one minute before the decision (within proposal expiry), and
+assert the persisted deadline equals approval time plus 180 days iff the finally
+approved kind is episodic; otherwise `None`. At that exact episodic deadline the
+public query excludes it. Use the same real HMAC-bound decision setup.
+
+Add focused explicit-repository replacement cases proving a finite supplied
+deadline and a supplied `None` still replace the prior value. Reuse and strengthen
+existing stale-version, deleted-target and cross-subject decision tests to check
+both unchanged deadline/content/version and pending proposal status on failure.
+Do not merely assert that an exception was raised. Confirm reject/expired
+proposal decisions do not update the target deadline.
+
+- [x] **Step 2: Run focused RED tests before source edits.**
+
+```sh
+.venv/bin/pytest -q tests/integration/memory/test_sql_memory.py -k 'expiry or deadline' --tb=short
+```
+
+Expected: replacement finite-expiry and episodic-create assertions fail because
+the current proposal writer persists `None`; record exact test IDs/output.
+
+- [x] **Step 3: Implement the minimal writer repair.**
+
+In `_replace_memory_record`, add `preserve_valid_until: bool = False` after the
+existing keyword-only timestamp. Include `valid_until` in its existing authorized
+target metadata SELECT, and after the existing household/subject/version checks:
+
+```python
+valid_until = (
+    _optional_time(row["valid_until"])
+    if preserve_valid_until
+    else memory.valid_until
+)
+```
+
+Use `valid_until` in the update parameters and returned `MemoryRecord`. Leave
+`SqlMemoryRepository.replace` calling the default explicit-value path.
+
+In `local_memory.py`, import `default_memory_lifecycle`. Before constructing
+`ApprovedMemory` in `_apply_approved_memory_decision`, compute:
+
+```python
+valid_until = None
+if draft.operation == "create" and content.kind == "episodic":
+    valid_until = default_memory_lifecycle(
+        "episodic", created_at=parse_utc_storage(now_text)
+    ).expires_at
+```
+
+Pass this value into `ApprovedMemory`. Pass `preserve_valid_until=True` into the
+existing `_replace_memory_record` call. Keep all authorization, status updates,
+CAS predicates and transaction ordering unchanged. No retention choice is added
+to a caller-controlled DTO.
+
+- [x] **Step 4: Verify GREEN and self-review.**
+
+```sh
+.venv/bin/pytest -q tests/integration/memory/test_sql_memory.py tests/unit/data_lifecycle/test_retention.py
+.venv/bin/ruff check apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py tests/integration/memory/test_sql_memory.py
+.venv/bin/ruff format --check apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py tests/integration/memory/test_sql_memory.py
+```
+
+Report exact commands/results, RED/GREEN evidence, changed files and any warnings
+or concerns in the assigned report. No commits or staging. Root will run broader
+safe integration/static checks and independent review from the captured 197-file
+baseline before acceptance.
+
+- [x] **Step 5: Independent task gate, integrated review and root verification.**
+
+Root creates an incremental review package against the frozen baseline, dispatches
+a fresh task reviewer, resolves findings, then requests a broader final review.
+Readiness/owner/PTT fixtures remain private and offline. Capture final hashes and
+verify only the three authorized source/test paths changed plus these two documents;
+HEAD and index stay unchanged. Update the progress ledger/handoff with actual
+results and outstanding lifecycle/installed gaps, not a project-completion claim.
