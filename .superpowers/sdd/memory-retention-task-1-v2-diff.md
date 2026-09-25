# memory-retention incremental review task-1-v2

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
index c51995e..983aa5d 100644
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
@@ -1275,20 +1669,66 @@ async def test_memory_repository_replaces_and_soft_deletes_with_bound_auth(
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
