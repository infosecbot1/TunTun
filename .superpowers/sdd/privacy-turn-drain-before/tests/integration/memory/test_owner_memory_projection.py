from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from uuid import uuid4

import pytest
from tuntun_contracts.memory import MemoryAudience, MemoryReadContext
from tuntun_core.services.storage_time import utc_storage

from tests.integration.memory.test_child_memory_decisions import _make_current_owner
from tests.integration.memory.test_child_memory_projection import _add_actor, _approve, _statements
from tests.integration.memory.test_child_memory_proposal_authority import child_runtime

__all__ = ["child_runtime"]


async def _decision(harness, memory_id, *, purpose="owner_browser", now=None, actor_id=None):
    async with harness.factory() as uow:
        queries = harness.runtime.memory_queries
        metadata = await queries.load_metadata_in_uow(uow, memory_id)
        assert metadata is not None
        result = await queries.authorize_metadata_in_uow(
            uow,
            metadata,
            MemoryReadContext(
                household_id=harness.household_id, actor_subject_id=actor_id or harness.guardian_id
            ),
            purpose=purpose,
            now=now or harness.clock.now(),
        )
        await uow.rollback()
    return result


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "kind", ["episodic", "semantic", "preference", "procedural", "relational", "policy"]
)
@pytest.mark.parametrize("audience", [MemoryAudience.GUARDIAN_CHILD, MemoryAudience.HOUSEHOLD_ALL])
async def test_owner_gets_real_writer_body_and_exact_current_summary(child_runtime, kind, audience):
    _make_current_owner(child_runtime)
    memory_id = await _approve(child_runtime, kind=kind, audience=audience)
    decision = await _decision(child_runtime, memory_id)
    assert decision.visibility == "body"
    assert decision.consent.state == "current"
    assert decision.consent.reason == "verified_child_authority"
    assert decision.consent.receipt_id == child_runtime.current_consent_id
    assert decision.consent.receipt_expires_at == child_runtime.clock.now() + timedelta(days=365)
    assert decision.next_change_at == decision.consent.receipt_expires_at
    assert decision.current_owner_generation == 1
    async with child_runtime.factory() as uow:
        body = await child_runtime.runtime.memory_queries.read_authorized_body_in_uow(
            uow, decision, now=child_runtime.clock.now()
        )
        await uow.rollback()
    assert body is not None and body.content.kind == kind


@pytest.mark.asyncio
async def test_missing_legacy_proof_is_opaque_without_body_sql(child_runtime):
    _make_current_owner(child_runtime)
    memory_id = await _approve(child_runtime)
    with child_runtime.engine.begin() as db:
        db.exec_driver_sql(
            "DELETE FROM memory_record_child_authorities WHERE memory_id=?", (str(memory_id),)
        )
    with _statements(child_runtime) as statements:
        decision = await _decision(child_runtime, memory_id)
        assert decision.visibility == "opaque"
        assert decision.consent.state == "blocked"
        assert decision.consent.reason == "missing_child_authority"
        assert decision.consent.receipt_id is None
        async with child_runtime.factory() as uow:
            assert (
                await child_runtime.runtime.memory_queries.read_authorized_body_in_uow(
                    uow, decision, now=child_runtime.clock.now()
                )
                is None
            )
            await uow.rollback()
    assert not any("content_json" in statement for statement in statements)


@pytest.mark.asyncio
async def test_owner_browser_requires_actual_owner(child_runtime):
    memory_id = await _approve(child_runtime)
    with _statements(child_runtime) as statements:
        decision = await _decision(child_runtime, memory_id)
        assert decision.visibility == "none"
        assert decision.current_owner_generation is None
    assert not any("content_json" in statement for statement in statements)


@pytest.mark.asyncio
async def test_authorization_rejects_structurally_invalid_snapshots(child_runtime):
    _make_current_owner(child_runtime)
    memory_id = await _approve(child_runtime)
    decision = await _decision(child_runtime, memory_id)
    for changes in (
        {"visibility": "invented"},
        {"purpose": "invented"},
        {"current_subject_authority_generation": True},
        {"current_subject_authority_generation": 0},
        {"current_owner_generation": None},
        {"current_guardian_generation": True},
        {"checked_at": decision.checked_at.replace(tzinfo=None)},
        {"next_change_at": None},
        {
            "context": MemoryReadContext(
                household_id=uuid4(), actor_subject_id=child_runtime.guardian_id
            )
        },
        {
            "consent": replace(decision.consent, receipt_expires_at=None),
            "current_subject_authority_generation": 0,
            "visibility": "none",
        },
    ):
        with pytest.raises((TypeError, ValueError)):
            replace(decision, **changes)
    with pytest.raises(ValueError):
        replace(
            decision.metadata,
            child_authority=decision.metadata.child_authority.model_copy(
                update={"proposal_version": 2**53}
            ),
        )


def _ordinary_record(
    harness,
    subject_id,
    *,
    audience="subject_private",
    kind="preference",
    future=False,
    expired=False,
):
    import json

    from tests.integration.memory.test_child_memory_decisions import _contents

    memory_id = uuid4()
    now = harness.clock.now()
    created = now + timedelta(seconds=10) if future else now - timedelta(days=2)
    content = (
        _contents(harness)[kind].model_dump(mode="json")
        if kind != "working"
        else {"kind": "working", "state_summary": "state", "unresolved_intents": []}
    )
    with harness.engine.begin() as db:
        db.exec_driver_sql(
            "INSERT INTO memory_records (memory_id,household_id,subject_id,version,kind,"
            "audience,sensitivity,content_json,approved_proposal_id,source_receipt_ids_json,"
            "valid_until,created_at,updated_at) "
            "VALUES(?,?,?,1,?,?,'personal',?,?,'[]',?,?,?)",
            (
                str(memory_id),
                str(harness.household_id),
                str(subject_id),
                kind,
                audience,
                json.dumps(content),
                str(uuid4()),
                utc_storage(now) if expired else None,
                utc_storage(created),
                utc_storage(created),
            ),
        )
    return memory_id


@pytest.mark.asyncio
async def test_owner_adult_matrix_and_browser_expiry_are_purpose_specific(child_runtime):
    _make_current_owner(child_runtime)
    adult = _add_actor(child_runtime, "adult")
    for subject, audience, kind, expected in (
        (child_runtime.guardian_id, "subject_private", "preference", "body"),
        (adult, "subject_private", "preference", "opaque"),
        (adult, "household_adults", "preference", "body"),
        (adult, "household_all", "preference", "body"),
        (adult, "guardian_child", "preference", "opaque"),
        (adult, "subject_private", "policy", "body"),
        (child_runtime.guardian_id, "subject_private", "working", "body"),
    ):
        memory_id = _ordinary_record(
            child_runtime, subject, audience=audience, kind=kind, expired=True
        )
        decision = await _decision(child_runtime, memory_id)
        assert decision.visibility == expected
        assert decision.consent.state == "unavailable"
        assert decision.consent.reason == "no_applicable_summary_source"
        with _statements(child_runtime) as statements:
            async with child_runtime.factory() as uow:
                record = await child_runtime.runtime.memory_queries.read_authorized_body_in_uow(
                    uow, decision, now=child_runtime.clock.now()
                )
                await uow.rollback()
        assert (record is not None) == (expected == "body")
        assert sum("content_json" in statement for statement in statements) == int(
            expected == "body"
        )
        for purpose in ("recall", "profile_export", "single_export"):
            denied = await _decision(child_runtime, memory_id, purpose=purpose)
            assert denied.visibility == "none"
            async with child_runtime.factory() as uow:
                assert (
                    await child_runtime.runtime.memory_queries.read_authorized_body_in_uow(
                        uow, denied, now=child_runtime.clock.now()
                    )
                    is None
                )
                await uow.rollback()


@pytest.mark.asyncio
async def test_future_none_carries_exact_time_boundary_and_child_working_is_none(child_runtime):
    _make_current_owner(child_runtime)
    memory_id = _ordinary_record(child_runtime, child_runtime.guardian_id, future=True)
    decision = await _decision(child_runtime, memory_id)
    assert decision.visibility == "none"
    assert decision.next_change_at == child_runtime.clock.now() + timedelta(seconds=10)
    child_working = _ordinary_record(child_runtime, child_runtime.child_id, kind="working")
    with _statements(child_runtime) as statements:
        assert (await _decision(child_runtime, child_working)).visibility == "none"
    assert not any("content_json" in statement for statement in statements)


@pytest.mark.asyncio
async def test_owner_outside_child_audience_is_opaque_current_but_child_policy_is_body(
    child_runtime,
):
    _make_current_owner(child_runtime)
    memory_id = await _approve(child_runtime)
    policy_id = await _approve(child_runtime, kind="policy")
    with child_runtime.engine.begin() as db:
        db.exec_driver_sql(
            "UPDATE subjects SET profile_class='adult' WHERE id=?",
            (str(child_runtime.guardian_id),),
        )
    owner = _add_actor(child_runtime, "owner")
    with child_runtime.engine.begin() as db:
        db.exec_driver_sql("UPDATE current_owner_authority SET subject_id=?", (str(owner),))
    decision = await _decision(child_runtime, memory_id, actor_id=owner)
    assert decision.visibility == "opaque"
    assert decision.consent.state == "current"
    assert (await _decision(child_runtime, policy_id, actor_id=owner)).visibility == "body"
    # A fabricated valid body snapshot still has to pass the actual audience gate.
    with _statements(child_runtime) as statements:
        async with child_runtime.factory() as uow:
            assert (
                await child_runtime.runtime.memory_queries.read_authorized_body_in_uow(
                    uow, replace(decision, visibility="body"), now=child_runtime.clock.now()
                )
                is None
            )
            await uow.rollback()
    assert not any("content_json" in statement for statement in statements)


@pytest.mark.asyncio
async def test_child_fixed_stale_authority_never_calls_consent_for_time(child_runtime, monkeypatch):
    _make_current_owner(child_runtime)
    memory_id = await _approve(child_runtime)
    with child_runtime.engine.begin() as db:
        db.exec_driver_sql(
            "UPDATE subjects SET authority_generation=2 WHERE id=?", (str(child_runtime.child_id),)
        )

    async def forbidden(*args):
        raise AssertionError("fixed authority failure must not call consent")

    monkeypatch.setattr(child_runtime.consents, "assess_current_in_uow", forbidden)
    decision = await _decision(child_runtime, memory_id)
    assert decision.visibility == "opaque"
    assert decision.consent.reason == "stale_child_binding"
    assert decision.next_change_at is None


def _resign_receipt(harness, *, created_at, expires_at, granted=True, corrupt=False):
    from tuntun_core.domain.profile import ConsentPurpose
    from tuntun_core.services.identity.consent import _subject_consent_receipt_fields
    from tuntun_core.services.identity.runtime import HmacReceiptSigner

    from tests.identity_support import task1_test_identity_keys

    keys = task1_test_identity_keys()
    signer = HmacReceiptSigner(keys.receipt.root_key, key_id=keys.receipt.key_id)
    key_id, signature = signer.sign_fields(
        "subject_consent_receipt",
        _subject_consent_receipt_fields(
            household_id=harness.household_id,
            subject_id=harness.child_id,
            purpose=ConsentPurpose.CHILD_DURABLE_MEMORY,
            actor_id=harness.guardian_id,
            guardian_id=harness.guardian_id,
            guardian_generation=1,
            granted=granted,
            policy_version="phase1-v1",
            disclosure_version="phase1-disclosure-v1",
            created_at=created_at,
            expires_at=expires_at,
        ),
    )
    with harness.engine.begin() as db:
        db.exec_driver_sql(
            "UPDATE consent_receipts SET created_at=?,expires_at=?,granted=?,"
            "commitment_key_id=?,receipt_hmac=? WHERE id=?",
            (
                utc_storage(created_at),
                None if expires_at is None else utc_storage(expires_at),
                int(granted),
                key_id,
                b"x" * 32 if corrupt else signature,
                str(harness.current_consent_id),
            ),
        )


@pytest.mark.asyncio
async def test_future_consent_opaque_keeps_authenticated_boundary_and_faults_raise(child_runtime):
    from tuntun_core.services.identity.consent import ConsentDenied

    _make_current_owner(child_runtime)
    memory_id = await _approve(child_runtime)
    now = child_runtime.clock.now()
    future = now + timedelta(seconds=10)
    for corrupt in (False, True):
        _resign_receipt(
            child_runtime, created_at=future, expires_at=future + timedelta(days=1), corrupt=corrupt
        )
        with _statements(child_runtime) as statements:
            if corrupt:
                with pytest.raises(ConsentDenied, match="consent_receipt_hmac_invalid"):
                    await _decision(child_runtime, memory_id)
            else:
                decision = await _decision(child_runtime, memory_id)
                assert decision.visibility == "opaque"
                assert decision.consent.reason == "current_child_consent_required"
                assert decision.consent.receipt_id is None
                assert decision.next_change_at == future
                async with child_runtime.factory() as uow:
                    assert (
                        await child_runtime.runtime.memory_queries.read_authorized_body_in_uow(
                            uow, decision, now=now
                        )
                        is None
                    )
                    await uow.rollback()
        assert not any("content_json" in statement for statement in statements)


@pytest.mark.asyncio
async def test_retained_expired_child_record_keeps_body_only_for_browser(child_runtime):
    _make_current_owner(child_runtime)
    memory_id = await _approve(child_runtime, kind="episodic")
    initial = await _decision(child_runtime, memory_id)
    assert initial.metadata.valid_until is not None
    now = initial.metadata.valid_until
    assert now < initial.consent.receipt_expires_at
    for purpose in ("owner_browser", "recall", "profile_export", "single_export"):
        decision = await _decision(child_runtime, memory_id, purpose=purpose, now=now)
        assert decision.visibility == ("body" if purpose == "owner_browser" else "none")
        with _statements(child_runtime) as statements:
            async with child_runtime.factory() as uow:
                body = await child_runtime.runtime.memory_queries.read_authorized_body_in_uow(
                    uow, decision, now=now
                )
                await uow.rollback()
        assert (body is not None) == (purpose == "owner_browser")
        assert sum("content_json" in statement for statement in statements) == int(
            purpose == "owner_browser"
        )


@pytest.mark.asyncio
async def test_public_boundaries_reject_constructed_invalid_values_before_sql(child_runtime):
    from dataclasses import fields

    from tuntun_core.adapters.sqlcipher.memory_projection import MemoryConsentAssessment

    _make_current_owner(child_runtime)
    memory_id = await _approve(child_runtime)
    decision = await _decision(child_runtime, memory_id)

    def constructed(value, **changes):
        result = object.__new__(type(value))
        for field in fields(value):
            object.__setattr__(
                result, field.name, changes.get(field.name, getattr(value, field.name))
            )
        return result

    invalid_metadata = [
        constructed(decision.metadata, version=True),
        constructed(decision.metadata, version=2**53),
        constructed(
            decision.metadata,
            child_authority=decision.metadata.child_authority.model_copy(
                update={"guardian_generation": True}
            ),
        ),
    ]
    invalid_snapshots = [
        constructed(decision, visibility="body", current_owner_generation=True),
        constructed(decision, consent=constructed(decision.consent, state="blocked")),
        constructed(decision, metadata=invalid_metadata[0]),
    ]
    context = MemoryReadContext.model_construct(
        household_id=str(child_runtime.household_id), actor_subject_id=child_runtime.guardian_id
    )
    with _statements(child_runtime) as statements:
        async with child_runtime.factory() as uow:
            for invalid in invalid_metadata:
                with pytest.raises((TypeError, ValueError)):
                    await child_runtime.runtime.memory_queries.authorize_metadata_in_uow(
                        uow,
                        invalid,
                        decision.context,
                        purpose="owner_browser",
                        now=child_runtime.clock.now(),
                    )
            with pytest.raises((TypeError, ValueError)):
                await child_runtime.runtime.memory_queries.authorize_metadata_in_uow(
                    uow,
                    decision.metadata,
                    context,
                    purpose="owner_browser",
                    now=child_runtime.clock.now(),
                )
            for invalid in invalid_snapshots:
                with pytest.raises((TypeError, ValueError)):
                    await child_runtime.runtime.memory_queries.read_authorized_body_in_uow(
                        uow, invalid, now=child_runtime.clock.now()
                    )
            await uow.rollback()
    assert statements == []
    for state, reason, receipt_id, expires in (
        ("current", "verified_child_authority", None, None),
        ("blocked", "stale_child_binding", child_runtime.current_consent_id, None),
        ("unavailable", "no_applicable_summary_source", None, child_runtime.clock.now()),
        ("unavailable", "verified_child_authority", None, None),
    ):
        with pytest.raises((TypeError, ValueError)):
            MemoryConsentAssessment(state, reason, receipt_id, expires)


@pytest.mark.asyncio
async def test_owner_child_denial_matrix_is_body_free(child_runtime):
    _make_current_owner(child_runtime)
    memory_id = await _approve(child_runtime, kind="policy")
    initial = await _decision(child_runtime, memory_id)
    child_class = initial.metadata.child_authority.child_profile_class
    cases = (
        ("guardian_generation=2", "opaque", "stale_child_binding"),
        ("authority_generation=2", "opaque", "stale_child_binding"),
        (
            "profile_class='adult',guardian_id=NULL,guardian_generation=0",
            "opaque",
            "stale_child_binding",
        ),
        ("active=0", "none", "not_visible"),
    )
    for sql, visibility, reason in cases:
        with child_runtime.engine.begin() as db:
            db.exec_driver_sql(
                f"UPDATE subjects SET {sql} WHERE id=?", (str(child_runtime.child_id),)
            )
        with _statements(child_runtime) as statements:
            decision = await _decision(child_runtime, memory_id)
            assert decision.visibility == visibility
            assert decision.consent.reason == reason
            async with child_runtime.factory() as uow:
                assert (
                    await child_runtime.runtime.memory_queries.read_authorized_body_in_uow(
                        uow, decision, now=child_runtime.clock.now()
                    )
                    is None
                )
                await uow.rollback()
        assert not any("content_json" in statement for statement in statements)
        with child_runtime.engine.begin() as db:
            db.exec_driver_sql(
                "UPDATE subjects SET profile_class=?,guardian_id=?,guardian_generation=1,"
                "authority_generation=1,active=1 WHERE id=?",
                (child_class, str(child_runtime.guardian_id), str(child_runtime.child_id)),
            )
    legacy = _ordinary_record(child_runtime, child_runtime.child_id, audience="subject_private")
    assert (await _decision(child_runtime, legacy)).consent.reason == "invalid_child_audience"
    expiry = initial.consent.receipt_expires_at
    with _statements(child_runtime) as statements:
        decision = await _decision(child_runtime, memory_id, now=expiry)
        assert decision.visibility == "opaque"
        assert decision.consent.reason == "current_child_consent_required"
        assert decision.next_change_at is None
    assert not any("content_json" in statement for statement in statements)


@pytest.mark.asyncio
async def test_owner_requires_typed_assessment_without_denial_fallback(child_runtime, monkeypatch):
    from tuntun_core.domain.profile import ConsentPurpose
    from tuntun_core.services.identity.consent import ConsentCurrentAssessment, ConsentDenied

    _make_current_owner(child_runtime)
    memory_id = await _approve(child_runtime)
    async with child_runtime.factory() as uow:
        assessment = await child_runtime.consents.assess_current_in_uow(
            uow,
            child_runtime.child_id,
            ConsentPurpose.CHILD_DURABLE_MEMORY,
            child_runtime.clock.now(),
        )
        await uow.rollback()
    overflow = object.__new__(ConsentCurrentAssessment)
    object.__setattr__(
        overflow,
        "current_receipt",
        assessment.current_receipt.model_copy(update={"guardian_generation": 2**53}),
    )
    object.__setattr__(overflow, "denial_reason", None)
    object.__setattr__(overflow, "next_change_at", assessment.next_change_at)
    broken = ConsentCurrentAssessment(None, "current_consent_required", None)
    object.__setattr__(broken, "denial_reason", "unexpected")

    async def invalid(*args):
        return broken

    async def denial(*args):
        raise ConsentDenied("current_consent_required")

    async def overflow_result(*args):
        return overflow

    for method, error in (
        (None, PermissionError),
        (invalid, ValueError),
        (denial, ConsentDenied),
        (overflow_result, ValueError),
    ):
        monkeypatch.setattr(child_runtime.consents, "assess_current_in_uow", method)
        with _statements(child_runtime) as statements, pytest.raises(error):
            await _decision(child_runtime, memory_id)
        assert not any("content_json" in statement for statement in statements)


@pytest.mark.asyncio
@pytest.mark.parametrize("shape", ("guest", "unknown", "adult_guardian", "adult_generation"))
async def test_owner_rejects_malformed_active_target_before_any_body(child_runtime, shape):
    _make_current_owner(child_runtime)
    adult = _add_actor(child_runtime, "adult")
    memory_id = _ordinary_record(child_runtime, adult, audience="household_adults")
    policy_id = _ordinary_record(child_runtime, adult, kind="policy")
    sql, values = {
        "guest": ("profile_class=?", ("guest",)),
        "unknown": ("profile_class=?", ("unsupported",)),
        "adult_guardian": (
            "guardian_id=?,guardian_generation=1",
            (str(child_runtime.guardian_id),),
        ),
        "adult_generation": ("guardian_generation=1", ()),
    }[shape]
    with child_runtime.engine.begin() as db:
        # Persist deliberately malformed scalar metadata to exercise read admission.
        db.exec_driver_sql("PRAGMA ignore_check_constraints=ON")
        db.exec_driver_sql(f"UPDATE subjects SET {sql} WHERE id=?", (*values, str(adult)))
    for target_id in (memory_id, policy_id):
        with _statements(child_runtime) as statements, pytest.raises((TypeError, ValueError)):
            decision = await _decision(child_runtime, target_id)
            async with child_runtime.factory() as uow:
                await child_runtime.runtime.memory_queries.read_authorized_body_in_uow(
                    uow, decision, now=child_runtime.clock.now()
                )
                await uow.rollback()
        assert not any("content_json" in statement for statement in statements)
