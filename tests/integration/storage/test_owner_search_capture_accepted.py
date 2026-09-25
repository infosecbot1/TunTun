from __future__ import annotations

from uuid import UUID

import pytest
from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
from tuntun_core.domain.profile import ProfileClass
from tuntun_core.services.sessions.manager import SessionAdmission
from tuntun_core.services.storage_time import utc_storage

from tests import owner_lockout_support as lockout_support
from tests.fixtures.owner_lockout_custody import require_owner_observation
from tests.fixtures.owner_search_capture import (
    owner_search_subject_capture,
    require_owner_search_capture_drained,
)

pytest_plugins = ("tests.owner_lockout_support",)


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["search_capture_inputs"], indirect=True)
async def test_owner_search_capture_uses_one_custody_and_drains_real_session(lockout_case):
    case = lockout_case
    adult = UUID("00000000-0000-4000-8000-00000000cc01")
    turn = UUID("00000000-0000-4000-8000-00000000cc02")
    context = UUID("00000000-0000-4000-8000-00000000cc03")
    label = "Synthetic same-owner search adult"

    async def exercise():
        assert case.phase == "search_capture_inputs"
        encrypted = ProfileCrypto(
            case.keys.profile.root_key, key_id=case.keys.profile.key_id
        ).seal_display_label(case.household_id, adult, 1, label)
        now = utc_storage(case.clock.now())

        def seed(tx):
            tx.exec_driver_sql(
                "INSERT INTO subjects "
                "(id,household_id,guardian_id,guardian_generation,profile_class,"
                "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
                "active,authority_generation,version,next_reenrollment_reminder_at,"
                "created_at,updated_at,revoked_at) "
                "VALUES (?,?,NULL,0,'adult',?,NULL,?,1,1,1,NULL,?,?,NULL)",
                (str(adult), str(case.household_id), encrypted, b"[]", now, now),
            )

        def snapshot(tx):
            return (
                tuple(
                    tx.exec_driver_sql(
                        "SELECT subject_id,owner_generation FROM current_owner_authority "
                        "WHERE household_id=?",
                        (str(case.household_id),),
                    ).one()
                ),
                tuple(
                    tx.exec_driver_sql(
                        "SELECT active,authority_generation,version FROM subjects WHERE id=?",
                        (str(case.owner_subject_id),),
                    ).one()
                ),
                tuple(
                    tx.exec_driver_sql(
                        "SELECT (SELECT count(*) FROM owner_lockout_runs),"
                        "(SELECT count(*) FROM owner_lockout_qualifications),"
                        "(SELECT count(*) FROM budget_reservations),"
                        "(SELECT count(*) FROM provider_calls),"
                        "(SELECT count(*) FROM search_status_current)"
                    ).one()
                ),
            )

        await lockout_support._canonical_sql(case.factory, seed, commit=True)
        before = await lockout_support._canonical_sql(case.factory, snapshot)
        assert before == ((str(case.owner_subject_id), 1), (1, 1, 1), (0, 0, 0, 0, 0))
        admission = SessionAdmission(
            case.household_id, turn, context_session_id=context, one_turn_context=False
        )
        async with owner_search_subject_capture(
            case, admission=admission, subject_id=adult, expected_display_label=label
        ) as capture:
            aggregate = case.search_capture
            assert aggregate.capture is capture
            assert capture.admission == admission
            assert capture.subject.subject_id == adult
            assert capture.subject.profile_class is ProfileClass.ADULT
            assert capture.subject.subject_authority_generation == 1
            assert capture.subject.context_session_id == context
            assert capture.source._identity.calls == 1
            assert capture.source._uow_factory is case.factory
            assert capture.source._profiles is case.services.profiles
            assert capture.source._consent_evidence is case.services.consent_evidence
            assert capture.source._privacy_authority is aggregate.privacy
            assert capture.bridge._process_binding is case.search.binding
            assert aggregate.privacy.state_snapshot().process_epoch == case.search.epoch
            assert capture.sessions._coordinator._budget is case.budget_guard
            assert capture.record is None and capture.bridge._slot is None
            assert aggregate.begin_error is None
            assert await lockout_support._canonical_sql(case.factory, snapshot) == before
        assert case.search_capture.closed
        case.search_capture._require_session_drained()
        assert await lockout_support._canonical_sql(case.factory, snapshot) == before
        require_owner_observation(case.custody)
        case.search.lease.require_held()

    await lockout_support._canonical_await(case.factory, exercise())
    # The actual body task is now terminal; never self-join or require that fact
    # inside the context it owns. The fixture still owns the later physical tail.
    require_owner_search_capture_drained(case.custody)
    assert not case.custody["errors"]
    case.search.lease.require_held()
