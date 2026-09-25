from __future__ import annotations

from datetime import timedelta

import pytest
from tuntun_core.adapters.sqlcipher.data_lifecycle import SqlProfileExportSource
from tuntun_core.adapters.sqlcipher.local_memory import LocalMemoryQueryService
from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto

from tests.identity_support import task1_test_identity_keys
from tests.integration.data_lifecycle import test_export_delete as lifecycle
from tests.integration.memory.test_child_memory_decisions import _make_current_owner
from tests.integration.memory.test_child_memory_projection import _approve, _statements
from tests.integration.memory.test_child_memory_proposal_authority import (
    _replace_consent_through_real_service,
    child_runtime,
)

__all__ = ["child_runtime"]


def _source(harness):
    keys = task1_test_identity_keys()
    crypto = ProfileCrypto(keys.profile.root_key, key_id=keys.profile.key_id)
    with harness.engine.begin() as db:
        db.exec_driver_sql(
            "UPDATE subjects SET encrypted_display_label=? WHERE id=?",
            (
                crypto.seal_display_label(harness.household_id, harness.child_id, 1, "Child"),
                str(harness.child_id),
            ),
        )
    proposal = lifecycle._profile_proposal(
        action_name="profile.export",
        profile_id=harness.child_id,
        household_id=harness.household_id,
        actor_id=harness.guardian_id,
        expected_version=1,
    )
    return SqlProfileExportSource(
        harness.factory,
        crypto,
        memory_queries=harness.runtime.memory_queries,
        clock=harness.clock,
    ), lifecycle._auth(proposal.binding)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "change", ("unchanged", "consent", "owner_generation", "profile_version", "earlier_record")
)
async def test_profile_export_final_gate_revalidates_real_writer_authority(
    child_runtime,
    change,
    monkeypatch,
):
    _make_current_owner(child_runtime)
    first = await _approve(child_runtime)
    second = await _approve(child_runtime)
    source, auth = _source(child_runtime)
    original = LocalMemoryQueryService.profile_export_projection
    changed = False

    async def after_projection(self, **kwargs):
        nonlocal changed
        projected = await original(self, **kwargs)
        assert {record.memory_id for record, _ in projected} == {first, second}
        changed = True
        if change == "consent":
            child_runtime.clock.current += timedelta(seconds=1)
            await _replace_consent_through_real_service(child_runtime, child_runtime.guardian_id, 1)
        elif change != "unchanged":
            with child_runtime.engine.begin() as db:
                if change == "owner_generation":
                    db.exec_driver_sql(
                        "UPDATE current_owner_authority SET owner_generation=2 WHERE "
                        "household_id=?",
                        (str(child_runtime.household_id),),
                    )
                    db.exec_driver_sql(
                        "UPDATE subjects SET authority_generation=2 WHERE id=?",
                        (str(child_runtime.guardian_id),),
                    )
                elif change == "profile_version":
                    db.exec_driver_sql(
                        "UPDATE subjects SET version=2 WHERE id=?", (str(child_runtime.child_id),)
                    )
                else:
                    db.exec_driver_sql(
                        "UPDATE memory_records SET version=2 WHERE memory_id=?", (str(first),)
                    )
        return projected

    monkeypatch.setattr(LocalMemoryQueryService, "profile_export_projection", after_projection)
    with _statements(child_runtime) as statements:
        if change in {"owner_generation", "profile_version"}:
            with pytest.raises(PermissionError, match="profile_export_not_authorized"):
                await source.export_profile(child_runtime.child_id, 1, auth)
        else:
            document = await source.export_profile(child_runtime.child_id, 1, auth)
            rows = document["memories"]["records"]
            expected = (
                {first, second}
                if change == "unchanged"
                else {second}
                if change == "earlier_record"
                else set()
            )
            assert {row["memory_id"] for row in rows} == {str(value) for value in expected}
            assert document["memories"]["redacted_record_count"] == 2 - len(expected)
    assert changed
    assert sum("content_json" in value for value in statements) == 2


@pytest.mark.asyncio
async def test_profile_export_new_receipt_denies_before_body(child_runtime):
    _make_current_owner(child_runtime)
    await _approve(child_runtime)
    source, auth = _source(child_runtime)
    child_runtime.clock.current += timedelta(seconds=1)
    await _replace_consent_through_real_service(child_runtime, child_runtime.guardian_id, 1)
    with _statements(child_runtime) as statements:
        document = await source.export_profile(child_runtime.child_id, 1, auth)
    assert document["memories"]["records"] == ()
    assert document["memories"]["redacted_record_count"] == 1
    assert not any("content_json" in value for value in statements)
