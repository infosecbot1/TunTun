# Accepted Persisted Suppression Migration Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development. ROOT alone edits Python and runs any Python/import/pytest/mypy/ruff/native operation. This author provides source reads and Markdown only. No Git/commit step is authorized.

**Goal:** Migrate the existing five asynchronous persisted-suppression definitions, exactly 14 cases, to the existing accepted `lockout_case[action_evidence]` owner without changing their suppression predicates.

**Architecture:** Reuse the fixture's actual evidence runtime, local authentication, factory, keys, clock, household and active owner. Seed only a device/session on that existing authority. Persist the original actual local-source → proposal → offline local credential → start/verify/consume → signed claim/receipt chain under tracked workers; read and mutate through the same accepted factory. The fixture alone owns shutdown.

**Tech Stack:** Existing pytest, real local authentication/action-evidence services, signed SQL repositories, and accepted issued-install/lockout custody.

## Constraints and source scope

- No production changes, new cases, alternative native owner, factory/engine reconstruction, resource-close replacement, manual cleanup, or changes to the CLI fixture/cases.
- ROOT alone edits Python or executes ANY Python/import/test/type-check/native operation. This author ran none.
- No Git writes/install/network/listeners/installed database/credentials/native authentication/VPN/robot/manual cleanup/quarantine clear.
- Native execution, if performed by ROOT, stays inside the existing accepted fixture and existing bounded supervisor. Never run this whole module: its CLI helper and CLI cases remain unchanged and excluded from runtime.
- Source baseline: `tests/security/test_persisted_suppression_receipts.py`, SHA-256 `bd59435ee350c8f6f100848cf2592f70a5741103d8f10be8d62ca83cad86f3a8`.
- The complete patch below changes imports/plugin declaration, the old `_executed_suppression` helper and the five adjacent async definitions only. It leaves `_executed_production_suppression_database` and all subsequent CLI and constructor/value tests untouched. The obsolete async-only environment import, old parameter constants and migrated-database fixture alias are removed. Imports/constants still used by the unchanged CLI helper remain.

## Preserved oracle map

| Existing definition | Cases | Preserved predicate |
| --- | ---: | --- |
| `test_persisted_suppression_reopens_exact_owner_passkey_execution_chain` | 1 | All four original assurance/source/action/policy assertions. |
| `test_persisted_suppression_rejects_every_caller_binding_change` | 6 | Exact six original parameter pairs and `PermissionError` match; finding reconstruction remains limited to ID/fingerprint. |
| `test_persisted_suppression_rejects_tampered_or_revoked_authority` | 5 | Same receipt MAC, claim MAC, grant binding MAC, ciphertext and current-owner-pointer corruption/removal; same denial. |
| `test_persisted_suppression_rejects_policy_substitution` | 1 | Both `2.0` verification denial and `phase1-v2` constructor rejection. |
| `test_persisted_suppression_rejects_old_candidate_replay` | 1 | Same current-candidate substitution `p1-r1`/`b * 40` and denial. |

The six caller parameters remain textually unchanged. Date replacements are translated by `replacement - _NOW` onto the accepted current clock, retaining the original -2 seconds/+2 days offsets instead of backdating the fixture. The existing caller test does not rebuild the attached finding for the other four fields; those denials may occur at request coherence before deep persisted-draft matching. This migration preserves that existing predicate and does not overclaim six independent deep-binding checks.

The complete original draft fields, manually constructed receipt and exact reason `security.finding.suppress.executed` remain. Do not substitute `action_receipts.executed(... provider_name=...)`, whose default reason differs. Both action-parameter commitment and verifier now use the actual fixture action-parameter key slot. Proposal provenance, authentication, claim and receipt integrity use the genuine applied evidence composition; none is fabricated or bypassed.

The offline `LocalCredentialBootstrapService` call is intentionally retained as requested. Its resulting real local passkey-labelled grant is produced, consumed and reopened through `LocalAuthenticationService`; it is not a WebAuthn/attended setup/recovery qualification claim. No synthetic `AuthContext` or seeded successful grant is introduced.

## Task 1: Apply the complete test-only migration

**File:** Modify `tests/security/test_persisted_suppression_receipts.py`.

**Interfaces:** Existing `case.evidence`, `case.authentication`, `case.factory`, `case.keys`, `case.clock`, `case.household_id`, `case.owner_subject_id`, `case.snapshot()`, `owner_original(factory)`, `_canonical_await(factory, coroutine)`, and `_canonical_sql(factory, operation, commit=True)`. There is no new fixture branch or production collaborator.

- [ ] ROOT applies the complete patch below. Each of the five definitions gets its own indirect fixture marker. The plugin only makes the fixture available; there is no module-wide parametrization or async marker.
- [ ] Source-check that the four positive assertions, six caller parameters, five mutation labels, all exception matches, policy pair, candidate pair, complete draft, receipt reason and claim transition ordering remain present.
- [ ] Source-check that no original/engine/factory escapes the existing custody and every operation is awaited through `_canonical_await`. Internal real service calls that own their own originals run inside the tracked setup worker. Test-authored SQL uses `owner_original` or `_canonical_sql`; there is no `engine.begin` in migrated tests.
- [ ] Keep the fixture as sole closer; do not add a no-op closer or a compensating test-local factory close.

```diff
*** Begin Patch
*** Update File: tests/security/test_persisted_suppression_receipts.py
@@
 from tuntun_core.services.identity.runtime import Task1IdentityKeyBundle
+from tuntun_core.services.storage_time import utc_storage
@@
-from tests.identity_support import (
+from tests.fixtures.owner_lockout_custody import owner_original
+from tests.identity_support import (
@@
 from tests.integration.actions.test_external_execution import (
     _NOW,
-    _build_environment,
     _Clock,
     _seed_owner_authority,
 )
-from tests.integration.storage.conftest import migrated_database as migrated_database
+from tests.owner_lockout_support import _canonical_await, _canonical_sql
 
-_PARAMETER_ROOT = bytes(range(32))
-_PARAMETER_KEY_ID = "action-parameters-root-test-v1"
+pytest_plugins = ("tests.owner_lockout_support",)
+
 _PASSKEY_SECRET = "suppression-passkey-secret-0123456789-ABCDEFG"
@@
-async def _executed_suppression(engine: object) -> SimpleNamespace:
-    household_id, subject_id, session_id = _seed_owner_authority(engine)
-    environment = _build_environment(engine)
-    finding = Finding("S-17", "f" * 64, "high", "failed_authentication")
-    issued_at = _NOW
-    expires_at = _NOW + timedelta(days=1)
-    parameters = {
-        "candidate_commit": _CANDIDATE_COMMIT,
-        "candidate_version": "p1-r0",
-        "finding_code": finding.code,
-        "finding_fingerprint": finding.fingerprint,
-        "finding_id": finding.finding_id,
-        "finding_severity": finding.severity,
-        "security_policy_version": "1.0",
-        "suppression_expires_at": expires_at.isoformat().replace("+00:00", "Z"),
-        "suppression_issued_at": issued_at.isoformat().replace("+00:00", "Z"),
-    }
-    parameter_commitment = commit_private(
-        _PARAMETER_ROOT,
-        _PARAMETER_KEY_ID,
-        "action.parameters",
-        rfc8785.dumps(parameters),
-    )
-    context = ProposalContext(
-        household_id=household_id,
-        subject_id=subject_id,
-        actor_subject_id=subject_id,
-        session_id=session_id,
-        turn_id=uuid4(),
-    )
-    draft = SecurityFindingActionDraft(
-        proposal_id=uuid4(),
-        schema_version="1.0",
-        action_name="security.finding.suppress",
-        resource_type="security_finding",
-        resource_id=security_finding_resource_id(finding.finding_id),
-        parameters_commitment=parameter_commitment,
-        uncertainty_micros=0,
-        expires_at=_NOW + timedelta(minutes=5),
-        idempotency_key=uuid4(),
-        finding_id=finding.finding_id,
-        finding_fingerprint=finding.fingerprint,
-        finding_code=finding.code,
-        finding_severity=finding.severity,
-        candidate_version="p1-r0",
-        candidate_commit=_CANDIDATE_COMMIT,
-        security_policy_version="1.0",
-        suppression_issued_at=issued_at,
-        suppression_expires_at=expires_at,
-    )
-    async with environment.factory() as uow:
-        source_receipt_id = await environment.source_receipts.issue_in_uow(
-            uow,
-            context,
-            origin="local",
-        )
-        await uow.commit()
-    environment.provenance.attach_local(
-        draft,
-        context,
-        source_receipt_id=source_receipt_id,
-        origin="local",
-    )
-    proposal = await environment.proposals.stage(draft, context)
-
-    bootstrap = LocalCredentialBootstrapService(environment.authentication)
-    await bootstrap.provision_credential(
-        household_id=household_id,
-        subject_id=subject_id,
-        factor="passkey",
-        capability="owner_admin",
-        secret=_PASSKEY_SECRET,
-    )
-    challenge = await environment.authentication.start(
-        AuthenticationRequest(
-            subject_id=subject_id,
-            binding=proposal.validated.binding,
-            requested_assurance=AssuranceLevel.PASSKEY_VERIFIED,
-        )
-    )
-    grant = await environment.authentication.verify(
-        AuthenticationResponse(
-            challenge_id=challenge.challenge_id,
-            response=_PASSKEY_SECRET,
-            occurred_at=_NOW,
-        )
-    )
-    receipt = ActionReceipt(
-        receipt_id=uuid4(),
-        proposal_id=proposal.proposal_id,
-        household_id=household_id,
-        action_name="security.finding.suppress",
-        resource_scope=proposal.validated.resource_scope,
-        resource_id=proposal.validated.binding.resource_id,
-        idempotency_key=proposal.validated.binding.idempotency_key,
-        outcome="executed",
-        reason_code="security.finding.suppress.executed",
-        occurred_at=_NOW,
-    )
-    async with environment.factory() as uow:
-        auth = await environment.authentication.consume_in_uow(
-            uow,
-            grant.grant_id,
-            proposal.validated.binding,
-        )
-        assert auth.assurance is AssuranceLevel.PASSKEY_VERIFIED
-        claim, created = await uow.action_execution_claims.claim(
-            proposal_id=proposal.proposal_id,
-            grant_id=grant.grant_id,
-            provider_name="phase1_external_services",
-            now=_NOW,
-        )
-        assert created is True
-        claim = await uow.action_execution_claims.mark_sent(claim.claim_id, _NOW)
-        stored_receipt, inserted = await uow.action_receipts.add_or_get_exact(receipt)
-        assert inserted is True
-        await uow.action_execution_claims.mark_succeeded(
-            claim.claim_id,
-            stored_receipt.receipt_id,
-            _NOW,
-        )
-        await uow.action_proposals.mark_executed(
-            proposal.proposal_id,
-            stored_receipt.receipt_id,
-        )
-        await uow.commit()
-
-    suppression = FindingSuppression(
-        finding_id=finding.finding_id,
-        finding_fingerprint=finding.fingerprint,
-        receipt_id=receipt.receipt_id,
-        candidate_version="p1-r0",
-        candidate_commit=_CANDIDATE_COMMIT,
-        issued_at=issued_at,
-        expires_at=expires_at,
-        revoked_at=None,
-    )
-    finding = Finding(
-        finding.finding_id,
-        finding.fingerprint,
-        finding.severity,
-        finding.code,
-        suppression,
-    )
-    verifier = PersistedSuppressionReceiptVerifier(
-        uow_factory=environment.factory,
-        proposals=environment.proposals,
-        authentication=environment.authentication,
-        parameter_verifier=ActionParameterBindingVerifier(
-            _PARAMETER_ROOT,
-            key_id=_PARAMETER_KEY_ID,
-        ),
-        receipt_validator=ActionReceiptValidator(),
-        action_policy_version="phase1-v1",
-    )
-    return SimpleNamespace(
-        environment=environment,
-        finding=finding,
-        suppression=suppression,
-        verifier=verifier,
-        receipt=receipt,
-    )
-
-
-@pytest.mark.asyncio
-async def test_persisted_suppression_reopens_exact_owner_passkey_execution_chain(
-    migrated_database: object,
-) -> None:
-    state = await _executed_suppression(migrated_database.engine)
-    try:
-        auth = await state.verifier.verify(state.suppression, state.finding, "1.0", _NOW)
-
-        assert auth.assurance is AssuranceLevel.PASSKEY_VERIFIED
-        assert auth.assurance_source == "passkey"
-        assert auth.binding.action_name == "security.finding.suppress"
-        assert auth.binding.policy_version == "phase1-v1"
-    finally:
-        await state.environment.factory.aclose()
-
-
-@pytest.mark.asyncio
-@pytest.mark.parametrize(
-    ("field", "replacement"),
-    [
-        ("candidate_version", "p1-other"),
-        ("candidate_commit", "b" * 40),
-        ("finding_id", "S-18"),
-        ("finding_fingerprint", "e" * 64),
-        ("issued_at", _NOW - timedelta(seconds=2)),
-        ("expires_at", _NOW + timedelta(days=2)),
-    ],
-)
-async def test_persisted_suppression_rejects_every_caller_binding_change(
-    migrated_database: object,
-    field: str,
-    replacement: object,
-) -> None:
-    state = await _executed_suppression(migrated_database.engine)
-    try:
-        suppression = state.suppression.__class__(
-            **(
-                {
-                    name: getattr(state.suppression, name)
-                    for name in state.suppression.__dataclass_fields__
-                }
-                | {field: replacement}
-            )
-        )
-        finding = state.finding
-        if field in {"finding_id", "finding_fingerprint"}:
-            finding = Finding(
-                suppression.finding_id,
-                suppression.finding_fingerprint,
-                state.finding.severity,
-                state.finding.code,
-                suppression,
-            )
-
-        with pytest.raises(PermissionError, match="suppression receipt"):
-            await state.verifier.verify(suppression, finding, "1.0", _NOW)
-    finally:
-        await state.environment.factory.aclose()
-
-
-@pytest.mark.asyncio
-@pytest.mark.parametrize(
-    "mutation",
-    [
-        "receipt_hmac",
-        "claim_hmac",
-        "grant_binding_hmac",
-        "proposal_ciphertext",
-        "owner_authority",
-    ],
-)
-async def test_persisted_suppression_rejects_tampered_or_revoked_authority(
-    migrated_database: object,
-    mutation: str,
-) -> None:
-    state = await _executed_suppression(migrated_database.engine)
-    engine = migrated_database.engine
-    try:
-        with engine.begin() as connection:
-            if mutation == "receipt_hmac":
-                connection.exec_driver_sql(
-                    "UPDATE action_receipts SET receipt_hmac=? WHERE id=?",
-                    (b"x" * 32, str(state.receipt.receipt_id)),
-                )
-            elif mutation == "claim_hmac":
-                connection.exec_driver_sql(
-                    "UPDATE action_execution_claims SET claim_hmac=? WHERE receipt_id=?",
-                    (b"x" * 32, str(state.receipt.receipt_id)),
-                )
-            elif mutation == "grant_binding_hmac":
-                connection.exec_driver_sql(
-                    "UPDATE authentication_grants SET binding_hmac=?",
-                    (b"x" * 32,),
-                )
-            elif mutation == "proposal_ciphertext":
-                connection.exec_driver_sql(
-                    "UPDATE action_proposals SET draft_ciphertext=? WHERE execution_receipt_id=?",
-                    (b"x" * 32, str(state.receipt.receipt_id)),
-                )
-            else:
-                connection.exec_driver_sql("DELETE FROM current_owner_authority")
-
-        with pytest.raises(PermissionError, match="suppression receipt"):
-            await state.verifier.verify(state.suppression, state.finding, "1.0", _NOW)
-    finally:
-        await state.environment.factory.aclose()
-
-
-@pytest.mark.asyncio
-async def test_persisted_suppression_rejects_policy_substitution(
-    migrated_database: object,
-) -> None:
-    state = await _executed_suppression(migrated_database.engine)
-    try:
-        with pytest.raises(PermissionError, match="suppression receipt"):
-            await state.verifier.verify(state.suppression, state.finding, "2.0", _NOW)
-
-        with pytest.raises(TypeError, match="suppression receipt verifier"):
-            PersistedSuppressionReceiptVerifier(
-                uow_factory=state.environment.factory,
-                proposals=state.environment.proposals,
-                authentication=state.environment.authentication,
-                parameter_verifier=ActionParameterBindingVerifier(
-                    _PARAMETER_ROOT,
-                    key_id=_PARAMETER_KEY_ID,
-                ),
-                receipt_validator=ActionReceiptValidator(),
-                action_policy_version="phase1-v2",
-            )
-    finally:
-        await state.environment.factory.aclose()
-
-
-@pytest.mark.asyncio
-async def test_persisted_suppression_rejects_old_candidate_replay(
-    migrated_database: object,
-) -> None:
-    state = await _executed_suppression(migrated_database.engine)
-    try:
-        verifier = PersistedSuppressionReceiptVerifier(
-            uow_factory=state.environment.factory,
-            proposals=state.environment.proposals,
-            authentication=state.environment.authentication,
-            parameter_verifier=ActionParameterBindingVerifier(
-                _PARAMETER_ROOT,
-                key_id=_PARAMETER_KEY_ID,
-            ),
-            receipt_validator=ActionReceiptValidator(),
-            action_policy_version="phase1-v1",
-            current_candidate=ReleaseCandidateBinding("p1-r1", "b" * 40),
-        )
-
-        with pytest.raises(PermissionError, match="suppression receipt"):
-            await verifier.verify(state.suppression, state.finding, "1.0", _NOW)
-    finally:
-        await state.environment.factory.aclose()
+async def _executed_suppression(case: SimpleNamespace) -> SimpleNamespace:
+    assert case.phase == "action_evidence"
+    assert case.custody["factory"] is case.factory
+    assert case.evidence.authentication is case.authentication
+    case.authentication.require_uow_factory(case.factory)
+    household_id, subject_id = case.household_id, case.owner_subject_id
+    device_id, session_id = uuid4(), uuid4()
+    evidence = case.evidence
+    finding = Finding("S-17", "f" * 64, "high", "failed_authentication")
+    issued_at = case.clock.now()
+    expires_at = issued_at + timedelta(days=1)
+    parameters = {
+        "candidate_commit": _CANDIDATE_COMMIT,
+        "candidate_version": "p1-r0",
+        "finding_code": finding.code,
+        "finding_fingerprint": finding.fingerprint,
+        "finding_id": finding.finding_id,
+        "finding_severity": finding.severity,
+        "security_policy_version": "1.0",
+        "suppression_expires_at": expires_at.isoformat().replace("+00:00", "Z"),
+        "suppression_issued_at": issued_at.isoformat().replace("+00:00", "Z"),
+    }
+    parameter_commitment = commit_private(
+        case.keys.action_parameters.root_key,
+        case.keys.action_parameters.key_id,
+        "action.parameters",
+        rfc8785.dumps(parameters),
+    )
+    context = ProposalContext(
+        household_id=household_id,
+        subject_id=subject_id,
+        actor_subject_id=subject_id,
+        session_id=session_id,
+        turn_id=uuid4(),
+    )
+    draft = SecurityFindingActionDraft(
+        proposal_id=uuid4(),
+        schema_version="1.0",
+        action_name="security.finding.suppress",
+        resource_type="security_finding",
+        resource_id=security_finding_resource_id(finding.finding_id),
+        parameters_commitment=parameter_commitment,
+        uncertainty_micros=0,
+        expires_at=issued_at + timedelta(minutes=5),
+        idempotency_key=uuid4(),
+        finding_id=finding.finding_id,
+        finding_fingerprint=finding.fingerprint,
+        finding_code=finding.code,
+        finding_severity=finding.severity,
+        candidate_version="p1-r0",
+        candidate_commit=_CANDIDATE_COMMIT,
+        security_policy_version="1.0",
+        suppression_issued_at=issued_at,
+        suppression_expires_at=expires_at,
+    )
+
+    def seed_session(tx):
+        now = utc_storage(issued_at)
+        tx.exec_driver_sql(
+            "INSERT INTO devices "
+            "(id,household_id,kind,certificate_fingerprint,signing_public_key,"
+            "signing_key_id,last_sequence,paired_at,revoked_at) "
+            "VALUES (?,?,?,?,?,?,0,?,NULL)",
+            (
+                str(device_id),
+                str(household_id),
+                "reachy-mini",
+                f"fixture-{device_id}",
+                b"p" * 32,
+                "reachy-signing-test-v1",
+                now,
+            ),
+        )
+        tx.exec_driver_sql(
+            "INSERT INTO sessions "
+            "(id,household_id,device_id,state,speaker_subject_id,opened_at,"
+            "last_activity_at,closed_at) VALUES (?,?,?,?,?,?,?,NULL)",
+            (
+                str(session_id),
+                str(household_id),
+                str(device_id),
+                "active",
+                str(subject_id),
+                now,
+                now,
+            ),
+        )
+
+    async with owner_original(case.factory) as uow:
+        await uow.run_sync(seed_session)
+        source_receipt_id = await evidence.local_action_sources.issue_in_uow(
+            uow,
+            context,
+            origin="local",
+        )
+        await uow.commit()
+    evidence.action_provenance.attach_local(
+        draft,
+        context,
+        source_receipt_id=source_receipt_id,
+        origin="local",
+    )
+    proposal = await evidence.action_proposals.stage(draft, context)
+
+    # Existing offline/test local credential flow, not a WebAuthn ceremony.
+    bootstrap = LocalCredentialBootstrapService(case.authentication)
+    await bootstrap.provision_credential(
+        household_id=household_id,
+        subject_id=subject_id,
+        factor="passkey",
+        capability="owner_admin",
+        secret=_PASSKEY_SECRET,
+    )
+    challenge = await case.authentication.start(
+        AuthenticationRequest(
+            subject_id=subject_id,
+            binding=proposal.validated.binding,
+            requested_assurance=AssuranceLevel.PASSKEY_VERIFIED,
+        )
+    )
+    grant = await case.authentication.verify(
+        AuthenticationResponse(
+            challenge_id=challenge.challenge_id,
+            response=_PASSKEY_SECRET,
+            occurred_at=issued_at,
+        )
+    )
+    receipt = ActionReceipt(
+        receipt_id=uuid4(),
+        proposal_id=proposal.proposal_id,
+        household_id=household_id,
+        action_name="security.finding.suppress",
+        resource_scope=proposal.validated.resource_scope,
+        resource_id=proposal.validated.binding.resource_id,
+        idempotency_key=proposal.validated.binding.idempotency_key,
+        outcome="executed",
+        reason_code="security.finding.suppress.executed",
+        occurred_at=issued_at,
+    )
+    async with owner_original(case.factory) as uow:
+        auth = await case.authentication.consume_in_uow(
+            uow,
+            grant.grant_id,
+            proposal.validated.binding,
+        )
+        assert auth.assurance is AssuranceLevel.PASSKEY_VERIFIED
+        claim, created = await uow.action_execution_claims.claim(
+            proposal_id=proposal.proposal_id,
+            grant_id=grant.grant_id,
+            provider_name="phase1_external_services",
+            now=issued_at,
+        )
+        assert created is True
+        claim = await uow.action_execution_claims.mark_sent(claim.claim_id, issued_at)
+        stored_receipt, inserted = await uow.action_receipts.add_or_get_exact(receipt)
+        assert inserted is True
+        await uow.action_execution_claims.mark_succeeded(
+            claim.claim_id,
+            stored_receipt.receipt_id,
+            issued_at,
+        )
+        await uow.action_proposals.mark_executed(
+            proposal.proposal_id,
+            stored_receipt.receipt_id,
+        )
+        await uow.commit()
+
+    suppression = FindingSuppression(
+        finding_id=finding.finding_id,
+        finding_fingerprint=finding.fingerprint,
+        receipt_id=receipt.receipt_id,
+        candidate_version="p1-r0",
+        candidate_commit=_CANDIDATE_COMMIT,
+        issued_at=issued_at,
+        expires_at=expires_at,
+        revoked_at=None,
+    )
+    finding = Finding(
+        finding.finding_id,
+        finding.fingerprint,
+        finding.severity,
+        finding.code,
+        suppression,
+    )
+    verifier = PersistedSuppressionReceiptVerifier(
+        uow_factory=case.factory,
+        proposals=evidence.action_proposals,
+        authentication=case.authentication,
+        parameter_verifier=ActionParameterBindingVerifier(
+            case.keys.action_parameters.root_key,
+            key_id=case.keys.action_parameters.key_id,
+        ),
+        receipt_validator=ActionReceiptValidator(),
+        action_policy_version="phase1-v1",
+    )
+    return SimpleNamespace(
+        finding=finding,
+        suppression=suppression,
+        verifier=verifier,
+        receipt=receipt,
+        grant_id=grant.grant_id,
+    )
+
+
+async def _positive_suppression_read_only(case: SimpleNamespace, state: SimpleNamespace):
+    before = await _canonical_await(case.factory, case.snapshot())
+    auth = await _canonical_await(
+        case.factory,
+        state.verifier.verify(state.suppression, state.finding, "1.0", case.clock.now()),
+    )
+    assert auth.grant_id == state.grant_id
+    assert await _canonical_await(case.factory, case.snapshot()) == before
+    return auth
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("lockout_case", ["action_evidence"], indirect=True)
+async def test_persisted_suppression_reopens_exact_owner_passkey_execution_chain(
+    lockout_case: SimpleNamespace,
+) -> None:
+    case = lockout_case
+    state = await _canonical_await(case.factory, _executed_suppression(case))
+    auth = await _positive_suppression_read_only(case, state)
+
+    assert auth.assurance is AssuranceLevel.PASSKEY_VERIFIED
+    assert auth.assurance_source == "passkey"
+    assert auth.binding.action_name == "security.finding.suppress"
+    assert auth.binding.policy_version == "phase1-v1"
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("lockout_case", ["action_evidence"], indirect=True)
+@pytest.mark.parametrize(
+    ("field", "replacement"),
+    [
+        ("candidate_version", "p1-other"),
+        ("candidate_commit", "b" * 40),
+        ("finding_id", "S-18"),
+        ("finding_fingerprint", "e" * 64),
+        ("issued_at", _NOW - timedelta(seconds=2)),
+        ("expires_at", _NOW + timedelta(days=2)),
+    ],
+)
+async def test_persisted_suppression_rejects_every_caller_binding_change(
+    lockout_case: SimpleNamespace,
+    field: str,
+    replacement: object,
+) -> None:
+    case = lockout_case
+    state = await _canonical_await(case.factory, _executed_suppression(case))
+    await _positive_suppression_read_only(case, state)
+    if isinstance(replacement, datetime):
+        replacement = case.clock.now() + (replacement - _NOW)
+    suppression = state.suppression.__class__(
+        **(
+            {
+                name: getattr(state.suppression, name)
+                for name in state.suppression.__dataclass_fields__
+            }
+            | {field: replacement}
+        )
+    )
+    finding = state.finding
+    if field in {"finding_id", "finding_fingerprint"}:
+        finding = Finding(
+            suppression.finding_id,
+            suppression.finding_fingerprint,
+            state.finding.severity,
+            state.finding.code,
+            suppression,
+        )
+
+    before = await _canonical_await(case.factory, case.snapshot())
+    with pytest.raises(PermissionError, match="suppression receipt"):
+        await _canonical_await(
+            case.factory,
+            state.verifier.verify(suppression, finding, "1.0", case.clock.now()),
+        )
+    assert await _canonical_await(case.factory, case.snapshot()) == before
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("lockout_case", ["action_evidence"], indirect=True)
+@pytest.mark.parametrize(
+    "mutation",
+    [
+        "receipt_hmac",
+        "claim_hmac",
+        "grant_binding_hmac",
+        "proposal_ciphertext",
+        "owner_authority",
+    ],
+)
+async def test_persisted_suppression_rejects_tampered_or_revoked_authority(
+    lockout_case: SimpleNamespace,
+    mutation: str,
+) -> None:
+    case = lockout_case
+    state = await _canonical_await(case.factory, _executed_suppression(case))
+    await _positive_suppression_read_only(case, state)
+
+    def mutate(tx):
+        if mutation == "receipt_hmac":
+            result = tx.exec_driver_sql(
+                "UPDATE action_receipts SET receipt_hmac=? WHERE id=?",
+                (b"x" * 32, str(state.receipt.receipt_id)),
+            )
+        elif mutation == "claim_hmac":
+            result = tx.exec_driver_sql(
+                "UPDATE action_execution_claims SET claim_hmac=? WHERE receipt_id=?",
+                (b"x" * 32, str(state.receipt.receipt_id)),
+            )
+        elif mutation == "grant_binding_hmac":
+            result = tx.exec_driver_sql(
+                "UPDATE authentication_grants SET binding_hmac=? WHERE id=?",
+                (b"x" * 32, str(state.grant_id)),
+            )
+        elif mutation == "proposal_ciphertext":
+            result = tx.exec_driver_sql(
+                "UPDATE action_proposals SET draft_ciphertext=? WHERE execution_receipt_id=?",
+                (b"x" * 32, str(state.receipt.receipt_id)),
+            )
+        else:
+            result = tx.exec_driver_sql(
+                "DELETE FROM current_owner_authority WHERE household_id=? AND subject_id=?",
+                (str(case.household_id), str(case.owner_subject_id)),
+            )
+        return result.rowcount
+
+    assert await _canonical_await(
+        case.factory, _canonical_sql(case.factory, mutate, commit=True)
+    ) == 1
+    before = await _canonical_await(case.factory, case.snapshot())
+    with pytest.raises(PermissionError, match="suppression receipt"):
+        await _canonical_await(
+            case.factory,
+            state.verifier.verify(state.suppression, state.finding, "1.0", case.clock.now()),
+        )
+    assert await _canonical_await(case.factory, case.snapshot()) == before
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("lockout_case", ["action_evidence"], indirect=True)
+async def test_persisted_suppression_rejects_policy_substitution(
+    lockout_case: SimpleNamespace,
+) -> None:
+    case = lockout_case
+    state = await _canonical_await(case.factory, _executed_suppression(case))
+    await _positive_suppression_read_only(case, state)
+    before = await _canonical_await(case.factory, case.snapshot())
+    with pytest.raises(PermissionError, match="suppression receipt"):
+        await _canonical_await(
+            case.factory,
+            state.verifier.verify(state.suppression, state.finding, "2.0", case.clock.now()),
+        )
+
+    with pytest.raises(TypeError, match="suppression receipt verifier"):
+        PersistedSuppressionReceiptVerifier(
+            uow_factory=case.factory,
+            proposals=case.evidence.action_proposals,
+            authentication=case.authentication,
+            parameter_verifier=ActionParameterBindingVerifier(
+                case.keys.action_parameters.root_key,
+                key_id=case.keys.action_parameters.key_id,
+            ),
+            receipt_validator=ActionReceiptValidator(),
+            action_policy_version="phase1-v2",
+        )
+    assert await _canonical_await(case.factory, case.snapshot()) == before
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("lockout_case", ["action_evidence"], indirect=True)
+async def test_persisted_suppression_rejects_old_candidate_replay(
+    lockout_case: SimpleNamespace,
+) -> None:
+    case = lockout_case
+    state = await _canonical_await(case.factory, _executed_suppression(case))
+    await _positive_suppression_read_only(case, state)
+    verifier = PersistedSuppressionReceiptVerifier(
+        uow_factory=case.factory,
+        proposals=case.evidence.action_proposals,
+        authentication=case.authentication,
+        parameter_verifier=ActionParameterBindingVerifier(
+            case.keys.action_parameters.root_key,
+            key_id=case.keys.action_parameters.key_id,
+        ),
+        receipt_validator=ActionReceiptValidator(),
+        action_policy_version="phase1-v1",
+        current_candidate=ReleaseCandidateBinding("p1-r1", "b" * 40),
+    )
+
+    before = await _canonical_await(case.factory, case.snapshot())
+    with pytest.raises(PermissionError, match="suppression receipt"):
+        await _canonical_await(
+            case.factory,
+            verifier.verify(state.suppression, state.finding, "1.0", case.clock.now()),
+        )
+    assert await _canonical_await(case.factory, case.snapshot()) == before
*** End Patch
```

## Tamper custody and read-only checks

Every negative case first reopens its untampered actual chain successfully, preventing missing setup from satisfying a denial. The positive helper and every denial compare full accepted-store snapshots before/after verification. Tamper snapshots intentionally start after the committed corruption, proving verifier denial does not repair or write the corrupted store.

The original unscoped grant-MAC UPDATE and owner-pointer DELETE are narrowed to the exact actual grant ID and fixture household/owner; all five mutations assert exactly one affected row. This preserves the intended corrupted surface while avoiding unrelated accepted-store changes. The current-owner case deletes only its actual authority pointer, not the owner subject, credential, profile generation, installation ownership, or recovery evidence.

Source basis for this deletion: migration `0002_profiles_consent_enrollment.py` defines outgoing household/subject foreign keys on `current_owner_authority`; no incoming reference or immutable trigger on that table was found by the independent reviewer. The accepted action-evidence branch exits before owner-lockout/recovery/qualification setup. `close_owner_custody` proves worker/original/factory/engine release and performs fixture-owned cleanup; it does not require a current SQL owner pointer. Do not add a new restoration owner or manual database cleanup.

## Task 2: ROOT verification, accepted selections only

- [ ] ROOT first reviews and collects only the five explicit migrated node IDs below; confirm their cardinalities 1, 6, 5, 1, 1. This is not permission to collect/execute the full native module.
- [ ] ROOT runs the single positive definition first, then the unchanged six binding cases, five tamper cases and two final definitions in bounded native-alone selections. Split existing parameter selections if needed to honor the existing supervisor; do not alter the matrix to fit a bound.
- [ ] ROOT runs focused static/format checks and an independent source review. Compare the captured CLI helper block and entire CLI/test tail byte-for-byte against the baseline; they must remain unchanged.
- [ ] ROOT records actual outcomes separately. This source proposal makes no passing-test, native execution, CLI authority or lifecycle completion claim.

Exact permitted node IDs for those selections:

```text
tests/security/test_persisted_suppression_receipts.py::test_persisted_suppression_reopens_exact_owner_passkey_execution_chain
tests/security/test_persisted_suppression_receipts.py::test_persisted_suppression_rejects_every_caller_binding_change
tests/security/test_persisted_suppression_receipts.py::test_persisted_suppression_rejects_tampered_or_revoked_authority
tests/security/test_persisted_suppression_receipts.py::test_persisted_suppression_rejects_policy_substitution
tests/security/test_persisted_suppression_receipts.py::test_persisted_suppression_rejects_old_candidate_replay
```

Explicitly excluded: all `test_security_gate_cli_*` cases and `_executed_production_suppression_database`; their old helper remains an unaccepted independent native lifecycle. This patch neither fixes nor exercises it. The unchanged constructor/value tests are outside this native migration selection.

## Self-review

Exactly five existing test definitions and 14 cases remain; no new scenario was added. The only new helper adds positive-before-negative and read-only snapshot checks around the real verifier. Existing exceptions and field matrix are preserved, all times are coherent with the accepted clock, real key slots match the production evidence composition, only device/session rows are newly seeded before the actual service chain, and the fixture alone closes resources.
