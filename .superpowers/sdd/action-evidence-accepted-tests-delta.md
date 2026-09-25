# Accepted action-evidence composition tests

2026-09-25. Source-only proposal; no Python/import/native/runtime was executed.
This proposal targets the exact API in `action-evidence-composition-delta.md`.
ROOT alone applies Python and runs the bounded verification.

## Scope and ownership

Add one explicit `action_evidence` branch to the existing accepted `lockout_case`
fixture, immediately after its single accounting factory is constructed and
before `ClosedEnrollmentAuthority`, the full identity builder, or the first
original. The branch does not call `_compose_action_surfaces`: that existing
helper depends on full identity policy, enrollment providers and mutation scope.
It remains untouched for its existing consumers.

The branch retains `issued_install`, dispatch, migration, owner seeding,
allocation observation, tracked workers, original ownership and the existing
outer cleanup. It does not create another engine/factory, transfer/reopen a
lifetime, issue a family qualification or manually close anything. No fixture
default changes. Ordinary and `identity_base` paths remain unchanged.

Three no-native unit cases prove composition without allocating an original or
reading time, reject wrong-factory auth before registration, and preserve the
general builder's refusal of an ordinary `AtomicMutationScope`. Two native cases
use genuine local-source audit evidence, encrypted/attested proposals, confirmed
local authentication grants, consumed-auth claim authority, signed claim and
receipt storage, and the real receipt transition validator. The negative case
corrupts each of these four authentication surfaces in a separate rolled-back
transaction and checks complete relational snapshot preservation.

The diagnostic device/session metadata and an executed diagnostic receipt are
test evidence, not a physical robot execution or provider network result. The
receipt is produced by the production receipt factory and authenticated by the
real repository; no fake validator, fabricated consumed auth, family allow,
provider implementation or coordinator is introduced. The local CONFIRM flow
does not claim WebAuthn or owner-lockout qualification. Provider-response receipt
composition is real but provider-origin issuance is not exercised by this slice.

## 1. Accepted fixture branch

Apply these exact additions to `tests/owner_lockout_support.py`.

```diff
*** Begin Patch
*** Update File: tests/owner_lockout_support.py
@@
 from tuntun_core.bootstrap.action_memory import (
     ActionActorPseudonymService,
     ActionProposalAuditMapper,
     ActionReceiptCommitmentService,
     ProductionActionReceiptFactory,
     UuidFactory,
+    build_sqlcipher_action_evidence_authentication,
+    build_sqlcipher_action_evidence_runtime,
 )
@@
 from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty
+from tuntun_core.services.budget.evidence import BudgetEvidenceService
@@
         if phase in {
+            "action_evidence",
             "identity_base",
@@
         factory, guard = build_test_task1_accounting_factory(engine, clock, keys)
         assert custody["factory"] is factory and custody["factory_initialized"]
+        if getattr(request, "param", "pending_action") == "action_evidence":
+            assert custody["originals"] == []
+            assert not factory._registration_closed
+            before_facades = set(factory._repository_facades)
+            authentication = build_sqlcipher_action_evidence_authentication(
+                factory, clock, keys
+            )
+            evidence = build_sqlcipher_action_evidence_runtime(
+                factory,
+                clock,
+                keys,
+                authentication=authentication,
+                budget_evidence=BudgetEvidenceService(
+                    keys.receipt.root_key, keys.receipt.key_id, clock
+                ),
+            )
+            authentication.require_uow_factory(factory)
+            assert evidence.authentication is authentication
+            assert set(factory._repository_facades) - before_facades == {
+                "action_proposals", "action_receipts", "action_execution_claims"
+            }
+            assert "owner_lockout" not in factory._repository_facades
+            assert "action_results" not in factory._repository_facades
+            assert custody["originals"] == []
+            assert not factory._registration_closed
+            require_owner_observation(custody)
+            yield SimpleNamespace(
+                phase="action_evidence",
+                evidence=evidence,
+                authentication=authentication,
+                keys=keys,
+                clock=clock,
+                factory=factory,
+                custody=custody,
+                household_id=HOUSEHOLD_ID,
+                owner_subject_id=OWNER_ID,
+                snapshot=lambda: _canonical_snapshot(factory),
+            )
+            return
         scope_authority = ClosedEnrollmentAuthority(
*** End Patch
```

## 2. Complete no-native unit module

Create `tests/unit/actions/test_action_evidence_composition.py` with this complete
content. `_UnopenedFactory` is a negative allocation tripwire and registration
recorder, not an authorization or native-success double.

```python
from __future__ import annotations

from datetime import datetime
from types import SimpleNamespace
from typing import cast

import pytest
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.bootstrap.action_memory import (
    ActionEvidenceRuntime,
    build_sqlcipher_action_evidence_authentication,
    build_sqlcipher_action_evidence_runtime,
    build_sqlcipher_action_memory_runtime,
)
from tuntun_core.services.auth.local import LocalAuthenticationService
from tuntun_core.services.budget.evidence import BudgetEvidenceService
from tuntun_core.services.identity.runtime import Task1IdentityMutationServices
from tuntun_core.services.transactions.mutation_scope import AtomicMutationScope

from tests.identity_support import task1_test_identity_keys


class _UnopenedFactory:
    def __init__(self):
        self.registrations = []

    def __call__(self):
        raise AssertionError("composition allocated an original")

    def register_repository_facades(self, facades):
        self.registrations.append(dict(facades))


class _UnreadClock:
    def now(self) -> datetime:
        raise AssertionError("composition read the clock")

    def monotonic(self) -> float:
        raise AssertionError("composition read the clock")


def test_action_evidence_composes_real_services_without_original_or_clock_read():
    recorder = _UnopenedFactory()
    factory = cast(AsyncUnitOfWorkFactory, recorder)
    keys, clock = task1_test_identity_keys(), _UnreadClock()
    auth = build_sqlcipher_action_evidence_authentication(factory, clock, keys)
    assert type(auth) is LocalAuthenticationService
    assert recorder.registrations == []
    auth.require_uow_factory(factory)
    runtime = build_sqlcipher_action_evidence_runtime(
        factory,
        clock,
        keys,
        authentication=auth,
        budget_evidence=BudgetEvidenceService(keys.receipt.root_key, keys.receipt.key_id, clock),
    )
    assert type(runtime) is ActionEvidenceRuntime
    assert runtime.authentication is auth
    assert [tuple(item) for item in recorder.registrations] == [
        ("action_proposals",), ("action_receipts",), ("action_execution_claims",)
    ]
    assert not hasattr(runtime, "action_provider_registry")
    assert not hasattr(runtime, "action_mutations")
    assert not hasattr(runtime, "memory_proposals")


def test_action_evidence_rejects_auth_for_another_factory_before_registration():
    first, second = _UnopenedFactory(), _UnopenedFactory()
    keys, clock = task1_test_identity_keys(), _UnreadClock()
    auth = build_sqlcipher_action_evidence_authentication(
        cast(AsyncUnitOfWorkFactory, first), clock, keys
    )
    with pytest.raises(TypeError, match="^owner_lockout_authentication_factory_mismatch$"):
        build_sqlcipher_action_evidence_runtime(
            cast(AsyncUnitOfWorkFactory, second),
            clock,
            keys,
            authentication=auth,
            budget_evidence=BudgetEvidenceService(
                keys.receipt.root_key, keys.receipt.key_id, clock
            ),
        )
    assert first.registrations == second.registrations == []


def test_general_action_memory_still_requires_installation_owned_scope_first():
    recorder = _UnopenedFactory()
    factory = cast(AsyncUnitOfWorkFactory, recorder)
    keys, clock = task1_test_identity_keys(), _UnreadClock()
    services = cast(
        Task1IdentityMutationServices,
        SimpleNamespace(
            enrollment_mutations=SimpleNamespace(mutation_scope=AtomicMutationScope(factory))
        ),
    )
    with pytest.raises(TypeError, match="^action_memory_installation_mutation_scope_required$"):
        build_sqlcipher_action_memory_runtime(
            factory,
            clock,
            keys,
            identity_services=services,
            budget_evidence=BudgetEvidenceService(
                keys.receipt.root_key, keys.receipt.key_id, clock
            ),
        )
    assert recorder.registrations == []
```

## 3. Complete accepted native module

Create `tests/integration/actions/test_action_evidence_accepted.py` with this
complete content. Every original is observed by the accepted fixture; helper
work runs on the existing tracked canonical worker. The helper does not invoke
the legacy action-repository engine fixture or its factory/close utilities.

```python
from __future__ import annotations

from datetime import timedelta
from types import SimpleNamespace
from uuid import uuid4

import pytest
from tuntun_contracts.actions import DiagnosticActionDraft
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_contracts.memory import ProposalContext
from tuntun_contracts.policy import (
    AssuranceLevel,
    AuthenticationRequest,
    AuthenticationResponse,
)
from tuntun_core.services.storage_time import utc_storage

from tests.fixtures.owner_lockout_custody import owner_original, require_owner_observation
from tests.owner_lockout_support import _canonical_await

pytest_plugins = ("tests.owner_lockout_support",)
pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.parametrize("lockout_case", ["action_evidence"], indirect=True),
]


def _assert_precomposition(case):
    assert case.phase == "action_evidence"
    assert case.custody["factory"] is case.factory
    assert case.custody["originals"] == []
    assert not case.factory._registration_closed
    assert "owner_lockout" not in case.factory._repository_facades
    assert "action_results" not in case.factory._repository_facades
    assert not hasattr(case, "identity") and not hasattr(case, "services")
    assert case.evidence.authentication is case.authentication
    case.authentication.require_uow_factory(case.factory)
    require_owner_observation(case.custody)


async def _persist_evidence(case):
    runtime, clock = case.evidence, case.clock
    device_id, session_id = uuid4(), uuid4()
    context = ProposalContext(
        household_id=case.household_id,
        subject_id=case.owner_subject_id,
        actor_subject_id=case.owner_subject_id,
        session_id=session_id,
        turn_id=uuid4(),
    )
    draft = DiagnosticActionDraft(
        proposal_id=uuid4(),
        schema_version="1.0",
        action_name="reachy.gesture_test",
        resource_type="reachy",
        resource_id=device_id,
        parameters_commitment=runtime.action_parameter_commitments.commit_private(
            "action.parameters",
            canonical_mapping_bytes({"registered_asset_id": "accepted-evidence-wave-v1"}),
        ),
        uncertainty_micros=0,
        expires_at=clock.now() + timedelta(minutes=5),
        idempotency_key=uuid4(),
        registered_asset_id="accepted-evidence-wave-v1",
    )

    def seed_session(tx):
        now = utc_storage(clock.now())
        tx.exec_driver_sql(
            "INSERT INTO devices(id,household_id,kind,certificate_fingerprint,"
            "signing_public_key,signing_key_id,last_sequence,paired_at,revoked_at) "
            "VALUES(?,?,'reachy-mini',?,?,?,0,?,NULL)",
            (
                str(device_id), str(case.household_id), f"accepted-evidence-{device_id}",
                b"p" * 32, "accepted-evidence-device-v1", now,
            ),
        )
        tx.exec_driver_sql(
            "INSERT INTO sessions(id,household_id,device_id,state,speaker_subject_id,"
            "opened_at,last_activity_at,closed_at) VALUES(?,?,?,'active',?,?,?,NULL)",
            (
                str(session_id), str(case.household_id), str(device_id),
                str(case.owner_subject_id), now, now,
            ),
        )

    async with owner_original(case.factory) as original:
        await original.run_sync(seed_session)
        source = await runtime.local_action_sources.issue_in_uow(original, context, origin="local")
        runtime.action_provenance.attach_local(
            draft, context, source_receipt_id=source, origin="local"
        )
        proposal = await runtime.action_proposals.stage_in_uow(original, draft, context)
        assert proposal.validated.draft == draft
        assert proposal.provenance_receipt_id == source and proposal.status == "pending"
        await original.commit()
    assert original.transaction_outcome.state == "committed"
    assert original.transaction_outcome.exit_complete and original.terminal_release_complete

    challenge = await case.authentication.start(
        AuthenticationRequest(
            subject_id=case.owner_subject_id,
            binding=proposal.validated.binding,
            requested_assurance=AssuranceLevel.CONFIRMED,
        )
    )
    grant = await case.authentication.verify(
        AuthenticationResponse(
            challenge_id=challenge.challenge_id, response="CONFIRM", occurred_at=clock.now()
        )
    )
    async with owner_original(case.factory) as original:
        auth = await case.authentication.consume_in_uow(
            original, grant.grant_id, proposal.validated.binding
        )
        assert auth.grant_id == grant.grant_id and auth.assurance is AssuranceLevel.CONFIRMED
        claim, created = await original.action_execution_claims.claim(
            proposal_id=proposal.proposal_id, grant_id=grant.grant_id,
            provider_name="accepted_evidence", now=clock.now(),
        )
        assert created and claim.state == "pending"
        assert await original.action_execution_claims.claim(
            proposal_id=proposal.proposal_id, grant_id=grant.grant_id,
            provider_name="accepted_evidence", now=clock.now(),
        ) == (claim, False)
        sent = await original.action_execution_claims.mark_sent(claim.claim_id, clock.now())
        assert sent.state == "sent" and sent.sent_at == clock.now()
        # Real signed-storage evidence only: no robot/provider execution is claimed.
        receipt = runtime.action_receipts.executed(
            proposal.validated, provider_name="accepted_evidence"
        )
        assert await original.action_receipts.add_or_get_exact(receipt) == (receipt, True)
        assert await original.action_receipts.add_or_get_exact(receipt) == (receipt, False)
        succeeded = await original.action_execution_claims.mark_succeeded(
            claim.claim_id, receipt.receipt_id, clock.now()
        )
        assert succeeded.state == "succeeded" and succeeded.receipt_id == receipt.receipt_id
        await original.action_proposals.mark_executed(proposal.proposal_id, receipt.receipt_id)
        await original.commit()
    assert original.transaction_outcome.state == "committed"
    assert original.transaction_outcome.exit_complete and original.terminal_release_complete
    return SimpleNamespace(proposal=proposal, grant=grant, auth=auth, claim=succeeded, receipt=receipt)


async def _read_surface(case, original, record, surface):
    if surface == "proposal":
        return await case.evidence.action_proposals.reload_validated_in_uow(
            original, record.proposal.proposal_id
        )
    if surface == "authentication":
        return await case.authentication.require_consumed_context_in_uow(
            original, record.grant.grant_id, record.proposal.validated.binding
        )
    if surface == "claim":
        return await original.action_execution_claims.lock(record.claim.claim_id)
    assert surface == "receipt"
    return await original.action_receipts.get_by_proposal(record.proposal.proposal_id)


async def _assert_round_trip(case, record):
    async with owner_original(case.factory) as original:
        loaded = await _read_surface(case, original, record, "proposal")
        assert loaded.validated == record.proposal.validated
        assert loaded.status == "executed"
        assert loaded.execution_receipt_id == record.receipt.receipt_id
        assert await _read_surface(case, original, record, "authentication") == record.auth
        assert await _read_surface(case, original, record, "claim") == record.claim
        assert await _read_surface(case, original, record, "receipt") == record.receipt

        def signed_rows_and_nonfamily(tx):
            signed = tuple(
                tx.exec_driver_sql(query, (str(identifier),)).one()
                for query, identifier in (
                    ("SELECT provenance_commitment_key_id,length(provenance_commitment_hmac) "
                     "FROM action_proposals WHERE id=?", record.proposal.proposal_id),
                    ("SELECT binding_hmac_key_id,length(binding_hmac) "
                     "FROM authentication_grants WHERE id=?", record.grant.grant_id),
                    ("SELECT claim_hmac_key_id,length(claim_hmac) "
                     "FROM action_execution_claims WHERE id=?", record.claim.claim_id),
                    ("SELECT receipt_hmac_key_id,length(receipt_hmac) "
                     "FROM action_receipts WHERE id=?", record.receipt.receipt_id),
                )
            )
            counts = tuple(tx.exec_driver_sql(
                "SELECT (SELECT count(*) FROM owner_lockout_runs),"
                "(SELECT count(*) FROM owner_lockout_qualifications)"
            ).one())
            owner = tuple(tx.exec_driver_sql(
                "SELECT subject_id,owner_generation FROM current_owner_authority "
                "WHERE household_id=?", (str(case.household_id),)
            ).one())
            return tuple(tuple(row) for row in signed), counts, owner

        signed, counts, owner = await original.run_sync(signed_rows_and_nonfamily)
        assert signed == (
            (case.keys.audit_payload.key_id, 32),
            (case.keys.action_parameters.key_id, 32),
            (case.keys.receipt.key_id, 32),
            (case.keys.receipt.key_id, 32),
        )
        assert counts == (0, 0)
        assert owner == (str(case.owner_subject_id), 1)
        await original.rollback()
    assert original.transaction_outcome.state == "rolled_back"
    assert original.transaction_outcome.exit_complete and original.terminal_release_complete


async def test_narrow_action_evidence_real_signed_round_trip(lockout_case):
    case = lockout_case
    _assert_precomposition(case)
    record = await _canonical_await(case.factory, _persist_evidence(case))
    before = await _canonical_await(case.factory, case.snapshot())
    await _canonical_await(case.factory, _assert_round_trip(case, record))
    assert await _canonical_await(case.factory, case.snapshot()) == before
    require_owner_observation(case.custody)


async def test_narrow_action_evidence_tamper_denials_preserve_accepted_store(lockout_case):
    case = lockout_case
    _assert_precomposition(case)
    record = await _canonical_await(case.factory, _persist_evidence(case))
    before = await _canonical_await(case.factory, case.snapshot())
    checks = (
        ("proposal", "action_proposals", "provenance_commitment_hmac",
         record.proposal.proposal_id, "action_proposal_provenance_mismatch"),
        ("authentication", "authentication_grants", "binding_hmac",
         record.grant.grant_id, "auth_binding_hmac_invalid"),
        ("claim", "action_execution_claims", "claim_hmac",
         record.claim.claim_id, "action_execution_claim_authentication_failed"),
        ("receipt", "action_receipts", "receipt_hmac",
         record.receipt.receipt_id, "action_receipt_authentication_failed"),
    )
    for surface, table, column, identifier, reason in checks:
        async def deny(
            surface=surface, table=table, column=column, identifier=identifier, reason=reason
        ):
            def corrupt(tx):
                # All identifiers come from the fixed local table above.
                current = bytes(tx.exec_driver_sql(
                    f"SELECT {column} FROM {table} WHERE id=?", (str(identifier),)
                ).scalar_one())
                assert len(current) == 32
                changed = bytes((current[0] ^ 1,)) + current[1:]
                return tx.exec_driver_sql(
                    f"UPDATE {table} SET {column}=? WHERE id=?", (changed, str(identifier))
                ).rowcount

            async with owner_original(case.factory) as original:
                assert await original.run_sync(corrupt) == 1
                with pytest.raises(PermissionError, match=f"^{reason}$"):
                    await _read_surface(case, original, record, surface)
                await original.rollback()
            assert original.transaction_outcome.state == "rolled_back"
            assert original.transaction_outcome.exit_complete and original.terminal_release_complete

        await _canonical_await(case.factory, deny())
        assert await _canonical_await(case.factory, case.snapshot()) == before
    await _canonical_await(case.factory, _assert_round_trip(case, record))
    assert await _canonical_await(case.factory, case.snapshot()) == before
    require_owner_observation(case.custody)
```

## Bounded verification handoff

Five cases total: three no-native unit cases and two accepted native cases. The
four corruptions are four assertions inside one native case, not four additional
test cases. Apply the unit module before the helper to obtain the genuine
missing-helper RED without starting native work. The general-builder refusal is
a retained control; it is not itself expected to fail in the old source.

After production extraction and explicit fixture additions, ROOT may select just
these two modules under its approved runtime envelope (native alone, 180 seconds,
512 MiB); lint/format only touched files and check production typing separately.
No legacy migrated-engine fixture or old action module is included or authorized
by this proposal. Source-only review cannot claim these new tests pass. This
slice does not verify provider-origin issuance, suppression-script execution,
general identity/memory runtime execution or the remaining caller migrations.
