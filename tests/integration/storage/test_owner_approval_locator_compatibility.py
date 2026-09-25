from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from uuid import uuid4

import pytest
from sqlalchemy import event
from tuntun_core.adapters.sqlcipher import memory_approval_locators as locator_module
from tuntun_core.adapters.sqlcipher.owner_approval_tokens import (
    ApprovalHandleTarget,
    OwnerApprovalTokenCipher,
)
from tuntun_core.api.memory_action_mapper import MemoryApproveIntent, MemoryRejectIntent
from tuntun_core.api.owner_auth import OwnerRequestContext
from tuntun_core.services.actions.approval_evidence import ApprovalRequestKey
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage

from tests.integration.storage import test_child_trial_consent as consent_support
from tests.integration.storage import test_owner_memory_mutations as memory_support

_DEFAULT_TARGET = object()


def _approval_cipher(harness, *, root=None, key_id=None, household_id=None):
    material = harness.keys.action_parameters
    return OwnerApprovalTokenCipher(
        material.root_key if root is None else root,
        source_key_id=material.key_id if key_id is None else key_id,
        household_id=(
            harness.context.principal.household_id if household_id is None else household_id
        ),
    )


def _proposal_expiry(harness):
    with harness.database.engine.connect() as connection:
        value = connection.exec_driver_sql(
            "SELECT expires_at FROM memory_proposals WHERE proposal_id=?",
            (str(harness.proposal_id),),
        ).scalar_one()
    return parse_utc_storage(str(value))


def _approval_token(
    harness,
    *,
    context=None,
    codec=None,
    namespace="memory",
    target_id=_DEFAULT_TARGET,
    pending_at_issuance=True,
    expires_at=None,
):
    supplied_context = harness.context if context is None else context
    supplied_codec = _approval_cipher(harness) if codec is None else codec
    principal = supplied_context.principal
    expiry = (
        min(
            harness.clock.now() + timedelta(minutes=5),
            principal.idle_expires_at,
            principal.absolute_expires_at,
            _proposal_expiry(harness),
        )
        if expires_at is None
        else expires_at
    )
    return supplied_codec.seal_request(
        supplied_context,
        ApprovalHandleTarget(
            ApprovalRequestKey(namespace, harness.proposal_id, 1),
            harness.child_id if target_id is _DEFAULT_TARGET else target_id,
            pending_at_issuance,
            expiry,
        ),
    )


async def _prepare_with_token(harness, token, intent_type=MemoryApproveIntent, *, context=None):
    intent = intent_type(approval_id=token, confirmed=True)
    return await harness.owner.mutations.prepare(
        harness.context if context is None else context,
        intent,
        uuid4(),
    )


async def _resolve_with_rollback(harness, token):
    async with harness.factory() as uow:
        try:
            return await harness.owner.memory_approvals.resolve_in_uow(uow, harness.context, token)
        finally:
            await uow.rollback()


@pytest.mark.asyncio
@pytest.mark.parametrize("intent_type", (MemoryApproveIntent, MemoryRejectIntent))
async def test_real_builder_prepares_pending_child_from_stateless_token(
    migrated_database, intent_type
):
    """Behavioral RED: the frozen resolver currently treats this as a legacy digest."""
    async with memory_support._owner_memory_runtime(migrated_database) as harness:
        token_expiry = harness.clock.now() + timedelta(minutes=2)
        token = _approval_token(harness, expires_at=token_expiry)
        prepared = await _prepare_with_token(harness, token, intent_type)

        assert prepared.prepared_review.approval_id == token
        assert prepared.prepared_review.child_profile_id == harness.child_id
        assert prepared.prepared_review.content.value == "brief"
        assert prepared.proposal.required_assurance == "passkey_verified"
        assert prepared.proposal.draft.proposal_id_ref == harness.proposal_id
        assert prepared.proposal.draft.subject_id == harness.child_id
        assert prepared.proposal.draft.expires_at == token_expiry


@pytest.mark.asyncio
async def test_legacy_issued_locator_remains_supported(migrated_database):
    async with memory_support._owner_memory_runtime(migrated_database) as harness:
        handle = await harness.owner.memory_approvals.issue(harness.context, harness.proposal_id)
        prepared = await _prepare_with_token(harness, handle)

        assert handle.startswith("appr_") and not handle.startswith("appr_r1_")
        assert prepared.prepared_review.approval_id == handle
        assert prepared.prepared_review.content.value == "brief"


@pytest.mark.asyncio
async def test_authenticated_wrong_target_fails_before_profile_guardian_or_body_load(
    migrated_database, monkeypatch
):
    async with memory_support._owner_memory_runtime(migrated_database) as harness:
        calls = []
        body_selects = []
        original_profile = locator_module._load_exact_scoped_profile
        original_guardian = locator_module._load_current_active_guardian
        original_row = locator_module._proposal_row

        async def profile(*args, **kwargs):
            calls.append("profile")
            return await original_profile(*args, **kwargs)

        async def guardian(*args, **kwargs):
            calls.append("guardian")
            return await original_guardian(*args, **kwargs)

        def proposal_row(*args, **kwargs):
            calls.append("body")
            return original_row(*args, **kwargs)

        def observe(_connection, _cursor, statement, _parameters, _context, _many):
            sql = " ".join(statement.lower().split())
            if (
                sql.startswith("select")
                and "from memory_proposals" in sql
                and ("content_json" in sql or "claim_commitment_json" in sql)
            ):
                body_selects.append(sql)

        monkeypatch.setattr(locator_module, "_load_exact_scoped_profile", profile)
        monkeypatch.setattr(locator_module, "_load_current_active_guardian", guardian)
        monkeypatch.setattr(locator_module, "_proposal_row", proposal_row)
        event.listen(harness.database.engine, "before_cursor_execute", observe)
        try:
            with pytest.raises(PermissionError):
                await _prepare_with_token(harness, _approval_token(harness, target_id=uuid4()))
            assert calls == [] and body_selects == []

            prepared = await _prepare_with_token(harness, _approval_token(harness))
            assert prepared.prepared_review.child_profile_id == harness.child_id
            assert calls[:3] == ["profile", "guardian", "body"]
            assert body_selects
        finally:
            event.remove(harness.database.engine, "before_cursor_execute", observe)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "substitution",
    (
        "wrong_key",
        "wrong_key_id",
        "wrong_household",
        "wrong_owner",
        "wrong_session",
        "wrong_owner_generation",
        "wrong_profile_version",
        "wrong_session_version",
        "action_namespace",
        "absent_target",
        "history_at_issuance",
    ),
)
async def test_stateless_token_scope_and_shape_substitutions_fail(migrated_database, substitution):
    async with memory_support._owner_memory_runtime(migrated_database) as harness:
        original = harness.context
        principal = original.principal
        token_context = original
        codec = _approval_cipher(harness)
        namespace = "memory"
        target_id = harness.child_id
        pending = True

        if substitution == "wrong_key":
            codec = _approval_cipher(harness, root=bytes(reversed(range(32))))
        elif substitution == "wrong_key_id":
            codec = _approval_cipher(harness, key_id="other-approval-key-v1")
        elif substitution == "wrong_household":
            household_id = uuid4()
            token_context = OwnerRequestContext(
                principal=principal.model_copy(update={"household_id": household_id})
            )
            codec = _approval_cipher(harness, household_id=household_id)
        elif substitution == "wrong_owner":
            token_context = OwnerRequestContext(
                principal=principal.model_copy(update={"subject_id": uuid4()})
            )
        elif substitution == "wrong_session":
            token_context = OwnerRequestContext(
                principal=principal.model_copy(update={"admin_session_id": uuid4()})
            )
        elif substitution == "wrong_owner_generation":
            token_context = OwnerRequestContext(
                principal=principal.model_copy(
                    update={"owner_generation": principal.owner_generation + 1}
                )
            )
        elif substitution == "wrong_profile_version":
            token_context = OwnerRequestContext(
                principal=principal.model_copy(
                    update={"profile_version": principal.profile_version + 1}
                )
            )
        elif substitution == "wrong_session_version":
            token_context = OwnerRequestContext(
                principal=principal.model_copy(
                    update={"session_version": principal.session_version + 1}
                )
            )
        elif substitution == "action_namespace":
            namespace = "action"
        elif substitution == "absent_target":
            target_id = None
        else:
            pending = False

        token = _approval_token(
            harness,
            context=token_context,
            codec=codec,
            namespace=namespace,
            target_id=target_id,
            pending_at_issuance=pending,
        )
        with pytest.raises(PermissionError):
            await _prepare_with_token(harness, token)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "change",
    (
        "approved",
        "rejected",
        "expired",
        "missing_captured_authority",
        "revoked_consent",
        "guardian_changed",
        "session_revoked",
    ),
)
async def test_current_source_and_authority_changes_deny_old_valid_token(migrated_database, change):
    async with memory_support._owner_memory_runtime(migrated_database) as harness:
        token = _approval_token(harness)

        if change in {"approved", "rejected"}:
            intent_type = MemoryApproveIntent if change == "approved" else MemoryRejectIntent
            legacy_intent, key, prepared = await memory_support._prepare(
                harness, intent_type=intent_type
            )
            grant = await memory_support._verify(harness, prepared, key)
            await harness.owner.mutations.execute(
                harness.context, legacy_intent, key, grant.step_up_grant_id
            )
        elif change == "revoked_consent":
            command = consent_support._runtime_revoke_command(
                harness.keys,
                household_id=harness.context.principal.household_id,
                guardian_id=harness.context.principal.subject_id,
                child_id=harness.child_id,
                current=harness.consent,
            )
            revoked = await harness.identity.identity_services.consents.revoke(
                command, consent_support._runtime_auth(command, harness.clock.now())
            )
            assert revoked.granted is False
        else:
            with harness.database.engine.begin() as connection:
                if change == "expired":
                    connection.exec_driver_sql(
                        "UPDATE memory_proposals SET status='expired',decided_at=?,"
                        "decided_by_subject_id=? WHERE proposal_id=?",
                        (
                            utc_storage(harness.clock.now()),
                            str(harness.context.principal.subject_id),
                            str(harness.proposal_id),
                        ),
                    )
                elif change == "missing_captured_authority":
                    connection.exec_driver_sql(
                        "DELETE FROM memory_proposal_child_authorities WHERE proposal_id=?",
                        (str(harness.proposal_id),),
                    )
                elif change == "guardian_changed":
                    other = uuid4()
                    memory_support._insert_lifecycle_subject(
                        connection,
                        household_id=harness.context.principal.household_id,
                        subject_id=other,
                    )
                    connection.exec_driver_sql(
                        "UPDATE subjects SET guardian_id=?,guardian_generation="
                        "guardian_generation+1 WHERE id=?",
                        (str(other), str(harness.child_id)),
                    )
                else:
                    connection.exec_driver_sql(
                        "UPDATE admin_sessions SET revoked_at=? WHERE id=?",
                        (
                            utc_storage(harness.clock.now()),
                            str(harness.context.principal.admin_session_id),
                        ),
                    )

        with pytest.raises((PermissionError, KeyError)):
            await _prepare_with_token(harness, token)


@pytest.mark.asyncio
async def test_non_guardian_owner_and_other_adult_gain_no_decision_authority(migrated_database):
    async with memory_support._owner_memory_runtime(migrated_database) as harness:
        original_owner_token = _approval_token(harness)
        other_adult = uuid4()
        with harness.database.engine.begin() as connection:
            memory_support._insert_lifecycle_subject(
                connection,
                household_id=harness.context.principal.household_id,
                subject_id=other_adult,
            )
            connection.exec_driver_sql(
                "UPDATE subjects SET guardian_id=?,guardian_generation="
                "guardian_generation+1 WHERE id=?",
                (str(other_adult), str(harness.child_id)),
            )

        with pytest.raises(PermissionError):
            await _prepare_with_token(harness, original_owner_token)

        other_context = replace(
            harness.context,
            principal=harness.context.principal.model_copy(update={"subject_id": other_adult}),
        )
        other_token = _approval_token(harness, context=other_context)
        with pytest.raises(PermissionError):
            await _prepare_with_token(harness, other_token, context=other_context)


@pytest.mark.asyncio
async def test_direct_new_token_resolution_writes_no_locator_or_approval_evidence(
    migrated_database,
):
    async with memory_support._owner_memory_runtime(migrated_database) as harness:
        tracked_tables = (
            "child_memory_approval_locators",
            "memory_approval_request_evidence",
            "memory_approval_event_evidence",
            "action_approval_request_evidence",
            "action_approval_event_evidence",
        )
        statements = []

        def observe(_connection, _cursor, statement, _parameters, _context, _many):
            normalized = " ".join(statement.lower().split())
            if any(table in normalized for table in tracked_tables):
                statements.append(normalized)

        event.listen(harness.database.engine, "before_cursor_execute", observe)
        try:
            legacy = await harness.owner.memory_approvals.issue(
                harness.context, harness.proposal_id
            )
            assert legacy.startswith("appr_")
            assert any(
                item.startswith("insert into child_memory_approval_locators") for item in statements
            )

            with harness.database.engine.connect() as connection:
                for table in tracked_tables[1:]:
                    connection.exec_driver_sql(f"SELECT count(*) FROM {table}").scalar_one()
            for table in tracked_tables[1:]:
                assert any(item == f"select count(*) from {table}" for item in statements)

            statements.clear()

            current = await _resolve_with_rollback(harness, _approval_token(harness))
            assert current.proposal.proposal_id == harness.proposal_id
            assert statements == []
        finally:
            event.remove(harness.database.engine, "before_cursor_execute", observe)


@pytest.mark.asyncio
async def test_new_token_preparation_never_issues_or_touches_legacy_locator_rows(
    migrated_database, monkeypatch
):
    async with memory_support._owner_memory_runtime(migrated_database) as harness:
        locator_statements = []
        evidence_statements = []

        def observe(_connection, _cursor, statement, _parameters, _context, _many):
            normalized = " ".join(statement.lower().split())
            if "child_memory_approval_locators" in normalized:
                locator_statements.append(normalized)
            if "approval_request_evidence" in normalized or "approval_event_evidence" in normalized:
                evidence_statements.append(normalized)

        event.listen(harness.database.engine, "before_cursor_execute", observe)
        try:

            async def issue_forbidden(*_args, **_kwargs):
                raise AssertionError("stateless resolution must not issue a legacy locator")

            monkeypatch.setattr(harness.owner.memory_approvals, "issue", issue_forbidden)
            prepared = await _prepare_with_token(harness, _approval_token(harness))
            assert prepared.prepared_review.content.value == "brief"
            assert locator_statements == []
            assert any(
                statement.startswith("insert into action_approval_request_evidence")
                for statement in evidence_statements
            )
        finally:
            event.remove(harness.database.engine, "before_cursor_execute", observe)


@pytest.mark.asyncio
async def test_malformed_new_prefix_never_falls_back_to_legacy_lookup(migrated_database):
    async with memory_support._owner_memory_runtime(migrated_database) as harness:
        statements = []

        def observe(_connection, _cursor, statement, _parameters, _context, _many):
            if "child_memory_approval_locators" in statement.lower():
                statements.append(statement)

        event.listen(harness.database.engine, "before_cursor_execute", observe)
        try:
            malformed = "appr_r1_" + "A" * 106
            with pytest.raises(PermissionError):
                await _prepare_with_token(harness, malformed)
        finally:
            event.remove(harness.database.engine, "before_cursor_execute", observe)
        assert statements == []


@pytest.mark.asyncio
async def test_direct_resolver_rechecks_expiry_after_awaited_admission(
    migrated_database, monkeypatch
):
    async with memory_support._owner_memory_runtime(migrated_database) as harness:
        current = [harness.clock.now()]
        monkeypatch.setattr(harness.clock, "now", lambda: current[0])
        expiry = current[0] + timedelta(seconds=1)
        token = _approval_token(harness, expires_at=expiry)

        admitted = await _resolve_with_rollback(harness, token)
        assert admitted.proposal.proposal_id == harness.proposal_id
        assert admitted.locator_expires_at == expiry

        original_profile = locator_module._load_exact_scoped_profile

        async def delayed_profile(*args, **kwargs):
            result = await original_profile(*args, **kwargs)
            current[0] = expiry
            return result

        monkeypatch.setattr(locator_module, "_load_exact_scoped_profile", delayed_profile)
        with pytest.raises(PermissionError):
            await _resolve_with_rollback(harness, token)
