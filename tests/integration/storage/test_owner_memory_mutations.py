from __future__ import annotations

import base64
import json
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import timedelta
from typing import Any
from uuid import uuid4

import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from sqlalchemy import event
from tuntun_contracts.actions import MemoryActionDraft
from tuntun_contracts.base import Sensitivity, canonical_bytes
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.provider import RouteAuthorization
from tuntun_core.adapters.sqlcipher.cloud_activation_evidence import (
    SqlCloudActivationEvidenceStore,
)
from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
from tuntun_core.api.auth_dtos import (
    BoundActionRequest,
    BoundPasskeyAssertionRequest,
    PinChallengeRequest,
    PreparedMutationConfirmationRequest,
)
from tuntun_core.api.memory_action_mapper import (
    MemoryApproveIntent,
    MemoryEditApproveIntent,
    MemoryRejectIntent,
)
from tuntun_core.api.owner_auth import OwnerRequestContext
from tuntun_core.bootstrap.action_memory import (
    build_sqlcipher_action_memory_runtime,
    build_sqlcipher_lifecycle_external_action_provider,
    install_lifecycle_external_action_provider,
)
from tuntun_core.bootstrap.container import (
    build_task1_identity_container,
)
from tuntun_core.bootstrap.owner_mutations import build_owner_profile_mutation_runtime
from tuntun_core.bootstrap.owner_provider_budget_sources import (
    OwnerProviderBudgetReadSources,
)
from tuntun_core.domain.profile import ConsentPurpose
from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty
from tuntun_core.services.budget.catalog import PriceCatalog
from tuntun_core.services.budget.evidence import BudgetEvidenceService
from tuntun_core.services.providers.defaults import ProviderDefaultsDocumentV1
from tuntun_core.services.providers.output_pipeline import OutputContext, ValidatedAssistantOutput
from tuntun_core.services.providers.output_validator import AssistantTurn
from tuntun_core.services.providers.response_receipts import VerifiedProviderResponseReceipt
from tuntun_core.services.providers.review import RuntimeProviderIdentity
from tuntun_core.services.storage_time import utc_storage

from tests.identity_support import (
    build_test_task1_accounting_factory,
    task1_test_identity_keys,
)
from tests.integration.data_lifecycle.test_export_delete import (
    _CompletingManagedBackupCatalog,
    _insert_lifecycle_subject,
    _profile_export_verifier,
    _profile_export_writer,
)
from tests.integration.storage import test_child_trial_consent as consent_support
from tests.integration.storage import test_production_owner_passkeys as passkeys
from tests.integration.storage.test_owner_profile_mutations import Clock
from tests.owner_privacy_read_support import disabled_owner_privacy_read_bundles
from tests.unit.api.test_owner_reachy_access_sources import sources as _reachy_access_sources


@dataclass
class OwnerMemoryHarness:
    database: Any
    private_key: Any
    context: Any
    child_id: Any
    keys: Any
    clock: Any
    factory: Any
    identity: Any
    actions: Any
    owner: Any
    consent: Any
    proposal_id: Any
    sign_count: int = 0


class _UnavailableRuntimeIdentities:
    def require_current(self, provider: str) -> RuntimeProviderIdentity:
        del provider
        raise RuntimeError("synthetic runtime identity unavailable")


def _provider_budget_sources() -> OwnerProviderBudgetReadSources:
    return OwnerProviderBudgetReadSources(
        provider_defaults=ProviderDefaultsDocumentV1.model_validate(
            {
                "schema_version": "tuntun.provider-defaults.v1",
                "budget": {
                    "timezone": "Asia/Singapore",
                    "soft_limit_micros_sgd": 100_000_000,
                    "hard_limit_micros_sgd": 150_000_000,
                    "reservation_expiry_seconds": 300,
                },
                "providers": {
                    "openai": {
                        "sdk_retries": 0,
                        "telemetry_enabled": False,
                        "dedicated_project_required": True,
                        "provider_hard_limit": {
                            "currency": "USD",
                            "interval": "provider_month",
                            "maximum_threshold_micros_usd": 100_000_000,
                            "enforcement_status": "enforcing",
                            "runtime_admin_key_forbidden": True,
                        },
                    },
                    "qwen": None,
                },
            },
            strict=True,
        ),
        price_catalog=PriceCatalog(prices=(), fx=None),
        runtime_identities=_UnavailableRuntimeIdentities(),
        activation_evidence=object.__new__(SqlCloudActivationEvidenceStore),
    )


@asynccontextmanager
async def _owner_memory_runtime(database, profile_class="k2"):
    private_key = ec.generate_private_key(ec.SECP256R1())
    household_id, owner_id = passkeys._seed_owner_and_passkey(database.engine, private_key)
    principal = passkeys._principal(household_id, owner_id)
    context = OwnerRequestContext(principal=principal)
    passkeys._seed_admin_session(database.engine, principal)
    passkeys._seed_webauthn_session_authority(database.engine, principal)
    child_id = uuid4()
    keys, clock = task1_test_identity_keys(), Clock()
    with database.engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE subjects SET encrypted_display_label=? WHERE id=?",
            (
                ProfileCrypto(keys.profile.root_key, key_id=keys.profile.key_id).seal_display_label(
                    household_id, owner_id, 1, "Owner"
                ),
                str(owner_id),
            ),
        )
        _insert_lifecycle_subject(
            connection,
            household_id=household_id,
            subject_id=child_id,
            profile_class=profile_class,
            guardian_id=owner_id,
            guardian_generation=1,
            authority_generation=1,
            version=1,
        )
    factory, budget_guard = build_test_task1_accounting_factory(database.engine, clock, keys)
    try:
        identity = build_task1_identity_container(
            factory,
            clock,
            keys,
            budget_guard=budget_guard,
            action_authorities_installed=True,
        )
        actions = build_sqlcipher_action_memory_runtime(
            factory,
            clock,
            keys,
            identity_services=identity.identity_services,
            budget_evidence=BudgetEvidenceService(bytes(range(32)), "budget-evidence-v1", clock),
        )
        command = consent_support._runtime_grant_command(
            keys,
            household_id=household_id,
            guardian_id=owner_id,
            child_id=child_id,
            purpose=ConsentPurpose.CHILD_DURABLE_MEMORY,
        )
        consent = await identity.identity_services.consents.grant(
            command,
            consent_support._runtime_auth(command, clock.now()),
        )
        assert (
            await identity.identity_services.consents.require_current(
                child_id, ConsentPurpose.CHILD_DURABLE_MEMORY, clock.now()
            )
            == consent
        )
        lifecycle = build_sqlcipher_lifecycle_external_action_provider(
            factory,
            clock,
            keys,
            budget_guard=budget_guard,
            receipts=actions.action_receipts,
            action_results=actions.action_results,
            memory_queries=actions.memory_queries,
            subject_revocations=identity.subject_revocation_cascade,
            backups=_CompletingManagedBackupCatalog(),
            profile_export_verifier=_profile_export_verifier(),
            profile_export_writer=_profile_export_writer(database.path.parent),
        )
        install_lifecycle_external_action_provider(actions.action_provider_registry, lifecycle)
        privacy_sources = disabled_owner_privacy_read_bundles(
            factory=factory,
            clock=clock,
            boundary=_reachy_access_sources(privacy_authority=None).boundary,
        )
        owner = build_owner_profile_mutation_runtime(
            household_id=household_id,
            async_uow_factory=factory,
            clock=clock,
            keys=keys,
            action_memory=actions,
            authentication=identity.identity_services.authentication,
            relying_party=WebAuthnRelyingParty(
                rp_id=passkeys._RP_ID, origin=passkeys._ORIGIN, rp_name="Tuntun"
            ),
            provider_budget_read_sources=_provider_budget_sources(),
            reachy_access_read_sources=privacy_sources.reachy_access,
            offline_read_sources=privacy_sources.offline,
            privacy_read_sources=privacy_sources.privacy,
        )
        harness = OwnerMemoryHarness(
            database,
            private_key,
            context,
            child_id,
            keys,
            clock,
            factory,
            identity,
            actions,
            owner,
            consent,
            None,
        )
        harness.proposal_id = await _stage_preference(harness)
        with database.engine.connect() as connection:
            assert (
                connection.exec_driver_sql(
                    "SELECT count(*) FROM authentication_grants"
                ).scalar_one()
                == 0
            )
            assert (
                connection.exec_driver_sql("SELECT count(*) FROM memory_records").scalar_one() == 0
            )
        yield harness
    finally:
        await factory.aclose()


async def _stage_preference(harness):
    principal = harness.context.principal
    session_id, turn_id = uuid4(), uuid4()
    route = RouteAuthorization(
        authorization_id=uuid4(),
        request_id=uuid4(),
        attempt_id=uuid4(),
        purpose="cloud_reasoning",
        household_id=principal.household_id,
        subject_id=harness.child_id,
        session_id=session_id,
        turn_id=turn_id,
        provider="openai",
        model="gpt-5.6-sol",
        request_commitment=commit_private(
            harness.keys.action_parameters.root_key,
            harness.keys.action_parameters.key_id,
            "test.request",
            b"request",
        ),
        max_input_bytes=32000,
        max_input_units=8000,
        privacy_receipt_id=uuid4(),
        consent_receipt_ids=(harness.consent.id,),
        budget_reservation_id=uuid4(),
        maximum_sensitivity=Sensitivity.PERSONAL,
        expires_at=harness.clock.now() + timedelta(minutes=5),
    )
    turn = AssistantTurn.model_validate(
        {
            "answer_text": "Okay",
            "answer_language": "en",
            "memory_proposals": (
                {
                    "kind": "remember_preference",
                    "subject_ref": "subject:current",
                    "category": "voice",
                    "key": "detail",
                    "value": "brief",
                    "confidence_micros": 900000,
                    "reason": "asked",
                },
            ),
            "action_proposals": (),
            "uncertainty_micros": 100000,
        }
    )
    commitment = commit_private(
        harness.keys.receipt.root_key,
        harness.keys.receipt.key_id,
        "provider.response.assistant-turn.v1",
        canonical_bytes(turn),
    )
    receipt = harness.actions.provider_response_receipts._build_receipt(
        route, commitment, harness.clock.now()
    )
    raw = harness.database.engine.raw_connection()
    try:
        raw.execute("PRAGMA foreign_keys=OFF")
        raw.execute(
            "INSERT INTO provider_response_receipts "
            "(id,request_id,attempt_id,authorization_id,household_id,subject_id,session_id,"
            "turn_id,provider,model,output_schema_version,response_hmac_key_id,"
            "response_hmac_b64,receipt_hmac_key_id,receipt_hmac_b64,produced_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                str(receipt.receipt_id),
                str(receipt.request_id),
                str(receipt.attempt_id),
                str(receipt.authorization_id),
                str(receipt.household_id),
                str(receipt.subject_id),
                str(receipt.session_id),
                str(receipt.turn_id),
                receipt.provider,
                receipt.model,
                receipt.output_schema_version,
                receipt.response_commitment.key_id,
                receipt.response_commitment.value_b64,
                receipt.receipt_hmac_key_id,
                receipt.receipt_hmac_b64,
                utc_storage(receipt.produced_at),
            ),
        )
        raw.commit()
    finally:
        raw.close()
    staged = await harness.actions.proposal_stager.stage(
        ValidatedAssistantOutput(
            turn=turn, route=route, response_receipt=VerifiedProviderResponseReceipt(receipt)
        ),
        OutputContext(
            household_id=principal.household_id,
            subject_id=harness.child_id,
            session_id=session_id,
            turn_id=turn_id,
        ),
    )
    (proposal_id,) = staged.memory_proposal_ids
    return proposal_id


@pytest.mark.asyncio
async def test_owner_memory_preparation_routes_to_exact_child_review(migrated_database):
    async with _owner_memory_runtime(migrated_database) as harness:
        handle = await harness.owner.memory_approvals.issue(harness.context, harness.proposal_id)
        intent = MemoryApproveIntent(approval_id=handle, confirmed=True)
        prepared = await harness.owner.mutations.prepare(harness.context, intent, uuid4())
        assert prepared.prepared_review.content.value == "brief"


async def _prepare(harness, *, intent_type=MemoryApproveIntent, replacement_value=None):
    handle = await harness.owner.memory_approvals.issue(harness.context, harness.proposal_id)
    fields = {"approval_id": handle, "confirmed": True}
    if replacement_value is not None:
        fields["replacement_value"] = replacement_value
    intent = intent_type(**fields)
    idempotency_key = uuid4()
    prepared = await harness.owner.mutations.prepare(harness.context, intent, idempotency_key)
    return intent, idempotency_key, prepared


async def _verify(harness, prepared, idempotency_key):
    harness.sign_count += 1
    authentication = harness.owner.auth.step_up
    assert authentication is not None
    options = await authentication.create_passkey_options(
        BoundActionRequest(prepared_mutation_id=prepared.id, idempotency_key=idempotency_key),
        harness.context,
    )
    payload = json.loads(base64.b64decode(options.public_key_options_json_b64))
    return await authentication.verify_passkey_assertion(
        BoundPasskeyAssertionRequest(
            prepared_mutation_id=prepared.id,
            idempotency_key=idempotency_key,
            assertion=passkeys._assertion(
                private_key=harness.private_key,
                sign_count=harness.sign_count,
                challenge=passkeys._unb64url(payload["challenge"]),
                user_handle=passkeys._user_handle(
                    harness.context.principal.household_id, harness.context.principal.subject_id
                ),
            ),
        ),
        harness.context,
    )


def _counts(harness):
    with harness.database.engine.connect() as connection:
        return tuple(
            connection.exec_driver_sql(
                "SELECT (SELECT count(*) FROM memory_records),"
                "(SELECT count(*) FROM action_proposals),"
                "(SELECT count(*) FROM memory_record_child_authorities),"
                "(SELECT count(*) FROM action_receipts),"
                "(SELECT count(*) FROM audit_receipts)"
            ).one()
        )


@pytest.mark.asyncio
@pytest.mark.parametrize("profile_class", ("k2", "n1"))
@pytest.mark.parametrize("decision", ("approve", "edit_approve", "reject"))
async def test_real_webauthn_child_decision_and_exact_replay(
    migrated_database, profile_class, decision
):
    async with _owner_memory_runtime(migrated_database, profile_class) as h:
        assert h.actions.child_memory_consents is h.identity.identity_services.consents
        assert (
            h.owner.auth.step_up._local_authentication
            is h.identity.identity_services.authentication
        )
        intent_type = {
            "approve": MemoryApproveIntent,
            "edit_approve": MemoryEditApproveIntent,
            "reject": MemoryRejectIntent,
        }[decision]
        intent, key, prepared = await _prepare(
            h,
            intent_type=intent_type,
            replacement_value="concise please" if decision == "edit_approve" else None,
        )
        draft, review = prepared.proposal.draft, prepared.prepared_review
        assert type(draft) is MemoryActionDraft
        assert draft.child_decision_evidence.original_kind == "preference"
        assert draft.proposal_id != h.proposal_id
        assert draft.proposal_id_ref == draft.resource_id == h.proposal_id
        assert draft.subject_id == h.child_id
        assert prepared.binding.subject_id == h.context.principal.subject_id
        assert prepared.binding.session_id == h.context.principal.admin_session_id
        assert prepared.proposal.required_assurance == "passkey_verified"
        assert review.child_profile_id == h.child_id
        assert review.content.value == ("concise please" if decision == "edit_approve" else "brief")
        assert review.approval_id == intent.approval_id
        for hidden in (
            h.consent.id,
            h.proposal_id,
            draft.proposal_id,
            h.context.principal.subject_id,
        ):
            assert str(hidden) not in review.model_dump_json()
        assert await h.owner.mutations.prepare(h.context, intent, key) == prepared
        with h.database.engine.connect() as connection:
            stored_locator = str(
                connection.exec_driver_sql("SELECT * FROM child_memory_approval_locators").all()
            )
            assert intent.approval_id not in stored_locator
            assert "brief" not in stored_locator
            assert (
                connection.exec_driver_sql(
                    "SELECT count(*) FROM authentication_grants"
                ).scalar_one()
                == 0
            )
        grant = await _verify(h, prepared, key)
        with h.database.engine.connect() as connection:
            row = connection.exec_driver_sql(
                "SELECT binding_json,assurance,assurance_source,consumed_at "
                "FROM authentication_grants WHERE id=?",
                (str(grant.step_up_grant_id),),
            ).one()
            assert tuple(row) == (
                canonical_bytes(prepared.binding),
                "passkey_verified",
                "passkey",
                None,
            )
            before_audits = {
                row[0] for row in connection.exec_driver_sql("SELECT id FROM audit_receipts")
            }
        receipt = await h.owner.mutations.execute(h.context, intent, key, grant.step_up_grant_id)
        assert receipt.outcome == "executed"
        assert receipt.proposal_id == draft.proposal_id
        with h.database.engine.connect() as connection:
            assert tuple(
                connection.exec_driver_sql(
                    "SELECT status,decided_by_subject_id,decision_grant_id "
                    "FROM memory_proposals WHERE proposal_id=?",
                    (str(h.proposal_id),),
                ).one()
            ) == (
                "rejected" if decision == "reject" else "approved",
                str(h.context.principal.subject_id),
                str(grant.step_up_grant_id),
            )
            assert tuple(
                connection.exec_driver_sql(
                    "SELECT state,grant_id,receipt_id FROM prepared_mutations WHERE id=?",
                    (str(prepared.id),),
                ).one()
            ) == ("executed", str(grant.step_up_grant_id), str(receipt.receipt_id))
            assert tuple(
                connection.exec_driver_sql(
                    "SELECT status,execution_receipt_id FROM action_proposals WHERE id=?",
                    (str(draft.proposal_id),),
                ).one()
            ) == ("executed", str(receipt.receipt_id))
            assert (
                connection.exec_driver_sql(
                    "SELECT consumed_at FROM authentication_grants WHERE id=?",
                    (str(grant.step_up_grant_id),),
                ).scalar_one()
                is not None
            )
            audits = [
                json.loads(row[1])
                for row in connection.exec_driver_sql(
                    "SELECT id,canonical_body_json FROM audit_receipts"
                )
                if row[0] not in before_audits
            ]
            assert any(
                item["action_code"] == "memory.child.decision"
                and item["outcome"] == ("rejected" if decision == "reject" else "approved")
                and item["correlation_id"] == str(draft.proposal_id)
                for item in audits
            )
            assert any(
                item["reason_code"] == "memory.executed"
                and item["correlation_id"] == str(draft.proposal_id)
                for item in audits
            )
            if decision != "reject":
                record = connection.exec_driver_sql(
                    "SELECT memory_id,content_json FROM memory_records"
                ).one()
                assert record[0] == str(draft.child_decision_evidence.result_memory_id)
                assert json.loads(record[1])["value"] == review.content.value
        before_replay = _counts(h)
        assert before_replay[0] == before_replay[2] == (0 if decision == "reject" else 1)
        assert (
            await h.owner.mutations.execute(h.context, intent, key, grant.step_up_grant_id)
            == receipt
        )
        assert _counts(h) == before_replay


@pytest.mark.asyncio
@pytest.mark.parametrize("fault_phase", ("proposal_read", "record_authority", "decision_audit"))
async def test_real_grant_consumption_and_all_effects_roll_back(migrated_database, fault_phase):
    async with _owner_memory_runtime(migrated_database) as h:
        intent, key, prepared = await _prepare(h)
        grant = await _verify(h, prepared, key)
        before = _counts(h)
        consumed = False
        fault = False

        def observe(_connection, _cursor, statement, _parameters, _context, _many):
            nonlocal consumed, fault
            if " ".join(statement.split()).startswith(
                "UPDATE authentication_grants SET consumed_at="
            ):
                consumed = True
            if consumed and (
                (
                    fault_phase == "record_authority"
                    and "INSERT INTO memory_record_child_authorities" in statement
                )
                or (fault_phase == "decision_audit" and "INSERT INTO audit_receipts" in statement)
            ):
                fault = True
                raise RuntimeError("synthetic_post_consumption_failure")

        def fail(_connection, _cursor, statement, _parameters, _context, _many):
            nonlocal fault
            if fault_phase == "proposal_read" and consumed and "FROM memory_proposals" in statement:
                fault = True
                raise RuntimeError("synthetic_post_consumption_failure")

        event.listen(h.database.engine, "after_cursor_execute", observe)
        event.listen(h.database.engine, "before_cursor_execute", fail)
        try:
            with pytest.raises(RuntimeError, match="synthetic_post_consumption_failure"):
                await h.owner.mutations.execute(h.context, intent, key, grant.step_up_grant_id)
        finally:
            event.remove(h.database.engine, "after_cursor_execute", observe)
            event.remove(h.database.engine, "before_cursor_execute", fail)
        assert consumed and fault
        assert _counts(h) == before
        with h.database.engine.connect() as connection:
            assert (
                connection.exec_driver_sql(
                    "SELECT consumed_at FROM authentication_grants WHERE id=?",
                    (str(grant.step_up_grant_id),),
                ).scalar_one()
                is None
            )
            assert (
                connection.exec_driver_sql(
                    "SELECT status FROM memory_proposals WHERE proposal_id=?", (str(h.proposal_id),)
                ).scalar_one()
                == "pending"
            )
            assert tuple(
                connection.exec_driver_sql(
                    "SELECT state,grant_id,receipt_id FROM prepared_mutations"
                ).one()
            ) == ("open", None, None)
            assert tuple(
                connection.exec_driver_sql(
                    "SELECT status,execution_receipt_id FROM action_proposals"
                ).one()
            ) == ("pending", None)
            assert (
                connection.exec_driver_sql(
                    "SELECT consumed_at FROM webauthn_challenges"
                ).scalar_one()
                is not None
            )


@pytest.mark.asyncio
@pytest.mark.parametrize("factor", ("confirmation", "pin"))
async def test_actual_prepared_child_floor_rejects_weaker_factor(migrated_database, factor):
    async with _owner_memory_runtime(migrated_database) as h:
        _, key, prepared = await _prepare(h)
        auth = h.owner.auth.step_up
        with pytest.raises(PermissionError):
            if factor == "confirmation":
                await auth.confirm(
                    PreparedMutationConfirmationRequest(
                        prepared_mutation_id=prepared.id, idempotency_key=key, response="confirm"
                    ),
                    h.context,
                )
            else:
                await auth.verify_pin(
                    PinChallengeRequest(
                        prepared_mutation_id=prepared.id,
                        idempotency_key=key,
                        pin="correct horse battery staple",
                    ),
                    h.context,
                )
        with h.database.engine.connect() as connection:
            assert (
                connection.exec_driver_sql(
                    "SELECT count(*) FROM authentication_grants"
                ).scalar_one()
                == 0
            )
            assert (
                connection.exec_driver_sql(
                    "SELECT count(*) FROM authentication_challenges"
                ).scalar_one()
                == 0
            )
            assert (
                connection.exec_driver_sql("SELECT count(*) FROM webauthn_challenges").scalar_one()
                == 0
            )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "change",
    ("child_generation", "guardian_generation", "guardian", "proposal_body", "consent", "expiry"),
)
async def test_fresh_review_and_real_execution_reject_changed_authority(
    migrated_database, monkeypatch, change
):
    from tuntun_core.adapters.sqlcipher.child_memory_decisions import SqlChildMemoryDecisionService

    async with _owner_memory_runtime(migrated_database) as h:
        intent, key, prepared = await _prepare(h)
        grant = await _verify(h, prepared, key)
        if change == "consent":
            command = consent_support._runtime_grant_command(
                h.keys,
                household_id=h.context.principal.household_id,
                guardian_id=h.context.principal.subject_id,
                child_id=h.child_id,
                purpose=ConsentPurpose.CHILD_DURABLE_MEMORY,
                expected_latest_receipt_id=h.consent.id,
            )
            newer = await h.identity.identity_services.consents.grant(
                command, consent_support._runtime_auth(command, h.clock.now())
            )
            assert newer.id != h.consent.id
        elif change == "expiry":
            later = h.clock.now() + timedelta(minutes=6)
            monkeypatch.setattr(h.clock, "now", lambda: later)
        else:
            with h.database.engine.begin() as db:
                if change == "child_generation":
                    db.exec_driver_sql(
                        "UPDATE subjects SET authority_generation=authority_generation+1 "
                        "WHERE id=?",
                        (str(h.child_id),),
                    )
                elif change == "guardian_generation":
                    db.exec_driver_sql(
                        "UPDATE subjects SET guardian_generation=guardian_generation+1 WHERE id=?",
                        (str(h.child_id),),
                    )
                elif change == "guardian":
                    other = uuid4()
                    _insert_lifecycle_subject(
                        db, household_id=h.context.principal.household_id, subject_id=other
                    )
                    db.exec_driver_sql(
                        "UPDATE subjects SET guardian_id=? WHERE id=?",
                        (str(other), str(h.child_id)),
                    )
                else:
                    db.exec_driver_sql(
                        "UPDATE memory_proposals SET "
                        "content_json=json_set(content_json,'$.value','changed') "
                        "WHERE proposal_id=?",
                        (str(h.proposal_id),),
                    )
        before = _counts(h)
        with pytest.raises((PermissionError, KeyError)):
            await h.owner.mutations.prepare(h.context, intent, key)
        writer_calls = []
        consumed = []
        pending_body_selects = []
        original_decide = SqlChildMemoryDecisionService.decide_in_uow

        async def observe_writer(self, *args, **kwargs):
            writer_calls.append(True)
            return await original_decide(self, *args, **kwargs)

        def observe(connection, cursor, statement, parameters, context, executemany):
            sql = statement.lower().strip()
            if sql.startswith("update authentication_grants set consumed_at"):
                consumed.append(sql)
            if (
                sql.startswith("select")
                and "from memory_proposals" in sql
                and "content_json" in sql
            ):
                pending_body_selects.append(sql)

        monkeypatch.setattr(SqlChildMemoryDecisionService, "decide_in_uow", observe_writer)
        event.listen(h.database.engine, "after_cursor_execute", observe)
        try:
            with pytest.raises((PermissionError, KeyError)):
                await h.owner.mutations.execute(h.context, intent, key, grant.step_up_grant_id)
        finally:
            event.remove(h.database.engine, "after_cursor_execute", observe)
        assert _counts(h) == before
        with h.database.engine.connect() as db:
            assert (
                db.exec_driver_sql(
                    "SELECT consumed_at FROM authentication_grants WHERE id=?",
                    (str(grant.step_up_grant_id),),
                ).scalar_one()
                is None
            )
        if change in {"child_generation", "guardian_generation", "guardian"}:
            assert writer_calls and consumed
        if change in {"child_generation", "guardian_generation", "guardian", "consent"}:
            assert pending_body_selects == []


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "substitution",
    (
        "unknown_handle",
        "scope_mac",
        "version",
        "household",
        "guardian",
        "wrong_session",
        "intent_edit",
        "grant",
    ),
)
async def test_locator_and_prepared_exact_scope_denials(migrated_database, substitution):
    async with _owner_memory_runtime(migrated_database) as h:
        intent, key, prepared = await _prepare(h)
        if substitution == "grant":
            grant = await _verify(h, prepared, key)
            second_intent, second_key, _ = await _prepare(h)
            with pytest.raises((PermissionError, KeyError)):
                await h.owner.mutations.execute(
                    h.context, second_intent, second_key, grant.step_up_grant_id
                )
            with h.database.engine.connect() as db:
                assert (
                    db.exec_driver_sql(
                        "SELECT consumed_at FROM authentication_grants WHERE id=?",
                        (str(grant.step_up_grant_id),),
                    ).scalar_one()
                    is None
                )
            return
        supplied_context = h.context
        supplied_intent = intent
        if substitution == "unknown_handle":
            supplied_intent = MemoryApproveIntent(approval_id="appr_" + "Z" * 43, confirmed=True)
            key = uuid4()
        elif substitution == "wrong_session":
            from dataclasses import replace

            supplied_context = replace(
                h.context,
                principal=h.context.principal.model_copy(update={"admin_session_id": uuid4()}),
            )
        elif substitution == "intent_edit":
            supplied_intent = MemoryEditApproveIntent(
                approval_id=intent.approval_id, confirmed=True, replacement_value="changed"
            )
        else:
            # A privileged storage fault is not sufficient to mint a usable locator.
            raw = h.database.engine.raw_connection()
            try:
                raw.execute("PRAGMA foreign_keys=OFF")
                if substitution == "scope_mac":
                    raw.execute(
                        "UPDATE child_memory_approval_locators SET scope_hmac=?",
                        (base64.b64encode(b"x" * 32).decode(),),
                    )
                elif substitution == "version":
                    raw.execute("UPDATE child_memory_approval_locators SET proposal_version=2")
                else:
                    column = "household_id" if substitution == "household" else "guardian_id"
                    raw.execute(
                        f"UPDATE child_memory_approval_locators SET {column}=?", (str(uuid4()),)
                    )
                raw.commit()
            finally:
                raw.close()
        before = _counts(h)
        with pytest.raises((PermissionError, KeyError)):
            await h.owner.mutations.prepare(supplied_context, supplied_intent, key)
        assert _counts(h) == before


async def _stage_internal_variant(h, **changes):
    """Supplemental internal kinds fixture; provider mapper remains preference-only."""
    from tuntun_contracts.memory import MemoryProposalDraft
    from tuntun_core.adapters.sqlcipher.local_memory import (
        _proposal_context_from_row,
        _proposal_draft_from_row,
        _proposal_row,
    )

    async with h.factory() as uow:
        row = await uow.run_sync(lambda tx: _proposal_row(tx, h.proposal_id))
    original = _proposal_draft_from_row(row)
    context = _proposal_context_from_row(row)
    variant = MemoryProposalDraft.model_validate(
        {
            **original.model_dump(mode="python"),
            "proposal_id": uuid4(),
            "idempotency_key": uuid4(),
            **changes,
        },
        strict=True,
    )
    await h.actions.memory_proposals.stage(variant, context)
    h.proposal_id = variant.proposal_id
    return variant


@pytest.mark.asyncio
@pytest.mark.parametrize("scope", ("guardian", "household"))
async def test_locator_denied_scope_never_selects_pending_claim_body(migrated_database, scope):
    async with _owner_memory_runtime(migrated_database) as h:
        with h.database.engine.begin() as db:
            if scope == "guardian":
                other = uuid4()
                _insert_lifecycle_subject(
                    db, household_id=h.context.principal.household_id, subject_id=other
                )
                db.exec_driver_sql(
                    "UPDATE subjects SET guardian_id=? WHERE id=?", (str(other), str(h.child_id))
                )
            else:
                other = uuid4()
                db.exec_driver_sql(
                    "INSERT INTO households (id,display_label_ciphertext,timezone,created_at) "
                    "VALUES(?,?,?,?)",
                    (
                        str(other),
                        b"synthetic-household",
                        "Asia/Singapore",
                        utc_storage(h.clock.now()),
                    ),
                )
                db.exec_driver_sql(
                    "UPDATE memory_proposals SET household_id=? WHERE proposal_id=?",
                    (str(other), str(h.proposal_id)),
                )
        bodies = []

        def observe(_connection, _cursor, statement, _parameters, _context, _many):
            if (
                statement.lstrip().upper().startswith("SELECT")
                and "content_json" in statement
                and "memory_proposals" in statement
            ):
                bodies.append(statement)

        event.listen(h.database.engine, "before_cursor_execute", observe)
        try:
            with pytest.raises(PermissionError):
                await h.owner.memory_approvals.issue(h.context, h.proposal_id)
        finally:
            event.remove(h.database.engine, "before_cursor_execute", observe)
        assert bodies == []


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("kind", "decision"),
    (
        ("episodic", "approve"),
        ("semantic", "approve"),
        ("preference", "approve"),
        ("procedural", "approve"),
        ("relational", "approve"),
        ("policy", "approve"),
        ("policy", "reject"),
    ),
)
async def test_full_typed_review_all_durable_kinds_and_preference_only_edit(
    migrated_database, kind, decision
):
    from tuntun_contracts.memory import (
        EpisodicContent,
        PolicyContent,
        PreferenceContent,
        ProceduralContent,
        RelationalContent,
        SemanticContent,
    )

    async with _owner_memory_runtime(migrated_database) as h:
        long_value = "A detailed final memory claim. " * 50
        contents = {
            "episodic": EpisodicContent(
                kind="episodic",
                event_summary=long_value,
                occurred_at=h.clock.now(),
                participant_ids=(h.child_id,),
            ),
            "semantic": SemanticContent(
                kind="semantic", subject="child", predicate="likes", object=long_value
            ),
            "preference": PreferenceContent(
                category="voice", key="detail", value=long_value, strength_micros=900000
            ),
            "procedural": ProceduralContent(
                kind="procedural",
                name="bedtime",
                steps=tuple("Step " + str(i) + " " + "x" * 400 for i in range(8)),
            ),
            "relational": RelationalContent(
                kind="relational",
                subject_id=h.child_id,
                relation="guardian",
                object_subject_id=h.context.principal.subject_id,
            ),
            "policy": PolicyContent(kind="policy", key="volume", value=3),
        }
        content = contents[kind]
        await _stage_internal_variant(h, content=content)
        intent, key, prepared = await _prepare(
            h, intent_type=MemoryRejectIntent if decision == "reject" else MemoryApproveIntent
        )
        assert prepared.prepared_review.content == content
        assert prepared.proposal.draft.child_decision_evidence.original_kind == content.kind
        assert len(prepared.display_text) <= 256
        assert await h.owner.mutations.prepare(h.context, intent, key) == prepared
        if kind != "preference":
            with pytest.raises(PermissionError, match="edit_requires_preference"):
                await _prepare(h, intent_type=MemoryEditApproveIntent, replacement_value="bounded")
        grant = await _verify(h, prepared, key)
        await h.owner.mutations.execute(h.context, intent, key, grant.step_up_grant_id)
        with h.database.engine.connect() as db:
            if decision == "reject":
                assert db.exec_driver_sql("SELECT count(*) FROM memory_records").scalar_one() == 0
                assert (
                    db.exec_driver_sql(
                        "SELECT status FROM memory_proposals WHERE proposal_id=?",
                        (str(h.proposal_id),),
                    ).scalar_one()
                    == "rejected"
                )
            else:
                assert json.loads(
                    db.exec_driver_sql("SELECT content_json FROM memory_records").scalar_one()
                ) == content.model_dump(mode="json")


@pytest.mark.asyncio
@pytest.mark.parametrize("deadline", (None, "past", "future"))
async def test_prepared_replace_freezes_deadline_and_preserves_authority_history(
    migrated_database, deadline
):
    async with _owner_memory_runtime(migrated_database) as h:
        intent, key, prepared = await _prepare(h)
        grant = await _verify(h, prepared, key)
        await h.owner.mutations.execute(h.context, intent, key, grant.step_up_grant_id)
        result_id = prepared.proposal.draft.child_decision_evidence.result_memory_id
        exact_deadline = (
            None
            if deadline is None
            else h.clock.now() + timedelta(days=-1 if deadline == "past" else 30)
        )
        with h.database.engine.begin() as db:
            db.exec_driver_sql(
                "UPDATE memory_records SET valid_until=? WHERE memory_id=?",
                (None if exact_deadline is None else utc_storage(exact_deadline), str(result_id)),
            )
            history = tuple(
                db.exec_driver_sql("SELECT * FROM memory_record_child_authorities").one()
            )
        await _stage_internal_variant(
            h, operation="replace", target_memory_id=result_id, expected_version=1
        )
        intent, key, prepared = await _prepare(h)
        assert prepared.prepared_review.target_valid_until == exact_deadline
        assert prepared.prepared_review.target_version == 1
        assert prepared.proposal.draft.child_decision_evidence.result_memory_id == result_id
        grant = await _verify(h, prepared, key)
        await h.owner.mutations.execute(h.context, intent, key, grant.step_up_grant_id)
        with h.database.engine.connect() as db:
            assert tuple(
                db.exec_driver_sql("SELECT version,valid_until FROM memory_records").one()
            ) == (2, None if exact_deadline is None else utc_storage(exact_deadline))
            assert (
                tuple(
                    db.exec_driver_sql(
                        "SELECT * FROM memory_record_child_authorities WHERE memory_version=1"
                    ).one()
                )
                == history
            )
            assert (
                db.exec_driver_sql(
                    "SELECT count(*) FROM memory_record_child_authorities"
                ).scalar_one()
                == 2
            )
