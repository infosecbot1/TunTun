from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from uuid import uuid4

import pytest
from tuntun_core.adapters.sqlcipher.data_lifecycle import SqlMemoryExportProjector
from tuntun_core.adapters.sqlcipher.local_memory import LocalMemoryQueryService
from tuntun_core.services.actions.parameter_binding import (
    ActionBindingVerifier,
    ActionParameterBindingVerifier,
)
from tuntun_core.services.data_lifecycle.export import (
    LifecycleActionCommandMapper,
    MemoryExportService,
)

from tests.integration.data_lifecycle import test_export_delete as lifecycle
from tests.integration.memory.test_child_memory_projection import _approve, _statements
from tests.integration.memory.test_child_memory_proposal_authority import (
    _replace_consent_through_real_service,
    child_runtime,
)

__all__ = ["child_runtime"]


async def _command(harness):
    await _approve(harness)
    records = await harness.runtime.memory_queries.query_for_profile_export(
        household_id=harness.household_id,
        subject_id=harness.child_id,
        actor_subject_id=harness.guardian_id,
    )
    assert len(records) == 1
    record = records[0]
    proposal = lifecycle._memory_export_proposal(record, actor_id=harness.guardian_id)
    verifier = ActionParameterBindingVerifier(
        lifecycle.PARAMETER_ROOT, key_id=lifecycle.PARAMETER_KEY_ID
    )
    command = LifecycleActionCommandMapper(verifier).memory_export(proposal.draft, proposal.binding)
    return record, command, lifecycle._auth(proposal.binding), verifier


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "change",
    (
        "none",
        "new_receipt",
        "after_body",
        "expiry",
        "wrong_version",
        "wrong_subject",
        "wrong_household",
    ),
)
async def test_single_export_real_projection_rechecks_exact_child_authority(
    child_runtime, change, monkeypatch
):
    record, command, auth, verifier = await _command(child_runtime)
    projector = SqlMemoryExportProjector(child_runtime.runtime.memory_queries)
    service = MemoryExportService(
        projector=projector,
        binding_verifier=ActionBindingVerifier(),
        parameter_verifier=verifier,
        clock=child_runtime.clock,
    )
    if change == "new_receipt":
        child_runtime.clock.current += timedelta(seconds=1)
        await _replace_consent_through_real_service(child_runtime, child_runtime.guardian_id, 1)
    elif change == "expiry":
        with child_runtime.engine.begin() as db:
            from tuntun_core.services.storage_time import utc_storage

            db.exec_driver_sql(
                "UPDATE memory_records SET valid_until=? WHERE memory_id=?",
                (utc_storage(child_runtime.clock.now()), str(record.memory_id)),
            )
    elif change.startswith("wrong_"):
        command = replace(
            command,
            **{
                "expected_version"
                if change == "wrong_version"
                else "subject_id"
                if change == "wrong_subject"
                else "household_id": 2 if change == "wrong_version" else uuid4()
            },
        )
    elif change == "after_body":
        from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork

        original = LocalMemoryQueryService.read_authorized_body_in_uow
        original_rollback = AsyncUnitOfWork.rollback
        pending = set()

        async def change_after_body(self, uow, authorization, *, now):
            result = await original(self, uow, authorization, now=now)
            assert result is not None
            pending.add(id(uow))
            return result

        async def after_body_transaction(self):
            await original_rollback(self)
            if id(self) in pending:
                pending.remove(id(self))
                with child_runtime.engine.begin() as db:
                    db.exec_driver_sql(
                        "UPDATE subjects SET authority_generation=2 WHERE id=?",
                        (str(child_runtime.child_id),),
                    )

        monkeypatch.setattr(
            LocalMemoryQueryService, "read_authorized_body_in_uow", change_after_body
        )
        monkeypatch.setattr(AsyncUnitOfWork, "rollback", after_body_transaction)
    with _statements(child_runtime) as statements:
        if change == "none":
            result = await service.create_one(command, auth)
            assert result.filename == "memory-export.json"
            assert result.cache_control == "no-store"
            assert result.memory_id == record.memory_id
            assert result.memory_version == record.version
            assert result.profile_id == child_runtime.child_id
            assert result.grant_id == auth.grant_id
            assert result.document["memories"][0]["content"] == record.content.model_dump(
                mode="json"
            )
        else:
            with pytest.raises(PermissionError):
                await service.create_one(command, auth)
    assert sum("content_json" in value for value in statements) == int(
        change in {"none", "after_body"}
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "substitution", ("object", "household", "subject", "id", "version", "expired", "constructed")
)
async def test_export_service_rejects_malformed_projector_result(substitution):
    record = lifecycle._memory_record()
    proposal = lifecycle._memory_export_proposal(record)
    verifier = ActionParameterBindingVerifier(
        lifecycle.PARAMETER_ROOT, key_id=lifecycle.PARAMETER_KEY_ID
    )
    command = LifecycleActionCommandMapper(verifier).memory_export(proposal.draft, proposal.binding)

    class Projector:
        async def project_exact(self, command, auth):
            if substitution == "object":
                return object()
            field = {
                "household": "household_id",
                "subject": "subject_id",
                "id": "memory_id",
                "version": "version",
                "expired": "valid_until",
                "constructed": "version",
            }[substitution]
            value = (
                record.version + 1
                if substitution == "version"
                else lifecycle.NOW
                if substitution == "expired"
                else True
                if substitution == "constructed"
                else uuid4()
            )
            return record.model_copy(update={field: value})

    service = MemoryExportService(
        projector=Projector(),
        binding_verifier=ActionBindingVerifier(),
        parameter_verifier=verifier,
        clock=lifecycle._Clock(),
    )
    with pytest.raises((PermissionError, ValueError)):
        await service.create_one(command, lifecycle._auth(proposal.binding))
