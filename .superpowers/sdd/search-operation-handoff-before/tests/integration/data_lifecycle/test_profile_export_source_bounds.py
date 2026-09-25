from __future__ import annotations

from collections.abc import Mapping
from datetime import timedelta
from pathlib import Path
from typing import Any, Literal, cast
from uuid import UUID, uuid4

import pytest
from sqlalchemy import Connection
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.data_lifecycle import SqlProfileExportSource
from tuntun_core.adapters.sqlcipher.local_memory import LocalMemoryQueryService
from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
from tuntun_core.services.actions.parameter_binding import (
    ActionBindingVerifier,
    ActionParameterBindingVerifier,
)
from tuntun_core.services.data_lifecycle.export import (
    LifecycleActionCommandMapper,
    ProfileExportService,
    ProfileExportTtbkWriter,
)
from tuntun_core.services.storage_time import utc_storage

from tests.integration.data_lifecycle import test_export_delete as helpers

lifecycle_database = helpers.lifecycle_database

SourceList = Literal["enrollment_sessions", "consent_receipts", "memory_records"]
_CASES = (("enrollment_sessions", 16), ("consent_receipts", 32), ("memory_records", 64))


def _insert_consent(
    connection: Connection, household_id: UUID, profile_id: UUID, *, index: int = 0
) -> UUID:
    receipt_id = uuid4()
    connection.exec_driver_sql(
        "INSERT INTO consent_receipts "
        "(id,household_id,subject_id,actor_id,guardian_id,guardian_generation,purpose,"
        "granted,policy_version,disclosure_version,commitment_key_id,receipt_hmac,"
        "created_at,expires_at) VALUES (?,?,?,?,NULL,NULL,?,?,?,?,?,?,?,?)",
        (
            str(receipt_id),
            str(household_id),
            str(profile_id),
            str(profile_id),
            "personalization",
            1,
            "phase1-v1",
            "phase1-disclosure-v1",
            "test-key",
            b"h" * 32,
            utc_storage(helpers.NOW - timedelta(microseconds=index)),
            utc_storage(helpers.NOW + timedelta(days=30)),
        ),
    )
    return receipt_id


def _seed_source_list(
    database: helpers._LifecycleDatabase,
    source_list: SourceList,
    count: int,
) -> tuple[UUID, UUID]:
    household_id, profile_id = uuid4(), uuid4()
    with database.engine.begin() as connection:
        helpers._insert_lifecycle_household(connection, household_id=household_id)
        helpers._insert_lifecycle_subject(
            connection,
            household_id=household_id,
            subject_id=profile_id,
            profile_class="owner",
            version=3,
        )
        connection.exec_driver_sql(
            "INSERT INTO current_owner_authority "
            "(household_id,subject_id,owner_generation,changed_at) VALUES (?,?,1,?)",
            (str(household_id), str(profile_id), utc_storage(helpers.NOW)),
        )
        consent_id = (
            _insert_consent(connection, household_id, profile_id)
            if source_list == "enrollment_sessions"
            else None
        )
        for index in range(count):
            if source_list == "consent_receipts":
                _insert_consent(connection, household_id, profile_id, index=index)
            elif source_list == "enrollment_sessions":
                connection.exec_driver_sql(
                    "INSERT INTO enrollment_sessions "
                    "(id,subject_id,modality,state,auth_receipt_id,consent_receipt_id,"
                    "reenrollment_days,created_at,expires_at,closed_at,synthetic_template_id) "
                    "VALUES (?,?,?,?,?,?,?,?,?,NULL,NULL)",
                    (
                        str(uuid4()),
                        str(profile_id),
                        "face",
                        "capturing",
                        str(uuid4()),
                        str(consent_id),
                        180,
                        utc_storage(helpers.NOW),
                        utc_storage(helpers.NOW + timedelta(days=30)),
                    ),
                )
            else:
                connection.exec_driver_sql(
                    "INSERT INTO memory_records "
                    "(memory_id,household_id,subject_id,version,kind,audience,sensitivity,"
                    "content_json,approved_proposal_id,source_receipt_ids_json,valid_until,"
                    "created_at,updated_at,deleted_at,deleted_by_subject_id,deleted_proposal_id) "
                    "VALUES (?,?,?,1,'preference','subject_private','personal',?,?,?,NULL,"
                    "?,?,NULL,NULL,NULL)",
                    (
                        str(uuid4()),
                        str(household_id),
                        str(profile_id),
                        '{"kind":"preference","category":"voice","key":"detail",'
                        f'"value":"authorized memory {index}","strength_micros":900000}}',
                        str(uuid4()),
                        '["00000000-0000-4000-8000-000000000001"]',
                        utc_storage(helpers.NOW),
                        utc_storage(helpers.NOW),
                    ),
                )
    return household_id, profile_id


@pytest.mark.asyncio
@pytest.mark.parametrize(("source_list", "cap"), _CASES)
@pytest.mark.parametrize("overflow", (False, True), ids=("exact-cap", "cap-plus-one"))
async def test_profile_export_source_bounds_precede_decryption_and_archive_creation(
    lifecycle_database: helpers._LifecycleDatabase,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    source_list: SourceList,
    cap: int,
    overflow: bool,
) -> None:
    household_id, profile_id = _seed_source_list(
        lifecycle_database, source_list, cap + int(overflow)
    )
    calls: list[str] = []
    original_display = ProfileCrypto.open_display_label
    original_traits = ProfileCrypto.open_traits
    original_query = LocalMemoryQueryService.profile_export_projection
    original_writer = ProfileExportTtbkWriter.write_profile_export
    documents: list[Mapping[str, object]] = []

    def display(self: ProfileCrypto, *args: Any, **kwargs: Any) -> str:
        calls.append("display")
        return original_display(self, *args, **kwargs)

    def traits(self: ProfileCrypto, *args: Any, **kwargs: Any) -> Any:
        calls.append("traits")
        return original_traits(self, *args, **kwargs)

    async def query(self: LocalMemoryQueryService, *args: Any, **kwargs: Any) -> Any:
        calls.append("memory-query")
        return await original_query(self, *args, **kwargs)

    async def writer(self: ProfileExportTtbkWriter, *args: Any, **kwargs: Any) -> Any:
        calls.append("archive")
        documents.append(kwargs["document"])
        return await original_writer(self, *args, **kwargs)

    monkeypatch.setattr(ProfileCrypto, "open_display_label", display)
    monkeypatch.setattr(ProfileCrypto, "open_traits", traits)
    monkeypatch.setattr(LocalMemoryQueryService, "profile_export_projection", query)
    monkeypatch.setattr(ProfileExportTtbkWriter, "write_profile_export", writer)
    proposal = helpers._profile_proposal(
        action_name="profile.export",
        profile_id=profile_id,
        household_id=household_id,
        actor_id=profile_id,
    )
    parameter_verifier = ActionParameterBindingVerifier(
        helpers.PARAMETER_ROOT, key_id=helpers.PARAMETER_KEY_ID
    )
    command = LifecycleActionCommandMapper(parameter_verifier).profile_export(
        proposal.draft, proposal.binding
    )
    factory = AsyncUnitOfWorkFactory(lifecycle_database.engine)
    keys = helpers._task1_test_keys().profile
    try:
        service = ProfileExportService(
            profiles=SqlProfileExportSource(
                factory,
                ProfileCrypto(keys.root_key, key_id=keys.key_id),
                memory_queries=LocalMemoryQueryService(factory, helpers._Clock()),
                clock=helpers._Clock(),
            ),
            archive_writer=helpers._profile_export_writer(tmp_path),
            archive_verifier=helpers._profile_export_verifier(),
            binding_verifier=ActionBindingVerifier(),
            parameter_verifier=parameter_verifier,
            clock=helpers._Clock(),
        )
        if overflow:
            with pytest.raises(PermissionError, match="^profile_export_source_overflow$"):
                await service.create(command, helpers._auth(proposal.binding), receipt_id=uuid4())
            assert calls == []
            assert documents == []
            with lifecycle_database.engine.connect() as connection:
                assert (
                    connection.exec_driver_sql(
                        "SELECT COUNT(*) FROM lifecycle_action_results"
                    ).scalar_one()
                    == 0
                )
        else:
            result = await service.create(
                command, helpers._auth(proposal.binding), receipt_id=uuid4()
            )
            assert result.payload is not None
            assert calls == ["display", "traits", "memory-query", "archive"]
            assert len(documents) == 1
            document = documents[0]
            if source_list == "enrollment_sessions":
                profile = cast(Mapping[str, object], document["profile"])
                account = cast(Mapping[str, object], profile["account_state"])
                rows = account["enrollment_sessions"]
            elif source_list == "consent_receipts":
                rows = cast(Mapping[str, object], document["consents"])["receipts"]
            else:
                rows = cast(Mapping[str, object], document["memories"])["records"]
            assert type(rows) in {list, tuple}
            assert len(cast(tuple[object, ...], rows)) == cap
    finally:
        await factory.aclose()
